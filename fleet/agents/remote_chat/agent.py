"""
Unified Telegram & WhatsApp Messaging Hub Agent (`remote_chat`).

Supports BOTH platforms in Dual-Mode directly from the AFCC Dashboard ($0.00 / 0 LLM tokens):
  1. Telegram Personal Account (Telethon MTProto) — reads & replies to all personal DMs,
     groups & channels with interactive OTP / 2FA login right from the Dashboard.
  2. Telegram Bot API (`@BotFather`) — official `/getMe`, `/getUpdates`, `/sendMessage`,
     plus zero-token slash command auto-replies (`/status`, `/briefing`, `/tasks`, `/add`,
     `/water`, `/ram`, `/prs`).
  3. WhatsApp Web QR Bridge (Localhost Node.js Baileys sidecar) — scan QR from WhatsApp
     → Linked Devices to read & reply to personal WhatsApp chats locally.
  4. Official Meta WhatsApp Cloud API — Graph API v20.0 send + HMAC-SHA256 webhook receiver
     + zero-setup `wa.me` click-to-chat fallback.

Persistence & Governance:
  - Conversations & messages stored in local SQLite (`messaging_chats`, `messaging_messages`).
  - All secrets encrypted at rest via `fleet.core.crypto_vault` (DPAPI + AES-256-GCM).
  - Full Observability Brain error/latency telemetry and 1-click Task / Briefing / Mark Read actions.
"""

from __future__ import annotations

from datetime import datetime
import hashlib
import hmac
import json
from pathlib import Path
import time
from typing import Any, Dict, List, Optional
import urllib.parse

from fleet.core.base_agent import FleetAgent
from fleet.integrations.telegram_client import telegram_bridge
from fleet.integrations.whatsapp_client import whatsapp_bridge


