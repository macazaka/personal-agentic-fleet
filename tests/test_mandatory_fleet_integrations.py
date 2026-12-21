"""
Mandatory Fleet-Wide Cross-Subsystem Integration Test Suite for Personal Agentic Fleet (AFCC).

Covers ALL 28 registered architectural seams in `fleet.tools.integration_coverage` (`100.0% ISC`),
plus `100.0%` API Router Domain Parity (`13/13` `fleet/api/*_api.py` modules) and `100.0%` Built-In
Agent Domain Parity (`13/13` `fleet/agents/*/agent.py` packages):
  - 01–09: JARVIS / Mahadev Voice, Antigravity Live, Thinking Effort Sync, Parallel Threads/Fan-Out,
           IDE Transcript Sync, CLI Self-Healing, Skydive Desktop Copilot, Speculative Voice Guard
  - 10–12: Overview / Tasks / Daily Briefing, PC Optimizer RAM, Central ApiRouter -> Observability Brain
  - 13–15: Email Intelligence (`email_api` + `EventBus` + `GmailAgent`), Health & Wellness (`health_api`
           + `HealthAgent`), Feature Backlog (`backlog_api` + `BacklogAgent`)
  - 16–19: PC Optimizer HITL Suites (Windows Startup HITL, 4-Tier Risk-Gated CPU/RAM Process HITL,
           Windows Services Bloat HITL, Laptop Power Input & Throttling Diagnostics)
  - 20–23: Multi-Hyperscaler Gateway & Developer Tools, Tri-Device Mobile Ecosystem & Crypto Vault,
           Telegram & WhatsApp Remote Chat Bridge, Offline Wiki Full-Text Search & Bundle
  - 24–28: Local LLM Studio (PII Scrub & Modelfile), MCP Studio & FastMCP Dual-Transport Server,
           PR Review & Repository Governance Hub, Agent Studio + Document Extractor + Playbooks,
           Multimodal Activity Recorder + Cognitive Fleet Mind + Proactive Auto-Healer

Every test runs under `@integration_seam(...)` runtime call-graph verification (`sys.setprofile` +
`threading.setprofile`), ensuring real functions execute across all declared `fleet.*` subsystems.
"""

from __future__ import annotations

import copy
import json
import subprocess
import time
from typing import Any, Dict, List
from unittest.mock import MagicMock, patch
import urllib.parse

import pytest

from fleet.tools.integration_coverage import (
    IntegrationSeamTracker,
    discover_fleet_feature_domains,
    integration_seam,
)

SAMPLE_LIVE_MODELS_TSV = """Fetching available models...
gemini-4-neon-high\tGemini 4 Neon (High)
gemini-4-neon-xhigh\tGemini 4 Neon (XHigh)
gemini-4-neon-medium\tGemini 4 Neon (Medium)
gemini-4-neon-low\tGemini 4 Neon (Low)
gemini-4-carbon-medium\tGemini 4 Carbon (Medium)
gemini-4-carbon-high\tGemini 4 Carbon (High)
gemini-4-carbon-low\tGemini 4 Carbon (Low)
claude-sonnet-5-5-medium\tClaude Sonnet 5.5 (Medium)
claude-sonnet-5-5-high\tClaude Sonnet 5.5 (High)
gemini-pro-orchestrator-neon\tOrchestrator (Neon)
"""


def _make_api_capture() -> tuple[Any, List[Any]]:
    captured: List[Any] = []
    handler = MagicMock()
    handler.headers = {"Origin": "http://127.0.0.1:7890", "Host": "127.0.0.1:7890"}
    handler._send_json.side_effect = lambda payload, *args, **kwargs: captured.append(payload)
    return handler, captured


@pytest.fixture(autouse=True)
def _restore_shared_integration_state():
    import fleet.core.antigravity_mirror as agm
    from fleet.core.skydive_engine import skydive_engine
    from fleet.core.voice_pipeline import speculative_voice_cache

    orig_models = copy.deepcopy(agm.AVAILABLE_MODELS)
    orig_dyn_ids = set(agm._DYNAMIC_AGY_MODEL_IDS)
    orig_dyn_order = list(agm._DYNAMIC_AGY_MODEL_ORDER)
    orig_sync = copy.deepcopy(agm._AGY_MODELS_SYNC_STATE)
    orig_ide = copy.deepcopy(agm._IDE_SESSION_SYNC_STATE)
    orig_threads = copy.deepcopy(agm._PARALLEL_THREADS)
    orig_tid = agm._ACTIVE_UI_THREAD_ID
    orig_usage = copy.deepcopy(agm._SESSION_USAGE_TELEMETRY)
    orig_active = agm.db.get_setting("active_model", "gemini-3.8-flash-high")
    orig_eff = agm.db.get_setting("active_thinking_effort", "")
    speculative_voice_cache.clear()
    try:
        yield
    finally:
        agm.shutdown_all_parallel_agents()
        skydive_engine.emergency_stop(reason="integration_test_cleanup")
        speculative_voice_cache.clear()
        agm.AVAILABLE_MODELS[:] = orig_models
        agm._DYNAMIC_AGY_MODEL_IDS.clear()
        agm._DYNAMIC_AGY_MODEL_IDS.update(orig_dyn_ids)
        agm._DYNAMIC_AGY_MODEL_ORDER[:] = orig_dyn_order
        agm._AGY_MODELS_SYNC_STATE.clear()
        agm._AGY_MODELS_SYNC_STATE.update(orig_sync)
        agm._IDE_SESSION_SYNC_STATE.clear()
        agm._IDE_SESSION_SYNC_STATE.update(orig_ide)
        agm._PARALLEL_THREADS.clear()
        agm._PARALLEL_THREADS.update(orig_threads)
        agm._ACTIVE_UI_THREAD_ID = orig_tid
        agm._SESSION_USAGE_TELEMETRY.clear()
        agm._SESSION_USAGE_TELEMETRY.update(orig_usage)
        agm.db.set_setting("active_model", orig_active or "gemini-3.8-flash-high")
        agm.db.set_setting("active_thinking_effort", orig_eff or "")


# ===========================================================================
# SEAMS 01–12: Mahadev Voice, Antigravity Live, Parallel Threads, Skydive & Core
# ===========================================================================

