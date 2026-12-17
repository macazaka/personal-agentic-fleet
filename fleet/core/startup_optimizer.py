"""
Human-in-the-Loop (HITL) Windows Startup Optimizer for Personal Agentic Fleet (AFCC).

100% local, zero-token ($0.00) startup governance engine:
  1. Multi-Surface Windows Startup Inventory:
       - HKCU & HKLM Registry `Run` keys + native `StartupApproved\\Run` state
       - User & Common Startup Folders (`shell:startup`)
       - Non-Microsoft `AtLogon` Windows Scheduled Tasks
       - Live running process RAM correlation (MB per startup entry)
  2. Boot Performance Telemetry:
       - Windows Diagnostics-Performance Event Log (Event ID 100 boot duration + 101-109 slow apps)
       - Before vs. After reboot comparison tracked across snapshots
  3. Trigger, Threshold & Frequency Evaluator:
       - Boot-time threshold breaches (warn/alert sec)
       - Startup Drift Detection (new unapproved startup entries)
       - High Startup Count / High RAM footprint triggers
       - Scheduled audit frequency (`on_boot` / `daily` / `weekly` / `monthly`)
  4. Safe, Strictly Human-Approved Actions + 1-Click Snapshot Rollback:
       - `disable` (native `StartupApproved`, non-destructive `.afcc_disabled`, or task disable)
       - `delay` (+60s / +120s delayed logon task so desktop loads fast first)
       - `enable` / `trust` / `snooze` (7d)
       - Every mutation writes an encrypted rollback snapshot in `fleet/data/user/startup_optimizer_state.json`.
"""

from __future__ import annotations

from datetime import datetime, timedelta
import hashlib
import json
import logging
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time
from typing import Any, Dict, List, Optional, Set
import uuid

from fleet.config import DATA_DIR
from fleet.core.crypto_vault import read_encrypted_json_file, write_encrypted_json_file

logger = logging.getLogger("fleet.core.startup_optimizer")

USER_VAULT_DIR = DATA_DIR / "user"
STARTUP_STATE_FILE = USER_VAULT_DIR / "startup_optimizer_state.json"

DEFAULT_STARTUP_POLICY: Dict[str, Any] = {
    "boot_time_warn_sec": 45.0,
    "boot_time_alert_sec": 60.0,
    "max_enabled_startup_apps": 10,
    "app_ram_threshold_mb": 200.0,
    "post_boot_ram_pct_threshold": 75.0,
    "audit_frequency": "weekly",  # on_boot | daily | weekly | monthly
    "detect_drift": True,
    "notify_via_mobile": False,
}

# Protected safety patterns — NEVER recommended for disabling and guarded against accidental disable
_PROTECTED_PATTERNS = (
    "securityhealth",
    "windows defender",
    "msascui",
    "realtek",
    "ravbg64",
    "igfx",
    "nvbackend",
    "nvidia",
    "amd",
    "synaptics",
    "elan",
    "touchpad",
    "start_afcc",
    "fleetcontrolcenter",
    "personal_agentic_fleet",
    "personalagenticfleet",
    "fleet.server",
    "tailscale",
    "bitlocker",
    "crowdstrike",
    "sentinel",
)

# Common non-essential startup apps where disabling or delaying is typically safe & high-impact
_SAFE_OPTIONAL_PATTERNS = (
    "spotify",
    "discord",
    "steam",
    "epicgames",
    "adobe",
    "acrotray",
    "ccxprocess",
    "creative cloud",
    "teams",
    "slack",
    "zoom",
    "skype",
    "dropbox",
    "googleupdate",
    "edgeupdate",
    "msedge",
    "chrome",
    "brave",
    "onedrive",
    "itunes",
    "icloud",
    "cortana",
    "copilot",
    "phoneexperience",
    "yourphone",
    "gamebar",
    "razer",
    "logioptions",
    "ghub",
    "webex",
    "notion",
    "telegram",
    "whatsapp",
    "utorrent",
    "qbittorrent",
)


def _hidden_subprocess_kwargs() -> Dict[str, Any]:
    kwargs: Dict[str, Any] = {}
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    return kwargs


def _entry_id(source: str, name: str) -> str:
    raw = f"{source.lower()}::{name.strip().lower()}".encode("utf-8")
    return "st_" + hashlib.sha256(raw).hexdigest()[:12]


def _extract_exe_name(command: str) -> str:
    cmd = str(command or "").strip()
    if not cmd:
        return ""
    if cmd.startswith('"'):
        end_q = cmd.find('"', 1)
        path_part = cmd[1:end_q] if end_q > 1 else cmd.strip('"')
    else:
        path_part = cmd.split()[0]
    base = Path(path_part).name.lower()
    return base


def _classify_item(name: str, command: str, source: str, ram_mb: float) -> Dict[str, Any]:
    combined = f"{name} {command}".lower()
    if any(p in combined for p in _PROTECTED_PATTERNS):
        return {
            "protected": True,
            "risk_level": "protected",
            "recommended_action": "keep",
            "reason": "Protected system/security/driver or AFCC core entry — shielded from modification.",
            "estimated_boot_ms": 250,
        }

    is_optional = any(p in combined for p in _SAFE_OPTIONAL_PATTERNS)
    if is_optional and ram_mb >= 180.0:
        return {
            "protected": False,
            "risk_level": "safe",
            "recommended_action": "disable",
            "reason": f"Non-essential app currently consuming {ram_mb:.0f} MB RAM. Safe to disable at startup or delay by 60s.",
            "estimated_boot_ms": int(1800 + min(4500, ram_mb * 6)),
        }
    if is_optional:
        return {
            "protected": False,
            "risk_level": "safe",
            "recommended_action": "delay",
            "reason": "Optional desktop app/updater. Delaying (+60s) or disabling speeds up Windows login without breaking manual launch.",
            "estimated_boot_ms": 1600,
        }
    if ram_mb >= 220.0:
        return {
            "protected": False,
            "risk_level": "medium",
            "recommended_action": "delay",
            "reason": f"High background memory footprint ({ram_mb:.0f} MB). Consider delaying startup by 60–120s.",
            "estimated_boot_ms": int(1200 + min(3000, ram_mb * 4)),
        }
    if source in ("hklm_run", "hklm_run_wow64", "startup_folder_common"):
        return {
            "protected": False,
            "risk_level": "medium",
            "recommended_action": "review",
            "reason": "Machine-wide startup entry (requires Windows Administrator rights to modify).",
            "estimated_boot_ms": 900,
        }
    return {
        "protected": False,
        "risk_level": "low",
        "recommended_action": "review",
        "reason": "User-level startup entry. Review whether you need it immediately on every boot.",
        "estimated_boot_ms": 750,
    }


