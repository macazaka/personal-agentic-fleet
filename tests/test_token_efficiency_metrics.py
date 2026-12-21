"""
TDD Red-to-Green & Integration Suite for PAF Deterministic Counterfactual Token Savings
vs. LLM Token Spend Ledger & Multi-Tier Efficiency Ratios (`SDD-TOKEN-EFFICIENCY-012`).

Traces to:
  - REQ-TEF-001 (Auditable Counterfactual Deterministic Tokens Saved `T_saved`)
  - REQ-TEF-002 (Exact & BPE-Calibrated PAF Tokens Spent `T_spent`)
  - REQ-TEF-003 (Core PAF Efficiency Lead & Lag Metrics Suite: `TER%`, `DER%`, `DLM`, `TPMO`, `CTR%`, `PCR%`)
  - REQ-TEF-004 (Idempotent Historical Telemetry Calibration & O(1) SQLite Ledger)
  - REQ-TEF-005 (Automatic Instrumentation Across Voice, Antigravity Router & SDD Gates)
  - REQ-TEF-006 (Observability & SDD Cockpit Integration, REST APIs & Mahadev Voice)
"""

from __future__ import annotations

from pathlib import Path
import re
from typing import Any, Dict
import urllib.parse

import pytest

from fleet.config import BASE_DIR
from fleet.core.database import FleetDatabase
from fleet.sdd import req
from fleet.sdd.complexity_and_biverify import BidirectionalSpecVerifier

PROJECT_ROOT = BASE_DIR.parent


class _CaptureHandler:
    def __init__(self) -> None:
        self.status_code: int = 200
        self.payload: Dict[str, Any] = {}

    def _send_json(self, data: Dict[str, Any], status: int = 200) -> None:
        self.status_code = status
        self.payload = data


@req("REQ-TEF-001", "REQ-TEF-002", "REQ-TEF-003")
def test_deterministic_tokens_saved_vs_spent_and_efficiency_ratios(tmp_path: Path) -> None:
    from fleet.core.token_efficiency import TokenEfficiencyEngine

    db = FleetDatabase(db_path=tmp_path / "tef_math.db")
    eng = TokenEfficiencyEngine(db=db, auto_backfill=False)

    # Zero-state boundary safety
    zero_rep = eng.get_efficiency_report()
    assert zero_rep["tokens_saved_total"] == 0
    assert zero_rep["tokens_spent_total"] == 0
    assert zero_rep["token_efficiency_rate_pct"] == 100.0
    assert zero_rep["deterministic_leverage_multiplier"] == 1.0

    # 1. Record deterministic Tier-0 savings + semantic cache hit savings
    eng.record_deterministic_savings(
        category="voice_fast_intent",
        subsystem="mahadev_voice",
        saved_tokens=400,
        savings_source="deterministic_tier0",
    )
    eng.record_deterministic_savings(
        category="sdd_cpg_gnn_biverify",
        subsystem="sdd_engine",
        saved_tokens=2600,
        savings_source="deterministic_tier0",
    )
    eng.record_deterministic_savings(
        category="semantic_cache_hit",
        subsystem="voice_turbo_router",
        saved_tokens=500,
        savings_source="semantic_cache",
    )

    # 2. Record 1 LLM turn spending 500 tokens while saving 500 tokens via compact context compression
    # Total saved = 400 + 2600 + 500 + 500 = 4,000; Total spent = 500
    # TER% = 4000 / (4000 + 500) = 88.89%
    # Operations: 3 zero-token (2 tier0 + 1 cache) vs 1 LLM => DER% = 3 / 4 = 75.0%
    # DLM = (4000 + 500) / 500 = 9.0x
    # TPMO = 500 / 4 = 125.0 tokens/outcome
    eng.record_llm_tokens_spent(
        subsystem="voice_turbo_router",
        model="gemini-4-hydrogen-low",
        tier="FAST_VOICE",
        input_tokens=200,
        output_tokens=250,
        reasoning_tokens=50,
        compressed_tokens_saved=500,
        provider_exact=True,
    )

    rep = eng.get_efficiency_report()
    assert rep["tokens_saved_total"] == 4000
    assert rep["tokens_spent_total"] == 500
    assert rep["tokens_saved_by_source"]["deterministic_tier0"] == 3000
    assert rep["tokens_saved_by_source"]["semantic_cache"] == 500
    assert rep["tokens_saved_by_source"]["prompt_compression"] == 500
    assert rep["token_efficiency_rate_pct"] == pytest.approx(88.89, abs=0.05)
    assert rep["deterministic_execution_ratio_pct"] == pytest.approx(75.0, abs=0.05)
    assert rep["deterministic_leverage_multiplier"] == pytest.approx(9.0, abs=0.05)
    assert rep["tokens_per_outcome"] == pytest.approx(125.0, abs=0.05)
    assert rep["prompt_compression_ratio_pct"] > 0.0
    assert rep["cost_saved_usd"] > rep["cost_spent_usd"]
    assert rep["efficiency_grade"] in ("A", "A+")

    # BPE calibration fallback when CLI omits exact token count
    bpe_rec = eng.record_llm_tokens_spent(
        subsystem="antigravity_cli",
        model="gemini-4-hydrogen-low",
        tier="BALANCED_VOICE",
        prompt_chars=400,
        reply_chars=600,
        provider_exact=False,
    )
    assert bpe_rec["accounting_method"] == "calibrated_bpe"
    assert bpe_rec["total_spent"] >= 250


