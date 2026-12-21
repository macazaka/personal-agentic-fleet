# 📜 Licenses, Reused Libraries & Third-Party Attributions

> **Project License**: **Apache License 2.0** (`LICENSE`) | **Attribution Notice**: `NOTICE` | **Full SBOM**: `THIRD_PARTY_NOTICES.md`

Personal Agentic Fleet is governed by a strict **100% OSI-Approved Permissive License Guarantee**:
- **Permitted SPDX Licenses Only**: `Apache-2.0`, `MIT`, `BSD-2-Clause`, `BSD-3-Clause`, `ISC`, `PSF-2.0`, and `SIL OFL-1.1`.
- **Zero Copyleft, Non-Compete, or Non-Commercial Terms**: Zero `GPL`, `LGPL`, `AGPL`, `SSPL`, `BUSL`, `CC-BY-NC`, or non-compete packages or model weights are included.

---

## 1. Core Runtime Foundation (Zero Mandatory Third-Party Dependencies)

| Component | SPDX License | Steward | Scope |
| :--- | :--- | :--- | :--- |
| **Python Standard Library** (`http.server`, `sqlite3`, `ssl`, `ctypes`, `winreg`, `hashlib`, `hmac`, `urllib`, `wave`) | `PSF-2.0` | Python Software Foundation | Core AFCC microkernel, SQLite WAL, Win32 PC Optimizer (`startup`, `process`, `power`, `services`), Voice Pipeline v3 |
| **W3C Web Audio & Web Speech APIs** | W3C Royalty-Free Standard | W3C Working Groups | Browser DSP bandpass filtering, 12-D acoustic biometrics, local ASR/TTS |
| **Inter Typeface** | `SIL OFL-1.1` | The Inter Project Authors | Dashboard UI typography with system-ui fallback |

---

## 2. Optional Reused Libraries (Lazy / User Opt-In)

| Library | Ecosystem | Verified SPDX License | Usage in Personal Agentic Fleet |
| :--- | :--- | :--- | :--- |
| `cryptography` | Python | `Apache-2.0 OR BSD-3-Clause` | AES-256-GCM at-rest vault encryption & local X.509 TLS (`crypto_vault.py`, `local_tls.py`) |
| `keyring` | Python | `MIT` | Native OS credential locker / keychain |
| `PyYAML` | Python | `MIT` | Optional YAML schedule & fleet configuration parsing |
| `google-api-python-client`, `google-auth-httplib2`, `google-auth-oauthlib` | Python | `Apache-2.0` | Optional Gmail & YouTube OAuth 2.0 integrations |
| `pypdf` | Python | `BSD-3-Clause` | Optional PDF document extraction fallback |
| `mcp` | Python | `MIT` | Optional FastMCP SDK transport (`fleet/mcp_server.py`) |
| `Telethon` (`LonamiWebs/Telethon`) | Python (user opt-in outside repo) | `MIT` | Optional personal Telegram MTProto messaging bridge |
| `@whiskeysockets/baileys`, `qrcode`, `pino` | Node.js (gitignored local runtime) | `MIT` | Optional local WhatsApp Web QR sidecar bridge |
| `sherpa-onnx` (`k2-fsa/sherpa-onnx`) | Python (opt-in, zero-import probe) | `Apache-2.0` *(framework code)* | Optional air-gapped offline CPU ASR/TTS runtime detection |

---

## 3. Development, Testing & Static Analysis Tools

| Tool | Verified SPDX License | Purpose |
| :--- | :--- | :--- |
| `pytest` | `MIT` | Automated unit & integration test suite |
| `coverage` | `Apache-2.0` | Code coverage verification |
| `pyright` | `MIT` | Zero-error static type integrity gate |
| `ruff` | `MIT` | Fast Python linting & formatting in CI |
| `setuptools` | `MIT` | PEP 517 package build backend |

---

## 4. Clean-Room Architectural References (Voice Pipeline v3 — Zero Copied Code)

All code in `fleet/core/voice_pipeline.py` and `fleet/web/static/js/voice_pipeline.js` is **100% original first-party code**. Architectural patterns for the 20 voice-conversation best practices were studied strictly from OSI-approved permissive open-source repositories:

| Open-Source Reference | Verified SPDX License | Clean-Room Pattern Studied |
| :--- | :--- | :--- |
| `pipecat-ai/pipecat` & `pipecat-ai/smart-turn` | `BSD-2-Clause` | Semantic Smart-Turn EOT, spoken-clause interruption tracking, epoch flush |
| `livekit/agents` | `Apache-2.0` *(framework)* | Pre-emptive speculative generation, adaptive backchannel filter, explicit FSM |
| `k2-fsa/sherpa-onnx` | `Apache-2.0` *(framework)* | Optional offline CPU speech runtime architecture |
| `KoljaB/RealtimeSTT` & `KoljaB/RealtimeTTS` | `Apache-2.0` *(framework)* | Adaptive cadence calibration, aggressive lead-clause chunking, ASR vocabulary fixes, voice cache |
| `ufal/whisper_streaming` | `MIT` | Local-agreement (`N=2`) streaming transcript stability gate |
| `vocodedev/vocode-core` & `bolna-ai/bolna` | `MIT` | Stage latency budgets (P50/P95), slow-turn (`>650 ms`) latency masking |
| `gradio-app/fastrtc` | `MIT` | Monotonic turn-epoch stale-response guard |
| `rhasspy/piper`, `rhasspy/wyoming`, `SYSTRAN/faster-whisper`, `snakers4/silero-vad`, `speaches-ai/speaches` | `MIT` | Natural TTS unit/symbol prosody normalization, zero-cloud CPU-first design |
| `ricky0123/vad` | `ISC` | `280 ms` post-TTS reverb tail guard, speaking-state browser DSP CPU short-circuit |
| `lm-sys/RouteLLM` & `vllm-project/semantic-router` | `Apache-2.0` | Single-pass prompt + conversation context complexity & thinking-effort routing (`fleet/core/voice_turbo_router.py`) |
| `google-antigravity/antigravity-sdk-python`, `KoljaB/RealtimeVoiceChat` & `huggingface/speech-to-speech` | `Apache-2.0` | Persistent warm `stream-json` daemon pooling & two-gear urgent first-clause TTFA streaming |
| `BerriAI/litellm` *(Core SDK only)* | `MIT` | Direct Keep-Alive HTTPS SSE streaming transport adapter pattern |

### Excluded Restrictive Repositories (Legal Firewall)
- **`TEN-framework/TEN-Agent`**: Excluded due to additional non-compete / hosting terms layered onto Apache-2.0.
- **`dscripka/openWakeWord` pre-trained weights**: Excluded because default pre-trained weights are licensed under `CC-BY-NC-SA-4.0` (Non-Commercial + ShareAlike).

---

## 5. Published Scientific Acoustic & DSP Literature (First-Party Code)
- **McLeod Pitch Method (NSDF)**: Phillip McLeod & Geoff Wyvill (2005), *ICMC 2005*.
- **YIN $F_0$ Estimator**: Alain de Cheveigné & Hideki Kawahara (2002), *JASA 111(4)*.
- **Vocal Tract Length (VTL) Resonance Model**: Gunnar Fant (1960), *Acoustic Theory of Speech Production*.
- **Bark Critical-Band Scale**: Eberhard Zwicker (1961), *JASA 33(2)*.
