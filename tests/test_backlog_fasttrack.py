"""
TDD Red-to-Green & Integration Suite for Multi-System Backlog Fast-Track Accelerator:
CPG Test-Case Prioritization, GraphSAGE GNN Change-Set Risk & Lane Classification,
Contextual Bandit RL, Spec-Code GraphRAG, Conformal Calibration & Zero-Conflict
Welsh-Powell Wave Graph Coloring (`SDD-BACKLOG-FASTTRACK-013`).

Traces to:
  - REQ-BFT-001 (CPG Core Corpus Auto-Bootstrap & Test-Case Prioritization / TCP)
  - REQ-BFT-002 (GNN Multi-File Change-Set Risk & Conformal Fast-Track Lane Classifier)
  - REQ-BFT-003 (Contextual RL Strategy Bandit & Velocity-Aware Reward Shaping)
  - REQ-BFT-004 (`$0.00` GraphRAG Backlog Localization, `FastTrackIndex` & Zero-Conflict Waves)
  - REQ-BFT-005 (1-Click Single & Wave Fast-Track Promotion to `FROZEN_DESIGN` + Bi-Verify + TDD Scaffold)
  - REQ-BFT-006 (Backlog & SDD REST APIs, Polar-Obsidian UI & `$0.00` Mahadev Voice)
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
from fleet.sdd.cpg_store import CPGStore
from fleet.sdd.gnn_engine import SDDGNNEngine
from fleet.sdd.rl_engine import SDDRecursiveLearner
from fleet.sdd.spec_engine import SpecEngine

PROJECT_ROOT = BASE_DIR.parent


class _CaptureHandler:
    def __init__(self) -> None:
        self.status_code: int = 200
        self.payload: Dict[str, Any] = {}

    def _send_json(self, data: Dict[str, Any], status: int = 200) -> None:
        self.status_code = status
        self.payload = data


@req("REQ-BFT-001", "REQ-BFT-002", "REQ-BFT-003")
def test_cpg_test_prioritization_gnn_changeset_lane_and_contextual_rl_bandit(tmp_path: Path) -> None:
    cpg = CPGStore(db_path=tmp_path / "bft_cpg.db")
    boot = cpg.ensure_core_corpus_indexed()
    assert boot["indexed_files_total"] >= 8

    # 1. CPG Test-Case Prioritization maps target modules to minimal targeted pytest suite
    tcp = cpg.select_impacted_tests(["fleet/core/voice_turbo_router.py", "fleet/core/token_efficiency.py"])
    assert "tests/test_voice_turbo_router.py" in tcp["selected_test_files"]
    assert "tests/test_token_efficiency_metrics.py" in tcp["selected_test_files"]
    assert tcp["pytest_command"].startswith("pytest ")
    assert tcp["estimated_time_reduction_pct"] >= 70.0

    # 2. GNN Multi-File Change-Set Risk & Conformal Fast-Track Lane Classifier
    gnn = SDDGNNEngine(cpg_store=cpg)
    single_rep = gnn.score_backlog_changeset(["fleet/core/token_efficiency.py"], blast_node_count=3)
    assert single_rep["recommended_lane"] in ("lite_sdd_express", "full_sdd_fast_track")
    assert "conformal_interval" in single_rep

    multi_rep = gnn.score_backlog_changeset(
        [
            "fleet/core/voice_turbo_router.py",
            "fleet/core/omnibar_dispatcher.py",
            "fleet/api/antigravity_api.py",
            "fleet/web/static/js/antigravity.js",
        ],
        blast_node_count=35,
    )
    assert multi_rep["recommended_lane"] in ("full_sdd_fast_track", "full_sdd_deep_research")

    # 3. Contextual RL Bandit + Velocity Reward Shaping (with RLSafetyGuard invariants intact)
    db = FleetDatabase(db_path=tmp_path / "bft_rl.db")
    rl = SDDRecursiveLearner(db=db)
    pol_small = rl.recommend_contextual_fasttrack_policy(
        {
            "file_count": 1,
            "gnn_risk": 0.11,
            "has_cross_seam": False,
            "touches_ui": False,
            "priority": "P1",
            "conformal_width": 0.12,
        }
    )
    pol_seam = rl.recommend_contextual_fasttrack_policy(
        {
            "file_count": 4,
            "gnn_risk": 0.31,
            "has_cross_seam": True,
            "touches_ui": True,
            "priority": "P1",
            "conformal_width": 0.24,
        }
    )
    assert pol_small["recommended_arm"] in rl.ARMS
    assert pol_seam["recommended_arm"] in rl.ARMS
    assert pol_seam["frozen_invariants_enforced"] is True


@req("REQ-BFT-004", "REQ-BFT-005")
def test_zero_conflict_wave_coloring_and_autonomous_frozen_design_fasttrack_promotion(tmp_path: Path) -> None:
    from fleet.core.token_efficiency import TokenEfficiencyEngine
    from fleet.sdd.backlog_fasttrack import BacklogFastTrackEngine

    db = FleetDatabase(db_path=tmp_path / "bft_waves.db")
    cpg = CPGStore(db_path=tmp_path / "bft_waves_cpg.db")
    eng = SpecEngine(db=db, specs_root=tmp_path / "specs")
    tef = TokenEfficiencyEngine(db=db, auto_backfill=False)

    # Item A and Item B both target voice_turbo_router.py (CONFLICT -> must land in separate waves!)
    id_a = db.add_feature_backlog_item(
        title="Enhance fleet/core/voice_turbo_router.py streaming jitter buffer",
        description="Tune UrgentClauseStreamAccumulator in fleet/core/voice_turbo_router.py",
        category="Voice",
        priority="P1",
        status="Planned",
        target_version="v2.27.0",
    )
    id_b = db.add_feature_backlog_item(
        title="Upgrade fleet/core/voice_turbo_router.py semantic cache TTL",
        description="Add adaptive TTL decay to VoiceSemanticCache in fleet/core/voice_turbo_router.py",
        category="Voice",
        priority="P2",
        status="Planned",
        target_version="v2.27.0",
    )
    # Item C targets fleet/core/optimizer.py (DISJOINT -> can run in Wave 1 concurrently with Item A!)
    id_c = db.add_feature_backlog_item(
        title="Add battery thermal throttle hint in fleet/core/optimizer.py",
        description="Surface AC power throttle recommendation in fleet/core/optimizer.py",
        category="Optimizer",
        priority="P1",
        status="Idea",
        target_version="v2.27.0",
    )
    # Private Unapproved inbox row MUST be excluded from fast-track plan!
    _id_priv = db.add_feature_backlog_item(
        title="[Email Track] Personal bank statement reminder",
        description="Discovered from email inbox",
        category="Email",
        priority="P1",
        status="Unapproved",
    )

    bft = BacklogFastTrackEngine(db=db, cpg_store=cpg, spec_engine=eng)
    plan = bft.build_fasttrack_plan(limit=20)
    ranked_ids = {int(it["backlog_id"]) for it in plan["ranked_items"]}
    assert {id_a, id_b, id_c}.issubset(ranked_ids)
    assert _id_priv not in ranked_ids
    assert len(plan["waves"]) >= 2

    # Mathematical Zero-Conflict Proof: within EVERY wave, pairwise target_files intersection == empty!
    for wave in plan["waves"]:
        seen_files: set[str] = set()
        for w_item in wave["items"]:
            t_files = set(w_item["target_files"])
            assert len(seen_files & t_files) == 0, f"Wave {wave['wave_number']} has file conflict!"
            seen_files |= t_files

    # Confirm conflicting items A and B were placed into different waves
    item_wave_map = {
        it["backlog_id"]: w["wave_number"]
        for w in plan["waves"]
        for it in w["items"]
    }
    assert item_wave_map[id_a] != item_wave_map[id_b]

    # 1-Click Wave 1 Fast-Track Promotion -> generates 3-Gate Bi-Verified specs at FROZEN_DESIGN + TDD scaffold!
    promo = bft.fasttrack_promote_items(wave_number=1, max_items=2)
    assert promo["promoted_count"] == 2
    for p_rec in promo["promoted_specs"]:
        sid = p_rec["spec_id"]
        sp_db = db.get_sdd_spec(sid)
        assert sp_db is not None
        assert sp_db["stage"] == "FROZEN_DESIGN"
        assert "@req(" in p_rec["tdd_test_scaffold"]
        assert p_rec["targeted_pytest_command"].startswith("pytest ")
        if sp_db["track"] == "full_sdd":
            biv = BidirectionalSpecVerifier(specs_root=tmp_path / "specs", db=db).audit_spec_full_biverification(sid)
            assert biv["all_passed"] is True

    # Confirm deterministic token savings were credited in TokenEfficiencyEngine
    assert tef.get_efficiency_report()["tokens_saved_total"] > 0


@req("REQ-BFT-006")
def test_backlog_fasttrack_rest_api_polar_obsidian_ui_voice_and_biverify(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import fleet.api.backlog_api as backlog_api
    import fleet.api.sdd_api as sdd_api
    import fleet.server as srv
    from fleet.api.router import router
    from fleet.core.omnibar_dispatcher import transcribe_and_dispatch_voice_command

    # 1. Verify SDD-BACKLOG-FASTTRACK-013 passes 3-Gate Bidirectional Verification
    biv = BidirectionalSpecVerifier().audit_spec_full_biverification("SDD-BACKLOG-FASTTRACK-013")
    assert biv["all_passed"] is True

    # 2. Isolated DB & specs_root wired into server, backlog_api, and sdd_api
    db = FleetDatabase(db_path=tmp_path / "bft_api.db")
    b_id = db.add_feature_backlog_item(
        title="Fast-track token efficiency chart in fleet/core/token_efficiency.py",
        description="Expose 7-day trend slice in fleet/core/token_efficiency.py",
        category="Observability",
        priority="P1",
        status="Planned",
    )
    monkeypatch.setattr(srv, "db", db)
    monkeypatch.setattr(sdd_api, "_get_srv_db", lambda: db)
    monkeypatch.setattr(sdd_api, "_get_srv_specs_root", lambda: tmp_path / "specs")
    monkeypatch.setattr(backlog_api, "_get_fasttrack_specs_root", lambda: tmp_path / "specs")

    h_plan = _CaptureHandler()
    assert router.dispatch_get(
        h_plan,
        "/api/backlog/fasttrack/plan",
        urllib.parse.urlparse("/api/backlog/fasttrack/plan"),
    )
    assert h_plan.status_code == 200
    assert h_plan.payload["eligible_items_count"] >= 1
    assert any(int(it["backlog_id"]) == b_id for it in h_plan.payload["ranked_items"])

    h_exec = _CaptureHandler()
    assert router.dispatch_post(
        h_exec,
        "/api/backlog/fasttrack/execute",
        {"backlog_ids": [b_id]},
    )
    assert h_exec.status_code == 200
    assert h_exec.payload["promoted_count"] == 1

    # 3. Verify backlog.js & Polar-Obsidian sdd.js (0 raw #hex in sdd.js)
    bkl_js = (PROJECT_ROOT / "fleet" / "web" / "static" / "js" / "backlog.js").read_text(encoding="utf-8")
    sdd_js = (PROJECT_ROOT / "fleet" / "web" / "static" / "js" / "sdd.js").read_text(encoding="utf-8")
    assert "fastTrackBacklogItem" in bkl_js
    assert "renderBacklogFastTrackHtml" in sdd_js
    assert re.search(r"#[0-9a-fA-F]{3,8}\b", sdd_js) is None

    # 4. Mahadev Voice $0.00 Fast-Track Intent
    v_res = transcribe_and_dispatch_voice_command(
        "Mahadev fast-track backlog changes with CPG GNN and RL",
        db=db,
    )
    assert v_res["status"] == "ok"
    assert v_res["normalized_command"] == "backlog:fasttrack"
    assert v_res["tokens_used"] == 0
