"""
Tests for authoritative Antigravity CLI (`agy.exe`) model auto-sync, binary-update watcher,
retired model deprecation & active_model auto-migration, reactive self-healing retry,
periodic daemon trigger, and Dashboard API controls.
"""

import copy
import json
import subprocess
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest


SAMPLE_AGY_V16_MODELS_STDOUT = """Fetching available models...
gemini-4-neon-high\tGemini 4 Neon (High)
gemini-4-neon-xhigh\tGemini 4 Neon (XHigh)
gemini-4-neon-medium\tGemini 4 Neon (Medium)
gemini-4-neon-low\tGemini 4 Neon (Low)
gemini-4-carbon-medium\tGemini 4 Carbon (Medium)
gemini-4-carbon-high\tGemini 4 Carbon (High)
gemini-4-carbon-low\tGemini 4 Carbon (Low)
gemini-4-hydrogen-high\tGemini 4 Hydrogen (High)
gemini-4-hydrogen-xhigh\tGemini 4 Hydrogen (XHigh)
gemini-4-hydrogen-medium\tGemini 4 Hydrogen (Medium)
gemini-4-hydrogen-low\tGemini 4 Hydrogen (Low)
gemini-pro-orchestrator-neon\tOrchestrator (Neon)
gemini-pro-orchestrator\tOrchestrator (Carbon)
claude-opus-5-5-low\tClaude Opus 5.5 (Low)
claude-opus-5-5-medium\tClaude Opus 5.5 (Medium)
claude-opus-5-5-high\tClaude Opus 5.5 (High)
claude-sonnet-5-5-low\tClaude Sonnet 5.5 (Low)
claude-sonnet-5-5-medium\tClaude Sonnet 5.5 (Medium)
claude-sonnet-5-5-high\tClaude Sonnet 5.5 (High)
"""


@pytest.fixture(autouse=True)
def _restore_agy_model_globals():
    """Restores module-level model catalogs after each test so tests remain isolated."""
    import fleet.core.antigravity_mirror as agm

    orig_models = copy.deepcopy(agm.AVAILABLE_MODELS)
    orig_dyn_ids = set(agm._DYNAMIC_AGY_MODEL_IDS)
    orig_dyn_order = list(agm._DYNAMIC_AGY_MODEL_ORDER)
    orig_sync_state = copy.deepcopy(agm._AGY_MODELS_SYNC_STATE)
    orig_ide_sync = copy.deepcopy(agm._IDE_SESSION_SYNC_STATE)
    orig_last_ts = agm._AGY_MODELS_LAST_SYNC_TS
    orig_hydrated = agm._AGY_MODELS_HYDRATED
    orig_active = agm.db.get_setting("active_model", "gemini-3.8-flash-high")
    orig_effort = agm.db.get_setting("active_thinking_effort", "")
    orig_follow = agm.db.get_setting("antigravity_follow_ide_model", "true")
    orig_interval = agm.db.get_setting("antigravity_model_sync_interval_hours", "4")
    try:
        yield
    finally:
        agm.AVAILABLE_MODELS[:] = orig_models
        agm._DYNAMIC_AGY_MODEL_IDS.clear()
        agm._DYNAMIC_AGY_MODEL_IDS.update(orig_dyn_ids)
        agm._DYNAMIC_AGY_MODEL_ORDER[:] = orig_dyn_order
        agm._AGY_MODELS_SYNC_STATE.clear()
        agm._AGY_MODELS_SYNC_STATE.update(orig_sync_state)
        agm._IDE_SESSION_SYNC_STATE.clear()
        agm._IDE_SESSION_SYNC_STATE.update(orig_ide_sync)
        agm._AGY_MODELS_LAST_SYNC_TS = orig_last_ts
        agm._AGY_MODELS_HYDRATED = orig_hydrated
        agm.db.set_setting("active_model", orig_active or "gemini-3.8-flash-high")
        agm.db.set_setting("active_thinking_effort", orig_effort or "")
        agm.db.set_setting("antigravity_follow_ide_model", orig_follow or "true")
        agm.db.set_setting("antigravity_model_sync_interval_hours", orig_interval or "4")


