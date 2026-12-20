# Low-Level Design (LLD v1.0 — Design Freeze): Spec-Driven Development (SDD) Engine & Governance Suite

> [!IMPORTANT]
> **Document Status**: **FROZEN & BASELINED (Stage 4 — LLD v1.0 / HITL Gate 2 Locked on 2026-12-20)**  
> **Parent Baselines**:
> - Stage 1 HLR: [01_HLR_UX.md](01_HLR_UX.md) (`APPROVED & BASELINED`)
> - Stage 2 LLR: [02_LLR.md](02_LLR.md) (`APPROVED & BASELINED`)
> - Stage 3 HLD: [03_HLD.md](03_HLD.md) (`APPROVED & BASELINED`)
> **Next Step Upon Approval**: **HITL Gate 2 (Design Freeze)** closes the specification phase and unlocks **Stage 5 (TDD Red Phase)** followed by **Stage 6 (Rust Toolchain Setup + Native `.pyd` Build + Python/UI Coding)** and **Stage 7 (Verification Gates)**.

---

## 1. Exact File Change Map (100% Bounded Implementation Scope)

### 1.1 New Files to Create (22 Files)
| File Path | Responsibility | Traces To |
| :--- | :--- | :--- |
| `DISCLAIMER.md` | Canonical 5-clause Use-At-Your-Own-Risk, AS-IS, Zero-Warranty & Zero-Indemnity legal notice | `REQ-LEG-001` |
| `specs/CONSTITUTION.md` | Immutable PAF SDD Constitution (i3-4005U budgets, `\$0.00` Tier-0, Polar-Obsidian, OSI-only, HITL tiers) | `REQ-CORE-001` |
| `specs/SDD-PILOT-001/manifest.json` & `01..04_*.md` | Dogfooded canonical repo spec package for `SDD-PILOT-001` | `REQ-CORE-001..003` |
| `rust/paf_sdd_core/Cargo.toml` | Rust crate config (`pyo3` `0.24+` with `abi3-py310` + `extension-module`, `serde`, `serde_json`, `sha2`) | `REQ-RT-001`, `REQ-LEG-003` |
| `rust/paf_sdd_core/src/lib.rs` | PyO3 FFI module (`extract_cpg_fast`, `gnn_forward_and_explain`, `generate_diff_mutants`, `scan_design_tokens_and_secrets`) | `REQ-RT-001..002`, `REQ-CPG-001`, `REQ-GNN-001` |
| `fleet/sdd/__init__.py` | Public SDD facade & `@req("REQ-...")` / `@contract(...)` decorators | `REQ-CORE-003`, `REQ-SYS-002` |
| `fleet/sdd/native_bridge.py` | Loads native `paf_sdd_core.pyd` (`rust_native_pyo3`) with bit-compatible pure-Python fallback | `REQ-RT-001..002` |
| `fleet/sdd/spec_engine.py` | 10-stage SDD + Lite-SDD (`<=2` files, `<=30` LOC) state machine, traceability matrix, HMAC emergency override | `REQ-CORE-001..004` |
| `fleet/sdd/cpg_store.py` | Local SSD `sdd_cpg_cache.db` manager: 6-layer upsert, Recursive CTE blast radius, seam discovery, cycle check, FTS5 | `REQ-RT-003`, `REQ-CPG-001..002`, `REQ-SYS-001` |
| `fleet/sdd/gnn_engine.py` | 2-layer Edge-Conditioned GraphSAGE (`<=32K` params), 7-stage heads, top-3 causal attribution, online CPU training | `REQ-GNN-001..003` |
| `fleet/sdd/rl_engine.py` | Contextual Bandit (UCB1/Thompson), Potential-Based Reward Shaper $R \in [-10, +10]$, `RLSafetyGuard` frozen invariants | `REQ-RL-001..002` |
| `fleet/sdd/intelligent_systems.py` | Systems #1–#7: GraphRAG+BM25, DbC+PBT Shrinker, FSM Model Checker, Diff Mutator, Causal DAG, Spec-Drift, Conformal Calibrator | `REQ-SYS-001..007` |
| `fleet/sdd/design_token_linter.py` | Syncs `dashboard.css` → `fleet/web/design_tokens.json` (W3C DTCG) & validates HTML/CSS/JS token compliance | `REQ-DS-001..002` |
| `fleet/sdd/legal_gate.py` | 6-surface disclaimer verifier, 7-day (`604,800 s`) HMAC-SHA256 click-wrap gate, OSI license & CycloneDX SBOM auditor | `REQ-LEG-001..003` |
| `fleet/sdd/hook_runner.py` | Ultra-fast (`<90 ms`) Antigravity `camelCase` protojson lifecycle hook CLI (`audit_warn` / `hard_gate`) | `REQ-HOOK-001` |
| `fleet/core/db/sdd.py` | `SDDMixin` (`_DbBase` pattern) for `fleet_memory.db` authoritative tables & metrics | `REQ-CORE-001`, `REQ-MET-001`, `REQ-LEG-002` |
| `fleet/api/sdd_api.py` | `sdd_router` (`/api/sdd/*` & `/api/legal/*`) + Lead/Lag metrics endpoint | `REQ-MET-001..002`, `REQ-LEG-002` |
| `fleet/web/design_tokens.json` | Canonical W3C DTCG Polar-Obsidian 3-tier & 6-theme token registry | `REQ-DS-001` |
| `fleet/web/static/js/sdd.js` | 5-state SDD Cockpit UI + Blocking 7-Day Legal Click-Wrap Modal + `visibilitychange` zero-polling guard | `REQ-UX-001..003`, `REQ-LEG-002` |
| `.agents/hooks.json`, `.agents/rules/sdd-constitution.md`, `.agents/skills/sdd-workflow/SKILL.md` | Native Antigravity lifecycle hooks, concise workspace rule (`<4 KB`), and progressive-disclosure SDD skill | `REQ-HOOK-001..002` |
| `tests/test_sdd_engine_tdd.py` | Comprehensive `@req`-tagged TDD test suite (Unit, Rust FFI, PBT, FSM, CPG, GNN, RL, Hooks, 7-Day Legal Gate) | `REQ-CORE-003`, `HLR-SDD-06` |

