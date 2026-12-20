# High-Level Requirements (HLR v1.0): Spec-Driven Development (SDD) for Personal Agentic Fleet (PAF)

> [!IMPORTANT]
> **Document Status**: **APPROVED & BASELINED (Gate 1 — HLR v1.0 Locked on 2026-12-20)**  
> **Scope**: Personal Agentic Fleet (PAF) / Agentic Fleet Control Center (AFCC)  
> **Target Hardware**: Intel Core i3-4005U @ 1.70 GHz (2C/4T, CPU-only, bounded RAM, Windows 10/11 + Linux parity)  
> **Cost & Token Mandate**: Tier-0 `\$0.00 / 0 cloud tokens` default; strictly permissive OSI licenses only.  
> **Active Next Stage**: Stage 2 — Low-Level Requirements (`sdd_llr_v1.md`).

---

## 1. Executive Vision & Strategic Objectives

As PAF scales across 13+ specialized agents, 29+ mandatory integration seams, voice/audio DSP (Mahadev), PC optimization, and autonomous self-healing (`ProactiveFleetGuardian`), informal prompt-driven development ("vibe coding") creates three compounding risks: **specification drift**, **unpredicted cross-module regressions**, and **UI/UX inconsistency**.

**Spec-Driven Development (SDD)** elevates version-controlled, machine-verifiable **Specifications**—not raw code—to the single source of truth. Every feature, agent, UI flow, optimization, and bug fix in PAF shall follow a deterministic, closed-loop engineering pipeline powered by:

1. **Formal 10-Stage SDD Lifecycle** (`Constitution → HLR & UX Journeys → LLR → HLD → LLD → TDD (Red) → Code (Green/Refactor) → Multi-Layer Testing → Release & Observability → Recursive Learning`).
2. **Embedded Polar-Obsidian Design System Enforcement** (zero visual drift, mandatory 5-state UX contracts, WCAG 2.2 AA+ parity across all 6 themes, `0.0%` idle CPU UI).
3. **Graph & Learning Intelligence Core**: **Code Property Graphs (CPG)** + **Lightweight CPU Graph Neural Networks (GNN)** + **Recursive / Reinforcement Learning (RL)** integrated at every lifecycle stage where they deliver measurable value, amplified by **7 complementary zero-token intelligent systems**.
4. **Native Antigravity Enforcement Hooks** (`.agents/hooks.json` + `.agents/rules/` + Git hooks, with Claude Code hook parity) making SDD compliance automatic and unbypassable.
5. **Ultra-Lightweight Hybrid Runtime Strategy** (Python 3.14 + SQLite 3.50.4 native C graph engine immediately, with an optional Rust/PyO3 native micro-kernel path for hot loops).
6. **Legal, Regulatory & Maximum-Protection Risk/Disclaimer Governance** baked directly into every release gate.

---

## 2. End-to-End SDD Lifecycle Architecture (10 Mandatory Stages)

```mermaid
flowchart TD
    S0["Stage 0: SDD Constitution & Constraints"] --> S1["Stage 1: HLR + User Journeys & UX Specs"]
    S1 --> G1{"HITL Gate 1: HLR Approval"}
    G1 --> S2["Stage 2: LLR + Atomic REQ-IDs & Acceptance Criteria"]
    S2 --> S3["Stage 3: HLD + CPG Blast Radius & Threat Model"]
    S3 --> S4["Stage 4: LLD + Contracts, Schemas & Design Tokens"]
    S4 --> G2{"HITL Gate 2: Design Freeze"}
    G2 --> S5["Stage 5: TDD Red Phase (Unit, ISC, PBT, UX, Security Tests)"]
    S5 --> S6["Stage 6: Coding (Green & Refactor + Live CPG/GNN Checks)"]
    S6 --> S7["Stage 7: Multi-Layer Testing (100% ISC, Mutation, Static, Live)"]
    S7 --> S8["Stage 8: Legal, SBOM, Offline Wiki & Release Gate"]
    S8 --> S9["Stage 9: Observability (Lead/Lag) & Recursive Learning (RL)"]
    S9 -. "Reward Shaping & Spec Evolution" .-> S1
    S9 -. "GNN Weight & Heuristic Updates" .-> S5
```

### High-Level Requirements by Stage

