"""
4-Tier Risk-Gated CPU & Memory Process Optimizer for Personal Agentic Fleet (AFCC).

Governance Policy ($0.00 / 0 LLM tokens, 100% local Win32 ctypes + PowerShell):
  - LOW RISK (Autonomous Allowed):
      Strictly non-destructive memory trimming (`EmptyWorkingSet`), lowering priority of
      background updaters/indexers (`BelowNormal`), and cleaning known crash-reporter orphans.
      Runs automatically when system RAM/CPU thresholds breach (when `auto_optimize_low_risk=True`).
  - MEDIUM RISK (Human-in-the-Loop Approval Required):
      Optional desktop/chat/media apps (Spotify, Discord, Teams, Slack, Steam, etc.).
      Never killed or paused automatically — queued for explicit user decision
      (Trim RAM, Lower Priority, Pause/Suspend, Resume, Kill, Trust, or Snooze).
  - HIGH RISK (Human-in-the-Loop Approval Required with Explicit Warning):
      IDEs, Browsers, Office docs, Terminals, Python/Node/Git sessions.
      Warns about potential unsaved work and recommends Trim RAM or Pause over Kill.
  - VERY HIGH RISK (Hard-Shielded System Core):
      Windows kernel/OS processes, Security/Defender, Drivers, and AFCC's own PID.
      Kill and Pause are hard-blocked to prevent system instability or self-termination.
"""

from __future__ import annotations

import ctypes
from datetime import datetime, timedelta
import json
import logging
import os
from pathlib import Path
import subprocess
import sys
import threading
from typing import Any, Dict, List, Optional, Set
import uuid

from fleet.config import DATA_DIR
from fleet.core.crypto_vault import read_encrypted_json_file, write_encrypted_json_file

logger = logging.getLogger("fleet.core.process_optimizer")

USER_VAULT_DIR = DATA_DIR / "user"
PROCESS_OPT_STATE_FILE = USER_VAULT_DIR / "process_optimizer_state.json"

DEFAULT_PROCESS_POLICY: Dict[str, Any] = {
    "ram_warn_pct": 75.0,
    "ram_alert_pct": 85.0,
    "cpu_warn_pct": 70.0,
    "cpu_alert_pct": 85.0,
    "process_ram_threshold_mb": 300.0,
    "process_cpu_sec_threshold": 120.0,
    "auto_optimize_low_risk": True,
    "require_approval_medium_plus": True,
}

# Hard-shielded Windows OS, security, driver & AFCC processes (VERY HIGH RISK — never kill/pause)
_VERY_HIGH_RISK_NAMES: Set[str] = {
    "system",
    "idle",
    "registry",
    "smss",
    "csrss",
    "wininit",
    "winlogon",
    "services",
    "lsass",
    "lsaiso",
    "svchost",
    "dwm",
    "explorer",
    "sihost",
    "ctfmon",
    "fontdrvhost",
    "audiodg",
    "spoolsv",
    "msmpeng",
    "nissrv",
    "securityhealthservice",
    "securityhealthsystray",
    "mpdefendercoreservice",
    "memcompression",
    "vmmem",
    "vmmemwsl",
    "tailscaled",
    "nvcontainer",
    "nvdisplay.container",
    "rtkauduservice64",
    "igfxcuiservice",
    "taskmgr",
}

# Productivity / Browser / Dev tools with potential unsaved state (HIGH RISK — HITL required)
_HIGH_RISK_NAMES: Set[str] = {
    "code",
    "antigravity",
    "agy",
    "cursor",
    "devenv",
    "pycharm64",
    "idea64",
    "chrome",
    "msedge",
    "firefox",
    "brave",
    "opera",
    "winword",
    "excel",
    "powerpnt",
    "outlook",
    "onenote",
    "acrobat",
    "photoshop",
    "python",
    "pythonw",
    "node",
    "pwsh",
    "powershell",
    "cmd",
    "windowsterminal",
    "git",
    "docker",
    "wsl",
    "obs64",
}

# Low-risk background helpers / updaters / indexers / crash reporters (LOW RISK — safe non-destructive auto-trim/throttle)
_LOW_RISK_TRIM_NAMES: Set[str] = {
    "searchhost",
    "searchindexer",
    "searchprotocolhost",
    "searchfilterhost",
    "widgets",
    "widgetservice",
    "msedgewebview2",
    "runtimebroker",
    "phoneexperiencehost",
    "yourphone",
    "gamebar",
    "gamebarpresencewriter",
    "textinputhost",
    "startmenuexperiencehost",
    "shellexperiencehost",
    "tiworker",
    "trustedinstaller",
    "googleupdate",
    "microsoftedgeupdate",
    "adobearm",
    "adobecollabsync",
    "ccxprocess",
    "cclibrary",
    "acrotray",
    "onedrive",
    "compattelrunner",
}

