"""
TDD Red-to-Green & Integration Suite for GitHub Issues (Epics, Native Sub-Issues,
CPG Issue Dependencies, YAML Forms, `/sdd` Triage, Batch Commit Trailers) &
GitHub Projects v2 (`ProjectV2` GraphQL 11 Custom Fields, 6-Column Kanban, 5 Views
& `manual_batch` Deferred Outbox) (`SDD-GH-ISSUES-PROJECTS-011`).

Traces to:
  - REQ-GHIP-001 (14-Feature GitHub Issues & Projects v2 <-> 16-Stage SDD Mapping Matrix)
  - REQ-GHIP-002 (Spec Epic Issues, Native Sub-Issues Hierarchy & CPG Dependency Graph)
  - REQ-GHIP-003 (Projects v2 GraphQL Engine, 11 Custom Fields & 5 Views Schema)
  - REQ-GHIP-004 (`manual_batch` Deferred Outbox, Zero-PII/PCI/PHI Guard & Commit Trailers)
  - REQ-GHIP-005 (`$0.00` YAML Issue Form & `/sdd` Slash-Command Triage Engine)
  - REQ-GHIP-006 (Polar-Obsidian SDD Cockpit Issues + Projects v2 Kanban UI, REST & Voice)
"""

from __future__ import annotations

from pathlib import Path
import re
from typing import Any, Dict, List, Tuple
import urllib.parse

import pytest

from fleet.config import BASE_DIR
from fleet.core.database import FleetDatabase
from fleet.sdd import req
from fleet.sdd.autonomous_pipeline import AutonomousSDDPipeline
from fleet.sdd.complexity_and_biverify import BidirectionalSpecVerifier
from fleet.sdd.github_capabilities import GitHubSDDCapabilitiesManager
from fleet.sdd.spec_engine import SpecEngine

PROJECT_ROOT = BASE_DIR.parent


class _CaptureHandler:
    def __init__(self) -> None:
        self.status_code: int = 200
        self.payload: Dict[str, Any] = {}

    def _send_json(self, data: Dict[str, Any], status: int = 200) -> None:
        self.status_code = status
        self.payload = data


@req("REQ-GHIP-001", "REQ-GHIP-002", "REQ-GHIP-003")
def test_feature_mapping_epic_subissues_cpg_dependencies_and_project_v2_graphql(tmp_path: Path) -> None:
    from fleet.sdd.github_issues_projects import GitHubIssuesProjectsSDDEngine

    db = FleetDatabase(db_path=tmp_path / "ghip.db")
    eng = SpecEngine(db=db, specs_root=tmp_path / "specs")
    pipe = AutonomousSDDPipeline(db=db, spec_engine=eng)

    # Create 2 stacked specs sharing fleet/api/sdd_api.py so CPG file-overlap dependency is detected
    pipe.run_autonomous_to_pre_commit_dossier(
        spec_id="SDD-DEP-001",
        title="Upstream Core Spec",
        requirements=["REQ-DEP-101", "REQ-DEP-102"],
        planned_files=["fleet/api/sdd_api.py", "fleet/sdd/autonomous_pipeline.py"],
    )
    pipe.run_autonomous_to_pre_commit_dossier(
        spec_id="SDD-DEP-002",
        title="Downstream Dependent Spec",
        requirements=["REQ-DEP-201", "REQ-DEP-202", "REQ-DEP-203"],
        planned_files=["fleet/api/sdd_api.py", "fleet/web/static/js/sdd.js"],
    )

    ghip = GitHubIssuesProjectsSDDEngine(
        db=db,
        spec_engine=eng,
        outbox_path=tmp_path / "project_v2_state.json",
    )

    # 1. 14-Feature Mapping Matrix (7 GitHub Issues + 7 GitHub Projects v2)
    matrix = ghip.get_feature_mapping_matrix()
    assert matrix["total_features"] == 14
    assert len(matrix["github_issues_features"]) == 7
    assert len(matrix["github_projects_v2_features"]) == 7

    # 2. Spec Epic + Native Sub-Issues + CPG Cross-Spec Dependency detection
    tree = ghip.build_spec_epic_and_sub_issues("SDD-DEP-002")
    assert tree["epic_issue"]["title"].startswith("[SDD-EPIC] SDD-DEP-002:")
    assert tree["epic_issue"]["issue_type"] == "Epic"
    assert len(tree["sub_issues"]) >= 3
    assert tree["sub_issues_summary"]["total"] == len(tree["sub_issues"])
    assert "SDD-DEP-001" in tree["blocked_by_specs"]
    assert "fleet/api/sdd_api.py" in tree["shared_cpg_files"]

    # 3. GitHub Projects v2 6-Column Kanban, 11 Custom Fields, 5 Views & Parameterized GraphQL
    board = ghip.build_project_v2_board_and_graphql_plan(project_id="PVT_TEST_001")
    assert len(board["kanban_columns"]) == 6
    assert len(board["custom_fields"]) == 11
    assert len(board["views"]) == 5
    verified_col = next(c for c in board["kanban_columns"] if c["id"] == "col_verified_batch")
    assert verified_col["count"] == 2
    assert len(board["graphql_mutations"]) >= 2
    for mut in board["graphql_mutations"]:
        assert "mutation" in mut["query"]
        assert isinstance(mut["variables"], dict)