@req("REQ-TEF-004")
def test_idempotent_historical_backfill_from_activity_logs(tmp_path: Path) -> None:
    from fleet.core.token_efficiency import TokenEfficiencyEngine

    db = FleetDatabase(db_path=tmp_path / "tef_backfill.db")
    db.log_activity("AutoHealer", "a2a_proactive_scan_complete", "Routed to system")
    db.log_activity("GmailManager", "classify_emails", "Processed 100 emails")
    db.log_activity("PCOptimizer", "ram_trim", "Trimmed idle working sets")
    db.log_activity("AntigravityCLI", "prompt_executed", "Explain quantum computing in simple terms")

    eng = TokenEfficiencyEngine(db=db, auto_backfill=True)
    first_rep = eng.get_efficiency_report()
    assert first_rep["tokens_saved_total"] > 0
    assert first_rep["tokens_spent_total"] > 0

    # Calling ensure_historical_backfill again MUST be 100% idempotent (zero double counting!)
    eng.ensure_historical_backfill()
    second_rep = eng.get_efficiency_report()
    assert second_rep["tokens_saved_total"] == first_rep["tokens_saved_total"]
    assert second_rep["tokens_spent_total"] == first_rep["tokens_spent_total"]


@req("REQ-TEF-005", "REQ-TEF-006")
def test_auto_instrumentation_observability_and_sdd_rest_ui_voice_and_biverify(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import fleet.api.observability_api as obs_api
    import fleet.api.sdd_api as sdd_api
    import fleet.server as srv
    from fleet.api.router import router
    from fleet.core.omnibar_dispatcher import transcribe_and_dispatch_voice_command

    # 1. Verify SDD-TOKEN-EFFICIENCY-012 passes 3-Gate Bidirectional Verification
    biv = BidirectionalSpecVerifier().audit_spec_full_biverification("SDD-TOKEN-EFFICIENCY-012")
    assert biv["all_passed"] is True

    # 2. Isolated DB wired to server, observability_api, and sdd_api
    db = FleetDatabase(db_path=tmp_path / "tef_api.db")
    monkeypatch.setattr(srv, "db", db)
    monkeypatch.setattr(sdd_api, "_get_srv_db", lambda: db)
    monkeypatch.setattr(sdd_api, "_get_srv_specs_root", lambda: tmp_path / "specs")
    _ = obs_api  # ensure routes registered

    # Deterministic voice turn auto-records T_saved and reports live token efficiency at $0.00!
    v_res = transcribe_and_dispatch_voice_command(
        "Mahadev how many tokens has PAF saved and spent?",
        db=db,
    )
    assert v_res["status"] == "ok"
    assert v_res["normalized_command"] == "observability:token_efficiency"
    assert v_res["tokens_used"] == 0

    # REST GET /api/observability/token_efficiency & POST /api/observability/token_efficiency/record
    h_post = _CaptureHandler()
    assert router.dispatch_post(
        h_post,
        "/api/observability/token_efficiency/record",
        {"kind": "saved", "category": "sdd_cpg_gnn_biverify", "subsystem": "sdd_engine", "saved_tokens": 1200},
    )
    assert h_post.status_code == 200

    h_get = _CaptureHandler()
    assert router.dispatch_get(
        h_get,
        "/api/observability/token_efficiency",
        urllib.parse.urlparse("/api/observability/token_efficiency"),
    )
    assert h_get.status_code == 200
    assert h_get.payload["tokens_saved_total"] >= 1200
    assert "token_efficiency_rate_pct" in h_get.payload

    # SDD Metrics endpoint includes token_efficiency telemetry
    h_sdd = _CaptureHandler()
    assert router.dispatch_get(h_sdd, "/api/sdd/metrics", urllib.parse.urlparse("/api/sdd/metrics"))
    assert h_sdd.status_code == 200
    assert "token_efficiency" in h_sdd.payload

    # UI files check (observability.js renders Token Efficiency KPIs, sdd.js has 0 raw #hex)
    obs_js = (PROJECT_ROOT / "fleet" / "web" / "static" / "js" / "observability.js").read_text(encoding="utf-8")
    sdd_js = (PROJECT_ROOT / "fleet" / "web" / "static" / "js" / "sdd.js").read_text(encoding="utf-8")
    assert "token_efficiency" in obs_js
    assert "token_efficiency" in sdd_js
    assert re.search(r"#[0-9a-fA-F]{3,8}\b", sdd_js) is None
