"""
PAF Deterministic Counterfactual Token Savings vs. LLM Token Spend Ledger
& Multi-Tier Efficiency Ratios (`SDD-TOKEN-EFFICIENCY-012`).

Core Metrics Defined & Computed:
  1. `T_saved` (`tokens_saved_total`): Counterfactual LLM tokens avoided via:
     - `deterministic_tier0`: 100% local deterministic rules, CPG/GNN/Bi-Verify, regex/AST scanners,
       PC Optimizer, Proactive AutoHealer, Email Triage, Voice Fast-Intents & Acoustic Noise Shields.
     - `semantic_cache`: Exact + Jaccard (`>= 0.86`) `VoiceSemanticCache` & `prompt_cache` hits.
     - `prompt_compression`: Context & effort tokens shaved off actual LLM calls via compact prompts.
  2. `T_spent` (`tokens_spent_total`): Actual LLM tokens consumed (`input + output + reasoning`),
     tracked with `"provider_exact"` counts or `"calibrated_bpe"` (`ceil(chars / 4)`) estimation.
  3. `TER%` (`token_efficiency_rate_pct`, Lag KPI): `T_saved / (T_saved + T_spent) * 100`
  4. `DER%` (`deterministic_execution_ratio_pct`, Lead KPI): `N_zero_token_ops / N_total_ops * 100`
  5. `DLM` (`deterministic_leverage_multiplier`, Lag KPI): `(T_saved + T_spent) / max(1, T_spent)`
  6. `TPMO` (`tokens_per_outcome`, Lag KPI): `T_spent / max(1, N_total_ops)`
  7. `CTR%` (`cache_token_hit_ratio_pct`, Lead KPI) & `PCR%` (`prompt_compression_ratio_pct`, Lead KPI)
  8. `Net Financial & Latency Dividend` (`cost_saved_usd`, `cost_spent_usd`, `net_savings_usd`, `hours_saved`)

Traces to: `REQ-TEF-001` .. `REQ-TEF-006`.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import logging
import math
import threading
import time
from typing import Any, Dict, List, Optional

from fleet.core.database import FleetDatabase
from fleet.sdd import req

logger = logging.getLogger(__name__)

# Conservative, auditable counterfactual token baselines per deterministic operation
COUNTERFACTUAL_TOKEN_BASELINES: Dict[str, int] = {
    "voice_fast_intent": 380,
    "acoustic_noise_shield": 220,
    "semantic_cache_hit": 480,
    "prompt_context_compression": 320,
    "sdd_cpg_gnn_biverify": 2800,
    "security_pii_scan": 2400,
    "email_rule_triage": 620,
    "pc_optimizer_self_heal": 450,
    "omnibar_health_agenda": 320,
    "scheduled_deterministic_job": 360,
}

# Blended USD per 1,000,000 tokens across routing tiers & frontier counterfactual
USD_PER_MILLION_TOKENS: Dict[str, float] = {
    "FAST_VOICE": 0.25,
    "BALANCED_VOICE": 0.80,
    "DEEP_VOICE": 3.50,
    "COUNTERFACTUAL_BASELINE": 2.00,
}

EFFORT_REASONING_MULTIPLIER: Dict[str, float] = {
    "FAST_VOICE": 0.12,
    "BALANCED_VOICE": 0.45,
    "DEEP_VOICE": 1.25,
}


@req("REQ-TEF-002")
def estimate_bpe_tokens(text_or_chars: Any) -> int:
    if isinstance(text_or_chars, (int, float)):
        char_len = max(0, int(text_or_chars))
    else:
        char_len = len(str(text_or_chars or ""))
    return int(math.ceil(char_len / 4.0)) if char_len > 0 else 0


@req("REQ-TEF-003")
def _grade_from_ter(ter_pct: float) -> str:
    if ter_pct >= 90.0:
        return "A+"
    if ter_pct >= 80.0:
        return "A"
    if ter_pct >= 65.0:
        return "B"
    return "C"


class TokenEfficiencyEngine:
    """Thread-safe O(1)-cached SQLite ledger quantifying deterministic tokens saved vs PAF tokens spent."""

    def __init__(
        self,
        db: Optional[FleetDatabase] = None,
        auto_backfill: bool = True,
    ) -> None:
        self.db = db or FleetDatabase()
        self._lock = threading.RLock()
        self._report_cache: Dict[int, tuple[float, Dict[str, Any]]] = {}
        self._init_schema()
        if auto_backfill:
            self.ensure_historical_backfill()

    @req("REQ-TEF-004")
    def _init_schema(self) -> None:
        with self.db._get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS token_efficiency_ledger (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    entry_kind TEXT NOT NULL,
                    savings_source TEXT NOT NULL DEFAULT 'none',
                    category TEXT NOT NULL,
                    subsystem TEXT NOT NULL,
                    model TEXT NOT NULL DEFAULT 'deterministic_local',
                    tier TEXT NOT NULL DEFAULT 'TIER_0_LOCAL',
                    op_count INTEGER NOT NULL DEFAULT 1,
                    tokens_saved INTEGER NOT NULL DEFAULT 0,
                    input_tokens INTEGER NOT NULL DEFAULT 0,
                    output_tokens INTEGER NOT NULL DEFAULT 0,
                    reasoning_tokens INTEGER NOT NULL DEFAULT 0,
                    tokens_spent INTEGER NOT NULL DEFAULT 0,
                    accounting_method TEXT NOT NULL DEFAULT 'counterfactual_baseline',
                    latency_saved_ms REAL NOT NULL DEFAULT 0.0,
                    created_at_utc TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_tef_created_kind
                ON token_efficiency_ledger(created_at_utc, entry_kind)
                """
            )
            conn.commit()

    @req("REQ-TEF-004")
    def ensure_historical_backfill(self) -> Dict[str, Any]:
        with self._lock:
            done_flag = self.db.get_setting("token_efficiency_backfill_v1", "")
            if done_flag == "done":
                return {"status": "already_calibrated", "inserted_groups": 0}

            now_iso = datetime.now(timezone.utc).isoformat()
            rows_to_insert: List[tuple[Any, ...]] = []

            try:
                with self.db._get_connection() as conn:
                    cur = conn.cursor()
                    cur.execute(
                        """
                        SELECT agent, action, COUNT(*) AS cnt, COALESCE(SUM(LENGTH(details)), 0) AS total_chars
                        FROM activity_logs
                        GROUP BY agent, action
                        """
                    )
                    grouped = cur.fetchall()
            except Exception as exc:
                logger.debug("Historical activity_logs scan skipped: %s", exc)
                grouped = []

            for grp in grouped:
                ag = str(grp[0] or "")
                act = str(grp[1] or "")
                cnt = max(0, int(grp[2] or 0))
                total_chars = max(0, int(grp[3] or 0))
                if cnt <= 0:
                    continue
                ag_low = ag.lower()
                act_low = act.lower()

                # Actual LLM execution calls in AntigravityCLI
                if ag_low == "antigravitycli" and "prompt" in act_low:
                    in_tok = max(cnt * 120, estimate_bpe_tokens(total_chars))
                    out_tok = cnt * 210
                    reas_tok = cnt * 45
                    tot_spent = in_tok + out_tok + reas_tok
                    rows_to_insert.append(
                        (
                            "spent",
                            "none",
                            "antigravity_llm_turn",
                            "antigravity_cli",
                            "antigravity-cli",
                            "BALANCED_VOICE",
                            cnt,
                            0,
                            in_tok,
                            out_tok,
                            reas_tok,
                            tot_spent,
                            "calibrated_bpe",
                            0.0,
                            now_iso,
                        )
                    )
                    continue

                # Classify deterministic fleet agents into conservative counterfactual token buckets
                if "gmail" in ag_low or "email" in ag_low:
                    cat, sub, base = "email_rule_triage", "email_intelligence", 620
                elif "healer" in ag_low or "optimizer" in ag_low:
                    cat, sub, base = "pc_optimizer_self_heal", "pc_optimizer_and_healer", 450
                elif "security" in ag_low or "pr_review" in ag_low:
                    cat, sub, base = "security_pii_scan", "security_and_sdd", 1400
                elif "health" in ag_low or "agenda" in ag_low:
                    cat, sub, base = "omnibar_health_agenda", "health_and_agenda", 320
                else:
                    cat, sub, base = "scheduled_deterministic_job", "fleet_daemon", 280

                rows_to_insert.append(
                    (
                        "saved",
                        "deterministic_tier0",
                        cat,
                        sub,
                        "deterministic_local",
                        "TIER_0_LOCAL",
                        cnt,
                        cnt * base,
                        0,
                        0,
                        0,
                        0,
                        "counterfactual_baseline",
                        float(cnt * 1800.0),
                        now_iso,
                    )
                )

            # Also credit verified/go-live SDD specs (6-layer CPG + GraphSAGE GNN + 3-Gate Bi-Verify)
            try:
                sdd_specs = self.db.list_sdd_specs(limit=50)
                if sdd_specs:
                    sdd_cnt = len(sdd_specs)
                    rows_to_insert.append(
                        (
                            "saved",
                            "deterministic_tier0",
                            "sdd_cpg_gnn_biverify",
                            "sdd_engine",
                            "rust_sqlite_cpg_gnn",
                            "TIER_0_LOCAL",
                            sdd_cnt,
                            sdd_cnt * COUNTERFACTUAL_TOKEN_BASELINES["sdd_cpg_gnn_biverify"],
                            0,
                            0,
                            0,
                            0,
                            "counterfactual_baseline",
                            float(sdd_cnt * 6500.0),
                            now_iso,
                        )
                    )
            except Exception as exc:
                logger.debug("SDD spec backfill skipped: %s", exc)

            if rows_to_insert:
                with self.db._get_connection() as conn:
                    cur = conn.cursor()
                    cur.executemany(
                        """
                        INSERT INTO token_efficiency_ledger (
                            entry_kind, savings_source, category, subsystem, model, tier,
                            op_count, tokens_saved, input_tokens, output_tokens, reasoning_tokens,
                            tokens_spent, accounting_method, latency_saved_ms, created_at_utc
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        rows_to_insert,
                    )
                    conn.commit()

            self.db.set_setting("token_efficiency_backfill_v1", "done")
            self._report_cache.clear()
            return {"status": "calibrated", "inserted_groups": len(rows_to_insert)}

    @req("REQ-TEF-001")
    def record_deterministic_savings(
        self,
        category: str,
        subsystem: str,
        saved_tokens: Optional[int] = None,
        payload_chars: int = 0,
        savings_source: str = "deterministic_tier0",
        latency_saved_ms: float = 2400.0,
        op_count: int = 1,
    ) -> Dict[str, Any]:
        clean_cat = str(category or "voice_fast_intent").strip()
        clean_sub = str(subsystem or "fleet_core").strip()
        clean_src = (
            savings_source
            if savings_source in ("deterministic_tier0", "semantic_cache", "prompt_compression")
            else "deterministic_tier0"
        )
        base_tok = COUNTERFACTUAL_TOKEN_BASELINES.get(clean_cat, 360)
        eff_saved = (
            max(0, int(saved_tokens))
            if saved_tokens is not None
            else max(base_tok, estimate_bpe_tokens(payload_chars) + 180)
        )
        eff_ops = max(0, int(op_count))
        now_iso = datetime.now(timezone.utc).isoformat()

        with self._lock:
            with self.db._get_connection() as conn:
                cur = conn.cursor()
                cur.execute(
                    """
                    INSERT INTO token_efficiency_ledger (
                        entry_kind, savings_source, category, subsystem, model, tier,
                        op_count, tokens_saved, input_tokens, output_tokens, reasoning_tokens,
                        tokens_spent, accounting_method, latency_saved_ms, created_at_utc
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, 0, 0, 0, ?, ?, ?)
                    """,
                    (
                        "saved",
                        clean_src,
                        clean_cat,
                        clean_sub,
                        "deterministic_local",
                        "TIER_0_LOCAL",
                        eff_ops,
                        eff_saved,
                        "counterfactual_baseline",
                        float(max(0.0, latency_saved_ms)),
                        now_iso,
                    ),
                )
                conn.commit()
            self._report_cache.clear()

        return {
            "status": "ok",
            "entry_kind": "saved",
            "savings_source": clean_src,
            "category": clean_cat,
            "subsystem": clean_sub,
            "tokens_saved": eff_saved,
        }

    @req("REQ-TEF-002")
    def record_llm_tokens_spent(
        self,
        subsystem: str,
        model: str = "gemini-4-hydrogen-low",
        tier: str = "FAST_VOICE",
        input_tokens: int = 0,
        output_tokens: int = 0,
        reasoning_tokens: int = 0,
        prompt_chars: int = 0,
        reply_chars: int = 0,
        compressed_tokens_saved: int = 0,
        provider_exact: bool = False,
    ) -> Dict[str, Any]:
        clean_sub = str(subsystem or "voice_turbo_router").strip()
        clean_model = str(model or "gemini-4-hydrogen-low").strip()
        clean_tier = str(tier or "FAST_VOICE").strip().upper()

        if provider_exact and (input_tokens + output_tokens + reasoning_tokens) > 0:
            eff_in = max(0, int(input_tokens))
            eff_out = max(0, int(output_tokens))
            eff_reas = max(0, int(reasoning_tokens))
            method = "provider_exact"
        else:
            eff_in = max(int(input_tokens), estimate_bpe_tokens(prompt_chars))
            eff_out = max(int(output_tokens), estimate_bpe_tokens(reply_chars))
            mult = EFFORT_REASONING_MULTIPLIER.get(clean_tier, 0.20)
            eff_reas = max(int(reasoning_tokens), int(math.ceil(eff_out * mult)))
            method = "calibrated_bpe"

        tot_spent = eff_in + eff_out + eff_reas
        comp_saved = max(0, int(compressed_tokens_saved))
        now_iso = datetime.now(timezone.utc).isoformat()

        with self._lock:
            with self.db._get_connection() as conn:
                cur = conn.cursor()
                cur.execute(
                    """
                    INSERT INTO token_efficiency_ledger (
                        entry_kind, savings_source, category, subsystem, model, tier,
                        op_count, tokens_saved, input_tokens, output_tokens, reasoning_tokens,
                        tokens_spent, accounting_method, latency_saved_ms, created_at_utc
                    ) VALUES (?, 'none', 'llm_inference', ?, ?, ?, 1, 0, ?, ?, ?, ?, ?, 0.0, ?)
                    """,
                    (
                        "spent",
                        clean_sub,
                        clean_model,
                        clean_tier,
                        eff_in,
                        eff_out,
                        eff_reas,
                        tot_spent,
                        method,
                        now_iso,
                    ),
                )
                if comp_saved > 0:
                    cur.execute(
                        """
                        INSERT INTO token_efficiency_ledger (
                            entry_kind, savings_source, category, subsystem, model, tier,
                            op_count, tokens_saved, input_tokens, output_tokens, reasoning_tokens,
                            tokens_spent, accounting_method, latency_saved_ms, created_at_utc
                        ) VALUES ('saved', 'prompt_compression', 'prompt_context_compression', ?, ?, ?, 0, ?, 0, 0, 0, 0, 'prompt_delta', 350.0, ?)
                        """,
                        (clean_sub, clean_model, clean_tier, comp_saved, now_iso),
                    )
                conn.commit()
            self._report_cache.clear()

        return {
            "status": "ok",
            "entry_kind": "spent",
            "subsystem": clean_sub,
            "model": clean_model,
            "tier": clean_tier,
            "input_tokens": eff_in,
            "output_tokens": eff_out,
            "reasoning_tokens": eff_reas,
            "total_spent": tot_spent,
            "compressed_tokens_saved": comp_saved,
            "accounting_method": method,
        }

    @req("REQ-TEF-003")
    def get_efficiency_report(self, window_days: int = 30) -> Dict[str, Any]:
        eff_days = max(1, min(3650, int(window_days)))
        now_mono = time.monotonic()
        with self._lock:
            cached = self._report_cache.get(eff_days)
            if cached and (now_mono - cached[0]) < 3.0:
                return dict(cached[1])

            cutoff_iso = (datetime.now(timezone.utc) - timedelta(days=eff_days)).isoformat()
            saved_by_source: Dict[str, int] = {
                "deterministic_tier0": 0,
                "semantic_cache": 0,
                "prompt_compression": 0,
            }
            saved_by_subsystem: Dict[str, int] = {}
            spent_by_tier: Dict[str, int] = {}
            zero_token_ops = 0
            llm_ops = 0
            total_in_tok = 0
            total_out_tok = 0
            total_reas_tok = 0
            total_latency_saved_ms = 0.0

            with self.db._get_connection() as conn:
                cur = conn.cursor()
                cur.execute(
                    """
                    SELECT
                        entry_kind,
                        savings_source,
                        subsystem,
                        tier,
                        SUM(op_count) AS ops,
                        SUM(tokens_saved) AS t_saved,
                        SUM(input_tokens) AS t_in,
                        SUM(output_tokens) AS t_out,
                        SUM(reasoning_tokens) AS t_reas,
                        SUM(tokens_spent) AS t_spent,
                        SUM(latency_saved_ms) AS lat_ms
                    FROM token_efficiency_ledger
                    WHERE created_at_utc >= ?
                    GROUP BY entry_kind, savings_source, subsystem, tier
                    """,
                    (cutoff_iso,),
                )
                rows = cur.fetchall()

            for r in rows:
                kind = str(r[0] or "")
                src = str(r[1] or "none")
                sub = str(r[2] or "fleet_core")
                tier = str(r[3] or "TIER_0_LOCAL")
                ops = max(0, int(r[4] or 0))
                t_sav = max(0, int(r[5] or 0))
                t_in = max(0, int(r[6] or 0))
                t_out = max(0, int(r[7] or 0))
                t_reas = max(0, int(r[8] or 0))
                t_sp = max(0, int(r[9] or 0))
                lat = float(r[10] or 0.0)

                if kind == "saved":
                    if src in saved_by_source:
                        saved_by_source[src] += t_sav
                    else:
                        saved_by_source["deterministic_tier0"] += t_sav
                    saved_by_subsystem[sub] = saved_by_subsystem.get(sub, 0) + t_sav
                    if src != "prompt_compression":
                        zero_token_ops += ops
                    total_latency_saved_ms += lat
                elif kind == "spent":
                    spent_by_tier[tier] = spent_by_tier.get(tier, 0) + t_sp
                    llm_ops += ops
                    total_in_tok += t_in
                    total_out_tok += t_out
                    total_reas_tok += t_reas

            tokens_saved_total = sum(saved_by_source.values())
            tokens_spent_total = sum(spent_by_tier.values())
            counterfactual_demand = tokens_saved_total + tokens_spent_total
            total_ops = zero_token_ops + llm_ops

            ter_pct = (
                round((tokens_saved_total / float(counterfactual_demand)) * 100.0, 2)
                if counterfactual_demand > 0
                else 100.0
            )
            der_pct = (
                round((zero_token_ops / float(total_ops)) * 100.0, 2)
                if total_ops > 0
                else 100.0
            )
            dlm = (
                round(counterfactual_demand / float(max(1, tokens_spent_total)), 2)
                if counterfactual_demand > 0
                else 1.0
            )
            tpmo = round(tokens_spent_total / float(max(1, total_ops)), 2) if total_ops > 0 else 0.0

            cache_saved = saved_by_source["semantic_cache"]
            cache_denom = cache_saved + tokens_spent_total
            ctr_pct = round((cache_saved / float(cache_denom)) * 100.0, 2) if cache_denom > 0 else 0.0

            comp_saved = saved_by_source["prompt_compression"]
            comp_denom = comp_saved + total_in_tok
            pcr_pct = round((comp_saved / float(comp_denom)) * 100.0, 2) if comp_denom > 0 else 0.0

            cost_saved_usd = round(
                (tokens_saved_total / 1_000_000.0) * USD_PER_MILLION_TOKENS["COUNTERFACTUAL_BASELINE"],
                4,
            )
            cost_spent_usd = round(
                sum(
                    (toks / 1_000_000.0) * USD_PER_MILLION_TOKENS.get(tr, 0.80)
                    for tr, toks in spent_by_tier.items()
                ),
                4,
            )

            report: Dict[str, Any] = {
                "status": "ok",
                "window_days": eff_days,
                "efficiency_grade": _grade_from_ter(ter_pct),
                "tokens_saved_total": tokens_saved_total,
                "tokens_spent_total": tokens_spent_total,
                "counterfactual_token_demand": counterfactual_demand,
                "token_efficiency_rate_pct": ter_pct,
                "deterministic_execution_ratio_pct": der_pct,
                "deterministic_leverage_multiplier": dlm,
                "tokens_per_outcome": tpmo,
                "cache_token_hit_ratio_pct": ctr_pct,
                "prompt_compression_ratio_pct": pcr_pct,
                "cost_saved_usd": cost_saved_usd,
                "cost_spent_usd": cost_spent_usd,
                "net_savings_usd": round(cost_saved_usd - cost_spent_usd, 4),
                "latency_hours_saved": round(total_latency_saved_ms / 3_600_000.0, 2),
                "operations": {
                    "deterministic_and_cached_ops": zero_token_ops,
                    "llm_ops": llm_ops,
                    "total_ops": total_ops,
                },
                "tokens_saved_by_source": saved_by_source,
                "tokens_saved_by_subsystem": dict(
                    sorted(saved_by_subsystem.items(), key=lambda kv: kv[1], reverse=True)
                ),
                "tokens_spent_breakdown": {
                    "input_tokens": total_in_tok,
                    "output_tokens": total_out_tok,
                    "reasoning_tokens": total_reas_tok,
                    "by_tier": spent_by_tier,
                },
                "financial_and_latency_dividend": {
                    "cost_saved_usd": cost_saved_usd,
                    "cost_spent_usd": cost_spent_usd,
                    "net_savings_usd": round(cost_saved_usd - cost_spent_usd, 4),
                    "latency_hours_saved": round(total_latency_saved_ms / 3_600_000.0, 2),
                },
                "metric_definitions": [
                    {
                        "id": "T_SAVED",
                        "kind": "lag",
                        "name": "Deterministic & Cached Tokens Saved",
                        "formula": "sum(Tier0_Counterfactual + Semantic_Cache_Hits + Prompt_Compression_Delta)",
                        "target": "Maximize",
                    },
                    {
                        "id": "T_SPENT",
                        "kind": "lag",
                        "name": "PAF LLM Tokens Spent",
                        "formula": "sum(Input_Tokens + Output_Tokens + Reasoning_Tokens)",
                        "target": "Minimize per outcome",
                    },
                    {
                        "id": "TER_PCT",
                        "kind": "lag",
                        "name": "Token Efficiency / Avoidance Rate (TER%)",
                        "formula": "T_saved / (T_saved + T_spent) * 100",
                        "target": ">= 85.0%",
                    },
                    {
                        "id": "DER_PCT",
                        "kind": "lead",
                        "name": "Deterministic Execution Ratio (DER%)",
                        "formula": "(N_deterministic + N_cache_hit) / N_total_ops * 100",
                        "target": ">= 80.0%",
                    },
                    {
                        "id": "DLM",
                        "kind": "lag",
                        "name": "Deterministic Leverage Multiplier (DLM)",
                        "formula": "(T_saved + T_spent) / max(1, T_spent)",
                        "target": ">= 6.0x",
                    },
                    {
                        "id": "TPMO",
                        "kind": "lag",
                        "name": "Tokens Spent Per Meaningful Outcome (TPMO)",
                        "formula": "T_spent / max(1, N_total_ops)",
                        "target": "<= 150 tok/op",
                    },
                ],
            }
            self._report_cache[eff_days] = (now_mono, report)
            return dict(report)


_SINGLETON_LOCK = threading.Lock()
_SINGLETON_ENGINE: Optional[TokenEfficiencyEngine] = None
_SINGLETON_DB_PATH: str = ""


@req("REQ-TEF-004", "REQ-TEF-005")
def get_token_efficiency_engine(db: Optional[FleetDatabase] = None) -> TokenEfficiencyEngine:
    global _SINGLETON_ENGINE, _SINGLETON_DB_PATH
    if db is not None:
        p_str = str(getattr(db, "db_path", ""))
        with _SINGLETON_LOCK:
            if _SINGLETON_ENGINE is not None and p_str and _SINGLETON_DB_PATH == p_str:
                return _SINGLETON_ENGINE
        return TokenEfficiencyEngine(db=db)

    eff_db = FleetDatabase()
    p_str = str(getattr(eff_db, "db_path", ""))
    with _SINGLETON_LOCK:
        if _SINGLETON_ENGINE is None or _SINGLETON_DB_PATH != p_str:
            _SINGLETON_ENGINE = TokenEfficiencyEngine(db=eff_db)
            _SINGLETON_DB_PATH = p_str
        return _SINGLETON_ENGINE
