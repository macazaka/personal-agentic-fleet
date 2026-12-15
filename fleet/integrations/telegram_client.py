"""
Dual-Mode Telegram Integration Client for Personal Agentic Fleet (`remote_chat`).
Supports BOTH:
  1. Official Telegram Bot API (`https://api.telegram.org/bot<TOKEN>/...`) — zero external
     dependencies using Python stdlib (`urllib.request`), instant @BotFather setup, live
     `/getMe`, `/getUpdates` polling, `/sendMessage`, and $0.00 command auto-replies.
  2. Personal Telegram Account via Telethon MTProto (`api_id` + `api_hash` + OTP / 2FA) —
     reads & replies to ALL personal Telegram DMs, groups, and channels directly from
     the AFCC Dashboard, running on a dedicated background asyncio thread.

Security & Privacy:
  - All credentials (bot_token, api_id, api_hash, phone) are stored encrypted at rest
    via `fleet.core.crypto_vault` (Windows DPAPI + AES-256-GCM/HMAC) in
    `fleet/data/user/remote_chat_vault.json` (gitignored).
  - Never returns plaintext secrets in API responses (masked previews only).
  - Every operation is instrumented with Observability Brain error/latency telemetry.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
import json
import logging
import os
from pathlib import Path
import sys
import threading
import time
from typing import Any, Dict, List, Optional
import urllib.error
import urllib.parse
import urllib.request

from fleet.config import DATA_DIR
from fleet.core.crypto_vault import read_encrypted_json_file, write_encrypted_json_file

logger = logging.getLogger("fleet.integrations.telegram")

USER_VAULT_DIR = DATA_DIR / "user"
REMOTE_CHAT_VAULT_FILE = USER_VAULT_DIR / "remote_chat_vault.json"
TELEGRAM_SESSION_BASE = USER_VAULT_DIR / "telegram_personal"
LOCAL_PY_LIBS_DIR = (
    Path(os.environ["LOCALAPPDATA"]) / "PersonalAgenticFleet" / "py_libs"
    if os.environ.get("LOCALAPPDATA")
    else USER_VAULT_DIR / "py_libs"
)

_TELEGRAM_API_BASE = "https://api.telegram.org"


def _ensure_local_py_libs_on_path() -> None:
    """Adds local optional messaging library directories to sys.path."""
    for candidate in (LOCAL_PY_LIBS_DIR, USER_VAULT_DIR / "py_libs"):
        try:
            if candidate.is_dir():
                p_str = str(candidate)
                if p_str not in sys.path:
                    sys.path.insert(0, p_str)
        except Exception:
            pass


def is_telethon_available() -> bool:
    """Returns True if the optional `telethon` library can be imported."""
    _ensure_local_py_libs_on_path()
    try:
        import importlib
        importlib.import_module("telethon")
        return True
    except Exception:
        return False


def _mask_secret(val: str) -> str:
    clean = str(val or "").strip()
    if not clean:
        return ""
    if len(clean) <= 8:
        return "****"
    return f"{clean[:4]}...{clean[-4:]}"


def load_messaging_vault() -> Dict[str, Any]:
    """Loads the encrypted messaging credentials vault (`remote_chat_vault.json`)."""
    USER_VAULT_DIR.mkdir(parents=True, exist_ok=True)
    data = read_encrypted_json_file(REMOTE_CHAT_VAULT_FILE)
    if not isinstance(data, dict):
        return {"telegram": {}, "whatsapp": {}}
    data.setdefault("telegram", {})
    data.setdefault("whatsapp", {})
    return data


def save_messaging_vault(data: Dict[str, Any]) -> bool:
    """Persists the messaging credentials vault encrypted at rest via DPAPI/AES-256-GCM."""
    USER_VAULT_DIR.mkdir(parents=True, exist_ok=True)
    return bool(write_encrypted_json_file(REMOTE_CHAT_VAULT_FILE, data))


def _emit_obs(event_type: str, severity: str, title: str, message: str, duration_ms: float = 0.0, ok: bool = True) -> None:
    """Safely reports Telegram bridge telemetry & errors to Observability Brain."""
    try:
        from fleet.core.observability_brain import observability_brain
        if duration_ms > 0:
            observability_brain.record_metric("remote_chat", "agent_exec_p95_ms", round(duration_ms, 2), "lag", "ms")
        if not ok:
            observability_brain.record_fleet_event(
                feature_id="remote_chat",
                agent_id="telegram",
                event_type=event_type,
                severity=severity,
                title=title,
                message=message,
            )
    except Exception:
        pass


class _AsyncLoopThread:
    """Dedicated daemon thread hosting an asyncio event loop for Telethon MTProto calls."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._thread: Optional[threading.Thread] = None

    def _ensure_started(self) -> asyncio.AbstractEventLoop:
        with self._lock:
            if self._loop is not None and self._thread is not None and self._thread.is_alive():
                return self._loop
            ready = threading.Event()
            loop_holder: List[asyncio.AbstractEventLoop] = []

            def _runner() -> None:
                lp = asyncio.new_event_loop()
                asyncio.set_event_loop(lp)
                loop_holder.append(lp)
                ready.set()
                lp.run_forever()

            t = threading.Thread(target=_runner, name="AFCC-Telethon-Loop", daemon=True)
            t.start()
            ready.wait(timeout=5.0)
            self._thread = t
            self._loop = loop_holder[0]
            return self._loop

    def run(self, coro: Any, timeout: float = 25.0) -> Any:
        lp = self._ensure_started()
        fut = asyncio.run_coroutine_threadsafe(coro, lp)
        return fut.result(timeout=timeout)


