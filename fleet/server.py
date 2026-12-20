"""
Local Web Dashboard Server for Personal Agentic Fleet.
Zero-dependency HTTP server using Python standard library (http.server).
Serves a sleek modern single-page dashboard with:
  - Daily Morning Briefing
  - Task & Goal Board
  - Routine & Habits Checklist
  - Email Intelligence (5 Folders: Meetings, Respond, Note, FYI, Ignore)
  - Fleet Activity Stream & Native Windows Notifications
Modular Architecture:
  - Frontend UI assets: fleet/web/ (templates, css, js)
  - API endpoints: fleet/api/ (tasks, health, email, backlog, optimizer, antigravity, system)
  - Persistent storage: fleet/core/database.py (domain mixins in fleet/core/db/)
"""

from __future__ import annotations
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
import gzip
import re
import base64
import json
import logging
import socket
import threading
import time
from typing import Any, Dict, List, Optional
import mimetypes
import os
from pathlib import Path
import sys
import urllib.parse
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from fleet.config import BASE_DIR, CHANGELOG_PATH, VERSION, get_live_release_date, get_live_version
from fleet.core.briefing import BriefingEngine, get_briefing_cache_stats, invalidate_briefing_cache
from fleet.core.database import FleetDatabase
from fleet.core.db.base import get_schema_cache_stats, is_test_environment
from fleet.core.db.pool import get_pool_stats
from fleet.core.event_bus import FleetEvent, bus
from fleet.core.antigravity_mirror import (
    AGENT_STATE,
    AVAILABLE_MODELS,
    UPLOADS_DIR,
    cancel_running_agent,
    clear_parallel_thread,
    create_parallel_thread,
    delete_parallel_thread,
    detect_agent_task_overlap,
    dispatch_parallel_fanout,
    execute_dashboard_command,
    extract_task_fingerprint,
    fast_track_queue,
    get_active_model,
    get_active_thinking_effort,
    get_active_transcript_path,
    get_agent_status,
    get_antigravity_live_diagnostics,
    get_antigravity_model_sync_state,
    get_available_models,
    get_ide_model_sync_status,
    get_llm_usage_details,
    get_max_parallel_agents,
    get_parallel_agents,
    get_token_health,
    get_transcript_cache_stats,
    handle_token_exhaustion,
    list_parallel_threads,
    parse_transcript,
    recover_orphaned_queue_on_startup,
    resolve_model_and_effort,
    resume_token_exhaustion,
    save_uploaded_image,
    select_parallel_thread,
    set_active_model,
    set_active_thinking_effort,
    set_antigravity_model_sync_interval,
    set_follow_ide_model_enabled,
    set_max_parallel_agents,
    shutdown_all_parallel_agents,
    sync_antigravity_cli_models,
    update_parallel_thread,
)
from fleet.tools.system_tools import get_disk_usage, send_windows_notification
from fleet.core.optimizer import (
    check_os_and_software_upgrades,
    clean_temp_files,
    flush_dns_cache,
    get_optimizer_cache_stats,
    get_pc_performance_diagnostics,
    get_upgrade_policy,
    install_software_upgrades,
    invalidate_optimizer_diag_cache,
    open_startup_settings,
    optimize_ram,
    purge_dev_caches,
    run_automatic_upgrade_manager,
    set_upgrade_policy,
)
from fleet.web.builder import STATIC_DIR, get_builder_cache_stats, get_dashboard_html



PORT = 7890
server_logger = logging.getLogger("fleet.server")
db = FleetDatabase()
briefing_engine = BriefingEngine(db)

# Backwards-compatible lazy HTML_PAGE export (~1.2MB RAM saved when not accessed)
_LAZY_HTML_PAGE: Optional[str] = None


def __getattr__(name: str) -> Any:
    global _LAZY_HTML_PAGE
    if name == "HTML_PAGE":
        if _LAZY_HTML_PAGE is None:
            _LAZY_HTML_PAGE = get_dashboard_html(standalone=True)
        return _LAZY_HTML_PAGE
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

if __name__ == "__main__" and "fleet.server" not in sys.modules:
    sys.modules["fleet.server"] = sys.modules[__name__]

# Import API route registry & Agent Registry
import fleet.api
from fleet.api.router import router
from fleet.config import load_fleet_config
from fleet.core.registry import AgentRegistry

fleet_config = load_fleet_config()
agent_registry = AgentRegistry(config=fleet_config, event_bus=bus, db=db)
agent_registry.discover_and_load()
agent_registry.register_all_routes(router)


MAX_PAYLOAD_BYTES = 20 * 1024 * 1024  # 20 MB request body ceiling (supports base64 document uploads + DoS guard)


def _find_safe_file_in_dir(base_dir: Path, target_rel: str, recursive: bool = False) -> Any:
    """
    Resolves a file strictly by enumerating the trusted base_dir and comparing relative POSIX strings.
    Because target_rel is never concatenated into a path or passed to filesystem APIs,
    no user-controlled taint ever reaches Path/open/read_bytes (eliminating CWE-022).
    """
    if not base_dir.is_dir():
        return None
    norm_target = target_rel.replace("\\", "/").lstrip("/")
    iterator = base_dir.rglob("*") if recursive else base_dir.iterdir()
    for entry in iterator:
        if entry.is_file():
            try:
                if entry.relative_to(base_dir).as_posix() == norm_target:
                    return entry
            except ValueError:
                continue
    return None


_STATIC_INDEX_LOCK = threading.Lock()
_STATIC_INDEX: Dict[str, Any] = {"built_at": 0.0, "map": {}}
_STATIC_INDEX_TTL_SEC = 30.0
_STATIC_ASSET_CACHE_MAX = 32
_STATIC_ASSET_CACHE: OrderedDict[str, Dict[str, Any]] = OrderedDict()
_HTTP_CACHE_STATS: Dict[str, int] = {
    "static_hits": 0,
    "static_misses": 0,
    "etag_304": 0,
    "gzip_responses": 0,
    "bytes_saved_gzip": 0,
}


