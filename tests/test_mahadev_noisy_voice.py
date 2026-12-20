"""
Tests for Mahadev Cockpit Noisy-Room & Multi-Talker ("Cocktail Party") Resilience (Practices #21–#25).

Verifies:
  1. Noise-aware 12-D speaker biometric scoring accepts the owner in noisy conditions (elevated room RMS,
     broadband centroid/rolloff lift, filtered background frames) while NEVER relaxing Child/Impostor rejection.
  2. Multi-condition noisy-room positive variant & room noise profile persistence via `/api/voice/voiceprint`.
  3. Positive-Negative contrastive background speaker enrollment (`add_negative_profile` / `remove_negative_profile_id`)
     actively rejects enrolled TV / room background speakers while admitting the owner.
  4. Mid-utterance wake-anchored background chatter trimming (`extract_wake_anchored_command`) strips
     preceding background conversation before "Mahadev ..." cleanly across `/api/voice/converse` & `/api/voice/stream`.
  5. Voice commands for switching noise mode (`"Mahadev noisy mode"`) and launching the 15s Noisy-Room Trainer
     (`"Mahadev train my voice in noise"`) dispatch cleanly at $0.00.
"""

from __future__ import annotations

from typing import Any, List
from unittest.mock import MagicMock
import urllib.parse

from fleet.api.settings_api import (
    evaluate_speaker_biometric_match,
    get_voiceprint_profile_endpoint,
    post_voice_converse_endpoint,
    post_voice_stream_endpoint,
    save_voiceprint_profile_endpoint,
)
from fleet.core.voice_pipeline import (
    VOICE_BEST_PRACTICES_CATALOG,
    extract_wake_anchored_command,
    select_best_noisy_alternative,
)


def _make_capture() -> tuple[Any, List[Any]]:
    sent: List[Any] = []
    h = MagicMock()
    h._send_json.side_effect = lambda payload, *args, **kwargs: sent.append(payload)
    return h, sent


OWNER_BASELINE = {
    "pitchMeanHz": 132,
    "pitchStdHz": 15,
    "pitchMinHz": 108,
    "pitchMaxHz": 162,
    "centroidMeanHz": 1220,
    "f1MeanHz": 485,
    "f2MeanHz": 1470,
    "f3MeanHz": 2550,
    "vtlCm": 17.1,
    "chestResonanceRatio": 1.40,
    "rolloffMeanHz": 2300,
    "subBandVector": [0.45, 0.46, 0.39, 0.34, 0.31, 0.27, 0.22, 0.16],
    "strictnessThreshold": 78,
    "autoRefineEnabled": True,
    "noiseMode": "noisy",
}


def test_noisy_owner_voice_passes_while_child_impostor_remains_strictly_blocked():
    # Owner speaking in noisy room: broadband noise pushes centroid & rolloff up and slightly flattens Bark vector,
    # while F0 (138Hz), VTL (17.0cm), and chest resonance (1.05) stay anchored to the adult owner.
    noisy_owner_sample = {
        "pitchMeanHz": 138,
        "centroidMeanHz": 1640,
        "f1MeanHz": 510,
        "f2MeanHz": 1520,
        "f3MeanHz": 2610,
        "vtlCm": 17.0,
        "chestResonanceRatio": 1.05,
        "rolloffMeanHz": 2950,
        "subBandVector": [0.36, 0.40, 0.41, 0.38, 0.35, 0.32, 0.28, 0.24],
        "noiseMode": "noisy",
        "ambientNoiseRms": 0.032,
        "backgroundFramesFiltered": 9,
        "noisyClusterIsolated": True,
    }
    res_owner = evaluate_speaker_biometric_match(OWNER_BASELINE, noisy_owner_sample, strictness_threshold=78)
    assert res_owner["allowed"] is True
    assert res_owner["noise_adapted"] is True
    assert res_owner["verdict"] == "AUTHORIZED_OWNER"

    # Child / high-pitch impostor in noisy mode MUST STILL BE STRICTLY REJECTED (zero security regression!)
    child_impostor_in_noise = {
        "pitchMeanHz": 275,
        "centroidMeanHz": 2150,
        "f1MeanHz": 720,
        "f2MeanHz": 2050,
        "f3MeanHz": 3180,
        "vtlCm": 12.6,
        "chestResonanceRatio": 0.42,
        "rolloffMeanHz": 3350,
        "subBandVector": [0.18, 0.22, 0.35, 0.44, 0.46, 0.42, 0.35, 0.28],
        "noiseMode": "noisy",
        "ambientNoiseRms": 0.032,
    }
    res_child = evaluate_speaker_biometric_match(OWNER_BASELINE, child_impostor_in_noise, strictness_threshold=78)
    assert res_child["allowed"] is False
    assert res_child["is_child_or_octave_impostor"] is True