### 1.2 Existing Files to Modify Surgically (11 Files)
1. `fleet/core/db/base.py`, `fleet/core/db/__init__.py`, `fleet/core/database.py`: Create/verify `SDDMixin` tables idempotently and add `SDDMixin` to `FleetDatabase`.
2. `fleet/server.py`: Include `sdd_router` on `api_router` and print 1-line AS-IS/Zero-Indemnity startup notice.
3. `fleet/web/builder.py`: Add `"sdd.js"` to `JS_LOAD_ORDER` right before `"app.js"`.
4. `fleet/web/templates/dashboard.html` & `fleet/web/static/css/dashboard.css`: Add **📐 SDD Cockpit** sidebar nav item (`Alt+Shift+S`), `#tab-sdd` 5-state workspace view, `#afccLegalPermanentFooter`, `#afccLegalAckModal` (`z-index: 99999`), and `<script src="/static/js/sdd.js"></script>`.
5. `fleet/core/omnibar_dispatcher.py` & `fleet/web/static/js/antigravity.js`: Add Mahadev voice commands (`sdd:status`, `sdd:analyze`, `legal:status`) + `switch_tab: "sdd"`.
6. `fleet/core/proactive_guardian.py` & `fleet/core/observability_brain.py`: Add Pillar 1 SDD spec-drift / legal-expiry check + Causal Root-Cause SDD metric feed.
7. `fleet/core/offline_wiki.py`, `README.md`, `NOTICE`, `THIRD_PARTY_NOTICES.md`: Include `DISCLAIMER.md` in root offline wiki corpus, add prominent README/NOTICE legal disclaimer, and record permissive Rust crates (`pyo3`, `serde`, `sha2` — all `MIT OR Apache-2.0`).
8. `fleet/tools/integration_coverage.py` & `tests/test_mandatory_fleet_integrations.py`: Register & verify **Mandatory Integration Seam #30** (`30/30 = 100.0%` ISC across `14/14` API routers & `13/13` Agents).

---

## 2. Database Schema LLD (Dual-SQLite 3.50.4)

### 2.1 Authoritative Tables in `fleet_memory.db` (`fleet/core/db/sdd.py` — `SDDMixin`)

