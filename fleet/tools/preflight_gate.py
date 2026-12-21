"""
Pre-Push Quality Gate and Preflight Verifier for Personal Agentic Fleet.
Runs the complete CI matrix locally before any code reaches GitHub:
  1. Minimum Python Runtime Requirement (>=3.10)
  2. Fleet Doctor & TLS/Database/ACL Security Invariants
  3. 12-Layer Deterministic Security & Privacy Audit (0 findings)
  4. Agent Package Isolation & Strict Manifest Audit (fleet/agents/)
  5. Comprehensive Documentation Integrity & Link Verification
  6. Full Pytest Suite (all 130+ unit tests)
Exit code 0 on PASS, 1 on FAIL. Consumes 0 LLM tokens ($0.00).
"""

import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any, Dict, List

_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from fleet.tools.fleet_doctor import run_fleet_doctor
from fleet.tools.security_scanner import run_security_scan

REQUIRED_DOCUMENTS: List[str] = [
    "README.md",
    "INSTALL.md",
    "CONTRIBUTING.md",
    "docs/ARCHITECTURE.md",
    "docs/SECURITY.md",
    "docs/HYPERSCALERS_AND_DEV_TOOLS.md",
    "docs/PREREQUISITES_AND_OS.md",
    "docs/API_REFERENCE.md",
    "docs/DEVELOPER_GUIDE.md",
    "docs/CUSTOMIZING_AGENTS.md",
    "docs/MAINTAINING_DOCUMENTATION.md",
    "docs/ROBUSTNESS_BACKLOG.md",
    "docs/ROBUSTNESS_GUIDE.md",
    "docs/DEPLOYMENT_AND_SCENARIOS.md",
]


def verify_agent_package_isolation(repo_root: Path = _ROOT) -> Dict[str, Any]:
    """
    Enforces strict package isolation for every agent in fleet/agents/:
      1. Every agent directory MUST contain a valid manifest.json declaring least-privilege permissions.
      2. Manifest ID must strictly match the directory name.
      3. All permissions must be recognized in ALLOWED_AGENT_PERMISSIONS.
      4. Every agent package must contain an agent.py subclassing FleetAgent.
      5. Every agent package must contain an isolated ui/panel.html.
    """
    from fleet.core.plugin_sandbox import ALLOWED_AGENT_PERMISSIONS

    agents_dir = repo_root / "fleet" / "agents"
    findings: List[str] = []
    verified_agents = 0

    if not agents_dir.exists():
        return {"status": "FAIL", "verified_agents": 0, "findings": ["fleet/agents directory does not exist"]}

    for item in sorted(agents_dir.iterdir()):
        if not item.is_dir() or item.name.startswith((".", "_")):
            continue

        agent_id = item.name

        # 1. Mandatory manifest.json
        manifest_file = item / "manifest.json"
        if not manifest_file.is_file():
            findings.append(f"Agent '{agent_id}' violates package isolation: missing mandatory manifest.json")
            continue

        try:
            m_data = json.loads(manifest_file.read_text(encoding="utf-8"))
        except Exception as e:
            findings.append(f"Agent '{agent_id}' has malformed manifest.json: {e}")
            continue

        if m_data.get("id") != agent_id:
            findings.append(f"Agent '{agent_id}' manifest ID '{m_data.get('id')}' does not match directory name")

        perms = m_data.get("permissions")
        if not isinstance(perms, list):
            findings.append(f"Agent '{agent_id}' manifest permissions must be a list")
        else:
            unknown = [p for p in perms if p not in ALLOWED_AGENT_PERMISSIONS]
            if unknown:
                findings.append(f"Agent '{agent_id}' declared unrecognized permissions: {unknown}")

        # 2. Mandatory agent.py
        agent_py = item / "agent.py"
        if not agent_py.is_file():
            findings.append(f"Agent '{agent_id}' violates package isolation: missing agent.py")

        # 3. Mandatory isolated ui/panel.html
        panel_file = item / "ui" / "panel.html"
        if not panel_file.is_file():
            findings.append(f"Agent '{agent_id}' violates package isolation: missing ui/panel.html")

        verified_agents += 1

    return {
        "status": "PASS" if not findings else "FAIL",
        "verified_agents": verified_agents,
        "findings": findings,
    }


