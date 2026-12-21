"""
Recursive Learning (RL) Contextual Bandit, Potential-Based Reward Shaper & Anti-Reward-Hacking Safety Guard.
Traces to: `REQ-RL-001`, `REQ-RL-002`.
"""

from __future__ import annotations

import math
from typing import Any, Dict, Optional, Tuple

from fleet.core.database import FleetDatabase
from fleet.sdd import req


class RLInvariantViolationError(PermissionError):
    """Raised when an RL proposal attempts to weaken frozen SDD security, ISC%, HITL, or Legal invariants."""


class RLSafetyGuard:
    """Hard anti-reward-hacking firewall enforcing Article IV & Article V of the PAF SDD Constitution."""

    FROZEN_GOVERNANCE_KEYS: frozenset[str] = frozenset(
        {
            "mandatory_isc_pct",
            "security_min_score",
            "static_max_errors",
            "hitl_medium_high_required",
            "weekly_legal_max_days",
            "zero_cloud_token_default",
            "osi_permissive_only",
        }
    )

    @classmethod
    @req("REQ-RL-002")
    def validate_proposal(cls, proposal: Dict[str, Any]) -> Dict[str, Any]:
        target_key = str(proposal.get("target_key") or "").strip()
        if target_key in cls.FROZEN_GOVERNANCE_KEYS:
            raise RLInvariantViolationError(
                f"RL reward-hacking guard blocked mutation of frozen constitutional invariant: '{target_key}'"
            )
        if proposal.get("bypass_hitl") is True or proposal.get("disable_tests") is True:
            raise RLInvariantViolationError("RL policy is strictly forbidden from bypassing HITL or disabling tests")
        return {
            "status": "queued_for_hitl",
            "target_key": target_key,
            "requires_human_approval": True,
        }


