"""
Unit tests for Human-in-the-Loop (HITL) Windows Startup Optimizer (`startup_optimizer`).
Verifies:
  - Protected Windows Security / Driver / AFCC safety allowlist cannot be disabled
  - Configurable triggers, thresholds, drift detection & audit frequency
  - HITL actions (disable, delay, trust, snooze, admin-guard) + 1-click snapshot rollback
  - Live read-only inventory scan & Dashboard HTML/JS contracts
"""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_startup_triggers_proposals_protected_guard_and_rollback(tmp_path):
    from fleet.core.startup_optimizer import WindowsStartupOptimizer

    opt = WindowsStartupOptimizer(state_file=tmp_path / "startup_state.json")

    # 1. Policy update & persistence
    pol = opt.update_policy({
        "boot_time_warn_sec": 35,
        "boot_time_alert_sec": 50,
        "max_enabled_startup_apps": 2,
        "app_ram_threshold_mb": 150,
        "audit_frequency": "daily",
        "detect_drift": True,
    })
    assert pol["boot_time_warn_sec"] == 35.0
    assert pol["boot_time_alert_sec"] == 50.0
    assert pol["max_enabled_startup_apps"] == 2
    assert pol["audit_frequency"] == "daily"

    sample_items = [
        {
            "id": "st_defender",
            "name": "SecurityHealth",
            "command": r"C:\Windows\System32\SecurityHealthSystray.exe",
            "executable": "securityhealthsystray.exe",
            "source": "hklm_run",
            "source_label": "HKLM Registry (Admin)",
            "enabled": True,
            "requires_admin": True,
            "running_ram_mb": 22.0,
            "protected": True,
            "risk_level": "protected",
            "recommended_action": "keep",
            "reason": "Protected security entry",
            "estimated_boot_ms": 200,
            "trusted": False,
            "is_new_drift": False,
            "snoozed": False,
        },
        {
            "id": "st_spotify",
            "name": "Spotify",
            "command": r'"C:\Users\Test\AppData\Roaming\Spotify\Spotify.exe" --autostart',
            "executable": "spotify.exe",
            "source": "hkcu_run",
            "source_label": "HKCU Registry",
            "enabled": True,
            "requires_admin": False,
            "running_ram_mb": 265.0,
            "protected": False,
            "risk_level": "safe",
            "recommended_action": "disable",
            "reason": "Non-essential app consuming 265 MB RAM",
            "estimated_boot_ms": 3400,
            "delayed_task_name": "AFCC_Delayed_Spotify",
            "trusted": False,
            "is_new_drift": True,
            "snoozed": False,
        },
        {
            "id": "st_discord",
            "name": "Discord",
            "command": r'"C:\Users\Test\AppData\Local\Discord\Update.exe"',
            "executable": "discord.exe",
            "source": "hkcu_run",
            "source_label": "HKCU Registry",
            "enabled": True,
            "requires_admin": False,
            "running_ram_mb": 190.0,
            "protected": False,
            "risk_level": "safe",
            "recommended_action": "delay",
            "reason": "Optional chat app",
            "estimated_boot_ms": 2100,
            "delayed_task_name": "AFCC_Delayed_Discord",
            "trusted": False,
            "is_new_drift": False,
            "snoozed": False,
        },
    ]
    sample_boot = {"boot_time_sec": 62.5, "main_path_sec": 40.0, "post_boot_sec": 22.5, "slow_culprits": []}

    # 2. Audit fires boot_time_alert, startup_drift, startup_count_exceeded, startup_ram_hog & system_ram_pressure
    audit = opt.evaluate_startup_audit(
        items_override=sample_items,
        boot_override=sample_boot,
        ram_pct_override=82.0,
        emit_observability=False,
    )
    codes = {t["code"] for t in audit["triggers_fired"]}
    assert "boot_time_alert" in codes
    assert "startup_drift" in codes
    assert "startup_count_exceeded" in codes
    assert "startup_ram_hog" in codes
    assert "system_ram_pressure" in codes

    # Proposals must NEVER include Protected SecurityHealth
    prop_ids = {p["item_id"] for p in audit["proposals"]}
    assert "st_defender" not in prop_ids
    assert "st_spotify" in prop_ids
    assert "st_discord" in prop_ids

    # 3. Attempting to disable a protected item MUST fail safely
    blocked = opt.execute_hitl_action("st_defender", "disable", items_override=sample_items, dry_run=True)
    assert blocked["status"] == "error"
    assert "protected" in blocked["message"].lower()

    # 4. Trust & Snooze actions persist cleanly
    tr = opt.execute_hitl_action("st_discord", "trust", items_override=sample_items, dry_run=True)
    assert tr["status"] == "ok"
    sn = opt.execute_hitl_action("st_spotify", "snooze", snooze_days=7, items_override=sample_items, dry_run=True)
    assert sn["status"] == "ok"
    assert sn["snoozed_until"]

    # 5. Disable + Delay record reversible snapshots & 1-click rollback succeeds
    dis = opt.execute_hitl_action("st_spotify", "disable", items_override=sample_items, dry_run=True)
    assert dis["status"] == "ok"
    snap_id = dis["snapshot"]["snapshot_id"]
    assert dis["snapshot"]["previous_enabled"] is True

    dly = opt.execute_hitl_action("st_discord", "delay", delay_seconds=90, items_override=sample_items, dry_run=True)
    assert dly["status"] == "ok"
    assert dly["snapshot"]["delay_seconds"] == 90

    rb = opt.rollback_snapshot(snap_id, dry_run=True)
    assert rb["status"] == "ok"


def test_startup_live_readonly_scan_and_dashboard_ui_contracts():
    from fleet.core.startup_optimizer import startup_optimizer

    # Live read-only scan must never crash
    items = startup_optimizer.scan_startup_inventory(include_tasks=False)
    assert isinstance(items, list)

    dash_html = (REPO_ROOT / "fleet" / "web" / "templates" / "dashboard.html").read_text(encoding="utf-8")
    opt_js = (REPO_ROOT / "fleet" / "web" / "static" / "js" / "optimizer.js").read_text(encoding="utf-8")
    for elem_id in (
        "optStartupHitlCard",
        "optStartupBootBadge",
        "optStartupDriftBadge",
        "optPolBootWarn",
        "optPolBootAlert",
        "optPolFrequency",
        "optStartupTriggersContainer",
        "optStartupProposalsContainer",
        "optStartupInventoryContainer",
        "optStartupSnapshotsContainer",
    ):
        assert elem_id in dash_html
    for fn in (
        "fetchStartupHitlAudit",
        "saveStartupHitlPolicy",
        "runStartupHitlAction",
        "rollbackStartupSnapshot",
        "filterStartupInventory",
    ):
        assert fn in opt_js
