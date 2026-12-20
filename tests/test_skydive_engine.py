"""
Comprehensive tests for AFCC Skydive Engine & API (OpenAI Skydive Best Practices for Windows):
  1. Pure-stdlib PNG encoder & 8x8 perceptual luma differential frame skipping
  2. Two-tier synchronous safety probes (sensitive window blocker, destructive commands, PII/secret
     typing filter, critical hotkeys, app denylist, velocity & session budget guardrails)
  3. 4 Speed/Execution profiles (Tutor overlay conversion, Eco, Default HITL, Fastest Turbo Batch)
  4. Instant Human Takeover detection (>28px physical mouse displacement) & Double-Escape kill switch
  5. Interactive visual overlay lifecycle (add/list/clear)
  6. Unified Voice+Text directives, HITL Approve/Reject, REST API & Mahadev Omnibar voice routing
"""

from unittest.mock import MagicMock
import urllib.parse

import pytest


def test_png_encoder_and_perceptual_frame_diff():
    from fleet.core.skydive_engine import (
        _encode_rgb_to_png,
        compute_frame_diff_ratio,
        compute_luma_grid_signature,
    )

    w, h = 32, 16
    solid_dark = bytes([10, 20, 30] * (w * h))
    solid_bright = bytes([240, 245, 250] * (w * h))

    png = _encode_rgb_to_png(solid_dark, w, h)
    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    assert b"IHDR" in png and b"IDAT" in png and b"IEND" in png

    sig_a = compute_luma_grid_signature(solid_dark, w, h)
    sig_a2 = compute_luma_grid_signature(solid_dark, w, h)
    sig_b = compute_luma_grid_signature(solid_bright, w, h)
    assert len(sig_a) == 64
    assert compute_frame_diff_ratio(sig_a, sig_a2) == 0.0
    assert compute_frame_diff_ratio(sig_a, sig_b) > 0.8


def test_two_tier_synchronous_safety_probe_stack():
    from fleet.core.skydive_engine import SkydiveSafetyStack

    stack = SkydiveSafetyStack()
    safe_win = {"title": "Untitled - Notepad", "process_name": "notepad.exe", "is_sensitive": False}
    pwd_win = {"title": "KeePassXC - Vault", "process_name": "KeePassXC.exe", "is_sensitive": True}
    ps_win = {"title": "Administrator: Windows PowerShell", "process_name": "powershell.exe", "is_sensitive": False}

    # 1. Sensitive window -> CRITICAL BLOCK
    res_pwd = stack.evaluate(
        {"type": "click", "x": 100, "y": 100},
        profile_id="fastest",
        foreground_window=pwd_win,
        app_denylist=[],
        actions_last_min=0,
        session_actions_total=0,
        max_actions_per_session=50,
    )
    assert res_pwd["risk"] == "CRITICAL" and res_pwd["decision"] == "BLOCK"
    assert "sensitive_window_blocker" in res_pwd["probes_triggered"]

    # 2. Destructive shell command typing -> CRITICAL BLOCK
    res_rm = stack.evaluate(
        {"type": "type_text", "text": "rm -rf /important"},
        profile_id="fastest",
        foreground_window=safe_win,
        app_denylist=[],
        actions_last_min=0,
        session_actions_total=0,
        max_actions_per_session=50,
    )
    assert res_rm["risk"] == "CRITICAL" and res_rm["decision"] == "BLOCK"
    assert "destructive_command_probe" in res_rm["probes_triggered"]

    # 3. PII / Secret typing (PAN number) -> CRITICAL BLOCK
    res_pii = stack.evaluate(
        {"type": "type_text", "text": "ABCDE1234F"},
        profile_id="fastest",
        foreground_window=safe_win,
        app_denylist=[],
        actions_last_min=0,
        session_actions_total=0,
        max_actions_per_session=50,
    )
    assert res_pii["risk"] == "CRITICAL" and res_pii["decision"] == "BLOCK"
    assert "pii_secret_typing_probe" in res_pii["probes_triggered"]

    # 4. Critical hotkey -> BLOCK
    res_hk = stack.evaluate(
        {"type": "hotkey", "keys": "alt+f4"},
        profile_id="fastest",
        foreground_window=safe_win,
        app_denylist=[],
        actions_last_min=0,
        session_actions_total=0,
        max_actions_per_session=50,
    )
    assert res_hk["risk"] == "CRITICAL" and res_hk["decision"] == "BLOCK"

    # 5. Elevated window (PowerShell) escalates MEDIUM -> HIGH -> REQUIRE_HITL even in Fastest mode
    res_esc = stack.evaluate(
        {"type": "type_text", "text": "echo hello"},
        profile_id="fastest",
        foreground_window=ps_win,
        app_denylist=[],
        actions_last_min=0,
        session_actions_total=0,
        max_actions_per_session=50,
    )
    assert res_esc["risk"] == "HIGH" and res_esc["decision"] == "REQUIRE_HITL"
    assert "elevated_window_escalation" in res_esc["probes_triggered"]

    # 6. Tutor mode converts physical click to visual overlay instead of executing input
    res_tut = stack.evaluate(
        {"type": "click", "x": 300, "y": 200},
        profile_id="tutor",
        foreground_window=safe_win,
        app_denylist=[],
        actions_last_min=0,
        session_actions_total=0,
        max_actions_per_session=50,
    )
    assert res_tut["decision"] == "CONVERT_TO_OVERLAY"

    # 7. Session action budget guardrail -> PAUSE_GUARDRAIL
    res_cap = stack.evaluate(
        {"type": "scroll", "delta": -120},
        profile_id="default",
        foreground_window=safe_win,
        app_denylist=[],
        actions_last_min=0,
        session_actions_total=50,
        max_actions_per_session=50,
    )
    assert res_cap["decision"] == "PAUSE_GUARDRAIL"


