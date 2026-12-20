from __future__ import annotations
"""
Gmail Client & Automated Classifier Integration for Personal Agentic Fleet.
Manages OAuth2 desktop credentials, 2-month lookback window query,
folder labels (0-Meetings, 1-Respond, 2-Note, 3-FYI, 4-Ignore), and batch labeling.
Includes simulated mock mode if credentials.json is not yet provided.
"""

import base64
import calendar
from email.message import EmailMessage
import json
import os
import re
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from fleet.config import DATA_DIR, USER_NAME
from fleet.core.database import FleetDatabase
from fleet.integrations.email_classifier import (
    CATEGORIES,
    CATEGORY_LABEL_MAP,
    CATEGORY_NAME_TO_ID,
    EmailClassifier,
    generate_reply_draft,
    get_label_map,
    parse_sender_identity,
)

SCOPES = ["https://www.googleapis.com/auth/gmail.modify"]

def get_credentials_file() -> Path:
    """Locates the per-laptop DPAPI-encrypted OAuth vault or legacy credentials.json in DATA_DIR."""
    vault_fp = DATA_DIR / "user" / "google_oauth_client.json"
    if vault_fp.exists():
        return vault_fp
    standard = DATA_DIR / "credentials.json"
    if standard.exists():
        return standard
    client_secrets = [p for p in sorted(DATA_DIR.glob("*client_secret*.json")) if not p.name.endswith(".example")]
    if client_secrets:
        return client_secrets[0]
    return standard

CREDENTIALS_FILE = get_credentials_file()
TOKEN_FILE = DATA_DIR / "gmail_token.json"



def compute_lookback_months(
    months_back: int = 2,
    reference_date: Optional[datetime] = None,
) -> List[str]:
    """
    Returns ordered YYYY-MM keys covering the current month plus `months_back` full prior months,
    newest first (e.g., on 2026-12-05 with months_back=2 -> ['2026-12', '2026-11', '2026-10']).
    """
    ref = reference_date or datetime.now()
    y, m = ref.year, ref.month
    months: List[str] = []
    for _ in range(max(0, int(months_back)) + 1):
        months.append(f"{y:04d}-{m:02d}")
        m -= 1
        if m == 0:
            m = 12
            y -= 1
    return months


def build_month_gmail_query(
    month_key: str,
    label_map: Optional[Dict[int, str]] = None,
) -> str:
    """
    Builds a strict Gmail search query for a single YYYY-MM month window
    (`after:YYYY/MM/01 before:NEXT_YYYY/NEXT_MM/01`), excluding already-labeled Fleet emails.
    """
    parts = str(month_key or "").split("-")
    y = int(parts[0])
    m = int(parts[1])
    next_y = y + 1 if m == 12 else y
    next_m = 1 if m == 12 else m + 1
    start_str = f"{y:04d}/{m:02d}/01"
    end_str = f"{next_y:04d}/{next_m:02d}/01"
    lmap = label_map or CATEGORY_LABEL_MAP
    exclusions = " ".join([f'-label:"{label}"' for label in lmap.values()])
    return f"after:{start_str} before:{end_str} {exclusions}"


def get_two_month_lookback_query(
    months_back: int = 2,
    reference_date: Optional[datetime] = None,
) -> str:
    """
    Computes query date starting from the 1st of the month `months_back` months prior
    (e.g., in Dec 2026 with months_back=2 -> after:2026/10/01 covering Oct, Nov, and Dec).
    Excludes emails that already have one of our Fleet labels (incremental delta sync).
    """
    months = compute_lookback_months(months_back=months_back, reference_date=reference_date)
    oldest = months[-1]  # e.g. '2026-10'
    y, m = oldest.split("-")
    date_str = f"{int(y):04d}/{int(m):02d}/01"

    # Incremental exclusion
    exclusions = " ".join([f'-label:"{label}"' for label in CATEGORY_LABEL_MAP.values()])
    return f"after:{date_str} {exclusions}"


def classify_gmail_api_error(exc: Exception) -> Dict[str, Any]:
    """
    Deterministically categorizes Google Gmail API / OAuth / network errors so the agent
    can choose the exact recovery path (retry, quota pause, re-auth pause, or skip message).
    """
    raw = f"{type(exc).__name__}: {exc}"
    low = raw.lower()
    http_status = 0
    resp_obj = getattr(exc, "resp", None)
    if resp_obj is not None:
        try:
            http_status = int(getattr(resp_obj, "status", 0) or 0)
        except Exception:
            http_status = 0

    if (
        "invalid_grant" in low
        or "refresherror" in low
        or "token has been expired or revoked" in low
        or "invalid credentials" in low
        or http_status == 401
    ):
        refresh_revoked = bool(
            "invalid_grant" in low
            or "refresherror" in low
            or "token has been expired or revoked" in low
        )
        return {
            "category": "auth_expired",
            "http_status": http_status or 401,
            "retryable": not refresh_revoked,
            "refresh_revoked": refresh_revoked,
            "pause_reason": "paused_auth",
            "detail": raw,
            "action_hint": (
                "Gmail OAuth refresh token expired or revoked (Google expires Testing-mode tokens every 7 days). "
                "Click '🔐 Re-Authorize in Browser' (or run `python -m fleet.setup_gmail` / `fleet/setup_gmail.py`) and "
                "switch your Google Cloud OAuth Consent Screen to 'In production' to stop 7-day expirations."
            ),
        }

    if (
        http_status == 429
        or "ratelimitexceeded" in low
        or "userratelimitexceeded" in low
        or "dailylimitexceeded" in low
        or "quotaexceeded" in low
        or "quota exceeded" in low
        or "too many requests" in low
    ):
        is_daily = "dailylimitexceeded" in low or "quotaexceeded" in low or "quota exceeded" in low
        return {
            "category": "rate_limit",
            "http_status": http_status or 429,
            "retryable": not is_daily,
            "is_daily_quota": is_daily,
            "pause_reason": "paused_quota",
            "detail": raw,
            "action_hint": "Google Gmail API rate/quota limit reached. Backfill cursor saved and scheduled to auto-resume safely.",
        }

    if (
        http_status in (500, 502, 503, 504)
        or isinstance(exc, (TimeoutError, ConnectionError, OSError))
        or any(k in low for k in ("timed out", "timeout", "connection reset", "broken pipe", "ssl", "temporary failure", "eof occurred"))
    ):
        return {
            "category": "transient_network",
            "http_status": http_status or 503,
            "retryable": True,
            "pause_reason": "paused_error",
            "detail": raw,
            "action_hint": "Temporary network or Google backend hiccup; will retry automatically.",
        }

    if http_status == 404 or "notfound" in low or "requested entity was not found" in low:
        return {
            "category": "not_found",
            "http_status": 404,
            "retryable": False,
            "pause_reason": "",
            "detail": raw,
            "action_hint": "Message or draft no longer exists in Gmail; skipped safely.",
        }

    return {
        "category": "client_error" if 400 <= http_status < 500 else "unknown",
        "http_status": http_status,
        "retryable": False,
        "pause_reason": "paused_error",
        "detail": raw,
        "action_hint": "Inspect recent_errors in Email Intelligence backfill status.",
    }


def extract_unsubscribe_info(headers: Dict[str, str], snippet: str = "") -> Dict[str, Any]:
    """
    Extracts unsubscribe options from headers (List-Unsubscribe, List-Unsubscribe-Post)
    or body snippet per RFC 2369 / RFC 8058.
    """
    unsub_header = headers.get("list-unsubscribe", "")
    post_header = headers.get("list-unsubscribe-post", "")

    http_url = None
    mailto_url = None

    if unsub_header:
        http_matches = re.findall(r"<(https?://[^>]+)>", unsub_header)
        mailto_matches = re.findall(r"<(mailto:[^>]+)>", unsub_header)

        if http_matches:
            http_url = http_matches[0]
        if mailto_matches:
            mailto_url = mailto_matches[0]

    # If no header, check snippet for unsubscribe URL
    if not http_url and not mailto_url and snippet:
        snippet_links = re.findall(
            r"https?://[^\s<>'\"\)\]]+(?:unsubscribe|opt-out|optout|preferences)[^\s<>'\"\)\]]*",
            snippet,
            re.IGNORECASE
        )
        if snippet_links:
            http_url = snippet_links[0]

    if http_url:
        is_one_click = "list-unsubscribe=one-click" in post_header.lower()
        return {
            "can_unsubscribe": True,
            "unsubscribe_url": http_url,
            "unsubscribe_type": "one_click" if is_one_click else "http"
        }
    elif mailto_url:
        return {
            "can_unsubscribe": True,
            "unsubscribe_url": mailto_url,
            "unsubscribe_type": "mailto"
        }
    else:
        return {
            "can_unsubscribe": False,
            "unsubscribe_url": None,
            "unsubscribe_type": None
        }


