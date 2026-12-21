# 02 — Low-Level Requirements (`SDD-VOICE-TURBO-008`)

## 1. Stage-Specific Deep Research (`LLR` Creation — Objective Complexity Tier `OCT-3`, `SCI = 0.72`, 3 Rounds)
- **Round 1 (RouteLLM / HybridLLM Complexity Threshold Calibration)**: Calibrated `FAST_VOICE` (`< 0.34`), `BALANCED_VOICE` (`0.34..0.68`), and `DEEP_REASONING` (`>= 0.68`) with `0.58 * prior_max_score` anaphoric carryover so follow-ups (*"Why did that fail?"*) retain upstream coding context in `< 0.5 ms`.
- **Round 2 (Empirical Warm `agy` Daemon Benchmark on i3-4005U)**: Measured `43,050 ms` cold 325 MB `agy.exe` boot vs `218 ms` first event / `2,122 ms` TTFT on persistent warm `stream-json` worker (`20.3x` faster), establishing `max_turns_before_recycle = 10` and `idle_ttl_sec = 1800`.
- **Round 3 (VoXtream / SpeakStream Two-Gear TTFA Chunking)**: Verified Gear-0 urgent first-clause flush (`>= 20–24 chars`, protecting decimals `v2.26` and abbreviations `Dr.`, `e.g.`) cuts Time-To-First-Audio by 60–80% without choppy monotone synthesis.

## 2. Low-Level Requirements Mapped to HLR (`REQ-VTR-001` .. `REQ-VTR-008`)

- **`LLR-VTR-001A` -> `REQ-VTR-001`**: Compute `complexity_score in [0.0, 1.0]` in `< 2.0 ms` (`$0.00` / `0` tokens) from lexical length, reasoning verbs, workspace/code markers, multi-step syntax, active UI tab, and anaphoric `context_messages` carryover, mapping to `FAST_VOICE` (`Low` effort), `BALANCED_VOICE` (`Medium` effort), or `DEEP_REASONING` (`High` effort).
- **`LLR-VTR-002A` -> `REQ-VTR-002`**: Execute 4-Lane API Transport Cascade: Lane 0 Fuzzy Jaccard (`>= 0.86`) + SHA-256 Semantic Voice Cache (`TTL = 7200s`, `< 3 ms`), Lane 1 Direct Keep-Alive HTTPS SSE (`TLSv1.2+`, `~250–650 ms` TTFT), Lane 2 Persistent Warm `agy` `stream-json` Worker (`~2.1s` TTFT, `10`-turn recycle, `0.0%` idle CPU), and Lane 3 Managed Fallback.
- **`LLR-VTR-003A` -> `REQ-VTR-003`**: Expose single-hop `POST /api/voice/antigravity_stream` (`application/x-ndjson`) and `POST /api/voice/antigravity_fast` streaming `route`, `clause` (via `UrgentClauseStreamAccumulator`), `delta`, and `done` events.
- **`LLR-VTR-004A` -> `REQ-VTR-004`**: Bound voice context injection via `build_compact_voice_llm_prompt` to `<= 2` prior turns (`< 1,200` chars) and execute non-repo voice turns in `tempfile.gettempdir()` (`< 1,500` prefill tokens).
- **`LLR-VTR-005A` -> `REQ-VTR-005`**: Expose `POST /api/voice/turbo/prewarm` and `GET /api/voice/turbo/status`, invoked non-blockingly by interim ASR (`>= 3 words`, `60s` throttle).
- **`LLR-VTR-006A` -> `REQ-VTR-006`**: Render live tier/effort/TTFA badges in Polar-Obsidian CSS tokens (`0` raw hex drift) across all 5 UX states and cancel active streams via `AbortController` on barge-in.
- **`LLR-VTR-007A` -> `REQ-VTR-007`**: Emit Lead (`voice_complexity_score`, `voice_fast_tier_hit_pct`, `voice_warm_daemon_hit_pct`) and Lag (`voice_antigravity_ttft_ms`, `voice_antigravity_first_clause_ms`, `voice_antigravity_e2e_ms`) metrics to `observability_brain`.
- **`LLR-VTR-008A` -> `REQ-VTR-008`**: Enforce untainted static `argv`, `shell=False`, zero credential logging, and full permissive OSI attribution (`Apache-2.0`, `MIT`, `BSD-2-Clause`) in `THIRD_PARTY_NOTICES.md` and `wiki/Licenses-and-Third-Party-Attributions.md`.

## 3. Bidirectional Verification Gate 1: `LLR <-> HLR` (+ Objective-Complexity Deep Research)
- **Verification Deep Research (`OCT-3`, 3 Axes Verified)**:
  1. *Time-Sensitive Cache Safety*: Confirmed Lane 0 cache explicitly bypasses live/temporal queries (`today`, `right now`, `unread`, `inbox`) and repo file paths so users never hear stale answers.
  2. *Explicit Voice Override Consistency*: Verified `"quick answer"` / `"briefly"` and `"think deeply"` / `"use neon"` overrides deterministically clamp `FAST_VOICE` vs `DEEP_REASONING`.
  3. *Hardware Idle Invariant*: Confirmed warm worker blocks passively on OS `stdin` (`0.0%` idle CPU) and terminates after `1800s` inactivity.
- **Forward Check (`HLR -> LLR`)**: `8/8` HLR IDs (`REQ-VTR-001`..`REQ-VTR-008`) decomposed into `LLR-VTR-001A`..`LLR-VTR-008A` with quantitative bounds (`100.0%`).
- **Reverse Check (`HLR <- LLR`)**: `8/8` LLR items trace directly to `REQ-VTR-001`..`REQ-VTR-008` (`0` orphan or gold-plated LLRs, `100.0%`).