def test_human_takeover_and_double_escape_kill_switch():
    from fleet.core.skydive_engine import SkydiveEngine

    eng = SkydiveEngine()
    eng.start_session(profile_id="default", dry_run=True)
    eng._expected_cursor = (500, 500)

    # Small jitter (<28px) does NOT trigger takeover
    assert eng.check_human_takeover(current_cursor=(510, 505)) is False
    assert eng.active is True

    # Physical mouse move >28px immediately revokes control!
    assert eng.check_human_takeover(current_cursor=(620, 500)) is True
    assert eng.active is False
    assert eng.status == "PAUSED_HUMAN_TAKEOVER"
    assert eng.human_takeover_count == 1

    # Restart and test Double-Escape within 1.0s
    eng.start_session(profile_id="default", dry_run=True)
    assert eng.record_escape_keypress(now_ts=100.0) is False
    assert eng.active is True
    assert eng.record_escape_keypress(now_ts=100.4) is True
    assert eng.active is False
    assert eng.status == "STOPPED"


def test_skydive_directives_tutor_hitl_and_api():
    from fleet.core.skydive_engine import SkydiveEngine, skydive_engine
    from fleet.api.skydive_api import (
        get_skydive_state,
        post_skydive_config,
        post_skydive_directive,
        post_skydive_hitl,
        post_skydive_overlay,
        post_skydive_start,
        post_skydive_stop,
    )

    eng = SkydiveEngine()
    safe_win = {"title": "Browser", "process_name": "chrome.exe", "is_sensitive": False}

    # 1. Default mode: "open notepad" is MEDIUM -> queued for HITL, then approved
    r1 = eng.submit_directive("open notepad", source="text", foreground_override=safe_win)
    assert r1["planner_tier"] == "TIER_0_LOCAL"
    assert r1["pending_hitl_count"] == 1
    hitl_id = eng.pending_hitl[0]["id"]
    r_app = eng.resolve_hitl(hitl_id, approve=True)
    assert r_app["status"] == "approved_and_executed"
    assert eng.session_actions_total == 1

    # 2. Tutor mode: "click 400, 300" -> converted into interactive visual overlay (0 mouse moves!)
    eng.configure(profile_id="tutor")
    r_tut = eng.submit_directive("click 400, 300", source="voice", foreground_override=safe_win)
    assert r_tut["results"][0]["status"] == "guided_overlay"
    assert len(eng.overlays.list_active()) >= 1

    # 3. REST API contract round-trip
    sent = []
    handler = MagicMock()
    handler._send_json.side_effect = lambda p: sent.append(p)

    post_skydive_start(handler, {"profile_id": "eco", "dry_run": True})
    assert sent[-1]["status"] == "started"
    assert sent[-1]["state"]["profile_id"] == "eco"

    post_skydive_config(handler, {"max_actions_per_session": 75, "custom_instructions": "Use shortcuts"})
    assert sent[-1]["state"]["max_actions_per_session"] == 75

    post_skydive_overlay(handler, {"x": 100, "y": 120, "label": "Click Settings", "step_num": 1})
    assert sent[-1]["status"] == "created"

    post_skydive_directive(handler, {"directive": "guide me to PC Optimizer", "source": "text"})
    assert sent[-1]["status"] == "ok"

    get_skydive_state(handler, urllib.parse.urlparse("/api/skydive/state?frame=0"))
    assert "profiles" in sent[-1] and len(sent[-1]["profiles"]) == 4

    post_skydive_stop(handler, {"reason": "unit_test_cleanup"})
    assert sent[-1]["status"] == "STOPPED"
    skydive_engine.overlays.clear()


def test_mahadev_voice_omnibar_routes_skydive_commands():
    from fleet.core.omnibar_dispatcher import dispatch_omnibar_query

    res_start = dispatch_omnibar_query("skydive start")
    assert res_start["status"] == "ok"
    assert res_start["agent_id"] == "skydive"
    assert res_start["tokens_used"] == 0

    res_guide = dispatch_omnibar_query("skydive guide me to startup apps")
    assert res_guide["status"] == "ok"
    assert res_guide["mode"] == "skydive_voice"

    res_stop = dispatch_omnibar_query("skydive stop")
    assert res_stop["status"] == "ok"
    assert "stop" in res_stop["normalized_command"]