```sql
CREATE TABLE IF NOT EXISTS sdd_specs (
    spec_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    track TEXT NOT NULL CHECK(track IN ('full_sdd', 'lite_sdd')),
    stage TEXT NOT NULL,
    risk_tier TEXT NOT NULL DEFAULT 'low',
    traceability_pct REAL NOT NULL DEFAULT 0.0,
    gnn_risk_score REAL NOT NULL DEFAULT 0.0,
    manifest_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sdd_gate_approvals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    spec_id TEXT NOT NULL,
    stage_from TEXT NOT NULL,
    stage_to TEXT NOT NULL,
    decision TEXT NOT NULL CHECK(decision IN ('approved', 'revision_requested', 'emergency_override')),
    approver TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    expires_at_utc TEXT DEFAULT NULL,
    hmac_signature TEXT NOT NULL,
    created_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sdd_rl_episodes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    spec_id TEXT NOT NULL,
    stage TEXT NOT NULL,
    strategy_arm TEXT NOT NULL,
    context_json TEXT NOT NULL,
    reward_total REAL NOT NULL,
    reward_breakdown_json TEXT NOT NULL,
    created_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sdd_hook_audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    hook_event TEXT NOT NULL,
    tool_name TEXT NOT NULL DEFAULT '',
    target_path TEXT NOT NULL DEFAULT '',
    hook_mode TEXT NOT NULL,
    decision TEXT NOT NULL,
    reason TEXT NOT NULL DEFAULT '',
    latency_ms REAL NOT NULL DEFAULT 0.0,
    spec_id TEXT NOT NULL DEFAULT '',
    created_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS legal_acknowledgments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    disclaimer_version TEXT NOT NULL,
    disclaimer_sha256 TEXT NOT NULL,
    acknowledged_at_utc TEXT NOT NULL,
    expires_at_utc TEXT NOT NULL,
    confirmation_statement TEXT NOT NULL,
    client_surface TEXT NOT NULL DEFAULT 'afcc_web',
    hmac_signature TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_sdd_hook_created ON sdd_hook_audit(created_at_utc DESC);
CREATE INDEX IF NOT EXISTS idx_legal_ack_exp ON legal_acknowledgments(id DESC, expires_at_utc);
```

- **Cryptographic Signing Formula (`legal_acknowledgments` & `sdd_gate_approvals`)**:
  - `key = crypto_vault.get_or_create_master_key()` (32-byte Windows DPAPI hardware-bound key).
  - `msg = f"paf-legal-v1|{disclaimer_version}|{disclaimer_sha256}|{acknowledged_at_utc}|{expires_at_utc}|{confirmation_statement}".encode("utf-8")`
  - `hmac_signature = hmac.new(key, msg, hashlib.sha256).hexdigest()`, verified with `hmac.compare_digest(...)`.

### 2.2 Local SSD Graph Cache in `sdd_cpg_cache.db` (`fleet/sdd/cpg_store.py`)

```sql
PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;
PRAGMA cache_size = -4000; -- Hard ~4 MB page-cache ceiling

CREATE TABLE IF NOT EXISTS cpg_files (
    file_id INTEGER PRIMARY KEY AUTOINCREMENT,
    rel_path TEXT UNIQUE NOT NULL,
    lang TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    loc INTEGER NOT NULL,
    indexed_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cpg_nodes (
    node_id INTEGER PRIMARY KEY AUTOINCREMENT,
    file_id INTEGER NOT NULL,
    layer TEXT NOT NULL,       -- AST | CFG | PDG | CROSS_SEAM | DESIGN_TOKEN | TRACEABILITY
    kind TEXT NOT NULL,        -- MODULE | CLASS | FUNC | ROUTE_DEF | JS_FETCH | REQ_ID | TOKEN_DEF | ...
    symbol TEXT NOT NULL,
    line_start INTEGER NOT NULL,
    line_end INTEGER NOT NULL,
    complexity INTEGER NOT NULL DEFAULT 1,
    features_json TEXT NOT NULL DEFAULT '[]', -- 16-float normalized GNN feature vector
    gnn_risk REAL NOT NULL DEFAULT 0.0
);

CREATE TABLE IF NOT EXISTS cpg_edges (
    src_id INTEGER NOT NULL,
    dst_id INTEGER NOT NULL,
    edge_kind TEXT NOT NULL,   -- AST | CFG | DEF_USE | TAINT_FLOW | CROSS_SEAM | CALL | DESIGN_TOKEN | TRACEABILITY
    weight REAL NOT NULL DEFAULT 1.0,
    PRIMARY KEY (src_id, dst_id, edge_kind)
);

CREATE INDEX IF NOT EXISTS idx_cpg_nodes_sym ON cpg_nodes(symbol, kind);
CREATE INDEX IF NOT EXISTS idx_cpg_nodes_file ON cpg_nodes(file_id);
CREATE INDEX IF NOT EXISTS idx_cpg_edges_src ON cpg_edges(src_id, edge_kind);
CREATE INDEX IF NOT EXISTS idx_cpg_edges_dst ON cpg_edges(dst_id, edge_kind);

CREATE VIRTUAL TABLE IF NOT EXISTS cpg_fts USING fts5(
    rel_path, symbol, kind, doc_text, tokenize='porter unicode61'
);

CREATE TABLE IF NOT EXISTS gnn_weights_store (
    model_version TEXT PRIMARY KEY,
    weights_json TEXT NOT NULL,
    brier_score REAL NOT NULL,
    updated_at_utc TEXT NOT NULL
);
```

