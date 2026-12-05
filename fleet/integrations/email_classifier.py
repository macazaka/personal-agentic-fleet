"""
Deterministic Zero-Token Email Classifier for Personal Agentic Fleet.
Classifies emails into 5 folders:
  0) Meetings
  1) Respond
  2) Note
  3) FYI
  4) Ignore

Strictly enforces Fleet Governance & Zero-Token Mandate:
  - 100% Pure Deterministic Logic & Regex Heuristics (0 Tokens / $0.00).
  - Tokens are strictly reserved for code enhancement tasks only.
  - Email intelligence guarantees 0 token consumption on every refresh.
"""

import email.utils
import re
from typing import Any, Dict, List, Optional, Tuple

CATEGORIES = {
    0: "Meetings",
    1: "Respond",
    2: "Note",
    3: "FYI",
    4: "Ignore"
}

CATEGORY_NAME_TO_ID = {name.lower(): cid for cid, name in CATEGORIES.items()}

CATEGORY_LABEL_MAP = {
    0: "Fleet/0-Meetings",
    1: "Fleet/1-Respond",
    2: "Fleet/2-Note",
    3: "Fleet/3-FYI",
    4: "Fleet/4-Ignore"
}

TOP_LEVEL_LABEL_MAP = {
    0: "Meetings",
    1: "Respond",
    2: "Note",
    3: "FYI",
    4: "Ignore"
}


def get_label_map(label_style: str = "fleet_nested") -> Dict[int, str]:
    """Returns Gmail folder label names ('fleet_nested' = Fleet/0-Meetings.. or 'top_level' = Meetings..)."""
    if str(label_style or "").strip().lower() in ("top_level", "flat", "simple", "plain"):
        return dict(TOP_LEVEL_LABEL_MAP)
    return dict(CATEGORY_LABEL_MAP)


def parse_sender_identity(raw_from: str) -> Tuple[str, str]:
    """Extracts (display_name, email_address) from an RFC 2822 From header."""
    name, addr = email.utils.parseaddr(str(raw_from or ""))
    addr_clean = addr.strip().lower()
    name_clean = name.strip().strip('"').strip("'")
    if not name_clean and addr_clean and "@" in addr_clean:
        local_part = addr_clean.split("@", 1)[0]
        parts = [p.capitalize() for p in re.split(r"[._\-+]+", local_part) if p]
        name_clean = " ".join(parts[:2]) or "there"
    return (name_clean or "there"), addr_clean


