"""Comprehensive unit tests for Mahadev Voice Pipeline v3 (20 Best Practices + Permissive SPDX Legal Audit)."""

from __future__ import annotations

from pathlib import Path
import time

from fleet.core.voice_pipeline import (
    VOICE_BEST_PRACTICES_CATALOG,
    SpeculativeVoiceCache,
    VoicePipelineMetrics,
    apply_domain_asr_corrections,
    evaluate_smart_turn_eot,
    get_local_voice_runtime_capabilities,
    is_conversational_backchannel,
    is_speculative_read_only_query,
    is_text_echo_of_recent_speech,
    normalize_text_for_natural_tts,
    split_prosody_stream_clauses,
)


def test_smart_turn_eot_holds_incomplete_thoughts_and_scales_by_cadence():
    hold = evaluate_smart_turn_eot("check my emails and", silence_ms=150, is_final=False)
    assert hold["state"] == "incomplete_hold"
    assert hold["is_complete_thought"] is False
    assert hold["recommended_wait_ms"] >= 900

    fast_default = evaluate_smart_turn_eot("what are my tasks today", silence_ms=180, is_final=False, cadence_scale=1.0)
    fast_rapid = evaluate_smart_turn_eot("what are my tasks today", silence_ms=180, is_final=False, cadence_scale=0.85)
    fast_slow = evaluate_smart_turn_eot("what are my tasks today", silence_ms=180, is_final=False, cadence_scale=1.22)
    assert fast_default["state"] == "complete_fast"
    assert fast_rapid["recommended_wait_ms"] < fast_default["recommended_wait_ms"] < fast_slow["recommended_wait_ms"]

    reflex = evaluate_smart_turn_eot("continue", silence_ms=120, is_final=False)
    assert reflex["state"] == "commit_now"
    assert reflex["recommended_wait_ms"] <= 190


def test_livekit_adaptive_backchannel_and_rolling_echo_suppression():
    for ack in ("yeah", "okay", "got it", "uh-huh", "hmm", "achha", "theek hai", "yes thanks"):
        assert is_conversational_backchannel(ack) is True

    for real_cmd in ("Mahadev okay", "check my emails", "what is my battery status", "stop speaking"):
        assert is_conversational_backchannel(real_cmd) is False

    recent = ["You have three pending tasks today.", "Dell TechHub is using 1100 megabytes of memory."]
    assert is_text_echo_of_recent_speech("three pending tasks today", recent) is True
    assert is_text_echo_of_recent_speech("Dell TechHub is using 1100 megabytes", recent) is True
    assert is_text_echo_of_recent_speech("Mahadev three pending tasks today", recent, wake_word="Mahadev") is False
    assert is_text_echo_of_recent_speech("open my calendar schedule now", recent) is False


def test_domain_asr_corrections_and_natural_tts_prosody_chunking():
    assert apply_domain_asr_corrections("maha dev check dell tech hub and sys main") == "Mahadev check DellTechHub and SysMain"
    assert apply_domain_asr_corrections("open anti gravity and whats app") == "open Antigravity and WhatsApp"
    assert apply_domain_asr_corrections("run pie right on git hub") == "run Pyright on GitHub"

    norm = normalize_text_for_natural_tts("DellTechHub uses 1,109 MB at 94.1% CPU on 1.70GHz in v2.24.0 for $0.00.")
    assert "1,109 megabytes" in norm
    assert "94.1 percent" in norm
    assert "1.70 gigahertz" in norm
    assert "version 2.24.0" in norm
    assert "zero dollars" in norm

    clauses = split_prosody_stream_clauses(
        "Dell TechHub is currently consuming 1,109 MB of RAM because it spawns twelve background subagents. "
        "Setting it to Manual saves memory immediately.",
        max_lead_words=11,
    )
    assert len(clauses) >= 3
    assert len(clauses[0].split()) <= 11