def _rebuild_static_index() -> Dict[str, Path]:
    mapping: Dict[str, Path] = {}
    if STATIC_DIR.is_dir():
        for entry in STATIC_DIR.rglob("*"):
            if entry.is_file():
                try:
                    mapping[entry.relative_to(STATIC_DIR).as_posix()] = entry
                except ValueError:
                    continue
    with _STATIC_INDEX_LOCK:
        _STATIC_INDEX["built_at"] = time.monotonic()
        _STATIC_INDEX["map"] = mapping
    return mapping


def _lookup_cached_static_file(target_rel: str) -> Optional[Path]:
    """Looks up a static asset strictly via a pre-enumerated dict of trusted STATIC_DIR files."""
    norm_target = target_rel.replace("\\", "/").lstrip("/")
    now_mono = time.monotonic()
    with _STATIC_INDEX_LOCK:
        built_at = float(_STATIC_INDEX.get("built_at", 0.0))
        mapping = _STATIC_INDEX.get("map") or {}
        if mapping and (now_mono - built_at) < _STATIC_INDEX_TTL_SEC:
            found = mapping.get(norm_target)
            if found is not None:
                return found
    mapping = _rebuild_static_index()
    return mapping.get(norm_target)


def _client_accepts_gzip(headers: Any) -> bool:
    if not headers or not hasattr(headers, "get"):
        return False
    return "gzip" in str(headers.get("Accept-Encoding", "") or "").lower()


