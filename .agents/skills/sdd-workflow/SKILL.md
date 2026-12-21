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
2. **Autonomous Phase A — Objective-Complexity Deep Research, Stage 1–4 Specs & 3-Gate Bidirectional Verification (Zero HITL Pauses)**:
   - Compute Objective Complexity (`ObjectiveComplexityEngine.evaluate_spec_complexity` -> `SCI`, `OCT-1..OCT-4`) and save `00_DEEP_RESEARCH.md`.
   - Author `01_HLR_UX.md`, then author **`02_LLR.md`**, **`03_HLD.md`** (with `CPGStore.query_blast_radius`), and **`04_LLD.md`** — performing **mandatory stage-specific Deep Research (`1..4` rounds per `OCT` tier)** when creating each of `LLR`, `HLD`, and `LLD`.
   - Basis the exact same `OCT` rules, execute **mandatory Bidirectional Verification + Deep Research** via `BidirectionalSpecVerifier.audit_spec_full_biverification(spec_id)` across all 3 adjacent pairs:
     1. **`LLR <-> HLR`** (Verify LLR against HLR and vice-versa)
     2. **`HLD <-> LLR`** (Verify HLD against LLR and vice-versa)
     3. **`LLD <-> HLD`** (Verify LLD against HLD and vice-versa)
3. **Autonomous Phase A — Stage 5–7 TDD Red, Coding Green & Local Verification (Zero HITL Pauses)**:
   - Write failing `@req("REQ-...")` tests FIRST, confirm TDD Red, implement clean code within i3-4005U budgets (`0.0%` idle CPU, Polar-Obsidian tokens, native Rust `paf_sdd_core`), and pass `100.0%` Mandatory ISC, `100/100` Security Scanner, `0` Pyright/HTML/CSS/JS errors, and 6-Surface Legal Gate (`VERIFIED`).
4. **Phase B — Multi-Upgrade Batch Queue & On-Demand Pre-Commit Sign-Off (`manual_batch` Default -> `PRE_COMMIT_SIGNOFF`)**:
   - In default `manual_batch` mode, park each `VERIFIED` upgrade cleanly in the local **Verified Batch Queue** (`AutonomousSDDPipeline.get_batch_queue_status()`) without committing or interrupting the user, allowing multiple upgrades to stack locally. When the user requests a GitHub commit/push/release, present the consolidated Batch Pre-Commit Dossier and execute atomic batch sign-off (`batch_signoff_verified_specs`).
5. **Autonomous Phase C — Stage 11–15 Automatic GitHub Go-Live & 7-Pillar Security/Quality Gate (Post-Sign-Off, Zero Extra HITL)**:
   - Upon sign-off (`record_user_pre_commit_signoff` / `batch_signoff_verified_specs`), verify `GitHubSecurityQualityGate.enforce_before_consolidated_commit()` (`0` OSV/Dependabot vulns across `Cargo.lock` & `pyproject.toml`, `0` Malware, `100%` `dependabot.yml` ecosystems, CodeQL `security-and-quality`, `0` Secrets, `SECURITY.md`, SBOM PURLs), automatically commit (`GIT_COMMITTED`), push (`GITHUB_PUSHED`), poll & auto-fix GitHub Actions until 100% green (`GITHUB_CI_GREEN`), clear/remediate any online GitHub issues/CodeQL/Dependabot (`GITHUB_ISSUES_CLEAR`), and complete `GO_LIVE`.
