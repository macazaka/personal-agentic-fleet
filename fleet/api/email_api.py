"""
Email Intelligence & Unsubscribe API endpoints for Personal Agentic Fleet.
"""

from typing import Any, Dict
import urllib.parse
from fleet.api.router import router
from fleet.core.event_bus import FleetEvent
import fleet.server as srv


@router.get("/api/emails")
def get_emails(handler: Any, parsed_url: urllib.parse.ParseResult):
    query = urllib.parse.parse_qs(parsed_url.query)
    force = query.get("force_refresh", ["false"])[0].lower() in ("true", "1")
    res = srv.bus.dispatch(FleetEvent(
        sender="WebDashboard",
        target="email",
        action="CLASSIFY_RECENT",
        payload={"dry_run": True, "force_refresh": force}
    ))
    if res.get("status") == "success":
        handler._send_json(res["data"])
    else:
        handler._send_json({"error": res.get("message")}, 500)


@router.get("/api/emails/body")
def get_email_body(handler: Any, parsed_url: urllib.parse.ParseResult):
    q_params = urllib.parse.parse_qs(parsed_url.query)
    msg_id = q_params.get("id", [""])[0]
    from fleet.integrations.gmail_client import gmail_manager
    res = gmail_manager.get_email_full_body(msg_id)
    handler._send_json(res)


@router.post("/api/emails/sync")
def sync_emails(handler: Any, body: Dict[str, Any]):
    auto_archive = body.get("auto_archive_ignore", False)
    force_refresh = body.get("force_refresh", False)
    move_to_folders = body.get("move_to_folders", None)
    auto_draft_respond = body.get("auto_draft_respond", None)
    res = srv.bus.dispatch(FleetEvent(
        sender="WebDashboard",
        target="email",
        action="CLASSIFY_RECENT",
        payload={
            "dry_run": False,
            "auto_archive_ignore": auto_archive,
            "force_refresh": force_refresh,
            "move_to_folders": move_to_folders,
            "auto_draft_respond": auto_draft_respond,
        }
    ))
    if res.get("status") == "success":
        from fleet.core.briefing import invalidate_briefing_cache
        invalidate_briefing_cache()
        handler._send_json(res["data"])
    else:
        handler._send_json({"error": res.get("message")}, 500)


@router.post("/api/emails/move")
def move_email_to_folder(handler: Any, body: Dict[str, Any]):
    """Upgrade #1: Move a single email to Meetings/Respond/Note/FYI/Ignore label in Gmail & SQLite."""
    msg_id = str(body.get("id") or body.get("message_id") or "").strip()
    target_cat = body.get("target_category") if body.get("target_category") is not None else body.get("category_id")
    if not msg_id or target_cat is None:
        handler._send_json({"error": "Missing email id or target_category"}, 400)
        return
    res = srv.bus.dispatch(FleetEvent(
        sender="WebDashboard",
        target="email",
        action="MOVE_EMAIL",
        payload={
            "message_id": msg_id,
            "target_category": target_cat,
            "remove_from_inbox": bool(body.get("remove_from_inbox", True)),
            "learn_rule": bool(body.get("learn_rule", False)),
            "auto_draft_if_respond": bool(body.get("auto_draft_if_respond", True)),
        }
    ))
    if res.get("status") == "success":
        from fleet.core.briefing import invalidate_briefing_cache
        invalidate_briefing_cache()
        handler._send_json(res["data"])
    else:
        handler._send_json({"error": res.get("message")}, 500)


@router.post("/api/emails/move_all")
def move_all_emails_to_folders(handler: Any, body: Dict[str, Any]):
    """Upgrade #1: Batch move all classified emails into their assigned Gmail folder labels."""
    res = srv.bus.dispatch(FleetEvent(
        sender="WebDashboard",
        target="email",
        action="MOVE_ALL",
        payload={"remove_from_inbox": bool(body.get("remove_from_inbox", True))}
    ))
    if res.get("status") == "success":
        from fleet.core.briefing import invalidate_briefing_cache
        invalidate_briefing_cache()
        handler._send_json(res["data"])
    else:
        handler._send_json({"error": res.get("message")}, 500)


