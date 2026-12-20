# High-Level Design (HLD v1.0): Spec-Driven Development (SDD) Engine & Governance Suite

> [!IMPORTANT]
> **Document Status**: **APPROVED & BASELINED (Stage 3 — HLD v1.0 Locked on 2026-12-20)**  
> **Parent Baselines**:
> - Stage 1 HLR: [01_HLR_UX.md](01_HLR_UX.md) (`APPROVED & BASELINED`)
> - Stage 2 LLR: [02_LLR.md](02_LLR.md) (`APPROVED & BASELINED`)
> **Pilot ID**: `SDD-PILOT-001` (Dogfooding the PAF SDD Engine & Governance Suite)  
> **Active Next Stage**: Stage 4 — Low-Level Design (`sdd_lld_v1.md`).

---

## 1. C4 System & Container Architecture

To meet the strict Intel Core i3-4005U constraints (`<= 25 MB` added RAM, `0.0%` hidden-tab CPU, `< 150 ms` hook latency, `\$0.00 / 0 cloud tokens`) while delivering native CPG/GNN performance, the SDD Engine is partitioned into **5 loosely coupled containers**:

```mermaid
flowchart TD
    subgraph HookPlane["1. Antigravity & Git Enforcement Plane"]
        HJSON[".agents/hooks.json (5 Lifecycle Events)"]
        HRULE[".agents/rules/sdd-constitution.md"]
        HSKILL[".agents/skills/sdd-workflow/SKILL.md"]
        GHOOK[".git/hooks/pre-commit & pre-push"]
    end

    subgraph UXPlane["2. Polar-Obsidian UX, Voice & Legal Plane"]
        COCKPIT["SDD Cockpit Tab (fleet/web/static/js/sdd.js)"]
        LMODAL["Weekly <=7-Day Blocking Legal Modal & Footer"]
        DTOK["Canonical Token Registry (design_tokens.json)"]
        VOICE["Mahadev Voice & Ctrl+K Omnibar Intents"]
    end

    subgraph PyPlane["3. Python 3.14 SDD Orchestration & 7-Systems Plane (fleet/sdd/)"]
        HRUN["Hook Runner CLI (hook_runner.py)"]
        SM["10-Stage SDD & Lite-SDD State Machine"]
        RL["RL Contextual Bandit, Reward Shaper & Safety Guard"]
        SYS7["7 Intelligent Systems (GraphRAG, DbC/PBT, FSM, Mutation, Causal, Drift, Conformal)"]
        SAPI["SDD & Legal REST Router (fleet/api/sdd_api.py)"]
        BRIDGE["Native FFI Bridge + Pure-Python Parity Fallback"]
    end

    subgraph RustPlane["4. Day-1 Native Rust + PyO3 Micro-Kernel (rust/paf_sdd_core)"]
        RCPG["Fast Multi-Lang 6-Layer CPG Extractor"]
        RGNN["2-Layer Edge-Conditioned GraphSAGE (<32K Params)"]
        RMUT["Diff-Scoped AST/Token Mutant Generator"]
        RSCAN["Single-Pass Design-Token & Secret Scanner"]
    end

    subgraph StoragePlane["5. Dual-SQLite 3.50.4 Storage Topology"]
        MEMDB["fleet_memory.db (SDDMixin: Specs, Gates, RL, Hook Audit, HMAC Legal Acks)"]
        CPGDB["sdd_cpg_cache.db (Internal SSD WAL: CPG Nodes/Edges + Recursive CTEs + FTS5)"]
        SPECS["specs/<SPEC-ID>/* & DISCLAIMER.md (Git-Tracked Truth)"]
    end

    HJSON --> HRUN
    GHOOK --> HRUN
    HRUN --> SM
    HRUN --> BRIDGE
    COCKPIT --> SAPI
    LMODAL --> SAPI
    VOICE --> SAPI
    SAPI --> SM
    SAPI --> RL
    SAPI --> SYS7
    SM --> SPECS
    SM --> MEMDB
    RL --> MEMDB
    SYS7 --> CPGDB
    SYS7 --> BRIDGE
    BRIDGE --> RCPG
    BRIDGE --> RGNN
    BRIDGE --> RMUT
    BRIDGE --> RSCAN
    RCPG --> CPGDB
    RGNN --> CPGDB
```

---

## 2. Key Architectural Decisions & Rationale

