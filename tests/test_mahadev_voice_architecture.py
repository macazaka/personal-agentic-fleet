"""Comprehensive tests for Mahadev Voice & Biometric Cockpit architecture, docs, backlog, and MV-01..MV-10."""

from __future__ import annotations

import base64
from pathlib import Path
import re
import threading
import urllib.parse

import pytest

from fleet.core.database import FleetDatabase

REPO_ROOT = Path(__file__).resolve().parent.parent


class _DummyHandler:
    def __init__(self):
        self.last_json: dict = {}
        self.last_status: int = 200
        self.headers_sent: dict[str, str] = {}
        self.status_code: int = 200
        self.body_bytes: bytes = b""
        self.wfile = self

    def _send_json(self, data: dict, status: int = 200):
        self.last_json = data
        self.last_status = status

    def send_response(self, status: int):
        self.status_code = status

    def send_header(self, key: str, value: str):
        self.headers_sent[key] = value

    def end_headers(self):
        return None

    def write(self, data: bytes):
        self.body_bytes = data


@pytest.fixture
def isolated_db(tmp_path):
    return FleetDatabase(db_path=tmp_path / "isolated_mv.db")


def test_mahadev_architecture_docs_diagrams_and_backlog_registration(isolated_db):
    doc_path = REPO_ROOT / "docs" / "MAHADEV_VOICE_BIOMETRIC_ARCHITECTURE.md"
    wiki_path = REPO_ROOT / "wiki" / "Mahadev-Voice-and-Biometric-Cockpit-Architecture.md"
    arch_doc = REPO_ROOT / "docs" / "ARCHITECTURE.md"
    sidebar_md = REPO_ROOT / "wiki" / "_Sidebar.md"
    enhancer_py = REPO_ROOT / "fleet" / "tools" / "doc_wiki_enhancer.py"

    assert doc_path.is_file()
    assert wiki_path.is_file()
    doc_txt = doc_path.read_text(encoding="utf-8")

    # Verify at least 6 supported Mermaid diagrams and zero legacy J.A.R.V.I.S. branding
    mermaid_blocks = re.findall(r"```mermaid\s+([A-Za-z0-9_-]+)", doc_txt)
    assert len(mermaid_blocks) >= 6
    supported = {"flowchart", "graph", "sequenceDiagram", "stateDiagram-v2", "stateDiagram", "classDiagram", "erDiagram"}
    assert all(b in supported for b in mermaid_blocks)
    assert "J.A.R.V.I.S." not in doc_txt
    assert "MV-01" in doc_txt and "MV-10" in doc_txt

    assert "MAHADEV_VOICE_BIOMETRIC_ARCHITECTURE.md" in arch_doc.read_text(encoding="utf-8")
    assert "Mahadev-Voice-and-Biometric-Cockpit-Architecture" in sidebar_md.read_text(encoding="utf-8")
    assert "Mahadev-Voice-and-Biometric-Cockpit-Architecture" in enhancer_py.read_text(encoding="utf-8")

    isolated_db.sync_ux_roadmap_backlog()
    items = isolated_db.list_feature_backlog_items()
    for idx in range(1, 11):
        tag = f"[MV-{idx:02d}]"
        matched = [it for it in items if tag in it["title"]]
        assert len(matched) == 1, f"Expected single backlog entry for {tag}"
        assert matched[0]["status"] == "Completed"


def test_mv01_atomic_encrypted_audio_validation_nosniff_and_lightweight_get(isolated_db, monkeypatch, tmp_path):
    import fleet.api.settings_api as settings_api
    import fleet.server as srv

    monkeypatch.setattr(srv, "db", isolated_db)
    monkeypatch.setattr(settings_api, "DATA_DIR", tmp_path)
    settings_api._invalidate_voiceprint_mem_cache()

    h = _DummyHandler()

    # 1. Invalid MIME / non-audio data URL rejected with 400
    settings_api.save_voiceprint_profile_endpoint(
        h,
        {"profile": {"pitchMeanHz": 115}, "audio_data_url": "data:text/html;base64,PHNjcmlwdD4=", "confirmed": True},
    )
    assert h.last_status == 400
    assert h.last_json["audio_saved"] is False

    # 2. Oversized payload (> 12 MB) rejected cleanly with 413
    oversized_b64 = base64.b64encode(b"\x01" * (settings_api.MAX_VOICEPRINT_AUDIO_BYTES + 128)).decode("ascii")
    settings_api.save_voiceprint_profile_endpoint(
        h,
        {"profile": {"pitchMeanHz": 115}, "audio_data_url": f"data:audio/wav;base64,{oversized_b64}", "confirmed": True},
    )
    assert h.last_status == 413
    assert h.last_json["audio_saved"] is False

    # 3. Valid WAV writes encrypted-only audio (never plaintext RIFF header on disk) and no plaintext JSON vault
    wav_bytes = b"RIFF\x24\x00\x00\x00WAVEfmt \x10\x00\x00\x00" + b"\x00" * 32
    wav_url = "data:audio/wav;base64," + base64.b64encode(wav_bytes).decode("ascii")
    settings_api.save_voiceprint_profile_endpoint(
        h,
        {"profile": {"pitchMeanHz": 110, "vtlCm": 17.5}, "audio_data_url": wav_url, "confirmed": True},
    )
    assert h.last_status == 200
    assert h.last_json["audio_saved"] is True

    wav_disk = tmp_path / "user" / "voiceprint_sample.wav"
    assert wav_disk.is_file()
    disk_bytes = wav_disk.read_bytes()
    assert not disk_bytes.startswith(b"RIFF"), "Audio file on disk must be encrypted at rest, never plaintext RIFF"

    # 4. Lightweight GET /api/voice/voiceprint?include_audio=0 omits audio_data_url; default includes it
    settings_api.get_voiceprint_profile_endpoint(h, urllib.parse.urlparse("/api/voice/voiceprint?include_audio=0"))
    assert h.last_json["audio_saved"] is True
    assert h.last_json["audio_url"] == "/api/voice/voiceprint/audio"
    assert h.last_json["audio_data_url"] == ""

    settings_api.get_voiceprint_profile_endpoint(h, urllib.parse.urlparse("/api/voice/voiceprint"))
    assert h.last_json["audio_data_url"] == wav_url

    # 5. Binary replay sets X-Content-Type-Options: nosniff + Cache-Control: no-store
    h_bin = _DummyHandler()
    settings_api.get_voiceprint_audio_replay_endpoint(h_bin, urllib.parse.urlparse("/api/voice/voiceprint/audio"))
    assert h_bin.status_code == 200
    assert h_bin.headers_sent.get("X-Content-Type-Options") == "nosniff"
    assert h_bin.headers_sent.get("Cache-Control") == "no-store"
    assert h_bin.body_bytes == wav_bytes
    settings_api._invalidate_voiceprint_mem_cache()


