"""
Antigravity Live Stream, Models & Agent Control API endpoints for Personal Agentic Fleet.
"""

import base64
import mimetypes
import os
from pathlib import Path
import re
from typing import Any, Dict
import urllib.parse

from fleet.api.router import router
import fleet.server as srv


@router.get("/api/antigravity/transcript")
def get_transcript(handler: Any, parsed_url: urllib.parse.ParseResult):
    query = urllib.parse.parse_qs(parsed_url.query)
    limit = int(query.get("limit", [50])[0])
    since_step = int(query.get("since_step", [-1])[0])
    since_val = since_step if since_step >= 0 else None
    data = srv.parse_transcript(limit=limit, since_step=since_val)
    handler._send_json(data)


@router.get("/api/antigravity/models")
def get_models(handler: Any, parsed_url: urllib.parse.ParseResult):
    handler._send_json({
        "models": srv.get_available_models(),
        "active_model": srv.get_active_model(),
        "active_effort": srv.get_active_thinking_effort(),
        "ide_sync": srv.get_ide_model_sync_status(),
        "sync_state": srv.get_antigravity_model_sync_state(),
    })


@router.post("/api/antigravity/models")
def post_models(handler: Any, body: Dict[str, Any]):
    if "follow_ide_model" in body and not body.get("model") and not body.get("effort"):
        ide_status = srv.set_follow_ide_model_enabled(bool(body.get("follow_ide_model")))
        handler._send_json({
            "status": "success",
            "model": srv.get_active_model(),
            "active_effort": srv.get_active_thinking_effort(),
            "ide_sync": ide_status,
        })
        return

    model_name = str(body.get("model") or "").strip()
    effort_val = str(body.get("effort") or "").strip() or None
    if "follow_ide_model" in body:
        srv.set_follow_ide_model_enabled(bool(body.get("follow_ide_model")))

    if model_name:
        success = srv.set_active_model(model_name, effort=effort_val)
        resolved = srv.resolve_model_and_effort(srv.get_active_model(), srv.get_active_thinking_effort())
    elif effort_val:
        resolved = srv.set_active_thinking_effort(effort_val)
        success = True
    else:
        success = False
        resolved = srv.resolve_model_and_effort(srv.get_active_model(), srv.get_active_thinking_effort())

    handler._send_json({
        "status": "success" if success else "error",
        "model": srv.get_active_model(),
        "active_effort": srv.get_active_thinking_effort(),
        "resolved": resolved,
        "ide_sync": srv.get_ide_model_sync_status(),
    })


@router.post("/api/antigravity/models/sync")
def post_models_sync(handler: Any, body: Dict[str, Any]):
    raw_interval = body.get("sync_interval_hours")
    if raw_interval is not None and raw_interval != "":
        try:
            srv.set_antigravity_model_sync_interval(float(raw_interval))
        except (TypeError, ValueError):
            pass
    run_sync = bool(body.get("sync_now", True))
    if run_sync:
        srv.sync_antigravity_cli_models(blocking=True, force=True, trigger="manual_ui")
    sync_state = srv.get_antigravity_model_sync_state()
    handler._send_json({
        "status": "success" if not sync_state.get("last_error") else "warning",
        "active_model": srv.get_active_model(),
        "models": srv.get_available_models(),
        "sync_state": sync_state,
    })


@router.get("/api/antigravity/usage")
def get_usage(handler: Any, parsed_url: urllib.parse.ParseResult):
    handler._send_json(srv.get_llm_usage_details())


@router.get("/api/antigravity/tokens")
def get_tokens(handler: Any, parsed_url: urllib.parse.ParseResult):
    query = urllib.parse.parse_qs(parsed_url.query)
    sim = query.get("simulate", [None])[0]
    handler._send_json(srv.get_token_health(simulated_status=sim))


@router.get("/api/antigravity/queue")
def get_queue(handler: Any, parsed_url: urllib.parse.ParseResult):
    handler._send_json(srv.get_agent_status())


@router.get("/api/antigravity/diagnostics")
def get_diagnostics(handler: Any, parsed_url: urllib.parse.ParseResult):
    handler._send_json(srv.get_antigravity_live_diagnostics())


