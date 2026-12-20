"""
AFCC Skydive Copilot REST API endpoints for Personal Agentic Fleet.
Exposes live differential desktop stream, speed/safety profile controls,
unified voice+text directives, interactive overlays, HITL action approval,
and instant Double-Escape / Emergency Stop kill switch.
"""

from typing import Any, Dict
import urllib.parse

from fleet.api.router import router
from fleet.core.skydive_engine import skydive_engine


@router.get("/api/skydive/state")
def get_skydive_state(handler: Any, parsed_url: urllib.parse.ParseResult):
    query = urllib.parse.parse_qs(parsed_url.query)
    include_frame = query.get("frame", ["1"])[0] != "0"
    handler._send_json(skydive_engine.get_state(include_frame=include_frame))


@router.post("/api/skydive/start")
def post_skydive_start(handler: Any, body: Dict[str, Any]):
    profile_id = body.get("profile_id")
    dry_run = body.get("dry_run")
    res = skydive_engine.start_session(
        profile_id=str(profile_id) if profile_id else None,
        dry_run=bool(dry_run) if dry_run is not None else None,
    )
    handler._send_json({"status": "started", "state": res})


@router.post("/api/skydive/stop")
def post_skydive_stop(handler: Any, body: Dict[str, Any]):
    reason = str(body.get("reason") or "dashboard_emergency_stop")
    res = skydive_engine.emergency_stop(reason=reason)
    handler._send_json(res)


@router.post("/api/skydive/config")
def post_skydive_config(handler: Any, body: Dict[str, Any]):
    denylist = body.get("app_denylist")
    if isinstance(denylist, str):
        denylist = [x.strip() for x in denylist.split(",") if x.strip()]
    res = skydive_engine.configure(
        profile_id=str(body["profile_id"]) if body.get("profile_id") else None,
        dry_run=bool(body["dry_run"]) if "dry_run" in body else None,
        max_actions_per_session=int(body["max_actions_per_session"]) if body.get("max_actions_per_session") is not None else None,
        custom_instructions=str(body["custom_instructions"]) if "custom_instructions" in body else None,
        app_denylist=denylist if isinstance(denylist, list) else None,
        native_overlay=bool(body["native_overlay"]) if "native_overlay" in body else None,
    )
    handler._send_json({"status": "updated", "state": res})


@router.post("/api/skydive/capture")
def post_skydive_capture(handler: Any, body: Dict[str, Any]):
    frame = skydive_engine.capture_once()
    handler._send_json({"status": "ok" if frame.get("ok") else "error", "frame": frame})


@router.post("/api/skydive/directive")
def post_skydive_directive(handler: Any, body: Dict[str, Any]):
    directive = str(body.get("directive") or "").strip()
    source = str(body.get("source") or "text")
    redirect = bool(body.get("redirect", True))
    res = skydive_engine.submit_directive(directive, source=source, redirect=redirect)
    handler._send_json(res)


@router.post("/api/skydive/overlay")
def post_skydive_overlay(handler: Any, body: Dict[str, Any]):
    if body.get("clear"):
        cleared = skydive_engine.overlays.clear()
        handler._send_json({"status": "cleared", "cleared": cleared, "overlays": []})
        return
    ann = skydive_engine.overlays.add_annotation(
        x=int(body.get("x", 240)),
        y=int(body.get("y", 160)),
        width=int(body.get("width", 280)),
        height=int(body.get("height", 68)),
        label=str(body.get("label") or "Skydive Visual Guide"),
        step_num=int(body["step_num"]) if body.get("step_num") is not None else None,
        color=str(body.get("color") or "#00f2fe"),
        ttl_sec=float(body.get("ttl_sec", 12.0)),
    )
    handler._send_json({"status": "created", "overlay": ann, "overlays": skydive_engine.overlays.list_active()})


@router.post("/api/skydive/hitl")
def post_skydive_hitl(handler: Any, body: Dict[str, Any]):
    item_id = str(body.get("id") or "").strip()
    approve = bool(body.get("approve", False))
    res = skydive_engine.resolve_hitl(item_id, approve=approve)
    handler._send_json(res)