def test_mv02_mv03_mv04_js_contracts_and_server_biometric_enforcement(isolated_db, monkeypatch):
    import fleet.api.settings_api as settings_api
    import fleet.server as srv

    ag_js = (REPO_ROOT / "fleet" / "web" / "static" / "js" / "antigravity.js").read_text(encoding="utf-8")

    # MV-02: harmonized 34300 VTL constant, min calibration frame gate, fail-closed speaker lock
    assert "34300" in ag_js and "35000" not in ag_js
    assert "MIN_CALIBRATION_VOICED_FRAMES = 8" in ag_js
    assert "Speaker Lock requires voiced acoustic frames" in ag_js

    # MV-03 & MV-04: idle mic auto-release, visibility/pagehide guards, _speechEpoch, keepalive & ASR backoff
    assert "MIC_IDLE_RELEASE_MS = 15000" in ag_js
    assert "pagehide" in ag_js and "visibilitychange" in ag_js
    assert "_speechEpoch" in ag_js
    assert "_ttsKeepaliveTimer" in ag_js
    assert "_recConsecutiveErrors" in ag_js
    assert "ambientNoiseRms" in ag_js

    # MV-02 Server-side enforce_biometric HTTP 403 rejection vs owner 200 acceptance
    monkeypatch.setattr(srv, "db", isolated_db)
    settings_api._invalidate_voiceprint_mem_cache()
    h = _DummyHandler()
    owner_profile = {
        "pitchMeanHz": 110,
        "pitchStdHz": 14,
        "pitchMinHz": 90,
        "pitchMaxHz": 135,
        "centroidMeanHz": 1200,
        "f1MeanHz": 470,
        "f2MeanHz": 1450,
        "f3MeanHz": 2520,
        "vtlCm": 17.4,
        "chestResonanceRatio": 1.45,
        "rolloffMeanHz": 2250,
        "subBandVector": [0.46, 0.44, 0.38, 0.34, 0.29, 0.25, 0.20, 0.14],
        "strictnessThreshold": 78,
    }
    settings_api.save_voiceprint_profile_endpoint(h, {"profile": owner_profile, "confirmed": True})

    child_sample = {
        "pitchMeanHz": 270,
        "centroidMeanHz": 1950,
        "f1MeanHz": 720,
        "f2MeanHz": 2150,
        "f3MeanHz": 3350,
        "vtlCm": 12.0,
        "chestResonanceRatio": 0.40,
        "rolloffMeanHz": 3200,
        "subBandVector": [0.14, 0.21, 0.34, 0.46, 0.49, 0.42, 0.33, 0.28],
    }
    settings_api.post_voice_stream_endpoint(
        h,
        {
            "transcript": "Mahadev, give me my daily briefing",
            "biometric_sample": child_sample,
            "enforce_biometric": True,
        },
    )
    assert h.last_status == 403
    assert h.last_json["biometric_rejected"] is True

    owner_sample = dict(owner_profile)
    owner_sample["pitchMeanHz"] = 112
    h_ok = _DummyHandler()
    settings_api.post_voice_stream_endpoint(
        h_ok,
        {
            "transcript": "Mahadev, what time is it?",
            "biometric_sample": owner_sample,
            "enforce_biometric": True,
        },
    )
    assert h_ok.last_status == 200
    assert h_ok.last_json["biometric_audit"]["allowed"] is True
    settings_api._invalidate_voiceprint_mem_cache()


