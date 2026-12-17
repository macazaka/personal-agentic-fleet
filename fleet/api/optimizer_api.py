"""
PC Optimizer API endpoints for Personal Agentic Fleet.
"""

from typing import Any, Dict
import urllib.parse
from fleet.api.router import router
import fleet.server as srv


@router.get("/api/optimizer/diagnostics")
def get_diagnostics(handler: Any, parsed_url: urllib.parse.ParseResult):
    data = srv.get_pc_performance_diagnostics()
    handler._send_json(data)


@router.post("/api/optimizer/clean_temp")
def post_clean_temp(handler: Any, body: Dict[str, Any]):
    res = srv.clean_temp_files()
    srv.db.log_activity("PCOptimizer", "clean_temp", res.get("message", "Cleaned temporary files"))
    handler._send_json(res)


@router.post("/api/optimizer/flush_dns")
def post_flush_dns(handler: Any, body: Dict[str, Any]):
    res = srv.flush_dns_cache()
    srv.db.log_activity("PCOptimizer", "flush_dns", res.get("message", "Flushed DNS resolver cache"))
    handler._send_json(res)


@router.post("/api/optimizer/purge_caches")
def post_purge_caches(handler: Any, body: Dict[str, Any]):
    res = srv.purge_dev_caches()
    srv.db.log_activity("PCOptimizer", "purge_caches", res.get("message", "Purged development caches"))
    handler._send_json(res)


@router.post("/api/optimizer/optimize_ram")
def post_optimize_ram(handler: Any, body: Dict[str, Any]):
    res = srv.optimize_ram()
    srv.db.log_activity("PCOptimizer", "optimize_ram", res.get("message", "Optimized RAM working sets"))
    handler._send_json(res)


@router.post("/api/optimizer/open_startup")
def post_open_startup(handler: Any, body: Dict[str, Any]):
    res = srv.open_startup_settings()
    srv.db.log_activity("PCOptimizer", "open_startup", "Opened Windows Startup Apps Settings")
    handler._send_json(res)


@router.get("/api/optimizer/upgrades")
def get_upgrades(handler: Any, parsed_url: urllib.parse.ParseResult):
    qs = urllib.parse.parse_qs(parsed_url.query or "")
    force_refresh = str((qs.get("refresh") or ["false"])[0]).lower() in ("1", "true", "yes")
    res = srv.check_os_and_software_upgrades(force_refresh=force_refresh)
    handler._send_json(res)


@router.post("/api/optimizer/upgrades/run")
def post_run_upgrades(handler: Any, body: Dict[str, Any]):
    payload = body if isinstance(body, dict) else {}
    mode = str(payload.get("mode") or "auto_manage").strip().lower()
    dry_run = bool(payload.get("dry_run", False))
    if mode in ("install_specific", "packages") or payload.get("package_ids"):
        pkg_ids = payload.get("package_ids")
        if isinstance(pkg_ids, str):
            pkg_ids = [x.strip() for x in pkg_ids.split(",") if x.strip()]
        res = srv.install_software_upgrades(
            package_ids=pkg_ids if isinstance(pkg_ids, list) else [],
            upgrade_all=bool(payload.get("upgrade_all", False)),
            include_os=bool(payload.get("include_os", False)),
            dry_run=dry_run,
        )
    else:
        res = srv.run_automatic_upgrade_manager(
            force_scan=bool(payload.get("force_scan", True)),
            dry_run=dry_run,
        )
    srv.db.log_activity("PCOptimizer", "manage_upgrades", res.get("message", "Executed OS & software upgrade manager"))
    handler._send_json(res)


@router.post("/api/optimizer/upgrades/policy")
def post_upgrade_policy(handler: Any, body: Dict[str, Any]):
    payload = body if isinstance(body, dict) else {}
    policy = srv.set_upgrade_policy(payload)
    srv.db.log_activity("PCOptimizer", "upgrade_policy", "Updated autonomous OS & software upgrade policy")
    handler._send_json({
        "status": "success",
        "policy": policy,
        "message": "Autonomous OS & Software Upgrade policy updated.",
    })