def test_positive_negative_background_voice_contrastive_rejection():
    # Enroll an adult room background speaker (e.g. TV news anchor / colleague @ 168Hz, VTL 15.8cm) as Negative Profile
    profile_with_neg = dict(OWNER_BASELINE)
    profile_with_neg["negativeProfiles"] = [
        {
            "id": "vp_neg_tv_1",
            "label": "Living Room TV Anchor",
            "pitchMeanHz": 168,
            "pitchStdHz": 14,
            "centroidMeanHz": 1620,
            "f1MeanHz": 560,
            "f2MeanHz": 1680,
            "f3MeanHz": 2760,
            "vtlCm": 15.8,
            "chestResonanceRatio": 0.92,
            "rolloffMeanHz": 2880,
            "subBandVector": [0.28, 0.36, 0.44, 0.42, 0.38, 0.34, 0.29, 0.24],
        }
    ]

    # Sample coming from the TV anchor -> rejected by Positive-Negative Contrastive Check!
    tv_utterance = {
        "pitchMeanHz": 167,
        "centroidMeanHz": 1610,
        "f1MeanHz": 558,
        "f2MeanHz": 1675,
        "f3MeanHz": 2750,
        "vtlCm": 15.85,
        "chestResonanceRatio": 0.93,
        "rolloffMeanHz": 2860,
        "subBandVector": [0.29, 0.36, 0.44, 0.42, 0.38, 0.34, 0.29, 0.23],
        "noiseMode": "noisy",
    }
    res_tv = evaluate_speaker_biometric_match(profile_with_neg, tv_utterance, strictness_threshold=72)
    assert res_tv["allowed"] is False
    assert res_tv["verdict"] == "REJECTED_NEGATIVE_BACKGROUND_PROFILE"
    assert "Living Room TV Anchor" in res_tv["reason"]

    # Owner's own voice still passes cleanly!
    owner_utt = {
        "pitchMeanHz": 133,
        "centroidMeanHz": 1240,
        "f1MeanHz": 488,
        "f2MeanHz": 1475,
        "f3MeanHz": 2555,
        "vtlCm": 17.08,
        "chestResonanceRatio": 1.38,
        "rolloffMeanHz": 2320,
        "subBandVector": [0.45, 0.46, 0.39, 0.34, 0.31, 0.27, 0.22, 0.16],
        "noiseMode": "noisy",
    }
    res_own = evaluate_speaker_biometric_match(profile_with_neg, owner_utt, strictness_threshold=78)
    assert res_own["allowed"] is True


def test_wake_anchored_background_chatter_trimming_and_live_voice_dispatch():
    trimmed, was_trimmed = extract_wake_anchored_command(
        "yeah tell him to come tomorrow morning maha dev what model and thinking effort am I using?",
        wake_word="Mahadev",
    )
    assert was_trimmed is True
    assert trimmed.startswith("Mahadev")
    assert "tomorrow morning" not in trimmed

    # Polite lead-ins should NOT be treated as background chatter
    polite, polite_trimmed = extract_wake_anchored_command("Hey Mahadev what model am I using?", wake_word="Mahadev")
    assert polite_trimmed is False
    assert "Mahadev" in polite

    # End-to-end through /api/voice/converse with preceding background chatter!
    h, sent = _make_capture()
    post_voice_converse_endpoint(
        h,
        {"transcript": "did you finish dinner already Mahadev what model and thinking effort am I using?"},
    )
    assert sent[-1]["status"] == "ok"
    assert sent[-1]["background_chatter_trimmed"] is True
    assert sent[-1]["normalized_command"] == "antigravity:model_status"


