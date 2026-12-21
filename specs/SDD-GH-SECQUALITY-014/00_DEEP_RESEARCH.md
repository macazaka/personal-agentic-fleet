# Stage 0 — Deep Research (`SDD-GH-SECQUALITY-014`)

## Objective Complexity Scoring (`SCI = 0.84` • Tier `OCT-4` Critical)
- **Spanned Subsystems (6)**: `rust_ffi`, `sdd_governance`, `devops_tooling`, `rest_api`, `core_engine`, `web_ui`.
- **Mandatory Research Depth**: `4` Deep Research rounds across Supply-Chain Vulnerability Oracles, PyO3 FFI Memory/Thread Safety Advisories, GitHub Security & Quality Platform Taxonomy, and Consolidated SDD Commit Enforcement.

## Round 1 — Root-Cause Forensics on Missed GitHub Dependabot Alerts During Consolidated Commit
1. **SSH-Only Local Git Authentication Blindspot**:
   - Local pushes use SSH Ed25519 transport (`github.com:macazaka/personal-agentic-fleet.git`) without a `GITHUB_TOKEN` PAT having `security_events` / `dependabot_alerts` scope.
   - Unauthenticated `GET /repos/{owner}/{repo}/dependabot/alerts` returns `401/403`, causing `SDDGitHubDevOpsGate` to default `vulnerabilities = []` and yield a false-green `P4_ONLINE_ISSUES`.
2. **Multi-Ecosystem Lockfile Blindspot**:
   - `.github/dependabot.yml` monitored `github-actions` and `pip`, omitting `cargo` (`/rust/paf_sdd_core`).
   - `fleet/tools/sbom_generator.py` hashed Python files and agent manifests without recording `pkg:cargo/<crate>@<ver>` from `rust/paf_sdd_core/Cargo.lock` or `pkg:pypi/<pkg>@<ver>` from `pyproject.toml`.
3. **Git Push Remote Banner Blindspot**:
   - GitHub's `git-receive-pack` stderr explicitly emitted `remote: GitHub found 2 vulnerabilities on macazaka/personal-agentic-fleet's default branch (1 high, 1 moderate)`, which was not parsed into SDD remediation triggers.

## Round 2 — Zero-Auth Multi-Ecosystem Supply-Chain Oracle (`api.osv.dev/v1/querybatch`) & Offline Floor
1. **Google OSV.dev Batch API (`Apache-2.0` Open Schema)**:
   - Accepts up to 1,000 `(ecosystem, name, version)` tuples per single HTTP POST (`crates.io`, `PyPI`, `npm`, `GitHub Actions`), returning authoritative `GHSA-*`, `RUSTSEC-*`, `PYSEC-*`, `CVE-*`, and `MAL-*` (Malware) advisories in `< 400 ms` with **zero GitHub PAT required and $0.00 cost**.
2. **Live Verification on `rust/paf_sdd_core/Cargo.lock` (36 Crates)**:
   - `pyo3@0.24.2` matched the exact 2 GitHub Dependabot alerts:
     - **Alert #1 (`High`)**: `GHSA-36hh-v3qg-5jq4` / `RUSTSEC-2026-0176` — Out-of-bounds read in `nth` / `nth_back` for `PyList` and `PyTuple` iterators (Fixed in `pyo3 >= 0.29.0`).
     - **Alert #2 (`Moderate`)**: `GHSA-chgr-c6px-7xpp` / `RUSTSEC-2026-0177` — Missing `Sync` bound on `PyCFunction::new_closure` closures (Fixed in `pyo3 >= 0.29.0`).
3. **Deterministic Offline Minimum-Safe Floor**:
   - When completely air-gapped/offline (`FLEET_TEST_MODE=1` or disconnected laptop), a curated floor ledger enforces minimum patched versions across known high-impact advisories (`pyo3 >= 0.29.0`, `cryptography >= 44.0.1`, `urllib3 >= 2.5.0`, `requests >= 2.32.4`, `starlette >= 0.47.2`, `jinja2 >= 3.1.6`) so offline unit tests and offline pre-commit checks remain deterministic and fast (`< 25 ms`).

## Round 3 — PyO3 `0.24 -> 0.30.1` Upgrade & Zero-MSVC-Bloat Windows GNU `abi3-py310` FFI
1. **API Migration (`Python::allow_threads` -> `Python::detach`)**:
   - PyO3 `0.26+` renamed `Python::allow_threads` to `Python::detach` for clearer GIL/free-threaded Python 3.13/3.14 semantics while preserving `abi3-py310` stable ABI compatibility on Python 3.10–3.14.
2. **Toolchain Verification**:
   - Local `stable-x86_64-pc-windows-gnu` + `maturin 1.16.0` compiles `paf_sdd_core` (`0.30.1`) into a native `.pyd` wheel with `lto = "thin"`, `strip = true`, and `#![deny(unsafe_op_in_unsafe_fn)]` without 5.5 GB MSVC build-tools bloat.

## Round 4 — Complete Mapping of GitHub's "Security and quality" Tab into SDD Consolidated Commits
GitHub's **Security and quality** tab comprises 7 distinct engineering & security surfaces, all of which SDD must verify before/during consolidated commits:
1. **Dependabot -> Vulnerabilities**: Multi-ecosystem lockfile/manifest scan (`Cargo.lock`, `pyproject.toml`, `requirements*.txt`, `package*.json`, `.github/workflows/*.yml`) + auto-remediation planner.
2. **Dependabot -> Malware**: OSV `MAL-*` malicious-package check + `.github/dependabot.yml` 100% detected-ecosystem coverage (`github-actions`, `pip`, `cargo`) + permissive OSI license check.
3. **Code scanning**: CodeQL `queries: security-and-quality` in `.github/workflows/codeql.yml` + online `/code-scanning/alerts` + 12-Layer SAST (`100/100`) + Rust unsafe-op denial.
4. **Secret scanning**: Online `/secret-scanning/alerts` + local Push-Protection credential/PEM scanner across tracked files, staged git diffs, and `specs/`.
5. **Reporting -> Security policy & Advisories**: Root `SECURITY.md` + `docs/SECURITY.md` completeness & `/security-advisories` check.
6. **Code Quality & Supply-Chain SBOM**: `0` Pyright/HTML/CSS/JS/Polar-Obsidian token drift, `0` Rust clippy/check warnings, CPG/GNN `mean_risk < 0.35`, and CycloneDX v1.5 SBOM with `pkg:cargo/` and `pkg:pypi/` Package URLs (`purl`).
7. **Consolidated Commit Hard Gate**: Enforced in `AutonomousSDDPipeline` (`batch_signoff_verified_specs` & `execute_batch_post_signoff_github_golive`), `SDDGitHubDevOpsGate`, `preflight_gate.py`, and online `ci.yml` / `security.yml`.
