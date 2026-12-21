---
description: Mandatory Spec-Driven Development (SDD) Constitution, Polar-Obsidian Design System, CPG/GNN/RL & Legal Compliance rules for Personal Agentic Fleet
---

# Spec-Driven Development (SDD) Governance Rule

All work in Personal Agentic Fleet (`AFCC`) MUST follow Spec-Driven Development (`specs/CONSTITUTION.md`):

1. **Zero-HITL Autonomous Build + Single Pre-Commit Sign-Off Law**:
   - **Do NOT pause mid-stream for HLR, LLR, HLD, or LLD sign-offs**: Execute **100% automatically** from `DEEP_RESEARCH` (auto-activated whenever novel algorithms/GNN/CPG/RL/Rust/DSP, external APIs, legal/OSI compliance, or elevated uncertainty are involved) through `HLR -> LLR -> HLD -> LLD -> TDD_RED -> CODING_GREEN -> VERIFIED`.
   - **Multi-Upgrade Batch Parking & On-Demand Pre-Commit Sign-Off (`manual_batch` Default -> `PRE_COMMIT_SIGNOFF`)**: Once `VERIFIED` passes (`100%` TDD, `3/3` Bi-Verify, `100.0%` ISC, `100/100` Security, `0` Pyright/HTML/CSS/JS errors), **park the upgrade at `VERIFIED` in the local Batch Queue (`manual_batch` mode)** so the user can stack multiple upgrades without forced Git commits. Only execute `batch_signoff_verified_specs()` + `git commit` / `git push` / GitHub release when the user explicitly requests committing to GitHub and grants `PRE_COMMIT_SIGNOFF`.
   - **100% Automatic GitHub Go-Live Post-Sign-Off**: Immediately upon user sign-off, automatically enforce the **7-Pillar GitHub Security & Quality Gate (`fleet.sdd.github_security_quality`)** (`0` multi-ecosystem Dependabot/OSV lockfile vulnerabilities across `Cargo.lock`/`pyproject.toml`/workflows, `0` Malware, `100%` `dependabot.yml` coverage, CodeQL `security-and-quality`, `0` secrets, `SECURITY.md`, and SBOM PURLs — auto-remediating fixable manifest versions first), then execute `GIT_COMMITTED -> GITHUB_PUSHED -> GITHUB_CI_GREEN (poll & auto-fix until 100% GitHub Actions Green) -> GITHUB_ISSUES_CLEAR (triage/remediate online GitHub issues, CodeQL & Dependabot) -> GO_LIVE` without extra HITL prompts.
   - **Lite-SDD (`lite_sdd`)**: Allowed *only* for deterministic bug fixes touching `<= 2` production files, `<= 30` changed LOC, and `0` new REST endpoints or UI views (`MICRO_SPEC.md` + failing `@req` regression test first).
2. **TDD & `@req` Bidirectional Traceability**:
   - Write failing `@req("REQ-...")` tests before modifying `fleet/` production modules, and maintain **`100.0%` Mandatory Integration Seam Coverage (`ISC%`)** across all API routers and agent packages.
3. **Polar-Obsidian Design System & 5-State Multi-Modal UX**:
   - Consume semantic tokens from `fleet/web/design_tokens.json` / `dashboard.css` (`--ds-*`, `--accent-*`) across all 6 WCAG 2.2 AA+ themes (zero raw hex drift).
   - Every UI view must implement `loading`, `empty`, `error` (1-click retry/self-heal), `success`, and `document.hidden` suspension (`0.0%` idle CPU), plus Keyboard Shortcut and Mahadev Voice parity.
4. **Graph & Learning Intelligence (`$0.00` Local CPU)**:
   - Run incremental Rust+SQLite CPG blast-radius (`fleet.sdd.cpg_store`) and GNN defect risk checks (`fleet.sdd.gnn_engine`) on modified modules, and never weaken frozen security/ISC/HITL invariants (`RLSafetyGuard`).
5. **Legal & Licensing Compliance**:
   - Strictly permissive OSI licenses only (`Apache-2.0`, `MIT`, `BSD-2/3-Clause`, `ISC`, `PSF-2.0`, `SIL OFL-1.1`). Preserve `DISCLAIMER.md` across all 6 surfaces and the `<= 7-day` weekly user risk acknowledgment gate.
6. **Regulated Data Privacy (PII / PCI-DSS / PHI) & 12-Pillar Testing Matrix**:
   - Enforce `0` leaks of PII, PCI-DSS (Luhn PANs, Track-1/2, CVV), and HIPAA PHI across specs, code, tests (use synthetic RFC-2606/runtime fixtures only), logs, and GitHub sync (`fleet.sdd.compliance_and_testing`).
   - Verify all 12 SDD test pillars (Unit, `100%` ISC Integration, System/E2E, `100/100` Security, PII/PCI/PHI Privacy, Fuzz/PBT, Mutation, Contract/Migration, Performance/i3-4005U, 5-State UX/Tokens, Resilience/Self-Heal, Legal/SBOM).
7. **Mandatory Objective-Complexity Stage Deep Research & 3-Gate Bidirectional Verification (`fleet.sdd.complexity_and_biverify`)**:
   - Score every spec objectively (`SCI in [0.0, 1.0]`, Tiers `OCT-1..OCT-4`) and execute mandatory stage-specific Deep Research (`1..4` rounds per `OCT` rule) when creating **`LLR`**, **`HLD`**, and **`LLD`**.
   - Execute mandatory Objective-Complexity Deep Research and Bidirectional Verification across all 3 boundaries before `FROZEN_DESIGN`: (1) **`LLR <-> HLR`** (LLR against HLR and vice-versa), (2) **`HLD <-> LLR`** (HLD against LLR and vice-versa), and (3) **`LLD <-> HLD`** (LLD against HLD and vice-versa).