### 2.1 Dual-SQLite Database Partitioning (`fleet_memory.db` vs. `sdd_cpg_cache.db`)
- **Problem**: PAF's primary database (`fleet_memory.db`) stores irreplaceable user tasks, health records, email classifications, and vault metadata (and participates in `C:\ ↔ Z:\` WAL durability). A 6-layer CPG across ~400 files holds `40,000–80,000` regenerable AST/CFG/DDG nodes and edges that mutate on every `PostToolUse` file save.
- **Architectural Solution**:
  1. **`fleet_memory.db` (`SDDMixin` in `fleet/core/db/sdd.py`)**: Stores *only* compact, authoritative, audit-critical records (`sdd_specs`, `sdd_gate_approvals`, `sdd_rl_episodes`, `sdd_hook_audit`, `legal_acknowledgments`) — `< 1 MB` total, zero WAL churn.
  2. **`sdd_cpg_cache.db` (Dedicated Local SSD Graph Cache)**: Stores regenerable `cpg_files`, `cpg_nodes`, `cpg_edges`, `cpg_fts` (`FTS5`), and `gnn_weights` with `PRAGMA journal_mode = WAL`, `PRAGMA synchronous = NORMAL`, and `PRAGMA cache_size = -4000` (`~4 MB` RAM cap). Isolated automatically under `DATA_DIR / "test_user"` whenever `FLEET_TEST_MODE=1`.

### 2.2 Zero-MSVC-Bloat Native Rust + PyO3 Boundary (`rust/paf_sdd_core`)
- **Toolchain & Linking**: Uses `rustup` (`stable-x86_64-pc-windows-gnu`) + lightweight GNU/Zig linker + `pyo3` (`features = ["extension-module", "abi3-py310"]`). PyO3's Windows `raw-dylib` binds directly to `python3.dll` at runtime without needing 6 GB Visual Studio C++ Build Tools, producing a single `< 2.5 MB` `paf_sdd_core.pyd` compatible with `Python 3.10–3.14+`.
- **GIL Release & Zero-Copy Batching**: Heavy calls (`extract_cpg_fast`, `gnn_forward_and_explain`, `generate_diff_mutants`, `scan_design_tokens_and_secrets`) cross the FFI boundary **once per batch/file** (never per AST node!) and release the Python GIL (`py.allow_threads(...)`) so `Python 3.14` background daemon threads never stall.
- **Resilient Parity Fallback**: `fleet/sdd/native_bridge.py` wraps `paf_sdd_core` with an identical pure-Python fallback implementation so Linux CI containers or fresh checkouts work even prior to wheel build, while `REQ-RT-001` verifies native Rust is active on your laptop (`backend_kind() == "rust_native_pyo3"`).

### 2.3 Progressive Antigravity Hook Enforcement (`audit_warn` → `hard_gate`)
- `.agents/hooks.json` invokes a dedicated fast entry point (`python -X utf8 -m fleet.sdd.hook_runner`) that imports **only** stdlib + `native_bridge` + `sqlite3` (bypassing full `fleet.server` imports!) so cold process startup + check completes in **`< 90 ms`** (well inside the `150 ms` p95 budget).

---

## 3. Core End-to-End Sequence Flows

### 3.1 Antigravity Hook Lifecycle During Spec-Driven Coding

```mermaid
sequenceDiagram
    participant Dev as User / Antigravity Agent
    participant AGY as Antigravity Hook Engine
    participant Hook as fleet.sdd.hook_runner
    participant Rust as paf_sdd_core.pyd (Rust)
    participant DB as Dual-SQLite (Memory + CPG)

    AGY->>Hook: SessionStart (stdin camelCase JSON)
    Hook->>DB: Read active spec, hook mode & 7-day Legal Ack status
    Hook-->>AGY: {"injectSteps": [{"systemMessage": {"systemMessage": "..."}}]}

    Dev->>AGY: Proposes edit_file on fleet/api/foo_api.py
    AGY->>Hook: PreToolUse (edit_file)
    Hook->>DB: Verify APPROVED/FROZEN spec + TDD_RED test + Token/Secret scan
    alt Violation & mode == hard_gate
        Hook-->>AGY: {"decision": "deny", "reason": "Missing FROZEN_DESIGN or failing @req test"}
    else Valid or mode == audit_warn
        Hook->>DB: Log audit entry in sdd_hook_audit
        Hook-->>AGY: {"decision": "allow"}
        AGY->>AGY: Apply edit_file
        AGY->>Hook: PostToolUse (edit_file)
        Hook->>Rust: extract_cpg_fast + gnn_forward_and_explain (<25ms)
        Rust-->>Hook: Updated CPG delta + GNN risk score & top-3 edges
        Hook->>DB: Upsert cpg_nodes/cpg_edges & GNN score
        Hook-->>AGY: {}
    end

    AGY->>Hook: Stop (terminationReason="NO_TOOL_CALL", continuationActive=false)
    Hook->>DB: Check Gate 7 verification & traceability on dirty files
    alt Incomplete & mode == hard_gate
        Hook-->>AGY: {"decision": "continue", "reason": "Run required @req tests & traceability check"}
    else Complete
        Hook-->>AGY: {"decision": "allow"}
    end
```