@integration_seam("mahadev_voice_to_antigravity_live")
def test_seam_01_mahadev_voice_stream_to_antigravity_live_handover():
    import fleet.server as srv
    from fleet.api.settings_api import post_voice_stream_endpoint

    ag_manifest = srv.agent_registry.agents["antigravity"].get_ui_manifest()
    assert ag_manifest["id"] == "antigravity"

    handler, sent = _make_api_capture()
    post_voice_stream_endpoint(handler, {
        "transcript": "anti gravity summarize our event bus retry architecture",
        "routing_mode": "antigravity",
        "concise_mode": True,
    })
    assert len(sent) == 1
    res = sent[0]
    assert res["status"] == "ok"
    assert res["streaming"] is True
    assert res["mode"] == "antigravity_direct"
    assert "Antigravity" in res["voice_transcript"]
    assert any(a.get("type") == "send_to_antigravity" for a in res["ui_actions"])
    assert any(ev.get("type") == "clause" for ev in res["stream_events"])


@integration_seam("mahadev_voice_to_model_and_effort_sync")
def test_seam_02_mahadev_voice_controls_antigravity_llm_and_thinking_effort(tmp_path):
    import fleet.core.antigravity_mirror as agm
    from fleet.api.antigravity_api import get_models, get_usage
    from fleet.api.settings_api import post_voice_converse_endpoint

    fake_agy = tmp_path / "agy.exe"
    fake_agy.write_bytes(b"agy")
    models_proc = subprocess.CompletedProcess([str(fake_agy), "models"], 0, stdout=SAMPLE_LIVE_MODELS_TSV, stderr="")
    with patch.object(agm, "_get_agy_binary_stat", return_value=(fake_agy, 1797500000.0, 12345)), \
         patch.object(agm.subprocess, "run", return_value=models_proc):
        agm.sync_antigravity_cli_models(blocking=True, force=True, trigger="integration_test")

    handler, sent = _make_api_capture()
    post_voice_converse_endpoint(handler, {"transcript": "Mahadev switch model to Gemini Carbon Medium"})
    assert sent[-1]["status"] == "ok"
    assert agm.get_active_model() == "gemini-4-carbon-medium"

    post_voice_converse_endpoint(handler, {"transcript": "Mahadev switch thinking effort to extra high"})
    assert sent[-1]["status"] == "ok"
    assert agm.get_active_model() == "gemini-4-carbon-high"
    assert "clamped safely to High" in sent[-1]["spoken_reply"]

    post_voice_converse_endpoint(handler, {"transcript": "Mahadev what model and thinking effort am I using?"})
    spoken_status = sent[-1]["spoken_reply"]
    assert "Gemini 4 Carbon" in spoken_status and "High" in spoken_status

    get_models(handler, urllib.parse.urlparse("/api/antigravity/models"))
    assert sent[-1]["active_model"] == "gemini-4-carbon-high"
    assert sent[-1]["active_effort"] == "High"

    get_usage(handler, urllib.parse.urlparse("/api/antigravity/usage"))
    assert sent[-1]["effort"] == "High"
    assert sent[-1]["supported_efforts"] == ["Low", "Medium", "High"]


@integration_seam("mahadev_voice_to_parallel_threads_fanout")
def test_seam_03_mahadev_voice_spawns_isolated_parallel_threads_and_fanout(tmp_path):
    import fleet.core.antigravity_mirror as agm
    from fleet.api.antigravity_api import get_threads
    from fleet.api.settings_api import post_voice_converse_endpoint

    fake_agy = tmp_path / "agy.exe"
    fake_agy.write_bytes(b"agy")
    models_proc = subprocess.CompletedProcess([str(fake_agy), "models"], 0, stdout=SAMPLE_LIVE_MODELS_TSV, stderr="")
    with patch.object(agm, "_get_agy_binary_stat", return_value=(fake_agy, 1797500000.0, 12345)), \
         patch.object(agm.subprocess, "run", return_value=models_proc):
        agm.sync_antigravity_cli_models(blocking=True, force=True, trigger="integration_test")

    handler, sent = _make_api_capture()
    post_voice_converse_endpoint(handler, {"transcript": "Mahadev create a new parallel thread on cloud sonnet high"})
    assert sent[-1]["status"] == "ok"
    created_tid = sent[-1]["thread_id"]

    get_threads(handler, urllib.parse.urlparse("/api/antigravity/threads"))
    matched_thread = next(t for t in sent[-1]["threads"] if t["thread_id"] == created_tid)
    assert matched_thread["model"] == "claude-sonnet-5-5-high"
    assert matched_thread["effort"] == "High"

    agm.set_active_model("ollama-llama3")
    with patch(
        "fleet.core.hyperscalers.HyperscalerGateway.complete",
        return_value={"status": "SUCCESS", "provider": "ollama", "model": "ollama-llama3", "tokens_used": 12, "text": "OK"},
    ):
        post_voice_converse_endpoint(
            handler,
            {"transcript": "Mahadev run in parallel: Check SQLite WAL status and also Check CSS bundle metrics"},
        )
        assert sent[-1]["status"] == "ok"
        assert sent[-1]["fanout"]["dispatched_count"] == 2
        deadline = time.time() + 5.0
        while time.time() < deadline and agm.get_active_agent_count() > 0:
            time.sleep(0.05)

    post_voice_converse_endpoint(handler, {"transcript": "Mahadev how many parallel threads are running?"})
    assert sent[-1]["status"] == "ok"
    assert "conversation threads open" in sent[-1]["spoken_reply"]


@integration_seam("mahadev_voice_to_skydive_copilot")
def test_seam_04_mahadev_voice_drives_skydive_profiles_hitl_and_kill_switch():
    from fleet.api.settings_api import post_voice_converse_endpoint, post_voice_stream_endpoint
    from fleet.api.skydive_api import get_skydive_state

    handler, sent = _make_api_capture()
    post_voice_stream_endpoint(handler, {"transcript": "sky dive start"})
    assert sent[-1]["mode"] == "skydive_voice"
    assert sent[-1]["normalized_command"] == "skydive:start"

    post_voice_converse_endpoint(handler, {"transcript": "skydive default mode"})
    post_voice_converse_endpoint(handler, {"transcript": "skydive open notepad"})
    assert "approval" in sent[-1]["spoken_reply"].lower()

    get_skydive_state(handler, urllib.parse.urlparse("/api/skydive/state?frame=0"))
    assert len(sent[-1]["pending_hitl"]) == 1

    post_voice_converse_endpoint(handler, {"transcript": "skydive approve"})
    assert sent[-1]["normalized_command"] == "skydive:hitl:approve"

    get_skydive_state(handler, urllib.parse.urlparse("/api/skydive/state?frame=0"))
    assert len(sent[-1]["pending_hitl"]) == 0

    post_voice_converse_endpoint(handler, {"transcript": "skydive tutor mode"})
    post_voice_converse_endpoint(handler, {"transcript": "skydive stop"})
    assert sent[-1]["normalized_command"] == "skydive:stop"


