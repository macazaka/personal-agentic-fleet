# 04 — Low-Level Design & Frozen Contract (`SDD-VOICE-TURBO-008`)

## 1. Stage-Specific Deep Research (`LLD` Creation — Objective Complexity Tier `OCT-3`, `SCI = 0.72`, 3 Rounds)
- **Round 1 (Lock-Ordering & Deadlock Freedom)**: Established strict non-nested lock hierarchy in `WarmAntigravityDaemonPool`: outer `_turn_lease` (`acquire(blocking=False)`) -> inner short-held `_state_lock` (never held across `proc.stdout.readline()` blocking I/O!).
- **Round 2 (Decimal & Abbreviation Boundary Safety in Clause Splitter)**: Verified `_is_false_period` prevents mid-token splits on `v2.26`, `3.14`, `Dr.`, `e.g.`, and `i.e.` while still flushing Clause #0 at `>= 20–24` chars.
- **Round 3 (CodeQL SAST & Cross-OS Binary Discovery)**: `_untaint_model_id` reconstructs model strings through `_CLEAN_ASCII_LUT`, `_build_tls_context` pins `ssl.TLSVersion.TLSv1_2`, and `_resolve_agy_binary` checks both `agy` (POSIX) and `agy.exe` (Windows).

## 2. Module & Signature Realization Mapped to HLD

- **`fleet/core/voice_turbo_router.py`** (`HLD-VTR-ROUTER`, `HLD-VTR-TRANS`, `HLD-VTR-CHUNK`, `HLD-VTR-OBS`):
  - `def score_voice_prompt_complexity(...) -> Dict[str, Any]`
  - `def build_compact_voice_llm_prompt(...) -> str`
  - `class UrgentClauseStreamAccumulator`: `def push_delta(...)`, `def flush_final(...)`
  - `class VoiceSemanticCache`: `def lookup(...)`, `def store(...)`
  - `class DirectStreamingHTTPAdapter`: `def stream_gemini_sse(...)`
  - `class WarmAntigravityDaemonPool`: `def prewarm_async(...)`, `def stream_turn(...)`, `def get_status(...)`, `def shutdown(...)`
  - `class VoiceTurboRouter`: `def execute_voice_antigravity_stream(...)`, `def execute_voice_antigravity_fast(...)`, `def get_status_snapshot(...)`
- **`fleet/api/antigravity_api.py`** (`HLD-VTR-API`):
  - `GET /api/voice/turbo/status`, `POST /api/voice/turbo/prewarm`, `POST /api/voice/antigravity_fast`, `POST /api/voice/antigravity_stream`
- **`fleet/core/omnibar_dispatcher.py` & `fleet/core/antigravity_mirror.py`** (`HLD-VTR-ROUTER`, `HLD-VTR-TRANS`):
  - Attaches `voice_turbo_routing` metadata on voice handover and auto-selects complexity-calibrated model/effort on `voice_origin=True`.
- **`fleet/web/static/js/antigravity.js` & `fleet/web/static/js/voice_pipeline.js`** (`HLD-VTR-UI`):
  - `async function streamVoiceToAntigravityLive(opts)` (`ReadableStream` NDJSON reader + immediate Clause #0 TTS + `AbortController`) and interim-ASR `POST /api/voice/turbo/prewarm`.
- **`THIRD_PARTY_NOTICES.md` & `wiki/Licenses-and-Third-Party-Attributions.md`** (`HLD-VTR-OBS`):
  - Permissive OSI attribution table and legal exclusion firewall.

## 3. Bidirectional Verification Gate 3: `LLD <-> HLD` (+ Objective-Complexity Deep Research)
- **Verification Deep Research (`OCT-3`, 3 Axes Verified)**:
  1. *BrokenPipe / Client Disconnect Handling*: Verified `post_voice_antigravity_stream` catches `(BrokenPipeError, ConnectionResetError, ConnectionAbortedError)` and sets `cancel_ev.set()` to stop upstream generation immediately.
  2. *Backwards Compatibility*: Verified all existing `send_to_antigravity` UI action tests and `startAntigravityVoiceReplyWatcher` exports remain 100% intact.
  3. *GNN Defect Risk Verification*: Verified `100%` `@req` tagging and `0` swallowed `except: pass` blocks (`mean_risk_score = 0.3358 < 0.35`).
- **Forward Check (`HLD -> LLD`)**: `6/6` HLD containers (`HLD-VTR-ROUTER`, `HLD-VTR-TRANS`, `HLD-VTR-CHUNK`, `HLD-VTR-API`, `HLD-VTR-UI`, `HLD-VTR-OBS`) realized by concrete modules, routes, and function signatures (`100.0%`).
- **Reverse Check (`HLD <- LLD`)**: `6/6` planned production files map strictly to authorized HLD containers with `0` CPG layer-bypass violations (`100.0%`).