def test_parse_agy_models_output_tsv_and_json():
    from fleet.core.antigravity_mirror import _parse_agy_models_output

    parsed = _parse_agy_models_output(SAMPLE_AGY_V16_MODELS_STDOUT)
    assert len(parsed) == 19
    assert parsed[0] == ("gemini-4-neon-high", "Gemini 4 Neon (High)")
    assert ("gemini-pro-orchestrator-neon", "Orchestrator (Neon)") in parsed
    assert ("claude-sonnet-5-5-high", "Claude Sonnet 5.5 (High)") in parsed

    # JSON format future-proofing
    json_payload = json.dumps({"models": [{"id": "gemini-5-nova-high", "name": "Gemini 5 Nova (High)"}]})
    parsed_json = _parse_agy_models_output(json_payload)
    assert parsed_json == [("gemini-5-nova-high", "Gemini 5 Nova (High)")]


def test_authoritative_sync_deprecates_retired_and_migrates_active_model(tmp_path):
    import fleet.core.antigravity_mirror as agm
    from fleet.core.hyperscalers import _normalize_agy_cli_model

    fake_agy = tmp_path / "agy.exe"
    fake_agy.write_bytes(b"fake-agy-binary-v16")
    agm.db.set_setting("active_model", "gemini-4-argon-medium")

    mock_proc = subprocess.CompletedProcess(
        args=[str(fake_agy), "models"],
        returncode=0,
        stdout=SAMPLE_AGY_V16_MODELS_STDOUT,
        stderr="",
    )

    with patch.object(agm, "_get_agy_binary_stat", return_value=(fake_agy, 1797500000.0, 12345)), \
         patch.object(agm.subprocess, "run", return_value=mock_proc):
        agm.sync_antigravity_cli_models(blocking=True, force=True, trigger="unit_test")

    # Active retired model `gemini-4-argon-medium` must auto-migrate to `gemini-4-neon-medium`
    assert agm.get_active_model() == "gemini-4-neon-medium"
    state = agm.get_antigravity_model_sync_state()
    assert state["live_verified"] is True
    assert state["live_model_count"] == 19
    assert state["migrated_from"] == "gemini-4-argon-medium"
    assert state["migrated_to"] == "gemini-4-neon-medium"

    # Retired Antigravity models must be unavailable and hidden from dropdown
    argon_med = next(m for m in agm.AVAILABLE_MODELS if m["id"] == "gemini-4-argon-medium")
    flash_high = next(m for m in agm.AVAILABLE_MODELS if m["id"] == "gemini-3.8-flash-high")
    neon_high = next(m for m in agm.AVAILABLE_MODELS if m["id"] == "gemini-4-neon-high")
    assert argon_med["available"] is False and argon_med["hidden_in_menu"] is True
    assert flash_high["available"] is False and flash_high["hidden_in_menu"] is True
    assert neon_high["available"] is True and neon_high["hidden_in_menu"] is False

    # _normalize_agy_cli_model must translate retired IDs to live-verified IDs automatically
    assert _normalize_agy_cli_model("gemini-4-argon-medium") == "gemini-4-neon-medium"
    assert _normalize_agy_cli_model("gemini-3.8-flash-low") == "gemini-4-carbon-low"
    assert _normalize_agy_cli_model("gemini-pro-orchestrator-neon") == "gemini-pro-orchestrator-neon"


def test_binary_update_mtime_triggers_immediate_resync_inside_ttl(tmp_path, monkeypatch):
    import fleet.core.antigravity_mirror as agm

    monkeypatch.delenv("FLEET_TEST_MODE", raising=False)
    fake_agy = tmp_path / "agy.exe"
    fake_agy.write_bytes(b"v1.6.0")

    # Simulate already synced 10 seconds ago with old binary mtime
    agm._AGY_MODELS_LAST_SYNC_TS = 9_999_999_999.0  # Far in future -> TTL NOT expired
    agm._AGY_MODELS_SYNC_STATE["agy_exe_mtime"] = 1000.0
    agm._AGY_MODELS_SYNC_STATE["agy_exe_size"] = 100
    agm._AGY_MODELS_HYDRATED = True

    mock_proc = subprocess.CompletedProcess(
        args=[str(fake_agy), "models"],
        returncode=0,
        stdout="gemini-4-neon-high\tGemini 4 Neon (High)\n",
        stderr="",
    )

    with patch.object(agm, "_get_agy_binary_stat", return_value=(fake_agy, 2000.0, 200)), \
         patch.object(agm.subprocess, "run", return_value=mock_proc) as mock_run:
        agm.sync_antigravity_cli_models(blocking=True, force=False, trigger="ttl")

    assert mock_run.called
    assert agm._AGY_MODELS_SYNC_STATE["last_trigger"] == "binary_updated"
    assert "gemini-4-neon-high" in agm._DYNAMIC_AGY_MODEL_IDS


