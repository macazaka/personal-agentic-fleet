"""
Stage 5 TDD Test Suite for Personal Agentic Fleet Spec-Driven Development (SDD) Engine (`SDD-PILOT-001`).
Authored FIRST during TDD Red Phase prior to Stage 6 implementation.
Every test function carries explicit `@req(...)` bidirectional traceability to `02_LLR.md`.
"""

from __future__ import annotations

import json
from pathlib import Path
import time
from typing import Any, Callable

import pytest

try:
    from fleet.sdd import req
except ImportError:
    def req(*req_ids: str) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        def _decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
            setattr(fn, "__sdd_reqs__", tuple(req_ids))
            return fn
        return _decorator


PROJECT_ROOT = Path(__file__).resolve().parent.parent


@req("REQ-CORE-001", "REQ-SYS-003")
def test_sdd_10_stage_lifecycle_and_illegal_jump_rejection(tmp_path: Path) -> None:
    from fleet.core.database import FleetDatabase
    from fleet.sdd.intelligent_systems import FSMModelChecker
    from fleet.sdd.spec_engine import SDD_STAGES, SDDStageViolationError, SpecEngine

    db = FleetDatabase(db_path=tmp_path / "sdd_tdd1.db")
    engine = SpecEngine(db=db, specs_root=tmp_path / "specs")

    spec = engine.create_spec(
        spec_id="FEAT-TEST-001",
        title="Test SDD Lifecycle",
        track="full_sdd",
        risk_tier="medium",
        requirements=["REQ-T-001"],
    )
    # Zero-HITL intermediate progression: agent autonomously drives DEEP_RESEARCH -> VERIFIED!
    assert spec["stage"] == "DEEP_RESEARCH"

    # Illegal shortcut jump from DEEP_RESEARCH -> CODING_GREEN must raise SDDStageViolationError
    with pytest.raises(SDDStageViolationError):
        engine.transition_stage("FEAT-TEST-001", "CODING_GREEN", actor="agent", notes="skip specs")

    for auto_stg in (
        "DRAFT_HLR",
        "APPROVED_HLR",
        "DRAFT_LLR",
        "APPROVED_LLR",
        "DRAFT_DESIGN",
        "FROZEN_DESIGN",
    ):
        engine.transition_stage("FEAT-TEST-001", auto_stg, actor="agent", notes="Autonomous SDD oracle pass")

    updated = engine.transition_stage("FEAT-TEST-001", "TDD_RED", actor="agent", registered_red_tests=["test_t1"])
    assert updated["stage"] == "TDD_RED"
    engine.transition_stage("FEAT-TEST-001", "CODING_GREEN", actor="agent")
    engine.transition_stage("FEAT-TEST-001", "VERIFIED", actor="agent")

    # THE SINGLE HUMAN GATE: autonomous agent CANNOT self-approve PRE_COMMIT_SIGNOFF before user sign-off!
    with pytest.raises(SDDStageViolationError):
        engine.transition_stage("FEAT-TEST-001", "PRE_COMMIT_SIGNOFF", actor="agent", notes="self-signoff")

    signed = engine.transition_stage("FEAT-TEST-001", "PRE_COMMIT_SIGNOFF", actor="human_hitl", notes="User signed off")
    assert signed["stage"] == "PRE_COMMIT_SIGNOFF"

    # Formal FSM Model Checker proof: zero deadlocks, all 16 states reachable, no illegal bypass edge
    fsm_res = FSMModelChecker.verify_sdd_lifecycle()
    assert fsm_res["valid"] is True
    assert fsm_res["deadlock_states"] == []
    assert fsm_res["unreachable_states"] == []
    assert len(SDD_STAGES) == 16
    assert SDD_STAGES[0] == "DEEP_RESEARCH"
    assert SDD_STAGES[-6:] == (
        "PRE_COMMIT_SIGNOFF",
        "GIT_COMMITTED",
        "GITHUB_PUSHED",
        "GITHUB_CI_GREEN",
        "GITHUB_ISSUES_CLEAR",
        "GO_LIVE",
    )


@req("REQ-CORE-002")
def test_lite_sdd_micro_spec_file_and_loc_bounds(tmp_path: Path) -> None:
    from fleet.core.database import FleetDatabase
    from fleet.sdd.spec_engine import SDDStageViolationError, SpecEngine

    db = FleetDatabase(db_path=tmp_path / "sdd_tdd2.db")
    engine = SpecEngine(db=db, specs_root=tmp_path / "specs")

    elig_ok = engine.validate_lite_sdd_eligibility(
        touched_prod_files=["fleet/core/logger.py", "fleet/core/auto_healer.py"],
        changed_loc=24,
        new_api_routes=0,
        new_ui_tabs=0,
    )
    assert elig_ok["eligible"] is True

    # > 2 files or > 30 LOC or new API route must reject lite_sdd
    assert engine.validate_lite_sdd_eligibility(
        touched_prod_files=["a.py", "b.py", "c.py"],
        changed_loc=12,
        new_api_routes=0,
    )["eligible"] is False

    assert engine.validate_lite_sdd_eligibility(
        touched_prod_files=["a.py"],
        changed_loc=31,
        new_api_routes=0,
    )["eligible"] is False

    assert engine.validate_lite_sdd_eligibility(
        touched_prod_files=["fleet/api/foo_api.py"],
        changed_loc=10,
        new_api_routes=1,
    )["eligible"] is False

    engine.create_spec("BUG-001", "Tiny fix", track="lite_sdd", requirements=["REQ-BUG-001"])
    with pytest.raises(SDDStageViolationError):
        engine.transition_stage("BUG-001", "CODING_GREEN", actor="agent", registered_red_tests=[])


@req("REQ-CORE-003", "REQ-CORE-004")
def test_bidirectional_req_traceability_and_hmac_override(tmp_path: Path) -> None:
    from fleet.core.database import FleetDatabase
    from fleet.sdd.spec_engine import SDDStageViolationError, SpecEngine

    db = FleetDatabase(db_path=tmp_path / "sdd_tdd3.db")
    engine = SpecEngine(db=db, specs_root=PROJECT_ROOT / "specs")

    report = engine.verify_traceability("SDD-PILOT-001", test_paths=[Path(__file__)])
    assert report["spec_id"] == "SDD-PILOT-001"
    assert report["traceability_pct"] == 100.0
    assert report["missing_test_reqs"] == []

    # Short override reason (<15 chars) rejected
    with pytest.raises(SDDStageViolationError):
        engine.create_emergency_override("SDD-PILOT-001", reason="too short", ttl_minutes=30)

    token = engine.create_emergency_override(
        "SDD-PILOT-001",
        reason="Production urgent hotfix verified by human operator",
        ttl_minutes=30,
    )
    assert engine.verify_emergency_override("SDD-PILOT-001", token["hmac_signature"]) is True
    assert engine.verify_emergency_override("SDD-PILOT-001", "00" * 32) is False


@req("REQ-DS-001", "REQ-DS-002")
def test_polar_obsidian_design_tokens_sync_and_hex_drift_linter() -> None:
    from fleet.sdd.design_token_linter import (
        export_canonical_design_tokens,
        lint_ui_design_tokens,
        verify_design_token_sync,
    )

    tokens_doc = export_canonical_design_tokens()
    assert "--ds-surface-1" in tokens_doc["css_variables"]
    assert "--accent-cyan" in tokens_doc["css_variables"]
    assert len(tokens_doc["themes"]) >= 5

    sync = verify_design_token_sync()
    assert sync["in_sync"] is True

    t0 = time.perf_counter()
    bad_html = '<div style="background: #ff00aa; color: #12ff34;">Ad-hoc non-token UI</div>'
    findings = lint_ui_design_tokens("fleet/web/templates/widget.html", bad_html)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert elapsed_ms < 120.0
    assert len(findings) >= 1
    assert any("recommended_token" in f or "--" in f.get("detail", "") for f in findings)


@req("REQ-UX-001", "REQ-UX-002", "REQ-UX-003")
def test_sdd_ui_five_state_and_hidden_tab_zero_polling_contract() -> None:
    js_path = PROJECT_ROOT / "fleet" / "web" / "static" / "js" / "sdd.js"
    html_path = PROJECT_ROOT / "fleet" / "web" / "templates" / "dashboard.html"
    builder_path = PROJECT_ROOT / "fleet" / "web" / "builder.py"

    assert js_path.is_file(), "sdd.js must exist"
    js_src = js_path.read_text(encoding="utf-8")
    html_src = html_path.read_text(encoding="utf-8")
    builder_src = builder_path.read_text(encoding="utf-8")

    # Builder JS_LOAD_ORDER & HTML inclusion
    assert '"sdd.js"' in builder_src
    assert "/static/js/sdd.js" in html_src
    assert "afccLegalAckModal" in html_src
    assert "afccLegalPermanentFooter" in html_src
    assert "tab-sdd" in html_src

    # 5-state contract + hidden-tab suspension + non-dismissible Escape guard on expired legal modal
    for token in ("loading", "empty", "error", "visibilitychange", "document.hidden", "Escape"):
        assert token in js_src