@router.post("/api/optimizer/auto_tune")
def post_auto_tune(handler: Any, body: Dict[str, Any]):
    t_res = srv.clean_temp_files()
    d_res = srv.flush_dns_cache()
    p_res = srv.purge_dev_caches()
    r_res = srv.optimize_ram()
    u_res = srv.run_automatic_upgrade_manager(force_scan=False, dry_run=False)
    total_reclaimed = round(t_res.get("reclaimed_mb", 0) + p_res.get("reclaimed_mb", 0), 2)
    upg_cnt = int(u_res.get("upgraded_count") or 0)
    upg_note = f", auto-upgraded {upg_cnt} package(s)" if upg_cnt > 0 else ", verified OS & software upgrades"
    msg = f"1-Click Complete Tuning finished: Reclaimed {total_reclaimed} MB, flushed DNS, swept RAM{upg_note}."
    srv.db.log_activity("PCOptimizer", "auto_tune", msg)
    handler._send_json({
        "status": "success",
        "message": msg,
        "clean_temp": t_res,
        "flush_dns": d_res,
        "purge_caches": p_res,
        "optimize_ram": r_res,
        "upgrades": u_res,
        "total_reclaimed_mb": total_reclaimed,
    })


@router.get("/api/optimizer/startup/audit")
def get_startup_audit(handler: Any, parsed_url: urllib.parse.ParseResult):
    """Returns full multi-surface Windows Startup inventory, Boot Event Log telemetry, triggers & HITL proposals."""
    from fleet.core.startup_optimizer import startup_optimizer

    qs = urllib.parse.parse_qs(parsed_url.query or "")
    force_boot = str((qs.get("refresh") or ["0"])[0]).strip().lower() in ("1", "true", "yes")
    if force_boot:
        startup_optimizer.collect_boot_telemetry(force=True)
    res = startup_optimizer.evaluate_startup_audit(emit_observability=True)
    handler._send_json(res)


@router.post("/api/optimizer/startup/policy")
def post_startup_policy(handler: Any, body: Dict[str, Any]):
    """Updates Windows Startup trigger thresholds, drift detection, and audit frequency."""
    from fleet.core.startup_optimizer import startup_optimizer

    payload = body if isinstance(body, dict) else {}
    pol = startup_optimizer.update_policy(payload)
    if getattr(srv, "db", None):
        srv.db.log_activity("PCOptimizer", "startup_policy", f"Updated Windows Startup HITL policy (freq={pol.get('audit_frequency')}, boot_warn={pol.get('boot_time_warn_sec')}s)")
    handler._send_json({"status": "ok", "policy": pol, "message": "Windows Startup HITL triggers & thresholds saved."})


@router.post("/api/optimizer/startup/action")
def post_startup_action(handler: Any, body: Dict[str, Any]):
    """Executes an explicit Human-in-the-Loop Windows Startup action (disable, delay, enable, trust, snooze)."""
    from fleet.core.startup_optimizer import startup_optimizer

    payload = body if isinstance(body, dict) else {}
    item_id = str(payload.get("item_id") or "").strip()
    action = str(payload.get("action") or "").strip().lower()
    if not item_id or not action:
        handler._send_json({"status": "error", "message": "Fields 'item_id' and 'action' are required."}, status=400)
        return
    try:
        delay_sec = int(payload.get("delay_seconds", 60))
    except Exception:
        delay_sec = 60
    try:
        snooze_days = int(payload.get("snooze_days", 7))
    except Exception:
        snooze_days = 7
    dry_run = bool(payload.get("dry_run", False))

    res = startup_optimizer.execute_hitl_action(
        item_id=item_id,
        action=action,
        delay_seconds=delay_sec,
        snooze_days=snooze_days,
        dry_run=dry_run,
    )
    if getattr(srv, "db", None):
        srv.db.log_activity("PCOptimizer", f"startup_{action}", res.get("message", f"Startup action {action}"))
    handler._send_json(res, status=200 if res.get("status") == "ok" else 400)


@router.post("/api/optimizer/startup/rollback")
def post_startup_rollback(handler: Any, body: Dict[str, Any]):
    """1-Click rollback of a previously applied Windows Startup HITL optimization snapshot."""
    from fleet.core.startup_optimizer import startup_optimizer

    payload = body if isinstance(body, dict) else {}
    snap_id = str(payload.get("snapshot_id") or "").strip()
    if not snap_id:
        handler._send_json({"status": "error", "message": "Field 'snapshot_id' is required."}, status=400)
        return
    res = startup_optimizer.rollback_snapshot(snap_id, dry_run=bool(payload.get("dry_run", False)))
    if getattr(srv, "db", None):
        srv.db.log_activity("PCOptimizer", "startup_rollback", res.get("message", f"Rolled back snapshot {snap_id}"))
    handler._send_json(res, status=200 if res.get("status") == "ok" else 400)