@integration_seam("ide_transcript_to_antigravity_live_sync")
def test_seam_05_ide_transcript_settings_change_syncs_models_api(tmp_path, monkeypatch):
    import fleet.core.antigravity_mirror as agm
    from fleet.api.antigravity_api import get_models, get_transcript

    fake_agy = tmp_path / "agy.exe"
    fake_agy.write_bytes(b"agy")
    models_proc = subprocess.CompletedProcess([str(fake_agy), "models"], 0, stdout=SAMPLE_LIVE_MODELS_TSV, stderr="")
    with patch.object(agm, "_get_agy_binary_stat", return_value=(fake_agy, 1797500000.0, 12345)), \
         patch.object(agm.subprocess, "run", return_value=models_proc):
        agm.sync_antigravity_cli_models(blocking=True, force=True, trigger="integration_test")

    agm.set_active_model("gemini-4-carbon-low", manual_override=False)
    agm.set_follow_ide_model_enabled(True)

    logs_dir = tmp_path / "brain" / "sess-ide-77" / ".system_generated" / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    t_path = logs_dir / "transcript.jsonl"
    t_path.write_text(
        json.dumps({
            "step_index": 50,
            "source": "USER_EXPLICIT",
            "type": "USER_INPUT",
            "content": "<USER_REQUEST>Hi</USER_REQUEST>\n<USER_SETTINGS_CHANGE>The user changed setting `Model Selection` from Gemini Carbon (Low) to Gemini Neon (XHigh).</USER_SETTINGS_CHANGE>",
        }) + "\n" + json.dumps({
            "step_index": 51,
            "source": "MODEL",
            "type": "PLANNER_RESPONSE",
            "model": "gemini-4-neon-xhigh",
            "content": "Running on Neon XHigh.",
        }) + "\n",
        encoding="utf-8",
    )

    handler, sent = _make_api_capture()
    monkeypatch.setenv("FLEET_TEST_MODE", "0")
    with patch.object(agm, "get_active_transcript_path", return_value=t_path), \
         patch.object(agm, "_get_agy_binary_stat", return_value=(fake_agy, 1797500000.0, 12345)), \
         patch.object(agm.subprocess, "run", return_value=models_proc):
        get_transcript(handler, urllib.parse.urlparse("/api/antigravity/transcript?limit=10"))
        get_models(handler, urllib.parse.urlparse("/api/antigravity/models"))
    assert sent[-1]["active_model"] == "gemini-4-neon-xhigh"
    assert sent[-1]["active_effort"] == "XHigh"
    assert sent[-1]["ide_sync"]["in_sync_with_ide"] is True


@integration_seam("agy_cli_self_healing_to_observability")
def test_seam_06_agy_cli_rejected_model_self_heals_across_hyperscalers_and_mirror(tmp_path):
    import fleet.core.antigravity_mirror as agm
    from fleet.core.hyperscalers import HyperscalerGateway

    fake_agy = tmp_path / "agy.exe"
    fake_agy.write_bytes(b"agy")
    calls: List[List[str]] = []

    def _fake_subproc(cmd, **kwargs):
        calls.append(list(cmd))
        if len(cmd) >= 2 and cmd[1] == "models":
            return subprocess.CompletedProcess(cmd, 0, stdout=SAMPLE_LIVE_MODELS_TSV, stderr="")
        if "gemini-4-argon-low" in cmd:
            return subprocess.CompletedProcess(cmd, 1, stdout="", stderr='invalid model selection (--model "gemini-4-argon-low")')
        return subprocess.CompletedProcess(
            cmd,
            0,
            stdout=json.dumps({"event": "result", "result": {"response": "Self-healed across seam!"}}),
            stderr="",
        )

    gw = HyperscalerGateway()
    with patch("fleet.core.hyperscalers._get_antigravity_cli_path", return_value=str(fake_agy)), \
         patch("fleet.core.hyperscalers.subprocess.run", side_effect=_fake_subproc), \
         patch.object(agm, "_get_agy_binary_stat", return_value=(fake_agy, 1797500000.0, 12345)), \
         patch.object(agm.subprocess, "run", side_effect=_fake_subproc):
        out = gw._call_antigravity_cli("Verify seam", model="gemini-4-argon-low")

    assert out["status"] == "SUCCESS"
    assert out["model"] == "gemini-4-neon-low"
    assert out["text"] == "Self-healed across seam!"


@integration_seam("skydive_safety_stack_to_hitl_and_api")
def test_seam_07_skydive_api_blocks_pii_via_recorder_redactor_and_resolves_hitl():
    from fleet.api.skydive_api import post_skydive_config, post_skydive_directive, post_skydive_hitl

    handler, sent = _make_api_capture()
    post_skydive_config(handler, {"profile_id": "default", "dry_run": True})

    post_skydive_directive(handler, {"directive": "type ABCDE1234F", "source": "integration"})
    assert sent[-1]["results"][0]["status"] == "blocked"
    assert sent[-1]["results"][0]["safety"]["risk"] == "CRITICAL"

    post_skydive_directive(handler, {"directive": "open calc", "source": "integration"})
    hitl_id = sent[-1]["results"][0]["id"]
    post_skydive_hitl(handler, {"id": hitl_id, "approve": False})
    assert sent[-1]["status"] == "rejected"


@integration_seam("antigravity_parallel_arena_to_hyperscalers")
def test_seam_08_parallel_arena_api_exercises_mirror_token_optimizer_and_threads():
    import fleet.core.antigravity_mirror as agm
    from fleet.api.antigravity_api import get_threads, post_parallel_dispatch

    handler, sent = _make_api_capture()
    with patch(
        "fleet.core.hyperscalers.HyperscalerGateway.complete",
        return_value={"status": "SUCCESS", "provider": "ollama", "model": "ollama-llama3", "tokens_used": 15, "text": "Arena reply"},
    ):
        post_parallel_dispatch(handler, {
            "prompt": "Compare zero-copy buffers",
            "models": ["ollama-llama3", "azure-gpt-4o-mini"],
        })
        assert sent[-1]["dispatched_count"] == 2
        deadline = time.time() + 5.0
        while time.time() < deadline and agm.get_active_agent_count() > 0:
            time.sleep(0.05)

    get_threads(handler, urllib.parse.urlparse("/api/antigravity/threads"))
    assert len(sent[-1]["threads"]) >= 3


