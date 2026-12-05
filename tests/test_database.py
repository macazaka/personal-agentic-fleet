"""Unit tests for fleet.core.database."""
import tempfile
from pathlib import Path
from fleet.core.database import FleetDatabase


def test_database_lifecycle():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        db_path = Path(tmpdir) / "test_db.db"
        db = FleetDatabase(db_path=db_path)

        # 1. Task Operations
        task_id = db.add_task(
            title="Deploy release v1.0",
            description="Production deployment",
            priority="P1",
            due_date="2026-10-15",
            assigned_agent="DeployAgent"
        )
        assert task_id == 1

        task2 = db.add_task(title="Low priority item", description="Low priority task details", priority="P3")
        assert task2 == 2

        # Task with empty description for testing require_description filter
        task_empty_desc = db.add_task(title="Empty desc task", description="", priority="P2")

        # List pending tasks with description required by default
        pending = db.list_tasks(status="pending")
        assert len(pending) == 2
        assert pending[0]["id"] == 1  # P1 comes before P3
        assert all(t["id"] != task_empty_desc for t in pending)

        # List all tasks with require_description=False includes empty desc
        raw_pending = db.list_tasks(status="pending", require_description=False)
        assert len(raw_pending) == 3

        # List all tasks (require_description=True by default)
        all_tasks = db.list_tasks()
        assert len(all_tasks) == 2
        db.delete_task(task_empty_desc)

        # Update task status
        ok = db.update_task_status(task_id, "completed")
        assert ok is True
        bad = db.update_task_status(999, "completed")
        assert bad is False

        # Filter completed
        completed = db.list_tasks(status="completed")
        assert len(completed) == 1
        assert completed[0]["id"] == task_id

        # Delete task
        del_ok = db.delete_task(task2)
        assert del_ok is True
        del_bad = db.delete_task(999)
        assert del_bad is False
        assert len(db.list_tasks()) == 1

        # 2. Memory Operations
        db.set_memory("preferences", "theme", "dark")
        db.set_memory("preferences", "theme", "neon_dark")  # Upsert
        val = db.get_memory("theme")
        assert val == "neon_dark"
        assert db.get_memory("non_existent") is None

        mems = db.list_memories(category="preferences")
        assert len(mems) == 1
        assert mems[0]["key"] == "theme"

        all_mems = db.list_memories()
        assert len(all_mems) == 1

        # 3. Activity Logging
        db.log_activity("Tester", "action_1", "Ran test")
        db.log_activity("Tester", "action_2", "Passed test")
        logs = db.get_recent_activities(limit=5)
        assert len(logs) >= 2

        # 4. Notes
        note_id = db.add_note(title="Meeting Notes", content="Discussed roadmap", tags="meeting,q4")
        assert note_id == 1
        notes = db.list_notes(limit=5)
        assert len(notes) == 1
        assert notes[0]["title"] == "Meeting Notes"

        search_res = db.search_notes("roadmap")
        assert len(search_res) == 1
        assert db.search_notes("unrelated_query") == []

        # 5. Routines
        routines = db.list_routines()
        assert len(routines) == 5  # Default seeded
        assert routines[0]["completed_today"] is False

        r_id = routines[0]["id"]
        toggled = db.toggle_routine(r_id)
        assert toggled is True

        routines_after = db.list_routines()
        r_updated = next(r for r in routines_after if r["id"] == r_id)
        assert r_updated["completed_today"] is True

        # Toggle back
        untoggled = db.toggle_routine(r_id)
        assert untoggled is True
        assert db.toggle_routine(999) is False

        # Add new routine
        new_r = db.add_routine("Evening Yoga", "21:00", "wellness")
        assert new_r > 0
        assert len(db.list_routines()) == 6

        # 6. Test Runs Tracking
        assert db.get_latest_test_run() is None
        run_id = db.save_test_run(
            total_tests=50,
            passed_tests=50,
            failed_tests=0,
            pass_pct=100.0,
            coverage_pct=98.5,
            duration_sec=1.1,
            status="PASS",
            details_json='{"status": "PASS"}'
        )
        assert run_id == 1
        latest = db.get_latest_test_run()
        assert latest is not None
        assert latest["pass_pct"] == 100.0
        assert latest["coverage_pct"] == 98.5

        runs_list = db.list_test_runs(limit=5)
        assert len(runs_list) == 1

        # 7. Settings
        assert db.get_setting("custom_key", "default_val") == "default_val"
        db.set_setting("custom_key", "new_val")
        assert db.get_setting("custom_key") == "new_val"
        db.set_setting("custom_key", "updated_val")
        assert db.get_setting("custom_key") == "updated_val"

        # 8. Chat Queue
        assert db.get_queued_chat_messages() == []
        assert db.get_next_queued_chat_message() is None

        q1 = db.enqueue_chat_message(prompt="Analyze this code", images=["img1.png", "img2.png"], model="claude-opus-5-5-medium")
        assert q1 > 0
        q2 = db.enqueue_chat_message(prompt="Second message", images=[], model="gemini-3.8-flash-high")
        assert q2 > q1

        queued = db.get_queued_chat_messages()
        assert len(queued) == 2
        assert queued[0]["id"] == q1
        assert queued[0]["images"] == ["img1.png", "img2.png"]
        assert queued[0]["model"] == "claude-opus-5-5-medium"

        next_msg = db.get_next_queued_chat_message()
        assert next_msg is not None
        assert next_msg["id"] == q1

        # Update status
        up_ok = db.update_chat_queue_status(q1, "processing")
        assert up_ok is True
        assert len(db.get_queued_chat_messages()) == 1

        up_done = db.update_chat_queue_status(q1, "completed")
        assert up_done is True

        # Cancel remaining message
        canc_ok = db.cancel_queued_chat_message(q2)
        assert canc_ok is True
        assert db.cancel_queued_chat_message(999) is False
        assert db.get_queued_chat_messages() == []

        # 9. Feature Backlog Operations
        backlog_items = db.list_feature_backlog_items()
        assert len(backlog_items) == 5  # Pre-seeded default backlog
        stats = db.get_feature_backlog_stats()
        assert stats["total"] == 5

        # Add item
        b_id = db.add_feature_backlog_item(
            title="Export Activity to PDF",
            description="Generate monthly PDF reports of all fleet activity.",
            category="Integration",
            priority="P1",
            status="Planned",
            target_version="v1.4.0"
        )
        assert b_id > 0
        assert len(db.list_feature_backlog_items()) == 6

        # Filters
        p1_items = db.list_feature_backlog_items(category="Integration")
        assert len(p1_items) >= 1

        v14_items = db.list_feature_backlog_items(target_version="v1.4.0")
        assert len(v14_items) >= 1

        planned_items = db.list_feature_backlog_items(status="Planned")
        assert len(planned_items) >= 1

        all_items = db.list_feature_backlog_items(status="ALL", category="ALL", target_version="ALL")
        assert len(all_items) == 6

        # Update item
        up_b = db.update_feature_backlog_item(b_id, status="In Progress", priority="P1")
        assert up_b is True
        up_bad = db.update_feature_backlog_item(b_id, invalid_field="x")
        assert up_bad is False

        # Delete item
        del_b = db.delete_feature_backlog_item(b_id)
        assert del_b is True
        del_b_bad = db.delete_feature_backlog_item(9999)
        assert del_b_bad is False
        assert len(db.list_feature_backlog_items()) == 5

        # 10. Unsubscribed Emails Operations
        assert db.is_email_unsubscribed("msg_unsub_1") is False
        row_id1 = db.record_unsubscribed_email(
            message_id="msg_unsub_1",
            sender="news@deals.com",
            subject="50% Off Everything",
            unsubscribe_url="https://deals.com/unsub?id=123"
        )
        assert row_id1 > 0
        assert db.is_email_unsubscribed("msg_unsub_1") is True

        # Test conflict update
        row_id1_up = db.record_unsubscribed_email(
            message_id="msg_unsub_1",
            sender="news_updated@deals.com",
            subject="Updated deals",
            unsubscribe_url="https://deals.com/unsub?id=999"
        )
        assert db.is_email_unsubscribed("msg_unsub_1") is True

        unsub_list = db.list_unsubscribed_emails()
        assert len(unsub_list) == 1
        assert unsub_list[0]["message_id"] == "msg_unsub_1"
        assert unsub_list[0]["sender"] == "news_updated@deals.com"

        # 11. Token Preservation Vault Operations
        assert db.get_vaulted_prompts() == []
        assert db.get_latest_token_vault_event() is None

        # Enqueue 2 prompts to test vaulting
        q_v1 = db.enqueue_chat_message(prompt="Work to vault 1", model="gemini-3.8-flash-high")
        q_v2 = db.enqueue_chat_message(prompt="Work to vault 2", model="gemini-3.8-flash-high")
        assert len(db.get_queued_chat_messages()) == 2

        # Vault pending prompts
        vaulted_count = db.vault_pending_prompts(
            session_id="test_sess",
            model="gemini-3.8-flash-high",
            tokens_used=1000000,
            token_limit=1000000,
            reason="Exceeded context quota"
        )
        assert vaulted_count == 2
        assert db.get_queued_chat_messages() == []
        vaulted_items = db.get_vaulted_prompts()
        assert len(vaulted_items) == 2
        assert vaulted_items[0]["status"] == "vaulted"

        event = db.get_latest_token_vault_event()
        assert event is not None
        assert event["model"] == "gemini-3.8-flash-high"
        assert event["reason"] == "Exceeded context quota"

        # Resume vaulted prompts with fallback model
        resumed_count = db.resume_vaulted_prompts(fallback_model="gemini-3.8-flash")
        assert resumed_count == 2
        assert db.get_vaulted_prompts() == []
        queued_resumed = db.get_queued_chat_messages()
        assert len(queued_resumed) == 2
        assert queued_resumed[0]["model"] == "gemini-3.8-flash"
        assert queued_resumed[0]["status"] == "queued"

        # Resume vaulted prompts without fallback model (retains current model)
        db.vault_pending_prompts("Quota", "gemini-3.8-flash-high")
        resumed_same_model = db.resume_vaulted_prompts(fallback_model=None)
        assert resumed_same_model >= 1

        # Corrupted JSON branches in token vault & queue
        with db._get_connection() as conn:
            conn.execute("INSERT INTO chat_queue (prompt, model, status, images_json, created_at, updated_at) VALUES ('bad json', 'flash', 'vaulted', 'invalid-json', '2026-10-14', '2026-10-14')")
            conn.execute("INSERT INTO token_preservation_vault (session_id, reason, model, preserved_prompts_json, status, created_at) VALUES ('sess_corrupt', 'test', 'flash', 'invalid-json', 'active', '2026-10-14')")
            conn.commit()
        vaulted_items = db.get_vaulted_prompts()
        assert any(v["images"] == [] for v in vaulted_items)
        latest_event = db.get_latest_token_vault_event()
        assert latest_event is not None
        assert latest_event["preserved_prompts"] == []

        # 12. Parallel queue retrieval (get_next_n_queued_chat_messages)
        next_two = db.get_next_n_queued_chat_messages(limit=2)
        assert len(next_two) == 2
        next_one = db.get_next_n_queued_chat_messages(limit=1)
        assert len(next_one) == 1
        assert next_one[0]["id"] == next_two[0]["id"]


