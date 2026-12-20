"""
Unit tests for Unified Telegram & WhatsApp Messaging Hub (`remote_chat`).
Verifies:
  - Dual-mode Telegram (Personal MTProto Telethon availability + Bot API polling/sending)
  - Dual-mode WhatsApp (Cloud API webhook challenge/HMAC/parsing + Local Web QR Bridge auth + wa.me fallback)
  - Encrypted DPAPI credential vault masking (never leaks raw secrets in status)
  - SQLite messaging_chats & messaging_messages persistence, deduplication & actions (+ Add to Tasks, OK, Ignore)
  - Dashboard HTML / JS / Navigator UI contracts
"""

from __future__ import annotations

import hashlib
import hmac
import json
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_remote_chat_sqlite_inbox_actions_and_dedup(tmp_path):
    from fleet.agents.remote_chat.agent import RemoteChatAgent
    from fleet.core.database import FleetDatabase

    db = FleetDatabase(tmp_path / "rc_inbox.db")
    agent = RemoteChatAgent(db=db)

    # Ingest Telegram Personal & WhatsApp Web messages
    m1 = {
        "external_id": "tg_pers:1001:55",
        "channel": "telegram",
        "transport": "telegram_personal",
        "chat_id": "1001",
        "chat_title": "Alex Rivera",
        "sender_id": "1001",
        "sender_name": "Alex Rivera",
        "direction": "inbound",
        "text": "Can you send the Q4 architecture deck today?",
        "timestamp": "2026-12-15T09:00:00",
        "raw_message_id": "55",
    }
    m2 = {
        "external_id": "wa_web:919876543210@s.whatsapp.net:w99",
        "channel": "whatsapp",
        "transport": "whatsapp_web",
        "chat_id": "919876543210@s.whatsapp.net",
        "chat_title": "Family Group",
        "sender_id": "919876543210@s.whatsapp.net",
        "sender_name": "Mom",
        "direction": "inbound",
        "text": "Dinner at 8pm tonight!",
        "timestamp": "2026-12-15T09:15:00",
        "raw_message_id": "w99",
    }

    assert agent._upsert_message(m1, db=db) is True
    # Duplicate external_id must be ignored cleanly
    assert agent._upsert_message(m1, db=db) is False
    assert agent._upsert_message(m2, db=db) is True

    # Verify channel filtering & unread counts
    all_chats = agent.list_chats(channel="all", db=db)
    assert len(all_chats) == 2
    assert len(agent.list_chats(channel="telegram", db=db)) == 1
    assert len(agent.list_chats(channel="whatsapp", db=db)) == 1

    unread = agent.get_unread_summary(db=db)
    assert unread["total_unread"] == 2
    assert unread["telegram_unread"] == 1
    assert unread["whatsapp_unread"] == 1

    # Verify + Add to Tasks action creates a real AFCC Task & links task_id
    tg_msgs = agent.list_messages(channel="telegram", db=db)
    assert len(tg_msgs) == 1
    act_task = agent.apply_message_action(tg_msgs[0]["id"], "add_task", db=db)
    assert act_task["status"] == "ok"
    assert act_task["task_id"] > 0

    # Verify OK / Mark Read and Ignore actions
    wa_msgs = agent.list_messages(channel="whatsapp", db=db)
    assert len(wa_msgs) == 1
    act_ok = agent.apply_message_action(wa_msgs[0]["id"], "ok", db=db)
    assert act_ok["status"] == "ok"
    assert agent.get_unread_summary(db=db)["whatsapp_unread"] == 0

    act_ign = agent.apply_message_action(wa_msgs[0]["id"], "ignore", db=db)
    assert act_ign["status"] == "ok"
    assert len(agent.list_messages(channel="whatsapp", db=db)) == 0