@integration_seam("mahadev_speculative_cache_to_voice_stream")
def test_seam_09_mahadev_speculative_prewarm_hits_voice_stream_and_blocks_mutations():
    from fleet.api.settings_api import post_voice_speculate_endpoint, post_voice_stream_endpoint

    handler, sent = _make_api_capture()
    post_voice_speculate_endpoint(handler, {"transcript": "Switch thinking effort to high"})
    assert sent[-1].get("speculation_skipped") is True

    q = "What is my active model right now?"
    post_voice_speculate_endpoint(handler, {"transcript": q, "concise_mode": True})
    assert sent[-1].get("speculative") is True or sent[-1].get("status") in ("ok", "prewarmed")

    post_voice_stream_endpoint(handler, {"transcript": q, "concise_mode": True})
    assert sent[-1].get("speculative_cache_hit") is True


@integration_seam("mahadev_voice_to_tasks_and_briefing")
def test_seam_10_mahadev_voice_creates_task_visible_in_tasks_api_and_daily_briefing():
    import fleet.server as srv
    from fleet.api.router import router
    from fleet.api.settings_api import post_voice_converse_endpoint
    from fleet.api.system_api import get_briefing

    overview_manifest = srv.agent_registry.agents["overview"].get_ui_manifest()
    assert overview_manifest["id"] == "overview"

    handler, sent = _make_api_capture()
    unique_title = "Verify Mandatory Fleet-Wide ISC Gate"
    post_voice_converse_endpoint(handler, {"transcript": f"Add high priority task {unique_title}"})
    assert sent[-1]["status"] == "ok"

    assert router.dispatch_get(handler, "/api/tasks", urllib.parse.urlparse("/api/tasks")) is True
    raw_tasks: Any = sent[-1]
    tasks_list: List[Dict[str, Any]] = (
        [x for x in raw_tasks if isinstance(x, dict)]
        if isinstance(raw_tasks, list)
        else [x for x in (raw_tasks.get("tasks", []) if isinstance(raw_tasks, dict) else []) if isinstance(x, dict)]
    )
    created_tasks = [t for t in tasks_list if unique_title.lower() in str(t.get("title", "")).lower()]
    assert len(created_tasks) >= 1

    from fleet.core.briefing import invalidate_briefing_cache
    invalidate_briefing_cache()
    get_briefing(handler, urllib.parse.urlparse("/api/briefing"))
    assert unique_title in json.dumps(sent[-1])

    for t in created_tasks:
        if t.get("id"):
            router.dispatch_post(handler, "/api/tasks/delete", {"id": t["id"]})


@integration_seam("mahadev_voice_to_pc_optimizer_telemetry")
def test_seam_11_mahadev_voice_and_optimizer_api_exercise_pc_optimizer_and_agent():
    import fleet.server as srv
    from fleet.api.router import router
    from fleet.api.settings_api import post_voice_converse_endpoint

    opt_manifest = srv.agent_registry.agents["optimizer"].get_ui_manifest()
    assert opt_manifest["id"] == "optimizer"

    handler, sent = _make_api_capture()
    post_voice_converse_endpoint(handler, {"transcript": "Optimize RAM memory now"})
    assert sent[-1]["status"] == "ok"
    assert sent[-1]["tokens_used"] == 0

    assert router.dispatch_get(handler, "/api/optimizer/diagnostics", urllib.parse.urlparse("/api/optimizer/diagnostics")) is True
    assert isinstance(sent[-1], dict)


@integration_seam("api_router_to_observability_telemetry")
def test_seam_12_central_api_router_dispatches_into_observability_brain_and_agent():
    import fleet.server as srv
    from fleet.api.router import router

    obs_manifest = srv.agent_registry.agents["observability"].get_ui_manifest()
    assert obs_manifest["id"] == "observability"

    handler, sent = _make_api_capture()
    handled_post = router.dispatch_post(
        handler,
        "/api/observability/ingest",
        {"events": [{"feature_id": "antigravity_live", "metric_key": "isc_gate_check", "value": 100.0, "metric_kind": "lead", "unit": "%"}]},
    )
    assert handled_post is True

    handled_get = router.dispatch_get(
        handler,
        "/api/observability/overview",
        urllib.parse.urlparse("/api/observability/overview"),
    )
    assert handled_get is True
    assert len(sent) >= 2


# ===========================================================================
# SEAMS 13–28: Complete Fleet-Wide Feature & Agent Domain Coverage
# ===========================================================================

@integration_seam("email_intelligence_event_bus_triage")
def test_seam_13_email_intelligence_api_event_bus_and_gmail_agent():
    import fleet.server as srv
    from fleet.agents.gmail.agent import GmailAgent
    from fleet.api.router import router
    from fleet.config import BASE_DIR
    from fleet.core.event_bus import FleetEvent

    gmail_agent = GmailAgent(
        agent_dir=BASE_DIR / "agents" / "gmail",
        config={},
        event_bus=srv.bus,
        db=srv.db,
    )
    schema = gmail_agent.get_agent_settings_schema()
    assert any(s["id"] == "email_auto_move_labels" for s in schema)

    handler, sent = _make_api_capture()
    assert router.dispatch_post(
        handler,
        "/api/emails/rules",
        {"match_type": "domain", "match_value": "isc-gate.example.org", "target_category": "Respond", "is_vip": True},
    ) is True
    rule_id = sent[-1]["id"]

    assert router.dispatch_get(handler, "/api/emails/analytics", urllib.parse.urlparse("/api/emails/analytics")) is True
    assert "automation_prefs" in sent[-1]

    bus_res = srv.bus.dispatch(FleetEvent(sender="IntegrationSuite", target="email", action="GET_STATUS", payload={}))
    assert bus_res["status"] == "success"

    assert router.dispatch_post(handler, "/api/emails/rules/delete", {"id": rule_id}) is True


@integration_seam("health_wellness_hydration_and_medications")
def test_seam_14_health_wellness_api_hydration_medications_and_agent():
    import fleet.server as srv
    from fleet.api.router import router

    health_manifest = srv.agent_registry.agents["health"].get_ui_manifest()
    assert health_manifest["id"] == "health"

    handler, sent = _make_api_capture()
    assert router.dispatch_post(
        handler,
        "/api/health/medications",
        {"name": "ISC Vitamin D3 Test", "dosage": "1000 IU", "schedule_time": "08:30", "frequency": "Daily"},
    ) is True
    med_id = sent[-1]["id"]

    assert router.dispatch_post(handler, "/api/health/medications/toggle", {"id": med_id}) is True
    assert router.dispatch_get(handler, "/api/health/summary", urllib.parse.urlparse("/api/health/summary")) is True
    assert isinstance(sent[-1], dict)

    assert router.dispatch_post(handler, "/api/health/medications/delete", {"id": med_id}) is True