### 3.2 Mandatory Weekly (`<= 7 Days`) Blocking Legal Click-Wrap Re-Acknowledgment

```mermaid
sequenceDiagram
    participant UI as AFCC Browser UI (core.js / sdd.js)
    participant API as fleet/api/sdd_api.py
    participant Vault as crypto_vault (HMAC-SHA256)
    participant DB as fleet_memory.db (legal_acknowledgments)

    UI->>API: GET /api/legal/status (on page load & tab visibilitychange)
    API->>API: Hash DISCLAIMER.md (SHA-256)
    API->>DB: Fetch latest legal_acknowledgments row
    API->>Vault: Verify row HMAC signature & check (now < expires_at_utc [<=168h]) & hash match
    alt Never Acked OR >= 7 Days Elapsed OR Disclaimer Hash Changed OR HMAC Invalid
        API-->>UI: {is_valid: false, reason: "weekly_expired", disclaimer_markdown: "..."}
        UI->>UI: Render Blocking z-99999 Modal (disable Esc / backdrop dismiss)
        UI->>API: POST /api/legal/acknowledge {accepted: true, disclaimer_sha256: "..."}
        API->>Vault: Sign (sha256 | ack_utc | exp_utc=+7d) with local vault HMAC key
        API->>DB: INSERT immutable legal_acknowledgments row
        API-->>UI: {is_valid: true, expires_at_utc: "+7d", days_remaining: 7.0}
        UI->>UI: Unlock UI & update permanent footer badge
    else Valid (< 7 Days & Matching Hash & Valid HMAC)
        API-->>UI: {is_valid: true, days_remaining: X}
        UI->>UI: Update permanent footer ("Legal Ack: Valid • Xd left")
    end
```

---

## 4. Empirical Blast-Radius Analysis Across Existing PAF Codebase

Performing Stage-3 blast-radius mapping across the live `0001 - Test` codebase identifies the exact touchpoints—isolating 90%+ of new logic inside `fleet/sdd/` and `rust/paf_sdd_core/` so regression risk on existing agents is minimized:

| Subsystem | New / Modified Files | Exact Seam & Blast-Radius Mitigation |
| :--- | :--- | :--- |
| **Native Rust Crate** *(New)* | `rust/paf_sdd_core/Cargo.toml`, `rust/paf_sdd_core/src/*.rs` | Completely isolated native crate; exports `paf_sdd_core.pyd` via `abi3-py310` |
| **SDD Core Package** *(New)* | `fleet/sdd/__init__.py`, `native_bridge.py`, `spec_engine.py`, `cpg_store.py`, `gnn_engine.py`, `rl_engine.py`, `intelligent_systems.py`, `design_token_linter.py`, `legal_gate.py`, `hook_runner.py`, `cli.py` | Self-contained package; zero circular imports into `fleet.server` |
| **Database Layer** *(Modified + New Mixin)* | `fleet/core/db/sdd.py` *(new)*, `fleet/core/db/__init__.py`, `fleet/core/database.py` | Adds `SDDMixin` to `FleetDatabase` MRO cleanly alongside existing 7 mixins |
| **REST API Layer** *(New + Router Mount)* | `fleet/api/sdd_api.py` *(new)*, `fleet/server.py` | Mounts `sdd_router` via `api_router.include_router(sdd_router)`; auto-discovered by `discover_fleet_feature_domains()` (`14/14` API routers!) |
| **Frontend & Design System** *(New + Builder Wire)* | `fleet/web/design_tokens.json` *(new)*, `fleet/web/static/js/sdd.js` *(new)*, `fleet/web/builder.py`, `fleet/web/templates/dashboard.html`, `fleet/web/static/css/dashboard.css` | **Critical Blast-Radius Catch**: Must register `"sdd.js"` in `JS_LOAD_ORDER` inside [builder.py](../../fleet/web/builder.py) so standalone `HTML_PAGE` bundling & mtime cache invalidation stay 100% intact! |
| **Voice, Guardian, Obs & Wiki** *(Modified)* | `fleet/core/omnibar_dispatcher.py`, `fleet/core/proactive_guardian.py`, `fleet/core/observability_brain.py`, `fleet/core/offline_wiki.py` | Adds zero-token Mahadev voice SDD intents, Guardian Pillar 1 SDD/Legal drift check, Causal DAG hook-in, and Offline Wiki `DISCLAIMER.md` inclusion |
| **Antigravity Customizations & Legal Docs** *(New + Modified)* | `.agents/hooks.json`, `.agents/rules/sdd-constitution.md`, `.agents/skills/sdd-workflow/SKILL.md`, `DISCLAIMER.md`, `README.md`, `NOTICE`, `THIRD_PARTY_NOTICES.md`, `specs/CONSTITUTION.md` | Progressive disclosure (`< 4 KB` rule) preserves Antigravity's `20,000`-token rule budget |
| **Mandatory Integration Gate** *(Modified)* | `fleet/tools/integration_coverage.py`, `tests/test_mandatory_fleet_integrations.py` | Registers **Seam #30** (`sdd_engine_cpg_gnn_rl_hooks_and_weekly_legal_gate`) covering `fleet.api.sdd_api` (`30/30 = 100.0%` ISC) |