| Req ID | SDD Stage | Core High-Level Requirement | Primary Artifact(s) | Automated Gate / Oracle |
| :--- | :--- | :--- | :--- | :--- |
| **HLR-SDD-01** | **0. Constitution** | Codify immutable PAF invariants: i3-4005U CPU/RAM ceilings (`0.0%` idle CPU), `\$0.00` Tier-0 default, Risk-Tiered Autonomy (Low auto; Med/High/Very-High HITL), Polar-Obsidian Design Tokens, OSI-only license law. | `specs/CONSTITUTION.md` | Antigravity `SessionStart` hook + `PreToolUse` guard |
| **HLR-SDD-02** | **1. HLR + User Journeys & UX** | Every initiative begins with problem statement, business/personal value, **User Journeys**, **UX/A11y/Voice/Shortcut specs**, scope boundaries, risk tier, and Lead/Lag target metrics. | `specs/<id>/01_HLR_UX.md` | Spec completeness linter + **Human Approval Gate** |
| **HLR-SDD-03** | **2. Low-Level Requirements (LLR)** | Decompose approved HLR into atomic, testable `REQ-<DOMAIN>-<NNN>` items with Given/When/Then acceptance criteria, exact error/empty/offline states, RAM/latency budgets, and Design System token IDs. | `specs/<id>/02_LLR.md` | Traceability graph validator + ambiguity detector |
| **HLR-SDD-04** | **3. High-Level Design (HLD)** | Define C4 system/container architecture, API/event/DB contracts, data-flow security boundaries (DPAPI/CSP/localhost), and **CPG + GNN blast-radius analysis** across existing modules/seams. | `specs/<id>/03_HLD.md` | CPG architectural boundary check + seam discovery |
| **HLR-SDD-05** | **4. Low-Level Design (LLD)** | Specify exact files to create/edit, class/function signatures, SQLite schema diffs, finite state machines, Design-by-Contract pre/post-conditions, and zero-GC buffer caps. | `specs/<id>/04_LLD.md` | Schema/contract validator + **Design Freeze Gate** |
| **HLR-SDD-06** | **5. TDD (Red Phase)** | Write failing tests **before** production code across all applicable layers: Unit, Mandatory Integration Seams (`ISC%`), Property-Based, UX/DOM/Token, Security, and Resource/Performance bounds—each tagged with `@req("REQ-...")`. | `tests/test_<feature>*.py` | `PreToolUse` hook verifies failing tests exist before `fleet/` edits |
| **HLR-SDD-07** | **6. Coding (Green & Refactor)** | Implement minimum clean code strictly adhering to LLD file map, Polar-Obsidian tokens, zero-socket testability, and resource rules. Real-time incremental CPG update + GNN defect risk scoring on every save. | `fleet/**` | `PostToolUse` incremental CPG/GNN + token linter |
| **HLR-SDD-08** | **7. Multi-Layer Testing** | Execute Unit, `100%` Mandatory Fleet-Wide ISC (`N/N` seams, `100%` APIs & Agents), System/E2E, Differential Mutation Testing, 12-Layer Security (`100/100`), Pyright/HTML/CSS/JS Static Gate (`0` errors), and Live HTTP Verification. | Verification report in SQLite + `specs/<id>/07_VERIFY.md` | Antigravity `Stop` hook blocks completion until green |
| **HLR-SDD-09** | **8. Release & Compliance** | Run License/SPDX/SBOM audit, Legal Disclaimer verification, Offline Wiki HTML rebuild, CHANGELOG/Docs sync, and Proactive Guardian registration. | Release bundle + SBOM + Offline Wiki | Release gate + HITL release sign-off |
| **HLR-SDD-10** | **9. Observability & Recursive Learning** | Feed live Lead/Lag telemetry, error clusters, RAM/CPU deltas, and user HITL accept/reject outcomes into the **RL Reward Engine** to recursively refine GNN risk weights, test priorities, and future specs. | SQLite RL reward ledger + Observability dashboard | Continuous 10-min `ProactiveFleetGuardian` + Observability causal engine |

> [!TIP]
> **Fast-Track / Hotfix Lane (`HLR-SDD-11`)**: Tiny deterministic bug fixes (`<= 2` files, `<= 30` LOC, zero new APIs/UI surfaces) may use a **Lite-SDD Track** (1-page `Micro-Spec` combining HLR+LLR+LLD + mandatory failing regression test first + full verification gates) so SDD adds rigor without bureaucratic drag.

---

## 3. User Journeys, User Experience (UX) & Polar-Obsidian Design System Integration

### 3.1 Mandatory User Journey & UX Requirements (`HLR-UX-01` – `HLR-UX-05`)
Every user-facing or voice-facing feature MUST declare in Stage 1 (`01_HLR_UX.md`):
- **HLR-UX-01 (End-to-End User Journeys)**: Explicit step-by-step journeys covering *Entry Trigger → Primary Action → Feedback/Confirmation → Recovery Path → Completion Outcome*, mapped to concrete user personas (Daily Operator, Voice/Hands-Free Operator via Mahadev, Offline/USB-Unplugged User, System Maintainer).
- **HLR-UX-02 (Mandatory 5-State UI Specification)**: No UI component may be designed for only the "happy path." Every spec MUST define exact behavior and copy for:
  1. `Loading / Hydrating` (skeleton/shimmer, zero layout shift)
  2. `Empty / First-Run` (clear onboarding CTA)
  3. `Error / Degraded / Offline` (actionable 1-click self-heal or HITL button, never raw stack traces)
  4. `Success / Active` (clear confirmation & undo/next action)
  5. `Suspended / Hidden Tab` (`0.0%` idle CPU compliance)
- **HLR-UX-03 (Multi-Modal Interaction Parity)**: Every high-frequency user journey must define parity across:
  - **Mouse/Touch UI** (AFCC Browser Dashboard)
  - **Keyboard Shortcuts** (discoverable via `Alt` X-Ray overlay & `Ctrl+K` Omnibar)
  - **Voice Hands-Free** (Mahadev Cockpit zero-token intent routing, noisy-room tolerant)
- **HLR-UX-04 (Cognitive Load & Risk-Tiered UX)**: Low-risk autonomous actions show unobtrusive verified telemetry pills; Medium/High/Very-High actions surface explicit HITL decision cards with plain-English *Description*, *Impact*, *Risk Badge*, and *Recommendation* (matching the PC Optimizer standard).
- **HLR-UX-05 (Accessibility & Performance Budgets)**: Mandatory WCAG 2.2 AA+ contrast (`>= 4.5:1` text, `>= 3:1` UI controls), full keyboard focus rings (`--ds-focus-ring`), reduced-motion respect, `< 100 ms` click-to-paint feedback, and `0.0%` idle CPU when tab is hidden.

