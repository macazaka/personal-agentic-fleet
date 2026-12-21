"""
Observability Brain REST API Endpoints for Personal Agentic Fleet.
Exposes daily-refreshed Lead/Lag digests, per-feature step-hop waterfall & causal charts,
lightweight client telemetry ingestion, idle-safe causal sweeps, overnight auto-upgrade runs,
and L4 critical owner decision resolution.
"""

from __future__ import annotations

import urllib.parse
from typing import Any, Dict

import fleet.server as srv
from fleet.api.router import ApiRouter, router as global_router
from fleet.core.observability_brain import observability_brain
from fleet.core.token_efficiency import get_token_efficiency_engine
from fleet.sdd import req

router = ApiRouter()


@router.get("/api/observability/overview")
def get_observability_overview_endpoint(handler: Any, parsed_url: urllib.parse.ParseResult):
    """Returns today's Daily Refreshed Observability Digest, 4-level criticality rubric, KPIs & L4 queue."""
    qs = urllib.parse.parse_qs(parsed_url.query)
    force = str((qs.get("refresh") or ["0"])[0]).strip().lower() in ("1", "true", "yes")
    db_inst = getattr(srv, "db", None)
    reg = getattr(srv, "agent_registry", None)
    if force and db_inst is not None:
        observability_brain.harvest_live_telemetry_snapshot(db=db_inst, agent_registry=reg)
    digest = observability_brain.refresh_daily_observability_digest(
        db=db_inst,
        agent_registry=reg,
        force=force,
    )
    enriched = dict(digest) if isinstance(digest, dict) else {"status": "ok"}
    enriched["token_efficiency"] = get_token_efficiency_engine(db=db_inst).get_efficiency_report()
    handler._send_json(enriched)


@router.get("/api/observability/feature")
def get_observability_feature_charts_endpoint(handler: Any, parsed_url: urllib.parse.ParseResult):
    """Returns step-to-step hop waterfall, Lead/Lag trends, percentiles & causal findings for a feature/agent."""
    qs = urllib.parse.parse_qs(parsed_url.query)
    feature_id = str((qs.get("feature_id") or ["mahadev_voice"])[0]).strip()
    payload = observability_brain.get_feature_charts_payload(
        db=getattr(srv, "db", None),
        feature_id=feature_id,
        agent_registry=getattr(srv, "agent_registry", None),
    )
    handler._send_json(payload)


@router.post("/api/observability/ingest")
def post_observability_ingest_endpoint(handler: Any, body: Dict[str, Any]):
    """Lightweight O(1) client/agent Lead, Lag & step-hop ingestion into the bounded in-memory ring buffer."""
    payload = body if isinstance(body, dict) else {}
    events = payload.get("events")
    if not isinstance(events, list):
        events = [payload] if payload.get("feature_id") else []

    ingested = 0
    mv_asr_ms = None
    mv_rtt_ms = None
    mv_tts_ms = None
    mv_bio_rej = False
    mv_touched = False
    for ev in events[:50]:
        if not isinstance(ev, dict):
            continue
        fid = str(ev.get("feature_id") or "").strip()
        if not fid:
            continue
        if ev.get("step_from") and ev.get("step_to") and ev.get("duration_ms") is not None:
            s_from = str(ev["step_from"])
            s_to = str(ev["step_to"])
            dur_val = float(ev["duration_ms"])
            observability_brain.record_step_hop(
                feature_id=fid,
                step_from=s_from,
                step_to=s_to,
                duration_ms=dur_val,
                meta=ev.get("meta") if isinstance(ev.get("meta"), dict) else None,
            )
            if fid == "mahadev_voice":
                mv_touched = True
                if s_to == "asr_endpoint":
                    mv_asr_ms = dur_val
                elif s_to == "http_rtt":
                    mv_rtt_ms = dur_val
                elif s_to == "tts_first_audio":
                    mv_tts_ms = dur_val
            ingested += 1
        elif ev.get("metric_key") and ev.get("value") is not None:
            m_key = str(ev["metric_key"])
            m_val = float(ev["value"])
            observability_brain.record_metric(
                feature_id=fid,
                metric_key=m_key,
                value=m_val,
                metric_kind=str(ev.get("metric_kind") or "lag"),
                unit=str(ev.get("unit") or ""),
                meta=ev.get("meta") if isinstance(ev.get("meta"), dict) else None,
            )
            if fid == "mahadev_voice" and m_key == "biometric_reject_rate_pct" and m_val >= 50.0:
                mv_touched = True
                mv_bio_rej = True
            ingested += 1

    if mv_touched:
        try:
            from fleet.core.omnibar_dispatcher import record_client_voice_telemetry
            record_client_voice_telemetry(
                asr_ms=mv_asr_ms,
                http_rtt_ms=mv_rtt_ms,
                tts_ttfa_ms=mv_tts_ms,
                biometric_rejected=mv_bio_rej,
            )
        except Exception:
            pass

    flushed = 0
    if bool(payload.get("flush", False)):
        flushed = observability_brain.flush_to_db(getattr(srv, "db", None), force=True)

    handler._send_json({
        "status": "ok",
        "ingested": ingested,
        "flushed": flushed,
        "buffer_stats": observability_brain.get_buffer_stats(),
    })


