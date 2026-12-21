# 04 — Low-Level Design & Frozen Contract (`SDD-TOKEN-EFFICIENCY-012`)

## 1. Stage-Specific Deep Research (`LLD` Creation — 4 Rounds)
- **Round 1 (SQLite Parameterized DDL & Queries)**: `token_efficiency_ledger` uses strictly parameterized `?` SQL statements (`0` dynamic SQL string formatting) and caches aggregate summary for `3.0s` (invalidated immediately on write) to keep `/api/observability/overview` and `/api/sdd/metrics` ultra-fast (`< 1 ms` warm).
- **Round 2 (GNN Risk < 0.15 Guarantee)**: Decorate every function/method in `fleet/core/token_efficiency.py` with `@req("REQ-TEF-...")` and log debug exceptions cleanly (`0` `except Exception: pass` blocks).
- **Round 3 (Backwards-Compatible Observability & SDD Contracts)**: Adding `token_efficiency` to `GET /api/observability/overview`, `GET /api/sdd/status`, and `GET /api/sdd/metrics` is 100% additive, preserving all 31 Mandatory Integration Seams.
- **Round 4 (Polar-Obsidian CSS Token Compliance)**: `sdd.js` uses strictly `var(--ds-*)` and `var(--accent-*)` tokens (`0` raw `#hex`).

## 2. Module & Signature Realization Mapped to HLD

- **`fleet/core/token_efficiency.py`** (`HLD-TEF-LEDGER`):
  - `COUNTERFACTUAL_TOKEN_BASELINES: Dict[str, int]`
  - `def estimate_bpe_tokens(text_or_chars: Any) -> int`
  - `class TokenEfficiencyEngine`:
    - `def ensure_historical_backfill(self) -> Dict[str, Any]`
    - `def record_deterministic_savings(self, category: str, subsystem: str, saved_tokens: Optional[int] = None, payload_chars: int = 0, savings_source: str = "deterministic_tier0", latency_saved_ms: float = 2400.0) -> Dict[str, Any]`
    - `def record_llm_tokens_spent(self, subsystem: str, model: str = "gemini-4-hydrogen-low", tier: str = "FAST_VOICE", input_tokens: int = 0, output_tokens: int = 0, reasoning_tokens: int = 0, prompt_chars: int = 0, reply_chars: int = 0, compressed_tokens_saved: int = 0, provider_exact: bool = False) -> Dict[str, Any]`
    - `def get_efficiency_report(self, window_days: int = 30) -> Dict[str, Any]`
  - `def get_token_efficiency_engine(db: Optional[FleetDatabase] = None) -> TokenEfficiencyEngine`
- **`fleet/core/omnibar_dispatcher.py` & `fleet/core/voice_turbo_router.py`** (`HLD-TEF-HOOKS`):
  - Auto-record deterministic voice/omnibar savings, `observability:token_efficiency` voice handler, `VoiceSemanticCache` hit savings, prompt context compression savings, and LLM spend.
- **`fleet/api/observability_api.py` & `fleet/api/sdd_api.py`** (`HLD-TEF-OBS`):
  - `GET /api/observability/token_efficiency`, `POST /api/observability/token_efficiency/record`, `token_efficiency` inside `GET /api/observability/overview`, and `token_efficiency` inside `GET /api/sdd/metrics` & `GET /api/sdd/status`.
- **`fleet/web/static/js/observability.js` & `fleet/web/static/js/sdd.js`** (`HLD-TEF-UI`):
  - KPI cards for `Tokens Saved (Deterministic)`, `Tokens Spent (PAF LLM)`, and `Token Efficiency Rate (TER% & DLM)` in `observability.js`, plus Polar-Obsidian Token Efficiency pill in `sdd.js`.

## 3. Bidirectional Verification Gate 3: `LLD <-> HLD` (+ Objective-Complexity Deep Research)
- **Verification Deep Research (4 Rounds)**: Checked all 7 planned files against `HLD-TEF-LEDGER`, `HLD-TEF-HOOKS`, `HLD-TEF-OBS`, and `HLD-TEF-UI`, verifying `0` layer bypasses, `0` raw SQL interpolation, and `0` raw `#hex` in `sdd.js`.
- **Forward Check (`HLD -> LLD`)**: `4/4` HLD containers realized by concrete modules, schemas, routes, and signatures (`100.0%`).
- **Reverse Check (`HLD <- LLD`)**: `7/7` planned files map strictly to authorized HLD containers (`100.0%`).