def test_reactive_self_healing_retries_rejected_model_automatically(tmp_path):
    import fleet.core.antigravity_mirror as agm

    fake_agy = tmp_path / "agy.exe"
    fake_agy.write_bytes(b"agy")
    agm._agy_cb_record_success()
    agm._AGY_MODELS_HYDRATED = True  # Test cold un-synced start before reactive self-heal

    err_text = (
        'invalid model selection (--model "gemini-4-argon-medium" --effort ""): '
        "model gemini-4-argon-medium is not recognized as a known model or custom model in settings Available models: "
    )
    first_fail = subprocess.CompletedProcess(
        args=[str(fake_agy)],
        returncode=1,
        stdout=json.dumps({"event": "result", "result": {"status": "ERROR", "error": err_text}}),
        stderr=err_text,
    )
    second_ok = subprocess.CompletedProcess(
        args=[str(fake_agy)],
        returncode=0,
        stdout=json.dumps({
            "event": "result",
            "result": {"status": "OK", "response": "Healed live response!", "conversation_id": "conv-heal-1"},
        }),
        stderr="",
    )
    models_proc = subprocess.CompletedProcess(
        args=[str(fake_agy), "models"],
        returncode=0,
        stdout=SAMPLE_AGY_V16_MODELS_STDOUT,
        stderr="",
    )

    captured_cmds = []

    def _fake_managed(stdin_cmd, **kwargs):
        captured_cmds.append(list(stdin_cmd))
        return first_fail if len(captured_cmds) == 1 else second_ok

    with patch.object(agm, "_get_agy_binary_stat", return_value=(fake_agy, 1797500000.0, 12345)), \
         patch.object(agm.subprocess, "run", return_value=models_proc), \
         patch.object(agm, "_run_agy_subprocess_managed", side_effect=_fake_managed), \
         patch.dict("os.environ", {"USERPROFILE": str(tmp_path), "HOME": str(tmp_path), "FLEET_TEST_MODE": "0"}):
        # Ensure ~/.gemini/bin/agy(.exe) resolves to fake binary on both Windows and Linux POSIX CI
        gemini_bin = tmp_path / ".gemini" / "bin"
        gemini_bin.mkdir(parents=True, exist_ok=True)
        (gemini_bin / "agy.exe").write_bytes(b"agy")
        (gemini_bin / "agy").write_bytes(b"agy")

        res = agm._execute_agy_or_fallback(
            prompt_text="Check status",
            model="gemini-4-argon-medium",
            voice_origin=True,
        )

    assert isinstance(res, dict) and res.get("status") == "success"
    assert res.get("text") == "Healed live response!"
    assert len(captured_cmds) == 2
    assert "gemini-4-argon-medium" in captured_cmds[0]
    assert "gemini-4-neon-medium" in captured_cmds[1]
    assert agm.get_active_model() == "gemini-4-neon-medium"


def test_reactive_self_healing_omits_model_flag_when_live_catalog_empty(tmp_path):
    """If `agy models` returns empty during an outage, self-heal retries WITHOUT --model to use agy default."""
    from fleet.core.hyperscalers import HyperscalerGateway
    import fleet.core.antigravity_mirror as agm

    fake_agy = tmp_path / "agy.exe"
    fake_agy.write_bytes(b"agy")

    calls = []

    def _fake_run(cmd, **kwargs):
        calls.append(list(cmd))
        if len(cmd) >= 2 and cmd[1] == "models":
            return subprocess.CompletedProcess(cmd, 0, stdout="Fetching available models...\n", stderr="")
        if "--model" in cmd:
            return subprocess.CompletedProcess(
                cmd,
                1,
                stdout="",
                stderr='invalid model selection (--model "gemini-4-argon-medium"): Available models: ',
            )
        return subprocess.CompletedProcess(
            cmd,
            0,
            stdout=json.dumps({"event": "result", "result": {"response": "Default model worked!"}}),
            stderr="",
        )

    gw = HyperscalerGateway()
    with patch("fleet.core.hyperscalers._get_antigravity_cli_path", return_value=str(fake_agy)), \
         patch("fleet.core.hyperscalers.subprocess.run", side_effect=_fake_run), \
         patch.object(agm, "_get_agy_binary_stat", return_value=(fake_agy, 1797500000.0, 12345)), \
         patch.object(agm.subprocess, "run", side_effect=_fake_run):
        res = gw._call_antigravity_cli("Say hello", model="gemini-4-argon-medium")

    assert res["status"] == "SUCCESS"
    assert res["text"] == "Default model worked!"
    # Final retry omitted --model so agy.exe fell back to its signed-in default
    cli_turns = [c for c in calls if "models" not in c]
    assert len(cli_turns) == 2
    assert "--model" in cli_turns[0]
    assert "--model" not in cli_turns[1]