@req("REQ-GHIP-004", "REQ-GHIP-005")
def test_manual_batch_outbox_live_subissue_graphql_sync_commit_trailers_and_triage(tmp_path: Path) -> None:
    from fleet.sdd.github_issues_projects import GitHubIssuesProjectsSDDEngine

    db = FleetDatabase(db_path=tmp_path / "ghip_sync.db")
    eng = SpecEngine(db=db, specs_root=tmp_path / "specs")
    pipe = AutonomousSDDPipeline(db=db, spec_engine=eng)
    pipe.run_autonomous_to_pre_commit_dossier(
        spec_id="SDD-LIVE-011",
        title="Live Sub-Issue & ProjectV2 Sync Test",
        requirements=["REQ-LV-001", "REQ-LV-002"],
        planned_files=["fleet/sdd/github_issues_projects.py"],
    )

    ghip = GitHubIssuesProjectsSDDEngine(
        db=db,
        spec_engine=eng,
        outbox_path=tmp_path / "outbox.json",
    )

    rest_calls: List[Tuple[str, str, Any]] = []
    gql_calls: List[Dict[str, Any]] = []
    next_issue_num = 100

    def _mock_rest(url: str, method: str = "GET", payload: Any = None, headers: Any = None, timeout: float = 8.0) -> Tuple[int, Any]:
        nonlocal next_issue_num
        _ = (headers, timeout)
        rest_calls.append((method, url, payload))
        if method == "POST" and url.endswith("/issues"):
            next_issue_num += 1
            return 201, {
                "id": 900000 + next_issue_num,
                "node_id": f"I_kwDO_{next_issue_num}",
                "number": next_issue_num,
                "html_url": f"https://github.com/macazaka/personal-agentic-fleet/issues/{next_issue_num}",
            }
        if method == "POST" and "/sub_issues" in url:
            return 201, {"status": "linked", "sub_issue_id": payload.get("sub_issue_id")}
        return 200, {}

    def _mock_gql(query: str, variables: Dict[str, Any], headers: Any = None, timeout: float = 8.0) -> Tuple[int, Any]:
        _ = (headers, timeout)
        gql_calls.append({"query": query, "variables": variables})
        if "addProjectV2ItemById" in query:
            return 200, {"data": {"addProjectV2ItemById": {"item": {"id": "PVTI_ITEM_101"}}}}
        return 200, {"data": {"updateProjectV2ItemFieldValue": {"projectV2Item": {"id": "PVTI_ITEM_101"}}}}

    # In default manual_batch mode, mode="auto" stages locally with ZERO network calls!
    staged = ghip.sync_issues_and_projects_v2(
        mode="auto",
        rest_request_fn=_mock_rest,
        graphql_request_fn=_mock_gql,
        token_override="ghp_synthetic_token",
    )
    assert staged["effective_mode"] == "stage_local"
    assert len(rest_calls) == 0
    assert len(gql_calls) == 0
    assert (tmp_path / "outbox.json").is_file()

    # On explicit mode="sync_live", mints Parent Epic, Child Sub-Issues, links /sub_issues, and updates ProjectV2!
    synced = ghip.sync_issues_and_projects_v2(
        mode="sync_live",
        rest_request_fn=_mock_rest,
        graphql_request_fn=_mock_gql,
        token_override="ghp_synthetic_token",
    )
    assert synced["effective_mode"] == "sync_live"
    assert synced["epics_synced"] == 1
    assert synced["sub_issues_linked"] >= 2
    assert synced["project_v2_items_synced"] == 1
    assert any("/sub_issues" in u for _, u, _ in rest_calls)
    assert len(gql_calls) >= 2

    # Consolidated Batch Commit Trailers include Closes/Refs for minted Epic & Sub-Issues
    trailers = ghip.build_batch_commit_trailers()
    assert "SDD-LIVE-011" in trailers["trailer_block"]
    assert "#101" in trailers["trailer_block"]

    # $0.00 YAML Issue Form & /sdd Slash-Command Triage Parser
    form_body = """
### Multi-Developer Backlog ID
BKL-MZ-macazaka-0088

### Developer GitHub User ID & Initials
@macazaka (MZ)

### SDD Governance Track
full_sdd (16-Stage Zero-HITL Autonomous Build -> Pre-Commit Sign-Off -> GitHub Go-Live)

### High-Level & Low-Level Requirements (REQ-* IDs)
- REQ-FORM-001: Native sub-issue sync
- REQ-FORM-002: ProjectV2 roadmap custom fields

### Planned Files, CPG Blast Radius & Hardware Resource Budget
- fleet/sdd/github_issues_projects.py
- fleet/api/sdd_api.py
"""
    triage = ghip.parse_issue_form_or_slash_command(
        title="[BKL-MZ-macazaka-0088] Sub-Issue & ProjectV2 Roadmap",
        body=form_body,
        comment="/sdd promote --tier OCT-3 --cadence manual_batch",
        author="macazaka",
        create_or_update_spec=True,
    )
    assert triage["tokens_used"] == 0
    assert triage["backlog_code"] == "BKL-MZ-macazaka-0088"
    assert triage["requirements"] == ["REQ-FORM-001", "REQ-FORM-002"]
    assert triage["slash_command"]["action"] == "promote"
    assert db.get_sdd_spec(triage["spec_id"]) is not None


