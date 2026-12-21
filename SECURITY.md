# Security Policy

## Supported Versions

Personal Agentic Fleet (`AFCC`) follows strict Spec-Driven Development (`SDD`) supply-chain governance across Python (`3.10–3.14`), Native Rust (`paf_sdd_core` via PyO3 `abi3-py310`), and GitHub Actions:

| Version | Supported | Security & Supply-Chain Controls |
| :--- | :--- | :--- |
| `2.27.x` (Latest) | Yes | 7-Pillar SDD GitHub Security & Quality Gate, Multi-Ecosystem Dependabot + OSV.dev (`pip`, `cargo`, `github-actions`), CodeQL `security-and-quality`, Secret Push-Protection & CycloneDX v1.5 SBOM |
| `< 2.27.0` | No | Upgrade to `>= 2.27.1` (`pyo3 >= 0.30.1` memory & thread-safety patch) |

## Automated Consolidated-Commit Security & Quality Enforcement

Every SDD consolidated GitHub commit and CI run enforces:
1. **Multi-Ecosystem Dependabot & OSV Supply-Chain Verification**: `0` open `CRITICAL`, `HIGH`, or `MODERATE` vulnerabilities or `MAL-*` malware advisories across `rust/paf_sdd_core/Cargo.lock`, `pyproject.toml`, and `.github/workflows/*.yml`.
2. **Code Scanning (`CodeQL security-and-quality` & 12-Layer SAST)**: `0` CodeQL SARIF alerts, `100/100` local 12-Layer Security score, and `#![deny(unsafe_op_in_unsafe_fn)]` across native Rust FFI crates.
3. **Secret Scanning & Zero-Cloud Data Sovereignty**: `0` leaked credentials, private keys, or regulated PII/PCI-DSS/HIPAA PHI data; AES-256-GCM / Windows DPAPI local vault isolation.
4. **Verifiable Provenance**: Signed Git commits & tags plus CycloneDX v1.5 SBOM (`fleet/data/sbom.cdx.json`) with SHA-256 hashes and `pkg:cargo/` + `pkg:pypi/` Package URLs (`purl`).

## Reporting Security Issues

We take the security and privacy of Personal Agentic Fleet very seriously.
Because Fleet handles personal workflows, machine diagnostics, and local task automation, we enforce strict local-first isolation and credential separation.

If you discover a potential security vulnerability, please do NOT create a public issue on GitHub. Instead, please report it privately:

1. Open a private security advisory on GitHub under **Security > Advisories > Report a vulnerability**.
2. Or contact the maintainer directly at the email listed on [@macazaka's GitHub profile](https://github.com/macazaka).

We will investigate and respond to vulnerability reports within 48 hours.
