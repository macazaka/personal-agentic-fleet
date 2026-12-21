"""
Mandatory Fleet-Wide Cross-Subsystem Integration Seam Coverage (ISC%) Engine & CI Gate.

Why line coverage alone is insufficient for integration quality:
  Two modules can each achieve 100% unit-test line coverage with mocks while their
  cross-module contract ("seam") is 0% tested end-to-end.

The Single Integration Coverage Metric — Integration Seam Coverage (ISC%):
  ISC% = (Verified Cross-Subsystem Seams Exercised End-to-End / Total Registered Fleet Seams) * 100%

Fleet-Wide Feature Parity Guard (100% API Routers + 100% Built-In Agent Packages):
  In addition to verifying every registered seam, `IntegrationSeamTracker.build_report()`
  dynamically scans `fleet/api/*_api.py` and `fleet/agents/*/agent.py` on disk to enforce
  `100.0%` API Router Domain Parity and `100.0%` Agent Package Parity. Any new feature
  router or agent added in the future without a real `@integration_seam` test automatically
  blocks preflight and CI.

Anti-Mocking Runtime Verification:
  Each test decorated with `@integration_seam("seam_id")` runs under a lightweight
  `sys.setprofile` + `threading.setprofile` call tracer that empirically verifies real Python
  functions executed inside EVERY `required_modules` subsystem declared for that seam. If a
  test mocks out one side of the boundary instead of exercising the real cross-subsystem
  contract, the seam fails verification (`UNVERIFIED_MOCKED`) and blocks the mandatory 100% gate.
"""

from __future__ import annotations

from datetime import datetime, timezone
import functools
import json
import os
from pathlib import Path
import sys
import threading
import time
from typing import Any, Callable, Dict, List, Literal, Optional, Set, Tuple

from fleet.config import BASE_DIR, DATA_DIR
from fleet.core.db.base import is_test_environment

PROJECT_ROOT = BASE_DIR.parent
INTEGRATION_REPORT_FILE = DATA_DIR / "latest_integration_coverage.json"
MANDATORY_ISC_THRESHOLD_PCT: float = 100.0
INTEGRATION_TEST_SUITE_REL = "tests/test_mandatory_fleet_integrations.py"


# ---------------------------------------------------------------------------
# Authoritative Registry of All 28 Fleet-Wide Cross-Subsystem Seams in AFCC
# Covers 100% of `fleet/api/*_api.py` (13/13), 100% of `fleet/agents/*/agent.py` (13/13),
# Mahadev Voice, Antigravity Live, Skydive, Optimizers, Security Vault, FastMCP, Studio & Mind.
# ---------------------------------------------------------------------------

