# Stage 3 — High-Level Design (`SDD-GH-SECQUALITY-014`)

## Mandatory Stage-Creation Deep Research (`OCT-4` • 4 Rounds)
- **Round 1 (Architectural Container & Trade-Off Matrix)**: Selected an in-process zero-daemon Python + Rust + OSV.dev architecture (`GitHubSecurityQualityGate`) over external `cargo-audit` / `pip-audit` CLI binaries to avoid `~350 MB` RustSec advisory git-clone disk overhead and subprocess spawn latency on the 2-core Intel Core i3-4005U.
- **Round 2 (CPG Coupling, Caching & Concurrency Topology)**: Evaluated CPG blast radius across `autonomous_pipeline.py`, `github_devops_gate.py`, `sdd_api.py`, `preflight_gate.py`, and `sbom_generator.py`; isolated `github_security_quality.py` as a leaf-level governance service with `60s` `mtime`-invalidated caching (`0` circular imports).
- **Round 3 (STRIDE Security & PII/PCI/PHI Trust Boundaries)**: Outbound OSV.dev `querybatch` payloads transmit **only** public open-source `(ecosystem, package_name, version)` tuples (`0` source code, `0` file paths, `0` user/PII/PCI/PHI telemetry, verified by `PIICIPHIScanner`).
- **Round 4 (Fail-Closed Consolidated Commit Semantics)**: Designed dual-layer fail-closed enforcement: offline minimum-safe-version floor + secret/malware/CodeQL/quality checks always run locally (`< 120 ms`), augmented by live `api.osv.dev` + GitHub REST checks during pre-push, batch Go-Live, and online GitHub Actions CI.

## Container Architecture & Bidirectional LLR Allocation
- `HLD-GHSQ-LOCKFILE-OSV` (`Multi-Ecosystem Lockfile Parser & OSV/Dependabot Oracle`) <- Allocates `LLR-GHSQ-001A`, `LLR-GHSQ-001B` (`REQ-GHSQ-001`).
- `HLD-GHSQ-REMEDIATOR` (`Automated Manifest Remediator & PyO3 0.30 Native FFI Kernel`) <- Allocates `LLR-GHSQ-002A`, `LLR-GHSQ-002B` (`REQ-GHSQ-002`).
- `HLD-GHSQ-MALWARE-DEPENDABOT` (`Dependabot Ecosystem Parity & Malware/OSI Supply-Chain Guard`) <- Allocates `LLR-GHSQ-003A`, `LLR-GHSQ-003B` (`REQ-GHSQ-003`).
- `HLD-GHSQ-CODEQL-SECRET-POLICY` (`CodeQL Security-and-Quality, Secret Push-Protection & SECURITY.md Auditor`) <- Allocates `LLR-GHSQ-004A`, `LLR-GHSQ-005A`, `LLR-GHSQ-005B` (`REQ-GHSQ-004`, `REQ-GHSQ-005`).
- `HLD-GHSQ-QUALITY-SBOM` (`Code Quality Maintainability & Multi-Ecosystem CycloneDX v1.5 SBOM Engine`) <- Allocates `LLR-GHSQ-006A`, `LLR-GHSQ-006B` (`REQ-GHSQ-006`).
- `HLD-GHSQ-BATCH-GATE` (`Consolidated Batch Commit, Pre-Push & GitHub Actions CI Hard Gate`) <- Allocates `LLR-GHSQ-007A` (`REQ-GHSQ-007`).
- `HLD-GHSQ-API-UI-VOICE` (`Polar-Obsidian SDD Cockpit Card, REST Endpoints & Mahadev Voice Bridge`) <- Allocates `LLR-GHSQ-008A`, `LLR-GHSQ-008B` (`REQ-GHSQ-008`).

```mermaid
flowchart LR
  LF["Cargo.lock + pyproject.toml + workflows"] --> OSV["HLD-GHSQ-LOCKFILE-OSV"]
  OSV --> REM["HLD-GHSQ-REMEDIATOR"]
  LF --> MAL["HLD-GHSQ-MALWARE-DEPENDABOT"]
  LF --> SBOM["HLD-GHSQ-QUALITY-SBOM"]
  CQL["codeql.yml + SECURITY.md + Git Diff"] --> SEC["HLD-GHSQ-CODEQL-SECRET-POLICY"]
  OSV & REM & MAL & SBOM & SEC --> GATE["HLD-GHSQ-BATCH-GATE"]
  GATE --> UI["HLD-GHSQ-API-UI-VOICE"]
```

## Gate 2 (`HLD <-> LLR`) Bidirectional Verification Deep Research
- **Forward Research (`LLR -> HLD`)**: All `14/14` `LLR-GHSQ-*` items (`LLR-GHSQ-001A` .. `LLR-GHSQ-008B`) map cleanly to the `7` `HLD-GHSQ-*` containers (`0` unallocated LLRs).
- **Reverse Research (`HLD -> LLR`)**: All `7/7` `HLD-GHSQ-*` containers carry explicit `LLR-GHSQ-*` / `REQ-GHSQ-*` justifications (`0` rogue daemons, `0` unapproved background threads or cloud databases).
