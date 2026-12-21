"""
Feature Backlog & Multi-Developer GitHub Backlog Sync API endpoints for Personal Agentic Fleet.
Traces to: `REQ-GHB-001`, `REQ-GHB-002`, `REQ-GHB-003`, `REQ-GHB-005`.
"""

from typing import Any, Dict, List, Optional
import urllib.parse

from fleet.api.router import router
from fleet.core.db.backlog import DEFAULT_GITHUB_USER
from fleet.sdd import req
from fleet.sdd.backlog_fasttrack import BacklogFastTrackEngine
from fleet.sdd.github_backlog_sync import GitHubBacklogSyncEngine
import fleet.server as srv


def _get_fasttrack_specs_root() -> Any:
    return None


@router.get("/api/backlog")
@req("REQ-GHB-001", "REQ-GHB-005")
def get_backlog(handler: Any, parsed_url: urllib.parse.ParseResult):
    query = urllib.parse.parse_qs(parsed_url.query)
    status_filter = query.get("status", [None])[0]
    cat_filter = query.get("category", [None])[0]
    ver_filter = query.get("target_version", [None])[0]
    prio_filter = query.get("priority", [None])[0]
    dev_filter = query.get("github_user", [None])[0]
    items = srv.db.list_feature_backlog_items(
        status=status_filter,
        category=cat_filter,
        target_version=ver_filter,
        priority=prio_filter,
        github_user=dev_filter,
    )
    stats = srv.db.get_feature_backlog_stats()
    handler._send_json({"items": items, "stats": stats})


@router.post("/api/backlog")
@req("REQ-GHB-001", "REQ-GHB-005")
def add_backlog_item(handler: Any, body: Dict[str, Any]):
    title = str(body.get("title") or "").strip()
    if not title:
        handler._send_json({"error": "Title required"}, 400)
        return
    desc = str(body.get("description") or "")
    cat = str(body.get("category") or "Core")
    priority = str(body.get("priority") or "P2")
    status = str(body.get("status") or "Idea")
    ver = str(body.get("target_version") or "v2.26.0")
    gh_user = str(body.get("github_user") or DEFAULT_GITHUB_USER).strip() or DEFAULT_GITHUB_USER
    dev_ini = str(body.get("developer_initials") or "").strip()
    item_id = srv.db.add_feature_backlog_item(
        title=title,
        description=desc,
        category=cat,
        priority=priority,
        status=status,
        target_version=ver,
        github_user=gh_user,
        developer_initials=dev_ini,
    )
    created = srv.db.get_feature_backlog_item(item_id) if item_id > 0 else None
    bcode = str(created.get("backlog_code") or "") if isinstance(created, dict) else ""
    srv.db.log_activity("User", "backlog_add", f"Added backlog feature [{bcode}]: {title} ({priority}, @{gh_user})")
    handler._send_json(
        {
            "status": "created",
            "id": item_id,
            "backlog_code": bcode,
            "item": created,
        }
    )


@router.post("/api/backlog/update")
@req("REQ-GHB-001", "REQ-GHB-005")
def update_backlog_item(handler: Any, body: Dict[str, Any]):
    item_id = body.get("id")
    if not item_id:
        handler._send_json({"error": "Item ID required"}, 400)
        return
    int_id = int(item_id)
    up_data = {k: v for k, v in body.items() if k != "id"}
    existing = srv.db.get_feature_backlog_item(int_id)
    if (
        isinstance(existing, dict)
        and int(existing.get("github_issue_number") or 0) > 0
        and "github_sync_state" not in up_data
    ):
        up_data["github_sync_state"] = "pending_push"
    ok = srv.db.update_feature_backlog_item(int_id, **up_data)
    updated_item = srv.db.get_feature_backlog_item(int_id) if ok else None
    handler._send_json(
        {
            "status": "updated" if ok else "not_found",
            "success": ok,
            "item": updated_item,
        }
    )


