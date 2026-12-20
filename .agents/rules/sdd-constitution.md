---
description: Mandatory Spec-Driven Development (SDD) Constitution, Polar-Obsidian Design System, CPG/GNN/RL & Legal Compliance rules for Personal Agentic Fleet
---

# Spec-Driven Development (SDD) Governance Rule

All work in Personal Agentic Fleet (`AFCC`) MUST follow Spec-Driven Development (`specs/CONSTITUTION.md`):

1. **Zero-HITL Autonomous Build + Single Pre-Commit Sign-Off Law**:
   - **Do NOT pause mid-stream for HLR, LLR, HLD, or LLD sign-offs**: Execute **100% automatically** from `DEEP_RESEARCH` (auto-activated whenever novel algorithms/GNN/CPG/RL/Rust/DSP, external APIs, legal/OSI compliance, or elevated uncertainty are involved) through `HLR -> LLR -> HLD -> LLD -> TDD_RED -> CODING_GREEN -> VERIFIED`.
   - **Single Human Gate (`PRE_COMMIT_SIGNOFF`)**: Once `VERIFIED` passes (`100%` TDD, `100.0%` ISC, `100/100` Security, `0` Pyright/HTML/CSS/JS errors), **STOP and present the Pre-Commit Sign-Off Dossier to the user** before running `git commit`, `git push`, or GitHub release actions.
   - **100% Automatic GitHub Go-Live Post-Sign-Off**: Immediately upon user sign-off, automatically execute `GIT_COMMITTED -> GITHUB_PUSHED -> GITHUB_CI_GREEN (poll & auto-fix until 100% GitHub Actions Green) -> GITHUB_ISSUES_CLEAR (triage/remediate online GitHub issues, CodeQL & Dependabot) -> GO_LIVE` without extra HITL prompts.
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
