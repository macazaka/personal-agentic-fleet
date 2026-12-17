"""Tests for Windows Services Monitor & Human-in-the-Loop (HITL) Optimizer."""

from __future__ import annotations

from pathlib import Path
import sys
from unittest.mock import patch

from fleet.core.service_optimizer import (
    WindowsServiceOptimizer,
    _compute_service_child_tree_totals,
    classify_service_risk,
)


def test_four_tier_service_risk_classification():
    # Tier 4: Protected Core OS / Security / Networking
    for svc, disp in [
        ("WinDefend", "Antivirus Microsoft Defender Service"),
        ("RpcSs", "Remote Procedure Call (RPC)"),
        ("Dhcp", "DHCP Client"),
        ("WlanSvc", "WLAN AutoConfig"),
        ("Audiosrv", "Windows Audio"),
    ]:
        cls = classify_service_risk(svc, disp, "Running", "Automatic", 45.0)
        assert cls["risk_tier"] == "very_high"
        assert cls["protected"] is True
        assert cls["allow_disable"] is False
        assert cls["allow_stop"] is False

    # Tier 1: Low-Risk Safe Bloatware & Telemetry
    for svc, disp in [
        ("DellTechHub", "Dell TechHub"),
        ("SupportAssistAgent", "Dell SupportAssist"),
        ("HPPrintScanDoctorService", "HP Print Scan Doctor Service"),
        ("NvTelemetryContainer", "NVIDIA Telemetry Container"),
        ("DiagTrack", "Connected User Experiences and Telemetry"),
    ]:
        cls = classify_service_risk(svc, disp, "Running", "Automatic", 120.0)
        assert cls["risk_tier"] == "low"
        assert cls["protected"] is False
        assert cls["allow_disable"] is True
        assert cls["recommended_action"] in ("set_manual", "disable")

    # Tier 2: Medium-Risk Feature-Dependent Heavy Services
    for svc, disp in [
        ("SysMain", "SysMain"),
        ("WSearch", "Windows Search"),
        ("SQLWriter", "SQL Server VSS Writer"),
        ("chromoting", "Chrome Remote Desktop Service"),
        ("sshd", "OpenSSH SSH Server"),
    ]:
        cls = classify_service_risk(svc, disp, "Running", "Automatic", 160.0)
        assert cls["risk_tier"] == "medium"
        assert cls["protected"] is False
        assert cls["allow_disable"] is True

    # Tier 3: High-Risk Hardware / Audio / Update / Store
    cls_audio = classify_service_risk("RtkAudioUniversalService", "Realtek Audio Service", "Running", "Automatic", 20.0)
    assert cls_audio["risk_tier"] == "high"
    assert cls_audio["recommended_action"] == "keep"


def test_dependency_elevation_and_shared_svchost_ram_accounting(tmp_path: Path):
    opt = WindowsServiceOptimizer(state_file=tmp_path / "svc_state.json")
    mock_services = [
        # Low-risk bloatware with dedicated PID
        {
            "service_name": "DellTechHub",
            "display_name": "Dell TechHub",
            "state": "Running",
            "start_mode": "Automatic",
            "pid": 4472,
            "ram_mb": 1100.0,
            "cpu_sec": 500.0,
            "child_process_count": 12,
        },
        # Low-risk service depended on by a PROTECTED running service -> must be elevated to very_high!
        {
            "service_name": "DiagTrack",
            "display_name": "Connected User Experiences and Telemetry",
            "state": "Running",
            "start_mode": "Automatic",
            "pid": 4516,
            "ram_mb": 40.0,
            "cpu_sec": 10.0,
        },
        {
            "service_name": "RpcSs",
            "display_name": "Remote Procedure Call (RPC)",
            "state": "Running",
            "start_mode": "Automatic",
            "pid": 752,
            "ram_mb": 34.0,
            "depends_on": ["DiagTrack"],
        },
        # Two services sharing the same svchost PID -> RAM must be split (not double-counted!)
        {
            "service_name": "DPS",
            "display_name": "Diagnostic Policy Service",
            "state": "Running",
            "start_mode": "Automatic",
            "pid": 9000,
            "ram_mb": 50.0,
        },
        {
            "service_name": "WdiServiceHost",
            "display_name": "Diagnostic Service Host",
            "state": "Running",
            "start_mode": "Manual",
            "pid": 9000,
            "ram_mb": 50.0,
        },
    ]

    audit = opt.evaluate_services_audit(force_refresh=True, emit_observability=False, services_override=mock_services)
    by_name = {s["service_name"]: s for s in audit["services"]}

    # DiagTrack elevated to protected because RpcSs depends on it in this synthetic graph
    assert by_name["DiagTrack"]["risk_tier"] == "very_high"
    assert by_name["DiagTrack"]["protected"] is True

    # Shared svchost PID 9000 splits 50.0 MB across 2 services -> 25.0 MB each (total = 50.0 MB, never 100 MB)
    assert by_name["DPS"]["is_shared_svchost"] is True
    assert by_name["DPS"]["ram_mb"] == 25.0
    assert by_name["WdiServiceHost"]["ram_mb"] == 25.0

    # Summary totals & alert trigger
    assert audit["summary"]["low_risk_ram_mb"] == 1100.0
    assert audit["summary"]["medium_risk_ram_mb"] == 50.0
    assert audit["summary"]["reclaimable_ram_mb"] == 1150.0
    assert len(audit["triggers_fired"]) == 1
    assert audit["triggers_fired"][0]["severity"] == "ALERT"