def _get_process_rss_mb() -> float:
    """Zero-dependency cross-platform process resident memory helper (in MB)."""
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes

            class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
                _fields_ = [
                    ("cb", wintypes.DWORD),
                    ("PageFaultCount", wintypes.DWORD),
                    ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t),
                ]

            pmc = PROCESS_MEMORY_COUNTERS()
            pmc.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS)
            kernel32 = ctypes.windll.kernel32
            kernel32.GetCurrentProcess.restype = wintypes.HANDLE
            h_proc = kernel32.GetCurrentProcess()
            ok = False
            try:
                psapi_fn = ctypes.windll.psapi.GetProcessMemoryInfo
                psapi_fn.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
                psapi_fn.restype = wintypes.BOOL
                ok = bool(psapi_fn(h_proc, ctypes.byref(pmc), pmc.cb))
            except Exception:
                ok = False
            if not ok and hasattr(kernel32, "K32GetProcessMemoryInfo"):
                k32_fn = kernel32.K32GetProcessMemoryInfo
                k32_fn.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
                k32_fn.restype = wintypes.BOOL
                ok = bool(k32_fn(h_proc, ctypes.byref(pmc), pmc.cb))
            if ok:
                return round(float(pmc.WorkingSetSize) / (1024 * 1024), 2)
        except Exception:
            pass
    else:
        try:
            import resource
            rss = float(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
            if sys.platform == "darwin":
                return round(rss / (1024 * 1024), 2)
            return round(rss / 1024.0, 2)
        except Exception:
            pass
    return 0.0


def get_process_resource_telemetry() -> Dict[str, Any]:
    """Aggregates live RAM, thread, SQLite pool, HTTP cache, and backend cache telemetry."""
    with _STATIC_INDEX_LOCK:
        http_cache_stats: Dict[str, Any] = {
            **_HTTP_CACHE_STATS,
            "static_cached_entries": len(_STATIC_ASSET_CACHE),
            "static_cache_max": _STATIC_ASSET_CACHE_MAX,
            "builder_cache": get_builder_cache_stats(),
        }

    return {
        "status": "ok",
        "pid": os.getpid(),
        "process_rss_mb": _get_process_rss_mb(),
        "active_threads": threading.active_count(),
        "http_pool_max_workers": RobustThreadingHTTPServer.max_workers,
        "sqlite_pool": {
            **get_pool_stats(),
            **get_schema_cache_stats(),
        },
        "http_cache": http_cache_stats,
        "optimizer_cache": get_optimizer_cache_stats(),
        "briefing_cache": get_briefing_cache_stats(),
        "transcript_cache": get_transcript_cache_stats(),
    }
ALLOWED_ORIGINS = {
    f"http://127.0.0.1:{PORT}",
    f"http://localhost:{PORT}",
    f"https://127.0.0.1:{PORT}",
    f"https://localhost:{PORT}",
}


class FleetDashboardHandler(BaseHTTPRequestHandler):
    headers: Any
    _sse_test_mode: bool = False

    def handle_one_request(self):
        import ssl as _ssl
        try:
            super().handle_one_request()
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError, _ssl.SSLError):
            self.close_connection = True

    def finish(self):
        import ssl as _ssl
        try:
            super().finish()
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError, _ssl.SSLError):
            pass

    def _send_security_headers(self, set_session_cookie: bool = False):
        """Attach comprehensive HTTP hardening, CSP, and Cross-Origin Isolation headers."""
        from fleet.core.session_auth import get_session_cookie_header
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self' 'unsafe-inline' https://www.youtube.com https://s.ytimg.com; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com data:; img-src 'self' data: blob: https:; media-src 'self' blob: data: https:; frame-src 'self' https://www.youtube.com https://www.youtube-nocookie.com https://youtu.be; connect-src 'self' http://127.0.0.1:7890 http://localhost:7890 https://127.0.0.1:7890 https://localhost:7890; object-src 'none'; frame-ancestors 'none'; base-uri 'self'",
        )
        self.send_header("Permissions-Policy", "camera=(), microphone=(self), autoplay=(self \"https://www.youtube.com\" \"https://www.youtube-nocookie.com\"), fullscreen=(self \"https://www.youtube.com\" \"https://www.youtube-nocookie.com\"), encrypted-media=(self \"https://www.youtube.com\" \"https://www.youtube-nocookie.com\"), picture-in-picture=(self \"https://www.youtube.com\" \"https://www.youtube-nocookie.com\"), geolocation=(), payment=(), usb=()")
        self.send_header("Cross-Origin-Opener-Policy", "same-origin-allow-popups")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        if set_session_cookie:
            self.send_header("Set-Cookie", get_session_cookie_header())
        req_origin = self.headers.get("Origin", "") if hasattr(self, "headers") and self.headers else ""
        matched_origin = next((allowed for allowed in ALLOWED_ORIGINS if allowed == req_origin), f"http://127.0.0.1:{PORT}")
        self.send_header("Access-Control-Allow-Origin", matched_origin)

    def _send_json(self, data: Any, status: int = 200):
        try:
            body = json.dumps(data).encode("utf-8")
            use_gzip = False
            payload = body
            if len(body) >= 2048 and _client_accepts_gzip(getattr(self, "headers", None)):
                gz_body = gzip.compress(body, compresslevel=5)
                if len(gz_body) < len(body):
                    use_gzip = True
                    payload = gz_body
                    with _STATIC_INDEX_LOCK:
                        _HTTP_CACHE_STATS["gzip_responses"] += 1
                        _HTTP_CACHE_STATS["bytes_saved_gzip"] += len(body) - len(gz_body)

            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            if use_gzip:
                self.send_header("Content-Encoding", "gzip")
                self.send_header("Vary", "Accept-Encoding")
            self._send_security_headers()
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
            pass

    def _read_json(self) -> Dict[str, Any]:
        content_len = int(self.headers.get("Content-Length", 0))
        if content_len <= 0 or content_len > MAX_PAYLOAD_BYTES:
            return {}
        post_data = self.rfile.read(content_len).decode("utf-8", errors="replace")
        try:
            return json.loads(post_data)
        except Exception:
            return {}

    def do_OPTIONS(self):
        self.send_response(200)
        self._send_security_headers()
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        client_ip = self.client_address[0] if hasattr(self, "client_address") and self.client_address else "127.0.0.1"
        from fleet.core.rate_limiter import rate_limiter
        allowed, retry_after = rate_limiter.check_rate_limit(client_ip)
        if not allowed:
            self.send_response(429)
            self.send_header("Content-Type", "application/json")
            self.send_header("Retry-After", str(int(retry_after) + 1))
            self._send_security_headers()
            self.end_headers()
            self.wfile.write(json.dumps({"error": "Too Many Requests", "retry_after": retry_after}).encode("utf-8"))
            return

        from fleet.core.session_auth import validate_request_security
        ok, reason = validate_request_security(getattr(self, "headers", None), "GET", ALLOWED_ORIGINS)
        if not ok:
            self._send_json({"error": reason, "status": "blocked"}, 403)
            return
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        # 1. Main HTML Dashboard
        if path == "/" or path == "/index.html":
            # Serve modular dashboard linking to /static/ assets
            raw_html = get_dashboard_html(standalone=False).encode("utf-8")
            use_gzip = False
            body = raw_html
            if len(raw_html) >= 2048 and _client_accepts_gzip(getattr(self, "headers", None)):
                gz_html = gzip.compress(raw_html, compresslevel=5)
                if len(gz_html) < len(raw_html):
                    use_gzip = True
                    body = gz_html
                    with _STATIC_INDEX_LOCK:
                        _HTTP_CACHE_STATS["gzip_responses"] += 1
                        _HTTP_CACHE_STATS["bytes_saved_gzip"] += len(raw_html) - len(gz_html)
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            if use_gzip:
                self.send_header("Content-Encoding", "gzip")
                self.send_header("Vary", "Accept-Encoding")
            self._send_security_headers(set_session_cookie=True)
            self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        elif path == "/api/briefing":
            data = briefing_engine.generate_daily_briefing()
            self._send_json(data)

        elif path == "/api/tasks":
            query = urllib.parse.parse_qs(parsed.query)
            if query.get("unified", ["false"])[0].lower() in ("true", "1"):
                from fleet.api.tasks_api import collect_unified_fleet_tasks
                self._send_json(collect_unified_fleet_tasks(db, agent_registry))
            else:
                tasks = db.list_tasks(exclude_tests=True)
                self._send_json(tasks)

        elif path == "/api/backlog":
            query = urllib.parse.parse_qs(parsed.query)
            status_filter = query.get("status", [None])[0]
            cat_filter = query.get("category", [None])[0]
            ver_filter = query.get("target_version", [None])[0]
            prio_filter = query.get("priority", [None])[0]
            items = db.list_feature_backlog_items(
                status=status_filter,
                category=cat_filter,
                target_version=ver_filter,
                priority=prio_filter,
            )
            stats = db.get_feature_backlog_stats()
            self._send_json({"items": items, "stats": stats})

        elif path == "/api/routines":
            routines = db.list_routines()
            self._send_json(routines)

        elif path == "/api/schedules":
            from fleet.core.scheduler import get_fleet_scheduler
            scheduler = get_fleet_scheduler()
            self._send_json({
                "status": "success",
                "schedules": scheduler.get_schedules(),
                "timezone": scheduler.timezone
            })

        elif path == "/api/emails":
            # Fetches latest email classification preview via Deterministic Event Bus (incremental caching)
            query = urllib.parse.parse_qs(parsed.query)
            force = query.get("force_refresh", ["false"])[0].lower() in ("true", "1")
            res = bus.dispatch(FleetEvent(
                sender="WebDashboard",
                target="email",
                action="CLASSIFY_RECENT",
                payload={"dry_run": True, "force_refresh": force}
            ))
            if res["status"] == "success":
                self._send_json(res["data"])
            else:
                self._send_json({"error": res.get("message")}, 500)

        elif path == "/api/emails/body":
            from urllib.parse import urlparse, parse_qs
            parsed_url = urlparse(self.path)
            q_params = parse_qs(parsed_url.query)
            msg_id = q_params.get("id", [""])[0]
            from fleet.integrations.gmail_client import gmail_manager
            res = gmail_manager.get_email_full_body(msg_id)
            self._send_json(res)

        elif path == "/api/health/summary":
            data = db.get_health_dashboard_summary()
            self._send_json(data)

        elif path == "/api/health/water":
            data = db.get_today_hydration()
            self._send_json(data)

        elif path == "/api/health/medications":
            data = db.list_medications()
            self._send_json(data)

        elif path == "/api/health/trends":
            query = urllib.parse.parse_qs(parsed.query)
            metric = query.get("metric", ["water_ml"])[0]
            days = int(query.get("days", [7])[0])
            data = db.get_health_trends(metric_type=metric, days=days)
            self._send_json(data)

        elif path == "/api/logs":
            logs = db.get_recent_activities(limit=15, exclude_tests=True)
            self._send_json(logs)

        elif path == "/api/status":
            live_ver = get_live_version()
            disk = get_disk_usage("C:")
            self._send_json({
                "status": "online",
                "version": live_ver,
                "time": datetime.now().isoformat(),
                "disk": disk
            })

        elif path == "/api/version":
            live_ver = get_live_version()
            update_meta: Dict[str, Any] = {}
            try:
                from fleet.core.updater import get_cached_version_check
                update_meta = get_cached_version_check()
            except Exception:
                pass
            latest_ver = str(update_meta.get("latest_version") or live_ver)
            update_avail = bool(update_meta.get("update_available", False))
            self._send_json({
                "version": live_ver,
                "latest_version": latest_ver,
                "update_available": update_avail,
                "up_to_date": not update_avail,
                "checked_at": update_meta.get("checked_at", datetime.now().isoformat()),
                "name": "Personal Agentic Fleet",
                "release_date": get_live_release_date(),
                "drive": BASE_DIR.resolve().drive.upper(),
                "status": "operational"
            })

        elif path == "/api/release_notes":
            live_ver = get_live_version()
            notes = CHANGELOG_PATH.read_text(encoding="utf-8") if CHANGELOG_PATH.exists() else "No release notes available."
            self._send_json({
                "version": live_ver,
                "changelog_markdown": notes
            })

        elif path == "/api/antigravity/transcript":
            query = urllib.parse.parse_qs(parsed.query)
            limit = int(query.get("limit", [50])[0])
            since_step = int(query.get("since_step", [-1])[0])
            since_val = since_step if since_step >= 0 else None
            data = parse_transcript(limit=limit, since_step=since_val)
            self._send_json(data)

        elif path == "/api/antigravity/models":
            from fleet.api.antigravity_api import get_models as _api_get_models
            _api_get_models(self, parsed)

        elif path == "/api/antigravity/usage":
            self._send_json(get_llm_usage_details())

        elif path == "/api/antigravity/tokens":
            query = urllib.parse.parse_qs(parsed.query)
            sim = query.get("simulate", [None])[0]
            self._send_json(get_token_health(simulated_status=sim))

        elif path == "/api/antigravity/queue":
            self._send_json(get_agent_status())

        elif path.startswith("/api/antigravity/media/"):
            raw_fname = path[len("/api/antigravity/media/"):]
            clean_filename = os.path.basename(urllib.parse.unquote(raw_fname))
            if not re.fullmatch(r"^[a-zA-Z0-9_.-]+$", clean_filename) or clean_filename.startswith("."):
                self.send_error(400, "Invalid media filename")
                return
            media_path = _find_safe_file_in_dir(UPLOADS_DIR, clean_filename, recursive=False)
            if media_path is None:
                t_path = get_active_transcript_path()
                if t_path:
                    brain_dir = t_path.parents[2]
                    media_path = (
                        _find_safe_file_in_dir(brain_dir / ".user_uploaded", clean_filename, recursive=False)
                        or _find_safe_file_in_dir(brain_dir, clean_filename, recursive=False)
                    )
            if media_path is not None:
                content_type = mimetypes.guess_type(media_path.name)[0] or "image/png"
                data = media_path.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", content_type)
                self._send_security_headers()
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                self.wfile.write(data)
                return
            else:
                self.send_error(404, "Media file not found")
                return

        # 2. Static Assets (/static/css/*, /static/js/*) with ETag/304 & Bounded Cache
        elif path.startswith("/static/"):
            rel_path = os.path.normpath(urllib.parse.unquote(path[len("/static/"):]).lstrip("/\\"))
            if ".." in rel_path or not re.fullmatch(r"^[a-zA-Z0-9_./\\-]+$", rel_path):
                self.send_error(400, "Invalid static asset path")
                return
            file_path = _lookup_cached_static_file(rel_path)
            if file_path is not None and file_path.is_file():
                try:
                    st = file_path.stat()
                    mtime_ns = st.st_mtime_ns
                    f_size = st.st_size
                except OSError:
                    self.send_error(404, "Static asset not found")
                    return

                etag = f'"{mtime_ns:x}-{f_size:x}"'
                cache_key = file_path.relative_to(STATIC_DIR).as_posix()
                req_if_none_match = (
                    str(self.headers.get("If-None-Match", "") or "").strip()
                    if hasattr(self, "headers") and self.headers
                    else ""
                )
                if req_if_none_match and (req_if_none_match == etag or etag in [t.strip() for t in req_if_none_match.split(",")]):
                    with _STATIC_INDEX_LOCK:
                        _HTTP_CACHE_STATS["etag_304"] += 1
                    self.send_response(304)
                    self.send_header("ETag", etag)
                    self.send_header("Cache-Control", "public, max-age=60, must-revalidate")
                    self._send_security_headers()
                    self.end_headers()
                    return

                with _STATIC_INDEX_LOCK:
                    entry = _STATIC_ASSET_CACHE.get(cache_key)
                    if entry is not None and entry.get("mtime_ns") == mtime_ns and entry.get("size") == f_size:
                        _STATIC_ASSET_CACHE.move_to_end(cache_key)
                        _HTTP_CACHE_STATS["static_hits"] += 1
                    else:
                        entry = None

                if entry is None:
                    if file_path.suffix == ".css":
                        content_type = "text/css; charset=utf-8"
                    elif file_path.suffix == ".js":
                        content_type = "application/javascript; charset=utf-8"
                    else:
                        content_type = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
                    raw_data = file_path.read_bytes()
                    gz_data = None
                    if len(raw_data) >= 2048 and file_path.suffix.lower() in (".js", ".css", ".json", ".svg", ".html", ".txt"):
                        candidate_gz = gzip.compress(raw_data, compresslevel=5)
                        if len(candidate_gz) < len(raw_data):
                            gz_data = candidate_gz
                    entry = {
                        "mtime_ns": mtime_ns,
                        "size": f_size,
                        "etag": etag,
                        "content_type": content_type,
                        "raw": raw_data,
                        "gzip": gz_data,
                    }
                    with _STATIC_INDEX_LOCK:
                        _STATIC_ASSET_CACHE[cache_key] = entry
                        _STATIC_ASSET_CACHE.move_to_end(cache_key)
                        while len(_STATIC_ASSET_CACHE) > _STATIC_ASSET_CACHE_MAX:
                            _STATIC_ASSET_CACHE.popitem(last=False)
                        _HTTP_CACHE_STATS["static_misses"] += 1

                use_gzip = bool(entry.get("gzip")) and _client_accepts_gzip(getattr(self, "headers", None))
                payload = entry["gzip"] if use_gzip else entry["raw"]
                if use_gzip:
                    with _STATIC_INDEX_LOCK:
                        _HTTP_CACHE_STATS["gzip_responses"] += 1
                        _HTTP_CACHE_STATS["bytes_saved_gzip"] += len(entry["raw"]) - len(payload)

                self.send_response(200)
                self.send_header("Content-Type", entry["content_type"])
                self.send_header("ETag", entry["etag"])
                if use_gzip:
                    self.send_header("Content-Encoding", "gzip")
                    self.send_header("Vary", "Accept-Encoding")
                self._send_security_headers()
                self.send_header("Content-Length", str(len(payload)))
                self.send_header("Cache-Control", "public, max-age=60, must-revalidate")
                self.end_headers()
                self.wfile.write(payload)
                return
            else:
                self.send_error(404, "Static asset not found")
                return

        elif path == "/api/test_results":
            from fleet.api.system_api import get_test_results as _api_get_test_results
            _api_get_test_results(self, parsed)

        elif path == "/api/optimizer/diagnostics":
            data = get_pc_performance_diagnostics()
            self._send_json(data)

        elif path == "/api/events/stream":
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "keep-alive")
            self._send_security_headers()
            self.end_headers()

            import queue
            evt_queue = queue.Queue(maxsize=100)

            def sse_listener(evt):
                try:
                    evt_queue.put_nowait({
                        "sender": evt.sender,
                        "target": evt.target,
                        "action": evt.action,
                        "payload": evt.payload,
                        "timestamp": evt.timestamp if isinstance(evt.timestamp, str) else evt.timestamp.isoformat(),
                    })
                except Exception:
                    pass

            bus.subscribe("*", sse_listener)
            try:
                init_msg = json.dumps({"status": "connected", "time": datetime.now().isoformat()})
                self.wfile.write(f"event: ready\ndata: {init_msg}\n\n".encode("utf-8"))
                self.wfile.flush()

                timeout = 0.2 if getattr(self, "_sse_test_mode", False) else 25.0
                max_ticks = 1 if getattr(self, "_sse_test_mode", False) else None
                ticks = 0

                while True:
                    try:
                        data = evt_queue.get(timeout=timeout)
                        self.wfile.write(f"event: fleet_event\ndata: {json.dumps(data)}\n\n".encode("utf-8"))
                        self.wfile.flush()
                    except queue.Empty:
                        self.wfile.write(b": ping\n\n")
                        self.wfile.flush()
                    ticks += 1
                    if max_ticks and ticks >= max_ticks:
                        break
            except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError, OSError):
                pass
            finally:
                bus.unsubscribe("*", sse_listener)
            return

        elif path == "/api/diagnostics/health":
            harmony_score = 100.0
            try:
                from fleet.core.mind import fleet_mind
                harmony_score = float(fleet_mind.get_holistic_state().get("cognitive_harmony_index", 100.0))
            except Exception:
                pass
            active_agents = len(agent_registry.agents) if agent_registry else 0
            total_agents = len(agent_registry._all_discovered_agents) if agent_registry else 0
            self._send_json({
                "status": "healthy",
                "version": get_live_version(),
                "agents_active": active_agents,
                "agents_total": total_agents,
                "db_ok": db is not None,
                "cognitive_harmony": harmony_score,
            })

        elif path == "/api/diagnostics/logs":
            from fleet.core.logger import get_recent_logs, get_recent_errors
            query = urllib.parse.parse_qs(parsed.query)
            limit = int(query.get("limit", [100])[0])
            level = query.get("level", [None])[0]
            min_level = query.get("min_level", [None])[0]
            errors_only = query.get("errors_only", ["false"])[0].lower() in ("true", "1")
            agent = query.get("agent", [None])[0]
            search = query.get("search", [None])[0]
            if errors_only:
                logs = get_recent_errors(limit=limit)
            else:
                logs = get_recent_logs(limit=limit, level=level, min_level=min_level, agent=agent, search=search)
            self._send_json({"status": "success", "logs": logs, "count": len(logs)})

        elif path == "/api/diagnostics/errors":
            from fleet.core.logger import get_recent_errors, read_error_log_tail
            query = urllib.parse.parse_qs(parsed.query)
            limit = int(query.get("limit", [50])[0])
            source = query.get("source", ["both"])[0].lower()
            ring_errors = get_recent_errors(limit=limit) if source in ("ring", "both") else []
            disk_errors = read_error_log_tail(max_lines=limit) if source in ("disk", "both") else []
            self._send_json({
                "status": "success",
                "ring_buffer_errors": ring_errors,
                "disk_error_log": disk_errors,
                "count": len(ring_errors) + len(disk_errors)
            })

        elif path == "/api/diagnostics/crashes":
            from fleet.tools.crash_reporter import list_crash_reports
            reports = list_crash_reports()
            self._send_json({"status": "success", "reports": reports, "count": len(reports)})

        elif path == "/api/diagnostics/resources":
            self._send_json(get_process_resource_telemetry())

        else:
            # 3. Dispatch to Domain API Routers
            handled = router.dispatch_get(self, path, parsed)
            if not handled:
                server_logger.warning("HTTP 404 Not Found for GET %s", path)
                self.send_error(404, "Not Found")

    def do_POST(self):
        client_ip = self.client_address[0] if hasattr(self, "client_address") and self.client_address else "127.0.0.1"
        from fleet.core.rate_limiter import rate_limiter
        allowed, retry_after = rate_limiter.check_rate_limit(client_ip)
        if not allowed:
            self.send_response(429)
            self.send_header("Content-Type", "application/json")
            self.send_header("Retry-After", str(int(retry_after) + 1))
            self._send_security_headers()
            self.end_headers()
            self.wfile.write(json.dumps({"error": "Too Many Requests", "retry_after": retry_after}).encode("utf-8"))
            return

        from fleet.core.session_auth import validate_request_security
        ok, reason = validate_request_security(getattr(self, "headers", None), "POST", ALLOWED_ORIGINS)
        if not ok:
            self._send_json({"error": reason, "status": "blocked"}, 403)
            return
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        body = self._read_json()

        if path == "/api/antigravity/command":
            cmd = body.get("command", "")
            images = body.get("images", [])
            model = body.get("model", None)
            effort = body.get("effort", None)
            thread_id = str(body.get("thread_id") or "main").strip() or "main"
            voice_origin = bool(body.get("voice_origin", False))
            request_id = str(body.get("request_id") or "").strip()
            bypass_tier0 = bool(body.get("bypass_tier0", False))
            try:
                res = execute_dashboard_command(
                    cmd,
                    images=images,
                    model=model,
                    bypass_tier0=bypass_tier0,
                    voice_origin=voice_origin,
                    request_id=request_id,
                    thread_id=thread_id,
                    effort=effort,
                )
            except TypeError:
                res = execute_dashboard_command(cmd, images=images, model=model)
            self._send_json(res)

        elif path == "/api/antigravity/models":
            from fleet.api.antigravity_api import post_models as _api_post_models
            _api_post_models(self, body)

        elif path == "/api/antigravity/upload":
            filename = body.get("filename", "")
            b64_data = body.get("data", "")
            if not b64_data and "base64" in body:
                b64_data = body.get("base64", "")
            if "," in b64_data:
                b64_data = b64_data.split(",", 1)[1]
            try:
                raw_bytes = base64.b64decode(b64_data)
                res = save_uploaded_image(filename or "uploaded_image.png", raw_bytes)
                self._send_json({"status": "success", "file": res})
            except Exception as e:
                self._send_json({"status": "error", "message": str(e)}, 400)

        elif path == "/api/antigravity/queue/cancel":
            queue_id = body.get("id")
            if queue_id is not None:
                cancelled = db.cancel_queued_chat_message(queue_id)
                self._send_json({"status": "success" if cancelled else "failed", "cancelled": cancelled})
            else:
                self._send_json({"status": "error", "message": "Missing queue id"}, 400)

        elif path == "/api/antigravity/tokens/resume":
            fallback_model = body.get("fallback_model")
            res = resume_token_exhaustion(fallback_model=fallback_model)
            self._send_json(res)

        elif path == "/api/antigravity/fast_track":
            res = fast_track_queue()
            self._send_json(res)

        elif path == "/api/antigravity/parallel_limit":
            limit = int(body.get("limit", 4))
            updated = set_max_parallel_agents(limit)
            self._send_json({"status": "success", "max_parallel_agents": updated})

        elif path == "/api/antigravity/tokens/simulate":
            sim_status = body.get("status", "exhausted")  # "exhausted", "warning", or "clear"
            if sim_status == "clear":
                db.set_setting("token_exhaustion_override", "")
                AGENT_STATE["status"] = "idle"
                self._send_json({"status": "cleared", "override": ""})
            else:
                db.set_setting("token_exhaustion_override", sim_status)
                if sim_status == "exhausted":
                    handle_token_exhaustion(reason=body.get("reason", "Simulated token exhaustion"))
                self._send_json({"status": "simulated", "override": sim_status})

        elif path == "/api/backlog":
            title = body.get("title", "").strip()
            if not title:
                self._send_json({"error": "Title required"}, 400)
                return
            desc = body.get("description", "")
            cat = body.get("category", "Core")
            priority = body.get("priority", "P2")
            status = body.get("status", "Idea")
            ver = body.get("target_version", "v1.4.0")
            item_id = db.add_feature_backlog_item(title=title, description=desc, category=cat, priority=priority, status=status, target_version=ver)
            db.log_activity("User", "backlog_add", f"Added backlog feature: {title} ({priority})")
            self._send_json({"status": "created", "id": item_id})

        elif path == "/api/backlog/update":
            item_id = body.get("id")
            if not item_id:
                self._send_json({"error": "Item ID required"}, 400)
                return
            up_data = {k: v for k, v in body.items() if k != "id"}
            ok = db.update_feature_backlog_item(item_id, **up_data)
            self._send_json({"status": "updated" if ok else "not_found", "success": ok})

        elif path == "/api/backlog/delete":
            item_id = body.get("id")
            if not item_id:
                self._send_json({"error": "Item ID required"}, 400)
                return
            ok = db.delete_feature_backlog_item(item_id)
            self._send_json({"status": "deleted" if ok else "not_found", "success": ok})

        elif path == "/api/tasks":
            title = body.get("title", "").strip()
            description = body.get("description", "").strip()
            priority = body.get("priority", "P2")
            source = body.get("source", "Dashboard").strip() or "Dashboard"
            due_date = (body.get("due_date") or "").strip() or None
            notes = str(body.get("notes") or "").strip()
            if not title:
                self._send_json({"error": "Title required"}, 400)
                return
            if not description:
                self._send_json({"error": "Description required"}, 400)
                return
            task_id = db.add_task(title, description=description, priority=priority, due_date=due_date, source=source, notes=notes)
            self._send_json({"id": task_id, "status": "created"})

        elif path == "/api/tasks/toggle":
            raw_id = body.get("id")
            if raw_id is None:
                self._send_json({"error": "Missing task ID"}, 400)
                return
            task_id = int(raw_id)
            tasks = db.list_tasks()
            task = next((t for t in tasks if t["id"] == task_id), None)
            if not task:
                self._send_json({"error": "Not found"}, 404)
                return
            new_status = "completed" if task["status"] != "completed" else "pending"
            db.update_task_status(task_id, new_status)
            self._send_json({"status": "updated", "new_status": new_status})

        elif path == "/api/tasks/delete":
            raw_id = body.get("id")
            if raw_id is None:
                self._send_json({"error": "Missing task ID"}, 400)
                return
            task_id = int(raw_id)
            db.delete_task(task_id)
            self._send_json({"status": "deleted"})

        elif path == "/api/routines/toggle":
            raw_id = body.get("id")
            if raw_id is None:
                self._send_json({"error": "Missing routine ID"}, 400)
                return
            routine_id = int(raw_id)
            db.toggle_routine(routine_id)
            self._send_json({"status": "toggled"})

        elif path == "/api/schedules/toggle":
            schedule_id = body.get("id") or body.get("schedule_id")
            enabled = body.get("enabled")
            from fleet.core.scheduler import get_fleet_scheduler
            scheduler = get_fleet_scheduler()
            res = scheduler.toggle_schedule(str(schedule_id), enabled=enabled)
            self._send_json(res)

        elif path == "/api/schedules/run":
            schedule_id = body.get("id") or body.get("schedule_id")
            agent_id = body.get("agent")
            task = body.get("task")
            from fleet.core.scheduler import get_fleet_scheduler
            scheduler = get_fleet_scheduler()
            res = scheduler.run_now(schedule_id=schedule_id, agent_id=agent_id, task=task)
            self._send_json(res)

        elif path == "/api/schedules/reload":
            from fleet.core.scheduler import get_fleet_scheduler
            scheduler = get_fleet_scheduler()
            scheds = scheduler.reload()
            self._send_json({"status": "success", "count": len(scheds)})

        elif path == "/api/emails/sync":
            auto_archive = body.get("auto_archive_ignore", False)
            force_refresh = body.get("force_refresh", False)
            res = bus.dispatch(FleetEvent(
                sender="WebDashboard",
                target="email",
                action="CLASSIFY_RECENT",
                payload={"dry_run": False, "auto_archive_ignore": auto_archive, "force_refresh": force_refresh}
            ))
            if res["status"] == "success":
                self._send_json(res["data"])
            else:
                self._send_json({"error": res.get("message")}, 500)

        elif path == "/api/health/water":
            delta_glasses = int(body.get("delta_glasses", 1))
            delta_ml = int(body.get("delta_ml", 250))
            res = db.log_water_intake(glasses_delta=delta_glasses, amount_delta_ml=delta_ml)
            self._send_json({"status": "success", "hydration": res})

        elif path == "/api/health/water/goal":
            goal_ml = int(body.get("goal_ml", 2500))
            res = db.set_hydration_goal(goal_ml=goal_ml)
            self._send_json({"status": "success", "hydration": res})

        elif path == "/api/health/medications":
            name = body.get("name", "").strip()
            if not name:
                self._send_json({"error": "Medication name required"}, 400)
                return
            dosage = body.get("dosage", "")
            time_val = body.get("schedule_time", "09:00")
            freq = body.get("frequency", "Daily")
            instructions = body.get("instructions", "")
            med_id = db.add_medication(name=name, dosage=dosage, schedule_time=time_val, frequency=freq, instructions=instructions)
            self._send_json({"status": "created", "id": med_id})

        elif path == "/api/health/medications/toggle":
            med_id = body.get("id")
            if not med_id:
                self._send_json({"error": "Medication ID required"}, 400)
                return
            taken = db.toggle_medication_today(med_id)
            self._send_json({"status": "toggled", "taken": taken})

        elif path == "/api/health/medications/delete":
            med_id = body.get("id")
            if not med_id:
                self._send_json({"error": "Medication ID required"}, 400)
                return
            deleted = db.delete_medication(med_id)
            self._send_json({"status": "deleted", "deleted": deleted})

        elif path == "/api/health/metrics/log":
            m_type = body.get("metric_type", "").strip()
            val = float(body.get("value", 0.0))
            unit = body.get("unit", "")
            notes = body.get("notes", "")
            mid = db.log_health_metric(metric_type=m_type, value=val, unit=unit, notes=notes)
            self._send_json({"status": "logged", "id": mid})

        elif path == "/api/emails/unsubscribe":
            msg_id = body.get("id")
            if not msg_id:
                self._send_json({"error": "Missing email id"}, 400)
                return
            res = bus.dispatch(FleetEvent(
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
            if res["status"] == "success":
                self._send_json(res["data"])
            else:
                self._send_json({"error": res.get("message")}, 500)

        elif path == "/api/notify":
            title = body.get("title", "Personal Agentic Fleet")
            message = body.get("message", "Notification from your fleet")
            success = send_windows_notification(title, message)
            db.log_activity("Notifier", "windows_toast", f"Sent Windows Toast: {title} - {message}")
            self._send_json({"status": "sent", "success": success})

        elif path == "/api/run_tests":
            from fleet.tools.test_runner import run_test_suite_isolated
            results = run_test_suite_isolated(db)
            self._send_json({"status": "success", "results": results})

        elif path == "/api/optimizer/clean_temp":
            res = clean_temp_files()
            db.log_activity("PCOptimizer", "clean_temp", res.get("message", "Cleaned temporary files"))
            self._send_json(res)

        elif path == "/api/optimizer/flush_dns":
            res = flush_dns_cache()
            db.log_activity("PCOptimizer", "flush_dns", res.get("message", "Flushed DNS resolver cache"))
            self._send_json(res)

        elif path == "/api/optimizer/purge_caches":
            res = purge_dev_caches()
            db.log_activity("PCOptimizer", "purge_caches", res.get("message", "Purged development caches"))
            self._send_json(res)

        elif path == "/api/optimizer/optimize_ram":
            res = optimize_ram()
            db.log_activity("PCOptimizer", "optimize_ram", res.get("message", "Optimized RAM working sets"))
            self._send_json(res)

        elif path == "/api/optimizer/open_startup":
            res = open_startup_settings()
            db.log_activity("PCOptimizer", "open_startup", "Opened Windows Startup Apps Settings")
            self._send_json(res)

        elif path == "/api/optimizer/auto_tune":
            t_res = clean_temp_files()
            d_res = flush_dns_cache()
            p_res = purge_dev_caches()
            r_res = optimize_ram()
            total_reclaimed = round(t_res.get("reclaimed_mb", 0) + p_res.get("reclaimed_mb", 0), 2)
            msg = f"1-Click Complete Tuning finished: Reclaimed {total_reclaimed} MB, flushed DNS, and swept RAM."
            db.log_activity("PCOptimizer", "auto_tune", msg)
            self._send_json({
                "status": "success",
                "message": msg,
                "reclaimed_mb": total_reclaimed,
                "temp": t_res,
                "dns": d_res,
                "caches": p_res,
                "ram": r_res
            })

        else:
            # Dispatch to Domain API Routers
            handled = router.dispatch_post(self, path, body)
            if not handled:
                self.send_error(404, "Not Found")

        # Write-through cache invalidation across both inline and router POST mutations
        if path.startswith(("/api/tasks", "/api/routines", "/api/health", "/api/emails/sync", "/api/agents/custom")):
            invalidate_briefing_cache()
        elif path.startswith("/api/optimizer/"):
            invalidate_optimizer_diag_cache()

    def log_message(self, format, *args):
        # Silence standard HTTP access logging in console for clean terminal output
        return


class RobustThreadingHTTPServer(ThreadingHTTPServer):
    """Threading HTTP/HTTPS dual-stack server with bounded ThreadPoolExecutor and exclusive Windows port binding."""
    allow_reuse_address = (os.name != "nt")
    daemon_threads = True
    ssl_context: Optional[Any] = None
    max_workers = max(4, min(32, int(os.environ.get("AFCC_HTTP_MAX_WORKERS", "16"))))

    def __init__(self, *args: Any, **kwargs: Any):
        self._executor: Optional[ThreadPoolExecutor] = ThreadPoolExecutor(
            max_workers=self.max_workers,
            thread_name_prefix="afcc-http",
        )
        super().__init__(*args, **kwargs)

    def server_bind(self) -> None:
        if os.name == "nt" and not is_test_environment() and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            try:
                self.socket.setsockopt(socket.SOL_SOCKET, getattr(socket, "SO_EXCLUSIVEADDRUSE"), 1)
            except Exception:
                pass
        super().server_bind()

    def process_request(self, request: Any, client_address: Any) -> None:
        executor = getattr(self, "_executor", None)
        if executor is not None:
            try:
                executor.submit(self.process_request_thread, request, client_address)
                return
            except RuntimeError:
                pass
        super().process_request(request, client_address)

    def server_close(self) -> None:
        executor = getattr(self, "_executor", None)
        if executor is not None:
            self._executor = None
            try:
                executor.shutdown(wait=False, cancel_futures=True)
            except Exception:
                pass
        super().server_close()

    def get_request(self):
        import socket as _socket
        newsock, fromaddr = super().get_request()
        if self.ssl_context is not None:
            try:
                newsock.settimeout(2.0)
                first_byte = newsock.recv(1, _socket.MSG_PEEK)
                newsock.settimeout(None)
                if first_byte == b"\x16":  # TLS Handshake ClientHello
                    newsock = self.ssl_context.wrap_socket(newsock, server_side=True)
            except Exception:
                try:
                    newsock.settimeout(None)
                except Exception:
                    pass
        return newsock, fromaddr

    def handle_error(self, request: Any, client_address: Any) -> None:
        import ssl as _ssl
        exc_type, exc_val, exc_tb = sys.exc_info()
        if exc_type in (ConnectionResetError, ConnectionAbortedError, BrokenPipeError, _ssl.SSLError):
            return
        server_logger.error(
            "Unhandled HTTP socket error from %s: %s: %s",
            client_address,
            exc_type.__name__ if exc_type else "Error",
            exc_val,
            exc_info=(exc_type, exc_val, exc_tb) if exc_type is not None and exc_val is not None else True,
            extra={"action": "http_server_error", "agent": "HttpServer"}
        )
        super().handle_error(request, client_address)


def _evict_stale_port_listener(port: int) -> None:
    """Terminates any stale previous Python listener holding `port` on Windows so new routes never 404."""
    if os.name != "nt":
        return
    try:
        import subprocess
        my_pid = os.getpid()
        res = subprocess.run(
            ["netstat", "-ano", "-p", "tcp"],
            capture_output=True,
            text=True,
            timeout=3,
        )
        for line in (res.stdout or "").splitlines():
            if f":{port} " in line and "LISTENING" in line:
                parts = line.split()
                if parts:
                    pid = int(parts[-1])
                    if pid > 0 and pid != my_pid:
                        subprocess.run(
                            ["taskkill", "/F", "/PID", str(pid)],
                            capture_output=True,
                            timeout=3,
                        )
    except Exception:
        pass


def start_server(port: int = PORT):
    """Starts the Personal Agentic Fleet Dashboard server with Dual-Stack HTTPS + HTTP on port 7890."""
    from fleet.core.database import get_effective_db_path, is_test_environment
    from fleet.core.local_tls import build_local_ssl_context
    in_test = is_test_environment()
    if not in_test:
        _evict_stale_port_listener(port)
        os.environ["FLEET_PRODUCTION_SERVER"] = "1"
        os.environ.pop("FLEET_TEST_MODE", None)
        os.environ.pop("PYTEST_CURRENT_TEST", None)
        try:
            from fleet.core.crypto_vault import enforce_all_user_data_encrypted_at_rest
            enforce_all_user_data_encrypted_at_rest()
        except Exception:
            pass
    global db, briefing_engine
    prev_db, prev_briefing = db, briefing_engine
    from fleet.config import DB_PATH
    from fleet.core.logger import configure_logging
    configure_logging()
    db = FleetDatabase(db_path=get_effective_db_path(DB_PATH))
    briefing_engine = BriefingEngine(db)
    agent_registry.startup_all()
    if not in_test:
        try:
            sync_antigravity_cli_models(blocking=False, trigger="startup")
        except Exception:
            pass
    bind_host = "127.0.0.1" if in_test else os.environ.get("FLEET_BIND_HOST", "0.0.0.0")
    server = RobustThreadingHTTPServer((bind_host, port), FleetDashboardHandler)
    ssl_ctx = build_local_ssl_context()
    if ssl_ctx is not None:
        server.ssl_context = ssl_ctx
    server_logger.info("Personal Agentic Fleet Dashboard listening at: https://127.0.0.1:%s (and http://127.0.0.1:%s, bind=%s)", port, port, bind_host)
    print(f"🔒 Personal Agentic Fleet Dashboard (HTTPS Secure): https://127.0.0.1:{port}/")
    print(f"🚀 Personal Agentic Fleet Dashboard (HTTP):         http://127.0.0.1:{port}/")
    print("⚠️  LEGAL NOTICE: PROVIDED 'AS IS' — USE AT YOUR OWN RISK (ZERO WARRANTY / ZERO INDEMNITY • SEE DISCLAIMER.md)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        agent_registry.shutdown_all()
        server.server_close()
        if in_test:
            db = prev_db
            briefing_engine = prev_briefing


if __name__ == "__main__":
    start_server()