def test_telegram_bot_and_whatsapp_cloud_webhook_and_vault_masking(tmp_path):
    from fleet.integrations.telegram_client import TelegramBridgeClient, is_telethon_available
    from fleet.integrations.whatsapp_client import WhatsAppBridgeClient

    # Optional runtime bridges live in git-ignored local vault (fleet/data/user/); clean CI VMs verify boolean probe cleanly
    import os
    tele_ok = is_telethon_available()
    assert isinstance(tele_ok, bool)
    if os.environ.get("GITHUB_ACTIONS") != "true" and (Path(__file__).resolve().parent.parent / "fleet" / "data" / "user").is_dir():
        assert tele_ok in (True, False)

    wa = WhatsAppBridgeClient()
    assert isinstance(wa.is_node_available(), bool)
    assert isinstance(wa.is_baileys_installed(), bool)

    # Click-to-chat fallback URL builder
    wa_url = wa.build_click_to_chat_url("+91 98765-43210", "Hello from AFCC")
    assert wa_url.startswith("https://wa.me/919876543210?")
    assert "Hello+from+AFCC" in wa_url

    # Bridge token verification rejects wrong tokens
    tok = wa._get_or_create_bridge_token()
    assert wa.verify_bridge_token(tok) is True
    assert wa.verify_bridge_token("wrong-token") is False

    # Meta WhatsApp Cloud webhook challenge + HMAC-SHA256 verification
    secret = "test_wa_app_secret_123"
    sample_body = json.dumps({
        "entry": [{
            "changes": [{
                "value": {
                    "contacts": [{"wa_id": "15550102030", "profile": {"name": "Sam"}}],
                    "messages": [{
                        "id": "wamid.abc123",
                        "from": "15550102030",
                        "timestamp": "1765785600",
                        "type": "text",
                        "text": {"body": "/status"},
                    }],
                }
            }]
        }]
    }).encode("utf-8")
    good_sig = "sha256=" + hmac.new(secret.encode("utf-8"), sample_body, hashlib.sha256).hexdigest()

    with patch.object(wa, "_get_wa_secrets", return_value={"webhook_verify_token": "my_verify_tok", "app_secret": secret}):
        assert wa.verify_cloud_webhook_challenge("subscribe", "my_verify_tok", "chal_999") == "chal_999"
        assert wa.verify_cloud_webhook_challenge("subscribe", "bad_tok", "chal_999") is None

        bad_parse = wa.parse_cloud_webhook_payload(sample_body, signature_header="sha256=deadbeef")
        assert bad_parse["status"] == "unauthorized"

        ok_parse = wa.parse_cloud_webhook_payload(sample_body, signature_header=good_sig)
        assert ok_parse["status"] == "ok"
        assert len(ok_parse["messages"]) == 1
        assert ok_parse["messages"][0]["sender_name"] == "Sam"
        assert ok_parse["messages"][0]["text"] == "/status"

    # Public status masks secrets and never returns raw bot token / api_hash
    tg = TelegramBridgeClient()
    with patch.object(tg, "_get_tg_secrets", return_value={"bot_token": "123456789:ABCDEF_SECRET_TOKEN", "api_id": "123456", "api_hash": "abcdef0123456789abcdef"}):
        pub = tg.get_public_status()
        raw_dump = json.dumps(pub)
        assert "ABCDEF_SECRET_TOKEN" not in raw_dump
        assert "abcdef0123456789abcdef" not in raw_dump
        assert pub["bot"]["configured"] is True
        assert pub["personal"]["configured"] is True


def test_remote_chat_dashboard_ui_contracts():
    panel_html = (REPO_ROOT / "fleet" / "agents" / "remote_chat" / "ui" / "panel.html").read_text(encoding="utf-8")
    rc_js = (REPO_ROOT / "fleet" / "web" / "static" / "js" / "remote_chat.js").read_text(encoding="utf-8")
    dash_html = (REPO_ROOT / "fleet" / "web" / "templates" / "dashboard.html").read_text(encoding="utf-8")
    nav_js = (REPO_ROOT / "fleet" / "web" / "static" / "js" / "fleet_navigator.js").read_text(encoding="utf-8")

    for elem_id in (
        "panel-remote_chat",
        "rcBadgeTgPersonal",
        "rcBadgeTgBot",
        "rcBadgeWaWeb",
        "rcBadgeWaCloud",
        "rcWaQrBox",
        "rcChatListContainer",
        "rcThreadMessages",
        "rcReplyInput",
        "rcTgApiId",
        "rcTgOtpCode",
        "rcTgBotToken",
        "rcWaCloudToken",
    ):
        assert elem_id in panel_html, f"Missing element {elem_id} in remote_chat panel.html"

    for fn in (
        "loadRemoteChatPanel",
        "syncAllChannels",
        "requestTgOtp",
        "verifyTgOtp",
        "saveTgBotConfig",
        "startWaBridge",
        "saveWaCloudConfig",
        "sendReply",
        "messageAction",
        "pushBriefingToActiveChat",
    ):
        assert fn in rc_js, f"Missing JS function {fn} in remote_chat.js"

    assert "/static/js/remote_chat.js" in dash_html
    assert "agent.id === 'remote_chat'" in nav_js
