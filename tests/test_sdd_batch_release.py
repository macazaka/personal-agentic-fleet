"""
TDD Red-to-Green & Integration Suite for Multi-Upgrade Batched SDD Execution
and User-Controlled On-Demand GitHub Commits (`SDD-BATCH-RELEASE-010`).

Traces to:
  - REQ-BAT-001 (Default `manual_batch` Commit Cadence & Multi-Upgrade Parking at `VERIFIED`)
  - REQ-BAT-002 (Multi-Spec Concurrent & Queued Antigravity Hook Awareness)
  - REQ-BAT-003 (Atomic Batch Pre-Commit Sign-Off & Consolidated Post-Sign-Off GitHub Go-Live)
  - REQ-BAT-004 (Batch Queue Telemetry & CI Time-Saved Estimator)
  - REQ-BAT-005 (SDD Cockpit Polar-Obsidian Batch Queue Bar, REST Endpoints & Mahadev Voice)
  - REQ-BAT-006 (Constitution & Agent Workflow Governance Alignment)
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
from fleet.sdd.autonomous_pipeline import AutonomousSDDPipeline
from fleet.sdd.complexity_and_biverify import BidirectionalSpecVerifier
from fleet.sdd.hook_runner import evaluate_antigravity_hook
from fleet.sdd.spec_engine import SpecEngine

PROJECT_ROOT = BASE_DIR.parent


class _CaptureHandler:
    def __init__(self) -> None:
        self.status_code: int = 200
        self.payload: Dict[str, Any] = {}

    def _send_json(self, data: Dict[str, Any], status: int = 200) -> None:
        self.status_code = status
        self.payload = data


@req("REQ-BAT-001", "REQ-BAT-003", "REQ-BAT-004")
def test_multi_upgrade_stacking_batch_telemetry_signoff_and_consolidated_golive(tmp_path: Path) -> None:
    db = FleetDatabase(db_path=tmp_path / "batch_sdd.db")
    eng = SpecEngine(db=db, specs_root=tmp_path / "specs")
    pipe = AutonomousSDDPipeline(db=db, spec_engine=eng)

    # Default commit cadence must be manual_batch so upgrades stack without forced commits
    assert pipe.get_commit_cadence_mode() == "manual_batch"
    switched = pipe.set_commit_cadence_mode("per_spec")
    assert switched["commit_cadence_mode"] == "per_spec"
    restored = pipe.set_commit_cadence_mode("manual_batch")
    assert restored["commit_cadence_mode"] == "manual_batch"

    with pytest.raises(ValueError):
        pipe.set_commit_cadence_mode("invalid_mode")

    # Stack 3 independent SDD upgrades back-to-back without committing between them
    for idx in (1, 2, 3):
        sid = f"SDD-UPG-00{idx}"
        out = pipe.run_autonomous_to_pre_commit_dossier(
            spec_id=sid,
            title=f"Batched Fleet Upgrade #{idx}",
            requirements=[f"REQ-UPG-{idx}01", f"REQ-UPG-{idx}02"],
            planned_files=["fleet/sdd/autonomous_pipeline.py", "fleet/api/sdd_api.py"],
            registered_red_tests=[f"tests/test_upg_{idx}.py::test_req"],
        )
        assert out["current_stage"] == "VERIFIED"
        assert out["commit_cadence_mode"] == "manual_batch"
        assert out["parked_in_batch_queue"] is True

    # Verify Batch Queue telemetry & time-saved estimator: (3 - 1) * 22 = 44 minutes saved
    status = pipe.get_batch_queue_status()
    assert status["commit_cadence_mode"] == "manual_batch"
    assert status["queued_verified_count"] == 3
    assert status["signed_off_ready_count"] == 0
    assert status["in_flight_build_count"] == 0
    assert status["estimated_ci_minutes_saved"] == 44
    assert status["total_queued_requirements"] == 6
    assert status["ready_for_batch_signoff"] is True

    # Atomic Batch Sign-Off transitions all 3 VERIFIED upgrades to PRE_COMMIT_SIGNOFF
    sign_rep = pipe.batch_signoff_verified_specs(notes="User approved 3-upgrade batch commit")
    assert sign_rep["signed_off_count"] == 3
    assert set(sign_rep["signed_off_spec_ids"]) == {"SDD-UPG-001", "SDD-UPG-002", "SDD-UPG-003"}

    post_sign_status = pipe.get_batch_queue_status()
    assert post_sign_status["queued_verified_count"] == 0
    assert post_sign_status["signed_off_ready_count"] == 3
    assert post_sign_status["ready_for_git_commit"] is True

    # Consolidated Post-Sign-Off GitHub Go-Live transitions all 3 specs on a single commit SHA
    golive_rep = pipe.execute_batch_post_signoff_github_golive(
        commit_sha="batch999sha",
        ci_green=True,
        issues_clear=True,
    )
    assert golive_rep["processed_count"] == 3
    assert golive_rep["all_go_live"] is True
    for idx in (1, 2, 3):
        rec = db.get_sdd_spec(f"SDD-UPG-00{idx}")
        assert rec is not None and rec["stage"] == "GO_LIVE"


@req("REQ-BAT-002")
def test_multi_spec_hook_runner_allows_stacked_upgrades_and_blocks_unsigned_batch_commits(tmp_path: Path) -> None:
    db = FleetDatabase(db_path=tmp_path / "hook_batch.db")
    eng = SpecEngine(db=db, specs_root=tmp_path / "specs")
    pipe = AutonomousSDDPipeline(db=db, spec_engine=eng)

    # Upgrade 1 completes to VERIFIED and parks in the batch queue
    pipe.run_autonomous_to_pre_commit_dossier(
        spec_id="SDD-STACK-001",
        title="Stacked Upgrade One",
        requirements=["REQ-STK-101"],
        planned_files=["fleet/sdd/autonomous_pipeline.py"],
    )

    # Upgrade 2 starts at DRAFT_HLR (not yet frozen!) -> hard_gate MUST block premature /fleet/ edits
    eng.create_spec(
        spec_id="SDD-STACK-002",
        title="Stacked Upgrade Two",
        track="full_sdd",
        requirements=["REQ-STK-201"],
    )
    eng.transition_stage("SDD-STACK-002", "DRAFT_HLR", actor="agent")

    # Touch Upgrade 1 so it becomes specs[0] in SQLite updated_at DESC order,
    # proving multi-spec hook inspects ALL specs (not just specs[0])!
    eng.verify_traceability("SDD-STACK-001")

    premature_edit = evaluate_antigravity_hook(
        event="PreToolUse",
        payload={
            "conversationId": "conv-batch",
            "hookEventName": "PreToolUse",
            "toolCall": {
                "id": "e1",
                "name": "edit_file",
                "args": {"Path": "/workspace/fleet/sdd/new_module.py", "Replacement": "x = 1\n"},
            },
        },
        db=db,
        mode_override="hard_gate",
    )
    assert premature_edit["decision"] == "deny"

    # Advance Upgrade 2 to CODING_GREEN while Upgrade 1 remains parked at VERIFIED -> edit MUST be allowed
    for stg in ("APPROVED_HLR", "DRAFT_LLR", "APPROVED_LLR", "DRAFT_DESIGN", "FROZEN_DESIGN"):
        eng.transition_stage("SDD-STACK-002", stg, actor="agent")
    eng.transition_stage("SDD-STACK-002", "TDD_RED", actor="agent", registered_red_tests=["test_stk_2"])
    eng.transition_stage("SDD-STACK-002", "CODING_GREEN", actor="agent")

    authorized_edit = evaluate_antigravity_hook(
        event="PreToolUse",
        payload={
            "conversationId": "conv-batch",
            "hookEventName": "PreToolUse",
            "toolCall": {
                "id": "e2",
                "name": "edit_file",
                "args": {"Path": "/workspace/fleet/sdd/new_module.py", "Replacement": "x = 2\n"},
            },
        },
        db=db,
        mode_override="hard_gate",
    )
    assert authorized_edit["decision"] == "allow"

    # Upgrade 2 finishes to VERIFIED; now BOTH upgrades sit at VERIFIED (unsigned).
    # git commit and git push MUST be denied until batch sign-off is granted!
    eng.transition_stage("SDD-STACK-002", "VERIFIED", actor="agent")

    commit_before_signoff = evaluate_antigravity_hook(
        event="PreToolUse",
        payload={
            "conversationId": "conv-batch",
            "hookEventName": "PreToolUse",
            "toolCall": {"id": "c1", "name": "run_command", "args": {"CommandLine": 'git commit -m "batch"'}},
        },
        db=db,
        mode_override="audit_warn",
    )
    assert commit_before_signoff["decision"] == "deny"

    # Partial sign-off (signing off ONLY Upgrade 1 while Upgrade 2 is still unsigned) MUST still block git commit!
    pipe.batch_signoff_verified_specs(spec_ids=["SDD-STACK-001"])
    partial_commit = evaluate_antigravity_hook(
        event="PreToolUse",
        payload={
            "conversationId": "conv-batch",
            "hookEventName": "PreToolUse",
            "toolCall": {"id": "c2", "name": "run_command", "args": {"CommandLine": 'git commit -m "partial"'}},
        },
        db=db,
        mode_override="audit_warn",
    )
    assert partial_commit["decision"] == "deny"

    # Signing off remaining verified specs unlocks git commit & git push!
    pipe.batch_signoff_verified_specs()
    full_commit = evaluate_antigravity_hook(
        event="PreToolUse",
        payload={
            "conversationId": "conv-batch",
            "hookEventName": "PreToolUse",
            "toolCall": {"id": "c3", "name": "run_command", "args": {"CommandLine": 'git commit -m "batch ready"'}},
        },
        db=db,
        mode_override="hard_gate",
    )
    assert full_commit["decision"] == "allow"


@req("REQ-BAT-005", "REQ-BAT-006")
def test_batch_rest_api_polar_obsidian_ui_voice_and_biverification(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import fleet.api.sdd_api as sdd_api
    from fleet.api.router import router
    from fleet.core.omnibar_dispatcher import transcribe_and_dispatch_voice_command

    # 1. Verify SDD-BATCH-RELEASE-010 passes 3-Gate Bidirectional Verification + OCT-3 Stage Research
    biv = BidirectionalSpecVerifier().audit_spec_full_biverification("SDD-BATCH-RELEASE-010")
    assert biv["all_passed"] is True
    assert biv["gates"]["llr_vs_hlr"]["passed"] is True
    assert biv["gates"]["hld_vs_llr"]["passed"] is True
    assert biv["gates"]["lld_vs_hld"]["passed"] is True

    # 2. Verify REST Endpoints (/api/sdd/batch/status, /api/sdd/batch/mode, /api/sdd/batch/signoff)
    db = FleetDatabase(db_path=tmp_path / "api_batch.db")
    eng = SpecEngine(db=db, specs_root=tmp_path / "specs")
    pipe = AutonomousSDDPipeline(db=db, spec_engine=eng)
    pipe.run_autonomous_to_pre_commit_dossier(
        spec_id="SDD-API-BAT-1",
        title="API Batch Spec 1",
        requirements=["REQ-AB-001"],
        planned_files=["fleet/api/sdd_api.py"],
    )
    monkeypatch.setattr(sdd_api, "_get_srv_db", lambda: db)
    monkeypatch.setattr(sdd_api, "_get_srv_specs_root", lambda: tmp_path / "specs")

    h_get = _CaptureHandler()
    assert router.dispatch_get(h_get, "/api/sdd/batch/status", urllib.parse.urlparse("/api/sdd/batch/status"))
    assert h_get.status_code == 200
    assert h_get.payload["queued_verified_count"] == 1

    h_mode = _CaptureHandler()
    assert router.dispatch_post(h_mode, "/api/sdd/batch/mode", {"mode": "manual_batch"})
    assert h_mode.status_code == 200
    assert h_mode.payload["commit_cadence_mode"] == "manual_batch"

    h_sign = _CaptureHandler()
    assert router.dispatch_post(h_sign, "/api/sdd/batch/signoff", {"notes": "User triggered batch commit"})
    assert h_sign.status_code == 200
    assert h_sign.payload["signed_off_count"] == 1

    # 3. Verify Polar-Obsidian SDD Cockpit Batch Bar (zero raw hex colors!)
    sdd_js = (PROJECT_ROOT / "fleet" / "web" / "static" / "js" / "sdd.js").read_text(encoding="utf-8")
    assert "renderBatchQueueBar" in sdd_js
    assert "signOffAllBatchSpecs" in sdd_js
    assert re.search(r"#[0-9a-fA-F]{3,8}\b", sdd_js) is None

    # 4. Verify Mahadev Voice $0.00 Batch Queue Intent
    voice_res = transcribe_and_dispatch_voice_command("Mahadev show SDD batch queue status", db=db)
    assert voice_res["status"] == "ok"
    assert voice_res["normalized_command"] == "sdd:batch_status"
    assert voice_res["tokens_used"] == 0

    # 5. Verify Constitution & SDD rule/skill document manual_batch multi-upgrade parking
    const_md = (PROJECT_ROOT / "specs" / "CONSTITUTION.md").read_text(encoding="utf-8")
    rule_md = (PROJECT_ROOT / ".agents" / "rules" / "sdd-constitution.md").read_text(encoding="utf-8")
    skill_md = (PROJECT_ROOT / ".agents" / "skills" / "sdd-workflow" / "SKILL.md").read_text(encoding="utf-8")
    assert "manual_batch" in const_md
    assert "manual_batch" in rule_md
    assert "manual_batch" in skill_md