class GmailManager:
    def __init__(self, db: Any = None):
        self.db: Any = db or FleetDatabase()
        self.classifier = EmailClassifier()
        self.service = None
        self.label_ids: Dict[int, str] = {}
        self.is_connected = False
        self.auth_status: str = "disconnected"
        self.last_auth_error: str = ""
        self._creds: Any = None
        self._auth_circuit_open: bool = False
        self._reauth_lock = threading.Lock()
        self._reauth_in_progress: bool = False
        self._last_keepalive_ts: float = 0.0
        self._last_reauth_toast_ts: float = 0.0
        self._init_service()

    def _get_token_age_days(self) -> Optional[float]:
        """Returns age in days since gmail_token.json was last written (detects Google 7-day Testing-mode expiry)."""
        try:
            if TOKEN_FILE.exists():
                age_sec = max(0.0, time.time() - TOKEN_FILE.stat().st_mtime)
                return round(age_sec / 86400.0, 2)
        except Exception:
            pass
        return None

    def _persist_credentials_to_vault(self, creds: Any) -> None:
        """Atomically writes refreshed OAuth credentials into the AES-256-GCM local vault."""
        raw_json = creds.to_json()
        try:
            from fleet.core.crypto_vault import write_encrypted_json_file
            write_encrypted_json_file(TOKEN_FILE, json.loads(raw_json))
        except Exception:
            with open(TOKEN_FILE, "w", encoding="utf-8") as token_f:
                token_f.write(raw_json)
        if hasattr(self.db, "set_setting"):
            try:
                self.db.set_setting("gmail_token_last_refreshed_at", datetime.now().isoformat())
            except Exception:
                pass

    def _load_credentials_from_vault(self) -> Any:
        """Loads OAuth credentials from encrypted or plaintext TOKEN_FILE."""
        from google.oauth2.credentials import Credentials
        from unittest.mock import Mock

        if not TOKEN_FILE.exists():
            return None
        if isinstance(getattr(Credentials, "from_authorized_user_file", None), Mock):
            return Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
        from fleet.core.crypto_vault import read_encrypted_json_file
        tok_info = read_encrypted_json_file(TOKEN_FILE)
        if isinstance(tok_info, dict) and hasattr(Credentials, "from_authorized_user_info"):
            return Credentials.from_authorized_user_info(tok_info, SCOPES)
        return Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)

    def _attempt_silent_token_self_heal(self) -> bool:
        """
        Proactively refreshes an expired/expiring access token using the stored refresh_token
        and rebuilds the Gmail API service without any user involvement.
        """
        if self._auth_circuit_open:
            return False
        try:
            from google.auth.transport.requests import Request
            from googleapiclient.discovery import build

            creds = self._creds or self._load_credentials_from_vault()
            if not creds or not getattr(creds, "refresh_token", None):
                return False
            creds.refresh(Request())
            self._persist_credentials_to_vault(creds)
            self._creds = creds
            self.service = build("gmail", "v1", credentials=creds)
            self.is_connected = True
            self.auth_status = "connected"
            self.last_auth_error = ""
            self._auth_circuit_open = False
            try:
                self.db.log_activity("GmailManager", "oauth_silent_self_heal", "Proactively refreshed Gmail OAuth access token silently ($0.00)")
            except Exception:
                pass
            return True
        except Exception as exc:
            err_info = classify_gmail_api_error(exc)
            self.is_connected = False
            if err_info.get("refresh_revoked"):
                self._auth_circuit_open = True
                self.auth_status = "reauth_required"
            else:
                self.auth_status = "error"
            self.last_auth_error = err_info["detail"]
            return False

    def proactive_health_and_keepalive(self, dry_check: bool = False) -> Dict[str, Any]:
        """
        Autonomous background Gmail OAuth health monitor & pre-expiry token keep-alive:
          1. Silently refreshes access tokens BEFORE expiry (<12 min remaining) so syncs never hit 401.
          2. Keeps refresh_token active so Google's 6-month inactivity revocation never occurs.
          3. Detects Google Cloud 'Testing Mode' 7-day expiry pattern & emits proactive warnings.
          4. Auto-opens circuit breaker on revoked refresh_token so FleetDaemon never wastes CPU/battery.
        """
        token_age_days = self._get_token_age_days()
        testing_7day_suspected = bool(
            (self.auth_status == "reauth_required" or self._auth_circuit_open)
            and token_age_days is not None
            and token_age_days >= 6.5
        )
        proactive_expiry_warning = ""
        if self.is_connected and token_age_days is not None and 5.0 <= token_age_days < 7.5:
            proactive_expiry_warning = (
                f"Gmail OAuth token is {token_age_days:.1f} days old. If your Google Cloud OAuth Consent Screen "
                f"is still in 'Testing' mode, Google will expire it at Day 7 — publish to 'In production' to make it permanent."
            )

        action_taken = "none"
        if not dry_check and not self._auth_circuit_open and TOKEN_FILE.exists():
            try:
                creds = self._creds or self._load_credentials_from_vault()
                if creds is not None:
                    self._creds = creds
                    exp_dt = getattr(creds, "expiry", None)
                    near_expiry = False
                    if exp_dt is not None:
                        now_utc = datetime.utcnow() if getattr(exp_dt, "tzinfo", None) is None else datetime.now(exp_dt.tzinfo)
                        near_expiry = (exp_dt - now_utc).total_seconds() <= 720
                    if (getattr(creds, "expired", False) or near_expiry or not self.is_connected) and getattr(creds, "refresh_token", None):
                        if self._attempt_silent_token_self_heal():
                            action_taken = "proactive_token_refreshed"
                            self._last_keepalive_ts = time.time()
                        else:
                            action_taken = "refresh_failed_reauth_required"
            except Exception as exc:
                err_info = classify_gmail_api_error(exc)
                self.last_auth_error = err_info["detail"]
                if err_info.get("refresh_revoked"):
                    self._auth_circuit_open = True
                    self.auth_status = "reauth_required"
                    action_taken = "circuit_opened_reauth_required"

        # Deduplicated 1-per-24h Windows Toast & Observability Brain alert when human consent is truly required
        if not dry_check and self.auth_status == "reauth_required":
            now_ts = time.time()
            if (now_ts - self._last_reauth_toast_ts) >= 86400:
                self._last_reauth_toast_ts = now_ts
                try:
                    from fleet.tools.system_tools import send_windows_notification
                    send_windows_notification(
                        "Email Intelligence: 1-Click Gmail Re-Auth Needed",
                        "Google expired your OAuth token (7-day Testing mode). Open Email Intelligence and click 'Re-Authorize in Browser'.",
                    )
                except Exception:
                    pass

        return {
            "status": "connected" if self.is_connected else "reauth_required",
            "connected_to_live_gmail": self.is_connected,
            "auth_status": self.auth_status,
            "last_auth_error": self.last_auth_error,
            "circuit_open": self._auth_circuit_open,
            "reauth_in_progress": self._reauth_in_progress,
            "token_present": TOKEN_FILE.exists(),
            "credentials_present": get_credentials_file().exists(),
            "token_age_days": token_age_days,
            "testing_mode_7day_suspected": testing_7day_suspected,
            "proactive_expiry_warning": proactive_expiry_warning,
            "action_taken": action_taken,
            "reauth_command": "C:\\Python314\\python.exe -m fleet.setup_gmail" if not self.is_connected else "",
            "google_consent_console_url": "https://console.cloud.google.com/apis/credentials/consent",
        }

    def start_interactive_reauth_background(self) -> Dict[str, Any]:
        """
        Zero-terminal 1-click interactive OAuth browser flow triggered from the AFCC Dashboard.
        Opens Google Sign-In directly in the user's browser, mints a fresh refresh_token,
        clears the auth circuit breaker, and automatically resumes any paused Gmail backfill.
        """
        from fleet.integrations.google_oauth_vault import GoogleOAuthClientVault
        creds_file = get_credentials_file()
        vault_cfg = GoogleOAuthClientVault(data_dir=DATA_DIR).load_decrypted_client_config()
        if not vault_cfg and not creds_file.exists():
            return {
                "status": "error",
                "needs_byo_oauth_client": True,
                "message": (
                    "No Google OAuth Client configured on this laptop yet. Click '🔑 BYO Google OAuth' in Email Intelligence "
                    "to paste your own Google Cloud Desktop OAuth credentials (encrypted locally via DPAPI)."
                ),
            }
        with self._reauth_lock:
            if self._reauth_in_progress:
                return {
                    "status": "in_progress",
                    "message": "Google OAuth browser authorization is already open — complete sign-in in your browser tab.",
                }
            self._reauth_in_progress = True

        def _worker() -> None:
            try:
                self.authenticate_interactive()
                # Automatically resume any paused_auth backfill job immediately after re-auth!
                try:
                    st = self.get_backfill_state()
                    if st.get("status") == "paused_auth":
                        self.run_backfill_batch()
                except Exception:
                    pass
            except Exception as exc:
                err_info = classify_gmail_api_error(exc)
                self.last_auth_error = err_info["detail"]
                self.auth_status = "reauth_required"
            finally:
                with self._reauth_lock:
                    self._reauth_in_progress = False

        threading.Thread(target=_worker, name="GmailInteractiveReauth", daemon=True).start()
        return {
            "status": "launched",
            "reauth_in_progress": True,
            "message": "Opened Google OAuth Sign-In in your browser. Click 'Allow' — Email Intelligence & backfill will auto-resume immediately.",
        }

    def _init_service(self):
        """Attempt to initialize the official Google API Gmail service with structured auth diagnostics."""
        try:
            from google.auth.transport.requests import Request
            from google.oauth2.credentials import Credentials
            from googleapiclient.discovery import build

            if os.environ.get("FLEET_TEST_MODE") == "1":
                # In test mode, strictly guard against live Google token refresh & network API calls
                from unittest.mock import Mock
                if not isinstance(getattr(Credentials, "from_authorized_user_file", None), Mock):
                    self.is_connected = False
                    self.auth_status = "test_offline"
                    return

            creds = self._load_credentials_from_vault()
            if creds is not None:
                if creds.expired and creds.refresh_token:
                    creds.refresh(Request())
                    self._persist_credentials_to_vault(creds)
            else:
                self.auth_status = "missing_token" if get_credentials_file().exists() else "missing_credentials"

            if creds and creds.valid:
                self._creds = creds
                self.service = build("gmail", "v1", credentials=creds)
                self.is_connected = True
                self.auth_status = "connected"
                self.last_auth_error = ""
                self._auth_circuit_open = False
                self._ensure_labels_exist()
        except Exception as e:
            self.is_connected = False
            err_info = classify_gmail_api_error(e)
            self.auth_status = "reauth_required" if err_info["category"] == "auth_expired" else "error"
            if err_info.get("refresh_revoked"):
                self._auth_circuit_open = True
            self.last_auth_error = err_info["detail"]
            try:
                self.db.log_activity("GmailManager", "auth_init_warning", err_info["detail"][:240])
            except Exception:
                pass

    def reconnect_gmail(self) -> Dict[str, Any]:
        """Re-attempts non-interactive Gmail OAuth initialization / refresh and reports exact auth health."""
        self.service = None
        self.is_connected = False
        self._auth_circuit_open = False
        self.label_ids.clear()
        self._init_service()
        return self.proactive_health_and_keepalive(dry_check=True)

    def _execute_gmail_call(
        self,
        op_name: str,
        fn: Callable[[], Any],
        max_retries: int = 3,
        base_delay: float = 1.0,
    ) -> Tuple[Optional[Any], Optional[Dict[str, Any]]]:
        """
        Centralized fault-tolerant Gmail API executor with:
          - Automatic 1-retry silent 401 access-token self-healing when refresh_token is valid
          - Exponential backoff for transient network/SSL & burst 429 rate-limit errors
          - Immediate circuit-breaker abort on revoked refresh_token (`invalid_grant`)
          - Structured activity logging
        """
        last_err_info: Optional[Dict[str, Any]] = None
        attempted_auth_heal = False
        for attempt in range(max_retries + 1):
            try:
                return fn(), None
            except Exception as exc:
                err_info = classify_gmail_api_error(exc)
                last_err_info = err_info
                if err_info["category"] == "auth_expired":
                    if not err_info.get("refresh_revoked") and not attempted_auth_heal:
                        attempted_auth_heal = True
                        if self._attempt_silent_token_self_heal():
                            continue
                    self.is_connected = False
                    self.auth_status = "reauth_required"
                    if err_info.get("refresh_revoked"):
                        self._auth_circuit_open = True
                    self.last_auth_error = err_info["detail"]
                    self.db.log_activity("GmailManager", f"{op_name}_auth_error", err_info["detail"][:240])
                    return None, err_info
                if err_info.get("retryable") and attempt < max_retries:
                    delay = min(12.0, base_delay * (2 ** attempt))
                    if os.environ.get("FLEET_TEST_MODE") != "1":
                        time.sleep(delay)
                    continue
                self.db.log_activity("GmailManager", f"{op_name}_error", err_info["detail"][:240])
                return None, err_info
        return None, last_err_info

    def authenticate_interactive(self):
        """Called interactively by fleet/setup_gmail.py or 1-click Dashboard Re-Auth to open browser and authorize."""
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
        from fleet.core.crypto_vault import is_json_file_encrypted_at_rest, read_encrypted_json_file

        creds_file = get_credentials_file()
        if not creds_file.exists():
            raise FileNotFoundError(
                f"Credentials file not found: {creds_file}. Open AFCC -> Email Intelligence -> '🔑 BYO Google OAuth' to configure your own per-laptop Google Cloud Client."
            )

        if is_json_file_encrypted_at_rest(creds_file) and hasattr(InstalledAppFlow, "from_client_config"):
            decrypted_cfg = read_encrypted_json_file(creds_file, default=None)
            if isinstance(decrypted_cfg, dict):
                flow = InstalledAppFlow.from_client_config(decrypted_cfg, SCOPES)
            else:
                flow = InstalledAppFlow.from_client_secrets_file(str(creds_file), SCOPES)
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(creds_file), SCOPES)
        creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
        self._persist_credentials_to_vault(creds)
        self._creds = creds
        self.service = build("gmail", "v1", credentials=creds)
        self.is_connected = True
        self.auth_status = "connected"
        self.last_auth_error = ""
        self._auth_circuit_open = False
        self._ensure_labels_exist()
        return creds

    def _get_email_automation_prefs(self) -> Dict[str, Any]:
        """Reads Email Intelligence settings cleanly from SQLite settings table."""
        def _bool_setting(key: str, default: bool) -> bool:
            raw = self.db.get_setting(key, "") if hasattr(self.db, "get_setting") else ""
            if raw == "":
                return default
            return str(raw).strip().lower() in ("1", "true", "yes", "on")

        label_style = (
            str(self.db.get_setting("email_label_style", "fleet_nested") or "fleet_nested").strip()
            if hasattr(self.db, "get_setting")
            else "fleet_nested"
        )
        raw_vips = (
            str(self.db.get_setting("gmail_vip_senders", "") or self.db.get_setting("vip_senders", "") or "").strip()
            if hasattr(self.db, "get_setting")
            else ""
        )
        vip_list = [v.strip().lower() for v in raw_vips.split(",") if v.strip()]
        default_tone = (
            str(self.db.get_setting("email_draft_tone", "professional") or "professional").strip().lower()
            if hasattr(self.db, "get_setting")
            else "professional"
        )
        signature = (
            str(self.db.get_setting("email_reply_signature", "") or "").strip()
            if hasattr(self.db, "get_setting")
            else ""
        )
        if not signature and USER_NAME and USER_NAME != "User":
            signature = USER_NAME

        return {
            "label_style": label_style,
            "move_to_folders": _bool_setting("email_auto_move_labels", True),
            "auto_draft_respond": _bool_setting("email_auto_draft_respond", True),
            "vip_senders": vip_list,
            "draft_tone": default_tone,
            "signature": signature,
        }

    def _get_active_label_map(self) -> Dict[int, str]:
        prefs = self._get_email_automation_prefs()
        return get_label_map(prefs.get("label_style", "fleet_nested"))

    def _ensure_labels_exist(self):
        """Ensure all 5 categorization labels (Meetings, Respond, Note, FYI, Ignore) exist in Gmail."""
        if not self.service:
            return
        try:
            existing_labels = self.service.users().labels().list(userId="me").execute().get("labels", [])
            name_to_id = {l["name"]: l["id"] for l in existing_labels}
            active_map = self._get_active_label_map()

            for cat_id, label_name in active_map.items():
                if label_name in name_to_id:
                    self.label_ids[cat_id] = name_to_id[label_name]
                else:
                    new_label = self.service.users().labels().create(
                        userId="me",
                        body={
                            "name": label_name,
                            "labelListVisibility": "labelShow",
                            "messageListVisibility": "show"
                        }
                    ).execute()
                    self.label_ids[cat_id] = new_label["id"]
        except Exception as e:
            self.db.log_activity("GmailManager", "label_error", str(e))

    def sync_and_classify(
        self,
        dry_run: bool = False,
        auto_archive_ignore: bool = False,
        force_refresh: bool = False,
        move_to_folders: Optional[bool] = None,
        auto_draft_respond: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """
        Classifies all emails from this month and last month into the 5 folders
        (Meetings, Respond, Note, FYI, Ignore), applies learned rules & VIP priority,
        extracts deadlines/amounts/meeting links, moves emails to Gmail labels,
        and automatically creates threaded reply drafts in Gmail for Respond emails.
        """
        prefs = self._get_email_automation_prefs()
        do_move = prefs["move_to_folders"] if move_to_folders is None else bool(move_to_folders)
        do_draft = prefs["auto_draft_respond"] if auto_draft_respond is None else bool(auto_draft_respond)
        custom_rules = self.db.list_email_rules() if hasattr(self.db, "list_email_rules") else []
        vip_senders = prefs["vip_senders"]
        label_style = prefs["label_style"]

        query = get_two_month_lookback_query()
        known_ids = self.db.get_known_email_ids()
        moved_count = 0
        drafts_created = 0

        if not self.is_connected or not self.service:
            # Mock / disconnected mode
            from fleet.core.db.base import is_test_environment
            if not is_test_environment():
                cached = self._enrich_emails_with_attachment_security(self.db.get_classified_emails(limit=100))
                if not dry_run and do_draft and cached:
                    draft_res = self.draft_replies_for_respond_emails(
                        tone=prefs["draft_tone"],
                        only_missing=True,
                    )
                    drafts_created = int(draft_res.get("drafts_created", 0))
                    cached = self._enrich_emails_with_attachment_security(self.db.get_classified_emails(limit=100))
                try:
                    from fleet.integrations.email_intelligence_proposals import (
                        discover_email_and_attachment_proposals,
                    )
                    discover_email_and_attachment_proposals(self.db, emails=cached)
                except Exception:
                    pass
                counts = {CATEGORIES[cid]: 0 for cid in CATEGORIES}
                for item in cached:
                    cname = item.get("category_name", "Ignore")
                    counts[cname] = counts.get(cname, 0) + 1
                analytics = self.db.get_email_intelligence_analytics() if hasattr(self.db, "get_email_intelligence_analytics") else {}
                return {
                    "status": "success",
                    "connected_to_live_gmail": False,
                    "dry_run": dry_run,
                    "query_used": query,
                    "total_processed": len(cached),
                    "counts": counts,
                    "moved_count": moved_count,
                    "drafts_created": drafts_created,
                    "analytics": analytics,
                    "automation_prefs": prefs,
                    "classified_sample": cached[:100],
                    "tokens_used": 0,
                    "cost_usd": "$0.00",
                    "tier": "Tier 0 Deterministic ($0.00 / 0 Tokens)",
                    "cached": True
                }

            if not force_refresh and known_ids:
                cached = self._enrich_emails_with_attachment_security(self.db.get_classified_emails(limit=100))
                if cached:
                    counts = {CATEGORIES[cid]: 0 for cid in CATEGORIES}
                    for item in cached:
                        cname = item.get("category_name", "Ignore")
                        counts[cname] = counts.get(cname, 0) + 1
                    analytics = self.db.get_email_intelligence_analytics() if hasattr(self.db, "get_email_intelligence_analytics") else {}
                    return {
                        "status": "success",
                        "connected_to_live_gmail": False,
                        "dry_run": dry_run,
                        "query_used": query,
                        "total_processed": len(cached),
                        "counts": counts,
                        "moved_count": moved_count,
                        "drafts_created": drafts_created,
                        "analytics": analytics,
                        "automation_prefs": prefs,
                        "classified_sample": cached[:100],
                        "tokens_used": 0,
                        "cost_usd": "$0.00",
                        "tier": "Tier 0 Deterministic ($0.00 / 0 Tokens)",
                        "cached": True
                    }

            raw_emails = self._get_mock_sample_emails()
            classified = self._enrich_emails_with_attachment_security(
                self.classifier.classify_batch(
                    raw_emails,
                    custom_rules=custom_rules,
                    vip_senders=vip_senders,
                    label_style=label_style,
                )
            )
            self.db.save_classified_emails(classified)
            if not dry_run and do_draft:
                draft_res = self.draft_replies_for_respond_emails(tone=prefs["draft_tone"], only_missing=True)
                drafts_created = int(draft_res.get("drafts_created", 0))
            classified = self._enrich_emails_with_attachment_security(self.db.get_classified_emails(limit=100))
        else:
            # Live connected Gmail mode
            if not force_refresh:
                new_raw_emails = self._fetch_real_emails(query, known_ids=known_ids)
                if new_raw_emails:
                    new_classified = self.classifier.classify_batch(
                        new_raw_emails,
                        custom_rules=custom_rules,
                        vip_senders=vip_senders,
                        label_style=label_style,
                    )
                    for item in new_classified:
                        rid = item.get("matched_rule_id")
                        if rid and hasattr(self.db, "increment_email_rule_hit"):
                            try:
                                self.db.increment_email_rule_hit(int(rid))
                            except Exception:
                                pass
                    self.db.save_classified_emails(new_classified)
                    if not dry_run and self.is_connected and self.service:
                        moved_count = self._apply_labels_to_gmail(
                            new_classified,
                            auto_archive_ignore=auto_archive_ignore,
                            move_to_folders=do_move,
                        )
                        if do_draft:
                            draft_res = self.draft_replies_for_respond_emails(
                                tone=prefs["draft_tone"],
                                only_missing=True,
                            )
                            drafts_created = int(draft_res.get("drafts_created", 0))
                elif not dry_run and self.is_connected and self.service and do_draft:
                    draft_res = self.draft_replies_for_respond_emails(
                        tone=prefs["draft_tone"],
                        only_missing=True,
                    )
                    drafts_created = int(draft_res.get("drafts_created", 0))
                classified = self.db.get_classified_emails(limit=100)
            else:
                raw_emails = self._fetch_real_emails(query, known_ids=set())
                classified = self.classifier.classify_batch(
                    raw_emails,
                    custom_rules=custom_rules,
                    vip_senders=vip_senders,
                    label_style=label_style,
                )
                for item in classified:
                    rid = item.get("matched_rule_id")
                    if rid and hasattr(self.db, "increment_email_rule_hit"):
                        try:
                            self.db.increment_email_rule_hit(int(rid))
                        except Exception:
                            pass
                self.db.save_classified_emails(classified)
                if not dry_run and self.is_connected and self.service:
                    moved_count = self._apply_labels_to_gmail(
                        classified,
                        auto_archive_ignore=auto_archive_ignore,
                        move_to_folders=do_move,
                    )
                    if do_draft:
                        draft_res = self.draft_replies_for_respond_emails(
                            tone=prefs["draft_tone"],
                            only_missing=True,
                        )
                        drafts_created = int(draft_res.get("drafts_created", 0))
                classified = self.db.get_classified_emails(limit=100)

        # Count distribution
        counts = {CATEGORIES[cid]: 0 for cid in CATEGORIES}
        for item in classified:
            cname = item.get("category_name", "Ignore")
            counts[cname] = counts.get(cname, 0) + 1

        analytics = self.db.get_email_intelligence_analytics() if hasattr(self.db, "get_email_intelligence_analytics") else {}

        # Log action to database
        self.db.log_activity(
            "GmailManager",
            "classify_emails",
            f"Processed {len(classified)} emails (DryRun: {dry_run}, Moved: {moved_count}, Drafts: {drafts_created}). Meetings: {counts.get('Meetings', 0)}, Respond: {counts.get('Respond', 0)}, Note: {counts.get('Note', 0)}, FYI: {counts.get('FYI', 0)}, Ignore: {counts.get('Ignore', 0)}"
        )

        return {
            "status": "success",
            "connected_to_live_gmail": self.is_connected,
            "dry_run": dry_run,
            "query_used": query,
            "total_processed": len(classified),
            "counts": counts,
            "moved_count": moved_count,
            "drafts_created": drafts_created,
            "analytics": analytics,
            "automation_prefs": prefs,
            "classified_sample": classified[:100],
            "tokens_used": 0,
            "cost_usd": "$0.00",
            "tier": "Tier 0 Deterministic ($0.00 / 0 Tokens)",
            "cached": not force_refresh
        }

    def _fetch_real_emails(self, query: str, max_results: int = 100,
                           known_ids: Optional[Set[str]] = None) -> List[Dict[str, Any]]:
        """Fetch thread-aware email metadata headers from Gmail, skipping known cached IDs."""
        if not self.service:
            return self._get_mock_sample_emails()
        try:
            messages_result = self.service.users().messages().list(
                userId="me", q=query, maxResults=max_results
            ).execute()
        except Exception as e:
            self.db.log_activity("GmailManager", "fetch_error", str(e))
            self.is_connected = False
            return self._get_mock_sample_emails()

        messages = messages_result.get("messages", [])
        if known_ids is None:
            known_ids = set()
        email_list = []

        def _fetch_single_msg(msg: Dict[str, Any]) -> Optional[Dict[str, Any]]:
            if not self.service:
                return None
            try:
                msg_data = self.service.users().messages().get(
                    userId="me", id=msg["id"], format="metadata",
                    metadataHeaders=[
                        "From", "To", "Cc", "Subject", "Date", "Message-ID", "Reply-To",
                        "Content-Type", "List-Unsubscribe", "List-Unsubscribe-Post",
                        "List-Id", "Precedence", "Auto-Submitted",
                    ]
                ).execute()

                headers = {h["name"].lower(): h["value"] for h in msg_data.get("payload", {}).get("headers", [])}
                unsub_info = extract_unsubscribe_info(headers, msg_data.get("snippet", ""))
                is_unsub = self.db.is_email_unsubscribed(msg["id"])

                # Upgrade #6: accurate bulk-list & direct 1-on-1 detection
                precedence = headers.get("precedence", "").lower()
                auto_sub = headers.get("auto-submitted", "").lower()
                is_bulk_list = bool(
                    headers.get("list-id")
                    or unsub_info.get("can_unsubscribe")
                    or precedence in ("bulk", "list", "junk")
                    or (auto_sub and auto_sub != "no")
                )
                to_hdr = headers.get("to", "")
                cc_hdr = headers.get("cc", "")
                to_count = len([x for x in to_hdr.split(",") if "@" in x])
                is_direct_to = (not is_bulk_list) and (to_count <= 2) and (not cc_hdr or len(cc_hdr.split(",")) <= 2)

                return {
                    "id": msg["id"],
                    "thread_id": str(msg_data.get("threadId") or msg.get("threadId") or ""),
                    "rfc_message_id": headers.get("message-id", ""),
                    "reply_to": headers.get("reply-to", ""),
                    "date": headers.get("date", ""),
                    "subject": headers.get("subject", "(No Subject)"),
                    "from": headers.get("from", "Unknown"),
                    "snippet": msg_data.get("snippet", ""),
                    "body": msg_data.get("snippet", ""),
                    "mime_type": headers.get("content-type", ""),
                    "has_calendar_part": "text/calendar" in headers.get("content-type", ""),
                    "is_direct_to": is_direct_to,
                    "is_bulk_list": is_bulk_list,
                    "can_unsubscribe": unsub_info["can_unsubscribe"],
                    "unsubscribe_url": unsub_info["unsubscribe_url"],
                    "unsubscribe_type": unsub_info["unsubscribe_type"],
                    "unsubscribed": is_unsub
                }
            except Exception:
                return None

        for msg in messages:
            if msg.get("id") in known_ids:
                continue
            res = _fetch_single_msg(msg)
            if res:
                email_list.append(res)

        return email_list

    def _apply_labels_to_gmail(
        self,
        classified: List[Dict[str, Any]],
        auto_archive_ignore: bool = False,
        move_to_folders: bool = True,
    ) -> int:
        """
        Batch move/label classified emails into their target Gmail folders
        (Meetings, Respond, Note, FYI, Ignore) via Gmail API batchModify.
        When move_to_folders=True, adds the target label and removes INBOX + other Fleet category labels.
        """
        if not self.service:
            return 0
        active_map = self._get_active_label_map()
        grouped_by_cat: Dict[int, List[str]] = {cid: [] for cid in CATEGORIES}
        for item in classified:
            cid = int(item.get("category_id", 4))
            mid = str(item.get("id") or "")
            if mid and cid in grouped_by_cat:
                grouped_by_cat[cid].append(mid)

        total_applied = 0
        for cat_id, msg_ids in grouped_by_cat.items():
            if not msg_ids:
                continue
            label_id = self.label_ids.get(cat_id)
            if not label_id:
                continue

            remove_labels: List[str] = []
            if move_to_folders:
                remove_labels.append("INBOX")
                for other_cid, other_lid in self.label_ids.items():
                    if other_cid != cat_id and other_lid and other_lid != label_id:
                        remove_labels.append(other_lid)
            elif auto_archive_ignore and cat_id in (3, 4):
                remove_labels.append("INBOX")

            body = {
                "ids": msg_ids,
                "addLabelIds": [label_id],
                "removeLabelIds": remove_labels,
            }
            self.service.users().messages().batchModify(userId="me", body=body).execute()
            total_applied += len(msg_ids)

            label_name = active_map.get(cat_id, CATEGORY_LABEL_MAP[cat_id])
            if hasattr(self.db, "update_email_category_and_move"):
                for mid in msg_ids:
                    try:
                        self.db.update_email_category_and_move(
                            mid,
                            category_id=cat_id,
                            category_name=CATEGORIES[cat_id],
                            moved_to_label=label_name,
                        )
                    except Exception:
                        pass

        return total_applied

    def move_email_to_label(
        self,
        message_id: str,
        target_category: Any,
        remove_from_inbox: bool = True,
        learn_rule: bool = False,
        auto_draft_if_respond: bool = True,
    ) -> Dict[str, Any]:
        """
        Upgrade #1: Moves a single email into a specific Gmail label folder
        (Meetings, Respond, Note, FYI, or Ignore), removing INBOX and previous Fleet labels.
        Optionally learns a persistent sender rule and auto-drafts a Gmail reply if moved to Respond.
        """
        if isinstance(target_category, int) and target_category in CATEGORIES:
            cat_id = target_category
        else:
            raw_cat = str(target_category or "").strip()
            if raw_cat.isdigit() and int(raw_cat) in CATEGORIES:
                cat_id = int(raw_cat)
            else:
                cat_id = CATEGORY_NAME_TO_ID.get(raw_cat.lower(), -1)
        if cat_id not in CATEGORIES:
            return {"status": "error", "error": f"Invalid target category: {target_category}"}

        cat_name = CATEGORIES[cat_id]
        active_map = self._get_active_label_map()
        label_name = active_map.get(cat_id, CATEGORY_LABEL_MAP[cat_id])
        gmail_moved = False
        gmail_error = ""

        if self.is_connected and self.service:
            if cat_id not in self.label_ids:
                self._ensure_labels_exist()
            label_id = self.label_ids.get(cat_id)
            if label_id:
                remove_labels: List[str] = ["INBOX"] if remove_from_inbox else []
                for other_cid, other_lid in self.label_ids.items():
                    if other_cid != cat_id and other_lid and other_lid != label_id:
                        remove_labels.append(other_lid)
                try:
                    self.service.users().messages().modify(
                        userId="me",
                        id=message_id,
                        body={"addLabelIds": [label_id], "removeLabelIds": remove_labels},
                    ).execute()
                    gmail_moved = True
                except Exception as exc:
                    gmail_error = str(exc)
                    self.db.log_activity("GmailManager", "move_label_error", gmail_error)

        self.db.update_email_category_and_move(
            message_id=message_id,
            category_id=cat_id,
            category_name=cat_name,
            moved_to_label=label_name if (gmail_moved or not self.is_connected) else "",
            reason=f"Moved to {cat_name} ({label_name})",
        )

        # Learn persistent sender rule if requested
        rule_id = 0
        cached = self.db.get_cached_email_body(message_id)
        if learn_rule and cached and hasattr(self.db, "upsert_email_rule"):
            _, sender_addr = parse_sender_identity(str(cached.get("from") or ""))
            if sender_addr:
                rule_id = self.db.upsert_email_rule(
                    match_type="sender",
                    match_value=sender_addr,
                    target_category_id=cat_id,
                    target_category_name=cat_name,
                    is_vip=(cat_id == 1),
                    auto_move=True,
                    auto_draft=(cat_id == 1),
                )

        # If moved into Respond, auto-draft reply into Gmail Drafts!
        draft_result: Optional[Dict[str, Any]] = None
        if cat_id == 1 and auto_draft_if_respond:
            if not (cached and cached.get("draft_body")):
                draft_result = self.draft_reply_for_email(message_id)

        self.db.log_activity(
            "GmailManager",
            "move_email",
            f"Moved email {message_id} -> {label_name} (Gmail live={gmail_moved}, rule_id={rule_id})",
        )
        return {
            "status": "success",
            "message_id": message_id,
            "category_id": cat_id,
            "category_name": cat_name,
            "label": label_name,
            "moved_in_gmail": gmail_moved,
            "gmail_error": gmail_error,
            "learned_rule_id": rule_id,
            "draft": draft_result,
        }

    def move_all_classified_to_labels(self, remove_from_inbox: bool = True) -> Dict[str, Any]:
        """Moves every classified email in SQLite into its assigned Gmail folder label."""
        emails = self.db.get_classified_emails(limit=200)
        if not emails:
            return {"status": "success", "moved_count": 0, "connected_to_live_gmail": self.is_connected}

        active_map = self._get_active_label_map()
        moved_count = 0
        if self.is_connected and self.service:
            if len(self.label_ids) < len(CATEGORIES):
                self._ensure_labels_exist()
            moved_count = self._apply_labels_to_gmail(
                emails,
                auto_archive_ignore=True,
                move_to_folders=remove_from_inbox,
            )
        else:
            # Offline/simulation bookkeeping
            for em in emails:
                cid = int(em.get("category_id", 4))
                label_name = active_map.get(cid, CATEGORY_LABEL_MAP.get(cid, "Fleet/4-Ignore"))
                self.db.update_email_category_and_move(
                    em["id"],
                    category_id=cid,
                    category_name=CATEGORIES.get(cid, "Ignore"),
                    moved_to_label=label_name,
                )
                moved_count += 1

        self.db.log_activity(
            "GmailManager",
            "move_all_emails",
            f"Moved {moved_count} classified emails to Gmail folder labels (live={self.is_connected})",
        )
        return {
            "status": "success",
            "moved_count": moved_count,
            "connected_to_live_gmail": self.is_connected,
        }

    def draft_reply_for_email(
        self,
        message_id: str,
        tone: str = "professional",
        custom_body: Optional[str] = None,
        custom_subject: Optional[str] = None,
        force_regenerate: bool = False,
    ) -> Dict[str, Any]:
        """
        Upgrade #2: Generates a context-aware threaded reply draft for an email and
        stores (or updates) it directly in Gmail Drafts via `users().drafts().create/update`.
        """
        cached = self.db.get_cached_email_body(message_id)
        if not cached:
            full = self.get_email_full_body(message_id)
            if not full or not full.get("subject"):
                return {"status": "error", "error": f"Email '{message_id}' not found"}
            cached = full

        prefs = self._get_email_automation_prefs()
        chosen_tone = str(tone or prefs.get("draft_tone") or "professional").strip().lower()
        generated = generate_reply_draft(
            cached,
            tone=chosen_tone,
            sender_signature=prefs.get("signature", ""),
        )
        draft_subject = str(custom_subject).strip() if custom_subject else generated["draft_subject"]
        draft_body = str(custom_body) if (custom_body is not None and str(custom_body).strip()) else generated["draft_body"]
        recipient_email = generated["recipient_email"] or str(cached.get("from") or "")
        thread_id = str(cached.get("thread_id") or "")
        rfc_msg_id = str(cached.get("rfc_message_id") or "")
        existing_draft_id = str(cached.get("draft_id") or "")

        # Build RFC 2822 MIME message for Gmail Drafts API
        mime_msg = EmailMessage()
        if recipient_email:
            mime_msg["To"] = recipient_email
        mime_msg["Subject"] = draft_subject
        if rfc_msg_id:
            mime_msg["In-Reply-To"] = rfc_msg_id
            mime_msg["References"] = rfc_msg_id
        mime_msg.set_content(draft_body)
        raw_b64 = base64.urlsafe_b64encode(mime_msg.as_bytes()).decode("ascii")

        gmail_draft_id = existing_draft_id
        synced_to_gmail = False
        gmail_error = ""

        if self.is_connected and self.service:
            draft_payload: Dict[str, Any] = {"message": {"raw": raw_b64}}
            if thread_id:
                draft_payload["message"]["threadId"] = thread_id
            try:
                if existing_draft_id and not force_regenerate:
                    resp = self.service.users().drafts().update(
                        userId="me",
                        id=existing_draft_id,
                        body=draft_payload,
                    ).execute()
                else:
                    resp = self.service.users().drafts().create(
                        userId="me",
                        body=draft_payload,
                    ).execute()
                gmail_draft_id = str(resp.get("id") or existing_draft_id or "")
                synced_to_gmail = True
            except Exception as exc:
                # Fallback to create if previous draft_id was deleted in Gmail
                if existing_draft_id:
                    try:
                        resp = self.service.users().drafts().create(
                            userId="me",
                            body=draft_payload,
                        ).execute()
                        gmail_draft_id = str(resp.get("id") or "")
                        synced_to_gmail = True
                    except Exception as exc2:
                        gmail_error = str(exc2)
                else:
                    gmail_error = str(exc)
                if gmail_error:
                    self.db.log_activity("GmailManager", "draft_create_error", gmail_error)

        if not gmail_draft_id:
            gmail_draft_id = f"local_draft_{message_id}"

        self.db.save_email_draft(
            message_id=message_id,
            draft_id=gmail_draft_id,
            draft_subject=draft_subject,
            draft_body=draft_body,
            draft_tone=chosen_tone,
            synced_to_gmail=synced_to_gmail,
        )
        self.db.log_activity(
            "GmailManager",
            "draft_reply",
            f"Saved reply draft ({chosen_tone}) for '{draft_subject[:45]}' (Gmail synced={synced_to_gmail}, draft_id={gmail_draft_id})",
        )
        return {
            "status": "success",
            "message_id": message_id,
            "draft_id": gmail_draft_id,
            "draft_subject": draft_subject,
            "draft_body": draft_body,
            "draft_tone": chosen_tone,
            "recipient_email": recipient_email,
            "thread_id": thread_id,
            "draft_synced_to_gmail": synced_to_gmail,
            "gmail_error": gmail_error,
        }

    def draft_replies_for_respond_emails(
        self,
        tone: str = "professional",
        only_missing: bool = True,
    ) -> Dict[str, Any]:
        """
        Automatically creates & stores reply drafts in Gmail for all emails marked 'Respond'.
        """
        respond_emails = self.db.get_classified_emails(limit=100, category_name="Respond")
        created: List[Dict[str, Any]] = []
        skipped = 0
        for em in respond_emails:
            if em.get("followup_status") == "done":
                skipped += 1
                continue
            if only_missing and em.get("draft_body") and (em.get("draft_synced_to_gmail") or not self.is_connected):
                skipped += 1
                continue
            res = self.draft_reply_for_email(em["id"], tone=tone)
            if res.get("status") == "success":
                created.append(res)
        return {
            "status": "success",
            "total_respond_emails": len(respond_emails),
            "drafts_created": len(created),
            "skipped": skipped,
            "synced_to_gmail": sum(1 for d in created if d.get("draft_synced_to_gmail")),
            "drafts": created,
        }

    def set_email_followup(
        self,
        message_id: str,
        followup_status: str,
        snooze_hours: int = 0,
    ) -> Dict[str, Any]:
        """Upgrade #7: Sets follow-up / acknowledged state (needs_reply / draft_ready / snoozed / done) and marks Read in Gmail when done."""
        snoozed_until = ""
        if followup_status == "snoozed":
            hrs = max(1, int(snooze_hours or 4))
            snoozed_until = (datetime.now() + timedelta(hours=hrs)).isoformat()
        marked_read_in_gmail = False
        if followup_status == "done" and self.is_connected and self.service and message_id:
            try:
                self.service.users().messages().modify(
                    userId="me",
                    id=message_id,
                    body={"removeLabelIds": ["UNREAD"]},
                ).execute()
                marked_read_in_gmail = True
            except Exception as exc:
                self.db.log_activity("GmailManager", "mark_read_error", str(exc))
        ok = self.db.update_email_followup(message_id, followup_status, snoozed_until=snoozed_until)
        return {
            "status": "success" if ok else "not_found",
            "message_id": message_id,
            "followup_status": followup_status,
            "snoozed_until": snoozed_until,
            "marked_read_in_gmail": marked_read_in_gmail,
        }

    def bulk_action_sender(self, sender: str, action: str = "move_ignore") -> Dict[str, Any]:
        """Upgrade #9: 1-click bulk cleanup for a noisy sender (Move All to Ignore or Unsubscribe All)."""
        sender_clean = str(sender or "").strip().lower()
        if not sender_clean:
            return {"status": "error", "error": "Missing sender"}
        emails = self.db.get_classified_emails(limit=300)
        targets = [e for e in emails if sender_clean in str(e.get("from") or "").lower()]
        processed = 0
        for em in targets:
            if action == "unsubscribe_all":
                self.unsubscribe_from_email(
                    message_id=em["id"],
                    url=em.get("unsubscribe_url"),
                    unsub_type=em.get("unsubscribe_type") or "http",
                    sender=em.get("from") or "",
                    subject=em.get("subject") or "",
                )
                processed += 1
            else:
                self.move_email_to_label(em["id"], target_category=4, remove_from_inbox=True, learn_rule=(processed == 0))
                processed += 1
        return {
            "status": "success",
            "sender": sender,
            "action": action,
            "processed_count": processed,
        }

    # --- Quota-Paced Multi-Day Resumable Backfill Engine (Dec / Nov / Oct) ---
    def _default_backfill_state(
        self,
        months_back: int = 2,
        batch_size: int = 50,
        daily_api_budget: int = 400,
        move_to_folders: bool = True,
        auto_draft_respond: bool = True,
        reference_date: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        now = reference_date or datetime.now()
        months = compute_lookback_months(months_back=months_back, reference_date=now)
        per_month = {
            mk: {
                "month": mk,
                "status": "pending",
                "processed": 0,
                "moved": 0,
                "drafted": 0,
                "skipped_known": 0,
                "errors": 0,
            }
            for mk in months
        }
        return {
            "job_id": f"gmail_backfill_{now.strftime('%Y%m%d_%H%M%S')}",
            "status": "idle",
            "months": months,
            "months_back": int(months_back),
            "current_month_idx": 0,
            "next_page_token": "",
            "batch_size": max(5, min(200, int(batch_size or 50))),
            "daily_api_budget": max(20, min(5000, int(daily_api_budget or 400))),
            "move_to_folders": bool(move_to_folders),
            "auto_draft_respond": bool(auto_draft_respond),
            "quota_date": now.strftime("%Y-%m-%d"),
            "api_calls_today": 0,
            "total_api_calls": 0,
            "total_processed": 0,
            "total_moved": 0,
            "total_drafted": 0,
            "total_skipped_known": 0,
            "total_errors": 0,
            "per_month_stats": per_month,
            "recent_errors": [],
            "last_error": "",
            "last_error_category": "",
            "action_hint": "",
            "next_scheduled_run_at": "",
            "started_at": now.isoformat(),
            "updated_at": now.isoformat(),
            "completed_at": "",
        }

    def get_backfill_state(self, reference_date: Optional[datetime] = None) -> Dict[str, Any]:
        """Reads the persisted multi-day Gmail backfill cursor & quota state from SQLite."""
        raw = self.db.get_setting("gmail_backfill_state_json", "") if hasattr(self.db, "get_setting") else ""
        state: Dict[str, Any] = {}
        if raw:
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, dict):
                    state = parsed
            except Exception:
                state = {}
        if not state or not state.get("months"):
            state = self._default_backfill_state(months_back=2, reference_date=reference_date)

        today_str = (reference_date or datetime.now()).strftime("%Y-%m-%d")
        if state.get("quota_date") != today_str:
            state["quota_date"] = today_str
            state["api_calls_today"] = 0

        state["connected_to_live_gmail"] = self.is_connected
        state["auth_status"] = self.auth_status
        state["last_auth_error"] = self.last_auth_error
        return state

    def _save_backfill_state(self, state: Dict[str, Any]) -> None:
        state["updated_at"] = datetime.now().isoformat()
        if hasattr(self.db, "set_setting"):
            persist = {
                k: v for k, v in state.items()
                if k not in ("connected_to_live_gmail", "auth_status", "last_auth_error")
            }
            self.db.set_setting("gmail_backfill_state_json", json.dumps(persist, ensure_ascii=False))

    def _append_backfill_error(self, state: Dict[str, Any], err_info: Dict[str, Any], context: str = "") -> None:
        state["total_errors"] = int(state.get("total_errors", 0)) + 1
        state["last_error"] = err_info.get("detail", "")
        state["last_error_category"] = err_info.get("category", "unknown")
        state["action_hint"] = err_info.get("action_hint", "")
        rec = list(state.get("recent_errors") or [])
        rec.append({
            "at": datetime.now().isoformat(),
            "context": context,
            "category": err_info.get("category", "unknown"),
            "http_status": err_info.get("http_status", 0),
            "detail": str(err_info.get("detail", ""))[:240],
        })
        state["recent_errors"] = rec[-20:]

    def pause_backfill(self) -> Dict[str, Any]:
        """Pauses any active multi-day backfill while preserving exact pagination cursor."""
        state = self.get_backfill_state()
        if state.get("status") != "completed":
            state["status"] = "paused_user"
            state["next_scheduled_run_at"] = ""
            self._save_backfill_state(state)
        return self.get_backfill_state()

    def should_daemon_resume_backfill(self, now: Optional[datetime] = None) -> bool:
        """Returns True when FleetDaemon should automatically run the next multi-day backfill batch."""
        if not self.is_connected or not self.service:
            return False
        state = self.get_backfill_state(reference_date=now)
        st = str(state.get("status") or "idle")
        if st not in ("running", "paused_quota", "paused_error"):
            return False
        if int(state.get("api_calls_today", 0)) >= int(state.get("daily_api_budget", 400)):
            return False
        next_at = str(state.get("next_scheduled_run_at") or "").strip()
        if next_at:
            try:
                ref_now = now or datetime.now()
                if datetime.fromisoformat(next_at) > ref_now:
                    return False
            except Exception:
                pass
        return True

    def run_backfill_batch(
        self,
        months_back: int = 2,
        batch_size: int = 50,
        daily_api_budget: int = 400,
        move_to_folders: bool = True,
        auto_draft_respond: bool = True,
        reset: bool = False,
        sleep_between_calls: float = 0.15,
        reference_date: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """
        Executes ONE quota-safe batch of the multi-month (Dec -> Nov -> Oct) Gmail backfill:
          - Respects `daily_api_budget` and automatically saves exact `next_page_token` cursor
            for multi-day resumption if quota or Google 429 rate limit is reached.
          - Skips already-cached message IDs to minimize Google API quota burn.
          - Moves every classified email to its target Gmail label (Meetings, Respond, Note, FYI, Ignore)
            and auto-drafts threaded replies in Gmail Drafts for Respond emails.
          - Handles auth expiry (`invalid_grant`), transient network errors, and per-message 404s cleanly.
        """
        now = reference_date or datetime.now()
        today_str = now.strftime("%Y-%m-%d")

        if reset:
            state = self._default_backfill_state(
                months_back=months_back,
                batch_size=batch_size,
                daily_api_budget=daily_api_budget,
                move_to_folders=move_to_folders,
                auto_draft_respond=auto_draft_respond,
                reference_date=now,
            )
        else:
            state = self.get_backfill_state(reference_date=now)
            expected_months = compute_lookback_months(months_back=months_back, reference_date=now)
            if state.get("status") in ("idle", "completed") or state.get("months") != expected_months:
                state = self._default_backfill_state(
                    months_back=months_back,
                    batch_size=batch_size,
                    daily_api_budget=daily_api_budget,
                    move_to_folders=move_to_folders,
                    auto_draft_respond=auto_draft_respond,
                    reference_date=now,
                )
            else:
                state["batch_size"] = max(5, min(200, int(batch_size or state.get("batch_size", 50))))
                state["daily_api_budget"] = max(20, min(5000, int(daily_api_budget or state.get("daily_api_budget", 400))))
                state["move_to_folders"] = bool(move_to_folders)
                state["auto_draft_respond"] = bool(auto_draft_respond)

        if state.get("quota_date") != today_str:
            state["quota_date"] = today_str
            state["api_calls_today"] = 0

        # If disconnected / OAuth expired, still enrich & auto-draft local cached emails and pause cleanly
        if not self.is_connected or not self.service:
            prefs = self._get_email_automation_prefs()
            local_drafts = 0
            if auto_draft_respond:
                try:
                    d_res = self.draft_replies_for_respond_emails(
                        tone=prefs.get("draft_tone", "professional"),
                        only_missing=True,
                    )
                    local_drafts = int(d_res.get("drafts_created", 0))
                    state["total_drafted"] = int(state.get("total_drafted", 0)) + local_drafts
                except Exception:
                    pass
            state["status"] = "paused_auth"
            state["last_error_category"] = "auth_expired" if self.auth_status == "reauth_required" else "disconnected"
            state["last_error"] = self.last_auth_error or "Live Gmail OAuth connection is not active."
            state["action_hint"] = (
                "Click '🔐 Re-Authorize in Browser' (or run `python -m fleet.setup_gmail` / `fleet/setup_gmail.py`) "
                "to refresh Gmail OAuth, then backfill will auto-resume."
            )
            self._save_backfill_state(state)
            out = self.get_backfill_state()
            out["batch_summary"] = {
                "batch_processed": 0,
                "batch_moved": 0,
                "batch_drafted": local_drafts,
                "api_calls_this_batch": 0,
                "local_cached_drafts_created": local_drafts,
            }
            return out

        # Check daily Google API call budget BEFORE issuing calls
        budget = int(state["daily_api_budget"])
        if int(state["api_calls_today"]) >= budget:
            tomorrow_8am = (now + timedelta(days=1)).replace(hour=8, minute=0, second=0, microsecond=0)
            state["status"] = "paused_quota"
            state["next_scheduled_run_at"] = tomorrow_8am.isoformat()
            state["action_hint"] = (
                f"Daily Google API budget ({state['api_calls_today']}/{budget} calls) reached. "
                f"Auto-scheduled to resume on {tomorrow_8am.strftime('%Y-%m-%d %H:%M')}."
            )
            self._save_backfill_state(state)
            out = self.get_backfill_state(reference_date=now)
            out["batch_summary"] = {"batch_processed": 0, "batch_moved": 0, "batch_drafted": 0, "api_calls_this_batch": 0}
            return out

        # Ensure Gmail labels exist before moving
        if len(self.label_ids) < len(CATEGORIES):
            self._ensure_labels_exist()

        prefs = self._get_email_automation_prefs()
        custom_rules = self.db.list_email_rules() if hasattr(self.db, "list_email_rules") else []
        vip_senders = prefs["vip_senders"]
        label_style = prefs["label_style"]
        active_lmap = get_label_map(label_style)
        known_ids = self.db.get_known_email_ids()

        months: List[str] = list(state.get("months") or [])
        m_idx = int(state.get("current_month_idx", 0))
        page_token = str(state.get("next_page_token") or "")
        max_batch = int(state["batch_size"])

        state["status"] = "running"
        state["last_error"] = ""
        state["last_error_category"] = ""
        state["action_hint"] = ""

        batch_processed = 0
        batch_moved = 0
        batch_drafted = 0
        api_calls_this_batch = 0

        def _budget_left() -> int:
            return max(0, budget - int(state["api_calls_today"]))

        def _consume_call(n: int = 1) -> None:
            nonlocal api_calls_this_batch
            api_calls_this_batch += n
            state["api_calls_today"] = int(state.get("api_calls_today", 0)) + n
            state["total_api_calls"] = int(state.get("total_api_calls", 0)) + n

        while m_idx < len(months) and batch_processed < max_batch:
            if _budget_left() <= 1:
                tomorrow_8am = (now + timedelta(days=1)).replace(hour=8, minute=0, second=0, microsecond=0)
                state["status"] = "paused_quota"
                state["current_month_idx"] = m_idx
                state["next_page_token"] = page_token
                state["next_scheduled_run_at"] = tomorrow_8am.isoformat()
                state["action_hint"] = (
                    f"Daily API budget ({state['api_calls_today']}/{budget}) reached during {months[m_idx]}. "
                    f"Cursor saved; will auto-resume {tomorrow_8am.strftime('%Y-%m-%d %H:%M')}."
                )
                break

            month_key = months[m_idx]
            m_stats = state["per_month_stats"].setdefault(
                month_key,
                {"month": month_key, "status": "running", "processed": 0, "moved": 0, "drafted": 0, "skipped_known": 0, "errors": 0},
            )
            m_stats["status"] = "running"

            month_query = build_month_gmail_query(month_key, label_map=active_lmap)
            remaining_for_batch = max(1, min(max_batch - batch_processed, _budget_left() - 1))

            def _backfill_list_call(q: str, mr: int, pt: str) -> Callable[[], Any]:
                def _call() -> Any:
                    kwargs: Dict[str, Any] = {"userId": "me", "q": q, "maxResults": mr}
                    if pt:
                        kwargs["pageToken"] = pt
                    return self.service.users().messages().list(**kwargs).execute()  # type: ignore[union-attr]
                return _call

            _consume_call(1)
            list_res, list_err = self._execute_gmail_call(
                "backfill_list",
                _backfill_list_call(month_query, remaining_for_batch, page_token),
            )
            if list_err is not None or list_res is None:
                err_obj = list_err or {"category": "unknown", "detail": "Empty list response"}
                self._append_backfill_error(state, err_obj, context=f"list:{month_key}")
                m_stats["errors"] = int(m_stats.get("errors", 0)) + 1
                state["current_month_idx"] = m_idx
                state["next_page_token"] = page_token
                if err_obj["category"] == "auth_expired":
                    state["status"] = "paused_auth"
                elif err_obj["category"] == "rate_limit":
                    resume_dt = (
                        (now + timedelta(days=1)).replace(hour=8, minute=0, second=0, microsecond=0)
                        if err_obj.get("is_daily_quota")
                        else (now + timedelta(minutes=30))
                    )
                    state["status"] = "paused_quota"
                    state["next_scheduled_run_at"] = resume_dt.isoformat()
                else:
                    state["status"] = "paused_error"
                    state["next_scheduled_run_at"] = (now + timedelta(minutes=15)).isoformat()
                break

            msgs = list_res.get("messages", []) or []
            next_tok = str(list_res.get("nextPageToken") or "")

            fetched_raw: List[Dict[str, Any]] = []
            aborted_mid_page = False

            for msg in msgs:
                mid = str(msg.get("id") or "")
                if not mid:
                    continue
                if mid in known_ids:
                    m_stats["skipped_known"] = int(m_stats.get("skipped_known", 0)) + 1
                    state["total_skipped_known"] = int(state.get("total_skipped_known", 0)) + 1
                    continue
                if _budget_left() <= 1:
                    aborted_mid_page = True
                    break

                def _backfill_get_call(m_id: str) -> Callable[[], Any]:
                    def _call() -> Any:
                        return self.service.users().messages().get(  # type: ignore[union-attr]
                            userId="me",
                            id=m_id,
                            format="metadata",
                            metadataHeaders=[
                                "From", "To", "Cc", "Subject", "Date", "Message-ID", "Reply-To",
                                "Content-Type", "List-Unsubscribe", "List-Unsubscribe-Post",
                                "List-Id", "Precedence", "Auto-Submitted",
                            ],
                        ).execute()
                    return _call

                _consume_call(1)
                msg_data, get_err = self._execute_gmail_call("backfill_get", _backfill_get_call(mid))
                if sleep_between_calls > 0 and os.environ.get("FLEET_TEST_MODE") != "1":
                    time.sleep(sleep_between_calls)

                if get_err is not None or msg_data is None:
                    err_obj = get_err or {"category": "unknown", "detail": "Empty message payload"}
                    self._append_backfill_error(state, err_obj, context=f"get:{month_key}:{mid}")
                    m_stats["errors"] = int(m_stats.get("errors", 0)) + 1
                    if err_obj["category"] == "not_found":
                        continue  # Skip deleted message and keep going
                    if err_obj["category"] in ("auth_expired", "rate_limit"):
                        aborted_mid_page = True
                        state["status"] = err_obj["pause_reason"]
                        if err_obj["category"] == "rate_limit":
                            resume_dt = (
                                (now + timedelta(days=1)).replace(hour=8, minute=0, second=0, microsecond=0)
                                if err_obj.get("is_daily_quota")
                                else (now + timedelta(minutes=30))
                            )
                            state["next_scheduled_run_at"] = resume_dt.isoformat()
                        break
                    continue

                headers = {h["name"].lower(): h["value"] for h in msg_data.get("payload", {}).get("headers", [])}
                unsub_info = extract_unsubscribe_info(headers, msg_data.get("snippet", ""))
                precedence = headers.get("precedence", "").lower()
                auto_sub = headers.get("auto-submitted", "").lower()
                is_bulk_list = bool(
                    headers.get("list-id")
                    or unsub_info.get("can_unsubscribe")
                    or precedence in ("bulk", "list", "junk")
                    or (auto_sub and auto_sub != "no")
                )
                to_hdr = headers.get("to", "")
                cc_hdr = headers.get("cc", "")
                to_count = len([x for x in to_hdr.split(",") if "@" in x])
                is_direct_to = (not is_bulk_list) and (to_count <= 2) and (not cc_hdr or len(cc_hdr.split(",")) <= 2)

                fetched_raw.append({
                    "id": mid,
                    "thread_id": str(msg_data.get("threadId") or msg.get("threadId") or ""),
                    "rfc_message_id": headers.get("message-id", ""),
                    "reply_to": headers.get("reply-to", ""),
                    "date": headers.get("date", ""),
                    "subject": headers.get("subject", "(No Subject)"),
                    "from": headers.get("from", "Unknown"),
                    "snippet": msg_data.get("snippet", ""),
                    "body": msg_data.get("snippet", ""),
                    "mime_type": headers.get("content-type", ""),
                    "has_calendar_part": "text/calendar" in headers.get("content-type", ""),
                    "is_direct_to": is_direct_to,
                    "is_bulk_list": is_bulk_list,
                    "can_unsubscribe": unsub_info["can_unsubscribe"],
                    "unsubscribe_url": unsub_info["unsubscribe_url"],
                    "unsubscribe_type": unsub_info["unsubscribe_type"],
                    "unsubscribed": self.db.is_email_unsubscribed(mid),
                })

            if fetched_raw:
                classified_chunk = self.classifier.classify_batch(
                    fetched_raw,
                    custom_rules=custom_rules,
                    vip_senders=vip_senders,
                    label_style=label_style,
                )
                self.db.save_classified_emails(classified_chunk)
                for item in classified_chunk:
                    known_ids.add(str(item["id"]))
                chunk_len = len(classified_chunk)
                batch_processed += chunk_len
                m_stats["processed"] = int(m_stats.get("processed", 0)) + chunk_len
                state["total_processed"] = int(state.get("total_processed", 0)) + chunk_len

                # Move chunk emails to target Gmail folder labels
                if state["move_to_folders"] and self.is_connected and self.service:
                    try:
                        moved_n = self._apply_labels_to_gmail(
                            classified_chunk,
                            auto_archive_ignore=True,
                            move_to_folders=True,
                        )
                        _consume_call(1)
                        batch_moved += moved_n
                        m_stats["moved"] = int(m_stats.get("moved", 0)) + moved_n
                        state["total_moved"] = int(state.get("total_moved", 0)) + moved_n
                    except Exception as mv_exc:
                        self._append_backfill_error(state, classify_gmail_api_error(mv_exc), context=f"move:{month_key}")
                        m_stats["errors"] = int(m_stats.get("errors", 0)) + 1

                # Auto-draft threaded Gmail replies for Respond emails in this chunk
                if state["auto_draft_respond"] and self.is_connected and self.service:
                    for item in classified_chunk:
                        if int(item.get("category_id", 4)) == 1 and _budget_left() > 0:
                            d_res = self.draft_reply_for_email(
                                str(item["id"]),
                                tone=prefs.get("draft_tone", "professional"),
                            )
                            _consume_call(1)
                            if d_res.get("status") == "success":
                                batch_drafted += 1
                                m_stats["drafted"] = int(m_stats.get("drafted", 0)) + 1
                                state["total_drafted"] = int(state.get("total_drafted", 0)) + 1

            if aborted_mid_page:
                state["current_month_idx"] = m_idx
                state["next_page_token"] = page_token
                if state["status"] == "running":
                    tomorrow_8am = (now + timedelta(days=1)).replace(hour=8, minute=0, second=0, microsecond=0)
                    state["status"] = "paused_quota"
                    state["next_scheduled_run_at"] = tomorrow_8am.isoformat()
                break

            if next_tok:
                page_token = next_tok
                state["current_month_idx"] = m_idx
                state["next_page_token"] = page_token
            else:
                # Finished this month completely -> advance to next older month!
                m_stats["status"] = "completed"
                m_idx += 1
                page_token = ""
                state["current_month_idx"] = m_idx
                state["next_page_token"] = ""

        # Finalize state transition
        if state["status"] == "running":
            if m_idx >= len(months):
                state["status"] = "completed"
                state["completed_at"] = datetime.now().isoformat()
                state["next_scheduled_run_at"] = ""
            else:
                # More work remains; schedule next batch automatically in 5 minutes (or tomorrow if daily cap hit)
                if int(state["api_calls_today"]) >= budget:
                    tomorrow_8am = (now + timedelta(days=1)).replace(hour=8, minute=0, second=0, microsecond=0)
                    state["status"] = "paused_quota"
                    state["next_scheduled_run_at"] = tomorrow_8am.isoformat()
                else:
                    state["next_scheduled_run_at"] = (now + timedelta(minutes=5)).isoformat()

        self._save_backfill_state(state)
        self.db.log_activity(
            "GmailManager",
            "backfill_batch",
            f"Backfill [{state['status']}]: processed={batch_processed}, moved={batch_moved}, drafted={batch_drafted}, api_calls_today={state['api_calls_today']}/{budget}",
        )
        out = self.get_backfill_state()
        out["batch_summary"] = {
            "batch_processed": batch_processed,
            "batch_moved": batch_moved,
            "batch_drafted": batch_drafted,
            "api_calls_this_batch": api_calls_this_batch,
        }
        return out

    def unsubscribe_from_email(self, message_id: str, url: Optional[str] = None,
                               unsub_type: str = "http", sender: str = "",
                               subject: str = "") -> Dict[str, Any]:
        """
        Executes unsubscription via HTTP request or Mailto,
        labels the thread as Fleet/4-Ignore in live Gmail if connected,
        and records the unsubscription in FleetDatabase.
        """
        request_success = False
        if url and unsub_type in ("http", "one_click") and url.startswith("http"):
            try:
                import urllib.request
                req = urllib.request.Request(
                    url,
                    headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) PersonalFleet/1.4"}
                )
                with urllib.request.urlopen(req, timeout=3.0) as resp:
                    request_success = (200 <= resp.status < 400)
            except Exception:
                request_success = False

        if self.is_connected and self.service and message_id:
            try:
                ignore_label_id = self.label_ids.get(4)
                add_labels = [ignore_label_id] if ignore_label_id else []
                self.service.users().messages().batchModify(
                    userId="me",
                    body={
                        "ids": [message_id],
                        "addLabelIds": add_labels,
                        "removeLabelIds": ["INBOX"]
                    }
                ).execute()
            except Exception as e:
                self.db.log_activity("GmailManager", "unsubscribe_label_error", str(e))

        self.db.record_unsubscribed_email(message_id, sender, subject, url or "")
        self.db.log_activity(
            "GmailManager",
            "unsubscribe",
            f"Unsubscribed from {sender or message_id} ({subject[:30] if subject else ''})"
        )

        return {
            "status": "success",
            "message_id": message_id,
            "sender": sender,
            "url": url,
            "unsubscribed": True,
            "http_pinged": request_success
        }

    def _get_mock_sample_emails(self) -> List[Dict[str, Any]]:
        """Representative test dataset across this month and last month."""
        now = datetime.now()
        emails = [
            {
                "id": "msg_001",
                "from": "calendar-notification@google.com",
                "subject": "Invitation: Product Roadmap Sync @ Thu Oct 15, 2026 10am",
                "snippet": "You have been invited to Roadmap Sync. View invitation details and RSVP.",
                "body": (
                    "You have been invited to attend: Product Roadmap Sync\n\n"
                    "Time: Thursday, October 15, 2026 • 10:00 AM – 11:00 AM IST\n"
                    "Meeting Platform: Google Meet (https://meet.google.com/abc-road-sync)\n"
                    "Organizer: product-leads@company.com\n\n"
                    "Agenda Topics:\n"
                    "1. Review Q3 roadmap deliverables & milestone completion.\n"
                    "2. Fleet automation and Antigravity mirror integration status.\n"
                    "3. Open blockers and sprint planning.\n\n"
                    "Please reply with your RSVP (Yes / Maybe / No)."
                ),
                "mime_type": "text/calendar",
                "has_calendar_part": True,
                "can_unsubscribe": False,
                "unsubscribe_url": None,
                "unsubscribe_type": None
            },
            {
                "id": "msg_002",
                "from": "Sarah Chen <sarah.chen@company.com>",
                "subject": "Can you review the client proposal draft?",
                "snippet": "Hey, I attached the revised client proposal. Can you take a look and give me your thoughts by 4pm?",
                "body": (
                    "Hi,\n\n"
                    "I have finalized the draft for the ACME Corp enterprise client proposal.\n"
                    "Could you please take a look at the technical architecture section and pricing table?\n\n"
                    "Key points needing your sign-off:\n"
                    "- 99.9% uptime SLA commitments\n"
                    "- Resource sizing for the dedicated agent runner\n"
                    "- Milestone 1 delivery schedule (November 15)\n\n"
                    "If possible, please share your feedback by 4:00 PM today so we can send the final deck.\n\n"
                    "Thanks!\nSarah Chen\nSenior Solutions Architect"
                ),
                "attachments": [
                    {
                        "filename": "ACME_Enterprise_Client_Proposal_v2.pdf",
                        "mime_type": "application/pdf",
                        "content_base64": "JVBERi0xLjQKJcOkw7zDtsOfCjEgMCBvYmoKPDwvVHlwZS9DYXRhbG9nPj4KZW5kb2JqCllPRgo=",
                    }
                ],
                "is_direct_to": True,
                "can_unsubscribe": False,
                "unsubscribe_url": None,
                "unsubscribe_type": None
            },
            {
                "id": "msg_003",
                "from": "auto-confirm@amazon.com",
                "subject": "Your Order #112-9842189 has shipped",
                "snippet": "Your package containing USB-C Hub has shipped. Tracking number: 1Z99999999999.",
                "body": (
                    "Hello,\n\n"
                    "Your package has shipped and is on its way!\n\n"
                    "Order #112-9842189\n"
                    "Item: Anker 7-in-1 USB-C Hub with 4K HDMI & 100W Power Delivery\n"
                    "Quantity: 1\n"
                    "Carrier: Bluedart Express\n"
                    "Tracking ID: 1Z99999999999\n"
                    "Estimated Delivery: Tomorrow by 8:00 PM IST\n\n"
                    "Track your delivery status in your Amazon orders dashboard."
                ),
                "mime_type": "text/html",
                "can_unsubscribe": False,
                "unsubscribe_url": None,
                "unsubscribe_type": None
            },
            {
                "id": "msg_004",
                "from": "GitHub <notifications@github.com>",
                "subject": "[GitHub] Weekly Digest: 4 pull requests merged",
                "snippet": "Here is what happened in your repositories over the past week.",
                "body": (
                    "Here is your weekly activity digest across your repositories:\n\n"
                    "Merged Pull Requests (4):\n"
                    "- #104: feat: optimize PC cache cleaner and DNS flushing (merged by lead-dev)\n"
                    "- #108: fix: isolate SQLite test database from live fleet_memory (merged by qa-bot)\n"
                    "- #112: docs: update architectural diagrams and agent fleet rules (merged by lead-dev)\n"
                    "- #115: refactor: enforce zero-token deterministic email classifier (merged by lead-dev)\n\n"
                    "Active Issues: 2 issues awaiting review.\n\n"
                    "To modify your notification preferences, visit your GitHub account settings:\n"
                    "https://github.com/settings/notifications"
                ),
                "mime_type": "text/html",
                "can_unsubscribe": True,
                "unsubscribe_url": "https://github.com/settings/notifications",
                "unsubscribe_type": "http"
            },
            {
                "id": "msg_005",
                "from": "promotions@retailbrand.com",
                "subject": "FLASH SALE: 40% OFF everything this weekend only!",
                "snippet": "Shop our biggest clearance sale of the season. Don't miss out on these exclusive deals.",
                "body": (
                    "⚡ FLASH SALE: 40% OFF EVERYTHING! ⚡\n\n"
                    "Upgrade your workspace setup with our biggest seasonal discounts!\n"
                    "Save on ergonomic standing desks, mechanical keyboards, monitor arms, and accessories.\n\n"
                    "Use coupon code at checkout: FLEET40\n"
                    "Free express shipping on all domestic orders over ₹1,999.\n\n"
                    "Hurry! Sale ends this Sunday at 11:59 PM IST.\n\n"
                    "--------------------------------------------------\n"
                    "You received this marketing email because you opted in at retailbrand.com.\n"
                    "If you no longer wish to receive promotional offers, unsubscribe here:\n"
                    "https://retailbrand.com/unsubscribe?id=user984"
                ),
                "mime_type": "text/html",
                "can_unsubscribe": True,
                "unsubscribe_url": "https://retailbrand.com/unsubscribe?id=user984",
                "unsubscribe_type": "http"
            },
            {
                "id": "msg_006",
                "from": "scheduling@calendly.com",
                "subject": "New Event: Intro Call with David",
                "snippet": "A new event has been scheduled for Friday at 2:00 PM via Calendly.",
                "body": (
                    "Hi,\n\n"
                    "A new meeting has been scheduled via your Calendly booking link.\n\n"
                    "Event: Intro & Fleet Discovery Call\n"
                    "Invitee: David Miller (david.miller@partnerfirm.io)\n"
                    "Date & Time: Friday, October 16, 2026 • 2:00 PM – 2:30 PM IST\n"
                    "Location: Google Meet (meet.google.com/xyz-intro-call)\n\n"
                    "Invitee Notes:\n"
                    "\"Looking forward to exploring agentic fleet workflows, proactive daily briefings, and offline PC optimization.\"\n\n"
                    "Need to reschedule or cancel? Visit https://calendly.com/resched/intro-david-123"
                ),
                "has_calendar_part": True,
                "can_unsubscribe": False,
                "unsubscribe_url": None,
                "unsubscribe_type": None
            },
            {
                "id": "msg_007",
                "from": "billing@stripe.com",
                "subject": "Receipt for your Cloud Hosting subscription",
                "snippet": "Thank you for your payment of $29.00. View your invoice and receipt here.",
                "body": (
                    "INVOICE & RECEIPT\n"
                    "Invoice Number: INV-2026-10-8941\n"
                    "Receipt Date: October 14, 2026\n"
                    "Customer: Personal Agentic Fleet Operations\n\n"
                    "Line Items:\n"
                    "- Pro Developer Cloud Hosting & Dedicated Runner (Monthly): $29.00\n"
                    "Subtotal: $29.00 USD\n"
                    "Tax: $0.00\n"
                    "Total Paid: $29.00 USD (Charged to Visa ending in 4242)\n\n"
                    "Your next billing cycle begins on November 14, 2026.\n"
                    "Download official PDF receipt: https://billing.stripe.com/invoice/inv_8941/pdf"
                ),
                "attachments": [
                    {
                        "filename": "Stripe_Invoice_INV-2026-10-8941.pdf",
                        "mime_type": "application/pdf",
                        "content_base64": "JVBERi0xLjQKJcOkw7zDtsOfCjEgMCBvYmoKPDwvVHlwZS9DYXRhbG9nPj4KZW5kb2JqCllPRgo=",
                    }
                ],
                "mime_type": "text/html",
                "can_unsubscribe": False,
                "unsubscribe_url": None,
                "unsubscribe_type": None
            }
        ]
        from fleet.integrations.email_intelligence_proposals import scan_email_attachment_security
        for em in emails:
            em["unsubscribed"] = self.db.is_email_unsubscribed(em["id"])
            scans = []
            for att in em.get("attachments") or []:
                scan_res = scan_email_attachment_security(
                    filename=str(att.get("filename") or "attachment.pdf"),
                    content_base64=str(att.get("content_base64") or ""),
                    mime_type=str(att.get("mime_type") or "application/pdf"),
                    run_os_av=False,
                )
                att["virus_scan"] = scan_res
                scans.append(scan_res)
            em["attachment_scans"] = scans
        return emails

    def _enrich_emails_with_attachment_security(self, emails: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Ensures emails loaded from SQLite cache include attachment metadata and pre-use antivirus scan reports."""
        if not emails:
            return []
        mock_by_id = {m["id"]: m for m in self._get_mock_sample_emails()}
        from fleet.integrations.email_intelligence_proposals import (
            _infer_or_get_email_attachments,
            scan_email_attachment_security,
        )
        for em in emails:
            if not isinstance(em, dict):
                continue
            mid = str(em.get("id") or "")
            if not em.get("attachments") and mid in mock_by_id and mock_by_id[mid].get("attachments"):
                em["attachments"] = mock_by_id[mid]["attachments"]
                em["attachment_scans"] = mock_by_id[mid].get("attachment_scans", [])
            else:
                atts = _infer_or_get_email_attachments(em)
                if atts and not em.get("attachment_scans"):
                    scans = []
                    for att in atts:
                        if not isinstance(att, dict):
                            continue
                        scan_res = scan_email_attachment_security(
                            filename=str(att.get("filename") or "attachment.pdf"),
                            content_base64=str(att.get("content_base64") or ""),
                            mime_type=str(att.get("mime_type") or "application/pdf"),
                            run_os_av=False,
                        )
                        att["virus_scan"] = scan_res
                        scans.append(scan_res)
                    em["attachment_scans"] = scans
        return emails

    def get_email_full_body(self, message_id: str) -> Dict[str, Any]:
        """Retrieve full plain text or decoded body of a specific email, checking DB cache first."""
        cached = self.db.get_cached_email_body(message_id)
        if cached and cached.get("body"):
            return {
                "id": message_id,
                "subject": cached.get("subject", ""),
                "from": cached.get("from", ""),
                "snippet": cached.get("snippet", ""),
                "body": cached.get("body", ""),
                "can_unsubscribe": cached.get("can_unsubscribe", False),
                "unsubscribe_url": cached.get("unsubscribe_url"),
                "unsubscribed": cached.get("unsubscribed", False)
            }

        for em in self._get_mock_sample_emails():
            if em["id"] == message_id:
                return {
                    "id": message_id,
                    "subject": em.get("subject", ""),
                    "from": em.get("from", ""),
                    "snippet": em.get("snippet", ""),
                    "body": em.get("body") or em.get("snippet", ""),
                    "can_unsubscribe": em.get("can_unsubscribe", False),
                    "unsubscribe_url": em.get("unsubscribe_url"),
                    "unsubscribed": self.db.is_email_unsubscribed(message_id)
                }

        if self.is_connected and self.service:
            try:
                import base64
                msg = self.service.users().messages().get(
                    userId="me", id=message_id, format="full"
                ).execute()
                payload = msg.get("payload", {})
                headers = {h["name"].lower(): h["value"] for h in payload.get("headers", [])}
                body_text = ""
                parts = payload.get("parts", [])
                if not parts and "body" in payload and payload["body"].get("data"):
                    body_text = base64.urlsafe_b64decode(payload["body"]["data"]).decode("utf-8", errors="replace")
                else:
                    for part in parts:
                        if part.get("mimeType") == "text/plain" and part.get("body", {}).get("data"):
                            body_text = base64.urlsafe_b64decode(part["body"]["data"]).decode("utf-8", errors="replace")
                            break
                        elif part.get("mimeType") == "text/html" and part.get("body", {}).get("data"):
                            body_text = base64.urlsafe_b64decode(part["body"]["data"]).decode("utf-8", errors="replace")
                if not body_text:
                    body_text = msg.get("snippet", "")
                unsub = extract_unsubscribe_info(headers, msg.get("snippet", ""))
                return {
                    "id": message_id,
                    "subject": headers.get("subject", "(No Subject)"),
                    "from": headers.get("from", "Unknown"),
                    "snippet": msg.get("snippet", ""),
                    "body": body_text,
                    "can_unsubscribe": unsub["can_unsubscribe"],
                    "unsubscribe_url": unsub["unsubscribe_url"],
                    "unsubscribed": self.db.is_email_unsubscribed(message_id)
                }
            except Exception as e:
                return {"id": message_id, "body": "", "error": str(e)}

        return {"id": message_id, "body": "Email body content is not available."}


# Singleton instance
gmail_manager = GmailManager()


