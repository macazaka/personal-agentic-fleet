# 02 — Low-Level Requirements & Quantitative SLAs (`SDD-TOKEN-EFFICIENCY-012`)

## 1. Stage-Specific Deep Research (`LLR` Creation — 4 Rounds)
- **Round 1 (Mathematical Boundary Safety)**: Verified divide-by-zero behavior for `TER%`, `DER%`, `DLM`, and `TPMO`: when `T_saved == 0 and T_spent == 0`, `TER% = 100.0%`, `DLM = 1.0x`, `TPMO = 0.0`; when `T_saved > 0 and T_spent == 0`, `TER% = 100.0%`, `DLM = float(T_saved)` (capped/labeled cleanly as zero-spend leverage).
- **Round 2 (Pricing & Reasoning Token Multipliers)**: Calibrated blended reference rates per 1M tokens (`FAST_VOICE / flash-lite`: `$0.15/1M`, `BALANCED_VOICE / flash`: `$0.60/1M`, `DEEP_VOICE / pro-frontier counterfactual`: `$3.50/1M`) and thinking-effort reasoning token multipliers (`low`: `0.15x` output, `medium`: `0.60x` output, `high`: `1.50x` output).
- **Round 3 (SQLite WAL Concurrency on i3-4005U)**: Single indexed table `token_efficiency_ledger` with `idx_tef_created_kind` and aggregate summary cache ensures `get_efficiency_report()` runs in `< 5 ms`.
- **Round 4 (Zero-PII Ledger Hygiene)**: Ledger stores strictly category slugs, integer token counts, model/tier IDs, and latency deltas (`0` raw user prompts or email bodies stored in the efficiency ledger).

## 2. Low-Level Requirements Mapped to HLR

- **`LLR-TEF-001A`** (Traces to `REQ-TEF-001`): `record_deterministic_savings(category, subsystem, saved_tokens=None, payload_chars=0, savings_source="deterministic_tier0")` SHALL compute conservative counterfactual tokens saved from `COUNTERFACTUAL_TOKEN_BASELINES` (when `saved_tokens` is omitted) and persist the event in `< 2 ms`.
- **`LLR-TEF-002A`** (Traces to `REQ-TEF-002`): `record_llm_tokens_spent(subsystem, model, tier, input_tokens=0, output_tokens=0, reasoning_tokens=0, prompt_chars=0, reply_chars=0, compressed_tokens_saved=0, provider_exact=False)` SHALL record exact or BPE-calibrated (`ceil(chars / 4)`) `T_spent` plus simultaneous prompt-compression `T_saved` in `< 2 ms`.
- **`LLR-TEF-003A`** (Traces to `REQ-TEF-003`): `get_efficiency_report(window_days=30)` SHALL return `tokens_saved_total`, `tokens_spent_total`, `tokens_saved_by_source`, `tokens_saved_by_subsystem`, `tokens_spent_by_tier`, `token_efficiency_rate_pct` (`TER%`), `deterministic_execution_ratio_pct` (`DER%`), `deterministic_leverage_multiplier` (`DLM`), `tokens_per_outcome` (`TPMO`), `cache_token_hit_ratio_pct` (`CTR%`), `prompt_compression_ratio_pct` (`PCR%`), `cost_saved_usd`, `cost_spent_usd`, and `efficiency_grade` (`A+` for `TER% >= 90%`, `A` for `>= 80%`, `B` for `>= 65%`, `C` otherwise) in `< 10 ms`.
- **`LLR-TEF-004A`** (Traces to `REQ-TEF-004`): `ensure_historical_backfill()` SHALL idempotently calibrate once per database (`settings` key `token_efficiency_backfill_v1`) from existing `activity_logs`, `classified_emails`, and `sdd_specs` rows in `< 40 ms`.
- **`LLR-TEF-005A`** (Traces to `REQ-TEF-005`): `omnibar_dispatcher.py` and `voice_turbo_router.py` SHALL automatically invoke `TokenEfficiencyEngine` on deterministic `$0.00` voice turns, `VoiceSemanticCache` hits, compact context compression, and LLM completions without breaking existing response schemas.
- **`LLR-TEF-006A`** (Traces to `REQ-TEF-006`): `observability_api.py`, `sdd_api.py`, `observability.js`, `sdd.js`, and `omnibar_dispatcher.py` SHALL expose `/api/observability/token_efficiency*`, surface `TER%` / `DER%` / `T_saved` / `T_spent` in Observability & SDD Lead/Lag cards (`0` raw `#hex` in `sdd.js`), and answer voice queries via `observability:token_efficiency` at `$0.00`.

## 3. Bidirectional Verification Gate 1: `LLR <-> HLR` (+ Objective-Complexity Deep Research)
- **Verification Deep Research (4 Rounds)**: Verified every formula (`TER%`, `DER%`, `DLM`, `TPMO`, `CTR%`, `PCR%`), latency bound (`< 2 ms .. < 40 ms`), and zero-PII ledger schema against `REQ-TEF-001..006`.
- **Forward Check (`HLR -> LLR`)**: `6/6` HLR requirements (`REQ-TEF-001` .. `REQ-TEF-006`) decomposed into `LLR-TEF-001A` .. `LLR-TEF-006A` (`100.0%`).
- **Reverse Check (`HLR <- LLR`)**: `6/6` LLRs trace strictly to `REQ-TEF-001` .. `REQ-TEF-006` with `0` orphan LLRs (`100.0%`).