---

## 3. Native Rust + PyO3 Micro-Kernel LLD (`rust/paf_sdd_core`)

### 3.1 `Cargo.toml` Specification (100% Permissive `MIT OR Apache-2.0`, Zero MSVC Required)
```toml
[package]
name = "paf_sdd_core"
version = "0.1.0"
edition = "2021"
license = "Apache-2.0"

[lib]
name = "paf_sdd_core"
crate-type = ["cdylib", "rlib"]

[dependencies]
pyo3 = { version = "0.24", features = ["extension-module", "abi3-py310"] }
serde = { version = "1.0", features = ["derive"] }
serde_json = "1.0"
sha2 = "0.10"

[profile.release]
opt-level = 3
lto = "thin"
codegen-units = 1
strip = true
```

### 3.2 PyO3 FFI Function Signatures & Mathematical Contracts (`src/lib.rs`)
1. `backend_kind() -> &'static str` → returns `"rust_native_pyo3"`.
2. `extract_cpg_fast(py: Python<'_>, rel_path: &str, source: &str, lang: &str) -> PyResult<String>` (JSON batch string via `py.allow_threads`):
   - Single-pass lexical/structural state machine extracting classes/functions, cyclomatic branch counts, `try/except` blocks, variable assignments/usages (`DEF_USE`), dangerous sinks (`eval`, `exec`, `subprocess`, raw SQL), `/api/*` route definitions, `fetch('/api/...')` calls, `@req("REQ-...")` tags, and `--ds-*` CSS tokens, plus the 16-dim normalized node feature vector $\mathbf{x}_v \in [0, 1]^{16}$ and file SHA-256.
3. `gnn_forward_and_explain(py: Python<'_>, nodes_features: Vec<Vec<f32>>, edges: Vec<(usize, usize, usize, f32)>, weights_flat: Vec<f32>, top_k: usize) -> PyResult<(Vec<f32>, Vec<Vec<(usize, usize, usize, f32)>>)>`:
   - **2-Layer Edge-Conditioned GraphSAGE Equations** ($D_{in}=16$, $H=32$, $K=8$ edge types, total params $= 16\times32 + 8\times(16\times32) + 32\times32 + 8\times(32\times32) + 32\times1 = 13,856 \ll 32,000$):
     $$\mathbf{h}_v^{(1)} = \text{ReLU}\!\left(\mathbf{W}_{\text{self}}^{(1)} \mathbf{x}_v + \frac{1}{\max(1, |\mathcal{N}(v)|)} \sum_{(u, v, e, w) \in \mathcal{E}} w \cdot \mathbf{W}_e^{(1)} \mathbf{x}_u + \mathbf{b}^{(1)}\right)$$
     $$\mathbf{h}_v^{(2)} = \text{ReLU}\!\left(\mathbf{W}_{\text{self}}^{(2)} \mathbf{h}_v^{(1)} + \frac{1}{\max(1, |\mathcal{N}(v)|)} \sum_{(u, v, e, w) \in \mathcal{E}} w \cdot \mathbf{W}_e^{(2)} \mathbf{h}_u^{(1)} + \mathbf{b}^{(2)}\right)$$
     $$\hat{p}_v = \sigma\!\left(\mathbf{w}_{\text{out}}^\top \mathbf{h}_v^{(2)} + b_{\text{out}}\right) \in (0, 1)$$
   - **Causal Edge Attribution**: Computes leave-one-edge-out sensitivity $\Delta_e = |\hat{p}_v - \hat{p}_{v \setminus e}|$ over incident 1-hop/2-hop edges and returns the exact `top_k` contributing `(src, dst, edge_kind, delta)` tuples!
