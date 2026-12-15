"""Unit tests for fleet.core.briefing."""
import tempfile
from pathlib import Path
from unittest.mock import patch
from datetime import datetime

from fleet.core.briefing import BriefingEngine
from fleet.core.database import FleetDatabase


def test_briefing_engine_scenarios():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        db_path = Path(tmpdir) / "test_db.db"
        db = FleetDatabase(db_path=db_path)
        engine = BriefingEngine(db)

        # Scenario 1: Empty tasks
        with patch("fleet.core.briefing.datetime") as mock_dt:
            mock_dt.now.return_value = datetime(2026, 10, 13, 9, 30)  # Morning
            b = engine.generate_daily_briefing()
            assert b["greeting"] == "Good Morning"
            assert "board is clear" in b["headline"]
            assert b["summary_stats"]["total_tasks"] == 0

        # Scenario 2: Afternoon with non-P1 tasks
        db.add_task("Clean desk", description="Tidy up home office desk", priority="P2")
        db.add_task("Buy groceries", description="Weekly grocery shopping run", priority="P3")
        with patch("fleet.core.briefing.datetime") as mock_dt:
            mock_dt.now.return_value = datetime(2026, 10, 13, 14, 15)  # Afternoon
            b = engine.generate_daily_briefing()
            assert b["greeting"] == "Good Afternoon"
            assert "2 open tasks" in b["headline"]
            assert len(b["top_focus"]) == 2

        # Scenario 3: Evening with multiple P1 tasks
        db.add_task("Submit Tax Return", description="File annual tax return", priority="P1")
        db.add_task("Urgent Security Patch", description="Apply critical security patch", priority="P1")
        with patch("fleet.core.briefing.datetime") as mock_dt:
            mock_dt.now.return_value = datetime(2026, 10, 13, 21, 0)  # Evening
            b = engine.generate_daily_briefing()
            assert b["greeting"] == "Good Evening"
            assert "2 high-priority goals" in b["headline"]
            assert len(b["top_focus"]) == 3
            assert b["top_focus"][0]["priority"] == "P1"
            assert "Submit Tax Return" in b["briefing_markdown"]
            assert "upcoming_meetings" in b

        # Scenario 4: Exception during meeting fetch falls back safely
        with patch("fleet.integrations.gmail_client.gmail_manager.sync_and_classify", side_effect=RuntimeError("Offline")):
            b_fallback = engine.generate_daily_briefing()
            assert b_fallback["upcoming_meetings"] == []


def test_extract_meeting_agenda():
    from fleet.core.briefing import extract_meeting_agenda

    # 1. Google Meet & Roadmap sync
    m1 = extract_meeting_agenda(
        "Invitation: Product Roadmap Sync @ Thu Oct 15, 2026 10am",
        snippet="Join via Google Meet: meet.google.com/abc-xyz",
        sender="pm@company.com"
    )
    assert m1["platform"] == "Google Meet"
    assert "Roadmap Sync" in m1["title"]
    assert any("roadmap milestones" in p.lower() for p in m1["prep_notes"])

    # 2. Zoom & Client proposal
    m2 = extract_meeting_agenda(
        "Client Proposal Review and Pitch",
        snippet="Zoom link: zoom.us/j/12345",
        sender="sales@client.com"
    )
    assert m2["platform"] == "Zoom"
    assert any("proposal draft" in p.lower() for p in m2["prep_notes"])

    # 3. Microsoft Teams & 1:1
    m3 = extract_meeting_agenda(
        "Intro 1:1 Call with Sarah",
        snippet="Join Microsoft Teams Meeting teams.microsoft.com",
        sender="sarah@corp.com"
    )
    assert m3["platform"] == "Microsoft Teams"
    assert any("discussion topics" in p.lower() for p in m3["prep_notes"])

    # 4. Calendly & General
    m4 = extract_meeting_agenda(
        "Casual catch up",
        snippet="Scheduled via calendly.com",
        sender="contact@external.org"
    )
    assert m4["platform"] == "Calendly"
    assert any("deliverables" in p.lower() for p in m4["prep_notes"])


def test_briefing_meeting_agenda_actions_and_filtering():
    """Verify Calendar Agenda & Meeting Prep includes message_id/join_url, excludes ignored/done/snoozed, and renders action buttons."""
    from datetime import timedelta
    from fleet.core.briefing import extract_meeting_agenda

    # 1. Join URL extraction + message_id preservation
    m = extract_meeting_agenda(
        "Invitation: Architecture Sync",
        snippet="Join at https://meet.google.com/abc-defg-hij",
        sender="lead@corp.com",
        message_id="msg_meet_42",
    )
    assert m["message_id"] == "msg_meet_42"
    assert m["join_url"] == "https://meet.google.com/abc-defg-hij"

    # 2. Briefing filters out ignored (cat != 0), done, and future-snoozed meeting items
    future_snooze = (datetime.now() + timedelta(hours=3)).isoformat()
    sample_payload = {
        "classified_sample": [
            {"id": "m_active", "subject": "Active Roadmap Sync", "snippet": "https://meet.google.com/aaa-bbbb-ccc", "from": "pm@co.com", "category_id": 0, "followup_status": "none"},
            {"id": "m_done", "subject": "Already Attended Sync", "snippet": "", "from": "pm@co.com", "category_id": 0, "followup_status": "done"},
            {"id": "m_snoozed", "subject": "Snoozed Workshop", "snippet": "", "from": "ev@co.com", "category_id": 0, "followup_status": "snoozed", "snoozed_until": future_snooze},
            {"id": "m_ignored", "subject": "e-Voting Notice", "snippet": "", "from": "evote@co.com", "category_id": 4, "followup_status": "none"},
        ]
    }
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        db = FleetDatabase(db_path=Path(tmpdir) / "test_meet_filter.db")
        engine = BriefingEngine(db)
        with patch("fleet.integrations.gmail_client.gmail_manager.sync_and_classify", return_value=sample_payload):
            b = engine.generate_daily_briefing(use_cache=False)
            ids = [item["message_id"] for item in b["upcoming_meetings"]]
            assert ids == ["m_active"]
            assert b["upcoming_meetings"][0]["join_url"] == "https://meet.google.com/aaa-bbbb-ccc"

    # 3. Frontend briefing.js exposes Ignore + Done + Snooze + Add Prep Task + Draft RSVP + Join Meeting
    root_dir = Path(__file__).resolve().parent.parent
    briefing_js = (root_dir / "fleet" / "web" / "static" / "js" / "briefing.js").read_text(encoding="utf-8")
    for sym in (
        "function handleMeetingAgendaAction(",
        "function createMeetingPrepTask(",
        "function draftMeetingRsvp(",
        "🚫 Ignore",
        "✅ Done",
        "⏰ Snooze 4h",
        "➕ Add Prep Task",
        "Draft RSVP",
        "🎥 Join Meeting",
    ):
        assert sym in briefing_js, f"Missing {sym} in briefing.js"