def test_sync_interval_clamping_and_api_endpoint(tmp_path):
    import fleet.core.antigravity_mirror as agm
    from fleet.api.antigravity_api import get_models, post_models_sync

    assert agm.set_antigravity_model_sync_interval(0.1) == 0.5
    assert agm.set_antigravity_model_sync_interval(999.0) == 168.0
    assert agm.set_antigravity_model_sync_interval(6.0) == 6.0

    fake_agy = tmp_path / "agy.exe"
    fake_agy.write_bytes(b"agy")
    models_proc = subprocess.CompletedProcess(
        args=[str(fake_agy), "models"],
        returncode=0,
        stdout=SAMPLE_AGY_V16_MODELS_STDOUT,
        stderr="",
    )

    sent = []
    handler = MagicMock()
    handler._send_json.side_effect = lambda payload: sent.append(payload)

    with patch.object(agm, "_get_agy_binary_stat", return_value=(fake_agy, 1797500000.0, 12345)), \
         patch.object(agm.subprocess, "run", return_value=models_proc):
        post_models_sync(handler, {"sync_interval_hours": 12, "sync_now": True})

    assert len(sent) == 1
    assert sent[0]["status"] == "success"
    assert sent[0]["sync_state"]["live_model_count"] == 19
    assert sent[0]["sync_state"]["sync_interval_hours"] == 12.0

    sent.clear()
    import urllib.parse
    get_models(handler, urllib.parse.urlparse("/api/antigravity/models"))
    assert "sync_state" in sent[0]
    assert sent[0]["sync_state"]["live_model_count"] == 19


def test_thinking_effort_families_clamping_and_orchestrator_flags(tmp_path):
    import fleet.core.antigravity_mirror as agm
    from fleet.api.antigravity_api import post_models

    fake_agy = tmp_path / "agy.exe"
    fake_agy.write_bytes(b"agy")
    models_proc = subprocess.CompletedProcess([str(fake_agy), "models"], 0, stdout=SAMPLE_AGY_V16_MODELS_STDOUT, stderr="")

    with patch.object(agm, "_get_agy_binary_stat", return_value=(fake_agy, 1797500000.0, 12345)), \
         patch.object(agm.subprocess, "run", return_value=models_proc):
        agm.sync_antigravity_cli_models(blocking=True, force=True, trigger="unit_test")

    # 1. Gemini 4 Carbon supports Low, Medium, High (NOT XHigh)
    agm.set_active_model("gemini-4-carbon-medium")
    assert agm.get_active_thinking_effort() == "Medium"
    res_carbon = agm.resolve_model_and_effort("gemini-4-carbon-medium")
    assert res_carbon["supported_efforts"] == ["Low", "Medium", "High"]
    assert res_carbon["cli_args_preview"] == "--model gemini-4-carbon-medium"

    # Switching Carbon to High switches active_model atomically to gemini-4-carbon-high
    switched = agm.set_active_thinking_effort("High")
    assert switched["model_id"] == "gemini-4-carbon-high"
    assert agm.get_active_model() == "gemini-4-carbon-high"
    assert agm.get_active_thinking_effort() == "High"

    # Requesting unsupported XHigh on Carbon NEVER invents gemini-4-carbon-xhigh; clamps safely to High!
    clamped = agm.set_active_thinking_effort("XHigh")
    assert clamped["model_id"] == "gemini-4-carbon-high"
    assert clamped["clamped_from"] == "XHigh"

    # 2. Orchestrator (Neon) is non-inline and passes explicit --effort when non-Auto
    agm.set_active_model("gemini-pro-orchestrator-neon")
    assert agm.get_active_thinking_effort() == "Auto"
    orch_high = agm.set_active_thinking_effort("High")
    assert orch_high["model_id"] == "gemini-pro-orchestrator-neon"
    assert orch_high["effort_cli_flag"] == "high"
    assert orch_high["cli_args_preview"] == "--model gemini-pro-orchestrator-neon --effort high"

    # 3. API POST /api/antigravity/models supports effort-only switch
    sent = []
    handler = MagicMock()
    handler._send_json.side_effect = lambda p: sent.append(p)
    agm.set_active_model("gemini-4-neon-medium")
    post_models(handler, {"effort": "XHigh"})
    assert sent[-1]["status"] == "success"
    assert sent[-1]["model"] == "gemini-4-neon-xhigh"
    assert sent[-1]["active_effort"] == "XHigh"