def test_database_test_isolation():
    from fleet.config import DB_PATH, TEST_DB_PATH
    from fleet.core.database import is_test_environment, get_effective_db_path, FleetDatabase
    from unittest.mock import patch

    # 1. Test environment detection
    assert is_test_environment() is True

    # 2. Path routing under test mode
    eff = get_effective_db_path()
    assert eff == TEST_DB_PATH
    assert eff != DB_PATH

    # 3. Path routing when not in test mode
    with patch("fleet.core.database.is_test_environment", return_value=False):
        assert get_effective_db_path() == DB_PATH

    # 4. Custom path is preserved
    custom = Path("my_custom.db")
    assert get_effective_db_path(custom) == custom

    # 5. FleetDatabase with default path routes to TEST_DB_PATH under test mode
    test_db = FleetDatabase()
    assert test_db.db_path == TEST_DB_PATH

    # 6. Hard Firewall: Even explicitly passing DB_PATH during tests redirects to TEST_DB_PATH
    assert get_effective_db_path(DB_PATH) == TEST_DB_PATH
    explicit_prod_db = FleetDatabase(db_path=DB_PATH)
    assert explicit_prod_db.db_path == TEST_DB_PATH

    # 7. Connection pool firewall redirects DB_PATH to TEST_DB_PATH in test mode
    from fleet.core.db.pool import pool
    conn = pool.get_connection(DB_PATH)
    assert conn is not None
    assert getattr(pool._local, "db_path", None) == TEST_DB_PATH.resolve()

    # 8. AgentRegistry and FleetScheduler isolate overrides and custom_agents under test_user
    from fleet.core.registry import AgentRegistry
    from fleet.core.scheduler import FleetScheduler
    reg = AgentRegistry()
    assert "test_user" in str(reg.custom_agents_dir)
    assert "test_user" in str(reg._get_overrides_file())
    sched = FleetScheduler()
    assert "test_user" in str(sched._get_overrides_file())