@router.post("/api/observability/analyze")
def post_observability_analyze_endpoint(handler: Any, body: Dict[str, Any]):
    """Runs the 5-Gate Correlation-to-Causation sweep (respecting the Idle Resource Guard unless force=True)."""
    payload = body if isinstance(body, dict) else {}
    force = bool(payload.get("force", False))
    db_inst = getattr(srv, "db", None)
    reg = getattr(srv, "agent_registry", None)
    observability_brain.harvest_live_telemetry_snapshot(db=db_inst, agent_registry=reg)
    res = observability_brain.run_causal_analysis(db=db_inst, agent_registry=reg, force=force)
    if res.get("status") == "COMPLETED":
        observability_brain.refresh_daily_observability_digest(db=db_inst, agent_registry=reg, force=True)
    handler._send_json(res)


@router.post("/api/observability/overnight/run")
def post_observability_overnight_run_endpoint(handler: Any, body: Dict[str, Any]):
    """Triggers or dry-runs the Overnight Sleep-Window Auto-Upgrade Orchestrator (L1-L3 auto, L4 escalated)."""
    payload = body if isinstance(body, dict) else {}
    res = observability_brain.run_overnight_auto_upgrade(
        db=getattr(srv, "db", None),
        agent_registry=getattr(srv, "agent_registry", None),
        force=bool(payload.get("force", False)),
        dry_run=bool(payload.get("dry_run", True)),
    )
    handler._send_json(res)


@router.post("/api/observability/decision")
def post_observability_decision_endpoint(handler: Any, body: Dict[str, Any]):
    """Records owner approval/deferral/rejection for an L4 Critical insight."""
    payload = body if isinstance(body, dict) else {}
    insight_id = str(payload.get("insight_id") or "").strip()
    decision = str(payload.get("decision") or "").strip().lower()
    notes = str(payload.get("notes") or "").strip()
    if not insight_id or not decision:
        handler._send_json({"status": "error", "message": "Fields 'insight_id' and 'decision' are required."}, status=400)
        return
    res = observability_brain.resolve_critical_decision(
        db=getattr(srv, "db", None),
        insight_id=insight_id,
        decision=decision,
        notes=notes,
    )
    status_code = 200 if res.get("status") == "ok" else 400
    handler._send_json(res, status=status_code)


@router.post("/api/observability/config")
def post_observability_config_endpoint(handler: Any, body: Dict[str, Any]):
    """Updates night sleep window hours, autonomous overnight upgrade toggle, and idle CPU/RAM thresholds."""
    payload = body if isinstance(body, dict) else {}
    db_inst = getattr(srv, "db", None)
    cfg = observability_brain.update_config(db_inst, payload)
    observability_brain.refresh_daily_observability_digest(
        db=db_inst,
        agent_registry=getattr(srv, "agent_registry", None),
        force=True,
    )
    handler._send_json({"status": "ok", "config": cfg})


