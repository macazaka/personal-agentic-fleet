# Personal Agentic Fleet (PAF) — Spec-Driven Development (SDD) Constitution v1.0

This Constitution defines the immutable engineering, hardware, security, UX, and legal invariants governing all Spec-Driven Development (SDD) inside Personal Agentic Fleet (`AFCC`). No agent, hook override, or Recursive Learning (RL) policy may weaken these laws.

## Article I — Specifications Are the Primary Source of Truth (Zero-HITL Build -> Pre-Commit Sign-Off -> Auto GitHub Go-Live)
1. **16-Stage Autonomous End-to-End Lifecycle (`full_sdd`)**:
   - **Phase A — 100% Automatic Build & Verification (Zero Mid-Stream HITL Interruptions)**:
     `DEEP_RESEARCH (Auto-activated on novel/complex/external/legal/uncertain work) → DRAFT_HLR → APPROVED_HLR → DRAFT_LLR → APPROVED_LLR → DRAFT_DESIGN → FROZEN_DESIGN → TDD_RED → CODING_GREEN → VERIFIED`.
   - **Phase B — Multi-Upgrade Batched Parking & On-Demand Pre-Commit Sign-Off (`manual_batch` Default -> `PRE_COMMIT_SIGNOFF`)**:
     In default `manual_batch` cadence, completed upgrades park cleanly at `VERIFIED` inside the local **Verified Batch Queue** (`0` unsolicited `git commit`/`git push` and `0` blocking mid-session commit prompts), allowing the user to stack multiple upgrades back-to-back and trigger consolidated batch `PRE_COMMIT_SIGNOFF` + GitHub commit/push whenever they choose. Every consolidated commit MUST pass the **7-Pillar GitHub Security & Quality Gate (`GitHubSecurityQualityGate`)**: `0` multi-ecosystem Dependabot/OSV vulnerabilities (`Cargo.lock`, `pyproject.toml`, `workflows`), `0` `MAL-*` malware advisories, `100%` `.github/dependabot.yml` ecosystem coverage, CodeQL `security-and-quality`, `0` Secret Push-Protection leaks, valid `SECURITY.md`, and CycloneDX SBOM `pkg:cargo/` + `pkg:pypi/` PURL parity.
   - **Phase C — 100% Automatic GitHub Go-Live Post-Sign-Off (Zero Extra HITL)**:
     `GIT_COMMITTED → GITHUB_PUSHED → GITHUB_CI_GREEN (100% GitHub Actions Green + Auto-Remediation) → GITHUB_ISSUES_CLEAR (Online GitHub Issues/CodeQL/Dependabot Clear) → GO_LIVE (GitHub Release + Wiki Sync + RL Feedback)`.
2. **Lite-SDD Fast Lane (`lite_sdd`)**: Permitted *only* for deterministic bug fixes touching `<= 2` production files, `<= 30` changed LOC, and `0` new REST endpoints or UI tabs—still requiring `MICRO_SPEC.md`, a failing `@req` regression test first, and 100% Stage-7 verification gates.
3. **100% Bidirectional Traceability**: Every `REQ-*` in LLR must link to LLD symbols, production code, and `@req("REQ-...")` automated tests.

## Article II — Laptop Hardware & Tier-0 Zero-Token Sustainability
1. **Hardware Envelope**: Target Intel Core i3-4005U (`1.70 GHz`, 2C/4T, CPU-only, bounded RAM).
2. **`0.0%` Idle CPU & Bounded Memory**: Hidden browser tabs (`document.hidden === true`) MUST suspend timers/AudioContext (`0.0%` CPU). Hot loops use zero-GC pre-allocated buffers or native Rust (`paf_sdd_core`) + SQLite WAL (`cache_size` capped).
3. **`$0.00 / 0 Cloud Tokens` Default**: All SDD, CPG, GNN, RL, and 7 Synergistic Systems execute 100% locally at zero cloud token cost.

## Article III — Polar-Obsidian Design System & 5-State Multi-Modal UX
1. **Canonical W3C DTCG Tokens**: All UI styling MUST consume semantic tokens from `fleet/web/design_tokens.json` / `dashboard.css` (`--ds-*`, `--accent-*`, `--card-*`) with WCAG 2.2 AA+ contrast parity across all 6 themes. Raw ad-hoc hex drift is prohibited.
2. **Mandatory 5-State UI**: Every UI surface MUST handle `Loading`, `Empty`, `Error` (with 1-click self-heal/retry), `Success`, and `Suspended/Hidden`.
3. **Multi-Modal Parity**: High-value workflows provide Mouse/Touch, Keyboard Shortcut (`Alt` X-Ray / `Ctrl+K`), and Mahadev Voice parity.