4. `generate_diff_mutants(py: Python<'_>, source: &str, changed_lines: Vec<usize>, max_mutants: usize) -> PyResult<Vec<(usize, String, String, String)>>`:
   - Generates up to `max_mutants` (`<= 20`) deterministic `(line_no, operator_kind, original_line, mutated_line)` candidates strictly within `changed_lines`.
5. `scan_design_tokens_and_secrets(py: Python<'_>, rel_path: &str, content: &str, allowed_tokens: Vec<String>) -> PyResult<Vec<(usize, String, String)>>`:
   - Single-pass linear-time scanner returning `(line_no, violation_kind, detail)` for raw hex literals in UI code (recommending closest `--ds-*` / `--accent-*` token) and high-entropy API key prefixes.

---

## 4. Python SDD Package LLD (`fleet/sdd/`)

### 4.1 Lifecycle State Machine & Contracts (`fleet/sdd/spec_engine.py`)
- **Ordered State Tuple**:
  `SDD_STAGES = ("DRAFT_HLR", "APPROVED_HLR", "DRAFT_LLR", "APPROVED_LLR", "DRAFT_DESIGN", "FROZEN_DESIGN", "TDD_RED", "CODING_GREEN", "VERIFIED", "RELEASED")`
- **Design-by-Contract Invariants**:
  - `transition_stage(spec_id, target_stage, actor, notes="")`:
    - *Pre-condition*: `target_stage` is adjacent forward (or revision rollback to `DRAFT_*`), and if `target_stage in ("APPROVED_HLR", "APPROVED_LLR", "FROZEN_DESIGN", "RELEASED")`, `actor` must be human HITL (`actor == "human_hitl"`).
    - *Pre-condition for `CODING_GREEN`*: At least 1 `@req`-linked test exists for every `REQ-*` in the spec and has been recorded in `TDD_RED`.
    - *Pre-condition for `lite_sdd`*: `len(touched_prod_files) <= 2`, `changed_loc <= 30`, `new_api_routes == 0`.