@router.get("/api/observability/events")
def get_observability_events_endpoint(handler: Any, parsed_url: urllib.parse.ParseResult):
    """Lists fleet events, errors, alerts, warnings, and threshold breaches with optional filters."""
    qs = urllib.parse.parse_qs(parsed_url.query)
    severity = str((qs.get("severity") or [""])[0]).strip()
    feature_id = str((qs.get("feature_id") or [""])[0]).strip()
    unresolved_only = str((qs.get("unresolved_only") or ["0"])[0]).strip().lower() in ("1", "true", "yes")
    status_param = str((qs.get("status") or [""])[0]).strip()
    if unresolved_only and not status_param:
        status_param = "OPEN"
    try:
        limit = max(1, min(200, int((qs.get("limit") or ["80"])[0])))
    except Exception:
        limit = 80
    db_inst = getattr(srv, "db", None)
    events = observability_brain.list_fleet_events(
        db=db_inst,
        severity=severity or None,
        feature_id=feature_id or None,
        status=status_param or None,
        limit=limit,
    )
    handler._send_json({
        "status": "ok",
        "events": events,
        "summary": observability_brain.get_fleet_events_summary(db_inst),
    })


@router.post("/api/observability/events/resolve")
def post_observability_events_resolve_endpoint(handler: Any, body: Dict[str, Any]):
    """Acknowledges or resolves a fleet event / threshold alert."""
    payload = body if isinstance(body, dict) else {}
    event_id = str(payload.get("event_id") or "").strip()
    action = str(payload.get("action") or "resolve").strip().lower()
    if not event_id:
        handler._send_json({"status": "error", "message": "Field 'event_id' is required."}, status=400)
        return
    new_status = "ACKNOWLEDGED" if action in ("ack", "acknowledged") else "RESOLVED"
    res = observability_brain.resolve_fleet_event(
        db=getattr(srv, "db", None),
        event_id=event_id,
        new_status=new_status,
    )
    status_code = 200 if res.get("status") == "ok" else 400
    handler._send_json(res, status=status_code)


@router.post("/api/observability/thresholds/evaluate")
def post_observability_thresholds_evaluate_endpoint(handler: Any, body: Dict[str, Any]):
    """Harvests live Lead/Lag telemetry across all agents and evaluates every warning/critical/SLO threshold."""
    db_inst = getattr(srv, "db", None)
    reg = getattr(srv, "agent_registry", None)
    harvest_res = observability_brain.harvest_live_telemetry_snapshot(db=db_inst, agent_registry=reg)
    eval_res = observability_brain.evaluate_thresholds_and_emit_alerts(db=db_inst, agent_registry=reg)
    observability_brain.refresh_daily_observability_digest(db=db_inst, agent_registry=reg, force=True)
    handler._send_json({
        "status": "ok",
        "harvested": harvest_res,
        "evaluation": eval_res,
        "events_summary": observability_brain.get_fleet_events_summary(db_inst),
    })


@router.post("/api/observability/hypothesis/test")
def post_observability_hypothesis_test_endpoint(handler: Any, body: Dict[str, Any]):
    """Runs an interactive 5-Gate Correlation-to-Causation proof test on any chosen Lead -> Lag metric pair."""
    payload = body if isinstance(body, dict) else {}
    feature_id = str(payload.get("feature_id") or "").strip()
    lead_feature_id = str(payload.get("lead_feature_id") or feature_id).strip()
    lead_metric = str(payload.get("lead_metric") or "").strip()
    lag_metric = str(payload.get("lag_metric") or "").strip()
    mechanism = str(payload.get("mechanism") or "").strip()
    try:
        expected_sign = int(payload.get("expected_sign", 1))
    except Exception:
        expected_sign = 1
    if not feature_id or not lead_metric or not lag_metric:
        handler._send_json(
            {"status": "error", "message": "Fields 'feature_id', 'lead_metric', and 'lag_metric' are required."},
            status=400,
        )
        return
    res = observability_brain.test_custom_hypothesis(
        db=getattr(srv, "db", None),
        feature_id=feature_id,
        lead_metric=lead_metric,
        lag_metric=lag_metric,
        expected_sign=expected_sign,
        mechanism=mechanism,
        lead_feature_id=lead_feature_id,
        agent_registry=getattr(srv, "agent_registry", None),
    )
    status_code = 200 if res.get("status") == "ok" else 400
    handler._send_json(res, status=status_code)