_LOW_RISK_ORPHAN_CRASH_NAMES: Set[str] = {
    "googlecrashhandler",
    "googlecrashhandler64",
    "crashpad_handler",
    "werfault",
    "werfaultsecure",
}

# Win32 Access & Priority Constants
_PROCESS_QUERY_INFORMATION = 0x0400
_PROCESS_SET_QUOTA = 0x0100
_PROCESS_SET_INFORMATION = 0x0200
_PROCESS_SUSPEND_RESUME = 0x0800
_BELOW_NORMAL_PRIORITY_CLASS = 0x00004000
_NORMAL_PRIORITY_CLASS = 0x00000020


def _hidden_subprocess_kwargs() -> Dict[str, Any]:
    kwargs: Dict[str, Any] = {}
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    return kwargs


def _get_protected_self_pids() -> Set[int]:
    pids = {os.getpid()}
    try:
        pids.add(os.getppid())
    except Exception:
        pass
    return pids


def classify_process_risk(
    name: str,
    pid: int,
    ram_mb: float,
    cpu_sec: float,
    window_title: str = "",
    responding: bool = True,
    protected_pids: Optional[Set[int]] = None,
) -> Dict[str, Any]:
    """
    Classifies any running process into 4 objective risk tiers:
      - `low`: safe for autonomous non-destructive RAM trim / BelowNormal throttle / orphan crash cleanup
      - `medium`: optional desktop app — requires HITL approval before Kill/Pause/Throttle
      - `high`: IDE, browser, office, runtime — requires HITL approval with unsaved-work warning
      - `very_high`: OS kernel/security/AFCC core — hard-blocked from Kill & Pause
    """
    low_name = str(name or "").strip().lower().removesuffix(".exe")
    self_pids = protected_pids if protected_pids is not None else _get_protected_self_pids()

    if pid in self_pids or pid <= 4 or low_name in _VERY_HIGH_RISK_NAMES:
        return {
            "risk_tier": "very_high",
            "risk_label": "VERY HIGH",
            "auto_eligible": False,
            "allow_kill": False,
            "allow_pause": False,
            "recommended_action": "keep",
            "reason": "Critical Windows OS / Security / Driver or AFCC core process — hard-shielded from termination or suspension.",
        }

    if low_name in _LOW_RISK_ORPHAN_CRASH_NAMES:
        return {
            "risk_tier": "low",
            "risk_label": "LOW",
            "auto_eligible": True,
            "allow_kill": True,
            "allow_pause": True,
            "recommended_action": "kill",
            "reason": "Background crash-reporter orphan process — safe to clean up automatically.",
        }

    if (low_name in _LOW_RISK_TRIM_NAMES) and not str(window_title or "").strip():
        rec = "lower_priority" if cpu_sec >= 120.0 else "trim_ram"
        return {
            "risk_tier": "low",
            "risk_label": "LOW",
            "auto_eligible": True,
            "allow_kill": False,
            "allow_pause": True,
            "recommended_action": rec,
            "reason": (
                f"Background Windows/app helper ({ram_mb:.0f} MB RAM) with no foreground window — "
                "safe for autonomous non-destructive RAM working-set trim or BelowNormal CPU throttling."
            ),
        }

    if low_name in _HIGH_RISK_NAMES:
        warn_suffix = f" Active window: '{window_title[:45]}'." if str(window_title or "").strip() else ""
        return {
            "risk_tier": "high",
            "risk_label": "HIGH",
            "auto_eligible": False,
            "allow_kill": True,
            "allow_pause": True,
            "recommended_action": "trim_ram" if responding else "pause",
            "reason": (
                f"Productivity/Browser/Dev process ({ram_mb:.0f} MB RAM, {cpu_sec:.0f}s CPU).{warn_suffix} "
                "May hold unsaved work — requires your approval (prefer Trim RAM or Pause over Kill)."
            ),
        }

    # Medium risk: optional desktop/user apps (Spotify, Discord, Teams, Slack, Zoom, Steam, etc.)
    rec = "pause" if (cpu_sec >= 180.0 and ram_mb < 350.0) else ("trim_ram" if str(window_title or "").strip() else "kill")
    if not responding:
        rec = "kill"
    return {
        "risk_tier": "medium",
        "risk_label": "MEDIUM",
        "auto_eligible": False,
        "allow_kill": True,
        "allow_pause": True,
        "recommended_action": rec,
        "reason": (
            f"User application consuming {ram_mb:.0f} MB RAM ({cpu_sec:.0f}s CPU). "
            "Requires your approval to Trim RAM, Lower Priority, Pause, or Kill."
        ),
    }