@router.post("/api/backlog/delete")
def delete_backlog_item(handler: Any, body: Dict[str, Any]):
    item_id = body.get("id")
    if not item_id:
        handler._send_json({"error": "Item ID required"}, 400)
        return
    ok = srv.db.delete_feature_backlog_item(int(item_id))
    handler._send_json({"status": "deleted" if ok else "not_found", "success": ok})


@router.post("/api/backlog/github_sync")
@req("REQ-GHB-002", "REQ-GHB-005")
def post_backlog_github_sync(handler: Any, body: Dict[str, Any]):
    mode = str(body.get("mode") or "bidirectional").strip()
    if mode not in ("manifest_only", "pull_and_manifest", "bidirectional"):
        mode = "bidirectional"
    live_net = bool(body.get("live_network", True))
    max_batch = max(1, min(int(body.get("max_push_batch") or 25), 100))
    sync_eng = GitHubBacklogSyncEngine(db=srv.db)
    rep = sync_eng.sync_entire_backlog(
        mode=mode,
        max_push_batch=max_batch,
        live_network=live_net,
    )
    srv.db.log_activity(
        "User",
        "backlog_github_sync",
        f"Synced full backlog with GitHub ({mode}): imported={rep['imported_from_github']}, pushed={rep['pushed_to_github']}",
    )
    handler._send_json(rep)


@router.post("/api/backlog/promote_sdd")
@req("REQ-GHB-003", "REQ-GHB-005")
def post_backlog_promote_sdd(handler: Any, body: Dict[str, Any]):
    raw_id = body.get("backlog_id") or body.get("id")
    if not raw_id:
        handler._send_json({"status": "error", "error": "backlog_id required"}, 400)
        return
    sync_eng = GitHubBacklogSyncEngine(db=srv.db)
    try:
        res = sync_eng.promote_backlog_item_to_sdd_spec(
            backlog_id=int(raw_id),
            github_user=body.get("github_user"),
            developer_initials=str(body.get("developer_initials") or ""),
            track=str(body.get("track") or "full_sdd"),
        )
        srv.db.log_activity(
            "User",
            "backlog_promote_sdd",
            f"Promoted backlog [{res['backlog_code']}] to SDD Spec {res['spec_id']}",
        )
        handler._send_json(res)
    except ValueError as exc:
        handler._send_json({"status": "error", "error": str(exc)}, 404)


@router.get("/api/backlog/fasttrack/plan")
@req("REQ-BFT-004", "REQ-BFT-006")
def get_backlog_fasttrack_plan(handler: Any, parsed_url: urllib.parse.ParseResult) -> None:
    qs = urllib.parse.parse_qs(parsed_url.query)
    try:
        lim = max(1, min(60, int((qs.get("limit") or ["20"])[0])))
    except Exception:
        lim = 20
    eng = BacklogFastTrackEngine(db=srv.db, specs_root=_get_fasttrack_specs_root())
    handler._send_json(eng.build_fasttrack_plan(limit=lim))


@router.post("/api/backlog/fasttrack/execute")
@req("REQ-BFT-005", "REQ-BFT-006")
def post_backlog_fasttrack_execute(handler: Any, body: Dict[str, Any]) -> None:
    payload = body if isinstance(body, dict) else {}
    raw_ids = payload.get("backlog_ids")
    b_ids: Optional[List[int]] = [int(x) for x in raw_ids] if isinstance(raw_ids, list) and raw_ids else None
    wave_num = max(1, int(payload.get("wave_number") or 1))
    max_items = max(1, min(10, int(payload.get("max_items") or 3)))
    eng = BacklogFastTrackEngine(db=srv.db, specs_root=_get_fasttrack_specs_root())
    rep = eng.fasttrack_promote_items(backlog_ids=b_ids, wave_number=wave_num, max_items=max_items)
    srv.db.log_activity(
        "User",
        "backlog_fasttrack_sdd",
        f"CPG+GNN+RL Fast-Tracked {rep['promoted_count']} backlog item(s) to FROZEN_DESIGN",
    )
    handler._send_json(rep)
