# Stage 4 — Low-Level Design (`SDD-GH-SECQUALITY-014` — Design Freeze)

## Mandatory Stage-Creation Deep Research (`OCT-4` • 4 Rounds)
- **Round 1 (`O(N)` Algorithmic & Zero-ReDoS Data Structures)**: Lockfile extraction uses stdlib `tomllib` for `Cargo.lock` and `pyproject.toml`, plus bounded line-oriented scanning (no nested backtracking regexes) for `.github/workflows/*.yml` and staged git diffs (`O(N)` linear scan).
- **Round 2 (CodeQL SAST Taint-Avoidance & Lock-Ordering Proof)**: All repository file reads resolve strictly beneath `self.repo_root` via fixed relative paths or `rglob` directory enumeration (`0` user-supplied path concatenation, eliminating CWE-022); outbound `urllib.request` targets constant HTTPS origin `https://api.osv.dev/v1/querybatch` and `https://api.github.com` (`0` CWE-918 SSRF taint).
- **Round 3 (PyO3 `0.30.1` `abi3-py310` ABI & GIL Detach Safety)**: Updating `py.allow_threads(move || ...)` to `py.detach(move || ...)` in `rust/paf_sdd_core/src/lib.rs` preserves identical `Send` closure bounds, zero `unsafe` blocks, and binary `cp310-abi3-win_amd64` wheel compatibility on Python 3.10–3.14.
- **Round 4 (Cross-OS Windows/Linux POSIX Contract Parity)**: All paths normalized with `.as_posix()`, UTF-8 `newline="\n"` writes, and pure-Python `tomllib` (`Python >= 3.11`, with regex fallback for Python `3.10` CI matrix!).

## Concrete Module, Signature & File Realization (`19/19` Planned Files)

1. **`HLD-GHSQ-REMEDIATOR` — Native Rust PyO3 `0.30.1` Upgrade**:
   - `rust/paf_sdd_core/Cargo.toml`: Bump `pyo3` to `{ version = "0.30", features = ["extension-module", "abi3-py310"] }`.
   - `rust/paf_sdd_core/Cargo.lock`: Regenerate lockfile resolving `pyo3@0.30.1` (`fixes GHSA-36hh-v3qg-5jq4` & `GHSA-chgr-c6px-7xpp`).
   - `rust/paf_sdd_core/src/lib.rs`: Migrate 4 `py.allow_threads(move || ...)` sites to `py.detach(move || ...)`.

2. **`HLD-GHSQ-LOCKFILE-OSV`, `HLD-GHSQ-MALWARE-DEPENDABOT`, `HLD-GHSQ-CODEQL-SECRET-POLICY`, `HLD-GHSQ-QUALITY-SBOM` — Core Gate Module (`fleet/sdd/github_security_quality.py`)**:
   - `class SDDSecurityQualityGateError(ValueError)`: Raised when consolidated commit or CI fails GitHub Security & Quality checks.
   - `class GitHubSecurityQualityGate`:
     - `def collect_repository_dependencies(self) -> List[Dict[str, Any]]`
     - `def parse_git_push_security_banners(stderr_text: str) -> Dict[str, Any]`
     - `def audit_dependabot_vulnerabilities(self, live_osv: bool = False, push_stderr: str = "") -> Dict[str, Any]`
     - `def build_remediation_plan(self, vulnerabilities: List[Dict[str, Any]]) -> List[Dict[str, Any]]`
     - `def auto_remediate_manifest_versions(self, remediation_plan: List[Dict[str, Any]], dry_run: bool = False) -> Dict[str, Any]`
     - `def audit_malware_and_dependabot_config(self, dependencies: List[Dict[str, Any]], advisories: List[Dict[str, Any]]) -> Dict[str, Any]`
     - `def audit_code_scanning_and_codeql(self, online_code_alerts: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]`
     - `def audit_secret_scanning_and_push_protection(self, extra_text: str = "") -> Dict[str, Any]`
     - `def audit_security_policy_and_advisories(self) -> Dict[str, Any]`
     - `def audit_code_quality_and_sbom(self) -> Dict[str, Any]`
     - `def evaluate_full_gate(self, live_network: bool = False, push_stderr: str = "") -> Dict[str, Any]`
     - `def enforce_before_consolidated_commit(self, live_network: bool = False) -> Dict[str, Any]`