class TelegramBridgeClient:
    """
    Unified Telegram client supporting BOTH:
      - Bot API (stdlib HTTPS calls to api.telegram.org)
      - Personal Account MTProto (Telethon session in fleet/data/user/)
    """

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._async_runner = _AsyncLoopThread()
        self._tg_client: Any = None
        self._pending_phone: str = ""
        self._pending_phone_code_hash: str = ""
        self._last_bot_error: str = ""
        self._last_personal_error: str = ""
        self._bot_profile: Dict[str, Any] = {}
        self._personal_profile: Dict[str, Any] = {}

    # ------------------------------------------------------------------
    # Encrypted Config Helpers
    # ------------------------------------------------------------------
    def _get_tg_secrets(self) -> Dict[str, Any]:
        vault = load_messaging_vault()
        tg = vault.get("telegram")
        return dict(tg) if isinstance(tg, dict) else {}

    def _update_tg_secrets(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        vault = load_messaging_vault()
        tg = dict(vault.get("telegram") or {})
        for k, v in updates.items():
            if v is not None:
                tg[k] = v
        vault["telegram"] = tg
        save_messaging_vault(vault)
        return tg

    def get_public_status(self) -> Dict[str, Any]:
        tg = self._get_tg_secrets()
        bot_token = str(tg.get("bot_token") or "").strip()
        api_id = str(tg.get("api_id") or "").strip()
        api_hash = str(tg.get("api_hash") or "").strip()
        phone = str(tg.get("phone") or "").strip()
        session_file = Path(f"{TELEGRAM_SESSION_BASE}.session")
        session_exists = session_file.is_file()
        telethon_ok = is_telethon_available()

        return {
            "bot": {
                "configured": bool(bot_token),
                "token_masked": _mask_secret(bot_token),
                "username": str(tg.get("bot_username") or self._bot_profile.get("username") or ""),
                "first_name": str(tg.get("bot_first_name") or self._bot_profile.get("first_name") or ""),
                "default_chat_id": str(tg.get("default_chat_id") or ""),
                "auto_reply_commands": bool(tg.get("auto_reply_commands", True)),
                "last_update_id": int(tg.get("last_update_id") or 0),
                "last_error": self._last_bot_error,
            },
            "personal": {
                "telethon_installed": telethon_ok,
                "configured": bool(api_id and api_hash),
                "api_id_masked": _mask_secret(api_id),
                "api_hash_masked": _mask_secret(api_hash),
                "phone_masked": _mask_secret(phone),
                "session_exists": session_exists,
                "authorized": bool(tg.get("personal_authorized") and session_exists),
                "awaiting_code": bool(self._pending_phone_code_hash),
                "user_name": str(tg.get("personal_name") or self._personal_profile.get("name") or ""),
                "username": str(tg.get("personal_username") or self._personal_profile.get("username") or ""),
                "last_error": self._last_personal_error,
            },
        }

    # ------------------------------------------------------------------
    # Mode 1: Official Telegram Bot API (Zero External Dependencies)
    # ------------------------------------------------------------------
    def _bot_api_call(self, method: str, payload: Optional[Dict[str, Any]] = None, token_override: str = "") -> Dict[str, Any]:
        tg = self._get_tg_secrets()
        token = str(token_override or tg.get("bot_token") or "").strip()
        if not token:
            return {"ok": False, "error": "Telegram Bot Token is not configured yet."}
        clean_method = str(method or "").strip().lstrip("/")
        url = f"{_TELEGRAM_API_BASE}/bot{token}/{clean_method}"
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme != "https" or parsed.hostname != "api.telegram.org":
            return {"ok": False, "error": "Invalid Telegram API URL."}

        t0 = time.perf_counter()
        try:
            if payload is not None:
                data_bytes = json.dumps(payload).encode("utf-8")
                req = urllib.request.Request(
                    url,
                    data=data_bytes,
                    headers={"Content-Type": "application/json", "User-Agent": "PersonalAgenticFleet/2.23"},
                    method="POST",
                )
            else:
                req = urllib.request.Request(
                    url,
                    headers={"User-Agent": "PersonalAgenticFleet/2.23"},
                    method="GET",
                )
            with urllib.request.urlopen(req, timeout=15) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
            dur = (time.perf_counter() - t0) * 1000.0
            parsed_json = json.loads(raw)
            if not parsed_json.get("ok"):
                err_desc = str(parsed_json.get("description") or "Telegram API returned ok=false")
                self._last_bot_error = err_desc
                _emit_obs("error", "ALERT", f"Telegram Bot API {clean_method} error", err_desc, duration_ms=dur, ok=False)
                return {"ok": False, "error": err_desc}
            self._last_bot_error = ""
            _emit_obs("info", "INFO", f"Telegram Bot API {clean_method}", "OK", duration_ms=dur, ok=True)
            return parsed_json
        except urllib.error.HTTPError as exc:
            dur = (time.perf_counter() - t0) * 1000.0
            body_err = ""
            try:
                err_obj = json.loads(exc.read().decode("utf-8", errors="replace"))
                body_err = str(err_obj.get("description") or "")
            except Exception:
                body_err = str(exc)
            msg = f"HTTP {exc.code}: {body_err or exc.reason}"
            self._last_bot_error = msg
            _emit_obs("error", "ALERT", f"Telegram Bot API HTTP {exc.code}", msg, duration_ms=dur, ok=False)
            return {"ok": False, "error": msg}
        except Exception as exc:
            dur = (time.perf_counter() - t0) * 1000.0
            msg = f"{type(exc).__name__}: {exc}"
            self._last_bot_error = msg
            _emit_obs("error", "ALERT", "Telegram Bot API failure", msg, duration_ms=dur, ok=False)
            return {"ok": False, "error": msg}

    def configure_bot(
        self,
        bot_token: Optional[str] = None,
        default_chat_id: Optional[str] = None,
        auto_reply_commands: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """Saves Telegram Bot settings encrypted at rest and validates token via `/getMe`."""
        updates: Dict[str, Any] = {}
        if bot_token is not None and str(bot_token).strip():
            updates["bot_token"] = str(bot_token).strip()
        if default_chat_id is not None:
            updates["default_chat_id"] = str(default_chat_id).strip()
        if auto_reply_commands is not None:
            updates["auto_reply_commands"] = bool(auto_reply_commands)

        tg = self._update_tg_secrets(updates)
        tok = str(tg.get("bot_token") or "").strip()
        if not tok:
            return {"status": "ok", "validated": False, "message": "Saved settings (no bot token provided yet).", "telegram": self.get_public_status()}

        res = self._bot_api_call("getMe", token_override=tok)
        if not res.get("ok"):
            return {"status": "error", "validated": False, "message": f"Bot token validation failed: {res.get('error')}", "telegram": self.get_public_status()}

        me = res.get("result") or {}
        self._bot_profile = {
            "id": me.get("id"),
            "username": f"@{me.get('username')}" if me.get("username") else "",
            "first_name": str(me.get("first_name") or ""),
        }
        self._update_tg_secrets({
            "bot_username": self._bot_profile["username"],
            "bot_first_name": self._bot_profile["first_name"],
        })
        return {
            "status": "ok",
            "validated": True,
            "bot": self._bot_profile,
            "message": f"Connected Telegram Bot {self._bot_profile['username'] or self._bot_profile['first_name']}!",
            "telegram": self.get_public_status(),
        }

    def poll_bot_updates(self, limit: int = 50) -> Dict[str, Any]:
        """Polls new Telegram Bot messages via `/getUpdates` and returns normalized records."""
        tg = self._get_tg_secrets()
        if not str(tg.get("bot_token") or "").strip():
            return {"status": "unconfigured", "messages": [], "chats": []}

        last_offset = int(tg.get("last_update_id") or 0)
        payload: Dict[str, Any] = {"limit": max(1, min(100, int(limit))), "timeout": 0}
        if last_offset > 0:
            payload["offset"] = last_offset + 1

        res = self._bot_api_call("getUpdates", payload=payload)
        if not res.get("ok"):
            return {"status": "error", "error": res.get("error"), "messages": [], "chats": []}

        updates = res.get("result") or []
        max_uid = last_offset
        messages_out: List[Dict[str, Any]] = []
        chats_map: Dict[str, Dict[str, Any]] = {}

        for u in updates:
            uid = int(u.get("update_id") or 0)
            if uid > max_uid:
                max_uid = uid
            msg = u.get("message") or u.get("edited_message") or u.get("channel_post")
            if not isinstance(msg, dict):
                continue
            chat = msg.get("chat") or {}
            sender = msg.get("from") or {}
            chat_id = str(chat.get("id") or "")
            if not chat_id:
                continue
            chat_title = (
                str(chat.get("title") or "").strip()
                or f"{chat.get('first_name', '')} {chat.get('last_name', '')}".strip()
                or (f"@{chat.get('username')}" if chat.get("username") else f"Chat {chat_id}")
            )
            sender_name = (
                f"{sender.get('first_name', '')} {sender.get('last_name', '')}".strip()
                or (f"@{sender.get('username')}" if sender.get("username") else chat_title)
            )
            text = str(msg.get("text") or msg.get("caption") or "").strip()
            if not text:
                text = "[Media / Attachment]"
            ts_unix = int(msg.get("date") or time.time())
            ts_iso = datetime.fromtimestamp(ts_unix).isoformat()

            messages_out.append({
                "external_id": f"tg_bot:{chat_id}:{msg.get('message_id', uid)}",
                "channel": "telegram",
                "transport": "telegram_bot",
                "chat_id": chat_id,
                "chat_title": chat_title,
                "sender_id": str(sender.get("id") or chat_id),
                "sender_name": sender_name,
                "direction": "inbound",
                "text": text,
                "timestamp": ts_iso,
                "raw_message_id": str(msg.get("message_id") or ""),
            })
            chats_map[chat_id] = {
                "channel": "telegram",
                "transport": "telegram_bot",
                "chat_id": chat_id,
                "title": chat_title,
                "chat_type": str(chat.get("type") or "private"),
                "last_message": text[:200],
                "last_timestamp": ts_iso,
                "unread_delta": 1,
            }

        if max_uid > last_offset:
            upd_patch: Dict[str, Any] = {"last_update_id": max_uid}
            if not tg.get("default_chat_id") and messages_out:
                upd_patch["default_chat_id"] = messages_out[-1]["chat_id"]
            self._update_tg_secrets(upd_patch)

        return {
            "status": "ok",
            "fetched": len(messages_out),
            "messages": messages_out,
            "chats": list(chats_map.values()),
            "auto_reply_commands": bool(tg.get("auto_reply_commands", True)),
        }

    def send_bot_message(
        self,
        chat_id: str,
        text: str,
        reply_to_message_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Sends a real Telegram message via the Bot API `/sendMessage`."""
        tg = self._get_tg_secrets()
        target_chat = str(chat_id or tg.get("default_chat_id") or "").strip()
        clean_text = str(text or "").strip()
        if not target_chat:
            return {"status": "error", "message": "Recipient Telegram chat_id is required (send a message to your bot first or enter a chat ID)."}
        if not clean_text:
            return {"status": "error", "message": "Message text cannot be empty."}

        payload: Dict[str, Any] = {"chat_id": target_chat, "text": clean_text[:4096]}
        if reply_to_message_id and str(reply_to_message_id).isdigit():
            payload["reply_to_message_id"] = int(str(reply_to_message_id))

        res = self._bot_api_call("sendMessage", payload=payload)
        if not res.get("ok"):
            return {"status": "error", "message": str(res.get("error") or "Failed to send Telegram Bot message.")}

        sent = res.get("result") or {}
        msg_id = str(sent.get("message_id") or int(time.time()))
        return {
            "status": "ok",
            "channel": "telegram",
            "transport": "telegram_bot",
            "chat_id": target_chat,
            "message_id": msg_id,
            "external_id": f"tg_bot:{target_chat}:{msg_id}",
            "timestamp": datetime.now().isoformat(),
            "message": f"Sent Telegram Bot message to chat {target_chat}.",
        }

    # ------------------------------------------------------------------
    # Mode 2: Personal Telegram Account via Telethon MTProto
    # ------------------------------------------------------------------
    async def _ensure_personal_client_async(self, api_id: int, api_hash: str) -> Any:
        _ensure_local_py_libs_on_path()
        from telethon import TelegramClient  # type: ignore

        USER_VAULT_DIR.mkdir(parents=True, exist_ok=True)
        if self._tg_client is not None:
            try:
                if not self._tg_client.is_connected():
                    await self._tg_client.connect()
                return self._tg_client
            except Exception:
                self._tg_client = None

        client = TelegramClient(str(TELEGRAM_SESSION_BASE), int(api_id), str(api_hash))
        await client.connect()
        self._tg_client = client
        return client

    def _get_api_pair(self, api_id: Optional[str] = None, api_hash: Optional[str] = None) -> tuple[int, str]:
        tg = self._get_tg_secrets()
        raw_id = str(api_id if api_id is not None else tg.get("api_id") or "").strip()
        raw_hash = str(api_hash if api_hash is not None else tg.get("api_hash") or "").strip()
        if not raw_id.isdigit() or not raw_hash:
            return 0, ""
        return int(raw_id), raw_hash

    def personal_request_code(self, api_id: str, api_hash: str, phone: str) -> Dict[str, Any]:
        """Starts Personal Telegram OTP sign-in using `my.telegram.org` api_id, api_hash & phone."""
        if not is_telethon_available():
            return {
                "status": "error",
                "message": "Telethon library is not installed yet. Install into fleet/data/user/py_libs to enable Personal Telegram sync.",
            }
        clean_id = str(api_id or "").strip()
        clean_hash = str(api_hash or "").strip()
        clean_phone = str(phone or "").strip()
        if not clean_id.isdigit() or not clean_hash or not clean_phone:
            return {"status": "error", "message": "Numeric api_id, api_hash, and phone number (with country code, e.g. +91...) are required."}

        self._update_tg_secrets({"api_id": clean_id, "api_hash": clean_hash, "phone": clean_phone})

        async def _step() -> Dict[str, Any]:
            client = await self._ensure_personal_client_async(int(clean_id), clean_hash)
            if await client.is_user_authorized():
                me = await client.get_me()
                return {
                    "already_authorized": True,
                    "name": f"{getattr(me, 'first_name', '') or ''} {getattr(me, 'last_name', '') or ''}".strip(),
                    "username": f"@{getattr(me, 'username', '')}" if getattr(me, "username", None) else "",
                }
            sent = await client.send_code_request(clean_phone)
            return {
                "already_authorized": False,
                "phone_code_hash": str(getattr(sent, "phone_code_hash", "") or ""),
            }

        t0 = time.perf_counter()
        try:
            res = self._async_runner.run(_step(), timeout=25.0)
            dur = (time.perf_counter() - t0) * 1000.0
            if res.get("already_authorized"):
                self._personal_profile = {"name": res["name"], "username": res["username"]}
                self._update_tg_secrets({
                    "personal_authorized": True,
                    "personal_name": res["name"],
                    "personal_username": res["username"],
                })
                self._last_personal_error = ""
                _emit_obs("info", "INFO", "Telegram Personal already authorized", res["name"], duration_ms=dur, ok=True)
                return {
                    "status": "authorized",
                    "message": f"Already signed in as {res['name']} {res['username']}!".strip(),
                    "telegram": self.get_public_status(),
                }
            self._pending_phone = clean_phone
            self._pending_phone_code_hash = str(res.get("phone_code_hash") or "")
            self._last_personal_error = ""
            _emit_obs("info", "INFO", "Telegram OTP code requested", "Code sent to Telegram app", duration_ms=dur, ok=True)
            return {
                "status": "code_sent",
                "message": "OTP verification code sent to your Telegram app! Enter the code below to finish linking.",
                "telegram": self.get_public_status(),
            }
        except Exception as exc:
            dur = (time.perf_counter() - t0) * 1000.0
            msg = f"{type(exc).__name__}: {exc}"
            self._last_personal_error = msg
            _emit_obs("error", "ALERT", "Telegram Personal OTP request failed", msg, duration_ms=dur, ok=False)
            return {"status": "error", "message": f"Telegram login request failed: {msg}", "telegram": self.get_public_status()}

    def personal_verify_code(self, code: str, password: str = "") -> Dict[str, Any]:
        """Completes Personal Telegram OTP (+ optional 2FA Cloud Password) login."""
        if not is_telethon_available():
            return {"status": "error", "message": "Telethon library is not installed."}
        aid, ahash = self._get_api_pair()
        tg = self._get_tg_secrets()
        phone = self._pending_phone or str(tg.get("phone") or "").strip()
        clean_code = str(code or "").strip().replace("-", "").replace(" ", "")
        clean_pw = str(password or "")
        if not aid or not ahash or not phone:
            return {"status": "error", "message": "Request an OTP code first with your api_id, api_hash, and phone."}

        async def _verify() -> Dict[str, Any]:
            from telethon.errors import SessionPasswordNeededError  # type: ignore

            client = await self._ensure_personal_client_async(aid, ahash)
            if not await client.is_user_authorized():
                try:
                    if clean_pw and not clean_code:
                        await client.sign_in(password=clean_pw)
                    else:
                        await client.sign_in(
                            phone=phone,
                            code=clean_code,
                            phone_code_hash=self._pending_phone_code_hash or None,
                        )
                except SessionPasswordNeededError:
                    if clean_pw:
                        await client.sign_in(password=clean_pw)
                    else:
                        return {"password_required": True}
            me = await client.get_me()
            return {
                "password_required": False,
                "name": f"{getattr(me, 'first_name', '') or ''} {getattr(me, 'last_name', '') or ''}".strip(),
                "username": f"@{getattr(me, 'username', '')}" if getattr(me, "username", None) else "",
                "user_id": str(getattr(me, "id", "")),
            }

        t0 = time.perf_counter()
        try:
            res = self._async_runner.run(_verify(), timeout=25.0)
            dur = (time.perf_counter() - t0) * 1000.0
            if res.get("password_required"):
                return {
                    "status": "password_required",
                    "message": "Your Telegram account has Two-Step Verification (2FA) enabled. Enter your Telegram Cloud Password and click Verify again.",
                    "telegram": self.get_public_status(),
                }
            self._pending_phone_code_hash = ""
            self._personal_profile = {"name": res["name"], "username": res["username"]}
            self._update_tg_secrets({
                "personal_authorized": True,
                "personal_name": res["name"],
                "personal_username": res["username"],
            })
            self._last_personal_error = ""
            _emit_obs("info", "INFO", "Telegram Personal connected", res["name"], duration_ms=dur, ok=True)
            return {
                "status": "authorized",
                "message": f"Connected Personal Telegram account: {res['name']} {res['username']}!".strip(),
                "telegram": self.get_public_status(),
            }
        except Exception as exc:
            dur = (time.perf_counter() - t0) * 1000.0
            msg = f"{type(exc).__name__}: {exc}"
            self._last_personal_error = msg
            _emit_obs("error", "ALERT", "Telegram Personal verify failed", msg, duration_ms=dur, ok=False)
            return {"status": "error", "message": f"Verification failed: {msg}", "telegram": self.get_public_status()}

    def personal_logout(self) -> Dict[str, Any]:
        """Disconnects Personal Telegram session and removes local session file."""
        async def _do_logout() -> None:
            if self._tg_client is not None:
                try:
                    if self._tg_client.is_connected():
                        await self._tg_client.log_out()
                except Exception:
                    try:
                        await self._tg_client.disconnect()
                    except Exception:
                        pass
                self._tg_client = None

        try:
            if self._tg_client is not None:
                self._async_runner.run(_do_logout(), timeout=10.0)
        except Exception:
            self._tg_client = None

        for suffix in (".session", ".session-journal"):
            p = Path(f"{TELEGRAM_SESSION_BASE}{suffix}")
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
        self._pending_phone_code_hash = ""
        self._personal_profile = {}
        self._update_tg_secrets({"personal_authorized": False, "personal_name": "", "personal_username": ""})
        return {"status": "ok", "message": "Personal Telegram session disconnected.", "telegram": self.get_public_status()}

    def sync_personal_dialogs(self, limit_chats: int = 25, messages_per_chat: int = 12) -> Dict[str, Any]:
        """Fetches recent personal Telegram chats (DMs/groups/channels) and messages via Telethon."""
        if not is_telethon_available():
            return {"status": "unconfigured", "chats": [], "messages": []}
        aid, ahash = self._get_api_pair()
        session_file = Path(f"{TELEGRAM_SESSION_BASE}.session")
        if not aid or not ahash or not session_file.is_file():
            return {"status": "unconfigured", "chats": [], "messages": []}

        async def _sync() -> Dict[str, Any]:
            client = await self._ensure_personal_client_async(aid, ahash)
            if not await client.is_user_authorized():
                return {"unauthorized": True, "chats": [], "messages": []}
            me = await client.get_me()
            me_id = str(getattr(me, "id", ""))
            me_name = f"{getattr(me, 'first_name', '') or ''} {getattr(me, 'last_name', '') or ''}".strip() or "Me"

            chats_out: List[Dict[str, Any]] = []
            msgs_out: List[Dict[str, Any]] = []

            dialogs = await client.get_dialogs(limit=max(1, min(50, int(limit_chats))))
            for dlg in dialogs:
                cid = str(getattr(dlg, "id", ""))
                if not cid:
                    continue
                title = str(getattr(dlg, "name", "") or f"Chat {cid}").strip()
                unread = int(getattr(dlg, "unread_count", 0) or 0)
                is_group = bool(getattr(dlg, "is_group", False))
                is_channel = bool(getattr(dlg, "is_channel", False))
                chat_type = "group" if is_group else ("channel" if is_channel else "private")
                last_msg_obj = getattr(dlg, "message", None)
                last_text = str(getattr(last_msg_obj, "message", "") or "").strip() if last_msg_obj else ""
                last_dt = getattr(last_msg_obj, "date", None) if last_msg_obj else None
                last_iso = last_dt.replace(tzinfo=None).isoformat() if last_dt else datetime.now().isoformat()

                chats_out.append({
                    "channel": "telegram",
                    "transport": "telegram_personal",
                    "chat_id": cid,
                    "title": title,
                    "chat_type": chat_type,
                    "last_message": (last_text or "[Media]")[:200],
                    "last_timestamp": last_iso,
                    "unread_count": unread,
                })

                # Fetch recent messages for the top 12 active chats to stay fast & polite
                if len(chats_out) <= 12:
                    hist = await client.get_messages(dlg.entity, limit=max(1, min(25, int(messages_per_chat))))
                    for m in hist:
                        mid = str(getattr(m, "id", ""))
                        if not mid:
                            continue
                        mtext = str(getattr(m, "message", "") or "").strip() or "[Media / Attachment]"
                        m_out = bool(getattr(m, "out", False))
                        m_dt = getattr(m, "date", None)
                        m_iso = m_dt.replace(tzinfo=None).isoformat() if m_dt else last_iso
                        sender_id = me_id if m_out else str(getattr(m, "sender_id", "") or cid)
                        sender_name = me_name if m_out else title
                        msgs_out.append({
                            "external_id": f"tg_pers:{cid}:{mid}",
                            "channel": "telegram",
                            "transport": "telegram_personal",
                            "chat_id": cid,
                            "chat_title": title,
                            "sender_id": sender_id,
                            "sender_name": sender_name,
                            "direction": "outbound" if m_out else "inbound",
                            "text": mtext,
                            "timestamp": m_iso,
                            "raw_message_id": mid,
                        })

            return {
                "unauthorized": False,
                "me_name": me_name,
                "me_username": f"@{getattr(me, 'username', '')}" if getattr(me, "username", None) else "",
                "chats": chats_out,
                "messages": msgs_out,
            }

        t0 = time.perf_counter()
        try:
            res = self._async_runner.run(_sync(), timeout=35.0)
            dur = (time.perf_counter() - t0) * 1000.0
            if res.get("unauthorized"):
                self._update_tg_secrets({"personal_authorized": False})
                return {"status": "unauthorized", "chats": [], "messages": []}
            self._update_tg_secrets({
                "personal_authorized": True,
                "personal_name": res.get("me_name", ""),
                "personal_username": res.get("me_username", ""),
            })
            self._last_personal_error = ""
            _emit_obs("info", "INFO", "Telegram Personal sync complete", f"{len(res['chats'])} chats, {len(res['messages'])} msgs", duration_ms=dur, ok=True)
            return {"status": "ok", "chats": res["chats"], "messages": res["messages"]}
        except Exception as exc:
            dur = (time.perf_counter() - t0) * 1000.0
            msg = f"{type(exc).__name__}: {exc}"
            self._last_personal_error = msg
            _emit_obs("error", "ALERT", "Telegram Personal sync failed", msg, duration_ms=dur, ok=False)
            return {"status": "error", "error": msg, "chats": [], "messages": []}

    def send_personal_message(
        self,
        chat_id: str,
        text: str,
        reply_to_message_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Sends a real personal Telegram message via Telethon MTProto."""
        if not is_telethon_available():
            return {"status": "error", "message": "Telethon library is not installed."}
        aid, ahash = self._get_api_pair()
        clean_chat = str(chat_id or "").strip()
        clean_text = str(text or "").strip()
        if not aid or not ahash:
            return {"status": "error", "message": "Personal Telegram account is not configured."}
        if not clean_chat or not clean_text:
            return {"status": "error", "message": "Recipient chat_id and message text are required."}

        async def _send() -> Dict[str, Any]:
            client = await self._ensure_personal_client_async(aid, ahash)
            if not await client.is_user_authorized():
                return {"ok": False, "error": "Personal Telegram session is not authorized."}
            target: Any = int(clean_chat) if clean_chat.lstrip("-").isdigit() else clean_chat
            reply_id = int(reply_to_message_id) if (reply_to_message_id and str(reply_to_message_id).isdigit()) else None
            sent = await client.send_message(target, clean_text[:4096], reply_to=reply_id)
            return {"ok": True, "message_id": str(getattr(sent, "id", "") or int(time.time()))}

        t0 = time.perf_counter()
        try:
            res = self._async_runner.run(_send(), timeout=20.0)
            dur = (time.perf_counter() - t0) * 1000.0
            if not res.get("ok"):
                return {"status": "error", "message": str(res.get("error") or "Send failed")}
            msg_id = res["message_id"]
            self._last_personal_error = ""
            _emit_obs("info", "INFO", "Telegram Personal message sent", f"chat={clean_chat}", duration_ms=dur, ok=True)
            return {
                "status": "ok",
                "channel": "telegram",
                "transport": "telegram_personal",
                "chat_id": clean_chat,
                "message_id": msg_id,
                "external_id": f"tg_pers:{clean_chat}:{msg_id}",
                "timestamp": datetime.now().isoformat(),
                "message": f"Sent Personal Telegram message to {clean_chat}.",
            }
        except Exception as exc:
            dur = (time.perf_counter() - t0) * 1000.0
            msg = f"{type(exc).__name__}: {exc}"
            self._last_personal_error = msg
            _emit_obs("error", "ALERT", "Telegram Personal send failed", msg, duration_ms=dur, ok=False)
            return {"status": "error", "message": f"Failed to send Personal Telegram message: {msg}"}

    def mark_personal_chat_read(self, chat_id: str) -> Dict[str, Any]:
        """Marks a personal Telegram dialog as read on Telegram servers."""
        if not is_telethon_available():
            return {"status": "skipped"}
        aid, ahash = self._get_api_pair()
        clean_chat = str(chat_id or "").strip()
        if not aid or not ahash or not clean_chat:
            return {"status": "skipped"}

        async def _ack() -> None:
            client = await self._ensure_personal_client_async(aid, ahash)
            if await client.is_user_authorized():
                target: Any = int(clean_chat) if clean_chat.lstrip("-").isdigit() else clean_chat
                await client.send_read_acknowledge(target)

        try:
            self._async_runner.run(_ack(), timeout=15.0)
            return {"status": "ok"}
        except Exception as exc:
            return {"status": "error", "message": str(exc)}


telegram_bridge = TelegramBridgeClient()