### 4.2 RL Engine & Safety Guard (`fleet/sdd/rl_engine.py`)
- **Arms**: `("strict_graph_first", "pbt_heavy_verification", "mutation_focused_tdd", "seam_first_contract", "minimal_footprint_refactor")`.
- **Policy**: Upper Confidence Bound (`UCB1`: $\bar{r}_a + c\sqrt{\ln N / n_a}$ with $c = 1.414$) + Potential-Based Reward Shaping $\Phi(s') - \Phi(s)$ across stage completions.
- **`RLSafetyGuard.validate_proposal(proposal: Dict[str, Any]) -> None`**:
  - Hard-blocks (`raise RLInvariantViolationError`) if proposal targets `FROZEN_GOVERNANCE_KEYS = {"mandatory_isc_pct", "security_min_score", "hitl_medium_high_required", "weekly_legal_max_days", "zero_cloud_token_default"}` or attempts direct file mutation without queuing a HITL proposal.

### 4.3 The 7 Intelligent Systems (`fleet/sdd/intelligent_systems.py`)
1. `SpecCodeGraphRAG.retrieve(query: str, top_k: int = 5) -> List[Dict[str, Any]]`: Queries `cpg_fts` (`BM25`) + expands 2-hop `TRACEABILITY` & `CROSS_SEAM` neighbors in `sdd_cpg_cache.db`.
2. `PropertyFuzzer.forall(fn: Callable, generators: List[Any], examples: int = 100, seed: int = 42)`: Runs deterministic PRNG examples; on failure, binary-shrinks ints/strings/lists to minimal failing counterexample.
3. `FSMModelChecker.verify(states: Set[str], initial: str, transitions: List[Tuple[str, str]], forbidden_transitions: Set[Tuple[str, str]], terminal_states: Set[str]) -> Dict[str, Any]`: BFS reachability + Tarjan cycle/deadlock check + forbidden-shortcut proof.
4. `DifferentialMutationRunner.run_on_diff(rel_path: str, changed_lines: List[int], test_cmd_fn: Callable) -> Dict[str, Any]`: Calls Rust `generate_diff_mutants`, runs impacted pytest function in-process/fast-subprocess (`2 s` cap), restores file atomically in `finally:`.
5. `CausalSDDAnalyzer.evaluate_change_impact(observations: List[Dict[str, float]]) -> Dict[str, Any]`: Partial correlation $r_{XY \cdot Z}$ controlling for OS background RAM/CPU $Z$ to isolate true code-change causal effect on error/latency lag metrics.
6. `SemanticSpecDriftVerifier.verify_all(db: FleetDatabase) -> Dict[str, Any]`: Cross-checks live `api_router` routes, SQLite `PRAGMA table_info`, `design_tokens.json`, `DISCLAIMER.md` 6 surfaces, and `AFCC_Offline_Wiki.html` freshness.
7. `ConformalCalibrator.predict_with_interval(point_score: float, residuals: List[float], alpha: float = 0.10) -> Dict[str, Any]`: Computes empirical $(1-\alpha)$ quantile $\hat{q}$; if `interval_width > 0.35`, sets `escalate_hitl = True`.

---

## 5. Native Antigravity `.agents/hooks.json` Verbatim Contract

```json
{
  "paf-sdd-session-init": {
    "enabled": true,
    "SessionStart": [
      {
        "type": "command",
        "command": "C:\\Python314\\python.exe -X utf8 -m fleet.sdd.hook_runner --event SessionStart",
        "timeout": 5
      }
    ],
    "PreInvocation": [
      {
        "type": "command",
        "command": "C:\\Python314\\python.exe -X utf8 -m fleet.sdd.hook_runner --event PreInvocation",
        "timeout": 5
      }
    ]
  },
  "paf-sdd-tool-gatekeeper": {
    "enabled": true,
    "PreToolUse": [
      {
        "matcher": "write_file|edit_file",
        "hooks": [
          {
            "type": "command",
            "command": "C:\\Python314\\python.exe -X utf8 -m fleet.sdd.hook_runner --event PreToolUse",
            "timeout": 8
          }
        ]
      },
      {
        "matcher": "run_command",
        "hooks": [
          {
            "type": "command",
            "command": "C:\\Python314\\python.exe -X utf8 -m fleet.sdd.hook_runner --event PreToolUse",
            "timeout": 5
          }
        ]
      }
    ],
    "PostToolUse": [
      {
        "matcher": "write_file|edit_file",
        "hooks": [
          {
            "type": "command",
            "command": "C:\\Python314\\python.exe -X utf8 -m fleet.sdd.hook_runner --event PostToolUse",
            "timeout": 10
          }
        ]
      }
    ]
  },
  "paf-sdd-dod-stop-guard": {
    "enabled": true,
    "Stop": [
      {
        "type": "command",
        "command": "C:\\Python314\\python.exe -X utf8 -m fleet.sdd.hook_runner --event Stop",
        "timeout": 10
      }
    ]
  }
}
```
- **Policy Config (`fleet/data/sdd_hook_policy.json`)**: Initialized to `{"mode": "audit_warn", "destructive_cmd_hard_block": true}` per Locked Decision #3 (Option A), switchable in 1 click from SDD Cockpit (`POST /api/sdd/hook_mode {"mode": "hard_gate"}`).

---

## 6. Polar-Obsidian UX, SDD Cockpit & Blocking 7-Day Legal Gate LLD

### 6.1 Blocking Weekly (`<= 7-Day`) Click-Wrap Modal & Permanent Footer (`fleet/web/static/js/sdd.js`)
- **DOM Elements in `dashboard.html`**:
  1. `#afccLegalPermanentFooter`: Fixed/docked bottom legal bar styled purely with Polar-Obsidian tokens (`background: var(--ds-surface-3); border-top: 1px solid var(--card-border); font-size: var(--ds-text-2xs); padding: var(--ds-space-1) var(--ds-space-4);`), showing:
     `⚠️ USE AT YOUR OWN RISK • PROVIDED "AS IS" WITH ZERO WARRANTY & ZERO INDEMNITY` + `#legalFooterStatusPill` (`Valid • 6.9d remaining` or `Re-Ack Required`) + **`📜 View Legal Disclaimer`** button.
  2. `#afccLegalAckModal` (`role="dialog"`, `aria-modal="true"`, `aria-labelledby="afccLegalModalTitle"`, `z-index: 99999`):
     - Intercepts `keydown` (`Escape` prevented while `is_valid === false`) and disables backdrop click dismissal when expired.
     - Displays rendered 5-clause `DISCLAIMER.md`, SHA-256 fingerprint badge, checkbox `#chkAcceptFullLegalRisk` (*"I have read the Legal Disclaimer, agree to use Personal Agentic Fleet 100% at my sole risk, and accept that the author/licensor provides zero warranty and bears zero indemnity or liability"*), and primary button `#btnConfirmLegalAck` (disabled until checkbox checked).
  3. **Zero-Polling 7-Day Rollover Guard (`0.0%` Idle CPU)**:
     - Evaluates `GET /api/legal/status` once on boot AND registers a single passive `document.addEventListener("visibilitychange", ...)` + user-interaction timestamp compare (`Date.now() >= cachedExpiresAtMs`) — **zero `setInterval` timers**! The moment 168 hours (`604,800,000 ms`) elapse, focusing or clicking the tab pops the blocking modal immediately.

### 6.2 SDD Cockpit Workspace (`#tab-sdd`) — 5-State Polar-Obsidian Layout
- Uses exclusively `--ds-surface-1..3`, `--ds-space-2..6`, `--ds-radius-md`, `--accent-cyan/green/amber/pink/purple` (verified across all 6 themes):
  1. **Top KPI & Control Strip**: Active Spec ID & Stage badge, Rust Native `.pyd` badge (`⚡ Rust PyO3 Active`), Hook Mode toggle (`Audit-Warn` ↔ `Hard-Gate`), Traceability `%`, GNN Mean Risk, and **`▶ Run Full SDD & CPG Audit`** CTA.
  2. **10-Stage Visual Pipeline & Gate Approval Card**: Interactive stage stepper (`Stage 0..9`) with **`✓ Approve Current Gate`** / **`+ New Spec / Micro-Spec`**.
  3. **CPG Blast-Radius & GNN Top-Risk Attribution Explorer**: Search any file/route/symbol → view impacted seams, callers, and top-3 GNN causal edge explanations + conformal confidence band.
  4. **Lead (`LEAD-01..08`) & Lag (`LAG-01..08`) Indicators + RL & 7-Systems Health Grid** + recent **Antigravity Hook Audit Stream**.

---

## 7. Stage 5 TDD Test Plan Matrix (`tests/test_sdd_engine_tdd.py` + Seam #30)

Every test below will be written **FIRST in Stage 5 (Red Phase)** decorated with `@req("REQ-...")` before its corresponding production implementation in Stage 6:

| Test Function | Verified `REQ-*` IDs | Assertion Oracle |
| :--- | :--- | :--- |
| `test_sdd_10_stage_lifecycle_and_illegal_jump_rejection` | `REQ-CORE-001`, `REQ-SYS-003` | `SDDStageViolationError` on `DRAFT_HLR -> CODING_GREEN` + `FSMModelChecker` deadlock/bypass proof |
| `test_lite_sdd_micro_spec_file_and_loc_bounds` | `REQ-CORE-002` | `<=2` files & `<=30` LOC passes; `3` files or `31` LOC or new `/api/*` route auto-rejects |
| `test_bidirectional_req_traceability_and_hmac_override` | `REQ-CORE-003`, `REQ-CORE-004` | Detects unlinked `REQ-*`; rejects tampered/short override; accepts valid HMAC override |
| `test_polar_obsidian_design_tokens_sync_and_hex_drift_linter` | `REQ-DS-001`, `REQ-DS-002` | `design_tokens.json` matches `dashboard.css`; raw `#ff00aa` flagged in `<40 ms` |
| `test_sdd_ui_five_state_and_hidden_tab_zero_polling_contract` | `REQ-UX-001..003` | `sdd.js` handles `loading/empty/error/success` + `document.hidden` zero active intervals + Escape block on expired legal modal |
| `test_rust_pyo3_native_kernel_loaded_and_fast_benchmark` | `REQ-RT-001`, `REQ-RT-002` | `backend_kind() == "rust_native_pyo3"`, 1,000-LOC CPG+GNN `< 25 ms` |
| `test_cpg_six_layer_sqlite_blast_radius_and_missing_seam_discovery` | `REQ-RT-003`, `REQ-CPG-001..002` | Indexes Python+JS+CSS+Specs; CTE blast radius `<20 ms`; finds unverified API↔JS seam |
| `test_gnn_graphsage_risk_scoring_attribution_and_online_training` | `REQ-GNN-001..003` | High-risk sink/untested node scores `>= +0.30` higher with top-3 edges; 10-epoch CPU loss strictly decreases |
| `test_rl_bandit_shaped_reward_and_anti_reward_hacking_guard` | `REQ-RL-001`, `REQ-RL-002` | UCB1 updates deterministically; `RLSafetyGuard` blocks `ISC% < 100` mutation with `RLInvariantViolationError` |
| `test_seven_intelligent_systems_graphrag_pbt_mutation_causal_drift_conformal` | `REQ-SYS-001..007` | FTS5 GraphRAG `<15 ms`, PBT shrinks off-by-one bug, Diff Mutator kills mutant `<8 s`, Causal isolates OS noise, Conformal escalates OOD to HITL |
| `test_antigravity_hook_runner_strict_protojson_and_hard_gate_switch` | `REQ-HOOK-001`, `REQ-HOOK-002` | Valid protojson across all 5 events `<150 ms`; `hard_gate` emits `{"decision": "deny"}` on unapproved `fleet/` edit; `Stop` respects `continuationActive` |
| `test_weekly_7_day_legal_disclaimer_clickwrap_hmac_and_6_surfaces` | `REQ-LEG-001..003` | First run blocks; `<7d` valid; `7d + 1s` (`604,801s`) expires (`weekly_expired`); 1-char `DISCLAIMER.md` edit expires (`version_changed`); DB row tamper invalidates HMAC; GPL dep rejected |
| `test_seam_30_sdd_engine_cpg_gnn_rl_hooks_and_weekly_legal_gate` *(in `test_mandatory_fleet_integrations.py`)* | `REQ-MET-001..002`, `NFR-QUAL-01` | Real end-to-end cross-subsystem trace across `sdd_api` ↔ `spec_engine` ↔ `cpg_store` ↔ `gnn_engine` ↔ `rl_engine` ↔ `legal_gate` ↔ `omnibar_dispatcher` (`30/30 = 100.0%` ISC!) |

---

## 8. HITL Gate 2: Design Freeze Sign-Off

Approving **LLD v1.0** freezes the design across all 4 specification documents (`HLR → LLR → HLD → LLD`) and authorizes execution of:
- **Stage 5 (TDD Red Phase)**: Write the failing `@req`-tagged tests above first.
- **Stage 6 (Toolchain & Coding — Green/Refactor Phase)**: Install lightweight `rustup` + GNU/Zig linker (zero 6 GB MSVC bloat), compile `paf_sdd_core.pyd`, implement `fleet/sdd/*`, `SDDMixin`, `sdd_api.py`, `.agents/hooks.json`, `DISCLAIMER.md` (all 6 surfaces + 7-day blocking modal), and the Polar-Obsidian **SDD Cockpit**.
- **Stage 7 (Full Verification Gates)**: `cargo test`, `pytest` (`test_sdd_engine_tdd.py`), `30/30` (`100.0%`) Mandatory ISC Gate, `100/100` 12-Layer Security Scanner, `0`-error Pyright/HTML/CSS/JS Static Gate, and live HTTP verification on `http://127.0.0.1:7890`.

Please review and approve **LLD v1.0** to freeze design and begin **Stage 5 (TDD) → Stage 6 (Coding) → Stage 7 (Verification)**! *(Or let me know if you prefer to pause after Stage 5 TDD Red before Stage 6 Coding.)*