@router.get_prefix("/api/antigravity/media/")
def get_media(handler: Any, path: str, parsed_url: urllib.parse.ParseResult):
    raw_fname = path[len("/api/antigravity/media/"):]
    clean_filename = os.path.basename(urllib.parse.unquote(raw_fname))
    if not re.fullmatch(r"^[a-zA-Z0-9_.-]+$", clean_filename) or clean_filename.startswith("."):
        handler.send_error(400, "Invalid media filename")
        return
    media_path = srv._find_safe_file_in_dir(srv.UPLOADS_DIR, clean_filename, recursive=False)
    if media_path is None:
        t_path = srv.get_active_transcript_path()
        if t_path:
            brain_dir = t_path.parents[2]
            media_path = (
                srv._find_safe_file_in_dir(brain_dir / ".user_uploaded", clean_filename, recursive=False)
                or srv._find_safe_file_in_dir(brain_dir, clean_filename, recursive=False)
            )
    if media_path is not None:
        content_type = mimetypes.guess_type(media_path.name)[0] or "image/png"
        data = media_path.read_bytes()
        handler.send_response(200)
        handler.send_header("Content-Type", content_type)
        handler.send_header("Content-Length", str(len(data)))
        handler.send_header("X-Content-Type-Options", "nosniff")
        handler.send_header("Cache-Control", "private, max-age=3600")
        handler.end_headers()
        handler.wfile.write(data)
    else:
        handler.send_error(404, "Media file not found")


@router.post("/api/antigravity/command")
def post_command(handler: Any, body: Dict[str, Any]):
    cmd = body.get("command", "")
    images = body.get("images", [])
    model = body.get("model", None)
    effort = body.get("effort", None)
    thread_id = str(body.get("thread_id") or "main").strip() or "main"
    voice_origin = bool(body.get("voice_origin", False))
    request_id = str(body.get("request_id") or "").strip()
    try:
        res = srv.execute_dashboard_command(
            cmd,
            images=images,
            model=model,
            voice_origin=voice_origin,
            request_id=request_id,
            thread_id=thread_id,
            effort=effort,
        )
    except TypeError:
        # Preserve compatibility if a unit test monkeypatches execute_dashboard_command with old signature
        res = srv.execute_dashboard_command(cmd, images=images, model=model)
    handler._send_json(res)


@router.get("/api/antigravity/threads")
def get_threads(handler: Any, parsed_url: urllib.parse.ParseResult):
    handler._send_json(srv.list_parallel_threads())


@router.post("/api/antigravity/threads")
def post_threads(handler: Any, body: Dict[str, Any]):
    action = str(body.get("action") or "create").strip().lower()
    tid = str(body.get("thread_id") or "").strip()
    if action == "create":
        created = srv.create_parallel_thread(
            title=str(body.get("title") or ""),
            model=body.get("model"),
            effort=body.get("effort"),
            select=bool(body.get("select", True)),
        )
        handler._send_json({"status": "success", "thread": created, "threads_state": srv.list_parallel_threads()})
        return
    if action == "select":
        handler._send_json(srv.select_parallel_thread(tid or "main"))
        return
    if action == "update":
        updated = srv.update_parallel_thread(
            tid or "main",
            title=body.get("title"),
            model=body.get("model"),
            effort=body.get("effort"),
        )
        handler._send_json({
            "status": "success" if updated else "not_found",
            "thread": updated,
            "threads_state": srv.list_parallel_threads(),
        })
        return
    if action == "clear":
        ok = srv.clear_parallel_thread(tid or "main")
        handler._send_json({"status": "success" if ok else "not_found", "threads_state": srv.list_parallel_threads()})
        return
    if action == "delete":
        ok = srv.delete_parallel_thread(tid)
        handler._send_json({"status": "success" if ok else "error", "threads_state": srv.list_parallel_threads()})
        return
    handler._send_json({"status": "error", "message": f"Unsupported thread action '{action}'"}, 400)


@router.post("/api/antigravity/parallel_dispatch")
def post_parallel_dispatch(handler: Any, body: Dict[str, Any]):
    res = srv.dispatch_parallel_fanout(
        prompt=str(body.get("prompt") or ""),
        models=body.get("models") if isinstance(body.get("models"), list) else None,
        tasks=body.get("tasks") if isinstance(body.get("tasks"), list) else None,
        images=body.get("images") if isinstance(body.get("images"), list) else None,
        select_first_thread=bool(body.get("select_first_thread", True)),
    )
    handler._send_json(res)


