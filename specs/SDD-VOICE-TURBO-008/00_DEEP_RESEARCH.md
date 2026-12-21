# 00 — Deep Research Dossier: Ultra-Low-Latency Voice-to-Antigravity API & Context-Aware Complexity Routing (`SDD-VOICE-TURBO-008`)

## 1. Empirical Telemetry & Root-Cause Bottleneck Audit (Measured on Host Laptop)

Direct SQLite telemetry from `observability_samples` and `observability_fleet_events` alongside live hardware benchmarking on the host **Intel Core i3-4005U (1.70 GHz, Dual-Core)** laptop confirmed 7 compounding latency bottlenecks in the legacy Voice-to-Antigravity path:

| Bottleneck | Empirical Measurement | Root Cause in Legacy Code |
| :--- | :--- | :--- |
| **1. Cold 325 MB `agy.exe` Process Spawn per Turn** | **`43,050 ms` E2E** (`38,785 ms` to first event; observability mean **`54,958.86 ms`**, max **`164,122.92 ms`**) | `_run_agy_subprocess_managed` spawned a fresh `325 MB` `agy.exe` binary on every voice turn and closed `stdin` immediately, discarding the warm runtime after 1 turn. |
| **2. Persistent Warm `stream-json` Daemon Pipe (Discovery)** | **`218 ms` to first event / `2,122 ms` to first `text_delta` / `2,237 ms` total** (**`20.3x` faster**) | Keeping `agy.exe --input-format stream-json --output-format stream-json` warm across turns with open `stdin`/`stdout` eliminates the `~38.8s` cold boot completely while streaming real-time `step_update.text_delta` tokens. |
| **3. Triple-Hop Browser Polling Loop** | **`+1,500 ms` to `+3,500 ms` dead-air overhead** | `/api/voice/stream` returned `ui_actions` -> browser ran `GET /api/antigravity/queue` -> `POST /api/antigravity/command` -> `setInterval(..., 1500)` polling until 100% turn completion before speaking syllable #1. |
| **4. Static Frontier Model + High Thinking Effort** | **`+8,000 ms` to `+25,000 ms` CoT reasoning overhead** | `antigravity.js` always passed `activeModelId` (e.g., `gemini-4-neon-high`) + `activeThinkingEffort`, bypassing `select_optimal_model_tier()` even on 5-word factual voice queries. |
| **5. Unbounded Repo & MCP Prefill Bloat** | **`118,078` input tokens** (`SLO breach event`) | Casual mentions of words like `"fleet"`, `"python"`, or `"dashboard"` ran `agy` in `repo_cwd`, loading workspace rules, hooks, and 30 MCP tool schemas for 2-sentence spoken answers. |
| **6. Full-Completion TTS Barrier** | **100% response wait before TTS start** | Browser waited for final `_finish_reply` instead of flushing Clause #0 (`6–14 words`) to `SpeechSynthesis` while Clauses #1..N continue streaming. |
| **7. Unwired Voice Semantic Cache** | **`0%` fuzzy cache reuse on voice LLM turns** | `_PROMPT_CACHE` in `token_optimizer.py` was not consulted before Antigravity voice dispatch. |

---

## 2. Multi-Round Scientific Literature Review (arXiv / ICLR / NeurIPS)

1. **LMSYS RouteLLM** (*Ong et al., arXiv:2406.18665 / ICLR 2025*): Demonstrates that single-pass query difficulty routing between a fast/lightweight model and a frontier reasoning model preserves >95% response quality while cutting latency/cost by >50%, avoiding the catastrophic dead-air double-latency trap of sequential FrugalGPT cascades when a weak model fails mid-turn.
2. **HybridLLM** (*Ding et al., ICLR 2024, arXiv:2404.14618*): Models query difficulty and quality gap jointly from input prompt structure and conversational context.
3. **FrugalGPT** (*Chen, Zaharia, Zou — Stanford, arXiv:2305.05176*): Formalizes semantic prompt caching and prompt length compression prior to model invocation.
4. **Dynamic Thinking Budget & Contextual Bandit Routing** (*arXiv 2025–2026: Adaptive Test-Time Compute & Budget-Guided Reasoning*): Dynamically allocates reasoning effort (`Low` vs `Medium` vs `High`) based on syntactic/semantic reasoning complexity, anaphoric context carryover, and latency SLA constraints, refined online via Thompson-Sampling contextual bandits.
5. **Streaming TTS Sub-Sentence Lookahead (`VoXtream`, `SpeakStream`, `FlashTTS`, `VoxServe` — arXiv 2025–2026)**: Uses an urgent first-clause flush (`~5–14 words` at punctuation/clause breaks) to minimize **Time-To-First-Audio (TTFA)** while switching to full-sentence lookahead on subsequent chunks to preserve prosody.

---

## 3. Open-Source GitHub & GitLab Repository Audit & Strict Legal License Firewall

All implementation code in `fleet/core/voice_turbo_router.py` and frontend JS is **100% original first-party clean-room code**. Architectural patterns were studied exclusively from OSI-approved permissively licensed repositories:

| Repository (GitHub / GitLab Ecosystem) | Verified SPDX License | Commercial / Apache-2.0 Compatibility | Clean-Room Architectural Pattern Adopted |
| :--- | :--- | :--- | :--- |
| **`lm-sys/RouteLLM`** | `Apache-2.0` | 100% Permissive | Single-pass multi-signal prompt + context complexity scoring into Fast/Balanced/Deep tiers (no sequential cascade dead-air). |
| **`vllm-project/semantic-router`** | `Apache-2.0` | 100% Permissive | Fast `<1 ms` domain, tool-need, and reasoning-signal classification prior to compute dispatch. |
| **`google-antigravity/antigravity-sdk-python`** | `Apache-2.0` | 100% Permissive | Persistent warm Antigravity session lifecycle & incremental `step_update.text_delta` NDJSON stream parsing. |
| **`pipecat-ai/pipecat`** | `BSD-2-Clause` | 100% Permissive | Frame-pipelined LLM `text_delta` -> urgent lead-clause accumulator -> streaming TTS synthesis + epoch barge-in abort. |
| **`livekit/agents`** | `Apache-2.0` | 100% Permissive | Pre-emptive interim-ASR speculative complexity pre-routing and daemon pre-warming during user speech. |
| **`KoljaB/RealtimeVoiceChat`** | `Apache-2.0` | 100% Permissive | Two-gear TTS chunker (urgent short first clause for TTFA, full-sentence prosodic subsequent clauses) + sliding-window memory. |
| **`huggingface/speech-to-speech`** | `Apache-2.0` | 100% Permissive | Non-blocking producer-consumer queue streaming over persistent transport. |
| **`BerriAI/litellm`** *(Core SDK only)* | `MIT` | 100% Permissive | Unified direct HTTP Keep-Alive SSE streaming adapter across Gemini REST, Ollama HTTP, OpenAI/Azure, and Anthropic. |

### Explicitly Excluded Projects (Legal Compliance Guard)
- **`NotDiamond` core router** & **`Martian` commercial router**: Excluded (proprietary/closed-source core).
- **`TEN-framework/TEN-Agent`**: Excluded (contains non-compete / commercial hosting riders layered over Apache-2.0).
- **`BerriAI/litellm/enterprise`**: Excluded (commercial enterprise license directory).
