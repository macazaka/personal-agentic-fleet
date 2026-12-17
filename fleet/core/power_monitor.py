"""
Power Input, Charger Adequacy & Firmware CPU Throttling Monitor for Personal Agentic Fleet (AFCC).

Detects whether laptop slowness is caused by insufficient power input, an undersized/failing
charger, a depleted/dead battery unable to buffer peak AC current bursts, Battery Saver mode,
or BIOS/firmware CPU clock capping (Windows Event ID 37: Microsoft-Windows-Kernel-Processor-Power).

100% local, zero external packages, $0.00 / 0 LLM tokens.
"""

from __future__ import annotations

import ctypes
from datetime import datetime
import json
import logging
import os
import re
import subprocess
import sys
import threading
import time
from typing import Any, Dict, List, Optional

logger = logging.getLogger("fleet.core.power_monitor")

_POWER_PLAN_GUIDS: Dict[str, str] = {
    "balanced": "381b4222-f694-41f0-9685-ff5bb260df2e",
    "high_performance": "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c",
    "power_saver": "a1841308-3541-4fab-bc81-f71556f20b4a",
}


class _SYSTEM_POWER_STATUS(ctypes.Structure):
    _fields_ = [
        ("ACLineStatus", ctypes.c_ubyte),
        ("BatteryFlag", ctypes.c_ubyte),
        ("BatteryLifePercent", ctypes.c_ubyte),
        ("SystemStatusFlag", ctypes.c_ubyte),
        ("BatteryLifeTime", ctypes.c_ulong),
        ("BatteryFullLifeTime", ctypes.c_ulong),
    ]


def _hidden_subprocess_kwargs() -> Dict[str, Any]:
    kwargs: Dict[str, Any] = {}
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    return kwargs


def read_win32_power_status() -> Dict[str, Any]:
    """Ultra-fast (<1ms) Win32 GetSystemPowerStatus snapshot."""
    if sys.platform != "win32":
        return {
            "ac_online": True,
            "battery_pct": 100,
            "battery_saver_on": False,
            "has_battery": False,
            "charging_flag": False,
        }
    try:
        sps = _SYSTEM_POWER_STATUS()
        ok = bool(ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(sps)))
        if not ok:
            return {"ac_online": True, "battery_pct": 100, "battery_saver_on": False, "has_battery": False, "charging_flag": False}
        ac_online = sps.ACLineStatus == 1
        pct = int(sps.BatteryLifePercent)
        has_bat = (sps.BatteryFlag != 128) and (pct <= 100)
        return {
            "ac_online": ac_online,
            "battery_pct": pct if pct <= 100 else -1,
            "battery_saver_on": sps.SystemStatusFlag == 1,
            "has_battery": has_bat,
            "charging_flag": bool(sps.BatteryFlag & 8),
        }
    except Exception:
        return {"ac_online": True, "battery_pct": 100, "battery_saver_on": False, "has_battery": False, "charging_flag": False}


