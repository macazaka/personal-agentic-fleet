"""
Offline Wiki & Engineering Docs Built-in Agent (`wiki`).

Exposes all local `wiki/`, `docs/`, `fleet/docs/`, and root project guides inside the AFCC
Dashboard with instant ranked full-text search, TOC navigation, internal `[[Wiki]]` cross-links,
and 1-click export of a standalone zero-internet HTML bundle on the laptop's internal C:\\ SSD.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional
import urllib.parse

from fleet.core.base_agent import FleetAgent
from fleet.core.offline_wiki import offline_wiki


class OfflineWikiAgent(FleetAgent):
    """Built-in Offline Wiki & Searchable Documentation Hub Agent."""

    def __init__(
        self,
        agent_dir: Optional[Path] = None,
        config: Optional[Dict[str, Any]] = None,
        event_bus=None,
        db=None,
    ):
        base_dir = agent_dir or Path(__file__).resolve().parent
        super().__init__(agent_dir=base_dir, config=config or {}, event_bus=event_bus, db=db)

    @property
    def id(self) -> str:
        return "wiki"

    @property
    def name(self) -> str:
        return "Offline Wiki & Docs"

    @property
    def icon(self) -> str:
        return "📚"

    @property
    def order(self) -> int:
        return 82

    def get_agent_settings_schema(self) -> List[Dict[str, Any]]:
        return [
            {
                "id": "default_scope",
                "label": "Default Search Scope",
                "type": "text",
                "default": "all",
                "description": "Default offline search scope: all, wiki, docs, or guides",
            },
        ]

    def get_micro_widget(self) -> Dict[str, Any]:
        idx = offline_wiki.get_index_payload()
        stats = idx.get("stats") or {}
        return {
            "agent_id": self.id,
            "title": self.display_name,
            "icon": self.display_icon,
            "size": "1x1",
            "primary_metric": f"{stats.get('total_pages', 0)} Pages",
            "secondary_label": "Offline Searchable",
            "quick_action": {
                "label": "💾 Sync Offline Copy",
                "task": "export_offline",
            },
        }

    def register_routes(self, router) -> None:
        @router.get("/api/wiki/index")
        def get_wiki_index(handler: Any, parsed_url: urllib.parse.ParseResult):
            qs = urllib.parse.parse_qs(parsed_url.query)
            force = str((qs.get("refresh") or ["0"])[0]).strip().lower() in ("1", "true", "yes")
            handler._send_json(offline_wiki.get_index_payload(force=force))

        @router.get("/api/wiki/page")
        def get_wiki_page(handler: Any, parsed_url: urllib.parse.ParseResult):
            qs = urllib.parse.parse_qs(parsed_url.query)
            slug = str((qs.get("slug") or ["Home"])[0]).strip()
            res = offline_wiki.get_page(slug)
            handler._send_json(res, status=200 if res.get("status") == "ok" else 404)

        @router.get("/api/wiki/search")
        def get_wiki_search(handler: Any, parsed_url: urllib.parse.ParseResult):
            qs = urllib.parse.parse_qs(parsed_url.query)
            q = str((qs.get("q") or [""])[0]).strip()
            scope = str((qs.get("scope") or ["all"])[0]).strip()
            try:
                limit = int((qs.get("limit") or ["25"])[0])
            except Exception:
                limit = 25
            handler._send_json(offline_wiki.search(query=q, scope=scope, limit=limit))

        @router.post("/api/wiki/export_offline")
        def post_wiki_export_offline(handler: Any, body: Dict[str, Any]):
            res = offline_wiki.export_standalone_html()
            handler._send_json(res)

        @router.get("/api/wiki/offline_bundle.html")
        def get_wiki_offline_bundle(handler: Any, parsed_url: urllib.parse.ParseResult):
            qs = urllib.parse.parse_qs(parsed_url.query)
            download = str((qs.get("download") or ["0"])[0]).strip().lower() in ("1", "true", "yes")
            raw = offline_wiki.build_standalone_html().encode("utf-8")
            handler.send_response(200)
            handler.send_header("Content-Type", "text/html; charset=utf-8")
            if download:
                handler.send_header("Content-Disposition", 'attachment; filename="AFCC_Offline_Wiki.html"')
            handler.send_header("Content-Length", str(len(raw)))
            handler.end_headers()
            handler.wfile.write(raw)

    def execute_task(self, task: str, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        p = payload if isinstance(payload, dict) else {}
        t_low = (task or "index").lower()
        if "export" in t_low or "sync" in t_low:
            return offline_wiki.export_standalone_html()
        if "search" in t_low:
            return offline_wiki.search(
                query=str(p.get("query") or ""),
                scope=str(p.get("scope") or "all"),
            )
        return offline_wiki.get_index_payload(force=False)