@integration_seam("feature_backlog_roadmap_and_agent_seam")
def test_seam_15_feature_backlog_api_crud_stats_and_backlog_agent():
    import fleet.server as srv
    from fleet.api.router import router

    bl_manifest = srv.agent_registry.agents["backlog"].get_ui_manifest()
    assert bl_manifest["id"] == "backlog"

    handler, sent = _make_api_capture()
    assert router.dispatch_post(
        handler,
        "/api/backlog",
        {"title": "ISC Fleet-Wide Seam Audit Item", "category": "Core", "priority": "P1", "status": "Idea"},
    ) is True
    item_id = sent[-1]["id"]

    assert router.dispatch_post(handler, "/api/backlog/update", {"id": item_id, "status": "In Progress"}) is True
    assert router.dispatch_get(handler, "/api/backlog", urllib.parse.urlparse("/api/backlog")) is True
    assert "stats" in sent[-1] and "items" in sent[-1]

    assert router.dispatch_post(handler, "/api/backlog/delete", {"id": item_id}) is True


@integration_seam("pc_optimizer_startup_hitl_audit_and_policy")
def test_seam_16_pc_optimizer_windows_startup_hitl_policy_and_audit():
    from fleet.api.router import router
    from fleet.core.startup_optimizer import startup_optimizer

    orig_pol = copy.deepcopy(startup_optimizer.get_policy())
    handler, sent = _make_api_capture()
    try:
        assert router.dispatch_post(
            handler,
            "/api/optimizer/startup/policy",
            {"boot_time_warn_sec": orig_pol.get("boot_time_warn_sec", 45)},
        ) is True
        assert sent[-1]["status"] == "ok"

        assert router.dispatch_get(
            handler,
            "/api/optimizer/startup/audit",
            urllib.parse.urlparse("/api/optimizer/startup/audit?refresh=0"),
        ) is True
        assert "policy" in sent[-1]
    finally:
        startup_optimizer.update_policy(orig_pol)


@integration_seam("pc_optimizer_process_risk_gated_hitl")
def test_seam_17_pc_optimizer_risk_gated_cpu_memory_process_hitl():
    from fleet.api.router import router
    from fleet.core.process_optimizer import process_optimizer

    orig_pol = copy.deepcopy(process_optimizer.get_policy())
    handler, sent = _make_api_capture()
    try:
        assert router.dispatch_post(
            handler,
            "/api/optimizer/resources/policy",
            {"ram_warn_pct": orig_pol.get("ram_warn_pct", 80)},
        ) is True
        assert sent[-1]["status"] == "ok"

        assert router.dispatch_post(
            handler,
            "/api/optimizer/resources/auto_low_risk",
            {"dry_run": True},
        ) is True
        assert isinstance(sent[-1], dict)
    finally:
        process_optimizer.update_policy(orig_pol)


@integration_seam("pc_optimizer_windows_services_hitl_audit")
def test_seam_18_pc_optimizer_windows_services_hitl_policy_and_dry_run():
    from fleet.api.router import router
    from fleet.core.service_optimizer import service_optimizer

    orig_pol = copy.deepcopy(service_optimizer.get_policy())
    handler, sent = _make_api_capture()
    try:
        assert router.dispatch_post(
            handler,
            "/api/optimizer/services/policy",
            {"bloat_ram_warn_mb": orig_pol.get("bloat_ram_warn_mb", 150)},
        ) is True
        assert sent[-1]["status"] == "ok"

        assert router.dispatch_post(
            handler,
            "/api/optimizer/services/action",
            {"service_names": ["DiagTrack"], "action": "set_manual", "dry_run": True},
        ) is True
        assert isinstance(sent[-1], dict)
    finally:
        service_optimizer.update_policy(orig_pol)


@integration_seam("pc_optimizer_power_input_throttling_monitor")
def test_seam_19_pc_optimizer_power_input_and_throttling_diagnostics():
    from fleet.api.router import router

    handler, sent = _make_api_capture()
    assert router.dispatch_get(
        handler,
        "/api/optimizer/power/diagnostics",
        urllib.parse.urlparse("/api/optimizer/power/diagnostics?refresh=0"),
    ) is True
    assert isinstance(sent[-1], dict)
    assert "status" in sent[-1] or "power_source" in sent[-1] or "summary" in sent[-1]


@integration_seam("hyperscalers_gateway_and_dev_tools_detection")
def test_seam_20_hyperscalers_api_provider_catalog_and_dev_tools_detection():
    from fleet.api.router import router

    handler, sent = _make_api_capture()
    assert router.dispatch_get(
        handler,
        "/api/hyperscalers/providers",
        urllib.parse.urlparse("/api/hyperscalers/providers"),
    ) is True
    assert sent[-1]["status"] == "success"
    assert sent[-1]["count"] >= 4

    assert router.dispatch_get(
        handler,
        "/api/hyperscalers/dev_tools",
        urllib.parse.urlparse("/api/hyperscalers/dev_tools"),
    ) is True
    assert sent[-1]["status"] == "success"
    assert isinstance(sent[-1]["tools"], dict)


@integration_seam("tri_device_mobile_gateway_watch_and_vault")
def test_seam_21_tri_device_mobile_gateway_bearer_auth_and_agent():
    import fleet.server as srv
    from fleet.api.router import router

    td_manifest = srv.agent_registry.agents["tri_device"].get_ui_manifest()
    assert td_manifest["id"] == "tri_device"

    handler, sent = _make_api_capture()
    assert router.dispatch_get(
        handler,
        "/api/mobile/gateway/status",
        urllib.parse.urlparse("/api/mobile/gateway/status"),
    ) is True
    assert sent[-1]["status"] == "ok"
    assert sent[-1]["auth"]["token_configured"] is True


@integration_seam("remote_chat_telegram_whatsapp_bridge_seam")
def test_seam_22_remote_chat_telegram_whatsapp_simulation_and_unread_status():
    import fleet.server as srv
    from fleet.api.router import router

    rc_manifest = srv.agent_registry.agents["remote_chat"].get_ui_manifest()
    assert rc_manifest["id"] == "remote_chat"

    handler, sent = _make_api_capture()
    assert router.dispatch_post(
        handler,
        "/api/remote_chat/simulate",
        {"channel": "telegram", "sender_id": "isc_owner", "text": "/status", "enforce_allowlist": False},
    ) is True
    assert isinstance(sent[-1], dict)

    assert router.dispatch_get(
        handler,
        "/api/remote_chat/status",
        urllib.parse.urlparse("/api/remote_chat/status"),
    ) is True
    assert isinstance(sent[-1], dict)