def _win32_trim_process_ram(pid: int) -> tuple[bool, str]:
    """Non-destructively trims a process's physical RAM working set via Win32 EmptyWorkingSet."""
    if sys.platform != "win32":
        return False, "Win32 working-set trim requires Windows."
    try:
        k32 = ctypes.windll.kernel32
        psapi = ctypes.windll.psapi
        h = k32.OpenProcess(_PROCESS_SET_QUOTA | _PROCESS_QUERY_INFORMATION, False, int(pid))
        if not h:
            return False, f"Access denied opening PID {pid} (protected or elevated process)."
        try:
            ok = bool(psapi.EmptyWorkingSet(h))
            return (ok, "Trimmed physical RAM working set.") if ok else (False, "EmptyWorkingSet returned False.")
        finally:
            k32.CloseHandle(h)
    except Exception as exc:
        return False, str(exc)


def _win32_set_priority(pid: int, below_normal: bool = True) -> tuple[bool, str]:
    """Sets process priority class to BelowNormal or Normal via Win32 SetPriorityClass."""
    if sys.platform != "win32":
        return False, "Win32 priority control requires Windows."
    try:
        k32 = ctypes.windll.kernel32
        h = k32.OpenProcess(_PROCESS_SET_INFORMATION | _PROCESS_QUERY_INFORMATION, False, int(pid))
        if not h:
            return False, f"Access denied opening PID {pid} for priority adjustment."
        try:
            cls = _BELOW_NORMAL_PRIORITY_CLASS if below_normal else _NORMAL_PRIORITY_CLASS
            ok = bool(k32.SetPriorityClass(h, cls))
            lbl = "BelowNormal" if below_normal else "Normal"
            return (ok, f"Priority set to {lbl}.") if ok else (False, f"SetPriorityClass({lbl}) failed.")
        finally:
            k32.CloseHandle(h)
    except Exception as exc:
        return False, str(exc)


def _win32_suspend_or_resume(pid: int, suspend: bool = True) -> tuple[bool, str]:
    """Suspends (pauses to 0% CPU) or resumes a Windows process via ntdll NtSuspendProcess/NtResumeProcess."""
    if sys.platform != "win32":
        return False, "Win32 suspend/resume requires Windows."
    try:
        k32 = ctypes.windll.kernel32
        ntdll = ctypes.windll.ntdll
        h = k32.OpenProcess(_PROCESS_SUSPEND_RESUME, False, int(pid))
        if not h:
            return False, f"Access denied opening PID {pid} for suspend/resume."
        try:
            fn = ntdll.NtSuspendProcess if suspend else ntdll.NtResumeProcess
            status = int(fn(h))
            if status == 0:
                return True, ("Process paused (suspended at 0% CPU)." if suspend else "Process resumed cleanly.")
            return False, f"NTSTATUS 0x{status & 0xFFFFFFFF:08X}"
        finally:
            k32.CloseHandle(h)
    except Exception as exc:
        return False, str(exc)


def _win32_kill_process(pid: int) -> tuple[bool, str]:
    """Terminates an approved user process cleanly via taskkill /PID <pid> /F (strict integer PID)."""
    if sys.platform != "win32":
        return False, "Windows taskkill requires Windows."
    pid_int = int(pid)
    if pid_int in _get_protected_self_pids() or pid_int <= 4:
        return False, "Refused to terminate protected system/AFCC PID."
    try:
        proc = subprocess.run(
            ["taskkill", "/PID", str(pid_int), "/F"],
            capture_output=True,
            text=True,
            timeout=8,
            check=False,
            **_hidden_subprocess_kwargs(),
        )
        if proc.returncode == 0:
            return True, f"Terminated PID {pid_int}."
        return False, (proc.stderr or proc.stdout or f"taskkill exit {proc.returncode}").strip()[:200]
    except Exception as exc:
        return False, str(exc)