@req("REQ-GHIP-006")
def test_issues_projects_rest_api_polar_obsidian_ui_capabilities_voice_and_biverify(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import fleet.api.sdd_api as sdd_api
    from fleet.api.router import router
    from fleet.core.omnibar_dispatcher import transcribe_and_dispatch_voice_command

    # 1. 3-Gate Bidirectional Verification for SDD-GH-ISSUES-PROJECTS-011
    biv = BidirectionalSpecVerifier().audit_spec_full_biverification("SDD-GH-ISSUES-PROJECTS-011")
    assert biv["all_passed"] is True

    # 2. Capabilities Manager audits ProjectV2 schema & upgraded Issue YAML Form
    cap = GitHubSDDCapabilitiesManager().audit_all_capabilities()
    assert cap["all_compliant"] is True

    # 3. REST Endpoints (/api/sdd/github/issues_projects, /sync, /triage)
    db = FleetDatabase(db_path=tmp_path / "api_ghip.db")
    eng = SpecEngine(db=db, specs_root=tmp_path / "specs")
    pipe = AutonomousSDDPipeline(db=db, spec_engine=eng)
    pipe.run_autonomous_to_pre_commit_dossier(
        spec_id="SDD-UI-GHIP-1",
        title="Kanban UI Spec",
        requirements=["REQ-UIG-001"],
        planned_files=["fleet/api/sdd_api.py"],
    )
    monkeypatch.setattr(sdd_api, "_get_srv_db", lambda: db)
    monkeypatch.setattr(sdd_api, "_get_srv_specs_root", lambda: tmp_path / "specs")

    h_get = _CaptureHandler()
    assert router.dispatch_get(
        h_get,
        "/api/sdd/github/issues_projects",
        urllib.parse.urlparse("/api/sdd/github/issues_projects"),
    )
    assert h_get.status_code == 200
    assert h_get.payload["feature_mapping"]["total_features"] == 14
    assert len(h_get.payload["project_v2_board"]["kanban_columns"]) == 6

    h_sync = _CaptureHandler()
    assert router.dispatch_post(h_sync, "/api/sdd/github/issues_projects/sync", {"mode": "stage_local"})
    assert h_sync.status_code == 200
    assert h_sync.payload["effective_mode"] == "stage_local"

    h_tri = _CaptureHandler()
    assert router.dispatch_post(
        h_tri,
        "/api/sdd/github/issues_projects/triage",
        {
            "title": "[BKL-MZ-macazaka-0099] Voice Triage Feature",
            "body": "- REQ-TRI-001: Fast triage",
            "comment": "/sdd track full_sdd",
        },
    )
    assert h_tri.status_code == 200
    assert h_tri.payload["tokens_used"] == 0

    # 4. Polar-Obsidian UI compliance (0 raw #hex colors!)
    sdd_js = (PROJECT_ROOT / "fleet" / "web" / "static" / "js" / "sdd.js").read_text(encoding="utf-8")
    assert "renderIssuesAndProjectsV2Html" in sdd_js
    assert "syncIssuesAndProjectsV2" in sdd_js
    assert re.search(r"#[0-9a-fA-F]{3,8}\b", sdd_js) is None

    # 5. Mahadev Voice $0.00 Intent
    voice_res = transcribe_and_dispatch_voice_command(
        "Mahadev show GitHub Issues and Projects SDD board",
        db=db,
    )
    assert voice_res["status"] == "ok"
    assert voice_res["normalized_command"] == "sdd:issues_projects"
    assert voice_res["tokens_used"] == 0
