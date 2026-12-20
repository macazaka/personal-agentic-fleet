"""
Base database connection & schema management for Personal Agentic Fleet.
"""

import json
import logging
import os
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from fleet.config import DATA_DIR, DB_PATH, TEST_DB_PATH

logger = logging.getLogger("fleet.core.db")


def is_test_environment() -> bool:
    """Detects whether code is executing within a test runner or pytest environment."""
    if (
        os.environ.get("FLEET_PRODUCTION_SERVER") == "1"
        and os.environ.get("FLEET_TEST_MODE") != "1"
        and "PYTEST_CURRENT_TEST" not in os.environ
    ):
        return False
    return (
        os.environ.get("FLEET_TEST_MODE") == "1"
        or "pytest" in sys.modules
        or "PYTEST_CURRENT_TEST" in os.environ
    )


def get_effective_db_path(custom_path: Optional[Path] = None) -> Path:
    """Returns the effective SQLite database path, strictly isolating test runs from production."""
    # Production Agentic Fleet Control Center (AFCC) server is strictly bound to production database
    if (
        os.environ.get("FLEET_PRODUCTION_SERVER") == "1"
        and os.environ.get("FLEET_TEST_MODE") != "1"
        and "PYTEST_CURRENT_TEST" not in os.environ
    ):
        return custom_path or DB_PATH

    db_module = sys.modules.get("fleet.core.database")
    check_fn = getattr(db_module, "is_test_environment", is_test_environment) if db_module else is_test_environment
    if check_fn():
        # Hard Firewall: In test mode, NEVER allow connecting to production DB_PATH (fleet_memory.db)
        if custom_path is None:
            return TEST_DB_PATH
        try:
            if Path(custom_path).resolve() == DB_PATH.resolve():
                return TEST_DB_PATH
        except Exception:
            pass
        return custom_path

    if custom_path is not None:
        return custom_path
    return DB_PATH


_VERIFIED_SCHEMA_PATHS: Dict[str, tuple] = {}
_SCHEMA_CHECKS_SKIPPED: int = 0
_SCHEMA_CHECKS_EXECUTED: int = 0


def clear_verified_schema_cache() -> None:
    """Clears memoized DB schema paths (e.g. after recreating or migrating a DB file)."""
    _VERIFIED_SCHEMA_PATHS.clear()


def get_schema_cache_stats() -> Dict[str, Any]:
    """Returns memoized schema verification counters."""
    return {
        "verified_paths_cached": len(_VERIFIED_SCHEMA_PATHS),
        "schema_checks_skipped": _SCHEMA_CHECKS_SKIPPED,
        "schema_checks_executed": _SCHEMA_CHECKS_EXECUTED,
    }