class ProcessResourceOptimizer:
    """Risk-Gated Autonomous Low-Risk + Human-in-the-Loop Medium/High/Very-High Process Optimizer."""

    def __init__(self, state_file: Optional[Path] = None) -> None:
        self._state_file = Path(state_file) if state_file else PROCESS_OPT_STATE_FILE
        self._lock = threading.RLock()

    def _load_state(self) -> Dict[str, Any]:
        self._state_file.parent.mkdir(parents=True, exist_ok=True)
        raw = read_encrypted_json_file(self._state_file)
        if not isinstance(raw, dict):
            raw = {}
        pol = dict(DEFAULT_PROCESS_POLICY)
        if isinstance(raw.get("policy"), dict):
            pol.update(raw["policy"])
        # Hard invariant: Medium, High & Very High ALWAYS require human approval
        pol["require_approval_medium_plus"] = True
        return {
            "policy": pol,
            "trusted_names": list(raw.get("trusted_names") or []),
            "snoozed_until": dict(raw.get("snoozed_until") or {}),
            "paused_pids": dict(raw.get("paused_pids") or {}),
            "throttled_pids": dict(raw.get("throttled_pids") or {}),
            "action_history": list(raw.get("action_history") or []),
            "total_auto_low_risk_runs": int(raw.get("total_auto_low_risk_runs") or 0),
            "total_ram_trimmed_mb": float(raw.get("total_ram_trimmed_mb") or 0.0),
        }

    def _save_state(self, st: Dict[str, Any]) -> bool:
        self._state_file.parent.mkdir(parents=True, exist_ok=True)
        st["action_history"] = list(st.get("action_history") or [])[:60]
        return bool(write_encrypted_json_file(self._state_file, st))

    def get_policy(self) -> Dict[str, Any]:
        with self._lock:
            return dict(self._load_state()["policy"])

    def update_policy(self, patch: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            st = self._load_state()
            pol = st["policy"]
            if "ram_warn_pct" in patch:
                pol["ram_warn_pct"] = max(45.0, min(95.0, float(patch["ram_warn_pct"])))
            if "ram_alert_pct" in patch:
                pol["ram_alert_pct"] = max(55.0, min(98.0, float(patch["ram_alert_pct"])))
            if "cpu_warn_pct" in patch:
                pol["cpu_warn_pct"] = max(35.0, min(95.0, float(patch["cpu_warn_pct"])))
            if "cpu_alert_pct" in patch:
                pol["cpu_alert_pct"] = max(50.0, min(99.0, float(patch["cpu_alert_pct"])))
            if "process_ram_threshold_mb" in patch:
                pol["process_ram_threshold_mb"] = max(80.0, min(8192.0, float(patch["process_ram_threshold_mb"])))
            if "process_cpu_sec_threshold" in patch:
                pol["process_cpu_sec_threshold"] = max(20.0, min(10000.0, float(patch["process_cpu_sec_threshold"])))
            if "auto_optimize_low_risk" in patch:
                pol["auto_optimize_low_risk"] = bool(patch["auto_optimize_low_risk"])
            # Enforced safety invariant
            pol["require_approval_medium_plus"] = True
            st["policy"] = pol
            self._save_state(st)
            return dict(pol)

    # ------------------------------------------------------------------
    # Live Process & System Resource Scanner
    # ------------------------------------------------------------------
    def _collect_system_vitals(self) -> Dict[str, float]:
        ram_pct = 0.0
        ram_used_gb = 0.0
        ram_total_gb = 0.0
        cpu_pct = 0.0
        try:
            from fleet.core.optimizer import get_memory_status
            mem = get_memory_status()
            ram_pct = float(mem.get("percent_used", 0.0))
            ram_used_gb = float(mem.get("used_gb", 0.0))
            ram_total_gb = float(mem.get("total_gb", 0.0))
        except Exception:
            pass
        try:
            from fleet.core.observability_brain import observability_brain
            v = observability_brain.check_system_idle_for_analysis()
            cpu_pct = float(v.get("cpu_pct", 0.0))
            if ram_pct <= 0 and float(v.get("ram_pct", 0.0)) > 0:
                ram_pct = float(v.get("ram_pct", 0.0))
        except Exception:
            pass
        return {
            "cpu_pct": round(cpu_pct, 1),
            "ram_pct": round(ram_pct, 1),
            "ram_used_gb": round(ram_used_gb, 2),
            "ram_total_gb": round(ram_total_gb, 2),
        }

    def scan_running_processes(self, limit: int = 45) -> List[Dict[str, Any]]:
        """
        Collects top running Windows processes by RAM & CPU using pure native Win32 ctypes
        (CreateToolhelp32Snapshot + GetProcessMemoryInfo + GetProcessTimes + GetPriorityClass).
        Spawns ZERO child processes and completes in ~20ms!
        """
        if sys.platform != "win32":
            return []
        from ctypes import wintypes

        TH32CS_SNAPPROCESS = 0x00000002
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        PROCESS_VM_READ = 0x0010

        class PROCESSENTRY32W(ctypes.Structure):
            _fields_ = [
                ("dwSize", wintypes.DWORD),
                ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", wintypes.LONG),
                ("dwFlags", wintypes.DWORD),
                ("szExeFile", wintypes.WCHAR * 260),
            ]

        class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        class FILETIME(ctypes.Structure):
            _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]

        prio_names = {
            0x00000040: "Idle",
            0x00004000: "BelowNormal",
            0x00000020: "Normal",
            0x00008000: "AboveNormal",
            0x00000080: "High",
            0x00000100: "RealTime",
        }

        raw_rows: List[Dict[str, Any]] = []
        try:
            k32 = ctypes.windll.kernel32
            psapi = ctypes.windll.psapi
            h_snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
            if h_snap == wintypes.HANDLE(-1).value or not h_snap:
                return []
            try:
                pe = PROCESSENTRY32W()
                pe.dwSize = ctypes.sizeof(PROCESSENTRY32W)
                has_proc = bool(k32.Process32FirstW(h_snap, ctypes.byref(pe)))
                while has_proc:
                    pid = int(pe.th32ProcessID)
                    exe_name = str(pe.szExeFile or "").strip()
                    if pid > 4 and exe_name:
                        h_proc = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION | PROCESS_VM_READ, False, pid)
                        if not h_proc:
                            h_proc = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
                        if h_proc:
                            try:
                                pmc = PROCESS_MEMORY_COUNTERS()
                                pmc.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS)
                                ram_mb = 0.0
                                if psapi.GetProcessMemoryInfo(h_proc, ctypes.byref(pmc), pmc.cb):
                                    ram_mb = round(pmc.WorkingSetSize / (1024.0 * 1024.0), 1)
                                ft_create, ft_exit, ft_kern, ft_user = FILETIME(), FILETIME(), FILETIME(), FILETIME()
                                cpu_sec = 0.0
                                if k32.GetProcessTimes(h_proc, ctypes.byref(ft_create), ctypes.byref(ft_exit), ctypes.byref(ft_kern), ctypes.byref(ft_user)):
                                    k_100ns = (ft_kern.dwHighDateTime << 32) | ft_kern.dwLowDateTime
                                    u_100ns = (ft_user.dwHighDateTime << 32) | ft_user.dwLowDateTime
                                    cpu_sec = round((k_100ns + u_100ns) / 1e7, 1)
                                p_cls = int(k32.GetPriorityClass(h_proc) or 0x00000020)
                                prio = prio_names.get(p_cls, "Normal")
                                if ram_mb >= 25.0 or cpu_sec >= 30.0:
                                    raw_rows.append({
                                        "pid": pid,
                                        "name": exe_name.removesuffix(".exe").removesuffix(".EXE"),
                                        "ram_mb": ram_mb,
                                        "cpu_sec": cpu_sec,
                                        "priority": prio,
                                    })
                            finally:
                                k32.CloseHandle(h_proc)
                    has_proc = bool(k32.Process32NextW(h_snap, ctypes.byref(pe)))
            finally:
                k32.CloseHandle(h_snap)
        except Exception as exc:
            logger.debug("Win32 process scan note: %s", exc)
            return []

        raw_rows.sort(key=lambda x: (-x["ram_mb"], -x["cpu_sec"]))
        raw_rows = raw_rows[: max(10, min(80, int(limit)))]

        st = self._load_state()
        trusted_set = {str(x).lower() for x in (st.get("trusted_names") or [])}
        snoozed_map = dict(st.get("snoozed_until") or {})
        paused_map = dict(st.get("paused_pids") or {})
        throttled_map = dict(st.get("throttled_pids") or {})
        now_iso = datetime.now().isoformat()
        self_pids = _get_protected_self_pids()

        out: List[Dict[str, Any]] = []
        for r in raw_rows:
            pid = int(r["pid"])
            name = str(r["name"])
            ram_mb = float(r["ram_mb"])
            cpu_sec = float(r["cpu_sec"])
            prio = str(r["priority"])
            cls = classify_process_risk(
                name=name,
                pid=pid,
                ram_mb=ram_mb,
                cpu_sec=cpu_sec,
                window_title="",
                responding=True,
                protected_pids=self_pids,
            )
            low_nm = name.lower()
            sn_exp = snoozed_map.get(low_nm, "")
            out.append({
                "pid": pid,
                "name": name,
                "ram_mb": ram_mb,
                "cpu_sec": cpu_sec,
                "window_title": "",
                "responding": True,
                "priority": prio,
                "trusted": low_nm in trusted_set,
                "snoozed": bool(sn_exp and sn_exp > now_iso),
                "is_paused": str(pid) in paused_map,
                "is_throttled": str(pid) in throttled_map or prio.lower() == "belownormal",
                **cls,
            })
        return out

    # ------------------------------------------------------------------
    # Autonomous Low-Risk Optimization Sweep (Strictly LOW Risk Only!)
    # ------------------------------------------------------------------
    def run_low_risk_auto_sweep(
        self,
        processes_override: Optional[List[Dict[str, Any]]] = None,
        dry_run: bool = False,
    ) -> Dict[str, Any]:
        """
        Autonomously optimizes ONLY `low` risk background items:
          - Non-destructive RAM working-set trim on idle helpers
          - BelowNormal CPU throttling on heavy background indexers/updaters
          - Terminating orphan crash-handlers
        NEVER touches `medium`, `high`, or `very_high` risk processes!
        """
        procs = processes_override if processes_override is not None else self.scan_running_processes()
        with self._lock:
            st = self._load_state()
            pol = st["policy"]

        applied: List[Dict[str, Any]] = []
        skipped_hitl_count = 0
        total_freed_mb = 0.0

        for p in procs:
            tier = str(p.get("risk_tier") or "medium")
            if tier != "low" or not p.get("auto_eligible"):
                if tier in ("medium", "high") and (
                    float(p.get("ram_mb") or 0.0) >= float(pol["process_ram_threshold_mb"])
                    or float(p.get("cpu_sec") or 0.0) >= float(pol["process_cpu_sec_threshold"])
                ):
                    skipped_hitl_count += 1
                continue
            if p.get("trusted") or p.get("snoozed"):
                continue
            # Only act on low-risk items above 60 MB RAM, high CPU, or crash orphans
            rec = str(p.get("recommended_action") or "trim_ram")
            if rec != "kill" and float(p.get("ram_mb") or 0.0) < 60.0 and float(p.get("cpu_sec") or 0.0) < 60.0:
                continue

            ok = True
            detail = f"[dry-run] Would execute {rec}"
            est_saved = round(float(p.get("ram_mb") or 0.0) * 0.25, 1) if rec == "trim_ram" else float(p.get("ram_mb") or 0.0)
            if not dry_run:
                if rec == "trim_ram":
                    ok, detail = _win32_trim_process_ram(int(p["pid"]))
                elif rec == "lower_priority":
                    ok, detail = _win32_set_priority(int(p["pid"]), below_normal=True)
                    est_saved = 0.0
                elif rec == "kill" and p.get("allow_kill"):
                    ok, detail = _win32_kill_process(int(p["pid"]))
            if ok:
                total_freed_mb = round(total_freed_mb + est_saved, 1)
                rec_entry = {
                    "action_id": "act_" + uuid.uuid4().hex[:10],
                    "at": datetime.now().isoformat(),
                    "mode": "autonomous_low_risk",
                    "pid": int(p["pid"]),
                    "name": p["name"],
                    "risk_tier": "low",
                    "action": rec,
                    "ram_before_mb": float(p.get("ram_mb") or 0.0),
                    "est_reclaimed_mb": est_saved,
                    "detail": detail,
                }
                applied.append(rec_entry)

        if applied and not dry_run:
            with self._lock:
                st = self._load_state()
                st["total_auto_low_risk_runs"] = int(st.get("total_auto_low_risk_runs") or 0) + 1
                st["total_ram_trimmed_mb"] = round(float(st.get("total_ram_trimmed_mb") or 0.0) + total_freed_mb, 1)
                for a in applied:
                    st["action_history"].insert(0, a)
                    if a["action"] == "lower_priority":
                        st["throttled_pids"][str(a["pid"])] = {"name": a["name"], "at": a["at"]}
                self._save_state(st)

        return {
            "status": "ok",
            "dry_run": dry_run,
            "optimized_count": len(applied),
            "est_reclaimed_mb": total_freed_mb,
            "deferred_to_hitl_count": skipped_hitl_count,
            "applied": applied,
            "message": (
                f"Autonomous Low-Risk Sweep optimized {len(applied)} background helper(s) (~{total_freed_mb} MB trimmed); "
                f"{skipped_hitl_count} Medium/High item(s) held for your approval."
            ),
        }

    # ------------------------------------------------------------------
    # Full CPU & Memory Audit + HITL Proposal Board
    # ------------------------------------------------------------------
    def evaluate_resource_audit(
        self,
        processes_override: Optional[List[Dict[str, Any]]] = None,
        vitals_override: Optional[Dict[str, float]] = None,
        run_auto_low_risk: bool = False,
        emit_observability: bool = True,
    ) -> Dict[str, Any]:
        """
        Audits live CPU & Memory pressure across all running processes, optionally runs
        autonomous Low-Risk safe optimization, and builds the Medium/High/Very-High HITL approval board.
        """
        vitals = vitals_override if vitals_override is not None else self._collect_system_vitals()
        procs = processes_override if processes_override is not None else self.scan_running_processes()

        with self._lock:
            st = self._load_state()
            pol = st["policy"]

        cpu_pct = float(vitals.get("cpu_pct", 0.0))
        ram_pct = float(vitals.get("ram_pct", 0.0))
        triggers_fired: List[Dict[str, Any]] = []

        if ram_pct >= float(pol["ram_alert_pct"]):
            triggers_fired.append({
                "code": "ram_alert",
                "severity": "ALERT",
                "title": f"High System RAM Usage ({ram_pct:.1f}% >= {pol['ram_alert_pct']:.0f}%)",
                "detail": "Approve Trim RAM, Pause, or Kill on high-memory Medium/High risk apps below.",
            })
        elif ram_pct >= float(pol["ram_warn_pct"]):
            triggers_fired.append({
                "code": "ram_warn",
                "severity": "WARNING",
                "title": f"Elevated System RAM Usage ({ram_pct:.1f}% >= {pol['ram_warn_pct']:.0f}%)",
                "detail": "Low-risk background helpers can be auto-trimmed; review Medium/High apps below.",
            })

        if cpu_pct >= float(pol["cpu_alert_pct"]):
            triggers_fired.append({
                "code": "cpu_alert",
                "severity": "ALERT",
                "title": f"High System CPU Usage ({cpu_pct:.1f}% >= {pol['cpu_alert_pct']:.0f}%)",
                "detail": "Consider Pausing or Lowering Priority on top CPU-consuming apps below.",
            })
        elif cpu_pct >= float(pol["cpu_warn_pct"]):
            triggers_fired.append({
                "code": "cpu_warn",
                "severity": "WARNING",
                "title": f"Elevated System CPU Usage ({cpu_pct:.1f}% >= {pol['cpu_warn_pct']:.0f}%)",
                "detail": "Review heavy CPU processes below to Pause or set BelowNormal priority.",
            })

        auto_sweep_res: Optional[Dict[str, Any]] = None
        if run_auto_low_risk and pol.get("auto_optimize_low_risk", True):
            auto_sweep_res = self.run_low_risk_auto_sweep(processes_override=procs, dry_run=False)

        # Build tiered boards
        low_candidates: List[Dict[str, Any]] = []
        hitl_proposals: List[Dict[str, Any]] = []
        very_high_shielded: List[Dict[str, Any]] = []

        ram_thresh = float(pol["process_ram_threshold_mb"])
        cpu_thresh = float(pol["process_cpu_sec_threshold"])

        for p in procs:
            tier = p["risk_tier"]
            if tier == "very_high":
                if float(p["ram_mb"]) >= ram_thresh or float(p["cpu_sec"]) >= cpu_thresh:
                    very_high_shielded.append(p)
                continue
            if p.get("trusted") or p.get("snoozed"):
                continue
            if tier == "low":
                if float(p["ram_mb"]) >= 60.0 or float(p["cpu_sec"]) >= 60.0 or p.get("recommended_action") == "kill":
                    low_candidates.append(p)
            else:
                # Medium & High: ALWAYS require Human-in-the-Loop approval!
                if float(p["ram_mb"]) >= ram_thresh or float(p["cpu_sec"]) >= cpu_thresh or not p.get("responding", True):
                    hitl_proposals.append(p)

        # Prune dead PIDs from paused/throttled maps
        live_pids = {str(p["pid"]) for p in procs}
        with self._lock:
            st = self._load_state()
            paused_list = [
                {"pid": int(k), **v}
                for k, v in (st.get("paused_pids") or {}).items()
                if (not live_pids or k in live_pids)
            ]
            throttled_list = [
                {"pid": int(k), **v}
                for k, v in (st.get("throttled_pids") or {}).items()
                if (not live_pids or k in live_pids)
            ]
            history = list(st.get("action_history") or [])[:20]
            auto_runs = int(st.get("total_auto_low_risk_runs") or 0)
            total_trimmed = float(st.get("total_ram_trimmed_mb") or 0.0)

        if emit_observability:
            try:
                from fleet.core.observability_brain import observability_brain
                for tr in triggers_fired:
                    if tr["severity"] in ("ALERT", "WARNING"):
                        observability_brain.record_fleet_event(
                            feature_id="pc_optimizer",
                            agent_id="process_optimizer",
                            event_type="threshold_breach",
                            severity=tr["severity"],
                            title=tr["title"],
                            message=tr["detail"],
                        )
            except Exception:
                pass

        return {
            "status": "ok",
            "audited_at": datetime.now().isoformat(),
            "vitals": vitals,
            "policy": pol,
            "summary": {
                "scanned_processes": len(procs),
                "low_risk_auto_candidates": len(low_candidates),
                "hitl_medium_count": sum(1 for x in hitl_proposals if x["risk_tier"] == "medium"),
                "hitl_high_count": sum(1 for x in hitl_proposals if x["risk_tier"] == "high"),
                "very_high_shielded_count": len(very_high_shielded),
                "paused_count": len(paused_list),
                "throttled_count": len(throttled_list),
                "total_auto_low_risk_runs": auto_runs,
                "total_ram_trimmed_mb": total_trimmed,
            },
            "triggers_fired": triggers_fired,
            "auto_sweep": auto_sweep_res,
            "low_risk_candidates": low_candidates[:15],
            "hitl_proposals": hitl_proposals[:20],
            "very_high_shielded": very_high_shielded[:10],
            "paused_processes": paused_list,
            "throttled_processes": throttled_list,
            "action_history": history,
        }

    # ------------------------------------------------------------------
    # Explicit Human-in-the-Loop Process Actions
    # ------------------------------------------------------------------
    def execute_process_action(
        self,
        pid: int,
        name: str,
        action: str,
        risk_tier: str = "medium",
        ram_mb: float = 0.0,
        snooze_days: int = 1,
        dry_run: bool = False,
    ) -> Dict[str, Any]:
        """Executes ONE explicit human-approved action on a running process (with hard Very-High shield)."""
        act = str(action or "").strip().lower()
        if act not in ("trim_ram", "lower_priority", "restore_priority", "pause", "resume", "kill", "trust", "snooze"):
            return {"status": "error", "message": f"Unsupported process action '{act}'."}

        pid_int = int(pid)
        clean_name = str(name or f"PID-{pid_int}").strip()
        low_nm = clean_name.lower().removesuffix(".exe")

        # Hard re-check Very High Risk shield regardless of client-supplied risk_tier
        is_very_high = (
            pid_int in _get_protected_self_pids()
            or pid_int <= 4
            or low_nm in _VERY_HIGH_RISK_NAMES
            or str(risk_tier).lower() == "very_high"
        )
        if is_very_high and act in ("kill", "pause"):
            return {
                "status": "error",
                "message": f"Blocked: '{clean_name}' (PID {pid_int}) is VERY HIGH RISK (OS/Security/AFCC core) and cannot be killed or paused.",
            }

        if act == "trust":
            with self._lock:
                st = self._load_state()
                if low_nm not in [x.lower() for x in st["trusted_names"]]:
                    st["trusted_names"].append(low_nm)
                st["snoozed_until"].pop(low_nm, None)
                self._save_state(st)
            return {"status": "ok", "action": "trust", "message": f"Trusted '{clean_name}' — excluded from future CPU/RAM alerts."}

        if act == "snooze":
            until_iso = (datetime.now() + timedelta(days=max(1, min(30, int(snooze_days))))).isoformat()
            with self._lock:
                st = self._load_state()
                st["snoozed_until"][low_nm] = until_iso
                self._save_state(st)
            return {"status": "ok", "action": "snooze", "message": f"Snoozed alerts for '{clean_name}' for {snooze_days} day(s)."}

        ok = True
        detail = f"[dry-run] Would execute {act} on {clean_name} (PID {pid_int})."
        if not dry_run:
            if act == "trim_ram":
                ok, detail = _win32_trim_process_ram(pid_int)
            elif act == "lower_priority":
                ok, detail = _win32_set_priority(pid_int, below_normal=True)
            elif act == "restore_priority":
                ok, detail = _win32_set_priority(pid_int, below_normal=False)
            elif act == "pause":
                ok, detail = _win32_suspend_or_resume(pid_int, suspend=True)
            elif act == "resume":
                ok, detail = _win32_suspend_or_resume(pid_int, suspend=False)
            elif act == "kill":
                ok, detail = _win32_kill_process(pid_int)

        if not ok:
            return {"status": "error", "message": f"{act} failed for {clean_name} (PID {pid_int}): {detail}"}

        rec = {
            "action_id": "act_" + uuid.uuid4().hex[:10],
            "at": datetime.now().isoformat(),
            "mode": "human_approved",
            "pid": pid_int,
            "name": clean_name,
            "risk_tier": "very_high" if is_very_high else str(risk_tier or "medium").lower(),
            "action": act,
            "ram_before_mb": round(float(ram_mb or 0.0), 1),
            "detail": detail,
            "dry_run": dry_run,
        }
        with self._lock:
            st = self._load_state()
            st["action_history"].insert(0, rec)
            if act == "pause":
                st["paused_pids"][str(pid_int)] = {"name": clean_name, "at": rec["at"], "ram_mb": rec["ram_before_mb"]}
            elif act in ("resume", "kill"):
                st["paused_pids"].pop(str(pid_int), None)
                if act == "kill":
                    st["throttled_pids"].pop(str(pid_int), None)
            elif act == "lower_priority":
                st["throttled_pids"][str(pid_int)] = {"name": clean_name, "at": rec["at"], "ram_mb": rec["ram_before_mb"]}
            elif act == "restore_priority":
                st["throttled_pids"].pop(str(pid_int), None)
            self._save_state(st)

        return {
            "status": "ok",
            "action": act,
            "pid": pid_int,
            "name": clean_name,
            "record": rec,
            "message": f"{clean_name} (PID {pid_int}): {detail}",
        }


process_optimizer = ProcessResourceOptimizer()