@integration_seam("offline_wiki_fulltext_search_and_bundle")
def test_seam_23_offline_wiki_index_fulltext_search_and_agent():
    import fleet.server as srv
    from fleet.api.router import router

    wiki_manifest = srv.agent_registry.agents["wiki"].get_ui_manifest()
    assert wiki_manifest["id"] == "wiki"

    handler, sent = _make_api_capture()
    assert router.dispatch_get(
        handler,
        "/api/wiki/index",
        urllib.parse.urlparse("/api/wiki/index"),
    ) is True
    assert sent[-1]["status"] == "ok"

    assert router.dispatch_get(
        handler,
        "/api/wiki/search",
        urllib.parse.urlparse("/api/wiki/search?q=security&limit=5"),
    ) is True
    assert sent[-1]["status"] == "ok"


@integration_seam("local_llm_studio_pii_scrub_and_modelfile")
def test_seam_24_local_llm_studio_status_and_offline_modelfile_synthesis():
    import fleet.server as srv
    from fleet.api.router import router

    llm_manifest = srv.agent_registry.agents["local_llm"].get_ui_manifest()
    assert llm_manifest["id"] == "local_llm"

    handler, sent = _make_api_capture()
    assert router.dispatch_get(
        handler,
        "/api/local_llm/status",
        urllib.parse.urlparse("/api/local_llm/status"),
    ) is True
    assert isinstance(sent[-1], dict)

    assert router.dispatch_post(
        handler,
        "/api/local_llm/modelfile",
        {"base_model": "llama3.2:3b", "persona_name": "isc-chief-of-staff"},
    ) is True
    assert "FROM" in json.dumps(sent[-1])


@integration_seam("mcp_studio_and_fastmcp_dual_transport")
def test_seam_25_mcp_studio_and_fastmcp_http_tool_invocation():
    import fleet.server as srv
    from fleet.api.router import router

    mcp_manifest = srv.agent_registry.agents["mcp_studio"].get_ui_manifest()
    assert mcp_manifest["id"] == "mcp_studio"

    handler, sent = _make_api_capture()
    assert router.dispatch_get(
        handler,
        "/api/mcp_studio/status",
        urllib.parse.urlparse("/api/mcp_studio/status"),
    ) is True
    assert sent[-1]["status"] == "ok"

    assert router.dispatch_get(
        handler,
        "/api/mcp/tools",
        urllib.parse.urlparse("/api/mcp/tools"),
    ) is True
    assert sent[-1]["status"] == "ok"
    assert sent[-1]["count"] >= 20

    assert router.dispatch_post(
        handler,
        "/api/mcp/call",
        {"tool": "fleet_list_schedules", "arguments": {}},
    ) is True
    assert isinstance(sent[-1], dict)


@integration_seam("pr_review_governance_and_local_audit")
def test_seam_26_pr_review_governance_hub_local_audit():
    import fleet.server as srv
    from fleet.api.router import router

    pr_manifest = srv.agent_registry.agents["pr_review"].get_ui_manifest()
    assert pr_manifest["id"] == "pr_review"

    handler, sent = _make_api_capture()
    assert router.dispatch_get(
        handler,
        "/api/pr_review/governance",
        urllib.parse.urlparse("/api/pr_review/governance?refresh=0"),
    ) is True
    assert sent[-1]["status"] == "ok"
    assert "governance" in sent[-1]


@integration_seam("agent_studio_document_extractor_and_playbooks")
def test_seam_27_agent_studio_document_analysis_blueprints_and_playbooks():
    from fleet.api.router import router

    handler, sent = _make_api_capture()
    assert router.dispatch_get(
        handler,
        "/api/studio/blueprints",
        urllib.parse.urlparse("/api/studio/blueprints"),
    ) is True
    assert isinstance(sent[-1], dict)

    assert router.dispatch_post(
        handler,
        "/api/studio/documents/analyze",
        {
            "filename": "insurance_renewal_notice.txt",
            "text_content": "Policy #998877 Vehicle Insurance Renewal due on 2027-01-15 for Rs. 12,400.",
            "provider": "local_heuristic",
        },
    ) is True
    assert isinstance(sent[-1], dict)

    assert router.dispatch_get(
        handler,
        "/api/playbooks",
        urllib.parse.urlparse("/api/playbooks"),
    ) is True
    assert isinstance(sent[-1], dict)


@integration_seam("multimodal_recorder_cognitive_mind_and_healer")
def test_seam_28_multimodal_recorder_cognitive_fleet_mind_and_proactive_auto_healer():
    from fleet.api.router import router

    handler, sent = _make_api_capture()
    assert router.dispatch_post(
        handler,
        "/api/studio/recorder/recommend_modality",
        {"requirement": "Automate downloading monthly invoice PDF from web portal", "needs_strict_headless": True},
    ) is True
    assert isinstance(sent[-1], dict)

    assert router.dispatch_get(
        handler,
        "/api/studio/recorder/status",
        urllib.parse.urlparse("/api/studio/recorder/status?limit=5"),
    ) is True
    assert isinstance(sent[-1], dict)

    assert router.dispatch_get(
        handler,
        "/api/mind/status",
        urllib.parse.urlparse("/api/mind/status"),
    ) is True
    assert isinstance(sent[-1], dict)

    assert router.dispatch_get(
        handler,
        "/api/diagnostics/log-analysis",
        urllib.parse.urlparse("/api/diagnostics/log-analysis"),
    ) is True
    assert sent[-1]["status"] == "success"


@integration_seam("proactive_guardian_four_pillar_self_heal")
def test_seam_29_proactive_guardian_four_pillar_self_healing_and_voice():
    from fleet.api.router import router
    from fleet.api.settings_api import post_voice_converse_endpoint

    handler, sent = _make_api_capture()
    assert router.dispatch_post(
        handler,
        "/api/guardian/sweep",
        {"auto_fix_low_risk": False, "trigger": "integration_seam"},
    ) is True
    assert sent[-1]["status"] == "ok"
    assert "pillar_scores" in sent[-1]
    assert set(sent[-1]["pillar_scores"].keys()) == {
        "paf_core",
        "agents_and_integrations",
        "agent_outcomes",
        "laptop_health",
    }

    assert router.dispatch_get(
        handler,
        "/api/guardian/status",
        urllib.parse.urlparse("/api/guardian/status"),
    ) is True
    assert sent[-1]["status"] == "ok"

    post_voice_converse_endpoint(handler, {"transcript": "Mahadev run proactive guardian"})
    assert sent[-1]["status"] == "ok"
    assert sent[-1]["normalized_command"] == "guardian:sweep"
    assert sent[-1]["tokens_used"] == 0