def extract_email_intelligence(email_meta: Dict[str, Any]) -> Dict[str, Any]:
    """
    Deterministic Tier 0 structured extractor ($0.00 / 0 Tokens):
    Extracts meeting join URLs, deadlines/dates, monetary amounts, invoice/order IDs,
    and actionable questions from email subject, snippet, and body.
    """
    subject = str(email_meta.get("subject") or "")
    snippet = str(email_meta.get("snippet") or "")
    body = str(email_meta.get("body") or snippet)
    combined = f"{subject}\n{body}"

    # 1. Meeting join links (Google Meet, Zoom, MS Teams, Webex, Calendly)
    meeting_links: List[str] = []
    for m in re.findall(
        r"https?://(?:meet\.google\.com|[\w.-]*zoom\.us|teams\.microsoft\.com|[\w.-]*webex\.com|calendly\.com)/[^\s<>'\"\)\]]+",
        combined,
        flags=re.IGNORECASE,
    ):
        clean_url = m.rstrip(".,;:)")
        if clean_url.lower().startswith("https://") and clean_url not in meeting_links:
            meeting_links.append(clean_url)
    # Also catch bare meet.google.com/xxx-xxxx-xxx references
    if not meeting_links:
        for bare in re.findall(r"\b(meet\.google\.com/[a-z0-9\-]+)\b", combined, flags=re.IGNORECASE):
            url = f"https://{bare}"
            if url not in meeting_links:
                meeting_links.append(url)

    # 2. Deadlines & timing cues
    deadlines: List[str] = []
    deadline_patterns = [
        r"\b(?:by|before|due(?:\s+date)?|deadline:?|eod|end of day)\s+[A-Za-z0-9,:\s/\-]{2,32}",
        r"\b(?:today|tomorrow|this\s+(?:friday|monday|tuesday|wednesday|thursday|weekend))\s+(?:by|at)\s+\d{1,2}(?::\d{2})?\s*(?:am|pm|ist|utc|est|pst)?\b",
        r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{1,2}(?:,?\s+\d{4})?\b",
    ]
    for pat in deadline_patterns:
        for match in re.findall(pat, combined, flags=re.IGNORECASE):
            cleaned = re.sub(r"\s+", " ", str(match)).strip(" .,;:-")
            if 3 <= len(cleaned) <= 48 and cleaned.lower() not in {d.lower() for d in deadlines}:
                deadlines.append(cleaned)
            if len(deadlines) >= 3:
                break
        if len(deadlines) >= 3:
            break

    # 3. Monetary amounts (INR ₹ / Rs., USD $, EUR €, GBP £)
    amounts: List[str] = []
    for amt in re.findall(
        r"(?:₹|Rs\.?\s*|INR\s*|\$|USD\s*|€|£)\s*\d[\d,]*(?:\.\d{1,2})?(?:\s*(?:Lakhs?|Cr|Crores?|K))?",
        combined,
        flags=re.IGNORECASE,
    ):
        cleaned = re.sub(r"\s+", " ", amt).strip()
        if cleaned and cleaned not in amounts:
            amounts.append(cleaned)
        if len(amounts) >= 3:
            break

    # 4. Invoice / Order / Reference IDs
    reference_ids: List[str] = []
    for ref in re.findall(
        r"\b(?:INV-[A-Z0-9\-]{4,24}|Order\s*#[A-Z0-9\-]{4,24}|#[0-9]{3,}-[0-9A-Z\-]{3,20})\b",
        combined,
        flags=re.IGNORECASE,
    ):
        cleaned = ref.strip()
        if cleaned and cleaned not in reference_ids:
            reference_ids.append(cleaned)
        if len(reference_ids) >= 3:
            break

    # 5. Questions & key bullet points needing response
    questions: List[str] = []
    bullet_points: List[str] = []
    for line in body.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith(("- ", "• ", "* ")) and 4 <= len(s) <= 140:
            bp = s.lstrip("-•* ").strip()
            if bp and bp not in bullet_points and len(bullet_points) < 4:
                bullet_points.append(bp)
        elif ("?" in s or re.search(r"\b(?:can you|could you|please\s+(?:share|confirm|review|send|let me know|approve|sign))\b", s, re.IGNORECASE)) and len(s) <= 180:
            if s not in questions and len(questions) < 3:
                questions.append(s)

    return {
        "meeting_links": meeting_links[:2],
        "deadlines": deadlines[:3],
        "amounts": amounts[:3],
        "reference_ids": reference_ids[:3],
        "questions": questions[:3],
        "bullet_points": bullet_points[:4],
    }


def score_email_urgency(
    email_meta: Dict[str, Any],
    category_id: int,
    is_vip: bool = False,
    intel: Optional[Dict[str, Any]] = None,
) -> Tuple[int, str, int]:
    """
    Computes deterministic (urgency_score 0..100, priority_tier, reply_by_hours).
    """
    subject = str(email_meta.get("subject") or "").lower()
    snippet = str(email_meta.get("snippet") or "").lower()
    body = str(email_meta.get("body") or snippet).lower()
    text = f"{subject} {body[:600]}"
    intel_data = intel if isinstance(intel, dict) else {}

    base_by_cat = {0: 72, 1: 68, 2: 45, 3: 25, 4: 10}
    score = base_by_cat.get(int(category_id), 25)

    if is_vip:
        score += 20
    if email_meta.get("is_direct_to"):
        score += 8
    if re.search(r"\b(urgent|asap|immediately|critical|overdue|action required|final notice|escalation|blocker)\b", text):
        score += 18
    if re.search(r"\b(today|eod|end of day|by \d{1,2}(?::\d{2})?\s*(?:am|pm)|within \d+ hours?)\b", text):
        score += 14
    if re.search(r"\b(sign-?off|approval|confirm|rsvp|deadline)\b", text):
        score += 8
    if intel_data.get("questions"):
        score += min(10, len(intel_data["questions"]) * 4)
    if intel_data.get("meeting_links") and int(category_id) == 0:
        score += 6
    if email_meta.get("can_unsubscribe") and int(category_id) in (3, 4):
        score -= 8

    score = max(5, min(100, int(score)))
    if score >= 85:
        tier = "Critical"
        reply_by_hours = 4 if category_id in (0, 1) else 12
    elif score >= 68:
        tier = "High"
        reply_by_hours = 12 if category_id in (0, 1) else 24
    elif score >= 40:
        tier = "Normal"
        reply_by_hours = 24 if category_id in (0, 1) else 72
    else:
        tier = "Low"
        reply_by_hours = 0

    return score, tier, reply_by_hours