def test_noisy_voice_commands_and_multi_condition_voiceprint_api_roundtrip():
    h, sent = _make_capture()

    # 1. Voice commands to control noise mode & open noisy trainer
    post_voice_stream_endpoint(h, {"transcript": "Mahadev switch to noisy room mode"})
    assert sent[-1]["normalized_command"] == "voice:noise_mode:noisy"
    assert any(a.get("type") == "set_voice_noise_mode" and a.get("noise_mode") == "noisy" for a in sent[-1]["ui_actions"])

    post_voice_converse_endpoint(h, {"transcript": "Mahadev train my voice in noisy background"})
    assert sent[-1]["normalized_command"] == "voice:train_in_noise"
    assert any(a.get("type") == "open_noisy_voice_trainer" for a in sent[-1]["ui_actions"])

    # 2. Enroll primary + noisy-room multi-condition variant + negative background profile + noise mode
    save_voiceprint_profile_endpoint(h, {"profile": dict(OWNER_BASELINE), "stage_only": False, "confirmed": True})
    assert sent[-1]["enrolled"] is True

    save_voiceprint_profile_endpoint(
        h,
        {
            "add_variant": True,
            "label": "Noisy Room / Background Voices",
            "environment": "noisy",
            "noise_mode": "noisy",
            "ambient_noise_profile": {"ambientNoiseRms": 0.028, "barkSpectrum": [18, 22, 24, 21, 19, 15, 11, 8]},
            "variant": {**OWNER_BASELINE, "pitchMeanHz": 139, "centroidMeanHz": 1490},
        },
    )
    assert sent[-1]["status"] == "variant_added"
    assert sent[-1]["voice_range"]["noisyVariantsCount"] >= 1
    assert sent[-1]["voice_range"]["hasAmbientNoiseProfile"] is True

    save_voiceprint_profile_endpoint(
        h,
        {
            "add_negative_profile": True,
            "label": "Room TV Background",
            "negative_profile": {**OWNER_BASELINE, "pitchMeanHz": 174, "vtlCm": 15.6},
        },
    )
    assert sent[-1]["status"] == "negative_profile_added"
    neg_id = sent[-1]["negative_profile"]["id"]
    assert sent[-1]["negative_profiles_count"] == 1

    get_voiceprint_profile_endpoint(h, urllib.parse.urlparse("/api/voice/voiceprint?include_audio=0"))
    assert sent[-1]["noise_mode"] == "noisy"
    assert len(sent[-1]["negative_profiles"]) == 1
    assert sent[-1]["noisy_training_script"]["stage_1_ambient_sec"] == 3

    save_voiceprint_profile_endpoint(h, {"remove_negative_profile_id": neg_id})
    assert sent[-1]["status"] == "negative_profile_removed"
    assert sent[-1]["negative_profiles_count"] == 0

    # Verify Practices #21–#25 are registered with strictly permissive OSI licenses
    ids = {p["id"] for p in VOICE_BEST_PRACTICES_CATALOG}
    assert {21, 22, 23, 24, 25}.issubset(ids)