def _collect_running_process_ram_map() -> Dict[str, float]:
    """Maps lowercase process exe name (e.g. 'spotify.exe') -> total working-set RAM in MB."""
    ram_map: Dict[str, float] = {}
    if sys.platform != "win32":
        return ram_map
    try:
        proc = subprocess.run(
            ["tasklist", "/FO", "CSV", "/NH"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
            **_hidden_subprocess_kwargs(),
        )
        if proc.returncode != 0:
            return ram_map
        for line in proc.stdout.splitlines():
            # Format: "Image Name","PID","Session Name","Session#","Mem Usage"
            parts = [p.strip().strip('"') for p in line.split('","')]
            if len(parts) < 5:
                continue
            exe = parts[0].lower()
            mem_digits = re.sub(r"[^\d]", "", parts[4])
            if exe and mem_digits:
                mb = round(int(mem_digits) / 1024.0, 1)
                ram_map[exe] = round(ram_map.get(exe, 0.0) + mb, 1)
    except Exception:
        pass
    return ram_map


def _read_winreg_startup_approved(root_hive: Any, subkey: str) -> Dict[str, bool]:
    """Reads Windows `StartupApproved\\Run` binary flags -> {name_lower: is_enabled}."""
    approved: Dict[str, bool] = {}
    if sys.platform != "win32":
        return approved
    try:
        import winreg

        with winreg.OpenKey(root_hive, subkey, 0, winreg.KEY_READ) as k:
            idx = 0
            while True:
                try:
                    val_name, val_data, _ = winreg.EnumValue(k, idx)
                    idx += 1
                    if isinstance(val_data, (bytes, bytearray)) and len(val_data) >= 1:
                        # Windows convention: even first byte (0x02, 0x06) = Enabled; odd (0x03, 0x07) = Disabled
                        approved[str(val_name).lower()] = (val_data[0] % 2 == 0)
                except OSError:
                    break
    except Exception:
        pass
    return approved


def _set_hkcu_startup_approved(name: str, enabled: bool) -> bool:
    """Toggles a user Registry `Run` item via Windows' native `StartupApproved\\Run` key (non-destructive)."""
    if sys.platform != "win32":
        return False
    import winreg

    subkey = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, subkey, 0, winreg.KEY_SET_VALUE) as k:
        # 12-byte Windows StartupApproved header: 0x02 = enabled, 0x03 = disabled
        blob = bytes([0x02 if enabled else 0x03]) + bytes(11)
        winreg.SetValueEx(k, name, 0, winreg.REG_BINARY, blob)
    return True


def _sanitize_task_suffix(name: str) -> str:
    clean = re.sub(r"[^A-Za-z0-9_]", "_", str(name or "App")).strip("_")
    return (clean or "App")[:40]