@router.get("/api/optimizer/resources/audit")
def get_resources_audit(handler: Any, parsed_url: urllib.parse.ParseResult):
    """Returns 4-tier Risk-Gated CPU & Memory process audit, Low-Risk auto candidates, and Medium/High HITL queue."""
    from fleet.core.process_optimizer import process_optimizer

    qs = urllib.parse.parse_qs(parsed_url.query or "")
    auto_low = str((qs.get("auto_low_risk") or ["0"])[0]).strip().lower() in ("1", "true", "yes")
    res = process_optimizer.evaluate_resource_audit(run_auto_low_risk=auto_low, emit_observability=True)
    handler._send_json(res)


@router.post("/api/optimizer/resources/policy")
def post_resources_policy(handler: Any, body: Dict[str, Any]):
    """Updates CPU/RAM trigger thresholds and autonomous Low-Risk toggle (Medium+ always requires human approval)."""
    from fleet.core.process_optimizer import process_optimizer

    payload = body if isinstance(body, dict) else {}
    pol = process_optimizer.update_policy(payload)
    if getattr(srv, "db", None):
        srv.db.log_activity(
            "PCOptimizer",
            "resource_policy",
            f"Updated CPU/RAM policy (RAM warn={pol['ram_warn_pct']}%, CPU warn={pol['cpu_warn_pct']}%, Auto Low-Risk={pol['auto_optimize_low_risk']})",
        )
    handler._send_json({"status": "ok", "policy": pol, "message": "CPU & Memory risk-gated policy saved."})


@router.post("/api/optimizer/resources/auto_low_risk")
def post_resources_auto_low_risk(handler: Any, body: Dict[str, Any]):
    """Runs autonomous non-destructive optimization ONLY on Low-Risk background helpers (Medium/High held for HITL)."""
    from fleet.core.process_optimizer import process_optimizer

    payload = body if isinstance(body, dict) else {}
    res = process_optimizer.run_low_risk_auto_sweep(dry_run=bool(payload.get("dry_run", False)))
    if getattr(srv, "db", None):
        srv.db.log_activity("PCOptimizer", "auto_low_risk_sweep", res.get("message", "Executed Low-Risk sweep"))
    handler._send_json(res)


@router.post("/api/optimizer/resources/action")
def post_resources_action(handler: Any, body: Dict[str, Any]):
    """Executes an explicit human-approved process action (trim_ram, lower_priority, restore_priority, pause, resume, kill, trust, snooze)."""
    from fleet.core.process_optimizer import process_optimizer

    payload = body if isinstance(body, dict) else {}
    try:
        pid = int(payload.get("pid") or 0)
    except Exception:
        pid = 0
    name = str(payload.get("name") or "").strip()
    action = str(payload.get("action") or "").strip().lower()
    risk_tier = str(payload.get("risk_tier") or "medium").strip().lower()
    ram_mb = float(payload.get("ram_mb") or 0.0)
    if pid <= 0 or not action:
        handler._send_json({"status": "error", "message": "Fields 'pid' and 'action' are required."}, status=400)
        return

    res = process_optimizer.execute_process_action(
        pid=pid,
        name=name,
        action=action,
        risk_tier=risk_tier,
        ram_mb=ram_mb,
        snooze_days=int(payload.get("snooze_days", 1)),
        dry_run=bool(payload.get("dry_run", False)),
    )
    if getattr(srv, "db", None):
        srv.db.log_activity("PCOptimizer", f"process_{action}", res.get("message", f"Process {action}"))
    handler._send_json(res, status=200 if res.get("status") == "ok" else 400)


@router.get("/api/optimizer/power/diagnostics")
def get_power_diagnostics(handler: Any, parsed_url: urllib.parse.ParseResult):
    """Detects whether laptop slowness is caused by insufficient power input, weak charger, dead battery buffer, or Event 37 firmware throttling."""
    from fleet.core.power_monitor import power_monitor

    qs = urllib.parse.parse_qs(parsed_url.query or "")
    force = str((qs.get("refresh") or ["0"])[0]).strip().lower() in ("1", "true", "yes")
    res = power_monitor.get_power_diagnostics(force_refresh=force, emit_observability=True)
    handler._send_json(res)


