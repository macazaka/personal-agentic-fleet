# Unified HLR → LLR → HLD → LLD Specification — `SDD-GH-BACKLOG-005`
## Multi-Developer GitHub Backlog Management & Full-Spectrum GitHub SDD Integration

### 1. High-Level Requirements (HLR)
- **Goal**: Integrate 100% of PAF's `feature_backlog` bidirectionally with GitHub Backlog Management (Issues, Assignees, Labels, Milestones, Projects v2, and Master Roadmap Manifest), embed developer GitHub User ID and Initials directly into every Backlog ID (`BKL-<INITIALS>-<GITHUB_USER>-<NNNN>`) so multi-developer ownership is unmistakable, and integrate SDD across all 10 GitHub platform capabilities.
- **User Journeys & 5-State Polar-Obsidian UX**:
  - *Journey A (Multi-Developer Ownership & Filtering)*: In `Feature Backlog`, every card displays `🆔 BKL-MZ-macazaka-0001` and `👤 @macazaka (MZ)`, allows filtering by developer in 1 click, allows setting GitHub User ID & Initials when creating or reassigning items, and updates the Backlog ID deterministically on reassignment.
  - *Journey B (Full-Backlog GitHub Sync & 1-Click SDD Promotion)*: Clicking `🐙 Sync Full Backlog with GitHub` reconciles local items with GitHub Issues/Milestones/Assignees and exports `.github/projects/paf-master-backlog.json`; clicking `📐 SDD Spec` promotes any backlog item into a linked SDD Spec (`SDD-BKL-...`).
  - *Journey C (SDD Visual Studio GitHub Capabilities Matrix)*: Opening `SDD Cockpit -> GitHub Go-Live` renders the 10/10 GitHub Capabilities Compliance Matrix and Multi-Developer Backlog Workload distribution in Pure-SVG using Polar-Obsidian tokens (`loading`, `empty`, `error`, `success`, `suspended` states, `0.0%` hidden-tab CPU).

### 2. Low-Level Requirements (LLR)
- **`REQ-GHB-001` (Multi-Developer Backlog ID & Self-Healing SQLite Schema)**:
  - `format_multi_dev_backlog_code(seq_id, github_user, developer_initials)` MUST produce `BKL-<INITIALS>-<GITHUB_USER>-<NNNN>` (4+ zero-padded digits, e.g. `BKL-MZ-macazaka-0007`), deriving 2–4 uppercase initials automatically when omitted (e.g., `dev-alex` → `DA`, `alice_dev` → `AD`, `macazaka` → `MZ`).
  - `BaseDatabase._create_schema` MUST idempotently migrate and backfill existing `feature_backlog` rows with `backlog_code`, `github_user`, `developer_initials`, `github_issue_number`, `github_issue_url`, `github_milestone`, `github_pr_number`, `sdd_spec_id`, `github_sync_state`, and `last_github_sync_at` while keeping `id INTEGER PRIMARY KEY` 100% backwards-compatible.
  - Reassigning `github_user` or `developer_initials` via `update_feature_backlog_item()` MUST automatically recompute `backlog_code` unless an explicit `backlog_code` override is passed.
  - `list_feature_backlog_items()` MUST support `github_user` filtering (matching either `github_user` or `developer_initials`), and `get_feature_backlog_stats()` MUST include `by_developer`.
- **`REQ-GHB-002` (Bidirectional Entire-Backlog ↔ GitHub Sync Engine)**:
  - `GitHubBacklogSyncEngine` (`fleet/sdd/github_backlog_sync.py`) MUST synchronize the entire `feature_backlog` (excluding `Unapproved` private email proposals from public export) with GitHub Issues, Assignees, Labels, Milestones (`target_version`), and `.github/projects/paf-master-backlog.json`, supporting injectable `request_fn` for offline tests and enforcing `assert_zero_cloud_user_data_egress`.