def evaluate_power_diagnostics_from_signals(
    win32_power: Dict[str, Any],
    cpu_info: Dict[str, Any],
    bat_wmi: Dict[str, Any],
    power_plan_raw: str,
    event37_list: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Pure deterministic classifier turning raw OS/WMI/EventLog signals into a clear
    root-cause verdict explaining whether laptop slowness is caused by insufficient power input.
    """
    ac_online = bool(bat_wmi.get("PowerOnline", win32_power.get("ac_online", True)))
    has_battery = bool(win32_power.get("has_battery", True))
    bat_pct = int(win32_power.get("battery_pct", -1))
    if bat_pct < 0 and bat_wmi.get("EstimatedChargeRemaining") is not None:
        bat_pct = int(bat_wmi["EstimatedChargeRemaining"])
    battery_saver = bool(win32_power.get("battery_saver_on", False))

    charging = bool(bat_wmi.get("Charging", win32_power.get("charging_flag", False)))
    discharging = bool(bat_wmi.get("Discharging", not ac_online))
    charge_rate_mw = int(bat_wmi.get("ChargeRate") or 0)
    discharge_rate_mw = int(bat_wmi.get("DischargeRate") or 0)
    # Guard against unsigned 0xFFFFFFFF sentinel values from some ACPI BIOSes
    if charge_rate_mw > 300_000:
        charge_rate_mw = 0
    if discharge_rate_mw > 300_000:
        discharge_rate_mw = 0
    charge_rate_w = round(charge_rate_mw / 1000.0, 2)
    discharge_rate_w = round(discharge_rate_mw / 1000.0, 2)
    voltage_mv = int(bat_wmi.get("Voltage") or 0)
    voltage_v = round(voltage_mv / 1000.0, 2) if voltage_mv > 0 else 0.0
    remaining_mwh = int(bat_wmi.get("RemainingCapacity") or 0)

    cpu_name = str(cpu_info.get("Name") or "CPU").strip()
    cur_mhz = int(cpu_info.get("CurrentClockSpeed") or 0)
    max_mhz = int(cpu_info.get("MaxClockSpeed") or 0)
    cpu_load = int(cpu_info.get("LoadPercentage") or 0)
    clock_ratio_pct = round((cur_mhz / max_mhz) * 100.0, 1) if (cur_mhz > 0 and max_mhz > 0) else 100.0
    clock_throttle_pct = round(max(0.0, 100.0 - clock_ratio_pct), 1)

    plan_str = str(power_plan_raw or "").strip()
    m_plan = re.search(r"\(([^)]+)\)", plan_str)
    plan_name = m_plan.group(1).strip() if m_plan else (plan_str or "Balanced")
    plan_low = plan_name.lower()

    ev37_count = len(event37_list)

    findings: List[Dict[str, Any]] = []
    recommendations: List[str] = []
    insufficient_power_detected = False
    severity_rank = 0  # 0=HEALTHY, 1=WARNING, 2=CRITICAL

    # 1. Undersized / Failing Charger: Plugged in (AC Online) YET Battery is actively draining!
    if ac_online and discharging and discharge_rate_mw > 500:
        insufficient_power_detected = True
        severity_rank = max(severity_rank, 2)
        findings.append({
            "code": "ac_net_discharge",
            "severity": "CRITICAL",
            "title": f"Insufficient Charger Wattage — Battery Draining on AC (-{discharge_rate_w} W)",
            "detail": (
                f"Your charger is plugged in, but the laptop is drawing {discharge_rate_w} W FROM the battery "
                "because the AC adapter cannot supply enough power for the current load."
            ),
        })
        recommendations.append("Switch to the laptop's original higher-wattage OEM power adapter (or higher-wattage USB-C PD brick/cable rated >= 65W).")

    # 2. Depleted / Dead Battery on AC unable to buffer peak current bursts (triggers BIOS power-capping)
    if ac_online and has_battery and 0 <= bat_pct <= 5 and charge_rate_mw < 500:
        insufficient_power_detected = True
        severity_rank = max(severity_rank, 2 if ev37_count > 0 else 1)
        findings.append({
            "code": "depleted_battery_no_buffer",
            "severity": "CRITICAL" if ev37_count > 0 else "WARNING",
            "title": f"Battery at {bat_pct}% with Near-Zero Charge Input ({charge_rate_w} W / {charge_rate_mw} mW)",
            "detail": (
                "While plugged into AC, the battery is at 0–5% with virtually no charge intake. "
                "Many laptop BIOS/EC controllers throttle CPU power when the battery cannot buffer peak current spikes "
                "or when the AC adapter pin/ID resistor isn't delivering full wattage."
            ),
        })
        recommendations.append("Check your AC charger barrel/USB-C connector & try a known-good OEM charger; if the battery stays stuck at 0%, replacing the worn battery often removes BIOS power-capping.")

    # 3. Windows Firmware CPU-Speed Throttling (Event ID 37)
    if ev37_count > 0:
        insufficient_power_detected = True
        severity_rank = max(severity_rank, 2 if (clock_ratio_pct < 70.0 or (ac_online and bat_pct <= 5)) else 1)
        findings.append({
            "code": "firmware_event_37_throttling",
            "severity": "ALERT" if severity_rank >= 2 else "WARNING",
            "title": f"Windows Firmware Power Throttling Detected ({ev37_count} Event ID 37 alert(s) in last 24h)",
            "detail": (
                "Windows logged 'Kernel-Processor-Power Event 37' (processor speed limited by system firmware). "
                "This is the #1 Windows signal for power-adapter wattage limits, BD-PROCHOT, or thermal-power throttling."
            ),
        })
        recommendations.append("Verify BIOS/AC adapter wattage recognition (check if charger is loose or undersized) and clean laptop vents so firmware stops clamping CPU clocks.")

    # 4. Severe CPU Clock Lock Under Load (classic 0.40–0.80 GHz power-starvation symptom)
    if cur_mhz > 0 and max_mhz > 0 and clock_ratio_pct < 65.0 and cpu_load >= 35:
        insufficient_power_detected = True
        severity_rank = max(severity_rank, 2)
        findings.append({
            "code": "severe_cpu_clock_cap",
            "severity": "CRITICAL",
            "title": f"Severe CPU Clock Throttling: {cur_mhz} MHz / {max_mhz} MHz ({clock_ratio_pct}% of max at {cpu_load}% load)",
            "detail": (
                "The CPU is running far below its rated clock while under active load — a classic signature of "
                "insufficient AC wattage, BD-PROCHOT, or aggressive power-saver throttling."
            ),
        })
        recommendations.append("Unplug and reseat the AC adapter (or test a higher-wattage charger) and switch the Windows Power Plan from Power Saver to Balanced/High Performance.")
    elif cur_mhz > 0 and max_mhz > 0 and clock_ratio_pct < 82.0 and cpu_load >= 50:
        severity_rank = max(severity_rank, 1)
        findings.append({
            "code": "moderate_cpu_clock_cap",
            "severity": "WARNING",
            "title": f"CPU Clock Capped at {cur_mhz} / {max_mhz} MHz ({clock_ratio_pct}%) Under {cpu_load}% Load",
            "detail": "CPU frequency is slightly below rated maximum during heavy load.",
        })

    # 5. Battery Saver / Unplugged Low Battery / Power Saver Plan
    if battery_saver or "power saver" in plan_low:
        severity_rank = max(severity_rank, 1)
        findings.append({
            "code": "power_saver_active",
            "severity": "WARNING",
            "title": f"Power Saving Throttling Active (Plan: {plan_name}, Battery Saver: {'ON' if battery_saver else 'OFF'})",
            "detail": "Windows Power Saver caps maximum processor state and throttles background responsiveness.",
        })
        recommendations.append("Switch Power Plan to 'Balanced' or 'High Performance' when plugged into AC.")

    if (not ac_online) and has_battery and 0 <= bat_pct <= 25:
        insufficient_power_detected = True
        severity_rank = max(severity_rank, 1)
        findings.append({
            "code": "unplugged_low_battery",
            "severity": "WARNING",
            "title": f"Running on Low Battery ({bat_pct}%, Unplugged)",
            "detail": "Windows reduces CPU boost clocks aggressively below 25% battery to preserve runtime.",
        })
        recommendations.append("Plug in AC power to restore full CPU performance.")

    if severity_rank >= 2:
        verdict = "POWER_THROTTLING_LIKELY_CAUSE"
        verdict_label = "⚠️ Yes — Insufficient Power / Firmware Throttling Is Limiting Performance"
    elif severity_rank == 1:
        verdict = "POWER_CONSTRAINED_WARNING"
        verdict_label = "🟡 Power Constraint Detected — Contributing to Slowness"
    else:
        verdict = "POWER_HEALTHY"
        verdict_label = "✅ Power Input Healthy — Slowness Is Not Caused by Power Throttling"

    if not recommendations:
        recommendations.append("Power delivery and CPU clock scaling look healthy; focus on Startup Apps or CPU/RAM Process Optimizer if slowness persists.")

    return {
        "status": "ok",
        "checked_at": datetime.now().isoformat(),
        "verdict": verdict,
        "verdict_label": verdict_label,
        "insufficient_power_detected": insufficient_power_detected,
        "power_source": {
            "ac_online": ac_online,
            "has_battery": has_battery,
            "battery_pct": bat_pct,
            "charging": charging,
            "discharging": discharging,
            "charge_rate_w": charge_rate_w,
            "charge_rate_mw": charge_rate_mw,
            "discharge_rate_w": discharge_rate_w,
            "discharge_rate_mw": discharge_rate_mw,
            "remaining_mwh": remaining_mwh,
            "voltage_v": voltage_v,
            "battery_saver_on": battery_saver,
            "active_power_plan": plan_name,
        },
        "cpu_clock": {
            "name": cpu_name,
            "current_mhz": cur_mhz,
            "max_mhz": max_mhz,
            "clock_ratio_pct": clock_ratio_pct,
            "clock_throttle_pct": clock_throttle_pct,
            "load_pct": cpu_load,
        },
        "firmware_throttling": {
            "event_37_count_24h": ev37_count,
            "recent_events": event37_list[:5],
        },
        "findings": findings,
        "recommendations": recommendations,
    }


class PowerDiagnosticsMonitor:
    """Cached Windows Power Input & CPU Throttling Monitor with Observability integration."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._cached: Optional[Dict[str, Any]] = None
        self._cached_at: float = 0.0

    def _collect_wmi_and_event37(self) -> tuple[Dict[str, Any], Dict[str, Any], str, List[Dict[str, Any]]]:
        if sys.platform != "win32":
            return {}, {}, "Balanced", []
        ps_script = (
            "$ErrorActionPreference='SilentlyContinue';"
            "$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1 Name,CurrentClockSpeed,MaxClockSpeed,LoadPercentage;"
            "$bat = Get-CimInstance -Namespace root\\wmi -ClassName BatteryStatus | Select-Object -First 1 PowerOnline,Charging,Discharging,ChargeRate,DischargeRate,RemainingCapacity,Voltage;"
            "$wbat = Get-CimInstance Win32_Battery | Select-Object -First 1 EstimatedChargeRemaining;"
            "if ($bat -and $wbat) { $bat | Add-Member -NotePropertyName EstimatedChargeRemaining -NotePropertyValue $wbat.EstimatedChargeRemaining -Force };"
            "$since = (Get-Date).AddHours(-24);"
            "$ev37 = Get-WinEvent -FilterHashtable @{LogName='System'; ProviderName='Microsoft-Windows-Kernel-Processor-Power'; ID=37; StartTime=$since} -MaxEvents 10;"
            "$evs = @();"
            "foreach ($e in $ev37) { $evs += [PSCustomObject]@{ Time=$e.TimeCreated.ToString('o'); Message=($e.Message -replace '\\s+',' ').Substring(0, [Math]::Min(180, ($e.Message -replace '\\s+',' ').Length)) } };"
            "$plan = (powercfg /getactivescheme) -join ' ';"
            "[PSCustomObject]@{ Cpu=$cpu; Bat=$bat; Plan=$plan; Ev37=$evs } | ConvertTo-Json -Compress -Depth 3"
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
                return {}, {}, "Balanced", []
            data = json.loads(raw)
            cpu_obj = data.get("Cpu") if isinstance(data.get("Cpu"), dict) else {}
            bat_obj = data.get("Bat") if isinstance(data.get("Bat"), dict) else {}
            plan_s = str(data.get("Plan") or "Balanced")
            ev_raw = data.get("Ev37") or []
            if isinstance(ev_raw, dict):
                ev_raw = [ev_raw]
            events_out = [
                {"at": str(e.get("Time") or ""), "message": str(e.get("Message") or "CPU speed limited by system firmware.")}
                for e in ev_raw
                if isinstance(e, dict)
            ]
            return cpu_obj, bat_obj, plan_s, events_out
        except Exception as exc:
            logger.debug("Power WMI telemetry note: %s", exc)
            return {}, {}, "Balanced", []

    def get_power_diagnostics(self, force_refresh: bool = False, emit_observability: bool = True) -> Dict[str, Any]:
        """Collects & classifies live power input, charger adequacy, battery state & firmware throttling."""
        with self._lock:
            if not force_refresh and self._cached and (time.time() - self._cached_at) < 30.0:
                return dict(self._cached)

        w32 = read_win32_power_status()
        cpu_obj, bat_obj, plan_s, ev37 = self._collect_wmi_and_event37()
        diag = evaluate_power_diagnostics_from_signals(w32, cpu_obj, bat_obj, plan_s, ev37)

        if emit_observability:
            try:
                from fleet.core.observability_brain import observability_brain

                observability_brain.record_metric(
                    "pc_optimizer",
                    "power_throttling_events_24h",
                    float(diag["firmware_throttling"]["event_37_count_24h"]),
                    "lead",
                    "events",
                )
                observability_brain.record_metric(
                    "pc_optimizer",
                    "cpu_effective_clock_pct",
                    float(diag["cpu_clock"]["clock_ratio_pct"]),
                    "lag",
                    "%",
                )
                if diag["insufficient_power_detected"] and diag["findings"]:
                    top_f = diag["findings"][0]
                    observability_brain.record_fleet_event(
                        feature_id="pc_optimizer",
                        agent_id="power_monitor",
                        event_type="threshold_breach",
                        severity="ALERT" if top_f["severity"] in ("CRITICAL", "ALERT") else "WARNING",
                        title=top_f["title"],
                        message=top_f["detail"],
                        metric_key="power_throttling_events_24h",
                        metric_value=float(diag["firmware_throttling"]["event_37_count_24h"]),
                    )
            except Exception:
                pass

        with self._lock:
            self._cached = diag
            self._cached_at = time.time()
        return dict(diag)

    def switch_power_plan(self, plan_key: str) -> Dict[str, Any]:
        """Explicit HITL action to switch the active Windows Power Plan via `powercfg /setactive`."""
        clean = str(plan_key or "").strip().lower()
        guid = _POWER_PLAN_GUIDS.get(clean)
        if not guid:
            return {"status": "error", "message": f"Unknown power plan '{plan_key}'. Choose: balanced, high_performance, power_saver."}
        if sys.platform != "win32":
            return {"status": "error", "message": "Windows powercfg is only available on Windows."}
        try:
            proc = subprocess.run(
                ["powercfg", "/setactive", guid],
                capture_output=True,
                text=True,
                timeout=6,
                check=False,
                **_hidden_subprocess_kwargs(),
            )
            if proc.returncode != 0:
                return {"status": "error", "message": (proc.stderr or proc.stdout or "powercfg /setactive failed").strip()[:200]}
            with self._lock:
                self._cached = None
            return {
                "status": "ok",
                "plan": clean,
                "guid": guid,
                "message": f"Switched Windows Power Plan to {clean.replace('_', ' ').title()}.",
            }
        except Exception as exc:
            return {"status": "error", "message": str(exc)}


power_monitor = PowerDiagnosticsMonitor()
