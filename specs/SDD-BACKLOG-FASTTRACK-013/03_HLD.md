# 03 — High-Level Design & CPG Architecture (`SDD-BACKLOG-FASTTRACK-013`)

## 1. Stage-Specific Deep Research (`HLD` Creation — 4 Rounds)
- **Round 1 (Clean Intelligence Layer Enhancements)**: Enhancing `CPGStore`, `SDDGNNEngine`, and `SDDRecursiveLearner` with additive methods preserves `100%` backwards-compatibility with all existing SDD/CPG/GNN/RL tests while feeding `BacklogFastTrackEngine`.
- **Round 2 (60s TTL Caching for `< 250 ms` `/api/sdd/visualize` Budget)**: `sdd_api.py` caches `fasttrack_summary` (`_FASTTRACK_TTL_CACHE`, 60s TTL) so `/api/sdd/visualize` stays well below its `< 250 ms` i3-4005U SLA.
- **Round 3 (Test Mode Isolation)**: In `is_test_environment()`, `BacklogFastTrackEngine` uses the caller's isolated `SpecEngine` / `specs_root` so fast-track spec promotions in unit tests never write temporary `SDD-BKL-*` folders into tracked `specs/`.
- **Round 4 (Tokenomics Feedback Loop)**: Every fast-tracked backlog analysis & spec/TDD scaffold credits conservative deterministic counterfactual tokens saved (`sdd_cpg_gnn_biverify`) in `TokenEfficiencyEngine`.

## 2. Container Architecture (`HLD-BFT-*`)

```mermaid
flowchart LR
  HLD_KERN["HLD-BFT-KERNELS (cpg_store.py + gnn_engine.py + rl_engine.py)"] --> HLD_ACC["HLD-BFT-ACCEL (fleet/sdd/backlog_fasttrack.py)"]
  HLD_ACC --> HLD_API["HLD-BFT-API (backlog_api.py + sdd_api.py)"]
  HLD_API --> HLD_UI["HLD-BFT-UI (backlog.js + sdd.js + omnibar_dispatcher.py)"]
```

- **`HLD-BFT-KERNELS`**: Allocates `LLR-BFT-001A`, `LLR-BFT-002A`, `LLR-BFT-003A` (`CPGStore` corpus bootstrap & TCP test selector, `SDDGNNEngine` multi-file changeset risk & lane classifier, and `SDDRecursiveLearner` 6-dim contextual fast-track bandit).
- **`HLD-BFT-ACCEL`**: Allocates `LLR-BFT-004A`, `LLR-BFT-005A` (`BacklogFastTrackEngine`: GraphRAG+CPG localization, `FastTrackIndex` WSJF-GNN-RL ranking, Welsh-Powell zero-conflict wave coloring, and 1-click `FROZEN_DESIGN` 3-Gate Bi-Verified spec + `@req` TDD scaffold promotion).
- **`HLD-BFT-API`**: Allocates `LLR-BFT-006A` (`GET /api/backlog/fasttrack/plan` and `POST /api/backlog/fasttrack/execute` in `fleet/api/backlog_api.py`, plus cached `fasttrack_summary` in `fleet/api/sdd_api.py`).
- **`HLD-BFT-UI`**: Allocates `LLR-BFT-006A` (1-click Fast-Track Wave & item buttons in `fleet/web/static/js/backlog.js`, Polar-Obsidian Fast-Track Wave visualizer in `fleet/web/static/js/sdd.js`, and `$0.00` `backlog:fasttrack` voice intent in `fleet/core/omnibar_dispatcher.py`).

## 3. Bidirectional Verification Gate 2: `HLD <-> LLR` (+ Objective-Complexity Deep Research)
- **Verification Deep Research (4 Rounds)**: Verified every `LLR-BFT-001A..006A` maps to `HLD-BFT-KERNELS..HLD-BFT-UI` with `0` cyclic dependencies and `0` unmapped containers.
- **Forward Check (`LLR -> HLD`)**: `6/6` LLRs allocated across `4` HLD containers (`100.0%`).
- **Reverse Check (`LLR <- HLD`)**: `4/4` HLD containers trace directly to authorized LLRs (`100.0%`).
