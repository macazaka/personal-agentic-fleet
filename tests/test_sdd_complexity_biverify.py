"""
TDD & Integration Suite for Mandatory Objective-Complexity Deep Research & 3-Gate Bidirectional
Specification Verification (`SDD-BIVERIFY-009`):
  - REQ-BIV-001: 8-Dimension Objective Spec Complexity Index (`SCI`) & `OCT-1..OCT-4` tiers
  - REQ-BIV-002: Mandatory Objective-Complexity Deep Research when creating `LLR`, `HLD`, and `LLD`
  - REQ-BIV-003: Bidirectional Gate 1 (`LLR <-> HLR` + Deep Research)
  - REQ-BIV-004: Bidirectional Gate 2 (`HLD <-> LLR` + Deep Research)
  - REQ-BIV-005: Bidirectional Gate 3 (`LLD <-> HLD` + Deep Research)
  - REQ-BIV-006: Constitution Article VII, `AutonomousSDDPipeline`, and `run_online_ci_sdd_gate` enforcement
  - REQ-BIV-007: `/api/sdd/biverify`, Polar-Obsidian `sdd.js` visualizer (`0` raw hex), and Mahadev Voice `sdd:biverify`
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict
import urllib.parse

import pytest

from fleet.sdd import req

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class _CaptureHandler:
    def __init__(self) -> None:
        self.status_code: int = 200
        self.response_data: Any = None
        self.headers: Dict[str, str] = {"Host": "127.0.0.1:7890"}

    def _send_json(self, data: Any, status: int = 200) -> None:
        self.status_code = status
        self.response_data = data


@req("REQ-BIV-001", "REQ-BIV-002")
def test_objective_complexity_index_eight_dimensions_and_stage_research_rules(tmp_path: Path) -> None:
    from fleet.sdd.complexity_and_biverify import ObjectiveComplexityEngine

    oce = ObjectiveComplexityEngine()

    # 1. Low-complexity single-module UI tweak -> OCT-1 / OCT-2 with lower SCI
    low_rep = oce.evaluate_spec_complexity(
        spec_id="FEAT-SIMPLE-001",
        title="Add tooltip label to task filter button",
        requirements=["REQ-SMP-001"],
        planned_files=["fleet/web/static/js/tasks.js"],
    )
    assert 0.0 <= low_rep["sci_score"] < 0.45
    assert len(low_rep["dimensions"]) == 8
    assert low_rep["tier"] in ("OCT-1", "OCT-2")
    assert low_rep["mandatory_stage_research"]["LLR"]["mandatory"] is True
    assert low_rep["mandatory_stage_research"]["HLD"]["mandatory"] is True
    assert low_rep["mandatory_stage_research"]["LLD"]["mandatory"] is True

    # 2. High-complexity multi-subsystem streaming, crypto/OAuth, CPG/GNN, Rust FFI feature -> higher SCI & rounds
    high_rep = oce.evaluate_spec_complexity(
        spec_id="FEAT-COMPLEX-900",
        title="Async streaming OAuth DPAPI crypto GNN CPG Rust FFI multi-thread voice router with OSI license firewall",
        requirements=[f"REQ-CMP-00{i}" for i in range(1, 10)],
        planned_files=[
            "rust/paf_sdd_core/src/lib.rs",
            "fleet/core/voice_turbo_router.py",
            "fleet/integrations/google_oauth_vault.py",
            "fleet/api/antigravity_api.py",
            "fleet/sdd/spec_engine.py",
            "fleet/web/static/js/antigravity.js",
        ],
    )
    assert high_rep["sci_score"] > low_rep["sci_score"] + 0.25
    assert high_rep["tier"] in ("OCT-3", "OCT-4")
    assert high_rep["min_research_rounds"] >= 3
    for stage_key in ("LLR", "HLD", "LLD"):
        rule = high_rep["mandatory_stage_research"][stage_key]
        assert rule["mandatory"] is True
        assert rule["min_rounds"] >= 3
    for gate_key in ("LLR_HLR", "HLD_LLR", "LLD_HLD"):
        g_rule = high_rep["mandatory_biverify_research"][gate_key]
        assert g_rule["mandatory"] is True
        assert g_rule["min_axes"] >= 3


@req("REQ-BIV-002", "REQ-BIV-003", "REQ-BIV-004", "REQ-BIV-005")
def test_three_bidirectional_verification_gates_catch_forward_and_reverse_defects() -> None:
    from fleet.sdd.complexity_and_biverify import BidirectionalSpecVerifier, ObjectiveComplexityEngine

    oce = ObjectiveComplexityEngine()
    verifier = BidirectionalSpecVerifier()
    comp = oce.evaluate_spec_complexity(
        spec_id="FEAT-TEST-BIV",
        title="Test bidirectional spec verifier",
        requirements=["REQ-TBV-001", "REQ-TBV-002"],
        planned_files=["fleet/sdd/complexity_and_biverify.py", "fleet/api/sdd_api.py"],
    )

    hlr_good = (
        "# 01 HLR\n"
        "- `REQ-TBV-001`: Compute complexity index in < 15 ms.\n"
        "- `REQ-TBV-002`: Expose REST verification endpoint.\n"
    )
    llr_missing_req2 = (
        "# 02 LLR\n"
        "## Stage-Specific Deep Research (LLR — Round 1, Round 2)\n"
        "- `LLR-TBV-001A` -> `REQ-TBV-001`: Compute SCI <= 1.0 in < 15 ms.\n"
    )
    # Forward defect: REQ-TBV-002 missing in LLR!
    g1_fwd_fail = verifier.verify_llr_vs_hlr_bidirectional(hlr_good, llr_missing_req2, comp)
    assert g1_fwd_fail["passed"] is False
    assert "REQ-TBV-002" in g1_fwd_fail["forward_hlr_to_llr"]["unallocated_hlr_reqs"]

    # Reverse defect: LLR introduces gold-plated REQ-TBV-999 not authorized by HLR!
    llr_orphan = (
        "# 02 LLR\n"
        "## Stage-Specific Deep Research (LLR — Round 1, Round 2)\n"
        "## Bidirectional Verification Gate 1: LLR <-> HLR (Verification Deep Research: Axis 1, Axis 2, Axis 3)\n"
        "- `LLR-TBV-001A` -> `REQ-TBV-001`: Compute SCI <= 1.0 in < 15 ms.\n"
        "- `LLR-TBV-002A` -> `REQ-TBV-002`: Return JSON in < 50 ms.\n"
        "- `LLR-TBV-999A` -> `REQ-TBV-999`: Unauthorized crypto mining daemon.\n"
    )
    g1_rev_fail = verifier.verify_llr_vs_hlr_bidirectional(hlr_good, llr_orphan, comp)
    assert g1_rev_fail["passed"] is False
    assert "REQ-TBV-999" in g1_rev_fail["reverse_llr_to_hlr"]["orphan_llr_refs"]

    # Clean LLR <-> HLR passes 100% in both directions!
    llr_good = (
        "# 02 LLR\n"
        "## Stage-Specific Deep Research (LLR — Round 1, Round 2, Round 3)\n"
        "- `LLR-TBV-001A` -> `REQ-TBV-001`: Compute SCI <= 1.0 in < 15 ms.\n"
        "- `LLR-TBV-002A` -> `REQ-TBV-002`: Return JSON in < 50 ms.\n"
        "## Bidirectional Verification Gate 1: LLR <-> HLR (Verification Deep Research: Axis 1, Axis 2, Axis 3)\n"
    )
    g1_ok = verifier.verify_llr_vs_hlr_bidirectional(hlr_good, llr_good, comp)
    assert g1_ok["passed"] is True

    # Gate 2 Reverse defect: HLD adds HLD-TBV-ROGUE component with zero LLR mapping!
    hld_rogue = (
        "# 03 HLD\n"
        "## Stage-Specific Deep Research (HLD — Round 1, Round 2, Round 3)\n"
        "- `HLD-TBV-CORE`: Allocates `LLR-TBV-001A` (`REQ-TBV-001`) and `LLR-TBV-002A` (`REQ-TBV-002`).\n"
        "- `HLD-TBV-ROGUE`: Unjustified background Kafka cluster.\n"
        "## Bidirectional Verification Gate 2: HLD <-> LLR (Verification Deep Research: Axis 1, Axis 2, Axis 3)\n"
    )
    g2_rev_fail = verifier.verify_hld_vs_llr_bidirectional(llr_good, hld_rogue, comp)
    assert g2_rev_fail["passed"] is False
    assert "HLD-TBV-ROGUE" in g2_rev_fail["reverse_hld_to_llr"]["unjustified_hld_components"]

    hld_good = (
        "# 03 HLD\n"
        "## Stage-Specific Deep Research (HLD — Round 1, Round 2, Round 3)\n"
        "- `HLD-TBV-CORE`: Allocates `LLR-TBV-001A` (`REQ-TBV-001`).\n"
        "- `HLD-TBV-API`: Allocates `LLR-TBV-002A` (`REQ-TBV-002`).\n"
        "## Bidirectional Verification Gate 2: HLD <-> LLR (Verification Deep Research: Axis 1, Axis 2, Axis 3)\n"
    )
    g2_ok = verifier.verify_hld_vs_llr_bidirectional(llr_good, hld_good, comp)
    assert g2_ok["passed"] is True

    # Gate 3 Forward & Reverse check (LLD <-> HLD): catches unimplemented HLD component AND layer-bypass drift!
    lld_missing_api = (
        "# 04 LLD\n"
        "## Stage-Specific Deep Research (LLD — Round 1, Round 2, Round 3)\n"
        "- `fleet/sdd/complexity_and_biverify.py` (`HLD-TBV-CORE`): `def evaluate_spec_complexity(...)`\n"
        "## Bidirectional Verification Gate 3: LLD <-> HLD (Verification Deep Research: Axis 1, Axis 2, Axis 3)\n"
    )
    g3_fwd_fail = verifier.verify_lld_vs_hld_bidirectional(
        hld_good,
        lld_missing_api,
        planned_files=["fleet/sdd/complexity_and_biverify.py"],
        complexity_report=comp,
    )
    assert g3_fwd_fail["passed"] is False
    assert "HLD-TBV-API" in g3_fwd_fail["forward_hld_to_lld"]["unrealized_hld_components"]

    lld_good = (
        "# 04 LLD\n"
        "## Stage-Specific Deep Research (LLD — Round 1, Round 2, Round 3)\n"
        "- `fleet/sdd/complexity_and_biverify.py` (`HLD-TBV-CORE`): `def evaluate_spec_complexity(...)`\n"
        "- `fleet/api/sdd_api.py` (`HLD-TBV-API`): `GET /api/sdd/biverify`\n"
        "## Bidirectional Verification Gate 3: LLD <-> HLD (Verification Deep Research: Axis 1, Axis 2, Axis 3)\n"
    )
    g3_ok = verifier.verify_lld_vs_hld_bidirectional(
        hld_good,
        lld_good,
        planned_files=["fleet/sdd/complexity_and_biverify.py", "fleet/api/sdd_api.py"],
        complexity_report=comp,
    )
    assert g3_ok["passed"] is True


@req("REQ-BIV-006", "REQ-BIV-007")
def test_real_specs_pipeline_ci_gate_api_visualizer_and_voice_biverification(tmp_path: Path) -> None:
    from fleet.api.router import router
    from fleet.core.database import FleetDatabase
    from fleet.core.omnibar_dispatcher import execute_voice_conversation_turn
    from fleet.sdd.autonomous_pipeline import AutonomousSDDPipeline
    from fleet.sdd.complexity_and_biverify import BidirectionalSpecVerifier
    from fleet.sdd.design_token_linter import verify_design_token_sync
    from fleet.sdd.github_devops_gate import run_online_ci_sdd_gate
    from fleet.sdd.spec_engine import SpecEngine

    verifier = BidirectionalSpecVerifier()

    # 1. Both SDD-BIVERIFY-009 and SDD-VOICE-TURBO-008 pass 100% stage Deep Research + 3-Gate Bidirectional Verification!
    for sid in ("SDD-BIVERIFY-009", "SDD-VOICE-TURBO-008"):
        audit = verifier.audit_spec_full_biverification(sid)
        assert audit["all_passed"] is True, f"{sid} failed biverify: {audit}"
        assert audit["stage_creation_research"]["all_passed"] is True
        assert audit["gates"]["llr_vs_hlr"]["passed"] is True
        assert audit["gates"]["hld_vs_llr"]["passed"] is True
        assert audit["gates"]["lld_vs_hld"]["passed"] is True

    # 2. AutonomousSDDPipeline auto-generates objective-complexity stage research & 3-gate bi-verification artifacts!
    tmp_db = FleetDatabase(db_path=tmp_path / "biv_auto.db")
    tmp_eng = SpecEngine(db=tmp_db, specs_root=tmp_path / "specs")
    pipe = AutonomousSDDPipeline(db=tmp_db, spec_engine=tmp_eng)
    auto_out = pipe.run_autonomous_to_pre_commit_dossier(
        spec_id="FEAT-AUTO-BIV-10",
        title="Autonomous OAuth Streaming Router",
        requirements=["REQ-ABV-001", "REQ-ABV-002"],
        planned_files=["fleet/core/voice_turbo_router.py", "fleet/api/sdd_api.py"],
    )
    assert auto_out["current_stage"] == "VERIFIED"
    assert auto_out["biverification_passed"] is True
    tmp_verifier = BidirectionalSpecVerifier(specs_root=tmp_path / "specs", db=tmp_db)
    assert tmp_verifier.audit_spec_full_biverification("FEAT-AUTO-BIV-10")["all_passed"] is True

    # 3. GitHub Actions CI SDD Gate includes objective_complexity_biverify_100 == True
    ci_rep = run_online_ci_sdd_gate()
    assert ci_rep["status"] == "PASS"
    assert ci_rep["checks"]["objective_complexity_biverify_100"] is True

    # 4. REST API (/api/sdd/biverify) + Visualizer Polar-Obsidian Token Check + Mahadev Voice Parity
    cap = _CaptureHandler()
    assert router.dispatch_get(
        cap,
        "/api/sdd/biverify",
        urllib.parse.urlparse("/api/sdd/biverify?spec_id=SDD-BIVERIFY-009"),
    ) is True
    assert cap.status_code == 200
    assert cap.response_data["all_passed"] is True

    sdd_js = (PROJECT_ROOT / "fleet" / "web" / "static" / "js" / "sdd.js").read_text(encoding="utf-8")
    assert "renderObjectiveComplexityBiverifySvg" in sdd_js
    assert verify_design_token_sync()["in_sync"] is True

    voice_res = execute_voice_conversation_turn("Mahadev verify LLR against HLR and HLD against LLD bidirectional specs")
    assert voice_res["status"] == "ok"
    assert voice_res["normalized_command"] == "sdd:biverify"
    assert voice_res["tokens_used"] == 0