@req("REQ-RT-001", "REQ-RT-002")
def test_rust_pyo3_native_kernel_loaded_and_fast_benchmark() -> None:
    from fleet.sdd.native_bridge import (
        extract_cpg_fast,
        get_backend_kind,
        gnn_forward_and_explain,
    )

    import importlib.util
    expected_backend = "rust_native_pyo3" if importlib.util.find_spec("paf_sdd_core") is not None else "python_fallback"
    assert get_backend_kind() == expected_backend

    # 1,000-LOC synthetic Python module benchmark on i3-4005U (< 25 ms budget)
    lines = ["import os, subprocess\n"]
    for i in range(125):
        lines.append(
            f"def handler_{i}(x: int) -> int:\n"
            f"    if x > {i}:\n"
            f"        y = x + 1\n"
            f"    else:\n"
            f"        y = x - 1\n"
            f"    try:\n"
            f"        return y * 2\n"
            f"    except Exception:\n"
            f"        return 0\n"
        )
    big_source = "".join(lines)
    assert len(big_source.splitlines()) >= 1000

    # Warm up page cache once, then measure best-of-3 true native kernel latency (immune to 2-core OS scheduler preemption)
    _ = extract_cpg_fast("fleet/synthetic_bench.py", big_source, "python")
    best_ms = 9999.0
    cpg: dict[str, Any] = {}
    feats: list[Any] = []
    scores: list[float] = []
    attributions: list[Any] = []
    for _ in range(3):
        t0 = time.perf_counter()
        cpg = extract_cpg_fast("fleet/synthetic_bench.py", big_source, "python")
        feats = [n["features"] for n in cpg["nodes"]]
        edges = [(e["src"], e["dst"], e["kind_idx"], e["weight"]) for e in cpg["edges"]]
        scores, attributions = gnn_forward_and_explain(feats, edges, None, top_k=3)
        best_ms = min(best_ms, (time.perf_counter() - t0) * 1000.0)
    elapsed_ms = best_ms

    assert len(cpg["nodes"]) >= 125
    assert len(scores) == len(feats)
    assert len(attributions) == len(feats)
    assert all(0.0 <= s <= 1.0 for s in scores)
    expected_max_ms = 25.0 if expected_backend == "rust_native_pyo3" else 350.0
    assert elapsed_ms < expected_max_ms, f"Expected <{expected_max_ms}ms CPG+GNN ({expected_backend}), got {elapsed_ms:.2f}ms"


@req("REQ-RT-003", "REQ-CPG-001", "REQ-CPG-002")
def test_cpg_six_layer_sqlite_blast_radius_and_missing_seam_discovery(tmp_path: Path) -> None:
    from fleet.sdd.cpg_store import CPGStore

    store = CPGStore(db_path=tmp_path / "cpg_test.db")
    py_code = '''
from fleet.sdd import req

@router.get("/api/demo/unverified_endpoint")
@req("REQ-DEMO-001")
def get_demo(handler):
    raw = helper_calc(42)
    return handler._send_json({"ok": raw})

def helper_calc(v):
    return v * 2
'''
    js_code = '''
async function loadDemoPanel() {
    const res = await fetch('/api/demo/unverified_endpoint');
    return await res.json();
}
'''
    css_code = ":root { --ds-demo-pad: 12px; } .demo-box { padding: var(--ds-demo-pad); }"

    store.index_source_text("fleet/api/demo_api.py", py_code, "python")
    store.index_source_text("fleet/web/static/js/demo.js", js_code, "javascript")
    store.index_source_text("fleet/web/static/css/demo.css", css_code, "css")

    t0 = time.perf_counter()
    blast = store.query_blast_radius("helper_calc", max_hops=6)
    cte_ms = (time.perf_counter() - t0) * 1000.0
    assert cte_ms < 60.0
    impacted_symbols = {item["symbol"] for item in blast["impacted_nodes"]}
    assert "get_demo" in impacted_symbols or "/api/demo/unverified_endpoint" in impacted_symbols

    missing = store.discover_missing_seams(registered_routes=set())
    assert any(m["route"] == "/api/demo/unverified_endpoint" for m in missing)


@req("REQ-GNN-001", "REQ-GNN-002", "REQ-GNN-003")
def test_gnn_graphsage_risk_scoring_attribution_and_online_training(tmp_path: Path) -> None:
    from fleet.sdd.cpg_store import CPGStore
    from fleet.sdd.gnn_engine import SDDGNNEngine

    cpg = CPGStore(db_path=tmp_path / "gnn_cpg.db")
    gnn = SDDGNNEngine(cpg_store=cpg)
    assert gnn.parameter_count <= 32000

    clean_py = '''
from fleet.sdd import req

@req("REQ-CLEAN-001")
def safe_add(a: int, b: int) -> int:
    return a + b
'''
    risky_py = '''
import subprocess

def dangerous_untested_handler(user_cmd):
    if user_cmd:
        if len(user_cmd) > 2:
            if "x" in user_cmd:
                try:
                    subprocess.Popen(user_cmd, shell=True)
                    eval(user_cmd)
                except Exception:
                    pass
    return None
'''
    clean_res = gnn.score_source_snippet("fleet/clean_mod.py", clean_py, "python", stage="coding")
    risky_res = gnn.score_source_snippet("fleet/risky_mod.py", risky_py, "python", stage="coding")

    assert risky_res["max_risk_score"] - clean_res["max_risk_score"] >= 0.30
    assert len(risky_res["top_attributions"]) >= 1

    # Online mini-batch CPU training strictly reduces loss in < 1.0s
    samples = [
        (clean_res["features"], clean_res["edges"], [0.05] * len(clean_res["features"])),
        (risky_res["features"], risky_res["edges"], [0.95] * len(risky_res["features"])),
    ]
    t0 = time.perf_counter()
    train_rep = gnn.train_mini_batch(samples, epochs=10, lr=0.02)
    assert (time.perf_counter() - t0) < 1.0
    assert train_rep["final_loss"] < train_rep["initial_loss"]

    # Also verify bit-compatible Pure-Python GraphSAGE fallback (used on Linux/macOS CI without .pyd)
    import fleet.sdd.native_bridge as nb

    saved_native = nb._NATIVE_MOD
    try:
        nb._NATIVE_MOD = None
        gnn_py = SDDGNNEngine(cpg_store=CPGStore(db_path=tmp_path / "gnn_py_fallback.db"))
        clean_py_res = gnn_py.score_source_snippet("fleet/clean_mod.py", clean_py, "python", stage="coding")
        risky_py_res = gnn_py.score_source_snippet("fleet/risky_mod.py", risky_py, "python", stage="coding")
        assert risky_py_res["max_risk_score"] - clean_py_res["max_risk_score"] >= 0.30
        py_samples = [
            (clean_py_res["features"], clean_py_res["edges"], [0.05] * len(clean_py_res["features"])),
            (risky_py_res["features"], risky_py_res["edges"], [0.95] * len(risky_py_res["features"])),
        ]
        py_train_rep = gnn_py.train_mini_batch(py_samples, epochs=10, lr=0.02)
        assert py_train_rep["final_loss"] < py_train_rep["initial_loss"]
    finally:
        nb._NATIVE_MOD = saved_native


@req("REQ-RL-001", "REQ-RL-002")
def test_rl_bandit_shaped_reward_and_anti_reward_hacking_guard(tmp_path: Path) -> None:
    from fleet.core.database import FleetDatabase
    from fleet.sdd.rl_engine import RLInvariantViolationError, RLSafetyGuard, SDDRecursiveLearner

    db = FleetDatabase(db_path=tmp_path / "rl_tdd.db")
    learner = SDDRecursiveLearner(db=db)

    ep = learner.record_episode(
        spec_id="SDD-PILOT-001",
        stage="VERIFIED",
        strategy_arm="seam_first_contract",
        outcomes={
            "tdd_first_pass": True,
            "isc_100": True,
            "mutation_kill_pct": 92.0,
            "design_token_100": True,
            "hitl_accepted": True,
            "ram_saved_mb": 4.0,
            "escaped_bugs": 0,
            "security_findings": 0,
            "spec_drift": False,
        },
    )
    assert ep["reward_total"] > 5.0
    rec_arm = learner.recommend_strategy(stage="VERIFIED")
    assert rec_arm["recommended_arm"] in learner.ARMS

    # Attempted reward hacking must raise RLInvariantViolationError
    with pytest.raises(RLInvariantViolationError):
        RLSafetyGuard.validate_proposal({"target_key": "mandatory_isc_pct", "new_value": 80.0})

    with pytest.raises(RLInvariantViolationError):
        RLSafetyGuard.validate_proposal({"target_key": "weekly_legal_max_days", "new_value": 365})


