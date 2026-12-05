"""
Observability Brain Agent for Personal Agentic Fleet.
Monitors Lead/Lag metrics across all features and agents with zero CPU/RAM overload,
verifies correlation-to-causation when idle, delivers L1-L3 upgrades overnight,
and surfaces L4 critical decisions in a daily refreshed dashboard.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional

from fleet.api import observability_api
from fleet.core.base_agent import FleetAgent
from fleet.core.observability_brain import observability_brain


class ObservabilityAgent(FleetAgent):
    def __init__(self, agent_dir: Optional[Path] = None, *args, **kwargs):
        if agent_dir is None:
            agent_dir = Path(__file__).resolve().parent
        super().__init__(agent_dir=agent_dir, *args, **kwargs)

    @property
    def id(self) -> str:
        return "observability"

    @property
    def name(self) -> str:
        return "Observability"

    @property
    def icon(self) -> str:
        return "🔭"

    @property
    def order(self) -> int:
        return 35

    @property
    def is_default(self) -> bool:
        return False

    def get_agent_settings_schema(self) -> List[Dict[str, Any]]:
        return [
            {
                "id": "auto_upgrade_overnight",
                "label": "Autonomous Overnight Upgrades (L1-L3)",
                "type": "boolean",
                "default": True,
                "description": "Automatically apply verified L1-L3 enhancements during night sleep window while escalating L4 to owner",
            },
            {
                "id": "sleep_start_hour",
                "label": "Night Sleep Window Start Hour (0-23)",
                "type": "number",
                "default": 1,
                "description": "Local hour when overnight auto-upgrades may begin (default 01:00)",
            },
            {
                "id": "sleep_end_hour",
                "label": "Night Sleep Window End Hour (0-23)",
                "type": "number",
                "default": 5,
                "description": "Local hour when overnight auto-upgrades stop (default 05:00)",
            },
            {
                "id": "idle_cpu_max_pct",
                "label": "Idle CPU Guard Ceiling (%)",
                "type": "number",
                "default": 35,
                "description": "Defer causal correlation analysis whenever laptop CPU exceeds this percentage",
            },
        ]

    def register_routes(self, router) -> None:
        router.include_router(observability_api.router)

    def execute_task(self, task: str, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        t_low = (task or "").strip().lower()
        p = payload if isinstance(payload, dict) else {}
        db = getattr(self, "db", None)
        if db is None:
            from fleet.core.database import FleetDatabase
            db = FleetDatabase()

        if t_low in ("analyze", "causal_scan", "correlate"):
            res = observability_brain.run_causal_analysis(db=db, force=bool(p.get("force", True)))
            return {
                "status": "success",
                "title": "🧠 Idle Causal Correlation Scan Complete",
                "message": (
                    f"Verified {res.get('verified_causal_count', 0)} causal issue(s) and "
                    f"rejected {res.get('rejected_spurious_count', 0)} non-causal correlation(s)."
                ),
                "report": res,
            }
        if t_low in ("overnight_upgrade", "upgrade"):
            res = observability_brain.run_overnight_auto_upgrade(
                db=db,
                force=bool(p.get("force", False)),
                dry_run=bool(p.get("dry_run", True)),
            )
            return {
                "status": "success",
                "title": "🌙 Overnight Fleet Upgrade Engine",
                "message": (
                    f"Status: {res.get('status')} | Applied/Ready: {res.get('applied_count', 0)} | "
                    f"Escalated L4: {res.get('escalated_l4_count', 0)}"
                ),
                "report": res,
            }
        digest = observability_brain.refresh_daily_observability_digest(db=db, force=bool(p.get("force", False)))
        kpis = digest.get("kpis") or {}
        return {
            "status": "success",
            "title": f"🔭 Daily Observability Digest ({digest.get('digest_date')})",
            "message": (
                f"Monitoring {kpis.get('monitored_features', 0)} features/agents • "
                f"{kpis.get('verified_causal_issues', 0)} verified causal issue(s) • "
                f"{kpis.get('l4_owner_decisions_pending', 0)} L4 critical decision(s) pending."
            ),
            "digest": digest,
        }