### 3.2 Merging the Existing AFCC Polar-Obsidian Design System into SDD (`HLR-DS-01` – `HLR-DS-04`)
PAF already has a strong foundation in [dashboard.css](../../fleet/web/static/css/dashboard.css) (`[UI-01] AFCC Polar-Obsidian Design System v1.0` — W3C DTCG 3-Tier Tokens, 8pt spatial grid `--ds-space-*`, modular typography `--ds-text-*`, 4-level z-elevation `--ds-surface-0..3`, GPU-safe motion `--ds-dur-*`, adaptive density `Compact / Comfort / Spacious`, and 6 WCAG 2.2 AA+ themes). SDD shall formally elevate this into an enforceable contract:

- **HLR-DS-01 (Machine-Readable Design Token Registry)**: Export a canonical W3C DTCG `fleet/web/design_tokens.json` synchronized with `dashboard.css` so SDD specs, validators, and hooks reference exact semantic tokens (e.g., `--ds-surface-1`, `--accent-cyan`, `--ds-space-4`) rather than ad-hoc CSS.
- **HLR-DS-02 (Component Pattern Catalog)**: Formalize reusable AFCC primitives (Metric Tile, Risk-Tiered HITL Action Card, Status Banner Strip, Collapsible Detail Drawer, Inline Toast, Filter Bar) inside `specs/DESIGN_SYSTEM_CONTRACT.md` so new screens reuse existing visual grammar automatically.
- **HLR-DS-03 (Automated Design-Token & Theme Parity Gate)**: A zero-token static hook/test scans modified HTML/CSS/JS to block raw unapproved hardcoded hex colors, off-grid pixel spacings, missing ARIA attributes, or broken parity across all 6 themes (`polar`, `midnight`, `aurora`, `solar`, `cyberpunk`, `high-contrast`).
- **HLR-DS-04 (Bidirectional UX-to-Token Traceability)**: Every UI `REQ-ID` links to its Design System tokens and DOM/visual contract test (`UJ → LLR → Design Token → Component → Automated UI Test`).

---

## 4. Deep Integration of CPG, GNN & Recursive Learning (RL) Across SDD

All three AI/graph engines MUST be engineered for **CPU-only execution on Intel i3-4005U**, **zero external cloud tokens (`\$0.00`)**, **strictly bounded RAM (`< 40 MB` working set)**, and **incremental updates (`< 150 ms` per edited file)**.

### 4.1 Code Property Graph (CPG) — Unified Spec + Code + Runtime Hypergraph (`HLR-CPG-01` – `HLR-CPG-04`)
Rather than deploying heavyweight JVM tools like Joern (which require 2–4 GB RAM), PAF shall build a **native, ultra-lightweight SQLite-backed CPG** (`SQLite 3.50.4` WAL + `PRAGMA mmap_size` + Recursive CTEs) unifying **6 graph layers**:
1. **AST** (Abstract Syntax Tree — Python `ast` + lightweight JS/HTML/CSS parser)
2. **CFG** (Control Flow Graph — branches, loops, exception handlers, early returns)
3. **PDG / DDG** (Program & Data Dependence Graph — variable def-use chains, taint sources → sinks)
4. **Call & Route Graph** (Cross-file function calls, HTTP API endpoints ↔ JS `fetch()` callers, EventBus topics, Mahadev voice commands)
5. **Design Token & UI Graph** (CSS token definitions → HTML elements → JS handlers)
6. **Spec & Test Traceability Graph** (`HLR → UJ → LLR → HLD → LLD → Code Node → Test Node → Runtime Incident Node`)

### 4.2 Lightweight CPU Graph Neural Network (GNN) (`HLR-GNN-01` – `HLR-GNN-04`)
- **Compact Architecture (`< 80,000` parameters)**: 2-layer **Edge-Conditioned GraphSAGE / GIN** with 16–32D structural node embeddings (node kind, cyclomatic complexity, fan-in/fan-out, taint distance, churn history, test coverage density, token-drift flag).
- **Zero-Heavy-ML-Stack Execution**: Forward pass and online mini-batch updates execute in pure-Python `array('f')` / NumPy-free vectorized math (or optional Tier-2 Rust/PyO3 `.pyd` micro-kernel), training/updating on a single CPU core in seconds and inferring per-file risk in **`< 50 ms`**.
- **Explainable Subgraph Attribution**: Every GNN risk score outputs the top-k contributing CPG edges/nodes (never a black-box number) so developers and HITL reviewers see *why* a module is flagged.

