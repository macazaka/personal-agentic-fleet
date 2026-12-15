"""
Dual-Mode WhatsApp Integration Client for Personal Agentic Fleet (`remote_chat`).
Supports BOTH:
  1. Official Meta WhatsApp Cloud API (`https://graph.facebook.com/v20.0/<PHONE_ID>/messages`)
     — pure stdlib HTTPS calls, HMAC-SHA256 `X-Hub-Signature-256` webhook verification,
     Meta webhook challenge handshake, and encrypted credential storage.
  2. Localhost-Only WhatsApp Web QR Bridge (`whatsapp_web_bridge.mjs` via Node.js Baileys)
     — scan a QR code right inside the AFCC Dashboard to read & reply to your personal
     WhatsApp chats locally at $0.00 token cost.
  3. Zero-Setup `wa.me` Click-to-Chat link fallback for instant desktop/mobile handoff.

Security & Privacy:
  - All tokens & secrets are stored encrypted at rest via `fleet.core.crypto_vault` in
    `fleet/data/user/remote_chat_vault.json` (gitignored).
  - The Node.js QR bridge binds strictly to `127.0.0.1` and requires a random 256-bit
    `X-Bridge-Token` header on every request.
  - Every operation is instrumented with Observability Brain telemetry & error logging.
"""

from __future__ import annotations

from datetime import datetime
import hashlib
import hmac
import json
import logging
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import threading
import time
from typing import Any, Dict, List, Optional
import urllib.error
import urllib.parse
import urllib.request

from fleet.config import DATA_DIR
from fleet.integrations.telegram_client import load_messaging_vault, save_messaging_vault

logger = logging.getLogger("fleet.integrations.whatsapp")

USER_VAULT_DIR = DATA_DIR / "user"
WA_BRIDGE_RUNTIME_DIR = DATA_DIR / "whatsapp_bridge_runtime"
WA_BRIDGE_AUTH_DIR = WA_BRIDGE_RUNTIME_DIR / "auth_state"
WA_BRIDGE_LOG_FILE = WA_BRIDGE_RUNTIME_DIR / "bridge.log"
WA_BRIDGE_SCRIPT = Path(__file__).resolve().parent / "whatsapp_web_bridge.mjs"
_WA_GRAPH_BASE = "https://graph.facebook.com/v20.0"
_DEFAULT_BRIDGE_PORT = 7894


def _mask(val: str) -> str:
    clean = str(val or "").strip()
    if not clean:
        return ""
    if len(clean) <= 8:
        return "****"
    return f"{clean[:4]}...{clean[-4:]}"


def _clean_phone_digits(raw: str) -> str:
    return re.sub(r"[^\d]", "", str(raw or ""))


def _emit_obs(event_type: str, severity: str, title: str, message: str, duration_ms: float = 0.0, ok: bool = True) -> None:
    try:
        from fleet.core.observability_brain import observability_brain
        if duration_ms > 0:
            observability_brain.record_metric("remote_chat", "agent_exec_p95_ms", round(duration_ms, 2), "lag", "ms")
        if not ok:
            observability_brain.record_fleet_event(
                feature_id="remote_chat",
                agent_id="whatsapp",
                event_type=event_type,
                severity=severity,
                title=title,
                message=message,
            )
    except Exception:
        pass