REGISTERED_INTEGRATION_SEAMS: Tuple[Dict[str, Any], ...] = (
    # --- 1–12: Voice, Antigravity Live, Parallel Agents, Skydive, Speculative Guard & Core ---
    {
        "id": "mahadev_voice_to_antigravity_live",
        "name": "Mahadev Voice Stream/Converse -> Omnibar -> Antigravity Live Agent Handover",
        "required_modules": (
            "fleet.api.settings_api",
            "fleet.core.voice_pipeline",
            "fleet.core.omnibar_dispatcher",
            "fleet.agents.antigravity.agent",
        ),
    },
    {
        "id": "mahadev_voice_to_model_and_effort_sync",
        "name": "Mahadev Voice -> Antigravity LLM & Thinking Effort Switch/Clamping -> Models/Usage API",
        "required_modules": (
            "fleet.api.settings_api",
            "fleet.core.omnibar_dispatcher",
            "fleet.core.antigravity_mirror",
            "fleet.api.antigravity_api",
        ),
    },
    {
        "id": "mahadev_voice_to_parallel_threads_fanout",
        "name": "Mahadev Voice -> Parallel Isolated Threads & Multi-Task Fan-Out -> Threads API",
        "required_modules": (
            "fleet.api.settings_api",
            "fleet.core.omnibar_dispatcher",
            "fleet.core.antigravity_mirror",
            "fleet.api.antigravity_api",
        ),
    },
    {
        "id": "mahadev_voice_to_skydive_copilot",
        "name": "Mahadev Voice Stream/Converse -> Skydive Desktop Copilot (Profiles, HITL & Stop) -> Skydive API",
        "required_modules": (
            "fleet.api.settings_api",
            "fleet.core.omnibar_dispatcher",
            "fleet.core.skydive_engine",
            "fleet.api.skydive_api",
        ),
    },
    {
        "id": "ide_transcript_to_antigravity_live_sync",
        "name": "Antigravity IDE transcript.jsonl -> Real-Time Two-Way Model & Effort Reconciliation -> Models API",
        "required_modules": (
            "fleet.core.antigravity_mirror",
            "fleet.api.antigravity_api",
        ),
    },
    {
        "id": "agy_cli_self_healing_to_observability",
        "name": "Antigravity CLI Rejected-Model Self-Healing -> Live Catalog Sync -> SQLite Migration",
        "required_modules": (
            "fleet.core.antigravity_mirror",
            "fleet.core.hyperscalers",
        ),
    },
    {
        "id": "skydive_safety_stack_to_hitl_and_api",
        "name": "Skydive API -> 2-Tier Synchronous Safety Probe Stack -> HITL Queue Resolution & Overlays",
        "required_modules": (
            "fleet.api.skydive_api",
            "fleet.core.skydive_engine",
            "fleet.core.activity_recorder",
        ),
    },
    {
        "id": "antigravity_parallel_arena_to_hyperscalers",
        "name": "Parallel Multi-LLM Arena API -> Isolated Thread Leases -> Token Optimizer & Persistence",
        "required_modules": (
            "fleet.api.antigravity_api",
            "fleet.core.antigravity_mirror",
            "fleet.core.token_optimizer",
        ),
    },
    {
        "id": "mahadev_speculative_cache_to_voice_stream",
        "name": "Mahadev Speculative Pre-Warm API -> Read-Only Firewall & TTL Cache -> <1ms Voice Stream Hit",
        "required_modules": (
            "fleet.api.settings_api",
            "fleet.core.voice_pipeline",
            "fleet.core.omnibar_dispatcher",
        ),
    },
    {
        "id": "mahadev_voice_to_tasks_and_briefing",
        "name": "Mahadev Voice Task Mutation -> Tasks API & SQLite -> Daily Briefing & Overview Agent",
        "required_modules": (
            "fleet.api.settings_api",
            "fleet.core.omnibar_dispatcher",
            "fleet.api.tasks_api",
            "fleet.core.briefing",
            "fleet.agents.overview.agent",
        ),
    },
    {
        "id": "mahadev_voice_to_pc_optimizer_telemetry",
        "name": "Mahadev Voice Diagnostics -> PC Optimizer & Optimizer Agent -> Optimizer API",
        "required_modules": (
            "fleet.api.settings_api",
            "fleet.core.omnibar_dispatcher",
            "fleet.api.optimizer_api",
            "fleet.core.optimizer",
            "fleet.agents.optimizer.agent",
        ),
    },
    {
        "id": "api_router_to_observability_telemetry",
        "name": "Central ApiRouter Dispatch -> Observability Agent & API -> Observability Brain Digest",
        "required_modules": (
            "fleet.api.router",
            "fleet.api.observability_api",
            "fleet.core.observability_brain",
            "fleet.agents.observability.agent",
        ),
    },
    # --- 13–28: Complete Fleet-Wide Feature Domains (Email, Health, Backlog, Optimizers, Mobile, Chat, Wiki, LLMs, MCP, PR, Studio, Recorder, Mind) ---
    {
        "id": "email_intelligence_event_bus_triage",
        "name": "Email Intelligence API -> EventBus CLASSIFY_RECENT -> Gmail Agent & Briefing Invalidation",
        "required_modules": (
            "fleet.api.router",
            "fleet.api.email_api",
            "fleet.core.event_bus",
            "fleet.agents.gmail.agent",
        ),
    },
    {
        "id": "health_wellness_hydration_and_medications",
        "name": "Health & Wellness API -> Hydration, Medication & Summary Persistence -> Health Agent",
        "required_modules": (
            "fleet.api.router",
            "fleet.api.health_api",
            "fleet.agents.health.agent",
        ),
    },
    {
        "id": "feature_backlog_roadmap_and_agent_seam",
        "name": "Feature Backlog API -> Roadmap CRUD & Stats Persistence -> Backlog Agent",
        "required_modules": (
            "fleet.api.router",
            "fleet.api.backlog_api",
            "fleet.agents.backlog.agent",
        ),
    },
    {
        "id": "pc_optimizer_startup_hitl_audit_and_policy",
        "name": "Optimizer API -> Windows Startup Multi-Surface HITL Audit, Policy & Dry-Run Action -> Observability",
        "required_modules": (
            "fleet.api.router",
            "fleet.api.optimizer_api",
            "fleet.core.startup_optimizer",
        ),
    },
    {
        "id": "pc_optimizer_process_risk_gated_hitl",
        "name": "Optimizer API -> 4-Tier Risk-Gated CPU/Memory Process Audit & Low-Risk Sweep -> Process Optimizer",
        "required_modules": (
            "fleet.api.router",
            "fleet.api.optimizer_api",
            "fleet.core.process_optimizer",
        ),
    },
    {
        "id": "pc_optimizer_windows_services_hitl_audit",
        "name": "Optimizer API -> Windows Services Bloat Attribution, HITL Policy & Dry-Run Action -> Service Optimizer",
        "required_modules": (
            "fleet.api.router",
            "fleet.api.optimizer_api",
            "fleet.core.service_optimizer",
        ),
    },
    {
        "id": "pc_optimizer_power_input_throttling_monitor",
        "name": "Optimizer API -> Laptop Power Input, Charger Wattage & Throttling Diagnostics -> Power Monitor",
        "required_modules": (
            "fleet.api.router",
            "fleet.api.optimizer_api",
            "fleet.core.power_monitor",
        ),
    },
    {
        "id": "hyperscalers_gateway_and_dev_tools_detection",
        "name": "Hyperscalers API -> Unified Multi-Cloud Provider Catalog & Developer CLI Detection -> DevTools",
        "required_modules": (
            "fleet.api.router",
            "fleet.api.hyperscalers_api",
            "fleet.core.hyperscalers",
            "fleet.core.dev_tools",
        ),
    },
    {
        "id": "tri_device_mobile_gateway_watch_and_vault",
        "name": "Tri-Device Mobile API -> Bearer Token Auth, Crypto Vault & Watch Complication -> Tri-Device Agent",
        "required_modules": (
            "fleet.api.router",
            "fleet.api.mobile_tri_device_api",
            "fleet.core.session_auth",
            "fleet.agents.tri_device.agent",
        ),
    },
    {
        "id": "remote_chat_telegram_whatsapp_bridge_seam",
        "name": "Remote Chat API -> Telegram & WhatsApp Message Simulation, Unread Triage & Chats -> RemoteChatAgent",
        "required_modules": (
            "fleet.api.router",
            "fleet.agents.remote_chat.agent",
        ),
    },
    {
        "id": "offline_wiki_fulltext_search_and_bundle",
        "name": "Offline Wiki API -> Local Markdown Index, Full-Text Search & Standalone HTML Bundle -> OfflineWikiAgent",
        "required_modules": (
            "fleet.api.router",
            "fleet.agents.wiki.agent",
            "fleet.core.offline_wiki",
        ),
    },
    {
        "id": "local_llm_studio_pii_scrub_and_modelfile",
        "name": "Local LLM Studio API -> PII-Scrubbed Personal LoRA Dataset & Ollama Modelfile Synthesis -> LocalLLMAgent",
        "required_modules": (
            "fleet.api.router",
            "fleet.agents.local_llm.agent",
        ),
    },
    {
        "id": "mcp_studio_and_fastmcp_dual_transport",
        "name": "System FastMCP API & MCP Studio -> Tool Schema Discovery & In-Process `fleet_*` Tool Execution",
        "required_modules": (
            "fleet.api.router",
            "fleet.api.system_api",
            "fleet.mcp_server",
            "fleet.agents.mcp_studio.agent",
        ),
    },
    {
        "id": "pr_review_governance_and_local_audit",
        "name": "PR Review & Branch Governance API -> Local Repository Governance Hub Audit -> PRReviewAgent",
        "required_modules": (
            "fleet.api.router",
            "fleet.agents.pr_review.agent",
        ),
    },
    {
        "id": "agent_studio_document_extractor_and_playbooks",
        "name": "Agent Studio API -> Blueprint Catalog, Document Intelligence Analysis & Playbooks -> AgentRegistry",
        "required_modules": (
            "fleet.api.router",
            "fleet.api.settings_api",
            "fleet.core.document_extractor",
            "fleet.core.playbook_engine",
        ),
    },
    {
        "id": "multimodal_recorder_cognitive_mind_and_healer",
        "name": "Activity Recorder & Cognitive Fleet Mind API -> Modality Advisor, Mind Critique & Proactive Auto-Healer",
        "required_modules": (
            "fleet.api.router",
            "fleet.api.recorder_api",
            "fleet.core.activity_recorder",
            "fleet.api.system_api",
            "fleet.core.mind",
            "fleet.core.auto_healer",
        ),
    },
    {
        "id": "proactive_guardian_four_pillar_self_heal",
        "name": "Proactive Fleet Guardian API & Mahadev Voice -> 4-Pillar Self-Healing Engine -> Observability Brain",
        "required_modules": (
            "fleet.api.router",
            "fleet.api.system_api",
            "fleet.core.proactive_guardian",
            "fleet.core.observability_brain",
            "fleet.api.settings_api",
            "fleet.core.omnibar_dispatcher",
        ),
    },
    {
        "id": "sdd_engine_cpg_gnn_rl_hooks_and_weekly_legal_gate",
        "name": "SDD Cockpit & Legal Gate API & Mahadev Voice -> Rust/SQLite CPG+GNN+RL+Hooks+7-Day Legal Gate",
        "required_modules": (
            "fleet.api.router",
            "fleet.api.sdd_api",
            "fleet.sdd.spec_engine",
            "fleet.sdd.cpg_store",
            "fleet.sdd.gnn_engine",
            "fleet.sdd.rl_engine",
            "fleet.sdd.legal_gate",
            "fleet.sdd.hook_runner",
            "fleet.sdd.github_devops_gate",
            "fleet.sdd.github_backlog_sync",
            "fleet.sdd.github_capabilities",
            "fleet.sdd.compliance_and_testing",
            "fleet.sdd.complexity_and_biverify",
            "fleet.sdd.autonomous_pipeline",
            "fleet.api.backlog_api",
            "fleet.api.settings_api",
            "fleet.core.omnibar_dispatcher",
        ),
    },
    {
        "id": "voice_turbo_complexity_router_to_antigravity_stream",
        "name": "Mahadev Voice -> Context-Aware Complexity Router -> Single-Hop Turbo Streaming & Fast API -> Antigravity Mirror",
        "required_modules": (
            "fleet.api.router",
            "fleet.api.settings_api",
            "fleet.core.omnibar_dispatcher",
            "fleet.core.voice_turbo_router",
            "fleet.api.antigravity_api",
            "fleet.core.antigravity_mirror",
            "fleet.core.hyperscalers",
        ),
    },
)