def test_mv05_thread_safety_and_cache_coherency(isolated_db, monkeypatch):
    import fleet.api.settings_api as settings_api
    import fleet.core.omnibar_dispatcher as omni
    import fleet.server as srv

    monkeypatch.setattr(srv, "db", isolated_db)
    settings_api._invalidate_voiceprint_mem_cache()

    h = _DummyHandler()
    settings_api.save_voiceprint_profile_endpoint(
        h,
        {
            "profile": {
                "pitchMeanHz": 128,
                "pitchStdHz": 15,
                "vtlCm": 17.1,
                "chestResonanceRatio": 1.38,
                "strictnessThreshold": 78,
                "autoRefineEnabled": True,
            },
            "confirmed": True,
        },
    )

    # Updating threshold via update_settings_only must update _VOICEPRINT_MEM_CACHE cleanly (no stale reads)
    settings_api.post_verify_voiceprint_sandbox_endpoint(
        h,
        {"update_settings_only": True, "strictness_threshold": 85},
    )
    cached = settings_api._get_cached_decrypted_voiceprint(isolated_db, "jarvis_voiceprint_profile")
    assert cached is not None
    assert cached["strictnessThreshold"] == 85

    # Concurrent dispatcher calls under _VOICE_STATE_LOCK complete with zero exceptions
    errors: list[Exception] = []

    def _worker(i: int):
        try:
            omni.transcribe_and_dispatch_voice_command(
                f"What time is it {i}?",
                db=isolated_db,
                channel="stream",
            )
            omni.get_jarvis_voice_diagnostics()
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=_worker, args=(i,)) for i in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    settings_api._invalidate_voiceprint_mem_cache()


def test_mv06_mv07_mv08_latency_channels_whisper_and_mobile_relay(isolated_db, monkeypatch):
    import fleet.api.mobile_tri_device_api as mobile_api
    import fleet.api.settings_api as settings_api
    import fleet.core.omnibar_dispatcher as omni
    import fleet.server as srv

    monkeypatch.setattr(srv, "db", isolated_db)

    before_diag = omni.get_jarvis_voice_diagnostics()
    before_total = before_diag["telemetry"]["total_voice_turns"]
    before_stream = before_diag["channels"]["stream"]
    before_mob = before_diag["channels"]["mobile_relay"]

    # 1. Stream call with whisper_mode=True clamps to single clause and logs activity
    h_stream = _DummyHandler()
    settings_api.post_voice_stream_endpoint(
        h_stream,
        {
            "transcript": "Mahadev, give me my daily briefing",
            "whisper_mode": True,
            "concise_mode": True,
        },
    )
    assert h_stream.last_status == 200
    assert h_stream.last_json["whisper_mode"] is True
    assert len(h_stream.last_json["spoken_stream_clauses"]) == 1
    assert h_stream.last_json["dispatch_latency_ms"] >= 0.0

    # 2. Mobile relay reuses shared wake-word stripping and increments mobile_relay counter
    isolated_db.set_setting("voice_wake_word", "Mahadev")
    h_mob = _DummyHandler()
    mobile_api.post_mobile_voice_relay_endpoint(
        h_mob,
        {"transcript": "Namaste Mahadev, what time is it?", "device": "Apple Watch Ultra"},
    )
    assert h_mob.last_json["status"] == "ok"
    assert h_mob.last_json["command_routed"] == "what time is it?"

    after_diag = omni.get_jarvis_voice_diagnostics()
    assert after_diag["telemetry"]["total_voice_turns"] >= before_total + 2
    assert after_diag["channels"]["stream"] >= before_stream + 1
    assert after_diag["channels"]["mobile_relay"] >= before_mob + 1
    assert after_diag["latency"]["samples"] >= 1
    assert after_diag["latency"]["p95_dispatch_ms"] >= 0.0

    logs = isolated_db.get_recent_activities(limit=10)
    actions = [str(x.get("action") or "") for x in logs]
    assert "voice_stream_turn" in actions
    assert "mobile_voice_relay" in actions