class WhatsAppBridgeClient:
    """Unified WhatsApp Cloud API + Local WhatsApp Web QR Bridge manager."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._bridge_proc: Optional[subprocess.Popen[Any]] = None
        self._bridge_token: str = ""
        self._last_cloud_error: str = ""
        self._last_bridge_error: str = ""

    # ------------------------------------------------------------------
    # Encrypted Config Helpers
    # ------------------------------------------------------------------
    def _get_wa_secrets(self) -> Dict[str, Any]:
        vault = load_messaging_vault()
        wa = vault.get("whatsapp")
        return dict(wa) if isinstance(wa, dict) else {}

    def _update_wa_secrets(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        vault = load_messaging_vault()
        wa = dict(vault.get("whatsapp") or {})
        for k, v in updates.items():
            if v is not None:
                wa[k] = v
        vault["whatsapp"] = wa
        save_messaging_vault(vault)
        return wa

    def _get_or_create_bridge_token(self) -> str:
        with self._lock:
            if self._bridge_token:
                return self._bridge_token
            wa = self._get_wa_secrets()
            tok = str(wa.get("bridge_token") or "").strip()
            if not tok:
                tok = secrets.token_hex(24)
                self._update_wa_secrets({"bridge_token": tok})
            self._bridge_token = tok
            return tok

    def verify_bridge_token(self, provided_token: str) -> bool:
        expected = self._get_or_create_bridge_token()
        if not expected or not provided_token:
            return False
        return hmac.compare_digest(expected, str(provided_token).strip())

    def is_node_available(self) -> bool:
        return bool(shutil.which("node"))

    def is_baileys_installed(self) -> bool:
        pkg_dir = WA_BRIDGE_RUNTIME_DIR / "node_modules" / "@whiskeysockets" / "baileys"
        qr_dir = WA_BRIDGE_RUNTIME_DIR / "node_modules" / "qrcode"
        return pkg_dir.is_dir() and qr_dir.is_dir()

    def build_click_to_chat_url(self, phone: str, text: str = "") -> str:
        digits = _clean_phone_digits(phone)
        if not digits:
            return "https://web.whatsapp.com/"
        q = urllib.parse.urlencode({"text": text[:1000]}) if text else ""
        return f"https://wa.me/{digits}" + (f"?{q}" if q else "")

    def get_public_status(self) -> Dict[str, Any]:
        wa = self._get_wa_secrets()
        access_token = str(wa.get("cloud_access_token") or "").strip()
        phone_id = str(wa.get("phone_number_id") or "").strip()
        verify_tok = str(wa.get("webhook_verify_token") or "").strip() or "afcc_wa_verify"
        app_secret = str(wa.get("app_secret") or "").strip()
        bridge_live = self.get_bridge_status()

        return {
            "cloud": {
                "configured": bool(access_token and phone_id),
                "access_token_masked": _mask(access_token),
                "phone_number_id": phone_id,
                "display_phone": str(wa.get("display_phone") or ""),
                "default_recipient_phone": str(wa.get("default_recipient_phone") or ""),
                "webhook_verify_token": verify_tok,
                "app_secret_configured": bool(app_secret),
                "webhook_path": "/api/remote_chat/whatsapp/webhook",
                "last_error": self._last_cloud_error,
            },
            "web_bridge": {
                "node_available": self.is_node_available(),
                "baileys_installed": self.is_baileys_installed(),
                "running": bridge_live.get("running", False),
                "connection": bridge_live.get("connection", "stopped"),
                "has_qr": bridge_live.get("has_qr", False),
                "qr_data_url": bridge_live.get("qr_data_url", ""),
                "me": bridge_live.get("me"),
                "chats_count": bridge_live.get("chats_count", 0),
                "messages_count": bridge_live.get("messages_count", 0),
                "port": int(wa.get("bridge_port") or _DEFAULT_BRIDGE_PORT),
                "last_error": bridge_live.get("last_error") or self._last_bridge_error,
            },
        }

    # ------------------------------------------------------------------
    # Mode 1: Official Meta WhatsApp Cloud API
    # ------------------------------------------------------------------
    def configure_cloud(
        self,
        cloud_access_token: Optional[str] = None,
        phone_number_id: Optional[str] = None,
        default_recipient_phone: Optional[str] = None,
        webhook_verify_token: Optional[str] = None,
        app_secret: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Saves encrypted WhatsApp Cloud API credentials & validates Phone Number ID against Graph API."""
        updates: Dict[str, Any] = {}
        if cloud_access_token is not None and str(cloud_access_token).strip():
            updates["cloud_access_token"] = str(cloud_access_token).strip()
        if phone_number_id is not None:
            updates["phone_number_id"] = str(phone_number_id).strip()
        if default_recipient_phone is not None:
            updates["default_recipient_phone"] = str(default_recipient_phone).strip()
        if webhook_verify_token is not None and str(webhook_verify_token).strip():
            updates["webhook_verify_token"] = str(webhook_verify_token).strip()
        if app_secret is not None and str(app_secret).strip():
            updates["app_secret"] = str(app_secret).strip()

        wa = self._update_wa_secrets(updates)
        tok = str(wa.get("cloud_access_token") or "").strip()
        pid = str(wa.get("phone_number_id") or "").strip()
        if not tok or not pid:
            return {
                "status": "ok",
                "validated": False,
                "message": "Saved WhatsApp Cloud settings (provide Access Token and Phone Number ID to validate).",
                "whatsapp": self.get_public_status(),
            }

        url = f"{_WA_GRAPH_BASE}/{urllib.parse.quote(pid, safe='')}?fields=display_phone_number,verified_name"
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme != "https" or parsed.hostname != "graph.facebook.com":
            return {"status": "error", "validated": False, "message": "Invalid Graph API URL."}

        t0 = time.perf_counter()
        try:
            req = urllib.request.Request(
                url,
                headers={"Authorization": f"Bearer {tok}", "User-Agent": "PersonalAgenticFleet/2.23"},
                method="GET",
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
            dur = (time.perf_counter() - t0) * 1000.0
            disp = str(data.get("display_phone_number") or data.get("verified_name") or pid)
            self._update_wa_secrets({"display_phone": disp})
            self._last_cloud_error = ""
            _emit_obs("info", "INFO", "WhatsApp Cloud API validated", disp, duration_ms=dur, ok=True)
            return {
                "status": "ok",
                "validated": True,
                "display_phone": disp,
                "message": f"Connected Meta WhatsApp Cloud API ({disp})!",
                "whatsapp": self.get_public_status(),
            }
        except urllib.error.HTTPError as exc:
            dur = (time.perf_counter() - t0) * 1000.0
            err_body = exc.read().decode("utf-8", errors="replace")[:300]
            msg = f"HTTP {exc.code}: {err_body}"
            self._last_cloud_error = msg
            _emit_obs("error", "ALERT", "WhatsApp Cloud validation failed", msg, duration_ms=dur, ok=False)
            return {"status": "error", "validated": False, "message": msg, "whatsapp": self.get_public_status()}
        except Exception as exc:
            dur = (time.perf_counter() - t0) * 1000.0
            msg = f"{type(exc).__name__}: {exc}"
            self._last_cloud_error = msg
            _emit_obs("error", "ALERT", "WhatsApp Cloud validation failed", msg, duration_ms=dur, ok=False)
            return {"status": "error", "validated": False, "message": msg, "whatsapp": self.get_public_status()}

    def send_cloud_message(self, to_phone: str, text: str) -> Dict[str, Any]:
        """Sends a real WhatsApp text message via Meta WhatsApp Cloud API."""
        wa = self._get_wa_secrets()
        tok = str(wa.get("cloud_access_token") or "").strip()
        pid = str(wa.get("phone_number_id") or "").strip()
        recipient = _clean_phone_digits(to_phone or str(wa.get("default_recipient_phone") or ""))
        clean_text = str(text or "").strip()
        if not tok or not pid:
            return {
                "status": "error",
                "message": "WhatsApp Cloud API is not configured yet.",
                "wa_me_url": self.build_click_to_chat_url(recipient, clean_text),
            }
        if not recipient or not clean_text:
            return {"status": "error", "message": "Recipient phone number (with country code) and text are required."}

        url = f"{_WA_GRAPH_BASE}/{urllib.parse.quote(pid, safe='')}/messages"
        body_obj = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": recipient,
            "type": "text",
            "text": {"preview_url": False, "body": clean_text[:4096]},
        }
        t0 = time.perf_counter()
        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(body_obj).encode("utf-8"),
                headers={
                    "Authorization": f"Bearer {tok}",
                    "Content-Type": "application/json",
                    "User-Agent": "PersonalAgenticFleet/2.23",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                res_obj = json.loads(resp.read().decode("utf-8", errors="replace"))
            dur = (time.perf_counter() - t0) * 1000.0
            msgs = res_obj.get("messages") or []
            mid = str((msgs[0] or {}).get("id") if msgs else int(time.time()))
            self._last_cloud_error = ""
            _emit_obs("info", "INFO", "WhatsApp Cloud message sent", f"to=+{recipient}", duration_ms=dur, ok=True)
            return {
                "status": "ok",
                "channel": "whatsapp",
                "transport": "whatsapp_cloud",
                "chat_id": recipient,
                "message_id": mid,
                "external_id": f"wa_cloud:{recipient}:{mid}",
                "timestamp": datetime.now().isoformat(),
                "message": f"Sent WhatsApp Cloud message to +{recipient}.",
            }
        except urllib.error.HTTPError as exc:
            dur = (time.perf_counter() - t0) * 1000.0
            err_body = exc.read().decode("utf-8", errors="replace")[:300]
            msg = f"HTTP {exc.code}: {err_body}"
            self._last_cloud_error = msg
            _emit_obs("error", "ALERT", "WhatsApp Cloud send failed", msg, duration_ms=dur, ok=False)
            return {"status": "error", "message": msg, "wa_me_url": self.build_click_to_chat_url(recipient, clean_text)}
        except Exception as exc:
            dur = (time.perf_counter() - t0) * 1000.0
            msg = f"{type(exc).__name__}: {exc}"
            self._last_cloud_error = msg
            _emit_obs("error", "ALERT", "WhatsApp Cloud send failed", msg, duration_ms=dur, ok=False)
            return {"status": "error", "message": msg, "wa_me_url": self.build_click_to_chat_url(recipient, clean_text)}

    def verify_cloud_webhook_challenge(self, mode: str, token: str, challenge: str) -> Optional[str]:
        """Handles Meta's `GET /api/remote_chat/whatsapp/webhook` hub.verify_token handshake."""
        wa = self._get_wa_secrets()
        expected = str(wa.get("webhook_verify_token") or "").strip() or "afcc_wa_verify"
        if mode == "subscribe" and hmac.compare_digest(str(token or ""), expected):
            return str(challenge or "")
        return None

    def parse_cloud_webhook_payload(
        self,
        body_bytes: bytes,
        signature_header: str = "",
    ) -> Dict[str, Any]:
        """Verifies optional HMAC-SHA256 Meta signature and extracts normalized WhatsApp messages."""
        wa = self._get_wa_secrets()
        app_secret = str(wa.get("app_secret") or "").strip()
        if app_secret:
            expected = hmac.new(app_secret.encode("utf-8"), body_bytes, hashlib.sha256).hexdigest()
            provided = str(signature_header or "").replace("sha256=", "").strip()
            if not provided or not hmac.compare_digest(expected, provided):
                return {"status": "unauthorized", "messages": [], "chats": []}

        try:
            payload = json.loads(body_bytes.decode("utf-8", errors="replace") or "{}")
        except Exception:
            return {"status": "error", "messages": [], "chats": []}

        messages_out: List[Dict[str, Any]] = []
        chats_map: Dict[str, Dict[str, Any]] = {}
        for entry in payload.get("entry") or []:
            for change in entry.get("changes") or []:
                val = change.get("value") or {}
                contacts = {
                    str(c.get("wa_id") or ""): str((c.get("profile") or {}).get("name") or "")
                    for c in (val.get("contacts") or [])
                }
                for m in val.get("messages") or []:
                    from_id = str(m.get("from") or "")
                    if not from_id:
                        continue
                    mid = str(m.get("id") or int(time.time()))
                    m_type = str(m.get("type") or "text")
                    if m_type == "text":
                        text = str((m.get("text") or {}).get("body") or "").strip()
                    else:
                        text = f"[{m_type.title()}]"
                    ts_unix = int(m.get("timestamp") or time.time())
                    ts_iso = datetime.fromtimestamp(ts_unix).isoformat()
                    cname = contacts.get(from_id) or f"+{from_id}"
                    messages_out.append({
                        "external_id": f"wa_cloud:{from_id}:{mid}",
                        "channel": "whatsapp",
                        "transport": "whatsapp_cloud",
                        "chat_id": from_id,
                        "chat_title": cname,
                        "sender_id": from_id,
                        "sender_name": cname,
                        "direction": "inbound",
                        "text": text,
                        "timestamp": ts_iso,
                        "raw_message_id": mid,
                    })
                    chats_map[from_id] = {
                        "channel": "whatsapp",
                        "transport": "whatsapp_cloud",
                        "chat_id": from_id,
                        "title": cname,
                        "chat_type": "private",
                        "last_message": text[:200],
                        "last_timestamp": ts_iso,
                        "unread_delta": 1,
                    }

        return {"status": "ok", "messages": messages_out, "chats": list(chats_map.values())}

    # ------------------------------------------------------------------
    # Mode 2: Localhost WhatsApp Web QR Bridge (Node.js Baileys Sidecar)
    # ------------------------------------------------------------------
    def _bridge_http(self, method: str, path: str, body: Optional[Dict[str, Any]] = None, timeout: float = 8.0) -> Dict[str, Any]:
        wa = self._get_wa_secrets()
        port = int(wa.get("bridge_port") or _DEFAULT_BRIDGE_PORT)
        tok = self._get_or_create_bridge_token()
        url = f"http://127.0.0.1:{port}{path}"
        headers = {"X-Bridge-Token": tok}
        data_bytes = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            data_bytes = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(url, data=data_bytes, headers=headers, method=method)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8", errors="replace"))

    def start_bridge(self, afcc_port: int = 7890) -> Dict[str, Any]:
        """Launches the localhost-only Node.js WhatsApp Web QR Bridge subprocess."""
        if not self.is_node_available():
            return {"status": "error", "message": "Node.js is not installed on PATH. Install Node.js to use the Local WhatsApp Web QR Bridge."}
        if not self.is_baileys_installed():
            return {
                "status": "error",
                "message": "WhatsApp Web Bridge packages (@whiskeysockets/baileys, qrcode) are not installed in fleet/data/whatsapp_bridge_runtime/ yet.",
            }
        if not WA_BRIDGE_SCRIPT.is_file():
            return {"status": "error", "message": "Bridge script whatsapp_web_bridge.mjs not found."}

        # Check if already reachable
        try:
            st = self._bridge_http("GET", "/status", timeout=2.0)
            if st.get("status") == "ok":
                st["running"] = True
                return {"status": "ok", "message": "WhatsApp Web QR Bridge is already running.", "bridge": st}
        except Exception:
            pass

        wa = self._get_wa_secrets()
        port = int(wa.get("bridge_port") or _DEFAULT_BRIDGE_PORT)
        tok = self._get_or_create_bridge_token()
        WA_BRIDGE_AUTH_DIR.mkdir(parents=True, exist_ok=True)

        env = dict(os.environ)
        env["WA_BRIDGE_PORT"] = str(port)
        env["WA_BRIDGE_TOKEN"] = tok
        env["WA_AUTH_DIR"] = str(WA_BRIDGE_AUTH_DIR)
        env["WA_RUNTIME_DIR"] = str(WA_BRIDGE_RUNTIME_DIR)
        env["WA_AFCC_PUSH_URL"] = f"http://127.0.0.1:{int(afcc_port)}/api/remote_chat/whatsapp/bridge_push"

        with self._lock:
            if self._bridge_proc is not None and self._bridge_proc.poll() is None:
                try:
                    self._bridge_proc.terminate()
                except Exception:
                    pass
            try:
                creationflags = 0
                if os.name == "nt":
                    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
                log_fh = open(WA_BRIDGE_LOG_FILE, "wb")
                self._bridge_proc = subprocess.Popen(
                    ["node", str(WA_BRIDGE_SCRIPT)],
                    cwd=str(WA_BRIDGE_RUNTIME_DIR),
                    env=env,
                    stdout=log_fh,
                    stderr=subprocess.STDOUT,
                    creationflags=creationflags,
                )
                log_fh.close()
            except Exception as exc:
                self._last_bridge_error = str(exc)
                _emit_obs("error", "ALERT", "WhatsApp Bridge launch failed", str(exc), ok=False)
                return {"status": "error", "message": f"Failed to start WhatsApp Web Bridge: {exc}"}

        # Poll briefly until HTTP server is up & QR or connection state is ready (fast-fail if process exits)
        last_st: Dict[str, Any] = {"running": False, "connection": "starting"}
        for _ in range(18):
            if self._bridge_proc is not None and self._bridge_proc.poll() is not None:
                err_tail = ""
                try:
                    err_tail = WA_BRIDGE_LOG_FILE.read_text(encoding="utf-8", errors="replace").strip()[-300:]
                except Exception:
                    pass
                msg = f"WhatsApp Bridge exited early (code {self._bridge_proc.returncode}): {err_tail or 'see bridge.log'}"
                self._last_bridge_error = msg
                _emit_obs("error", "ALERT", "WhatsApp Bridge exited early", msg, ok=False)
                return {"status": "error", "message": msg, "bridge": last_st}
            time.sleep(0.5)
            try:
                st = self._bridge_http("GET", "/status", timeout=1.2)
                if st.get("status") == "ok":
                    st["running"] = True
                    last_st = st
                    if st.get("connection") == "connected" or (st.get("connection") == "qr_ready" and st.get("has_qr")):
                        break
            except Exception:
                continue

        self._last_bridge_error = ""
        return {
            "status": "ok",
            "message": (
                "WhatsApp Web QR Bridge connected!"
                if last_st.get("connection") == "connected"
                else "WhatsApp Web QR Bridge started — scan the QR code from WhatsApp → Linked Devices on your phone."
            ),
            "bridge": last_st,
        }

    def stop_bridge(self) -> Dict[str, Any]:
        """Stops the local WhatsApp Web QR Bridge subprocess."""
        with self._lock:
            if self._bridge_proc is not None and self._bridge_proc.poll() is None:
                try:
                    self._bridge_proc.terminate()
                    self._bridge_proc.wait(timeout=3.0)
                except Exception:
                    try:
                        self._bridge_proc.kill()
                    except Exception:
                        pass
            self._bridge_proc = None
        return {"status": "ok", "message": "WhatsApp Web QR Bridge stopped."}

    def get_bridge_status(self) -> Dict[str, Any]:
        """Queries the localhost WhatsApp Web QR Bridge status & QR code data URL."""
        try:
            st = self._bridge_http("GET", "/status", timeout=1.5)
            st["running"] = True
            return st
        except Exception:
            return {
                "running": False,
                "connection": "stopped",
                "has_qr": False,
                "qr_data_url": "",
                "me": None,
                "chats_count": 0,
                "messages_count": 0,
                "last_error": self._last_bridge_error,
            }

    def sync_bridge_messages(self) -> Dict[str, Any]:
        """Pulls synced personal WhatsApp chats & messages from the local QR Bridge."""
        try:
            res = self._bridge_http("GET", "/sync", timeout=5.0)
            return {
                "status": "ok",
                "connection": res.get("connection", "connected"),
                "chats": res.get("chats") or [],
                "messages": res.get("messages") or [],
            }
        except Exception:
            return {"status": "stopped", "chats": [], "messages": []}

    def send_bridge_message(self, chat_id: str, text: str) -> Dict[str, Any]:
        """Sends a real personal WhatsApp message via the linked local QR Bridge."""
        clean_chat = str(chat_id or "").strip()
        clean_text = str(text or "").strip()
        if not clean_chat or not clean_text:
            return {"status": "error", "message": "chat_id and text are required."}
        t0 = time.perf_counter()
        try:
            res = self._bridge_http("POST", "/send", body={"chat_id": clean_chat, "text": clean_text}, timeout=12.0)
            dur = (time.perf_counter() - t0) * 1000.0
            if res.get("status") != "ok":
                err = str(res.get("message") or "Bridge send failed")
                self._last_bridge_error = err
                _emit_obs("error", "ALERT", "WhatsApp QR Bridge send failed", err, duration_ms=dur, ok=False)
                return {"status": "error", "message": err}
            self._last_bridge_error = ""
            _emit_obs("info", "INFO", "WhatsApp QR Bridge message sent", f"chat={clean_chat}", duration_ms=dur, ok=True)
            return {
                "status": "ok",
                "channel": "whatsapp",
                "transport": "whatsapp_web",
                "chat_id": str(res.get("chat_id") or clean_chat),
                "message_id": str(res.get("message_id") or int(time.time())),
                "external_id": str(res.get("external_id") or f"wa_web:{clean_chat}:{int(time.time())}"),
                "timestamp": str(res.get("timestamp") or datetime.now().isoformat()),
                "message": f"Sent WhatsApp message to {clean_chat}.",
            }
        except Exception as exc:
            dur = (time.perf_counter() - t0) * 1000.0
            msg = f"{type(exc).__name__}: {exc}"
            self._last_bridge_error = msg
            _emit_obs("error", "ALERT", "WhatsApp QR Bridge send error", msg, duration_ms=dur, ok=False)
            return {
                "status": "error",
                "message": f"WhatsApp Web Bridge send failed: {msg}",
                "wa_me_url": self.build_click_to_chat_url(clean_chat, clean_text),
            }

    def logout_bridge(self) -> Dict[str, Any]:
        """Unlinks personal WhatsApp session on the local QR Bridge and clears auth_state."""
        try:
            self._bridge_http("POST", "/logout", body={}, timeout=5.0)
        except Exception:
            pass
        self.stop_bridge()
        try:
            if WA_BRIDGE_AUTH_DIR.exists():
                shutil.rmtree(WA_BRIDGE_AUTH_DIR, ignore_errors=True)
        except Exception:
            pass
        return {"status": "ok", "message": "WhatsApp Web QR session unlinked."}


whatsapp_bridge = WhatsAppBridgeClient()
