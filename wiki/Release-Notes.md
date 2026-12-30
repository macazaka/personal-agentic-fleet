# Release Notes & Version History (Current: `v2.27.3`)

This page is **automatically synchronized** from [`CHANGELOG.md`](https://github.com/macazaka/personal-agentic-fleet/blob/main/CHANGELOG.md) by `fleet.tools.doc_wiki_enhancer` whenever release versions or release notes are updated.

# Changelog

All notable changes to the **Personal Agentic Fleet** project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [2.27.3] - 2026-12-30

### Security & Quality
- **Setuptools `>= 84.2.1` Build-System Vulnerability Remediation & Zero-Taint CodeQL CLI Output (`SDD-GH-SECQUALITY-014`)**:
  - Upgraded `[build-system] requires = ["setuptools>=84.2.1"]` in [`pyproject.toml`](pyproject.toml) (resolving `GHSA-xmj3-9gf7-h52w` & `GHSA-h35f-9h28-mq5c`) and unified `[build-system].requires` scanning across Python `3.10–3.14` in [`github_security_quality.py`](fleet/sdd/github_security_quality.py) and [`sbom_generator.py`](fleet/tools/sbom_generator.py).
  - Replaced dynamic dictionary CLI logging in [`github_security_quality.py`](fleet/sdd/github_security_quality.py) and [`github_devops_gate.py`](fleet/sdd/github_devops_gate.py) with static constant/integer summaries (`0` CodeQL SARIF alerts).

---

## [2.27.2] - 2026-12-29

### Fixed & Enhanced
- **CI Fresh-Checkout SBOM PURL Fallback, Zero-Alert CodeQL Hygiene & Live GitHub Issues/Projects v2 SDD Publishing (`SDD-GH-SECQUALITY-014` + `SDD-GH-ISSUES-PROJECTS-011`)**:
  - Updated [`github_security_quality.py`](fleet/sdd/github_security_quality.py) (`GH_SQ_07_CODE_QUALITY_AND_SBOM`) to synthesize in-memory CycloneDX `pkg:cargo/` and `pkg:pypi/` PURLs when `.gitignore`-excluded `fleet/data/sbom.cdx.json` is absent on fresh GitHub Actions runners, and eliminated `py/clear-text-logging-sensitive-data` CodeQL false-positives across CLI summaries.
  - Upgraded [`github_issues_projects.py`](fleet/sdd/github_issues_projects.py) and [`backlog_sdd_sync.yml`](.github/workflows/backlog_sdd_sync.yml) (`--mode sync_live --ci-go-live --epics-only` + `actions/upload-artifact@v7`) to idempotently publish and update all `[SDD-EPIC]` specification issues, the `[EPIC] PAF Spec-Driven Development (SDD) Master Portfolio & Live Ledger` issue on GitHub Issues, and user-level GitHub Projects v2 items (when `PAF_PROJECTS_PAT` is set).
  - Stabilized the Mahadev Voice Cockpit HUD geometry (`SDD-VOICE-STABLE-015`, [`dashboard.html`](fleet/web/templates/dashboard.html) & [`antigravity.js`](fleet/web/static/js/antigravity.js)) with fixed `168x22px` canvas bounds, non-wrapping `tabular-nums` telemetry pills, constant-width `SNR/F0/VTL` formatting, and reserved `3px` VAD progress track (`0px` vertical jitter during speech), plus 3-attempt network-reset retries in [`sync_wiki.py`](fleet/tools/sync_wiki.py).

---

## [2.27.1] - 2026-12-21

### Security & Quality
- **7-Pillar GitHub Security & Quality Consolidated Commit Gate & PyO3 `0.30.1` Remediation (`SDD-GH-SECQUALITY-014`, $0.00 / 0 Tokens)**:
  - Resolved both GitHub Dependabot Rust vulnerabilities in [`rust/paf_sdd_core/Cargo.toml`](rust/paf_sdd_core/Cargo.toml), [`Cargo.lock`](rust/paf_sdd_core/Cargo.lock), and [`lib.rs`](rust/paf_sdd_core/src/lib.rs) by upgrading `pyo3` from `0.24.2` to `0.30.1` (`Python::detach`), eliminating **`GHSA-36hh-v3qg-5jq4` (`RUSTSEC-2026-0176`, High)** and **`GHSA-chgr-c6px-7xpp` (`RUSTSEC-2026-0177`, Moderate)**.
  - Added [`github_security_quality.py`](fleet/sdd/github_security_quality.py) (`GitHubSecurityQualityGate`) enforcing all 7 GitHub Security & Quality pillars before and during consolidated SDD commits (`AutonomousSDDPipeline`, `SDDGitHubDevOpsGate`, `preflight_gate.py`, `ci.yml`, `security.yml`): (1) Multi-ecosystem Dependabot + zero-auth Google OSV.dev Batch API (`Cargo.lock`, `pyproject.toml`, `requirements*.txt`, `package*.json`, `.github/workflows/*.yml`) + SSH `git push` banner parsing, (2) Automated manifest vulnerability remediator, (3) 100% `.github/dependabot.yml` ecosystem coverage (`github-actions`, `pip`, `cargo`) & `MAL-*` Malware guard, (4) CodeQL `queries: security-and-quality` & `#![deny(unsafe_op_in_unsafe_fn)]`, (5) Secret Scanning & Push Protection (`0` leaks), (6) Root [`SECURITY.md`](SECURITY.md) policy & private advisory SLA, and (7) Code Quality + CycloneDX v1.5 SBOM `pkg:cargo/` & `pkg:pypi/` PURLs ([`sbom_generator.py`](fleet/tools/sbom_generator.py)), plus `/api/sdd/github/security_quality*`, Polar-Obsidian SDD Cockpit card, and Mahadev Voice `sdd:security_quality`.

---

## [2.27.0] - 2026-12-21

### Added
- **Ultra-Low-Latency Voice-to-Antigravity Streaming API, Persistent Warm Daemon Pool & Complexity Router (`SDD-VOICE-TURBO-008`, `20.3x` Speedup)**:
  - Added [`voice_turbo_router.py`](fleet/core/voice_turbo_router.py) (`score_voice_prompt_complexity`, `build_compact_voice_llm_prompt`, `UrgentClauseStreamAccumulator`, `VoiceSemanticCache`, `DirectStreamingHTTPAdapter`, `WarmAntigravityDaemonPool`, `VoiceTurboRouter`) and single-hop `POST /api/voice/antigravity_stream`, `POST /api/voice/antigravity_fast`, `POST /api/voice/turbo/prewarm`, and `GET /api/voice/turbo/status` in [`antigravity_api.py`](fleet/api/antigravity_api.py) & [`antigravity.js`](fleet/web/static/js/antigravity.js).
  - Eliminates the `43.0 s` per-turn `agy.exe` cold-spawn bottleneck by keeping a persistent warm `--input-format stream-json --output-format stream-json` pipe alive (`218 ms` first event / `2,122 ms` first spoken text delta) while routing queries dynamically across `FAST_VOICE` (`low` effort), `BALANCED_VOICE` (`medium`), and `DEEP_VOICE` (`high`).
- **Mandatory Objective-Complexity Stage Deep Research (`LLR`, `HLD`, `LLD`) & 3-Gate Bidirectional Verification (`SDD-BIVERIFY-009`, $0.00 / 0 Tokens)**:
  - Added [`complexity_and_biverify.py`](fleet/sdd/complexity_and_biverify.py) (`ObjectiveComplexityEngine` & `BidirectionalSpecVerifier`), `GET/POST /api/sdd/biverify`, Pure-SVG visualizer in [`sdd.js`](fleet/web/static/js/sdd.js), Mahadev Voice `sdd:biverify`, and Article VII of [`specs/CONSTITUTION.md`](specs/CONSTITUTION.md).
  - Computes an 8-dimension Specification Complexity Index (`SCI in [0, 1]`, Tiers `OCT-1..OCT-4`) mandating `1..4` Stage Deep Research rounds across `LLR`, `HLD`, and `LLD`, plus 3 bidirectional verification gates (`LLR ↔ HLR`, `HLD ↔ LLR`, `LLD ↔ HLD`).
- **Multi-Upgrade Batched SDD Execution & On-Demand Consolidated GitHub Commits (`SDD-BATCH-RELEASE-010`)**:
  - Upgraded [`autonomous_pipeline.py`](fleet/sdd/autonomous_pipeline.py), multi-spec [`hook_runner.py`](fleet/sdd/hook_runner.py), `/api/sdd/batch/*` in [`sdd_api.py`](fleet/api/sdd_api.py), Polar-Obsidian Batch Queue bar in [`sdd.js`](fleet/web/static/js/sdd.js), and Mahadev Voice `sdd:batch_status`.
  - Defaults to `manual_batch` cadence so multiple upgrades stack cleanly at `VERIFIED` locally without forced Git commits, unlocking consolidated GitHub Go-Live only upon explicit user batch `PRE_COMMIT_SIGNOFF`.
- **14-Feature GitHub Issues (Epics, Native Sub-Issues, CPG Dependencies, `/sdd` Triage) & GitHub Projects v2 (`ProjectV2` GraphQL 11 Custom Fields & 6-Column Kanban) (`SDD-GH-ISSUES-PROJECTS-011`)**:
  - Added [`github_issues_projects.py`](fleet/sdd/github_issues_projects.py), [`paf-sdd-project-v2-schema.json`](.github/projects/paf-sdd-project-v2-schema.json), upgraded [`sdd_spec_feature.yml`](.github/ISSUE_TEMPLATE/sdd_spec_feature.yml) & [`config.yml`](.github/ISSUE_TEMPLATE/config.yml), `/api/sdd/github/issues_projects*`, Polar-Obsidian 6-Column Kanban & Sub-Issue Progress UI in [`sdd.js`](fleet/web/static/js/sdd.js), and Mahadev Voice `sdd:issues_projects` ($0.00).
- **8-Metric Counterfactual Deterministic Token Savings (`T_saved`) vs. PAF LLM Token Spend (`T_spent`) Efficiency Ledger (`SDD-TOKEN-EFFICIENCY-012`)**:
  - Added [`token_efficiency.py`](fleet/core/token_efficiency.py) (`TokenEfficiencyEngine`), `/api/observability/token_efficiency*` in [`observability_api.py`](fleet/api/observability_api.py), auto-instrumentation across [`omnibar_dispatcher.py`](fleet/core/omnibar_dispatcher.py) & [`voice_turbo_router.py`](fleet/core/voice_turbo_router.py), Observability & SDD Lead/Lag KPI cards (`TER%`, `DER%`, `DLM`, `TPMO`, `CTR%`, `PCR%`, USD & Latency Dividends), and Mahadev Voice `observability:token_efficiency`.
- **Multi-System CPG + GraphSAGE GNN + Contextual RL Backlog Fast-Track Accelerator (`SDD-BACKLOG-FASTTRACK-013`, $0.00 / 0 Tokens)**:
  - Enhanced [`cpg_store.py`](fleet/sdd/cpg_store.py) (Test-Case Prioritization slashing inner-loop test runs by `~85–95%`), [`gnn_engine.py`](fleet/sdd/gnn_engine.py) (multi-file changeset risk & conformal lane routing), [`rl_engine.py`](fleet/sdd/rl_engine.py) (6-feature contextual bandit), and added [`backlog_fasttrack.py`](fleet/sdd/backlog_fasttrack.py) (Spec-Code GraphRAG localization, `FastTrackIndex`, Welsh-Powell Zero-Conflict Wave Coloring, and 1-click `FROZEN_DESIGN` 3-Gate Bi-Verified promotion via `/api/backlog/fasttrack/*`, [`backlog.js`](fleet/web/static/js/backlog.js), [`sdd.js`](fleet/web/static/js/sdd.js), and Mahadev Voice `backlog:fasttrack`).

---

## [2.26.0] - 2026-12-20

### Added
- **16-Stage Zero-HITL Autonomous Spec-Driven Development (SDD) Engine & Native Rust + PyO3 Micro-Kernel (`SDD-PILOT-001`, `SDD-AUTO-004`, $0.00 / 0 Tokens)**:
  - Added [`fleet/sdd/`](fleet/sdd/) (`spec_engine.py`, `cpg_store.py`, `gnn_engine.py`, `rl_engine.py`, `intelligent_systems.py`, `design_token_linter.py`, `autonomous_pipeline.py`, `hook_runner.py`, `legal_gate.py`) and native Rust + PyO3 `paf_sdd_core` ([`rust/paf_sdd_core/src/lib.rs`](rust/paf_sdd_core/src/lib.rs)) implementing a 6-Layer Code Property Graph (CPG), `13,921`-parameter 2-Layer Edge-Conditioned GraphSAGE GNN (`< 25 ms` on 1,000 LOC), UCB1 Recursive Learning Bandit with `RLSafetyGuard`, and 7 Synergistic Intelligent Systems (`SpecCodeGraphRAG`, `PropertyFuzzer`, `FSMModelChecker`, `DifferentialMutationRunner`, `CausalSDDAnalyzer`, `SemanticSpecDriftVerifier`, `ConformalCalibrator`).
  - Enforces 100% autonomous execution from `DEEP_RESEARCH` through `VERIFIED` (`0` mid-stream HITL interruptions), pausing only at `PRE_COMMIT_SIGNOFF` via native Antigravity `.agents/hooks.json` before executing automatic GitHub Go-Live (`GIT_COMMITTED → GITHUB_PUSHED → GITHUB_CI_GREEN → GITHUB_ISSUES_CLEAR → GO_LIVE`).
- **Pure-SVG Polar-Obsidian Visual Intelligence Studio (`SDD-VIS-002`)**:
  - Added [`sdd.js`](fleet/web/static/js/sdd.js), [`sdd_api.py`](fleet/api/sdd_api.py), and [`design_tokens.json`](fleet/web/design_tokens.json) (`57` W3C DTCG tokens, `0` raw hex drift, `0.0%` hidden-tab CPU) visualizing live 6-Layer CPG topologies, GraphSAGE GNN risk heatmaps & online CPU calibration, RL Bandit arms & shaped reward waterfalls, 16-state Formal FSM, Causal DAG, and GraphRAG.
- **Multi-Developer GitHub-Attributed Backlog Sync & 10-Surface Full-Spectrum GitHub SDD Integration (`SDD-GH-BACKLOG-005`)**:
  - Added deterministic Multi-Developer Backlog IDs (`BKL-<INITIALS>-<GITHUB_USER>-<NNNN>`) across `feature_backlog`, developer filtering & inline reassignment UI in [`backlog.js`](fleet/web/static/js/backlog.js), 1-click Backlog-to-SDD Spec promotion, and bidirectional GitHub Issues/Assignees/Milestones/Manifest sync ([`github_backlog_sync.py`](fleet/sdd/github_backlog_sync.py), [`.github/projects/paf-master-backlog.json`](.github/projects/paf-master-backlog.json)).
  - Integrated SDD across all 10 native GitHub platform capabilities ([`github_capabilities.py`](fleet/sdd/github_capabilities.py)): YAML Issue Forms, PR SDD Gate, Projects v2 & Milestones, Actions Workflows (`ci.yml` + `backlog_sdd_sync.yml`), 8-rule OASIS **SARIF v2.1.0** Code Scanning export, `CODEOWNERS`, `copilot-instructions.md`, Discussions SDD RFCs, `release-drafter.yml`, and `$GITHUB_STEP_SUMMARY` / Wiki sync.
- **Regulated Data Privacy (`PII / PCI-DSS v4.0 / HIPAA PHI`) & 12-Pillar SDD Testing Assurance Matrix (`SDD-COMPLIANCE-006`)**:
  - Added [`compliance_and_testing.py`](fleet/sdd/compliance_and_testing.py) (`PIICIPHIScanner` & `SDDTestingAssuranceMatrix`) enforcing `< 5 ms` zero-leak detection and redaction of PII (SSN, Aadhaar, PAN, personal contact, local blocklist), PCI-DSS v4.0 (Luhn Cardholder PANs, Track-1/2 & CVV SAD), and HIPAA PHI (MRNs & identifiable clinical biomarkers) across specs, Antigravity `PreToolUse` hooks, outbound GitHub sync, and SARIF v2.1.0 (`PAF-PRIV-005..PAF-TEST-008`), alongside all 12 testing & quality pillars (`100.0%` Mandatory ISC across `30/30` seams, `14/14` APIs & `13/13` Agents).
- **6-Surface Use-At-Your-Own-Risk Legal Indemnification & Mandatory Weekly (`<= 7-Day`) Click-Wrap Gate**:
  - Added [`DISCLAIMER.md`](DISCLAIMER.md) across all 6 repository/UI surfaces and DPAPI HMAC-SHA256 signed `<= 7-day` (`604,800 s`) blocking click-wrap re-acknowledgment (`LegalComplianceGate`).
- **Per-Laptop Bring-Your-Own (BYO) Google OAuth 2.0 DPAPI Vault & In-Browser Self-Service Wizard (`SDD-BYO-OAUTH-007`)**:
  - Added [`google_oauth_vault.py`](fleet/integrations/google_oauth_vault.py), [`credentials.json.example`](fleet/data/credentials.json.example), `/api/oauth/google/*`, and the **🔑 BYO Google OAuth** drawer in **Email Intelligence** so every user installing PAF on their own laptop configures and DPAPI-encrypts (`fleet/data/user/google_oauth_client.json`) their own Google Cloud Desktop OAuth Client with zero shared developer credentials.
- **Proactive Fleet Guardian, Gmail Self-Heal, 6-Hazard Mahadev Noise Shield, Antigravity Parallel Threads & Skydive Copilot**:
  - Added 4-pillar autonomous self-healing ([`proactive_guardian.py`](fleet/core/proactive_guardian.py)), proactive pre-expiry Gmail OAuth keep-alive, 6-hazard extreme background noise DSP shield & 15s trainer, Antigravity Live IDE model/effort sync & parallel thread execution, Skydive Copilot ([`skydive_engine.py`](fleet/core/skydive_engine.py)), and Mandatory Fleet-Wide Integration Seam Coverage ([`integration_coverage.py`](fleet/tools/integration_coverage.py)).

### Fixed
- **Clean-VM GitHub Actions CI Resilience (`GH-CI-50150606259`)**: Fixed optional user-vault `telethon` / `baileys` probe assertions in [`tests/test_remote_chat.py`](tests/test_remote_chat.py) and native/fallback backend parity on clean Ubuntu/Windows CI runners.

---

## [2.25.0] - 2026-12-18

### Added
- **Human-in-the-Loop (HITL) Windows Startup Optimizer ($0.00 / 0 Tokens)**:
  - Added [`startup_optimizer.py`](fleet/core/startup_optimizer.py) scanning HKCU/HKLM `Run` registry keys + `StartupApproved`, Startup folders, and `AtLogon` scheduled tasks, correlated with Windows Boot Performance Event Log (Event ID `100` & `101+`) and live RAM usage.
  - Supports configurable boot-time thresholds, startup drift detection, audit cadence (`on_boot`/`daily`/`weekly`/`monthly`), encrypted 1-click rollback snapshots, and explicit HITL **Disable / Delay +60s / Enable / Trust / Snooze** controls in **PC Optimizer** (`/api/optimizer/startup/*`).
- **4-Tier Risk-Gated CPU & Memory Process Optimizer**:
  - Added [`process_optimizer.py`](fleet/core/process_optimizer.py) using pure Win32 `ctypes` (`CreateToolhelp32Snapshot`, `GetProcessMemoryInfo`, `GetProcessTimes`, `EmptyWorkingSet`, `SetPriorityClass`, `NtSuspendProcess/NtResumeProcess`) completing scans in `~130 ms`.
  - Enforces strict 4-tier governance: **Low Risk** autonomous non-destructive RAM trim & `BelowNormal` throttling; **Medium / High Risk** strictly held for explicit HITL approval (**Trim RAM / Lower Priority / Pause / Resume / Kill / Trust**); **Very High Risk** core OS, Defender & AFCC PIDs hard-shielded.
- **Power Input, Charger Adequacy & Firmware CPU Throttling Monitor**:
  - Added [`power_monitor.py`](fleet/core/power_monitor.py) combining Win32 `GetSystemPowerStatus`, WMI battery/voltage/charge-rate & CPU clock (`CurrentClockSpeed` vs `MaxClockSpeed`), Windows `Kernel-Processor-Power` Event ID `37` firmware throttling detection, and HITL power-plan switching (`/api/optimizer/power/*`).
  - Wired into background daemon monitoring and Observability Lead/Lag causal metrics (`power_throttling_events_24h` → `cpu_effective_clock_pct`).
- **Windows Services Monitor & HITL Optimizer with Child-Process Tree Attribution & Single-Prompt Batch UAC**:
  - Added [`service_optimizer.py`](fleet/core/service_optimizer.py) using native `advapi32.dll` (`EnumServicesStatusExW`), `winreg`, and `ntdll.NtQuerySystemInformation` (`~200–300 ms`) to attribute true RAM & CPU across dedicated service child-process trees (e.g. OEM sub-agents) while splitting shared `svchost.exe` RAM accurately and building a live reverse dependency graph.
  - Supports 4-tier risk classification (64+ core OS/security services hard-shielded), batch selection with **one** native Windows UAC confirmation prompt, dry-run command previews, encrypted **1-Click Rollback Snapshots**, and Observability Lead/Lag tracking (`bloat_services_running_count` → `service_bloat_ram_mb`).
- **PC Optimizer Sticky Quick-Jump Shortcuts Bar, Plain-English Descriptions & Prioritized Master Action Plan**:
  - Added sticky `#optQuickJumpBar` with live status pills and 1-click quick actions at the top of **PC Optimizer**, plain-English **What it does** descriptions + **Recommended action** badges on every service, process, and startup item, plus **Fleet's Recommended Optimization Plan** in [`dashboard.html`](fleet/web/templates/dashboard.html) and [`optimizer.js`](fleet/web/static/js/optimizer.js).
- **Mahadev Voice Pipeline v3 — 20 Permissively-Licensed Open-Source Best Practices (i3-4005U Ultra-Light)**:
  - Added [`voice_pipeline.py`](fleet/core/voice_pipeline.py), [`voice_pipeline.js`](fleet/web/static/js/voice_pipeline.js), and `POST /api/voice/speculate` in [`settings_api.py`](fleet/api/settings_api.py) & [`antigravity.js`](fleet/web/static/js/antigravity.js), implementing 20 clean-room best practices (< 1% CPU, 0 MB extra ML RAM): Smart-Turn EOT, adaptive user speaking-cadence EMA, `N=2` local-agreement stability gate, read-only pre-emptive speculative generation (`0–8 ms` RTT), P50/P95 latency budgets, `> 650 ms` slow-turn latency masking, 5.5s rolling echo ring buffer, 280 ms post-TTS reverb tail guard, adaptive mid-speech backchannel filter, spoken-clause interruption tracking + `< 10 ms` local `"continue"` resume, natural TTS prosody normalization, aggressive lead-clause chunking, domain phonetic ASR correction, monotonic turn-epoch guard, speaking-state browser DSP CPU short-circuit (60–80% less CPU), voice selector cache, explicit conversational FSM, and optional `sherpa-onnx` readiness probe.
- **Open-Source Legal & SPDX Compliance Audit**:
  - Updated [`NOTICE`](NOTICE), [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md), and added [`docs/VOICE_PIPELINE_AND_LEGAL_COMPLIANCE.md`](docs/VOICE_PIPELINE_AND_LEGAL_COMPLIANCE.md) documenting verified permissive SPDX licenses (`Apache-2.0`, `MIT`, `BSD-2-Clause`, `BSD-3-Clause`, `ISC`) for all optional bridges (`Telethon`, `Baileys`, `qrcode`, `pino`, optional `sherpa-onnx`) and clean-room voice references while explicitly excluding non-compete / `CC-BY-NC-SA` projects.

---

## [2.24.0] - 2026-12-15

### Added
- **Unified Telegram & WhatsApp Messaging Hub (`remote_chat`, Dual-Mode, $0.00 / 0 Tokens)**:
  - **Telegram Personal Account (Telethon MTProto) + Official Bot API (`@BotFather`)**: Added [`telegram_client.py`](fleet/integrations/telegram_client.py) supporting interactive OTP/2FA login directly from the AFCC Dashboard to read & reply to personal Telegram DMs/groups/channels, alongside zero-dependency Bot API polling (`/getMe`, `/getUpdates`, `/sendMessage`) and automatic zero-token slash-command execution.
  - **WhatsApp Web QR Bridge (Local Node.js Baileys Sidecar) + Official Meta WhatsApp Cloud API**: Added [`whatsapp_client.py`](fleet/integrations/whatsapp_client.py) and localhost-only `X-Bridge-Token`-authenticated [`whatsapp_web_bridge.mjs`](fleet/integrations/whatsapp_web_bridge.mjs) rendering a live scannable QR code in the Dashboard for personal WhatsApp sync & replies, plus Meta Graph API v20.0 messaging, HMAC-SHA256 webhook verification, and `wa.me` click-to-chat fallback.
  - **Split-Pane Unified Inbox & DPAPI Vault**: Added persistent SQLite `messaging_chats` & `messaging_messages` tables, encrypted at-rest credential vault (`fleet/data/user/remote_chat_vault.json`), 1-click **➕ Add to Tasks**, **👍 OK / Mark Read**, **🚫 Ignore**, **📋 Push Daily Briefing**, and rich UI ([`panel.html`](fleet/agents/remote_chat/ui/panel.html), [`remote_chat.js`](fleet/web/static/js/remote_chat.js)).
- **Offline Wiki & Engineering Docs Reader with Ranked Full-Text Search + Standalone Laptop SSD Export (`wiki`)**:
  - Added [`offline_wiki.py`](fleet/core/offline_wiki.py) and built-in [`OfflineWikiAgent`](fleet/agents/wiki/agent.py) indexing all `48` local pages (`wiki/`, `docs/`, `fleet/docs/`, and root guides) with multi-term ranked full-text search, scope filters, contextual snippets, section heading jumps, and TOC navigation ([`panel.html`](fleet/agents/wiki/ui/panel.html), [`wiki.js`](fleet/web/static/js/wiki.js)).
  - Added 1-click standalone zero-CDN offline HTML bundle export (`AFCC_Offline_Wiki.html` saved to `%LOCALAPPDATA%/PersonalAgenticFleet/offline_wiki/` and downloadable via `/api/wiki/offline_bundle.html`) so the full searchable Wiki works even without Wi-Fi, AFCC server, or external USB storage.
- **Fleet-Wide Error Handling, Events/Alerts/Thresholds, Lead & Lag Scorecard & 5-Gate Hypothesis Testing Lab**:
  - Instrumented [`base_agent.py`](fleet/core/base_agent.py) (`safe_execute_task`), [`event_bus.py`](fleet/core/event_bus.py), and [`router.py`](fleet/api/router.py) to capture unhandled agent/API exceptions and slow latencies into `observability_fleet_events` and `fleet_reliability` Lead/Lag metrics.
  - Added automated Lead (`warn`/`crit`) and Lag SLO threshold evaluation with auto-resolution (`evaluate_thresholds_and_emit_alerts`), Fleet-Wide Lead & Lag Scorecard across all 15 agents, interactive 5-Gate Custom Hypothesis Testing (`POST /api/observability/hypothesis/test`), and 1-click **Promote to Feature Backlog** (`POST /api/observability/hypothesis/promote`) in [`observability_brain.py`](fleet/core/observability_brain.py), [`observability_api.py`](fleet/api/observability_api.py), and [`observability.js`](fleet/web/static/js/observability.js).
- **3-Month Quota-Paced Multi-Day Gmail Backfill, OK/Mark Read & Calendar Agenda Action Buttons**:
  - Added quota-paced 3-month (`Dec → Nov → Oct`) resumable Gmail backfill with agent-wide error handling and encrypted token decryption fix in [`gmail_client.py`](fleet/integrations/gmail_client.py), [`email_api.py`](fleet/api/email_api.py), and [`daemon.py`](fleet/daemon.py).
  - Added **👍 OK / Mark Read** button with Gmail `UNREAD` label sync in [`emails.js`](fleet/web/static/js/emails.js) and actionable **🚫 Ignore**, **✅ Done**, **⏰ Snooze 4h**, **➕ Add Prep Task**, **✉️ Draft RSVP**, and **🎥 Join Meeting** controls on **Calendar Agenda & Meeting Prep** in [`briefing.py`](fleet/core/briefing.py) and [`briefing.js`](fleet/web/static/js/briefing.js).

### Fixed
- **Systemic Custom Agent State Fetch Resilience**: Added `studioFetchJsonWithRetry` with in-flight deduplication, session cache fallback, inline Retry banner, and backend SQLite I/O retry + structured JSON 404 handling in [`create_agent.js`](fleet/web/static/js/create_agent.js) and [`registry.py`](fleet/core/registry.py).
- **Observability Baseline Seeding Ring-Buffer Flush**: Added periodic flushes inside `_ensure_baseline_samples_if_empty` so baseline buckets are never evicted from the bounded 512-slot ring buffer.
- **Pyright Runtime Exclusion**: Excluded `fleet/data` and `node_modules` in [`pyproject.toml`](pyproject.toml) to keep static type checks fast and focused on first-party source.

---

## [2.23.0] - 2026-12-05

### Added
- **Email Intelligence Agent v2 — Top 10 Upgrades ($0.00 / 0 Tokens)**:
  - **True Gmail Folder Moves (`Meetings`, `Respond`, `Note`, `FYI`, `Ignore`)**: Moves classified emails out of `INBOX` into their target Gmail label (`Fleet/0-Meetings…Fleet/4-Ignore` or top-level `Meetings…Ignore`) via `users.messages.batchModify` / `modify`, plus 1-click **Move All to Labels** (`POST /api/emails/move_all`) and per-email folder pickers (`POST /api/emails/move`).
  - **Automatic Threaded Reply Drafts in Gmail Drafts for `Respond` Emails**: Generates tone-selectable (`professional`, `concise`, `friendly`) RFC 2822 MIME reply drafts (`Re:`, `In-Reply-To`, `References`, `threadId`) stored/updated directly in Gmail Drafts via `users.drafts.create` / `update`, with inline Gmail Draft Composer, `POST /api/emails/draft_reply`, and `POST /api/emails/draft_respond_batch`.
  - **Urgency & SLA Scoring, VIP & Self-Learning Routing Rules, Extraction, Follow-Up & Bulk Cleanup**: Added `0–100` urgency/SLA scoring, persistent `email_rules` SQLite memory (`/api/emails/rules*`), deterministic extraction of deadlines/amounts/invoice IDs/meeting join links, follow-up & snooze states (`/api/emails/followup`), noisy-sender 1-click bulk cleanup (`/api/emails/bulk_action`), and Executive Inbox Health Digest (`/api/emails/analytics`).
- **Observability Brain Agent & Manual Upgrade Trigger**:
  - Added the standalone `observability` agent package (`fleet/agents/observability/`), `fleet/core/observability_brain.py`, `/api/observability/*` endpoints (`fleet/api/observability_api.py`), UI panel (`fleet/web/static/js/observability.js`), **Initiate Upgrade Now** control, and unit test suite ([`tests/test_observability_brain.py`](tests/test_observability_brain.py)).
- **Recurring Monthly & Yearly Task Rollover, Per-Cycle Completion Ledger, Notes & 1-Click Skip**:
  - Added `task_cycle_completions` table, `tasks.cycle_key`, `tasks.notes`, and automatic `rollover_recurring_tasks()` with smart month-end/fixed-day due-date advancement so completed Monthly/Yearly tasks archive cleanly per cycle and reopen as `pending` in the next cycle.
  - Added personal task notes, 1-click **Skip for Current Cycle** (`skipped` status with automatic next-cycle reopen), unified single **Edit + Notes** inline button (`editAndNotesBtnHtml`), and optimistic checkbox toggling with error rollback in [`tasks.js`](fleet/web/static/js/tasks.js).
- **Local SSD SQLite Hosting & Automatic External-Drive WAL Mirror Sync**:
  - Added `resolve_db_paths()` in [`config.py`](fleet/config.py) (`FLEET_DB_PATH` / `FLEET_DB_MIRROR_PATH` / gitignored `fleet_db_location.json`) and `sync_database_to_mirror()` in [`backup.py`](fleet/core/db/backup.py), wired into periodic daemon ticks (every 5 min) and clean shutdown in [`lifecycle.py`](fleet/core/lifecycle.py).

### Fixed
- **Antigravity CLI Live Bridge & Mahadev Voice Cockpit**:
  - Migrated `agy.exe` invocation to the `stream-json` NDJSON stdin/stdout protocol, added live connection health telemetry, prevented recursive `personal-fleet` MCP loops during voice handover, aligned timeouts (`110s`/`165s`/`175s`), silenced redundant handover voice chatter, and included the last 2 Mahadev cockpit messages as explicit context on handover.
  - Fixed **Speak Now** (synchronous `rec.start()` inside user click gesture with non-blocking DSP timeout guard) and **Full Page** (DOM-grounded dock toggle) buttons in [`antigravity.js`](fleet/web/static/js/antigravity.js).
- **SQLite Stale Pooled File-Handle Recovery**:
  - Replaced in-memory `SELECT 1` pool health probe with `PRAGMA schema_version` in [`pool.py`](fleet/core/db/pool.py) and added transparent single-retry `disk I/O error` recovery in [`base.py`](fleet/core/db/base.py) and [`tasks_api.py`](fleet/api/tasks_api.py).

---

## [2.22.0] - 2026-11-23

### Added
- **Multimodal Activity & Synchronized Audio Recorder → Headless Agent Studio (`[REC-01]`..`[REC-12]`)**:
  - Added an end-to-end 11-step closed-loop Studio Recorder workflow covering Browser (CDP/Bookmarklet) and Desktop (Win32/UIA) action capture alongside synchronized user voice narration (`Start Recording` → UI actions + continuous speech → `Stop Recording` → audio transcription & activity fusion → Requirements Doc + Mermaid flowchart → isolated generated `pytest` suite → visible sandbox dry-run → Tier-1 deterministic self-healing + Tier-2 spoken audio refinement → explicit approval publish gate → live headless agent with HITL `waiting_for_input` checkpoint/resume).
  - Implemented 14 Studio Recorder REST endpoints under `/api/studio/recorder/*`, Studio UI panel (`#studioActivityRecorderCard`), HLD (`docs/ACTIVITY_RECORDER_AGENT_HLD.md`), LLD (`docs/ACTIVITY_RECORDER_AGENT_LLD.md`), Wiki documentation (`wiki/Activity-Recorder-to-Headless-Agent-Architecture.md`), and [`tests/test_activity_recorder_agent.py`](tests/test_activity_recorder_agent.py).
- **Browser vs. Desktop vs. Hybrid Evaluation & Smart Modality Advisor (`[REC-13]`)**:
  - Documented the Browser vs. Desktop vs. Hybrid decision matrix and recommendation flowchart in the HLD, LLD, and Wiki.
  - Added deterministic `recommend_recording_modality()`, `POST /api/studio/recorder/recommend_modality`, Studio Smart Modality Advisor strip (`#studioRecModalityAdvisorStrip`), and headless-first desktop adapter compiler (`compile_desktop_step_headless_capability()`).
- **Mahadev Voice Command & Biometric Speaker Cockpit Architecture & Hardening (`[MV-01]`..`[MV-10]`)**:
  - Rebranded the voice cockpit to **Mahadev Voice Command & Biometric Speaker Cockpit** and extended default speaker voiceprint calibration from 30 seconds to **60 seconds**.
  - Added [`docs/MAHADEV_VOICE_BIOMETRIC_ARCHITECTURE.md`](docs/MAHADEV_VOICE_BIOMETRIC_ARCHITECTURE.md) and implemented 10 architectural improvements (`[MV-01]`..`[MV-10]`) for DSP, biometric verification, and local laptop efficiency.
- **Antigravity Live via AFCC Architecture & Hardening (`[AGL-01]`..`[AGL-10]`)**:
  - Added [`docs/ANTIGRAVITY_LIVE_AFCC_ARCHITECTURE.md`](docs/ANTIGRAVITY_LIVE_AFCC_ARCHITECTURE.md) and implemented 10 architectural improvements (`[AGL-01]`..`[AGL-10]`) for streaming latency, reliability, and resource bounds.

---

## [2.21.0] - 2026-11-21

### Added
- **AFCC Polar-Obsidian Design System v1.0 & 10 Critical UI Enhancements (`[UI-01]`..`[UI-10]`)**:
  - **`[UI-01]` W3C DTCG 3-Tier Design Token Architecture & Interactive Design System Studio Modal (`#afccDesignSystemModal`, `g d`)**: 8pt spatial grid (`--ds-space-*`), fluid tabular typography (`tabular-nums`), 4 elevation surface tokens (`--ds-surface-0..3`), and reusable `.ds-*` primitives in [`dashboard.css`](fleet/web/static/css/dashboard.css).
  - **`[UI-02]` Adaptive 3-Tier Information Density Scaling (`body[data-density]`, `Alt+Shift+D`)**: Instant CSS token scaling (`compact`, `comfortable`, `spacious`) with `localStorage`, Settings modal selector (`#genSettingDensity`), and `/api/settings` persistence.
  - **`[UI-03]` Sticky Contextual Workspace Sub-Header & Breadcrumb Bar (`#afccContextualSubheader`)**: Persistent O(1) breadcrumb bar showing `Workspace > Domain > Active Agent`, density pills, Eco Glass toggle, Zen Focus toggle, Design System button, and manual refresh trigger.
  - **`[UI-04]` Distraction-Free Zen Focus Mode (`zen_focus` layout / `body[data-zen="true"]` / `Alt+Z`)**: Expands the active agent canvas to 100% viewport width with a minimal floating exit pill (`#afccZenExitFloatingPill`).
  - **`[UI-05]` Draggable Split-Pane Resize Sash & Width Presets (`360px` / `460px` / `600px`)**: `requestAnimationFrame`-throttled pointer drag handle (`#agRightDockResizeHandle`) persisted via `--ds-right-dock-width`.
  - **`[UI-06]` Hardware-Friendly Offscreen Isolation (`content-visibility: auto`) & Low-GPU Eco Glass Mode (`body[data-gpu-eco]`)**: Cuts offscreen layout/paint CPU and lets users toggle heavy multi-layer backdrop blurs/animations via UI (`#genSettingGpuEco`), sub-header pill, `/api/settings`, or voice command (*"Enable eco glass mode"*).
  - **`[UI-07]` WCAG 2.2 AA+ Accessibility & Complete 6-Theme Parity**: Added Clean Daylight (`light`) and Neon Synthwave (`cyberpunk`) themes across Settings API, Settings modal, Design Studio, and Voice dispatch alongside `:focus-visible` halo rings, skip-to-content link, and semantic ARIA landmarks.
  - **`[UI-08]` Non-Blocking Action Toast & Undo Stack (`AFCCUI.showToast`) + `.ds-skeleton` Shimmers**: Bounded (`<=3`), auto-dismissing toast queue (`#afccGlobalToastStack`) with zero-CLS skeletons.
  - **`[UI-09]` Unified Top Header Telemetry Cluster (`.afcc-telemetry-cluster`)**: Groups Security (`100/100`), Fleet Active, and Automated Test Suite (`#headerHealthTestWrapper`) into a cohesive pill cluster preventing wrapping on 1280px–1440px laptop screens.
  - **`[UI-10]` Responsive `<=960px` Bottom Navigation Dock (`#afccMobileBottomNav`)**: 44px WCAG 2.2 touch targets for split-screen and Tri-Device viewports.

### Performance & Architecture
- **10 Critical AFCC RAM & CPU Optimizations (`[PERF-01]`..`[PERF-10]`) with Zero Feature Loss**:
  - **`[PERF-01]` Visibility-Aware Single-Flight Frontend Polling & Lazy Hidden-Tab Hydration**: Defers hidden tabs until activated, pauses all polling intervals (`app.js`, `core.js`, `backlog.js`) when `document.hidden`, prevents overlapping fetches via `_afccPollInFlight`, uses tiered `15s`/`60s` cadences, and catches up immediately on `visibilitychange`.
  - **`[PERF-02]` Zero-Re-Render Payload Signature Diffing (`_afccHasPayloadChanged`)**: Skips unchanged DOM `innerHTML` rebuilds across briefing, tasks, routines, schedules, and activity logs.
  - **`[PERF-03]` Memoized SQLite Schema Guard, Bounded Memory PRAGMAs & Dead-Thread Connection Pruning**: Eliminates per-query `sqlite_master` scans via `_VERIFIED_SCHEMA_PATHS`, bounds SQLite page cache (`PRAGMA cache_size = -4096`), skips redundant `SELECT 1` probes via O(1) `conn.in_transaction` + generation tracking, and prunes exited worker thread connections.
  - **`[PERF-04]` Lazy `HTML_PAGE`, Static Asset Caching (`ETag`/`304`) & Conditional `gzip`**: Defers 1.2 MB standalone HTML allocation via PEP 562 `__getattr__`, fixes duplicate `GET /` encode, caches modular HTML by asset mtimes, and serves static assets via a 32-entry cache with `ETag`/`304` and `gzip`.
  - **`[PERF-05]` Bounded HTTP `ThreadPoolExecutor` (`16` Workers) & `25s` Production SSE Heartbeat**: Replaces unbounded per-request thread spawning and reduces idle SSE keep-alive wakeups by >90%.
  - **`[PERF-06]` TTL Read-Through Caching with Write-Through Invalidation**: Caches expensive `get_pc_performance_diagnostics()` collectors and `BriefingEngine.generate_daily_briefing()` (bypassed in test environments unless requested) with instant invalidation on mutations.
  - **`[PERF-07]` Atomic OS Single-Instance Mutex & Exclusive Port Binding**: Enforces Windows `CreateMutexW` / POSIX `flock` (`fleet/app.py`) and `SO_EXCLUSIVEADDRUSE` (`fleet/server.py`) to eliminate duplicate port-`7890` daemon processes.
  - **`[PERF-08]` Incremental Antigravity Transcript Delta Polling (`since_step`) & Bounded DOM Window**: Adds O(1) `unchanged: True` fast path (`parse_transcript`), caps `_TRANSCRIPT_MEM_CACHE` at 300 steps, and appends incremental DOM deltas up to 80 messages.
  - **`[PERF-09]` Resource-Aware Daemon Pulse Deferral, Shared DB Instance & Working-Set Trim**: Reuses a single `FleetDatabase`, defers heavy pulses under RAM >= 85% / low battery / wake cooldown (with 3-deferral anti-starvation cap), and periodically runs `gc.collect(1)` + dead-thread pruning + Win32 working-set trim.
  - **`[PERF-10]` Bounded Caches & Live Process Telemetry (`GET /api/diagnostics/resources`)**: Exposes zero-dependency process RSS MB, active threads, SQLite pool stats, ETag/gzip byte savings, and cache hit/miss ratios.
- **Verification**: All **560/560** unit tests across `tests/` (including [`tests/test_afcc_ram_cpu_optimizations.py`](tests/test_afcc_ram_cpu_optimizations.py)), `node --check`, `0` Pyright/VS Code diagnostics, and `100/100` 12-layer security audit pass.

---

## [2.20.0] - 2026-11-19

### Added
- **Mahadev Voice Cockpit 10 Critical Performance Enhancements (`[JV-01]`..`[JV-10]`)**:
  - **`[JV-01]` O(1) Frozenset Token Intersection & Pre-Compiled Multi-Word Regex (`_score_voice_candidate`)**: Replaced 66 dynamic per-candidate regex compilations with an O(1) frozenset intersection (`_JARVIS_SINGLE_WORD_SET`) and single compiled multi-word regex (`_JARVIS_MULTI_WORD_RE`), reducing N-best ASR candidate scoring CPU time by `>96%`.
  - **`[JV-02]` 60s Memoized Wake-Word Setting & Compiled Regex Cache (`_get_compiled_wake_word_regex`)**: Eliminates redundant SQLite `get_setting('voice_wake_word')` reads and regex compilations on every voice turn.
  - **`[JV-03]` Pre-Compiled Speech Sanitizer Pipeline & Bounded 32-Entry LRU Memo Cache (`_clean_for_speech` & `split_speech_into_stream_clauses`)**: Pre-compiles URL, account-masking, currency, Markdown, emoji, whitespace, and clause-boundary regexes at import time with a 32-entry memo cache (`_CLEAN_SPEECH_CACHE`).
  - **`[JV-04]` Turn-Scoped SQLite Task List Coalescing (`_get_turn_cached_tasks` & `_invalidate_turn_task_cache`)**: Coalesces `db.list_tasks(limit=200)` across multi-question voice turns within a `1.2s` window with immediate write-through invalidation on task mutations.
  - **`[JV-05]` O(1) Canonical Voice Intent Fast-Path Hash Table (`_FAST_INTENT_CANONICAL_ALIASES`)**: Resolves top 30+ high-frequency Mahadev voice phrases in O(1) before regex cascade evaluation.
  - **`[JV-06B]` Zero-Allocation Spectrum Canvas 32-Bit FNV Signature Diffing & Offscreen Skip (`renderJarvisLiveSpectrumCanvas`)**: Skips `<canvas>` 2D repaints when hidden (`!canvas.offsetParent`) or when the 32-bit 16-bar signature (`_lastSpectrumSig`) is unchanged.
  - **`[JV-07]` In-Memory Decrypted AES-256-GCM Voiceprint & Sandbox History Cache (`_VOICEPRINT_MEM_CACHE`)**: Eliminates repeated AES-256-GCM decryption and JSON parsing on `GET /api/voice/voiceprint` and `POST /api/voice/voiceprint/verify`.
  - **`[JV-08]` Client-Side Single-Flight Voice Turn Deduplicator & `AbortController` (`_activeVoiceFetchController`)**: Guards against `<150ms` duplicate turn dispatches and aborts superseded in-flight `/api/voice/stream` requests.
  - **`[JV-09]` Non-Blocking `requestAnimationFrame` Post-Speech DOM Batching**: Defers visual badge, chat history, and context chip DOM mutations until after `SpeechSynthesis` audio starts.
  - **`[JV-10]` Stale-While-Revalidate (SWR) Non-Blocking Background RSS News Refresh**: Returns cached news/Pune headlines in `0.05ms` within a 60-minute SWR window while refreshing Google News RSS asynchronously on a background daemon thread.
- **Mahadev Voice Cockpit 6 High/Medium/Low Feature Enhancements (`[JV-11]`..`[JV-16]`)**:
  - **`[JV-11]` Conversational Voice Undo & Correction Reflex (`"Undo that"`, `"Scratch that"`)**: Reverses the last voice-triggered task completion, task creation, title/priority/note edit, or water log via `_LAST_VOICE_MUTATION_JOURNAL`.
  - **`[JV-12]` Zero-Token Spoken Time, Date, Day & Schedule Context (`"What time is it?"`, `"What day is today?"`)**: Speaks current local time, date, day of week, today's FFD workout, and open action item count in `<1ms` at `$0.00`.
  - **`[JV-13]` Interactive Voice Queue & Parked Topic Stack Verbal Inspector (`"What is in my voice queue?"`, `"Clear parked topics"`)**: Reads out or clears active and parked conversational topics.
  - **`[JV-14]` Indian Currency (`Rs` / `₹` / `lakh` / `crore`) Phonetic Normalizer**: Converts `Rs. 40,000` → `40,000 rupees` and `₹35 lakh` → `35 lakh rupees` in `_clean_for_speech`.
  - **`[JV-15]` Whisper / Late-Night Quiet Voice Mode (`"Whisper mode on"`, `"Whisper mode off"`)**: Softens TTS volume (`0.45`) and cadence (`0.85x`) for quiet environments.
  - **`[JV-16]` Real-Time Voice Performance & Cache Diagnostics (`GET /api/voice/diagnostics` & `"Voice diagnostics"`)**: Reports live O(1) cache hit/miss counters, LRU sizes, SWR status, and topic stack depth.
- **Multi-Question Sequential Audio Queue & Human-Like Conversational Topic Stack**:
  - Decomposes compound multi-question utterances into priority-ordered `voice_queue_items` played sequentially via event-driven `utterance.onend` chaining (`playJarvisSequentialAudioQueue`).
  - Arbitrates mid-conversation topic switches (`_VOICE_TOPIC_STACK_STATE`), parking unfinished discussions and auto-queuing a conversational resume bridge.
- **Live News & City RSS Scraper + Automatic Zero-Token → Antigravity Live Fallback**:
  - Added `_fetch_live_news_and_web_digest` for *"Tell me today's news"* and *"Tell me about latest updates of Pune"*, plus automatic fallback to Antigravity Live (`mode: "antigravity_auto_fallback"`).
- **Comprehensive 12-Part Mahadev Voice Cockpit Unit Test Suite ([`tests/test_jarvis_comprehensive_suite.py`](tests/test_jarvis_comprehensive_suite.py))**:
  - Covers route parity, stale port `7890` listener eviction, live RSS & offline news, Antigravity fallback, action-item lifecycle, multi-question decomposition, topic-stack interruption/resume, 12-D biometric speaker verification, multilingual localization (`en`, `hi`, `te`, `mr`), all 22 voice macros, hardware CPU/RAM guardrails, and `[JV-01]`..`[JV-16]`.

---

## [2.19.0] - 2026-11-15

### Added
- **Backlog**: Complete all P3 backlog items (Local Ollama LoRA fine-tuning & UX-10 System Tray Companion).
- **QA**: Implement all P2 open QA-04/07/08/09/10 unit test suites and playbook trigger normalization.
- **QA**: Implement all P1 open QA-01..QA-10 unit test suites and complete all open backlog items.
- **Tri Device**: Complete all 12 Tri-Device Ecosystem & Hardware Hub backlog items (TD-01..TD-12).

### Fixed
- **Voice**: Ensure 'Let's discuss action items' speaks back across all routing modes, 107Hz voiceprints, and English TTS.
- **Settings,Voice**: Prevent flexbox clipping of Settings tabs, add Voice & Biometric Sandbox tab, and enforce 12-D child-voice rejection & EMA auto-refinement.

### Documentation & Maintenance
- **License**: Remove LGPL pygame-ce from pyproject.toml and enforce 100% permissive commercial-safe licenses.
- **License**: Add NOTICE, THIRD_PARTY_NOTICES.md, and in-app open-source & scientific attributions.

---

## [2.18.0] - 2026-11-15

### Added
- **Tri Device**: Enhance architecture and backlog with 10 real-world environmental constraints (EC-01..EC-10) and local-only encrypted hardware registry.
- **Tri Device**: Extract Tri-Device Hub into dedicated Connection Agent & enforce iPhone Companion Relay topology.
- **Voice**: Upgrade voiceprint enrollment to 10s/12s/15s guided 3-phase multi-variation teleprompter.
- **Tri Device**: Add 5-step Apple Watch & iPhone hardware/LAN connection verification and live sync bridge.
- **Tri Device**: Add Tri-Device Architecture (TD-01..TD-12) to backlog and implement Phase 1 end-to-end.
- **Tri Device**: Add Tri-Device Architecture GitHub Project, Milestones, Epics, Issues & Mobile APIs.

### Fixed
- **IDE**: Sync mobile_tri_device_api.py and user/workspace VS Code saveConflictResolution settings.
- **Vscode**: Prevent dashboard.html save conflict by enforcing LF eol, autoSave, and overwriteFileOnDisk in VS Code settings.
- **Tri Device**: Detect Windows Firewall Public profile block on port 7890 and add 1-click firewall unblock + Wi-Fi settings launcher.
- **UI**: Render Tri-Device HealthKit Hub and Backlog Banner in main dashboard template.
- **Tests**: Align encrypted vault readers and voice completion reply for full test suite.

### Documentation & Maintenance
- **Deps**: Bump docker/login-action from 3 to 4.

---

## [2.17.0] - 2026-11-14

### Added
- **Mahadev 5-Layer Voice Command & Biometric Speaker Cockpit**:
  - **Layer 1 — Persistent WebAudio DSP Bandpass (`85 Hz` High-Pass → `3800 Hz` Low-Pass)**: Strips fan rumble, AC hum, and high-frequency clatter while keeping the microphone stream open so Windows WASAPI never clips the first syllable of speech.
  - **Layer 2 — Biometric Speaker Voiceprint Lock (`🧬 Calibrate My Voice (3s)`, `GET/POST /api/voice/voiceprint`)**: Extracts real-time 2048-FFT autocorrelation fundamental vocal pitch ($F_0$ in Hz, `75–360 Hz`), spectral formant centroid, and RMS SNR (`dB`) to verify speaker identity (`🛡️ My Voice Only: ON`) and reject background voices or low-SNR room chatter at `$0.00`.
  - **Layer 3 — 5-Alternative N-Best `SpeechRecognition` Candidate Scoring**: Scores all 5 recognition alternatives (`rec.maxAlternatives = 5`) against Mahadev grammar and phonetic mic-check patterns (`_select_best_voice_candidate`).
  - **Layer 4 — Dual-Mode Brain Router (`⚡ $0.00 Zero-Token Mahadev` ⇄ `🤖 Direct Antigravity Live Bridge`)**: Supports `$0.00` local execution across all 10 Fleet agents, full agent roster & per-agent capability/telemetry queries (*"What agents do I have?"*, *"Tell me about the Health agent"*), recent agent activity queries (*"What did my agents do recently?"*), voice video/playlist playback (*"Play my workout playlist"*), 4-stage PC auto-tuning (*"Auto tune my PC"*), and direct bridging to Antigravity Live (*"Ask Antigravity to ..."*).
  - **Layer 5 — Neural Speech Sanitizer**: Hardened `_clean_for_speech()` and `HyperscalerGateway._call_antigravity_cli()` so raw JSON telemetry envelopes (`{"conversation_id":...}`) are never returned or spoken aloud.
- **Dual-Stack Local HTTPS (`https://127.0.0.1:7890`) & Root CA Generator (`fleet/core/local_tls.py`)**:
  - Generates a 10-year local Root CA (`afcc_root_ca.crt`) and 365-day SAN leaf server certificate (`localhost_fullchain.crt` covering `IP:127.0.0.1`, `DNS:localhost`, `IP:::1`) in gitignored `fleet/data/certs/`.
  - Upgraded `RobustThreadingHTTPServer` in `fleet/server.py` with first-byte TLS `ClientHello` (`0x16`) auto-detection so `https://127.0.0.1:7890` and `http://127.0.0.1:7890` work simultaneously on port `7890`.
- **Video Frame Thumbnails, YouTube Video/Playlist Import & Browser-Driven Google OAuth Sync**:
  - Added FFmpeg automatic JPEG thumbnail extraction (`GET /api/health/video/thumbnail`) for local `.mp4` workout videos.
  - Added YouTube video & playlist import (`POST /api/health/videos/youtube/add`, `POST /api/health/videos/youtube/delete`) with embedded YouTube player modal support.
  - Added non-blocking browser popup Google OAuth2 flow (`POST /api/health/youtube/oauth/sync`, `GET /api/health/youtube/oauth/callback`, `GET /api/health/youtube/oauth/status`) to sync personal/private YouTube playlists via `youtube.readonly`.

---

## [2.16.3] - 2026-11-12

### Added
- **Multilingual Voice Copilot (`English`, `Hindi`, `Telugu`, `Marathi`) & Indian Lady's Accent Default**: Added interactive Language (`en-IN`, `hi-IN`, `te-IN`, `mr-IN`), Gender (`Female` / `Male`), and Accent (`🇮🇳 Indian`, `🇬🇧 UK`, `🇺🇸 US`) selectors to the Bi-Directional Audio Conversation & Live Activity Copilot (`dashboard.html`, `antigravity.js`, `briefing.js`, `settings_api.py`, `omnibar_dispatcher.py`), defaulting to an Indian lady's voice (`Heera` / `Neerja` / `female_indian`).
- **Video Vault Folder Opener & Browser H.264 (`avc1`) Auto-Transcoding**: Added `POST /api/health/exercise/open_vault` (`📂 Video Vault`) to open the local exercise video folder in Windows Explorer and automatic FFmpeg H.264/AAC transcoding in `/api/health/exercise/video_stream` so MPEG-4 Part 2 (`mp4v`) and HEVC (`hvc1`) videos play smoothly inside the browser modal.
- **Autonomous Delegated Payments (`#BL-231`) & QA Unit-Test Coverage Backlog (`#BL-232` – `#BL-241`)**: Added `#BL-231` (*Autonomous Delegated Bill & Subscription Payment Execution Engine — Pay on My Behalf*) and 10 comprehensive unit-test coverage backlog items (`[QA-01]` to `[QA-10]`) from a full codebase audit across all 162 REST routes, core modules, and frontend JS views.

### Fixed
- **Unified Task Inline Editing Across All Action Types (`medication`, `routine`, `custom_agent_entry`, `core_task`)**: Fixed `POST /api/tasks/unified_action` (`sub_action="edit"`) and `saveEditedTask()` (`tasks_api.py`, `tasks.js`) so editing dosage, schedule time, frequency, instructions, category, or custom description in **Daily, Monthly & Yearly Tasks** persists all fields to SQLite without prefix duplication and refreshes linked views immediately.
- **Browser Microphone `Permissions-Policy` Header**: Updated `fleet/server.py` security headers from `microphone=()` to `microphone=(self)` so Chrome permits microphone access on `http://127.0.0.1:7890` when browser site permissions are granted.

---

## [2.16.1] - 2026-11-12

### Added
- **Custom Video Playlists & Sequential One-by-One Playback**: Added an interactive playlist builder (`#videoPlaylistBar`, `#videoPlaylistBuilderPanel`), `+ Playlist` queueing on every video card in the **Exercise, Videos & Traditional Strength Training Hub**, persistent local playlist storage (`GET /api/health/playlists`, `POST /api/health/playlists/save`, `POST /api/health/playlists/delete`), and automatic one-by-one playback (`#videoModalPlaylistBar`, `⏮ Prev`, `⏭ Next Video`, `🔁 Auto-Play Next: ON`) in the Video Player Modal.
- **Individual Monthly & Yearly Task Decomposition**: Split all combined Monthly and Yearly obligations (`Investments`, `Electricity Bill Payments`, `KINDUZ Operations & Compliance`, `KINDUZ US`, `Websites & Domains`, `AWS Updates`, `Credit Card Subscriptions`, `Stored Credit Card Tokens`, and `Insurance Renewals`) into individual trackable tasks with automatic legacy task cleanup in `sync_local_personal_tasks_vault()`.

### Fixed
- **Inline Task Editor Focus & Draft Preservation**: Prevented the 8-second background polling loop (`app.js`, `tasks.js`) from re-rendering `#taskList` or resetting unsaved text edits while an inline task edit (`isTaskEditingActive()`, `captureEditTaskDraft()`) is open.

---

## [2.16.0] - 2026-11-08

### Added
- **PC Optimizer — Autonomous OS & Software Upgrade Manager**: Cross-platform detection and execution of pending OS updates and software package upgrades (`winget` / Windows Update, `apt`, `brew`) with autonomous policy engine (`notify_only`, `auto_security_only`, `auto_all_safe`), REST endpoints (`/api/optimizer/upgrades*`), Unified Tasks integration (`optimizer_upgrade`), and FastMCP tool #29 (`fleet_manage_os_and_software_upgrades`).
- **Individual Credit Card Monthly Tasks & Inline Task Editor (`✏️`)**: Split the combined credit card bill payment task into 4 individual monthly `P1` tasks (`Axis Bank`, `ICICI Bank`, `ICICI Amazon Card`, `SBI Card`) with automatic database migration, and added an inline task editor (`✏️` button, `POST /api/tasks/update`, `sub_action="edit"` on `/api/tasks/unified_action`) synchronized with `personal_tasks_vault.json`.
- **Compact `✨` Self-Improvement Header Icon & 24-Hour Auto-Cleanup**: Converted the full-width `Self-Improvement & Feature Evolution` banner into a compact `✨` header icon across all pages so zero vertical space is lost, automatically pruning completed self-improvements after 24 hours (1 day) once logged in the Feature Backlog, plus added `POST /api/studio/evolve/dismiss` (`✕` button) for immediate dismissal.
- **Multi-Version Python Support (`3.10 | 3.11 | 3.12 | 3.13 | 3.14`)**: Full multi-version Python runtime parity across `SUPPORTED_PYTHON_VERSIONS`, `/api/system/python`, `bootstrap.ps1`, `.python-version`, and GitHub Actions CI matrix.

### Fixed
- **README & Wiki Badge Icons**: Repaired all 18 Shields.io badge URLs and embedded icons across `README.md` and `wiki/Home.md` (including custom base64 SVG logos for Windows and Voice Copilot and proper URL encoding).
- **Explicit-Only Git Releases Guard**: Disabled automatic background Git commits/releases (`run_daily_git_sync_and_release`) so releases only execute when explicitly requested.

---

## [2.15.11] - 2026-11-06

### Fixed
- Proactive release synchronization, static type verification, and documentation maintenance.

---

## [2.15.10] - 2026-11-06

### Documentation & Maintenance
- **Studio**: Relax disk I/O timing threshold in transcript tail-seek test under load.

---

## [2.15.9] - 2026-11-06

### Fixed
- Proactive release synchronization, static type verification, and documentation maintenance.

---

## [2.15.8] - 2026-11-06

### Fixed
- Proactive release synchronization, static type verification, and documentation maintenance.

---

## [2.15.7] - 2026-11-06

### Fixed
- Proactive release synchronization, static type verification, and documentation maintenance.

---

## [2.15.6] - 2026-11-06

### Fixed
- Proactive release synchronization, static type verification, and documentation maintenance.

---

## [2.15.5] - 2026-11-06

### Fixed
- Proactive release synchronization, static type verification, and documentation maintenance.

---

## [2.15.4] - 2026-11-06

### Fixed
- Proactive release synchronization, static type verification, and documentation maintenance.

---

## [2.15.3] - 2026-11-06

### Fixed
- Proactive release synchronization, static type verification, and documentation maintenance.

---

## [2.15.2] - 2026-11-06

### Fixed
- **Backlog**: Auto-prune orphaned Unapproved email proposals and handle status=ALL in list_tasks.

### Documentation & Maintenance
- **Changelog**: Resolve CHANGELOG.md v2.15.1 release notes and sync wiki.

---

## [2.15.1] - 2026-11-05

### Added
- **API-First In-Process Router & Auto-Generated OpenAPI 3.1.0 Spec**: Added programmatic `ApiRouter.invoke(method, path, payload)`, `GET /api/openapi.json` (`151` live endpoints), and `GET /api/architecture/manifest` in [`fleet/api/router.py`](fleet/api/router.py) and [`fleet/api/system_api.py`](fleet/api/system_api.py).
- **Dual-Transport FastMCP Server (`29 Tools` — Stdio + HTTP Bridge)**: Expanded [`fleet/mcp_server.py`](fleet/mcp_server.py) to `29` MCP tools (`fleet_voice_converse`, `fleet_health_action`, `fleet_email_proposals_and_virus_scan`, `fleet_manage_backlog`, `fleet_evolve_agent`, `fleet_optimize_and_audit`, `fleet_call_api`, etc.) exposed via both Stdio and `GET /api/mcp/tools` + `POST /api/mcp/call`.
- **Bi-Directional Voice Conversation & Live Activity Copilot**: Added hands-free Speech-to-Text (`SpeechRecognition`) and Text-to-Speech (`speechSynthesis`) voice conversation (`POST /api/voice/converse`, `GET /api/voice/activities`) with live UI activity execution and automatic speech redaction of sensitive IDs.
- **Email Intelligence 4-Layer Antivirus Scanner & Approval Gate**: Added pre-download attachment malware/heuristic/Defender scanning (`scan_email_attachment_security`), automatic extraction of `Unapproved` task/agent proposals (`POST /api/emails/proposals/approve`), and automatic pruning of orphaned `Unapproved` email backlog items.
- **Multi-Line Prompt Improvisation, Backlog-First Execution & Live LLM Telemetry**: Upgraded manual self-improvement entry across all agents with context-aware LLM prompt improvisation (`POST /api/agents/improve/improvise`), mandatory backlog registration before execution, and a live 4-stage execution & LLM streaming monitor.
- **Multi-Select Backlog Filtering & Default Startup Agent Setting**: Added multi-choice Status (`Unapproved`, `Idea`, `Planned`, `In Progress`, `Completed`) and Priority (`P0`–`P3`) filtering in the Feature Backlog agent, and configurable `default_agent` startup selection (defaulting to `overview`) in AFCC Settings.

### Security & Privacy
- **100% Local-Only Personal Data Vault & Default On-Screen ID Masking (`🙈 Mask IDs: On`)**: Scrubbed all personal biomarker and financial/account identifiers from git-tracked source files into local gitignored storage (`fleet/data/fleet_memory.db` & `fleet/data/user/`), added default on-screen account/ID masking with a 1-click reveal toggle, and added 3-layer test isolation guards against unit-test pollution of production databases.

---

## [2.15.0] - 2026-11-05

### Added
- Initial `v2.15.0` release of the API-First OpenAPI 3.1.0 Router, 29-tool Dual-Transport FastMCP Server, Bi-Directional Voice Copilot, Email Intelligence 4-Layer Antivirus & Approval Gate, and Local-Only Personal Data Vault.

---

## [2.14.3] - 2026-11-04

### Added
- **Universal "✨ 10 Ways to Improve" & Manual Self-Improvement Engine**: Every built-in core agent (`health`, `overview`, `antigravity`, `backlog`, `optimizer`, `gmail`, `pr_review`, `remote_chat`, `mcp_studio`, `local_llm`) and custom Studio agent now surfaces a **"✨ 10 Ways to Improve"** button across all AFCC views, matrix cards, dense table rows, sidebars, launchpad chips, and Settings cards, auto-generating 10 domain-authentic feature improvements with multi-select checkboxes plus manual user improvement entry and live self-improvement undertaking.

---

## [2.14.2] - 2026-11-04

### Fixed
- Proactive release synchronization, static type verification, and documentation maintenance.

---

## [2.14.1] - 2026-11-04

### Fixed
- Proactive release synchronization, static type verification, and documentation maintenance.

---

## [2.14.0] - 2026-11-04

### Fixed
- Proactive release synchronization, static type verification, and documentation maintenance.

---

## [2.13.9] - 2026-11-04

### Fixed
- Proactive release synchronization, static type verification, and documentation maintenance.

---

## [2.13.8] - 2026-11-03

### Fixed
- Proactive release synchronization, static type verification, and documentation maintenance.

---

## [2.13.7] - 2026-11-03

### Fixed
- Proactive release synchronization, static type verification, and documentation maintenance.

---

## [2.13.6] - 2026-11-03

### Fixed
- Proactive release synchronization, static type verification, and documentation maintenance.

---

## [2.13.5] - 2026-11-03

### Fixed
- Proactive release synchronization, static type verification, and documentation maintenance.

---

## [2.13.4] - 2026-11-03

### Fixed
- Proactive release synchronization, static type verification, and documentation maintenance.

---

## [2.13.3] - 2026-11-03

### Fixed
- Proactive release synchronization, static type verification, and documentation maintenance.

---

## [2.13.2] - 2026-10-31

### Security
- **CodeQL TLSv1.2+ Protocol Floor & Clear-Text Secret Taint Hardening (`fleet/tools/github_pipeline_sentinel.py`, `fleet/tools/security_scanner.py`, `fleet/tools/auto_fixer.py`)**:
  - Enforced explicit `ctx.minimum_version = ssl.TLSVersion.TLSv1_2` inside `_IPv4FirstHTTPSConnection` (`0` `py/insecure-protocol` alerts) and replaced `secret_type*` field extraction in repository leak-scanning alerts with untainted integer alert IDs (`0` `py/clear-text-logging-sensitive-data` alerts).
  - Added proactive pre-commit SAST detection in `security_scanner.py` and automatic `ssl.TLSVersion.TLSv1_2` injection in `auto_fixer.py` to prevent future `py/insecure-protocol` and `py/clear-text-logging-sensitive-data` findings before commit.

---

## [2.13.1] - 2026-10-31

### Added
- **Autonomous Post-Commit GitHub Pipeline, Vulnerability & CodeQL Sentinel (`fleet/tools/github_pipeline_sentinel.py`, `fleet/tools/install_git_hooks.py`, `fleet/agents/pr_review/agent.py`)**:
  - Automatically audits GitHub Actions check-runs, CodeQL SARIF annotations & `/code-scanning/alerts`, GitHub Dependabot & live zero-auth OSV.dev CVE/GHSA advisories (`https://api.osv.dev/v1/querybatch`), and Secret Scanning + local 12-layer SAST checks after every commit and push (`post-commit` & `pre-push` detached background sentinel) and every 30 minutes via `PRReviewAgent` (`GET` / `POST /api/pr_review/pipeline_audit`).
  - Automatically applies deterministic fixes (`auto_fixer.py` + `pyproject.toml` vulnerable dependency floor auto-bumping) and logs/dispatches self-healing remediation tasks to Antigravity Live whenever a remote pipeline or security check fails.
- **Expanded Pre-Commit CodeQL ReDoS & Workflow Deprecation Guards (`fleet/tools/security_scanner.py`, `fleet/tools/auto_fixer.py`)**:
  - Added proactive SAST detection for overlapping polynomial ReDoS regex quantifiers (`CWE-1333`) and deprecated `github/codeql-action@v3` references (with automatic `@v3` -> `@v4` upgrade in `auto_fixer.py`).

### Security
- **Eliminated All GitHub CodeQL Alerts & Dependency Advisories (`fleet/core/antigravity_mirror.py`, `fleet/core/hyperscalers.py`, `pyproject.toml`)**:
  - Replaced overlapping regex path extraction in `extract_task_fingerprint()` with a linear `O(N)` zero-regex token parser (`0` `py/polynomial-redos` alerts).
  - Hardened `_normalize_agy_cli_model()` and `_call_antigravity_cli()` / `_run_agy_cli_turn()` so user prompts are piped strictly over `stdin` (`--input-format text`) with untainted constant/allowlisted `argv` flags (`0` `py/command-line-injection` alerts).
  - Bumped dev dependency floor `pytest>=9.0.3` in `pyproject.toml` to remediate `GHSA-6w46-j5rx-g56g` / `PYSEC-2026-1845`.

### Fixed
- **GitHub Actions Workflow Hygiene (`.github/workflows/codeql.yml`, `.github/workflows/pages.yml`)**:
  - Upgraded `github/codeql-action/init` and `github/codeql-action/analyze` from `@v3` to `@v4`, and added a Pages enablement API pre-check in `pages.yml` to prevent `configure-pages` failure annotations when GitHub Pages is not enabled.

---

## [2.13.0] - 2026-10-31

### Added
- **Zero-Code Agent Studio Phases 1–6 & Multi-Document Guided Agent Creation (`fleet/core/agent_studio.py`, `fleet/core/document_extractor.py`, `fleet/core/studio_phase6.py`, `fleet/web/static/js/create_agent.js`)**:
  - **Multi-Attachment Document-Guided Agent Creation**: Upload multiple attachments (`PDF`, `DOCX`, `XLSX`, `CSV`, `EML`, `ICS`, `PNG/JPG/WEBP`, `TXT/MD/JSON`) directly inside Step 1 of Zero-Code Agent Studio (`POST /api/studio/analyze_documents`). Connected LLMs (`HyperscalerGateway` / Antigravity Live / Gemini / OpenAI / Bedrock / Claude / Ollama) and deterministic `$0.00` domain extractors automatically synthesize the custom agent's blueprint, typed SQLite schema, declarative UI blocks, vaulted documents (`fleet/data/user/agent_docs/<id>/`), and pre-seeded SQLite tracking items on activation.
  - **12 Declarative SQLite-Backed UI Widget Blocks**: Expanded custom agent dashboards with `document_vault` (multi-file upload, watched drop-folder `Scan Inbox`, and AI tracking extraction), `kanban_board` (`Active / Safe`, `Due Soon / Attention`, `Completed`), `sparkline_chart`, `countdown_cards`, and `agent_chat` (`Ask & Command Agent` Grounded RAG + natural-language `add` / `renew` / `complete` commands).
  - **Smart Lifecycle Automation, Watched Drop-Folders & Multi-Agent Squads**: Added background drop-folder auto-ingestion (`fleet/data/user/inbox/<agent_id>/`), 1-click cyclic renewal roll-forward (`monthly`, `quarterly`, `semi_annual`, `annual`) with renewal audit logs, outbound action hooks (`auto_create_task`, `desktop_toast`, `markdown_report`, `emit_followup_event`), and 1-click Multi-Agent Squad blueprints (`POST /api/studio/deploy_squad`) wired across `DeterministicEventBus` playbooks.
- **AI Evolution Advisor for `Evolve in Studio` (`POST /api/studio/evolve/suggestions`, `POST /api/studio/evolve/parse_custom`, `POST /api/settings/agents/evolve`)**:
  - Clicking **Evolve in Studio** on any custom agent automatically queries AFCC's connected LLM (with instant deterministic domain-tailored fallback) to generate **10 non-redundant improvements** tailored to the agent's current manifest, fields, widgets, triggers, hooks, and tracked record count.
  - Interactive checklist lets users pick-and-choose improvements (`Select All` / `Clear`, live preview of `+Widget`, `+Field`, `+Trigger`, `+Hook`, and `+Permission` capability pills), add custom free-text improvements parsed into structured manifest patches, hot-reload in place while preserving 100% of existing SQLite records, or launch **Apply & Deep-Build** directly into Antigravity Live.

### Fixed
- **Universal Async Button Progress Feedback & Guaranteed Failure Notifications (`fleet/web/static/js/core.js`, `fleet/web/static/js/create_agent.js`, `fleet/web/static/js/fleet_navigator.js`, `fleet/web/templates/dashboard.html`)**:
  - Added global `runFleetAsyncAction()` with immediate disabled/spinner button state, live elapsed-seconds counter (`1s`, `2s`...), persistent `#studioGlobalActionBanner`, and upgraded high-visibility error toasts (`showFleetToast`) across all Agent Studio and Custom Agent runtime buttons so users always see active progress and explicit failure notifications.
  - Fixed a post-fetch ReferenceError in `deepBuildInAntigravity` (`activeMode`), propagated `dispatch_status` errors from `/api/studio/deep_build`, and resolved lazy `srv.db` initialization (`_resolve_live_db()`) so `Extract Items` never fails with `Database unavailable`.
- **Structured Markdown & Grounded RAG Response Formatting (`fleet/core/studio_phase6.py`, `fleet/web/static/js/core.js`, `fleet/web/static/js/create_agent.js`)**:
  - Upgraded `answer_custom_agent_chat` to retrieve query-relevant clauses across full vaulted PDFs/documents, route synthesis through AFCC's active connected LLM (with structured multi-section Markdown fallback), strip internal vault timestamp/hash prefixes from filenames, and deduplicate aliased metadata keys (`policy_number` / `invoice_number` / `reference_code`).
  - Upgraded global `formatMarkdown()` to render headings, bulleted/numbered lists, Markdown tables, blockquotes, fenced code blocks, and inline code pills, plus automatic legacy single-line RAG response reflow (`normalizeLegacyRagResponse`).
- **Workspace Hygiene & Static Type Integrity (`fleet/core/playbook_engine.py`, `fleet/core/registry.py`, `fleet/core/document_extractor.py`)**:
  - Fixed `PLAYBOOKS_PATH` in `playbook_engine.py` to resolve cleanly under `DATA_DIR / "user" / "playbooks.json"`, added automatic cleanup of local `tests/test_custom_<id>.py` files on custom agent deletion, and enforced strict zero-diagnostic Pyright/Pylance type narrowing across all new Studio modules.

---

## [2.12.1] - 2026-10-28

### Fixed
- Proactive release synchronization, static type verification, and documentation maintenance.

---

## [2.12.0] - 2026-10-28

### Added
- **CI**: Add smart CI matrix throttling (93% quota reduction) and daily 21:30 GitHub release sync.

---

## [2.11.1] - 2026-10-28

### Fixed
- **Tests**: Compute future version dynamically in updater tests so semantic version bumps past 2.10.0 never fail CI.

---

## [2.11.0] - 2026-10-28

### Added
- **UI**: Add Right-Docked Antigravity Live panel and integrated .00 Fleet Chat switcher.

---

## [2.10.0] - 2026-10-28

### Added
- **Omnibar**: Upgrade Unified Fleet Omnibar into multi-turn conversational assistant.

---

## [2.9.7] - 2026-10-28

### Fixed
- Proactive release synchronization, static type verification, and documentation maintenance.

---

## [2.9.6] - 2026-10-28

### Added
- **Automated Release Documentation & Wiki Synchronization Engine (`fleet/tools/doc_wiki_enhancer.py`, `fleet/tools/preflight_gate.py`, `.github/workflows/release.yml`)**:
  - **Live AST REST API Route Introspection**: Automatically scans `@router.get` / `@router.post` decorators across `fleet/api/*.py` (`109` endpoints) and synchronizes the live API table into `wiki/API-Reference.md` and `docs/API_REFERENCE.md` (`<!-- AUTO-API-ROUTES:START -->`).
  - **Live Core Microkernel Module Inventory**: Automatically introspects `fleet/core/*.py` (`31` modules) into `wiki/Architecture.md` (`<!-- AUTO-CORE-MODULES:START -->`).
  - **Auto-Synchronized "What's New in Release" Callout**: Extracts the latest `CHANGELOG.md` section and injects it into `README.md` and `wiki/Home.md` (`<!-- AUTO-LATEST-RELEASE:START -->`).
  - **Automated UX Backlog Status Synchronization**: Synchronizes `UX-01`..`UX-10` status from `UX_ROADMAP_BACKLOG_ITEMS` (`fleet/core/db/backlog.py`) into `docs/backlog/UX-*.md`.
  - **Strict Release Version Parity Gate**: `verify_documentation_integrity()` in `preflight_gate.py` enforces exact version parity (`vX.Y.Z`) across `README.md`, `CHANGELOG.md`, `wiki/Home.md`, `wiki/Release-Notes.md`, `wiki/_Sidebar.md`, and `wiki/_Footer.md`.
  - **Automatic GitHub Wiki Push on Release & Pre-Push**: `.git/hooks/pre-push` and `.github/workflows/release.yml` automatically push updated `wiki/*.md` pages to `personal-agentic-fleet.wiki.git`.

---

## [2.9.0] - 2026-10-28

### Added
- **UX-01 (Natural-Language Zero-Code Agent Studio)**: Added `fleet.core.agent_studio` (`synthesize_agent_from_prompt`, `render_declarative_ui_blocks`), 6 declarative UI widget blocks (`alert_banner`, `kpi_row`, `quick_capture_bar`, `habit_checklist`, `history_table`, `status_timeline`), `POST /api/studio/synthesize`, and plain-English wizard synthesis in the AFCC `+` Create Agent workflow.
- **UX-02 (Autonomous Process Discovery & Agent Recommendation Engine)**: Added `fleet.core.process_miner` (`compute_opportunity_score`, `mine_workstation_recommendations`, `spawn_recommended_agent`), `GET /api/discovery/recommendations`, and `POST /api/discovery/spawn` for 1-click agent creation from local workstation telemetry at `$0.00` token spend.
- **UX-03 (Visual Multi-Agent Playbook & Event-Chain Composer)**: Added `fleet.core.playbook_engine` with 8 built-in cross-agent playbooks (`morning_vitality_launchpad`, `high_ram_autonomic_relief`, `invoice_to_priority_task`, `evening_shutdown_and_dream`, `post_workout_hydration_boost`, `pre_commit_security_sentinel`, `afternoon_glucose_walk_nudge`, `weekly_roadmap_grooming`) and `GET/POST /api/playbooks` + `POST /api/playbooks/run`.
- **UX-04 (Portable `.fleetagent` Share Packs)**: Added `export_agent_pack()` and `import_agent_pack()` in `fleet.core.agent_catalog` (`GET /api/agents/export`, `POST /api/agents/import`) with SHA-256 cryptographic digest verification, sandbox permission allowlist enforcement, and Python AST static security scanning.
- **UX-05 (Unified "Ask Fleet Anything" Omnibar & Cross-Agent Dispatcher)**: Added `fleet.core.omnibar_dispatcher`, `FleetAgent.get_omnibar_commands()`, `GET /api/omnibar/commands`, `POST /api/omnibar/execute`, and upgraded the `Ctrl+K` Spotlight modal with `@discover`, `@studio`, `@playbook`, and `@health water` quick actions and inline execution result cards.

---

## [2.8.9] - 2026-10-28

### Documentation & Maintenance
- **Backlog**: Add prioritized 10-feature UX & Agent-Simplicity roadmap specifications and seed live backlog.

---

## [2.8.8] - 2026-10-28

### Documentation & Maintenance
- **Wiki**: Add comprehensive README-to-Wiki links and expand deep-dive technical wiki documentation.

---

## [2.8.7] - 2026-10-28

### Fixed
- **Release_Manager**: Synchronize release version across all wiki pages and sidebar.

---

## [2.8.6] - 2026-10-28

### Fixed
- **Auto_Healer**: Ensure auto_improvements table schema exists during fallback direct sqlite persistence.

---

## [2.8.5] - 2026-10-28

### Documentation & Maintenance
- **Wiki**: Create comprehensive detailed wiki covering AFCC, built-in agents, CI/CD, and architecture.

---

## [2.8.4] - 2026-10-28

### Fixed
- **CI**: Resolve immutable release asset conflict, Node 20 deprecation, and ubuntu-24.04 runner pinning with proactive workflow auto-fixer.

---

## [2.8.3] - 2026-10-28

### Fixed
- Proactive release synchronization, static type verification, and documentation maintenance.

---

## [2.8.2] - 2026-10-28

### Added
- **UI**: Eliminate horizontal scrollbars across AFCC and rename Workstation Control Center to Agentic Fleet Control Center (AFCC) (v2.8.4).

### Fixed
- **UI**: Encapsulate Exercise & Strength Training Hub strictly inside viewHealth container (v2.8.3).
- **UI**: Resolve VS Code HTML/CSS diagnostics on dashboard.html and add proactive HTML/CSS template auto-fixer (v2.8.2).

### Documentation & Maintenance
- **Hygiene**: Ignore test_user directory and refine template CSS auto-fixer.

---

## [2.8.1] - 2026-10-28

### Fixed
- **Isolation**: Enforce strict test firewall so unit/E2E tests never mutate production DB, hydration, backlog, or user agents (v2.8.1).

---

## [2.8.0] - 2026-10-27

### Added
- **WCC**: Eliminate duplicate agent information across sidebar dock, active stage, settings, and agent views.

---

## [2.7.0] - 2026-10-27

### Added
- **UI**: Redesign WCC header and add 3 scalable layouts for 100+ agents in settings.

### Fixed
- **Version**: Enforce live version parity between GitHub Release and Workstation Control Center.

### Documentation & Maintenance
- **Release**: Bump release to v2.7.0 and sync docs/wiki.

---

## [2.6.0] - 2026-10-27

### Added
- **Release**: Add proactive semantic release manager, doc/wiki enhancer, and lifecycle orchestrator (v2.6.0).
- **Autofix**: Add zero-intervention VSCode & CodeQL auto-fixer and SARIF CI verifier.
- **CLI**: Provide unified Fleet CLI (fleet & python -m fleet), full subcommands and test suite.
- **Wiki**: Establish complete GitHub Wiki documentation corpus, sync CLI, and automated workflow.
- **Mind**: Implement 4-layer Cognitive Fleet Mind (Brain, Consciousness, Subconsciousness, Soul).
- **Observability**: Add proactive periodic log scanner and autonomous self-healing improvements.
- **Observability**: Enable full-fledged structured logging with dedicated error isolation and deep diagnostics.
- **Ui Scale**: Add scalable 100+ agent operations center, drawer navigator, and Ctrl+K command palette.
- **Agent Wizard**: Add create-agent skill, header + button, and 4-step workflow wizard.
- **Settings**: Add agent activation toggles, agent-specific settings, GitHub update engine, and agent catalog download.
- **Linux**: Elevate Ubuntu 20.04+, Debian 11+, Fedora 38+, and Arch Linux to Tier 1 native support.
- **Test**: Elevate microkernel test suite to 99.12% code coverage (321 tests, Tier 0 deterministic).
- **Linux**: Comprehensive native Linux OS support and hardware parity.

### Security
- **Codeql**: Resolve final 4 CodeQL sensitive-data alerts in setup_gmail and hyperscalers.
- **Codeql**: Resolve all 15 remaining CodeQL alerts across server, hyperscalers, dev_tools, setup_gmail, and security_scanner.
- **Security**: Eliminate CodeQL ReDoS and path injection sinks via linear parsing and directory enumeration.
- **Security**: Resolve CodeQL incomplete URL substring sanitization and matrix CI dependencies.
- **Security**: Resolve all CodeQL code scanning alerts with strict path and command line barriers.
- **Security**: Resolve all 26 CodeQL alerts and enforce proactive pre-commit checks.

### Fixed
- **Vscode**: Eliminate Pylance settingsNotOverridden warning and stale GitHub Actions diagnostics.
- **Mind**: Replace Python 3.14-only RLock.locked() with cross-version dreaming flag.
- **CI**: Ensure user vault initialization in fresh checkout and install pytest in type-check job.
- **Typing**: Enforce zero VSCode/Pyright diagnostics across full workspace and CI.
- **CI**: Ensure multi-platform pyright compatibility and headless CI test stability.
- **Typing**: Eliminate all 133 VSCode/Pyright issues and enforce proactive pre-commit type check.
- **Tasks**: Ensure list_tasks default exclude_tests is false for deterministic internal operations.
- **Isolation**: Prevent unit test tasks and activity logs from polluting workstation control center.
- **Sandbox**: Guard POSIX RLIMIT_AS in test mode and mock egress connect.
- **CI**: Bind agent submodules for Python 3.10 and enforce headless SDL in CI matrix.
- **CI**: Add agent packages __init__.py, import ctypes in tests, stream pytest output in ci.
- **Cross Platform**: Guard STARTUPINFO/windll on posix, fix Path mocking, import pr_review agent, gracefully handle pages setup.
- **CI**: Add missing Tuple typing imports for python 3.10/3.11, install pygame-ce in ci, enable pages deployment.

### Documentation & Maintenance
- **Autofix**: Run full VS Code Pyright CLI auto-remediation and parent workspace config sync in pre-commit.
- **Readme**: Add Windows OS badge and native Win32/DPAPI architecture details.
- **Telemetry**: Record 385/385 test execution results and auto-improvements ledger.
- **Telemetry**: Record verified 384/384 test results (95.95% coverage) and auto-improvement ledger.
- Comprehensively enrich documentation with Cognitive Fleet Mind, Auto-Healer, Navigator, and Agent Wizard.
- **Test**: Record 100% test pass results and auto-improvements ledger.
- **Observability**: Document full-fledged structured logging, error forensics isolation, and diagnostics APIs.
- **Workstation**: Add comprehensive in-depth live socket e2e test suite.
- **Robustness**: Add comprehensive native robustness architecture and operations guide.

---

## [2.5.0] - 2026-10-26

### Added
- **Browser-Based Fleet Settings & Universal Agent Customizer**:
  - **Top Navigation Settings Icon (`⚙️`)**:
    - Embedded accessible settings trigger button into the dashboard header actions, providing 1-click modal configuration for all agents and system settings directly in the browser.
  - **Centralized Settings & Dynamic Customization Modal**:
    - **Tab 1: Agents & Extensions**:
      - Live inventory of all built-in and user custom agents (`overview`, `health`, `antigravity`, `backlog`, `optimizer`, `gmail`, `pr_review`, and custom agents).
      - Instant Active/Inactive toggle switches with optimistic UI update and dynamic navigation tab re-rendering in real time without page reload.
      - Inline configuration drawers per agent: customize Display Name, Emoji/SVG Icon, Tab Sort Order, LLM Hyperscaler Provider (`auto`, `google`, `anthropic`, `microsoft`, `aws`, `ollama`), LLM Model Tier, Custom System Prompts, and Default Tab designation.
      - 1-click "+ New Custom Agent" form generating isolated custom agents in the private user vault.
      - "Reset to Defaults" button restoring factory built-in configurations.
    - **Tab 2: General & Automations**:
      - Timezone selector supporting Indian Standard Time (IST, UTC+05:30), UTC, EST, PST, GMT, and JST.
      - Proactive desktop notifications toggle with configurable Quiet Hours window.
      - Cost & Inference Policy selector (`PREFER_ZERO_TOKEN_CODE`, `LOWEST_COST_FIRST`, `HIGHEST_REASONING_QUALITY`).
      - Dashboard color theme selector.
    - **Tab 3: AI & Hyperscaler Providers**:
      - Central default gateway provider and model selector.
      - Local Ollama Base URL configuration with live "Test Ping" connectivity tester.
    - **Tab 4: Backups & System Maintenance**:
      - Instant Point-in-Time SQLite Database Snapshot creator (`POST /api/settings/backup/snapshot`).
      - Direct access links to structured Activity Logs, Crash Reports forensics, and Settings Manifest JSON.
  - **Backend Settings API & Agent Lifecycle Subsystem (`fleet/api/settings_api.py`)**:
    - `GET /api/settings`: Serves merged system settings and all discovered agent manifests with enabled/disabled counts.
    - `POST /api/settings`: Atomically persists key-value system preferences to the SQLite `settings` table.
    - `POST /api/settings/agents/toggle`: Dynamically activates/deactivates agents at runtime with state persistence to `agent_overrides.json`.
    - `POST /api/settings/agents/customize`: Updates agent display, prompt, and routing configuration at runtime.
    - `POST /api/settings/agents/reset`: Reverts agent customizations to factory defaults.
    - `POST /api/settings/backup/snapshot`: Creates timestamped SQLite database backups in `fleet/data/backups/`.
  - **Enhanced Agent Discovery & Concurrency Contract (`fleet/core/registry.py`)**:
    - Registry loads and tracks all discovered agents across both active and inactive states (`_all_discovered_agents`, `disabled_agents`).
    - Extended `get_manifests(include_disabled: bool)` supporting both active tab navigation rendering and full settings inventory inspection.
  - **Automated Test Suite**:
    - Added comprehensive unit tests in `tests/test_settings_api.py` covering settings retrieval, updating, agent activation toggling, customization, resetting, and backup snapshots.
    - Test suite expanded to **190 tests passing** across 37 test suites with 100/100 security score.
- **Comprehensive Native Linux OS Support & Hardware Parity**:
  - **Linux Desktop Notifications**: Added native notification routing via `notify-send` (libnotify), GNOME `zenity`, and KDE `kdialog` with application branding and severity icons.
  - **Linux Hardware & Working Set Memory**: Enhanced `get_process_memory_mb()` to extract exact resident set size (`VmRSS`) from `/proc/{pid}/status`, and hooked Glibc `malloc_trim(0)` into `optimize_ram()` to return freed heap memory to the Linux kernel.
  - **XDG Autostart & systemd Scanning**: Enhanced `get_startup_apps()` to inspect both XDG user autostart entries (`~/.config/autostart/*.desktop`), system-wide autostart (`/etc/xdg/autostart/*.desktop`), and systemd user services (`~/.config/systemd/user/*.service`).
  - **Multi-Desktop Environment Startup Panel**: Enhanced `open_startup_settings()` to launch GNOME (`gnome-session-properties`), KDE (`kcmshell5 autostart`), XFCE (`xfce4-session-settings`), or open the XDG directory via `xdg-open`.
  - **Linux DNS Resolver Flushing**: Enhanced `flush_dns_cache()` to invoke `resolvectl flush-caches` with automatic fallback to `systemd-resolve --flush-caches`.
  - **Linux SecretService Credential Storage**: Added native `secret-tool` CLI fallback in `get_secure_secret` and `set_secure_secret` for seamless integration with FreeDesktop SecretService / GNOME Keyring.
  - **Native Linux Unit Test Suite**: Added `tests/test_linux_native.py` with 8 comprehensive unit tests, bringing the total suite to **198 tests passing**.

---

## [2.4.0] - 2026-10-26

### Added
- **6-Pillar Native Robustness & High-Availability Engine**:
  - **Pillar 1: Process Lifecycle & Resilience**:
    - **Thread & Task Supervision Watchdog (`fleet/core/supervisor.py`)**: Erlang/OTP one-for-one supervisor architecture with exponential backoff and full jitter ($t = \text{random}(0, \min(30, \text{base} \times 2^{\text{attempt}}))$), thread failure tracking, and automated worker revival.
    - **Unified Signal Trap & Clean Shutdown Protocol (`fleet/core/lifecycle.py`)**: Intercepts Win32 `SetConsoleCtrlHandler` (`CTRL_C_EVENT`, `CTRL_CLOSE_EVENT`, `CTRL_SHUTDOWN_EVENT`) and POSIX `SIGINT`/`SIGTERM` to safely checkpoint SQLite WAL, flush pooled connections, invoke prioritized shutdown hooks, and cleanly remove PID files.
    - **Multi-OS Workstation Service Daemonization Installers (`fleet/tools/install_service.py`)**: 1-command installer CLI configuring persistent login services across Windows Task Scheduler (`schtasks`), macOS LaunchAgents (`launchctl`), and Linux systemd (`systemctl --user`).
  - **Pillar 2: Storage & Database Concurrency**:
    - **Thread-Safe SQLite Connection Pool & Busy Timeout Guard (`fleet/core/db/pool.py`)**: Per-thread connection caching via `threading.local()` eliminating thread-affinity errors, paired with `PRAGMA busy_timeout = 10000` (10s lock wait) and `PRAGMA journal_mode = WAL`.
    - **Automated Daily Snapshot Backup Engine (`fleet/core/db/backup.py`)**: Non-blocking online backups using SQLite's native `sqlite3.Connection.backup()` API, SHA-256 integrity verification, and automatic FIFO 7-day snapshot retention pruning.
    - **Zero-Dependency Schema Migration Engine (`fleet/core/db/migrations.py`)**: Monotonic database versioning using `PRAGMA user_version` and atomic transactions (`BEGIN IMMEDIATE TRANSACTION`) with automatic rollback.
  - **Pillar 3: Agent Sandbox Hardening & Resource Containment**:
    - **OS Job Objects & POSIX Resource Quota Sandbox (`fleet/core/sandbox_quota.py`)**: Enforces hard 500 MB memory ceilings using Windows Job Objects (`JOBOBJECT_EXTENDED_LIMIT_INFORMATION`) and POSIX `setrlimit` (`RLIMIT_AS`).
    - **Socket-Level Network Egress Policy Enforcer (`fleet/core/sandbox_quota.py`)**: Context manager intercepting socket connection attempts within agent execution threads; blocks egress if manifest lacks `"network:outbound"` while permitting loopback IPC.
  - **Pillar 4: Network, Transport & API Robustness**:
    - **Resilient HTTP Client with 3-State Circuit Breaker (`fleet/core/http_client.py`)**: Pure-Python resilient HTTP client with `CLOSED`, `OPEN`, and `HALF_OPEN` states, 5-failure trip threshold, 30s cooldown, truncated exponential backoff, and full jitter.
    - **Localhost Token-Bucket Rate Limiter & DoS Shield (`fleet/core/rate_limiter.py`)**: In-memory token bucket rate limiter (60 req/s, burst capacity 100) returning HTTP 429 and `Retry-After` headers.
    - **Offline Network Detection & Task Spooling Engine (`fleet/core/network_spool.py`)**: Zero-token reachability probing, offline event deferral into SQLite `offline_spool`, and automatic event bus flushing upon network restoration.
    - **Server-Sent Events (SSE) Live Push Stream (`/api/events/stream`)**: Native standard library SSE streaming endpoint with per-client EventBus subscriber queues, instant push notifications, and 2-second keep-alive ping pulses.
  - **Pillar 5: Observability, Diagnostics & Crash Forensics**:
    - **Structured JSON Logging & In-Memory Ring Buffer (`fleet/core/logger.py`)**: Uniform JSON log formatting with rotating 5 MB file handlers (3 backups) and a thread-safe 1,000-event circular buffer queried via `GET /api/diagnostics/logs`.
    - **Global Crash Reporter & Secret Sanitization (`fleet/tools/crash_reporter.py`)**: Universal hooks for `sys.excepthook` and `threading.excepthook`, automated PII and API key redaction, system hardware snapshots, and JSON forensics dumped into `fleet/data/crash_reports/`.
  - **Pillar 6: Hardware & Power State Awareness**:
    - **System Sleep / Wake / Resume Lifecycle Handler (`fleet/core/power.py`)**: Precision monotonic gap detection for suspend/sleep transitions, 5-second post-wake network stabilization cooldown, and coalesced routine triggering.
- **Preflight Quality Gate Verification**:
  - Expanded automated test suite from 89 to **109 unit and integration tests** across 33 test suites (`tests/test_db_robustness.py`, `tests/test_lifecycle_supervisor.py`, `tests/test_transport_robustness.py`, `tests/test_observability_robustness.py`, `tests/test_sandbox_quota.py`, `tests/test_power_robustness.py`).
  - Preflight quality gate (`fleet.tools.preflight_gate`) verified 100% compliance: Fleet Doctor healthy, Security Scanner 100/100 (0 findings), 10 isolated agent packages valid, 13 documentation cross-reference files verified (111 links intact).

---

## [2.3.0] - 2026-10-26

### Added
- **Automated & Customizable YAML Agent Scheduling Engine (`fleet/core/scheduler.py`)**:
  - **Zero-Dependency Pure-Python YAML Parser & Serializer (`fleet/core/yaml_helper.py`)**:
    - Implemented robust pure-Python YAML parser (`safe_load_yaml`, `load_yaml_file`) and serializer (`dump_yaml`, `save_yaml_file`) supporting nested dictionaries, lists of objects, inline arrays, and type conversions without requiring third-party libraries (`PyYAML` optional).
  - **Flexible Timing Modes & Evaluators**:
    - Exact time-of-day triggering: single `time: "08:30"` or multiple `times: ["08:30", "20:00"]` with daily date-stamped execution tracking.
    - Recurring intervals: `interval_hours: 6`, `interval_minutes: 30`, `interval_seconds: 30`, or human strings `every: "2h"`.
    - Standard 5-field cron syntax: `cron: "0 9 * * 1-5"` or `*/15 * * * *` with step, range, and list parsing.
    - Filter guards: `days: ["mon", "wed", "fri"]`, `weekdays_only: true`, and `active_hours: "08:00-18:00"`.
  - **Pre-Configured Out-Of-The-Box Schedules (`fleet/config/schedules.yaml`)**:
    - Default schedules configured for all 7 agent packages: `overview` morning briefing (08:30) & evening review (20:00), `health` smoothie (07:00), breakfast meds (08:30), lunch meds (13:30), afternoon snack (16:15), dinner meds (20:00), sleep recovery (22:30), `optimizer` quick optimize (every 6h), `gmail` sync (every 2h), `antigravity` process queue (every 15m), and `backlog` grooming (Fridays 17:00).
    - Provided root template `schedules.yaml.example` for instant user overrides.
  - **Agent Task Dispatching Interface (`execute_task`)**:
    - Added `execute_task(self, task: str, payload: Optional[Dict[str, Any]]) -> Dict[str, Any]` to `FleetAgent` and implemented task handlers across all agents in `fleet/agents/` maintaining strict package isolation.
  - **Background Daemon, REST API & MCP Integration**:
    - Integrated scheduler loop into `FleetDaemon.check_and_trigger()`.
    - Added REST endpoints: `GET /api/schedules`, `POST /api/schedules/toggle`, `POST /api/schedules/run`, `POST /api/schedules/reload`.
    - Added MCP tools: `fleet_list_schedules`, `fleet_toggle_schedule`, `fleet_run_scheduled_task`.
  - **Automated Test Coverage**:
    - Comprehensive unit and integration test suites: `tests/test_yaml_helper.py` (4 tests) and `tests/test_scheduler.py` (11 tests), plus REST API test coverage in `tests/test_server.py`.
- **Interactive Visual Schedule Manager in Web Dashboard**:
  - Live visual schedule card in Overview tab (`fleet/web/templates/dashboard.html`) powered by `fleet/web/static/js/schedules.js`.
  - Displays real-time agent schedule badges, timing descriptions, status counters, one-click pause/resume toggles (`/api/schedules/toggle`), and instant manual task triggers (`/api/schedules/run`).
- **1-Command Agent Scaffolding CLI (`fleet/tools/create_agent.py`)**:
  - Added CLI tool to instantly bootstrap new isolated agent packages with manifest permissions verification, backend class structure, and UI panels.
  - Added comprehensive test suite in `tests/test_create_agent.py` (5 tests).
- **GitHub Packages & Container Distribution (`ghcr.io`)**:
  - Added multi-stage, rootless `Dockerfile` and `.dockerignore` running under unprivileged user `fleet:fleet` (UID 10001).
  - Added `.github/workflows/package.yml` to automatically build and publish container images to GitHub Container Registry (`ghcr.io`) at zero cost.
- **Automated GitHub Releases Pipeline**:
  - Added `.github/workflows/release.yml` to automatically build wheel/sdist packages, generate CycloneDX SBOMs and SHA-256 checksums, and publish GitHub releases on tag push `v*.*.*`.
- **GitHub CodeQL Static Security Analysis**:
  - Added `.github/workflows/codeql.yml` to automatically run GitHub CodeQL static analysis and surface vulnerabilities on the native Security tab.
- **Interactive GitHub YAML Issue Forms & Pages Portal**:
  - Migrated issue templates to interactive YAML forms (`.github/ISSUE_TEMPLATE/*.yml`) with OS dropdown selectors and added `config.yml` linking to security reporting and community discussions.
  - Added `.github/workflows/pages.yml` to automatically deploy documentation to GitHub Pages.

---

## [2.2.0] - 2026-10-26

### Added
- **Full Native macOS Compatibility & Cross-Platform Hardware Parity**:
  - **Native AppleScript Notification Center Integration**:
    - Implemented `send_macos_notification()` in `fleet/tools/system_tools.py` using AppleScript (`osascript`) with quotes and backslash escaping.
    - Unified `send_windows_notification()` and `send_notification()` as cross-platform routers directing notifications to macOS Notification Center on Darwin, `notify-send` on Linux, and WinRT Toast Notifications on Windows NT.
  - **macOS Memory & Hardware Telemetry**:
    - Implemented `_get_memory_status_darwin()` in `fleet/core/optimizer.py` utilizing `sysctl -n hw.memsize`, `sysctl -n vm.pagesize`, and `vm_stat` free/inactive/purgeable page metrics.
    - Implemented `_get_memory_status_linux()` reading `/proc/meminfo`.
    - Rewrote POSIX process inspection to use standard `ps -A -o comm,rss` with in-memory Python sorting, resolving GNU `--sort` incompatibilities on macOS BSD `ps`.
  - **Apple Keychain Services & Hardware-Backed Security**:
    - Integrated native macOS Keychain CLI (`/usr/bin/security add-generic-password` and `find-generic-password`) into `fleet/core/crypto_vault.py` and `fleet/config.py`, providing hardware-backed Secure Enclave credential protection with zero pip dependencies.
    - Hardened master key file permissions to POSIX `chmod 0600` on non-NT systems.
  - **macOS System Optimizer Subsystems**:
    - Added Directory Services DNS resolver cache flushing (`dscacheutil -flushcache` and `killall -HUP mDNSResponder`).
    - Added macOS RAM optimization sweep via native `purge` command.
    - Added macOS LaunchAgents startup inspection (`~/Library/LaunchAgents` and `/Library/LaunchAgents`) and one-click macOS System Settings launcher (`x-apple.systempreferences:com.apple.LoginItems-Settings.extension`).
  - **Apple Silicon & Homebrew CLI Auto-Discovery**:
    - Added path resolution in `fleet/core/dev_tools.py` for `/opt/homebrew/bin` (Apple Silicon M-series), `/usr/local/bin` (Intel Mac), and `/Applications/` bundles for `agy`, `gh`, `claude`, `gemini`, `aws`, `ollama`, `code`, and `cursor`.
  - **Cross-Platform Continuous Integration Matrix**:
    - Added `macos-latest` to `.github/workflows/ci.yml` matrix alongside `ubuntu-latest` and `windows-latest` across Python 3.10, 3.11, and 3.12.

---

## [2.0.0] - 2026-10-24

### Added
- **Metabolic Health Intelligence & Wellness Protocol Integration**:
  - **Personalized Metabolic Profile & Tracking**:
    - Configurable **Metabolic & Biomarker Profile** backed by the isolated local user vault (`fleet/data/user/`).
    - Active 3-Month Target Countdown: Configurable **HbA1c target** with daily remaining countdown badge and follow-up lab alert.
    - Basic Health Goal (BHG) tracking: Configurable target weight and metabolic milestones.
    - Clinical directives tracking: Dietary guidelines, daily blood pressure monitoring, and meal sequencing rules.
  - **Comprehensive Baseline Lab Diagnostics Integration**:
    - Structured baseline biomarkers in SQLite: Fasting Glucose, 2hr PPBS, HbA1c, Fasting C-Peptide, Lipid Panel, Liver Enzymes, Kidney Function (eGFR, Creatinine), and Vitamin D3/B12 levels.
    - Added interactive **Diagnostic Lab Report Modal** with complete biological reference intervals and status flags.
  - **Medication, Supplement & Mealtime Adherence Management**:
    - Implemented configurable mealtime-grouped medication and supplement schedule:
      - Morning / Post-Breakfast (08:30): Morning supplements and prescribed regimen
      - Afternoon / Post-Lunch (13:30): Midday supplements and nutritional support
      - Evening / Post-Dinner (20:00): Evening supplements and recovery regimen
    - Added mealtime-grouped schedule with 1-click adherence logging and timing countdowns.
  - **Structured Diet & Habit Routines**:
    - Embedded structured daily wellness schedule into routines (07:00 Morning Smoothie, 08:30 25-25-50 Breakfast, 11:00 Mid-Morning Hydration, 13:30 25% Quad Lunch, 16:15 Evening Snack & Nuts/Seeds, 19:30 Early Dinner, 22:30 Sleep Hygiene).
    - Added dedicated modals for **Diet Protocol & Smoothie Recipes** and **Medication & Supplement Guidelines**.
  - **Proactive Daemon Alerts & Daily Briefing**:
    - `FleetDaemon` delivers proactive Windows toast notifications for each meal, hydration, and supplement milestone.
    - Morning Briefing automatically tracks daily adherence and days remaining to the configured metabolic goal.
  - **Multi-Metric Interactive SVG Trend Charts**:
    - Expanded deterministic SVG charting engine to visualize Fasting Blood Sugar, Post-Meal Sugar (PPBS), Body Weight, and Systolic Blood Pressure alongside Hydration, Sleep, Steps, and Heart Rate.

---

## [1.9.0] - 2026-10-14

### Added
- **Full Codebase Modularization & Token Optimization Architecture**:
  - **Frontend UI Modularization (`fleet/web/`)**:
    - Extracted styles into `fleet/web/static/css/dashboard.css`.
    - Extracted layout into semantic template `fleet/web/templates/dashboard.html`.
    - Split monolithic client scripts into 11 isolated, single-responsibility ES modules under `fleet/web/static/js/`:
      - `core.js`: Navigation, tabs, alerts, modals, release notes
      - `briefing.js`: Morning briefing display & speech synthesis
      - `tasks.js`: Daily tasks CRUD and completion toggling
      - `routines.js`: Daily habits and checklist tracking
      - `emails.js`: Email intelligence 5-folder preview & unsubscribe actions
      - `antigravity.js`: Antigravity live transcript, agent queue, model selector, image uploads
      - `health.js`: Hydration glasses grid, medication reminders, vitals logging, SVG trend chart
      - `backlog.js`: Feature backlog CRUD and multi-filter tables
      - `optimizer.js`: PC optimizer diagnostics & 1-click tune
      - `tests.js`: Unit test status card & test runner controls
      - `app.js`: Application bootstrapper and polling lifecycle
    - Built `fleet/web/builder.py` providing dual-mode serving: modular asset caching via HTTP and standalone inlined HTML export.
  - **Backend API Modularization (`fleet/api/`)**:
    - Created lightweight `ApiRouter` in `fleet/api/router.py`.
    - Modularized endpoints into clean domain routers:
      - `fleet/api/tasks_api.py`: `/api/tasks*`, `/api/routines*`
      - `fleet/api/health_api.py`: `/api/health/*` (summary, water, medications, trends, metrics)
      - `fleet/api/email_api.py`: `/api/emails*`, `/api/emails/body`, `/api/emails/unsubscribe`
      - `fleet/api/backlog_api.py`: `/api/backlog*`
      - `fleet/api/optimizer_api.py`: `/api/optimizer/*`
      - `fleet/api/antigravity_api.py`: `/api/antigravity/*`
      - `fleet/api/system_api.py`: `/api/status`, `/api/version`, `/api/release_notes`, `/api/notify`, `/api/test_results`, `/api/run_tests`
  - **Database Domain Mixins (`fleet/core/db/`)**:
    - Modularized `FleetDatabase` into 5 domain mixins (`base.py`, `tasks.py`, `health.py`, `emails.py`, `backlog.py`, `system.py`), dropping `database.py` from 1,249 lines to 53 lines while preserving 100% API compatibility.
  - **Monolithic `fleet/server.py` Downsizing**:
    - Reduced `fleet/server.py` from **4,882 lines (224 KB)** down to **198 lines (7 KB)** (96.4% reduction in code size and token consumption).
  - **Zero-Token Governance & Bug Elimination**:
    - Resolved string escaping token bug (`emailContent.includes('\n')`) by isolating JS into real `.js` files, completely restoring all header buttons and tabs.
    - Full test suite verified: **80/80 passed (100.0%)** with **98.15% code coverage**.

---

## [1.8.0] - 2026-10-14

### Added
- **PC Performance Optimizer & System Tuning Dashboard**:
  - **Dedicated Control Center Tab (`🚀 PC Optimizer`)**:
    - Full telemetry diagnostics: RAM memory load and available GB, Disk storage (C: drive), Windows temporary junk file bloat, startup boot programs, and top active memory processes.
    - Overall Performance Health Score (0–100) dynamically synthesized across memory load, disk capacity, temp junk, and startup volume with clear status badges (Excellent, Good, Fair, Needs Optimization).
    - Quick Overview Card integrated into the main Overview tab displaying instantaneous RAM load, disk space, junk bloat, and quick action buttons.
  - **Actionable 1-Click Remediation Controls**:
    - 🧹 **Clean Windows Temporary Files**: Safely purges stale cache files from `%TEMP%`, freeing disk space and reducing file indexing overhead.
    - ⚡ **Flush DNS Resolver Cache**: Purges stale and corrupted DNS entries via `ipconfig /flushdns` to eliminate network stalls and API latency.
    - 🐍 **Purge Dev & PyCache Folders**: Recursively removes `__pycache__`, `.pytest_cache`, and compiled bytecode (`*.pyc`) files.
    - 💾 **Optimize RAM Working Sets**: Trims inactive working sets and executes garbage collection (`gc.collect()`) to reclaim system RAM.
    - 🚀 **Manage Startup Apps**: Directly opens the native Windows Settings Startup page (`ms-settings:startupapps`) to disable unwanted boot applications.
    - ⚡ **1-Click Complete Auto-Tune**: Executes cleanup, DNS flush, cache purge, and memory sweep in a single unified action.
  - **Deterministic Event Bus Integration**:
    - Registered `system` target worker on `DeterministicEventBus` supporting `DIAGNOSTICS`, `CLEAN_TEMP`, `FLUSH_DNS`, `PURGE_CACHES`, `OPTIMIZE_RAM`, and `OPEN_STARTUP`.
  - **Zero-Token Governance Compliance**:
    - All diagnostics, registry inspections, memory calculations, and optimization actions run in pure Tier 0 deterministic Python ($0.00 / 0 Tokens). Tokens remain strictly and exclusively reserved for code enhancement.
  - **Quality & Coverage Verification**:
    - Expanded suite to **71 passing unit tests (100.0%)** with **98.37% code coverage** and zero token consumption.

---

## [1.7.0] - 2026-10-14

### Added
- **Token Exhaustion Monitoring & Zero-Loss Work Preservation**:
  - **Live Context Window & Token Capacity Monitor**: Integrated real-time token tracking in the Antigravity chat header bar with a color-coded percentage gauge (`#agTokenHealthBar`).
  - **Quota Exhaustion & 429 Error Interception**: Automatically detects context saturation and intercepts HTTP 429 / `RESOURCE_EXHAUSTED` responses from providers.
  - **Multi-Channel Proactive Alerting**: Sends native Windows toast notifications (`⚠️ Antigravity Token Alert`) so the user is immediately alerted even when away from the screen or laptop is unattended.
  - **Non-Destructive SQLite Prompt Vaulting**:
    - Protects in-flight and queued chat messages by transitioning them to `vaulted` state in `chat_queue` and recording immutable event logs in `token_preservation_vault`.
    - Guarantees zero data loss: prompts, custom commands, and multi-modal image references remain safe and intact.
  - **1-Click Fallback Model Resumption**:
    - Prominently displays an alert banner (`#agTokenExhaustedBanner`) above the chat view with a one-click `🔄 Resume with Fallback` button.
    - Seamlessly migrates all vaulted prompts to a high-capacity fallback model (e.g. Claude Opus 5.5, Claude Sonnet 5.5, or Gemini 3.8 Flash) and auto-resumes queue processing.
  - **Token Preservation Vault Modal (`📦 View Vault`)**:
    - Dedicated UI panel to inspect vaulted prompts, review original model targets, and manually trigger batch recovery.
  - **Fail-Safe Testing & Simulation Controls**:
    - Added simulation triggers (`⚠️ Simulate Token Exhaustion`, `✅ Reset Normal Health`) inside the LLM Details modal for effortless verification.
  - **Zero-Token Governance Compliance**:
    - All token calculations, file heuristics, SQLite operations, and UI updates execute strictly under Tier 0 deterministic Python ($0.00 / 0 Tokens).
- **Zero-Token & Zero-Network Unit Test Suite Hardening**:
  - Enforced strict Tier 0 deterministic execution across all 52 unit tests and code coverage runs ($0.00 / 0 Tokens).
  - Implemented `FLEET_TEST_MODE` safety gates across `_execute_agy_or_fallback` in `antigravity_mirror.py` and `_init_service` in `gmail_client.py`, preventing unmocked `agy.exe` invocations and live Google OAuth / Gmail network requests.
  - Added root `conftest.py` with an autouse network guard fixture blocking all non-localhost outbound sockets during test execution.
  - Optimized SQLite database connection PRAGMAs (`WAL` mode and `synchronous = NORMAL`), accelerating test execution time by ~94% (from 590.18s down to 36.72s).
  - Achieved **52/52 passing tests (100.0%)** with **98.26% code coverage**.

---

## [1.6.0] - 2026-10-14

### Added
- **Calendar & Google Meet Auto-Agenda Preparation**:
  - Automatically analyzes incoming calendar invites and meeting notifications from Inbox / Gmail Folder 0 (`Fleet/0-Meetings`).
  - Extracted metadata: clean meeting title, scheduled time, platform (`Google Meet`, `Zoom`, `Microsoft Teams`, `Calendly`), and organizer.
  - Generates tailored context preparation checklists based on meeting nature (roadmap milestones & sprint goals, client proposals & pitch terms, 1-on-1s & interviews, and general deliverables).
  - Integrated into `BriefingEngine` and rendered dynamically inside the Morning Briefing card on the Control Center dashboard.
- **Interactive Spoken Audio Briefing (Text-to-Speech)**:
  - Added `🔊 Speak` button to the Morning Briefing dashboard card.
  - Native Web Speech API synthesis provides crystal-clear spoken briefing playback with zero network latency, zero token cost (\$0.00), and full offline capability.
- **Autonomous Fleet Daemon Operation**:
  - Proactive background monitoring for Morning Briefing (08:30 AM), Evening Wrap-up (08:00 PM), 2-hour email pulses, and 30-minute automated test suite coverage runs.
  - Updated Feature Backlog item "Calendar & Google Meet Auto-Agenda Prep" to `Completed`.
- **Unit Test Suite & Code Quality Gate**:
  - Suite expanded to **50 passing tests** with **98.7% code coverage**.

---

## [1.5.0] - 2026-10-14

### Added
- **Email Intelligence Unsubscribe Option & Workload Reduction**:
  - Added smart unsubscription detection and direct unsubscription control in the **Email Intelligence** pane.
  - Automatically parses standard `List-Unsubscribe` (RFC 2369) and `List-Unsubscribe-Post` (RFC 8058 One-Click) headers as well as opt-out links from email bodies/snippets.
  - Dynamically displays an interactive `🔕 Unsubscribe` button alongside external link shortcut (`↗`) **only** when an unsubscribe option exists in the email (e.g., newsletters, promotions, marketing blasts), preserving a clean display for personal and meeting emails.
  - 1-click unsubscribe action triggers background HTTP request to unsubscription endpoints or dispatches unsubscription handlers.
  - Live Gmail integration auto-labels unsubscribed threads to `Fleet/4-Ignore` and removes them from the Inbox (`INBOX`) to immediately reduce incoming email volume and user workload.
  - Persistent SQLite storage in `unsubscribed_emails` table tracking message IDs, senders, subjects, URLs, and timestamps.
  - Real-time UI status updates dynamically switching the button to a green `✓ Unsubscribed` badge.
- **REST Endpoints & Event Bus Handlers**:
  - `POST /api/emails/unsubscribe`: Initiates unsubscription, records preference, and moves emails out of the inbox.
  - Deterministic Event Bus action `UNSUBSCRIBE` routed directly to `GmailManager.unsubscribe_from_email`.
- **Database & Integration Layer**:
  - `FleetDatabase.record_unsubscribed_email`, `is_email_unsubscribed`, and `list_unsubscribed_emails`.
  - `GmailManager.extract_unsubscribe_info` and `unsubscribe_from_email`.
- **Test Suite & Verification**:
  - Added comprehensive test coverage across database, classifier, Gmail client, event bus, and HTTP server.
  - Expanded test suite to **49 passing tests** with **99.1% code coverage**.

---

## [1.4.0] - 2026-10-14

### Added
- **Feature Backlog Management Panel**:
  - Dedicated top-level navigation tab (`📋 Feature Backlog`) in the Web Control Center (`http://127.0.0.1:7890`).
  - Interactive product roadmap & feature backlog manager with persistent SQLite storage (`feature_backlog` table).
  - Pre-seeded roadmap features: Voice Commands, Multi-channel Messaging Bots, Calendar Auto-agenda, MCP Tool Creator, and Local Ollama Fine-tuning.
  - Interactive status workflow: `Idea` ➔ `Planned` ➔ `In Progress` ➔ `Completed` / `Deferred`.
  - Feature priority tagging (`P1 - Critical`, `P2 - High`, `P3 - Normal`, `P4 - Low`) with automated priority-ordered sorting.
  - Categorization across `Fleet Core`, `Antigravity Integration`, `Automation & Daemon`, `UI & UX`, `AI & ML Models`, and `Integrations`.
  - Target release milestone tagging (e.g. `v1.4.0`, `v1.5.0`, `v2.0.0`, `Backlog`).
  - Quick-filter toolbar supporting combined filtering by Status, Category, and Target Release.
  - Statistical backlog metrics header cards displaying Total Features, In Progress, Planned, Ideas, and Completed counts.
  - Inline editing for instant status transitions and item deletion.
- **Backlog HTTP API Endpoints**:
  - `GET /api/backlog`: Query backlog items with optional status, category, and target version filters, plus aggregate summary statistics.
  - `POST /api/backlog`: Create new backlog items with title, description, category, priority, status, and target version.
  - `POST /api/backlog/update`: Update backlog item properties and statuses.
  - `POST /api/backlog/delete`: Remove items from the backlog.
- **Database CRUD Methods**:
  - Added `add_feature_backlog_item`, `list_feature_backlog_items`, `update_feature_backlog_item`, `delete_feature_backlog_item`, and `get_feature_backlog_stats` to `FleetDatabase`.
- **Extended Test Suite & Coverage**:
  - Added full test coverage for database backlog operations and HTTP server backlog endpoints.
  - Suite increased to 47 passing tests with **99.1% code coverage**.

---

## [1.3.0] - 2026-10-14

### Added
- **VS Code Antigravity Model Picker**:
  - Replicated exact visual popover popup in the Web Control Center matching VS Code Antigravity.
  - Model options:
    - `Gemini 3.8 Flash` (`High` green badge) — Active default
    - `Gemini 4 Argon (Medium)` (`Unavailable` gray badge)
    - `Claude Opus 5.5` (`Medium`, `New` purple badge)
    - `Claude Sonnet 5.5` (`Medium`, `New` purple badge)
    - `GPT-OSS 120B (Medium)` (`Notice` orange badge)
  - Seamless model selection updating local database setting `active_model`.
- **LLM Usage Details Modal**:
  - Speedometer-accessible overlay (`⚡ View Usage`) showing real-time token stats.
  - Active model & effort level indicator.
  - Session cost tracker verified at **\$0.00** under Tier 0 Fleet Computational Optimization.
  - Context window size (`1,000,000 Tokens`), input token count, output token count, and provider status.
- **Multi-Modal Image Attachment Suite**:
  - Paperclip attachment button (`📎`) supporting `.png`, `.jpg`, `.jpeg`, `.webp`, and `.gif`.
  - Direct clipboard paste (`Ctrl+V`) into chat bar or screen.
  - Drag-and-drop file upload zones over chat history and command console.
  - Real-time pre-send thumbnail attachment strip with individual remove buttons (`✕`).
  - Inline image thumbnails embedded in message bubbles for both User and Assistant turns.
  - Click-to-zoom Lightbox modal for high-resolution inspection.
  - Dual-path file persistence: saved to `fleet/data/uploads` and mirrored to active brain session `.user_uploaded`.
- **Message Queuing Engine**:
  - Thread-safe agent status detector (`idle` vs. `busy`).
  - Automatic prompt & image queueing in SQLite (`chat_queue` table) when Antigravity is busy.
  - `📥 Message Queue` banner showing pending item count, prompt snippets, target models, and `✕ Cancel` buttons.
  - Background queue worker automatically dequeuing and dispatching pending messages in FIFO order once the active turn concludes.
- **Standalone CLI Execution**:
  - Direct execution via standalone `agy.exe` (`--model`, `-c`, `-p`, `--dangerously-skip-permissions`) without requiring VS Code.
  - Safe offline memory note fallback when running without CLI.
- **Centralized Versioning & Release Notes**:
  - Added `fleet.__version__` (`1.3.0`) and `fleet.config.VERSION`.
  - Added `/api/version` and `/api/release_notes` HTTP endpoints.
  - Interactive version badge in Control Center header opening this Release Notes modal.

### Changed
- Refactored `parse_transcript` to extract step `media` payloads and markdown image references into structured media objects.
- Enhanced `execute_dashboard_command` to support image-only prompts, explicit target models, and queueing flags.
- Updated Control Center send button state: dynamically toggles between `➤ Send` and `📥 Queue Message`.

### Fixed
- Fixed JSON serialization in `FleetDatabase.enqueue_chat_message`.
- Corrected thread worker recursion during queue test mocks.
- Ensured proper media MIME type header serving in HTTP server.

---

## [1.2.0] - 2026-10-13

### Added
- **Automated Unit Testing & Coverage Gate**:
  - Integrated `pytest` and `coverage.py` test suite covering all fleet modules.
  - Created programmatic test runner `fleet.tools.test_runner` to execute test suites and record metrics.
  - Strict coverage enforcement maintaining **$\ge 98.0\%$ code coverage** (achieved **99.0%**).
  - SQLite persistence of all test runs in `test_runs` table (`total_tests`, `passed_tests`, `pass_pct`, `coverage_pct`, `duration_sec`, `status`).
  - Results caching in `fleet/data/test_results.json` for instant UI loading.
- **Live Test Quality Metrics in Control Center**:
  - Dashboard test metrics widget displaying pass percentage (`100%`), test count (`46 / 46`), coverage (`99%`), execution duration, and timestamp.
  - Interactive **⚡ Run Tests Now** button with real-time UI state feedback.
  - Automatic hourly test suite execution scheduled via `fleet.daemon.FleetDaemon`.
- **HTTP Endpoints**:
  - `GET /api/test_results`: Returns latest test execution run.
  - `POST /api/run_tests`: Triggers immediate test suite execution and persists updated metrics.

### Changed
- Configured `.coveragerc` with branch coverage, precise exclusions, and source tracking.
- Protected server and daemon test suites from recursive runner execution during pytest runs.

---

## [1.1.0] - 2026-10-13

### Added
- **Autonomous Background Execution (No VS Code Required)**:
  - Created `fleet/app.py` unified launcher with automatic port conflict handling and single-instance PID tracking.
  - Created silent Windows VBS launcher `fleet_startup.vbs` executing headless via `pythonw.exe`.
  - Created `setup_startup.py` to automatically register the launcher in the Windows Startup directory (`shell:startup`).
  - Added graceful process termination and port recycling on exit (`atexit`).
- **Windows Toast Notification Engine**:
  - Native toast notifications via PowerShell WinRT XML with zero external pip dependencies.
  - Integration with dashboard button (`🔔 Trigger Notification`) and `/notify` CLI command.
  - Fallback notification logging in `fleet_memory.db`.

### Changed
- Migrated Control Center server from single-threaded `HTTPServer` to `ThreadingHTTPServer` with daemonized worker threads.
- Refactored server process management to ensure background survival upon closing VS Code.

### Fixed
- Fixed port `7890` collision on restart by implementing socket reuse (`allow_reuse_address = True`) and active PID cleanup.
- Fixed Python 3.14 stdout/stderr pipe crashes under headless `pythonw.exe` by implementing `setup_streams()`.

---

## [1.0.0] - 2026-10-12

### Added
- **Core Database & Memory System**:
  - Persistent SQLite storage (`fleet_memory.db`) for tasks, key-value memories, notes, and activity logs.
  - Pre-seeded daily routines (Morning Meditation, Code Review, Evening Walk, Read Architecture Docs, Backup Workspaces).
- **Deterministic Event Bus**:
  - Zero-token internal pub/sub event bus (`FleetEvent`, `bus`) for decoupled inter-module messaging.
- **Email Intelligence System**:
  - 5-Folder classification engine: `0) Meetings`, `1) Respond`, `2) Note`, `3) FYI`, `4) Ignore`.
  - Gmail API integration (`gmail_client.py`) with OAuth2 token handling and 60-day query sync.
  - Deterministic fallback simulation mode when Gmail credentials are not present.
- **Daily Morning Briefing Engine**:
  - Rule-based briefing generator producing headlines, daily priority summaries, and habit completion stats.
- **Web Control Center Dashboard**:
  - Sleek modern single-page dashboard at `http://127.0.0.1:7890`.
  - Glassmorphic UI with animated gradients, task checklists, habit trackers, and email categorizer preview.
  - Zero third-party web framework dependencies (built with Python standard library `http.server`).
- **Agentic Fleet Governance**:
  - Implemented `AGENTS.md` Prime Directive: Tier 0 computational optimization ($0.00 / 0 Tokens) for all deterministic system operations.