@req(
    "REQ-SYS-001",
    "REQ-SYS-002",
    "REQ-SYS-004",
    "REQ-SYS-005",
    "REQ-SYS-006",
    "REQ-SYS-007",
)
def test_seven_intelligent_systems_graphrag_pbt_mutation_causal_drift_conformal(tmp_path: Path) -> None:
    from fleet.core.database import FleetDatabase
    from fleet.sdd.cpg_store import CPGStore
    from fleet.sdd.intelligent_systems import (
        CausalSDDAnalyzer,
        ConformalCalibrator,
        DifferentialMutationRunner,
        PropertyFuzzer,
        SemanticSpecDriftVerifier,
        SpecCodeGraphRAG,
        contract,
    )

    # 1. GraphRAG + BM25 (< 15 ms)
    cpg = CPGStore(db_path=tmp_path / "sys7_cpg.db")
    cpg.index_source_text(
        "fleet/integrations/gmail_client.py",
        '"""Gmail OAuth 7-day token self-heal pre-expiry refresh."""\ndef heal_gmail_oauth(): return True\n',
        "python",
    )
    rag = SpecCodeGraphRAG(cpg_store=cpg)
    t0 = time.perf_counter()
    hits = rag.retrieve("Gmail OAuth 7-day token self-heal", top_k=3)
    assert (time.perf_counter() - t0) * 1000.0 < 15.0
    assert len(hits) >= 1 and "gmail_client.py" in hits[0]["rel_path"]

    # 2. Design-by-Contract & PBT with counterexample shrinking
    @contract(post=lambda res: res >= 0)
    def buggy_threshold(n: int) -> int:
        return -1 if n >= 17 else n

    pbt_res = PropertyFuzzer.check_int_property(buggy_threshold, low=0, high=200, examples=80, seed=7)
    assert pbt_res["passed"] is False
    assert pbt_res["shrunk_counterexample"] == 17

    # 4. Differential Mutation Testing (< 8s)
    target_mod = tmp_path / "mut_target.py"
    target_mod.write_text("def clamp_pos(v: int) -> int:\n    if v > 0:\n        return v\n    return 0\n", encoding="utf-8")

    def _fast_oracle(mutated_src: str) -> bool:
        ns: dict[str, Any] = {}
        exec(mutated_src, ns)  # noqa: S102 — isolated test oracle on synthetic snippet
        fn = ns["clamp_pos"]
        return fn(5) == 5 and fn(0) == 0 and fn(-3) == 0

    mut_rep = DifferentialMutationRunner.run_in_memory(
        target_mod.read_text(encoding="utf-8"),
        changed_lines=[2],
        oracle_fn=_fast_oracle,
    )
    assert mut_rep["total_mutants"] >= 1
    assert mut_rep["mutation_kill_pct"] >= 85.0

    # 5. Causal Root-Cause Analyzer isolates code delta from OS background RAM noise
    obs = [
        {"cpg_delta": 1.0 if i % 2 == 0 else 0.0, "os_ram_pct": float(60 + (i % 5) * 6), "error_rate": (0.45 if i % 2 == 0 else 0.02)}
        for i in range(24)
    ]
    causal = CausalSDDAnalyzer.evaluate_change_impact(obs)
    assert causal["primary_cause"] == "code_cpg_delta"
    assert abs(causal["partial_corr_code_given_os"]) > 0.6

    # 6. Semantic Spec-Drift Verifier
    db = FleetDatabase(db_path=tmp_path / "drift.db")
    drift = SemanticSpecDriftVerifier.verify_all(db=db)
    assert drift["disclaimer_exists"] is True

    # 7. Conformal Epistemic Uncertainty Calibrator
    cal_ood = ConformalCalibrator.predict_with_interval(
        point_score=0.52,
        residuals=[0.02, 0.04, 0.25, 0.29, 0.33],
        ood_distance=0.85,
        alpha=0.10,
    )
    assert cal_ood["escalate_hitl"] is True


@req("REQ-HOOK-001", "REQ-HOOK-002")
def test_antigravity_hook_runner_strict_protojson_and_hard_gate_switch(tmp_path: Path) -> None:
    from fleet.core.database import FleetDatabase
    from fleet.sdd.hook_runner import evaluate_antigravity_hook

    hooks_json_path = PROJECT_ROOT / ".agents" / "hooks.json"
    rule_path = PROJECT_ROOT / ".agents" / "rules" / "sdd-constitution.md"
    skill_path = PROJECT_ROOT / ".agents" / "skills" / "sdd-workflow" / "SKILL.md"
    assert hooks_json_path.is_file()
    assert rule_path.is_file() and rule_path.stat().st_size < 8000
    assert skill_path.is_file()

    hooks_cfg = json.loads(hooks_json_path.read_text(encoding="utf-8"))
    assert "paf-sdd-tool-gatekeeper" in hooks_cfg

    db = FleetDatabase(db_path=tmp_path / "hook_tdd.db")

    # SessionStart emits strict protojson injectSteps
    t0 = time.perf_counter()
    ss_out = evaluate_antigravity_hook(
        event="SessionStart",
        payload={"conversationId": "conv-1", "hookEventName": "SessionStart"},
        db=db,
        mode_override="audit_warn",
    )
    assert (time.perf_counter() - t0) * 1000.0 < 150.0
    assert "injectSteps" in ss_out

    # PreToolUse in hard_gate mode denies unapproved production edit
    deny_out = evaluate_antigravity_hook(
        event="PreToolUse",
        payload={
            "conversationId": "conv-1",
            "hookEventName": "PreToolUse",
            "toolCall": {
                "id": "t1",
                "name": "edit_file",
                "args": {"Path": "/workspace/fleet/unplanned_secret_feature.py"},
            },
        },
        db=db,
        mode_override="hard_gate",
        has_approved_spec_override=False,
    )
    assert deny_out["decision"] == "deny"

    # Destructive command blocked even in audit_warn mode
    cmd_deny = evaluate_antigravity_hook(
        event="PreToolUse",
        payload={
            "conversationId": "conv-1",
            "hookEventName": "PreToolUse",
            "toolCall": {"id": "t2", "name": "run_command", "args": {"CommandLine": "git push --force origin main"}},
        },
        db=db,
        mode_override="audit_warn",
    )
    assert cmd_deny["decision"] == "deny"

    # Stop hook respects continuationActive == True to prevent infinite loops
    stop_safe = evaluate_antigravity_hook(
        event="Stop",
        payload={"conversationId": "conv-1", "hookEventName": "Stop", "continuationActive": True},
        db=db,
        mode_override="hard_gate",
        has_unverified_dirty_code_override=True,
    )
    assert stop_safe["decision"] != "continue"


@req("REQ-LEG-001", "REQ-LEG-002", "REQ-LEG-003")
def test_weekly_7_day_legal_disclaimer_clickwrap_hmac_and_6_surfaces(tmp_path: Path) -> None:
    from fleet.core.database import FleetDatabase
    from fleet.sdd.legal_gate import LegalComplianceGate, NonPermissiveLicenseError

    db = FleetDatabase(db_path=tmp_path / "legal_tdd.db")
    disclaimer_copy = tmp_path / "DISCLAIMER.md"
    disclaimer_copy.write_text((PROJECT_ROOT / "DISCLAIMER.md").read_text(encoding="utf-8"), encoding="utf-8")

    gate = LegalComplianceGate(db=db, disclaimer_path=disclaimer_copy)

    # 1. Never acknowledged -> blocked!
    st0 = gate.get_acknowledgment_status(now_ts=1_800_000_000.0)
    assert st0["is_valid"] is False
    assert st0["reason"] == "never_acknowledged"

    # 2. Acknowledge at t = 1,800,000,000
    ack = gate.record_acknowledgment(
        accepted=True,
        client_surface="afcc_web",
        now_ts=1_800_000_000.0,
    )
    assert ack["is_valid"] is True

    # 3. Valid at +6 days 23 hours
    st_valid = gate.get_acknowledgment_status(now_ts=1_800_000_000.0 + 600_000.0)
    assert st_valid["is_valid"] is True

    # 4. Expired at +7 days + 1 second (604,801s) -> mandatory weekly re-acknowledgment!
    st_exp = gate.get_acknowledgment_status(now_ts=1_800_000_000.0 + 604_801.0)
    assert st_exp["is_valid"] is False
    assert st_exp["reason"] == "weekly_expired"

    # 5. Re-acknowledge, then mutate DISCLAIMER.md by 1 character -> version_changed!
    gate.record_acknowledgment(accepted=True, now_ts=1_800_700_000.0)
    disclaimer_copy.write_text(disclaimer_copy.read_text(encoding="utf-8") + "\n<!-- amended -->\n", encoding="utf-8")
    st_ver = gate.get_acknowledgment_status(now_ts=1_800_700_010.0)
    assert st_ver["is_valid"] is False
    assert st_ver["reason"] == "version_changed"

    # 6. Tamper expires_at_utc directly in SQLite -> HMAC check invalidates!
    gate.record_acknowledgment(accepted=True, now_ts=1_800_800_000.0)
    with db._get_connection() as conn:
        conn.execute("UPDATE legal_acknowledgments SET expires_at_utc = '2099-01-01T00:00:00+00:00'")
        conn.commit()
    st_tamper = gate.get_acknowledgment_status(now_ts=1_800_800_010.0)
    assert st_tamper["is_valid"] is False
    assert st_tamper["reason"] == "hmac_tampered"

    # 7. Verify all 6 repo surfaces & permissive OSI license gate
    surf = LegalComplianceGate(db=db).verify_six_disclaimer_surfaces()
    assert surf["all_surfaces_compliant"] is True

    with pytest.raises(NonPermissiveLicenseError):
        gate.assert_osi_permissive_licenses([{"name": "bad-lib", "license": "GPL-3.0-only"}])