def test_email_caching_and_health_operations():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        db = FleetDatabase(db_path=Path(tmpdir) / "health_test.db")

        # 1. Email Caching Operations
        assert db.save_classified_emails([]) == 0
        emails = [
            {
                "id": "msg_c1",
                "subject": "Q3 Roadmap Sync",
                "from": "pm@team.com",
                "snippet": "Agenda details attached",
                "body": "Hi, here is the full roadmap details...",
                "category_id": 0,
                "category_name": "Meetings",
                "reason": "Calendar invite",
                "can_unsubscribe": False
            },
            {
                "id": "msg_c2",
                "subject": "Clearance Sale 50% Off",
                "from": "promo@store.com",
                "snippet": "Biggest sale of the year",
                "body": "Shop now for 50% discount",
                "category_id": 4,
                "category_name": "Ignore",
                "reason": "Marketing promo",
                "can_unsubscribe": True,
                "unsubscribe_url": "https://store.com/unsub"
            }
        ]
        saved = db.save_classified_emails(emails)
        assert saved == 2

        known = db.get_known_email_ids()
        assert "msg_c1" in known
        assert "msg_c2" in known

        cached_all = db.get_classified_emails()
        assert len(cached_all) == 2

        cached_meetings = db.get_classified_emails(category_name="Meetings")
        assert len(cached_meetings) == 1
        assert cached_meetings[0]["id"] == "msg_c1"

        body_data = db.get_cached_email_body("msg_c1")
        assert body_data is not None
        assert "full roadmap details" in body_data["body"]
        assert db.get_cached_email_body("non_existent") is None

        # Test empty msg_id skips cleanly
        assert db.save_classified_emails([{"id": "", "subject": "No id"}]) == 0

        # Test unsubscription update
        assert db.update_email_unsubscribed("msg_c2") is True
        assert db.update_email_unsubscribed("unknown_id") is False
        updated_c2 = db.get_cached_email_body("msg_c2")
        assert updated_c2["unsubscribed"] is True

        # 2. Hydration Tracking Operations
        hyd_today = db.get_today_hydration()
        assert hyd_today["glasses"] == 0
        assert hyd_today["percentage"] == 0.0

        # Log intake for brand new date (row does not exist yet)
        logged_new = db.log_water_intake(glasses_delta=1, amount_delta_ml=250, target_date="2027-01-01")
        assert logged_new["glasses"] == 1
        assert logged_new["amount_ml"] == 250

        # Test invalid date string in last_drank_at (handles exception cleanly)
        with db._get_connection() as conn:
            conn.execute("UPDATE hydration_logs SET last_drank_at = 'invalid-iso' WHERE date = '2027-01-01'")
            conn.commit()
        hyd_invalid = db.get_today_hydration(target_date="2027-01-01")
        assert hyd_invalid["glasses"] == 1

        # Log intake
        logged = db.log_water_intake(glasses_delta=1, amount_delta_ml=250)
        assert logged["glasses"] == 1
        assert logged["amount_ml"] == 250
        assert logged["percentage"] > 0
        assert logged["last_drank_at"] != ""

        # Log another glass
        logged2 = db.log_water_intake(glasses_delta=2, amount_delta_ml=500)
        assert logged2["glasses"] == 3
        assert logged2["amount_ml"] == 750

        # Decrement (undo)
        logged_undo = db.log_water_intake(glasses_delta=-1, amount_delta_ml=-250)
        assert logged_undo["glasses"] == 2
        assert logged_undo["amount_ml"] == 500

        # Update goal
        goal_res = db.set_hydration_goal(goal_ml=3000)
        assert goal_res["goal_ml"] == 3000

        # 3. Medications Operations
        default_meds = db.list_medications()
        assert len(default_meds) >= 3  # Seeded default meds
        first_med_id = default_meds[0]["id"]

        # Add custom medication
        new_med_id = db.add_medication(
            name="CoQ10 200mg",
            dosage="1 softgel",
            schedule_time="10:00",
            frequency="Daily",
            instructions="Take with healthy fats"
        )
        assert new_med_id > 0
        meds_after_add = db.list_medications()
        assert any(m["id"] == new_med_id for m in meds_after_add)

        # Toggle taken today
        now_taken = db.toggle_medication_today(new_med_id)
        assert now_taken is True
        meds_taken = db.list_medications()
        assert next(m for m in meds_taken if m["id"] == new_med_id)["taken_today"] is True

        # Toggle back (unmark)
        unmarked = db.toggle_medication_today(new_med_id)
        assert unmarked is False
        meds_unmarked = db.list_medications()
        assert next(m for m in meds_unmarked if m["id"] == new_med_id)["taken_today"] is False

        # Update medication frequency and dosage
        upd_ok = db.update_medication(new_med_id, frequency="Monthly", dosage="1000mg")
        assert upd_ok is True
        meds_updated = db.list_medications()
        updated_item = next(m for m in meds_updated if m["id"] == new_med_id)
        assert updated_item["frequency"] == "Monthly"
        assert updated_item["dosage"] == "1000mg"

        # Delete medication
        del_med = db.delete_medication(new_med_id)
        assert del_med is True
        meds_active = db.list_medications()
        assert all(m["id"] != new_med_id for m in meds_active)

        # 4. Health Metrics & Trends Operations
        metric_id = db.log_health_metric(metric_type="weight_kg", value=72.5, unit="kg", notes="Morning weight")
        assert metric_id > 0

        trends = db.get_health_trends(metric_type="weight_kg", days=7)
        assert len(trends) > 0
        assert any(t["value"] == 72.5 for t in trends)

        # 5. Dashboard Summary
        summary = db.get_health_dashboard_summary()
        assert "hydration" in summary
        assert "medications" in summary
        assert "latest_vitals" in summary
        assert "trends" in summary
        assert summary["hydration"]["glasses"] == 2


