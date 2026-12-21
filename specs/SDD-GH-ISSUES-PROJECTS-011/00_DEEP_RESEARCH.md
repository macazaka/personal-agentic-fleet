# 00 — Multi-Round Deep Research (`SDD-GH-ISSUES-PROJECTS-011`)

## Title
End-to-End GitHub Issues (Epics, Native Sub-Issues, Dependencies, YAML Forms, `/sdd` Triage) & GitHub Projects v2 (`ProjectV2` GraphQL 11 Custom Fields, 6-Column Kanban, Roadmap & `manual_batch` Outbox) Integration for Spec-Driven Development

## Research Rounds Executed (4 Rounds — `OCT-3 / OCT-4` Grade)
1. **Round 1 — GitHub Issues Modern Relational Capabilities (2025–2026)**:
   - Evaluated YAML Issue Forms + `config.yml` (`blank_issues_enabled: false`), Issue Types (`Epic`, `Feature`, `Bug`, `Security`), Native Sub-Issues (`POST /repos/{owner}/{repo}/issues/{issue_number}/sub_issues` with `{"sub_issue_id": <int>}` and `sub_issues_summary` completion rollups), Issue Dependencies (`blocked_by` / CPG blast-radius overlap), 16-stage SDD label taxonomy, and consolidated batch commit closing trailers (`Closes #N`, `Refs #M`).
2. **Round 2 — GitHub Projects v2 (`ProjectV2`) GraphQL Custom Fields & Multi-View Architecture**:
   - Mapped GitHub's `ProjectV2` GraphQL API (`createProjectV2`, `createProjectV2Field`, `addProjectV2ItemById`, `updateProjectV2ItemFieldValue`) to 11 SDD custom fields (`Status`, `SDD Stage`, `Spec ID`, `Backlog ID`, `OCT Tier`, `SCI Score`, `Bi-Verify Gates`, `Traceability %`, `GNN Defect Risk`, `Batch Cadence`, `Sprint Iteration / Start-Target Dates`) and 5 specialized views (`SDD Lifecycle Kanban`, `Multi-Dev Workload Slice Table`, `Release Roadmap Timeline`, `Manual Batch Commit Queue`, and `CPG/GNN Risk & Triage Radar`).
3. **Round 3 — Synergy with `manual_batch` On-Demand Commits (`SDD-BATCH-RELEASE-010`) & Intel Core i3-4005U Budget**:
   - Verified that during local multi-upgrade stacking (`manual_batch` mode), Issues & Projects v2 payloads MUST stage locally in `< 5 ms` with `0` unsolicited network calls and `0.0%` idle CPU, executing live REST + GraphQL mutations only on explicit user sync or post-sign-off GitHub Go-Live.
4. **Round 4 — Zero-PII/PCI/PHI Cloud Egress & Permissive Licensing**:
   - Every outbound REST Issue/Sub-Issue body and GraphQL `ProjectV2` mutation passes through `PIICIPHIScanner` + `assert_zero_cloud_user_data_egress` and strictly excludes private `Unapproved` personal inbox proposals. Uses 100% Python stdlib (`urllib`, `json`, `re`) — zero new third-party dependencies (`100%` OSI compliant).