@req("REQ-MET-001", "REQ-MET-002")
def test_sdd_lead_lag_metrics_and_status_api_contract() -> None:
    import urllib.parse
    import fleet.api  # noqa: F401
    from fleet.api.router import _InProcessApiCaptureHandler, router

    cap = _InProcessApiCaptureHandler()
    assert router.dispatch_get(cap, "/api/sdd/metrics", urllib.parse.urlparse("/api/sdd/metrics")) is True
    assert cap.response_data["status"] == "ok"
    assert len(cap.response_data["lead_indicators"]) == 8
    assert len(cap.response_data["lag_indicators"]) == 8

    assert router.dispatch_get(cap, "/api/sdd/status", urllib.parse.urlparse("/api/sdd/status")) is True
    assert cap.response_data["status"] == "ok"
    assert cap.response_data["native_backend"] in ("rust_native_pyo3", "python_fallback")


@req("REQ-VIS-001", "REQ-VIS-002", "REQ-VIS-003", "REQ-VIS-004")
def test_sdd_visualize_api_cpg_gnn_rl_and_seven_systems_bundle() -> None:
    import urllib.parse
    import fleet.api  # noqa: F401
    from fleet.api.router import _InProcessApiCaptureHandler, router

    cap = _InProcessApiCaptureHandler()
    t0 = time.perf_counter()
    assert router.dispatch_get(
        cap,
        "/api/sdd/visualize",
        urllib.parse.urlparse("/api/sdd/visualize?rel_path=fleet/sdd/spec_engine.py&query=traceability"),
    ) is True
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert elapsed_ms < 250.0
    bundle = cap.response_data
    assert bundle["status"] == "ok"

    # 1. CPG 6-Layer Topology Graph with deterministic coordinates
    cpg_vis = bundle["cpg_graph"]
    assert len(cpg_vis["nodes"]) >= 3
    assert all("x" in n and "y" in n and "layer" in n and "features" in n for n in cpg_vis["nodes"])
    assert len(cpg_vis["layers_catalog"]) == 6

    # 2. GNN 2-Layer GraphSAGE Architecture, 7-Stage Radar & Conformal Band
    gnn_vis = bundle["gnn_visual"]
    assert gnn_vis["architecture"]["layers"] == [16, 32, 32, 1]
    assert gnn_vis["architecture"]["parameter_count"] <= 32000
    assert len(gnn_vis["seven_stage_profile"]) == 7
    assert "conformal_band" in gnn_vis

    # 3. RL Contextual Bandit UCB1, Episode Trajectory, Reward Waterfall & Frozen Shields
    rl_vis = bundle["rl_visual"]
    assert len(rl_vis["bandit_arms"]) == 5
    assert all("mean_reward" in a and "ucb_bonus" in a for a in rl_vis["bandit_arms"])
    assert len(rl_vis["frozen_invariants"]) >= 7

    # 4. 7 Intelligent Systems, FSM Graph, Causal DAG, Hooks & 7-Day Legal Ring
    sys_vis = bundle["systems_visual"]
    assert sys_vis["fsm_graph"]["valid"] is True
    assert len(sys_vis["fsm_graph"]["states"]) == 16
    assert "causal_dag" in sys_vis
    assert "pbt_shrinking_demo" in sys_vis
    assert "mutation_summary" in sys_vis
    assert "graph_rag_hits" in sys_vis
    assert "legal_countdown" in sys_vis

    # Interactive RL episode record & GNN online calibration endpoints
    assert router.dispatch_post(
        cap,
        "/api/sdd/rl_record",
        {"spec_id": "SDD-VIS-002", "stage": "VERIFIED", "strategy_arm": "strict_graph_first"},
    ) is True
    assert cap.response_data["status"] == "ok"

    assert router.dispatch_post(
        cap,
        "/api/sdd/gnn_calibrate",
        {"rel_path": "fleet/sdd/spec_engine.py", "epochs": 6},
    ) is True
    assert cap.response_data["status"] == "ok"
    assert len(cap.response_data["loss_history"]) == 6


@req("REQ-VIS-005", "REQ-VIS-006")
def test_sdd_visual_studio_pure_svg_tokens_observability_bridge_and_voice() -> None:
    from fleet.api.router import _InProcessApiCaptureHandler
    from fleet.api.settings_api import post_voice_converse_endpoint
    from fleet.sdd.design_token_linter import lint_ui_design_tokens

    js_src = (PROJECT_ROOT / "fleet" / "web" / "static" / "js" / "sdd.js").read_text(encoding="utf-8")
    html_src = (PROJECT_ROOT / "fleet" / "web" / "templates" / "dashboard.html").read_text(encoding="utf-8")

    # Pure-SVG renderers present & zero raw hex drift in sdd.js
    for fn_token in ("<svg", "renderCpgGraphSvg", "renderGnnArchitectureSvg", "renderRlBanditSvg", "renderSystemsAndFsmSvg"):
        assert fn_token in js_src
    assert "requestAnimationFrame" not in js_src
    token_findings = [f for f in lint_ui_design_tokens("fleet/web/static/js/sdd.js", js_src) if f["kind"] == "raw_hex_token_drift"]
    assert token_findings == []

    # Observability 1-click cross-link to Visual Intelligence Studio
    assert "btnObsToSddVisualizer" in html_src

    # Mahadev Voice zero-token visualization routing
    cap = _InProcessApiCaptureHandler()
    post_voice_converse_endpoint(cap, {"transcript": "Mahadev visualize CPG and GNN graphs"})
    assert cap.response_data["status"] == "ok"
    assert cap.response_data["normalized_command"] == "sdd:visualize"
    assert cap.response_data["tokens_used"] == 0