def test_speculative_read_only_safety_gate_and_metrics_p50_p95():
    for safe_q in (
        "what are my pending tasks today",
        "check my battery and power status",
        "show me my morning briefing",
        "list my running services",
        "how many emails are in my inbox",
    ):
        assert is_speculative_read_only_query(safe_q) is True

    for unsafe_q in (
        "delete my first task",
        "create a new task buy milk",
        "send an email to Bob",
        "disable Dell TechHub service",
        "kill chrome process",
        "complete task number 5",
        "clean temp files now",
    ):
        assert is_speculative_read_only_query(unsafe_q) is False

    m = VoicePipelineMetrics()
    for ms in (10.0, 20.0, 30.0, 40.0, 950.0):
        m.record_dispatch_latency(ms, budget_ms=800.0)
    snap = m.snapshot()
    assert snap["pipeline_version"] == "3.0"
    assert snap["best_practices_implemented"] >= 20
    assert snap["dispatch_p50_ms"] == 30.0
    assert snap["dispatch_p95_ms"] >= 40.0
    assert snap["latency_budget_breaches"] == 1


def test_speculative_voice_cache_ttl_and_single_consumption():
    cache = SpeculativeVoiceCache(max_entries=4, ttl_sec=0.35)
    key = cache.normalize_key("What are my tasks?", "en", "zero_token", True)
    cache.put(key, {"spoken_reply": "You have 3 open tasks.", "dispatch_latency_ms": 22.0})

    hit = cache.pop_valid(key)
    assert hit is not None
    assert hit["spoken_reply"] == "You have 3 open tasks."
    assert cache.pop_valid(key) is None

    cache.put(key, {"spoken_reply": "Stale"})
    time.sleep(0.4)
    assert cache.pop_valid(key) is None


def test_all_20_best_practices_have_verified_permissive_spdx_licenses_and_docs():
    allowed_spdx = {"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC"}
    assert len(VOICE_BEST_PRACTICES_CATALOG) >= 20
    for item in VOICE_BEST_PRACTICES_CATALOG:
        spdx_parts = [p.strip() for p in item["spdx"].replace(" AND ", "/").split("/") if p.strip()]
        assert spdx_parts and all(p in allowed_spdx for p in spdx_parts), f"Non-permissive license found: {item}"
        assert "ten-agent" not in item["inspired_by"].lower()
        assert "openwakeword" not in item["inspired_by"].lower()

    caps = get_local_voice_runtime_capabilities()
    assert caps["active_engine"] == "mahadev_v3_20_best_practices"
    assert caps["best_practices_count"] == len(VOICE_BEST_PRACTICES_CATALOG)

    repo_root = Path(__file__).resolve().parents[1]
    notice = (repo_root / "NOTICE").read_text(encoding="utf-8")
    tpn = (repo_root / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    doc = (repo_root / "docs" / "VOICE_PIPELINE_AND_LEGAL_COMPLIANCE.md").read_text(encoding="utf-8")
    for text_doc in (notice, tpn, doc):
        assert "pipecat-ai/pipecat" in text_doc
        assert "livekit/agents" in text_doc
        assert "k2-fsa/sherpa-onnx" in text_doc
        assert "TEN-framework/TEN-Agent" in text_doc  # Documented as explicitly excluded
        assert "Telethon" in text_doc

    js_pipe = (repo_root / "fleet" / "web" / "static" / "js" / "voice_pipeline.js").read_text(encoding="utf-8")
    for token in (
        "CadenceCalibrator",
        "LocalAgreementGate",
        "EchoSuppressionBuffer",
        "LatencyTracker",
        "FSM",
        "nextTurnEpoch",
        "applyDomainAsrCorrections",
        "splitProsodyStreamClauses",
        "startSlowTurnMaskTimer",
    ):
        assert token in js_pipe

    ag_js = (repo_root / "fleet" / "web" / "static" / "js" / "antigravity.js").read_text(encoding="utf-8")
    for token in (
        "AFCCVoicePipeline.evaluateSmartTurn",
        "AFCCVoicePipeline.consumeSpeculativeHit",
        "isConversationalBackchannel",
        "AFCCVoicePipeline.applyDomainAsrCorrections",
        "EchoSuppressionBuffer",
        "AFCCVoicePipeline.CadenceCalibrator",
        "AFCCVoicePipeline.startSlowTurnMaskTimer",
        "dspSpeakingCyclesSaved",
    ):
        assert token in ag_js
