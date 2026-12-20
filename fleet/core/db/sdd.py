"""
Spec-Driven Development (SDD), Hook Audit, Recursive Learning & Weekly Legal Gate repository mixin.
Persists compact authoritative governance state inside `fleet_memory.db` (`REQ-CORE-001`, `REQ-LEG-002`).
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
from typing import Any, Dict, List, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from fleet.core.db.base import BaseDatabase
    _DbBase = BaseDatabase
else:
    _DbBase = object


class SDDMixin(_DbBase):
    """Repository mixin for SDD specifications, HITL gate approvals, RL episodes, hook audits, and legal acknowledgments."""

    def upsert_sdd_spec(
        self,
        spec_id: str,
        title: str,
        track: str,
        stage: str,
        risk_tier: str = "low",
        traceability_pct: float = 0.0,
        gnn_risk_score: float = 0.0,
        manifest: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        manifest_str = json.dumps(manifest or {}, ensure_ascii=False)
        with self._get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT created_at FROM sdd_specs WHERE spec_id = ?", (spec_id,))
            existing = cur.fetchone()
            created_at = str(existing["created_at"]) if existing else now
            cur.execute(
                """
                INSERT INTO sdd_specs (
                    spec_id, title, track, stage, risk_tier,
                    traceability_pct, gnn_risk_score, manifest_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(spec_id) DO UPDATE SET
                    title = excluded.title,
                    track = excluded.track,
                    stage = excluded.stage,
                    risk_tier = excluded.risk_tier,
                    traceability_pct = excluded.traceability_pct,
                    gnn_risk_score = excluded.gnn_risk_score,
                    manifest_json = excluded.manifest_json,
                    updated_at = excluded.updated_at
                """,
                (
                    spec_id,
                    title,
                    track,
                    stage,
                    risk_tier,
                    float(traceability_pct),
                    float(gnn_risk_score),
                    manifest_str,
                    created_at,
                    now,
                ),
            )
            conn.commit()
        return self.get_sdd_spec(spec_id) or {}

    def get_sdd_spec(self, spec_id: str) -> Optional[Dict[str, Any]]:
        with self._get_connection() as conn:
            row = conn.execute("SELECT * FROM sdd_specs WHERE spec_id = ?", (spec_id,)).fetchone()
            if not row:
                return None
            rec = dict(row)
            try:
                rec["manifest"] = json.loads(rec.get("manifest_json") or "{}")
            except Exception:
                rec["manifest"] = {}
            return rec

    def list_sdd_specs(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM sdd_specs ORDER BY updated_at DESC LIMIT ?",
                (int(limit),),
            ).fetchall()
            out: List[Dict[str, Any]] = []
            for r in rows:
                d = dict(r)
                try:
                    d["manifest"] = json.loads(d.get("manifest_json") or "{}")
                except Exception:
                    d["manifest"] = {}
                out.append(d)
            return out

    def record_sdd_gate_approval(
        self,
        spec_id: str,
        stage_from: str,
        stage_to: str,
        decision: str,
        approver: str,
        hmac_signature: str,
        notes: str = "",
        expires_at_utc: Optional[str] = None,
    ) -> int:
        now = datetime.now(timezone.utc).isoformat()
        with self._get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO sdd_gate_approvals (
                    spec_id, stage_from, stage_to, decision, approver,
                    notes, expires_at_utc, hmac_signature, created_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    spec_id,
                    stage_from,
                    stage_to,
                    decision,
                    approver,
                    notes[:1000],
                    expires_at_utc,
                    hmac_signature,
                    now,
                ),
            )
            conn.commit()
            return int(cur.lastrowid or 0)

    def get_latest_sdd_overrides(self, spec_id: str, limit: int = 10) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            rows = conn.execute(
                """
                SELECT * FROM sdd_gate_approvals
                WHERE spec_id = ? AND decision = 'emergency_override'
                ORDER BY id DESC LIMIT ?
                """,
                (spec_id, int(limit)),
            ).fetchall()
            return [dict(r) for r in rows]

    def record_sdd_rl_episode(
        self,
        spec_id: str,
        stage: str,
        strategy_arm: str,
        context: Dict[str, Any],
        reward_total: float,
        reward_breakdown: Dict[str, float],
    ) -> int:
        now = datetime.now(timezone.utc).isoformat()
        with self._get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO sdd_rl_episodes (
                    spec_id, stage, strategy_arm, context_json,
                    reward_total, reward_breakdown_json, created_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    spec_id,
                    stage,
                    strategy_arm,
                    json.dumps(context, ensure_ascii=False),
                    float(reward_total),
                    json.dumps(reward_breakdown, ensure_ascii=False),
                    now,
                ),
            )
            conn.commit()
            return int(cur.lastrowid or 0)

    def list_sdd_rl_episodes(self, limit: int = 100) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM sdd_rl_episodes ORDER BY id DESC LIMIT ?",
                (int(limit),),
            ).fetchall()
            out: List[Dict[str, Any]] = []
            for r in rows:
                d = dict(r)
                try:
                    d["reward_breakdown"] = json.loads(d.get("reward_breakdown_json") or "{}")
                except Exception:
                    d["reward_breakdown"] = {}
                out.append(d)
            return out

    def record_sdd_hook_audit(
        self,
        hook_event: str,
        hook_mode: str,
        decision: str,
        tool_name: str = "",
        target_path: str = "",
        reason: str = "",
        latency_ms: float = 0.0,
        spec_id: str = "",
    ) -> int:
        now = datetime.now(timezone.utc).isoformat()
        with self._get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO sdd_hook_audit (
                    hook_event, tool_name, target_path, hook_mode,
                    decision, reason, latency_ms, spec_id, created_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    hook_event,
                    tool_name,
                    target_path[:500],
                    hook_mode,
                    decision,
                    reason[:1000],
                    float(latency_ms),
                    spec_id,
                    now,
                ),
            )
            # Bounded ring-buffer cap (<= 500 rows) per laptop RAM governance
            cur.execute(
                """
                DELETE FROM sdd_hook_audit
                WHERE id NOT IN (SELECT id FROM sdd_hook_audit ORDER BY id DESC LIMIT 500)
                """
            )
            conn.commit()
            return int(cur.lastrowid or 0)

    def list_sdd_hook_audits(self, limit: int = 30) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM sdd_hook_audit ORDER BY id DESC LIMIT ?",
                (int(limit),),
            ).fetchall()
            return [dict(r) for r in rows]

    def insert_legal_acknowledgment(
        self,
        disclaimer_version: str,
        disclaimer_sha256: str,
        acknowledged_at_utc: str,
        expires_at_utc: str,
        confirmation_statement: str,
        client_surface: str,
        hmac_signature: str,
    ) -> int:
        with self._get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO legal_acknowledgments (
                    disclaimer_version, disclaimer_sha256, acknowledged_at_utc,
                    expires_at_utc, confirmation_statement, client_surface, hmac_signature
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    disclaimer_version,
                    disclaimer_sha256,
                    acknowledged_at_utc,
                    expires_at_utc,
                    confirmation_statement[:500],
                    client_surface[:100],
                    hmac_signature,
                ),
            )
            conn.commit()
            return int(cur.lastrowid or 0)

    def get_latest_legal_acknowledgment(self) -> Optional[Dict[str, Any]]:
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM legal_acknowledgments ORDER BY id DESC LIMIT 1"
            ).fetchone()
            return dict(row) if row else None
