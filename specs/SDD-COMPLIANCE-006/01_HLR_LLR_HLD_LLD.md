# Unified HLR → LLR → HLD → LLD Specification — `SDD-COMPLIANCE-006`
## PII / PCI-DSS / PHI Data Protection & 12-Pillar Testing Assurance Across SDD

### 1. High-Level Requirements (HLR)
- **Goal**: Embed deterministic `$0.00` (`0` cloud token) **PII / PCI-DSS v4.0 / HIPAA PHI** detection, classification, redaction, and hard-blocking across every relevant SDD stage (Specs, CPG/GNN, Antigravity `PreToolUse` Hooks, Tests, Outbound GitHub Backlog/Issue Sync, CI & SARIF v2.1.0), and unify **all 12 software testing & verification pillars** (Unit, Integration/ISC, System/E2E, Security, PII/PCI/PHI Privacy, Property/Fuzz, Mutation, API/DB Contract, Performance/Hardware, UX/A11y/Tokens, Resilience/Chaos, Legal/SBOM) as first-class SDD gates and Pure-SVG visualizations.

### 2. Low-Level Requirements (LLR)
- **`REQ-COMP-001` (Deterministic PII / PCI-DSS / PHI Scanner & Redactor)**:
  - `PIICIPHIScanner` (`fleet/sdd/compliance_and_testing.py`) MUST detect and distinguish `PII` (SSN, India PAN/Aadhaar with context, personal email/phone, `pii_blocklist.json`), `PCI` (Luhn-valid 13–19 digit card PANs, Track-1/Track-2 SAD, CVV with card context), and `PHI` (MRN, identifiable clinical biomarkers/diagnoses/prescriptions) in `< 5 ms`, support `redact_sensitive_payload()`, allow RFC 2606 synthetic domains (`@example.com`, `@users.noreply.github.com`), and verify `0` leaks across workspace `specs/**` and `.github/projects/**`.
- **`REQ-COMP-002` (Spec Data Classification & Hook / GitHub Egress Enforcement)**:
  - `SpecEngine.create_spec()` MUST auto-classify spec sensitivity (`PUBLIC`, `INTERNAL`, `PII_HANDLING`, `PCI_HANDLING`, `PHI_HANDLING`), attach mandatory privacy controls + the 12 test pillars to `manifest.json`, and reject raw PII/PCI/PHI in spec titles/requirements.
  - `evaluate_antigravity_hook("PreToolUse", ...)` MUST block `write_file` / `edit_file` containing raw PCI CHD/SAD, SSN/Aadhaar PII, or identifiable PHI on tracked repository paths (even in `audit_warn` mode).
  - `GitHubBacklogSyncEngine` MUST run `PIICIPHIScanner` before exporting backlog items to `.github/projects/paf-master-backlog.json` or GitHub Issues.
- **`REQ-COMP-003` (12-Pillar SDD Testing & Verification Matrix Engine)**:
  - `SDDTestingAssuranceMatrix.evaluate_12_pillar_assurance_matrix()` MUST evaluate all 12 testing & quality pillars (`TEST-01` Unit .. `TEST-12` Legal/SBOM), mapping each pillar to its SDD lifecycle stages, verification command/module, live status, and overall `assurance_score_pct`.
- **`REQ-COMP-004` (GitHub CI, SARIF v2.1.0 & Templates Integration)**:
  - `GitHubSDDCapabilitiesManager.export_sdd_cpg_security_sarif()` MUST include SARIF rules `PAF-PRIV-005` (`PII`), `PAF-PCI-006` (`PCI`), `PAF-PHI-007` (`PHI`), and `PAF-TEST-008` (`12-Pillar Test Matrix`).
  - `run_online_ci_sdd_gate()` (`--ci-check`), `specs/CONSTITUTION.md`, `.agents/rules/sdd-constitution.md`, `.github/PULL_REQUEST_TEMPLATE.md`, and `.github/ISSUE_TEMPLATE/sdd_spec_feature.yml` MUST enforce PII/PCI/PHI zero-leak and the 12-Pillar SDD Test Matrix.
- **`REQ-COMP-005` (REST APIs, Pure-SVG Polar-Obsidian Visualizer & Mahadev Voice)**:
  - Expose `GET /api/sdd/compliance_matrix` and `POST /api/sdd/privacy_scan`, enrich `GET /api/sdd/visualize`, render Pure-SVG 12-Pillar Testing Pyramid & PII/PCI/PHI Zero-Leak Shield in `fleet/web/static/js/sdd.js` (`0` raw hex drift, `0.0%` hidden-tab CPU), and support Mahadev Voice (`sdd:compliance_matrix`, `0` tokens).

### 3. High-Level & Low-Level Design (HLD & LLD)
- **New Module**: `fleet/sdd/compliance_and_testing.py` (`PIICIPHIScanner`, `SDDTestingAssuranceMatrix`, `SDDPrivacyViolationError`).
- **Updated Modules**: `fleet/sdd/spec_engine.py`, `fleet/sdd/hook_runner.py`, `fleet/sdd/github_backlog_sync.py`, `fleet/sdd/github_capabilities.py`, `fleet/sdd/github_devops_gate.py`, `fleet/api/sdd_api.py`, `fleet/core/omnibar_dispatcher.py`, `fleet/web/static/js/sdd.js`, `fleet/tools/integration_coverage.py`, `specs/CONSTITUTION.md`, `.agents/rules/sdd-constitution.md`, `.github/PULL_REQUEST_TEMPLATE.md`, `.github/ISSUE_TEMPLATE/sdd_spec_feature.yml`.