3. **GitHub Platform & SBOM Config Realization**:
   - `.github/dependabot.yml`: Add `package-ecosystem: "cargo"` with `directory: "/rust/paf_sdd_core"`, weekly schedule.
   - `.github/workflows/codeql.yml`: Add `queries: security-and-quality` under `github/codeql-action/init@v4`.
   - `SECURITY.md`: Add Supported Versions table, Multi-Ecosystem Supply-Chain & SBOM policy, Secret Push-Protection, and 48-hour SLA.
   - `fleet/tools/sbom_generator.py`: Parse `rust/*/Cargo.lock` and `pyproject.toml` to append external dependency components with `purl` (`pkg:cargo/<name>@<ver>`, `pkg:pypi/<name>@<ver>`).

4. **`HLD-GHSQ-BATCH-GATE` — Consolidated Commit, Pre-Push & Online CI Wiring**:
   - `fleet/sdd/autonomous_pipeline.py`: Integrate `GitHubSecurityQualityGate` into `get_batch_queue_status()`, `build_live_pre_commit_dossier()`, `batch_signoff_verified_specs()`, and `execute_batch_post_signoff_github_golive()`.
   - `fleet/sdd/github_devops_gate.py`: Merge `GitHubSecurityQualityGate` findings into `sync_github_ci_and_online_issues()` (`vulnerabilities`, `code_scan_alerts`, `security_quality_gate`) and `run_online_ci_sdd_gate()`.
   - `fleet/sdd/github_capabilities.py`: Verify `.github/dependabot.yml` multi-ecosystem coverage + `codeql.yml` `security-and-quality` in `GH-CAP-05`.
   - `fleet/tools/preflight_gate.py`: Verify `GitHubSecurityQualityGate(repo_root=repo_root).evaluate_full_gate(live_network=False)["all_passed"]`.
   - `.github/workflows/security.yml` & `.github/workflows/ci.yml`: Execute `python -m fleet.sdd.github_security_quality --enforce --live-osv` in CI.

5. **`HLD-GHSQ-API-UI-VOICE` — API, Polar-Obsidian UI & Voice/Omnibar**:
   - `fleet/api/sdd_api.py`: Add `GET /api/sdd/github/security_quality` and `POST /api/sdd/github/security_quality/audit`, and embed `security_quality` inside `_get_cached_gh_visual()`.
   - `fleet/web/static/js/sdd.js`: Render `renderGitHubSecurityQualityHtml()` inside the GitHub DevSecOps studio & Batch Queue status badge (`100%` Polar-Obsidian CSS tokens).
   - `fleet/core/omnibar_dispatcher.py`: Add `$0.00` voice/omnibar handler `sdd:security_quality`.
   - `tests/test_sdd_github_security_quality.py` & `tests/test_mandatory_fleet_integrations.py`: Full TDD unit + anti-mock ISC seam coverage.

## Gate 3 (`LLD <-> HLD`) Bidirectional Verification Deep Research
- **Forward Research (`HLD -> LLD`)**: All `7/7` `HLD-GHSQ-*` containers (`HLD-GHSQ-LOCKFILE-OSV`, `HLD-GHSQ-REMEDIATOR`, `HLD-GHSQ-MALWARE-DEPENDABOT`, `HLD-GHSQ-CODEQL-SECRET-POLICY`, `HLD-GHSQ-QUALITY-SBOM`, `HLD-GHSQ-BATCH-GATE`, `HLD-GHSQ-API-UI-VOICE`) map to concrete classes, methods, endpoints, and workflow steps.
- **Reverse Research (`LLD -> HLD`)**: All `19/19` planned files in `manifest.json` are explicitly mapped above with `0` architectural layer-bypass violations (`fleet/web/` never touches `sqlite3`; Python 3.10–3.14 compatible).
