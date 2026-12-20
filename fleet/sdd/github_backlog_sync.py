"""
Bidirectional Full-Backlog <-> GitHub Backlog Management & SDD Lifecycle Bridge (`SDD-GH-BACKLOG-005`).

Synchronizes 100% of PAF's `feature_backlog` (excluding private `Unapproved` email proposals)
with GitHub Backlog Management:
  1. Multi-Developer GitHub-Attributed Backlog IDs (`BKL-<INITIALS>-<GITHUB_USER>-<NNNN>`)
  2. GitHub Issues, Assignees (`assignees: [github_user]`), Labels (`status:*`, `priority:*`, `category:*`, `sdd:tracked`)
  3. GitHub Milestones (`target_version` <-> GitHub Milestone)
  4. GitHub Projects v2 GraphQL & Canonical Master Backlog Manifest (`.github/projects/paf-master-backlog.json`)
  5. 1-Click Backlog Item <-> SDD Spec Promotion & Stage Synchronization (`SDD-BKL-<INITIALS>-<NNNN>`)

Traces to: `REQ-GHB-001`, `REQ-GHB-002`, `REQ-GHB-003`.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from typing import Any, Callable, Dict, List, Optional, Tuple

from fleet.config import BASE_DIR
from fleet.core.crypto_vault import assert_zero_cloud_user_data_egress
from fleet.core.database import FleetDatabase, is_test_environment
from fleet.core.db.backlog import (
    DEFAULT_GITHUB_USER,
    derive_developer_initials,
    format_multi_dev_backlog_code,
    parse_multi_dev_backlog_code,
    sanitize_github_user,
)
from fleet.sdd import req
from fleet.sdd.spec_engine import SpecEngine
from fleet.tools.github_pipeline_sentinel import (
    DEFAULT_GITHUB_REPO,
    _http_json_request,
    _resolve_github_token,
)

PROJECT_ROOT = BASE_DIR.parent
MASTER_BACKLOG_MANIFEST_PATH = PROJECT_ROOT / ".github" / "projects" / "paf-master-backlog.json"

_BKL_TAG_PREFIX_RE = re.compile(r"^\s*\[BKL-[^\]]+\]\s*", re.IGNORECASE)

STATUS_TO_LABEL: Dict[str, str] = {
    "Idea": "status:idea",
    "Planned": "status:planned",
    "In Progress": "status:in-progress",
    "Completed": "status:completed",
    "Deferred": "status:deferred",
}

LABEL_TO_STATUS: Dict[str, str] = {v: k for k, v in STATUS_TO_LABEL.items()}

SDD_STAGE_TO_BACKLOG_STATUS: Dict[str, str] = {
    "DEEP_RESEARCH": "Planned",
    "DRAFT_HLR": "Planned",
    "APPROVED_HLR": "Planned",
    "DRAFT_LLR": "Planned",
    "APPROVED_LLR": "Planned",
    "DRAFT_DESIGN": "Planned",
    "FROZEN_DESIGN": "Planned",
    "DRAFT_MICRO_SPEC": "Planned",
    "TDD_RED": "In Progress",
    "CODING_GREEN": "In Progress",
    "VERIFIED": "In Progress",
    "PRE_COMMIT_SIGNOFF": "In Progress",
    "GIT_COMMITTED": "In Progress",
    "GITHUB_PUSHED": "In Progress",
    "GITHUB_CI_GREEN": "In Progress",
    "GITHUB_ISSUES_CLEAR": "In Progress",
    "GO_LIVE": "Completed",
}


def _strip_backlog_tag_from_title(raw_title: str) -> str:
    return _BKL_TAG_PREFIX_RE.sub("", str(raw_title or "").strip()).strip()


def _normalize_title_key(raw_title: str) -> str:
    return re.sub(r"\s+", " ", _strip_backlog_tag_from_title(raw_title)).strip().lower()


def _is_private_personal_backlog_row(item: Dict[str, Any]) -> bool:
    """
    Identifies private user-local inbox/attachment proposals (e.g. `[Email Track]`, `[Email New Agent]`,
    `Unapproved` proposals, or `Discovered from email ...`) that must stay strictly inside local SQLite
    and NEVER be exported to public `.github/` manifests or pushed to public GitHub Issues.
    """
    st = str(item.get("status") or "").strip()
    if st == "Unapproved":
        return True
    title_low = _strip_backlog_tag_from_title(str(item.get("title") or "")).lower()
    desc_low = str(item.get("description") or "").strip().lower()
    if title_low.startswith(("[email ", "[gmail ", "[inbox ", "[personal ")):
        return True
    if desc_low.startswith(("discovered from ", "proposed basis email ", "auto-proposed from email")):
        return True
    return False


class GitHubBacklogSyncEngine:
    """Bidirectional synchronizer connecting PAF's entire `feature_backlog` with GitHub Issues, Milestones, Assignees & SDD."""

    def __init__(
        self,
        db: Optional[FleetDatabase] = None,
        spec_engine: Optional[SpecEngine] = None,
        github_repo: str = DEFAULT_GITHUB_REPO,
        manifest_path: Optional[Path] = None,
    ) -> None:
        self.db = db or FleetDatabase()
        self.spec_engine = spec_engine or SpecEngine(db=self.db)
        self.github_repo = github_repo
        from fleet.core.database import is_test_environment
        from fleet.config import DATA_DIR

        if manifest_path is not None:
            self.manifest_path = manifest_path
        elif is_test_environment():
            self.manifest_path = DATA_DIR / "test_user" / "paf-master-backlog.json"
        else:
            self.manifest_path = MASTER_BACKLOG_MANIFEST_PATH

    @req("REQ-GHB-003")
    def promote_backlog_item_to_sdd_spec(
        self,
        backlog_id: int,
        github_user: Optional[str] = None,
        developer_initials: str = "",
        track: str = "full_sdd",
    ) -> Dict[str, Any]:
        """Promotes a backlog item into an SDD Spec (`SDD-BKL-<INITIALS>-<NNNN>`) and links them bidirectionally."""
        item = self.db.get_feature_backlog_item(int(backlog_id))
        if not item:
            raise ValueError(f"Backlog item #{backlog_id} not found")

        gh_u = sanitize_github_user(github_user or item.get("github_user") or DEFAULT_GITHUB_USER)
        ini = (
            re.sub(r"[^A-Z0-9]", "", str(developer_initials or item.get("developer_initials") or "").upper())[:4]
            or derive_developer_initials(gh_u)
        )
        bkl_code = format_multi_dev_backlog_code(int(backlog_id), gh_u, ini)
        existing_spec_id = str(item.get("sdd_spec_id") or "").strip()
        spec_id = existing_spec_id or f"SDD-BKL-{ini}-{int(backlog_id):04d}"
        req_id = f"REQ-BKL-{int(backlog_id):04d}"

        existing_sp = self.db.get_sdd_spec(spec_id)
        if not existing_sp:
            created = self.spec_engine.create_spec(
                spec_id=spec_id,
                title=f"[{bkl_code}] {item['title']}",
                track=track if track in ("full_sdd", "lite_sdd") else "full_sdd",
                risk_tier="high" if str(item.get("priority")) == "P1" else "medium",
                requirements=[req_id],
                planned_files=[],
            )
        else:
            created = existing_sp

        # Enrich manifest on disk with multi-developer backlog linkage
        spec_dir = self.spec_engine.specs_root / spec_id
        spec_dir.mkdir(parents=True, exist_ok=True)
        mf_path = spec_dir / "manifest.json"
        mf_data: Dict[str, Any] = {}
        if mf_path.is_file():
            try:
                loaded = json.loads(mf_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    mf_data = loaded
            except Exception:
                mf_data = {}
        mf_data.update(
            {
                "spec_id": spec_id,
                "title": f"[{bkl_code}] {item['title']}",
                "backlog_id": int(backlog_id),
                "backlog_code": bkl_code,
                "github_user": gh_u,
                "developer_initials": ini,
                "target_version": str(item.get("target_version") or "v2.26.0"),
            }
        )
        mf_path.write_text(json.dumps(mf_data, indent=2) + "\n", encoding="utf-8")

        hlr_doc = spec_dir / "01_HLR_LLR_HLD_LLD.md"
        if not hlr_doc.is_file():
            hlr_doc.write_text(
                f"# SDD Specification — `{spec_id}`\n"
                f"- **Backlog ID**: `{bkl_code}`\n"
                f"- **Developer / GitHub Assignee**: `@{gh_u}` (`{ini}`)\n"
                f"- **Category / Priority / Milestone**: `{item.get('category')}` / `{item.get('priority')}` / `{item.get('target_version')}`\n"
                f"- **Requirement ID**: `{req_id}`\n\n"
                f"## Scope & Acceptance Criteria\n{item.get('description') or item['title']}\n",
                encoding="utf-8",
            )

        next_status = str(item.get("status") or "Planned")
        if next_status in ("Idea", "Unapproved"):
            next_status = "Planned"
        self.db.update_feature_backlog_item(
            int(backlog_id),
            github_user=gh_u,
            developer_initials=ini,
            backlog_code=bkl_code,
            sdd_spec_id=spec_id,
            status=next_status,
        )
        return {
            "status": "ok",
            "backlog_id": int(backlog_id),
            "backlog_code": bkl_code,
            "github_user": gh_u,
            "developer_initials": ini,
            "spec_id": spec_id,
            "spec_stage": str(created.get("stage") or "DEEP_RESEARCH"),
            "backlog_status": next_status,
        }

    @req("REQ-GHB-003")
    def sync_sdd_stage_to_backlog(self, spec_id: str) -> Optional[Dict[str, Any]]:
        """Propagates an SDD Spec's current stage back to its linked backlog item status."""
        sp = self.db.get_sdd_spec(spec_id)
        if not sp:
            return None
        mapped_status = SDD_STAGE_TO_BACKLOG_STATUS.get(str(sp.get("stage") or ""), "Planned")
        items = self.db.list_feature_backlog_items()
        for it in items:
            if str(it.get("sdd_spec_id") or "") == spec_id:
                self.db.update_feature_backlog_item(int(it["id"]), status=mapped_status)
                return self.db.get_feature_backlog_item(int(it["id"]))
        return None

    @req("REQ-GHB-002")
    def export_public_master_backlog_manifest(self) -> Dict[str, Any]:
        """
        Exports all public-safe `feature_backlog` items (strictly excluding `Unapproved` private email proposals)
        with Multi-Developer Backlog IDs & SDD linkages to `.github/projects/paf-master-backlog.json`.
        """
        all_items = self.db.list_feature_backlog_items()
        public_items: List[Dict[str, Any]] = []
        milestones_set: Dict[str, Dict[str, Any]] = {}
        dev_rollup: Dict[str, Dict[str, Any]] = {}

        for it in all_items:
            st = str(it.get("status") or "Idea")
            if _is_private_personal_backlog_row(it):
                # Never export private local email/attachment proposals or personal inbox tracks to public Git files!
                continue

            gh_u = sanitize_github_user(it.get("github_user") or DEFAULT_GITHUB_USER)
            ini = str(it.get("developer_initials") or "").strip().upper() or derive_developer_initials(gh_u)
            bcode = str(it.get("backlog_code") or format_multi_dev_backlog_code(int(it["id"]), gh_u, ini))
            ver = str(it.get("target_version") or "Backlog")

            from fleet.sdd.compliance_and_testing import PIICIPHIScanner
            priv_scanner = PIICIPHIScanner()
            safe_title = priv_scanner.redact_sensitive_payload(str(it.get("title") or ""))
            safe_desc = priv_scanner.redact_sensitive_payload(str(it.get("description") or ""))

            entry = {
                "backlog_code": bcode,
                "local_id": int(it["id"]),
                "title": safe_title,
                "description": safe_desc,
                "category": str(it.get("category") or "Core"),
                "priority": str(it.get("priority") or "P2"),
                "status": st,
                "target_version": ver,
                "github_user": gh_u,
                "developer_initials": ini,
                "github_issue_number": int(it.get("github_issue_number") or 0),
                "github_issue_url": str(it.get("github_issue_url") or ""),
                "sdd_spec_id": str(it.get("sdd_spec_id") or ""),
            }
            assert_zero_cloud_user_data_egress(entry, destination="github_master_backlog_manifest")
            public_items.append(entry)

            ms = milestones_set.setdefault(
                ver,
                {"milestone": ver, "total": 0, "completed": 0, "in_progress": 0, "planned": 0},
            )
            ms["total"] += 1
            if st == "Completed":
                ms["completed"] += 1
            elif st == "In Progress":
                ms["in_progress"] += 1
            else:
                ms["planned"] += 1

            dv = dev_rollup.setdefault(
                gh_u,
                {
                    "github_user": gh_u,
                    "developer_initials": ini,
                    "total": 0,
                    "in_progress": 0,
                    "planned": 0,
                    "completed": 0,
                },
            )
            dv["total"] += 1
            if st == "In Progress":
                dv["in_progress"] += 1
            elif st == "Completed":
                dv["completed"] += 1
            else:
                dv["planned"] += 1

        # Deterministic sort by local_id ascending for clean Git diffs across developers
        public_items.sort(key=lambda x: int(x["local_id"]))
        manifest: Dict[str, Any] = {
            "schema_version": "2.0.0",
            "project_id": "paf-master-backlog",
            "title": "Personal Agentic Fleet — Master Multi-Developer SDD Backlog",
            "repository": self.github_repo,
            "backlog_id_convention": "BKL-<INITIALS>-<GITHUB_USER>-<NNNN>",
            "total_public_items": len(public_items),
            "developers": sorted(dev_rollup.values(), key=lambda d: str(d["github_user"])),
            "milestones": sorted(milestones_set.values(), key=lambda m: str(m["milestone"])),
            "items": public_items,
        }
        self.manifest_path.parent.mkdir(parents=True, exist_ok=True)
        self.manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        return manifest

    def _format_github_issue_payload(
        self,
        item: Dict[str, Any],
        milestone_number: Optional[int] = None,
    ) -> Dict[str, Any]:
        gh_u = sanitize_github_user(item.get("github_user") or DEFAULT_GITHUB_USER)
        ini = str(item.get("developer_initials") or "").strip().upper() or derive_developer_initials(gh_u)
        bcode = str(item.get("backlog_code") or format_multi_dev_backlog_code(int(item["id"]), gh_u, ini))
        clean_title = _strip_backlog_tag_from_title(str(item.get("title") or ""))
        st = str(item.get("status") or "Planned")
        prio = str(item.get("priority") or "P2").upper()
        cat = str(item.get("category") or "Core")
        sdd_id = str(item.get("sdd_spec_id") or "")

        labels = [
            "backlog",
            "sdd:tracked",
            STATUS_TO_LABEL.get(st, "status:planned"),
            f"priority:{prio}",
            f"category:{cat}",
            f"dev:{gh_u}",
        ]
        body_lines = [
            f"### 🆔 Multi-Developer Backlog Item: `{bcode}`",
            f"- **Developer / GitHub Assignee**: @{gh_u} (`{ini}`)",
            f"- **Status**: `{st}` | **Priority**: `{prio}` | **Category**: `{cat}`",
            f"- **Target Release Milestone**: `{item.get('target_version') or 'Backlog'}`",
            f"- **Linked SDD Spec**: `{sdd_id or 'Pending Promotion (Promote in AFCC Backlog)'}`",
            "",
            "### 📋 Scope & Description",
            str(item.get("description") or clean_title),
            "",
            "---",
            "*Managed bidirectionally by Personal Agentic Fleet SDD & GitHub Backlog Sync (`SDD-GH-BACKLOG-005`).*",
        ]
        payload: Dict[str, Any] = {
            "title": f"[{bcode}] {clean_title}",
            "body": "\n".join(body_lines),
            "state": "closed" if st == "Completed" else "open",
            "labels": labels,
            "assignees": [gh_u],
        }
        if milestone_number is not None and milestone_number > 0:
            payload["milestone"] = int(milestone_number)
        assert_zero_cloud_user_data_egress(payload, destination=f"https://api.github.com/repos/{self.github_repo}/issues")
        return payload

    @req("REQ-GHB-002")
    def sync_entire_backlog(
        self,
        mode: str = "bidirectional",
        max_push_batch: int = 25,
        live_network: bool = True,
        request_fn: Optional[Callable[..., Tuple[int, Any]]] = None,
        token_override: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Bidirectionally synchronizes PAF's entire `feature_backlog` with GitHub Issues, Milestones,
        Labels, Assignees, and `.github/projects/paf-master-backlog.json`.

        Modes:
          - `manifest_only`: Writes `.github/projects/paf-master-backlog.json` locally (0 network calls).
          - `pull_and_manifest`: Pulls public GitHub Issues & Assignees into SQLite + updates manifest.
          - `bidirectional`: Pulls remote GitHub Issues + pushes/updates local backlog items to GitHub Issues/Milestones.
        """
        now_iso = datetime.now(timezone.utc).isoformat()
        eff_req = request_fn or (_http_json_request if (live_network and not is_test_environment()) else None)
        token = token_override if token_override is not None else _resolve_github_token()

        imported_from_gh = 0
        updated_from_gh = 0
        pushed_to_gh = 0
        patched_on_gh = 0
        skipped_unapproved = 0

        existing_items = self.db.list_feature_backlog_items()
        by_issue_num: Dict[int, Dict[str, Any]] = {}
        by_bkl_code: Dict[str, Dict[str, Any]] = {}
        by_norm_title: Dict[str, Dict[str, Any]] = {}

        for it in existing_items:
            inum = int(it.get("github_issue_number") or 0)
            if inum > 0:
                by_issue_num[inum] = it
            bcode = str(it.get("backlog_code") or "").strip()
            if bcode:
                by_bkl_code[bcode.upper()] = it
            nt = _normalize_title_key(str(it.get("title") or ""))
            if nt:
                by_norm_title[nt] = it

        gh_headers: Dict[str, str] = {"Accept": "application/vnd.github+json"}
        if token:
            gh_headers["Authorization"] = f"Bearer {token}"

        remote_milestones: Dict[str, int] = {}
        if eff_req is not None and mode in ("pull_and_manifest", "bidirectional"):
            # 1. Fetch remote GitHub Milestones
            try:
                mst_st, mst_data = eff_req(
                    f"https://api.github.com/repos/{self.github_repo}/milestones?state=all&per_page=100",
                    method="GET",
                    headers=gh_headers,
                    timeout=8.0,
                )
                if mst_st == 200 and isinstance(mst_data, list):
                    for m_obj in mst_data:
                        if isinstance(m_obj, dict) and m_obj.get("title") and m_obj.get("number"):
                            remote_milestones[str(m_obj["title"]).strip()] = int(m_obj["number"])
            except Exception:
                pass

            # 2. Pull remote GitHub Issues (skipping PR objects) into PAF `feature_backlog`
            try:
                ist, idata = eff_req(
                    f"https://api.github.com/repos/{self.github_repo}/issues?state=all&per_page=100",
                    method="GET",
                    headers=gh_headers,
                    timeout=8.0,
                )
                if ist == 200 and isinstance(idata, list):
                    for r_iss in idata:
                        if not isinstance(r_iss, dict) or "pull_request" in r_iss:
                            continue
                        inum = int(r_iss.get("number") or 0)
                        if inum <= 0:
                            continue
                        raw_title = str(r_iss.get("title") or "").strip()
                        clean_title = _strip_backlog_tag_from_title(raw_title)
                        parsed_tag = parse_multi_dev_backlog_code(raw_title)

                        assignee_obj = r_iss.get("assignee")
                        user_obj = r_iss.get("user")
                        gh_login = ""
                        if isinstance(assignee_obj, dict) and assignee_obj.get("login"):
                            gh_login = str(assignee_obj["login"])
                        elif parsed_tag and parsed_tag.get("github_user"):
                            gh_login = str(parsed_tag["github_user"])
                        elif isinstance(user_obj, dict) and user_obj.get("login"):
                            gh_login = str(user_obj["login"])
                        gh_u = sanitize_github_user(gh_login or DEFAULT_GITHUB_USER)
                        ini = (
                            str(parsed_tag["developer_initials"])
                            if (parsed_tag and parsed_tag.get("developer_initials"))
                            else derive_developer_initials(gh_u)
                        )

                        raw_labels = r_iss.get("labels")
                        lbl_names: List[str] = []
                        if isinstance(raw_labels, list):
                            lbl_names = [
                                str(lb.get("name") or "")
                                for lb in raw_labels
                                if isinstance(lb, dict) and lb.get("name")
                            ]

                        mapped_prio = "P2"
                        mapped_cat = "Core"
                        mapped_status = "Completed" if str(r_iss.get("state")) == "closed" else "Planned"
                        for lb in lbl_names:
                            l_low = lb.lower()
                            if l_low in LABEL_TO_STATUS and mapped_status != "Completed":
                                mapped_status = LABEL_TO_STATUS[l_low]
                            elif l_low.startswith("priority:p") and len(lb) >= 11:
                                mapped_prio = lb.split(":", 1)[1].strip().upper()
                            elif l_low.startswith("category:"):
                                mapped_cat = lb.split(":", 1)[1].strip()
                            elif l_low in ("bug", "security", "p1", "high-priority"):
                                mapped_prio = "P1"

                        ms_obj = r_iss.get("milestone")
                        ms_title = (
                            str(ms_obj["title"])
                            if (isinstance(ms_obj, dict) and ms_obj.get("title"))
                            else "v2.26.0"
                        )
                        html_url = str(r_iss.get("html_url") or "")

                        matched = (
                            by_issue_num.get(inum)
                            or (
                                by_bkl_code.get(str(parsed_tag["backlog_code"]).upper())
                                if parsed_tag
                                else None
                            )
                            or by_norm_title.get(_normalize_title_key(clean_title))
                        )
                        if matched:
                            self.db.update_feature_backlog_item(
                                int(matched["id"]),
                                github_user=gh_u,
                                developer_initials=ini,
                                github_issue_number=inum,
                                github_issue_url=html_url,
                                github_milestone=ms_title,
                                github_sync_state="synced",
                                last_github_sync_at=now_iso,
                            )
                            updated_from_gh += 1
                        else:
                            new_id = self.db.add_feature_backlog_item(
                                title=clean_title,
                                description=str(r_iss.get("body") or "")[:1200],
                                category=mapped_cat,
                                priority=mapped_prio if mapped_prio in ("P1", "P2", "P3") else "P2",
                                status=mapped_status,
                                target_version=ms_title,
                                github_user=gh_u,
                                developer_initials=ini,
                                github_issue_number=inum,
                                github_issue_url=html_url,
                                github_milestone=ms_title,
                                github_sync_state="imported_from_github",
                            )
                            if new_id > 0:
                                self.db.update_feature_backlog_item(
                                    new_id,
                                    last_github_sync_at=now_iso,
                                )
                                imported_from_gh += 1
            except Exception:
                pass

            # 3. Push / Update Local Backlog Items -> GitHub Issues (when write token or mock request_fn provided)
            if mode == "bidirectional" and bool(token):
                refreshed = self.db.list_feature_backlog_items()
                pushed_in_run = 0
                for loc in refreshed:
                    if _is_private_personal_backlog_row(loc):
                        skipped_unapproved += 1
                        continue
                    if pushed_in_run >= max_push_batch:
                        break

                    ver_title = str(loc.get("target_version") or "").strip()
                    ms_num: Optional[int] = None
                    if ver_title and ver_title.lower() != "backlog":
                        ms_num = remote_milestones.get(ver_title)
                        if ms_num is None:
                            try:
                                cst, cdata = eff_req(
                                    f"https://api.github.com/repos/{self.github_repo}/milestones",
                                    method="POST",
                                    payload={"title": ver_title, "state": "open"},
                                    headers=gh_headers,
                                    timeout=8.0,
                                )
                                if cst in (200, 201) and isinstance(cdata, dict) and cdata.get("number"):
                                    ms_num = int(cdata["number"])
                                    remote_milestones[ver_title] = ms_num
                            except Exception:
                                ms_num = None

                    issue_payload = self._format_github_issue_payload(loc, milestone_number=ms_num)
                    cur_inum = int(loc.get("github_issue_number") or 0)
                    if cur_inum <= 0:
                        try:
                            pst, pdata = eff_req(
                                f"https://api.github.com/repos/{self.github_repo}/issues",
                                method="POST",
                                payload=issue_payload,
                                headers=gh_headers,
                                timeout=8.0,
                            )
                            if pst in (200, 201) and isinstance(pdata, dict) and pdata.get("number"):
                                minted_num = int(pdata["number"])
                                minted_url = str(pdata.get("html_url") or "")
                                self.db.update_feature_backlog_item(
                                    int(loc["id"]),
                                    github_issue_number=minted_num,
                                    github_issue_url=minted_url,
                                    github_milestone=ver_title,
                                    github_sync_state="synced",
                                    last_github_sync_at=now_iso,
                                )
                                pushed_to_gh += 1
                                pushed_in_run += 1
                        except Exception:
                            pass
                    elif str(loc.get("github_sync_state") or "") == "pending_push":
                        try:
                            ust, udata = eff_req(
                                f"https://api.github.com/repos/{self.github_repo}/issues/{cur_inum}",
                                method="PATCH",
                                payload=issue_payload,
                                headers=gh_headers,
                                timeout=8.0,
                            )
                            if ust == 200 and isinstance(udata, dict):
                                self.db.update_feature_backlog_item(
                                    int(loc["id"]),
                                    github_sync_state="synced",
                                    last_github_sync_at=now_iso,
                                )
                                patched_on_gh += 1
                                pushed_in_run += 1
                        except Exception:
                            pass
            else:
                skipped_unapproved = sum(
                    1 for loc in existing_items if _is_private_personal_backlog_row(loc)
                )

        manifest = self.export_public_master_backlog_manifest()
        stats = self.db.get_feature_backlog_stats()
        return {
            "status": "ok",
            "timestamp": now_iso,
            "repository": self.github_repo,
            "mode": mode,
            "token_configured": bool(token),
            "manifest_path": str(self.manifest_path.relative_to(PROJECT_ROOT)).replace("\\", "/")
            if self.manifest_path.is_relative_to(PROJECT_ROOT)
            else str(self.manifest_path),
            "total_public_manifest_items": manifest["total_public_items"],
            "imported_from_github": imported_from_gh,
            "updated_from_github": updated_from_gh,
            "pushed_to_github": pushed_to_gh,
            "patched_on_github": patched_on_gh,
            "skipped_private_unapproved": skipped_unapproved,
            "stats": stats,
        }


def _main() -> int:
    parser = argparse.ArgumentParser(description="PAF Multi-Developer GitHub Backlog & SDD Sync Engine")
    parser.add_argument(
        "--mode",
        choices=("manifest_only", "pull_and_manifest", "bidirectional"),
        default="pull_and_manifest",
    )
    args = parser.parse_args()
    rep = GitHubBacklogSyncEngine().sync_entire_backlog(mode=args.mode)
    print(json.dumps(rep, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