def generate_reply_draft(
    email_meta: Dict[str, Any],
    tone: str = "professional",
    sender_signature: str = "",
) -> Dict[str, Any]:
    """
    Deterministic Tier 0 Context-Aware Reply Draft Generator ($0.00 / 0 Tokens).
    Builds a crisp, ready-to-send reply referencing the sender's first name,
    detected questions/bullet points, and deadline cues for Gmail Drafts storage.
    """
    subject = str(email_meta.get("subject") or "(No Subject)").strip()
    reply_subject = subject if subject.lower().startswith("re:") else f"Re: {subject}"
    raw_from = str(email_meta.get("from") or email_meta.get("sender") or "")
    recipient_name, recipient_email = parse_sender_identity(raw_from)
    first_name = recipient_name.split()[0] if recipient_name and recipient_name != "there" else "there"

    intel = email_meta.get("extracted_intel")
    if not isinstance(intel, dict) or not intel:
        intel = extract_email_intelligence(email_meta)

    clean_tone = str(tone or "professional").strip().lower()
    if clean_tone not in ("professional", "concise", "friendly"):
        clean_tone = "professional"

    bullets = intel.get("bullet_points") or []
    deadlines = intel.get("deadlines") or []
    questions = intel.get("questions") or []
    text_low = f"{subject} {email_meta.get('body') or email_meta.get('snippet') or ''}".lower()

    # Greeting & sign-off by tone
    if clean_tone == "concise":
        greeting = f"Hi {first_name},"
        closing = "Best,"
    elif clean_tone == "friendly":
        greeting = f"Hi {first_name},"
        closing = "Warm regards,"
    else:
        greeting = f"Hi {first_name},"
        closing = "Best regards,"

    # Tailored body opening based on intent
    if any(k in text_low for k in ("review", "proposal", "draft", "deck", "feedback", "sign-off")):
        lead = (
            f"Thanks for sharing this. I've received the materials regarding \"{subject}\" and am reviewing them now."
            if clean_tone != "concise"
            else f"Received — reviewing \"{subject}\" now."
        )
    elif any(k in text_low for k in ("schedule", "availability", "meet", "call", "time")):
        lead = (
            f"Thanks for reaching out about \"{subject}\". I'd be glad to connect — please share a couple of slots that work best for you, or send over a calendar invite."
            if clean_tone != "concise"
            else "Sounds good — please share 2-3 time slots that work on your end."
        )
    elif any(k in text_low for k in ("approve", "approval", "confirm", "confirmation")):
        lead = (
            f"Thank you for sending over \"{subject}\". I am checking the details and will confirm shortly."
            if clean_tone != "concise"
            else f"Got it — reviewing \"{subject}\" and will confirm shortly."
        )
    else:
        lead = (
            f"Thanks for your note regarding \"{subject}\". I've reviewed your message and wanted to follow up."
            if clean_tone != "concise"
            else f"Thanks for reaching out regarding \"{subject}\"."
        )

    lines: List[str] = [greeting, "", lead]

    if bullets and clean_tone != "concise":
        lines.append("")
        lines.append("On the key items you noted:")
        for bp in bullets[:3]:
            lines.append(f"- {bp}: [Add your decision / feedback here]")
    elif questions and clean_tone != "concise":
        lines.append("")
        lines.append(f"Regarding your question (\"{questions[0][:120]}\"): [Add response here]")

    if deadlines:
        lines.append("")
        lines.append(f"I've noted the timeline ({deadlines[0]}) and will make sure to get back to you before then.")

    lines.append("")
    lines.append(closing)
    if sender_signature.strip():
        lines.append(sender_signature.strip())

    return {
        "draft_subject": reply_subject,
        "draft_body": "\n".join(lines),
        "draft_tone": clean_tone,
        "recipient_email": recipient_email,
        "recipient_name": recipient_name,
    }