---

## 5. High-Level Interface & Contract Summary

### 5.1 REST API Endpoints (`fleet/api/sdd_api.py`)
| Method & Route | Purpose | Latency Target |
| :--- | :--- | :--- |
| `GET /api/sdd/status` | Active spec state, stage progress, Rust backend health, hook mode (`audit_warn`/`hard_gate`), CPG stats, GNN top risks | `< 40 ms` |
| `POST /api/sdd/specs` | Create/register a `full_sdd` or `lite_sdd` spec package under `specs/<SPEC-ID>/` | `< 60 ms` |
| `POST /api/sdd/gate_approve` | Record HITL gate approval / revision request / emergency override transition | `< 40 ms` |
| `POST /api/sdd/cpg_query` | Run blast-radius, missing-seam discovery, architectural cycle check, or GraphRAG query | `< 35 ms` |
| `POST /api/sdd/analyze` | Trigger incremental CPG + GNN 7-stage risk + Spec-Drift + Design-Token scan | `< 120 ms` |
| `POST /api/sdd/hook_mode` | Toggle `.agents/hooks.json` policy between `"audit_warn"` and `"hard_gate"` (HITL audited) | `< 30 ms` |
| `GET /api/sdd/metrics` | Return all 16 Lead (`LEAD-01..08`) & Lag (`LAG-01..08`) indicators + RL episode summary | `< 60 ms` |
| `GET /api/legal/status` | Evaluate 7-day (`168h`) TTL + `DISCLAIMER.md` SHA-256 + HMAC validity | `< 15 ms` |
| `POST /api/legal/acknowledge` | Record explicit user click-wrap acceptance + mint new 7-day HMAC-signed record | `< 25 ms` |

### 5.2 Mahadev Voice & `Ctrl+K` Omnibar Grammar (`0` Cloud Tokens)
- `"Mahadev check SDD status"` / `"SDD report"` → `sdd:status`
- `"Mahadev run CPG blast radius"` / `"scan spec drift"` → `sdd:analyze`
- `"Mahadev show legal status"` → `legal:status`
- Keyboard shortcut: `Alt+Shift+S` (opens **SDD Cockpit** tab; discoverable in `Alt` X-Ray overlay).

---

## 6. STRIDE Security, Privacy & Anti-Reward-Hacking Threat Model