@router.post("/api/emails/draft_reply")
def draft_reply_endpoint(handler: Any, body: Dict[str, Any]):
    """Upgrade #2: Generate or update a threaded reply draft and store it directly in Gmail Drafts."""
    msg_id = str(body.get("id") or body.get("message_id") or "").strip()
    if not msg_id:
        handler._send_json({"error": "Missing email id"}, 400)
        return
    res = srv.bus.dispatch(FleetEvent(
        sender="WebDashboard",
        target="email",
        action="DRAFT_REPLY",
        payload={
            "message_id": msg_id,
            "tone": str(body.get("tone") or "professional"),
            "custom_body": body.get("draft_body") if "draft_body" in body else body.get("custom_body"),
            "custom_subject": body.get("draft_subject") if "draft_subject" in body else body.get("custom_subject"),
            "force_regenerate": bool(body.get("force_regenerate", False)),
        }
    ))
    if res.get("status") == "success":
        from fleet.core.briefing import invalidate_briefing_cache
        invalidate_briefing_cache()
        handler._send_json(res["data"])
    else:
        handler._send_json({"error": res.get("message")}, 500)


@router.post("/api/emails/draft_respond_batch")
def draft_respond_batch_endpoint(handler: Any, body: Dict[str, Any]):
    """Upgrade #2: Auto-draft replies in Gmail Drafts for all emails classified as Respond."""
    res = srv.bus.dispatch(FleetEvent(
        sender="WebDashboard",
        target="email",
        action="DRAFT_RESPOND_BATCH",
        payload={
            "tone": str(body.get("tone") or "professional"),
            "only_missing": bool(body.get("only_missing", True)),
        }
    ))
    if res.get("status") == "success":
        from fleet.core.briefing import invalidate_briefing_cache
        invalidate_briefing_cache()
        handler._send_json(res["data"])
    else:
        handler._send_json({"error": res.get("message")}, 500)


@router.post("/api/emails/followup")
def set_email_followup_endpoint(handler: Any, body: Dict[str, Any]):
    """Upgrade #7: Update follow-up state (needs_reply, draft_ready, snoozed, done) with optional snooze."""
    msg_id = str(body.get("id") or body.get("message_id") or "").strip()
    status_val = str(body.get("followup_status") or "done").strip()
    if not msg_id:
        handler._send_json({"error": "Missing email id"}, 400)
        return
    res = srv.bus.dispatch(FleetEvent(
        sender="WebDashboard",
        target="email",
        action="SET_FOLLOWUP",
        payload={
            "message_id": msg_id,
            "followup_status": status_val,
            "snooze_hours": int(body.get("snooze_hours") or 0),
        }
    ))
    if res.get("status") == "success":
        from fleet.core.briefing import invalidate_briefing_cache
        invalidate_briefing_cache()
        handler._send_json(res["data"])
    else:
        handler._send_json({"error": res.get("message")}, 500)


@router.get("/api/emails/analytics")
def get_email_analytics_endpoint(handler: Any, parsed_url: urllib.parse.ParseResult):
    """Upgrade #9 & #10: Returns Inbox Health Score, reply SLA backlog, draft status & noisy sender rollup."""
    try:
        from fleet.integrations.gmail_client import gmail_manager
        analytics = srv.db.get_email_intelligence_analytics()
        analytics["connected_to_live_gmail"] = gmail_manager.is_connected
        analytics["automation_prefs"] = gmail_manager._get_email_automation_prefs()
        handler._send_json(analytics)
    except Exception as exc:
        handler._send_json({"error": str(exc)}, 500)


@router.get("/api/emails/rules")
def get_email_rules_endpoint(handler: Any, parsed_url: urllib.parse.ParseResult):
    """Upgrade #4: Lists learned & user-defined VIP / folder routing rules."""
    try:
        handler._send_json({"rules": srv.db.list_email_rules()})
    except Exception as exc:
        handler._send_json({"error": str(exc)}, 500)