def test_mv09_mv10_enrolled_anchor_anti_drift_reset_and_enriched_diagnostics(isolated_db, monkeypatch):
    import fleet.api.settings_api as settings_api
    import fleet.server as srv

    monkeypatch.setattr(srv, "db", isolated_db)
    settings_api._invalidate_voiceprint_mem_cache()

    h = _DummyHandler()
    baseline = {
        "pitchMeanHz": 106,
        "pitchStdHz": 14,
        "pitchMinHz": 88,
        "pitchMaxHz": 128,
        "centroidMeanHz": 1220,
        "f1MeanHz": 475,
        "f2MeanHz": 1460,
        "f3MeanHz": 2540,
        "vtlCm": 17.3,
        "chestResonanceRatio": 1.44,
        "rolloffMeanHz": 2290,
        "subBandVector": [0.45, 0.44, 0.39, 0.35, 0.30, 0.25, 0.20, 0.14],
        "strictnessThreshold": 78,
        "autoRefineEnabled": True,
    }
    settings_api.save_voiceprint_profile_endpoint(h, {"profile": baseline, "confirmed": True})
    enrolled = h.last_json["profile"]
    assert enrolled["enrolledAnchor"]["pitchMeanHz"] == 106
    assert enrolled["enrolledAnchor"]["vtlCm"] == 17.3

    # Push 45 shifted owner observations (F0 +24 Hz within 28Hz obs gate, VTL -1.8 cm, Chest -0.40) -> anchor clamp holds!
    cur = dict(enrolled)
    for _ in range(45):
        cur = settings_api.auto_refine_voiceprint_profile(
            cur,
            {"pitchMeanHz": cur["pitchMeanHz"] + 22, "vtlCm": 15.0, "chestResonanceRatio": 0.95},
            learning_rate=0.20,
        )
    assert cur["pitchMeanHz"] <= 106 + 14
    assert cur["vtlCm"] >= round(17.3 - 0.9, 2)
    assert cur["chestResonanceRatio"] >= round(1.44 - 0.25, 2)

    # Simulate persisted drift via auto_refine endpoint, inspect diagnostics, then reset_to_anchor
    for _ in range(5):
        settings_api.save_voiceprint_profile_endpoint(
            h,
            {"auto_refine": True, "learning_rate": 0.20, "observation": {"pitchMeanHz": 120, "vtlCm": 16.8}},
        )

    h_diag = _DummyHandler()
    settings_api.get_voice_diagnostics_endpoint(h_diag, urllib.parse.urlparse("/api/voice/diagnostics"))
    diag = h_diag.last_json
    assert "latency" in diag and "channels" in diag and "biometric_security" in diag
    assert diag["biometric_security"]["enrolled"] is True
    assert diag["biometric_security"]["has_anchor"] is True
    assert diag["biometric_security"]["drift_from_anchor_hz"] > 0

    h_reset = _DummyHandler()
    settings_api.save_voiceprint_profile_endpoint(h_reset, {"reset_to_anchor": True})
    assert h_reset.last_status == 200
    assert h_reset.last_json["status"] == "reset_to_anchor"
    assert h_reset.last_json["profile"]["pitchMeanHz"] == 106
    assert h_reset.last_json["profile"]["autoRefinementCount"] == 0

    dash_html = (REPO_ROOT / "fleet" / "web" / "templates" / "dashboard.html").read_text(encoding="utf-8")
    assert "voiceEngineDiagnosticsBox" in dash_html
    assert "resetVoiceprintToAnchor()" in dash_html
    settings_api._invalidate_voiceprint_mem_cache()


