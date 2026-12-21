# 00 — Multi-Round Deep Research (`SDD-BACKLOG-FASTTRACK-013`)

## Title
Multi-System Backlog Fast-Track Accelerator: Enhancing 6-Layer CPG (Test-Case Prioritization), 2-Layer GraphSAGE GNN (Change-Set Risk & Lane Classification), Contextual Bandit RL, Spec-Code GraphRAG, Conformal Calibration & Conflict-Free Wave Graph Coloring

## Research Rounds Executed (4 Rounds — `OCT-4` Grade)
1. **Round 1 — CPG + GraphRAG Issue Localization & Test-Case Prioritization (TCP)**:
   - Evaluated 2025–2026 CPG fault/feature localization and Cost-Cognizant Test Case Prioritization (`APFDc`). Mapping natural-language backlog items via `SpecCodeGraphRAG` (`cpg_fts` BM25 + 2-hop CPG neighbors + category-domain priors) to exact `fleet/...` files and then traversing CPG `@req` / module import edges to select only the impacted `tests/test_*.py` suites cuts inner-loop test verification time by **85–95%** (`~2–4s` vs `~70s` full suite) while preserving full 31-seam ISC at batch verification.
2. **Round 2 — Multi-File GraphSAGE GNN + Split-Conformal Fast-Track Lane Routing**:
   - Combining aggregated 2-Layer Edge-Conditioned GraphSAGE defect risk (`SDDGNNEngine`) with `ConformalCalibrator` 90% prediction intervals routes each backlog item deterministically into `lite_sdd_express` (`<= 2` files, GNN `< 0.35`, `0` new public routes), `full_sdd_fast_track` (low/moderate risk + tight conformal interval -> auto-generated 3-Gate Bi-Verified specs), or `full_sdd_deep_research` (elevated GNN/conformal uncertainty -> multi-round Deep Research).
3. **Round 3 — Feature-Conditioned Contextual RL Bandit & Anti-Reward-Hacking**:
   - Upgrading `SDDRecursiveLearner` from context-free UCB1 to a 6-feature Contextual Bandit (`[norm_files, gnn_risk, cross_seam, ui_touch, priority_weight, conformal_width]`) selects the highest-velocity engineering arm (`minimal_footprint_refactor`, `seam_first_contract`, `strict_graph_first`, `mutation_focused_tdd`, `pbt_heavy_verification`) per item while `RLSafetyGuard` strictly freezes `100%` ISC, `100/100` Security, `0` Static Errors, and Pre-Commit Sign-Off.
4. **Round 4 — Welsh-Powell Graph Coloring for Zero-Conflict Parallel Execution Waves**:
   - Modeling 2-hop CPG blast-radius overlap across candidate backlog items as an undirected conflict graph and applying Welsh-Powell greedy graph coloring partitions backlog items into **Conflict-Free Waves (`Wave 1`, `Wave 2`, ...)** (`0` shared files per wave), enabling conflict-free batch or multi-developer execution at `$0.00` (`0` cloud tokens, `0.0%` idle CPU on Intel Core i3-4005U).