_ALLOWED_UPLOAD_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"}
_MAX_UPLOAD_IMAGE_BYTES = 10 * 1024 * 1024


@router.post("/api/antigravity/upload")
def post_upload(handler: Any, body: Dict[str, Any]):
    filename = str(body.get("filename", "") or "uploaded_image.png").strip()
    ext = Path(filename).suffix.lower()
    if ext and ext not in _ALLOWED_UPLOAD_IMAGE_EXTS:
        handler._send_json({"status": "error", "message": f"Unsupported image extension '{ext}'"}, 400)
        return
    b64_data = body.get("data", "")
    if not b64_data and "base64" in body:
        b64_data = body.get("base64", "")
    if "," in b64_data:
        b64_data = b64_data.split(",", 1)[1]
    if len(b64_data) > 14 * 1024 * 1024:
        handler._send_json({"status": "error", "message": "Image exceeds 10 MB upload limit"}, 413)
        return
    try:
        raw_bytes = base64.b64decode(b64_data)
        if len(raw_bytes) > _MAX_UPLOAD_IMAGE_BYTES:
            handler._send_json({"status": "error", "message": "Image exceeds 10 MB upload limit"}, 413)
            return
        res = srv.save_uploaded_image(filename or "uploaded_image.png", raw_bytes)
        handler._send_json({"status": "success", "file": res})
    except ValueError as ve:
        handler._send_json({"status": "error", "message": str(ve)}, 400)
    except Exception:
        handler._send_json({"status": "error", "message": "Invalid upload payload"}, 400)


@router.post("/api/antigravity/queue/cancel")
def cancel_queue(handler: Any, body: Dict[str, Any]):
    queue_id = body.get("id")
    if queue_id is not None:
        cancelled = srv.db.cancel_queued_chat_message(queue_id)
        handler._send_json({"status": "success" if cancelled else "failed", "cancelled": cancelled})
    else:
        handler._send_json({"status": "error", "message": "Missing queue id"}, 400)


@router.post("/api/antigravity/agents/cancel")
def cancel_agent(handler: Any, body: Dict[str, Any]):
    agent_id = str(body.get("agent_id") or "").strip()
    if not agent_id:
        handler._send_json({"status": "error", "message": "Missing agent_id"}, 400)
        return
    res = srv.cancel_running_agent(agent_id)
    handler._send_json(res)


@router.post("/api/antigravity/tokens/resume")
def resume_tokens(handler: Any, body: Dict[str, Any]):
    fallback_model = body.get("fallback_model")
    res = srv.resume_token_exhaustion(fallback_model=fallback_model)
    handler._send_json(res)


@router.post("/api/antigravity/fast_track")
def post_fast_track(handler: Any, body: Dict[str, Any]):
    res = srv.fast_track_queue()
    handler._send_json(res)


@router.post("/api/antigravity/parallel_limit")
def post_parallel_limit(handler: Any, body: Dict[str, Any]):
    limit = int(body.get("limit", 4))
    updated = srv.set_max_parallel_agents(limit)
    handler._send_json({"status": "success", "max_parallel_agents": updated})


@router.post("/api/antigravity/tokens/simulate")
def post_simulate_tokens(handler: Any, body: Dict[str, Any]):
    sim_status = body.get("status", "exhausted")
    if sim_status == "clear":
        srv.db.set_setting("token_exhaustion_override", "")
        srv.AGENT_STATE["status"] = "idle"
        handler._send_json({"status": "cleared", "override": ""})
    else:
        srv.db.set_setting("token_exhaustion_override", sim_status)
        if sim_status == "exhausted":
            srv.handle_token_exhaustion(reason=body.get("reason", "Simulated token exhaustion"))
        handler._send_json({"status": "simulated", "override": sim_status})


@router.get("/api/voice/turbo/status")
def get_voice_turbo_status(handler: Any, parsed_url: urllib.parse.ParseResult):
    from fleet.core.voice_turbo_router import get_voice_turbo_router

    handler._send_json(get_voice_turbo_router().get_status_snapshot())


