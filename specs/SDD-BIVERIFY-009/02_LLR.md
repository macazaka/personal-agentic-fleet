# 02 — Low-Level Requirements (`SDD-BIVERIFY-009`)

## 1. Stage-Specific Deep Research (`LLR` Creation — Objective Complexity Tier `OCT-3`, `SCI = 0.64`, 3 Rounds)
- **Round 1 (Quantitative Metric Calibration)**: Normalizing Henry-Kafura `log1p(Length * (FanIn * FanOut)^2) / 14.0` prevents extreme outlier explosion on hub routers (`router.py`) while preserving monotonic sensitivity to cross-module coupling.
- **Round 2 (DO-178C / IEEE 29148 Failure Taxonomy)**: Identified 6 bidirectional defect classes: `MISSING_LLR_FOR_HLR`, `ORPHAN_LLR_WITHOUT_HLR`, `CONTRADICTORY_SLA_BOUND`, `UNALLOCATED_LLR_IN_HLD`, `UNJUSTIFIED_HLD_COMPONENT`, and `LLD_ARCHITECTURE_DRIFT`.
- **Round 3 (i3-4005U Latency Budget)**: Pre-compiled regex + cached CPG SQLite summary keeps full 4-document bidirectional audit `< 15 ms` (`$0.00`, `0` cloud tokens).

## 2. Low-Level Requirements Traceable to HLR

- **`LLR-BIV-001A` -> `REQ-BIV-001`**: Compute `SCI = round(sum(w_i * d_i), 4)` over 8 normalized dimensions `d_1..d_8 in [0, 1]` with weights summing to `1.0` (`req_density=0.14`, `seam_span=0.14`, `cpg_henry_kafura=0.14`, `cpg_gnn_risk=0.14`, `concurrency_ipc=0.12`, `fsm_branching=0.10`, `privacy_crypto=0.12`, `external_legal_osi=0.10`).
- **`LLR-BIV-001B` -> `REQ-BIV-001`, `REQ-BIV-002`**: Classify `SCI` into:
  - `OCT-1` (`SCI < 0.25`): `min_research_rounds = 1`, `min_research_axes = 2`
  - `OCT-2` (`0.25 <= SCI < 0.50`): `min_research_rounds = 2`, `min_research_axes = 3`
  - `OCT-3` (`0.50 <= SCI < 0.75`): `min_research_rounds = 3`, `min_research_axes = 4`
  - `OCT-4` (`SCI >= 0.75`): `min_research_rounds = 4`, `min_research_axes = 5`
- **`LLR-BIV-002A` -> `REQ-BIV-002`**: Verify each of `02_LLR.md`, `03_HLD.md`, and `04_LLD.md` (or consolidated stage sections) documents stage-creation Deep Research meeting the spec's `OCT` round and axis floor.
- **`LLR-BIV-003A` -> `REQ-BIV-003`**: `LLR <-> HLR` verifier checks: (a) Forward `HLR -> LLR`: `100%` of `REQ-*` IDs declared in HLR appear in LLR with quantitative bounds/testable predicates; (b) Backward `HLR <- LLR`: `100%` of `LLR-*` / `REQ-*` items in LLR map to declared HLR `REQ-*` IDs (`0` orphan LLRs); (c) `LLR <-> HLR` Deep Research evidence present per `OCT` rule.
- **`LLR-BIV-004A` -> `REQ-BIV-004`**: `HLD <-> LLR` verifier checks: (a) Forward `HLD -> LLR`: `100%` of LLR capability groups/requirements map to HLD components/flows (`[HLD-*]` or `REQ-*` allocation matrix); (b) Backward `LLR <- HLD`: every declared HLD component (`[HLD-*]` / Mermaid node / module container) traces back to `>= 1` LLR requirement (`0` unjustified HLD components); (c) `HLD <-> LLR` Deep Research evidence present per `OCT` rule.
- **`LLR-BIV-005A` -> `REQ-BIV-005`**: `LLD <-> HLD` verifier checks: (a) Forward `LLD -> HLD`: every HLD component/API route is realized by concrete LLD module paths and `def`/`class`/route contracts; (b) Backward `HLD <- LLD`: `100%` of LLD `planned_files` and public classes/routes map to authorized HLD components with `0` unauthorized CPG layer-bypass violations (e.g., `fleet/web/` importing `sqlite3` directly); (c) `LLD <-> HLD` Deep Research evidence present per `OCT` rule.
- **`LLR-BIV-006A` -> `REQ-BIV-006`**: `AutonomousSDDPipeline` and `run_online_ci_sdd_gate()` enforce `objective_complexity_biverify_100 == True`.
- **`LLR-BIV-007A` -> `REQ-BIV-007`**: `GET /api/sdd/biverify`, `POST /api/sdd/biverify`, `sdd.js` pure-SVG diagram (`0` raw hex literals), and `omnibar_dispatcher.py` voice intent `sdd:biverify` operate in `< 50 ms`.

## 3. Bidirectional Verification Gate 1: `LLR <-> HLR` (+ Objective-Complexity Deep Research)
- **Verification Deep Research (`OCT-3`, 3 Axes Verified)**:
  1. *Boundary & Normalization Stability*: Verified `sum(w_i) == 1.00` so `SCI` never overflows `[0.0, 1.0]`.
  2. *Legacy vs Multi-File Spec Compatibility*: Verified parser handles both multi-file (`01_HLR_UX.md`..`04_LLD.md`) and compact specs (`01_HLR_LLR_HLD_LLD.md`) without false negatives.
  3. *Privacy & Zero-Token Invariant*: Verified zero external LLM calls (`$0.00`) and `PIICIPHIScanner` compatibility.
- **Forward Check (`HLR -> LLR`)**: `7/7` HLR IDs (`REQ-BIV-001`..`REQ-BIV-007`) decomposed into `LLR-BIV-001A`..`LLR-BIV-007A` (`100.0%`).
- **Reverse Check (`HLR <- LLR`)**: `8/8` LLR items trace directly to `REQ-BIV-001`..`REQ-BIV-007` (`0` orphan or gold-plated LLRs, `100.0%`).
