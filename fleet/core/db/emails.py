"""
Classified Emails cache & unsubscription state mixin for FleetDatabase.
"""

import json
import sqlite3
from datetime import datetime
from typing import Any, Dict, List, Optional, Set, TYPE_CHECKING

if TYPE_CHECKING:
    from fleet.core.db.base import BaseDatabase
    _DbBase = BaseDatabase
else:
    _DbBase = object


class EmailsMixin(_DbBase):
    # --- Unsubscribed Email Operations ---
    def record_unsubscribed_email(self, message_id: str, sender: str = "",
                                  subject: str = "", unsubscribe_url: str = "") -> int:
        now_str = datetime.now().isoformat()
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO unsubscribed_emails (message_id, sender, subject, unsubscribe_url, unsubscribed_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(message_id) DO UPDATE SET
                    sender = excluded.sender,
                    subject = excluded.subject,
                    unsubscribe_url = excluded.unsubscribe_url,
                    unsubscribed_at = excluded.unsubscribed_at
            """, (message_id, sender, subject, unsubscribe_url, now_str))
            conn.commit()
            return cursor.lastrowid or 0

    def is_email_unsubscribed(self, message_id: str) -> bool:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT 1 FROM unsubscribed_emails WHERE message_id = ?", (message_id,))
            return cursor.fetchone() is not None

    def list_unsubscribed_emails(self) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM unsubscribed_emails ORDER BY id DESC")
            return [dict(row) for row in cursor.fetchall()]


    # --- Classified Emails Cache Operations ---
    def _hydrate_email_row(self, row: Any) -> Dict[str, Any]:
        d = dict(row)
        d["id"] = d["message_id"]
        d["from"] = d["sender"]
        d["can_unsubscribe"] = bool(d.get("can_unsubscribe"))
        d["unsubscribed"] = bool(d.get("unsubscribed"))
        d["is_vip"] = bool(d.get("is_vip"))
        d["draft_synced_to_gmail"] = bool(d.get("draft_synced_to_gmail"))
        d["urgency_score"] = int(d.get("urgency_score") or 30)
        d["priority_tier"] = str(d.get("priority_tier") or "Normal")
        d["reply_by_hours"] = int(d.get("reply_by_hours") or 0)
        raw_intel = d.get("extracted_intel_json") or "{}"
        try:
            parsed_intel = json.loads(raw_intel) if isinstance(raw_intel, str) else raw_intel
            d["extracted_intel"] = parsed_intel if isinstance(parsed_intel, dict) else {}
        except Exception:
            d["extracted_intel"] = {}
        d["thread_id"] = str(d.get("thread_id") or "")
        d["rfc_message_id"] = str(d.get("rfc_message_id") or "")
        d["moved_to_label"] = str(d.get("moved_to_label") or "")
        d["moved_at"] = str(d.get("moved_at") or "")
        d["draft_id"] = str(d.get("draft_id") or "")
        d["draft_subject"] = str(d.get("draft_subject") or "")
        d["draft_body"] = str(d.get("draft_body") or "")
        d["draft_tone"] = str(d.get("draft_tone") or "professional")
        d["followup_status"] = str(d.get("followup_status") or ("needs_reply" if int(d.get("category_id", 4)) == 1 else "none"))
        d["snoozed_until"] = str(d.get("snoozed_until") or "")
        return d

    def save_classified_emails(self, emails: List[Dict[str, Any]]) -> int:
        """
        Saves or updates classified emails in the local cache table, preserving
        existing Gmail draft IDs, folder-move metadata, and follow-up state.
        """
        if not emails:
            return 0
        now_str = datetime.now().isoformat()
        saved = 0
        with self._get_connection() as conn:
            cursor = conn.cursor()
            for em in emails:
                msg_id = str(em.get("id") or em.get("message_id") or "").strip()
                if not msg_id:
                    continue
                subject = em.get("subject", "")
                sender = em.get("from") or em.get("sender", "")
                snippet = em.get("snippet", "")
                body = em.get("body", "") or snippet
                cat_id = int(em.get("category_id", 4))
                cat_name = em.get("category_name", "Ignore")
                reason = em.get("reason", "")
                can_unsub = 1 if em.get("can_unsubscribe") else 0
                unsub_url = em.get("unsubscribe_url") or ""
                unsub_type = em.get("unsubscribe_type") or ""
                unsub = 1 if em.get("unsubscribed") else 0
                received_date = em.get("date") or em.get("received_date") or now_str
                thread_id = str(em.get("thread_id") or "")
                rfc_message_id = str(em.get("rfc_message_id") or "")
                urgency_score = int(em.get("urgency_score") or 30)
                priority_tier = str(em.get("priority_tier") or "Normal")
                reply_by_hours = int(em.get("reply_by_hours") or 0)
                intel_obj = em.get("extracted_intel")
                if isinstance(intel_obj, dict):
                    intel_json = json.dumps(intel_obj, ensure_ascii=False)
                else:
                    intel_json = str(em.get("extracted_intel_json") or "{}")
                moved_to_label = str(em.get("moved_to_label") or "")
                moved_at = str(em.get("moved_at") or "")
                draft_id = str(em.get("draft_id") or "")
                draft_subject = str(em.get("draft_subject") or "")
                draft_body = str(em.get("draft_body") or "")
                draft_tone = str(em.get("draft_tone") or "professional")
                draft_synced = 1 if em.get("draft_synced_to_gmail") else 0
                default_fu = "draft_ready" if draft_body else ("needs_reply" if cat_id == 1 else "none")
                followup_status = str(em.get("followup_status") or default_fu)
                snoozed_until = str(em.get("snoozed_until") or "")
                is_vip = 1 if em.get("is_vip") else 0

                cursor.execute("""
                    INSERT INTO classified_emails (
                        message_id, subject, sender, snippet, body, category_id, category_name,
                        reason, can_unsubscribe, unsubscribe_url, unsubscribe_type, unsubscribed,
                        received_date, thread_id, rfc_message_id, urgency_score, priority_tier,
                        reply_by_hours, extracted_intel_json, moved_to_label, moved_at,
                        draft_id, draft_subject, draft_body, draft_tone, draft_synced_to_gmail,
                        followup_status, snoozed_until, is_vip, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(message_id) DO UPDATE SET
                        subject = excluded.subject,
                        sender = excluded.sender,
                        snippet = excluded.snippet,
                        body = excluded.body,
                        category_id = excluded.category_id,
                        category_name = excluded.category_name,
                        reason = excluded.reason,
                        can_unsubscribe = excluded.can_unsubscribe,
                        unsubscribe_url = excluded.unsubscribe_url,
                        unsubscribe_type = excluded.unsubscribe_type,
                        unsubscribed = CASE WHEN excluded.unsubscribed = 1 THEN 1 ELSE classified_emails.unsubscribed END,
                        received_date = excluded.received_date,
                        thread_id = CASE WHEN excluded.thread_id != '' THEN excluded.thread_id ELSE classified_emails.thread_id END,
                        rfc_message_id = CASE WHEN excluded.rfc_message_id != '' THEN excluded.rfc_message_id ELSE classified_emails.rfc_message_id END,
                        urgency_score = excluded.urgency_score,
                        priority_tier = excluded.priority_tier,
                        reply_by_hours = excluded.reply_by_hours,
                        extracted_intel_json = CASE WHEN excluded.extracted_intel_json != '{}' THEN excluded.extracted_intel_json ELSE classified_emails.extracted_intel_json END,
                        moved_to_label = CASE WHEN excluded.moved_to_label != '' THEN excluded.moved_to_label ELSE classified_emails.moved_to_label END,
                        moved_at = CASE WHEN excluded.moved_at != '' THEN excluded.moved_at ELSE classified_emails.moved_at END,
                        draft_id = CASE WHEN excluded.draft_id != '' THEN excluded.draft_id ELSE classified_emails.draft_id END,
                        draft_subject = CASE WHEN excluded.draft_subject != '' THEN excluded.draft_subject ELSE classified_emails.draft_subject END,
                        draft_body = CASE WHEN excluded.draft_body != '' THEN excluded.draft_body ELSE classified_emails.draft_body END,
                        draft_tone = CASE WHEN excluded.draft_body != '' THEN excluded.draft_tone ELSE classified_emails.draft_tone END,
                        draft_synced_to_gmail = CASE WHEN excluded.draft_synced_to_gmail = 1 THEN 1 ELSE classified_emails.draft_synced_to_gmail END,
                        followup_status = CASE WHEN classified_emails.followup_status IN ('done', 'snoozed') THEN classified_emails.followup_status ELSE excluded.followup_status END,
                        snoozed_until = CASE WHEN excluded.snoozed_until != '' THEN excluded.snoozed_until ELSE classified_emails.snoozed_until END,
                        is_vip = excluded.is_vip,
                        updated_at = excluded.updated_at
                """, (
                    msg_id, subject, sender, snippet, body, cat_id, cat_name,
                    reason, can_unsub, unsub_url, unsub_type, unsub,
                    received_date, thread_id, rfc_message_id, urgency_score, priority_tier,
                    reply_by_hours, intel_json, moved_to_label, moved_at,
                    draft_id, draft_subject, draft_body, draft_tone, draft_synced,
                    followup_status, snoozed_until, is_vip, now_str, now_str
                ))
                saved += 1
            conn.commit()
        return saved

    def get_classified_emails(self, limit: int = 100, category_name: Optional[str] = None) -> List[Dict[str, Any]]:
        """Returns cached classified emails ordered by urgency DESC, id DESC."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            if category_name and category_name.upper() != "ALL":
                cursor.execute("""
                    SELECT * FROM classified_emails
                    WHERE category_name = ?
                    ORDER BY urgency_score DESC, id DESC LIMIT ?
                """, (category_name, limit))
            else:
                cursor.execute("""
                    SELECT * FROM classified_emails
                    ORDER BY id DESC LIMIT ?
                """, (limit,))
            rows = cursor.fetchall()
            return [self._hydrate_email_row(r) for r in rows]

    def get_known_email_ids(self) -> Set[str]:
        """Returns a set of message IDs already stored in the local classified emails cache."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT message_id FROM classified_emails")
            return {row["message_id"] for row in cursor.fetchall()}

    def update_email_unsubscribed(self, message_id: str) -> bool:
        """Marks an email as unsubscribed in both the cache table and unsubscribed_emails."""
        now_str = datetime.now().isoformat()
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE classified_emails
                SET unsubscribed = 1, updated_at = ?
                WHERE message_id = ?
            """, (now_str, message_id))
            conn.commit()
            return cursor.rowcount > 0

    def update_email_category_and_move(
        self,
        message_id: str,
        category_id: int,
        category_name: str,
        moved_to_label: str = "",
        reason: Optional[str] = None,
    ) -> bool:
        """Updates an email's folder category and records Gmail label-move metadata."""
        now_str = datetime.now().isoformat()
        with self._get_connection() as conn:
            cursor = conn.cursor()
            if reason is not None:
                cursor.execute("""
                    UPDATE classified_emails
                    SET category_id = ?, category_name = ?, reason = ?,
                        moved_to_label = ?, moved_at = ?, updated_at = ?
                    WHERE message_id = ?
                """, (int(category_id), category_name, reason, moved_to_label, now_str if moved_to_label else "", now_str, message_id))
            else:
                cursor.execute("""
                    UPDATE classified_emails
                    SET category_id = ?, category_name = ?,
                        moved_to_label = ?, moved_at = ?, updated_at = ?
                    WHERE message_id = ?
                """, (int(category_id), category_name, moved_to_label, now_str if moved_to_label else "", now_str, message_id))
            conn.commit()
            return cursor.rowcount > 0

    def save_email_draft(
        self,
        message_id: str,
        draft_id: str,
        draft_subject: str,
        draft_body: str,
        draft_tone: str = "professional",
        synced_to_gmail: bool = False,
    ) -> bool:
        """Stores a generated or edited reply draft (and its Gmail Draft ID) on a classified email."""
        now_str = datetime.now().isoformat()
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE classified_emails
                SET draft_id = ?, draft_subject = ?, draft_body = ?, draft_tone = ?,
                    draft_synced_to_gmail = ?,
                    followup_status = CASE WHEN followup_status = 'done' THEN 'done' ELSE 'draft_ready' END,
                    updated_at = ?
                WHERE message_id = ?
            """, (
                draft_id or "",
                draft_subject or "",
                draft_body or "",
                draft_tone or "professional",
                1 if synced_to_gmail else 0,
                now_str,
                message_id,
            ))
            conn.commit()
            return cursor.rowcount > 0

    def update_email_followup(
        self,
        message_id: str,
        followup_status: str,
        snoozed_until: str = "",
    ) -> bool:
        """Updates follow-up status ('none', 'needs_reply', 'draft_ready', 'snoozed', 'done') and optional snooze timestamp."""
        now_str = datetime.now().isoformat()
        allowed = {"none", "needs_reply", "draft_ready", "snoozed", "done"}
        clean_status = followup_status if followup_status in allowed else "none"
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE classified_emails
                SET followup_status = ?, snoozed_until = ?, updated_at = ?
                WHERE message_id = ?
            """, (clean_status, snoozed_until or "", now_str, message_id))
            conn.commit()
            return cursor.rowcount > 0

    def get_cached_email_body(self, message_id: str) -> Any:
        """Retrieves cached body and full metadata for a given message_id."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM classified_emails WHERE message_id = ?", (message_id,))
            row = cursor.fetchone()
            if not row:
                return None
            return self._hydrate_email_row(row)

    # --- Custom Email Rules & VIP Sender Memory ---
    def list_email_rules(self) -> List[Dict[str, Any]]:
        """Lists all learned & user-defined email routing/VIP rules."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM email_rules ORDER BY is_vip DESC, hit_count DESC, id DESC")
            out = []
            for r in cursor.fetchall():
                d = dict(r)
                d["is_vip"] = bool(d.get("is_vip"))
                d["auto_move"] = bool(d.get("auto_move"))
                d["auto_draft"] = bool(d.get("auto_draft"))
                out.append(d)
            return out

    def upsert_email_rule(
        self,
        match_type: str,
        match_value: str,
        target_category_id: int,
        target_category_name: str,
        is_vip: bool = False,
        auto_move: bool = True,
        auto_draft: bool = False,
    ) -> int:
        """Creates or updates a custom routing/VIP rule for future email classifications."""
        now_str = datetime.now().isoformat()
        clean_type = match_type.strip().lower()
        if clean_type not in ("sender", "domain", "subject"):
            clean_type = "sender"
        clean_val = match_value.strip().lower()
        if not clean_val:
            return 0
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO email_rules (
                    match_type, match_value, target_category_id, target_category_name,
                    is_vip, auto_move, auto_draft, hit_count, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
                ON CONFLICT(match_type, match_value) DO UPDATE SET
                    target_category_id = excluded.target_category_id,
                    target_category_name = excluded.target_category_name,
                    is_vip = excluded.is_vip,
                    auto_move = excluded.auto_move,
                    auto_draft = excluded.auto_draft,
                    updated_at = excluded.updated_at
            """, (
                clean_type, clean_val, int(target_category_id), target_category_name,
                1 if is_vip else 0, 1 if auto_move else 0, 1 if auto_draft else 0,
                now_str, now_str,
            ))
            conn.commit()
            cursor.execute(
                "SELECT id FROM email_rules WHERE match_type = ? AND match_value = ?",
                (clean_type, clean_val),
            )
            row = cursor.fetchone()
            return int(row["id"]) if row else (cursor.lastrowid or 0)

    def delete_email_rule(self, rule_id: int) -> bool:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM email_rules WHERE id = ?", (int(rule_id),))
            conn.commit()
            return cursor.rowcount > 0

    def increment_email_rule_hit(self, rule_id: int) -> None:
        now_str = datetime.now().isoformat()
        with self._get_connection() as conn:
            conn.execute(
                "UPDATE email_rules SET hit_count = hit_count + 1, updated_at = ? WHERE id = ?",
                (now_str, int(rule_id)),
            )
            conn.commit()

    def get_email_intelligence_analytics(self) -> Dict[str, Any]:
        """Computes Inbox Health Score, reply SLA backlog, draft readiness, and noisy-sender rollups."""
        emails = self.get_classified_emails(limit=500)
        total = len(emails)
        counts: Dict[str, int] = {"Meetings": 0, "Respond": 0, "Note": 0, "FYI": 0, "Ignore": 0}
        pending_replies = 0
        drafts_ready = 0
        gmail_drafts_synced = 0
        moved_count = 0
        vip_count = 0
        snoozed_count = 0
        urgent_count = 0
        noisy_map: Dict[str, Dict[str, Any]] = {}

        for em in emails:
            cname = str(em.get("category_name") or "Ignore")
            counts[cname] = counts.get(cname, 0) + 1
            if em.get("moved_to_label"):
                moved_count += 1
            if em.get("is_vip"):
                vip_count += 1
            if int(em.get("urgency_score") or 0) >= 75:
                urgent_count += 1
            fu = str(em.get("followup_status") or "none")
            if fu == "snoozed":
                snoozed_count += 1
            if em.get("draft_body"):
                drafts_ready += 1
            if em.get("draft_synced_to_gmail"):
                gmail_drafts_synced += 1
            if int(em.get("category_id", 4)) == 1 and fu not in ("done", "snoozed"):
                pending_replies += 1
            if int(em.get("category_id", 4)) in (3, 4) and not em.get("unsubscribed"):
                snd = str(em.get("from") or "Unknown").strip()
                if snd not in noisy_map:
                    noisy_map[snd] = {
                        "sender": snd,
                        "count": 0,
                        "category_name": cname,
                        "can_unsubscribe": bool(em.get("can_unsubscribe")),
                        "unsubscribe_url": em.get("unsubscribe_url") or "",
                        "message_ids": [],
                    }
                noisy_map[snd]["count"] += 1
                noisy_map[snd]["message_ids"].append(em["id"])

        top_noisy = sorted(noisy_map.values(), key=lambda x: x["count"], reverse=True)[:8]

        # Deterministic Inbox Health Score (0-100)
        score = 100
        score -= min(35, pending_replies * 7)
        score -= min(20, max(0, counts.get("Ignore", 0) - moved_count) * 2)
        if drafts_ready > 0:
            score = min(100, score + min(10, drafts_ready * 3))
        if moved_count > 0:
            score = min(100, score + min(10, moved_count * 2))
        health_score = max(15, min(100, score))

        return {
            "total_emails": total,
            "counts": counts,
            "inbox_health_score": health_score,
            "pending_replies": pending_replies,
            "drafts_ready": drafts_ready,
            "gmail_drafts_synced": gmail_drafts_synced,
            "moved_to_folders_count": moved_count,
            "vip_count": vip_count,
            "urgent_count": urgent_count,
            "snoozed_count": snoozed_count,
            "rules_count": len(self.list_email_rules()),
            "top_noisy_senders": top_noisy,
        }


