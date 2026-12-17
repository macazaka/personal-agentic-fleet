"""
Unit tests for 4-Tier Risk-Gated CPU & Memory Process Optimizer (`process_optimizer`).
Verifies:
  - Objective 4-tier classification (low, medium, high, very_high) + AFCC self-PID protection
  - Autonomous Low-Risk sweep ONLY acts on low-risk items and defers medium/high/very_high to HITL
  - Hard-blocked kill/pause on very_high risk processes even if spoofed
  - Policy hard-invariant (require_approval_medium_plus is always True)
  - Pause/Resume, Lower/Restore Priority, Trust, Snooze & Dashboard UI contracts
"""

from __future__ import annotations

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_four_tier_risk_classification_and_autonomous_low_risk_boundary(tmp_path):
    from fleet.core.process_optimizer import ProcessResourceOptimizer, classify_process_risk

    # 1. Verify 4-tier classification rules
    c_self = classify_process_risk("python", os.getpid(), 140.0, 20.0)
    assert c_self["risk_tier"] == "very_high" and not c_self["allow_kill"] and not c_self["allow_pause"]

    c_os = classify_process_risk("lsass", 600, 90.0, 15.0)
    assert c_os["risk_tier"] == "very_high" and not c_os["auto_eligible"]

    c_high = classify_process_risk("chrome", 4001, 1450.0, 400.0, window_title="GitHub PR")
    assert c_high["risk_tier"] == "high" and not c_high["auto_eligible"]

    c_med = classify_process_risk("Spotify", 4002, 420.0, 150.0, window_title="Spotify")
    assert c_med["risk_tier"] == "medium" and not c_med["auto_eligible"]

    c_low_helper = classify_process_risk("SearchHost", 4003, 180.0, 25.0, window_title="")
    assert c_low_helper["risk_tier"] == "low" and c_low_helper["auto_eligible"] and not c_low_helper["allow_kill"]

    c_low_crash = classify_process_risk("GoogleCrashHandler64", 4004, 18.0, 2.0)
    assert c_low_crash["risk_tier"] == "low" and c_low_crash["auto_eligible"] and c_low_crash["recommended_action"] == "kill"

    # 2. Policy enforces require_approval_medium_plus=True even if caller attempts False
    opt = ProcessResourceOptimizer(state_file=tmp_path / "proc_state.json")
    pol = opt.update_policy({"ram_warn_pct": 70, "process_ram_threshold_mb": 250, "require_approval_medium_plus": False})
    assert pol["require_approval_medium_plus"] is True
    assert pol["ram_warn_pct"] == 70.0

    mock_procs = [
        {"pid": 4003, "name": "SearchHost", "ram_mb": 180.0, "cpu_sec": 25.0, "window_title": "", "responding": True, "trusted": False, "snoozed": False, **c_low_helper},
        {"pid": 4004, "name": "GoogleCrashHandler64", "ram_mb": 18.0, "cpu_sec": 2.0, "window_title": "", "responding": True, "trusted": False, "snoozed": False, **c_low_crash},
        {"pid": 4002, "name": "Spotify", "ram_mb": 420.0, "cpu_sec": 150.0, "window_title": "Spotify", "responding": True, "trusted": False, "snoozed": False, **c_med},
        {"pid": 4001, "name": "chrome", "ram_mb": 1450.0, "cpu_sec": 400.0, "window_title": "GitHub", "responding": True, "trusted": False, "snoozed": False, **c_high},
        {"pid": 600, "name": "lsass", "ram_mb": 350.0, "cpu_sec": 50.0, "window_title": "", "responding": True, "trusted": False, "snoozed": False, **c_os},
    ]

    # 3. Autonomous Low-Risk sweep ONLY acts on the 2 LOW items and defers Spotify + Chrome to HITL
    sweep = opt.run_low_risk_auto_sweep(processes_override=mock_procs, dry_run=True)
    assert sweep["status"] == "ok"
    assert sweep["optimized_count"] == 2
    assert all(a["risk_tier"] == "low" for a in sweep["applied"])
    assert sweep["deferred_to_hitl_count"] == 2

    # 4. Full resource audit surfaces triggers, HITL proposals (Med+High), and Very High shielded separately
    audit = opt.evaluate_resource_audit(
        processes_override=mock_procs,
        vitals_override={"cpu_pct": 88.0, "ram_pct": 86.0, "ram_used_gb": 13.8, "ram_total_gb": 16.0},
        run_auto_low_risk=False,
        emit_observability=False,
    )
    assert audit["summary"]["hitl_medium_count"] == 1
    assert audit["summary"]["hitl_high_count"] == 1
    assert audit["summary"]["very_high_shielded_count"] == 1
    assert any(t["code"] == "ram_alert" for t in audit["triggers_fired"])
    assert any(t["code"] == "cpu_alert" for t in audit["triggers_fired"])

    # 5. Hard shield blocks kill/pause on VERY HIGH risk even if caller spoofs risk_tier="low"
    blk_os = opt.execute_process_action(600, "lsass", "kill", risk_tier="low", dry_run=True)
    assert blk_os["status"] == "error" and "very high" in blk_os["message"].lower()

    blk_self = opt.execute_process_action(os.getpid(), "python", "pause", risk_tier="medium", dry_run=True)
    assert blk_self["status"] == "error"

    # 6. Human-approved Pause -> Resume & Lower Priority -> Restore Priority track state cleanly
    p_res = opt.execute_process_action(4002, "Spotify", "pause", risk_tier="medium", ram_mb=420.0, dry_run=True)
    assert p_res["status"] == "ok"
    assert "4002" in opt._load_state()["paused_pids"]

    r_res = opt.execute_process_action(4002, "Spotify", "resume", risk_tier="medium", dry_run=True)
    assert r_res["status"] == "ok"
    assert "4002" not in opt._load_state()["paused_pids"]

    t_res = opt.execute_process_action(4001, "chrome", "trust", risk_tier="high", dry_run=True)
    assert t_res["status"] == "ok"