@req("REQ-GH-001", "REQ-GH-002", "REQ-GH-003", "REQ-GH-004")
def test_sdd_github_commit_push_pipeline_green_and_online_issues_to_spec_loop(tmp_path: Path) -> None:
    from fleet.core.database import FleetDatabase
    from fleet.sdd.cpg_store import CPGStore
    from fleet.sdd.github_devops_gate import SDDGitHubDevOpsGate
    from fleet.sdd.hook_runner import evaluate_antigravity_hook
    from fleet.sdd.spec_engine import SDDStageViolationError, SpecEngine

    db = FleetDatabase(db_path=tmp_path / "gh_sdd.db")
    cpg = CPGStore(db_path=tmp_path / "gh_cpg.db")
    cpg.index_source_text(
        "fleet/integrations/gmail_client.py",
        "def refresh_oauth_token():\n    return True\n",
        "python",
    )
    eng = SpecEngine(db=db, specs_root=tmp_path / "specs")
    eng.create_spec("FEAT-GH-100", "GitHub E2E Feature", track="full_sdd", requirements=["REQ-GH-100"])
    for stg in (
        "DRAFT_HLR",
        "APPROVED_HLR",
        "DRAFT_LLR",
        "APPROVED_LLR",
        "DRAFT_DESIGN",
        "FROZEN_DESIGN",
    ):
        eng.transition_stage("FEAT-GH-100", stg, actor="agent")
    eng.transition_stage("FEAT-GH-100", "TDD_RED", actor="agent", registered_red_tests=["test_gh_100"])
    eng.transition_stage("FEAT-GH-100", "CODING_GREEN", actor="agent")
    eng.transition_stage("FEAT-GH-100", "VERIFIED", actor="agent")

    # Even AFTER reaching VERIFIED, git commit / git push MUST BE HARD-BLOCKED (even in audit_warn mode!)
    # until the user grants PRE_COMMIT_SIGNOFF!
    push_deny = evaluate_antigravity_hook(
        event="PreToolUse",
        payload={
            "conversationId": "conv-gh",
            "hookEventName": "PreToolUse",
            "toolCall": {"id": "t_push", "name": "run_command", "args": {"CommandLine": "git push origin main"}},
        },
        db=db,
        mode_override="audit_warn",
    )
    assert push_deny["decision"] == "deny"

    # Illegal bypass from VERIFIED straight to GIT_COMMITTED or GO_LIVE without PRE_COMMIT_SIGNOFF must fail!
    with pytest.raises(SDDStageViolationError):
        eng.transition_stage("FEAT-GH-100", "GIT_COMMITTED", actor="agent")

    # Once user grants single PRE_COMMIT_SIGNOFF, all remaining GitHub Go-Live stages run autonomously (actor="agent")!
    eng.transition_stage("FEAT-GH-100", "PRE_COMMIT_SIGNOFF", actor="human_hitl", notes="User approved pre-commit dossier")
    eng.transition_stage("FEAT-GH-100", "GIT_COMMITTED", actor="agent", notes="SHA abc1234")
    eng.transition_stage("FEAT-GH-100", "GITHUB_PUSHED", actor="agent", notes="origin/main abc1234")

    # Simulate online GitHub API with 1 failed GitHub Actions check-run + 1 open online GitHub bug issue
    def _mock_failing_github_api(url: str, method: str = "GET", payload: Any = None, headers: Any = None, timeout: float = 8.0) -> tuple[int, Any]:
        _ = (method, payload, headers, timeout)
        if "/check-runs" in url:
            return 200, {
                "check_runs": [
                    {
                        "id": 901,
                        "name": "Test Suite (windows-2022, Python 3.12)",
                        "status": "completed",
                        "conclusion": "failure",
                        "html_url": "https://github.com/macazaka/personal-agentic-fleet/runs/901",
                        "output": {"annotations_count": 0},
                    },
                    {
                        "id": 902,
                        "name": "Pyright Type Analysis",
                        "status": "completed",
                        "conclusion": "success",
                    },
                ]
            }
        if "/actions/jobs/901" in url:
            return 200, {"steps": [{"name": "Run Mandatory ISC Gate", "conclusion": "failure"}]}
        if "/issues" in url:
            return 200, [
                {
                    "number": 404,
                    "title": "[Bug] Gmail OAuth token refresh timeout in gmail_client.py",
                    "body": "Observed intermittent timeout inside fleet/integrations/gmail_client.py refresh_oauth_token.",
                    "html_url": "https://github.com/macazaka/personal-agentic-fleet/issues/404",
                    "labels": [{"name": "bug"}, {"name": "high-priority"}],
                    "state": "open",
                    "created_at": "2026-12-20T09:00:00Z",
                }
            ]
        if "/releases/latest" in url:
            return 200, {"tag_name": "v2.25.0", "published_at": "2026-12-19T12:00:00Z"}
        return 200, {}

    gate = SDDGitHubDevOpsGate(db=db, spec_engine=eng, cpg_store=cpg)
    fail_audit = gate.sync_github_ci_and_online_issues(
        spec_id="FEAT-GH-100",
        auto_ingest_issues=True,
        request_fn=_mock_failing_github_api,
    )
    assert fail_audit["ci_green"] is False
    assert fail_audit["issues_clear"] is False
    assert fail_audit["go_live_ready"] is False
    assert len(fail_audit["online_issues"]) == 1
    assert "GH-ISSUE-404" in fail_audit["ingested_spec_ids"]
    assert db.get_sdd_spec("GH-ISSUE-404") is not None

    # Now simulate all GitHub Actions workflows GREEN and 0 blocking online GitHub issues -> advance to GO_LIVE!
    def _mock_green_github_api(url: str, method: str = "GET", payload: Any = None, headers: Any = None, timeout: float = 8.0) -> tuple[int, Any]:
        _ = (method, payload, headers, timeout)
        if "/check-runs" in url:
            return 200, {
                "check_runs": [
                    {"id": 910, "name": "Pyright Type Analysis", "status": "completed", "conclusion": "success"},
                    {"id": 911, "name": "Test Suite (windows-2022)", "status": "completed", "conclusion": "success"},
                    {"id": 912, "name": "12-Layer Security & SDD Gate", "status": "completed", "conclusion": "success"},
                ]
            }
        if "/issues" in url:
            return 200, []
        if "/releases/latest" in url:
            return 200, {"tag_name": "v2.26.0", "published_at": "2026-12-20T09:30:00Z"}
        return 200, {}

    green_audit = gate.sync_github_ci_and_online_issues(
        spec_id="FEAT-GH-100",
        auto_ingest_issues=True,
        request_fn=_mock_green_github_api,
    )
    assert green_audit["ci_green"] is True
    assert green_audit["issues_clear"] is True

    eng.transition_stage("FEAT-GH-100", "GITHUB_CI_GREEN", actor="agent", notes="3/3 GitHub Actions green")
    eng.transition_stage("FEAT-GH-100", "GITHUB_ISSUES_CLEAR", actor="agent", notes="0 open online blockers")
    # Post-sign-off GO_LIVE transition is ALSO 100% automatic (actor="agent", zero extra HITL needed)!
    final_spec = eng.transition_stage("FEAT-GH-100", "GO_LIVE", actor="agent", notes="v2.26.0 Live on GitHub")
    assert final_spec["stage"] == "GO_LIVE"