@router.post("/api/emails/rules")
def upsert_email_rule_endpoint(handler: Any, body: Dict[str, Any]):
    """Upgrade #4: Creates or updates a VIP or custom sender/domain/subject routing rule."""
    match_type = str(body.get("match_type") or "sender").strip().lower()
    match_value = str(body.get("match_value") or "").strip()
    if not match_value:
        handler._send_json({"error": "Missing match_value"}, 400)
        return
    from fleet.integrations.email_classifier import CATEGORIES, CATEGORY_NAME_TO_ID
    raw_cat = body.get("target_category_id") if body.get("target_category_id") is not None else body.get("target_category")
    if isinstance(raw_cat, int) and raw_cat in CATEGORIES:
        cat_id = raw_cat
    elif str(raw_cat or "").isdigit() and int(str(raw_cat)) in CATEGORIES:
        cat_id = int(str(raw_cat))
    else:
        cat_id = CATEGORY_NAME_TO_ID.get(str(raw_cat or "Respond").strip().lower(), 1)
    rule_id = srv.db.upsert_email_rule(
        match_type=match_type,
        match_value=match_value,
        target_category_id=cat_id,
        target_category_name=CATEGORIES[cat_id],
        is_vip=bool(body.get("is_vip", False)),
        auto_move=bool(body.get("auto_move", True)),
        auto_draft=bool(body.get("auto_draft", cat_id == 1)),
    )
    handler._send_json({"status": "saved", "id": rule_id, "rules": srv.db.list_email_rules()})


@router.post("/api/emails/rules/delete")
def delete_email_rule_endpoint(handler: Any, body: Dict[str, Any]):
    """Upgrade #4: Deletes a custom email routing rule."""
    rule_id = int(body.get("id") or body.get("rule_id") or 0)
    if rule_id <= 0:
        handler._send_json({"error": "Missing rule id"}, 400)
        return
    deleted = srv.db.delete_email_rule(rule_id)
    handler._send_json({"status": "deleted" if deleted else "not_found", "rules": srv.db.list_email_rules()})


@router.post("/api/emails/bulk_action")
def bulk_email_sender_action_endpoint(handler: Any, body: Dict[str, Any]):
    """Upgrade #9: 1-click bulk cleanup for a noisy sender (move_ignore or unsubscribe_all)."""
    sender = str(body.get("sender") or "").strip()
    bulk_action = str(body.get("action") or "move_ignore").strip()
    if not sender:
        handler._send_json({"error": "Missing sender"}, 400)
        return
    res = srv.bus.dispatch(FleetEvent(
        sender="WebDashboard",
        target="email",
        action="BULK_SENDER_ACTION",
        payload={"sender": sender, "bulk_action": bulk_action},
    ))
    if res.get("status") == "success":
        handler._send_json(res["data"])
    else:
        handler._send_json({"error": res.get("message")}, 500)


@router.post("/api/emails/preferences")
def update_email_preferences_endpoint(handler: Any, body: Dict[str, Any]):
    """Updates Email Intelligence automation toggles (auto-move, auto-draft, label style, tone, signature)."""
    allowed = {
        "email_auto_move_labels",
        "email_auto_draft_respond",
        "email_label_style",
        "email_draft_tone",
        "email_reply_signature",
        "gmail_vip_senders",
    }
    updated: Dict[str, str] = {}
    for k, v in body.items():
        if k in allowed:
            val_str = ("true" if v else "false") if isinstance(v, bool) else str(v).strip()
            srv.db.set_setting(k, val_str)
            updated[k] = val_str
    from fleet.integrations.gmail_client import gmail_manager
    if "email_label_style" in updated and gmail_manager.is_connected:
        gmail_manager.label_ids.clear()
        gmail_manager._ensure_labels_exist()
    handler._send_json({"status": "updated", "updated": updated, "automation_prefs": gmail_manager._get_email_automation_prefs()})