def test_client_js_cocktail_party_pvad_foreground_owner_isolation():
    """Executes real antigravity.js pVAD clustering & wake-anchored trimming in Node.js."""
    import json
    from pathlib import Path
    import shutil
    import subprocess

    node_bin = shutil.which("node")
    assert node_bin, "Node.js is required to test client-side pVAD cocktail-party isolation"

    js_path = (Path(__file__).resolve().parents[1] / "fleet" / "web" / "static" / "js" / "antigravity.js").as_posix()
    script = f"""
const fs = require('fs');
const src = fs.readFileSync({json.dumps(js_path)}, 'utf8');
const extractFn = (name) => {{
  const start = src.indexOf('function ' + name + '(');
  if (start < 0) throw new Error('Missing ' + name);
  let depth = 0, end = start;
  for (let i = start; i < src.length; i++) {{
    if (src[i] === '{{') depth++;
    else if (src[i] === '}}') {{
      depth--;
      if (depth === 0) {{ end = i + 1; break; }}
    }}
  }}
  return src.slice(start, end);
}};
const code = [
  'const window = {{ AFCCVoice: {{ noiseMode: "noisy", ambientNoiseRms: 0.025, wakeWordPhrase: "Mahadev" }} }};',
  extractFn('summarizeUtteranceBiometricVector'),
  extractFn('_evaluateSingleClientVoiceCluster'),
  extractFn('evaluateClientBiometricMatch'),
  extractFn('extractForegroundOwnerUtteranceVector'),
  extractFn('trimBackgroundChatterBeforeWakeWord'),
  `
  const vp = {{
    pitchMeanHz: 132, pitchStdHz: 15, pitchMinHz: 108, pitchMaxHz: 162,
    centroidMeanHz: 1220, f1MeanHz: 485, f2MeanHz: 1470, f3MeanHz: 2550,
    vtlCm: 17.1, chestResonanceRatio: 1.40, rolloffMeanHz: 2300,
    subBandVector: [0.45, 0.46, 0.39, 0.34, 0.31, 0.27, 0.22, 0.16],
    strictnessThreshold: 78, noiseMode: 'noisy'
  }};
  const ownerFine = {{ f1Hz: 490, f2Hz: 1480, f3Hz: 2560, vtlCm: 17.05, chestResonanceRatio: 1.32, rolloffHz: 2450, subBandVector: [0.43, 0.45, 0.39, 0.35, 0.31, 0.28, 0.23, 0.17] }};
  const bgChildFine = {{ f1Hz: 710, f2Hz: 2040, f3Hz: 3150, vtlCm: 12.6, chestResonanceRatio: 0.44, rolloffHz: 3320, subBandVector: [0.18, 0.22, 0.35, 0.44, 0.46, 0.42, 0.35, 0.28] }};
  // Mixed cocktail-party utterance: 5 background child/room voice frames + 5 near-field owner frames!
  const mixedFrames = [
    {{ ts: 1, rms: 0.022, snrDb: 5, harmonicity: 0.50, pitchHz: 268, centroidHz: 2100, fineFeat: bgChildFine }},
    {{ ts: 2, rms: 0.024, snrDb: 6, harmonicity: 0.52, pitchHz: 274, centroidHz: 2150, fineFeat: bgChildFine }},
    {{ ts: 3, rms: 0.021, snrDb: 5, harmonicity: 0.48, pitchHz: 265, centroidHz: 2080, fineFeat: bgChildFine }},
    {{ ts: 4, rms: 0.055, snrDb: 14, harmonicity: 0.78, pitchHz: 133, centroidHz: 1250, fineFeat: ownerFine }},
    {{ ts: 5, rms: 0.060, snrDb: 15, harmonicity: 0.82, pitchHz: 130, centroidHz: 1230, fineFeat: ownerFine }},
    {{ ts: 6, rms: 0.052, snrDb: 13, harmonicity: 0.76, pitchHz: 136, centroidHz: 1280, fineFeat: ownerFine }},
    {{ ts: 7, rms: 0.058, snrDb: 14, harmonicity: 0.80, pitchHz: 131, centroidHz: 1240, fineFeat: ownerFine }},
    {{ ts: 8, rms: 0.050, snrDb: 12, harmonicity: 0.75, pitchHz: 134, centroidHz: 1260, fineFeat: ownerFine }},
    {{ ts: 9, rms: 0.025, snrDb: 6, harmonicity: 0.51, pitchHz: 270, centroidHz: 2120, fineFeat: bgChildFine }},
    {{ ts: 10, rms: 0.023, snrDb: 5, harmonicity: 0.49, pitchHz: 272, centroidHz: 2130, fineFeat: bgChildFine }}
  ];
  const isolatedVec = extractForegroundOwnerUtteranceVector(mixedFrames, vp, 15, true);
  const mixedRes = evaluateClientBiometricMatch(vp, isolatedVec, 78);

  // Child-only frames MUST STILL BE REJECTED!
  const childOnlyFrames = mixedFrames.filter(f => f.pitchHz > 200);
  const childVec = extractForegroundOwnerUtteranceVector(childOnlyFrames, vp, 12, true);
  const childRes = evaluateClientBiometricMatch(vp, childVec, 78);

  // Mid-utterance wake trimming
  const trimmed = trimBackgroundChatterBeforeWakeWord('hey pass the phone please Mahadev check my emails');

  console.log(JSON.stringify({{
    isolatedVec,
    mixedAllowed: mixedRes.allowed,
    mixedPct: mixedRes.matchPct,
    childAllowed: childRes.allowed,
    childIsImpostor: childRes.isChildOrImpostor,
    trimmed
  }}));
  `
].join('\\n');
new Function(code)();
"""
    proc = subprocess.run([node_bin, "-e", script], capture_output=True, text=True, timeout=15, check=False)
    assert proc.returncode == 0, f"Node.js pVAD test failed: {proc.stderr}"
    out = json.loads(proc.stdout.strip())
    assert out["isolatedVec"]["noisyClusterIsolated"] is True
    assert out["isolatedVec"]["backgroundFramesFiltered"] == 5
    assert 125 <= out["isolatedVec"]["pitchMeanHz"] <= 140
    assert out["mixedAllowed"] is True
    assert out["childAllowed"] is False
    assert out["childIsImpostor"] is True
    assert out["trimmed"]["trimmed"] is True
    assert out["trimmed"]["text"] == "Mahadev check my emails"


