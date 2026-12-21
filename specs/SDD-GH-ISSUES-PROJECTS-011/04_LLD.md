# 04 — Low-Level Design & Frozen Contract (`SDD-GH-ISSUES-PROJECTS-011`)

## 1. Stage-Specific Deep Research (`LLD` Creation — 4 Rounds)
- **Round 1 (GraphQL Parameterized Variables vs String Interpolation)**: Designed all `ProjectV2` GraphQL operations using static query/mutation templates + typed JSON `variables` dicts (`0` dynamic GraphQL string interpolation -> `0` injection risk & `0` CodeQL taint).
- **Round 2 (Test Environment Isolation)**: Just like `GitHubBacklogSyncEngine`, `GitHubIssuesProjectsSDDEngine` redirects its local staged state path to `DATA_DIR / "test_user" / "paf-sdd-project-v2-state.json"` when `is_test_environment()` is true so unit tests never dirty tracked `.github/` files.
- **Round 3 (GNN Defect Risk Minimization)**: Decorate every function/method in `fleet/sdd/github_issues_projects.py` with `@req("REQ-GHIP-...")` and log debug exceptions cleanly (`0` `except Exception: pass` blocks) to keep GraphSAGE GNN `mean_risk_score < 0.15`.
- **Round 4 (Polar-Obsidian CSS Token Compliance)**: `renderIssuesAndProjectsV2Panel` in `sdd.js` exclusively consumes `var(--ds-surface-0..2)`, `var(--accent-cyan)`, `var(--accent-green)`, `var(--accent-amber)`, `var(--accent-purple)`, and `var(--card-border)` (`0` raw `#hex`).

## 2. Module & Signature Realization Mapped to HLD

- **`fleet/sdd/github_issues_projects.py`** (`HLD-GHIP-ENGINE`):
  - `GITHUB_ISSUES_PROJECTS_SDD_MAPPING: tuple[Dict[str, Any], ...]` (`14` mapped features)
  - `PROJECT_V2_KANBAN_COLUMNS: tuple[Dict[str, Any], ...]` (`6` Kanban columns covering all `16` SDD stages)
  - `class GitHubIssuesProjectsSDDEngine`:
    - `def get_feature_mapping_matrix(self) -> Dict[str, Any]`
    - `def build_spec_epic_and_sub_issues(self, spec_id: str) -> Dict[str, Any]`
    - `def build_project_v2_board_and_graphql_plan(self, project_id: str = "PVT_PAF_SDD_V2") -> Dict[str, Any]`
    - `def build_batch_commit_trailers(self, spec_ids: Optional[List[str]] = None) -> Dict[str, Any]`
    - `def parse_issue_form_or_slash_command(self, title: str, body: str, comment: str = "", author: str = "macazaka", create_or_update_spec: bool = False) -> Dict[str, Any]`
    - `def sync_issues_and_projects_v2(self, mode: str = "auto", rest_request_fn: Optional[Callable[..., Any]] = None, graphql_request_fn: Optional[Callable[..., Any]] = None, token_override: Optional[str] = None) -> Dict[str, Any]`
- **`.github/projects/paf-sdd-project-v2-schema.json` & `.github/ISSUE_TEMPLATE/sdd_spec_feature.yml`** (`HLD-GHIP-TEMPLATES`):
  - Canonical 11-custom-field, 6-column, 5-view `ProjectV2` schema JSON + upgraded YAML Issue Form with Objective Complexity (`OCT-1..4`), 3-Gate Bi-Verify, Sub-Issue decomposition, and `manual_batch` cadence fields.
- **`fleet/sdd/github_capabilities.py`** (`HLD-GHIP-CAP`):
  - `audit_all_capabilities()` verifies `.github/projects/paf-sdd-project-v2-schema.json` alongside `paf-master-backlog.json` under `GH-CAP-03` and Sub-Issue / `OCT` intake under `GH-CAP-01`.
- **`fleet/api/sdd_api.py`** (`HLD-GHIP-API`):
  - `GET /api/sdd/github/issues_projects`, `POST /api/sdd/github/issues_projects/sync`, `POST /api/sdd/github/issues_projects/triage` + `issues_projects` summary inside `_get_cached_gh_visual()`.
- **`fleet/web/static/js/sdd.js` & `fleet/core/omnibar_dispatcher.py`** (`HLD-GHIP-UI`):
  - `renderIssuesAndProjectsV2Html(ipData)` + `syncIssuesAndProjectsV2()` in `sdd.js`, and `$0.00` `sdd:issues_projects` voice handler in `omnibar_dispatcher.py`.

## 3. Bidirectional Verification Gate 3: `LLD <-> HLD` (+ Objective-Complexity Deep Research)
- **Verification Deep Research (4 Rounds)**: Checked every planned file against `HLD-GHIP-*` containers, confirmed `0` raw SQL string concatenation, `0` dynamic GraphQL string interpolation, `0` raw `#hex` tokens, and `< 250 ms` `/api/sdd/visualize` compliance.
- **Forward Check (`HLD -> LLD`)**: `5/5` HLD containers (`HLD-GHIP-ENGINE`, `HLD-GHIP-TEMPLATES`, `HLD-GHIP-CAP`, `HLD-GHIP-API`, `HLD-GHIP-UI`) realized by concrete modules, schemas, routes, and signatures (`100.0%`).
- **Reverse Check (`HLD <- LLD`)**: `7/7` planned files map strictly to authorized HLD containers with `0` architectural layer-bypass drift (`100.0%`).