def test_production_server_isolation_and_purge(monkeypatch):
    """Verifies multi-layer production guards against unit-test and CI sentinel leakage."""
    from fleet.core.db.base import is_test_environment

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        db = FleetDatabase(db_path=Path(tmpdir) / "prod_purge_test.db")
        with db._get_connection() as conn:
            conn.execute(
                "INSERT INTO tasks (title, description, source, priority, status, created_at, updated_at, assigned_agent) "
                "VALUES ('[GitHub Sentinel] Resolve 1 CI failure', 'Pytest Failure tests/test_foo.py', 'github_pipeline_sentinel', 'P1', 'pending', '2026-11-04', '2026-11-04', 'pr_review')"
            )
            conn.execute(
                "INSERT INTO tasks (title, description, source, priority, status, created_at, updated_at, assigned_agent) "
                "VALUES ('Call accountant', 'Schedule Q4 tax review', 'Manual', 'P1', 'pending', '2026-11-04', '2026-11-04', 'AgendaAgent')"
            )
            conn.commit()
            db._purge_leaked_unit_test_rows(conn)

        remaining_tasks = db.list_tasks(exclude_tests=True)
        assert len(remaining_tasks) == 1
        assert remaining_tasks[0]["title"] == "Call accountant"

        # When FLEET_PRODUCTION_SERVER=1 is active, is_test_environment() must be False even if pytest is loaded
        monkeypatch.setenv("FLEET_PRODUCTION_SERVER", "1")
        monkeypatch.delenv("FLEET_TEST_MODE", raising=False)
        monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
        assert is_test_environment() is False
        assert db.add_task("[GitHub Sentinel] Resolve CI", "Pytest Failure tests/x.py", source="github_pipeline_sentinel") == -1
        assert db.add_task("Clean desk", "Organize cables", source="Manual") == -1

        # Verify multi-select status and priority filtering in feature backlog
        db.add_feature_backlog_item("Roadmap Alpha", "Desc A", category="Core", priority="P1", status="Idea", target_version="v2.15.0")
        db.add_feature_backlog_item("Roadmap Beta", "Desc B", category="Core", priority="P2", status="Planned", target_version="v2.15.0")
        db.add_feature_backlog_item("Roadmap Gamma", "Desc C", category="Core", priority="P3", status="In Progress", target_version="v2.15.0")

        multi_status = db.list_feature_backlog_items(status="Idea,Planned", target_version="v2.15.0")
        assert {item["title"] for item in multi_status} == {"Roadmap Alpha", "Roadmap Beta"}

        multi_prio = db.list_feature_backlog_items(priority="P1,P3", target_version="v2.15.0")
        assert {item["title"] for item in multi_prio} == {"Roadmap Alpha", "Roadmap Gamma"}

        combined = db.list_feature_backlog_items(status="Idea,Planned,In Progress", priority="P2", target_version="v2.15.0")
        assert [item["title"] for item in combined] == ["Roadmap Beta"]

        stats = db.get_feature_backlog_stats()
        assert "p1" in stats and "p2" in stats and "p3" in stats


