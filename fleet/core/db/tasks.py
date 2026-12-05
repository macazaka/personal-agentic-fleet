"""
Tasks & Routines domain repository mixin for FleetDatabase.
"""

import calendar
import json
import os
import re
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, TYPE_CHECKING

if TYPE_CHECKING:
    from fleet.core.db.base import BaseDatabase
    _DbBase = BaseDatabase
else:
    _DbBase = object

_MONTH_NAME_TO_NUM: Dict[str, int] = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}
_MONTH_SHORT_NAMES = ("", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
_MONTH_FULL_NAMES = ("", "January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
_LEADING_DUE_DATE_RE = re.compile(
    r"^(By\s+)?(\d{1,2})\s+(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t|tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+(\d{4})\b",
    re.IGNORECASE,
)
_MONTH_YEAR_TAG_RE = re.compile(
    r"\(Month:\s*[A-Za-z]+\s*[•\-]\s*Year:\s*\d{4}\)",
    re.IGNORECASE,
)
_RANGE_TAG_RE = re.compile(
    r"\(1st[–\-]\d{1,2}\s+[A-Za-z]+\s+\d{4}\)",
    re.IGNORECASE,
)
_MONTHLY_PAREN_RE = re.compile(
    r"Monthly\s*\(\s*(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t|tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+(\d{4})\s*\)",
    re.IGNORECASE,
)


def _extract_month_cycle_from_text(due_date: Optional[str]) -> Optional[Tuple[int, int]]:
    """Extracts (year, month) from the primary due-date clause of a recurring Monthly task."""
    raw = str(due_date or "").strip()
    if not raw:
        return None
    m = _LEADING_DUE_DATE_RE.search(raw)
    if m:
        month_num = _MONTH_NAME_TO_NUM.get(m.group(3).lower())
        year_num = int(m.group(4))
        if month_num and 2000 <= year_num <= 2100:
            return (year_num, month_num)
    m_tag = re.search(r"Month:\s*([A-Za-z]+)\s*[•\-]\s*Year:\s*(\d{4})", raw, re.IGNORECASE)
    if m_tag:
        month_num = _MONTH_NAME_TO_NUM.get(m_tag.group(1).lower())
        year_num = int(m_tag.group(2))
        if month_num and 2000 <= year_num <= 2100:
            return (year_num, month_num)
    m_mp = _MONTHLY_PAREN_RE.search(raw)
    if m_mp:
        month_num = _MONTH_NAME_TO_NUM.get(m_mp.group(1).lower())
        year_num = int(m_mp.group(2))
        if month_num and 2000 <= year_num <= 2100:
            return (year_num, month_num)
    return None


def _extract_iso_ym(iso_str: Optional[str]) -> Optional[Tuple[int, int]]:
    raw = str(iso_str or "").strip()
    if len(raw) >= 7 and raw[4] == "-":
        try:
            y = int(raw[:4])
            m = int(raw[5:7])
            if 2000 <= y <= 2100 and 1 <= m <= 12:
                return (y, m)
        except Exception:
            pass
    return None


def _advance_monthly_due_date(due_date: Optional[str], target_year: int, target_month: int) -> Optional[str]:
    """
    Advances a Monthly task's due_date string into (target_year, target_month), preserving:
      - End-of-month rules (e.g. 'By 30 Nov 2026' -> 'By 31 Dec 2026', 'By 28 Feb 2027')
      - Fixed day-of-month rules (e.g. '04 Nov 2026 (4th of every month)' -> '04 Dec 2026 (4th of every month)')
      - '(Month: <Full> • Year: <YYYY>)' and '(1st–<LastDay> <Short> <YYYY>)' tags
      - Secondary suffixes like '• GoDaddy (domain): Jan 2027' untouched.
    """
    raw = str(due_date or "").strip()
    if not raw:
        return None
    target_last_day = calendar.monthrange(target_year, target_month)[1]
    t_short = _MONTH_SHORT_NAMES[target_month]
    t_full = _MONTH_FULL_NAMES[target_month]

    def _replace_leading(match: re.Match) -> str:
        prefix = match.group(1) or ""
        orig_day = int(match.group(2))
        orig_month = _MONTH_NAME_TO_NUM.get(match.group(3).lower(), target_month)
        orig_year = int(match.group(4))
        orig_last_day = calendar.monthrange(orig_year, orig_month)[1]
        # Treat 'By <end-of-month>' as end-of-month for the target month; otherwise clamp fixed day safely
        if prefix.strip().lower() == "by" and orig_day >= orig_last_day:
            new_day = target_last_day
        else:
            new_day = min(orig_day, target_last_day)
        day_str = f"{new_day:02d}" if (len(match.group(2)) == 2 or new_day < 10) else str(new_day)
        return f"{prefix}{day_str} {t_short} {target_year}"

    updated = _LEADING_DUE_DATE_RE.sub(_replace_leading, raw, count=1)
    updated = _MONTH_YEAR_TAG_RE.sub(f"(Month: {t_full} • Year: {target_year})", updated, count=1)
    updated = _RANGE_TAG_RE.sub(f"(1st–{target_last_day} {t_short} {target_year})", updated, count=1)
    updated = _MONTHLY_PAREN_RE.sub(f"Monthly ({t_full} {target_year})", updated, count=1)
    return updated


def _advance_yearly_due_date(due_date: Optional[str], target_year: int) -> Optional[str]:
    """Advances explicit year tokens in a completed Yearly task's due_date to target_year."""
    raw = str(due_date or "").strip()
    if not raw:
        return None
    m = _LEADING_DUE_DATE_RE.search(raw)
    if m:
        orig_year = int(m.group(4))
        if orig_year < target_year:
            orig_day = int(m.group(2))
            orig_month = _MONTH_NAME_TO_NUM.get(m.group(3).lower(), 1)
            clamped_day = min(orig_day, calendar.monthrange(target_year, orig_month)[1])
            day_str = f"{clamped_day:02d}" if len(m.group(2)) == 2 else str(clamped_day)
            prefix = m.group(1) or ""
            updated = _LEADING_DUE_DATE_RE.sub(
                f"{prefix}{day_str} {_MONTH_SHORT_NAMES[orig_month]} {target_year}",
                raw,
                count=1,
            )
            updated = re.sub(r"Year:\s*\d{4}", f"Year: {target_year}", updated, count=1)
            return updated
    if re.search(r"\b20\d{2}\b", raw):
        return re.sub(r"\b20\d{2}\b", str(target_year), raw)
    return raw


class TasksMixin(_DbBase):
    # --- Task Operations ---
    def add_task(self, title: str, description: str = "", priority: str = "P2",
                 due_date: Optional[str] = None, assigned_agent: str = "AgendaAgent",
                 source: Optional[str] = None, notes: str = "") -> int:
        now_dt = datetime.now()
        now = now_dt.isoformat()
        clean_title = (title or "").strip()
        clean_desc = (description or "").strip()
        clean_notes = (notes or "").strip()
        task_source = (source or assigned_agent or "Manual").strip()
        src_low = task_source.lower()
        init_cycle = (
            now_dt.strftime("%Y-%m") if src_low == "monthly"
            else (str(now_dt.year) if src_low == "yearly" else "")
        )

        # In production workstation mode, strictly reject unit test or CI sentinel task pollution
        from fleet.core.db.base import is_test_environment
        s_low = task_source.lower()
        t_low = clean_title.lower()
        d_low = clean_desc.lower()
        if not is_test_environment() or os.environ.get("FLEET_PRODUCTION_SERVER") == "1":
            if (
                s_low in ("test", "e2e_test", "testagent", "pytest", "unittest", "test_runner", "github_pipeline_sentinel")
                or "e2e deep" in t_low
                or t_low.startswith("[github sentinel]")
                or "pytest failure tests/" in d_low
                or t_low in (
                    "test task", "test mcp", "mcp direct task", "server task",
                    "quarterly workstation audit", "clean desk", "buy groceries",
                    "submit tax return", "urgent security patch", "routine system sweep",
                    "low priority item", "empty desc task", "complete unit test suite",
                    "simulated dry run task", "failing job", "stuck task", "unauthorized task",
                )
            ):
                return -1

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO tasks (title, description, source, priority, status, due_date, created_at, updated_at, assigned_agent, cycle_key, notes)
                VALUES (?, ?, ?, ?, 'pending', ?, ?, ?, ?, ?, ?)
            """, (clean_title, clean_desc, task_source, priority.upper(), due_date, now, now, assigned_agent, init_cycle, clean_notes))
            conn.commit()
            task_id = cursor.lastrowid or 0
            self.log_activity(assigned_agent, "add_task", f"Created task #{task_id}: {clean_title} [Source: {task_source}]")
            return task_id

    def _resolve_production_vault_path(self) -> Optional[Path]:
        """
        Returns the path to personal_tasks_vault.json when operating on the live production DB
        (whether hosted in fleet/data/fleet_memory.db or relocated onto a local internal SSD via DB_PATH).
        Returns None for test/temporary databases so unit tests never touch the user vault.
        """
        from fleet.config import DATA_DIR, DB_PATH
        raw_db = getattr(self, "db_path", None)
        if not raw_db:
            return None
        db_p = Path(raw_db)
        db_path_norm = str(db_p).replace("\\", "/")
        is_prod = db_path_norm.endswith("fleet/data/fleet_memory.db")
        if not is_prod:
            try:
                is_prod = db_p.resolve() == DB_PATH.resolve()
            except Exception:
                is_prod = False
        if not is_prod:
            return None
        # Prefer the repo's DATA_DIR/user/personal_tasks_vault.json, fallback to sibling user/ dir
        candidates = [
            DATA_DIR / "user" / "personal_tasks_vault.json",
            db_p.resolve().parent / "user" / "personal_tasks_vault.json",
        ]
        for cand in candidates:
            if cand.exists():
                return cand
        return None

    def sync_local_personal_tasks_vault(self) -> int:
        """
        Hydrate local-only personal tasks from the gitignored local vault
        (fleet/data/user/personal_tasks_vault.json) into the local SQLite database.
        Zero personal data is stored in git-tracked code.
        """
        from fleet.core.db.base import is_test_environment
        if is_test_environment() and os.environ.get("FLEET_PRODUCTION_SERVER") != "1":
            return 0
        vault_path = self._resolve_production_vault_path()
        if vault_path is None:
            return 0
        try:
            from fleet.core.crypto_vault import read_encrypted_json_file
            raw = read_encrypted_json_file(vault_path, default={})
            items = raw.get("tasks", []) if isinstance(raw, dict) else (raw if isinstance(raw, list) else [])
            if not items:
                return 0
            inserted = 0
            now = datetime.now().isoformat()
            with self._get_connection() as conn:
                cursor = conn.cursor()
                # Remove legacy combined tasks once split into individual trackable tasks
                vault_titles_low = {
                    str(it.get("title") or "").strip().lower()
                    for it in items
                    if isinstance(it, dict)
                }
                legacy_combined_titles = (
                    "monthly — credit card bill payments",
                    "monthly — kinduz operations & compliance",
                    "monthly — electricity bill payments (pune & chandavane)",
                    "monthly — investments (nps, ppf & stock)",
                    "monthly — check websites & domains",
                    "monthly — check aws update",
                    "monthly — check credit card subscriptions at sihub.in",
                    "monthly — check subscriptions at mandatehq.com",
                    "monthly — delete credit card tokens stored",
                    "monthly — kinduz us (incorp & tax reports)",
                    "yearly — insurance renewals (vehicle & health)",
                )
                for legacy_title in legacy_combined_titles:
                    if legacy_title not in vault_titles_low:
                        cursor.execute(
                            "DELETE FROM tasks WHERE LOWER(TRIM(title)) = ?",
                            (legacy_title,),
                        )
                        if cursor.rowcount > 0:
                            inserted += cursor.rowcount

                cursor.execute("SELECT title, source FROM tasks")
                existing = {(str(r["title"]).strip().lower(), str(r["source"] or "").strip().lower()) for r in cursor.fetchall()}
                for item in items:
                    if not isinstance(item, dict):
                        continue
                    title = str(item.get("title") or "").strip()
                    desc = str(item.get("description") or "").strip()
                    source = str(item.get("source") or "Monthly").strip()
                    priority = str(item.get("priority") or "P1").strip().upper()
                    status = str(item.get("status") or "pending").strip().lower()
                    due_date = item.get("due_date")
                    if not title or not desc:
                        continue
                    key = (title.lower(), source.lower())
                    if key in existing:
                        if due_date:
                            cursor.execute("""
                                UPDATE tasks SET due_date = ?
                                WHERE LOWER(TRIM(title)) = ? AND LOWER(TRIM(source)) = ?
                                  AND (due_date IS NULL OR TRIM(due_date) = '')
                            """, (due_date, title.lower(), source.lower()))
                            if cursor.rowcount > 0:
                                inserted += 1
                        continue
                    cursor.execute("""
                        INSERT INTO tasks (title, description, source, priority, status, due_date, created_at, updated_at, assigned_agent)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'AgendaAgent')
                    """, (title, desc, source, priority, status, due_date, now, now))
                    existing.add(key)
                    inserted += 1
                if inserted > 0:
                    conn.commit()
            return inserted
        except Exception:
            return 0

    def rollover_recurring_tasks(self, now: Optional[datetime] = None) -> Dict[str, int]:
        """
        Automatically rolls over recurring Monthly and Yearly action items into the active period:
          - Archives any prior-period completion into `task_cycle_completions` (never losing payment/task history).
          - Resets stale completed Monthly tasks from previous months back to `pending` for the current month.
          - Advances stale Monthly `due_date` strings (e.g. 'By 30 Nov 2026' -> 'By 31 Dec 2026', '04 Nov 2026' -> '04 Dec 2026').
          - Resets completed Yearly tasks from prior years into the current year while leaving future-dated Yearly tasks intact.
          - Syncs rolled-over status & due_date back to `personal_tasks_vault.json` on production DB.
        """
        now_dt = now or datetime.now()
        now_iso = now_dt.isoformat()
        cur_ym = (now_dt.year, now_dt.month)
        cur_month_key = f"{now_dt.year:04d}-{now_dt.month:02d}"
        cur_year_key = f"{now_dt.year:04d}"

        reopened_monthly = 0
        advanced_due_monthly = 0
        reopened_yearly = 0
        archived_cycles = 0
        vault_updates: Dict[str, Dict[str, str]] = {}

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT id, title, source, status, due_date, created_at, updated_at,
                       COALESCE(cycle_key, '') AS cycle_key, COALESCE(notes, '') AS notes
                FROM tasks
                WHERE LOWER(TRIM(COALESCE(source, ''))) IN ('monthly', 'yearly')
                """
            )
            rows = cursor.fetchall()

            for row in rows:
                t_id = int(row["id"])
                title = str(row["title"] or "").strip()
                src_low = str(row["source"] or "").strip().lower()
                status = str(row["status"] or "pending").strip().lower()
                due_date = row["due_date"]
                updated_at = str(row["updated_at"] or row["created_at"] or now_iso)
                stored_cycle = str(row["cycle_key"] or "").strip()
                row_notes = str(row["notes"] or "").strip()

                if src_low == "monthly":
                    # Determine the task's effective (year, month) cycle
                    task_ym: Optional[Tuple[int, int]] = None
                    if re.fullmatch(r"\d{4}-\d{2}", stored_cycle):
                        task_ym = (int(stored_cycle[:4]), int(stored_cycle[5:7]))
                    due_ym = _extract_month_cycle_from_text(due_date)
                    upd_ym = _extract_iso_ym(updated_at)

                    effective_ym = task_ym or due_ym or upd_ym or cur_ym
                    # If status is completed/skipped and updated_at is from a previous month while due_date isn't future,
                    # treat the completion/skip as belonging to the earlier month (handles legacy pre-migration rows).
                    if status in ("completed", "skipped") and not task_ym:
                        if due_ym and due_ym < cur_ym:
                            effective_ym = due_ym
                        elif upd_ym and upd_ym < cur_ym and (not due_ym or due_ym <= cur_ym):
                            effective_ym = upd_ym

                    new_status = status
                    new_due = due_date
                    new_cycle = stored_cycle
                    new_updated_at = updated_at
                    changed = False

                    if effective_ym < cur_ym:
                        prior_cycle_key = f"{effective_ym[0]:04d}-{effective_ym[1]:02d}"
                        if status in ("completed", "skipped"):
                            archive_note = (
                                (f"Skipped: {row_notes}" if row_notes else "Skipped for cycle")
                                if status == "skipped"
                                else (row_notes or "Auto-archived on monthly rollover")
                            )
                            cursor.execute(
                                """
                                INSERT OR IGNORE INTO task_cycle_completions
                                    (task_id, task_title, cadence, cycle_key, completed_at, notes)
                                VALUES (?, ?, 'Monthly', ?, ?, ?)
                                """,
                                (t_id, title, prior_cycle_key, updated_at, archive_note),
                            )
                            if cursor.rowcount > 0:
                                archived_cycles += 1
                            new_status = "pending"
                            new_updated_at = now_iso
                            reopened_monthly += 1
                            changed = True

                        if due_date and (due_ym is None or due_ym < cur_ym):
                            rolled_due = _advance_monthly_due_date(due_date, now_dt.year, now_dt.month)
                            if rolled_due and rolled_due != due_date:
                                new_due = rolled_due
                                advanced_due_monthly += 1
                                changed = True

                        if new_cycle != cur_month_key:
                            new_cycle = cur_month_key
                            changed = True
                    elif not stored_cycle:
                        # Stamp current cycle_key on existing current-month rows (and backfill completion ledger if done/skipped)
                        new_cycle = f"{effective_ym[0]:04d}-{effective_ym[1]:02d}"
                        if status in ("completed", "skipped"):
                            ledger_note = (
                                (f"Skipped: {row_notes}" if row_notes else "Skipped for cycle")
                                if status == "skipped"
                                else (row_notes or "Completed in active cycle")
                            )
                            cursor.execute(
                                """
                                INSERT OR IGNORE INTO task_cycle_completions
                                    (task_id, task_title, cadence, cycle_key, completed_at, notes)
                                VALUES (?, ?, 'Monthly', ?, ?, ?)
                                """,
                                (t_id, title, new_cycle, updated_at, ledger_note),
                            )
                        changed = True

                    if changed:
                        cursor.execute(
                            """
                            UPDATE tasks
                            SET status = ?, due_date = ?, cycle_key = ?, updated_at = ?
                            WHERE id = ?
                            """,
                            (new_status, new_due, new_cycle, new_updated_at, t_id),
                        )
                        if title:
                            vault_updates[title.lower()] = {
                                "status": new_status,
                                "due_date": str(new_due or ""),
                            }

                elif src_low == "yearly":
                    task_year: Optional[int] = None
                    if re.fullmatch(r"\d{4}", stored_cycle):
                        task_year = int(stored_cycle)
                    upd_ym = _extract_iso_ym(updated_at)
                    due_ym = _extract_month_cycle_from_text(due_date)
                    effective_year = task_year or (upd_ym[0] if (status in ("completed", "skipped") and upd_ym) else (due_ym[0] if due_ym else now_dt.year))

                    if status in ("completed", "skipped") and effective_year < now_dt.year:
                        prior_year_key = f"{effective_year:04d}"
                        archive_note = (
                            (f"Skipped: {row_notes}" if row_notes else "Skipped for year")
                            if status == "skipped"
                            else (row_notes or "Auto-archived on yearly rollover")
                        )
                        cursor.execute(
                            """
                            INSERT OR IGNORE INTO task_cycle_completions
                                (task_id, task_title, cadence, cycle_key, completed_at, notes)
                            VALUES (?, ?, 'Yearly', ?, ?, ?)
                            """,
                            (t_id, title, prior_year_key, updated_at, archive_note),
                        )
                        if cursor.rowcount > 0:
                            archived_cycles += 1
                        new_due = _advance_yearly_due_date(due_date, now_dt.year) if due_date else due_date
                        cursor.execute(
                            """
                            UPDATE tasks
                            SET status = 'pending', due_date = ?, cycle_key = ?, updated_at = ?
                            WHERE id = ?
                            """,
                            (new_due, cur_year_key, now_iso, t_id),
                        )
                        reopened_yearly += 1
                        if title:
                            vault_updates[title.lower()] = {
                                "status": "pending",
                                "due_date": str(new_due or ""),
                            }
                    elif not stored_cycle:
                        cursor.execute(
                            "UPDATE tasks SET cycle_key = ? WHERE id = ?",
                            (str(effective_year), t_id),
                        )

            if reopened_monthly or advanced_due_monthly or reopened_yearly or archived_cycles or vault_updates:
                conn.commit()

        # Sync rolled-over tasks back to personal_tasks_vault.json on production DB
        if vault_updates and (reopened_monthly or advanced_due_monthly or reopened_yearly):
            vault_path = self._resolve_production_vault_path()
            if vault_path is not None:
                try:
                    from fleet.core.crypto_vault import read_encrypted_json_file, write_encrypted_json_file
                    if vault_path.exists():
                        raw = read_encrypted_json_file(vault_path, default={})
                        items = raw.get("tasks", []) if isinstance(raw, dict) else []
                        changed_vault = False
                        for it in items:
                            if not isinstance(it, dict):
                                continue
                            t_key = str(it.get("title") or "").strip().lower()
                            if t_key in vault_updates:
                                upd_info = vault_updates[t_key]
                                if it.get("status") != upd_info["status"]:
                                    it["status"] = upd_info["status"]
                                    changed_vault = True
                                if upd_info["due_date"] and it.get("due_date") != upd_info["due_date"]:
                                    it["due_date"] = upd_info["due_date"]
                                    changed_vault = True
                        if changed_vault and isinstance(raw, dict):
                            write_encrypted_json_file(vault_path, raw)
                except Exception:
                    pass
            try:
                self.log_activity(
                    "AgendaAgent",
                    "recurring_rollover",
                    f"Rolled over recurring tasks into {cur_month_key}: {reopened_monthly} monthly reopened, "
                    f"{advanced_due_monthly} due dates updated, {reopened_yearly} yearly reopened, {archived_cycles} history archived",
                )
            except Exception:
                pass

        return {
            "reopened_monthly": reopened_monthly,
            "advanced_due_monthly": advanced_due_monthly,
            "reopened_yearly": reopened_yearly,
            "archived_cycles": archived_cycles,
        }

    def list_task_cycle_completions(self, task_id: Optional[int] = None, limit: int = 50) -> List[Dict[str, Any]]:
        """Returns archived recurring completion history rows from `task_cycle_completions`."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            if task_id is not None:
                cursor.execute(
                    """
                    SELECT * FROM task_cycle_completions
                    WHERE task_id = ?
                    ORDER BY cycle_key DESC, id DESC LIMIT ?
                    """,
                    (task_id, limit),
                )
            else:
                cursor.execute(
                    """
                    SELECT * FROM task_cycle_completions
                    ORDER BY cycle_key DESC, id DESC LIMIT ?
                    """,
                    (limit,),
                )
            return [dict(r) for r in cursor.fetchall()]

    def list_tasks(self, status: Optional[str] = None, limit: int = 50, require_description: bool = True, exclude_tests: bool = False) -> List[Dict[str, Any]]:
        if exclude_tests:
            self.sync_local_personal_tasks_vault()
        try:
            self.rollover_recurring_tasks()
        except Exception:
            pass
        with self._get_connection() as conn:
            cursor = conn.cursor()
            conditions = []
            params: List[Any] = []
            if status and status.upper() != "ALL":
                conditions.append("status = ?")
                params.append(status)
            if require_description:
                conditions.append("description IS NOT NULL AND TRIM(description) != ''")

            if exclude_tests:
                from fleet.core.db.base import is_test_environment
                conditions.append("""(
                    (source IS NULL OR (
                        LOWER(source) NOT IN ('test', 'unittest', 'pytest', 'testagent', 'e2e_test', 'test_runner', 'github_pipeline_sentinel')
                        AND LOWER(source) NOT LIKE '%test%'
                    ))
                    AND (title IS NULL OR (
                        LOWER(title) NOT LIKE '%test task%'
                        AND LOWER(title) NOT LIKE '%e2e deep verification%'
                        AND LOWER(title) NOT LIKE '%automated test task%'
                        AND LOWER(title) NOT LIKE '%unauthorized task%'
                        AND LOWER(title) NOT LIKE '[github sentinel]%'
                    ))
                    AND (description IS NULL OR LOWER(description) NOT LIKE '%pytest failure tests/%')
                )""")
                if not is_test_environment():
                    conditions.append("""(
                        title IS NULL OR LOWER(TRIM(title)) NOT IN (
                            'test mcp', 'mcp direct task', 'server task',
                            'quarterly workstation audit', 'clean desk', 'buy groceries',
                            'submit tax return', 'urgent security patch', 'routine system sweep',
                            'low priority item', 'empty desc task', 'complete unit test suite',
                            'simulated dry run task', 'failing job', 'stuck task'
                        )
                    )""")

            sql = "SELECT * FROM tasks"
            if conditions:
                sql += " WHERE " + " AND ".join(conditions)
            if status:
                sql += " ORDER BY CASE priority WHEN 'P1' THEN 1 WHEN 'P2' THEN 2 WHEN 'P3' THEN 3 ELSE 4 END, id DESC LIMIT ?"
            else:
                sql += " ORDER BY CASE status WHEN 'pending' THEN 1 WHEN 'in_progress' THEN 2 WHEN 'skipped' THEN 3 ELSE 4 END, CASE priority WHEN 'P1' THEN 1 WHEN 'P2' THEN 2 WHEN 'P3' THEN 3 ELSE 4 END, id DESC LIMIT ?"
            cursor.execute(sql, (*params, limit))
            rows = []
            task_ids: List[int] = []
            for row in cursor.fetchall():
                d = dict(row)
                if not d.get("source"):
                    d["source"] = d.get("assigned_agent") or "Manual"
                d["notes"] = str(d.get("notes") or "")
                rows.append(d)
                task_ids.append(int(d["id"]))

            # Batch-attach per-cycle completion history for recurring tasks (static SQL, zero f-string interpolation)
            history_by_task: Dict[int, List[Dict[str, Any]]] = {}
            if task_ids:
                try:
                    task_id_set = set(task_ids)
                    cursor.execute(
                        """
                        SELECT task_id, cadence, cycle_key, completed_at, COALESCE(notes, '') AS notes
                        FROM task_cycle_completions
                        ORDER BY cycle_key DESC, id DESC
                        """
                    )
                    for hrow in cursor.fetchall():
                        tid = int(hrow["task_id"])
                        if tid not in task_id_set:
                            continue
                        history_by_task.setdefault(tid, []).append({
                            "cycle_key": str(hrow["cycle_key"]),
                            "cadence": str(hrow["cadence"]),
                            "completed_at": str(hrow["completed_at"]),
                            "notes": str(hrow["notes"] or ""),
                        })
                except Exception:
                    pass

            for d in rows:
                tid = int(d["id"])
                hist = history_by_task.get(tid, [])
                cur_ck = str(d.get("cycle_key") or "").strip()
                prior_hist = [h for h in hist if h["cycle_key"] != cur_ck] if d.get("status") in ("completed", "skipped") else hist
                d["completed_cycles_count"] = len(hist)
                d["recent_completed_cycles"] = hist[:6]
                d["last_completed_cycle"] = prior_hist[0]["cycle_key"] if prior_hist else None
                d["last_completed_at"] = prior_hist[0]["completed_at"] if prior_hist else None
                d["last_completed_notes"] = prior_hist[0]["notes"] if prior_hist else ""
            return rows

    def update_task_status(self, task_id: int, status: str) -> bool:
        now_dt = datetime.now()
        now = now_dt.isoformat()
        old_title = ""
        old_source = ""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT title, source, COALESCE(cycle_key, '') AS cycle_key FROM tasks WHERE id = ?", (task_id,))
            row = cursor.fetchone()
            existing_cycle = ""
            if row:
                old_title = str(row["title"] or "").strip()
                old_source = str(row["source"] or "").strip()
                existing_cycle = str(row["cycle_key"] or "").strip()

            src_low = old_source.lower()
            active_cycle = existing_cycle
            if src_low == "monthly":
                active_cycle = now_dt.strftime("%Y-%m")
            elif src_low == "yearly":
                active_cycle = str(now_dt.year)

            cursor.execute("""
                UPDATE tasks SET status = ?, cycle_key = ?, updated_at = ? WHERE id = ?
            """, (status, active_cycle, now, task_id))
            updated = cursor.rowcount > 0

            # Maintain per-cycle completion ledger for Monthly / Yearly tasks without losing prior months
            if updated and src_low in ("monthly", "yearly") and active_cycle:
                cadence_label = "Monthly" if src_low == "monthly" else "Yearly"
                if status == "completed":
                    cursor.execute(
                        """
                        INSERT INTO task_cycle_completions (task_id, task_title, cadence, cycle_key, completed_at, notes)
                        VALUES (?, ?, ?, ?, ?, 'Completed by user')
                        ON CONFLICT(task_id, cycle_key) DO UPDATE SET
                            task_title = excluded.task_title,
                            completed_at = excluded.completed_at
                        """,
                        (task_id, old_title, cadence_label, active_cycle, now),
                    )
                else:
                    cursor.execute(
                        "DELETE FROM task_cycle_completions WHERE task_id = ? AND cycle_key = ?",
                        (task_id, active_cycle),
                    )

            conn.commit()
            if updated:
                vault_path = self._resolve_production_vault_path() if old_title else None
                if vault_path is not None:
                    try:
                        from fleet.core.crypto_vault import read_encrypted_json_file, write_encrypted_json_file
                        if vault_path.exists():
                            raw = read_encrypted_json_file(vault_path, default={})
                            items = raw.get("tasks", []) if isinstance(raw, dict) else []
                            changed_vault = False
                            for it in items:
                                if isinstance(it, dict) and str(it.get("title") or "").strip().lower() == old_title.lower():
                                    it["status"] = status
                                    changed_vault = True
                                    break
                            if changed_vault and isinstance(raw, dict):
                                write_encrypted_json_file(vault_path, raw)
                    except Exception:
                        pass
                self.log_activity("AgendaAgent", "update_task", f"Task #{task_id} marked as {status}")
            return updated

    def update_task_notes(
        self,
        task_id: int,
        notes: str = "",
        skip_current_cycle: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """
        Saves free-form notes on a Daily, Monthly, or Yearly task for future reference,
        and optionally marks the task as `skipped` (or reopens it to `pending`) for the active cycle.
        Skipped Monthly/Yearly tasks automatically roll over back to `pending` on the next cycle.
        """
        now_dt = datetime.now()
        now_iso = now_dt.isoformat()
        clean_notes = (notes or "").strip()

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT title, source, status, COALESCE(cycle_key, '') AS cycle_key FROM tasks WHERE id = ?",
                (task_id,),
            )
            row = cursor.fetchone()
            if not row:
                return {"updated": False, "id": task_id}

            old_title = str(row["title"] or "").strip()
            old_source = str(row["source"] or "").strip()
            old_status = str(row["status"] or "pending").strip().lower()
            src_low = old_source.lower()

            active_cycle = str(row["cycle_key"] or "").strip()
            if src_low == "monthly":
                active_cycle = now_dt.strftime("%Y-%m")
            elif src_low == "yearly":
                active_cycle = str(now_dt.year)

            new_status = old_status
            if skip_current_cycle is True:
                new_status = "skipped"
                if not clean_notes:
                    lbl = now_dt.strftime("%b %Y") if src_low == "monthly" else str(now_dt.year)
                    clean_notes = f"Skipped for {lbl}"
            elif skip_current_cycle is False and old_status == "skipped":
                new_status = "pending"

            cursor.execute(
                """
                UPDATE tasks
                SET notes = ?, status = ?, cycle_key = ?, updated_at = ?
                WHERE id = ?
                """,
                (clean_notes, new_status, active_cycle, now_iso, task_id),
            )
            updated = cursor.rowcount > 0

            if updated and src_low in ("monthly", "yearly") and active_cycle:
                cadence_label = "Monthly" if src_low == "monthly" else "Yearly"
                if skip_current_cycle is True:
                    ledger_note = f"Skipped: {clean_notes}" if not clean_notes.lower().startswith("skipped") else clean_notes
                    cursor.execute(
                        """
                        INSERT INTO task_cycle_completions (task_id, task_title, cadence, cycle_key, completed_at, notes)
                        VALUES (?, ?, ?, ?, ?, ?)
                        ON CONFLICT(task_id, cycle_key) DO UPDATE SET
                            task_title = excluded.task_title,
                            completed_at = excluded.completed_at,
                            notes = excluded.notes
                        """,
                        (task_id, old_title, cadence_label, active_cycle, now_iso, ledger_note),
                    )
                elif skip_current_cycle is False:
                    cursor.execute(
                        "DELETE FROM task_cycle_completions WHERE task_id = ? AND cycle_key = ?",
                        (task_id, active_cycle),
                    )
            conn.commit()

        if updated:
            vault_path = self._resolve_production_vault_path() if old_title else None
            if vault_path is not None:
                try:
                    from fleet.core.crypto_vault import read_encrypted_json_file, write_encrypted_json_file
                    if vault_path.exists():
                        raw = read_encrypted_json_file(vault_path, default={})
                        items = raw.get("tasks", []) if isinstance(raw, dict) else []
                        changed_vault = False
                        for it in items:
                            if isinstance(it, dict) and str(it.get("title") or "").strip().lower() == old_title.lower():
                                it["notes"] = clean_notes
                                it["status"] = new_status
                                changed_vault = True
                                break
                        if changed_vault and isinstance(raw, dict):
                            write_encrypted_json_file(vault_path, raw)
                except Exception:
                    pass
            act_label = (
                "skip_task_cycle" if skip_current_cycle is True
                else ("unskip_task_cycle" if skip_current_cycle is False else "update_task_notes")
            )
            self.log_activity("AgendaAgent", act_label, f"Task #{task_id} ({old_title}): status={new_status} notes={clean_notes[:80]}")

        return {
            "updated": updated,
            "id": task_id,
            "status": new_status,
            "notes": clean_notes,
            "cycle_key": active_cycle,
        }

    def update_task(
        self,
        task_id: int,
        title: Optional[str] = None,
        description: Optional[str] = None,
        priority: Optional[str] = None,
        source: Optional[str] = None,
        due_date: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> bool:
        now = datetime.now().isoformat()

        old_title = ""
        old_source = ""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT title, description, priority, source, due_date, COALESCE(notes, '') AS notes FROM tasks WHERE id = ?", (task_id,))
            row = cursor.fetchone()
            if not row:
                return False
            old_title = str(row["title"] or "").strip()
            old_desc = str(row["description"] or "").strip()
            old_prio = str(row["priority"] or "P2").strip().upper()
            old_source = str(row["source"] or "Manual").strip()
            old_due = row["due_date"]
            old_notes = str(row["notes"] or "").strip()

            clean_title = (title.strip() if title is not None and title.strip() else old_title)
            clean_desc = (description.strip() if description is not None else old_desc)
            clean_prio = (priority.strip().upper() if priority is not None and priority.strip() else old_prio)
            if clean_prio not in ("P0", "P1", "P2", "P3"):
                clean_prio = old_prio if old_prio in ("P0", "P1", "P2", "P3") else "P2"
            clean_source = (source.strip() if source is not None and source.strip() else old_source) or "Manual"
            clean_due = (due_date.strip() if due_date is not None else (str(old_due or "").strip())) or None
            clean_notes = (notes.strip() if notes is not None else old_notes)

            cursor.execute(
                """
                UPDATE tasks
                SET title = ?, description = ?, priority = ?, source = ?, due_date = ?, notes = ?, updated_at = ?
                WHERE id = ?
                """,
                (clean_title, clean_desc, clean_prio, clean_source, clean_due, clean_notes, now, task_id),
            )
            conn.commit()
            updated = cursor.rowcount > 0

        if updated:
            # Synchronize edit with personal_tasks_vault.json if running on production local DB
            vault_path = self._resolve_production_vault_path()
            if vault_path is not None:
                try:
                    from fleet.core.crypto_vault import read_encrypted_json_file, write_encrypted_json_file
                    if vault_path.exists():
                        raw = read_encrypted_json_file(vault_path, default={})
                        items = raw.get("tasks", []) if isinstance(raw, dict) else []
                        changed_vault = False
                        for it in items:
                            if isinstance(it, dict) and str(it.get("title") or "").strip().lower() == old_title.lower():
                                it["title"] = clean_title
                                it["description"] = clean_desc
                                it["priority"] = clean_prio
                                it["source"] = clean_source
                                it["due_date"] = clean_due or ""
                                it["notes"] = clean_notes
                                changed_vault = True
                                break
                        if changed_vault and isinstance(raw, dict):
                            write_encrypted_json_file(vault_path, raw)
                except Exception:
                    pass
            self.log_activity("AgendaAgent", "edit_task", f"Edited task #{task_id}: {clean_title}")
        return updated

    def delete_task(self, task_id: int) -> bool:
        old_title = ""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT title FROM tasks WHERE id = ?", (task_id,))
            row = cursor.fetchone()
            if row:
                old_title = str(row["title"] or "").strip()
            cursor.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
            conn.commit()
            deleted = cursor.rowcount > 0
            if deleted:
                vault_path = self._resolve_production_vault_path() if old_title else None
                if vault_path is not None:
                    try:
                        from fleet.core.crypto_vault import read_encrypted_json_file, write_encrypted_json_file
                        if vault_path.exists():
                            raw = read_encrypted_json_file(vault_path, default={})
                            if isinstance(raw, dict) and isinstance(raw.get("tasks"), list):
                                before_len = len(raw["tasks"])
                                raw["tasks"] = [
                                    it for it in raw["tasks"]
                                    if not (isinstance(it, dict) and str(it.get("title") or "").strip().lower() == old_title.lower())
                                ]
                                if len(raw["tasks"]) != before_len:
                                    write_encrypted_json_file(vault_path, raw)
                    except Exception:
                        pass
                self.log_activity("AgendaAgent", "delete_task", f"Task #{task_id} deleted")
            return deleted

    # --- Routine & Habit Operations ---
    def list_routines(self) -> List[Dict[str, Any]]:
        today_str = datetime.now().strftime("%Y-%m-%d")
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM routines ORDER BY time_target ASC")
            routines = [dict(row) for row in cursor.fetchall()]
            for r in routines:
                r["completed_today"] = (r.get("last_completed_date") == today_str)
            return routines

    def toggle_routine(self, routine_id: int) -> bool:
        today_str = datetime.now().strftime("%Y-%m-%d")
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM routines WHERE id = ?", (routine_id,))
            row = cursor.fetchone()
            if not row:
                return False
            is_today = (row["last_completed_date"] == today_str)
            new_date = "" if is_today else today_str
            cursor.execute("UPDATE routines SET last_completed_date = ? WHERE id = ?", (new_date, routine_id))
            conn.commit()
            action = "uncompleted" if is_today else "completed"
            self.log_activity("AgendaAgent", "routine_toggle", f"Routine '{row['title']}' marked {action} for today")
            return True

    def add_routine(self, title: str, time_target: str, category: str = "general") -> int:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO routines (title, time_target, category, last_completed_date)
                VALUES (?, ?, ?, '')
            """, (title, time_target, category))
            conn.commit()
            r_id = cursor.lastrowid or 0
            self.log_activity("AgendaAgent", "add_routine", f"Added routine #{r_id}: {title} at {time_target}")
            return r_id
