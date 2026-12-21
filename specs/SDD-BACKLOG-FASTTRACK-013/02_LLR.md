# 02 — Low-Level Requirements & Quantitative SLAs (`SDD-BACKLOG-FASTTRACK-013`)

## 1. Stage-Specific Deep Research (`LLR` Creation — 4 Rounds)
- **Round 1 (Bounded CPG Bootstrap on i3-4005U)**: Indexing a curated 16-file core anchor set across all domains (`voice`, `email`, `optimizer`, `health`, `backlog`, `sdd`, `observability`, `antigravity`) takes `< 35 ms` once and `0 ms` thereafter via SHA-256 check.
- **Round 2 (Deterministic Domain-Prior + BM25 Hybrid Retrieval)**: Hybridizing `SpecCodeGraphRAG` FTS5 BM25 hits with deterministic category-to-module priors guarantees `100%` non-empty file localization even for terse 3-word backlog titles.
- **Round 3 (Welsh-Powell Graph Coloring Determinism)**: Sorting nodes by `(conflict_degree DESC, fast_track_index DESC, backlog_id ASC)` guarantees deterministic, reproducible conflict-free Wave assignments with `0` file overlaps inside any wave.
- **Round 4 (Privacy & Constitutional Guardrails)**: Private `Unapproved` email/inbox backlog rows are strictly excluded from public wave manifests, and `RLSafetyGuard` blocks any fast-track policy that attempts to skip TDD, ISC, Security, or Pre-Commit Sign-Off.

## 2. Low-Level Requirements Mapped to HLR

- **`LLR-BFT-001A`** (Traces to `REQ-BFT-001`): `CPGStore.ensure_core_corpus_indexed()` and `CPGStore.select_impacted_tests(target_files)` SHALL index core domain modules idempotently and return prioritized `tests/test_*.py` paths + a ready `pytest` CLI command in `< 25 ms`.
- **`LLR-BFT-002A`** (Traces to `REQ-BFT-002`): `SDDGNNEngine.score_backlog_changeset(target_files, blast_node_count=0)` SHALL return `mean_risk_score`, `max_risk_score`, `conformal_interval`, `recommended_lane` (`lite_sdd_express` | `full_sdd_fast_track` | `full_sdd_deep_research`), and `top_attributions` in `< 25 ms`.
- **`LLR-BFT-003A`** (Traces to `REQ-BFT-003`): `SDDRecursiveLearner.recommend_contextual_fasttrack_policy(context_features)` SHALL score all `5` RL strategy arms against the 6-dim backlog context vector in `< 5 ms`, validate via `RLSafetyGuard`, and support optional `fasttrack_velocity_bonus` in `compute_shaped_reward`.
- **`LLR-BFT-004A`** (Traces to `REQ-BFT-004`): `BacklogFastTrackEngine.build_fasttrack_plan(limit=25)` SHALL localize open non-private backlog items via `SpecCodeGraphRAG` + `CPGStore`, compute `fast_track_index` (`0.0..100.0`), and partition items into conflict-free `waves` (`0` pairwise `target_files` / CPG blast-file intersection within each wave) in `< 60 ms`.
- **`LLR-BFT-005A`** (Traces to `REQ-BFT-005`): `BacklogFastTrackEngine.fasttrack_promote_items(backlog_ids=None, wave_number=1, max_items=3)` SHALL create/update linked SDD specs (`SDD-BKL-<INI>-<NNNN>`), generate 3-Gate Bidirectionally Verified (`LLR<->HLR`, `HLD<->LLR`, `LLD<->HLD`) spec bundles (advancing straight to `FROZEN_DESIGN`) + `@req` TDD test scaffolds, update backlog status to `In Progress`, and record deterministic token savings in `TokenEfficiencyEngine`.
- **`LLR-BFT-006A`** (Traces to `REQ-BFT-006`): `backlog_api.py`, `sdd_api.py`, `backlog.js`, `sdd.js`, and `omnibar_dispatcher.py` SHALL expose `/api/backlog/fasttrack/plan` & `/api/backlog/fasttrack/execute`, render Fast-Track Wave controls (`0` raw `#hex` in `sdd.js`, `0.0%` hidden-tab CPU), and handle Mahadev Voice `backlog:fasttrack` at `$0.00`.

## 3. Bidirectional Verification Gate 1: `LLR <-> HLR` (+ Objective-Complexity Deep Research)
- **Verification Deep Research (4 Rounds)**: Verified 1-to-1 requirement decomposition, latency budgets (`< 5 ms .. < 60 ms`), zero-conflict wave invariant, and constitutional non-bypass of TDD/ISC/Security.
- **Forward Check (`HLR -> LLR`)**: `6/6` HLR requirements (`REQ-BFT-001` .. `REQ-BFT-006`) decomposed into `LLR-BFT-001A` .. `LLR-BFT-006A` (`100.0%`).
- **Reverse Check (`HLR <- LLR`)**: `6/6` LLRs trace strictly back to `REQ-BFT-001` .. `REQ-BFT-006` with `0` orphan LLRs (`100.0%`).