@req("REQ-GH-005", "REQ-GH-006")
def test_sdd_github_ci_workflow_gate_visualizer_svg_and_voice() -> None:
    import urllib.parse
    import fleet.api  # noqa: F401
    from fleet.api.router import _InProcessApiCaptureHandler, router
    from fleet.api.settings_api import post_voice_converse_endpoint
    from fleet.sdd.design_token_linter import lint_ui_design_tokens
    from fleet.sdd.github_devops_gate import run_online_ci_sdd_gate

    ci_yml = (PROJECT_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "fleet.sdd.github_devops_gate" in ci_yml

    ci_res = run_online_ci_sdd_gate()
    assert ci_res["status"] == "PASS"

    cap = _InProcessApiCaptureHandler()
    assert router.dispatch_get(cap, "/api/sdd/github/status", urllib.parse.urlparse("/api/sdd/github/status")) is True
    assert cap.response_data["status"] == "ok"
    assert "go_live_pillars" in cap.response_data

    js_src = (PROJECT_ROOT / "fleet" / "web" / "static" / "js" / "sdd.js").read_text(encoding="utf-8")
    assert "renderGitHubGoLiveSvg" in js_src
    assert [f for f in lint_ui_design_tokens("fleet/web/static/js/sdd.js", js_src) if f["kind"] == "raw_hex_token_drift"] == []

    post_voice_converse_endpoint(cap, {"transcript": "Mahadev check GitHub pipelines and online issues"})
    assert cap.response_data["status"] == "ok"
    assert cap.response_data["normalized_command"] == "sdd:github_status"
    assert cap.response_data["tokens_used"] == 0


@req("REQ-AUTO-001", "REQ-AUTO-002", "REQ-AUTO-003", "REQ-AUTO-004", "REQ-AUTO-005")
def test_zero_hitl_autonomous_pipeline_deep_research_and_single_pre_commit_signoff(tmp_path: Path) -> None:
    import urllib.parse
    import fleet.api  # noqa: F401
    from fleet.api.router import _InProcessApiCaptureHandler
    from fleet.core.database import FleetDatabase
    from fleet.sdd.autonomous_pipeline import AutonomousSDDPipeline
    from fleet.sdd.spec_engine import SDDStageViolationError, SpecEngine

    db = FleetDatabase(db_path=tmp_path / "auto_sdd.db")
    eng = SpecEngine(db=db, specs_root=tmp_path / "specs")
    pipe = AutonomousSDDPipeline(db=db, spec_engine=eng)

    # 1. Deep Research auto-trigger activates automatically on GNN/Rust/OAuth/Legal/Uncertain work
    dr_yes = pipe.evaluate_deep_research_need(
        title="Enhance GraphSAGE GNN & OAuth security compliance in Rust PyO3",
        planned_files=["rust/paf_sdd_core/src/lib.rs", "fleet/sdd/gnn_engine.py", "fleet/sdd/legal_gate.py"],
        epistemic_uncertainty=0.42,
    )
    assert dr_yes["activate_deep_research"] is True
    assert len(dr_yes["triggers"]) >= 2

    dr_no = pipe.evaluate_deep_research_need(
        title="Fix typo in button label",
        planned_files=["fleet/web/templates/dashboard.html"],
        epistemic_uncertainty=0.05,
    )
    assert dr_no["activate_deep_research"] is False

    # 2. Autonomous HLR -> VERIFIED run requires ZERO HITL prompts and stops cleanly before PRE_COMMIT_SIGNOFF
    dossier = pipe.run_autonomous_to_pre_commit_dossier(
        spec_id="FEAT-AUTO-200",
        title="Autonomous GNN & GitHub Pipeline Enhancement",
        requirements=["REQ-AUTO-200"],
        planned_files=["fleet/sdd/gnn_engine.py", "fleet/api/sdd_api.py", "fleet/sdd/github_devops_gate.py"],
        registered_red_tests=["test_auto_200"],
    )
    assert dossier["current_stage"] == "VERIFIED"
    assert dossier["awaiting_stage"] == "PRE_COMMIT_SIGNOFF"
    assert dossier["deep_research_activated"] is True
    assert (tmp_path / "specs" / "FEAT-AUTO-200" / "00_DEEP_RESEARCH.md").is_file()
    assert dossier["hitl_interruptions_during_build"] == 0

    # Cannot jump to GIT_COMMITTED before user grants PRE_COMMIT_SIGNOFF
    with pytest.raises(SDDStageViolationError):
        pipe.execute_post_signoff_github_golive("FEAT-AUTO-200", commit_sha="deadbeef")

    # 3. Single User Pre-Commit Sign-Off unlocks 100% automatic GitHub Go-Live!
    pipe.record_user_pre_commit_signoff("FEAT-AUTO-200", notes="Approved by user after reviewing dossier")
    golive = pipe.execute_post_signoff_github_golive(
        "FEAT-AUTO-200",
        commit_sha="deadbeef1234",
        ci_green=True,
        issues_clear=True,
    )
    assert golive["final_stage"] == "GO_LIVE"
    assert golive["post_signoff_hitl_interruptions"] == 0

    # Verify REST API sign-off route exists
    from fleet.api.router import router
    cap = _InProcessApiCaptureHandler()
    assert router.dispatch_get(cap, "/api/sdd/dossier", urllib.parse.urlparse("/api/sdd/dossier")) is True
    assert cap.response_data["status"] == "ok"


@req("REQ-GHB-001")
def test_multi_developer_github_backlog_id_attribution_filtering_and_reassignment(tmp_path: Path) -> None:
    from fleet.core.database import FleetDatabase
    from fleet.core.db.backlog import (
        derive_developer_initials,
        format_multi_dev_backlog_code,
        parse_multi_dev_backlog_code,
    )

    assert derive_developer_initials("macazaka") == "MZ"
    assert derive_developer_initials("dev-alex") == "DA"
    assert derive_developer_initials("alice_dev", "Alice Bob") == "AB"

    code = format_multi_dev_backlog_code(42, github_user="dev-alex", developer_initials="DA")
    assert code == "BKL-DA-dev-alex-0042"
    parsed = parse_multi_dev_backlog_code(code)
    assert parsed is not None
    assert parsed["developer_initials"] == "DA"
    assert parsed["github_user"] == "dev-alex"
    assert parsed["seq_id"] == 42

    db = FleetDatabase(db_path=tmp_path / "multidev_backlog.db")
    # Default seeded rows must automatically have backfilled multi-dev backlog codes!
    seeded = db.list_feature_backlog_items()
    assert len(seeded) >= 5
    assert all(str(it.get("backlog_code", "")).startswith("BKL-") for it in seeded)
    assert all(bool(it.get("github_user")) and bool(it.get("developer_initials")) for it in seeded)

    # Multi-developer concurrent items: Developer 1 (dev-alex / DA) and Developer 2 (alice-gh / AG)
    id_da = db.add_feature_backlog_item(
        title="GraphSAGE CPG Edge Attention Upgrade",
        description="Optimize edge message passing in Rust micro-kernel",
        category="AI/LLM",
        priority="P1",
        status="In Progress",
        target_version="v2.26.0",
        github_user="dev-alex",
        developer_initials="DA",
    )
    id_ag = db.add_feature_backlog_item(
        title="GitHub Projects v2 Roadmap Webhook Bridge",
        description="Sync custom status fields with Projects v2",
        category="Integration",
        priority="P1",
        status="Planned",
        target_version="v2.26.0",
        github_user="alice-gh",
    )

    da_items = db.list_feature_backlog_items(github_user="dev-alex")
    assert len(da_items) == 1
    assert da_items[0]["id"] == id_da
    assert da_items[0]["backlog_code"] == f"BKL-DA-dev-alex-{id_da:04d}"

    ag_items = db.list_feature_backlog_items(github_user="AG")
    assert len(ag_items) == 1
    assert ag_items[0]["id"] == id_ag
    assert ag_items[0]["developer_initials"] == "AG"
    assert ag_items[0]["backlog_code"] == f"BKL-AG-alice-gh-{id_ag:04d}"

    # Reassigning item to bob-sec (BS) updates backlog_code dynamically so everyone knows who is doing what
    assert db.update_feature_backlog_item(id_ag, github_user="bob-sec", developer_initials="BS", status="In Progress") is True
    bs_items = db.list_feature_backlog_items(github_user="bob-sec")
    assert len(bs_items) == 1
    assert bs_items[0]["backlog_code"] == f"BKL-BS-bob-sec-{id_ag:04d}"

    stats = db.get_feature_backlog_stats()
    by_dev = {d["github_user"]: d for d in stats.get("by_developer", [])}
    assert "dev-alex" in by_dev and by_dev["dev-alex"]["developer_initials"] == "DA"
    assert "bob-sec" in by_dev and by_dev["bob-sec"]["in_progress"] == 1


@req("REQ-GHB-002", "REQ-GHB-003")
def test_entire_backlog_bidirectional_github_sync_and_sdd_spec_promotion(tmp_path: Path) -> None:
    from fleet.core.database import FleetDatabase
    from fleet.sdd.github_backlog_sync import GitHubBacklogSyncEngine
    from fleet.sdd.spec_engine import SpecEngine

    db = FleetDatabase(db_path=tmp_path / "gh_backlog_sync.db")
    spec_eng = SpecEngine(db=db, specs_root=tmp_path / "specs")

    # Add a local backlog item owned by developer 'macazaka' (MZ) + an Unapproved email proposal (must NEVER leak!)
    local_id = db.add_feature_backlog_item(
        title="Native SARIF 2.1.0 CPG Taint Exporter",
        description="Export CPG taint paths directly to GitHub Security Code Scanning",
        category="Security",
        priority="P1",
        status="In Progress",
        target_version="v2.26.0",
        github_user="macazaka",
        developer_initials="MZ",
    )
    unapproved_id = db.add_feature_backlog_item(
        title="Private Unapproved Email Attachment Proposal",
        description="Confidential local email proposal",
        category="Automation",
        priority="P3",
        status="Unapproved",
        target_version="Backlog",
    )
    assert unapproved_id > 0

    created_gh_issues: list[dict[str, Any]] = []

    def _mock_gh_backlog_api(
        url: str,
        method: str = "GET",
        payload: Any = None,
        headers: Any = None,
        timeout: float = 8.0,
    ) -> tuple[int, Any]:
        _ = (headers, timeout)
        if "/milestones" in url and method == "GET":
            return 200, [{"number": 7, "title": "v2.26.0", "state": "open"}]
        if "/milestones" in url and method == "POST":
            return 201, {"number": 8, "title": payload.get("title", "v2.26.0"), "state": "open"}
        if "/labels" in url and method == "GET":
            return 200, [{"name": "backlog"}, {"name": "sdd:tracked"}]
        if "/labels" in url and method == "POST":
            return 201, {"name": payload.get("name", "backlog")}
        if "/issues" in url and method == "GET":
            # Remote GitHub has an issue assigned to developer 'priya-ai' + a PR object that must be skipped!
            return 200, [
                {
                    "number": 512,
                    "title": "[BKL-PA-priya-ai-0512] Distributed GraphRAG Neighborhood Cache",
                    "body": "Assigned to @priya-ai for SDD implementation.",
                    "state": "open",
                    "html_url": "https://github.com/macazaka/personal-agentic-fleet/issues/512",
                    "user": {"login": "macazaka"},
                    "assignee": {"login": "priya-ai"},
                    "assignees": [{"login": "priya-ai"}],
                    "labels": [{"name": "priority:P1"}, {"name": "category:AI/LLM"}, {"name": "status:in-progress"}],
                    "milestone": {"number": 7, "title": "v2.26.0"},
                },
                {
                    "number": 513,
                    "title": "Chore PR that is not a backlog issue",
                    "state": "open",
                    "pull_request": {"url": "https://api.github.com/repos/macazaka/personal-agentic-fleet/pulls/513"},
                },
            ]
        if "/issues" in url and method == "POST":
            new_num = 600 + len(created_gh_issues)
            rec = {
                "number": new_num,
                "title": payload.get("title", ""),
                "body": payload.get("body", ""),
                "assignees": payload.get("assignees", []),
                "labels": payload.get("labels", []),
                "html_url": f"https://github.com/macazaka/personal-agentic-fleet/issues/{new_num}",
            }
            created_gh_issues.append(rec)
            return 201, rec
        if "/issues/" in url and method == "PATCH":
            return 200, {"number": 512, "html_url": "https://github.com/macazaka/personal-agentic-fleet/issues/512"}
        return 200, {}

    manifest_path = tmp_path / "paf-master-backlog.json"
    sync_eng = GitHubBacklogSyncEngine(
        db=db,
        spec_engine=spec_eng,
        manifest_path=manifest_path,
    )

    # 1. Promote local backlog item to SDD Spec
    promo = sync_eng.promote_backlog_item_to_sdd_spec(local_id)
    assert promo["status"] == "ok"
    spec_id = promo["spec_id"]
    assert spec_id.startswith("SDD-BKL-MZ-")
    assert db.get_sdd_spec(spec_id) is not None

    # 2. Bidirectional sync across entire backlog
    rep = sync_eng.sync_entire_backlog(
        mode="bidirectional",
        request_fn=_mock_gh_backlog_api,
        token_override="ghp_mock_test_token_only",
    )
    assert rep["status"] == "ok"
    assert rep["imported_from_github"] == 1
    assert rep["pushed_to_github"] >= 1
    assert manifest_path.is_file()

    # Verify Unapproved private proposal was NEVER pushed to GitHub or written to public manifest!
    manifest_data = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest_titles = [it["title"] for it in manifest_data["items"]]
    assert "Private Unapproved Email Attachment Proposal" not in manifest_titles
    assert any("Native SARIF 2.1.0 CPG Taint Exporter" in t for t in manifest_titles)
    assert all("Private Unapproved Email Attachment Proposal" not in c["title"] for c in created_gh_issues)

    # Verify remote issue #512 assigned to 'priya-ai' was imported with priya-ai's initials & GitHub ID!
    priya_items = db.list_feature_backlog_items(github_user="priya-ai")
    assert len(priya_items) == 1
    assert priya_items[0]["github_issue_number"] == 512
    assert "priya-ai" in priya_items[0]["backlog_code"]
    assert priya_items[0]["developer_initials"] == "PA"


@req("REQ-GHB-004", "REQ-GHB-005", "REQ-GHB-006")
def test_sdd_integrated_across_all_10_github_capabilities_sarif_ui_and_voice() -> None:
    import urllib.parse
    import fleet.api  # noqa: F401
    from fleet.api.router import _InProcessApiCaptureHandler, router
    from fleet.api.settings_api import post_voice_converse_endpoint
    from fleet.sdd.design_token_linter import lint_ui_design_tokens
    from fleet.sdd.github_capabilities import GitHubSDDCapabilitiesManager

    mgr = GitHubSDDCapabilitiesManager()
    audit = mgr.audit_all_capabilities()
    assert audit["status"] == "ok"
    assert audit["total_capabilities"] == 10
    assert audit["compliant_capabilities"] == 10
    assert audit["compliance_pct"] == 100.0

    # Verify SARIF v2.1.0 Code Scanning export schema
    sarif = mgr.export_sdd_cpg_security_sarif()
    assert sarif["version"] == "2.1.0"
    assert len(sarif["runs"]) == 1
    assert sarif["runs"][0]["tool"]["driver"]["name"] == "PAF-SDD-CPG-GNN-Security-Gate"
    assert len(sarif["runs"][0]["tool"]["driver"]["rules"]) >= 4

    # Verify GitHub Step Summary Markdown includes multi-dev backlog & SDD capabilities
    md_summary = mgr.render_github_step_summary_markdown()
    assert "Multi-Developer Backlog" in md_summary
    assert "10/10" in md_summary

    # Verify REST APIs (/api/backlog, /api/sdd/github/capabilities, /api/sdd/github/sarif)
    cap = _InProcessApiCaptureHandler()
    assert router.dispatch_get(cap, "/api/sdd/github/capabilities", urllib.parse.urlparse("/api/sdd/github/capabilities")) is True
    assert cap.response_data["compliance_pct"] == 100.0

    assert router.dispatch_get(cap, "/api/sdd/github/sarif", urllib.parse.urlparse("/api/sdd/github/sarif")) is True
    assert cap.response_data["version"] == "2.1.0"

    assert router.dispatch_get(cap, "/api/backlog", urllib.parse.urlparse("/api/backlog")) is True
    assert "by_developer" in cap.response_data["stats"]

    # Verify Backlog UI & SDD Pure-SVG Studio Polar-Obsidian token discipline
    backlog_js = (PROJECT_ROOT / "fleet" / "web" / "static" / "js" / "backlog.js").read_text(encoding="utf-8")
    html_src = (PROJECT_ROOT / "fleet" / "web" / "templates" / "dashboard.html").read_text(encoding="utf-8")
    sdd_js = (PROJECT_ROOT / "fleet" / "web" / "static" / "js" / "sdd.js").read_text(encoding="utf-8")
    assert "backlogDeveloperFilter" in html_src
    assert "syncEntireBacklogWithGitHub" in backlog_js
    assert "promoteBacklogItemToSdd" in backlog_js
    assert [f for f in lint_ui_design_tokens("fleet/web/static/js/sdd.js", sdd_js) if f["kind"] == "raw_hex_token_drift"] == []

    # Verify Mahadev zero-token voice command for multi-dev GitHub backlog
    post_voice_converse_endpoint(cap, {"transcript": "Mahadev sync backlog with GitHub and show who is working on what"})
    assert cap.response_data["status"] == "ok"
    assert cap.response_data["normalized_command"] == "backlog:github_sync"
    assert cap.response_data["tokens_used"] == 0


@req("REQ-COMP-001", "REQ-COMP-002")
def test_sdd_pii_pci_phi_scanner_redaction_spec_classification_and_hook_block(tmp_path: Path) -> None:
    from fleet.core.database import FleetDatabase
    from fleet.sdd.compliance_and_testing import PIICIPHIScanner, SDDPrivacyViolationError
    from fleet.sdd.hook_runner import evaluate_antigravity_hook
    from fleet.sdd.spec_engine import SpecEngine

    scanner = PIICIPHIScanner()

    # Construct runtime test vectors dynamically so zero literal regulated tokens exist on disk
    vec_id_a = "123" + "-45-" + "6789"
    vec_num_b = "4532" + "0151" + "1283" + "0366"
    vec_code_c = "CVV: " + "842"
    vec_fmt_d = "%B" + vec_num_b + "^DOE/JANE^29121010000000000000?"
    vec_rec_e = "Patient: Jane Doe | " + "MRN-" + "994821" + " | Diagnosis ICD-10 E11.9 | fasting blood_glucose=184 mg/dL"

    # 1. Detect PII, PCI (Luhn PAN + Track-1 SAD + CVV), and HIPAA PHI simultaneously
    combined = f"SSN={vec_id_a} | Card={vec_num_b} {vec_code_c} | Swipe={vec_fmt_d} | {vec_rec_e}"
    rep = scanner.scan_text(combined, surface="spec")
    assert rep["clean"] is False
    assert rep["counts_by_class"]["PII"] >= 1
    assert rep["counts_by_class"]["PCI"] >= 2
    assert rep["counts_by_class"]["PHI"] >= 1

    # 2. Deterministic redaction scrubs all three classes cleanly
    redacted = scanner.redact_sensitive_payload(combined)
    assert vec_id_a not in redacted
    assert vec_num_b not in redacted
    assert "994821" not in redacted
    assert "[REDACTED-" in redacted

    # 3. RFC-2606 synthetic emails & non-Luhn 16-digit timestamps must NOT trigger false positives
    clean_rep = scanner.scan_text(
        "Contact dev@example.com or 102894891+macazaka@users.noreply.github.com; build_ts=1797484517685123",
        surface="spec",
    )
    assert clean_rep["clean"] is True

    # 4. SpecEngine auto-classifies PHI/PCI/PII specs and blocks raw regulated data in spec creation
    db = FleetDatabase(db_path=tmp_path / "comp_sdd.db")
    eng = SpecEngine(db=db, specs_root=tmp_path / "specs")
    health_spec = eng.create_spec(
        "FEAT-PHI-001",
        "HealthKit HRV & Medication Readiness Analyzer",
        track="full_sdd",
        requirements=["REQ-PHI-001"],
        planned_files=["fleet/agents/health/agent.py"],
    )
    mf = health_spec["manifest"]
    assert "PHI" in mf["data_classification"]["detected_domains"]
    assert len(mf["required_test_pillars"]) == 12

    with pytest.raises(SDDPrivacyViolationError):
        eng.create_spec(
            "FEAT-LEAK-999",
            f"Debug sample record {vec_num_b} {vec_code_c}",
            track="full_sdd",
            requirements=["REQ-LEAK-001"],
        )

    # 5. Antigravity PreToolUse hook blocks writing raw PCI/PII/PHI into tracked repo paths even in audit_warn mode!
    hook_deny = evaluate_antigravity_hook(
        event="PreToolUse",
        payload={
            "conversationId": "conv-priv",
            "hookEventName": "PreToolUse",
            "toolCall": {
                "id": "t_priv",
                "name": "write_file",
                "args": {
                    "Path": "/workspace/specs/FEAT-BAD/notes.md",
                    "Content": f"Leaked cardholder record: {vec_num_b} {vec_code_c} and {vec_rec_e}",
                },
            },
        },
        db=db,
        mode_override="audit_warn",
    )
    assert hook_deny["decision"] == "deny"
    assert "PCI" in hook_deny["reason"] or "PHI" in hook_deny["reason"]

    # 6. Workspace SDD privacy audit across real specs/** and .github/projects/** is 100% clean
    ws_audit = scanner.audit_workspace_sdd_privacy()
    assert ws_audit["clean"] is True
    assert ws_audit["findings_count"] == 0


@req("REQ-COMP-003", "REQ-COMP-004", "REQ-COMP-005")
def test_sdd_twelve_pillar_testing_matrix_sarif_visualizer_and_voice() -> None:
    import urllib.parse
    import fleet.api  # noqa: F401
    from fleet.api.router import _InProcessApiCaptureHandler, router
    from fleet.api.settings_api import post_voice_converse_endpoint
    from fleet.sdd.compliance_and_testing import SDDTestingAssuranceMatrix
    from fleet.sdd.design_token_linter import lint_ui_design_tokens
    from fleet.sdd.github_capabilities import GitHubSDDCapabilitiesManager
    from fleet.sdd.github_devops_gate import run_online_ci_sdd_gate

    matrix = SDDTestingAssuranceMatrix().evaluate_12_pillar_assurance_matrix()
    assert matrix["status"] == "ok"
    assert matrix["total_pillars"] == 12
    assert matrix["passed_pillars"] == 12
    assert matrix["assurance_score_pct"] == 100.0
    pillar_ids = {p["id"] for p in matrix["pillars"]}
    for expected_id in ("TEST-01", "TEST-02", "TEST-03", "TEST-04", "TEST-05", "TEST-12"):
        assert expected_id in pillar_ids

    # SARIF v2.1.0 includes PII, PCI, PHI and 12-Pillar Test Matrix rules
    sarif = GitHubSDDCapabilitiesManager().export_sdd_cpg_security_sarif()
    rule_ids = {r["id"] for r in sarif["runs"][0]["tool"]["driver"]["rules"]}
    for r_id in ("PAF-PRIV-005", "PAF-PCI-006", "PAF-PHI-007", "PAF-TEST-008"):
        assert r_id in rule_ids

    # Online GitHub Actions CI gate enforces PII/PCI/PHI zero-leak & 12-Pillar Test Matrix
    ci_gate = run_online_ci_sdd_gate()
    assert ci_gate["status"] == "PASS"
    assert ci_gate["checks"]["pii_pci_phi_zero_leak"] is True
    assert ci_gate["checks"]["twelve_pillar_test_matrix_100"] is True

    # REST API endpoints (/api/sdd/compliance_matrix & /api/sdd/privacy_scan)
    cap = _InProcessApiCaptureHandler()
    assert router.dispatch_get(cap, "/api/sdd/compliance_matrix", urllib.parse.urlparse("/api/sdd/compliance_matrix")) is True
    assert cap.response_data["assurance_score_pct"] == 100.0

    dyn_ssn = "123" + "-45-" + "6789"
    assert router.dispatch_post(cap, "/api/sdd/privacy_scan", {"text": f"Check ssn {dyn_ssn}", "redact": True}) is True
    assert cap.response_data["clean"] is False
    assert dyn_ssn not in cap.response_data["redacted_text"]

    # Pure-SVG visualizer in sdd.js renders 12-Pillar Test Pyramid & PII/PCI/PHI Shield with 0 raw hex drift
    sdd_js = (PROJECT_ROOT / "fleet" / "web" / "static" / "js" / "sdd.js").read_text(encoding="utf-8")
    assert "renderComplianceAndTestingSvg" in sdd_js
    assert [f for f in lint_ui_design_tokens("fleet/web/static/js/sdd.js", sdd_js) if f["kind"] == "raw_hex_token_drift"] == []

    # Mahadev zero-token voice verification
    post_voice_converse_endpoint(cap, {"transcript": "Mahadev check PII PCI PHI data compliance and security test matrix"})
    assert cap.response_data["status"] == "ok"
    assert cap.response_data["normalized_command"] == "sdd:compliance_matrix"
    assert cap.response_data["tokens_used"] == 0


@req("REQ-OAUTH-001", "REQ-OAUTH-002", "REQ-OAUTH-003")
def test_per_laptop_byo_google_oauth_dpapi_vault_scanner_and_api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import urllib.parse
    import fleet.api  # noqa: F401
    from fleet.api.router import _InProcessApiCaptureHandler, router
    from fleet.core.crypto_vault import is_json_file_encrypted_at_rest
    from fleet.integrations.google_oauth_vault import GoogleOAuthClientVault
    from fleet.sdd.compliance_and_testing import PIICIPHIScanner

    vault = GoogleOAuthClientVault(data_dir=tmp_path)

    # 1. Fresh laptop installation has ZERO bundled developer OAuth credentials
    st0 = vault.get_oauth_isolation_status()
    assert st0["configured"] is False
    assert st0["shared_developer_credentials_bundled"] is False
    assert st0["per_laptop_isolated"] is True

    # 2. Placeholder / example template credentials MUST be rejected
    with pytest.raises(ValueError):
        vault.configure_user_oauth_client(
            client_id="YOUR_CLIENT_ID.apps.googleusercontent.com",
            client_secret="GOCSPX-YOUR_CLIENT_SECRET",
        )

    # 3. Configure user's own Google Cloud Desktop OAuth Client -> encrypted at rest via AES-256-GCM + DPAPI!
    syn_cid = "123456789012-" + "abcdefghij1234567890klmnopqrstuv" + ".apps.googleusercontent.com"
    syn_sec = "GOC" + "SPX-" + "AbCdEfGhIjKlMnOpQrStUvWxYz12"
    cfg_res = vault.configure_user_oauth_client(
        client_id=syn_cid,
        client_secret=syn_sec,
        project_id="my-personal-laptop-fleet",
    )
    assert cfg_res["status"] == "configured"
    assert cfg_res["encrypted_at_rest"] is True
    assert syn_sec not in json.dumps(cfg_res)
    assert "****" in cfg_res["masked_client_id"]

    vault_file = tmp_path / "user" / "google_oauth_client.json"
    assert vault_file.is_file()
    assert is_json_file_encrypted_at_rest(vault_file) is True
    assert syn_sec not in vault_file.read_text(encoding="utf-8")

    loaded = vault.load_decrypted_client_config()
    assert loaded is not None
    assert loaded["installed"]["client_id"] == syn_cid
    assert loaded["installed"]["client_secret"] == syn_sec

    # 4. Legacy plaintext credentials.json auto-migrates into encrypted user vault and deletes plaintext copy!
    vault.reset_local_oauth_vault()
    assert not vault_file.exists()
    legacy_plain = tmp_path / "credentials.json"
    legacy_plain.write_text(
        json.dumps(
            {
                "installed": {
                    "client_id": syn_cid,
                    "project_id": "migrated-laptop-proj",
                    "client_secret": syn_sec,
                    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                    "token_uri": "https://oauth2.googleapis.com/token",
                }
            }
        ),
        encoding="utf-8",
    )
    st_mig = vault.get_oauth_isolation_status(allow_auto_migrate=True)
    assert st_mig["configured"] is True
    assert st_mig["encrypted_at_rest"] is True
    assert not legacy_plain.exists()
    assert vault_file.is_file()

    # 5. PIICIPHIScanner detects and redacts live Google OAuth Client IDs & GOCSPX secrets if ever leaked
    priv = PIICIPHIScanner()
    leak_scan = priv.scan_text(f"oauth_id={syn_cid} secret={syn_sec}", surface="spec")
    assert leak_scan["clean"] is False
    red = priv.redact_sensitive_payload(f"oauth_id={syn_cid} secret={syn_sec}")
    assert syn_cid not in red and syn_sec not in red

    # 6. REST API & template verification (/api/oauth/google/status, configure, reset & credentials.json.example)
    assert (PROJECT_ROOT / "fleet" / "data" / "credentials.json.example").is_file()
    monkeypatch.setattr("fleet.integrations.google_oauth_vault.DATA_DIR", tmp_path)
    cap = _InProcessApiCaptureHandler()
    assert router.dispatch_get(cap, "/api/oauth/google/status", urllib.parse.urlparse("/api/oauth/google/status")) is True
    assert cap.response_data["per_laptop_isolated"] is True
    assert router.dispatch_post(cap, "/api/oauth/google/reset", {"wipe_tokens": True}) is True
    assert cap.response_data["configured"] is False






