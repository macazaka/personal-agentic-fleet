# 03 — High-Level Design & CPG Architecture (`SDD-TOKEN-EFFICIENCY-012`)

## 1. Stage-Specific Deep Research (`HLD` Creation — 4 Rounds)
- **Round 1 (CPG Blast Radius & Dependency Acyclicity)**: Placed `TokenEfficiencyEngine` in `fleet/core/token_efficiency.py` depending only on `FleetDatabase` and stdlib (`math`, `threading`, `time`, `datetime`), guaranteeing zero circular imports across `omnibar_dispatcher.py`, `voice_turbo_router.py`, `observability_api.py`, and `sdd_api.py`.
- **Round 2 (Test Isolation)**: When `db` is passed explicitly in unit tests (`FleetDatabase(db_path=tmp_path / ...)`), `TokenEfficiencyEngine(db=db)` operates strictly on that isolated DB; the global singleton `get_token_efficiency_engine()` automatically rebinds if the underlying default DB path changes.
- **Round 3 (Observability Brain Synergy)**: Feeding `TER%`, `DER%`, `DLM`, and `TPMO` into `GET /api/observability/overview` (`digest["token_efficiency"]` and `digest["kpis"]`) lets `#obsKpiSummaryGrid` display live Token Efficiency cards with zero HTML structural breakage.
- **Round 4 (SDD Lead/Lag Upgrade)**: Enriching `LEAD-08` and `LAG` telemetry in `sdd_api.py` connects deterministic SDD/CPG/GNN savings directly to SDD Cockpit metrics.

## 2. Container Architecture (`HLD-TEF-*`)

```mermaid
flowchart LR
  HLD_HOOKS["HLD-TEF-HOOKS (omnibar_dispatcher.py + voice_turbo_router.py)"] --> HLD_LEDGER["HLD-TEF-LEDGER (fleet/core/token_efficiency.py)"]
  HLD_LEDGER --> HLD_OBS["HLD-TEF-OBS (observability_api.py + sdd_api.py)"]
  HLD_OBS --> HLD_UI["HLD-TEF-UI (observability.js + sdd.js)"]
```

- **`HLD-TEF-LEDGER`**: Allocates `LLR-TEF-001A`, `LLR-TEF-002A`, `LLR-TEF-003A`, `LLR-TEF-004A` (`TokenEfficiencyEngine`, `COUNTERFACTUAL_TOKEN_BASELINES`, `token_efficiency_ledger` SQLite schema, idempotent historical backfill, and 8-metric efficiency calculator).
- **`HLD-TEF-HOOKS`**: Allocates `LLR-TEF-005A`, `LLR-TEF-006A` (auto-recording deterministic `$0.00` voice turns & `observability:token_efficiency` voice intent in `fleet/core/omnibar_dispatcher.py`, plus semantic cache hits, prompt compression & LLM spend in `fleet/core/voice_turbo_router.py`).
- **`HLD-TEF-OBS`**: Allocates `LLR-TEF-006A` (`GET /api/observability/token_efficiency`, `POST /api/observability/token_efficiency/record`, `token_efficiency` payload in `GET /api/observability/overview`, and `token_efficiency` + `LEAD-08` enrichment in `GET /api/sdd/metrics` & `GET /api/sdd/status`).
- **`HLD-TEF-UI`**: Allocates `LLR-TEF-006A` (Tokens Saved vs Spent & `TER%` / `DER%` / `DLM` KPI cards in `fleet/web/static/js/observability.js` and Polar-Obsidian token efficiency pill in `fleet/web/static/js/sdd.js`).

## 3. Bidirectional Verification Gate 2: `HLD <-> LLR` (+ Objective-Complexity Deep Research)
- **Verification Deep Research (4 Rounds)**: Checked all 4 `HLD-TEF-*` containers against `LLR-TEF-001A..006A` for complete coverage and zero unapproved services/daemons.
- **Forward Check (`LLR -> HLD`)**: `6/6` LLRs allocated across `HLD-TEF-LEDGER`, `HLD-TEF-HOOKS`, `HLD-TEF-OBS`, and `HLD-TEF-UI` (`100.0%`).
- **Reverse Check (`LLR <- HLD`)**: `4/4` HLD containers trace directly to authorized LLRs with `0` rogue containers (`100.0%`).
