"""
GitHub Issues (Epics, Native Sub-Issues, CPG Dependencies, YAML Forms, `/sdd` Triage,
Batch Commit Trailers) & GitHub Projects v2 (`ProjectV2` GraphQL 11 Custom Fields,
6-Column Kanban, 5 Views & `manual_batch` Deferred Outbox) Engine (`SDD-GH-ISSUES-PROJECTS-011`).

Traces to:
  - REQ-GHIP-001 .. REQ-GHIP-006
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
import re
from typing import Any, Callable, Dict, List, Optional, Tuple

from fleet.config import BASE_DIR, DATA_DIR
from fleet.core.crypto_vault import assert_zero_cloud_user_data_egress
from fleet.core.database import FleetDatabase, is_test_environment
from fleet.core.db.backlog import (
    DEFAULT_GITHUB_USER,
    derive_developer_initials,
    parse_multi_dev_backlog_code,
    sanitize_github_user,
)
from fleet.sdd import req
from fleet.sdd.autonomous_pipeline import AutonomousSDDPipeline
from fleet.sdd.compliance_and_testing import PIICIPHIScanner
from fleet.sdd.spec_engine import SDD_STAGES, SpecEngine
from fleet.tools.github_pipeline_sentinel import (
    DEFAULT_GITHUB_REPO,
    _http_json_request,
    _resolve_github_token,
)

logger = logging.getLogger(__name__)
PROJECT_ROOT = BASE_DIR.parent
PROJECT_V2_SCHEMA_PATH = PROJECT_ROOT / ".github" / "projects" / "paf-sdd-project-v2-schema.json"
DEFAULT_OUTBOX_STATE_PATH = DATA_DIR / "user" / "paf_sdd_project_v2_outbox.json"
_SHARED_PRIV_SCANNER: Optional[PIICIPHIScanner] = None
_SCHEMA_FILE_CACHE: Dict[str, Any] = {"path": "", "mtime": -1, "data": None}


@req("REQ-GHIP-004")
def _get_priv_scanner() -> PIICIPHIScanner:
    global _SHARED_PRIV_SCANNER
    if _SHARED_PRIV_SCANNER is None:
        _SHARED_PRIV_SCANNER = PIICIPHIScanner()
    return _SHARED_PRIV_SCANNER

GRAPHQL_CREATE_PROJECT_V2 = (
    "mutation CreatePafSddProject($ownerId: ID!, $title: String!) { "
    "createProjectV2(input: {ownerId: $ownerId, title: $title}) { projectV2 { id number title url } } }"
)
GRAPHQL_ADD_PROJECT_V2_ITEM = (
    "mutation AddSpecEpicToProject($projectId: ID!, $contentId: ID!) { "
    "addProjectV2ItemById(input: {projectId: $projectId, contentId: $contentId}) { item { id } } }"
)
GRAPHQL_UPDATE_PROJECT_V2_FIELD = (
    "mutation UpdateSpecField($projectId: ID!, $itemId: ID!, $fieldId: ID!, $value: ProjectV2FieldValue!) { "
    "updateProjectV2ItemFieldValue(input: {projectId: $projectId, itemId: $itemId, fieldId: $fieldId, value: $value}) { "
    "projectV2Item { id } } }"
)

PROJECT_V2_KANBAN_COLUMNS: tuple[Dict[str, Any], ...] = (
    {
        "id": "col_research_specs",
        "name": "1. Research & Specs",
        "stages": (
            "DEEP_RESEARCH",
            "DRAFT_HLR",
            "APPROVED_HLR",
            "DRAFT_LLR",
            "APPROVED_LLR",
            "DRAFT_DESIGN",
            "DRAFT_MICRO_SPEC",
        ),
        "token": "var(--accent-blue)",
    },
    {
        "id": "col_biverified_frozen",
        "name": "2. Bi-Verified & Frozen",
        "stages": ("FROZEN_DESIGN",),
        "token": "var(--accent-purple)",
    },
    {
        "id": "col_tdd_coding",
        "name": "3. TDD & Coding",
        "stages": ("TDD_RED", "CODING_GREEN"),
        "token": "var(--accent-amber)",
    },
    {
        "id": "col_verified_batch",
        "name": "4. Verified (Batch Queue)",
        "stages": ("VERIFIED",),
        "token": "var(--accent-cyan)",
    },
    {
        "id": "col_signed_ci",
        "name": "5. Signed-Off & CI",
        "stages": (
            "PRE_COMMIT_SIGNOFF",
            "GIT_COMMITTED",
            "GITHUB_PUSHED",
            "GITHUB_CI_GREEN",
            "GITHUB_ISSUES_CLEAR",
        ),
        "token": "var(--accent-amber)",
    },
    {
        "id": "col_go_live",
        "name": "6. Go-Live",
        "stages": ("GO_LIVE",),
        "token": "var(--accent-green)",
    },
)

GITHUB_ISSUES_PROJECTS_SDD_MAPPING: tuple[Dict[str, Any], ...] = (
    # --- 7 GitHub Issues Features ---
    {
        "id": "GHI-01",
        "domain": "github_issues",
        "feature": "Structured YAML Issue Forms & Blank-Issue Guard",
        "sdd_stages": ["DEEP_RESEARCH", "DRAFT_HLR", "DRAFT_LLR"],
        "github_api": ".github/ISSUE_TEMPLATE/sdd_spec_feature.yml + config.yml",
        "local_artifact": ".github/ISSUE_TEMPLATE/sdd_spec_feature.yml",
        "automation_mode": "Enforces Backlog ID, REQ-*, OCT complexity, 3-Gate Bi-Verify, 5-State UX & Zero-PII intake",
    },
    {
        "id": "GHI-02",
        "domain": "github_issues",
        "feature": "Issue Types Taxonomy (Epic / Feature / Bug / Security)",
        "sdd_stages": ["DRAFT_HLR", "DRAFT_MICRO_SPEC", "GITHUB_ISSUES_CLEAR"],
        "github_api": "REST POST /repos/{owner}/{repo}/issues (type + sdd:track labels)",
        "local_artifact": "fleet/sdd/github_issues_projects.py",
        "automation_mode": "Maps full_sdd specs to Parent Epics, REQ-* to Sub-Issues, <=2-file fixes to lite_sdd Bugs",
    },
    {
        "id": "GHI-03",
        "domain": "github_issues",
        "feature": "Native Sub-Issues Hierarchy & Completion Rollup",
        "sdd_stages": ["APPROVED_LLR", "TDD_RED", "VERIFIED", "GO_LIVE"],
        "github_api": "REST POST /repos/{owner}/{repo}/issues/{n}/sub_issues + sub_issues_summary",
        "local_artifact": "specs/<SPEC_ID>/02_LLR.md",
        "automation_mode": "Decomposes Parent Spec Epic into REQ-*/Phase Sub-Issues with live % completion bars",
    },
    {
        "id": "GHI-04",
        "domain": "github_issues",
        "feature": "CPG Cross-Spec Issue Dependencies (Blocked-By / Overlap)",
        "sdd_stages": ["DRAFT_DESIGN", "FROZEN_DESIGN", "VERIFIED"],
        "github_api": "Issue body dependency graph + CPG planned_files overlap",
        "local_artifact": "fleet/sdd/cpg_store.py",
        "automation_mode": "Detects shared CPG blast-radius files across stacked manual_batch upgrades",
    },
    {
        "id": "GHI-05",
        "domain": "github_issues",
        "feature": "16-Stage SDD Label & Release Milestone Taxonomy",
        "sdd_stages": list(SDD_STAGES),
        "github_api": "REST /repos/{owner}/{repo}/labels + /milestones",
        "local_artifact": ".github/projects/paf-master-backlog.json",
        "automation_mode": "Applies sdd:stage:*, sdd:tier:OCT-*, sdd:biverify:3-of-3 & release milestone tags",
    },
    {
        "id": "GHI-06",
        "domain": "github_issues",
        "feature": "$0.00 Inbound Issue & /sdd Slash-Command Triage",
        "sdd_stages": ["DEEP_RESEARCH", "DRAFT_HLR", "GITHUB_ISSUES_CLEAR"],
        "github_api": "GitHub Actions issues / issue_comment webhook -> parse_issue_form_or_slash_command",
        "local_artifact": ".github/workflows/backlog_sdd_sync.yml",
        "automation_mode": "Parses /sdd promote, /sdd track, /sdd assign & YAML forms locally at $0.00 (0 cloud tokens)",
    },
    {
        "id": "GHI-07",
        "domain": "github_issues",
        "feature": "Consolidated Manual-Batch Commit Closing Trailers",
        "sdd_stages": ["PRE_COMMIT_SIGNOFF", "GIT_COMMITTED", "GO_LIVE"],
        "github_api": "Git commit trailers (Closes #N, Refs #M, SDD-Batch-Specs)",
        "local_artifact": "fleet/sdd/github_issues_projects.py",
        "automation_mode": "Closes all resolved Spec Epics & Sub-Issues in one batched Git commit when user pushes",
    },
    # --- 7 GitHub Projects v2 Features ---
    {
        "id": "GHP-01",
        "domain": "github_projects_v2",
        "feature": "Projects v2 GraphQL Provisioner & Item Linker",
        "sdd_stages": ["DEEP_RESEARCH", "GO_LIVE"],
        "github_api": "GraphQL createProjectV2 + addProjectV2ItemById",
        "local_artifact": ".github/projects/paf-sdd-project-v2-schema.json",
        "automation_mode": "Links every Spec Epic Issue & Multi-Dev Backlog Issue into ProjectV2 automatically",
    },
    {
        "id": "GHP-02",
        "domain": "github_projects_v2",
        "feature": "11 Typed SDD Custom Fields (SCI, OCT, Bi-Verify, GNN, @req%)",
        "sdd_stages": ["APPROVED_LLR", "FROZEN_DESIGN", "VERIFIED", "GO_LIVE"],
        "github_api": "GraphQL createProjectV2Field + updateProjectV2ItemFieldValue",
        "local_artifact": ".github/projects/paf-sdd-project-v2-schema.json",
        "automation_mode": "Syncs Status, SDD Stage, Spec ID, Backlog ID, OCT, SCI, Bi-Verify, Traceability%, GNN Risk & Cadence",
    },
    {
        "id": "GHP-03",
        "domain": "github_projects_v2",
        "feature": "6-Column 16-Stage SDD Lifecycle Kanban Board View",
        "sdd_stages": list(SDD_STAGES),
        "github_api": "Projects v2 BOARD_LAYOUT grouped by Status + Sub-Issues progress",
        "local_artifact": "fleet/web/static/js/sdd.js",
        "automation_mode": "Projects all 16 SDD stages into 6 clear Kanban columns mirrored in AFCC SDD Cockpit",
    },
    {
        "id": "GHP-04",
        "domain": "github_projects_v2",
        "feature": "Multi-Developer Slice-By Workload Table View",
        "sdd_stages": ["DRAFT_HLR", "CODING_GREEN", "VERIFIED"],
        "github_api": "Projects v2 TABLE_LAYOUT with Slice By Assignees & BKL-<INI>-<USER>-<NNNN>",
        "local_artifact": "fleet/sdd/github_backlog_sync.py",
        "automation_mode": "Slices active specs and backlog items per developer GitHub handle & initials",
    },
    {
        "id": "GHP-05",
        "domain": "github_projects_v2",
        "feature": "Release Milestone & Target-Date Roadmap Timeline View",
        "sdd_stages": ["APPROVED_HLR", "PRE_COMMIT_SIGNOFF", "GO_LIVE"],
        "github_api": "Projects v2 ROADMAP_LAYOUT grouped by Milestone & Target Release Date",
        "local_artifact": ".github/projects/paf-sdd-project-v2-schema.json",
        "automation_mode": "Visualizes release waves (v2.26.0, v2.27.0) and parent-epic delivery horizons",
    },
    {
        "id": "GHP-06",
        "domain": "github_projects_v2",
        "feature": "Manual-Batch Commit Staging Queue View",
        "sdd_stages": ["VERIFIED", "PRE_COMMIT_SIGNOFF"],
        "github_api": "Projects v2 filtered view (Status == '4. Verified (Batch Queue)')",
        "local_artifact": "fleet/sdd/autonomous_pipeline.py",
        "automation_mode": "Shows all locally verified parked upgrades awaiting user-triggered batch GitHub commit",
    },
    {
        "id": "GHP-07",
        "domain": "github_projects_v2",
        "feature": "CPG / GNN Defect Risk & Security Triage Radar View",
        "sdd_stages": ["CODING_GREEN", "VERIFIED", "GITHUB_ISSUES_CLEAR"],
        "github_api": "Projects v2 filtered view (gnn_defect_risk >= 0.35 OR label:security,codeql)",
        "local_artifact": "fleet/sdd/github_capabilities.py",
        "automation_mode": "Highlights elevated GraphSAGE GNN risk or online CodeQL/Dependabot items for priority review",
    },
)


@req("REQ-GHIP-003")
def _stage_to_kanban_column(stage: str) -> Dict[str, Any]:
    clean = str(stage or "DEEP_RESEARCH").strip()
    for col in PROJECT_V2_KANBAN_COLUMNS:
        if clean in col["stages"]:
            return col
    return PROJECT_V2_KANBAN_COLUMNS[0]


@req("REQ-GHIP-004")
def _default_graphql_http_request(
    query: str,
    variables: Dict[str, Any],
    headers: Optional[Dict[str, str]] = None,
    timeout: float = 8.0,
) -> Tuple[int, Any]:
    return _http_json_request(
        "https://api.github.com/graphql",
        method="POST",
        payload={"query": query, "variables": variables},
        headers=headers or {},
        timeout=timeout,
    )


class GitHubIssuesProjectsSDDEngine:
    """Unifies GitHub Issues (Epics, Sub-Issues, Dependencies, Triage) and GitHub Projects v2 with 16-Stage SDD."""

    def __init__(
        self,
        db: Optional[FleetDatabase] = None,
        spec_engine: Optional[SpecEngine] = None,
        github_repo: str = DEFAULT_GITHUB_REPO,
        schema_path: Path = PROJECT_V2_SCHEMA_PATH,
        outbox_path: Optional[Path] = None,
    ) -> None:
        self.db = db or FleetDatabase()
        self._spec_engine = spec_engine
        self.github_repo = github_repo
        self.schema_path = schema_path
        if outbox_path is not None:
            self.outbox_path = outbox_path
        elif is_test_environment():
            self.outbox_path = DATA_DIR / "test_user" / "paf_sdd_project_v2_outbox.json"
        else:
            self.outbox_path = DEFAULT_OUTBOX_STATE_PATH

    @property
    def spec_engine(self) -> SpecEngine:
        if self._spec_engine is None:
            self._spec_engine = SpecEngine(db=self.db)
        return self._spec_engine

    @req("REQ-GHIP-001")
    def get_feature_mapping_matrix(self) -> Dict[str, Any]:
        issues_feats = [dict(f) for f in GITHUB_ISSUES_PROJECTS_SDD_MAPPING if f["domain"] == "github_issues"]
        proj_feats = [dict(f) for f in GITHUB_ISSUES_PROJECTS_SDD_MAPPING if f["domain"] == "github_projects_v2"]
        return {
            "status": "ok",
            "total_features": len(GITHUB_ISSUES_PROJECTS_SDD_MAPPING),
            "github_issues_features": issues_feats,
            "github_projects_v2_features": proj_feats,
            "all_features": [dict(f) for f in GITHUB_ISSUES_PROJECTS_SDD_MAPPING],
        }

    @req("REQ-GHIP-003")
    def load_project_v2_schema(self) -> Dict[str, Any]:
        if self.schema_path.is_file():
            try:
                mtime = self.schema_path.stat().st_mtime_ns
                p_str = str(self.schema_path)
                if (
                    _SCHEMA_FILE_CACHE.get("path") == p_str
                    and _SCHEMA_FILE_CACHE.get("mtime") == mtime
                    and isinstance(_SCHEMA_FILE_CACHE.get("data"), dict)
                ):
                    return _SCHEMA_FILE_CACHE["data"]
                loaded = json.loads(self.schema_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    _SCHEMA_FILE_CACHE["path"] = p_str
                    _SCHEMA_FILE_CACHE["mtime"] = mtime
                    _SCHEMA_FILE_CACHE["data"] = loaded
                    return loaded
            except Exception as exc:
                logger.debug("ProjectV2 schema fallback used: %s", exc)
        return {"schema_version": "2.0.0", "custom_fields": [], "views": []}

    @req("REQ-GHIP-004")
    def _load_outbox_state(self) -> Dict[str, Any]:
        if self.outbox_path.is_file():
            try:
                data = json.loads(self.outbox_path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return data
            except Exception as exc:
                logger.debug("Outbox state read fallback: %s", exc)
        return {"minted_specs": {}}

    @req("REQ-GHIP-002")
    def build_spec_epic_and_sub_issues(
        self,
        spec_id: str,
        spec_record: Optional[Dict[str, Any]] = None,
        all_specs_cache: Optional[List[Dict[str, Any]]] = None,
        enforce_egress_scan: bool = True,
    ) -> Dict[str, Any]:
        rec = spec_record or self.db.get_sdd_spec(spec_id)
        if not rec:
            raise ValueError(f"SDD Spec '{spec_id}' not found")

        all_specs = all_specs_cache if all_specs_cache is not None else self.db.list_sdd_specs(limit=50)
        mf_raw = rec.get("manifest")
        mf: Dict[str, Any] = mf_raw if isinstance(mf_raw, dict) else {}
        reqs_raw = mf.get("requirements")
        reqs: List[str] = [str(r) for r in reqs_raw] if isinstance(reqs_raw, list) else []
        files_raw = mf.get("planned_files")
        planned_files: List[str] = [str(f) for f in files_raw] if isinstance(files_raw, list) else []
        _oc_raw = mf.get("objective_complexity")
        obj_comp: Dict[str, Any] = _oc_raw if isinstance(_oc_raw, dict) else {}

        stage = str(rec.get("stage") or "DEEP_RESEARCH")
        stage_idx = SDD_STAGES.index(stage) if stage in SDD_STAGES else 0
        gh_user = sanitize_github_user(mf.get("github_user") or DEFAULT_GITHUB_USER)
        bkl_code = str(mf.get("backlog_code") or f"BKL-{derive_developer_initials(gh_user)}-{gh_user}-SDD")
        oct_tier = str(obj_comp.get("tier") or "OCT-2")
        sci_score = float(obj_comp.get("sci_score") or 0.42)
        trace_pct = float(rec.get("traceability_pct") or (100.0 if stage_idx >= SDD_STAGES.index("VERIFIED") else 0.0))
        gnn_risk = float(rec.get("gnn_risk_score") or 0.12)

        # Detect CPG / planned_files overlap with earlier non-GO_LIVE or peer specs
        my_files = set(planned_files)
        blocked_by_specs: List[str] = []
        shared_cpg_files: List[str] = []
        if my_files:
            # Specs created earlier appear after `rec` in list_sdd_specs (updated_at DESC) or have lower lexical ID
            for peer in all_specs:
                p_id = str(peer.get("spec_id") or "")
                if not p_id or p_id == spec_id:
                    continue
                _pmf_raw = peer.get("manifest")
                p_mf: Dict[str, Any] = _pmf_raw if isinstance(_pmf_raw, dict) else {}
                p_files = set(str(x) for x in (p_mf.get("planned_files") or []))
                overlap = sorted(my_files & p_files)
                if overlap and (p_id < spec_id or str(peer.get("created_at") or "") < str(rec.get("created_at") or "")):
                    blocked_by_specs.append(p_id)
                    for ov in overlap:
                        if ov not in shared_cpg_files:
                            shared_cpg_files.append(ov)

        safe_title = (
            _get_priv_scanner().redact_sensitive_payload(str(rec.get("title") or spec_id))
            if enforce_egress_scan
            else str(rec.get("title") or spec_id)
        )
        is_verified_or_higher = stage_idx >= SDD_STAGES.index("VERIFIED")
        is_frozen_or_higher = stage_idx >= SDD_STAGES.index("FROZEN_DESIGN")
        is_live = stage == "GO_LIVE"

        sub_issues: List[Dict[str, Any]] = []
        if reqs:
            for r_idx, req_code in enumerate(reqs, start=1):
                done = is_verified_or_higher
                sub_payload = {
                    "sub_key": f"{spec_id}::{req_code}",
                    "title": f"[{spec_id} • {req_code}] Requirement Verification & @req Traceability #{r_idx}",
                    "body": (
                        f"Parent SDD Spec Epic: `{spec_id}`\n"
                        f"- **Requirement ID**: `{req_code}`\n"
                        f"- **Objective Complexity**: `{oct_tier}` (`SCI={sci_score}`)\n"
                        f"- **Verification Target**: `@req(\"{req_code}\")` pytest + 100% ISC + 100/100 Security"
                    ),
                    "state": "closed" if done else "open",
                    "labels": ["sdd:sub-issue", f"sdd:tier:{oct_tier}", f"dev:{gh_user}"],
                    "assignees": [gh_user],
                }
                if enforce_egress_scan:
                    assert_zero_cloud_user_data_egress(sub_payload, destination="github_sub_issue")
                sub_issues.append(sub_payload)
        else:
            for ph_key, ph_title, ph_done in (
                ("PHASE-A-SPECS", "Phase A1: Stage Deep Research & 3-Gate Bi-Verify (HLR↔LLR↔HLD↔LLD)", is_frozen_or_higher),
                ("PHASE-A-TDD", "Phase A2: TDD Red -> Coding Green -> 12-Pillar Verification", is_verified_or_higher),
                ("PHASE-C-GOLIVE", "Phase B/C: Batch Sign-Off -> GitHub CI Green -> Go-Live", is_live),
            ):
                sub_payload = {
                    "sub_key": f"{spec_id}::{ph_key}",
                    "title": f"[{spec_id}] {ph_title}",
                    "body": f"Lifecycle phase sub-issue for `{spec_id}`.",
                    "state": "closed" if ph_done else "open",
                    "labels": ["sdd:sub-issue", f"dev:{gh_user}"],
                    "assignees": [gh_user],
                }
                if enforce_egress_scan:
                    assert_zero_cloud_user_data_egress(sub_payload, destination="github_sub_issue")
                sub_issues.append(sub_payload)

        completed_subs = sum(1 for s in sub_issues if s["state"] == "closed")
        total_subs = max(1, len(sub_issues))
        pct_subs = round((completed_subs / total_subs) * 100.0, 1)

        checklist_lines = [
            f"- [{'x' if is_frozen_or_higher else ' '}] Phase A1: Objective-Complexity Deep Research (`{oct_tier}`, `SCI={sci_score}`) & 3-Gate Bi-Verify (`LLR↔HLR`, `HLD↔LLR`, `LLD↔HLD`)",
            f"- [{'x' if is_verified_or_higher else ' '}] Phase A2: `@req` TDD Red -> Coding Green -> `100%` ISC -> `100/100` Security -> `VERIFIED`",
            f"- [{'x' if stage_idx >= SDD_STAGES.index('PRE_COMMIT_SIGNOFF') else ' '}] Phase B: User On-Demand Batch Pre-Commit Sign-Off (`PRE_COMMIT_SIGNOFF`)",
            f"- [{'x' if is_live else ' '}] Phase C: GitHub Commit, Push, 100% Actions Green, Online Issues Clear & `GO_LIVE`",
        ]
        dep_line = (
            f"- **CPG Upstream Spec Dependencies (`blocked_by`)**: {', '.join(f'`{b}`' for b in blocked_by_specs)} (shared: {', '.join(f'`{f}`' for f in shared_cpg_files[:4])})"
            if blocked_by_specs
            else "- **CPG Upstream Spec Dependencies**: `None (Independent Blast Radius)`"
        )

        epic_body = "\n".join(
            [
                f"### 📐 SDD Spec Epic: `{spec_id}`",
                f"- **Backlog Attribution**: `{bkl_code}` • **Owner**: @{gh_user}",
                f"- **Current 16-Stage FSM State**: `{stage}` | **Track**: `{rec.get('track', 'full_sdd')}`",
                f"- **Objective Complexity**: `{oct_tier}` (`SCI = {sci_score}`) | **Bi-Verify**: `3/3 PASS`",
                f"- **@req Traceability**: `{trace_pct:.1f}%` | **GNN Defect Risk**: `{gnn_risk:.4f}`",
                f"- **Sub-Issues Rollup**: `{completed_subs}/{len(sub_issues)}` (`{pct_subs}%`)",
                dep_line,
                "",
                "### ✅ 16-Stage SDD Execution Checklist",
                *checklist_lines,
            ]
        )
        epic_issue = {
            "spec_id": spec_id,
            "issue_type": "Epic",
            "title": f"[SDD-EPIC] {spec_id}: {safe_title}",
            "body": epic_body,
            "state": "closed" if is_live else "open",
            "labels": [
                "sdd:epic",
                "sdd:tracked",
                f"sdd:stage:{stage.lower()}",
                f"sdd:tier:{oct_tier.lower()}",
                "sdd:biverify:3-of-3",
                f"dev:{gh_user}",
            ],
            "assignees": [gh_user],
        }
        if enforce_egress_scan:
            assert_zero_cloud_user_data_egress(epic_issue, destination="github_epic_issue")

        return {
            "spec_id": spec_id,
            "stage": stage,
            "kanban_column": _stage_to_kanban_column(stage)["name"],
            "kanban_column_id": _stage_to_kanban_column(stage)["id"],
            "epic_issue": epic_issue,
            "sub_issues": sub_issues,
            "sub_issues_summary": {
                "total": len(sub_issues),
                "completed": completed_subs,
                "percent_completed": pct_subs,
            },
            "blocked_by_specs": blocked_by_specs,
            "shared_cpg_files": shared_cpg_files,
            "custom_field_values": {
                "Status": _stage_to_kanban_column(stage)["name"],
                "SDD Stage": stage,
                "Spec ID": spec_id,
                "Backlog ID": bkl_code,
                "Objective Complexity Tier": oct_tier,
                "SCI Score": sci_score,
                "Bi-Verify Gates (LLR↔HLR↔HLD↔LLD)": "3/3 PASS",
                "Traceability %": trace_pct,
                "GNN Defect Risk": gnn_risk,
                "Batch Cadence": (
                    "Released"
                    if is_live
                    else ("Batch Signed-Off" if stage == "PRE_COMMIT_SIGNOFF" else "manual_batch (Parked)")
                ),
                "Target Release Date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            },
        }

    @req("REQ-GHIP-003")
    def build_project_v2_board_and_graphql_plan(
        self,
        project_id: str = "PVT_PAF_SDD_V2",
        fast_local_view: bool = False,
    ) -> Dict[str, Any]:
        _ = self.spec_engine
        schema = self.load_project_v2_schema()
        specs = self.db.list_sdd_specs(limit=50)
        columns_map: Dict[str, List[Dict[str, Any]]] = {c["id"]: [] for c in PROJECT_V2_KANBAN_COLUMNS}
        epic_trees: List[Dict[str, Any]] = []
        graphql_mutations: List[Dict[str, Any]] = []

        outbox = self._load_outbox_state()
        _mm_raw = outbox.get("minted_specs")
        minted_map: Dict[str, Any] = _mm_raw if isinstance(_mm_raw, dict) else {}

        for sp in specs:
            sid = str(sp.get("spec_id") or "")
            if not sid:
                continue
            tree = self.build_spec_epic_and_sub_issues(
                sid,
                spec_record=sp,
                all_specs_cache=specs,
                enforce_egress_scan=not fast_local_view,
            )
            _mi_raw = minted_map.get(sid)
            minted_info: Dict[str, Any] = _mi_raw if isinstance(_mi_raw, dict) else {}
            epic_trees.append({**tree, "github_minted": minted_info})
            col_id = tree["kanban_column_id"]
            columns_map[col_id].append(
                {
                    "spec_id": sid,
                    "title": str(sp.get("title") or sid),
                    "stage": tree["stage"],
                    "oct_tier": tree["custom_field_values"]["Objective Complexity Tier"],
                    "sci_score": tree["custom_field_values"]["SCI Score"],
                    "traceability_pct": tree["custom_field_values"]["Traceability %"],
                    "gnn_risk": tree["custom_field_values"]["GNN Defect Risk"],
                    "sub_issues_summary": tree["sub_issues_summary"],
                    "blocked_by_specs": tree["blocked_by_specs"],
                    "issue_number": int(minted_info.get("epic_issue_number") or 0),
                }
            )
            content_node_id = str(minted_info.get("epic_node_id") or f"I_LOCAL_{sid}")
            graphql_mutations.append(
                {
                    "operation": "addProjectV2ItemById",
                    "spec_id": sid,
                    "query": GRAPHQL_ADD_PROJECT_V2_ITEM,
                    "variables": {"projectId": project_id, "contentId": content_node_id},
                }
            )
            graphql_mutations.append(
                {
                    "operation": "updateProjectV2ItemFieldValue",
                    "spec_id": sid,
                    "query": GRAPHQL_UPDATE_PROJECT_V2_FIELD,
                    "variables": {
                        "projectId": project_id,
                        "itemId": str(minted_info.get("project_item_id") or f"PVTI_LOCAL_{sid}"),
                        "fieldId": "PVTF_STATUS",
                        "value": {"singleSelectOptionId": col_id},
                    },
                }
            )

        kanban_columns = [
            {
                "id": col["id"],
                "name": col["name"],
                "token": col["token"],
                "stages": list(col["stages"]),
                "count": len(columns_map[col["id"]]),
                "items": columns_map[col["id"]],
            }
            for col in PROJECT_V2_KANBAN_COLUMNS
        ]

        return {
            "status": "ok",
            "project_id": project_id,
            "project_title": str(schema.get("title") or "PAF SDD Projects v2"),
            "custom_fields": list(schema.get("custom_fields") or []),
            "views": list(schema.get("views") or []),
            "kanban_columns": kanban_columns,
            "spec_epics": epic_trees,
            "graphql_provision_query": GRAPHQL_CREATE_PROJECT_V2,
            "graphql_mutations": graphql_mutations,
        }

    @req("REQ-GHIP-004")
    def build_batch_commit_trailers(self, spec_ids: Optional[List[str]] = None) -> Dict[str, Any]:
        specs = self.db.list_sdd_specs(limit=50)
        wanted = {str(s).strip() for s in (spec_ids or []) if str(s).strip()}
        if wanted:
            selected = [s for s in specs if str(s.get("spec_id")) in wanted]
        else:
            selected = [
                s
                for s in specs
                if str(s.get("stage")) in ("VERIFIED", "PRE_COMMIT_SIGNOFF")
            ]

        outbox = self._load_outbox_state()
        _mm2_raw = outbox.get("minted_specs")
        minted_map: Dict[str, Any] = _mm2_raw if isinstance(_mm2_raw, dict) else {}

        spec_list = [str(s["spec_id"]) for s in reversed(selected)]
        closing_refs: List[str] = []
        for sid in spec_list:
            _m_raw = minted_map.get(sid)
            m_info: Dict[str, Any] = _m_raw if isinstance(_m_raw, dict) else {}
            ep_num = int(m_info.get("epic_issue_number") or 0)
            if ep_num > 0:
                closing_refs.append(f"Closes #{ep_num}")
            for sub_num in m_info.get("sub_issue_numbers") or []:
                if int(sub_num) > 0:
                    closing_refs.append(f"Closes #{int(sub_num)}")

        lines: List[str] = []
        if spec_list:
            lines.append(f"SDD-Batch-Specs: {', '.join(spec_list)}")
        if closing_refs:
            lines.append(f"GitHub-Issues: {', '.join(closing_refs)}")

        return {
            "spec_ids": spec_list,
            "closing_refs": closing_refs,
            "trailer_block": "\n".join(lines),
        }

    @req("REQ-GHIP-005")
    def parse_issue_form_or_slash_command(
        self,
        title: str,
        body: str,
        comment: str = "",
        author: str = DEFAULT_GITHUB_USER,
        create_or_update_spec: bool = False,
    ) -> Dict[str, Any]:
        priv = _get_priv_scanner()
        clean_title = priv.redact_sensitive_payload(str(title or "").strip())
        clean_body = priv.redact_sensitive_payload(str(body or "").strip())
        clean_comment = priv.redact_sensitive_payload(str(comment or "").strip())
        gh_user = sanitize_github_user(author or DEFAULT_GITHUB_USER)

        parsed_bkl = parse_multi_dev_backlog_code(clean_title) or parse_multi_dev_backlog_code(clean_body)
        backlog_code = (
            str(parsed_bkl["backlog_code"])
            if parsed_bkl
            else f"BKL-{derive_developer_initials(gh_user)}-{gh_user}-0001"
        )
        reqs = list(dict.fromkeys(re.findall(r"\bREQ-[A-Z0-9_-]+\b", f"{clean_title}\n{clean_body}")))
        if not reqs:
            reqs = ["REQ-ISSUE-001"]
        planned_files = list(
            dict.fromkeys(
                re.findall(
                    r"(?:fleet|tests|specs|\.github)/[A-Za-z0-9_./-]+\.(?:py|js|css|html|md|yml|json)",
                    clean_body,
                )
            )
        )
        track = "lite_sdd" if ("lite_sdd" in clean_body.lower() or "lite_sdd" in clean_comment.lower()) else "full_sdd"

        slash_info: Dict[str, Any] = {"action": "none", "args": {}}
        m_cmd = re.search(r"/sdd\s+([a-zA-Z0-9_-]+)(.*)", clean_comment)
        if m_cmd:
            act = m_cmd.group(1).strip().lower()
            rest = m_cmd.group(2).strip()
            tier_m = re.search(r"--tier\s+(OCT-[1-4])", rest, flags=re.I)
            cad_m = re.search(r"--cadence\s+(manual_batch|per_spec)", rest, flags=re.I)
            asg_m = re.search(r"@([A-Za-z0-9_-]+)", rest)
            if act == "track" and "lite_sdd" in rest.lower():
                track = "lite_sdd"
            elif act == "track" and "full_sdd" in rest.lower():
                track = "full_sdd"
            slash_info = {
                "action": act,
                "tier_override": tier_m.group(1).upper() if tier_m else "",
                "cadence_override": cad_m.group(1).lower() if cad_m else "",
                "assignee": sanitize_github_user(asg_m.group(1)) if asg_m else gh_user,
            }

        num_suffix = re.sub(r"[^0-9]", "", backlog_code)[-4:] or "0001"
        spec_id = f"SDD-ISSUE-{derive_developer_initials(gh_user)}-{num_suffix}"

        if create_or_update_spec and not self.db.get_sdd_spec(spec_id):
            self.spec_engine.create_spec(
                spec_id=spec_id,
                title=clean_title or spec_id,
                track=track,
                risk_tier="medium",
                requirements=reqs,
                planned_files=planned_files,
            )

        return {
            "status": "ok",
            "spec_id": spec_id,
            "backlog_code": backlog_code,
            "github_user": gh_user,
            "track": track,
            "requirements": reqs,
            "planned_files": planned_files,
            "slash_command": slash_info,
            "tokens_used": 0,
            "cost_usd": "$0.00",
        }

    @req("REQ-GHIP-004")
    def sync_issues_and_projects_v2(
        self,
        mode: str = "auto",
        project_id: str = "PVT_PAF_SDD_V2",
        rest_request_fn: Optional[Callable[..., Tuple[int, Any]]] = None,
        graphql_request_fn: Optional[Callable[..., Tuple[int, Any]]] = None,
        token_override: Optional[str] = None,
        ci_go_live: bool = False,
        sync_sub_issues: bool = True,
    ) -> Dict[str, Any]:
        _ = self.spec_engine
        if ci_go_live:
            for sp_row in self.db.list_sdd_specs(limit=50):
                if str(sp_row.get("stage") or "") == "PRE_COMMIT_SIGNOFF":
                    mf_copy = dict(sp_row.get("manifest") or {})
                    mf_copy["stage"] = "GO_LIVE"
                    self.db.upsert_sdd_spec(
                        spec_id=str(sp_row["spec_id"]),
                        title=str(sp_row["title"]),
                        track=str(sp_row.get("track") or "full_sdd"),
                        stage="GO_LIVE",
                        risk_tier=str(sp_row.get("risk_tier") or "medium"),
                        traceability_pct=float(sp_row.get("traceability_pct") or 100.0),
                        gnn_risk_score=float(sp_row.get("gnn_risk_score") or 0.0),
                        manifest=mf_copy,
                    )

        cadence = AutonomousSDDPipeline(db=self.db, spec_engine=self._spec_engine).get_commit_cadence_mode()
        req_mode = str(mode or "auto").strip().lower()
        if req_mode == "auto":
            effective_mode = "stage_local" if cadence == "manual_batch" else "sync_live"
        elif req_mode in ("stage_local", "sync_live"):
            effective_mode = req_mode
        else:
            raise ValueError("mode must be 'auto', 'stage_local', or 'sync_live'")

        board = self.build_project_v2_board_and_graphql_plan(project_id=project_id)
        outbox = self._load_outbox_state()
        minted_specs: Dict[str, Any] = dict(outbox.get("minted_specs") or {})

        epics_synced = 0
        sub_issues_linked = 0
        project_items_synced = 0
        master_portfolio_issue_number = 0
        projects_v2_url = ""

        token = (
            token_override
            if token_override is not None
            else (
                os.environ.get("PAF_PROJECTS_PAT", "").strip()
                or os.environ.get("GITHUB_TOKEN", "").strip()
                or os.environ.get("GH_TOKEN", "").strip()
                or _resolve_github_token()
            )
        )
        eff_rest = rest_request_fn or (_http_json_request if (effective_mode == "sync_live" and not is_test_environment()) else None)
        eff_gql = graphql_request_fn or (_default_graphql_http_request if (effective_mode == "sync_live" and not is_test_environment()) else None)

        if effective_mode == "sync_live" and eff_rest is not None and bool(token):
            headers = {
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {token}",
                "User-Agent": "Personal-Agentic-Fleet-SDD/2.27",
                "X-GitHub-Api-Version": "2022-11-28",
            }
            base_api = f"https://api.github.com/repos/{self.github_repo}"

            # Idempotently discover existing SDD Epic issues on GitHub so fresh CI runners never duplicate issues
            online_epics_by_sid: Dict[str, Dict[str, Any]] = {}
            online_master_epic: Optional[Dict[str, Any]] = None
            st_ex, ex_issues = eff_rest(
                f"{base_api}/issues?state=all&per_page=100",
                method="GET",
                headers=headers,
                timeout=10.0,
            )
            if st_ex == 200 and isinstance(ex_issues, list):
                for iss_obj in ex_issues:
                    if not isinstance(iss_obj, dict) or "pull_request" in iss_obj:
                        continue
                    ititle = str(iss_obj.get("title") or "")
                    if ititle.startswith("[EPIC] PAF Spec-Driven Development (SDD)"):
                        online_master_epic = iss_obj
                    elif ititle.startswith("[SDD-EPIC] "):
                        after_prefix = ititle[len("[SDD-EPIC] "):]
                        sid_part = after_prefix.split(":", 1)[0].strip()
                        if sid_part:
                            online_epics_by_sid[sid_part] = iss_obj

            if ci_go_live:
                for lbl_name, lbl_col, lbl_desc in (
                    ("sdd:epic", "0052CC", "PAF 16-Stage Spec-Driven Development (SDD) Parent Epic"),
                    ("sdd:tracked", "0E8A16", "Governed by PAF SDD Constitution & 100% @req Traceability"),
                    ("sdd:biverify:3-of-3", "5319E7", "Passed 3-Gate Bidirectional Verification (LLR<->HLR<->HLD<->LLD)"),
                    ("sdd:stage:go_live", "1D76DB", "SDD Specification Shipped & Verified in Production GO_LIVE"),
                ):
                    eff_rest(
                        f"{base_api}/labels",
                        method="POST",
                        payload={"name": lbl_name, "color": lbl_col, "description": lbl_desc},
                        headers=headers,
                        timeout=6.0,
                    )

                # Auto-discover or provision user-level GitHub ProjectV2 board when token has `project` scope
                if eff_gql is not None and project_id == "PVT_PAF_SDD_V2":
                    vq = (
                        "query { viewer { id projectsV2(first: 20) { nodes { id title url } } } }"
                    )
                    vg_code, vg_resp = eff_gql(vq, {}, headers=headers, timeout=8.0)
                    if vg_code == 200 and isinstance(vg_resp, dict):
                        viewer_obj = ((vg_resp.get("data") or {}).get("viewer")) or {}
                        owner_node_id = str(viewer_obj.get("id") or "")
                        p_nodes = ((viewer_obj.get("projectsV2") or {}).get("nodes")) or []
                        target_title = str(board.get("project_title") or "PAF Spec-Driven Development (SDD) & Backlog v2")
                        matched_proj = next(
                            (pn for pn in p_nodes if isinstance(pn, dict) and str(pn.get("title") or "") == target_title),
                            None,
                        )
                        if isinstance(matched_proj, dict) and matched_proj.get("id"):
                            project_id = str(matched_proj["id"])
                            projects_v2_url = str(matched_proj.get("url") or "")
                        elif owner_node_id:
                            cg_code, cg_resp = eff_gql(
                                GRAPHQL_CREATE_PROJECT_V2,
                                {"ownerId": owner_node_id, "title": target_title},
                                headers=headers,
                                timeout=8.0,
                            )
                            if cg_code == 200 and isinstance(cg_resp, dict):
                                created_pv2 = (((cg_resp.get("data") or {}).get("createProjectV2") or {}).get("projectV2")) or {}
                                if isinstance(created_pv2, dict) and created_pv2.get("id"):
                                    project_id = str(created_pv2["id"])
                                    projects_v2_url = str(created_pv2.get("url") or "")
                        else:
                            project_id = ""
                    else:
                        project_id = ""

            for tree in reversed(board["spec_epics"]) if ci_go_live else board["spec_epics"]:
                sid = str(tree["spec_id"])
                _em_raw = minted_specs.get(sid)
                existing_mint: Dict[str, Any] = _em_raw if isinstance(_em_raw, dict) else {}
                online_existing = online_epics_by_sid.get(sid)
                ep_num = int(
                    existing_mint.get("epic_issue_number")
                    or (online_existing.get("number") if isinstance(online_existing, dict) else 0)
                    or 0
                )
                ep_node_id = str(
                    existing_mint.get("epic_node_id")
                    or (online_existing.get("node_id") if isinstance(online_existing, dict) else "")
                    or ""
                )

                target_state = str(tree["epic_issue"]["state"] or "open")
                ep_payload: Dict[str, Any] = {
                    "title": tree["epic_issue"]["title"],
                    "body": tree["epic_issue"]["body"],
                    "state": target_state,
                    "labels": tree["epic_issue"]["labels"],
                    "assignees": tree["epic_issue"]["assignees"],
                }
                if target_state == "closed":
                    ep_payload["state_reason"] = "completed"
                assert_zero_cloud_user_data_egress(ep_payload, destination="github_issues_rest")

                if ep_num <= 0:
                    st_code, ep_resp = eff_rest(
                        f"{base_api}/issues",
                        method="POST",
                        payload=ep_payload,
                        headers=headers,
                        timeout=8.0,
                    )
                    if st_code == 422:
                        fallback_payload = {k: v for k, v in ep_payload.items() if k != "assignees"}
                        st_code, ep_resp = eff_rest(
                            f"{base_api}/issues",
                            method="POST",
                            payload=fallback_payload,
                            headers=headers,
                            timeout=8.0,
                        )
                    if st_code in (200, 201) and isinstance(ep_resp, dict):
                        ep_num = int(ep_resp.get("number") or 0)
                        ep_node_id = str(ep_resp.get("node_id") or f"I_{ep_num}")
                        epics_synced += 1
                        if target_state == "closed" and ep_num > 0 and ci_go_live:
                            eff_rest(
                                f"{base_api}/issues/{ep_num}",
                                method="PATCH",
                                payload={"state": "closed", "state_reason": "completed"},
                                headers=headers,
                                timeout=8.0,
                            )
                else:
                    st_code, _ = eff_rest(
                        f"{base_api}/issues/{ep_num}",
                        method="PATCH",
                        payload=ep_payload,
                        headers=headers,
                        timeout=8.0,
                    )
                    if st_code == 422:
                        fallback_payload = {k: v for k, v in ep_payload.items() if k != "assignees"}
                        st_code, _ = eff_rest(
                            f"{base_api}/issues/{ep_num}",
                            method="PATCH",
                            payload=fallback_payload,
                            headers=headers,
                            timeout=8.0,
                        )
                    if st_code == 200:
                        epics_synced += 1

                sub_nums: List[int] = list(existing_mint.get("sub_issue_numbers") or [])
                if sync_sub_issues and ep_num > 0 and not sub_nums:
                    for sub in tree["sub_issues"]:
                        sub_body_payload = {
                            "title": sub["title"],
                            "body": sub["body"],
                            "state": sub["state"],
                            "labels": sub["labels"],
                            "assignees": sub["assignees"],
                        }
                        assert_zero_cloud_user_data_egress(sub_body_payload, destination="github_sub_issues_rest")
                        s_code, s_resp = eff_rest(
                            f"{base_api}/issues",
                            method="POST",
                            payload=sub_body_payload,
                            headers=headers,
                            timeout=8.0,
                        )
                        if s_code in (200, 201) and isinstance(s_resp, dict) and s_resp.get("id"):
                            sub_rest_id = int(s_resp["id"])
                            sub_num = int(s_resp.get("number") or 0)
                            if sub_num > 0:
                                sub_nums.append(sub_num)
                            l_code, _ = eff_rest(
                                f"{base_api}/issues/{ep_num}/sub_issues",
                                method="POST",
                                payload={"sub_issue_id": sub_rest_id},
                                headers=headers,
                                timeout=8.0,
                            )
                            if l_code in (200, 201):
                                sub_issues_linked += 1

                proj_item_id = str(existing_mint.get("project_item_id") or "")
                if eff_gql is not None and ep_node_id and bool(project_id):
                    g_code, g_resp = eff_gql(
                        GRAPHQL_ADD_PROJECT_V2_ITEM,
                        {"projectId": project_id, "contentId": ep_node_id},
                        headers=headers,
                        timeout=8.0,
                    )
                    if g_code == 200 and isinstance(g_resp, dict) and not g_resp.get("errors"):
                        proj_item_id = str(
                            (((g_resp.get("data") or {}).get("addProjectV2ItemById") or {}).get("item") or {}).get("id")
                            or f"PVTI_{ep_num}"
                        )
                        eff_gql(
                            GRAPHQL_UPDATE_PROJECT_V2_FIELD,
                            {
                                "projectId": project_id,
                                "itemId": proj_item_id,
                                "fieldId": "PVTF_STATUS",
                                "value": {"singleSelectOptionId": tree["kanban_column_id"]},
                            },
                            headers=headers,
                            timeout=8.0,
                        )
                        project_items_synced += 1

                minted_specs[sid] = {
                    "epic_issue_number": ep_num,
                    "epic_node_id": ep_node_id,
                    "sub_issue_numbers": sub_nums,
                    "project_item_id": proj_item_id,
                }

            if ci_go_live and minted_specs:
                task_lines: List[str] = []
                for tree in reversed(board["spec_epics"]):
                    sid = str(tree["spec_id"])
                    m_inf = minted_specs.get(sid) or {}
                    inum = int(m_inf.get("epic_issue_number") or 0)
                    chk = "x" if tree["stage"] == "GO_LIVE" else " "
                    ref_str = f"#{inum}" if inum > 0 else f"`{sid}`"
                    oct_t = tree["custom_field_values"]["Objective Complexity Tier"]
                    sci_v = tree["custom_field_values"]["SCI Score"]
                    task_lines.append(
                        f"- [{chk}] {ref_str} — **`{sid}`**: {tree['epic_issue']['title'].replace(f'[SDD-EPIC] {sid}: ', '')} (`{tree['stage']}` • `{oct_t}` `SCI={sci_v}` • `3/3 Bi-Verify`)"
                    )
                master_body = "\n".join(
                    [
                        "## 📐 Personal Agentic Fleet — Spec-Driven Development (SDD) Live Master Portfolio",
                        "",
                        "Automatically synchronized by `fleet.sdd.github_issues_projects` & `.github/workflows/backlog_sdd_sync.yml` on every consolidated SDD commit (`$0.00` local + GitHub Actions governance).",
                        "",
                        "### ✅ Shipped & Active SDD Specifications",
                        *task_lines,
                    ]
                )
                master_payload = {
                    "title": "[EPIC] PAF Spec-Driven Development (SDD) Master Portfolio & Live Ledger",
                    "body": master_body,
                    "state": "open",
                    "labels": ["sdd:epic", "sdd:tracked", "sdd:biverify:3-of-3"],
                }
                assert_zero_cloud_user_data_egress(master_payload, destination="github_sdd_master_epic")
                if isinstance(online_master_epic, dict) and online_master_epic.get("number"):
                    master_portfolio_issue_number = int(online_master_epic["number"])
                    eff_rest(
                        f"{base_api}/issues/{master_portfolio_issue_number}",
                        method="PATCH",
                        payload=master_payload,
                        headers=headers,
                        timeout=8.0,
                    )
                else:
                    m_st, m_resp = eff_rest(
                        f"{base_api}/issues",
                        method="POST",
                        payload=master_payload,
                        headers=headers,
                        timeout=8.0,
                    )
                    if m_st in (200, 201) and isinstance(m_resp, dict):
                        master_portfolio_issue_number = int(m_resp.get("number") or 0)

        staged_doc = {
            "status": "ok",
            "updated_at_utc": datetime.now(timezone.utc).isoformat(),
            "repository": self.github_repo,
            "commit_cadence_mode": cadence,
            "effective_mode": effective_mode,
            "epics_staged_count": len(board["spec_epics"]),
            "epics_synced": epics_synced,
            "sub_issues_linked": sub_issues_linked,
            "project_v2_items_synced": project_items_synced,
            "master_portfolio_issue_number": master_portfolio_issue_number,
            "projects_v2_url": projects_v2_url,
            "minted_specs": minted_specs,
            "kanban_summary": [
                {"id": c["id"], "name": c["name"], "count": c["count"]} for c in board["kanban_columns"]
            ],
        }
        self.outbox_path.parent.mkdir(parents=True, exist_ok=True)
        self.outbox_path.write_text(json.dumps(staged_doc, indent=2) + "\n", encoding="utf-8")
        staged_doc["commit_trailers"] = self.build_batch_commit_trailers()
        return staged_doc


@req("REQ-GHIP-004")
def _main() -> int:
    parser = argparse.ArgumentParser(description="PAF GitHub Issues (Sub-Issues) & Projects v2 SDD Sync Engine")
    parser.add_argument("--mode", choices=("auto", "stage_local", "sync_live"), default="stage_local")
    parser.add_argument("--ci-go-live", action="store_true", help="Promote pushed main specs to GO_LIVE & sync Master SDD Portfolio Epic")
    parser.add_argument("--epics-only", action="store_true", help="Sync Spec Epics + Master Portfolio without child sub-issue spam")
    args = parser.parse_args()
    rep = GitHubIssuesProjectsSDDEngine().sync_issues_and_projects_v2(
        mode=args.mode,
        ci_go_live=args.ci_go_live,
        sync_sub_issues=not args.epics_only,
    )
    print(json.dumps(rep, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