def test_realtime_ide_transcript_two_way_model_and_effort_sync(tmp_path, monkeypatch):
    import fleet.core.antigravity_mirror as agm

    fake_agy = tmp_path / "agy.exe"
    fake_agy.write_bytes(b"agy")
    models_proc = subprocess.CompletedProcess([str(fake_agy), "models"], 0, stdout=SAMPLE_AGY_V16_MODELS_STDOUT, stderr="")
    with patch.object(agm, "_get_agy_binary_stat", return_value=(fake_agy, 1797500000.0, 12345)), \
         patch.object(agm.subprocess, "run", return_value=models_proc):
        agm.sync_antigravity_cli_models(blocking=True, force=True, trigger="unit_test")

    agm.set_active_model("gemini-4-neon-high", manual_override=False)
    agm.set_follow_ide_model_enabled(True)

    # Create mock active transcript where user switched Model Selection in IDE to Gemini Carbon (Medium)
    brain_session = tmp_path / "brain" / "sess-sync-99" / ".system_generated" / "logs"
    brain_session.mkdir(parents=True, exist_ok=True)
    t_file = brain_session / "transcript.jsonl"
    steps = [
        {
            "step_index": 10,
            "source": "MODEL",
            "type": "PLANNER_RESPONSE",
            "model": "gemini-4-neon-high",
            "content": "Earlier response on Neon High.",
            "created_at": "2026-12-20T05:00:00Z",
        },
        {
            "step_index": 11,
            "source": "USER_EXPLICIT",
            "type": "USER_INPUT",
            "content": (
                "<USER_REQUEST>Check sync</USER_REQUEST>\n"
                "<USER_SETTINGS_CHANGE>\n"
                "The user changed setting `Model Selection` from Gemini Neon (High) to Gemini Carbon (Medium).\n"
                "</USER_SETTINGS_CHANGE>"
            ),
            "created_at": "2026-12-20T05:06:15Z",
        },
        {
            "step_index": 12,
            "source": "MODEL",
            "type": "PLANNER_RESPONSE",
            "model": "gemini-4-carbon-medium",
            "content": "Now responding on Carbon Medium.",
            "created_at": "2026-12-20T05:07:00Z",
        },
    ]
    t_file.write_text("\n".join(json.dumps(s) for s in steps) + "\n", encoding="utf-8")

    monkeypatch.setenv("FLEET_TEST_MODE", "0")
    with patch.object(agm, "get_active_transcript_path", return_value=t_file):
        parsed = agm.parse_transcript(limit=20)

    assert parsed["status"] == "success"
    # AFCC automatically followed the IDE session switch to gemini-4-carbon-medium!
    assert parsed["active_model"] == "gemini-4-carbon-medium"
    assert parsed["active_effort"] == "Medium"
    assert agm.get_active_model() == "gemini-4-carbon-medium"
    assert parsed["ide_sync"]["in_sync_with_ide"] is True
    assert parsed["ide_sync"]["ide_model_id"] == "gemini-4-carbon-medium"

    # Per-turn assistant messages preserve the exact LLM & effort that generated each turn!
    assistant_msgs = [m for m in parsed["messages"] if m["role"] == "assistant"]
    assert assistant_msgs[0]["model"] == "gemini-4-neon-high"
    assert assistant_msgs[0]["effort"] == "High"
    assert assistant_msgs[1]["model"] == "gemini-4-carbon-medium"
    assert assistant_msgs[1]["effort"] == "Medium"

