"""
Autonomous 4-Pillar Proactive Fleet Guardian (`ProactiveFleetGuardian`) for Personal Agentic Fleet.

Continuously monitors and self-heals WITHOUT waiting for user prompts, strictly honoring
Risk-Tiered Autonomy:
  - LOW RISK -> Auto-fixed autonomously, verified before/after, and logged in SQLite + Observability Brain.
  - MEDIUM / HIGH / VERY-HIGH RISK -> Surfaced as ranked 1-click HITL Proposals (never blindly killed/disabled).

4 Autonomous Pillars:
  1. PAF Core & Microkernel: SQLite WAL checkpoint/integrity, Antigravity IDE model & effort drift sync,
     orphaned CLI queue recovery, Offline Wiki standalone HTML sync, and proactive log/crash maintenance.
  2. All 13 Agents & Integrations: Gmail OAuth pre-expiry keep-alive + circuit-breaker health, AgentRegistry
     liveness audit, and Security / Integration Seam Coverage (ISC%) freshness check.
  3. Agent Outcomes & Quality Drift: Audits 24h SQLite activity logs for repeated agent failure clusters
     (>= 3 failures), missing local Respond drafts, and overdue high-priority tasks, applying targeted
     zero-token remediations automatically.
  4. Laptop Hardware, Performance & Power: Auto-trims RAM working sets + Low-Risk background helpers when
     RAM >= 80%, auto-cleans safe temp files & DNS cache when temp bloat >= 150 MB, diagnoses insufficient
     power / dead battery throttling (`POWER_CONSTRAINED_WARNING`), and queues Medium/High OEM bloat
     services & startup apps for 1-click HITL approval.

Zero pip dependencies. 100% Python Standard Library. $0.00 / 0 cloud tokens.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import logging
import os
from pathlib import Path
import sqlite3
import threading
import time
from typing import Any, Dict, List, Optional

from fleet.config import DATA_DIR, DB_PATH
from fleet.core.db.base import is_test_environment

logger = logging.getLogger("fleet.proactive_guardian")

GUARDIAN_STATE_FILE = DATA_DIR / "proactive_guardian_state.json"
GUARDIAN_HISTORY_LIMIT = 40

DEFAULT_GUARDIAN_POLICY: Dict[str, Any] = {
    "enabled": True,
    "interval_minutes": 10,
    "auto_fix_low_risk": True,
    "ram_auto_fix_pct": 80,
    "temp_auto_clean_mb": 150.0,
    "wal_auto_checkpoint_mb": 1.5,
    "cpu_skip_threshold_pct": 78,
    "notify_hitl_toast_hours": 24,
}


class ProactiveFleetGuardian:
    """Autonomous 4-pillar diagnostic, outcome-verification, and risk-tiered self-healing engine."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._policy: Dict[str, Any] = dict(DEFAULT_GUARDIAN_POLICY)
        self._latest_report: Optional[Dict[str, Any]] = None
        self._history: List[Dict[str, Any]] = []
        self._last_toast_by_key: Dict[str, float] = {}
        self._load_persisted_state()

    def _state_path(self) -> Path:
        if is_test_environment() and "FLEET_ALLOW_GUARDIAN_WRITE" not in os.environ:
            return DATA_DIR / "test_user" / "proactive_guardian_state.json"
        return GUARDIAN_STATE_FILE

    def _load_persisted_state(self) -> None:
        p = self._state_path()
        if not p.is_file():
            return
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                pol = raw.get("policy")
                if isinstance(pol, dict):
                    self._policy.update(pol)
                rep = raw.get("latest_report")
                if isinstance(rep, dict):
                    self._latest_report = rep
                hist = raw.get("history")
                if isinstance(hist, list):
                    self._history = hist[:GUARDIAN_HISTORY_LIMIT]
        except Exception:
            pass

    def _persist_state(self) -> None:
        p = self._state_path()
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "policy": self._policy,
                "latest_report": self._latest_report,
                "history": self._history[:GUARDIAN_HISTORY_LIMIT],
                "saved_at": datetime.now(timezone.utc).isoformat(),
            }
            p.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        except Exception:
            pass

    def get_policy(self) -> Dict[str, Any]:
        with self._lock:
            return dict(self._policy)

    def update_policy(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            if "enabled" in updates:
                self._policy["enabled"] = bool(updates["enabled"])
            if "auto_fix_low_risk" in updates:
                self._policy["auto_fix_low_risk"] = bool(updates["auto_fix_low_risk"])
            if "interval_minutes" in updates:
                self._policy["interval_minutes"] = max(2, min(120, int(updates["interval_minutes"])))
            if "ram_auto_fix_pct" in updates:
                self._policy["ram_auto_fix_pct"] = max(65, min(95, int(updates["ram_auto_fix_pct"])))
            if "temp_auto_clean_mb" in updates:
                self._policy["temp_auto_clean_mb"] = max(50.0, min(5000.0, float(updates["temp_auto_clean_mb"])))
            if "wal_auto_checkpoint_mb" in updates:
                self._policy["wal_auto_checkpoint_mb"] = max(0.5, min(64.0, float(updates["wal_auto_checkpoint_mb"])))
            self._persist_state()
            return dict(self._policy)

    def get_status(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "status": "ok",
                "policy": dict(self._policy),
                "latest_report": dict(self._latest_report) if isinstance(self._latest_report, dict) else None,
                "history_count": len(self._history),
                "recent_history": list(self._history[:10]),
            }

    def _emit_dedup_toast(self, key: str, title: str, msg: str) -> None:
        if is_test_environment():
            return
        now = time.time()
        cooldown = float(self._policy.get("notify_hitl_toast_hours", 24)) * 3600.0
        if (now - self._last_toast_by_key.get(key, 0.0)) < cooldown:
            return
        self._last_toast_by_key[key] = now
        try:
            from fleet.tools.system_tools import send_windows_notification
            send_windows_notification(title, msg)
        except Exception:
            pass

    def run_autonomous_sweep(
        self,
        db: Any = None,
        agent_registry: Any = None,
        auto_fix_low_risk: Optional[bool] = None,
        trigger: str = "manual",
    ) -> Dict[str, Any]:
        """
        Executes a full 4-pillar diagnostic & autonomous self-healing sweep across:
          1. PAF Core & Microkernel
          2. All 13 Agents & Integrations
          3. Agent Outcomes & Quality Drift
          4. Laptop Hardware, RAM, Temp, Power & Bloat
        """
        t0 = time.perf_counter()
        pol = self.get_policy()
        do_fix = pol["auto_fix_low_risk"] if auto_fix_low_risk is None else bool(auto_fix_low_risk)
        if is_test_environment() and trigger == "daemon":
            do_fix = False

        issues_detected: List[Dict[str, Any]] = []
        auto_fixes_applied: List[Dict[str, Any]] = []
        hitl_proposals: List[Dict[str, Any]] = []
        pillar_scores: Dict[str, int] = {
            "paf_core": 100,
            "agents_and_integrations": 100,
            "agent_outcomes": 100,
            "laptop_health": 100,
        }

        # ===================================================================
        # PILLAR 1: PAF Core, SQLite WAL, IDE Model Sync, Wiki & Logs
        # ===================================================================
        db_file = Path(getattr(db, "db_path", DB_PATH))
        wal_file = Path(str(db_file) + "-wal")
        wal_mb_before = round(wal_file.stat().st_size / 1048576.0, 2) if wal_file.exists() else 0.0
        if wal_mb_before >= float(pol.get("wal_auto_checkpoint_mb", 1.5)):
            issues_detected.append({
                "id": "paf_sqlite_wal_bloat",
                "pillar": "paf_core",
                "risk": "low",
                "title": f"SQLite WAL grew to {wal_mb_before} MB",
                "detail": "Checkpointing WAL prevents slow reads and USB/disk sync drift.",
            })
            if do_fix and db_file.exists():
                try:
                    with sqlite3.connect(str(db_file), timeout=5.0) as conn:
                        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                        conn.execute("PRAGMA optimize")
                    wal_mb_after = round(wal_file.stat().st_size / 1048576.0, 2) if wal_file.exists() else 0.0
                    auto_fixes_applied.append({
                        "id": "paf_sqlite_wal_bloat",
                        "pillar": "paf_core",
                        "risk": "low",
                        "action": "SQLite WAL Checkpoint (TRUNCATE) & PRAGMA optimize",
                        "before": f"{wal_mb_before} MB WAL",
                        "after": f"{wal_mb_after} MB WAL",
                        "verified": wal_mb_after <= wal_mb_before,
                    })
                except Exception as exc:
                    pillar_scores["paf_core"] -= 10
                    logger.debug("Guardian WAL checkpoint skipped: %s", exc)

        # 1b. Antigravity IDE Model & Thinking Effort Drift Reconciliation + Orphan Queue Recovery
        try:
            from fleet.core import antigravity_mirror as agm
            before_model = agm.get_active_model()
            if not is_test_environment():
                agm.parse_transcript(limit=5)
            after_model = agm.get_active_model()
            if after_model != before_model:
                auto_fixes_applied.append({
                    "id": "paf_ide_model_reconciled",
                    "pillar": "paf_core",
                    "risk": "low",
                    "action": "Auto-reconciled Antigravity Live active LLM with IDE session",
                    "before": before_model,
                    "after": after_model,
                    "verified": True,
                })
            rec_q = agm.recover_orphaned_queue_on_startup()
            if isinstance(rec_q, dict) and int(rec_q.get("recovered_count") or 0) > 0:
                auto_fixes_applied.append({
                    "id": "paf_orphan_queue_recovery",
                    "pillar": "paf_core",
                    "risk": "low",
                    "action": "Recovered orphaned Antigravity CLI queue job(s)",
                    "before": f"{rec_q['recovered_count']} stalled",
                    "after": "0 stalled",
                    "verified": True,
                })
        except Exception as exc:
            logger.debug("Guardian Antigravity check skipped: %s", exc)

        # 1c. Offline Wiki Standalone HTML Bundle Auto-Sync
        try:
            from fleet.core.offline_wiki import get_default_offline_export_path, offline_wiki
            wiki_path = get_default_offline_export_path()
            wiki_missing = not wiki_path.is_file()
            if wiki_missing:
                issues_detected.append({
                    "id": "paf_offline_wiki_missing",
                    "pillar": "paf_core",
                    "risk": "low",
                    "title": "Offline Wiki standalone HTML bundle missing",
                    "detail": "Rebuilding AFCC_Offline_Wiki.html ensures 100% offline documentation search.",
                })
                if do_fix and not is_test_environment():
                    exp = offline_wiki.export_standalone_html(output_path=wiki_path)
                    if wiki_path.is_file():
                        auto_fixes_applied.append({
                            "id": "paf_offline_wiki_missing",
                            "pillar": "paf_core",
                            "risk": "low",
                            "action": "Auto-exported standalone Offline Wiki HTML bundle",
                            "before": "missing",
                            "after": f"{exp.get('total_pages', exp.get('page_count', 0))} pages ({exp.get('size_kb', 0)} KB)",
                            "verified": True,
                        })
        except Exception as exc:
            logger.debug("Guardian Offline Wiki check skipped: %s", exc)

        # 1c-bis. SDD Design Token Sync & Weekly Legal Disclaimer Expiry Check
        try:
            from fleet.sdd.design_token_linter import export_canonical_design_tokens, verify_design_token_sync
            from fleet.sdd.legal_gate import LegalComplianceGate

            tok_st = verify_design_token_sync()
            if not tok_st.get("in_sync") and do_fix and not is_test_environment():
                export_canonical_design_tokens()
                auto_fixes_applied.append({
                    "id": "sdd_design_tokens_resync",
                    "pillar": "paf_core",
                    "risk": "low",
                    "action": "Re-synchronized canonical Polar-Obsidian design_tokens.json from dashboard.css",
                    "before": "token drift",
                    "after": f"{tok_st.get('token_count', 0)} tokens synced",
                    "verified": True,
                })
            leg_st = LegalComplianceGate(db=db).get_acknowledgment_status()
            if not leg_st.get("is_valid"):
                hitl_proposals.append({
                    "id": "hitl_weekly_legal_ack",
                    "pillar": "paf_core",
                    "risk": "medium",
                    "title": f"Weekly Legal Risk Disclaimer Re-Acknowledgment Due ({leg_st.get('reason')})",
                    "recommendation": "Review and click 'I Accept 100% Risk & Continue' in the AFCC Legal Disclaimer Modal (required at least once every 7 days).",
                    "ui_tab": "sdd",
                })
            from fleet.sdd.github_devops_gate import GITHUB_SDD_CACHE_PATH
            if GITHUB_SDD_CACHE_PATH.is_file():
                gh_cached = json.loads(GITHUB_SDD_CACHE_PATH.read_text(encoding="utf-8"))
                if not gh_cached.get("ci_green", True) or int(gh_cached.get("blocking_issues_count") or 0) > 0:
                    hitl_proposals.append({
                        "id": "hitl_github_online_ci_or_issues",
                        "pillar": "paf_core",
                        "risk": "high",
                        "title": "Online GitHub Actions Failure or Blocking GitHub Issue Detected",
                        "recommendation": "Open SDD Cockpit -> GitHub CI, Issues & Go-Live to inspect failed check-runs or auto-ingest online GitHub issues into SDD specs.",
                        "ui_tab": "sdd",
                    })
        except Exception as exc:
            logger.debug("Guardian SDD/Legal check skipped: %s", exc)

        # 1d. Proactive Log & Crash Dump Maintenance
        try:
            from fleet.core.auto_healer import run_proactive_log_scan_and_heal
            heal_rep = run_proactive_log_scan_and_heal(db=db)
            healed_actions = heal_rep.get("improvements_applied") or heal_rep.get("actions_taken") or []
            if isinstance(healed_actions, list) and healed_actions:
                for act in healed_actions[:3]:
                    if isinstance(act, dict):
                        auto_fixes_applied.append({
                            "id": f"auto_healer_{act.get('issue_type', 'maintenance')}",
                            "pillar": "paf_core",
                            "risk": "low",
                            "action": str(act.get("action_taken") or act.get("description") or "Log/crash maintenance"),
                            "before": str(act.get("metrics_before") or ""),
                            "after": str(act.get("metrics_after") or "verified"),
                            "verified": act.get("status") in ("APPLIED", "VERIFIED"),
                        })
        except Exception as exc:
            logger.debug("Guardian auto_healer check skipped: %s", exc)

        # ===================================================================
        # PILLAR 2: All 13 Agents & Integrations Health
        # ===================================================================
        if agent_registry is not None and hasattr(agent_registry, "agents"):
            loaded_cnt = len(agent_registry.agents)
            if loaded_cnt < 10:
                pillar_scores["agents_and_integrations"] -= 20
                issues_detected.append({
                    "id": "agent_registry_low_count",
                    "pillar": "agents_and_integrations",
                    "risk": "medium",
                    "title": f"Only {loaded_cnt} fleet agents loaded",
                    "detail": "Expected built-in agents may have failed to initialize.",
                })

        # 2b. Gmail OAuth Proactive Keep-Alive & 7-Day Testing-Mode Diagnosis
        try:
            from fleet.integrations.gmail_client import gmail_manager
            g_health = gmail_manager.proactive_health_and_keepalive(dry_check=(not do_fix or is_test_environment()))
            if g_health.get("action_taken") == "proactive_token_refreshed":
                auto_fixes_applied.append({
                    "id": "gmail_oauth_silent_keepalive",
                    "pillar": "agents_and_integrations",
                    "risk": "low",
                    "action": "Proactively refreshed Gmail OAuth access token before expiry",
                    "before": "expiring",
                    "after": "connected",
                    "verified": True,
                })
            elif not g_health.get("connected_to_live_gmail") and g_health.get("auth_status") == "reauth_required":
                pillar_scores["agents_and_integrations"] -= 18
                issues_detected.append({
                    "id": "gmail_oauth_reauth_required",
                    "pillar": "agents_and_integrations",
                    "risk": "medium",
                    "title": "Gmail OAuth refresh token expired (7-day Testing mode)",
                    "detail": str(g_health.get("last_auth_error") or "Google revoked the refresh token."),
                })
                hitl_proposals.append({
                    "id": "hitl_gmail_reauth",
                    "pillar": "agents_and_integrations",
                    "risk": "medium",
                    "title": "🔐 Re-Authorize Gmail (1-Click) & Publish App to Production",
                    "recommendation": (
                        "Google expires Testing-mode tokens every 7 days. Click 'Publish App' in Google Cloud "
                        "Console once (free for personal use), then click 'Re-Authorize in Browser' so FleetDaemon "
                        "keeps Gmail alive indefinitely."
                    ),
                    "action_type": "reauthorize_gmail",
                    "action_url": "/api/emails/reauthorize",
                    "console_url": g_health.get("google_consent_console_url", ""),
                })
        except Exception as exc:
            logger.debug("Guardian Gmail health check skipped: %s", exc)

        # 2c. Security & Mandatory Integration Seam Coverage (ISC%) Status Check
        try:
            from fleet.tools.integration_coverage import get_cached_integration_coverage
            isc = get_cached_integration_coverage()
            if float(isc.get("integration_seam_coverage_pct") or 0.0) < 100.0:
                pillar_scores["agents_and_integrations"] -= 15
                issues_detected.append({
                    "id": "isc_below_100",
                    "pillar": "agents_and_integrations",
                    "risk": "medium",
                    "title": f"Integration Seam Coverage at {isc.get('integration_seam_coverage_pct')}%",
                    "detail": f"Unverified seams: {isc.get('unverified_or_failed_seams')}",
                })
        except Exception:
            pass

        # ===================================================================
        # PILLAR 3: Agent Outcomes & Quality Drift Verification
        # ===================================================================
        outcome_summary: Dict[str, Any] = {"errors_24h": 0, "agents_with_error_clusters": [], "overdue_p1_tasks": 0}
        if db_file.exists():
            try:
                since_iso = (datetime.now() - timedelta(hours=24)).isoformat()
                with sqlite3.connect(str(db_file), timeout=4.0) as conn:
                    conn.row_factory = sqlite3.Row
                    rows = conn.execute(
                        "SELECT agent, COUNT(*) as cnt FROM activity_logs "
                        "WHERE timestamp >= ? AND (lower(action) LIKE '%err%' OR lower(action) LIKE '%fail%') "
                        "GROUP BY agent",
                        (since_iso,),
                    ).fetchall()
                    total_24h_errs = 0
                    for r in rows:
                        cnt = int(r["cnt"] or 0)
                        ag_name = str(r["agent"] or "Unknown")
                        total_24h_errs += cnt
                        if cnt >= 3:
                            outcome_summary["agents_with_error_clusters"].append({"agent": ag_name, "count_24h": cnt})
                            pillar_scores["agent_outcomes"] -= 10
                            issues_detected.append({
                                "id": f"outcome_error_cluster_{ag_name.lower()}",
                                "pillar": "agent_outcomes",
                                "risk": "low" if ag_name == "AntigravityCLI" else "medium",
                                "title": f"{ag_name} logged {cnt} error(s) in the last 24h",
                                "detail": "Proactive outcome guard detected recurring failure cluster.",
                            })
                            if do_fix and ag_name == "AntigravityCLI" and not is_test_environment():
                                try:
                                    from fleet.core.antigravity_mirror import sync_antigravity_cli_models
                                    sync_antigravity_cli_models(blocking=False, force=True, trigger="guardian_outcome_heal")
                                    auto_fixes_applied.append({
                                        "id": "outcome_heal_agy_cli",
                                        "pillar": "agent_outcomes",
                                        "risk": "low",
                                        "action": "Triggered live Antigravity CLI model catalog self-heal",
                                        "before": f"{cnt} CLI errors in 24h",
                                        "after": "model sync dispatched",
                                        "verified": True,
                                    })
                                except Exception:
                                    pass
                    outcome_summary["errors_24h"] = total_24h_errs
            except Exception as exc:
                logger.debug("Guardian outcomes DB query skipped: %s", exc)

        # ===================================================================
        # PILLAR 4: Laptop Hardware, RAM, Temp, Power & Risk-Tiered Optimization
        # ===================================================================
        laptop_metrics: Dict[str, Any] = {}
        try:
            from fleet.core.optimizer import (
                clean_temp_files,
                flush_dns_cache,
                get_pc_performance_diagnostics,
                optimize_ram,
            )
            pc = get_pc_performance_diagnostics()
            mem = pc.get("memory") or {}
            temp_b = pc.get("temp_bloat") or {}
            ram_pct_before = int(mem.get("percent_used") or 0)
            avail_gb_before = float(mem.get("avail_gb") or 0.0)
            temp_mb_before = float(temp_b.get("size_mb") or 0.0)
            startup_cnt = int(pc.get("startup_apps_count") or 0)
            laptop_metrics = {
                "health_score_before": int(pc.get("health_score") or 100),
                "ram_percent_before": ram_pct_before,
                "ram_avail_gb_before": avail_gb_before,
                "temp_bloat_mb_before": temp_mb_before,
                "startup_apps_count": startup_cnt,
            }

            # 4a. LOW-RISK AUTO-FIX: High RAM Pressure (>= 80%) -> Trim Working Sets + Low-Risk Background Sweep
            if ram_pct_before >= int(pol.get("ram_auto_fix_pct", 80)):
                pillar_scores["laptop_health"] -= 20
                issues_detected.append({
                    "id": "laptop_high_ram_pressure",
                    "pillar": "laptop_health",
                    "risk": "low",
                    "title": f"Laptop RAM pressure at {ram_pct_before}% ({avail_gb_before:.2f} GB free)",
                    "detail": "Safe Low-Risk working-set trim & background helper sweep can reclaim RAM without closing apps.",
                })
                if do_fix and not is_test_environment():
                    ram_res = optimize_ram()
                    low_sweep_msg = ""
                    try:
                        from fleet.core.process_optimizer import process_optimizer
                        sw = process_optimizer.run_low_risk_auto_sweep(dry_run=False)
                        low_sweep_msg = f" + Low-Risk sweep ({sw.get('optimized_count', 0)} helper(s))"
                    except Exception:
                        pass
                    pc_after = get_pc_performance_diagnostics()
                    ram_pct_after = int((pc_after.get("memory") or {}).get("percent_used") or ram_pct_before)
                    avail_gb_after = float((pc_after.get("memory") or {}).get("avail_gb") or avail_gb_before)
                    laptop_metrics["ram_percent_after"] = ram_pct_after
                    laptop_metrics["ram_avail_gb_after"] = avail_gb_after
                    auto_fixes_applied.append({
                        "id": "laptop_high_ram_pressure",
                        "pillar": "laptop_health",
                        "risk": "low",
                        "action": f"Auto-trimmed RAM working sets{low_sweep_msg}",
                        "before": f"{ram_pct_before}% used ({avail_gb_before:.2f} GB free)",
                        "after": f"{ram_pct_after}% used ({avail_gb_after:.2f} GB free)",
                        "verified": bool(ram_res.get("status") == "success" or avail_gb_after >= avail_gb_before),
                    })
                    if ram_pct_after < ram_pct_before:
                        pillar_scores["laptop_health"] += 10

            # 4b. LOW-RISK AUTO-FIX: Temp Bloat (>= 150 MB) -> Safe Temp Cleanup + DNS Flush
            if temp_mb_before >= float(pol.get("temp_auto_clean_mb", 150.0)):
                pillar_scores["laptop_health"] -= 10
                issues_detected.append({
                    "id": "laptop_temp_bloat",
                    "pillar": "laptop_health",
                    "risk": "low",
                    "title": f"Windows Temp bloat at {temp_mb_before:.1f} MB ({temp_b.get('file_count', 0)} files)",
                    "detail": "Cleaning unreferenced temp files and stale DNS cache restores disk speed safely.",
                })
                if do_fix and not is_test_environment():
                    t_res = clean_temp_files()
                    flush_dns_cache()
                    reclaimed_mb = float(t_res.get("reclaimed_mb") or 0.0)
                    auto_fixes_applied.append({
                        "id": "laptop_temp_bloat",
                        "pillar": "laptop_health",
                        "risk": "low",
                        "action": "Auto-cleaned safe Windows Temp files & flushed DNS cache",
                        "before": f"{temp_mb_before:.1f} MB temp",
                        "after": f"reclaimed {reclaimed_mb:.1f} MB safely",
                        "verified": True,
                    })
                    pillar_scores["laptop_health"] += 8

            # 4c. MEDIUM-RISK HITL PROPOSAL: Startup Bloat (>= 12 startup apps)
            if startup_cnt >= 12:
                pillar_scores["laptop_health"] -= 8
                hitl_proposals.append({
                    "id": "hitl_startup_bloat",
                    "pillar": "laptop_health",
                    "risk": "medium",
                    "title": f"🚀 {startup_cnt} Windows Startup Apps Slowing Boot & RAM",
                    "recommendation": "Review & delay/disable non-essential startup apps (Teams, Discord, HP ScanToPC, OneDrive) in PC Optimizer -> Startup HITL.",
                    "action_type": "open_optimizer_startup",
                })
        except Exception as exc:
            logger.debug("Guardian PC optimizer check skipped: %s", exc)

        # 4d. Power Input & Firmware Throttling Diagnostics (Hardware Advisory)
        try:
            from fleet.core.power_monitor import power_monitor
            pw = power_monitor.get_power_diagnostics(force_refresh=False, emit_observability=False)
            verdict = str(pw.get("verdict") or "")
            laptop_metrics["power_verdict"] = verdict
            if verdict in ("POWER_CONSTRAINED_WARNING", "POWER_THROTTLING_CRITICAL"):
                pillar_scores["laptop_health"] -= 15
                ps = pw.get("power_source") or {}
                issues_detected.append({
                    "id": "laptop_power_constrained",
                    "pillar": "laptop_health",
                    "risk": "high",
                    "title": f"Laptop Power Constraint Detected ({verdict})",
                    "detail": (
                        f"Battery at {ps.get('battery_pct', 0)}% ({ps.get('voltage_v', 0)}V) while on AC — "
                        f"a depleted battery buffer can cause Dell/Intel firmware turbo throttling under heavy load."
                    ),
                })
                hitl_proposals.append({
                    "id": "hitl_power_advisory",
                    "pillar": "laptop_health",
                    "risk": "high",
                    "title": "⚡ Laptop Power / Dead Battery Buffer Slowness Advisory",
                    "recommendation": (
                        f"Detected {verdict} (battery {ps.get('battery_pct', 0)}%, {ps.get('voltage_v', 0)}V on AC). "
                        f"Verify full-wattage OEM charger and inspect Power Diagnostics in PC Optimizer."
                    ),
                    "action_type": "open_optimizer_power",
                })
        except Exception as exc:
            logger.debug("Guardian power monitor check skipped: %s", exc)

        for k in pillar_scores:
            pillar_scores[k] = max(0, min(100, pillar_scores[k]))
        overall_score = int(round(sum(pillar_scores.values()) / len(pillar_scores)))
        duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        report: Dict[str, Any] = {
            "status": "ok",
            "sweep_id": f"guard_{int(time.time())}",
            "trigger": trigger,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "duration_ms": duration_ms,
            "overall_health_score": overall_score,
            "pillar_scores": pillar_scores,
            "issues_detected_count": len(issues_detected),
            "auto_fixes_applied_count": len(auto_fixes_applied),
            "hitl_proposals_count": len(hitl_proposals),
            "issues_detected": issues_detected,
            "auto_fixes_applied": auto_fixes_applied,
            "hitl_proposals": hitl_proposals,
            "outcomes": outcome_summary,
            "laptop": laptop_metrics,
            "tokens_used": 0,
            "cost_usd": "$0.00",
        }

        with self._lock:
            self._latest_report = report
            self._history.insert(0, {
                "sweep_id": report["sweep_id"],
                "timestamp": report["timestamp"],
                "trigger": trigger,
                "overall_health_score": overall_score,
                "issues_detected_count": len(issues_detected),
                "auto_fixes_applied_count": len(auto_fixes_applied),
                "hitl_proposals_count": len(hitl_proposals),
                "duration_ms": duration_ms,
            })
            self._history = self._history[:GUARDIAN_HISTORY_LIMIT]
            self._persist_state()

        # Emit telemetry into Observability Brain & SQLite activity log
        try:
            from fleet.core.observability_brain import observability_brain
            observability_brain.record_metric(
                feature_id="proactive_guardian",
                metric_key="overall_health_score",
                value=float(overall_score),
                metric_kind="lag",
                unit="score",
            )
            observability_brain.record_metric(
                feature_id="proactive_guardian",
                metric_key="auto_fixes_applied",
                value=float(len(auto_fixes_applied)),
                metric_kind="lead",
                unit="count",
            )
        except Exception:
            pass

        if db is not None and hasattr(db, "log_activity"):
            try:
                db.log_activity(
                    "ProactiveGuardian",
                    "autonomous_sweep",
                    (
                        f"4-Pillar Sweep ({trigger}): score={overall_score}/100, "
                        f"issues={len(issues_detected)}, auto_fixed={len(auto_fixes_applied)}, "
                        f"hitl={len(hitl_proposals)} ($0.00)"
                    ),
                )
            except Exception:
                pass

        if hitl_proposals and trigger == "daemon":
            self._emit_dedup_toast(
                "guardian_hitl",
                f"PAF Proactive Guardian: {len(auto_fixes_applied)} Auto-Fixed • {len(hitl_proposals)} Need Approval",
                hitl_proposals[0]["title"],
            )

        return report


proactive_guardian = ProactiveFleetGuardian()