@integration_seam("sdd_engine_cpg_gnn_rl_hooks_and_weekly_legal_gate")
def test_seam_30_sdd_engine_cpg_gnn_rl_hooks_and_weekly_legal_gate():
    import fleet.server as srv  # noqa: F401
    from fleet.api.router import router
    from fleet.api.settings_api import post_voice_converse_endpoint

    handler, sent = _make_api_capture()

    assert router.dispatch_get(
        handler,
        "/api/sdd/status",
        urllib.parse.urlparse("/api/sdd/status"),
    ) is True
    assert sent[-1]["status"] == "ok"
    assert sent[-1]["native_backend"] in ("rust_native_pyo3", "python_fallback")

    assert router.dispatch_post(
        handler,
        "/api/sdd/analyze",
        {"rel_path": "fleet/core/logger.py"},
    ) is True
    assert sent[-1]["status"] == "ok"
    assert "gnn_risk" in sent[-1]

    assert router.dispatch_get(
        handler,
        "/api/sdd/metrics",
        urllib.parse.urlparse("/api/sdd/metrics"),
    ) is True
    assert sent[-1]["status"] == "ok"
    assert len(sent[-1]["lead_indicators"]) == 8
    assert len(sent[-1]["lag_indicators"]) == 8

    assert router.dispatch_get(
        handler,
        "/api/legal/status",
        urllib.parse.urlparse("/api/legal/status"),
    ) is True
    assert sent[-1]["status"] == "ok"
    assert "disclaimer_sha256" in sent[-1]

    assert router.dispatch_post(
        handler,
        "/api/legal/acknowledge",
        {"accepted": True, "client_surface": "isc_seam_30"},
    ) is True
    assert sent[-1]["is_valid"] is True

    post_voice_converse_endpoint(handler, {"transcript": "Mahadev check SDD status"})
    assert sent[-1]["status"] == "ok"
    assert sent[-1]["normalized_command"] == "sdd:status"
    assert sent[-1]["tokens_used"] == 0

    assert router.dispatch_get(
        handler,
        "/api/sdd/visualize",
        urllib.parse.urlparse("/api/sdd/visualize?rel_path=fleet/sdd/spec_engine.py"),
    ) is True
    assert sent[-1]["status"] == "ok"
    assert "cpg_graph" in sent[-1] and "gnn_visual" in sent[-1] and "rl_visual" in sent[-1]

    post_voice_converse_endpoint(handler, {"transcript": "Mahadev visualize CPG and GNN graphs"})
    assert sent[-1]["status"] == "ok"
    assert sent[-1]["normalized_command"] == "sdd:visualize"
    assert sent[-1]["tokens_used"] == 0

    assert router.dispatch_get(
        handler,
        "/api/sdd/github/status",
        urllib.parse.urlparse("/api/sdd/github/status"),
    ) is True
    assert sent[-1]["status"] == "ok"
    assert "go_live_pillars" in sent[-1]

    assert router.dispatch_get(
        handler,
        "/api/sdd/dossier",
        urllib.parse.urlparse("/api/sdd/dossier"),
    ) is True
    assert sent[-1]["status"] == "ok"
    assert sent[-1]["governance_model"] == "zero_midstream_hitl_single_pre_commit_signoff"
    assert "batch_queue" in sent[-1]

    assert router.dispatch_get(
        handler,
        "/api/sdd/batch/status",
        urllib.parse.urlparse("/api/sdd/batch/status"),
    ) is True
    assert sent[-1]["status"] == "ok"
    assert sent[-1]["commit_cadence_mode"] in ("manual_batch", "per_spec")

    post_voice_converse_endpoint(handler, {"transcript": "Mahadev show SDD batch queue status"})
    assert sent[-1]["status"] == "ok"
    assert sent[-1]["normalized_command"] == "sdd:batch_status"
    assert sent[-1]["tokens_used"] == 0

    assert router.dispatch_get(
        handler,
        "/api/sdd/github/issues_projects",
        urllib.parse.urlparse("/api/sdd/github/issues_projects"),
    ) is True
    assert sent[-1]["status"] == "ok"
    assert sent[-1]["feature_mapping"]["total_features"] == 14

    post_voice_converse_endpoint(handler, {"transcript": "Mahadev show GitHub Issues and Projects SDD board"})
    assert sent[-1]["status"] == "ok"
    assert sent[-1]["normalized_command"] == "sdd:issues_projects"
    assert sent[-1]["tokens_used"] == 0

    assert router.dispatch_get(
        handler,
        "/api/observability/token_efficiency",
        urllib.parse.urlparse("/api/observability/token_efficiency"),
    ) is True
    assert sent[-1]["status"] == "ok"
    assert "token_efficiency_rate_pct" in sent[-1]

    post_voice_converse_endpoint(handler, {"transcript": "Mahadev how many tokens has PAF saved and spent"})
    assert sent[-1]["status"] == "ok"
    assert sent[-1]["normalized_command"] == "observability:token_efficiency"
    assert sent[-1]["tokens_used"] == 0

    assert router.dispatch_get(
        handler,
        "/api/backlog/fasttrack/plan",
        urllib.parse.urlparse("/api/backlog/fasttrack/plan"),
    ) is True
    assert sent[-1]["status"] == "ok"
    assert "waves" in sent[-1]

    post_voice_converse_endpoint(handler, {"transcript": "Mahadev fast-track backlog changes with CPG GNN and RL"})
    assert sent[-1]["status"] == "ok"
    assert sent[-1]["normalized_command"] == "backlog:fasttrack"
    assert sent[-1]["tokens_used"] == 0

    assert router.dispatch_get(
        handler,
        "/api/sdd/github/security_quality",
        urllib.parse.urlparse("/api/sdd/github/security_quality"),
    ) is True
    assert sent[-1]["status"] == "ok"
    assert sent[-1]["total_pillars"] == 7

    post_voice_converse_endpoint(handler, {"transcript": "Mahadev check GitHub security and quality before consolidated commit"})
    assert sent[-1]["status"] == "ok"
    assert sent[-1]["normalized_command"] == "sdd:security_quality"
    assert sent[-1]["tokens_used"] == 0

    post_voice_converse_endpoint(handler, {"transcript": "Mahadev check GitHub pipelines and online issues"})
    assert sent[-1]["status"] == "ok"
    assert sent[-1]["normalized_command"] == "sdd:github_status"
    assert sent[-1]["tokens_used"] == 0

    assert router.dispatch_get(
        handler,
        "/api/sdd/github/capabilities",
        urllib.parse.urlparse("/api/sdd/github/capabilities"),
    ) is True
    assert sent[-1]["status"] == "ok"
    assert sent[-1]["compliance_pct"] == 100.0

    assert router.dispatch_get(
        handler,
        "/api/sdd/github/sarif",
        urllib.parse.urlparse("/api/sdd/github/sarif"),
    ) is True
    assert sent[-1]["version"] == "2.1.0"

    assert router.dispatch_post(
        handler,
        "/api/backlog/github_sync",
        {"mode": "manifest_only", "live_network": False},
    ) is True
    assert sent[-1]["status"] == "ok"

    post_voice_converse_endpoint(handler, {"transcript": "Mahadev sync backlog with GitHub and show who is working on what"})
    assert sent[-1]["status"] == "ok"
    assert sent[-1]["normalized_command"] == "backlog:github_sync"
    assert sent[-1]["tokens_used"] == 0

    assert router.dispatch_get(
        handler,
        "/api/sdd/compliance_matrix",
        urllib.parse.urlparse("/api/sdd/compliance_matrix"),
    ) is True
    assert sent[-1]["status"] == "ok"
    assert sent[-1]["assurance_score_pct"] == 100.0

    post_voice_converse_endpoint(handler, {"transcript": "Mahadev check PII PCI PHI data compliance and security test matrix"})
    assert sent[-1]["status"] == "ok"
    assert sent[-1]["normalized_command"] == "sdd:compliance_matrix"
    assert sent[-1]["tokens_used"] == 0

    assert router.dispatch_get(
        handler,
        "/api/sdd/biverify",
        urllib.parse.urlparse("/api/sdd/biverify?spec_id=SDD-BIVERIFY-009"),
    ) is True
    assert sent[-1]["status"] == "ok"
    assert sent[-1]["all_passed"] is True

    post_voice_converse_endpoint(handler, {"transcript": "Mahadev verify LLR against HLR and HLD against LLD"})
    assert sent[-1]["status"] == "ok"
    assert sent[-1]["normalized_command"] == "sdd:biverify"
    assert sent[-1]["tokens_used"] == 0


