# 03 — High-Level Design (`SDD-VOICE-TURBO-008`)

## 1. Stage-Specific Deep Research (`HLD` Creation — Objective Complexity Tier `OCT-3`, `SCI = 0.72`, 3 Rounds)
- **Round 1 (Single-Hop NDJSON Streaming vs WebSockets vs Long-Polling)**: Selected chunked HTTP `application/x-ndjson` (`ReadableStream` in browser, `handler.wfile.flush()` in stdlib `ThreadingHTTPServer`) — delivers sub-millisecond frame delivery with `dependencies = []` (zero external WebSocket server dependency) and native `AbortController` barge-in cancellation.
- **Round 2 (Non-Blocking Warm Lease Architecture)**: Designed `WarmAntigravityDaemonPool` with `acquire(blocking=False)` turn lease so concurrent requests never suffer head-of-line deadlock, overflowing cleanly to Lane 3 while background recycling rotates workers after `10` turns.
- **Round 3 (STRIDE & CodeQL Security Boundary Review)**: Enforced `ssl.TLSVersion.TLSv1_2` minimum on Keep-Alive HTTPS sockets, untainted allowlisted model `argv` on `subprocess.Popen(..., shell=False)`, and strict `127.0.0.1` / `localhost` CSRF origin guards.

## 2. Container Architecture & Component Allocation (`[HLD-VTR-*]`)

```mermaid
flowchart LR
    UI["HLD-VTR-UI: Mahadev Voice & Antigravity Live JS"] --> API["HLD-VTR-API: Single-Hop NDJSON & Turbo Endpoints"]
    API --> ROUTER["HLD-VTR-ROUTER: Context-Aware Complexity & Prompt Pruner"]
    ROUTER --> TRANS["HLD-VTR-TRANS: 4-Lane Cache / HTTPS SSE / Warm agy Pool"]
    TRANS --> CHUNK["HLD-VTR-CHUNK: Two-Gear UrgentClauseStreamAccumulator"]
    CHUNK --> OBS["HLD-VTR-OBS: Observability Brain + Transcript Mirror + OSI Docs"]
```

| HLD Component ID | Component Name | Allocated LLRs (`Forward & Reverse`) | Responsibility |
| :--- | :--- | :--- | :--- |
| `HLD-VTR-ROUTER` | `Complexity & Sliding-Window Pruner` | `LLR-VTR-001A`, `LLR-VTR-004A` (`REQ-VTR-001`, `REQ-VTR-004`) | Scores prompt + context complexity in `< 0.5 ms` and builds compact `< 1,200`-char voice prompts. |
| `HLD-VTR-TRANS` | `4-Lane Streaming API & Warm Daemon Pool` | `LLR-VTR-002A`, `LLR-VTR-005A`, `LLR-VTR-008A` (`REQ-VTR-002`, `REQ-VTR-005`, `REQ-VTR-008`) | Multiplexes Semantic Cache, Keep-Alive Gemini HTTPS SSE, Warm `agy` `stream-json` worker, and fallback. |
| `HLD-VTR-CHUNK` | `UrgentClauseStreamAccumulator` | `LLR-VTR-003A` (`REQ-VTR-003`) | Two-gear prosody-safe urgent Clause #0 flusher for immediate TTFA. |
| `HLD-VTR-API` | `Antigravity Fast & Stream API Endpoints` | `LLR-VTR-003A`, `LLR-VTR-005A` (`REQ-VTR-003`, `REQ-VTR-005`) | Serves `/api/voice/antigravity_stream`, `/api/voice/antigravity_fast`, `/api/voice/turbo/prewarm`, and `/api/voice/turbo/status`. |
| `HLD-VTR-UI` | `Browser ReadableStream & Speculative Prewarm` | `LLR-VTR-005A`, `LLR-VTR-006A` (`REQ-VTR-005`, `REQ-VTR-006`) | Streams Clause #0 directly into `SpeechSynthesis`, updates Polar-Obsidian badges, and pre-warms during interim ASR. |
| `HLD-VTR-OBS` | `Lead/Lag Telemetry & Legal Attribution` | `LLR-VTR-007A`, `LLR-VTR-008A` (`REQ-VTR-007`, `REQ-VTR-008`) | Records 6 Lead/Lag observability metrics, mirrors transcript turns, and documents permissive OSI attributions. |

## 3. Bidirectional Verification Gate 2: `HLD <-> LLR` (+ Objective-Complexity Deep Research)
- **Verification Deep Research (`OCT-3`, 3 Axes Verified)**:
  1. *Derived Background Recycling Side-Effect*: Verified post-turn `recycle_after` rotation happens inside `finally:` *after* `result` delivery so user Turn 10 experiences `0 ms` rotation delay.
  2. *Transcript Synchronization*: Verified `HLD-VTR-OBS` mirrors completed streaming voice answers into `append_transcript_turn` and `_record_latest_antigravity_reply` so Antigravity Live UI stays in sync.
  3. *Graceful Degradation*: Verified `streamVoiceToAntigravityLive` returns `false` on non-stream environments and transparently falls back to `submitAgCommand`.
- **Forward Check (`LLR -> HLD`)**: `8/8` LLR items (`LLR-VTR-001A`..`LLR-VTR-008A`) allocated across `HLD-VTR-ROUTER`, `HLD-VTR-TRANS`, `HLD-VTR-CHUNK`, `HLD-VTR-API`, `HLD-VTR-UI`, and `HLD-VTR-OBS` (`100.0%`).
- **Reverse Check (`LLR <- HLD`)**: `6/6` HLD components trace back to authorizing LLRs (`0` unjustified HLD components, `100.0%`).