# --- Tier 0: Deterministic Patterns (0 Tokens) ---

# 0) Meetings Patterns
MEETING_SENDERS = [
    r"calendar-notification@google\.com",
    r"no-reply@zoom\.us",
    r"scheduling@calendly\.com",
    r"invitations@linkedin\.com"
]
MEETING_SUBJECTS = [
    r"\binvitation\b", r"\bupdated invitation\b", r"\baccepted\b", r"\bdeclined\b",
    r"\btentative\b", r"\bcanceled event\b", r"\bmeeting\b", r"\bzoom meeting\b",
    r"\bgoogle meet\b", r"\brsvp\b", r"\bschedule a time\b"
]

# 2) Note Patterns (Receipts, Invoices, Financials, Bookings, Tickets)
NOTE_SUBJECTS = [
    r"\breceipt\b", r"\border confirmation\b", r"\binvoice\b", r"\be-?ticket\b",
    r"\bboarding pass\b", r"\bbooking confirmation\b", r"\bflight confirmation\b",
    r"\bhotel reservation\b", r"\bstatement\b", r"\bpayment confirmation\b",
    r"\bshipped\b", r"\btracking number\b", r"\btax document\b", r"\bw-2\b",
    r"\bsecurity alert\b", r"\bverification code\b", r"\bone-time passcode\b", r"\botp\b"
]
NOTE_SENDERS = [
    r"@amazon\.", r"@apple\.com", r"@uber\.com", r"@swiggy\.in", r"@zomato\.com",
    r"@chase\.com", r"@bankofamerica\.com", r"@paypal\.com", r"@stripe\.com"
]

# 4) Ignore Patterns (Promotions, Cold Marketing, Social Media)
IGNORE_SENDERS = [
    r"@marketing\.", r"@promo\.", r"@newsletter\.", r"@e\.", r"@em\.", r"@mail\.",
    r"deals@", r"offers@", r"promotions@", r"marketing@", r"updates@linkedin\.com"
]
IGNORE_SUBJECTS = [
    r"\bdiscount\b", r"\b%\s*off\b", r"\bsale\b", r"\bfree shipping\b",
    r"\bdeal of the day\b", r"\blimited time offer\b", r"\bexclusive invite to shop\b",
    r"\bdon't miss out\b", r"\bblack friday\b", r"\bcyber monday\b", r"\bcoupon\b"
]

# 3) FYI Patterns (Newsletters, Product Updates, Status Reports)
FYI_SUBJECTS = [
    r"\bweekly digest\b", r"\bnewsletter\b", r"\bmonthly recap\b", r"\broundup\b",
    r"\brelease notes\b", r"\bproduct update\b", r"\bchangelog\b", r"\bcommunity digest\b"
]


