# 03 — High-Level Design & CPG Architecture (`SDD-GH-ISSUES-PROJECTS-011`)

## 1. Stage-Specific Deep Research (`HLD` Creation — 4 Rounds)
- **Round 1 (CPG Blast Radius & Container Boundaries)**: Queried `CPGStore` across `fleet/sdd/github_capabilities.py`, `fleet/sdd/github_devops_gate.py`, `fleet/api/sdd_api.py`, and `fleet/web/static/js/sdd.js` to isolate the new Issues + Projects v2 orchestrator in `fleet/sdd/github_issues_projects.py` without cyclic imports.
- **Round 2 (REST + GraphQL Dual-Transport Adapter)**: GitHub Sub-Issues (`POST /repos/{owner}/{repo}/issues/{n}/sub_issues`) use REST v3 while `ProjectV2` custom fields use GraphQL v4 (`POST https://api.github.com/graphql`); designed clean injectable transport callables for deterministic offline testing and live execution.
- **Round 3 (20s TTL Read Caching for `< 250 ms` `/api/sdd/visualize` SLA)**: Cached `issues_projects` summary inside `sdd_api._get_cached_gh_visual()` so `/api/sdd/visualize` stays well under its `< 250 ms` i3-4005U latency budget.
- **Round 4 (Zero-Leak Security Boundary)**: Placed `PIICIPHIScanner` + `assert_zero_cloud_user_data_egress` directly inside `HLD-GHIP-ENGINE` prior to any REST, GraphQL, or `.github/projects/` serialization.

## 2. Container Architecture (`HLD-GHIP-*`)

```mermaid
flowchart LR
  HLD_TPL["HLD-GHIP-TEMPLATES (.github YAML Forms + ProjectV2 Schema)"] --> HLD_ENG["HLD-GHIP-ENGINE (fleet/sdd/github_issues_projects.py)"]
  HLD_ENG --> HLD_CAP["HLD-GHIP-CAP (fleet/sdd/github_capabilities.py)"]
  HLD_ENG --> HLD_API["HLD-GHIP-API (fleet/api/sdd_api.py)"]
  HLD_API --> HLD_UI["HLD-GHIP-UI (sdd.js + omnibar_dispatcher.py)"]
```

- **`HLD-GHIP-ENGINE`**: Allocates `LLR-GHIP-001A`, `LLR-GHIP-002A`, `LLR-GHIP-003A`, `LLR-GHIP-004A`, `LLR-GHIP-005A` (14-feature mapping catalog, Spec Epic + Native Sub-Issues + CPG dependency graph, `ProjectV2` 11-field GraphQL planner & 6-column Kanban projection, `manual_batch` outbox + commit trailers, and `$0.00` YAML Form / `/sdd` command parser).
- **`HLD-GHIP-TEMPLATES`**: Allocates `LLR-GHIP-003A`, `LLR-GHIP-005A` (`.github/projects/paf-sdd-project-v2-schema.json`, upgraded `.github/ISSUE_TEMPLATE/sdd_spec_feature.yml`, and `.github/ISSUE_TEMPLATE/config.yml`).
- **`HLD-GHIP-CAP`**: Allocates `LLR-GHIP-001A`, `LLR-GHIP-006A` (enriches `GitHubSDDCapabilitiesManager` in `fleet/sdd/github_capabilities.py` to audit the Projects v2 schema & Sub-Issues SDD integration).
- **`HLD-GHIP-API`**: Allocates `LLR-GHIP-006A` (`GET /api/sdd/github/issues_projects`, `POST /api/sdd/github/issues_projects/sync`, `POST /api/sdd/github/issues_projects/triage`, plus cached `issues_projects` in `/api/sdd/visualize`).
- **`HLD-GHIP-UI`**: Allocates `LLR-GHIP-006A` (Polar-Obsidian Projects v2 6-Column Kanban & Spec Sub-Issues visualizer in `fleet/web/static/js/sdd.js` + `$0.00` `sdd:issues_projects` voice intent in `fleet/core/omnibar_dispatcher.py`).

## 3. Bidirectional Verification Gate 2: `HLD <-> LLR` (+ Objective-Complexity Deep Research)
- **Verification Deep Research (4 Rounds)**: Verified every LLR (`LLR-GHIP-001A..006A`) maps to at least one HLD container and every HLD container (`HLD-GHIP-ENGINE`, `HLD-GHIP-TEMPLATES`, `HLD-GHIP-CAP`, `HLD-GHIP-API`, `HLD-GHIP-UI`) exists strictly to satisfy authorized LLRs (`0` background daemons or unapproved cloud calls).
- **Forward Check (`LLR -> HLD`)**: `6/6` LLRs allocated across `5` HLD containers (`100.0%`).
- **Reverse Check (`LLR <- HLD`)**: `5/5` HLD containers justified by `LLR-GHIP-001A..006A` with `0` rogue components (`100.0%`).