def test_task_editing_and_split_credit_cards():
    """Verifies task inline editing (DB + API) and split credit card tasks in personal_tasks_vault."""
    import json
    from unittest.mock import MagicMock, patch
    import fleet.server as srv
    from fleet.api.tasks_api import update_task_endpoint, post_unified_task_action

    vault_path = Path(__file__).resolve().parent.parent / "fleet" / "data" / "user" / "personal_tasks_vault.json"
    if vault_path.exists():
        from fleet.core.crypto_vault import read_encrypted_json_file

        vault_data = read_encrypted_json_file(vault_path, {})
        if not vault_data:
            vault_data = json.loads(vault_path.read_text(encoding="utf-8"))
        vault_items = (
            vault_data.get("tasks", [])
            if isinstance(vault_data, dict)
            else (vault_data if isinstance(vault_data, list) else [])
        )
        titles = [item.get("title", "") for item in vault_items if isinstance(item, dict)]
        assert "Monthly — Credit Card Bill Payments" not in titles
        assert "Monthly — Investments (NPS, PPF & Stock)" not in titles
        assert "Monthly — Electricity Bill Payments (Pune & Chandavane)" not in titles
        assert "Monthly — KINDUZ Operations & Compliance" not in titles
        assert "Yearly — Insurance Renewals (Vehicle & Health)" not in titles
        cc_titles = [t for t in titles if "Credit Card Bill Payment:" in t]
        assert len(cc_titles) >= 4
        assert any("Axis" in t for t in cc_titles)
        assert any("ICICI" in t for t in cc_titles)
        assert any("Amazon" in t for t in cc_titles)
        assert any("SBI" in t for t in cc_titles)
        inv_titles = [t for t in titles if "Investment:" in t]
        assert len(inv_titles) >= 3
        elec_titles = [t for t in titles if "Electricity Bill Payment:" in t]
        assert len(elec_titles) >= 2
        kinduz_titles = [t for t in titles if "KINDUZ Operations & Compliance:" in t]
        assert len(kinduz_titles) >= 3

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        db = FleetDatabase(db_path=Path(tmpdir) / "task_edit_test.db")
        tid = db.add_task(
            title="Monthly — Credit Card Bill Payment: Axis Bank",
            description="• Axis Bank Credit Card (Due: 4th of every month)",
            priority="P1",
            source="Monthly",
            due_date="04 Nov 2026"
        )
        assert tid > 0

        # Update task fields
        updated = db.update_task(
            task_id=tid,
            title="Monthly — Credit Card Bill Payment: Axis Bank (Updated)",
            description="• Axis Bank Credit Card (Due: 4th of every month) • Auto-debit check",
            priority="P1",
            source="Monthly",
            due_date="04 Nov 2026 (4th of every month)"
        )
        assert updated is True

        tasks = db.list_tasks(require_description=False)
        matching = [t for t in tasks if t["id"] == tid]
        assert len(matching) == 1
        assert matching[0]["title"] == "Monthly — Credit Card Bill Payment: Axis Bank (Updated)"
        assert "Auto-debit check" in matching[0]["description"]
        assert matching[0]["due_date"] == "04 Nov 2026 (4th of every month)"

        # Partial update with empty title preserves existing title; invalid task ID returns False
        assert db.update_task(tid, "", "desc") is True
        assert db.update_task(99999, "Valid Title", "desc") is False

        # Test API endpoints /api/tasks/update and /api/tasks/unified_action (sub_action="edit")
        with patch.object(srv, "db", db):
            handler = MagicMock()
            update_task_endpoint(handler, {"task_id": tid, "title": ""})
            assert "error" in handler._send_json.call_args[0][0]

            handler.reset_mock()
            update_task_endpoint(handler, {
                "id": tid,
                "title": "Axis Bank Card Bill v2",
                "description": "Updated description v2",
                "priority": "P1",
                "source": "Monthly",
                "due_date": "04 Nov 2026"
            })
            assert handler._send_json.call_args[0][0]["status"] == "updated"

            handler.reset_mock()
            post_unified_task_action(handler, {
                "unified_id": f"task_{tid}",
                "action_type": "core_task",
                "raw_id": tid,
                "sub_action": "edit",
                "title": "Axis Bank Card Bill v3",
                "description": "Updated via unified_action",
                "priority": "P1",
                "source": "Monthly",
                "due_date": "04 Nov 2026"
            })
            assert handler._send_json.call_args[0][0]["status"] == "updated"

            tasks_after = db.list_tasks(require_description=False)
            t_after = next(t for t in tasks_after if t["id"] == tid)
            assert t_after["title"] == "Axis Bank Card Bill v3"
            assert t_after["description"] == "Updated via unified_action"

            # 2. Test Medication unified_action edit (including editing Dosage inside description, schedule_time, and instructions)
            from fleet.api.tasks_api import collect_unified_fleet_tasks
            med_id = db.add_medication(
                name="Vitamin C 500mg (Morning)",
                dosage="1 Tab (500mg)",
                schedule_time="08:30",
                frequency="Daily",
                instructions="After Breakfast. Immune support & antioxidant supplement.",
            )
            assert med_id > 0

            handler.reset_mock()
            post_unified_task_action(handler, {
                "action_type": "medication",
                "raw_id": med_id,
                "sub_action": "edit",
                "title": "Vitamin C 500mg (Morning) — 1 Tab (500mg) (@ 08:30)",
                "description": "Dosage: 0.5 Tab (500mg) • Schedule: 08:30 (Daily) • After Breakfast. Immune support & antioxidant supplement.",
                "due_date": "12 Nov 2026 at 08:30 (Daily) (Added 24 Oct 2026)",
                "priority": "P1",
                "source": "Daily",
            })
            med_resp = handler._send_json.call_args[0][0]
            assert med_resp["status"] == "updated"
            assert med_resp["medication"]["dosage"] == "0.5 Tab (500mg)"
            assert med_resp["medication"]["instructions"] == "After Breakfast. Immune support & antioxidant supplement."

            unified_after_med = collect_unified_fleet_tasks(db, None)
            med_task = next(u for u in unified_after_med if u["id"] == f"med_{med_id}")
            assert "0.5 Tab (500mg)" in med_task["title"]
            assert med_task["description"] == "Dosage: 0.5 Tab (500mg) • Schedule: 08:30 (Daily) • After Breakfast. Immune support & antioxidant supplement."
            assert med_task["description"].count("Dosage:") == 1

            # 3. Test Routine unified_action edit (title, time_target, category)
            routines_before = db.list_routines()
            assert len(routines_before) >= 1
            r_id = routines_before[0]["id"]
            handler.reset_mock()
            post_unified_task_action(handler, {
                "action_type": "routine",
                "raw_id": r_id,
                "sub_action": "edit",
                "title": "[@ 07:45] — Morning Mobility & Breathwork",
                "description": "Daily Routine • Category: Wellness • Scheduled Time: 07:45",
                "due_date": "12 Nov 2026 at 07:45 (Daily)",
                "priority": "P2",
                "source": "Daily",
            })
            r_resp = handler._send_json.call_args[0][0]
            assert r_resp["status"] == "updated"
            unified_after_routine = collect_unified_fleet_tasks(db, None)
            r_task = next(u for u in unified_after_routine if u["id"] == f"routine_{r_id}")
            assert "Morning Mobility & Breathwork" in r_task["title"]
            assert "07:45" in r_task["title"]
            assert "Category: Wellness" in r_task["description"]

            # 4. Test Custom Agent Entry unified_action edit (title, due_date, custom_description)
            rec_id = db.add_custom_agent_record(
                agent_id="cloud_subscription_sentinel",
                record_type="entry",
                title="AWS Monthly Cloud Invoice",
                status="pending",
                due_date="By 05 Nov 2026",
                numeric_value=4200.0,
                data={"provider": "AWS"},
            )
            assert rec_id > 0
            handler.reset_mock()
            post_unified_task_action(handler, {
                "action_type": "custom_agent_entry",
                "raw_id": rec_id,
                "sub_action": "edit",
                "title": "[Billing Sentinel] AWS Monthly Cloud Invoice (Reviewed)",
                "description": "Amount/Value: ₹4500 • Provider: AWS • Verified in Console",
                "due_date": "By 07 Nov 2026 (Month: November • Year: 2026)",
                "priority": "P1",
                "source": "Monthly",
            })
            c_resp = handler._send_json.call_args[0][0]
            assert c_resp["status"] == "updated"
            unified_after_custom = collect_unified_fleet_tasks(db, None)
            c_task = next(u for u in unified_after_custom if u["id"] == f"custom_rec_{rec_id}")
            assert "AWS Monthly Cloud Invoice (Reviewed)" in c_task["title"]
            assert c_task["description"] == "Amount/Value: ₹4500 • Provider: AWS • Verified in Console"
            assert c_task["due_date"].startswith("By 07 Nov 2026 (Month:")
            assert c_task["due_date"].count("(Month:") == 1

        # Verify inline edit focus & draft preservation guards in tasks.js and app.js
        root_dir = Path(__file__).resolve().parent.parent
        tasks_js = (root_dir / "fleet" / "web" / "static" / "js" / "tasks.js").read_text(encoding="utf-8")
        app_js = (root_dir / "fleet" / "web" / "static" / "js" / "app.js").read_text(encoding="utf-8")
        assert "function isTaskEditingActive()" in tasks_js
        assert "function captureEditTaskDraft(" in tasks_js
        assert "window._editingTaskDrafts" in tasks_js
        assert "window._savingEditedTaskInFlight" in tasks_js
        assert "!forceRender && isTaskEditingActive()" in tasks_js
        assert "isTaskEditingActive()" in app_js