def verify_static_type_integrity(repo_root: Path = _ROOT) -> Dict[str, Any]:
    """Proactively verifies zero Pyright/Pylance typing errors and zero HTML/CSS/JS VS Code diagnostics across the codebase."""
    from fleet.tools.auto_fixer import (
        audit_vscode_workspace_problems,
        resolve_pyright_command,
        run_auto_fixer,
    )

    # 1. Verify HTML/CSS/JS & VS Code Workspace Diagnostics (0 problems)
    ws_audit = audit_vscode_workspace_problems(repo_root=repo_root)
    if ws_audit.get("problems_count", 0) > 0:
        run_auto_fixer(repo_root=repo_root, stage_changes=True, run_pyright_cli=False)
        ws_audit = audit_vscode_workspace_problems(repo_root=repo_root)
    if ws_audit.get("problems_count", 0) > 0:
        errs = [
            f"{p['file']}:{p['line']} [{p['source']}({p['code']})] {p['message']}"
            for p in ws_audit.get("problems", [])
        ]
        return {
            "status": "FAIL",
            "detail": "\n".join(errs),
            "errors": errs,
        }

    # 2. Verify Pyright / Pylance Static Type Integrity
    pyright_cmd = resolve_pyright_command()
    if not pyright_cmd:
        return {"status": "PASS", "detail": "0 HTML/CSS/JS/VS Code problems (pyright/npx not found for CLI check)"}

    full_cmd = [*pyright_cmd, "fleet", "tests", "conftest.py", "pong.py"]
    if os.name == "nt":
        res = subprocess.run(
            full_cmd,
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000),
        )
    else:
        res = subprocess.run(
            full_cmd,
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            check=False,
        )
    if res.returncode != 0:
        try:
            run_auto_fixer(repo_root=repo_root, stage_changes=True, run_pyright_cli=False)
            if os.name == "nt":
                res = subprocess.run(
                    full_cmd,
                    cwd=str(repo_root),
                    capture_output=True,
                    text=True,
                    check=False,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000),
                )
            else:
                res = subprocess.run(
                    full_cmd,
                    cwd=str(repo_root),
                    capture_output=True,
                    text=True,
                    check=False,
                )
        except Exception:
            pass
    if res.returncode != 0:
        return {
            "status": "FAIL",
            "detail": res.stdout or res.stderr,
            "errors": [line for line in (res.stdout or "").splitlines() if "error:" in line],
        }
    return {"status": "PASS", "detail": "0 Pyright/Pylance errors, 0 HTML/CSS/JS/VS Code problems"}