@router.post("/api/observability/hypothesis/promote")
def post_observability_hypothesis_promote_endpoint(handler: Any, body: Dict[str, Any]):
    """Promotes a tested hypothesis or causal finding directly into the Feature Backlog as a planned improvement."""
    payload = body if isinstance(body, dict) else {}
    feature_id = str(payload.get("feature_id") or "fleet_reliability").strip()
    title = str(payload.get("title") or "").strip()
    description = str(payload.get("description") or "").strip()
    criticality_level = str(payload.get("criticality_level") or "L2").strip()
    remediation_id = str(payload.get("remediation_id") or "").strip()
    if not title:
        handler._send_json({"status": "error", "message": "Field 'title' is required."}, status=400)
        return
    res = observability_brain.promote_hypothesis_to_improvement(
        db=getattr(srv, "db", None),
        feature_id=feature_id,
        title=title,
        description=description,
        criticality_level=criticality_level,
        remediation_id=remediation_id,
    )
    status_code = 200 if res.get("status") == "ok" else 400
    handler._send_json(res, status=status_code)


@router.get("/api/observability/token_efficiency")
@req("REQ-TEF-003", "REQ-TEF-006")
def get_observability_token_efficiency_endpoint(handler: Any, parsed_url: urllib.parse.ParseResult) -> None:
    """Returns PAF deterministic tokens saved vs LLM tokens spent and all Lead/Lag efficiency ratios."""
    qs = urllib.parse.parse_qs(parsed_url.query)
    try:
        days = int((qs.get("window_days") or ["30"])[0])
    except Exception:
        days = 30
    db_inst = getattr(srv, "db", None)
    rep = get_token_efficiency_engine(db=db_inst).get_efficiency_report(window_days=days)
    handler._send_json(rep)


@router.post("/api/observability/token_efficiency/record")
@req("REQ-TEF-001", "REQ-TEF-002", "REQ-TEF-006")
def post_observability_token_efficiency_record_endpoint(handler: Any, body: Dict[str, Any]) -> None:
    """Records a deterministic token-saving event or an LLM token-spend event into the PAF efficiency ledger."""
    payload = body if isinstance(body, dict) else {}
    kind = str(payload.get("kind") or "saved").strip().lower()
    db_inst = getattr(srv, "db", None)
    eng = get_token_efficiency_engine(db=db_inst)
    if kind == "spent":
        rec = eng.record_llm_tokens_spent(
            subsystem=str(payload.get("subsystem") or "custom_agent"),
            model=str(payload.get("model") or "gemini-4-hydrogen-low"),
            tier=str(payload.get("tier") or "BALANCED_VOICE"),
            input_tokens=int(payload.get("input_tokens") or 0),
            output_tokens=int(payload.get("output_tokens") or 0),
            reasoning_tokens=int(payload.get("reasoning_tokens") or 0),
            prompt_chars=int(payload.get("prompt_chars") or 0),
            reply_chars=int(payload.get("reply_chars") or 0),
            compressed_tokens_saved=int(payload.get("compressed_tokens_saved") or 0),
            provider_exact=bool(payload.get("provider_exact", False)),
        )
    else:
        raw_saved = payload.get("saved_tokens")
        rec = eng.record_deterministic_savings(
            category=str(payload.get("category") or "voice_fast_intent"),
            subsystem=str(payload.get("subsystem") or "fleet_core"),
            saved_tokens=int(raw_saved) if raw_saved is not None else None,
            payload_chars=int(payload.get("payload_chars") or 0),
            savings_source=str(payload.get("savings_source") or "deterministic_tier0"),
        )
    handler._send_json({"status": "ok", "recorded": rec, "summary": eng.get_efficiency_report()})


global_router.include_router(router)