def test_recurring_monthly_and_yearly_task_rollover_and_cycle_history():
    """Verify Monthly & Yearly recurring tasks auto-roll over cleanly with preserved per-cycle history."""
    from datetime import datetime
    from fleet.core.db.tasks import _advance_monthly_due_date, _advance_yearly_due_date

    # 1. Smart end-of-month, fixed-day, leap-year, and secondary-suffix due-date advancement
    assert _advance_monthly_due_date("By 30 Nov 2026 (Month: November • Year: 2026)", 2026, 12) == (
        "By 31 Dec 2026 (Month: December • Year: 2026)"
    )
    assert _advance_monthly_due_date("By 31 Jan 2027 (Month: January • Year: 2027)", 2027, 2) == (
        "By 28 Feb 2027 (Month: February • Year: 2027)"
    )
    assert _advance_monthly_due_date("By 31 Jan 2028 (Month: January • Year: 2028)", 2028, 2) == (
        "By 29 Feb 2028 (Month: February • Year: 2028)"
    )
    assert _advance_monthly_due_date("04 Nov 2026 (4th of every month)", 2026, 12) == (
        "04 Dec 2026 (4th of every month)"
    )
    assert _advance_monthly_due_date("By 30 Nov 2026 • GoDaddy (example.org): Jan 2027", 2026, 12) == (
        "By 31 Dec 2026 • GoDaddy (example.org): Jan 2027"
    )
    assert _advance_monthly_due_date("Monthly (November 2026) • example.org: Jan 2027", 2026, 12) == (
        "Monthly (December 2026) • example.org: Jan 2027"
    )
    assert _advance_yearly_due_date("17 Dec 2026", 2027) == "17 Dec 2027"

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        db = FleetDatabase(db_path=Path(tmpdir) / "rollover_test.db")

        # Seed legacy November 2026 Monthly tasks (one completed on 12 Nov, one pending, one fixed-day completed)
        with db._get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO tasks (title, description, source, priority, status, due_date, created_at, updated_at, assigned_agent, cycle_key)
                VALUES (?, ?, 'Monthly', 'P1', 'completed', 'By 30 Nov 2026 (Month: November • Year: 2026)',
                        '2026-11-05T08:13:07', '2026-11-12T09:05:49', 'AgendaAgent', '')
                """,
                ("Monthly — Bank Loan Payment", "Monthly EMI payment"),
            )
            loan_id = int(cur.lastrowid or 0)
            cur.execute(
                """
                INSERT INTO tasks (title, description, source, priority, status, due_date, created_at, updated_at, assigned_agent, cycle_key)
                VALUES (?, ?, 'Monthly', 'P1', 'completed', '04 Nov 2026 (4th of every month)',
                        '2026-11-06T10:04:00', '2026-11-12T08:41:07', 'AgendaAgent', '')
                """,
                ("Monthly — Credit Card Bill Payment: Axis Bank", "Pay on 4th of every month"),
            )
            card_id = int(cur.lastrowid or 0)
            cur.execute(
                """
                INSERT INTO tasks (title, description, source, priority, status, due_date, created_at, updated_at, assigned_agent, cycle_key)
                VALUES (?, ?, 'Monthly', 'P2', 'pending', 'By 30 Nov 2026 (Month: November • Year: 2026)',
                        '2026-11-05T08:13:07', '2026-11-05T08:13:07', 'AgendaAgent', '')
                """,
                ("Monthly — Check Auto Payments", "Verify auto-debits"),
            )
            auto_id = int(cur.lastrowid or 0)
            cur.execute(
                """
                INSERT INTO tasks (title, description, source, priority, status, due_date, created_at, updated_at, assigned_agent, cycle_key)
                VALUES (?, ?, 'Yearly', 'P1', 'completed', 'Annual 2026 Renewal (Jan–Dec 2026)',
                        '2026-01-10T08:00:00', '2026-05-15T10:00:00', 'AgendaAgent', '2026')
                """,
                ("Yearly — Health Insurance Renewal", "Annual health policy"),
            )
            yearly_done_id = int(cur.lastrowid or 0)
            cur.execute(
                """
                INSERT INTO tasks (title, description, source, priority, status, due_date, created_at, updated_at, assigned_agent, cycle_key)
                VALUES (?, ?, 'Yearly', 'P1', 'pending', '25 Jan 2027 (Month: January • Year: 2027)',
                        '2026-11-05T08:13:07', '2026-11-05T08:13:07', 'AgendaAgent', '')
                """,
                ("Yearly — Income Tax Proof Submission (Jan 25th)", "Submit proofs"),
            )
            yearly_future_id = int(cur.lastrowid or 0)
            conn.commit()

        # 2. Roll over on Dec 5, 2026
        stats = db.rollover_recurring_tasks(now=datetime(2026, 12, 5, 7, 30, 0))
        assert stats["reopened_monthly"] == 2
        assert stats["advanced_due_monthly"] == 3
        assert stats["archived_cycles"] == 2
        assert stats["reopened_yearly"] == 0

        # Idempotent on immediate second run in December
        stats2 = db.rollover_recurring_tasks(now=datetime(2026, 12, 5, 7, 35, 0))
        assert stats2["reopened_monthly"] == 0
        assert stats2["advanced_due_monthly"] == 0

        tasks_by_id = {t["id"]: t for t in db.list_tasks(limit=50)}
        # Previously completed November tasks are now pending for Dec 2026 with preserved Nov history!
        assert tasks_by_id[loan_id]["status"] == "pending"
        assert tasks_by_id[loan_id]["cycle_key"] == "2026-12"
        assert tasks_by_id[loan_id]["due_date"] == "By 31 Dec 2026 (Month: December • Year: 2026)"
        assert tasks_by_id[loan_id]["last_completed_cycle"] == "2026-11"
        assert tasks_by_id[loan_id]["last_completed_at"] == "2026-11-12T09:05:49"
        assert tasks_by_id[loan_id]["completed_cycles_count"] == 1

        assert tasks_by_id[card_id]["status"] == "pending"
        assert tasks_by_id[card_id]["due_date"] == "04 Dec 2026 (4th of every month)"
        assert tasks_by_id[card_id]["last_completed_cycle"] == "2026-11"

        assert tasks_by_id[auto_id]["status"] == "pending"
        assert tasks_by_id[auto_id]["due_date"] == "By 31 Dec 2026 (Month: December • Year: 2026)"
        assert tasks_by_id[auto_id]["last_completed_cycle"] is None

        # Yearly tasks untouched in Dec 2026
        assert tasks_by_id[yearly_done_id]["status"] == "completed"
        assert tasks_by_id[yearly_future_id]["status"] == "pending"
        assert tasks_by_id[yearly_future_id]["due_date"] == "25 Jan 2027 (Month: January • Year: 2027)"

        # 3. Complete loan task in Dec 2026, then uncheck it -> Nov 2026 history MUST remain preserved!
        assert db.update_task_status(loan_id, "completed") is True
        hist_after_dec = db.list_task_cycle_completions(task_id=loan_id)
        assert len(hist_after_dec) == 2
        assert db.update_task_status(loan_id, "pending") is True
        hist_after_uncheck = db.list_task_cycle_completions(task_id=loan_id)
        assert len(hist_after_uncheck) == 1
        assert hist_after_uncheck[0]["cycle_key"] == "2026-11"

        # 4. Roll over into Jan 2027 -> completed 2026 Yearly task reopens for 2027!
        stats_2027 = db.rollover_recurring_tasks(now=datetime(2027, 1, 2, 8, 0, 0))
        assert stats_2027["reopened_yearly"] == 1
        with db._get_connection() as conn:
            yr_row = conn.execute("SELECT status, due_date, cycle_key FROM tasks WHERE id = ?", (yearly_done_id,)).fetchone()
            assert yr_row["status"] == "pending"
            assert yr_row["cycle_key"] == "2027"
            assert "2027" in yr_row["due_date"]

        # 5. Frontend tasks.js uses cycle-accurate labels and renders Last Done history pill
        root_dir = Path(__file__).resolve().parent.parent
        tasks_js = (root_dir / "fleet" / "web" / "static" / "js" / "tasks.js").read_text(encoding="utf-8")
        assert "function _formatCycleKeyLabel(" in tasks_js
        assert "function _buildRecurringHistoryMeta(" in tasks_js
        assert "🕘 Last Done:" in tasks_js
        assert "donePeriodLabel" in tasks_js


def test_task_notes_and_skip_current_cycle_rollover():
    """Verify persistent notes on Daily/Monthly/Yearly tasks, Skip-for-Cycle, auto-reopen next cycle, and unified API."""
    from datetime import datetime
    from unittest.mock import MagicMock, patch
    import fleet.server as srv
    from fleet.api.tasks_api import collect_unified_fleet_tasks, post_unified_task_action

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        db = FleetDatabase(db_path=Path(tmpdir) / "task_notes_test.db")
        tid_m = db.add_task(
            title="Monthly — Rent Payment",
            description="Monthly rent transfer",
            priority="P1",
            source="Monthly",
            due_date="By 31 Dec 2026 (Month: December • Year: 2026)",
            notes="Initial note",
        )
        tid_d = db.add_task(
            title="Review cloud bill",
            description="Check invoice line items",
            priority="P2",
            source="Daily",
        )
        assert tid_m > 0 and tid_d > 0

        # 1. Save notes without changing status via unified_action
        with patch.object(srv, "db", db):
            h = MagicMock()
            post_unified_task_action(h, {
                "action_type": "core_task",
                "raw_id": tid_d,
                "sub_action": "save_notes",
                "notes": "Wait for updated PDF from vendor",
            })
            assert h._send_json.call_args[0][0]["status"] == "updated"
            assert h._send_json.call_args[0][0]["notes"] == "Wait for updated PDF from vendor"

            # 2. Skip Monthly task for current cycle with reason note
            h.reset_mock()
            post_unified_task_action(h, {
                "action_type": "core_task",
                "raw_id": tid_m,
                "sub_action": "skip_cycle",
                "notes": "Skipping Dec 2026 — paid 2 months in advance",
            })
            skip_resp = h._send_json.call_args[0][0]
            assert skip_resp["status"] == "updated"
            assert skip_resp["notes"] == "Skipping Dec 2026 — paid 2 months in advance"

            # Also verify notes on non-core unified tasks persist in unified_task_notes_json
            h.reset_mock()
            post_unified_task_action(h, {
                "action_type": "hydration",
                "raw_id": "hyd_today",
                "sub_action": "save_notes",
                "notes": "Add electrolytes after workout",
            })
            assert h._send_json.call_args[0][0]["status"] == "updated"

        by_id = {t["id"]: t for t in db.list_tasks(limit=50)}
        assert by_id[tid_m]["status"] == "skipped"
        assert by_id[tid_m]["notes"] == "Skipping Dec 2026 — paid 2 months in advance"
        assert by_id[tid_d]["status"] == "pending"
        assert by_id[tid_d]["notes"] == "Wait for updated PDF from vendor"

        # 3. Verify unified feed hydrates non-core task notes too
        unified = collect_unified_fleet_tasks(db, None)
        hyd_item = next((u for u in unified if u.get("action_type") == "hydration"), None)
        if hyd_item is not None:
            assert hyd_item.get("notes") == "Add electrolytes after workout"

        # 4. Roll over into January 2027 -> skipped Dec task automatically reopens to pending!
        with db._get_connection() as conn:
            conn.execute("UPDATE tasks SET cycle_key = '2026-12' WHERE id = ?", (tid_m,))
            conn.commit()
        stats_jan = db.rollover_recurring_tasks(now=datetime(2027, 1, 2, 8, 0, 0))
        assert stats_jan["reopened_monthly"] == 1
        with db._get_connection() as conn:
            row_jan = conn.execute("SELECT status, due_date, notes, cycle_key FROM tasks WHERE id = ?", (tid_m,)).fetchone()
            assert row_jan["status"] == "pending"
            assert row_jan["cycle_key"] == "2027-01"
            assert "Jan 2027" in row_jan["due_date"]
            assert row_jan["notes"] == "Skipping Dec 2026 — paid 2 months in advance"

        # 5. Unskip / Reopen action works cleanly
        res_skip2 = db.update_task_notes(tid_m, notes="Deferring Jan too", skip_current_cycle=True)
        assert res_skip2["status"] == "skipped"
        res_unskip = db.update_task_notes(tid_m, notes="Deferring Jan too", skip_current_cycle=False)
        assert res_unskip["status"] == "pending"
        assert res_unskip["notes"] == "Deferring Jan too"

        # 6. Frontend tasks.js contains combined Edit + Notes handlers & skip-cycle support
        root_dir = Path(__file__).resolve().parent.parent
        tasks_js = (root_dir / "fleet" / "web" / "static" / "js" / "tasks.js").read_text(encoding="utf-8")
        for sym in (
            "function openTaskNotesInline(",
            "function saveTaskNotes(",
            "function captureTaskNotesDraft(",
            "skip_cycle",
            "unskip_cycle",
            "window._notesTaskId",
        ):
            assert sym in tasks_js, f"Missing {sym} in tasks.js"


def test_sqlite_pool_disk_io_recovery_and_combined_edit_notes_ui():
    """Verify SQLite pool & tasks_api recover from stale disk I/O handles and tasks.js uses ONE combined Edit+Notes button."""
    import sqlite3
    from unittest.mock import patch
    from fleet.core.db.pool import SQLiteConnectionPool, close_current_thread_pooled_connection
    from fleet.api.tasks_api import _run_with_sqlite_io_recovery

    # 1. SQLiteConnectionPool uses PRAGMA schema_version and recycles broken/stale handles transparently
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "io_recovery.db"
        pool = SQLiteConnectionPool()
        try:
            c1 = pool.get_connection(db_path)
            c1.execute("CREATE TABLE IF NOT EXISTS probe_t (id INTEGER PRIMARY KEY)")
            c1.commit()
            c1.close()

            class _BrokenHandle:
                in_transaction = False

                def execute(self, sql, *args, **kwargs):
                    if "PRAGMA schema_version" in sql:
                        raise sqlite3.OperationalError("disk I/O error")
                    return None

                def close(self):
                    return None

            # Inject a stale OS file handle into the thread-local pool slot
            pool._local.conn = _BrokenHandle()
            pool._local.last_probe_ts = 0.0  # force TTL health probe
            c2 = pool.get_connection(db_path)
            assert c2 is not None
            assert isinstance(c2, sqlite3.Connection)
            assert c2.execute("PRAGMA schema_version").fetchone() is not None
        finally:
            pool.close_all()
            close_current_thread_pooled_connection()

    # 2. _run_with_sqlite_io_recovery resets pools once on transient 'disk I/O error'
    attempts = {"n": 0}

    def _flaky_op():
        attempts["n"] += 1
        if attempts["n"] == 1:
            raise sqlite3.OperationalError("disk I/O error")
        return {"status": "updated", "new_status": "completed"}

    with patch("fleet.core.db.pool.close_all_pooled_connections") as mock_reset:
        res = _run_with_sqlite_io_recovery(_flaky_op)
        assert res["new_status"] == "completed"
        assert attempts["n"] == 2
        assert mock_reset.call_count == 1

    # Non-I/O OperationalError must propagate immediately without silent swallowing
    try:
        _run_with_sqlite_io_recovery(lambda: (_ for _ in ()).throw(sqlite3.OperationalError("no such column: bogus")))
        assert False, "Expected non-I/O OperationalError to re-raise"
    except sqlite3.OperationalError as exc:
        assert "no such column" in str(exc)

    # 3. Frontend tasks.js combines Add Note + Edit Task into ONE button & handles checkbox errors visibly
    root_dir = Path(__file__).resolve().parent.parent
    tasks_js = (root_dir / "fleet" / "web" / "static" / "js" / "tasks.js").read_text(encoding="utf-8")
    assert "const editAndNotesBtnHtml =" in tasks_js
    assert "${editAndNotesBtnHtml}" in tasks_js
    assert "notesBtnHtml" not in tasks_js, "Separate Add Note button should be merged into editAndNotesBtnHtml"
    assert "notesDrawerHtml" not in tasks_js, "Separate Notes drawer should be merged into editFormHtml"
    assert "if (!res.ok)" in tasks_js
    assert "AFCCUI.showToast" in tasks_js


def test_local_ssd_db_path_resolution_and_wal_mirror_sync():
    """Verify resolve_db_paths() and sync_database_to_mirror() flush WAL transactions cleanly to mirror."""
    import json as _json
    import sqlite3
    from fleet.config import resolve_db_paths
    from fleet.core.db.backup import sync_database_to_mirror, verify_backup_integrity

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_root = Path(tmpdir)
        repo_data = tmp_root / "repo_data"
        repo_data.mkdir()
        ssd_dir = tmp_root / "ssd_data"
        ssd_dir.mkdir()

        # 1. Default resolution without env or config file
        p_def, m_def = resolve_db_paths(data_dir=repo_data, env={})
        assert p_def == repo_data / "fleet_memory.db"
        assert m_def is None

        # 2. Resolution via fleet_db_location.json
        ssd_db = ssd_dir / "fleet_memory.db"
        mirror_db = repo_data / "fleet_memory.db"
        (repo_data / "fleet_db_location.json").write_text(
            _json.dumps({"db_path": str(ssd_db), "mirror_db_path": str(mirror_db)}),
            encoding="utf-8",
        )
        p_cfg, m_cfg = resolve_db_paths(data_dir=repo_data, env={})
        assert p_cfg == ssd_db
        assert m_cfg == mirror_db

        # 3. Env var override takes highest priority
        custom_env_db = ssd_dir / "override.db"
        p_env, m_env = resolve_db_paths(
            data_dir=repo_data,
            env={"FLEET_DB_PATH": str(custom_env_db), "FLEET_DB_MIRROR_PATH": str(mirror_db)},
        )
        assert p_env == custom_env_db
        assert m_env == mirror_db

        # 4. Write WAL transactions to SSD DB, keep an active reader open so WAL exists, and sync to mirror
        c_write = sqlite3.connect(str(ssd_db))
        c_write.execute("PRAGMA journal_mode=WAL")
        c_write.execute("CREATE TABLE items (id INTEGER PRIMARY KEY, label TEXT)")
        c_write.execute("INSERT INTO items (label) VALUES (?)", ("from_ssd_wal_tx",))
        c_write.commit()

        # Sync while DB is in WAL mode
        res = sync_database_to_mirror(
            source_db_path=ssd_db,
            mirror_db_path=mirror_db,
            checkpoint_mode="PASSIVE",
            sync_wal_snapshot=True,
        )
        c_write.close()

        assert res["status"] == "synced"
        assert mirror_db.is_file()
        assert verify_backup_integrity(mirror_db)

        # Verify the WAL-committed row is present in the synced mirror DB
        c_mir = sqlite3.connect(str(mirror_db))
        rows = [r[0] for r in c_mir.execute("SELECT label FROM items").fetchall()]
        c_mir.close()
        assert rows == ["from_ssd_wal_tx"]

        # Verify wal_sync manifest written cleanly
        manifest_path = repo_data / "wal_sync" / "last_sync.json"
        assert manifest_path.is_file()
        manifest = _json.loads(manifest_path.read_text(encoding="utf-8"))
        assert manifest["sha256"] == res["sha256"]

        # 5. Skip cleanly when mirror is None or same path
        skip_same = sync_database_to_mirror(source_db_path=ssd_db, mirror_db_path=ssd_db)
        assert skip_same["status"] == "skipped"