def test_child_process_tree_rollup_skips_svchost():
    pid_map = {
        4472: {"process_name": "Dell.TechHub", "ppid": 600, "ram_mb": 65.0, "cpu_sec": 10.0},
        4156: {"process_name": "Dell.SubAgent1", "ppid": 4472, "ram_mb": 130.0, "cpu_sec": 50.0},
        4848: {"process_name": "Dell.SubAgent2", "ppid": 4156, "ram_mb": 200.0, "cpu_sec": 40.0},
        752: {"process_name": "svchost", "ppid": 600, "ram_mb": 34.0, "cpu_sec": 5.0},
        9999: {"process_name": "UnrelatedChild", "ppid": 752, "ram_mb": 500.0, "cpu_sec": 100.0},
    }
    children = {4472: [4156], 4156: [4848], 752: [9999]}

    ram, cpu, cnt = _compute_service_child_tree_totals(4472, pid_map, children)
    assert ram == 395.0
    assert cpu == 100.0
    assert cnt == 2

    # svchost must NOT roll up child processes
    s_ram, s_cpu, s_cnt = _compute_service_child_tree_totals(752, pid_map, children)
    assert s_ram == 34.0
    assert s_cpu == 5.0
    assert s_cnt == 0


def test_hitl_blocking_injection_defense_dry_run_trust_and_rollback(tmp_path: Path):
    opt = WindowsServiceOptimizer(state_file=tmp_path / "svc_hitl.json")
    mock_services = [
        {
            "service_name": "SupportAssistAgent",
            "display_name": "Dell SupportAssist",
            "state": "Running",
            "start_mode": "Automatic (Delayed)",
            "pid": 6944,
            "ram_mb": 375.0,
        },
        {
            "service_name": "WinDefend",
            "display_name": "Antivirus Microsoft Defender Service",
            "state": "Running",
            "start_mode": "Automatic",
            "pid": 2308,
            "ram_mb": 350.0,
        },
    ]

    # 1. Command injection rejected strictly
    bad = opt.execute_hitl_action(["SupportAssistAgent; Remove-Item C:\\"], "disable", services_override=mock_services)
    assert bad["status"] == "error"
    assert "Invalid Windows service name" in bad["message"]

    # 2. Protected Very-High service hard-blocked
    blocked = opt.execute_hitl_action(["WinDefend"], "disable", services_override=mock_services)
    assert blocked["status"] == "error"
    assert blocked.get("blocked") is True
    assert blocked.get("risk_tier") == "very_high"

    # 3. Dry-run generates exact sc.exe preview without saving snapshot
    dry = opt.execute_hitl_action(["SupportAssistAgent"], "set_manual", dry_run=True, services_override=mock_services)
    assert dry["status"] == "ok"
    assert dry["dry_run"] is True
    assert any("sc.exe config" in c and "start= demand" in c for c in dry["commands"])

    # 4. Simulated live apply saves encrypted snapshot & rollback restores exact delayed-auto + Running state
    with patch.object(
        opt,
        "_run_privileged_service_ops",
        return_value={"ok": True, "executed": True, "commands": ["sc.exe config ..."], "results": [{"service_name": "SupportAssistAgent", "ok": True}], "message": "Applied"},
    ) as mock_exec:
        applied = opt.execute_hitl_action(["SupportAssistAgent"], "set_manual", dry_run=False, services_override=mock_services)
        assert applied["status"] == "ok"
        snap_id = applied["snapshot_id"]
        assert snap_id
        assert applied["snapshot"]["items"][0]["prev_sc_start"] == "delayed-auto"

        rb = opt.rollback_snapshot(snap_id, dry_run=False)
        assert rb["status"] == "ok"
        assert mock_exec.call_count == 2
        rb_ops = mock_exec.call_args_list[1].args[0]
        assert rb_ops[0]["service_name"] == "SupportAssistAgent"
        assert rb_ops[0]["target_sc_start"] == "delayed-auto"
        assert rb_ops[0]["should_start"] is True

    # 5. Trust removes candidate from proposals
    tr = opt.execute_hitl_action(["SupportAssistAgent"], "trust", services_override=mock_services)
    assert tr["status"] == "ok"
    audit_after = opt.evaluate_services_audit(force_refresh=True, emit_observability=False, services_override=mock_services)
    assert len(audit_after["candidates"]) == 0


def test_services_api_and_ui_contract():
    repo_root = Path(__file__).resolve().parents[1]
    api_src = (repo_root / "fleet" / "api" / "optimizer_api.py").read_text(encoding="utf-8")
    for route in (
        "/api/optimizer/services/audit",
        "/api/optimizer/services/policy",
        "/api/optimizer/services/action",
        "/api/optimizer/services/rollback",
    ):
        assert route in api_src

    html = (repo_root / "fleet" / "web" / "templates" / "dashboard.html").read_text(encoding="utf-8")
    for elem in (
        "optServicesHitlCard",
        "optSvcKpiGrid",
        "optSvcListContainer",
        "optSvcSnapshotsContainer",
        "runBatchServiceHitlAction",
    ):
        assert elem in html

    js = (repo_root / "fleet" / "web" / "static" / "js" / "optimizer.js").read_text(encoding="utf-8")
    for fn in (
        "fetchServicesHitlAudit",
        "renderServicesHitlDashboard",
        "runBatchServiceHitlAction",
        "rollbackServiceSnapshot",
    ):
        assert fn in js

    if sys.platform == "win32":
        from fleet.core.service_optimizer import service_optimizer

        live = service_optimizer.evaluate_services_audit(force_refresh=True, emit_observability=False)
        assert live["status"] == "ok"
        assert live["summary"]["total_services"] > 20
        assert live["summary"]["protected_count"] >= 10