SEAM_REGISTRY_BY_ID: Dict[str, Dict[str, Any]] = {s["id"]: s for s in REGISTERED_INTEGRATION_SEAMS}


def discover_fleet_feature_domains(fleet_dir: Path = BASE_DIR) -> Dict[str, List[str]]:
    """
    Dynamically discovers all domain `fleet.api.*_api` modules and `fleet.agents.*.agent` packages on disk.
    Ensures no new feature router or agent can be added to the codebase without a verified integration seam.
    """
    api_dir = fleet_dir / "api"
    agents_dir = fleet_dir / "agents"
    api_modules: List[str] = []
    if api_dir.is_dir():
        for p in sorted(api_dir.glob("*_api.py")):
            if p.is_file():
                api_modules.append(f"fleet.api.{p.stem}")
    agent_modules: List[str] = []
    if agents_dir.is_dir():
        for p in sorted(agents_dir.glob("*/agent.py")):
            if p.is_file():
                agent_modules.append(f"fleet.agents.{p.parent.name}.agent")
    return {
        "api_modules": api_modules,
        "agent_modules": agent_modules,
    }


class IntegrationSeamTracker:
    """Tracks runtime cross-module execution across all registered architectural seams and feature domains."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._records: Dict[str, Dict[str, Any]] = {}
        self._all_verified_touched_modules: Set[str] = set()

    def record_execution(
        self,
        seam_ids: Tuple[str, ...],
        test_name: str,
        touched_modules: Set[str],
        passed: bool,
        duration_ms: float,
        error_msg: str = "",
    ) -> None:
        for sid in seam_ids:
            spec = SEAM_REGISTRY_BY_ID.get(sid)
            if spec is None:
                continue
            req_mods: Tuple[str, ...] = tuple(spec["required_modules"])
            matched_reqs = [
                rm for rm in req_mods
                if any(tm == rm or tm.startswith(rm + ".") for tm in touched_modules)
            ]
            missing_reqs = [rm for rm in req_mods if rm not in matched_reqs]
            verified = bool(passed and not missing_reqs and len(matched_reqs) >= 2)
            if verified:
                self._all_verified_touched_modules.update(touched_modules)
            prev = self._records.get(sid)
            if prev and prev.get("test_passed") is False:
                continue
            self._records[sid] = {
                "seam_id": sid,
                "name": spec["name"],
                "test_name": test_name,
                "test_passed": passed,
                "verified": verified,
                "required_modules": list(req_mods),
                "matched_modules": matched_reqs,
                "missing_modules": missing_reqs,
                "fleet_modules_touched_count": len(touched_modules),
                "duration_ms": round(duration_ms, 2),
                "status": "VERIFIED" if verified else ("FAILED_TEST" if not passed else "UNVERIFIED_MOCKED"),
                "error": error_msg,
            }

    def build_report(
        self,
        min_isc_pct: float = MANDATORY_ISC_THRESHOLD_PCT,
        enforce_domain_parity: bool = True,
    ) -> Dict[str, Any]:
        total = len(REGISTERED_INTEGRATION_SEAMS)
        seam_details: List[Dict[str, Any]] = []
        verified_count = 0
        failed_count = 0
        missing_seams: List[str] = []
        verified_required_union: Set[str] = set(self._all_verified_touched_modules)

        for spec in REGISTERED_INTEGRATION_SEAMS:
            sid = spec["id"]
            rec = self._records.get(sid)
            if rec is None:
                missing_seams.append(sid)
                seam_details.append({
                    "seam_id": sid,
                    "name": spec["name"],
                    "verified": False,
                    "status": "UNTESTED",
                    "required_modules": list(spec["required_modules"]),
                    "matched_modules": [],
                    "missing_modules": list(spec["required_modules"]),
                })
            else:
                seam_details.append(rec)
                if rec["verified"]:
                    verified_count += 1
                    verified_required_union.update(rec.get("matched_modules", []))
                else:
                    failed_count += 1
                    missing_seams.append(sid)

        discovered = discover_fleet_feature_domains()
        api_mods = discovered["api_modules"]
        agent_mods = discovered["agent_modules"]

        covered_api = [
            m for m in api_mods
            if any(tm == m or tm.startswith(m + ".") for tm in verified_required_union)
        ]
        uncovered_api = [m for m in api_mods if m not in covered_api]

        covered_agents = [
            m for m in agent_mods
            if any(tm == m or tm.startswith(m + ".") for tm in verified_required_union)
        ]
        uncovered_agents = [m for m in agent_mods if m not in covered_agents]

        api_parity_pct = round((len(covered_api) / max(1, len(api_mods))) * 100.0, 2)
        agent_parity_pct = round((len(covered_agents) / max(1, len(agent_mods))) * 100.0, 2)

        isc_pct = round((verified_count / max(1, total)) * 100.0, 2)
        parity_ok = (not enforce_domain_parity) or (not uncovered_api and not uncovered_agents)
        gate_passed = bool(
            isc_pct >= float(min_isc_pct)
            and failed_count == 0
            and len(missing_seams) == 0
            and parity_ok
        )
        return {
            "metric_name": "Integration Seam Coverage (ISC%)",
            "status": "PASS" if gate_passed else "FAIL",
            "mandatory": True,
            "threshold_pct": float(min_isc_pct),
            "integration_seam_coverage_pct": isc_pct,
            "seams_verified": verified_count,
            "seams_total": total,
            "api_domain_parity_pct": api_parity_pct,
            "api_domains_verified": len(covered_api),
            "api_domains_total": len(api_mods),
            "uncovered_api_domains": uncovered_api,
            "agent_domain_parity_pct": agent_parity_pct,
            "agent_domains_verified": len(covered_agents),
            "agent_domains_total": len(agent_mods),
            "uncovered_agent_domains": uncovered_agents,
            "unverified_or_failed_seams": missing_seams,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "seams": seam_details,
        }


seam_tracker = IntegrationSeamTracker()


def integration_seam(*seam_ids: str) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """
    Decorator for mandatory cross-subsystem integration tests.
    Traces real `fleet.*` module execution at runtime so mocked-out boundaries cannot fake coverage.
    """
    unknown = [s for s in seam_ids if s not in SEAM_REGISTRY_BY_ID]
    if unknown:
        raise ValueError(f"Unregistered integration seam ID(s): {unknown}")

    def _decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(fn)
        def _wrapped(*args: Any, **kwargs: Any) -> Any:
            touched: Set[str] = set()
            prev_prof: Any = sys.getprofile()

            def _profiler(
                frame: Any,
                event: Literal["call", "return", "c_call", "c_return", "c_exception"],
                arg: Any,
            ) -> Any:
                if event == "call":
                    mod = frame.f_globals.get("__name__", "")
                    if isinstance(mod, str) and mod.startswith("fleet."):
                        touched.add(mod)
                if prev_prof is not None:
                    return prev_prof(frame, event, arg)
                return None

            t0 = time.perf_counter()
            sys.setprofile(_profiler)
            threading.setprofile(_profiler)
            try:
                out = fn(*args, **kwargs)
                dur_ms = (time.perf_counter() - t0) * 1000.0
                seam_tracker.record_execution(seam_ids, fn.__name__, touched, passed=True, duration_ms=dur_ms)
                for sid in seam_ids:
                    rec = seam_tracker._records.get(sid, {})
                    if not rec.get("verified"):
                        raise AssertionError(
                            f"Integration seam '{sid}' failed runtime multi-module verification: "
                            f"missing real calls in {rec.get('missing_modules')} (touched: {sorted(touched)})"
                        )
                return out
            except Exception as exc:
                dur_ms = (time.perf_counter() - t0) * 1000.0
                seam_tracker.record_execution(
                    seam_ids,
                    fn.__name__,
                    touched,
                    passed=False,
                    duration_ms=dur_ms,
                    error_msg=str(exc)[:240],
                )
                raise
            finally:
                threading.setprofile(None)
                sys.setprofile(prev_prof)

        setattr(_wrapped, "_integration_seams", seam_ids)
        return _wrapped

    return _decorator


def get_cached_integration_coverage() -> Dict[str, Any]:
    """Returns the latest persisted Integration Seam Coverage report (or current in-memory report)."""
    if INTEGRATION_REPORT_FILE.is_file():
        try:
            data = json.loads(INTEGRATION_REPORT_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict) and "integration_seam_coverage_pct" in data:
                return data
        except Exception:
            pass
    return seam_tracker.build_report()


def persist_integration_coverage_report(report: Dict[str, Any]) -> None:
    try:
        target = INTEGRATION_REPORT_FILE
        if is_test_environment() and "FLEET_ALLOW_INTEGRATION_REPORT_WRITE" not in os.environ:
            target = DATA_DIR / "test_user" / "latest_integration_coverage.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(report, indent=2), encoding="utf-8")
    except Exception:
        pass


def run_mandatory_integration_suite(
    repo_root: Path = PROJECT_ROOT,
    min_isc_pct: float = MANDATORY_ISC_THRESHOLD_PCT,
    persist: bool = True,
) -> Dict[str, Any]:
    """
    Executes the mandatory cross-subsystem integration test suite in-process under `seam_tracker`,
    calculates Fleet-Wide Integration Seam Coverage (ISC%) + Domain Parity, persists the report,
    and enforces `ISC% >= min_isc_pct` plus 100% API/Agent domain parity.
    """
    import pytest

    suite_path = repo_root / INTEGRATION_TEST_SUITE_REL
    if not suite_path.is_file():
        return {
            "metric_name": "Integration Seam Coverage (ISC%)",
            "status": "FAIL",
            "mandatory": True,
            "threshold_pct": float(min_isc_pct),
            "integration_seam_coverage_pct": 0.0,
            "seams_verified": 0,
            "seams_total": len(REGISTERED_INTEGRATION_SEAMS),
            "unverified_or_failed_seams": [s["id"] for s in REGISTERED_INTEGRATION_SEAMS],
            "error": f"Mandatory integration suite missing: {suite_path}",
        }

    old_mode = os.environ.get("FLEET_TEST_MODE")
    os.environ["FLEET_TEST_MODE"] = "1"
    seam_tracker.reset()
    t0 = time.perf_counter()
    try:
        exit_code = int(pytest.main(["-q", "--tb=short", str(suite_path)]))
    finally:
        if old_mode is None:
            os.environ.pop("FLEET_TEST_MODE", None)
        else:
            os.environ["FLEET_TEST_MODE"] = old_mode

    report = seam_tracker.build_report(min_isc_pct=min_isc_pct, enforce_domain_parity=True)
    report["pytest_exit_code"] = exit_code
    report["duration_sec"] = round(time.perf_counter() - t0, 2)
    if exit_code != 0:
        report["status"] = "FAIL"
    if persist:
        old_allow = os.environ.get("FLEET_ALLOW_INTEGRATION_REPORT_WRITE")
        os.environ["FLEET_ALLOW_INTEGRATION_REPORT_WRITE"] = "1"
        try:
            persist_integration_coverage_report(report)
        finally:
            if old_allow is None:
                os.environ.pop("FLEET_ALLOW_INTEGRATION_REPORT_WRITE", None)
    return report


def main(argv: Optional[List[str]] = None) -> int:
    # Ensure `-m fleet.tools.integration_coverage` (`__main__`) uses the exact same module singleton as pytest imports!
    from fleet.tools import integration_coverage as _canonical_mod

    args = argv if argv is not None else sys.argv[1:]
    enforce = "--enforce" in args or not args
    as_json = "--json" in args
    rep = _canonical_mod.run_mandatory_integration_suite(min_isc_pct=MANDATORY_ISC_THRESHOLD_PCT, persist=True)
    if as_json:
        print(json.dumps(rep, indent=2))
    else:
        print(
            f"[Integration Seam Coverage] Status: {rep['status']} | "
            f"ISC: {rep['integration_seam_coverage_pct']}% "
            f"({rep['seams_verified']}/{rep['seams_total']} seams | "
            f"API Routers: {rep.get('api_domains_verified')}/{rep.get('api_domains_total')} | "
            f"Agents: {rep.get('agent_domains_verified')}/{rep.get('agent_domains_total')} "
            f"in {rep.get('duration_sec', 0)}s)"
        )
        if rep["status"] != "PASS":
            if rep.get("unverified_or_failed_seams"):
                print(f"  Unverified/Failed Seams: {rep.get('unverified_or_failed_seams')}")
            if rep.get("uncovered_api_domains"):
                print(f"  Uncovered API Routers: {rep.get('uncovered_api_domains')}")
            if rep.get("uncovered_agent_domains"):
                print(f"  Uncovered Agent Packages: {rep.get('uncovered_agent_domains')}")
    if enforce and rep["status"] != "PASS":
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