@router.post("/api/optimizer/power/plan")
def post_power_plan(handler: Any, body: Dict[str, Any]):
    """Explicit HITL action to switch the active Windows Power Plan (balanced, high_performance, power_saver)."""
    from fleet.core.power_monitor import power_monitor

    payload = body if isinstance(body, dict) else {}
    plan = str(payload.get("plan") or "").strip()
    if not plan:
        handler._send_json({"status": "error", "message": "Field 'plan' is required."}, status=400)
        return
    res = power_monitor.switch_power_plan(plan)
    if getattr(srv, "db", None):
        srv.db.log_activity("PCOptimizer", "power_plan_switch", res.get("message", f"Switched power plan to {plan}"))
    handler._send_json(res, status=200 if res.get("status") == "ok" else 400)


@router.get("/api/optimizer/services/audit")
def get_services_audit(handler: Any, parsed_url: urllib.parse.ParseResult):
    """Returns 4-tier Risk-Gated Windows Services inventory, true RAM/CPU tree attribution, and HITL proposals."""
    from fleet.core.service_optimizer import service_optimizer

    qs = urllib.parse.parse_qs(parsed_url.query or "")
    force = str((qs.get("refresh") or ["0"])[0]).strip().lower() in ("1", "true", "yes")
    res = service_optimizer.evaluate_services_audit(force_refresh=force, emit_observability=True)
    handler._send_json(res)


@router.post("/api/optimizer/services/policy")
def post_services_policy(handler: Any, body: Dict[str, Any]):
    """Updates Windows Services bloat threshold policy (human approval invariant always enforced)."""
    from fleet.core.service_optimizer import service_optimizer

    payload = body if isinstance(body, dict) else {}
    pol = service_optimizer.update_policy(payload)
    if getattr(srv, "db", None):
        srv.db.log_activity(
            "PCOptimizer",
            "services_policy",
            f"Updated Services HITL policy (warn={pol['bloat_ram_warn_mb']} MB, alert={pol['bloat_ram_alert_mb']} MB)",
        )
    handler._send_json({"status": "ok", "policy": pol, "message": "Windows Services HITL policy saved."})


@router.post("/api/optimizer/services/action")
def post_services_action(handler: Any, body: Dict[str, Any]):
    """Executes an explicit HITL action on 1 or more approved Windows Services (single UAC prompt for batches)."""
    from fleet.core.service_optimizer import service_optimizer

    payload = body if isinstance(body, dict) else {}
    raw_names = payload.get("service_names")
    names: list[str] = []
    if isinstance(raw_names, list):
        names = [str(x).strip() for x in raw_names if str(x).strip()]
    elif payload.get("service_name"):
        names = [str(payload.get("service_name") or "").strip()]
    action = str(payload.get("action") or "").strip().lower()
    if not names or not action:
        handler._send_json(
            {"status": "error", "message": "Fields 'service_name' (or 'service_names') and 'action' are required."},
            status=400,
        )
        return
    try:
        snooze_days = int(payload.get("snooze_days", 7))
    except Exception:
        snooze_days = 7
    dry_run = bool(payload.get("dry_run", False))

    res = service_optimizer.execute_hitl_action(
        service_names=names,
        action=action,
        snooze_days=snooze_days,
        dry_run=dry_run,
    )
    if getattr(srv, "db", None):
        srv.db.log_activity(
            "PCOptimizer",
            f"service_{action}",
            res.get("message", f"Service action {action} on {len(names)} service(s)"),
        )
    handler._send_json(res, status=200 if res.get("status") == "ok" else 400)


@router.post("/api/optimizer/services/rollback")
def post_services_rollback(handler: Any, body: Dict[str, Any]):
    """1-Click Rollback of a previously applied Windows Services HITL snapshot."""
    from fleet.core.service_optimizer import service_optimizer

    payload = body if isinstance(body, dict) else {}
    snap_id = str(payload.get("snapshot_id") or "").strip()
    if not snap_id:
        handler._send_json({"status": "error", "message": "Field 'snapshot_id' is required."}, status=400)
        return
    res = service_optimizer.rollback_snapshot(snap_id, dry_run=bool(payload.get("dry_run", False)))
    if getattr(srv, "db", None):
        srv.db.log_activity("PCOptimizer", "service_rollback", res.get("message", f"Rolled back service snapshot {snap_id}"))
    handler._send_json(res, status=200 if res.get("status") == "ok" else 400)