def test_voiceprint_calibration_dsp_48khz_deep_voice_and_asr_isolation():
    import json
    import shutil
    import subprocess

    ag_js = (REPO_ROOT / "fleet" / "web" / "static" / "js" / "antigravity.js").read_text(encoding="utf-8")
    dash_html = (REPO_ROOT / "fleet" / "web" / "templates" / "dashboard.html").read_text(encoding="utf-8")

    for required in (
        "calibrationPitchSamples",
        "pauseSpeechRecognitionForAudioCapture",
        "resumeSpeechRecognitionAfterAudioCapture",
        "silentSink",
        "highPass.frequency.value = 65",
        "sampleRate * 0.020",
        "readyState === 'live'",
    ):
        assert required in ag_js, f"Missing calibration DSP/isolation safeguard in antigravity.js: {required}"

    assert "F<sub>1</sub>/F<sub>2</sub>/F<sub>3</sub>" in dash_html
    assert "$F_1/F_2/F_3$" not in dash_html

    node_bin = shutil.which("node")
    assert node_bin, "Node.js binary is required to verify live JS NSDF DSP behavior"

    js_path = (REPO_ROOT / "fleet" / "web" / "static" / "js" / "antigravity.js").as_posix()
    node_script = f"""
const fs = require('fs');
const src = fs.readFileSync({json.dumps(js_path)}, 'utf8');
const nsdfMatch = src.match(/const _SHARED_NSDF_BUF = new Float32Array\\(1024\\);/);
const fnMatch = src.match(/function computeAutocorrelationPitchHz\\([\\s\\S]*?\\n\\}}/);
if (!nsdfMatch || !fnMatch) {{
  throw new Error('Could not extract computeAutocorrelationPitchHz from antigravity.js');
}}
const fn = new Function(nsdfMatch[0] + '\\n' + fnMatch[0] + '\\nreturn computeAutocorrelationPitchHz;')();

const sr = 48000;
const makeTone = (f0, amp, withHarmonics) => {{
  const buf = new Float32Array(2048);
  for (let i = 0; i < buf.length; i++) {{
    const t = i / sr;
    let s = Math.sin(2 * Math.PI * f0 * t);
    if (withHarmonics) {{
      s = 0.65 * s + 0.25 * Math.sin(4 * Math.PI * f0 * t) + 0.10 * Math.sin(6 * Math.PI * f0 * t);
    }}
    buf[i] = amp * s;
  }}
  return buf;
}};

const quiet104 = makeTone(104, 0.0099, false); // rms ~ 0.007
const normal104 = makeTone(104, 0.055, true);  // rms ~ 0.028 with harmonics
const child285 = makeTone(285, 0.0425, true);  // rms ~ 0.022 child voice
const muted = new Float32Array(2048);

// Deterministic xorshift32 white noise (rms ~ 0.025)
const noise = new Float32Array(2048);
let seed = 0x12345678;
for (let i = 0; i < noise.length; i++) {{
  seed ^= (seed << 13);
  seed ^= (seed >>> 17);
  seed ^= (seed << 5);
  const u = ((seed >>> 0) / 4294967296) * 2 - 1;
  noise[i] = 0.043 * u;
}}

const out = {{
  quiet104: fn(quiet104, sr),
  normal104: fn(normal104, sr),
  child285: fn(child285, sr),
  muted: fn(muted, sr),
  noise: fn(noise, sr),
}};
console.log(JSON.stringify(out));
"""
    proc = subprocess.run(
        [node_bin, "-e", node_script],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert proc.returncode == 0, f"Node DSP verification failed: {proc.stderr}"
    res = json.loads(proc.stdout.strip())
    assert 98 <= res["quiet104"] <= 110, f"Quiet 104Hz deep voice failed: {res}"
    assert 98 <= res["normal104"] <= 110, f"Normal 104Hz harmonic deep voice failed: {res}"
    assert 275 <= res["child285"] <= 295, f"285Hz child voice failed: {res}"
    assert res["muted"] == 0, f"Muted buffer should yield 0Hz: {res}"
    assert res["noise"] == 0, f"White noise should yield 0Hz: {res}"


def test_mahadev_six_diagnostics_fixes_and_brain_lead_lag_telemetry(tmp_path, monkeypatch):
    import fleet.core.omnibar_dispatcher as od
    from fleet.api.observability_api import post_observability_ingest_endpoint
    from fleet.core.database import FleetDatabase
    from fleet.core.observability_brain import observability_brain
    import fleet.server as srv

    db = FleetDatabase(tmp_path / "mahadev_6_fixes.db")
    monkeypatch.setattr(srv, "db", db)
    od.reset_voice_topic_stack()

    # Seed tasks out of priority order (P3 first, P1 second) to verify priority sorting (Fix 5)
    db.add_task("Low priority backlog tidy", "Routine housekeeping", priority="P3", source="Manual")
    p1_id = db.add_task("Pay urgent utility bill", "Due today", priority="P1", source="Manual")
    db.add_feature_backlog_item(
        "Unapproved Email Proposal Test",
        "Sample email proposal waiting review",
        status="Unapproved",
    )

    # Fix 1: Concise spoken replies for briefing & agent roster must NEVER truncate at an empty colon header
    res_brief = od.transcribe_and_dispatch_voice_command(
        "Mahadev give me my daily briefing", db=db, concise_mode=True, channel="stream"
    )
    conc_brief = str(res_brief.get("spoken_reply_concise") or "").strip()
    assert conc_brief and not conc_brief.endswith(":"), f"Briefing concise truncated at colon: {conc_brief!r}"
    assert len(conc_brief.split()) >= 8, f"Briefing concise missing real data: {conc_brief!r}"

    res_agents = od.transcribe_and_dispatch_voice_command(
        "Mahadev list my agents", db=db, concise_mode=True, channel="stream"
    )
    conc_agents = str(res_agents.get("spoken_reply_concise") or "").strip()
    assert conc_agents and not conc_agents.endswith(":"), f"Agent roster concise truncated at colon: {conc_agents!r}"
    assert len(conc_agents.split()) >= 10, f"Agent roster concise missing agent names: {conc_agents!r}"

    # Fix 2: Technical/debugging open questions must NOT hijack Google News RSS
    def _fail_if_rss_called(*args, **kwargs):
        raise AssertionError("Google News RSS should NOT be invoked for technical/debugging queries!")

    monkeypatch.setattr(od, "_fetch_live_news_and_web_digest", _fail_if_rss_called)
    res_tech = od.transcribe_and_dispatch_voice_command(
        "Mahadev explain why my docker container keeps restarting", db=db, concise_mode=True, channel="stream"
    )
    assert res_tech["status"] == "ok"
    assert res_tech["mode"] == "antigravity_auto_fallback"
    assert "Antigravity Live" in res_tech["spoken_reply"]

    # Fix 3: "... and why" must NOT split into a dangling noise fragment or poison ignored_noise
    res_why = od.transcribe_and_dispatch_voice_command(
        "Mahadev summarize what I should focus on this afternoon and why", db=db, concise_mode=True, channel="stream"
    )
    assert res_why["status"] == "ok"
    assert not res_why.get("ignored_noise"), f"Valid query poisoned by ignored_noise: {res_why}"

    # Fix 4: "check my emails" must be non-blocking (<50ms SQLite read, zero sync IMAP scan) with async UI refresh
    import fleet.integrations.email_intelligence_proposals as eip

    def _fail_if_sync_email_called(*args, **kwargs):
        raise AssertionError("Synchronous discover_email_and_attachment_proposals should NOT block voice turns!")

    monkeypatch.setattr(eip, "discover_email_and_attachment_proposals", _fail_if_sync_email_called)
    res_email = od.transcribe_and_dispatch_voice_command(
        "Mahadev check my emails", db=db, concise_mode=True, channel="stream"
    )
    assert res_email["status"] == "ok"
    assert res_email["mode"] == "voice_activity"
    assert any(a.get("type") == "refresh_emails" for a in res_email.get("ui_actions") or [])
    assert "1 unapproved" in res_email["spoken_reply"].lower() or "1" in res_email["title"]

    # Fix 5A: Open action items review surfaces P1 before P3
    res_items = od.transcribe_and_dispatch_voice_command(
        "Mahadev discuss action items", db=db, concise_mode=True, channel="stream"
    )
    assert res_items["mode"] == "voice_action_items_open_review"
    active = res_items.get("active_action_item") or {}
    assert int(active.get("id") or 0) == p1_id, f"Expected P1 task #{p1_id} first, got: {active}"
    assert "P1" in str(res_items.get("spoken_reply_concise") or "")

    # Fix 5B: Conversational filler ("Mahadev okay") resolves locally in <1ms without Antigravity escalation
    res_ack = od.transcribe_and_dispatch_voice_command(
        "Mahadev okay", db=db, concise_mode=True, channel="stream"
    )
    assert res_ack["status"] == "ok"
    assert res_ack["mode"] == "voice_ack"
    assert not res_ack.get("escalated_to_antigravity")
    assert res_ack.get("ui_actions") == []

    # Fix 6: End-to-end client + server Lead & Lag telemetry flows into BOTH Diagnostics Panel & Observability Brain
    h_ingest = _DummyHandler()
    post_observability_ingest_endpoint(
        h_ingest,
        {
            "events": [
                {"feature_id": "mahadev_voice", "step_from": "speech_end", "step_to": "asr_endpoint", "duration_ms": 210},
                {"feature_id": "mahadev_voice", "step_from": "biometric_gate", "step_to": "http_rtt", "duration_ms": 28},
                {"feature_id": "mahadev_voice", "step_from": "server_dispatch", "step_to": "tts_first_audio", "duration_ms": 95},
                {"feature_id": "mahadev_voice", "metric_key": "biometric_reject_rate_pct", "value": 100.0, "metric_kind": "lead", "unit": "%"},
            ],
            "flush": True,
        },
    )
    assert h_ingest.last_status == 200
    assert h_ingest.last_json["ingested"] == 4

    diag = od.get_jarvis_voice_diagnostics()
    assert "lead_lag_metrics" in diag and "brain_observability" in diag
    lag = diag["lead_lag_metrics"]["lag"]
    lead = diag["lead_lag_metrics"]["lead"]
    assert lag["avg_asr_ms"] > 0 and lag["avg_http_rtt_ms"] > 0 and lag["avg_tts_ttfa_ms"] > 0
    assert lag["estimated_ttfa_ms"] > 0
    assert lead["concise_truncations"] == 0
    assert lead["rss_hijacks_prevented"] >= 1
    assert lead["filler_acks"] >= 1
    assert lead["client_bio_rejections"] >= 1
    assert diag["brain_observability"]["connected"] is True
    assert diag["brain_observability"]["total_recorded"] > 0

    charts = observability_brain.get_feature_charts_payload(db=db, feature_id="mahadev_voice")
    assert charts["feature"]["feature_id"] == "mahadev_voice"
    assert any(h["to"] == "server_dispatch" and h["samples"] >= 1 for h in charts["step_hop_waterfall"]["hops"])

    ag_js = (REPO_ROOT / "fleet" / "web" / "static" / "js" / "antigravity.js").read_text(encoding="utf-8")
    assert "reportMahadevVoiceTelemetryToBrain" in ag_js
    assert "DSP 65–3800Hz" in ag_js
    assert "Brain Telemetry Active" in ag_js


def test_repeated_greeting_local_and_antigravity_voice_audio_reply_telemetry(tmp_path, monkeypatch):
    import fleet.core.antigravity_mirror as agm
    import fleet.core.omnibar_dispatcher as od
    from fleet.core.database import FleetDatabase
    from fleet.core.observability_brain import observability_brain

    db = FleetDatabase(tmp_path / "ag_voice_audio_reply.db")
    od.reset_voice_topic_stack()

    # 1. Repeated greeting ("Mahadev hello hello" / "hello hello") must answer locally at $0.00 (NEVER escalate to Antigravity)
    for phrase in ("Mahadev hello hello", "hello hello", "hi hi", "testing 1 2 3"):
        r = od.transcribe_and_dispatch_voice_command(phrase, db=db, concise_mode=True, channel="stream")
        assert r["status"] == "ok"
        assert r["mode"] != "antigravity_auto_fallback", f"{phrase!r} erroneously escalated to Antigravity!"
        assert not r.get("escalated_to_antigravity")
        assert r.get("spoken_reply_concise")

    # 2. Latest Antigravity reply helper cleans markdown/code blocks for natural TTS speech and exposes via get_agent_status()
    rec = agm._record_latest_antigravity_reply(
        command="Explain blue-green deployment",
        text="### Blue-Green Deployment\nRun two identical **production** environments.\n```yaml\nreplicas: 2\n```\nSwitch traffic instantly.",
        model="gemini-4-argon-medium",
        status="success",
        latency_ms=1420.5,
        agent_id="Agent-1",
        request_id="voice_ag_test_123",
        voice_origin=True,
    )
    assert rec["request_id"] == "voice_ag_test_123"
    assert "###" not in rec["spoken_summary"] and "```" not in rec["spoken_summary"]
    assert "Blue-Green Deployment" in rec["spoken_summary"]

    st = agm.get_agent_status()
    assert st["latest_reply"]["request_id"] == "voice_ag_test_123"
    assert st["latest_reply"]["spoken_summary"] == rec["spoken_summary"]

    # 3. Antigravity Lead & Lag telemetry flows into Observability Brain under feature_id="antigravity_live"
    agm._record_antigravity_brain_telemetry(
        step_from="bridge_dispatch",
        step_to="agy_cli_exec",
        duration_ms=1420.5,
        metrics=[
            ("antigravity_turn_e2e_ms", 1420.5, "lag", "ms"),
            ("agy_cli_input_tokens", 2400.0, "lead", "tokens"),
            ("agy_cli_error_rate_pct", 0.0, "lead", "%"),
        ],
    )
    observability_brain.flush_to_db(db, force=True)
    charts = observability_brain.get_feature_charts_payload(db=db, feature_id="antigravity_live")
    assert charts["feature"]["feature_id"] == "antigravity_live"
    hop_targets = {h["to"] for h in charts["step_hop_waterfall"]["hops"]}
    assert {"bridge_dispatch", "agy_cli_exec", "transcript_delta", "dom_render", "voice_tts_reply"}.issubset(hop_targets)

    diag = agm.get_antigravity_live_diagnostics()
    assert diag["brain_observability"]["connected"] is True
    assert diag["latest_reply"]["request_id"] == "voice_ag_test_123"

    # 4. Frontend watcher & telemetry bridge present in antigravity.js
    ag_js = (REPO_ROOT / "fleet" / "web" / "static" / "js" / "antigravity.js").read_text(encoding="utf-8")
    for token in (
        "startAntigravityVoiceReplyWatcher",
        "_deliverAntigravityAudioReply",
        "reportAntigravityTelemetryToBrain",
        "voice_origin: voiceOrigin",
    ):
        assert token in ag_js, f"Missing Antigravity voice audio/telemetry hook in antigravity.js: {token}"


def test_uninterrupted_tts_polite_interrupt_and_mid_speech_queue(tmp_path):
    import json
    import shutil
    import subprocess
    import fleet.core.omnibar_dispatcher as od
    from fleet.core.database import FleetDatabase

    db = FleetDatabase(tmp_path / "mahadev_uninterrupted.db")
    od.reset_voice_topic_stack()

    # 1. Backend polite interrupt resolves locally at $0.00 (no Antigravity escalation)
    res_int = od.transcribe_and_dispatch_voice_command(
        "sorry to interrupt", db=db, concise_mode=True, channel="stream"
    )
    assert res_int["status"] == "ok"
    assert res_int["mode"] == "voice_interrupt_ack"
    assert not res_int.get("escalated_to_antigravity")

    # 2. Verify JS safeguards: no blind acoustic barge-in cutoff, utterance GC pinning, passive listening & queue drain
    ag_js = (REPO_ROOT / "fleet" / "web" / "static" / "js" / "antigravity.js").read_text(encoding="utf-8")
    assert "if (window.AFCCVoice.bargeInFrames >= 3)" not in ag_js
    for required in (
        "_activeUtterances",
        "classifyMidSpeechUtterance",
        "enqueuePendingUserUtterance",
        "handleUtteranceWhileMahadevSpeaking",
        "resumeOrDrainAfterMahadevFinishesSpeaking",
        "pendingUserUtteranceQueue",
        "passiveWhileSpeaking",
        "sorry\\s+to\\s+interrupt",
    ):
        assert required in ag_js, f"Missing uninterrupted speech/queue safeguard in antigravity.js: {required}"

    # 3. Execute classifyMidSpeechUtterance live in Node.js to prove interrupt vs echo vs mid-speech queue logic
    node_bin = shutil.which("node")
    assert node_bin, "Node.js binary is required to verify JS mid-speech turn classifier"
    js_path = (REPO_ROOT / "fleet" / "web" / "static" / "js" / "antigravity.js").as_posix()
    node_script = f"""
const fs = require('fs');
const src = fs.readFileSync({json.dumps(js_path)}, 'utf8');
const reMatch = src.match(/const _POLITE_INTERRUPT_RE = .*?;/);
const fnMatch = src.match(/function classifyMidSpeechUtterance\\([\\s\\S]*?\\n\\}}/);
if (!reMatch || !fnMatch) {{
  throw new Error('Could not extract classifyMidSpeechUtterance from antigravity.js');
}}
const fn = new Function(reMatch[0] + '\\n' + fnMatch[0] + '\\nreturn classifyMidSpeechUtterance;')();
const spoken = 'Hello! Loud and clear — all 14 Fleet agents are online at zero token cost.';
const out = {{
  polite_only: fn('sorry to interrupt', spoken, 'Mahadev'),
  polite_with_cmd: fn('sorry to interrupt, check my emails', spoken, 'Mahadev'),
  self_echo: fn('loud and clear all 14 fleet agents are online', spoken, 'Mahadev'),
  queued_followup: fn('what are my pending tasks today', spoken, 'Mahadev'),
}};
console.log(JSON.stringify(out));
"""
    proc = subprocess.run(
        [node_bin, "-e", node_script],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert proc.returncode == 0, f"Node classifier test failed: {proc.stderr}"
    out = json.loads(proc.stdout.strip())
    assert out["polite_only"] == {"action": "interrupt", "remainder": ""}
    assert out["polite_with_cmd"] == {"action": "interrupt", "remainder": "check my emails"}
    assert out["self_echo"]["action"] == "ignore_echo"
    assert out["queued_followup"] == {"action": "queue", "remainder": "what are my pending tasks today"}


def test_multi_variant_voiceprint_range_and_silent_antigravity_handover(tmp_path, monkeypatch):
    import fleet.api.settings_api as settings_api
    import fleet.core.omnibar_dispatcher as od
    from fleet.core.database import FleetDatabase
    import fleet.server as srv

    db = FleetDatabase(tmp_path / "mahadev_variants.db")
    monkeypatch.setattr(srv, "db", db)
    settings_api._invalidate_voiceprint_mem_cache()
    od.reset_voice_topic_stack()

    primary_profile = {
        "pitchMeanHz": 118,
        "pitchStdHz": 12,
        "pitchMinHz": 104,
        "pitchMaxHz": 134,
        "centroidMeanHz": 1260,
        "f1MeanHz": 480,
        "f2MeanHz": 1460,
        "f3MeanHz": 2550,
        "vtlCm": 17.0,
        "chestResonanceRatio": 1.38,
        "rolloffMeanHz": 2320,
        "subBandVector": [0.46, 0.42, 0.39, 0.36, 0.33, 0.28, 0.24, 0.18],
        "strictnessThreshold": 78,
    }

    # 1. Enroll primary baseline voiceprint
    h_save = _DummyHandler()
    settings_api.save_voiceprint_profile_endpoint(h_save, {"profile": primary_profile, "confirmed": True})
    assert h_save.last_status == 200
    assert h_save.last_json["enrolled"] is True

    # 2. Raspy throat-infection / post-sleep voice sample (much deeper F0 & shifted formants)
    throat_sample = {
        "pitchMeanHz": 78,
        "pitchStdHz": 10,
        "pitchMinHz": 68,
        "pitchMaxHz": 90,
        "centroidMeanHz": 920,
        "f1MeanHz": 390,
        "f2MeanHz": 1180,
        "f3MeanHz": 2180,
        "vtlCm": 17.8,
        "chestResonanceRatio": 1.62,
        "rolloffMeanHz": 1750,
        "subBandVector": [0.58, 0.48, 0.35, 0.26, 0.20, 0.16, 0.12, 0.09],
    }
    before_check = settings_api.evaluate_speaker_biometric_match(h_save.last_json["profile"], throat_sample, 78)
    assert before_check["allowed"] is False, f"Expected throat-infection sample to need variant enrollment first: {before_check}"

    # 3. Add the throat-infection voice as an additional owner voiceprint variant
    h_add = _DummyHandler()
    settings_api.save_voiceprint_profile_endpoint(
        h_add,
        {"add_variant": True, "label": "Throat Infection / Cold", "variant": throat_sample},
    )
    assert h_add.last_status == 200
    assert h_add.last_json["status"] == "variant_added"
    assert h_add.last_json["variants_count"] == 1
    assert h_add.last_json["voice_range"]["minPitchHz"] == 78
    assert h_add.last_json["voice_range"]["maxPitchHz"] == 118
    assert h_add.last_json["voice_range"]["totalProfiles"] == 2
    updated_prof = h_add.last_json["profile"]
    added_vid = h_add.last_json["variant"]["id"]

    # 4. Now BOTH the throat-infection voice AND the original primary voice are authorized!
    after_throat = settings_api.evaluate_speaker_biometric_match(updated_prof, throat_sample, 78)
    assert after_throat["allowed"] is True
    assert after_throat["matched_variant_label"] == "Throat Infection / Cold"
    assert after_throat["variants_evaluated"] == 2

    after_primary = settings_api.evaluate_speaker_biometric_match(updated_prof, primary_profile, 78)
    assert after_primary["allowed"] is True
    assert after_primary["matched_variant_label"] == "Primary Baseline"

    # 5. Child / high-pitch impostor MUST STILL BE STRICTLY REJECTED across all variants!
    child_impostor = {
        "pitchMeanHz": 275,
        "centroidMeanHz": 2250,
        "f1MeanHz": 760,
        "f2MeanHz": 2280,
        "f3MeanHz": 3450,
        "vtlCm": 12.6,
        "chestResonanceRatio": 0.42,
        "rolloffMeanHz": 3400,
    }
    child_check = settings_api.evaluate_speaker_biometric_match(updated_prof, child_impostor, 78)
    assert child_check["allowed"] is False

    # 6. Removing the variant cleanly restores 1-profile baseline without deleting primary
    h_rem = _DummyHandler()
    settings_api.save_voiceprint_profile_endpoint(h_rem, {"remove_variant_id": added_vid})
    assert h_rem.last_status == 200
    assert h_rem.last_json["status"] == "variant_removed"
    assert h_rem.last_json["variants_count"] == 0

    # 7. Silent instant handover to Antigravity (no filler announcement!)
    res_fb = od.transcribe_and_dispatch_voice_command(
        "Mahadev explain why my docker container keeps restarting", db=db, concise_mode=True, channel="stream"
    )
    assert res_fb["mode"] == "antigravity_auto_fallback"
    assert res_fb.get("silent_handover") is True

    res_dir = od.transcribe_and_dispatch_voice_command(
        "Ask Antigravity to design a caching layer", db=db, concise_mode=True, channel="stream"
    )
    assert res_dir["mode"] == "antigravity_direct"
    assert res_dir.get("silent_handover") is True

    # 8. Verify cockpit HTML + JS expose both features cleanly
    ag_js = (REPO_ROOT / "fleet" / "web" / "static" / "js" / "antigravity.js").read_text(encoding="utf-8")
    dash_html = (REPO_ROOT / "fleet" / "web" / "templates" / "dashboard.html").read_text(encoding="utf-8")
    assert "isSilentAgHandover" in ag_js
    assert "quickAddRejectedVoiceToVoiceprint" in ag_js
    assert "renderVoiceprintVariantsStrip" in ag_js
    assert "voiceprintVariantsStrip" in dash_html
    assert "voiceprintAddVariantPanel" in dash_html
    settings_api._invalidate_voiceprint_mem_cache()
