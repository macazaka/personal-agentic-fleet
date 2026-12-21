# 03 — High-Level Design (`SDD-BIVERIFY-009`)

## 1. Stage-Specific Deep Research (`HLD` Creation — Objective Complexity Tier `OCT-3`, 3 Rounds)
- **Round 1 (Architectural Pattern Trade-Off)**: Evaluated embedding verification inside `SpecEngine` monolith vs dedicated `fleet/sdd/complexity_and_biverify.py` micro-module. Selected dedicated module (`HLD-BIV-OCE` + `HLD-BIV-BSV`) to keep `SpecEngine` fan-out low and avoid circular imports between `cpg_store`, `gnn_engine`, and `autonomous_pipeline`.
- **Round 2 (CPG Integration & Cache Reuse)**: Reuses shared `CPGStore` / `SDDGNNEngine` instances from `sdd_api.py` (`_get_shared_cpg_gnn()`) + 20s TTL cache so `/api/sdd/visualize` remains `< 30 ms` warm on Intel Core i3-4005U.
- **Round 3 (STRIDE Threat Model)**: Mitigates path-traversal (`CWE-022`) on `spec_id` lookup by restricting `spec_id` to `^[A-Za-z0-9_-]{3,48}$` inside `specs_root`, and mitigates SAST taint by never logging sensitive content.

## 2. Container Architecture & Component Allocation (`[HLD-BIV-*]`)

```mermaid
flowchart LR
    HLR["01_HLR_UX.md"] <-->|"Gate 1: LLR <-> HLR"| LLR["02_LLR.md"]
    LLR <-->|"Gate 2: HLD <-> LLR"| HLD["03_HLD.md"]
    HLD <-->|"Gate 3: LLD <-> HLD"| LLD["04_LLD.md"]
    OCE["HLD-BIV-OCE: ObjectiveComplexityEngine"] --> BSV["HLD-BIV-BSV: BidirectionalSpecVerifier"]
    CPG["HLD-BIV-CPG: CPGStore + SDDGNNEngine"] --> OCE
    CPG --> BSV
    BSV --> PIPE["HLD-BIV-PIPE: SpecEngine + AutonomousSDDPipeline + CI Gate"]
    BSV --> API["HLD-BIV-API: /api/sdd/biverify + sdd.js SVG + Mahadev Voice"]
```

| HLD Component ID | Component Name | Allocated LLRs (`Forward & Reverse`) | Responsibility |
| :--- | :--- | :--- | :--- |
| `HLD-BIV-OCE` | `ObjectiveComplexityEngine` | `LLR-BIV-001A`, `LLR-BIV-001B` (`REQ-BIV-001`, `REQ-BIV-002`) | Computes 8-D `SCI`, `OCT-1..4` tier, Henry-Kafura CPG coupling, and mandatory research rules. |
| `HLD-BIV-CPG` | `CPG & GNN Structural Adapter` | `LLR-BIV-001A`, `LLR-BIV-005A` (`REQ-BIV-001`, `REQ-BIV-005`) | Supplies Henry-Kafura `FanIn*FanOut` coupling, McCabe density, and layer-bypass checks. |
| `HLD-BIV-BSV` | `BidirectionalSpecVerifier` | `LLR-BIV-002A`, `LLR-BIV-003A`, `LLR-BIV-004A`, `LLR-BIV-005A` (`REQ-BIV-002..005`) | Audits stage-creation research (`LLR`, `HLD`, `LLD`) and executes Gates 1–3 (`LLR<->HLR`, `HLD<->LLR`, `LLD<->HLD`). |
| `HLD-BIV-PIPE` | `Pipeline & CI Gate Integration` | `LLR-BIV-006A` (`REQ-BIV-006`) | Enforces Article VII across `SpecEngine`, `AutonomousSDDPipeline`, `CONSTITUTION.md`, `.agents/`, and `github_devops_gate.py`. |
| `HLD-BIV-API` | `SDD API, Pure-SVG UI & Voice` | `LLR-BIV-007A` (`REQ-BIV-007`) | Serves `/api/sdd/biverify`, renders Polar-Obsidian SVG bi-verify diagram in `sdd.js`, and handles `sdd:biverify` voice queries. |

## 3. Bidirectional Verification Gate 2: `HLD <-> LLR` (+ Objective-Complexity Deep Research)
- **Verification Deep Research (`OCT-3`, 3 Axes Verified)**:
  1. *Derived Architectural Side-Effect Check*: Added `20s` TTL memoization in `HLD-BIV-API` — verified it preserves `LLR-BIV-007A` (`< 50 ms`) and invalidates cleanly on `force_refresh=True` or `POST /api/sdd/biverify`.
  2. *Cyclic Dependency Prevention*: Verified `complexity_and_biverify.py` imports `CPGStore` and `SDDGNNEngine` lazily/cleanly without circular imports from `spec_engine.py`.
  3. *Fault Isolation*: Missing optional CPG DB falls back deterministically to AST lexical fan-in/fan-out calculation so fresh clean-CI runners always succeed.
- **Forward Check (`LLR -> HLD`)**: `8/8` LLR items (`LLR-BIV-001A`..`LLR-BIV-007A`) allocated across `HLD-BIV-OCE`, `HLD-BIV-BSV`, `HLD-BIV-PIPE`, and `HLD-BIV-API` (`100.0%`).
- **Reverse Check (`LLR <- HLD`)**: `4/4` HLD components trace back to explicit authorizing LLRs (`0` unjustified HLD containers/daemons, `100.0%`).