class BaseDatabase:
    def __init__(self, db_path: Optional[Path] = None):
        self._custom_db_path = db_path
        self.db_path = get_effective_db_path(db_path)
        self._init_db()

    def log_activity(self, agent: str, action: str, details: str = "") -> None:
        """Stub for activity logging, implemented by SystemMixin in FleetDatabase."""
        pass

    def _get_connection(self) -> sqlite3.Connection:
        global _SCHEMA_CHECKS_SKIPPED, _SCHEMA_CHECKS_EXECUTED
        from fleet.core.db.pool import close_current_thread_pooled_connection, get_pooled_connection
        effective = get_effective_db_path(self._custom_db_path)
        self.db_path = effective
        conn = get_pooled_connection(self.db_path, timeout=10.0)
        try:
            resolved = Path(self.db_path).resolve()
            path_key = str(resolved)
            st = resolved.stat() if resolved.exists() else None
            sig = (id(conn), getattr(st, "st_ino", 0), getattr(st, "st_ctime_ns", 0)) if (st and st.st_size > 0) else None
        except Exception:
            resolved = Path(self.db_path)
            path_key = str(self.db_path)
            sig = None

        if sig is not None and _VERIFIED_SCHEMA_PATHS.get(path_key) == sig:
            _SCHEMA_CHECKS_SKIPPED += 1
            return conn

        # Self-healing schema: auto-create any missing core or Studio tables idempotently
        _SCHEMA_CHECKS_EXECUTED += 1
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT COUNT(*) FROM sqlite_master
                WHERE type='table' AND name IN (
                    'hydration_logs',
                    'auto_improvements',
                    'mind_soul_audits',
                    'custom_agent_records',
                    'custom_agent_checklists',
                    'agent_undo_journal',
                    'task_cycle_completions',
                    'email_rules',
                    'sdd_specs',
                    'legal_acknowledgments'
                )
                """
            )
            row = cursor.fetchone()
        except (sqlite3.OperationalError, sqlite3.DatabaseError):
            # Recycle stale Windows/drive-reconnect pooled handle and retry once
            close_current_thread_pooled_connection()
            _VERIFIED_SCHEMA_PATHS.pop(path_key, None)
            conn = get_pooled_connection(self.db_path, timeout=10.0)
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT COUNT(*) FROM sqlite_master
                WHERE type='table' AND name IN (
                    'hydration_logs',
                    'auto_improvements',
                    'mind_soul_audits',
                    'custom_agent_records',
                    'custom_agent_checklists',
                    'agent_undo_journal',
                    'task_cycle_completions',
                    'email_rules',
                    'sdd_specs',
                    'legal_acknowledgments'
                )
                """
            )
            row = cursor.fetchone()
        needs_schema = int(row[0] if row else 0) < 10
        if not needs_schema:
            try:
                cursor.execute("PRAGMA table_info(tasks)")
                t_cols = {r["name"] for r in cursor.fetchall()}
                if "notes" not in t_cols or "cycle_key" not in t_cols:
                    needs_schema = True
                if not needs_schema:
                    cursor.execute("PRAGMA table_info(classified_emails)")
                    e_cols = {r["name"] for r in cursor.fetchall()}
                    if "draft_id" not in e_cols or "urgency_score" not in e_cols or "moved_to_label" not in e_cols:
                        needs_schema = True
                if not needs_schema:
                    cursor.execute("PRAGMA table_info(feature_backlog)")
                    b_cols = {r["name"] for r in cursor.fetchall()}
                    if "backlog_code" not in b_cols or "github_user" not in b_cols or "sdd_spec_id" not in b_cols:
                        needs_schema = True
            except Exception:
                needs_schema = True
        if needs_schema:
            self._create_schema(conn)
        try:
            st_after = resolved.stat()
            if st_after.st_size > 0:
                if len(_VERIFIED_SCHEMA_PATHS) >= 64:
                    _VERIFIED_SCHEMA_PATHS.clear()
                _VERIFIED_SCHEMA_PATHS[path_key] = (
                    id(conn),
                    getattr(st_after, "st_ino", 0),
                    getattr(st_after, "st_ctime_ns", 0),
                )
        except Exception:
            pass
        return conn

    def _init_db(self):
        with self._get_connection() as conn:
            if not is_test_environment():
                self._purge_leaked_unit_test_rows(conn)
        if not is_test_environment() and self.db_path == DB_PATH and hasattr(self, "sync_ux_roadmap_backlog"):
            try:
                getattr(self, "sync_ux_roadmap_backlog")()
            except Exception as e:
                logger.warning("Backlog sync non-fatal warning on %s: %s", self.db_path, e)
        try:
            from fleet.core.db.migrations import apply_migrations
            apply_migrations(self.db_path)
        except Exception as e:
            logger.warning("Database migration non-fatal warning on %s: %s", self.db_path, e, exc_info=True)

    def _purge_leaked_unit_test_rows(self, conn: sqlite3.Connection) -> None:
        """
        Proactively purges any unit-test fixture rows (e.g. 'Discord Integration Bot',
        'Zinc Sulfate 50mg', 'Test Task', 'E2E Deep Verification', 'msg_001'..'msg_007',
        'test_vault_secret', 'Check my code while busy', etc.) if they ever leaked
        into a non-test database.
        """
        try:
            with conn:
                conn.execute(
                    "DELETE FROM feature_backlog WHERE LOWER(TRIM(title)) IN ('discord integration bot', 'test feature', 'unit test feature', 'sample backlog item', 'e2e test feature') OR LOWER(TRIM(title)) LIKE 'unit test feature%' OR LOWER(TRIM(title)) LIKE 'e2e test feature%'"
                )
                conn.execute(
                    "DELETE FROM medications WHERE LOWER(TRIM(name)) IN ('zinc sulfate 50mg', 'test med', 'unit test med')"
                )
                conn.execute(
                    "DELETE FROM medication_logs WHERE medication_id NOT IN (SELECT id FROM medications)"
                )
                conn.execute(
                    """
                    DELETE FROM tasks
                    WHERE LOWER(TRIM(COALESCE(source, ''))) IN (
                        'test', 'unittest', 'pytest', 'testagent', 'e2e_test', 'test_runner', 'github_pipeline_sentinel'
                    )
                    OR LOWER(TRIM(title)) IN (
                        'test task', 'test mcp', 'mcp direct task', 'server task',
                        'quarterly workstation audit', 'clean desk', 'buy groceries',
                        'submit tax return', 'urgent security patch', 'routine system sweep',
                        'low priority item', 'empty desc task', 'complete unit test suite',
                        'simulated dry run task', 'renew annual car insurance policy before expiry',
                        'failing job', 'stuck task', 'unauthorized task', 'e2e deep verification',
                        'review daily priorities & goals', 'hydration & afternoon stretch'
                    )
                    OR LOWER(title) LIKE '%test task%'
                    OR LOWER(title) LIKE '%e2e deep verification%'
                    OR LOWER(title) LIKE '%unauthorized task%'
                    OR LOWER(title) LIKE '[github sentinel]%'
                    OR LOWER(COALESCE(description, '')) LIKE '%pytest failure tests/%'
                    """
                )
                conn.execute(
                    """
                    DELETE FROM classified_emails
                    WHERE message_id IN ('msg_001', 'msg_002', 'msg_003', 'msg_004', 'msg_005', 'msg_006', 'msg_007')
                    OR LOWER(message_id) LIKE 'test_%'
                    OR LOWER(sender) IN ('promotions@retailbrand.com', 'sarah chen <sarah.chen@company.com>')
                    """
                )
                conn.execute(
                    """
                    DELETE FROM unsubscribed_emails
                    WHERE message_id IN ('msg_001', 'msg_002', 'msg_003', 'msg_004', 'msg_005', 'msg_006', 'msg_007')
                    OR LOWER(message_id) LIKE 'test_%'
                    OR LOWER(sender) = 'promotions@retailbrand.com'
                    """
                )
                conn.execute(
                    """
                    DELETE FROM settings
                    WHERE key IN ('test_vault_secret', 'test_key', 'unit_test_setting')
                    OR LOWER(key) LIKE 'test_%'
                    """
                )
                conn.execute(
                    """
                    DELETE FROM chat_queue
                    WHERE TRIM(prompt) IN (
                        'Check my code while busy',
                        'Please inspect the attached image(s).',
                        'New prompt when out of tokens',
                        'Pending prompt during token limit',
                        'Research 5 should queue',
                        'Research 3 dispatched directly',
                        'Inspect UI'
                    )
                    OR (status = 'cancelled' AND prompt LIKE '%insurance_policy_sentinel%')
                    """
                )
                conn.execute(
                    """
                    DELETE FROM token_preservation_vault
                    WHERE reason IN (
                        'Test quota limit',
                        'Rate quota 429',
                        'Simulated token exhaustion',
                        'Token limit exhausted',
                        'Token limit reached before dispatching queue',
                        'Quota error: '
                    )
                    """
                )
                conn.execute(
                    """
                    DELETE FROM activity_logs
                    WHERE LOWER(TRIM(COALESCE(agent, ''))) IN (
                        'testagent', 'e2e_test', 'pytest', 'testrunner', 'tester', 'test_suite',
                        'scheduler:broken', 'scheduler:custom_agent', 'scheduler:renewal_sentinel_2',
                        'scheduler:renewal_sentinel', 'scheduler:insurance_policy_sentinel',
                        'notesagent', 'tokenmonitor', 'queueworker', 'parallelagent'
                    )
                    OR LOWER(TRIM(COALESCE(action, ''))) IN ('test_run', 'run_test_suite', 'schedule_fail')
                    OR LOWER(COALESCE(details, '')) LIKE '%[source: github_pipeline_sentinel]%'
                    OR LOWER(COALESCE(details, '')) LIKE '%test task%'
                    OR LOWER(COALESCE(details, '')) LIKE '%e2e deep verification%'
                    """
                )
        except Exception:
            pass
    def _create_schema(self, conn: sqlite3.Connection):
        try:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.execute("PRAGMA synchronous = NORMAL")
        except Exception:
            pass
        with conn:
            cursor = conn.cursor()

            # Tasks table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    description TEXT DEFAULT '',
                    source TEXT DEFAULT 'Manual',
                    priority TEXT DEFAULT 'P2',
                    status TEXT DEFAULT 'pending',
                    due_date TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    assigned_agent TEXT DEFAULT 'AgendaAgent',
                    cycle_key TEXT DEFAULT '',
                    notes TEXT DEFAULT ''
                )
            """)

            # Auto-migrate tasks table for source / cycle_key / notes columns if missing
            try:
                cursor.execute("PRAGMA table_info(tasks)")
                task_cols = [row["name"] for row in cursor.fetchall()]
                if "source" not in task_cols:
                    cursor.execute("ALTER TABLE tasks ADD COLUMN source TEXT DEFAULT 'Manual'")
                if "cycle_key" not in task_cols:
                    cursor.execute("ALTER TABLE tasks ADD COLUMN cycle_key TEXT DEFAULT ''")
                if "notes" not in task_cols:
                    cursor.execute("ALTER TABLE tasks ADD COLUMN notes TEXT DEFAULT ''")
            except Exception:
                pass

            # Per-Cycle Completion History for Recurring (Monthly / Yearly) Action Items
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS task_cycle_completions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id INTEGER NOT NULL,
                    task_title TEXT NOT NULL,
                    cadence TEXT NOT NULL,
                    cycle_key TEXT NOT NULL,
                    completed_at TEXT NOT NULL,
                    notes TEXT DEFAULT '',
                    UNIQUE(task_id, cycle_key)
                )
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_task_cycle_completions_task_cycle
                ON task_cycle_completions (task_id, cycle_key DESC)
            """)

            # User & Agent Memories (Personal preferences, habits, facts)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    category TEXT NOT NULL,
                    key TEXT UNIQUE NOT NULL,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)

            # Activity Logs
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS activity_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    agent TEXT NOT NULL,
                    action TEXT NOT NULL,
                    details TEXT NOT NULL,
                    timestamp TEXT NOT NULL
                )
            """)

            # Notes / Second Brain table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS notes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    content TEXT NOT NULL,
                    tags TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)

            # Daily Routines & Habits table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS routines (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    time_target TEXT NOT NULL,
                    category TEXT DEFAULT 'general',
                    last_completed_date TEXT DEFAULT ''
                )
            """)

            # Seed default daily routines if empty
            cursor.execute("SELECT COUNT(*) as count FROM routines")
            if cursor.fetchone()["count"] == 0:
                default_routines = [
                    ("Morning Review & Coffee", "08:30", "morning"),
                    ("Deep Focus Work Session", "10:00", "focus"),
                    ("Lunch & Screen Break", "13:00", "wellness"),
                    ("Afternoon Task Sprint", "15:30", "focus"),
                    ("Evening Wrap-Up & Planning", "20:00", "evening"),
                ]
                cursor.executemany("""
                    INSERT INTO routines (title, time_target, category, last_completed_date)
                    VALUES (?, ?, ?, '')
                """, default_routines)

            # Automated Test Runs tracking
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS test_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    total_tests INTEGER NOT NULL,
                    passed_tests INTEGER NOT NULL,
                    failed_tests INTEGER NOT NULL,
                    pass_pct REAL NOT NULL,
                    coverage_pct REAL NOT NULL,
                    duration_sec REAL NOT NULL,
                    status TEXT NOT NULL,
                    details_json TEXT DEFAULT '{}'
                )
            """)

            # Settings / Key-Value Preferences
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
            """)

            # Persistent Zero-Token Prompt Response Cache
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS prompt_cache (
                    prompt_hash TEXT PRIMARY KEY,
                    prompt_text TEXT NOT NULL,
                    response_text TEXT NOT NULL,
                    hit_count INTEGER DEFAULT 0,
                    updated_at TEXT NOT NULL
                )
            """)

            # Chat Message Queue for Antigravity LLM execution
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS chat_queue (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    prompt TEXT NOT NULL,
                    images_json TEXT DEFAULT '[]',
                    model TEXT DEFAULT 'gemini-3.8-flash-high',
                    status TEXT DEFAULT 'queued',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)

            # Feature Backlog Management table (Multi-Developer GitHub-Attributed & SDD-Linked)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS feature_backlog (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    description TEXT DEFAULT '',
                    category TEXT DEFAULT 'Core',
                    priority TEXT DEFAULT 'P2',
                    status TEXT DEFAULT 'Idea',
                    target_version TEXT DEFAULT 'v1.4.0',
                    backlog_code TEXT DEFAULT '',
                    github_user TEXT DEFAULT 'macazaka',
                    developer_initials TEXT DEFAULT 'MZ',
                    github_issue_number INTEGER DEFAULT 0,
                    github_issue_url TEXT DEFAULT '',
                    github_milestone TEXT DEFAULT '',
                    github_pr_number INTEGER DEFAULT 0,
                    sdd_spec_id TEXT DEFAULT '',
                    github_sync_state TEXT DEFAULT 'local_only',
                    last_github_sync_at TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)
            cursor.execute("PRAGMA table_info(feature_backlog)")
            existing_bkl_cols = {r["name"] for r in cursor.fetchall()}
            _bkl_alter_statements = (
                ("backlog_code", "ALTER TABLE feature_backlog ADD COLUMN backlog_code TEXT DEFAULT ''"),
                ("github_user", "ALTER TABLE feature_backlog ADD COLUMN github_user TEXT DEFAULT 'macazaka'"),
                ("developer_initials", "ALTER TABLE feature_backlog ADD COLUMN developer_initials TEXT DEFAULT 'MZ'"),
                ("github_issue_number", "ALTER TABLE feature_backlog ADD COLUMN github_issue_number INTEGER DEFAULT 0"),
                ("github_issue_url", "ALTER TABLE feature_backlog ADD COLUMN github_issue_url TEXT DEFAULT ''"),
                ("github_milestone", "ALTER TABLE feature_backlog ADD COLUMN github_milestone TEXT DEFAULT ''"),
                ("github_pr_number", "ALTER TABLE feature_backlog ADD COLUMN github_pr_number INTEGER DEFAULT 0"),
                ("sdd_spec_id", "ALTER TABLE feature_backlog ADD COLUMN sdd_spec_id TEXT DEFAULT ''"),
                ("github_sync_state", "ALTER TABLE feature_backlog ADD COLUMN github_sync_state TEXT DEFAULT 'local_only'"),
                ("last_github_sync_at", "ALTER TABLE feature_backlog ADD COLUMN last_github_sync_at TEXT DEFAULT ''"),
            )
            for col_name, alter_sql in _bkl_alter_statements:
                if col_name not in existing_bkl_cols:
                    cursor.execute(alter_sql)

            cursor.execute("SELECT COUNT(*) as count FROM feature_backlog")
            if cursor.fetchone()["count"] == 0:
                now_str = datetime.now().isoformat()
                default_backlog = [
                    ("Voice Commands & Native TTS Audio Briefing", "Hands-free voice query input and spoken morning briefing audio generation.", "AI/LLM", "P1", "Planned", "v1.4.0", "BKL-MZ-macazaka-0001", "macazaka", "MZ", now_str, now_str),
                    ("Telegram & WhatsApp Remote Bot Interface", "Control Personal Fleet securely from mobile via bidirectional chat bot.", "Integration", "P1", "Planned", "v1.4.0", "BKL-MZ-macazaka-0002", "macazaka", "MZ", now_str, now_str),
                    ("Calendar & Google Meet Auto-Agenda Prep", "Analyze incoming calendar invites and automatically generate brief context notes.", "Automation", "P2", "In Progress", "v1.4.0", "BKL-MZ-macazaka-0003", "macazaka", "MZ", now_str, now_str),
                    ("Custom MCP Tool Creator UI", "Visual interface to define and test new MCP tool servers directly in dashboard.", "Core", "P2", "Idea", "v1.5.0", "BKL-MZ-macazaka-0004", "macazaka", "MZ", now_str, now_str),
                    ("Local Ollama Offline LLM Fine-Tuning", "Offline private local model fallback with LoRA fine-tuning on personal habits.", "AI/LLM", "P3", "Idea", "v2.0.0", "BKL-MZ-macazaka-0005", "macazaka", "MZ", now_str, now_str),
                ]
                cursor.executemany("""
                    INSERT INTO feature_backlog (title, description, category, priority, status, target_version, backlog_code, github_user, developer_initials, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, default_backlog)

            if not is_test_environment() and self.db_path == DB_PATH:
                from fleet.core.db.backlog import ALL_CANONICAL_BACKLOG_ITEMS
                now_str = datetime.now().isoformat()
                cursor.execute("SELECT title FROM feature_backlog")
                existing_titles = {str(row["title"]).strip() for row in cursor.fetchall()}
                for item in ALL_CANONICAL_BACKLOG_ITEMS:
                    title = item["title"].strip()
                    created_ts = item.get("created_at") or now_str
                    if title not in existing_titles:
                        cursor.execute(
                            """
                            INSERT INTO feature_backlog (title, description, category, priority, status, target_version, created_at, updated_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                title,
                                item["description"],
                                item["category"],
                                item["priority"],
                                item["status"],
                                item["target_version"],
                                created_ts,
                                now_str,
                            ),
                        )
                        existing_titles.add(title)

            # Backfill deterministic Multi-Developer Backlog Codes (BKL-<INITIALS>-<GH_USER>-<NNNN>)
            from fleet.core.db.backlog import (
                DEFAULT_GITHUB_USER,
                derive_developer_initials,
                format_multi_dev_backlog_code,
                sanitize_github_user,
            )
            cursor.execute(
                """
                SELECT id, github_user, developer_initials
                FROM feature_backlog
                WHERE COALESCE(TRIM(backlog_code), '') = ''
                """
            )
            missing_code_rows = cursor.fetchall()
            for mrow in missing_code_rows:
                rid = int(mrow["id"])
                gh_u = sanitize_github_user(mrow["github_user"] or DEFAULT_GITHUB_USER)
                ini = str(mrow["developer_initials"] or "").strip().upper() or derive_developer_initials(gh_u)
                bcode = format_multi_dev_backlog_code(rid, gh_u, ini)
                cursor.execute(
                    "UPDATE feature_backlog SET backlog_code = ?, github_user = ?, developer_initials = ? WHERE id = ?",
                    (bcode, gh_u, ini, rid),
                )

            # Unsubscribed Emails table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS unsubscribed_emails (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    message_id TEXT UNIQUE NOT NULL,
                    sender TEXT DEFAULT '',
                    subject TEXT DEFAULT '',
                    unsubscribe_url TEXT DEFAULT '',
                    unsubscribed_at TEXT NOT NULL
                )
            """)

            # Token Preservation Vault table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS token_preservation_vault (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    model TEXT NOT NULL,
                    tokens_used INTEGER DEFAULT 0,
                    token_limit INTEGER DEFAULT 1000000,
                    status TEXT DEFAULT 'exhausted',
                    reason TEXT DEFAULT 'Token limit reached or quota exhausted',
                    preserved_prompts_json TEXT DEFAULT '[]',
                    created_at TEXT NOT NULL
                )
            """)

            # Classified Emails Cache table (Incremental sync, Gmail folder moves, drafts & intelligence)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS classified_emails (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    message_id TEXT UNIQUE NOT NULL,
                    subject TEXT DEFAULT '',
                    sender TEXT DEFAULT '',
                    snippet TEXT DEFAULT '',
                    body TEXT DEFAULT '',
                    category_id INTEGER DEFAULT 4,
                    category_name TEXT DEFAULT 'Ignore',
                    reason TEXT DEFAULT '',
                    can_unsubscribe INTEGER DEFAULT 0,
                    unsubscribe_url TEXT DEFAULT '',
                    unsubscribe_type TEXT DEFAULT '',
                    unsubscribed INTEGER DEFAULT 0,
                    received_date TEXT DEFAULT '',
                    thread_id TEXT DEFAULT '',
                    rfc_message_id TEXT DEFAULT '',
                    urgency_score INTEGER DEFAULT 30,
                    priority_tier TEXT DEFAULT 'Normal',
                    reply_by_hours INTEGER DEFAULT 0,
                    extracted_intel_json TEXT DEFAULT '{}',
                    moved_to_label TEXT DEFAULT '',
                    moved_at TEXT DEFAULT '',
                    draft_id TEXT DEFAULT '',
                    draft_subject TEXT DEFAULT '',
                    draft_body TEXT DEFAULT '',
                    draft_tone TEXT DEFAULT 'professional',
                    draft_synced_to_gmail INTEGER DEFAULT 0,
                    followup_status TEXT DEFAULT 'none',
                    snoozed_until TEXT DEFAULT '',
                    is_vip INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)

            # Auto-migrate existing classified_emails table with new intelligence & draft columns
            cursor.execute("PRAGMA table_info(classified_emails)")
            existing_email_cols = {r["name"] for r in cursor.fetchall()}
            email_col_migrations = (
                ("thread_id", "ALTER TABLE classified_emails ADD COLUMN thread_id TEXT DEFAULT ''"),
                ("rfc_message_id", "ALTER TABLE classified_emails ADD COLUMN rfc_message_id TEXT DEFAULT ''"),
                ("urgency_score", "ALTER TABLE classified_emails ADD COLUMN urgency_score INTEGER DEFAULT 30"),
                ("priority_tier", "ALTER TABLE classified_emails ADD COLUMN priority_tier TEXT DEFAULT 'Normal'"),
                ("reply_by_hours", "ALTER TABLE classified_emails ADD COLUMN reply_by_hours INTEGER DEFAULT 0"),
                ("extracted_intel_json", "ALTER TABLE classified_emails ADD COLUMN extracted_intel_json TEXT DEFAULT '{}'"),
                ("moved_to_label", "ALTER TABLE classified_emails ADD COLUMN moved_to_label TEXT DEFAULT ''"),
                ("moved_at", "ALTER TABLE classified_emails ADD COLUMN moved_at TEXT DEFAULT ''"),
                ("draft_id", "ALTER TABLE classified_emails ADD COLUMN draft_id TEXT DEFAULT ''"),
                ("draft_subject", "ALTER TABLE classified_emails ADD COLUMN draft_subject TEXT DEFAULT ''"),
                ("draft_body", "ALTER TABLE classified_emails ADD COLUMN draft_body TEXT DEFAULT ''"),
                ("draft_tone", "ALTER TABLE classified_emails ADD COLUMN draft_tone TEXT DEFAULT 'professional'"),
                ("draft_synced_to_gmail", "ALTER TABLE classified_emails ADD COLUMN draft_synced_to_gmail INTEGER DEFAULT 0"),
                ("followup_status", "ALTER TABLE classified_emails ADD COLUMN followup_status TEXT DEFAULT 'none'"),
                ("snoozed_until", "ALTER TABLE classified_emails ADD COLUMN snoozed_until TEXT DEFAULT ''"),
                ("is_vip", "ALTER TABLE classified_emails ADD COLUMN is_vip INTEGER DEFAULT 0"),
            )
            for col_name, alter_sql in email_col_migrations:
                if col_name not in existing_email_cols:
                    try:
                        cursor.execute(alter_sql)
                    except Exception:
                        pass

            # Self-learning VIP & custom email classification / routing rules
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS email_rules (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    match_type TEXT NOT NULL DEFAULT 'sender',
                    match_value TEXT NOT NULL,
                    target_category_id INTEGER NOT NULL DEFAULT 1,
                    target_category_name TEXT NOT NULL DEFAULT 'Respond',
                    is_vip INTEGER DEFAULT 0,
                    auto_move INTEGER DEFAULT 1,
                    auto_draft INTEGER DEFAULT 0,
                    hit_count INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(match_type, match_value)
                )
            """)

            # Health: Medications & Supplements schedule
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS medications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    dosage TEXT DEFAULT '',
                    schedule_time TEXT DEFAULT '09:00',
                    frequency TEXT DEFAULT 'Daily',
                    instructions TEXT DEFAULT '',
                    active INTEGER DEFAULT 1,
                    created_at TEXT NOT NULL
                )
            """)

            # Seed default medications if table is empty
            cursor.execute("SELECT COUNT(*) as count FROM medications")
            if cursor.fetchone()["count"] == 0:
                now_str = datetime.now().isoformat()
                default_meds = [
                    ("Vitamin D3 60,000 IU", "1 Capsule", "09:00", "Weekly", "Take with milk or breakfast", 1, now_str),
                    ("Omega-3 Fish Oil (EPA/DHA)", "1000 mg", "13:30", "Daily", "Take immediately after lunch", 1, now_str),
                    ("Multivitamin & Zinc", "1 Tablet", "20:30", "Daily", "Take after dinner with water", 1, now_str),
                ]
                cursor.executemany("""
                    INSERT INTO medications (name, dosage, schedule_time, frequency, instructions, active, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, default_meds)

            # Health: Daily Medication Intake Logs
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS medication_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    medication_id INTEGER NOT NULL,
                    date TEXT NOT NULL,
                    status TEXT DEFAULT 'taken',
                    taken_at TEXT NOT NULL,
                    UNIQUE(medication_id, date)
                )
            """)

            # Health: Daily Hydration Tracker Logs
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS hydration_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date TEXT UNIQUE NOT NULL,
                    glasses INTEGER DEFAULT 0,
                    amount_ml INTEGER DEFAULT 0,
                    goal_ml INTEGER DEFAULT 2500,
                    last_drank_at TEXT DEFAULT '',
                    updated_at TEXT NOT NULL
                )
            """)

            # Health: Health Metrics & Vitals History (for trend charts)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS health_metrics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date TEXT NOT NULL,
                    metric_type TEXT NOT NULL,
                    value REAL NOT NULL,
                    unit TEXT DEFAULT '',
                    notes TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                )
            """)

            # Offline Event Spool (ROB-15)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS offline_spool (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    target TEXT NOT NULL,
                    action TEXT NOT NULL,
                    payload_json TEXT DEFAULT '{}',
                    retry_count INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL,
                    status TEXT DEFAULT 'pending'
                )
            """)

            # Seed historical 7-day health trend metrics if empty
            cursor.execute("SELECT COUNT(*) as count FROM health_metrics")
            if cursor.fetchone()["count"] == 0:
                from datetime import timedelta
                base_date = datetime.now()
                sample_trends = []
                history_data = [
                    (6, 2250, 7.2, 7800, 71),
                    (5, 2500, 7.8, 9200, 68),
                    (4, 2000, 6.5, 6400, 74),
                    (3, 2750, 8.0, 10500, 67),
                    (2, 2500, 7.4, 8900, 69),
                    (1, 2250, 7.1, 8100, 70),
                    (0, 1750, 7.5, 6800, 68),
                ]
                for days_ago, water, sleep, steps, hr in history_data:
                    dt = (base_date - timedelta(days=days_ago)).strftime("%Y-%m-%d")
                    now_iso = datetime.now().isoformat()
                    sample_trends.extend([
                        (dt, "water_ml", float(water), "ml", "Daily hydration", now_iso),
                        (dt, "sleep_hours", float(sleep), "hrs", "Night sleep", now_iso),
                        (dt, "steps", float(steps), "steps", "Daily pedometer", now_iso),
                        (dt, "resting_hr", float(hr), "bpm", "Resting heart rate", now_iso),
                    ])
                cursor.executemany("""
                    INSERT INTO health_metrics (date, metric_type, value, unit, notes, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, sample_trends)

            # Auto-Improvements Table for autonomous self-healing log triage
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS auto_improvements (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    scan_id TEXT NOT NULL,
                    issue_type TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    description TEXT NOT NULL,
                    action_taken TEXT NOT NULL,
                    status TEXT NOT NULL,
                    metrics_before TEXT DEFAULT '{}',
                    metrics_after TEXT DEFAULT '{}',
                    created_at TEXT NOT NULL
                )
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_auto_improvements_created
                ON auto_improvements(created_at)
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_auto_improvements_type_status
                ON auto_improvements(issue_type, status)
            """)

            # Cognitive Mind Tables (Brain, Consciousness, Subconsciousness, Soul)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS mind_critiques (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    agent TEXT NOT NULL,
                    action TEXT NOT NULL,
                    critique_score REAL NOT NULL,
                    critique_notes TEXT NOT NULL,
                    corrective_action TEXT DEFAULT '',
                    input_summary TEXT DEFAULT '',
                    output_summary TEXT DEFAULT '',
                    confidence REAL DEFAULT 1.0,
                    created_at TEXT NOT NULL
                )
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_mind_critiques_created
                ON mind_critiques(created_at)
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS mind_dream_insights (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    insight_type TEXT NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    source_events_count INTEGER DEFAULT 0,
                    confidence REAL DEFAULT 1.0,
                    actionable_recommendation TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                )
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_mind_dream_created
                ON mind_dream_insights(created_at)
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS mind_soul_audits (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    audit_id TEXT NOT NULL,
                    alignment_score REAL NOT NULL,
                    violations_count INTEGER DEFAULT 0,
                    violations_json TEXT DEFAULT '[]',
                    recommendations_json TEXT DEFAULT '[]',
                    summary TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_mind_soul_created
                ON mind_soul_audits(created_at)
            """)

            # Custom Agent Structured Records & Runs (Phase 1 Zero-Code Agent Studio)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS custom_agent_records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    agent_id TEXT NOT NULL,
                    record_type TEXT DEFAULT 'entry',
                    title TEXT NOT NULL,
                    data_json TEXT DEFAULT '{}',
                    status TEXT DEFAULT 'ok',
                    due_date TEXT DEFAULT '',
                    numeric_value REAL DEFAULT 0.0,
                    created_at TEXT NOT NULL
                )
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_custom_agent_records_agent
                ON custom_agent_records(agent_id, created_at DESC)
            """)

            # Custom Agent Persistent Daily Checklists & Streaks
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS custom_agent_checklists (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    agent_id TEXT NOT NULL,
                    item_key TEXT NOT NULL,
                    label TEXT NOT NULL,
                    checked INTEGER DEFAULT 0,
                    last_checked_date TEXT DEFAULT '',
                    streak INTEGER DEFAULT 0,
                    UNIQUE(agent_id, item_key)
                )
            """)

            # UX-08: Agent Time-Machine & Transactional Undo Journal
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS agent_undo_journal (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    agent_id TEXT NOT NULL,
                    operation TEXT NOT NULL,
                    target_table TEXT NOT NULL,
                    target_id TEXT DEFAULT '',
                    prior_state_json TEXT DEFAULT '{}',
                    new_state_json TEXT DEFAULT '{}',
                    reverted INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL
                )
            """)

            # SDD Governance, Gate Approvals, RL Episodes, Hook Audit & Weekly Legal Gate
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS sdd_specs (
                    spec_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    track TEXT NOT NULL CHECK(track IN ('full_sdd', 'lite_sdd')),
                    stage TEXT NOT NULL,
                    risk_tier TEXT NOT NULL DEFAULT 'low',
                    traceability_pct REAL NOT NULL DEFAULT 0.0,
                    gnn_risk_score REAL NOT NULL DEFAULT 0.0,
                    manifest_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS sdd_gate_approvals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    spec_id TEXT NOT NULL,
                    stage_from TEXT NOT NULL,
                    stage_to TEXT NOT NULL,
                    decision TEXT NOT NULL CHECK(decision IN ('approved', 'revision_requested', 'emergency_override')),
                    approver TEXT NOT NULL,
                    notes TEXT NOT NULL DEFAULT '',
                    expires_at_utc TEXT DEFAULT NULL,
                    hmac_signature TEXT NOT NULL,
                    created_at_utc TEXT NOT NULL
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS sdd_rl_episodes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    spec_id TEXT NOT NULL,
                    stage TEXT NOT NULL,
                    strategy_arm TEXT NOT NULL,
                    context_json TEXT NOT NULL,
                    reward_total REAL NOT NULL,
                    reward_breakdown_json TEXT NOT NULL,
                    created_at_utc TEXT NOT NULL
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS sdd_hook_audit (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    hook_event TEXT NOT NULL,
                    tool_name TEXT NOT NULL DEFAULT '',
                    target_path TEXT NOT NULL DEFAULT '',
                    hook_mode TEXT NOT NULL,
                    decision TEXT NOT NULL,
                    reason TEXT NOT NULL DEFAULT '',
                    latency_ms REAL NOT NULL DEFAULT 0.0,
                    spec_id TEXT NOT NULL DEFAULT '',
                    created_at_utc TEXT NOT NULL
                )
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_sdd_hook_created
                ON sdd_hook_audit(created_at_utc DESC)
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS legal_acknowledgments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    disclaimer_version TEXT NOT NULL,
                    disclaimer_sha256 TEXT NOT NULL,
                    acknowledged_at_utc TEXT NOT NULL,
                    expires_at_utc TEXT NOT NULL,
                    confirmation_statement TEXT NOT NULL,
                    client_surface TEXT NOT NULL DEFAULT 'afcc_web',
                    hmac_signature TEXT NOT NULL
                )
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_legal_ack_exp
                ON legal_acknowledgments(id DESC, expires_at_utc)
            """)

            conn.commit()

    def record_agent_undo_entry(
        self,
        agent_id: str,
        operation: str,
        target_table: str,
        target_id: str = "",
        prior_state: Optional[Dict[str, Any]] = None,
        new_state: Optional[Dict[str, Any]] = None,
    ) -> int:
        """Records a reversible mutation snapshot in `agent_undo_journal` (capped at 200 rows)."""
        now_iso = datetime.now().isoformat()
        with self._get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO agent_undo_journal
                    (agent_id, operation, target_table, target_id, prior_state_json, new_state_json, reverted, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 0, ?)
                """,
                (
                    agent_id,
                    operation,
                    target_table,
                    str(target_id),
                    json.dumps(prior_state or {}),
                    json.dumps(new_state or {}),
                    now_iso,
                ),
            )
            rowid = int(cur.lastrowid or 0)
            cur.execute(
                """
                DELETE FROM agent_undo_journal
                WHERE id NOT IN (SELECT id FROM agent_undo_journal ORDER BY id DESC LIMIT 200)
                """
            )
            conn.commit()
            return rowid

    def list_agent_undo_journal(self, limit: int = 30, include_reverted: bool = False) -> List[Dict[str, Any]]:
        """Lists recent entries in `agent_undo_journal`."""
        with self._get_connection() as conn:
            cur = conn.cursor()
            if include_reverted:
                cur.execute(
                    "SELECT * FROM agent_undo_journal ORDER BY id DESC LIMIT ?",
                    (int(limit),),
                )
            else:
                cur.execute(
                    "SELECT * FROM agent_undo_journal WHERE reverted = 0 ORDER BY id DESC LIMIT ?",
                    (int(limit),),
                )
            rows = []
            for r in cur.fetchall():
                d = dict(r)
                try:
                    d["prior_state"] = json.loads(d.get("prior_state_json") or "{}")
                except Exception:
                    d["prior_state"] = {}
                try:
                    d["new_state"] = json.loads(d.get("new_state_json") or "{}")
                except Exception:
                    d["new_state"] = {}
                rows.append(d)
            return rows

    def undo_agent_mutation(self, journal_id: Optional[int] = None) -> Dict[str, Any]:
        """
        Reverts a specific `journal_id` (or the latest unreverted entry if omitted)
        in `agent_undo_journal` atomically ($0.00 / 0 tokens).
        """
        with self._get_connection() as conn:
            cur = conn.cursor()
            if journal_id is not None:
                cur.execute("SELECT * FROM agent_undo_journal WHERE id = ?", (int(journal_id),))
            else:
                cur.execute("SELECT * FROM agent_undo_journal WHERE reverted = 0 ORDER BY id DESC LIMIT 1")
            row = cur.fetchone()
            if not row:
                return {"status": "error", "message": "Undo journal entry not found."}
            entry = dict(row)
            if int(entry.get("reverted") or 0) == 1:
                return {"status": "error", "message": f"Journal entry #{entry['id']} was already undone."}

            op = str(entry.get("operation") or "")
            tbl = str(entry.get("target_table") or "")
            tid = str(entry.get("target_id") or "")
            prior = json.loads(entry.get("prior_state_json") or "{}")

            if tbl == "tasks":
                if op == "add_task" and tid.isdigit():
                    cur.execute("DELETE FROM tasks WHERE id = ?", (int(tid),))
                elif op in ("complete_task", "update_task") and tid.isdigit() and prior:
                    cur.execute(
                        "UPDATE tasks SET status = ?, priority = ?, title = ?, description = ? WHERE id = ?",
                        (
                            prior.get("status", "pending"),
                            prior.get("priority", "P2"),
                            prior.get("title", ""),
                            prior.get("description", ""),
                            int(tid),
                        ),
                    )
                elif op == "delete_task" and prior:
                    cur.execute(
                        """
                        INSERT OR REPLACE INTO tasks (id, title, description, priority, status, due_date, assigned_agent, source, created_at, completed_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            prior.get("id"),
                            prior.get("title", ""),
                            prior.get("description", ""),
                            prior.get("priority", "P2"),
                            prior.get("status", "pending"),
                            prior.get("due_date"),
                            prior.get("assigned_agent", "system"),
                            prior.get("source", "Manual"),
                            prior.get("created_at", datetime.now().isoformat()),
                            prior.get("completed_at"),
                        ),
                    )
            elif tbl == "settings" and tid:
                if prior.get("existed"):
                    cur.execute(
                        "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                        (tid, str(prior.get("value") or "")),
                    )
                else:
                    cur.execute("DELETE FROM settings WHERE key = ?", (tid,))
            elif tbl == "feature_backlog" and tid.isdigit() and prior:
                cur.execute(
                    "UPDATE feature_backlog SET status = ?, priority = ?, target_version = ?, updated_at = ? WHERE id = ?",
                    (
                        prior.get("status", "Planned"),
                        prior.get("priority", "P2"),
                        prior.get("target_version", "v2.0.0"),
                        datetime.now().isoformat(),
                        int(tid),
                    ),
                )

            cur.execute("UPDATE agent_undo_journal SET reverted = 1 WHERE id = ?", (int(entry["id"]),))
            conn.commit()
            return {
                "status": "ok",
                "journal_id": int(entry["id"]),
                "agent_id": entry.get("agent_id"),
                "operation": op,
                "target_table": tbl,
                "target_id": tid,
                "message": f"Reverted {entry.get('agent_id')}.{op} on {tbl} ({tid}).",
            }

    def set_encrypted_setting(self, key: str, plaintext_value: str) -> None:
        """Encrypts a sensitive setting value at rest using the DPAPI Crypto Vault before saving to SQLite."""
        from fleet.core.crypto_vault import encrypt_sensitive_text
        enc_val = encrypt_sensitive_text(plaintext_value)
        with self._get_connection() as conn:
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, enc_val),
            )
            conn.commit()

    def get_encrypted_setting(self, key: str, default: str = "") -> str:
        """Reads and transparently decrypts an encrypted setting from SQLite."""
        from fleet.core.crypto_vault import decrypt_sensitive_text
        with self._get_connection() as conn:
            row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
            if not row:
                return default
            return decrypt_sensitive_text(row["value"])

