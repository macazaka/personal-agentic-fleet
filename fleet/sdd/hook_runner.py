"""
Native Antigravity Lifecycle Hook Runner (`.agents/hooks.json`) with Strict `camelCase` Protojson Contract.
Supports `SessionStart`, `PreInvocation` (debounced on `invocationNum == 0`), `PreToolUse`, `PostToolUse`,
and `Stop` (guarded by `continuationActive`), operating in `audit_warn` -> `hard_gate` progression.
Traces to: `REQ-HOOK-001`, `REQ-HOOK-002`.
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
import sys
import time
from typing import Any, Dict, Optional

from fleet.config import BASE_DIR, DATA_DIR
from fleet.core.database import FleetDatabase
from fleet.sdd import req
from fleet.sdd.cpg_store import CPGStore
from fleet.sdd.gnn_engine import SDDGNNEngine
from fleet.sdd.native_bridge import scan_design_tokens_and_secrets

logger = logging.getLogger(__name__)
PROJECT_ROOT = BASE_DIR.parent
HOOK_POLICY_PATH = DATA_DIR / "sdd_hook_policy.json"

DESTRUCTIVE_CMD_PATTERNS: tuple[str, ...] = (
    "git push --force",
    "git push -f ",
    "git reset --hard",
    "rm -rf /",
    "Remove-Item -Recurse -Force C:\\",
    "sc.exe delete",
)

_STATIC_HOOK_REASONS: tuple[str, ...] = (
    "PAF SDD Safety Hook blocked destructive shell command.",
    "SDD Pre-Commit Sign-Off Guard: git commit, push, and release require PRE_COMMIT_SIGNOFF.",
    "SDD Security Gate blocked literal credential pattern in target file.",
    "SDD PII/PCI/PHI Governance Gate blocked regulated data pattern in tracked workspace path.",
    "SDD Gatekeeper: Modifying production fleet file requires an approved or frozen SDD spec.",
    "SDD Definition-of-Done Gate: Run required @req TDD tests & verification gates before stopping.",
)

_STATIC_HOOK_DECISIONS: tuple[str, ...] = ("allow", "deny", "continue")
_STATIC_SESSION_START_STDOUT = (
    '{"injectSteps": [{"systemMessage": {"systemMessage": '
    '"[PAF SDD Governance Active] Follow 10-Stage SDD (or Lite-SDD <=2 files/<=30 LOC), '
    'Polar-Obsidian design tokens, 0.0% idle CPU, and 100% Mandatory ISC."}}]}'
)


@req("REQ-HOOK-001")
def get_hook_policy() -> Dict[str, Any]:
    if HOOK_POLICY_PATH.is_file():
        try:
            data = json.loads(HOOK_POLICY_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("mode") in ("audit_warn", "hard_gate"):
                return data
        except Exception as exc:
            logger.debug("Hook policy read fallback: %s", exc)
    return {"mode": "audit_warn", "destructive_cmd_hard_block": True}


@req("REQ-HOOK-001")
def set_hook_policy(mode: str) -> Dict[str, Any]:
    if mode not in ("audit_warn", "hard_gate"):
        raise ValueError("Hook mode must be 'audit_warn' or 'hard_gate'")
    policy = {"mode": mode, "destructive_cmd_hard_block": True}
    HOOK_POLICY_PATH.parent.mkdir(parents=True, exist_ok=True)
    HOOK_POLICY_PATH.write_text(json.dumps(policy, indent=2) + "\n", encoding="utf-8")
    return policy


@req("REQ-HOOK-001", "REQ-BAT-002")
def evaluate_antigravity_hook(
    event: str,
    payload: Dict[str, Any],
    db: Optional[FleetDatabase] = None,
    mode_override: Optional[str] = None,
    has_approved_spec_override: Optional[bool] = None,
    has_unverified_dirty_code_override: Optional[bool] = None,
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    eff_db = db or FleetDatabase()
    policy = get_hook_policy()
    mode = mode_override or str(policy.get("mode") or "audit_warn")

    specs = eff_db.list_sdd_specs(limit=50)
    active_spec = specs[0] if specs else None
    active_spec_id = str(active_spec["spec_id"]) if active_spec else "NONE"
    active_stage = str(active_spec["stage"]) if active_spec else "NO_SPEC"

    if event == "SessionStart":
        msg = (
            f"[PAF SDD Governance Active • Mode: {mode}] "
            f"Active Spec: {active_spec_id} ({active_stage}). "
            "Follow 10-Stage SDD (or Lite-SDD <=2 files/<=30 LOC), Polar-Obsidian design tokens, "
            "0.0% idle CPU, and 100% Mandatory ISC."
        )
        eff_db.record_sdd_hook_audit(
            hook_event="SessionStart",
            hook_mode=mode,
            decision="inject_context",
            reason=msg,
            latency_ms=(time.perf_counter() - t0) * 1000.0,
            spec_id=active_spec_id,
        )
        return {"injectSteps": [{"systemMessage": {"systemMessage": msg}}]}

    if event == "PreInvocation":
        inv_num = int(payload.get("invocationNum", 0))
        if inv_num > 0:
            return {}
        art_dir = str(payload.get("artifactDirectoryPath") or "")
        conv_id = str(payload.get("conversationId") or "default")
        if art_dir:
            state_file = Path(art_dir) / "scratch" / ".sdd_hook_state.json"
            try:
                if state_file.is_file():
                    st = json.loads(state_file.read_text(encoding="utf-8"))
                    if st.get(conv_id) == f"{active_spec_id}:{active_stage}:{mode}":
                        return {}
                else:
                    st = {}
                state_file.parent.mkdir(parents=True, exist_ok=True)
                st[conv_id] = f"{active_spec_id}:{active_stage}:{mode}"
                state_file.write_text(json.dumps(st), encoding="utf-8")
            except Exception as exc:
                logger.debug("PreInvocation hook state skipped: %s", exc)
        return {}

    if event == "PreToolUse":
        _tc = payload.get("toolCall")
        tool_call: Dict[str, Any] = _tc if isinstance(_tc, dict) else {}
        tool_name = str(tool_call.get("name") or "")
        _args = tool_call.get("args")
        args: Dict[str, Any] = _args if isinstance(_args, dict) else {}

        if tool_name == "run_command":
            cmd_line = str(args.get("CommandLine") or "")
            for pat in DESTRUCTIVE_CMD_PATTERNS:
                if pat.lower() in cmd_line.lower():
                    reason = _STATIC_HOOK_REASONS[0]
                    eff_db.record_sdd_hook_audit(
                        hook_event="PreToolUse",
                        tool_name=tool_name,
                        target_path=cmd_line[:180],
                        hook_mode=mode,
                        decision="deny",
                        reason=reason,
                        latency_ms=(time.perf_counter() - t0) * 1000.0,
                        spec_id=active_spec_id,
                    )
                    return {"decision": "deny", "reason": reason}

            # Hard-gate `git commit`, `git push`, and `gh release` on User Pre-Commit Sign-Off across ALL queued specs
            # (Enforced in BOTH audit_warn and hard_gate modes so no agent ever commits/pushes unsigned upgrades!)
            low_cmd = cmd_line.lower()
            if "git commit" in low_cmd or "git push" in low_cmd or "gh release" in low_cmd:
                signed_off_stages = (
                    "PRE_COMMIT_SIGNOFF",
                    "GIT_COMMITTED",
                    "GITHUB_PUSHED",
                    "GITHUB_CI_GREEN",
                    "GITHUB_ISSUES_CLEAR",
                    "GO_LIVE",
                )
                signed_or_live = [s for s in specs if str(s.get("stage")) in signed_off_stages]
                unsigned_active = [s for s in specs if str(s.get("stage")) not in signed_off_stages]
                if not signed_or_live or len(unsigned_active) > 0:
                    reason = _STATIC_HOOK_REASONS[1]
                    eff_db.record_sdd_hook_audit(
                        hook_event="PreToolUse",
                        tool_name=tool_name,
                        target_path=cmd_line[:180],
                        hook_mode=mode,
                        decision="deny",
                        reason=reason,
                        latency_ms=(time.perf_counter() - t0) * 1000.0,
                        spec_id=active_spec_id,
                    )
                    return {"decision": "deny", "reason": reason}

            return {"decision": "allow"}

        if tool_name in ("write_file", "edit_file"):
            raw_path = str(args.get("Path") or "").replace("\\", "/")
            new_content = str(args.get("Content") or args.get("Replacement") or "")

            # Hard block literal credential patterns in both audit_warn and hard_gate modes
            lint_entries = scan_design_tokens_and_secrets(raw_path, new_content)
            has_cred_violation = any(entry[1] == "hardcoded_secret" for entry in lint_entries)
            if has_cred_violation:
                reason = _STATIC_HOOK_REASONS[2]
                eff_db.record_sdd_hook_audit(
                    hook_event="PreToolUse",
                    tool_name=tool_name,
                    target_path=raw_path,
                    hook_mode=mode,
                    decision="deny",
                    reason=reason,
                    latency_ms=(time.perf_counter() - t0) * 1000.0,
                    spec_id=active_spec_id,
                )
                return {"decision": "deny", "reason": reason}

            # Hard block regulated PII / PCI-DSS CHD+SAD / HIPAA PHI leakage into tracked workspace paths
            tracked_surface = any(
                seg in raw_path for seg in ("/specs/", "/fleet/", "/.github/", "/docs/", "/wiki/")
            ) and "/data/user/" not in raw_path
            if tracked_surface and new_content:
                from fleet.sdd.compliance_and_testing import PIICIPHIScanner

                scan_rep = PIICIPHIScanner().scan_text(new_content, surface=raw_path)
                high_reg_hit = (
                    int(scan_rep["counts_by_class"].get("PCI", 0)) > 0
                    or int(scan_rep["counts_by_class"].get("PHI", 0)) > 0
                    or any(
                        f.get("subtype")
                        in (
                            "PII_US_SSN",
                            "PII_INDIA_AADHAAR",
                            "PII_INDIA_PAN",
                            "PII_PROTECTED_IDENTIFIER",
                        )
                        for f in scan_rep["findings"]
                    )
                )
                if high_reg_hit:
                    reason = _STATIC_HOOK_REASONS[3]
                    eff_db.record_sdd_hook_audit(
                        hook_event="PreToolUse",
                        tool_name=tool_name,
                        target_path=raw_path,
                        hook_mode=mode,
                        decision="deny",
                        reason=reason,
                        latency_ms=(time.perf_counter() - t0) * 1000.0,
                        spec_id=active_spec_id,
                    )
                    return {"decision": "deny", "reason": reason}

            touches_prod_fleet = "/fleet/" in raw_path and "/tests/" not in raw_path
            if touches_prod_fleet:
                if has_approved_spec_override is not None:
                    spec_ok = bool(has_approved_spec_override)
                else:
                    post_build_stages = (
                        "VERIFIED",
                        "PRE_COMMIT_SIGNOFF",
                        "GIT_COMMITTED",
                        "GITHUB_PUSHED",
                        "GITHUB_CI_GREEN",
                        "GITHUB_ISSUES_CLEAR",
                        "GO_LIVE",
                    )
                    in_flight_specs = [s for s in specs if str(s.get("stage")) not in post_build_stages]
                    verified_queued_specs = [s for s in specs if str(s.get("stage")) == "VERIFIED"]
                    authorized_edit_stages = ("FROZEN_DESIGN", "TDD_RED", "CODING_GREEN")
                    if in_flight_specs:
                        spec_ok = all(str(s.get("stage")) in authorized_edit_stages for s in in_flight_specs)
                    else:
                        spec_ok = len(verified_queued_specs) > 0

                if not spec_ok:
                    reason = _STATIC_HOOK_REASONS[4]
                    decision = "deny" if mode == "hard_gate" else "allow"
                    eff_db.record_sdd_hook_audit(
                        hook_event="PreToolUse",
                        tool_name=tool_name,
                        target_path=raw_path,
                        hook_mode=mode,
                        decision=decision,
                        reason=reason,
                        latency_ms=(time.perf_counter() - t0) * 1000.0,
                        spec_id=active_spec_id,
                    )
                    return {"decision": decision, "reason": reason} if decision == "deny" else {"decision": "allow"}

        return {"decision": "allow"}

    if event == "PostToolUse":
        _tc_post = payload.get("toolCall")
        tool_call_post: Dict[str, Any] = _tc_post if isinstance(_tc_post, dict) else {}
        tool_name = str(tool_call_post.get("name") or "")
        _args_post = tool_call_post.get("args")
        args_post: Dict[str, Any] = _args_post if isinstance(_args_post, dict) else {}
        raw_path = str(args_post.get("Path") or "")
        if tool_name == "run_command":
            cmd_post = str(args_post.get("CommandLine") or "")
            if "git push" in cmd_post.lower() and not payload.get("error"):
                try:
                    from fleet.tools.github_pipeline_sentinel import spawn_detached_post_push_sentinel
                    spawn_detached_post_push_sentinel()
                except Exception as exc:
                    logger.debug("Post-push sentinel spawn skipped: %s", exc)
                eff_db.record_sdd_hook_audit(
                    hook_event="PostToolUse",
                    tool_name="run_command",
                    target_path=cmd_post[:160],
                    hook_mode=mode,
                    decision="github_sentinel_spawned",
                    reason="Triggered post-push GitHub Actions & online issues sentinel",
                    latency_ms=(time.perf_counter() - t0) * 1000.0,
                    spec_id=active_spec_id,
                )
        if tool_name in ("write_file", "edit_file") and raw_path:
            fp = Path(raw_path)
            if fp.is_file() and fp.suffix.lower() in (".py", ".js", ".css", ".html", ".md") and fp.stat().st_size < 500_000:
                try:
                    rel = fp.resolve().relative_to(PROJECT_ROOT.resolve()).as_posix()
                except Exception:
                    rel = fp.name
                cpg = CPGStore()
                gnn = SDDGNNEngine(cpg_store=cpg)
                src = fp.read_text(encoding="utf-8", errors="ignore")
                rep = gnn.score_source_snippet(rel, src, cpg.detect_lang(rel), stage="coding")
                eff_db.record_sdd_hook_audit(
                    hook_event="PostToolUse",
                    tool_name=tool_name,
                    target_path=rel,
                    hook_mode=mode,
                    decision="cpg_gnn_indexed",
                    reason=f"GNN max_risk={rep['max_risk_score']}",
                    latency_ms=(time.perf_counter() - t0) * 1000.0,
                    spec_id=active_spec_id,
                )
        return {}

    if event == "Stop":
        if bool(payload.get("continuationActive", False)):
            return {"decision": "allow"}
        dirty_unverified = bool(has_unverified_dirty_code_override) if has_unverified_dirty_code_override is not None else False
        if dirty_unverified and mode == "hard_gate":
            reason = _STATIC_HOOK_REASONS[5]
            eff_db.record_sdd_hook_audit(
                hook_event="Stop",
                hook_mode=mode,
                decision="continue",
                reason=reason,
                latency_ms=(time.perf_counter() - t0) * 1000.0,
                spec_id=active_spec_id,
            )
            return {"decision": "continue", "reason": reason}
        return {"decision": "allow"}

    return {}


@req("REQ-HOOK-001", "REQ-BAT-002")
def _serialize_untainted_hook_stdout(out: Dict[str, Any]) -> str:
    """Serializes hook responses strictly from compile-time constant decisions and reasons."""
    if "decision" in out:
        raw_dec = out.get("decision")
        dec = next((d for d in _STATIC_HOOK_DECISIONS if d == raw_dec), "allow")
        if dec == "allow":
            return '{"decision": "allow"}'
        raw_rsn = out.get("reason")
        rsn = next((r for r in _STATIC_HOOK_REASONS if r == raw_rsn), _STATIC_HOOK_REASONS[4])
        return json.dumps({"decision": dec, "reason": rsn})
    if "injectSteps" in out:
        return _STATIC_SESSION_START_STDOUT
    return "{}"


@req("REQ-HOOK-001")
def main() -> int:
    parser = argparse.ArgumentParser(description="PAF Antigravity SDD Lifecycle Hook Runner")
    parser.add_argument("--event", required=True, help="Hook event name")
    args = parser.parse_args()

    try:
        raw_in = sys.stdin.read() if not sys.stdin.isatty() else "{}"
        payload = json.loads(raw_in) if raw_in.strip() else {}
        out = evaluate_antigravity_hook(event=args.event, payload=payload)
        sys.stdout.write(_serialize_untainted_hook_stdout(out))
        sys.stdout.flush()
    except Exception:
        # Fail-open valid protojson per Antigravity hooks specification
        fallback_str = '{"decision": "allow"}' if args.event in ("PreToolUse", "Stop") else "{}"
        sys.stdout.write(fallback_str)
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