@router.get("/api/emails/backfill/status")
def get_email_backfill_status_endpoint(handler: Any, parsed_url: urllib.parse.ParseResult):
    """Returns multi-day Gmail backfill progress, per-month stats (Dec/Nov/Oct), daily API quota & error diagnostics."""
    try:
        res = srv.bus.dispatch(FleetEvent(
            sender="WebDashboard",
            target="email",
            action="BACKFILL_STATUS",
            payload={},
        ))
        if res.get("status") == "success":
            handler._send_json(res["data"])
        else:
            handler._send_json({"status": "error", "error": res.get("message", "Unknown backfill status error")}, 500)
    except Exception as exc:
        handler._send_json({"status": "error", "error": str(exc)}, 500)


@router.post("/api/emails/backfill/start")
def start_email_backfill_endpoint(handler: Any, body: Dict[str, Any]):
    """Starts or resumes a quota-paced multi-day Gmail backfill batch (default: current month + 2 prior months)."""
    try:
        res = srv.bus.dispatch(FleetEvent(
            sender="WebDashboard",
            target="email",
            action="BACKFILL_START",
            payload={
                "months_back": int(body.get("months_back", 2)),
                "batch_size": int(body.get("batch_size", 50)),
                "daily_api_budget": int(body.get("daily_api_budget", 400)),
                "move_to_folders": bool(body.get("move_to_folders", True)),
                "auto_draft_respond": bool(body.get("auto_draft_respond", True)),
                "reset": bool(body.get("reset", False)),
            },
        ))
        if res.get("status") == "success":
            from fleet.core.briefing import invalidate_briefing_cache
            invalidate_briefing_cache()
            handler._send_json(res["data"])
        else:
            handler._send_json({"status": "error", "error": res.get("message", "Backfill start failed")}, 500)
    except Exception as exc:
        handler._send_json({"status": "error", "error": str(exc)}, 500)


@router.post("/api/emails/backfill/pause")
def pause_email_backfill_endpoint(handler: Any, body: Dict[str, Any]):
    """Pauses an active multi-day Gmail backfill while preserving exact pagination cursor."""
    try:
        res = srv.bus.dispatch(FleetEvent(
            sender="WebDashboard",
            target="email",
            action="BACKFILL_PAUSE",
            payload={},
        ))
        if res.get("status") == "success":
            handler._send_json(res["data"])
        else:
            handler._send_json({"status": "error", "error": res.get("message", "Backfill pause failed")}, 500)
    except Exception as exc:
        handler._send_json({"status": "error", "error": str(exc)}, 500)


@router.post("/api/emails/reconnect")
def reconnect_gmail_endpoint(handler: Any, body: Dict[str, Any]):
    """Re-checks or refreshes Gmail OAuth credentials without blocking and returns structured auth diagnostics."""
    try:
        res = srv.bus.dispatch(FleetEvent(
            sender="WebDashboard",
            target="email",
            action="RECONNECT",
            payload={},
        ))
        if res.get("status") == "success":
            handler._send_json(res["data"])
        else:
            handler._send_json({"status": "error", "error": res.get("message", "Gmail reconnect failed")}, 500)
    except Exception as exc:
        handler._send_json({"status": "error", "error": str(exc)}, 500)


@router.get("/api/emails/auth_health")
def get_gmail_auth_health_endpoint(handler: Any, parsed_url: urllib.parse.ParseResult):
    """Returns proactive Gmail OAuth token health, age, 7-day Testing-mode detection & re-auth status."""
    try:
        from fleet.integrations.gmail_client import gmail_manager
        qs = urllib.parse.parse_qs(parsed_url.query or "")
        run_keepalive = str((qs.get("refresh") or ["0"])[0]).strip().lower() in ("1", "true", "yes")
        handler._send_json(gmail_manager.proactive_health_and_keepalive(dry_check=not run_keepalive))
    except Exception as exc:
        handler._send_json({"status": "error", "error": str(exc)}, 500)