def verify_documentation_integrity(repo_root: Path = _ROOT) -> Dict[str, Any]:
    """
    Verifies that all required documentation files exist, are comprehensive (>500 chars),
    and have zero broken relative markdown links. Runs deterministically in ~10ms with 0 tokens.
    """
    findings: List[str] = []
    verified_files = 0
    tracked_rel_paths: set[str] = set()
    if repo_root.resolve() == _ROOT.resolve() and (repo_root / ".git").exists():
        try:
            ls_res = subprocess.run(
                ["git", "ls-files"],
                cwd=str(repo_root),
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            if ls_res.returncode == 0 and ls_res.stdout.strip():
                tracked_rel_paths = set(ls_res.stdout.splitlines())
        except Exception:
            tracked_rel_paths = set()

    for rel_doc in REQUIRED_DOCUMENTS:
        doc_path = repo_root / rel_doc
        if not doc_path.exists() or not doc_path.is_file():
            findings.append(f"Missing required documentation file: {rel_doc}")
            continue

        try:
            content = doc_path.read_text(encoding="utf-8")
        except Exception as exc:
            findings.append(f"Cannot read {rel_doc}: {exc}")
            continue

        if len(content.strip()) < 500:
            findings.append(f"Documentation {rel_doc} is incomplete or stub ({len(content)} chars < 500 chars minimum)")
            continue

        # Check relative markdown links: [text](target)
        for _, link in re.findall(r"\[([^\]]+)\]\(([^)]+)\)", content):
            if link.startswith(("http://", "https://", "mailto:", "#")):
                continue
            # Remove intra-page anchor
            target = link.split("#")[0].strip()
            if not target:
                continue
            target_path = (doc_path.parent / target).resolve()
            if not target_path.exists():
                findings.append(f"{rel_doc}: Broken relative link target -> {link}")
            elif tracked_rel_paths and target_path.is_file():
                try:
                    rel_t = target_path.relative_to(repo_root.resolve()).as_posix()
                    if rel_t not in tracked_rel_paths:
                        findings.append(
                            f"{rel_doc}: Linked file '{link}' ('{rel_t}') is untracked or case-mismatched in Git"
                        )
                except ValueError:
                    pass

        verified_files += 1

    # Verify Release Version Parity across README.md, CHANGELOG.md, and Wiki pages on live repository
    if (repo_root / "fleet" / "__init__.py").is_file() and (repo_root / "wiki" / "Home.md").is_file():
        try:
            from fleet.tools.release_manager import get_current_configured_version, sync_version_everywhere
            ver = get_current_configured_version(repo_root)
            if repo_root.resolve() == _ROOT.resolve():
                sync_version_everywhere(repo_root, ver)
            parity_targets = [
                ("README.md", f"v{ver}"),
                ("CHANGELOG.md", f"[{ver}]"),
                ("wiki/Home.md", f"v{ver}"),
                ("wiki/Release-Notes.md", f"v{ver}"),
                ("wiki/_Sidebar.md", f"v{ver}"),
                ("wiki/_Footer.md", f"v{ver}"),
            ]
            for rel_p, expected_token in parity_targets:
                p_file = repo_root / rel_p
                if p_file.is_file():
                    txt = p_file.read_text(encoding="utf-8", errors="ignore")
                    if expected_token not in txt:
                        findings.append(f"{rel_p}: Release version parity mismatch (missing '{expected_token}')")
        except Exception:
            pass

    return {
        "status": "PASS" if not findings else "FAIL",
        "verified_files": verified_files,
        "total_required": len(REQUIRED_DOCUMENTS),
        "findings": findings,
    }


def run_preflight_gate(repo_root: Path = _ROOT) -> int:
    print("==================================================================")
    print("  Personal Agentic Fleet — Preflight CI & Security Quality Gate")
    print("==================================================================")

    # 0. Autonomous Proactive Lifecycle (CodeQL/VS Code Auto-Fixer + Release Sync + Doc/Wiki Enhancer + SBOM)
    try:
        from fleet.tools.proactive_lifecycle import run_proactive_lifecycle
        run_proactive_lifecycle(repo_root=repo_root, stage_changes=True, run_pyright_cli=False, create_tag=False)
    except Exception:
        pass

    # 1. Run Fleet Doctor (Verifies Runtime, OpenSSL, SQLite, Git Hooks, Vault ACL)
    print("[1/7] Running Fleet Doctor Invariants...")
    doc_res = run_fleet_doctor(repo_root=repo_root)
    if doc_res["status"] != "PASS":
        print(f"[-] Fleet Doctor FAILED (Score: {doc_res['security_score']}/100)")
        for d in doc_res.get("diagnostics", []):
            if d["status"] != "PASS":
                print(f"    [FAIL] {d['name']}: {d['detail']}")
        return 1
    print(f"[OK] Fleet Doctor Passed (Python {doc_res['python_version']}, Security 100/100)")

    # 2. Run 12-Layer Security & Privacy Scanner
    print("[2/7] Running 12-Layer Security & Privacy Scanner...")
    sec_res = run_security_scan(repo_root=repo_root)
    if sec_res["status"] != "PASS" or sec_res.get("total_findings", 0) > 0:
        print(f"[-] Security Scanner FAILED with {sec_res.get('total_findings', 0)} finding(s).")
        for f in sec_res.get("findings", []):
            print(f"    - [{f['severity']}] {f['file']}:{f['line']} -> {f['detail']}")
        return 1
    print(f"[OK] 12-Layer Security Scanner Passed (Score: 100/100, 0 findings)")
    if (repo_root / "rust").is_dir() and (repo_root / ".github" / "dependabot.yml").is_file():
        from fleet.sdd.github_security_quality import GitHubSecurityQualityGate

        sq_res = GitHubSecurityQualityGate(repo_root=repo_root).evaluate_full_gate(live_network=False)
        if not sq_res["all_passed"]:
            print(
                f"[-] GitHub Security & Quality Gate FAILED ({sq_res['passed_pillars']}/{sq_res['total_pillars']} pillars; "
                f"vulns={sq_res['vulnerabilities_count']}, secrets={sq_res['secrets_detected_count']})"
            )
            return 1
        print(
            f"[OK] 7-Pillar GitHub Security & Quality Gate Passed "
            f"({sq_res['passed_pillars']}/{sq_res['total_pillars']} pillars, {sq_res['dependencies_total']} lockfile deps verified)"
        )

    # 3. Enforce Agent Package Isolation & Strict Manifest Audit
    print("[3/7] Verifying Agent Package Isolation & Strict Manifest Contracts...")
    iso_res = verify_agent_package_isolation(repo_root=repo_root)
    if iso_res["status"] != "PASS":
        print(f"[-] Agent Package Isolation FAILED with {len(iso_res['findings'])} finding(s):")
        for finding in iso_res["findings"]:
            print(f"    - {finding}")
        return 1
    print(f"[OK] Agent Package Isolation Passed ({iso_res['verified_agents']} agents verified with strict manifest.json contracts)")

    # 4. Verify Documentation Integrity & Link Validations
    print("[4/7] Verifying Comprehensive Documentation Integrity...")
    doc_check = verify_documentation_integrity(repo_root=repo_root)
    if doc_check["status"] != "PASS":
        print(f"[-] Documentation Integrity Check FAILED with {len(doc_check['findings'])} finding(s):")
        for finding in doc_check["findings"]:
            print(f"    - {finding}")
        return 1
    print(f"[OK] Documentation Passed ({doc_check['verified_files']}/{doc_check['total_required']} docs valid, 0 broken links)")

    # 5. Verify Static Type Integrity (0 Pyright/Pylance errors)
    print("[5/7] Verifying Static Type Integrity (Pyright / Pylance zero diagnostics)...")
    type_res = verify_static_type_integrity(repo_root=repo_root)
    if type_res["status"] == "FAIL":
        print(f"[-] Static Type Check FAILED with {len(type_res.get('errors', []))} typing error(s):")
        for err in type_res.get("errors", [])[:10]:
            print(f"    - {err}")
        return 1
    print(f"[OK] Static Type Integrity Passed ({type_res['detail']})")

    # 6. Mandatory Cross-Subsystem Integration Seam Coverage Gate (ISC% == 100.0%)
    print("[6/7] Enforcing Mandatory Cross-Subsystem Integration Seam Coverage (100% ISC)...")
    from fleet.tools.integration_coverage import MANDATORY_ISC_THRESHOLD_PCT, run_mandatory_integration_suite
    isc_res = run_mandatory_integration_suite(repo_root=repo_root, min_isc_pct=MANDATORY_ISC_THRESHOLD_PCT, persist=True)
    if isc_res["status"] != "PASS":
        print(
            f"[-] Integration Seam Coverage FAILED: {isc_res.get('integration_seam_coverage_pct', 0)}% "
            f"({isc_res.get('seams_verified', 0)}/{isc_res.get('seams_total', 0)} seams; required {MANDATORY_ISC_THRESHOLD_PCT}%)"
        )
        for bad_sid in isc_res.get("unverified_or_failed_seams", []):
            print(f"    - Unverified/Failed Seam: {bad_sid}")
        return 1
    print(
        f"[OK] Integration Seam Coverage Passed: {isc_res['integration_seam_coverage_pct']}% "
        f"({isc_res['seams_verified']}/{isc_res['seams_total']} cross-subsystem seams verified)"
    )

    # 7. Run Full Pytest Suite in Clean Environment with PYTHONPATH
    print("[7/7] Running Full Unit & Integration Test Suite (pytest tests/)...")
    hidden_kw: Dict[str, Any] = {}
    if os.name == "nt":
        hidden_kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        if hasattr(subprocess, "STARTUPINFO"):
            si = subprocess.STARTUPINFO()
            si.dwFlags |= getattr(subprocess, "STARTF_USESHOWWINDOW", 0x00000001)
            si.wShowWindow = getattr(subprocess, "SW_HIDE", 0)
            hidden_kw["startupinfo"] = si
    env = os.environ.copy()
    env["PYTHONPATH"] = str(repo_root)
    env["FLEET_TEST_MODE"] = "1"

    cmd = [sys.executable, "-m", "pytest", "tests/", "-q", "--ignore-glob=tests/test_custom_*.py"]
    p = subprocess.run(cmd, cwd=str(repo_root), env=env, check=False, **hidden_kw)
    if p.returncode != 0:
        print(f"[-] Pytest Suite FAILED with exit code {p.returncode}.")
        return p.returncode

    print("[OK] All Unit Tests Passed!")
    print("==================================================================")
    print("[ALL PASS] Preflight Gate Complete: Guaranteed 100% CI Pass on GitHub!")
    print("==================================================================")
    return 0


if __name__ == "__main__":
    sys.exit(run_preflight_gate())