class RemoteChatAgent(FleetAgent):
    """Unified Bidirectional Telegram & WhatsApp Messaging Hub Agent."""

    def __init__(
        self,
        agent_dir: Optional[Path] = None,
        config: Optional[Dict[str, Any]] = None,
        event_bus=None,
        db=None,
    ):
        base_dir = agent_dir or Path(__file__).resolve().parent
        super().__init__(agent_dir=base_dir, config=config or {}, event_bus=event_bus, db=db)
        self._message_history: List[Dict[str, Any]] = []
        self._schema_ready = False

    @property
    def id(self) -> str:
        return "remote_chat"

    @property
    def name(self) -> str:
        return "Telegram & WhatsApp"

    @property
    def icon(self) -> str:
        return "📱"

    @property
    def order(self) -> int:
        return 75

    def get_agent_settings_schema(self) -> List[Dict[str, Any]]:
        return [
            {
                "id": "telegram_enabled",
                "label": "Enable Telegram Integration (Personal + Bot)",
                "type": "boolean",
                "default": True,
                "description": "Enable Telegram Personal MTProto & Bot API sync from the Dashboard",
            },
            {
                "id": "whatsapp_enabled",
                "label": "Enable WhatsApp Integration (QR Bridge + Cloud API)",
                "type": "boolean",
                "default": True,
                "description": "Enable WhatsApp Web QR Bridge & Meta Cloud API sync from the Dashboard",
            },
            {
                "id": "allowed_senders",
                "label": "Allowed Bot Command Senders (Comma-Separated)",
                "type": "text",
                "default": "owner_local",
                "description": "Sender allowlist for automated bot command execution",
            },
            {
                "id": "daily_push_briefing",
                "label": "Push Morning Briefing to Mobile (08:30)",
                "type": "boolean",
                "default": True,
                "description": "Automatically send daily briefing summary to configured mobile chat",
            },
        ]

    # ------------------------------------------------------------------
    # SQLite Schema & Persistence (100% Static Parameterized SQL)
    # ------------------------------------------------------------------
    def _get_db(self) -> Any:
        if self._raw_db is not None:
            return self._raw_db
        try:
            import fleet.server as srv
            return getattr(srv, "db", None)
        except Exception:
            return None

    def _ensure_messaging_schema(self, db: Any = None) -> bool:
        target_db = db or self._get_db()
        if target_db is None:
            return False
        if self._schema_ready and db is None:
            return True
        try:
            conn = target_db._get_connection()
            with conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS messaging_chats (
                        chat_key TEXT PRIMARY KEY,
                        channel TEXT NOT NULL,
                        transport TEXT NOT NULL,
                        chat_id TEXT NOT NULL,
                        title TEXT NOT NULL,
                        chat_type TEXT DEFAULT 'private',
                        last_message TEXT DEFAULT '',
                        last_timestamp TEXT DEFAULT '',
                        unread_count INTEGER DEFAULT 0,
                        muted INTEGER DEFAULT 0,
                        updated_at TEXT NOT NULL
                    )
                    """
                )
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS messaging_messages (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        external_id TEXT UNIQUE NOT NULL,
                        chat_key TEXT NOT NULL,
                        channel TEXT NOT NULL,
                        transport TEXT NOT NULL,
                        chat_id TEXT NOT NULL,
                        sender_id TEXT DEFAULT '',
                        sender_name TEXT DEFAULT '',
                        direction TEXT NOT NULL,
                        text TEXT NOT NULL,
                        timestamp TEXT NOT NULL,
                        raw_message_id TEXT DEFAULT '',
                        is_read INTEGER DEFAULT 0,
                        status TEXT DEFAULT 'active',
                        task_id INTEGER DEFAULT 0
                    )
                    """
                )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_msg_chat_ts ON messaging_messages(chat_key, timestamp DESC)"
                )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_msg_chan_ts ON messaging_messages(channel, timestamp DESC)"
                )
            if db is None:
                self._schema_ready = True
            return True
        except Exception:
            return False

    def _chat_key(self, channel: str, transport: str, chat_id: str) -> str:
        return f"{str(channel).strip().lower()}:{str(transport).strip().lower()}:{str(chat_id).strip()}"

    def _upsert_chat(self, chat: Dict[str, Any], db: Any = None) -> None:
        target_db = db or self._get_db()
        if not self._ensure_messaging_schema(target_db):
            return
        channel = str(chat.get("channel") or "telegram").strip().lower()
        transport = str(chat.get("transport") or "telegram_bot").strip().lower()
        chat_id = str(chat.get("chat_id") or "").strip()
        if not chat_id:
            return
        ckey = self._chat_key(channel, transport, chat_id)
        title = str(chat.get("title") or chat_id).strip()[:160]
        ctype = str(chat.get("chat_type") or "private").strip()[:40]
        last_msg = str(chat.get("last_message") or "").strip()[:300]
        last_ts = str(chat.get("last_timestamp") or datetime.now().isoformat())
        now_iso = datetime.now().isoformat()
        unread_abs = chat.get("unread_count")
        unread_delta = int(chat.get("unread_delta") or 0)

        conn = target_db._get_connection()
        with conn:
            if unread_abs is not None:
                conn.execute(
                    """
                    INSERT INTO messaging_chats (
                        chat_key, channel, transport, chat_id, title, chat_type,
                        last_message, last_timestamp, unread_count, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(chat_key) DO UPDATE SET
                        title = CASE WHEN excluded.title != '' THEN excluded.title ELSE messaging_chats.title END,
                        last_message = CASE WHEN excluded.last_message != '' THEN excluded.last_message ELSE messaging_chats.last_message END,
                        last_timestamp = CASE WHEN excluded.last_timestamp >= messaging_chats.last_timestamp THEN excluded.last_timestamp ELSE messaging_chats.last_timestamp END,
                        unread_count = excluded.unread_count,
                        updated_at = excluded.updated_at
                    """,
                    (ckey, channel, transport, chat_id, title, ctype, last_msg, last_ts, max(0, int(unread_abs)), now_iso),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO messaging_chats (
                        chat_key, channel, transport, chat_id, title, chat_type,
                        last_message, last_timestamp, unread_count, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(chat_key) DO UPDATE SET
                        title = CASE WHEN excluded.title != '' THEN excluded.title ELSE messaging_chats.title END,
                        last_message = CASE WHEN excluded.last_message != '' THEN excluded.last_message ELSE messaging_chats.last_message END,
                        last_timestamp = CASE WHEN excluded.last_timestamp >= messaging_chats.last_timestamp THEN excluded.last_timestamp ELSE messaging_chats.last_timestamp END,
                        unread_count = MAX(0, messaging_chats.unread_count + ?),
                        updated_at = excluded.updated_at
                    """,
                    (ckey, channel, transport, chat_id, title, ctype, last_msg, last_ts, max(0, unread_delta), now_iso, unread_delta),
                )

    def _upsert_message(self, msg: Dict[str, Any], db: Any = None) -> bool:
        target_db = db or self._get_db()
        if not self._ensure_messaging_schema(target_db):
            return False
        channel = str(msg.get("channel") or "telegram").strip().lower()
        transport = str(msg.get("transport") or "telegram_bot").strip().lower()
        chat_id = str(msg.get("chat_id") or "").strip()
        text = str(msg.get("text") or "").strip()
        if not chat_id or not text:
            return False
        ckey = self._chat_key(channel, transport, chat_id)
        ext_id = str(msg.get("external_id") or f"{transport}:{chat_id}:{int(time.time() * 1000)}")
        direction = str(msg.get("direction") or "inbound").strip().lower()
        ts_iso = str(msg.get("timestamp") or datetime.now().isoformat())
        is_read = 1 if direction == "outbound" else int(msg.get("is_read") or 0)

        conn = target_db._get_connection()
        inserted = False
        with conn:
            cur = conn.execute(
                """
                INSERT OR IGNORE INTO messaging_messages (
                    external_id, chat_key, channel, transport, chat_id,
                    sender_id, sender_name, direction, text, timestamp,
                    raw_message_id, is_read, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active')
                """,
                (
                    ext_id,
                    ckey,
                    channel,
                    transport,
                    chat_id,
                    str(msg.get("sender_id") or ""),
                    str(msg.get("sender_name") or chat_id)[:120],
                    direction,
                    text[:4000],
                    ts_iso,
                    str(msg.get("raw_message_id") or ""),
                    is_read,
                ),
            )
            inserted = cur.rowcount > 0

        # Ensure parent chat exists & has fresh preview
        self._upsert_chat(
            {
                "channel": channel,
                "transport": transport,
                "chat_id": chat_id,
                "title": str(msg.get("chat_title") or msg.get("sender_name") or chat_id),
                "last_message": text[:200],
                "last_timestamp": ts_iso,
                "unread_delta": 1 if (inserted and direction == "inbound") else 0,
            },
            db=target_db,
        )
        return inserted

    def list_chats(self, channel: str = "all", limit: int = 50, db: Any = None) -> List[Dict[str, Any]]:
        target_db = db or self._get_db()
        if not self._ensure_messaging_schema(target_db):
            return []
        conn = target_db._get_connection()
        clean_chan = str(channel or "all").strip().lower()
        cap = max(1, min(100, int(limit)))
        if clean_chan in ("telegram", "whatsapp"):
            rows = conn.execute(
                """
                SELECT chat_key, channel, transport, chat_id, title, chat_type,
                       last_message, last_timestamp, unread_count, muted
                FROM messaging_chats
                WHERE channel = ?
                ORDER BY last_timestamp DESC
                LIMIT ?
                """,
                (clean_chan, cap),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT chat_key, channel, transport, chat_id, title, chat_type,
                       last_message, last_timestamp, unread_count, muted
                FROM messaging_chats
                ORDER BY last_timestamp DESC
                LIMIT ?
                """,
                (cap,),
            ).fetchall()
        return [
            {
                "chat_key": str(r[0]),
                "channel": str(r[1]),
                "transport": str(r[2]),
                "chat_id": str(r[3]),
                "title": str(r[4]),
                "chat_type": str(r[5]),
                "last_message": str(r[6]),
                "last_timestamp": str(r[7]),
                "unread_count": int(r[8] or 0),
                "muted": bool(r[9]),
            }
            for r in rows
        ]

    def list_messages(
        self,
        chat_key: str = "",
        channel: str = "all",
        limit: int = 60,
        db: Any = None,
    ) -> List[Dict[str, Any]]:
        target_db = db or self._get_db()
        if not self._ensure_messaging_schema(target_db):
            return []
        conn = target_db._get_connection()
        cap = max(1, min(200, int(limit)))
        clean_key = str(chat_key or "").strip()
        clean_chan = str(channel or "all").strip().lower()

        if clean_key:
            rows = conn.execute(
                """
                SELECT id, external_id, chat_key, channel, transport, chat_id,
                       sender_id, sender_name, direction, text, timestamp,
                       raw_message_id, is_read, status, task_id
                FROM messaging_messages
                WHERE chat_key = ? AND status != 'ignored'
                ORDER BY timestamp DESC, id DESC
                LIMIT ?
                """,
                (clean_key, cap),
            ).fetchall()
            rows = list(reversed(rows))
        elif clean_chan in ("telegram", "whatsapp"):
            rows = conn.execute(
                """
                SELECT id, external_id, chat_key, channel, transport, chat_id,
                       sender_id, sender_name, direction, text, timestamp,
                       raw_message_id, is_read, status, task_id
                FROM messaging_messages
                WHERE channel = ? AND status != 'ignored'
                ORDER BY timestamp DESC, id DESC
                LIMIT ?
                """,
                (clean_chan, cap),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, external_id, chat_key, channel, transport, chat_id,
                       sender_id, sender_name, direction, text, timestamp,
                       raw_message_id, is_read, status, task_id
                FROM messaging_messages
                WHERE status != 'ignored'
                ORDER BY timestamp DESC, id DESC
                LIMIT ?
                """,
                (cap,),
            ).fetchall()

        return [
            {
                "id": int(r[0]),
                "external_id": str(r[1]),
                "chat_key": str(r[2]),
                "channel": str(r[3]),
                "transport": str(r[4]),
                "chat_id": str(r[5]),
                "sender_id": str(r[6]),
                "sender_name": str(r[7]),
                "direction": str(r[8]),
                "text": str(r[9]),
                "timestamp": str(r[10]),
                "raw_message_id": str(r[11]),
                "is_read": bool(r[12]),
                "status": str(r[13]),
                "task_id": int(r[14] or 0),
            }
            for r in rows
        ]

    def get_unread_summary(self, db: Any = None) -> Dict[str, int]:
        target_db = db or self._get_db()
        out = {"total_unread": 0, "telegram_unread": 0, "whatsapp_unread": 0, "total_chats": 0, "total_messages": 0}
        if not self._ensure_messaging_schema(target_db):
            return out
        try:
            conn = target_db._get_connection()
            rows = conn.execute(
                "SELECT channel, COUNT(*), COALESCE(SUM(unread_count), 0) FROM messaging_chats GROUP BY channel"
            ).fetchall()
            for r in rows:
                ch = str(r[0] or "").lower()
                cnt = int(r[1] or 0)
                unr = int(r[2] or 0)
                out["total_chats"] += cnt
                out["total_unread"] += unr
                if ch == "telegram":
                    out["telegram_unread"] += unr
                elif ch == "whatsapp":
                    out["whatsapp_unread"] += unr
            msg_cnt = conn.execute("SELECT COUNT(*) FROM messaging_messages").fetchone()
            out["total_messages"] = int(msg_cnt[0] if msg_cnt else 0)
        except Exception:
            pass
        return out

    def get_micro_widget(self) -> Dict[str, Any]:
        stats = self.get_unread_summary()
        return {
            "agent_id": self.id,
            "title": self.display_name,
            "icon": self.display_icon,
            "size": "1x1",
            "primary_metric": f"{stats['total_unread']} Unread" if stats["total_unread"] > 0 else f"{stats['total_chats']} Chats",
            "secondary_label": "Telegram & WhatsApp",
            "quick_action": {
                "label": "🔄 Sync Inbox",
                "task": "sync",
            },
        }

    # ------------------------------------------------------------------
    # Live Sync Across All Connected Bridges
    # ------------------------------------------------------------------
    def sync_all_channels(self, db: Any = None) -> Dict[str, Any]:
        """Pulls fresh chats & messages from Telegram Personal, Telegram Bot, and WhatsApp Web QR Bridge."""
        target_db = db or self._get_db()
        self._ensure_messaging_schema(target_db)
        report: Dict[str, Any] = {
            "status": "ok",
            "telegram_personal": {"status": "unconfigured", "new_messages": 0, "chats": 0},
            "telegram_bot": {"status": "unconfigured", "new_messages": 0, "auto_replied": 0},
            "whatsapp_web": {"status": "stopped", "new_messages": 0, "chats": 0},
            "synced_at": datetime.now().isoformat(),
        }

        # 1. Telegram Personal (Telethon MTProto)
        tp = telegram_bridge.sync_personal_dialogs(limit_chats=25, messages_per_chat=12)
        report["telegram_personal"]["status"] = tp.get("status", "unconfigured")
        if tp.get("status") == "ok":
            for c in tp.get("chats") or []:
                self._upsert_chat(c, db=target_db)
            new_cnt = sum(1 for m in (tp.get("messages") or []) if self._upsert_message(m, db=target_db))
            report["telegram_personal"]["chats"] = len(tp.get("chats") or [])
            report["telegram_personal"]["new_messages"] = new_cnt
        elif tp.get("error"):
            report["telegram_personal"]["error"] = tp["error"]

        # 2. Telegram Bot API (/getUpdates) + auto-execute Fleet slash commands
        tb = telegram_bridge.poll_bot_updates(limit=50)
        report["telegram_bot"]["status"] = tb.get("status", "unconfigured")
        if tb.get("status") == "ok":
            new_cnt = 0
            auto_replied = 0
            for m in tb.get("messages") or []:
                is_new = self._upsert_message(m, db=target_db)
                if is_new:
                    new_cnt += 1
                    txt = str(m.get("text") or "").strip()
                    if tb.get("auto_reply_commands") and txt.startswith("/"):
                        cmd_res = self.handle_incoming_message(
                            channel="telegram",
                            sender_id=str(m.get("sender_id") or m.get("chat_id") or ""),
                            text=txt,
                            enforce_allowlist=False,
                        )
                        reply_txt = str(cmd_res.get("reply") or "").strip()
                        if reply_txt:
                            sent = telegram_bridge.send_bot_message(
                                chat_id=str(m["chat_id"]),
                                text=reply_txt,
                                reply_to_message_id=str(m.get("raw_message_id") or ""),
                            )
                            if sent.get("status") == "ok":
                                auto_replied += 1
                                self._upsert_message(
                                    {
                                        "external_id": sent["external_id"],
                                        "channel": "telegram",
                                        "transport": "telegram_bot",
                                        "chat_id": str(m["chat_id"]),
                                        "chat_title": str(m.get("chat_title") or m["chat_id"]),
                                        "sender_id": "fleet_bot",
                                        "sender_name": "AFCC Fleet Bot",
                                        "direction": "outbound",
                                        "text": reply_txt,
                                        "timestamp": sent["timestamp"],
                                        "raw_message_id": sent["message_id"],
                                    },
                                    db=target_db,
                                )
            report["telegram_bot"]["new_messages"] = new_cnt
            report["telegram_bot"]["auto_replied"] = auto_replied
        elif tb.get("error"):
            report["telegram_bot"]["error"] = tb["error"]

        # 3. Local WhatsApp Web QR Bridge
        wb = whatsapp_bridge.sync_bridge_messages()
        report["whatsapp_web"]["status"] = wb.get("connection") or wb.get("status", "stopped")
        if wb.get("status") == "ok":
            for c in wb.get("chats") or []:
                self._upsert_chat(c, db=target_db)
            new_cnt = sum(1 for m in (wb.get("messages") or []) if self._upsert_message(m, db=target_db))
            report["whatsapp_web"]["chats"] = len(wb.get("chats") or [])
            report["whatsapp_web"]["new_messages"] = new_cnt

        report["unread"] = self.get_unread_summary(db=target_db)
        return report

    # ------------------------------------------------------------------
    # Unified Outbound Send (Auto-Routes Across Connected Transports)
    # ------------------------------------------------------------------
    def send_real_message(
        self,
        channel: str,
        chat_id: str,
        text: str,
        transport: str = "auto",
        chat_title: str = "",
        reply_to_message_id: Optional[str] = None,
        db: Any = None,
    ) -> Dict[str, Any]:
        """Routes and sends a real message through the appropriate Telegram or WhatsApp bridge."""
        target_db = db or self._get_db()
        clean_chan = str(channel or "telegram").strip().lower()
        clean_trans = str(transport or "auto").strip().lower()
        clean_chat = str(chat_id or "").strip()
        clean_text = str(text or "").strip()
        if not clean_text:
            return {"status": "error", "message": "Message text cannot be empty."}

        res: Dict[str, Any]
        if clean_chan == "telegram":
            tg_st = telegram_bridge.get_public_status()
            if clean_trans == "telegram_personal" or (clean_trans == "auto" and tg_st["personal"]["authorized"]):
                res = telegram_bridge.send_personal_message(clean_chat, clean_text, reply_to_message_id=reply_to_message_id)
            elif clean_trans == "telegram_bot" or (clean_trans == "auto" and tg_st["bot"]["configured"]):
                res = telegram_bridge.send_bot_message(clean_chat, clean_text, reply_to_message_id=reply_to_message_id)
            else:
                return {
                    "status": "error",
                    "message": "Telegram is not connected yet. Link your Personal Telegram (OTP) or enter a @BotFather token in Setup.",
                }
        elif clean_chan == "whatsapp":
            wa_st = whatsapp_bridge.get_public_status()
            if clean_trans == "whatsapp_web" or (clean_trans == "auto" and wa_st["web_bridge"]["connection"] == "connected"):
                res = whatsapp_bridge.send_bridge_message(clean_chat, clean_text)
            elif clean_trans == "whatsapp_cloud" or (clean_trans == "auto" and wa_st["cloud"]["configured"]):
                res = whatsapp_bridge.send_cloud_message(clean_chat, clean_text)
            else:
                return {
                    "status": "error",
                    "message": "WhatsApp is not connected yet. Start & scan the WhatsApp Web QR Bridge or configure Meta Cloud API.",
                    "wa_me_url": whatsapp_bridge.build_click_to_chat_url(clean_chat, clean_text),
                }
        else:
            return {"status": "error", "message": f"Unsupported channel '{clean_chan}'."}

        if res.get("status") == "ok":
            self._upsert_message(
                {
                    "external_id": res["external_id"],
                    "channel": clean_chan,
                    "transport": res["transport"],
                    "chat_id": res["chat_id"],
                    "chat_title": chat_title or res["chat_id"],
                    "sender_id": "me",
                    "sender_name": "You (AFCC)",
                    "direction": "outbound",
                    "text": clean_text,
                    "timestamp": res["timestamp"],
                    "raw_message_id": res.get("message_id", ""),
                    "is_read": 1,
                },
                db=target_db,
            )
        return res

    # ------------------------------------------------------------------
    # Message Actions (+ Add to Tasks, OK / Mark Read, Ignore)
    # ------------------------------------------------------------------
    def apply_message_action(self, message_id: int, action: str, db: Any = None) -> Dict[str, Any]:
        target_db = db or self._get_db()
        if not self._ensure_messaging_schema(target_db):
            return {"status": "error", "message": "Database unavailable"}
        act = str(action or "").strip().lower()
        conn = target_db._get_connection()
        row = conn.execute(
            """
            SELECT id, chat_key, channel, transport, chat_id, sender_name, text
            FROM messaging_messages WHERE id = ?
            """,
            (int(message_id),),
        ).fetchone()
        if not row:
            return {"status": "error", "message": f"Message #{message_id} not found."}

        chat_key = str(row[1])
        channel = str(row[2])
        transport = str(row[3])
        chat_id = str(row[4])
        sender_name = str(row[5])
        msg_text = str(row[6])

        if act == "add_task":
            title = f"[{channel.title()}] {sender_name}: {msg_text[:90]}"
            tid = 0
            if hasattr(target_db, "add_task"):
                tid = int(target_db.add_task(title=title, priority="P2", source=f"{channel}_inbox") or 0)
            with conn:
                conn.execute("UPDATE messaging_messages SET task_id = ?, is_read = 1 WHERE id = ?", (tid, int(message_id)))
            return {"status": "ok", "action": "add_task", "task_id": tid, "title": title}

        if act in ("ok", "mark_read"):
            with conn:
                conn.execute("UPDATE messaging_messages SET is_read = 1, status = 'ok' WHERE id = ?", (int(message_id),))
                conn.execute("UPDATE messaging_chats SET unread_count = MAX(0, unread_count - 1) WHERE chat_key = ?", (chat_key,))
            if transport == "telegram_personal":
                telegram_bridge.mark_personal_chat_read(chat_id)
            return {"status": "ok", "action": act, "message_id": int(message_id)}

        if act == "ignore":
            with conn:
                conn.execute("UPDATE messaging_messages SET is_read = 1, status = 'ignored' WHERE id = ?", (int(message_id),))
                conn.execute("UPDATE messaging_chats SET unread_count = MAX(0, unread_count - 1) WHERE chat_key = ?", (chat_key,))
            return {"status": "ok", "action": "ignore", "message_id": int(message_id)}

        return {"status": "error", "message": f"Unsupported action '{act}'."}

    def mark_chat_read(self, chat_key: str, db: Any = None) -> Dict[str, Any]:
        target_db = db or self._get_db()
        if not self._ensure_messaging_schema(target_db):
            return {"status": "error", "message": "Database unavailable"}
        conn = target_db._get_connection()
        row = conn.execute("SELECT transport, chat_id FROM messaging_chats WHERE chat_key = ?", (chat_key,)).fetchone()
        with conn:
            conn.execute("UPDATE messaging_chats SET unread_count = 0 WHERE chat_key = ?", (chat_key,))
            conn.execute("UPDATE messaging_messages SET is_read = 1 WHERE chat_key = ?", (chat_key,))
        if row and str(row[0]) == "telegram_personal":
            telegram_bridge.mark_personal_chat_read(str(row[1]))
        return {"status": "ok", "chat_key": chat_key}

    def push_daily_briefing(
        self,
        channel: str = "telegram",
        chat_id: str = "",
        transport: str = "auto",
        db: Any = None,
    ) -> Dict[str, Any]:
        """Builds today's zero-token Daily Briefing and delivers it to Telegram or WhatsApp."""
        target_db = db or self._get_db()
        from fleet.core.omnibar_dispatcher import dispatch_omnibar_query

        res = dispatch_omnibar_query("Give me my daily briefing", db=target_db)
        briefing_text = f"⚡ {res.get('title', 'AFCC Daily Briefing')}\n\n{res.get('message', '')}".strip()
        return self.send_real_message(
            channel=channel,
            chat_id=chat_id,
            text=briefing_text,
            transport=transport,
            db=target_db,
        )

    # ------------------------------------------------------------------
    # Legacy Config, Webhook Signature & Simulator Compatibility
    # ------------------------------------------------------------------
    def _get_bridge_config(self) -> Dict[str, Any]:
        cfg = {
            "telegram_enabled": True,
            "whatsapp_enabled": True,
            "telegram_bot_username": telegram_bridge.get_public_status()["bot"].get("username") or "@PersonalFleetBot",
            "whatsapp_Display_phone": whatsapp_bridge.get_public_status()["cloud"].get("display_phone") or "Not Configured",
            "allowed_senders": ["owner_local", "admin_telegram", "admin_whatsapp"],
            "commands_supported": [
                "/status — Live Fleet health, Harmony score & active agents",
                "/briefing — Executive Morning Briefing summary",
                "/tasks — List open priority tasks",
                "/add <title> — Add a new P1/P2 task from mobile",
                "/water — Log +250ml hydration glass",
                "/ram — Trigger autonomic RAM working-set cleanup",
                "/prs — Check unmerged branches & PR governance status",
            ],
        }
        target_db = self._get_db()
        if target_db and hasattr(target_db, "get_setting"):
            raw = target_db.get_setting("remote_chat_config", "")
            if raw:
                try:
                    saved = json.loads(raw)
                    if isinstance(saved, dict):
                        cfg.update(saved)
                except Exception:
                    pass
        return cfg

    def verify_webhook_signature(self, body_bytes: bytes, signature_header: str, secret: str) -> bool:
        """Verifies HMAC-SHA256 webhook signature (`sha256=<hex>`) from Telegram/WhatsApp."""
        if not secret or not signature_header:
            return False
        expected = hmac.new(secret.encode("utf-8"), body_bytes, hashlib.sha256).hexdigest()
        clean_sig = signature_header.replace("sha256=", "").strip()
        return hmac.compare_digest(expected, clean_sig)

    def handle_incoming_message(
        self,
        channel: str,
        sender_id: str,
        text: str,
        enforce_allowlist: bool = False,
    ) -> Dict[str, Any]:
        """Processes an incoming Telegram or WhatsApp command ($0.00 / 0 LLM tokens) via OmnibarDispatcher."""
        cfg = self._get_bridge_config()
        allowed = [str(s).strip() for s in cfg.get("allowed_senders", []) if str(s).strip()]
        if enforce_allowlist and allowed and sender_id not in allowed:
            return {
                "status": "rejected",
                "channel": channel,
                "sender_id": sender_id,
                "reply": f"🔒 Unauthorized sender '{sender_id}'. Add to Allowed Chat IDs in AFCC.",
            }

        clean_text = (text or "").strip()
        if not clean_text:
            return {"status": "error", "message": "Empty message text."}

        target_db = self._get_db()
        cmd_lower = clean_text.lower()
        if cmd_lower in ("/status", "status"):
            omni_query = "status"
        elif cmd_lower in ("/briefing", "briefing"):
            omni_query = "Give me my daily briefing"
        elif cmd_lower in ("/tasks", "tasks"):
            omni_query = "What are my pending tasks?"
        elif cmd_lower.startswith("/add "):
            task_title = clean_text[5:].strip()
            if target_db and hasattr(target_db, "add_task"):
                tid = target_db.add_task(title=task_title, priority="P1", source=f"{channel}_bot")
                reply_txt = f"✅ Added P1 Task #{tid}: {task_title}"
                entry = {
                    "id": len(self._message_history) + 1,
                    "channel": channel,
                    "direction": "inbound_command",
                    "sender_id": sender_id,
                    "text": clean_text,
                    "reply": reply_txt,
                    "timestamp": datetime.now().isoformat(),
                }
                self._message_history.insert(0, entry)
                return {"status": "ok", "channel": channel, "reply": reply_txt, "entry": entry}
            omni_query = f"add task {task_title}"
        elif cmd_lower in ("/water", "water"):
            omni_query = "@health water +250"
        elif cmd_lower in ("/ram", "ram"):
            omni_query = "@optimizer run"
        elif cmd_lower in ("/prs", "prs"):
            omni_query = "@pr_review run"
        else:
            omni_query = clean_text

        from fleet.core.omnibar_dispatcher import dispatch_omnibar_query

        res = dispatch_omnibar_query(omni_query, db=target_db)
        reply_txt = f"{res.get('title', '⚡ Fleet Bot')}\n{res.get('message', '')}".strip()

        entry = {
            "id": len(self._message_history) + 1,
            "channel": channel,
            "direction": "bidirectional",
            "sender_id": sender_id,
            "text": clean_text,
            "reply": reply_txt,
            "timestamp": datetime.now().isoformat(),
        }
        self._message_history.insert(0, entry)
        if len(self._message_history) > 50:
            del self._message_history[50:]

        return {
            "status": "ok",
            "channel": channel,
            "sender_id": sender_id,
            "query": clean_text,
            "reply": reply_txt,
            "entry": entry,
            "tokens_used": 0,
            "cost_usd": "$0.00",
        }

    def send_outbound_message(self, channel: str, recipient: str, message: str) -> Dict[str, Any]:
        """Backwards-compatible outbound send helper; uses real bridge when configured, falls back to local log."""
        real_res = self.send_real_message(channel=channel, chat_id=recipient, text=message, transport="auto")
        if real_res.get("status") == "ok":
            return real_res
        entry = {
            "id": len(self._message_history) + 1,
            "channel": channel,
            "direction": "outbound",
            "sender_id": recipient or "owner_local",
            "text": message,
            "reply": real_res.get("message") or "Queued locally (configure bridge for live delivery)",
            "timestamp": datetime.now().isoformat(),
        }
        self._message_history.insert(0, entry)
        return {
            "status": "ok",
            "delivered_live": False,
            "channel": channel,
            "recipient": recipient,
            "message": real_res.get("message") or f"Queued {channel.title()} message locally.",
            "wa_me_url": real_res.get("wa_me_url", ""),
            "entry": entry,
        }

    def get_status_snapshot(self) -> Dict[str, Any]:
        cfg = self._get_bridge_config()
        tg_status = telegram_bridge.get_public_status()
        wa_status = whatsapp_bridge.get_public_status()
        unread = self.get_unread_summary()
        return {
            "status": "ok",
            "config": cfg,
            "telegram": tg_status,
            "whatsapp": wa_status,
            "unread": unread,
            "history": self._message_history[:25],
            "history_count": len(self._message_history),
            "tokens_used": 0,
            "cost_usd": "$0.00",
        }

    # ------------------------------------------------------------------
    # REST API Routes Registration
    # ------------------------------------------------------------------
    def register_routes(self, router) -> None:
        @router.get("/api/remote_chat/status")
        def get_remote_chat_status(handler: Any, parsed_url: Any):
            handler._send_json(self.get_status_snapshot())

        @router.get("/api/remote_chat/chats")
        def get_remote_chat_chats(handler: Any, parsed_url: urllib.parse.ParseResult):
            qs = urllib.parse.parse_qs(parsed_url.query)
            channel = str((qs.get("channel") or ["all"])[0]).strip()
            try:
                limit = int((qs.get("limit") or ["50"])[0])
            except Exception:
                limit = 50
            handler._send_json({
                "status": "ok",
                "chats": self.list_chats(channel=channel, limit=limit),
                "unread": self.get_unread_summary(),
            })

        @router.get("/api/remote_chat/messages")
        def get_remote_chat_messages(handler: Any, parsed_url: urllib.parse.ParseResult):
            qs = urllib.parse.parse_qs(parsed_url.query)
            chat_key = str((qs.get("chat_key") or [""])[0]).strip()
            channel = str((qs.get("channel") or ["all"])[0]).strip()
            try:
                limit = int((qs.get("limit") or ["60"])[0])
            except Exception:
                limit = 60
            if chat_key and str((qs.get("mark_read") or ["0"])[0]).strip() in ("1", "true"):
                self.mark_chat_read(chat_key)
            handler._send_json({
                "status": "ok",
                "chat_key": chat_key,
                "messages": self.list_messages(chat_key=chat_key, channel=channel, limit=limit),
                "unread": self.get_unread_summary(),
            })

        @router.post("/api/remote_chat/sync")
        def post_remote_chat_sync(handler: Any, body: Dict[str, Any]):
            handler._send_json(self.sync_all_channels())

        @router.post("/api/remote_chat/send")
        def post_remote_chat_send(handler: Any, body: Dict[str, Any]):
            payload = body if isinstance(body, dict) else {}
            channel = str(payload.get("channel") or "telegram").strip().lower()
            transport = str(payload.get("transport") or "auto").strip().lower()
            chat_id = str(payload.get("chat_id") or payload.get("recipient") or "").strip()
            text = str(payload.get("text") or payload.get("message") or "").strip()
            chat_title = str(payload.get("chat_title") or "").strip()
            reply_to = str(payload.get("reply_to_message_id") or "").strip() or None
            if payload.get("allow_local_fallback"):
                res = self.send_outbound_message(channel=channel, recipient=chat_id, message=text)
            else:
                res = self.send_real_message(
                    channel=channel,
                    chat_id=chat_id,
                    text=text,
                    transport=transport,
                    chat_title=chat_title,
                    reply_to_message_id=reply_to,
                )
            handler._send_json(res, status=200 if res.get("status") == "ok" else 400)

        @router.post("/api/remote_chat/message/action")
        def post_remote_chat_message_action(handler: Any, body: Dict[str, Any]):
            payload = body if isinstance(body, dict) else {}
            if payload.get("chat_key") and str(payload.get("action") or "").lower() == "mark_chat_read":
                handler._send_json(self.mark_chat_read(str(payload["chat_key"])))
                return
            try:
                mid = int(payload.get("message_id") or 0)
            except Exception:
                mid = 0
            action = str(payload.get("action") or "").strip()
            if not mid or not action:
                handler._send_json({"status": "error", "message": "message_id and action are required."}, status=400)
                return
            res = self.apply_message_action(message_id=mid, action=action)
            handler._send_json(res, status=200 if res.get("status") == "ok" else 400)

        @router.post("/api/remote_chat/briefing/push")
        def post_remote_chat_briefing_push(handler: Any, body: Dict[str, Any]):
            payload = body if isinstance(body, dict) else {}
            res = self.push_daily_briefing(
                channel=str(payload.get("channel") or "telegram"),
                chat_id=str(payload.get("chat_id") or ""),
                transport=str(payload.get("transport") or "auto"),
            )
            handler._send_json(res, status=200 if res.get("status") == "ok" else 400)

        # --- Telegram Bot & Personal Account Routes ---
        @router.post("/api/remote_chat/telegram/bot/config")
        def post_telegram_bot_config(handler: Any, body: Dict[str, Any]):
            payload = body if isinstance(body, dict) else {}
            res = telegram_bridge.configure_bot(
                bot_token=payload.get("bot_token"),
                default_chat_id=payload.get("default_chat_id"),
                auto_reply_commands=payload.get("auto_reply_commands"),
            )
            handler._send_json(res, status=200 if res.get("status") == "ok" else 400)

        @router.post("/api/remote_chat/telegram/personal/request_code")
        def post_telegram_personal_request_code(handler: Any, body: Dict[str, Any]):
            payload = body if isinstance(body, dict) else {}
            res = telegram_bridge.personal_request_code(
                api_id=str(payload.get("api_id") or ""),
                api_hash=str(payload.get("api_hash") or ""),
                phone=str(payload.get("phone") or ""),
            )
            handler._send_json(res, status=200 if res.get("status") in ("code_sent", "authorized") else 400)

        @router.post("/api/remote_chat/telegram/personal/verify_code")
        def post_telegram_personal_verify_code(handler: Any, body: Dict[str, Any]):
            payload = body if isinstance(body, dict) else {}
            res = telegram_bridge.personal_verify_code(
                code=str(payload.get("code") or ""),
                password=str(payload.get("password") or ""),
            )
            handler._send_json(res, status=200 if res.get("status") in ("authorized", "password_required") else 400)

        @router.post("/api/remote_chat/telegram/personal/logout")
        def post_telegram_personal_logout(handler: Any, body: Dict[str, Any]):
            handler._send_json(telegram_bridge.personal_logout())

        # --- WhatsApp Cloud API & Local Web QR Bridge Routes ---
        @router.post("/api/remote_chat/whatsapp/cloud/config")
        def post_whatsapp_cloud_config(handler: Any, body: Dict[str, Any]):
            payload = body if isinstance(body, dict) else {}
            res = whatsapp_bridge.configure_cloud(
                cloud_access_token=payload.get("cloud_access_token"),
                phone_number_id=payload.get("phone_number_id"),
                default_recipient_phone=payload.get("default_recipient_phone"),
                webhook_verify_token=payload.get("webhook_verify_token"),
                app_secret=payload.get("app_secret"),
            )
            handler._send_json(res, status=200 if res.get("status") == "ok" else 400)

        @router.get("/api/remote_chat/whatsapp/webhook")
        def get_whatsapp_cloud_webhook_verify(handler: Any, parsed_url: urllib.parse.ParseResult):
            qs = urllib.parse.parse_qs(parsed_url.query)
            mode = str((qs.get("hub.mode") or [""])[0])
            token = str((qs.get("hub.verify_token") or [""])[0])
            challenge = str((qs.get("hub.challenge") or [""])[0])
            accepted = whatsapp_bridge.verify_cloud_webhook_challenge(mode, token, challenge)
            if accepted is not None:
                raw = accepted.encode("utf-8")
                handler.send_response(200)
                handler.send_header("Content-Type", "text/plain; charset=utf-8")
                handler.send_header("Content-Length", str(len(raw)))
                handler.end_headers()
                handler.wfile.write(raw)
            else:
                handler._send_json({"status": "error", "message": "Webhook verification failed"}, status=403)

        @router.post("/api/remote_chat/whatsapp/webhook")
        def post_whatsapp_cloud_webhook_event(handler: Any, body: Dict[str, Any]):
            raw_bytes = json.dumps(body if isinstance(body, dict) else {}).encode("utf-8")
            sig = str(handler.headers.get("X-Hub-Signature-256", "")) if hasattr(handler, "headers") else ""
            parsed = whatsapp_bridge.parse_cloud_webhook_payload(raw_bytes, signature_header=sig)
            if parsed.get("status") == "unauthorized":
                handler._send_json({"status": "error", "message": "Invalid webhook signature"}, status=403)
                return
            ingested = 0
            for m in parsed.get("messages") or []:
                if self._upsert_message(m):
                    ingested += 1
            handler._send_json({"status": "ok", "ingested": ingested})

        @router.post("/api/remote_chat/whatsapp/bridge/start")
        def post_whatsapp_bridge_start(handler: Any, body: Dict[str, Any]):
            res = whatsapp_bridge.start_bridge(afcc_port=7890)
            handler._send_json(res, status=200 if res.get("status") == "ok" else 400)

        @router.post("/api/remote_chat/whatsapp/bridge/stop")
        def post_whatsapp_bridge_stop(handler: Any, body: Dict[str, Any]):
            handler._send_json(whatsapp_bridge.stop_bridge())

        @router.get("/api/remote_chat/whatsapp/bridge/status")
        def get_whatsapp_bridge_status(handler: Any, parsed_url: Any):
            handler._send_json({"status": "ok", "bridge": whatsapp_bridge.get_bridge_status()})

        @router.post("/api/remote_chat/whatsapp/bridge/logout")
        def post_whatsapp_bridge_logout(handler: Any, body: Dict[str, Any]):
            handler._send_json(whatsapp_bridge.logout_bridge())

        @router.post("/api/remote_chat/whatsapp/bridge_push")
        def post_whatsapp_bridge_push(handler: Any, body: Dict[str, Any]):
            hdr_tok = str(handler.headers.get("X-Bridge-Token", "")) if hasattr(handler, "headers") else ""
            if not whatsapp_bridge.verify_bridge_token(hdr_tok):
                handler._send_json({"status": "error", "message": "Unauthorized bridge push"}, status=401)
                return
            payload = body if isinstance(body, dict) else {}
            for c in payload.get("chats") or []:
                self._upsert_chat(c)
            ingested = sum(1 for m in (payload.get("messages") or []) if self._upsert_message(m))
            handler._send_json({"status": "ok", "ingested": ingested})

        # --- Backwards-Compatible Legacy Endpoints ---
        @router.post("/api/remote_chat/config")
        def post_remote_chat_config(handler: Any, body: Dict[str, Any]):
            payload = body if isinstance(body, dict) else {}
            cfg = self._get_bridge_config()
            cfg.update(payload)
            target_db = self._get_db()
            if target_db and hasattr(target_db, "set_setting"):
                target_db.set_setting("remote_chat_config", json.dumps(cfg))
            handler._send_json({"status": "ok", "config": cfg})

        @router.post("/api/remote_chat/simulate")
        def post_remote_chat_simulate(handler: Any, body: Dict[str, Any]):
            payload = body if isinstance(body, dict) else {}
            res = self.handle_incoming_message(
                channel=str(payload.get("channel") or "telegram"),
                sender_id=str(payload.get("sender_id") or "owner_local"),
                text=str(payload.get("text") or "/status"),
                enforce_allowlist=bool(payload.get("enforce_allowlist", False)),
            )
            handler._send_json(res)

    def execute_task(self, task: str, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        p = payload if isinstance(payload, dict) else {}
        t_low = (task or "default").lower()
        if "sync" in t_low:
            return self.sync_all_channels()
        if "briefing" in t_low:
            return self.push_daily_briefing(
                channel=str(p.get("channel") or "telegram"),
                chat_id=str(p.get("chat_id") or ""),
            )
        if "simulate" in t_low or "command" in t_low:
            return self.handle_incoming_message(
                channel=str(p.get("channel") or "telegram"),
                sender_id=str(p.get("sender_id") or "owner_local"),
                text=str(p.get("text") or "/status"),
            )
        return {
            "status": "success",
            "agent": self.id,
            "summary": self.get_status_snapshot(),
        }