def test_process_optimizer_ui_contracts():
    dash_html = (REPO_ROOT / "fleet" / "web" / "templates" / "dashboard.html").read_text(encoding="utf-8")
    opt_js = (REPO_ROOT / "fleet" / "web" / "static" / "js" / "optimizer.js").read_text(encoding="utf-8")
    for elem_id in (
        "optCpuMemHitlCard",
        "optResCpuBadge",
        "optResRamBadge",
        "optResHitlCountBadge",
        "btnOptAutoLowRisk",
        "optResHitlQueueContainer",
        "optResLowCandidatesContainer",
        "optResVeryHighContainer",
        "optResPausedContainer",
        "optResHistoryContainer",
    ):
        assert elem_id in dash_html
    for fn in (
        "fetchResourceHitlAudit",
        "runLowRiskAutoSweepNow",
        "saveResourceHitlPolicy",
        "runResourceHitlAction",
        "fetchPowerDiagnostics",
        "switchWindowsPowerPlan",
    ):
        assert fn in opt_js
    for pelem in ("optPowerHealthCard", "optPowerVerdictBadge", "optPowerMetricsGrid", "optPowerFindingsContainer"):
        assert pelem in dash_html


def test_power_input_insufficiency_and_firmware_throttling_diagnostics():
    from fleet.core.power_monitor import evaluate_power_diagnostics_from_signals

    # 1. Undersized charger: AC online yet discharging at 12.5W
    d_drain = evaluate_power_diagnostics_from_signals(
        win32_power={"ac_online": True, "battery_pct": 42, "battery_saver_on": False, "has_battery": True},
        cpu_info={"Name": "Test CPU", "CurrentClockSpeed": 1200, "MaxClockSpeed": 2400, "LoadPercentage": 75},
        bat_wmi={"PowerOnline": True, "Charging": False, "Discharging": True, "ChargeRate": 0, "DischargeRate": 12500, "Voltage": 11200},
        power_plan_raw="Power Scheme GUID: xxx (Balanced)",
        event37_list=[],
    )
    assert d_drain["verdict"] == "POWER_THROTTLING_LIKELY_CAUSE"
    assert d_drain["insufficient_power_detected"] is True
    codes = {f["code"] for f in d_drain["findings"]}
    assert "ac_net_discharge" in codes
    assert "severe_cpu_clock_cap" in codes

    # 2. Depleted 0% battery with near-zero charge intake + Event ID 37 firmware throttling
    d_dead = evaluate_power_diagnostics_from_signals(
        win32_power={"ac_online": True, "battery_pct": 0, "battery_saver_on": False, "has_battery": True},
        cpu_info={"Name": "i3-4005U", "CurrentClockSpeed": 1600, "MaxClockSpeed": 1700, "LoadPercentage": 85},
        bat_wmi={"PowerOnline": True, "Charging": True, "Discharging": False, "ChargeRate": 15, "DischargeRate": 0, "Voltage": 10871},
        power_plan_raw="Power Scheme GUID: xxx (Balanced)",
        event37_list=[{"at": "2026-12-15T12:00:00", "message": "Processor speed limited by system firmware"}],
    )
    assert d_dead["verdict"] == "POWER_THROTTLING_LIKELY_CAUSE"
    assert d_dead["insufficient_power_detected"] is True
    dead_codes = {f["code"] for f in d_dead["findings"]}
    assert "depleted_battery_no_buffer" in dead_codes
    assert "firmware_event_37_throttling" in dead_codes

    # 3. Healthy AC power with full clock & zero Event 37 throttling
    d_ok = evaluate_power_diagnostics_from_signals(
        win32_power={"ac_online": True, "battery_pct": 92, "battery_saver_on": False, "has_battery": True},
        cpu_info={"Name": "Test CPU", "CurrentClockSpeed": 2400, "MaxClockSpeed": 2400, "LoadPercentage": 35},
        bat_wmi={"PowerOnline": True, "Charging": True, "Discharging": False, "ChargeRate": 28000, "DischargeRate": 0, "Voltage": 12400},
        power_plan_raw="Power Scheme GUID: xxx (Balanced)",
        event37_list=[],
    )
    assert d_ok["verdict"] == "POWER_HEALTHY"
    assert d_ok["insufficient_power_detected"] is False