def classify_deterministic(email_meta: Dict[str, Any]) -> Any:
    """
    Tier 0: Pure regex & header evaluation (0 tokens).
    Returns (category_id, reason) if confident, or None if ambiguous.
    """
    subject = email_meta.get("subject", "").lower()
    sender = email_meta.get("from", "").lower()
    snippet = email_meta.get("snippet", "").lower()
    mime_type = email_meta.get("mime_type", "").lower()
    has_calendar = email_meta.get("has_calendar_part", False)

    # 1. Check Meetings (Priority 1)
    if has_calendar or "text/calendar" in mime_type:
        return 0, "Calendar MIME/Attachment detected"
    for pattern in MEETING_SENDERS:
        if re.search(pattern, sender):
            return 0, f"Meeting sender pattern: {pattern}"
    for pattern in MEETING_SUBJECTS:
        if re.search(pattern, subject):
            return 0, f"Meeting subject pattern: {pattern}"

    # 2. Check Note (Receipts / Financials / Bookings)
    for pattern in NOTE_SUBJECTS:
        if re.search(pattern, subject):
            return 2, f"Note subject pattern: {pattern}"
    for pattern in NOTE_SENDERS:
        if re.search(pattern, sender):
            # If from financial/commerce and mentions order/charge/thank you
            if any(k in subject or k in snippet for k in ["order", "payment", "your", "charge", "thank you", "delivery"]):
                return 2, f"Commerce sender notification: {pattern}"

    # 3. Check Ignore (Promotions / Sales / Marketing)
    for pattern in IGNORE_SUBJECTS:
        if re.search(pattern, subject):
            return 4, f"Promotional subject pattern: {pattern}"
    for pattern in IGNORE_SENDERS:
        if re.search(pattern, sender):
            return 4, f"Marketing sender pattern: {pattern}"

    # 4. Check FYI (Newsletters / Company Digests)
    for pattern in FYI_SUBJECTS:
        if re.search(pattern, subject):
            return 3, f"Digest/Newsletter pattern: {pattern}"

    # 5. Check Respond Heuristics (Direct inquiries)
    # Direct 1-on-1 recipient without mailing list headers + interrogative phrasing
    is_direct = email_meta.get("is_direct_to", False)
    has_question = "?" in subject or any(q in snippet for q in ["can you", "could you", "please let me know", "thoughts?", "when are you"])
    if is_direct and has_question and not re.search(r"\bno-?reply\b", sender):
        return 1, "Direct personal email with inquiry"

    return None


def match_custom_rules_and_vip(
    email_meta: Dict[str, Any],
    custom_rules: Optional[List[Dict[str, Any]]] = None,
    vip_senders: Optional[List[str]] = None,
) -> Tuple[Optional[Tuple[int, str, Optional[int]]], bool]:
    """
    Evaluates learned custom rules and configured VIP senders against an email.
    Returns ((cat_id, reason, rule_id) or None, is_vip).
    """
    raw_from = str(email_meta.get("from") or email_meta.get("sender") or "")
    _, sender_addr = parse_sender_identity(raw_from)
    sender_low = raw_from.lower()
    domain = sender_addr.split("@", 1)[1] if "@" in sender_addr else ""
    subject_low = str(email_meta.get("subject") or "").lower()

    is_vip = False
    for vip in (vip_senders or []):
        v = str(vip or "").strip().lower()
        if not v:
            continue
        if v == sender_addr or (domain and (v == domain or domain.endswith("." + v))) or v in sender_low:
            is_vip = True
            break

    matched_rule: Optional[Tuple[int, str, Optional[int]]] = None
    for rule in (custom_rules or []):
        mtype = str(rule.get("match_type") or "sender").strip().lower()
        mval = str(rule.get("match_value") or "").strip().lower()
        if not mval:
            continue
        hit = False
        if mtype == "sender" and (mval == sender_addr or mval in sender_low):
            hit = True
        elif mtype == "domain" and domain and (domain == mval or domain.endswith("." + mval)):
            hit = True
        elif mtype == "subject" and mval in subject_low:
            hit = True
        if hit:
            if rule.get("is_vip"):
                is_vip = True
            if matched_rule is None:
                cid = int(rule.get("target_category_id", 3))
                if cid in CATEGORIES:
                    rid = int(rule["id"]) if rule.get("id") is not None else None
                    matched_rule = (cid, f"Learned Rule ({mtype}: {mval})", rid)

    return matched_rule, is_vip


