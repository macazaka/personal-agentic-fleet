---
name: sdd-workflow
description: >-
  Step-by-step Spec-Driven Development (SDD) execution workflow for Personal Agentic Fleet.
  Activate whenever planning, designing, implementing, testing, or auditing a feature or bug fix under SDD.
---

# Personal Agentic Fleet — SDD Execution Workflow

Follow this deterministic checklist whenever building or modifying features in PAF:

1. **Classify Track**:
   - New feature / API / UI / >2 files / >30 LOC → `full_sdd` under `specs/<SPEC-ID>/`.
   - Tiny bug fix (`<= 2` files, `<= 30` LOC, `0` new APIs/tabs) → `lite_sdd` (`MICRO_SPEC.md`).
2. **Autonomous Phase A — Deep Research, Stage 1–4 Specs & CPG Blast Radius (Zero HITL Pauses)**:
   - Evaluate `AutonomousSDDPipeline.evaluate_deep_research_need(...)`; if triggered, run multi-round Deep Research and save `00_DEEP_RESEARCH.md`.
   - Automatically author `01_HLR_UX.md`, `02_LLR.md`, `03_HLD.md` (with `CPGStore.query_blast_radius`), and `04_LLD.md` without pausing for intermediate approvals.
3. **Autonomous Phase A — Stage 5–7 TDD Red, Coding Green & Local Verification (Zero HITL Pauses)**:
   - Write failing `@req("REQ-...")` tests FIRST, confirm TDD Red, implement clean code within i3-4005U budgets (`0.0%` idle CPU, Polar-Obsidian tokens, native Rust `paf_sdd_core`), and pass `100.0%` Mandatory ISC, `100/100` Security Scanner, `0` Pyright/HTML/CSS/JS errors, and 6-Surface Legal Gate (`VERIFIED`).
4. **Phase B — Single Human Gate (`PRE_COMMIT_SIGNOFF`)**:
   - Present the consolidated **Pre-Commit Sign-Off Dossier** to the user and wait for sign-off before committing or pushing.
5. **Autonomous Phase C — Stage 11–15 Automatic GitHub Go-Live (Post-Sign-Off, Zero Extra HITL)**:
   - Upon sign-off (`record_user_pre_commit_signoff`), automatically commit (`GIT_COMMITTED`), push (`GITHUB_PUSHED`), poll & auto-fix GitHub Actions until 100% green (`GITHUB_CI_GREEN`), clear/remediate any online GitHub issues/CodeQL/Dependabot (`GITHUB_ISSUES_CLEAR`), and complete `GO_LIVE`.