@integration_seam("voice_turbo_complexity_router_to_antigravity_stream")
def test_seam_31_voice_turbo_complexity_router_to_antigravity_stream():
    import io
    import fleet.server as srv  # noqa: F401
    from fleet.api.router import router
    from fleet.api.settings_api import post_voice_converse_endpoint

    handler, sent = _make_api_capture()
    handler.wfile = io.BytesIO()
    handler.send_response = lambda code: None
    handler.send_header = lambda k, v: None
    handler._send_security_headers = lambda *a, **kw: None
    handler.end_headers = lambda: None

    # 1. Mahadev Voice open-ended prompt attaches real context-aware voice_turbo_routing metadata
    post_voice_converse_endpoint(
        handler,
        {
            "transcript": "Explain why connection pooling reduces latency in two sentences",
            "routing_mode": "antigravity",
        },
    )
    assert sent[-1]["status"] == "ok"
    assert isinstance(sent[-1].get("voice_turbo_routing"), dict)
    assert sent[-1]["voice_turbo_routing"]["tier"] == "FAST_VOICE"

    # 2. Single-hop streaming API (/api/voice/antigravity_stream) executes end-to-end without mocks
    assert router.dispatch_post(
        handler,
        "/api/voice/antigravity_stream",
        {
            "transcript": "Explain why connection pooling reduces latency in two sentences",
            "context_messages": [],
            "active_tab": "antigravity",
            "concise_mode": True,
        },
    ) is True
    lines = [json.loads(ln) for ln in handler.wfile.getvalue().decode("utf-8").splitlines() if ln.strip()]
    assert lines[0]["type"] == "route"
    assert lines[-1]["type"] == "done"
    assert lines[-1]["status"] == "ok"

    # 3. Single-hop fast JSON API (/api/voice/antigravity_fast) hits semantic voice cache & status API works
    assert router.dispatch_post(
        handler,
        "/api/voice/antigravity_fast",
        {"transcript": "Explain why connection pooling reduces latency in two sentences"},
    ) is True
    assert sent[-1]["status"] == "ok"
    assert sent[-1]["cache_hit"] is True

    assert router.dispatch_get(
        handler,
        "/api/voice/turbo/status",
        urllib.parse.urlparse("/api/voice/turbo/status"),
    ) is True
    assert sent[-1]["status"] == "ok"


# ===========================================================================
# META-TESTS: Anti-Mocking Enforcement & Automatic Feature-Domain Parity Guard
# ===========================================================================

def test_integration_seam_tracker_rejects_mocked_out_boundaries():
    """Meta-test proving that mocking out a required subsystem fails ISC verification (<100%)."""
    tracker = IntegrationSeamTracker()
    tracker.record_execution(
        ("mahadev_voice_to_skydive_copilot",),
        test_name="fake_mocked_test",
        touched_modules={"fleet.api.settings_api"},  # Missing omnibar_dispatcher, skydive_engine, skydive_api!
        passed=True,
        duration_ms=1.0,
    )
    rep = tracker.build_report(min_isc_pct=100.0)
    assert rep["status"] == "FAIL"
    seam_rec = next(s for s in rep["seams"] if s["seam_id"] == "mahadev_voice_to_skydive_copilot")
    assert seam_rec["verified"] is False
    assert seam_rec["status"] == "UNVERIFIED_MOCKED"


def test_fleet_feature_domain_discovery_finds_all_13_apis_and_13_agents():
    """Meta-test proving dynamic filesystem discovery audits every API router and agent package on disk."""
    discovered = discover_fleet_feature_domains()
    assert len(discovered["api_modules"]) >= 13
    assert len(discovered["agent_modules"]) >= 13
    assert "fleet.api.email_api" in discovered["api_modules"]
    assert "fleet.api.skydive_api" in discovered["api_modules"]
    assert "fleet.agents.wiki.agent" in discovered["agent_modules"]
    assert "fleet.agents.remote_chat.agent" in discovered["agent_modules"]
