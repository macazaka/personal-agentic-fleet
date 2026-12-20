"""
Tests for Proactive Gmail OAuth Self-Healing, Pre-Expiry Keep-Alive,
Auth Circuit Breaker, and 1-Click Browser Re-Authorization.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, List
from unittest.mock import MagicMock, patch
import urllib.parse

from fleet.api.email_api import get_gmail_auth_health_endpoint, post_reauthorize_gmail_endpoint
from fleet.integrations.gmail_client import GmailManager, classify_gmail_api_error


def _make_capture() -> tuple[Any, List[Any]]:
    sent: List[Any] = []
    h = MagicMock()
    h._send_json.side_effect = lambda payload, *args, **kwargs: sent.append(payload)
    return h, sent


def test_classify_distinguishes_401_access_expiry_from_revoked_refresh_token():
    # Plain 401 expired access token -> retryable via silent refresh!
    c401 = classify_gmail_api_error(RuntimeError("HttpError 401: Invalid Credentials"))
    assert c401["category"] == "auth_expired"
    assert c401["refresh_revoked"] is False
    assert c401["retryable"] is True

    # Revoked / 7-day Testing-mode refresh token -> refresh_revoked=True, non-retryable, fixed CLI hint
    crev = classify_gmail_api_error(RuntimeError("RefreshError: ('invalid_grant: Bad Request')"))
    assert crev["category"] == "auth_expired"
    assert crev["refresh_revoked"] is True
    assert crev["retryable"] is False
    assert "-m fleet.setup_gmail" in crev["action_hint"]
    assert "In production" in crev["action_hint"]


def test_execute_gmail_call_auto_heals_401_silently_without_user_action():
    mgr = GmailManager()
    mgr._auth_circuit_open = False
    attempts = {"n": 0}

    def _flaky_call():
        attempts["n"] += 1
        if attempts["n"] == 1:
            raise RuntimeError("HttpError 401: Invalid Credentials")
        return {"messages": [{"id": "m1"}]}

    with patch.object(mgr, "_attempt_silent_token_self_heal", return_value=True) as mock_heal:
        res, err = mgr._execute_gmail_call("list_messages", _flaky_call)

    assert err is None
    assert res == {"messages": [{"id": "m1"}]}
    assert attempts["n"] == 2
    mock_heal.assert_called_once()


def test_execute_gmail_call_opens_circuit_breaker_on_invalid_grant():
    mgr = GmailManager()
    mgr._auth_circuit_open = False

    def _revoked_call():
        raise RuntimeError("RefreshError: ('invalid_grant: Bad Request')")

    res, err = mgr._execute_gmail_call("list_messages", _revoked_call)
    assert res is None
    assert err is not None and err["refresh_revoked"] is True
    assert mgr._auth_circuit_open is True
    assert mgr.auth_status == "reauth_required"


def test_proactive_keepalive_refreshes_near_expiry_token_before_it_fails():
    mgr = GmailManager()
    mgr._auth_circuit_open = False
    mgr.is_connected = True
    fake_creds = MagicMock()
    fake_creds.expired = False
    fake_creds.refresh_token = "1//valid_refresh_token"
    fake_creds.expiry = datetime.utcnow() + timedelta(minutes=5)  # < 12 min -> proactive refresh!

    with patch("fleet.integrations.gmail_client.TOKEN_FILE") as mock_tf, \
         patch.object(mgr, "_load_credentials_from_vault", return_value=fake_creds), \
         patch.object(mgr, "_attempt_silent_token_self_heal", return_value=True) as mock_heal, \
         patch.object(mgr, "_get_token_age_days", return_value=5.5):
        mock_tf.exists.return_value = True
        rep = mgr.proactive_health_and_keepalive(dry_check=False)

    assert rep["action_taken"] == "proactive_token_refreshed"
    assert "Testing" in rep["proactive_expiry_warning"]
    mock_heal.assert_called_once()


def test_auth_health_and_one_click_reauthorize_api_endpoints():
    h, sent = _make_capture()
    get_gmail_auth_health_endpoint(h, urllib.parse.urlparse("/api/emails/auth_health"))
    assert "auth_status" in sent[-1]
    assert "google_consent_console_url" in sent[-1]

    with patch("fleet.integrations.gmail_client.gmail_manager.start_interactive_reauth_background", return_value={
        "status": "launched",
        "reauth_in_progress": True,
        "message": "Opened Google OAuth Sign-In in your browser.",
    }):
        post_reauthorize_gmail_endpoint(h, {})
    assert sent[-1]["status"] == "launched"
    assert sent[-1]["reauth_in_progress"] is True