| Threat Category | Concrete Attack / Failure Vector | Architectural Mitigation in HLD |
| :--- | :--- | :--- |
| **Spoofing / Tampering** | Manual SQLite edit to `legal_acknowledgments.expires_at_utc` or `sdd_gate_approvals` to bypass weekly legal ack or HITL gates | Every legal ack & gate approval row is **HMAC-SHA256 signed** via `fleet/core/crypto_vault.py`; invalid HMAC immediately forces re-acknowledgment / invalidates gate (`REQ-LEG-002`, `REQ-CORE-004`). |
| **Repudiation** | Silent hook bypass or unrecorded spec override | Immutable append-only `sdd_hook_audit` ledger records timestamp, tool name, decision, spec ID, and override reason. |
| **Information Disclosure** | CPG or GraphRAG indexing raw secrets/tokens or leaking user PII off-device | Zero network sockets (`100%` local SQLite); `scan_design_tokens_and_secrets` redacts secret literals before CPG snippet storage; `sdd_cpg_cache.db` lives inside ACL-hardened `%LOCALAPPDATA%` vault. |
| **Denial of Service (i3-4005U)** | Runaway Recursive CTE on cyclic call graph, huge file AST explosion, or infinite `Stop` hook loop | SQLite CTE depth hard-capped (`depth <= 12`) with `DISTINCT` cycle breaking; files `> 2 MB` skipped from deep PDG; `Stop` hook checks `continuationActive == true` to guarantee at-most-once continuation (`REQ-HOOK-001`). |
| **Elevation of Privilege / RL Reward Hacking** | RL policy attempting to weaken `100%` ISC, relax 12-Layer Security Scanner, or self-approve HITL gates to maximize scalar reward | `RLSafetyGuard` freezes governance invariants as read-only constants outside RL action space; RL rule-tuning outputs are strictly non-executable HITL proposals (`REQ-RL-002`). |
| **FFI Memory Safety** | Memory corruption across Python 3.14 ↔ Rust `.pyd` boundary | Zero raw pointer arithmetic outside PyO3's safe macro wrappers (`#![deny(unsafe_op_in_unsafe_fn)]`), bounded vector sizes, and `cargo test` fuzz/property checks. |

---

## 7. Hardware Resource Budget Partition on Intel Core i3-4005U

| Container | Idle CPU | Active Peak Latency | Resident RAM Ceiling |
| :--- | :--- | :--- | :--- |
| `paf_sdd_core.pyd` (Rust static code + `<32K` GNN weights) | `0.0%` | `< 25 ms` / file | `~3.5 MB` |
| `sdd_cpg_cache.db` (`cache_size = -4000` WAL) | `0.0%` | `< 20 ms` / 10-hop CTE | `<= 6.0 MB` |
| `fleet/sdd/*` Python modules + `SDDMixin` | `0.0%` | `< 40 ms` / API call | `~5.5 MB` |
| `sdd.js` + Blocking Legal Modal (`document.hidden` aware) | `0.0%` | `< 16 ms` DOM paint | `~2.5 MB` |
| **Total Added Footprint** | **`0.0%` idle** | **`< 150 ms` hook p95** | **`~17.5 MB` (`<= 25 MB` NFR ceiling)** |

---

## 8. Upward Traceability (`LLR v1.0 → HLD v1.0`)

- `REQ-CORE-001..004` → Container 3 (`spec_engine.py`) + Container 5 (`SDDMixin`, `specs/`)
- `REQ-UX-001..003`, `REQ-DS-001..002` → Container 2 (`sdd.js`, `design_tokens.json`, Legal Modal, Voice/Shortcuts) + Container 4 (`RSCAN`)
- `REQ-RT-001..003` → Container 4 (`rust/paf_sdd_core`) + Container 3 (`native_bridge.py`) + Container 5 (Dual-SQLite)
- `REQ-CPG-001..002` → Container 4 (`RCPG`) + Container 5 (`sdd_cpg_cache.db` Recursive CTEs)
- `REQ-GNN-001..003` → Container 4 (`RGNN`) + Container 3 (`gnn_engine.py`)
- `REQ-RL-001..002` → Container 3 (`rl_engine.py` + `RLSafetyGuard`) + Container 5 (`sdd_rl_episodes`)
- `REQ-SYS-001..007` → Container 3 (`intelligent_systems.py` + `observability_brain.py` bridge) + Container 4 (`RMUT`)
- `REQ-HOOK-001..002` → Container 1 (`.agents/hooks.json`, rules, skills, git hooks) + Container 3 (`hook_runner.py`)
- `REQ-MET-001..002` → Container 3 (`sdd_api.py`, `proactive_guardian.py`) + Seam #30 (`integration_coverage.py`)
- `REQ-LEG-001..003` → Container 2 (7-Day Modal + Footer) + Container 3 (`legal_gate.py`) + `DISCLAIMER.md` / SBOM / Offline Wiki

---

## 9. Gate 3 Review Confirmation (Before Stage 4: Low-Level Design)

Please review **HLD v1.0** and confirm:
1. Do you approve the **Dual-SQLite Storage Split** (keeping user data in `fleet_memory.db` ultra-clean while isolating high-churn CPG/GraphRAG nodes in local `sdd_cpg_cache.db`)?
2. Do you approve the **5-Container Architecture, Sequence Flows, and STRIDE/HMAC Security Controls** to advance to **Stage 4: Low-Level Design (LLD v1.0 — Design Freeze)**?
