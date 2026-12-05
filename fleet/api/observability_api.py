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
from fleet.api.router import ApiRouter
from fleet.core.observability_brain import observability_brain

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
    handler._send_json(digest)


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