@router.post("/api/emails/reauthorize")
def post_reauthorize_gmail_endpoint(handler: Any, body: Dict[str, Any]):
    """1-Click Dashboard Browser OAuth Re-Authorization: opens Google Sign-In directly & auto-resumes backfill."""
    try:
        from fleet.integrations.gmail_client import gmail_manager
        res = gmail_manager.start_interactive_reauth_background()
        status_code = 200 if res.get("status") in ("launched", "in_progress", "connected") else 400
        handler._send_json(res, status=status_code)
    except Exception as exc:
        handler._send_json({"status": "error", "error": str(exc)}, 500)


@router.get("/api/oauth/google/status")
def get_byo_google_oauth_status(handler: Any, parsed_url: urllib.parse.ParseResult):
    """Returns per-laptop Bring-Your-Own Google OAuth 2.0 Client isolation & DPAPI vault status."""
    _ = parsed_url
    try:
        from fleet.integrations.google_oauth_vault import GoogleOAuthClientVault
        handler._send_json(GoogleOAuthClientVault().get_oauth_isolation_status())
    except Exception as exc:
        handler._send_json({"status": "error", "error": str(exc)}, 500)


@router.post("/api/oauth/google/configure")
def post_byo_google_oauth_configure(handler: Any, body: Dict[str, Any]):
    """Saves & DPAPI-encrypts the user's own Google Cloud OAuth 2.0 Desktop Client into their local laptop vault."""
    try:
        from fleet.integrations.google_oauth_vault import GoogleOAuthClientVault
        raw_json = body.get("credentials_json")
        client_id = str(body.get("client_id") or "").strip()
        client_secret = str(body.get("client_secret") or "").strip()
        project_id = str(body.get("project_id") or "").strip()
        reset_tokens = bool(body.get("reset_existing_tokens", True))
        res = GoogleOAuthClientVault().configure_user_oauth_client(
            raw_credentials_json=raw_json,
            client_id=client_id,
            client_secret=client_secret,
            project_id=project_id,
            reset_existing_tokens=reset_tokens,
        )
        srv.db.log_activity(
            "User",
            "byo_google_oauth_configured",
            f"Configured per-laptop DPAPI-encrypted Google OAuth Client ({res['masked_client_id']})",
        )
        handler._send_json(res)
    except ValueError as exc:
        handler._send_json({"status": "error", "error": str(exc)}, 400)
    except Exception as exc:
        handler._send_json({"status": "error", "error": str(exc)}, 500)


@router.post("/api/oauth/google/reset")
def post_byo_google_oauth_reset(handler: Any, body: Dict[str, Any]):
    """Wipes local Google OAuth Client & tokens from this laptop."""
    try:
        from fleet.integrations.google_oauth_vault import GoogleOAuthClientVault
        wipe_tok = bool(body.get("wipe_tokens", True))
        res = GoogleOAuthClientVault().reset_local_oauth_vault(wipe_tokens=wipe_tok)
        srv.db.log_activity("User", "byo_google_oauth_reset", "Reset local Google OAuth Client & tokens on this laptop")
        handler._send_json(res)
    except Exception as exc:
        handler._send_json({"status": "error", "error": str(exc)}, 500)


@router.post("/api/emails/unsubscribe")
def unsubscribe_email(handler: Any, body: Dict[str, Any]):
    msg_id = body.get("id")
    if not msg_id:
        handler._send_json({"error": "Missing email id"}, 400)
        return
    res = srv.bus.dispatch(FleetEvent(
        sender="WebDashboard",
        target="email",
        action="UNSUBSCRIBE",
        payload={
            "message_id": msg_id,
            "url": body.get("url"),
            "type": body.get("type", "http"),
            "sender": body.get("sender", ""),
            "subject": body.get("subject", "")
        }
    ))
    if res.get("status") == "success":
        handler._send_json(res["data"])
    else:
        handler._send_json({"error": res.get("message")}, 500)