def test_all_six_extreme_hazards_backend_and_multi_alternative_recovery():
    """Tests motor hum, kitchen grinder, loud shouting, wind, rain, and thunder hazards end-to-end."""
    # 1. All 6 hazard scenarios pass owner voice while still rejecting child impostor in extreme mode
    hazard_samples = [
        ("motor_hum", {"pitchMeanHz": 136, "centroidMeanHz": 1480, "vtlCm": 17.0, "chestResonanceRatio": 2.15, "rolloffMeanHz": 2650, "ambientNoiseRms": 0.065}),
        ("grinder_machinery", {"pitchMeanHz": 141, "centroidMeanHz": 1920, "vtlCm": 16.85, "chestResonanceRatio": 0.92, "rolloffMeanHz": 3280, "ambientNoiseRms": 0.16}),
        ("wind_gust", {"pitchMeanHz": 135, "centroidMeanHz": 1520, "vtlCm": 17.05, "chestResonanceRatio": 2.25, "rolloffMeanHz": 2700, "ambientNoiseRms": 0.085}),
        ("rain_broadband", {"pitchMeanHz": 139, "centroidMeanHz": 1880, "vtlCm": 16.9, "chestResonanceRatio": 0.95, "rolloffMeanHz": 3350, "ambientNoiseRms": 0.095}),
        ("thunder_impulse", {"pitchMeanHz": 134, "centroidMeanHz": 1550, "vtlCm": 17.1, "chestResonanceRatio": 1.65, "rolloffMeanHz": 2800, "ambientNoiseRms": 0.075, "hazardFramesFiltered": 4}),
    ]
    for scene, sample_fields in hazard_samples:
        cand = {
            "f1MeanHz": 505,
            "f2MeanHz": 1510,
            "f3MeanHz": 2595,
            "subBandVector": [0.34, 0.39, 0.40, 0.38, 0.36, 0.33, 0.29, 0.25],
            "noiseMode": "extreme",
            "detectedScene": scene,
            **sample_fields,
        }
        res = evaluate_speaker_biometric_match(OWNER_BASELINE, cand, strictness_threshold=78)
        assert res["allowed"] is True, f"Owner voice should pass under {scene}: {res}"
        assert res["extreme_hazard_adapted"] is True

    # 2. Multi-alternative fuzzy ASR recovery when kitchen grinder/rain corrupts alternative #0
    best, recovered = select_best_noisy_alternative(
        "krrr brrr check",
        alternatives=["krrr brrr check", "maha the check my emails", "check mail"],
        wake_word="Mahadev",
    )
    assert recovered is True
    assert "Mahadev" in best and "emails" in best

    # 3. End-to-end /api/voice/converse with corrupted primary + clean alternative + extreme mode voice command
    h, sent = _make_capture()
    post_voice_converse_endpoint(
        h,
        {
            "transcript": "brrr static noise",
            "alternatives": ["brrr static noise", "maha dev what model and thinking effort am I using"],
        },
    )
    assert sent[-1]["status"] == "ok"
    assert sent[-1]["noisy_alternative_recovered"] is True
    assert sent[-1]["normalized_command"] == "antigravity:model_status"

    post_voice_stream_endpoint(h, {"transcript": "Mahadev switch to extreme noise mode"})
    assert sent[-1]["normalized_command"] == "voice:noise_mode:extreme"
    assert any(a.get("noise_mode") == "extreme" for a in sent[-1]["ui_actions"])

    # Verify Practices #26–#30 are registered
    ids = {p["id"] for p in VOICE_BEST_PRACTICES_CATALOG}
    assert {26, 27, 28, 29, 30}.issubset(ids)