class EmailClassifier:
    """
    100% Deterministic Tier 0 Email Classifier (0 Tokens / $0.00).
    Resolves all classifications via learned rules, VIP priority, deterministic rule sets,
    and semantic heuristics.
    """
    def __init__(self):
        pass

    def classify_single(
        self,
        email_meta: Dict[str, Any],
        custom_rules: Optional[List[Dict[str, Any]]] = None,
        vip_senders: Optional[List[str]] = None,
    ) -> Tuple[int, str]:
        """Classify a single email deterministically with 0 tokens spent."""
        matched_rule, is_vip = match_custom_rules_and_vip(
            email_meta,
            custom_rules=custom_rules,
            vip_senders=vip_senders,
        )
        if matched_rule is not None:
            return matched_rule[0], matched_rule[1]

        # Tier 0 Deterministic exact regex/header pattern matching
        deterministic = classify_deterministic(email_meta)
        if deterministic is not None:
            cat_id, reason = deterministic
            if is_vip and cat_id in (3, 4):
                return 1, f"VIP Sender Priority Override ({reason})"
            return cat_id, reason

        # Tier 0 Deterministic Semantic Heuristics (0 Tokens)
        subject = email_meta.get("subject", "").lower()
        sender = email_meta.get("from", "").lower()
        snippet = email_meta.get("snippet", "").lower()
        is_bulk = bool(email_meta.get("is_bulk_list", False))

        if is_vip and not is_bulk:
            return 1, "VIP Sender Priority (Respond)"
        if (not is_bulk) and ("?" in subject or "?" in snippet or "please" in snippet):
            return 1, "Deterministic Heuristic: Inferred action request (Respond)"
        elif any(w in subject for w in ["update", "announcement", "info", "notice"]):
            return 3, "Deterministic Heuristic: Inferred informational (FYI)"
        elif any(w in sender for w in ["noreply", "no-reply", "notification", "system"]):
            return 3, "Deterministic Heuristic: Inferred automated notification (FYI)"
        else:
            # Default safest category is FYI so nothing is lost
            return 3, "Deterministic Heuristic: General inbox default (FYI)"

    def classify_batch(
        self,
        emails: List[Dict[str, Any]],
        custom_rules: Optional[List[Dict[str, Any]]] = None,
        vip_senders: Optional[List[str]] = None,
        label_style: str = "fleet_nested",
    ) -> List[Dict[str, Any]]:
        """Classify a list of emails with category, urgency score, VIP flag, and extracted intelligence."""
        label_map = get_label_map(label_style)
        results = []
        for em in emails:
            matched_rule, is_vip = match_custom_rules_and_vip(
                em,
                custom_rules=custom_rules,
                vip_senders=vip_senders,
            )
            cat_id, reason = self.classify_single(
                em,
                custom_rules=custom_rules,
                vip_senders=vip_senders,
            )
            intel = extract_email_intelligence(em)
            urgency_score, priority_tier, reply_by_hours = score_email_urgency(
                em,
                category_id=cat_id,
                is_vip=is_vip,
                intel=intel,
            )
            results.append({
                "id": em.get("id"),
                "thread_id": str(em.get("thread_id") or ""),
                "rfc_message_id": str(em.get("rfc_message_id") or ""),
                "subject": em.get("subject", "(No Subject)"),
                "from": em.get("from", ""),
                "snippet": em.get("snippet", ""),
                "body": em.get("body") or em.get("snippet", ""),
                "category_id": cat_id,
                "category_name": CATEGORIES[cat_id],
                "label": label_map.get(cat_id, CATEGORY_LABEL_MAP[cat_id]),
                "reason": reason,
                "matched_rule_id": matched_rule[2] if matched_rule else None,
                "is_vip": is_vip,
                "urgency_score": urgency_score,
                "priority_tier": priority_tier,
                "reply_by_hours": reply_by_hours,
                "extracted_intel": intel,
                "followup_status": "needs_reply" if cat_id == 1 else "none",
                "can_unsubscribe": bool(em.get("can_unsubscribe", False)),
                "unsubscribe_url": em.get("unsubscribe_url"),
                "unsubscribe_type": em.get("unsubscribe_type", "http"),
                "unsubscribed": bool(em.get("unsubscribed", False)),
                "attachments": em.get("attachments", []),
                "attachment_scans": em.get("attachment_scans", []),
            })
        return results