@router.get("/api/emails/proposals")
def get_email_proposals_endpoint(handler: Any, parsed_url: urllib.parse.ParseResult):
    """
    Discovers and returns AFCC tracking additions (`track_addition`) and new agent proposals
    (`new_agent`) from classified emails and pre-scanned CLEAN attachments, registering
    pending items in `feature_backlog` with `status="Unapproved"`.
    """
    try:
        from fleet.integrations.email_intelligence_proposals import (
            discover_email_and_attachment_proposals,
        )
        res = discover_email_and_attachment_proposals(db=srv.db)
        handler._send_json(res)
    except Exception as exc:
        handler._send_json({"error": str(exc)}, 500)


@router.post("/api/emails/proposals/approve")
def approve_email_proposal_endpoint(handler: Any, body: Dict[str, Any]):
    """
    Approves an `Unapproved` email/attachment proposal after verifying its attachment virus scan
    is CLEAN, implements the new agent or tracking task, and updates its Feature Backlog status
    from `Unapproved` -> `Completed`.
    """
    proposal_id = str(body.get("proposal_id") or body.get("id") or "").strip()
    backlog_id = int(body.get("backlog_id") or 0)
    if not proposal_id and backlog_id <= 0:
        handler._send_json({"error": "Missing 'proposal_id' or 'backlog_id'."}, 400)
        return
    try:
        from fleet.integrations.email_intelligence_proposals import approve_email_proposal
        res = approve_email_proposal(
            proposal_id=proposal_id,
            db=srv.db,
            registry=getattr(srv, "agent_registry", None),
            backlog_id=backlog_id,
        )
        handler._send_json(res)
    except KeyError as exc:
        handler._send_json({"error": str(exc)}, 404)
    except ValueError as exc:
        handler._send_json({"error": str(exc)}, 400)
    except Exception as exc:
        handler._send_json({"error": str(exc)}, 500)


@router.post("/api/emails/proposals/reject")
def reject_email_proposal_endpoint(handler: Any, body: Dict[str, Any]):
    """
    Rejects/defers an `Unapproved` email/attachment proposal and marks its Feature Backlog item `Deferred`.
    """
    proposal_id = str(body.get("proposal_id") or body.get("id") or "").strip()
    backlog_id = int(body.get("backlog_id") or 0)
    if not proposal_id and backlog_id <= 0:
        handler._send_json({"error": "Missing 'proposal_id' or 'backlog_id'."}, 400)
        return
    try:
        from fleet.integrations.email_intelligence_proposals import reject_email_proposal
        res = reject_email_proposal(
            proposal_id=proposal_id,
            db=srv.db,
            backlog_id=backlog_id,
        )
        handler._send_json(res)
    except KeyError as exc:
        handler._send_json({"error": str(exc)}, 404)
    except Exception as exc:
        handler._send_json({"error": str(exc)}, 500)


@router.post("/api/emails/attachments/scan")
def scan_email_attachment_endpoint(handler: Any, body: Dict[str, Any]):
    """
    Executes the 4-Layer Pre-Download / Pre-Use Antivirus & Malware Scanner on an attachment payload.
    """
    filename = str(body.get("filename") or "attachment.bin").strip()
    content_base64 = str(body.get("content_base64") or "").strip()
    text_content = str(body.get("text_content") or "").strip()
    mime_type = str(body.get("mime_type") or "application/octet-stream").strip()
    run_os_av = bool(body.get("run_os_av", False))

    raw_bytes = text_content.encode("utf-8") if text_content and not content_base64 else None
    try:
        from fleet.integrations.email_intelligence_proposals import scan_email_attachment_security
        res = scan_email_attachment_security(
            filename=filename,
            content_bytes=raw_bytes,
            content_base64=content_base64,
            mime_type=mime_type,
            run_os_av=run_os_av,
        )
        handler._send_json(res)
    except Exception as exc:
        handler._send_json({"error": str(exc)}, 500)


