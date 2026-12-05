from __future__ import annotations
"""
Gmail Client & Automated Classifier Integration for Personal Agentic Fleet.
Manages OAuth2 desktop credentials, 2-month lookback window query,
folder labels (0-Meetings, 1-Respond, 2-Note, 3-FYI, 4-Ignore), and batch labeling.
Includes simulated mock mode if credentials.json is not yet provided.
"""

import base64
from email.message import EmailMessage
import json
import os
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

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
    """Automatically find credentials.json or any client_secret*.json in DATA_DIR."""
    standard = DATA_DIR / "credentials.json"
    if standard.exists():
        return standard
    client_secrets = sorted(DATA_DIR.glob("*client_secret*.json"))
    if client_secrets:
        return client_secrets[0]
    return standard

CREDENTIALS_FILE = get_credentials_file()
TOKEN_FILE = DATA_DIR / "gmail_token.json"



def get_two_month_lookback_query() -> str:
    """
    Computes query date starting from the 1st of the previous month.
    Excludes emails that already have one of our Fleet labels (incremental delta sync).
    """
    now = datetime.now()
    first_of_this_month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    last_month_end = first_of_this_month - timedelta(days=1)
    start_of_last_month = last_month_end.replace(day=1)
    date_str = start_of_last_month.strftime("%Y/%m/%d")

    # Incremental exclusion
    exclusions = " ".join([f'-label:"{label}"' for label in CATEGORY_LABEL_MAP.values()])
    return f"after:{date_str} {exclusions}"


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
        self._init_service()

    def _init_service(self):
        """Attempt to initialize the official Google API Gmail service."""
        try:
            from google.auth.transport.requests import Request
            from google.oauth2.credentials import Credentials
            from google_auth_oauthlib.flow import InstalledAppFlow
            from googleapiclient.discovery import build

            if os.environ.get("FLEET_TEST_MODE") == "1":
                # In test mode, strictly guard against live Google token refresh & network API calls
                from unittest.mock import Mock
                if not isinstance(getattr(Credentials, "from_authorized_user_file", None), Mock):
                    self.is_connected = False
                    return

            creds = None
            if TOKEN_FILE.exists():
                creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
                from unittest.mock import Mock
                if isinstance(getattr(Credentials, "from_authorized_user_file", None), Mock):
                    creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
                else:
                    from fleet.core.crypto_vault import read_encrypted_json_file, write_encrypted_json_file
                    tok_info = read_encrypted_json_file(TOKEN_FILE)
                    if isinstance(tok_info, dict) and hasattr(Credentials, "from_authorized_user_info"):
                        creds = Credentials.from_authorized_user_info(tok_info, SCOPES)
                    else:
                        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
                if creds and creds.expired and creds.refresh_token:
                    creds.refresh(Request())
                    with open(TOKEN_FILE, "w") as token:
                        token.write(creds.to_json())
                    try:
                        from fleet.core.crypto_vault import write_encrypted_json_file
                        write_encrypted_json_file(TOKEN_FILE, json.loads(creds.to_json()))
                    except Exception:
                        with open(TOKEN_FILE, "w") as token:
                            token.write(creds.to_json())

            if creds and creds.valid:
                self.service = build("gmail", "v1", credentials=creds)
                self.is_connected = True
                self._ensure_labels_exist()
        except Exception as e:
            self.is_connected = False
            # Silent fallback to mock mode

    def authenticate_interactive(self):
        """Called interactively by setup_gmail.py to open browser and authorize."""
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build

        creds_file = get_credentials_file()
        if not creds_file.exists():
            raise FileNotFoundError(f"Credentials file not found: {creds_file}")

        flow = InstalledAppFlow.from_client_secrets_file(str(creds_file), SCOPES)
        creds = flow.run_local_server(port=0)
        with open(TOKEN_FILE, "w") as token:
            token.write(creds.to_json())
        try:
            from fleet.core.crypto_vault import write_encrypted_json_file
            write_encrypted_json_file(TOKEN_FILE, json.loads(creds.to_json()))
        except Exception:
            with open(TOKEN_FILE, "w") as token:
                token.write(creds.to_json())

        self.service = build("gmail", "v1", credentials=creds)
        self.is_connected = True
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
        """Upgrade #7: Sets follow-up status (needs_reply / draft_ready / snoozed / done) with optional snooze timer."""
        snoozed_until = ""
        if followup_status == "snoozed":
            hrs = max(1, int(snooze_hours or 4))
            snoozed_until = (datetime.now() + timedelta(hours=hrs)).isoformat()
        ok = self.db.update_email_followup(message_id, followup_status, snoozed_until=snoozed_until)
        return {
            "status": "success" if ok else "not_found",
            "message_id": message_id,
            "followup_status": followup_status,
            "snoozed_until": snoozed_until,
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