class WindowsStartupOptimizer:
    """Human-in-the-Loop Windows Startup Governance, Telemetry & Rollback Engine."""

    def __init__(self, state_file: Optional[Path] = None) -> None:
        self._state_file = Path(state_file) if state_file else STARTUP_STATE_FILE
        self._lock = threading.RLock()
        self._cached_boot_info: Optional[Dict[str, Any]] = None
        self._cached_boot_ts: float = 0.0

    # ------------------------------------------------------------------
    # Encrypted State Persistence
    # ------------------------------------------------------------------
    def _load_state(self) -> Dict[str, Any]:
        self._state_file.parent.mkdir(parents=True, exist_ok=True)
        raw = read_encrypted_json_file(self._state_file)
        if not isinstance(raw, dict):
            raw = {}
        policy = dict(DEFAULT_STARTUP_POLICY)
        if isinstance(raw.get("policy"), dict):
            policy.update(raw["policy"])
        return {
            "policy": policy,
            "baseline_ids": list(raw.get("baseline_ids") or []),
            "trusted_ids": list(raw.get("trusted_ids") or []),
            "snoozed_until": dict(raw.get("snoozed_until") or {}),
            "snapshots": list(raw.get("snapshots") or []),
            "boot_history": list(raw.get("boot_history") or []),
            "last_audit_at": str(raw.get("last_audit_at") or ""),
            "last_trigger_summary": dict(raw.get("last_trigger_summary") or {}),
        }

    def _save_state(self, state: Dict[str, Any]) -> bool:
        self._state_file.parent.mkdir(parents=True, exist_ok=True)
        state["snapshots"] = list(state.get("snapshots") or [])[:50]
        state["boot_history"] = list(state.get("boot_history") or [])[:30]
        return bool(write_encrypted_json_file(self._state_file, state))

    def get_policy(self) -> Dict[str, Any]:
        with self._lock:
            return dict(self._load_state()["policy"])

    def update_policy(self, patch: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            st = self._load_state()
            pol = st["policy"]
            if "boot_time_warn_sec" in patch:
                pol["boot_time_warn_sec"] = max(10.0, min(300.0, float(patch["boot_time_warn_sec"])))
            if "boot_time_alert_sec" in patch:
                pol["boot_time_alert_sec"] = max(15.0, min(600.0, float(patch["boot_time_alert_sec"])))
            if "max_enabled_startup_apps" in patch:
                pol["max_enabled_startup_apps"] = max(1, min(50, int(patch["max_enabled_startup_apps"])))
            if "app_ram_threshold_mb" in patch:
                pol["app_ram_threshold_mb"] = max(50.0, min(4096.0, float(patch["app_ram_threshold_mb"])))
            if "post_boot_ram_pct_threshold" in patch:
                pol["post_boot_ram_pct_threshold"] = max(40.0, min(95.0, float(patch["post_boot_ram_pct_threshold"])))
            if "audit_frequency" in patch:
                freq = str(patch["audit_frequency"]).strip().lower()
                if freq in ("on_boot", "daily", "weekly", "monthly"):
                    pol["audit_frequency"] = freq
            if "detect_drift" in patch:
                pol["detect_drift"] = bool(patch["detect_drift"])
            if "notify_via_mobile" in patch:
                pol["notify_via_mobile"] = bool(patch["notify_via_mobile"])
            st["policy"] = pol
            self._save_state(st)
            return dict(pol)

    # ------------------------------------------------------------------
    # 1. Multi-Surface Windows Startup Scanner
    # ------------------------------------------------------------------
    def _scan_registry_run_keys(self, ram_map: Dict[str, float]) -> List[Dict[str, Any]]:
        items: List[Dict[str, Any]] = []
        if sys.platform != "win32":
            return items
        try:
            import winreg

            hkcu_approved = _read_winreg_startup_approved(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run",
            )
            hklm_approved = _read_winreg_startup_approved(
                winreg.HKEY_LOCAL_MACHINE,
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run",
            )

            targets = [
                ("hkcu_run", winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", hkcu_approved, False),
                ("hklm_run", winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Run", hklm_approved, True),
                ("hklm_run_wow64", winreg.HKEY_LOCAL_MACHINE, r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run", hklm_approved, True),
            ]
            for src_key, hive, subkey, app_map, req_admin in targets:
                try:
                    with winreg.OpenKey(hive, subkey, 0, winreg.KEY_READ) as k:
                        idx = 0
                        while True:
                            try:
                                v_name, v_val, _ = winreg.EnumValue(k, idx)
                                idx += 1
                                name_s = str(v_name).strip()
                                cmd_s = str(v_val).strip()
                                if not name_s:
                                    continue
                                enabled = app_map.get(name_s.lower(), True)
                                exe = _extract_exe_name(cmd_s)
                                ram_mb = ram_map.get(exe, 0.0)
                                cls = _classify_item(name_s, cmd_s, src_key, ram_mb)
                                items.append({
                                    "id": _entry_id(src_key, name_s),
                                    "name": name_s,
                                    "command": cmd_s,
                                    "executable": exe,
                                    "source": src_key,
                                    "source_label": "HKCU Registry" if src_key == "hkcu_run" else "HKLM Registry (Admin)",
                                    "enabled": enabled,
                                    "requires_admin": req_admin,
                                    "running_ram_mb": ram_mb,
                                    "is_running": ram_mb > 0,
                                    "delayed_task_name": f"AFCC_Delayed_{_sanitize_task_suffix(name_s)}",
                                    **cls,
                                })
                            except OSError:
                                break
                except OSError:
                    continue
        except Exception as exc:
            logger.debug("Registry startup scan note: %s", exc)
        return items

    def _scan_startup_folders(self, ram_map: Dict[str, float]) -> List[Dict[str, Any]]:
        items: List[Dict[str, Any]] = []
        if sys.platform != "win32":
            return items
        folders: List[tuple[str, Path, bool, str]] = []
        appdata = os.environ.get("APPDATA", "")
        if appdata:
            folders.append(("startup_folder_user", Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup", False, "User Startup Folder"))
        progdata = os.environ.get("PROGRAMDATA", "")
        if progdata:
            folders.append(("startup_folder_common", Path(progdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup", True, "Common Startup Folder (Admin)"))

        for src_key, folder, req_admin, lbl in folders:
            if not folder.is_dir():
                continue
            try:
                for fp in sorted(folder.iterdir()):
                    if not fp.is_file() or fp.name.lower() == "desktop.ini":
                        continue
                    is_disabled_bak = fp.name.lower().endswith(".afcc_disabled")
                    display_name = fp.name[:-len(".afcc_disabled")] if is_disabled_bak else fp.name
                    exe = (Path(display_name).stem + ".exe").lower()
                    ram_mb = ram_map.get(exe, 0.0)
                    cls = _classify_item(display_name, str(fp), src_key, ram_mb)
                    items.append({
                        "id": _entry_id(src_key, display_name),
                        "name": display_name,
                        "command": str(fp),
                        "file_path": str(fp),
                        "executable": exe,
                        "source": src_key,
                        "source_label": lbl,
                        "enabled": not is_disabled_bak,
                        "requires_admin": req_admin,
                        "running_ram_mb": ram_mb,
                        "is_running": ram_mb > 0,
                        "delayed_task_name": f"AFCC_Delayed_{_sanitize_task_suffix(Path(display_name).stem)}",
                        **cls,
                    })
            except Exception:
                continue
        return items

    def _scan_logon_scheduled_tasks(self, ram_map: Dict[str, float]) -> List[Dict[str, Any]]:
        items: List[Dict[str, Any]] = []
        if sys.platform != "win32":
            return items
        ps_script = (
            "$ErrorActionPreference='SilentlyContinue';"
            "$tasks = Get-ScheduledTask | Where-Object { $_.TaskPath -notlike '\\Microsoft\\*' -and ($_.Triggers | Where-Object { $_.CimClass.CimClassName -in @('MSFT_TaskLogonTrigger','MSFT_TaskBootTrigger') }) };"
            "$out = @();"
            "foreach ($t in $tasks) {"
            "  $act = ($t.Actions | Select-Object -First 1);"
            "  $cmd = if ($act) { \"$($act.Execute) $($act.Arguments)\".Trim() } else { '' };"
            "  $out += [PSCustomObject]@{ Name=$t.TaskName; Path=$t.TaskPath; State=$t.State.ToString(); Command=$cmd };"
            "};"
            "$out | ConvertTo-Json -Compress -Depth 2"
        )
        try:
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
                capture_output=True,
                text=True,
                timeout=8,
                check=False,
                **_hidden_subprocess_kwargs(),
            )
            raw = (proc.stdout or "").strip()
            if not raw:
                return items
            parsed = json.loads(raw)
            rows = parsed if isinstance(parsed, list) else ([parsed] if isinstance(parsed, dict) else [])
            for r in rows[:40]:
                t_name = str(r.get("Name") or "").strip()
                t_path = str(r.get("Path") or "\\")
                cmd_s = str(r.get("Command") or "").strip()
                if not t_name:
                    continue
                full_tn = f"{t_path}{t_name}" if t_path.endswith("\\") else f"{t_path}\\{t_name}"
                enabled = str(r.get("State") or "").lower() != "disabled"
                exe = _extract_exe_name(cmd_s)
                ram_mb = ram_map.get(exe, 0.0)
                is_afcc_delayed = t_name.startswith("AFCC_Delayed_")
                cls = _classify_item(t_name, cmd_s, "scheduled_task", ram_mb)
                if is_afcc_delayed:
                    cls["reason"] = "AFCC Delayed-Boot task (launches cleanly after Windows desktop is ready)."
                    cls["recommended_action"] = "keep"
                items.append({
                    "id": _entry_id("scheduled_task", full_tn),
                    "name": t_name,
                    "task_full_name": full_tn,
                    "command": cmd_s,
                    "executable": exe,
                    "source": "scheduled_task",
                    "source_label": "AFCC Delayed Boot" if is_afcc_delayed else "Task Scheduler (Logon)",
                    "enabled": enabled,
                    "is_delayed_by_afcc": is_afcc_delayed,
                    "requires_admin": False,
                    "running_ram_mb": ram_mb,
                    "is_running": ram_mb > 0,
                    **cls,
                })
        except Exception as exc:
            logger.debug("Scheduled task startup scan note: %s", exc)
        return items

    def scan_startup_inventory(self, include_tasks: bool = True) -> List[Dict[str, Any]]:
        """Returns enriched startup entries across Registry, Startup Folders, and Logon Tasks."""
        ram_map = _collect_running_process_ram_map()
        items = self._scan_registry_run_keys(ram_map)
        items.extend(self._scan_startup_folders(ram_map))
        if include_tasks:
            items.extend(self._scan_logon_scheduled_tasks(ram_map))

        st = self._load_state()
        trusted_set: Set[str] = set(st.get("trusted_ids") or [])
        baseline_set: Set[str] = set(st.get("baseline_ids") or [])
        snoozed_map: Dict[str, str] = dict(st.get("snoozed_until") or {})
        now_iso = datetime.now().isoformat()

        for it in items:
            iid = it["id"]
            it["trusted"] = iid in trusted_set
            it["is_new_drift"] = bool(baseline_set and iid not in baseline_set and it.get("enabled") and not it.get("is_delayed_by_afcc"))
            snooze_exp = snoozed_map.get(iid, "")
            it["snoozed"] = bool(snooze_exp and snooze_exp > now_iso)
            it["snoozed_until"] = snooze_exp if it["snoozed"] else ""

        items.sort(key=lambda x: (
            0 if x.get("is_new_drift") else 1,
            0 if (x.get("enabled") and not x.get("protected")) else 1,
            -float(x.get("running_ram_mb") or 0.0),
            x["name"].lower(),
        ))
        return items

    # ------------------------------------------------------------------
    # 2. Windows Boot Performance Event Log Collector
    # ------------------------------------------------------------------
    def collect_boot_telemetry(self, force: bool = False) -> Dict[str, Any]:
        """Reads Windows Event ID 100 (boot duration) & 101-109 (slow startup apps), cached for 10 min."""
        if not force and self._cached_boot_info and (time.time() - self._cached_boot_ts) < 600:
            return dict(self._cached_boot_info)

        result: Dict[str, Any] = {
            "platform": sys.platform,
            "boot_time_sec": 0.0,
            "main_path_sec": 0.0,
            "post_boot_sec": 0.0,
            "last_boot_at": "",
            "baseline_boot_sec": 0.0,
            "boot_delta_sec": 0.0,
            "recent_boots": [],
            "slow_culprits": [],
            "source": "unavailable",
        }
        if sys.platform != "win32":
            self._cached_boot_info = result
            self._cached_boot_ts = time.time()
            return dict(result)

        ps_boot = (
            "$ErrorActionPreference='SilentlyContinue';"
            "$ev100 = Get-WinEvent -FilterHashtable @{LogName='Microsoft-Windows-Diagnostics-Performance/Operational'; ID=100} -MaxEvents 6;"
            "$boots = @();"
            "foreach ($e in $ev100) {"
            "  $xml = [xml]$e.ToXml();"
            "  $d = @{}; foreach ($n in $xml.Event.EventData.Data) { $d[$n.Name] = $n.'#text' };"
            "  $boots += [PSCustomObject]@{ Time=$e.TimeCreated.ToString('o'); BootMs=[int]$d['BootTime']; MainMs=[int]$d['MainPathBootTime']; PostMs=[int]$d['BootPostBootTime'] };"
            "};"
            "$evSlow = Get-WinEvent -FilterHashtable @{LogName='Microsoft-Windows-Diagnostics-Performance/Operational'; ID=101,102,103,106} -MaxEvents 8;"
            "$culprits = @();"
            "foreach ($e in $evSlow) {"
            "  $xml = [xml]$e.ToXml();"
            "  $d = @{}; foreach ($n in $xml.Event.EventData.Data) { $d[$n.Name] = $n.'#text' };"
            "  $nm = if ($d['FriendlyName']) { $d['FriendlyName'] } elseif ($d['Name']) { $d['Name'] } else { 'Startup Component' };"
            "  $deg = if ($d['DegradationTime']) { [int]$d['DegradationTime'] } elseif ($d['TotalTime']) { [int]$d['TotalTime'] } else { 0 };"
            "  $culprits += [PSCustomObject]@{ EventId=$e.Id; Name=$nm; DelayMs=$deg; Time=$e.TimeCreated.ToString('o') };"
            "};"
            "$os = Get-CimInstance Win32_OperatingSystem;"
            "$lastBoot = if ($os -and $os.LastBootUpTime) { $os.LastBootUpTime.ToString('o') } else { '' };"
            "[PSCustomObject]@{ LastBoot=$lastBoot; Boots=$boots; Culprits=$culprits } | ConvertTo-Json -Compress -Depth 4"
        )
        try:
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_boot],
                capture_output=True,
                text=True,
                timeout=8,
                check=False,
                **_hidden_subprocess_kwargs(),
            )
            raw = (proc.stdout or "").strip()
            if raw:
                data = json.loads(raw)
                result["last_boot_at"] = str(data.get("LastBoot") or "")
                raw_boots = data.get("Boots") or []
                if isinstance(raw_boots, dict):
                    raw_boots = [raw_boots]
                parsed_boots: List[Dict[str, Any]] = []
                for b in raw_boots:
                    bms = int(b.get("BootMs") or 0)
                    if bms > 0:
                        parsed_boots.append({
                            "at": str(b.get("Time") or ""),
                            "boot_sec": round(bms / 1000.0, 1),
                            "main_path_sec": round(int(b.get("MainMs") or 0) / 1000.0, 1),
                            "post_boot_sec": round(int(b.get("PostMs") or 0) / 1000.0, 1),
                        })
                if parsed_boots:
                    result["source"] = "windows_diagnostics_performance"
                    result["recent_boots"] = parsed_boots
                    result["boot_time_sec"] = parsed_boots[0]["boot_sec"]
                    result["main_path_sec"] = parsed_boots[0]["main_path_sec"]
                    result["post_boot_sec"] = parsed_boots[0]["post_boot_sec"]
                    if len(parsed_boots) >= 2:
                        base_avg = sum(x["boot_sec"] for x in parsed_boots[1:]) / len(parsed_boots[1:])
                        result["baseline_boot_sec"] = round(base_avg, 1)
                        result["boot_delta_sec"] = round(result["boot_time_sec"] - base_avg, 1)
                elif result["last_boot_at"]:
                    result["source"] = "win32_operating_system"

                raw_culp = data.get("Culprits") or []
                if isinstance(raw_culp, dict):
                    raw_culp = [raw_culp]
                result["slow_culprits"] = [
                    {
                        "event_id": int(c.get("EventId") or 101),
                        "name": str(c.get("Name") or "Component"),
                        "delay_sec": round(int(c.get("DelayMs") or 0) / 1000.0, 2),
                        "at": str(c.get("Time") or ""),
                    }
                    for c in raw_culp
                    if int(c.get("DelayMs") or 0) > 0
                ][:6]
        except Exception as exc:
            logger.debug("Boot telemetry read note: %s", exc)

        self._cached_boot_info = result
        self._cached_boot_ts = time.time()
        return dict(result)

    # ------------------------------------------------------------------
    # 3. Trigger & Threshold Evaluator + HITL Proposal Generator
    # ------------------------------------------------------------------
    def _is_audit_due(self, policy: Dict[str, Any], last_audit_at: str) -> bool:
        if not last_audit_at:
            return True
        freq = str(policy.get("audit_frequency") or "weekly")
        if freq == "on_boot":
            return True
        try:
            prev = datetime.fromisoformat(last_audit_at)
        except Exception:
            return True
        delta_days = (datetime.now() - prev).total_seconds() / 86400.0
        if freq == "daily":
            return delta_days >= 1.0
        if freq == "monthly":
            return delta_days >= 30.0
        return delta_days >= 7.0

    def evaluate_startup_audit(
        self,
        items_override: Optional[List[Dict[str, Any]]] = None,
        boot_override: Optional[Dict[str, Any]] = None,
        ram_pct_override: Optional[float] = None,
        emit_observability: bool = True,
    ) -> Dict[str, Any]:
        """
        Runs full Windows Startup audit, evaluates all configured triggers & thresholds,
        generates Human-in-the-Loop optimization proposals, and reports Lead/Lag metrics
        to the Observability Brain.
        """
        with self._lock:
            st = self._load_state()
            policy = st["policy"]

        items = items_override if items_override is not None else self.scan_startup_inventory()
        boot = boot_override if boot_override is not None else self.collect_boot_telemetry()

        # First-run baseline capture so future new startup items trigger drift alerts accurately
        with self._lock:
            st = self._load_state()
            if not st["baseline_ids"] and items:
                st["baseline_ids"] = [it["id"] for it in items]
                self._save_state(st)

        enabled_items = [it for it in items if it.get("enabled")]
        non_protected_enabled = [it for it in enabled_items if not it.get("protected")]
        drift_items = [it for it in enabled_items if it.get("is_new_drift") and not it.get("trusted")]
        total_startup_ram_mb = round(sum(float(it.get("running_ram_mb") or 0.0) for it in enabled_items), 1)
        boot_sec = float(boot.get("boot_time_sec") or 0.0)

        # Current RAM %
        ram_pct = ram_pct_override
        if ram_pct is None:
            try:
                from fleet.core.optimizer import get_memory_status
                mem = get_memory_status()
                ram_pct = float(mem.get("percent_used", 0.0))
            except Exception:
                ram_pct = 0.0

        # Evaluate Triggers
        triggers_fired: List[Dict[str, Any]] = []
        if boot_sec > 0 and boot_sec >= float(policy["boot_time_alert_sec"]):
            triggers_fired.append({
                "code": "boot_time_alert",
                "severity": "ALERT",
                "title": f"Slow Windows Boot ({boot_sec:.1f}s >= {policy['boot_time_alert_sec']:.0f}s alert threshold)",
                "detail": "Review the top startup culprits below to cut Windows boot time.",
            })
        elif boot_sec > 0 and boot_sec >= float(policy["boot_time_warn_sec"]):
            triggers_fired.append({
                "code": "boot_time_warn",
                "severity": "WARNING",
                "title": f"Elevated Windows Boot Time ({boot_sec:.1f}s >= {policy['boot_time_warn_sec']:.0f}s warn threshold)",
                "detail": "Delaying or disabling 1–2 non-essential startup apps can speed up login.",
            })

        if policy.get("detect_drift", True) and drift_items:
            triggers_fired.append({
                "code": "startup_drift",
                "severity": "WARNING",
                "title": f"{len(drift_items)} New Unapproved Startup Entry Detected",
                "detail": "New app(s) added to Windows startup: " + ", ".join(x["name"] for x in drift_items[:4]),
            })

        if len(enabled_items) > int(policy["max_enabled_startup_apps"]):
            triggers_fired.append({
                "code": "startup_count_exceeded",
                "severity": "WARNING",
                "title": f"{len(enabled_items)} Startup Apps Active (Threshold: <= {policy['max_enabled_startup_apps']})",
                "detail": "Too many auto-start apps slow down Windows desktop readiness and increase post-login RAM.",
            })

        heavy_apps = [
            it for it in non_protected_enabled
            if float(it.get("running_ram_mb") or 0.0) >= float(policy["app_ram_threshold_mb"])
            and not it.get("trusted")
            and not it.get("snoozed")
        ]
        if heavy_apps:
            triggers_fired.append({
                "code": "startup_ram_hog",
                "severity": "WARNING",
                "title": f"{len(heavy_apps)} Startup App(s) Exceeding {policy['app_ram_threshold_mb']:.0f} MB RAM",
                "detail": ", ".join(f"{x['name']} ({x['running_ram_mb']:.0f} MB)" for x in heavy_apps[:4]),
            })

        if ram_pct >= float(policy["post_boot_ram_pct_threshold"]):
            triggers_fired.append({
                "code": "system_ram_pressure",
                "severity": "WARNING",
                "title": f"System RAM Pressure ({ram_pct:.1f}% >= {policy['post_boot_ram_pct_threshold']:.0f}%)",
                "detail": "Reducing auto-start apps lowers baseline memory pressure immediately after login.",
            })

        audit_due = self._is_audit_due(policy, st.get("last_audit_at", ""))
        if audit_due and not triggers_fired and non_protected_enabled:
            triggers_fired.append({
                "code": "scheduled_audit_due",
                "severity": "INFO",
                "title": f"Scheduled {str(policy.get('audit_frequency', 'weekly')).title()} Startup Review Due",
                "detail": "Quick human-in-the-loop check of your active Windows startup apps.",
            })

        # Build Human-in-the-Loop Proposal Queue (only non-protected, non-trusted, non-snoozed enabled apps)
        proposals: List[Dict[str, Any]] = []
        for it in non_protected_enabled:
            if it.get("trusted") or it.get("snoozed") or it.get("is_delayed_by_afcc"):
                continue
            is_drift = bool(it.get("is_new_drift"))
            is_heavy = float(it.get("running_ram_mb") or 0.0) >= float(policy["app_ram_threshold_mb"])
            is_opt = it.get("recommended_action") in ("disable", "delay")
            if is_drift or is_heavy or is_opt or len(enabled_items) > int(policy["max_enabled_startup_apps"]):
                rec_act = "disable" if (is_opt and is_heavy) else ("delay" if (is_opt or is_heavy) else "review")
                proposals.append({
                    "item_id": it["id"],
                    "name": it["name"],
                    "source": it["source"],
                    "source_label": it["source_label"],
                    "running_ram_mb": it["running_ram_mb"],
                    "estimated_boot_sec": round(float(it.get("estimated_boot_ms") or 800) / 1000.0, 1),
                    "risk_level": it["risk_level"],
                    "recommended_action": rec_act,
                    "is_new_drift": is_drift,
                    "requires_admin": bool(it.get("requires_admin")),
                    "reason": (
                        f"New startup entry detected! {it['reason']}" if is_drift else it["reason"]
                    ),
                })

        # Report Lead & Lag Metrics + Alerts into Observability Brain
        if emit_observability:
            try:
                from fleet.core.observability_brain import observability_brain

                observability_brain.record_metric("pc_optimizer", "startup_enabled_apps_count", float(len(enabled_items)), "lead", "apps")
                observability_brain.record_metric("pc_optimizer", "startup_ram_footprint_mb", total_startup_ram_mb, "lead", "MB")
                if boot_sec > 0:
                    observability_brain.record_metric("pc_optimizer", "windows_boot_time_sec", boot_sec, "lag", "s")
                for tr in triggers_fired:
                    if tr["severity"] in ("ALERT", "WARNING"):
                        observability_brain.record_fleet_event(
                            feature_id="pc_optimizer",
                            agent_id="startup_optimizer",
                            event_type="threshold_breach",
                            severity=tr["severity"],
                            title=tr["title"],
                            message=tr["detail"],
                            metric_key="startup_enabled_apps_count" if tr["code"] == "startup_count_exceeded" else "windows_boot_time_sec",
                            metric_value=float(len(enabled_items)) if tr["code"] == "startup_count_exceeded" else boot_sec,
                        )
            except Exception:
                pass

        with self._lock:
            st = self._load_state()
            st["last_audit_at"] = datetime.now().isoformat()
            st["last_trigger_summary"] = {
                "checked_at": st["last_audit_at"],
                "triggers_count": len(triggers_fired),
                "proposals_count": len(proposals),
                "enabled_count": len(enabled_items),
                "boot_time_sec": boot_sec,
            }
            self._save_state(st)
            snapshots = list(st.get("snapshots") or [])

        return {
            "status": "ok",
            "audited_at": datetime.now().isoformat(),
            "policy": policy,
            "boot_telemetry": boot,
            "summary": {
                "total_entries": len(items),
                "enabled_count": len(enabled_items),
                "disabled_count": len(items) - len(enabled_items),
                "protected_count": sum(1 for x in items if x.get("protected")),
                "drift_count": len(drift_items),
                "startup_ram_mb": total_startup_ram_mb,
                "system_ram_pct": ram_pct,
                "triggers_fired_count": len(triggers_fired),
                "proposals_count": len(proposals),
            },
            "triggers_fired": triggers_fired,
            "proposals": proposals,
            "items": items,
            "snapshots": snapshots[:15],
        }

    # ------------------------------------------------------------------
    # 4. Human-in-the-Loop Actions + Reversible Snapshots
    # ------------------------------------------------------------------
    def _create_delayed_logon_task(self, task_name: str, command: str, delay_seconds: int) -> tuple[bool, str]:
        if sys.platform != "win32":
            return False, "Delayed logon tasks are only supported on Windows."
        clean_tn = _sanitize_task_suffix(task_name)
        if not clean_tn.startswith("AFCC_Delayed_"):
            clean_tn = f"AFCC_Delayed_{clean_tn}"
        cmd = str(command or "").strip()
        if not cmd:
            return False, "Missing executable command for delayed task."

        # Parse executable & optional args cleanly
        if cmd.startswith('"'):
            end_q = cmd.find('"', 1)
            exe = cmd[1:end_q] if end_q > 1 else cmd.strip('"')
            args = cmd[end_q + 1:].strip() if end_q > 1 else ""
        else:
            parts = cmd.split(None, 1)
            exe = parts[0]
            args = parts[1] if len(parts) > 1 else ""

        delay_sec = max(30, min(600, int(delay_seconds)))
        ps_cmd = (
            "$ErrorActionPreference='Stop';"
            f"$act = if ($env:AFCC_D_ARGS) {{ New-ScheduledTaskAction -Execute $env:AFCC_D_EXE -Argument $env:AFCC_D_ARGS }} else {{ New-ScheduledTaskAction -Execute $env:AFCC_D_EXE }};"
            f"$trig = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME; $trig.Delay = 'PT{delay_sec}S';"
            "$set = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries;"
            f"Register-ScheduledTask -TaskName '{clean_tn}' -Action $act -Trigger $trig -Settings $set -Force | Out-Null;"
        )
        env = dict(os.environ)
        env["AFCC_D_EXE"] = exe
        env["AFCC_D_ARGS"] = args
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_cmd],
            env=env,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
            **_hidden_subprocess_kwargs(),
        )
        if proc.returncode != 0:
            return False, (proc.stderr or proc.stdout or "Register-ScheduledTask failed").strip()[:220]
        return True, clean_tn

    def _delete_delayed_logon_task(self, task_name: str) -> bool:
        if sys.platform != "win32" or not task_name:
            return False
        proc = subprocess.run(
            ["schtasks", "/Delete", "/TN", task_name, "/F"],
            capture_output=True,
            text=True,
            timeout=8,
            check=False,
            **_hidden_subprocess_kwargs(),
        )
        return proc.returncode == 0

    def execute_hitl_action(
        self,
        item_id: str,
        action: str,
        delay_seconds: int = 60,
        snooze_days: int = 7,
        items_override: Optional[List[Dict[str, Any]]] = None,
        dry_run: bool = False,
    ) -> Dict[str, Any]:
        """Executes ONE explicit human-approved startup action with snapshot recording for 1-click rollback."""
        act = str(action or "").strip().lower()
        if act not in ("disable", "enable", "delay", "trust", "snooze"):
            return {"status": "error", "message": f"Unsupported action '{act}'."}

        items = items_override if items_override is not None else self.scan_startup_inventory()
        target = next((x for x in items if x["id"] == item_id), None)
        if not target:
            return {"status": "error", "message": f"Startup item '{item_id}' not found."}

        if target.get("protected") and act in ("disable", "delay"):
            return {
                "status": "error",
                "message": f"'{target['name']}' is a Protected Windows/Security/AFCC entry and cannot be disabled.",
            }

        # Non-destructive governance actions (Trust / Snooze)
        if act == "trust":
            with self._lock:
                st = self._load_state()
                if item_id not in st["trusted_ids"]:
                    st["trusted_ids"].append(item_id)
                if item_id not in st["baseline_ids"]:
                    st["baseline_ids"].append(item_id)
                st["snoozed_until"].pop(item_id, None)
                self._save_state(st)
            return {"status": "ok", "action": "trust", "item_id": item_id, "message": f"Marked '{target['name']}' as Trusted in your startup baseline."}

        if act == "snooze":
            until_iso = (datetime.now() + timedelta(days=max(1, min(90, int(snooze_days))))).isoformat()
            with self._lock:
                st = self._load_state()
                st["snoozed_until"][item_id] = until_iso
                self._save_state(st)
            return {"status": "ok", "action": "snooze", "item_id": item_id, "snoozed_until": until_iso, "message": f"Snoozed '{target['name']}' for {snooze_days} day(s)."}

        if target.get("requires_admin"):
            return {
                "status": "error",
                "requires_admin": True,
                "message": f"'{target['name']}' is a machine-wide ({target['source_label']}) entry. Open Windows Startup Apps as Administrator to modify it.",
            }

        src = str(target.get("source") or "")
        created_delayed_task = ""
        if not dry_run:
            try:
                if act in ("disable", "delay"):
                    if src == "hkcu_run":
                        _set_hkcu_startup_approved(target["name"], enabled=False)
                    elif src == "startup_folder_user":
                        fp = Path(str(target.get("file_path") or target.get("command") or ""))
                        if fp.is_file() and not fp.name.lower().endswith(".afcc_disabled"):
                            fp.rename(fp.with_name(fp.name + ".afcc_disabled"))
                    elif src == "scheduled_task":
                        tn = str(target.get("task_full_name") or target["name"])
                        proc = subprocess.run(
                            ["schtasks", "/Change", "/TN", tn, "/DISABLE"],
                            capture_output=True,
                            text=True,
                            timeout=8,
                            check=False,
                            **_hidden_subprocess_kwargs(),
                        )
                        if proc.returncode != 0:
                            return {"status": "error", "message": f"Failed to disable scheduled task: {(proc.stderr or proc.stdout).strip()}"}
                    if act == "delay":
                        ok_d, info_d = self._create_delayed_logon_task(
                            target.get("delayed_task_name") or target["name"],
                            str(target.get("command") or ""),
                            delay_seconds=delay_seconds,
                        )
                        if not ok_d:
                            # Roll back immediate disable if delayed task registration failed
                            if src == "hkcu_run":
                                _set_hkcu_startup_approved(target["name"], enabled=True)
                            return {"status": "error", "message": f"Could not create delayed task: {info_d}"}
                        created_delayed_task = info_d

                elif act == "enable":
                    if src == "hkcu_run":
                        _set_hkcu_startup_approved(target["name"], enabled=True)
                    elif src == "startup_folder_user":
                        fp = Path(str(target.get("file_path") or target.get("command") or ""))
                        if fp.is_file() and fp.name.lower().endswith(".afcc_disabled"):
                            fp.rename(fp.with_name(fp.name[:-len(".afcc_disabled")]))
                    elif src == "scheduled_task":
                        tn = str(target.get("task_full_name") or target["name"])
                        subprocess.run(
                            ["schtasks", "/Change", "/TN", tn, "/ENABLE"],
                            capture_output=True,
                            text=True,
                            timeout=8,
                            check=False,
                            **_hidden_subprocess_kwargs(),
                        )
                    dtn = str(target.get("delayed_task_name") or "")
                    if dtn:
                        self._delete_delayed_logon_task(dtn)
            except Exception as exc:
                return {"status": "error", "message": f"Startup action failed: {exc}"}

        # Save reversible snapshot
        snap = {
            "snapshot_id": "snap_" + uuid.uuid4().hex[:10],
            "at": datetime.now().isoformat(),
            "item_id": item_id,
            "name": target["name"],
            "source": src,
            "command": target.get("command", ""),
            "file_path": target.get("file_path", ""),
            "task_full_name": target.get("task_full_name", ""),
            "action": act,
            "previous_enabled": bool(target.get("enabled", True)),
            "delay_seconds": delay_seconds if act == "delay" else 0,
            "created_delayed_task": created_delayed_task,
            "rolled_back": False,
            "dry_run": dry_run,
        }
        with self._lock:
            st = self._load_state()
            st["snapshots"].insert(0, snap)
            self._save_state(st)

        verb = {
            "disable": f"Disabled '{target['name']}' at Windows startup (1-click rollback saved).",
            "enable": f"Re-enabled '{target['name']}' at Windows startup.",
            "delay": f"Converted '{target['name']}' to Delayed Start (+{delay_seconds}s after login; 1-click rollback saved).",
        }[act]
        return {"status": "ok", "action": act, "snapshot": snap, "message": verb}

    def rollback_snapshot(self, snapshot_id: str, dry_run: bool = False) -> Dict[str, Any]:
        """Reverses a previously applied HITL startup action cleanly."""
        with self._lock:
            st = self._load_state()
            snap = next((s for s in st["snapshots"] if s.get("snapshot_id") == snapshot_id), None)
        if not snap:
            return {"status": "error", "message": f"Snapshot '{snapshot_id}' not found."}
        if snap.get("rolled_back"):
            return {"status": "ok", "message": f"Snapshot '{snapshot_id}' was already rolled back."}

        src = str(snap.get("source") or "")
        prev_enabled = bool(snap.get("previous_enabled", True))
        if not dry_run:
            try:
                if snap.get("created_delayed_task"):
                    self._delete_delayed_logon_task(str(snap["created_delayed_task"]))
                if src == "hkcu_run":
                    _set_hkcu_startup_approved(str(snap["name"]), enabled=prev_enabled)
                elif src == "startup_folder_user":
                    orig_fp = Path(str(snap.get("file_path") or snap.get("command") or ""))
                    disabled_fp = orig_fp if orig_fp.name.lower().endswith(".afcc_disabled") else orig_fp.with_name(orig_fp.name + ".afcc_disabled")
                    enabled_fp = orig_fp.with_name(orig_fp.name[:-len(".afcc_disabled")]) if orig_fp.name.lower().endswith(".afcc_disabled") else orig_fp
                    if prev_enabled and disabled_fp.is_file():
                        disabled_fp.rename(enabled_fp)
                    elif (not prev_enabled) and enabled_fp.is_file():
                        enabled_fp.rename(disabled_fp)
                elif src == "scheduled_task":
                    tn = str(snap.get("task_full_name") or snap["name"])
                    flag = "/ENABLE" if prev_enabled else "/DISABLE"
                    subprocess.run(
                        ["schtasks", "/Change", "/TN", tn, flag],
                        capture_output=True,
                        text=True,
                        timeout=8,
                        check=False,
                        **_hidden_subprocess_kwargs(),
                    )
            except Exception as exc:
                return {"status": "error", "message": f"Rollback failed: {exc}"}

        with self._lock:
            st = self._load_state()
            for s in st["snapshots"]:
                if s.get("snapshot_id") == snapshot_id:
                    s["rolled_back"] = True
                    s["rolled_back_at"] = datetime.now().isoformat()
            self._save_state(st)

        return {
            "status": "ok",
            "snapshot_id": snapshot_id,
            "message": f"Rolled back '{snap['name']}' to its previous startup state ({'Enabled' if prev_enabled else 'Disabled'}).",
        }


startup_optimizer = WindowsStartupOptimizer()
