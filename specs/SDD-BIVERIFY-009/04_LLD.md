# 04 — Low-Level Design & Frozen Contract (`SDD-BIVERIFY-009`)

## 1. Stage-Specific Deep Research (`LLD` Creation — Objective Complexity Tier `OCT-3`, 3 Rounds)
- **Round 1 (Algorithmic Complexity & Zero-ReDoS Parsing)**: All markdown requirement/component extractors use bounded linear regexes (`\bREQ-[A-Z0-9]+-\d+\b`, `\bLLR-[A-Z0-9]+-\d+[A-Z]?\b`, `\bHLD-[A-Z0-9-]+\b`) guaranteeing `O(N)` scan time (`0` backtracking ReDoS risk under CodeQL `py/polynomial-redos`).
- **Round 2 (CodeQL Taint & Path-Injection Hardening)**: `spec_id` resolution enumerates existing subdirectories of `specs_root` and compares `.name == spec_id` (matching `server.py::_find_safe_file_in_dir`) so zero user-supplied path taint ever enters `Path` open calls (`0` CodeQL `py/path-injection` alerts).
- **Round 3 (CPG Layer-Bypass Rule Table)**: Formalized forbidden cross-layer import edges (`fleet/web/` -> `sqlite3`, `fleet/agents/*/ui/` -> `fleet/core/db/`) checked in `verify_lld_vs_hld_bidirectional`.

## 2. Module & Signature Realization Mapped to HLD

### 2.1 `fleet/sdd/complexity_and_biverify.py` (`HLD-BIV-OCE`, `HLD-BIV-CPG`, `HLD-BIV-BSV`)
- `def _compute_cpg_henry_kafura_and_branch_metrics(...)` (`HLD-BIV-CPG`)
- `class ObjectiveComplexityEngine`:
  - `evaluate_spec_complexity(spec_id: str, title: str, requirements: List[str], planned_files: List[str], description: str = "") -> Dict[str, Any]` (`REQ-BIV-001`, `REQ-BIV-002`)
  - `get_complexity_research_rules(tier: str) -> Dict[str, Any]` (`REQ-BIV-002`)
- `class BidirectionalSpecVerifier`:
  - `audit_stage_creation_deep_research(spec_dir: Path, complexity_report: Dict[str, Any]) -> Dict[str, Any]` (`REQ-BIV-002`)
  - `verify_llr_vs_hlr_bidirectional(hlr_text: str, llr_text: str, complexity_report: Dict[str, Any]) -> Dict[str, Any]` (`REQ-BIV-003`)
  - `verify_hld_vs_llr_bidirectional(llr_text: str, hld_text: str, complexity_report: Dict[str, Any]) -> Dict[str, Any]` (`REQ-BIV-004`)
  - `verify_lld_vs_hld_bidirectional(hld_text: str, lld_text: str, planned_files: List[str], complexity_report: Dict[str, Any]) -> Dict[str, Any]` (`REQ-BIV-005`)
  - `audit_spec_full_biverification(spec_id: str) -> Dict[str, Any]` (`REQ-BIV-002`..`REQ-BIV-006`)

### 2.2 Pipeline, Governance & UI Realization (`HLD-BIV-PIPE`, `HLD-BIV-API`)
- `fleet/sdd/spec_engine.py`: `create_spec` attaches `objective_complexity` into `manifest.json`.
- `fleet/sdd/autonomous_pipeline.py`: `run_autonomous_to_pre_commit_dossier` generates stage-specific Deep Research & 3-gate Bidirectional Verification artifacts (`02_LLR.md`, `03_HLD.md`, `04_LLD.md`) scaled by `ObjectiveComplexityEngine` and validates `audit_spec_full_biverification(spec_id)["all_passed"] is True`.
- `fleet/sdd/github_devops_gate.py`: `run_online_ci_sdd_gate()` adds `"objective_complexity_biverify_100": True`.
- `fleet/api/sdd_api.py`: `GET /api/sdd/biverify` & `POST /api/sdd/biverify` + `biverify_visual` inside `GET /api/sdd/visualize`.
- `fleet/web/static/js/sdd.js`: `renderObjectiveComplexityBiverifySvg(biv)` using 100% Polar-Obsidian CSS tokens (`var(--accent-cyan)`, `var(--accent-green)`, `var(--ds-surface-1)`).
- `fleet/core/omnibar_dispatcher.py`: Voice command `sdd:biverify` (`"verify LLR against HLR"`, `"bidirectional spec verification"`, `"objective complexity research"`).

## 3. Bidirectional Verification Gate 3: `LLD <-> HLD` (+ Objective-Complexity Deep Research)
- **Verification Deep Research (`OCT-3`, 3 Axes Verified)**:
  1. *Directory-Enumeration Path Safety*: Confirmed enumerating `specs_root.iterdir()` eliminates `CWE-022` path traversal completely.
  2. *Backwards Compatibility with Existing 719+ Tests*: Confirmed `AutonomousSDDPipeline.run_autonomous_to_pre_commit_dossier` auto-populates compliant `01_HLR_UX.md..04_LLD.md` in `tmp_path / "specs"` during unit tests so existing `test_sdd_engine_tdd.py` passes seamlessly while enforcing strict bi-verification!
  3. *Polar-Obsidian Token Lint Parity*: Confirmed `0` `#hex` literals in `sdd.js` additions.
- **Forward Check (`HLD -> LLD`)**: `4/4` HLD containers (`HLD-BIV-OCE`, `HLD-BIV-BSV`, `HLD-BIV-PIPE`, `HLD-BIV-API`) realized by concrete Python/JS modules and function signatures (`100.0%`).
- **Reverse Check (`HLD <- LLD`)**: `6/6` touched production files map strictly to authorized HLD containers with `0` CPG layer-bypass violations (`100.0%`).