@router.post("/api/voice/turbo/prewarm")
def post_voice_turbo_prewarm(handler: Any, body: Dict[str, Any]):
    from fleet.core.voice_turbo_router import get_voice_turbo_router, score_voice_prompt_complexity

    payload = body if isinstance(body, dict) else {}
    transcript = str(payload.get("transcript") or payload.get("command") or "").strip()
    ctx_msgs = payload.get("context_messages") if isinstance(payload.get("context_messages"), list) else []
    routing_hint = None
    target_model = payload.get("model")
    if transcript:
        routing_hint = score_voice_prompt_complexity(
            prompt=transcript,
            context_messages=ctx_msgs,
            active_tab=str(payload.get("active_tab") or "overview"),
        )
        if not target_model and routing_hint.get("tier") == "FAST_VOICE":
            target_model = routing_hint.get("selected_model")
    warm_res = get_voice_turbo_router().warm_pool.prewarm_async(model=str(target_model) if target_model else None)
    handler._send_json({
        "status": warm_res.get("status", "ok"),
        "warm_pool": warm_res,
        "routing_hint": routing_hint,
    })


@router.post("/api/voice/antigravity_fast")
def post_voice_antigravity_fast(handler: Any, body: Dict[str, Any]):
    from fleet.core.voice_turbo_router import get_voice_turbo_router

    payload = body if isinstance(body, dict) else {}
    prompt = str(payload.get("transcript") or payload.get("command") or payload.get("prompt") or "").strip()
    if not prompt:
        handler._send_json({"status": "error", "message": "Empty voice prompt"}, 400)
        return
    res = get_voice_turbo_router().execute_voice_antigravity_fast(
        prompt=prompt,
        context_messages=payload.get("context_messages") if isinstance(payload.get("context_messages"), list) else [],
        active_tab=str(payload.get("active_tab") or "overview"),
        images=payload.get("images") if isinstance(payload.get("images"), list) else None,
        requested_model=payload.get("model"),
        concise_mode=bool(payload.get("concise_mode", True)),
        request_id=str(payload.get("request_id") or ""),
    )
    handler._send_json(res)


@router.post("/api/voice/antigravity_stream")
def post_voice_antigravity_stream(handler: Any, body: Dict[str, Any]):
    """
    Single-Hop Streaming NDJSON Voice-to-Antigravity Endpoint (`SDD-VOICE-TURBO-008`):
    Emits `route` -> incremental `clause` (urgent Clause #0 for instant TTFA!) -> `delta` -> `done`
    directly over one open HTTP stream without browser polling loops.
    """
    import json as _json
    import threading as _threading
    from fleet.core.voice_turbo_router import get_voice_turbo_router

    payload = body if isinstance(body, dict) else {}
    prompt = str(payload.get("transcript") or payload.get("command") or payload.get("prompt") or "").strip()
    if not prompt:
        handler._send_json({"status": "error", "message": "Empty voice prompt"}, 400)
        return

    cancel_ev = _threading.Event()
    handler.send_response(200)
    handler.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
    handler.send_header("Cache-Control", "no-cache, no-transform")
    handler.send_header("X-Accel-Buffering", "no")
    if hasattr(handler, "_send_security_headers"):
        handler._send_security_headers()
    handler.end_headers()

    vtr = get_voice_turbo_router()
    try:
        for ev in vtr.execute_voice_antigravity_stream(
            prompt=prompt,
            context_messages=payload.get("context_messages") if isinstance(payload.get("context_messages"), list) else [],
            active_tab=str(payload.get("active_tab") or "overview"),
            images=payload.get("images") if isinstance(payload.get("images"), list) else None,
            requested_model=payload.get("model"),
            concise_mode=bool(payload.get("concise_mode", True)),
            request_id=str(payload.get("request_id") or ""),
            cancel_event=cancel_ev,
        ):
            line_bytes = (_json.dumps(ev, ensure_ascii=False) + "\n").encode("utf-8")
            handler.wfile.write(line_bytes)
            if hasattr(handler.wfile, "flush"):
                handler.wfile.flush()
    except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
        cancel_ev.set()