### 4.3 Recursive Learning (RL) Engine (`HLR-RL-01` – `HLR-RL-04`)
- **Formulation**: Contextual Multi-Armed Bandit / Lightweight Q-Learning + **Potential-Based Reward Shaping** over SDD engineering actions (design patterns chosen, test ordering, hook thresholds, auto-remediation playbooks, spec decomposition templates).
- **Dense Shaped Reward Function $R(s, a, s')$**: Combines independent, uncorrupted verification oracles:
  - Positive rewards: First-pass TDD Green, `100%` ISC, high mutation kill rate, `100/100` security, lower RAM/CPU delta, user 1-click HITL approval, zero post-release incidents over 7 days.
  - Negative penalties: Spec drift, flaky tests, security findings, RAM/CPU regression, HITL rejection, escaped runtime exceptions.
- **Anti-Reward-Hacking Invariants**: RL can **never** weaken security checks, disable tests, alter the SDD Constitution, or bypass HITL gates. Any proposed update to SDD rules, templates, or high-risk heuristics requires explicit human approval.

### 4.4 Stage-by-Stage Value Matrix: Where CPG, GNN & RL Operate

| SDD Stage | CPG Value | GNN Value | Recursive Learning (RL) Value |
| :--- | :--- | :--- | :--- |
| **1. HLR & UX** | Maps existing capabilities, user flows, & overlapping features in the Spec-Code Graph | Predicts hidden impacted domains & missing cross-cutting requirements from similar past HLRs | Ranks HLR templates & UX checklists that historically produced lowest rework |
| **2. LLR** | Links every `REQ-ID` to target API/DB/UI/Token nodes; detects orphaned or conflicting reqs | Scores requirement ambiguity & defect-proneness before a line of design is written | Learns which LLR granularity & acceptance-criteria patterns yield highest first-pass TDD success |
| **3. HLD** | Exact multi-hop **blast-radius** & cross-agent dependency slicing via SQLite Recursive CTEs | Detects architectural smells, cyclic coupling, & **predicts missing Integration Seams** automatically | Recommends proven PAF architectural patterns (e.g., EventBus vs. direct call) weighted by historical stability |
| **4. LLD** | Verifies function signatures, DB schema foreign keys, & CSS token bindings exist and match | Flags overly complex/high-churn hotspot functions before coding begins | Tunes memory/buffer/concurrency budgets from past laptop CPU/RAM telemetry |
| **5. TDD (Red)** | Extracts uncovered CFG branches, exception paths, & untraversed API↔JS seams | **Prioritizes test generation** toward highest-defect-probability subgraphs & edge paths | Optimizes property-based test generators & mutation targets toward historically escaping bug classes |
| **6. Coding** | Live incremental AST/CFG/DDG taint check (secret leaks, unsanitized HTML, missing locks) | Real-time **pre-commit defect & regression risk score** (`0–100`) on modified subgraphs | Adapts hook warnings & coding hints based on recurring mistakes caught in past sessions |
| **7. Testing** | Maps edited CPG nodes → minimal impacted test subset (**Graph-Based Regression Test Selection**) | Ranks tests most likely to fail first (fail-fast in seconds on i3-4005U!) before full gate run | Recursively improves test prioritization & flaky-test quarantine heuristics |
| **8. Release & Ops** | Correlates production stack traces & `activity_logs` failure clusters to exact CPG commit subgraphs | Predicts silent degradation & cascading agent failures before thresholds breach | Feeds live outcomes (`MTTD`, `MTTH`, HITL decisions, RAM/CPU) back into GNN weights & `ProactiveFleetGuardian` |

---

## 5. Additional High-Value Intelligent Systems to Supercharge SDD

Beyond CPG, GNN, and RL, deep research identified **7 synergistic, CPU-lightweight, zero-token intelligent systems** that close every remaining verification and reliability gap:

| # | Intelligent System | Exact Role in PAF SDD | Laptop Feasibility (`i3-4005U`) |
| :--- | :--- | :--- | :--- |
| **1** | **Unified Spec-Code GraphRAG + BM25** | Retrieves exact linked `HLR → LLR → LLD → Token → CPG Slice → Past Bug` context for any agent prompt, eliminating context bloat and hallucination while saving 70%+ tokens. | Pure SQLite FTS5 + Recursive CTEs (`< 5 MB` RAM, `< 15 ms` query) |
| **2** | **Design-by-Contract (DbC) & Property-Based Testing (PBT)** | Formal pre/post-conditions & invariants on critical APIs/state machines + automated randomized shrinking inputs to expose edge cases deterministic unit tests miss. | Pure-Python lightweight PBT engine (zero mandatory deps; optional `hypothesis`) |
| **3** | **Finite State Machine (FSM) & Lightweight Formal Model Checker** | Exhaustively verifies critical state machines (SDD stage transitions, Gmail OAuth lifecycle, HITL risk-tier approval, daemon recovery) have **zero deadlocks, unreachable states, or illegal bypasses**. | Pure-Python BFS/DFS state-space explorer (`< 10 ms` for 10K states; optional Z3 SMT) |
| **4** | **CPG-Scoped Differential Mutation Testing** | Injects targeted AST mutations (`<` vs `<=`, negated guards, dropped error checks) **strictly on modified CPG lines** so test suites are proven to catch real bugs—not just achieve fake line coverage. | Scoped strictly to git diff (`5–20` mutants, finishes in `< 8 s`) |
| **5** | **Causal Root-Cause & Counterfactual Engine** | Upgrades existing `fleet/core/observability.py` with Structural Causal Models (DAGs) to test whether a specific LLD/code change *caused* a RAM spike, latency increase, or error cluster vs. background Windows noise. | Pure-Python statistical causal graphs (`< 5 MB` RAM) |
| **6** | **Semantic Spec-Drift & Contract Verifier** | Continuously compares live AST, OpenAPI/REST routes, SQLite schemas, Design System tokens, and Offline Wiki against `specs/` to raise immediate alerts if code drifts from spec. | Pure-Python + SQLite CPG diff (`< 100 ms`) |
| **7** | **Epistemic Uncertainty & Confidence Calibrator** | Wraps GNN & RL predictions with calibrated confidence bounds (e.g., ensemble variance / conformal prediction). Low-confidence predictions automatically escalate to **HITL** instead of acting blindly. | Lightweight math (`< 1 ms` overhead) |

---

## 6. Runtime & Language Strategy: Python vs. Ultra-Lightweight Alternatives

You asked a critical architectural question: *"So far we have been implementing all code in Python — is there a better alternative, including hidden/advanced methods, to make the overall implementation lightweight, better quality, low resource usage, and very fast?"*

### 6.1 Current Machine & Baseline Audit
- **Installed Today**: `Python 3.14.7` (with native C **SQLite `3.50.4`**) and `Node.js`. No Rust, Go, Zig, or MSVC C++ compiler is currently installed.
- **Current PAF Reality**: Zero-dependency Python stdlib gives extraordinary portability and rapid iteration, and `Python 3.14.7` already unlocks major runtime speedups—**but** pure Python is slow and memory-heavy for tight graph traversals (CPG), matrix message-passing (GNN), and high-frequency file/AST scanning on a 2-core i3-4005U.

### 6.2 Comparative Evaluation of Alternatives

| Runtime / Approach | Idle RAM | Cold Start | Compute Speed | Dev Velocity | Windows Setup Friction | Best Role in PAF SDD |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Pure Python 3.14 (Optimized)** | ~35–55 MB | ~250 ms | 1x (baseline) | Highest | **Zero** (already installed) | Agent orchestration, REST glue, LLM/MCP routing, test suites |
| **Hidden Technique #1: SQLite 3.50.4 as Native C Compute Engine** | **~2–8 MB** | **< 5 ms** | **15–40x** (graph/search in C) | High | **Zero** (built into Python 3.14!) | CPG storage, Recursive CTE taint/blast-radius traversals, FTS5 GraphRAG |
| **Hidden Technique #2: Python 3.14 Deep Runtime Tuning** (`__slots__`, `array('f')`, `memoryview`, lazy imports, free-threaded `3.14t` readiness) | **-40% RAM** | **-50% startup** | **2–4x** | High | **Zero** | Lightweight CPU GNN (`< 80K` params), DSP, bounded ring buffers |
| **Rust + PyO3 (`maturin` native `.pyd` micro-kernel)** | **~3–10 MB** | **< 10 ms** | **20–80x** | Medium | Medium (requires `rustup` + VS Build Tools once) | Optional drop-in native accelerator for CPG parsing (`tree-sitter`), GNN SpMM, security/mutation scanner |
| **Go (Single-Binary Sidecar/Gateway)** | ~12–18 MB | ~15 ms | 15–30x | High | Low-Medium (`go` install) | Optional future HTTP/SSE gateway, file watcher, or MCP multiplexer |
| **Zig (Micro-Utilities)** | ~2–5 MB | ~5 ms | 30–80x | Lower | Medium | Niche ultra-tiny standalone CLI tools only (small AI ecosystem) |
| **Nuitka / `mypyc` (AOT Python → C)** | ~25–40 MB | ~80 ms | 2–5x | High | Medium-High (C compiler on Windows) | Optional compilation of hot typed Python modules (`fleet/core/*`) |
| **WebAssembly (WASM) / Browser Web Workers** | Isolated | ~20 ms | 10–25x | Medium | Zero (in browser) / Low (Wasmtime) | Offloading UI CPG visualizer, token linter, & sandboxed plugins |

### 6.3 Recommended Strategy: **Tiered Strangler-Fig Hybrid Architecture** (`HLR-RT-01` – `HLR-RT-03`)
A full rewrite out of Python would stall feature velocity and break PAF's zero-toolchain portability. Instead, we recommend a **3-Tier Progressive Architecture**:

- **HLR-RT-01 (Tier 1 — Immediate, Zero-Toolchain "Hidden C-Engine" Core)**:
  - Keep **Python 3.14** as the high-velocity orchestration layer, hardened with `__slots__`, lazy imports, `memoryview`/`array('f')` zero-copy buffers, and bounded ring buffers.
  - Offload **all CPG storage, multi-hop taint/blast-radius queries, and GraphRAG search** into compiled C inside **SQLite 3.50.4** (`WAL` + `PRAGMA mmap_size` + Recursive CTEs + `FTS5`) — getting C-level speed and `< 10 MB` RAM with **zero new installs**.
  - Offload heavy dashboard graph/token/audio compute to **Browser Web Workers + `Float32Array`**.
- **HLR-RT-02 (Tier 2 — Optional Rust + PyO3 Native Micro-Kernel Accelerator)**:
  - Define clean, strict Python/C-ABI boundary interfaces (`fleet/core/native_accel.py`) for the 4 hottest CPU kernels: (1) Incremental Multi-Language CPG Parser, (2) Sparse GNN Message Passing, (3) 12-Layer Security Pattern Scanner, and (4) Differential AST Mutator.
  - Ship pure-Python Tier-1 implementations first; when you opt in to installing Rust (`rustup`), compile the drop-in `paf_native.pyd` (Rust + PyO3) for **20–80x speedup** and **`< 10 MB` RAM** with automatic graceful fallback to Tier 1 on machines without Rust!
- **HLR-RT-03 (Tier 3 — Optional Rust/Go Daemon Gateway at Future Scale)**:
  - Only if PAF scales to 50+ concurrent real-time agents or requires `< 15 MB` total idle daemon RAM, strangler-fig the HTTP/SSE/File-Watcher front-door to a single Rust (`axum`) or Go binary communicating with Python agents over local IPC/MCP.

---

## 7. Native Antigravity Enforcement Hooks (With Claude Code Parity)

To guarantee SDD is **never bypassed** during day-to-day coding, PAF will implement native **Antigravity Lifecycle Hooks** in `.agents/hooks.json` (conforming strictly to Antigravity's `camelCase` protojson stdin/stdout contract), paired with workspace rules in `.agents/rules/sdd-constitution.md` and an on-demand skill in `.agents/skills/sdd-workflow/SKILL.md`.

### 7.1 Antigravity Hook Architecture (`.agents/hooks.json`) (`HLR-HOOK-01` – `HLR-HOOK-06`)

| Hook Event | Matcher | Purpose & Enforcement Behavior | Latency Budget | Claude Code Equivalent |
| :--- | :--- | :--- | :--- | :--- |
| **`SessionStart`** | *(all)* | Injects active SDD Constitution summary, active feature spec ID/stage (`specs/.active_spec.json`), Polar-Obsidian token reminder, and laptop resource ceiling via `injectSteps.systemMessage`. | `< 100 ms` | `SessionStart` |
| **`PreInvocation`** | *(all)* | Debounced on `invocationNum == 0` (via `artifactDirectoryPath/scratch/.sdd_hook_state.json`); warns agent if working tree has drifted from active spec or if TDD Red phase is incomplete. | `< 60 ms` | `UserPromptSubmit` |
| **`PreToolUse`** | `write_file\|edit_file` | **Hard SDD Gatekeeper**: (1) Blocks edits to `fleet/` if no approved spec (or Lite-SDD micro-spec) exists (`{"decision": "deny", "reason": "..."}`); (2) Prompts HITL (`{"decision": "ask"}`) if editing production code before a failing TDD test is registered; (3) Blocks raw secrets/PII & unapproved non-token hardcoded hex colors in UI files. | `< 120 ms` | `PreToolUse` (`Write\|Edit`) |
| **`PreToolUse`** | `run_command` | Blocks destructive commands (`git push --force`, `rm -rf`, unapproved service disables) or requires HITL `"force_ask"` for Medium/High/Very-High risk commands. | `< 80 ms` | `PreToolUse` (`Bash`) |
| **`PostToolUse`** | `write_file\|edit_file` | Incrementally re-parses ONLY the modified file into the SQLite CPG (`< 50 ms`), runs lightweight GNN defect & blast-radius scoring, and flags any Design System / Spec-Drift warning. | `< 150 ms` | `PostToolUse` (`Write\|Edit`) |
| **`Stop`** | *(all)* | **Definition-of-Done Enforcer**: Checks if production files were modified without running required TDD tests, updating traceability links, or passing static/security gates. If incomplete (and `continuationActive == false` to prevent loops), returns `{"decision": "continue", "reason": "..."}`. | `< 200 ms` | `Stop` |

- **HLR-HOOK-07 (Git Hook Defense-in-Depth)**: Mirror critical fast gates (`Spec Traceability Check`, `12-Layer Security Scanner`, `Design Token Lint`, `ISC 100%` pre-push) in `.git/hooks/` so even manual human edits or non-Antigravity IDEs respect SDD.
- **HLR-HOOK-08 (Fail-Safe & Override Auditability)**: All hook scripts must be pure-Python fast CLIs (`< 200 ms`), emit strict protojson, log every gate allow/deny/override into SQLite `sdd_hook_audit` (feeding Lead Indicators & RL), and allow an audited human emergency bypass (`--sdd-override="<reason>"`) recorded permanently.

---

## 8. Lead & Lag Indicators Architecture (Observability & Causal Integration)

All metrics shall stream into PAF's existing **Observability** tab (`fleet/core/observability.py`) for correlation, hypothesis testing, and causal analysis:

### 8.1 Lead Indicators (Predictive — Measured *Before* Release)

| Indicator ID | Lead Indicator | Target / Threshold | Signal & Proactive Action |
| :--- | :--- | :--- | :--- |
| **LEAD-01** | **Spec Completeness & UX 5-State Score** | `100%` before Stage 2 | Blocks design start if User Journeys, A11y, or Error/Empty states are missing |
| **LEAD-02** | **Bidirectional Traceability Ratio (`REQ → LLD → Test → Code`)** | `100%` | Detects orphan code ("unrequested scope creep") or untested requirements |
| **LEAD-03** | **TDD Red-First Compliance Rate** | `>= 95%` | Measures % of features where failing tests preceded implementation |
| **LEAD-04** | **Design System Token Adherence %** | `>= 99%` (0 raw hex drift) | Prevents Polar-Obsidian visual/theme fragmentation across all 6 themes |
| **LEAD-05** | **CPG Complexity & Coupling Delta** | `<= +10%` per PR; `0` new cycles | Catches architectural rot at LLD/Coding before merge |
| **LEAD-06** | **GNN Pre-Commit Defect Risk Score** | `< 0.35` (else HITL review) | Predicts high-risk subgraphs & recommends targeted extra tests |
| **LEAD-07** | **SDD Hook Gate First-Pass Rate** | `>= 85%` (trending up via RL) | Measures how cleanly agents follow SDD on first attempt |
| **LEAD-08** | **Tier-0 Zero-Token Compliance & Resource Headroom** | `\$0.00` local; `< 0.1%` idle CPU | Prevents laptop slowdown or accidental cloud API cost spikes |

### 8.2 Lag Indicators (Outcome-Based — Measured *At/After* Verification & Live Use)

| Indicator ID | Lag Indicator | Target / Threshold | Causal Feedback Into RL & SDD |
| :--- | :--- | :--- | :--- |
| **LAG-01** | **Escaped Defect Rate (Post-Release Bugs / Feature)** | `0` Critical/High; `< 0.05` total | Negative RL reward; auto-generates regression test + updates GNN defect labels |
| **LAG-02** | **Mandatory Integration Seam Coverage (`ISC%`)** | `100.0%` (`N/N` seams, APIs, Agents) | Hard release blocker |
| **LAG-03** | **Differential Mutation Kill Score** | `>= 85%` on modified CPG slices | Proves test suite catches real logic bugs, not shallow coverage |
| **LAG-04** | **Security & Compliance Gate Score** | `100/100` (`0` findings, `0` non-OSI deps) | Hard release blocker |
| **LAG-05** | **Mean Time to Detect / Self-Heal (`MTTD / MTTH`)** | `MTTD < 10 min`; Low-Risk `MTTH < 60 s` | Validates `ProactiveFleetGuardian` + CPG root-cause correlation |
| **LAG-06** | **User Journey Success & HITL Approval Rate** | `>= 95%` UJ success; `>= 90%` HITL accept | Measures real UX quality & autonomous recommendation relevance |
| **LAG-07** | **Laptop Hardware Health & Footprint** | Idle CPU `<= 1%`; AFCC RAM `<= 120 MB` | Enforces i3-4005U sustainability across long sessions |
| **LAG-08** | **RL Cumulative Engineering Reward Trend** | Strictly positive 30-day slope | Confirms recursive self-improvement is compounding real quality |

---

## 9. Legal, Regulatory Compliance & Risk-Protection Framework

### 9.1 Mandatory Legal & Compliance Gates Built Into SDD (`HLR-LEG-01` – `HLR-LEG-04`)
- **HLR-LEG-01 (OSI Permissive License & Clean-Room Gate)**: Automated check at Stage 4 (LLD) and Stage 8 (Release) enforcing 100% OSI permissive commercial-safe licenses (`Apache-2.0`, `MIT`, `BSD-2/3-Clause`, `ISC`, `PSF-2.0`, `SIL OFL-1.1`). Explicitly blocks viral/copyleft (GPL/AGPL), non-commercial (CC-BY-NC), or non-compete licenses, and auto-updates `NOTICE`, `THIRD_PARTY_NOTICES.md`, and a CycloneDX SBOM.
- **HLR-LEG-02 (AI Code Provenance & IP Hygiene)**: Tracks whether each spec/code module was human-authored, AI-assisted, or derived from clean-room mathematical/scientific literature, preserving clear copyright attribution and avoiding verbatim copying of third-party code.
- **HLR-LEG-03 (Privacy-by-Design & Regulatory Alignment)**:
  - **India DPDP Act 2023**: Local-first storage, DPAPI/AES-256-GCM encryption at rest, zero unconsented PII transmission, explicit purpose limitation, and audit logs for security safeguards (Rule 6) & incident detection (Rule 7).
  - **EU AI Act & GDPR**: Risk-tier classification baked into every agent/spec, mandatory **Human-in-the-Loop (HITL)** for Medium/High/Very-High impact actions, full decision transparency & explainable logs, and data minimization.
- **HLR-LEG-04 (Prominent Multi-Surface User-Risk Disclaimer, Non-Indemnity & Mandatory Weekly Re-Acknowledgment Enforcement)**: Every distribution surface (`LICENSE`, `DISCLAIMER.md`, `README.md`, Offline Wiki, CLI banner, and AFCC UI permanent footer + **mandatory click-wrap acknowledgment modal re-triggered on first run, on any disclaimer version change, AND at least once every 7 days / 168 hours minimum**) MUST display and enforce the standardized **Use-At-Your-Own-Risk & Zero-Indemnity Disclaimer** below, recording each timestamped user acknowledgment in SQLite.

### 9.2 Proposed Maximum-Protection Legal Disclaimer Text (`DISCLAIMER.md` & UI Notice)

> [!CAUTION]
> **IMPORTANT LEGAL NOTICE — USE AT YOUR OWN RISK, NO WARRANTY, LIMITATION OF LIABILITY & NO INDEMNITY**
>
> 1. **"AS-IS" & "AS-AVAILABLE" PROVISION**: This software ("Personal Agentic Fleet" / "AFCC"), including all source code, specifications, scripts, Graph Neural Networks, Code Property Graphs, Recursive Learning models, autonomous agents, hooks, optimizations, and documentation (collectively, the "Software"), is provided strictly **"AS IS"** and **"AS AVAILABLE"**, with **ALL FAULTS** and **WITHOUT WARRANTY OF ANY KIND**, whether express, implied, statutory, or otherwise—including, without limitation, any implied warranties of merchantability, fitness for a particular purpose, accuracy, reliability, non-infringement, quiet enjoyment, or uninterrupted/error-free operation.
> 2. **100% ASSUMPTION OF RISK BY USER**: You acknowledge that the Software incorporates heuristic, probabilistic, autonomous, and AI-assisted systems capable of modifying files, executing commands, managing processes/services, and interacting with third-party APIs. **YOU ASSUME 100% OF THE SOLE AND EXCLUSIVE RISK** arising from installing, configuring, running, modifying, or relying upon the Software or any of its outputs, actions, recommendations, or automations.
> 3. **COMPLETE EXCLUSION OF LIABILITY & ZERO INDEMNITY**: To the **maximum extent permitted by applicable law**, in no event shall the author(s), copyright holder(s), maintainer(s), or contributor(s) ("Licensor") be liable to you or any third party for any direct, indirect, incidental, special, exemplary, punitive, or consequential damages whatsoever—including loss of data, loss of profits, business interruption, system/hardware failure, unauthorized account/API actions, security breaches, or regulatory fines—arising out of or in any way connected with the Software, even if advised of the possibility of such damages. **THE LICENSOR BEARS ZERO INDEMNIFICATION OBLIGATION OF ANY KIND**, and you expressly waive any right to seek indemnity, contribution, reimbursement, or legal defense from the Licensor.
> 4. **USER INDEMNIFICATION & REGULATORY RESPONSIBILITY**: To the maximum extent permitted by applicable law, if you deploy, redistribute, or use this Software (including for third parties or commercial operations), **you solely assume all legal and regulatory responsibilities** (including under India's DPDP Act, EU AI Act, GDPR, or local laws) and agree to defend, indemnify, and hold harmless the Licensor from any claims, liabilities, damages, fines, or expenses arising from your use, misuse, modification, or deployment of the Software.
> 5. **NO PROFESSIONAL ADVICE**: Nothing in the Software constitutes legal, financial, medical, security, or professional engineering advice. Always verify critical actions independently and maintain offline backups.

> [!NOTE]
> **Honest Legal Engineering Note (For Your Real-World Protection)**:
> The language above provides the **strongest legally enforceable shield available** under Apache-2.0 (§7–§8) and open-source software law. However, as an AI engineering assistant (not a licensed attorney), I must be completely transparent with you: **no written disclaimer in the world can legally guarantee "100% absolute immunity" against non-waivable statutory liabilities in every jurisdiction** (for instance, courts in India, the EU, and the US generally refuse to enforce waivers for intentional fraud, willful misconduct, or non-delegable statutory Data Fiduciary obligations if you run a commercial SaaS for external customers). To maximize your real-world protection close to 100%, we pair this disclaimer with: (a) **technical HITL guardrails** on all Medium/High/Very-High risk actions, (b) **first-run explicit user acknowledgment logging**, (c) **attorney review** if you ever commercialize or distribute to external organizations, and (d) **separate legal entity isolation (e.g., LLC/Pvt Ltd)** if distributing commercially.

---

## 10. Locked Architectural Decisions (Approved 2026-12-20)

All 5 Gate-1 HLR decisions have been reviewed and locked by the user:

1. **SDD Enforcement Strictness — LOCKED: Option A**:
   - Strict 10-stage SDD for all new features/enhancements + **Lite-SDD Micro-Spec** lane for tiny deterministic bug fixes (`<= 2` files, `<= 30` LOC, zero new APIs/UI surfaces) + audited emergency override.
2. **Runtime & Language Tier — LOCKED: Option B (Day-1 Native Rust + PyO3 + SQLite 3.50.4 C-Engine)**:
   - Install Rust (`rustup`) and build the performance-critical SDD micro-kernel natively in **Rust + PyO3** (`paf_sdd_core` `.pyd`, compiled against Python 3.14 Stable `abi3-py310` for forward compatibility and `< 10 MB` RAM) alongside **SQLite 3.50.4** (WAL + Recursive CTEs + FTS5), with a deterministic pure-Python parity fallback so tests/Linux portability remain unbreakable.
3. **Antigravity Hook Enforcement Mode — LOCKED: Option A (Audit-Warn → Hard-Gate)**:
   - Deploy `.agents/hooks.json` initially in `audit_warn` mode (verifying `< 200 ms` hook latency and zero false blocks across initial tasks) with a 1-setting switch (`mode: "hard_gate"`) promoting `PreToolUse` (`"deny"` / `"ask"`) and `Stop` (`"continue"`) to hard enforcement.
4. **First Pilot Feature Through Full SDD — LOCKED: Option A (Dogfooding the SDD Engine Itself)**:
   - Build the **PAF SDD Engine** (Spec Registry, Rust+SQLite CPG, Lightweight CPU GNN, RL Reward Ledger, 7 Synergistic Intelligent Systems, Antigravity Hooks, SDD Cockpit UI tab, and Weekly Legal Acknowledgment Gate) step-by-step through our own SDD pipeline (`HLR → LLR → HLD → LLD → TDD → Code → Verify`).
5. **Legal Disclaimer Placement & Cadence — LOCKED: Full Multi-Surface + Mandatory Weekly (`<= 7 Days`) Re-Acknowledgment**:
   - Deploy `DISCLAIMER.md` + `README.md` + `LICENSE` notice + Offline Wiki + CLI banner + AFCC Dashboard permanent footer + **Blocking Click-Wrap Legal Acknowledgment Modal** triggered on first run, on any disclaimer SHA-256 hash change, and **automatically re-triggered every 7 days (`<= 168 hours`) at a minimum**.