- **`REQ-GHB-003` (Backlog ↔ SDD Spec Bidirectional Promotion & Stage Sync)**:
  - `promote_backlog_item_to_sdd_spec()` MUST create/link a deterministic `SDD-BKL-<INITIALS>-<NNNN>` spec in `SpecEngine`, persist `sdd_spec_id` on the backlog row, embed `backlog_code` + `github_user` + `developer_initials` in the spec manifest, and synchronize SDD stage transitions back to backlog status (`Planned` / `In Progress` / `Completed`).
- **`REQ-GHB-004` (SDD Integrated Across All 10 GitHub Capabilities + SARIF 2.1.0)**:
  - `GitHubSDDCapabilitiesManager` (`fleet/sdd/github_capabilities.py`) MUST audit and verify all 10 GitHub capabilities: (1) YAML Issue Forms (`sdd_spec_feature.yml`, `feature_request.yml`, `bug_report.yml`), (2) SDD PR Template (`PULL_REQUEST_TEMPLATE.md`), (3) Projects v2 & Master Backlog Manifest (`paf-master-backlog.json`), (4) Actions CI & Backlog Sync Workflows (`ci.yml`, `backlog_sdd_sync.yml`), (5) SARIF v2.1.0 Code Scanning Exporter (`export_sdd_cpg_security_sarif()`), (6) `CODEOWNERS`, (7) `copilot-instructions.md`, (8) Discussions SDD RFC Template (`sdd_architecture_rfc.yml`), (9) `release-drafter.yml`, and (10) GitHub Step Summary & Wiki Markdown generator.
  - `run_online_ci_sdd_gate()` (`--ci-check`) MUST enforce 10/10 GitHub SDD capability compliance in CI.
- **`REQ-GHB-005` (REST APIs & Zero-Token Mahadev Voice Integration)**:
  - Expose `GET/POST /api/backlog` (enriched), `POST /api/backlog/github_sync`, `POST /api/backlog/promote_sdd`, `GET /api/sdd/github/capabilities`, and `GET /api/sdd/github/sarif`, plus Mahadev Voice command `backlog:github_sync` (`0` cloud tokens).
- **`REQ-GHB-006` (Polar-Obsidian Backlog UI & SDD Visual Studio Pure-SVG Matrix)**:
  - Upgrade `dashboard.html` + `backlog.js` with Backlog ID badges (`BKL-...`), `@github_user (INITIALS)` pills, Developer filter dropdown, Add/Reassign Developer controls, `🐙 Sync Full Backlog with GitHub`, and `📐 SDD Spec` promotion buttons; upgrade `sdd.js` with Pure-SVG 10-Capability & Multi-Dev Workload visualization (`0` raw hex drift, `0.0%` idle CPU).

### 3. High-Level & Low-Level Design (HLD & LLD)
- **Database Layer**: `fleet/core/db/base.py` (`needs_schema` + `ALTER TABLE feature_backlog ADD COLUMN ...` + backfill) and `fleet/core/db/backlog.py` (`derive_developer_initials`, `format_multi_dev_backlog_code`, `parse_multi_dev_backlog_code`, enriched CRUD + `by_developer` stats).
- **SDD GitHub Engines**:
  - `fleet/sdd/github_backlog_sync.py`: `GitHubBacklogSyncEngine` (Issue/Milestone/Label/Assignee/Projects-v2 sync + `.github/projects/paf-master-backlog.json` writer + `promote_backlog_item_to_sdd_spec`).
  - `fleet/sdd/github_capabilities.py`: `GitHubSDDCapabilitiesManager` (10-capability verifier, SARIF v2.1.0 generator from CPG/GNN/Security/Tokens, `$GITHUB_STEP_SUMMARY` Markdown renderer).
- **Mandatory Integration Seam**: Extend `sdd_engine_cpg_gnn_rl_hooks_and_weekly_legal_gate` (Seam #30) and `backlog_and_agent_evolution` (Seam #8) verification with `fleet.sdd.github_backlog_sync` & `fleet.sdd.github_capabilities`.
- **Legal & Licensing**: 100% first-party MIT/Apache-2.0 compatible Python stdlib + Vanilla JS/SVG; 6-surface `DISCLAIMER.md` + `<= 7-day` weekly click-wrap gate preserved intact.