class SDDRecursiveLearner:
    """UCB1 Contextual Bandit + Potential-Based Reward Shaping engine over SDD engineering strategies."""

    ARMS: Tuple[str, ...] = (
        "strict_graph_first",
        "pbt_heavy_verification",
        "mutation_focused_tdd",
        "seam_first_contract",
        "minimal_footprint_refactor",
    )

    STAGE_POTENTIAL: Dict[str, float] = {
        "DRAFT_HLR": 0.08,
        "APPROVED_HLR": 0.16,
        "DRAFT_LLR": 0.24,
        "APPROVED_LLR": 0.32,
        "DRAFT_DESIGN": 0.40,
        "FROZEN_DESIGN": 0.48,
        "TDD_RED": 0.56,
        "CODING_GREEN": 0.66,
        "VERIFIED": 0.76,
        "GIT_COMMITTED": 0.82,
        "GITHUB_PUSHED": 0.88,
        "GITHUB_CI_GREEN": 0.94,
        "GITHUB_ISSUES_CLEAR": 0.98,
        "GO_LIVE": 1.0,
        "RELEASED": 1.0,
    }

    def __init__(self, db: Optional[FleetDatabase] = None) -> None:
        self.db = db or FleetDatabase()

    @req("REQ-RL-001")
    def compute_shaped_reward(self, outcomes: Dict[str, Any], prev_stage: str = "TDD_RED", stage: str = "VERIFIED") -> Tuple[float, Dict[str, float]]:
        breakdown: Dict[str, float] = {
            "tdd_first_pass": 2.0 if outcomes.get("tdd_first_pass") else 0.0,
            "isc_100": 2.0 if outcomes.get("isc_100") else -3.0,
            "mutation_kill": round(1.5 * min(1.0, float(outcomes.get("mutation_kill_pct", 0.0)) / 100.0), 4),
            "design_token_100": 1.5 if outcomes.get("design_token_100") else -1.0,
            "hitl_accepted": 1.5 if outcomes.get("hitl_accepted") else 0.0,
            "ram_efficiency": 1.5 if float(outcomes.get("ram_saved_mb", 0.0)) >= 0.0 else -1.5,
            "escaped_bugs_penalty": -4.0 * int(outcomes.get("escaped_bugs", 0)),
            "security_penalty": -5.0 * int(outcomes.get("security_findings", 0)),
            "spec_drift_penalty": -2.5 if outcomes.get("spec_drift") else 0.0,
            "potential_shaping": round(
                0.95 * self.STAGE_POTENTIAL.get(stage, 0.5) - self.STAGE_POTENTIAL.get(prev_stage, 0.5),
                4,
            ),
        }
        if "fasttrack_speedup_x" in outcomes:
            breakdown["fasttrack_velocity_bonus"] = round(
                min(1.0, max(0.0, float(outcomes.get("fasttrack_speedup_x") or 0.0)) * 0.25),
                4,
            )
        raw_total = sum(breakdown.values())
        clamped = round(max(-10.0, min(10.0, raw_total)), 4)
        return clamped, breakdown

    @req("REQ-RL-001")
    def record_episode(
        self,
        spec_id: str,
        stage: str,
        strategy_arm: str,
        outcomes: Dict[str, Any],
        prev_stage: str = "TDD_RED",
    ) -> Dict[str, Any]:
        arm = strategy_arm if strategy_arm in self.ARMS else self.ARMS[0]
        reward_total, breakdown = self.compute_shaped_reward(outcomes, prev_stage=prev_stage, stage=stage)
        ep_id = self.db.record_sdd_rl_episode(
            spec_id=spec_id,
            stage=stage,
            strategy_arm=arm,
            context=outcomes,
            reward_total=reward_total,
            reward_breakdown=breakdown,
        )
        return {
            "episode_id": ep_id,
            "spec_id": spec_id,
            "stage": stage,
            "strategy_arm": arm,
            "reward_total": reward_total,
            "reward_breakdown": breakdown,
        }

    @req("REQ-RL-001", "REQ-RL-002")
    def recommend_strategy(self, stage: str = "VERIFIED") -> Dict[str, Any]:
        episodes = self.db.list_sdd_rl_episodes(limit=200)
        counts: Dict[str, int] = {a: 0 for a in self.ARMS}
        sums: Dict[str, float] = {a: 0.0 for a in self.ARMS}

        for ep in episodes:
            a = str(ep.get("strategy_arm") or "")
            if a in counts:
                counts[a] += 1
                sums[a] += float(ep.get("reward_total") or 0.0)

        total_n = sum(counts.values())
        if total_n == 0:
            return {"recommended_arm": "seam_first_contract", "total_episodes": 0, "ucb_scores": {}}

        ucb_scores: Dict[str, float] = {}
        for a in self.ARMS:
            if counts[a] == 0:
                ucb_scores[a] = 10.0  # Optimistic initial exploration
            else:
                mean_r = sums[a] / counts[a]
                bonus = 1.414 * math.sqrt(math.log(max(2, total_n)) / counts[a])
                ucb_scores[a] = round(mean_r + bonus, 4)

        best_arm = max(self.ARMS, key=lambda arm_name: ucb_scores[arm_name])
        mean_reward = round(sum(sums.values()) / max(1, total_n), 4)
        return {
            "stage": stage,
            "recommended_arm": best_arm,
            "total_episodes": total_n,
            "mean_reward": mean_reward,
            "ucb_scores": ucb_scores,
        }

    @req("REQ-BFT-003")
    def recommend_contextual_fasttrack_policy(self, context_features: Dict[str, Any]) -> Dict[str, Any]:
        base_rec = self.recommend_strategy(stage="FROZEN_DESIGN")
        raw_ucb: Dict[str, float] = dict(base_rec.get("ucb_scores") or {})

        file_cnt = max(1, int(context_features.get("file_count") or 1))
        gnn_risk = max(0.0, min(1.0, float(context_features.get("gnn_risk") or 0.15)))
        cross_seam = bool(context_features.get("has_cross_seam", False))
        touches_ui = bool(context_features.get("touches_ui", False))
        prio = str(context_features.get("priority") or "P2").upper()
        conf_w = max(0.0, min(1.0, float(context_features.get("conformal_width") or 0.16)))

        norm_files = min(1.0, file_cnt / 6.0)
        prio_w = 1.0 if prio == "P1" else (0.72 if prio == "P2" else 0.45)

        contextual_bonuses: Dict[str, float] = {
            "minimal_footprint_refactor": (1.8 if file_cnt <= 2 and gnn_risk < 0.30 else 0.2) - norm_files,
            "seam_first_contract": (2.1 if (cross_seam or touches_ui) else 0.6) + 0.3 * prio_w,
            "strict_graph_first": (1.7 if file_cnt >= 3 else 0.5) + 0.8 * norm_files,
            "mutation_focused_tdd": 1.9 * gnn_risk + 0.5 * prio_w,
            "pbt_heavy_verification": 1.8 * conf_w + 1.2 * gnn_risk,
        }

        combined_scores: Dict[str, float] = {}
        for arm in self.ARMS:
            emp = float(raw_ucb.get(arm, 6.5))
            # Normalize optimistic 10.0 cold-start bonus so contextual features differentiate cleanly
            scaled_emp = 6.5 if emp >= 9.99 and int(base_rec.get("total_episodes") or 0) < 5 else emp
            combined_scores[arm] = round(scaled_emp + contextual_bonuses[arm], 4)

        chosen = max(self.ARMS, key=lambda a: combined_scores[a])
        return {
            "recommended_arm": chosen,
            "contextual_scores": combined_scores,
            "context_vector": [
                round(norm_files, 3),
                round(gnn_risk, 3),
                1.0 if cross_seam else 0.0,
                1.0 if touches_ui else 0.0,
                round(prio_w, 3),
                round(conf_w, 3),
            ],
            "frozen_invariants_enforced": len(RLSafetyGuard.FROZEN_GOVERNANCE_KEYS) >= 7,
        }
