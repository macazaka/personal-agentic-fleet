# Stage 0 Deep Research Synthesis — `SDD-GH-BACKLOG-005`
## Multi-Developer GitHub-Attributed Backlog Management & Full-Spectrum GitHub SDD Integration

### 1. Research Problem & Architectural Constraints
1. **Multi-Developer Attribution in Backlog IDs**:
   - In multi-developer repositories, bare integer IDs (`1, 2, 3...`) create ambiguity across branches, PRs, and local SQLite instances and hide *who* owns or is actively building an item.
   - Embedding **both** compact Developer Initials (`2–4` uppercase chars) and the canonical GitHub User Login/ID (`[a-zA-Z0-9_-]{1,39}`) inside a deterministic composite Backlog Code (`BKL-<INITIALS>-<GITHUB_USER>-<NNNN>`, e.g., `BKL-MZ-macazaka-0001`, `BKL-DA-dev-alex-0042`) provides instant visual attribution on cards, branch names, commit trailers, PR descriptions, and GitHub Issue titles while preserving `id INTEGER PRIMARY KEY` for O(1) relational joins and backwards-compatible API calls.
2. **Full-Backlog Bidirectional GitHub Synchronization**:
   - GitHub Issues REST v3 (`/repos/{owner}/{repo}/issues`, `/milestones`, `/labels`) treats Pull Requests as issues with a `"pull_request"` key; bidirectional backlog sync must filter out PR objects when ingesting issues, map `target_version` ↔ GitHub Milestones, map `github_user` ↔ GitHub `assignees`, and enforce PAF's Zero-Cloud Personal Data Guard (`assert_zero_cloud_user_data_egress`) plus exclude `Unapproved` private email proposals from public repository manifests (`.github/projects/paf-master-backlog.json`).
3. **Full-Spectrum GitHub SDD Integration (10 GitHub Platform Capabilities)**:
   - Industry DevSecOps best practices integrate Spec-Driven Development across **all 10 native GitHub surfaces**:
     1. **GitHub Structured YAML Issue Forms** (`.github/ISSUE_TEMPLATE/sdd_spec_feature.yml`, `feature_request.yml`, `bug_report.yml`)
     2. **GitHub Pull Request Gate Template** (`.github/PULL_REQUEST_TEMPLATE.md` with `Backlog-ID`, `Spec-ID`, `@req` Traceability, CPG Blast Radius, GNN Risk Score, `100%` ISC, Polar-Obsidian Tokens, Weekly Legal Gate)
     3. **GitHub Projects v2 & Milestones** (`.github/projects/paf-master-backlog.json` + GraphQL Projects v2 field sync)
     4. **GitHub Actions CI/CD Enforcement** (`.github/workflows/ci.yml` + `.github/workflows/backlog_sdd_sync.yml`)
     5. **GitHub Code Scanning / Security Tab via SARIF v2.1.0** (`export_sdd_cpg_security_sarif()` translating 12-Layer Security + 6-Layer CPG + GraphSAGE GNN risk hotspots into OASIS SARIF 2.1.0 JSON)
     6. **GitHub `CODEOWNERS` Governance** (`.github/CODEOWNERS` protecting `/specs/`, `/fleet/sdd/`, `/rust/paf_sdd_core/`, `/DISCLAIMER.md`, `/.agents/`)
     7. **GitHub Copilot Repository Instructions** (`.github/copilot-instructions.md` teaching Copilot the 16-stage Zero-HITL SDD pipeline, Multi-Dev Backlog IDs, and Polar-Obsidian tokens)
     8. **GitHub Discussions Architecture RFCs** (`.github/DISCUSSION_TEMPLATE/sdd_architecture_rfc.yml`)
     9. **GitHub Releases & Release Drafter** (`.github/release-drafter.yml` SDD & Multi-Dev Backlog categorization)
     10. **GitHub Actions Job Summaries (`$GITHUB_STEP_SUMMARY`) & Wiki** (Markdown multi-developer ownership & SDD telemetry tables)
4. **Hardware & Licensing Constraints**:
   - Intel Core i3-4005U (`1.70 GHz`, bounded RAM): SQLite backfill and manifest export execute in `< 15 ms` locally with `$0.00` / `0` cloud tokens, Pure-SVG Polar-Obsidian UI (`0.0%` hidden-tab CPU, `0` raw hex drift), and 100% stdlib/permissive OSI code.