## Article IV — Risk-Tiered Autonomy, Verification Oracles & Anti-Reward-Hacking
1. **Risk-Tiered Autonomy**: Low-Risk items may self-heal autonomously; Medium, High, and Very-High risk actions strictly require Human-in-the-Loop (HITL) approval.
2. **Unbypassable Release Oracles**:
   - Mandatory Fleet-Wide Integration Seam Coverage: **`ISC% = 100.0%`** (`100%` seams, `100%` API routers, `100%` Agents, anti-mock profiled)
   - 12-Layer Fleet Security Scanner: **`100/100` (`0` findings)**
   - Static Type & Markup Integrity: **`0` Pyright/HTML/CSS/JS errors**
3. **Frozen RL Invariants**: Recursive Learning (`fleet/sdd/rl_engine.py`) is permanently barred from relaxing security rules, lowering `ISC%`, disabling tests, or bypassing HITL/Legal gates.

## Article V — Legal, OSI Permissive Licensing & Weekly User Risk Acknowledgment
1. **100% Permissive OSI Licenses Only**: Only `Apache-2.0`, `MIT`, `BSD-2-Clause`, `BSD-3-Clause`, `ISC`, `PSF-2.0`, and `SIL OFL-1.1` dependencies are permitted. Zero GPL/AGPL/CC-BY-NC/non-compete code or weights.
2. **Use-At-Your-Own-Risk & Weekly Click-Wrap Re-Acknowledgment**: `DISCLAIMER.md` (AS-IS, 100% User Risk, Zero Warranty, Zero Indemnity) MUST be surfaced across all 6 distribution surfaces and re-acknowledged via HMAC-SHA256 signed click-wrap at least once every **7 days (`168 hours`)**.

## Article VI — Regulated Data Privacy (PII / PCI-DSS v4.0 / HIPAA PHI) & 12-Pillar Testing Assurance
1. **Zero Regulated Data Leakage (`PIICIPHIScanner`)**: Every SDD stage (`HLR/LLR/HLD/LLD`, Antigravity `PreToolUse` hooks, unit/integration test fixtures, logs, and outbound GitHub Backlog/Issue/SARIF sync) MUST enforce `0` leaks of **PII** (SSN, Aadhaar, PAN, personal contact, `pii_blocklist.json`), **PCI-DSS v4.0** (Luhn Cardholder PANs, Magnetic Track-1/2 & CVV SAD), and **HIPAA PHI** (MRNs & identifiable clinical health telemetry).
2. **Mandatory 12-Pillar Testing Matrix (`SDDTestingAssuranceMatrix`)**: Every `VERIFIED` delivery MUST satisfy all 12 testing & verification pillars: (1) Unit Tests, (2) `100.0%` Anti-Mock Integration Seam Tests (`ISC`), (3) System/E2E Journey Tests, (4) `100/100` 12-Layer Security/SAST Tests, (5) PII/PCI/PHI Privacy & Redaction Tests, (6) Property/Shrinking Fuzz Tests, (7) Differential AST Mutation Tests (`>=85%` kill), (8) API Contract & DB Migration Tests, (9) Performance & i3-4005U Budget Tests, (10) 5-State UX/A11y/Polar-Obsidian Token Tests, (11) Resilience/Self-Healing Tests, and (12) Legal/SBOM/7-Day Click-Wrap Compliance Tests.

## Article VII — Mandatory Objective-Complexity Stage Deep Research (`LLR`, `HLD`, `LLD`) & 3-Gate Bidirectional Verification
1. **8-Dimension Objective Complexity Index (`SCI in [0.0, 1.0]`, Tiers `OCT-1` .. `OCT-4`)**: Every specification MUST be scored objectively via `fleet.sdd.complexity_and_biverify.ObjectiveComplexityEngine` across Requirement/SLA density, Cross-subsystem seam span, CPG Henry-Kafura (`Length * (FanIn * FanOut)^2`) coupling, CPG McCabe/GNN risk, Concurrency/Streaming IPC, FSM/Self-healing branching, Regulated PII/PCI/PHI/Crypto surface, and External protocol/OSI license exposure.
2. **Mandatory Stage-Creation Deep Research**: When creating **`LLR`**, **`HLD`**, and **`LLD`**, stage-specific Deep Research (`1..4` rounds scaled by `OCT-1..OCT-4`) is **mandatory** at every stage.
3. **Mandatory 3-Gate Bidirectional Verification + Deep Research**: Basis the exact same Objective Complexity rules (`OCT-1..OCT-4`), `BidirectionalSpecVerifier` MUST verify and run Deep Research across all three adjacent specification boundaries prior to `FROZEN_DESIGN`:
   - **Gate 1 (`LLR <-> HLR`)**: Verify `LLR` against `HLR` (`100%` forward decomposition & quantitative SLA bounds) **and vice-versa** (`0` orphan/gold-plated LLRs or contradictory thresholds).
   - **Gate 2 (`HLD <-> LLR`)**: Verify `HLD` against `LLR` (`100%` forward component/flow allocation) **and vice-versa** (`0` unjustified HLD components/caches/daemons lacking authorizing or derived LLRs).
   - **Gate 3 (`LLD <-> HLD`)**: Verify `LLD` against `HLD` (`100%` forward module/signature/schema realization) **and vice-versa** (`0` unmapped LLD modules or CPG architectural layer-bypass drift).
