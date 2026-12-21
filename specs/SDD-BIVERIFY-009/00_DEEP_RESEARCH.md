# 00 — Deep Research Dossier: Mandatory Objective-Complexity Deep Research & 3-Gate Bidirectional Specification Verification (`SDD-BIVERIFY-009`)

## 1. Standards & Scientific Foundations

1. **ISO/IEC/IEEE 29148 & DO-178C (§5 / §6) Bidirectional Verification Discipline**:
   - Unidirectional ("top-down only") requirement checking misses two major defect classes:
     - **Gold-Plating & Emergent Scope Creep (`Reverse LLR -> HLR` / `HLD -> LLR`)**: Design elements, background threads, caches, or thresholds introduced in lower-level specs without upstream authorization or derived-requirement registration.
     - **Architectural Drift & Layer Bypass (`Reverse LLD -> HLD`)**: Implementation modules or cross-module call edges that bypass specified HLD container boundaries.
   - DO-178C mandates **bidirectional verification across adjacent abstraction tiers**:
     1. **`LLR <-> HLR`**: Every HLR decomposes into `>= 1` LLR (`Forward`), AND every LLR traces to an authorizing HLR (`Backward`).
     2. **`HLD <-> LLR`**: Every LLR allocates to `>= 1` HLD component/flow (`Forward`), AND every HLD component/store/channel justifies its existence via `>= 1` LLR or explicitly back-propagated derived LLR (`Backward`).
     3. **`LLD <-> HLD`**: Every HLD component/interface realizes into concrete LLD module paths & signatures (`Forward`), AND every LLD module/class/route maps cleanly into an HLD container without unauthorized cross-layer coupling (`Backward`).

2. **Objective Specification Complexity Index (`SCI in [0.0, 1.0]`)**:
   - Combines **McCabe Cyclomatic Decision Density (1976)**, **Henry-Kafura Information Flow Complexity (1981)** (`Length * (FanIn * FanOut)^2` extracted from PAF's 6-Layer CPG), **GraphSAGE GNN Defect Risk**, **Cross-Subsystem Seam Span**, **Concurrency/Streaming Depth**, **FSM Branching**, **Regulated Privacy/Crypto Surface (`PII/PCI/PHI/DPAPI`)**, and **External Protocol/OSI License Surface**.
   - Replaces ad-hoc keyword triggers with a deterministic, auditable 4-tier complexity rule table (`OCT-1` Low, `OCT-2` Moderate, `OCT-3` High, `OCT-4` Critical) governing mandatory Deep Research depth at **each** creation stage (`LLR`, `HLD`, `LLD`) and **each** bidirectional verification gate (`LLR <-> HLR`, `HLD <-> LLR`, `LLD <-> HLD`).