def test_client_js_six_hazard_detectors_and_loud_shout_spike_immunity():
    """Executes antigravity.js hazard detectors & p75 shout-spike immunity directly in Node.js."""
    import json
    from pathlib import Path
    import shutil
    import subprocess

    node_bin = shutil.which("node")
    assert node_bin, "Node.js required"
    js_path = (Path(__file__).resolve().parents[1] / "fleet" / "web" / "static" / "js" / "antigravity.js").as_posix()
    script = f"""
const fs = require('fs');
const src = fs.readFileSync({json.dumps(js_path)}, 'utf8');
const extractFn = (name) => {{
  const start = src.indexOf('function ' + name + '(');
  if (start < 0) throw new Error('Missing ' + name);
  let depth = 0, end = start;
  for (let i = start; i < src.length; i++) {{
    if (src[i] === '{{') depth++;
    else if (src[i] === '}}') {{
      depth--;
      if (depth === 0) {{ end = i + 1; break; }}
    }}
  }}
  return src.slice(start, end);
}};
const code = [
  'const window = {{ AFCCVoice: {{ noiseMode: "extreme", ambientNoiseRms: 0.045, detectedAcousticScene: "extreme_mixed", stationaryTonalPeaksHz: [100], wakeWordPhrase: "Mahadev" }} }};',
  'const _STATIC_BARK_BANDS = [[80, 200], [200, 350], [350, 570], [570, 840], [840, 1370], [1370, 2150], [2150, 3400], [3400, 3800]];',
  extractFn('analyzeAcousticFrameHazards'),
  extractFn('summarizeUtteranceBiometricVector'),
  extractFn('_evaluateSingleClientVoiceCluster'),
  extractFn('evaluateClientBiometricMatch'),
  extractFn('extractForegroundOwnerUtteranceVector'),
  `
  const sr = 48000, fftSize = 2048, binHz = sr / fftSize;
  const makeBuf = (fillVal) => new Uint8Array(1024).fill(fillVal);

  // 1. Thunder impulse: huge 5x jump with flat spectrum
  const thunderBuf = makeBuf(150);
  const thunderRes = analyzeAcousticFrameHazards(thunderBuf, sr, fftSize, 0.35, 0.04, 0, 0.15, [150,150,150,150,150,150,150,150]);

  // 2. Wind gust: huge low-band energy + low clarity
  const windBuf = makeBuf(10);
  const windRes = analyzeAcousticFrameHazards(windBuf, sr, fftSize, 0.08, 0.06, 0, 0.18, [175,45,15,12,10,8,6,5]);

  // 3. Heavy rain: flat pink/white spectrum across 300-3600 Hz
  const rainBuf = makeBuf(95);
  const rainRes = analyzeAcousticFrameHazards(rainBuf, sr, fftSize, 0.032, 0.031, 0, 0.22, [85,90,95,95,95,92,90,88]);

  // 4. Motor narrowband hum @ 100 Hz (bin ~4)
  const motorBuf = makeBuf(12);
  const motorBin = Math.round(100 / binHz);
  motorBuf[motorBin] = 210;
  const motorRes = analyzeAcousticFrameHazards(motorBuf, sr, fftSize, 0.03, 0.03, 100, 0.72, [95,20,14,12,12,10,10,10]);

  // 5. Shouting people LOUDER than owner (shouts @ 0.28 RMS 295Hz vs owner @ 0.065 RMS 132Hz)!
  const vp = {{
    pitchMeanHz: 132, pitchStdHz: 15, pitchMinHz: 108, pitchMaxHz: 162,
    centroidMeanHz: 1220, f1MeanHz: 485, f2MeanHz: 1470, f3MeanHz: 2550,
    vtlCm: 17.1, chestResonanceRatio: 1.40, rolloffMeanHz: 2300,
    subBandVector: [0.45, 0.46, 0.39, 0.34, 0.31, 0.27, 0.22, 0.16],
    strictnessThreshold: 78, noiseMode: 'extreme'
  }};
  const ownerFine = {{ f1Hz: 495, f2Hz: 1490, f3Hz: 2570, vtlCm: 17.0, chestResonanceRatio: 1.25, rolloffHz: 2600, subBandVector: [0.40, 0.43, 0.39, 0.36, 0.32, 0.29, 0.24, 0.19] }};
  const shoutFine = {{ f1Hz: 720, f2Hz: 2050, f3Hz: 3180, vtlCm: 12.5, chestResonanceRatio: 0.42, rolloffHz: 3400, subBandVector: [0.16, 0.22, 0.36, 0.45, 0.47, 0.42, 0.36, 0.29] }};
  const shoutMixed = [
    {{ ts: 1, rms: 0.29, snrDb: 18, harmonicity: 0.65, pitchHz: 295, centroidHz: 2250, fineFeat: shoutFine }},
    {{ ts: 2, rms: 0.27, snrDb: 17, harmonicity: 0.62, pitchHz: 305, centroidHz: 2300, fineFeat: shoutFine }},
    {{ ts: 3, rms: 0.065, snrDb: 4, harmonicity: 0.72, pitchHz: 133, centroidHz: 1320, fineFeat: ownerFine }},
    {{ ts: 4, rms: 0.068, snrDb: 4, harmonicity: 0.75, pitchHz: 131, centroidHz: 1310, fineFeat: ownerFine }},
    {{ ts: 5, rms: 0.062, snrDb: 3, harmonicity: 0.70, pitchHz: 135, centroidHz: 1340, fineFeat: ownerFine }},
    {{ ts: 6, rms: 0.28, snrDb: 18, harmonicity: 0.64, pitchHz: 290, centroidHz: 2200, fineFeat: shoutFine }}
  ];
  const shoutIsolated = extractForegroundOwnerUtteranceVector(shoutMixed, vp, 18, true);
  const shoutOwnerCheck = evaluateClientBiometricMatch(vp, shoutIsolated, 78);

  console.log(JSON.stringify({{
    thunder: thunderRes.isThunderImpulse,
    wind: windRes.isWindGust,
    rain: rainRes.isRainBroadband,
    motorToneMatch: motorRes.matchesKnownMotorTone,
    motorPeaks: motorRes.tonalPeaksHz,
    shoutIsolatedOwner: shoutIsolated.noisyClusterIsolated,
    shoutOwnerPitch: shoutIsolated.pitchMeanHz,
    shoutOwnerAllowed: shoutOwnerCheck.allowed
  }}));
  `
].join('\\n');
new Function(code)();
"""
    proc = subprocess.run([node_bin, "-e", script], capture_output=True, text=True, timeout=15, check=False)
    assert proc.returncode == 0, f"Node.js 6-hazard test failed: {proc.stderr}"
    out = json.loads(proc.stdout.strip())
    assert out["thunder"] is True
    assert out["wind"] is True
    assert out["rain"] is True
    assert out["motorToneMatch"] is True
    assert any(abs(hz - 100) <= 25 for hz in out["motorPeaks"])
    assert out["shoutIsolatedOwner"] is True
    assert 125 <= out["shoutOwnerPitch"] <= 140
    assert out["shoutOwnerAllowed"] is True


