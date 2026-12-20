# Stage 0 Deep Research Synthesis — `SDD-COMPLIANCE-006`
## Regulated Data Protection (PII / PCI-DSS v4.0 / HIPAA PHI) & 12-Pillar Testing Matrix Across SDD

### 1. Regulated Data Governance Across All SDD Stages
1. **PII (Personally Identifiable Information — GDPR / India DPDP Act 2023 / NIST SP 800-122)**:
   - National & Government Identifiers: US SSN (`AAA-GG-SSSS` excluding invalid `000`/`666`/`9xx` area numbers), India PAN (`[A-Z]{5}[0-9]{4}[A-Z]` with context), India Aadhaar (`12`-digit formatted with context), Passport/Driver's License with context, personal E.164/local phone numbers, non-RFC-2606 personal email addresses, and local `pii_blocklist.json` protected user/family identifiers.
2. **PCI-DSS v4.0 (Cardholder Data `CHD` & Sensitive Authentication Data `SAD`)**:
   - **CHD**: Primary Account Numbers (`PAN`, 13–19 digits across Visa `4*`, Mastercard `51-55/2221-2720`, Amex `34/37`, Discover/RuPay `60/65`) verified deterministically with the **Luhn mod-10 checksum** to eliminate false positives on timestamps and numeric IDs.
   - **SAD (PCI-DSS Req 3.3 — strictly prohibited from post-authorization storage even encrypted)**: Magnetic Stripe Track-1 (`%B...`) & Track-2 (`;...=...`), CVV/CVC/CVV2/CID paired with card context, and raw PIN/MPIN blocks.
3. **PHI (Protected Health Information — HIPAA Safe Harbor 18 Identifiers & Clinical Telemetry)**:
   - Medical Record Numbers (`MRN`), Health Plan Beneficiary IDs, and clinical biomarkers / prescriptions (`ICD-10`, `diagnosis`, `blood_glucose`, `HbA1c`, `SpO2`, `HRV`, `RHR`, `medication`) when paired with a patient/user identifier or exposed outside PAF's encrypted local SQLite/DPAPI boundary.
4. **SDD Stage Enforcement Points**:
   - **Stages 1–4 (`HLR/LLR/HLD/LLD`)**: Automatic `DataSensitivityClassification` (`PUBLIC`, `INTERNAL`, `PII_HANDLING`, `PCI_HANDLING`, `PHI_HANDLING`) + spec artifact zero-leak scan + mandatory security controls prescription.
   - **Stages 5–7 (`TDD_RED/CODING_GREEN/VERIFIED`)**: Synthetic-only test fixture hygiene + CPG Layer-5 taint/egress check + automated PII/PCI/PHI redaction & leak tests.
   - **Antigravity Hooks (`PreToolUse`)**: Real-time `< 3 ms` pre-write block preventing raw PII/PCI/PHI from being written into tracked workspace files (`fleet/`, `specs/`, `.github/`, `docs/`, `wiki/`).
   - **Stages 11–16 (GitHub Sync, Actions CI & SARIF v2.1.0)**: Outbound backlog/issue scan + OASIS SARIF rules `PAF-PRIV-005` (`PII`), `PAF-PCI-006` (`PCI`), `PAF-PHI-007` (`PHI`), and `PAF-TEST-008` (`12-Pillar Test Matrix`).

### 2. The 12-Pillar SDD Software Testing & Verification Matrix
Enterprise Spec-Driven Development requires a complete, measurable multi-tier verification pyramid beyond basic unit tests:
1. `TEST-01` **Unit Tests** (Isolated function/module logic, `@req` linked, `< 50 ms`, zero sockets)
2. `TEST-02` **Integration & Seam Tests** (`100.0%` Mandatory Integration Seam Coverage `ISC` across all API routers & agents, anti-mock profiled)
3. `TEST-03` **System & End-to-End (E2E) Workflow Tests** (Full HTTP/Voice -> Service -> SQLite -> UI contract journeys)
4. `TEST-04` **Security, SAST/CSP & Crypto Tamper Tests** (`100/100` 12-Layer Security Scanner, CWE checks, DPAPI HMAC tamper rejection)
5. `TEST-05` **PII / PCI-DSS / PHI Data Privacy & Redaction Tests** (Zero regulated data leakage across specs, code, tests, logs, DB & GitHub egress)
6. `TEST-06` **Property-Based & Adversarial Fuzz Tests** (`PropertyFuzzer` deterministic shrinking over boundary/Unicode/injection inputs)
7. `TEST-07` **Differential Mutation Tests** (`DifferentialMutationRunner` AST mutation kill-rate `>= 85%`)
8. `TEST-08` **API Contract, Protojson Hook & DB Schema Migration Tests** (Idempotent backwards-compatible SQLite migrations & strict schemas)
9. `TEST-09` **Performance, Latency & i3-4005U Resource Budget Tests** (`CPG/GNN < 25 ms`, `0.0%` hidden-tab CPU, `<= 25 MB` RAM, `$0.00 / 0` cloud tokens)
10. `TEST-10` **UX 5-State, WCAG Accessibility & Polar-Obsidian Token Tests** (`0` raw hex drift, `loading/empty/error/success/suspended`, ARIA & keyboard parity)
11. `TEST-11` **Resilience, Fault-Injection & Autonomous Self-Healing Tests** (Clean-CI missing optional packages, OAuth recovery, 4-pillar `ProactiveFleetGuardian`)
12. `TEST-12` **Legal, Permissive OSI SBOM & Weekly Click-Wrap Compliance Tests** (`CycloneDX` permissive OSI gate + 6-surface `DISCLAIMER.md` + `<= 7-day` click-wrap)
