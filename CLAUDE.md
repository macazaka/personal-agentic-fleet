# CLAUDE.md — Anthropic Claude Code Guide for Personal Agentic Fleet

## Quick Verification Commands
- Full Preflight Gate (Doctor + 12-Layer Security + Unit Tests): `python -m fleet.tools.preflight_gate`
- Fast Unit Test Suite: `python -m pytest tests/ -q --tb=short`
- Security Audit Only: `python -m fleet.tools.security_scanner`
- Proactive Auto-Fixer & Release/Doc Sync: `python -m fleet.tools.proactive_lifecycle --stage`

## 1. Fleet Rule 1: Tier 0 Cost & Token Governance (0 Tokens / $0.00 Default)
- Personal Agentic Fleet is architected to operate at Tier 0 whenever possible.
- Never make outbound external LLM API calls when deterministic regex, local SQLite lookups, or local BM25 RAG can solve the user's intent.
- Preserve SHA-256 caching and prompt compression (`fleet/core/token_optimizer.py`).

## 2. Multi-Hyperscaler & Developer Tool Architecture
- The fleet works seamlessly across all major hyperscalers and AI developer tools:
  - **Google**: Google Antigravity CLI (`agy`), Google Gemini REST API (`generativelanguage.googleapis.com`), Google Cloud Vertex AI (`aiplatform.googleapis.com`), and Google Gemini CLI (`gemini`).
  - **Microsoft & GitHub**: Azure OpenAI Service (GPT-4o, GPT-4o-mini, o1, o3-mini), Azure AI Foundry (Phi-4, DeepSeek-R1), GitHub Models (`models.inference.ai.azure.com`), and GitHub Copilot (`gh copilot` & VS Code).
  - **Amazon Web Services (AWS)**: Amazon Bedrock Runtime with pure-stdlib SigV4 IAM & Bearer auth (Claude 3.7/3.5 Sonnet, Amazon Nova Pro, Amazon Titan, Meta Llama 3.3) and Amazon Q Developer CLI (`q`).
  - **Anthropic Claude**: Claude Code CLI (`claude`), Anthropic Direct Messages API (Claude 3.7 Sonnet, Claude 3.5 Sonnet/Haiku, Claude 3 Opus).
  - **Offline / Local**: Ollama / vLLM (Llama 3.2, Qwen 2.5 Coder, DeepSeek-R1, Mistral).
- Always route LLM completions through `HyperscalerGateway` in `fleet/core/hyperscalers.py` and developer tool invocations through `fleet/core/dev_tools.py`.

## 3. Platform & Security Rules
- All code must run natively on both **Windows 10/11** and **Linux/Ubuntu** (Python 3.10–3.14).
- Zero external socket calls during unit tests (enforced by `conftest.py` socket guard).
- Never commit raw API keys or PII: use `get_secure_secret()` or the Windows DPAPI vault (`fleet/core/crypto_vault.py`).
- Maintain a 100/100 score on the Fleet 12-layer security scanner (`python -m fleet.tools.preflight_gate`).

## 4. Laptop Hardware & Resource Constraints (Mandatory Ultra-Low CPU & Bounded RAM)
- **Zero-Polling First**: Prefer event-driven listeners, CSS attribute selectors (`[data-shortcut]::after`), and on-demand/lazy hydration over `setInterval` or continuous `requestAnimationFrame` loops.
- **Hidden-Tab & Idle Suspension**: Any periodic background timer or WebAudio `AudioContext` MUST check `document.hidden` and auto-suspend (`audioCtx.suspend()`, `clearInterval`) when idle or when its panel/dock is closed (`0.0%` idle CPU).
- **Silence & No-Op Short-Circuiting**: Real-time DSP, canvas visualizers, and telemetry loops MUST short-circuit on silence/unchanged state before running FFTs, autocorrelation, or DOM/canvas repaints, and deduplicate DOM text writes.
- **Zero-GC Hot Loops & Strictly Bounded Ring Buffers**: Pre-allocate reusable `Float32Array` / scratch buffers at module scope instead of allocating inside timers, and cap all client/server history arrays (e.g., `MAX_UTTERANCE_FRAMES = 80`, chat turns `<= 40`) to prevent RAM growth over long sessions.

## 5. Spec-Driven Development (SDD) Constitution, PII/PCI/PHI Privacy & 12-Pillar Testing Matrix
- Follow PAF's 16-Stage **Spec-Driven Development (`fleet/sdd/`)** lifecycle (`DEEP_RESEARCH -> HLR -> LLR -> HLD -> LLD -> TDD_RED -> CODING_GREEN -> VERIFIED -> PRE_COMMIT_SIGNOFF -> GIT_COMMITTED -> GITHUB_PUSHED -> GITHUB_CI_GREEN -> GITHUB_ISSUES_CLEAR -> GO_LIVE`).
- Author `@req("REQ-...")` Stage-5 TDD Red failing tests first, enforce `0` PII / PCI-DSS (Luhn PAN, Track-1/2, CVV) / HIPAA PHI leaks (`fleet/sdd/compliance_and_testing.py`), and satisfy all 12 testing pillars including `100.0%` Mandatory Integration Seam Coverage (`python -m fleet.tools.integration_coverage --enforce`).

## 6. Multi-Developer GitHub Backlog IDs, Polar-Obsidian Design System & Weekly Legal Gate
- **Multi-Developer Backlog IDs**: Every backlog item uses `BKL-<INITIALS>-<GITHUB_USER>-<NNNN>` (e.g., `BKL-MZ-macazaka-0001`, `BKL-DA-dev-alex-0042`) across `feature_backlog`, `.github/projects/paf-master-backlog.json`, GitHub Issues, Milestones, and PRs.
- **Polar-Obsidian Design System & Legal Gate**: Consume CSS tokens from `fleet/web/design_tokens.json` (`0` raw hex drift, 5 UI states) and preserve permissive OSI licenses + `DISCLAIMER.md` across all 6 surfaces + the `<= 7-day` click-wrap acknowledgment gate.
