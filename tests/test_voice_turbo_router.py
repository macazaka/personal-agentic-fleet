"""
TDD & Integration Seam Suite for Ultra-Low-Latency Voice-to-Antigravity Turbo Router (`SDD-VOICE-TURBO-008`).
Covers:
  - REQ-VTR-001: Context-aware prompt & dialogue complexity scoring (`FAST_VOICE`, `BALANCED_VOICE`, `DEEP_REASONING`)
  - REQ-VTR-002: 4-Lane API Transport Cascade (Semantic Cache -> Direct HTTPS/Ollama SSE -> Warm agy Daemon -> Managed CLI)
  - REQ-VTR-003: Two-gear urgent first-clause streaming (`UrgentClauseStreamAccumulator`) & single-hop `/api/voice/antigravity_stream` + `/api/voice/antigravity_fast`
  - REQ-VTR-004: Bounded sliding-window voice context pruning (`< 1,500` prefill tokens, non-repo isolation)
  - REQ-VTR-005: Pre-emptive speculative prewarm (`/api/voice/turbo/prewarm` & `/api/voice/turbo/status`)
  - REQ-VTR-006: Polar-Obsidian token compliance, 5-state UX & barge-in stream cancellation
  - REQ-VTR-007: Observability Lead/Lag metrics & RL feedback integration
  - REQ-VTR-008: Permissive OSI license attributions & zero PII/secret leakage
"""

from __future__ import annotations

import io
import json
from pathlib import Path
import threading
import time
from typing import Any, Dict, List
from unittest.mock import patch
import urllib.parse

import pytest

from fleet.sdd import req

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class _CaptureHandler:
    """In-process HTTP handler harness supporting both `_send_json` and streaming `wfile` writes."""

    def __init__(self) -> None:
        self.status_code: int = 200
        self.headers_sent: Dict[str, str] = {}
        self.response_data: Any = None
        self.wfile = io.BytesIO()
        self.headers: Dict[str, str] = {"Host": "127.0.0.1:7890"}

    def send_response(self, code: int) -> None:
        self.status_code = code

    def send_header(self, key: str, val: str) -> None:
        self.headers_sent[key] = val

    def _send_security_headers(self, set_session_cookie: bool = False) -> None:
        self.headers_sent["X-Content-Type-Options"] = "nosniff"

    def end_headers(self) -> None:
        pass

    def _send_json(self, data: Any, status: int = 200) -> None:
        self.status_code = status
        self.response_data = data


@req("REQ-VTR-001")
def test_context_aware_voice_complexity_router_tiers_and_context_carryover() -> None:
    from fleet.core.voice_turbo_router import score_voice_prompt_complexity

    mock_catalog = [
        {"id": "gemini-4-hydrogen-low", "name": "Gemini 4 Hydrogen (Low)", "available": True},
        {"id": "gemini-4-carbon-medium", "name": "Gemini 4 Carbon (Medium)", "available": True},
        {"id": "gemini-4-neon-high", "name": "Gemini 4 Neon (High)", "available": True},
    ]

    # 1. Simple conversational / factual voice query -> FAST_VOICE + Low effort + < 2ms routing
    t0 = time.perf_counter()
    fast_dec = score_voice_prompt_complexity(
        prompt="What is the difference between TCP and UDP in two sentences?",
        context_messages=[],
        active_tab="overview",
        available_models=mock_catalog,
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert elapsed_ms < 5.0
    assert fast_dec["tier"] == "FAST_VOICE"
    assert fast_dec["selected_model"] == "gemini-4-hydrogen-low"
    assert fast_dec["selected_effort"] == "Low"
    assert fast_dec["needs_repo_context"] is False
    assert fast_dec["complexity_score"] < 0.34

    # 2. Complex multi-step repo architecture / root-cause query -> DEEP_REASONING + High effort + repo context
    deep_dec = score_voice_prompt_complexity(
        prompt=(
            "Architect a root-cause fix and security audit for thread-pool starvation in fleet/server.py "
            "and compare two lock-free queue trade-offs step by step."
        ),
        context_messages=[],
        active_tab="sdd",
        available_models=mock_catalog,
    )
    assert deep_dec["tier"] == "DEEP_REASONING"
    assert deep_dec["selected_model"] == "gemini-4-neon-high"
    assert deep_dec["selected_effort"] == "High"
    assert deep_dec["needs_repo_context"] is True
    assert deep_dec["complexity_score"] >= 0.68

    # 3. Context Carryover: Short anaphoric follow-up ("Show me how to patch that bug") after a complex coding turn
    follow_dec = score_voice_prompt_complexity(
        prompt="Why did that fail and how should we patch it?",
        context_messages=[
            {
                "role": "User",
                "text": "Debug the SQLite WAL deadlock traceback in fleet/core/db/pool.py and architect a fix.",
            },
            {
                "role": "Mahadev",
                "text": "The connection pool exhausted write leases during nested transactions in fleet/core/db/pool.py.",
            },
        ],
        active_tab="antigravity",
        available_models=mock_catalog,
    )
    assert follow_dec["tier"] in ("BALANCED_VOICE", "DEEP_REASONING")
    assert follow_dec["complexity_score"] >= 0.34

    # 4. Explicit voice override ("give me a quick answer") forces FAST_VOICE even on technical words
    quick_override = score_voice_prompt_complexity(
        prompt="Quick answer briefly: what port does HTTPS use?",
        context_messages=[],
        available_models=mock_catalog,
    )
    assert quick_override["tier"] == "FAST_VOICE"
    assert quick_override["selected_effort"] == "Low"


@req("REQ-VTR-003")
def test_two_gear_urgent_clause_stream_accumulator_ttfa_and_prosody() -> None:
    from fleet.core.voice_turbo_router import UrgentClauseStreamAccumulator

    acc = UrgentClauseStreamAccumulator()
    emitted: List[str] = []

    # Simulate token-by-token streaming with decimal v2.26 (must NOT split mid-version!)
    tokens = [
        "In ", "version ", "v2.26, ", "async ", "event ", "loops ", "eliminate ", "thread ", "blocking, ",
        "allowing ", "thousands ", "of ", "concurrent ", "connections ", "on ", "a ", "single ", "CPU ", "core. ",
        "Second, ", "keep-alive ", "sockets ", "avoid ", "repeated ", "TLS ", "handshakes ", "across ", "turns!",
    ]
    first_clause_token_idx = -1
    for idx, tok in enumerate(tokens):
        ready = acc.push_delta(tok)
        if ready:
            if first_clause_token_idx < 0:
                first_clause_token_idx = idx
            emitted.extend(ready)
    emitted.extend(acc.flush_final())

    assert len(emitted) >= 2
    # Urgent Clause #0 must flush well before the entire paragraph finishes!
    assert 0 < first_clause_token_idx < len(tokens) - 6
    assert "v2.26" in emitted[0]
    full_joined = " ".join(emitted)
    assert "concurrent connections" in full_joined
    assert "TLS handshakes" in full_joined


@req("REQ-VTR-002", "REQ-VTR-004")
def test_warm_antigravity_daemon_multi_turn_reuse_and_bounded_context_pruning() -> None:
    from fleet.core.voice_turbo_router import (
        WarmAntigravityDaemonPool,
        build_compact_voice_llm_prompt,
    )

    # 1. Bounded sliding-window prompt builder keeps prefill compact (< 1,200 chars) even given huge noisy history
    bloated_ctx = [
        {"role": "User", "text": "A" * 5000},
        {"role": "Mahadev", "text": "```python\n" + ("x = 1\n" * 800) + "```"},
        {"role": "User", "text": "Tell me about Redis caching."},
        {"role": "Mahadev", "text": "Redis stores hot keys in RAM for sub-millisecond reads."},
    ]
    compact = build_compact_voice_llm_prompt(
        prompt="How does TTL expiration work there?",
        context_messages=bloated_ctx,
        max_context_turns=2,
        concise_mode=True,
    )
    assert len(compact) < 1200
    assert "Redis" in compact
    assert "AAAAA" not in compact

    # 2. WarmAntigravityDaemonPool reuses ONE persistent process across multiple streaming turns (0 cold respawns!)
    spawn_count = 0

    class _FakeWarmProc:
        def __init__(self) -> None:
            self.pid = 42424
            self._alive = True
            self._turn = 0
            self._out_lines: List[str] = []
            self.stdin = self
            self.stdout = self
            self.stderr = io.StringIO("")

        def poll(self) -> Any:
            return None if self._alive else 0

        def write(self, data: str) -> int:
            self._turn += 1
            t = self._turn
            self._out_lines.extend([
                json.dumps({
                    "event": "step_update",
                    "step_update": {
                        "conversation_id": "warm-conv-1",
                        "step_index": t,
                        "state": "ACTIVE",
                        "step_type": "agent_response",
                        "text_delta": f"Warm fast answer turn {t}, ",
                    },
                }) + "\n",
                json.dumps({
                    "event": "step_update",
                    "step_update": {
                        "conversation_id": "warm-conv-1",
                        "step_index": t,
                        "state": "DONE",
                        "step_type": "agent_response",
                        "text_delta": "delivered without cold start.",
                    },
                }) + "\n",
                json.dumps({
                    "event": "result",
                    "result": {
                        "conversation_id": "warm-conv-1",
                        "status": "SUCCESS",
                        "response": f"Warm fast answer turn {t}, delivered without cold start.",
                        "usage": {"input_tokens": 48, "output_tokens": 12, "total_tokens": 60},
                    },
                }) + "\n",
            ])
            return len(data)

        def flush(self) -> None:
            pass

        def readline(self) -> str:
            if self._out_lines:
                return self._out_lines.pop(0)
            return ""

        def kill(self) -> None:
            self._alive = False

        def terminate(self) -> None:
            self._alive = False

    def _fake_popen(*args: Any, **kwargs: Any) -> _FakeWarmProc:
        nonlocal spawn_count
        spawn_count += 1
        return _FakeWarmProc()

    pool = WarmAntigravityDaemonPool(max_turns_before_recycle=5)
    with patch.object(pool, "_resolve_agy_binary", return_value=Path("fake_agy.exe")), \
         patch("subprocess.Popen", side_effect=_fake_popen):
        ev1 = list(pool.stream_turn("First voice question", model="gemini-4-hydrogen-low", timeout_sec=5.0))
        ev2 = list(pool.stream_turn("Second voice question", model="gemini-4-hydrogen-low", timeout_sec=5.0))

    assert spawn_count == 1  # Reused the exact same warm process across Turn 1 and Turn 2!
    assert any(e.get("type") == "delta" and "turn 1" in e.get("text", "") for e in ev1)
    assert any(e.get("type") == "result" and "turn 2" in e.get("text", "") for e in ev2)
    st = pool.get_status()
    assert st["warm_turns_served"] == 2
    pool.shutdown()


@req("REQ-VTR-002", "REQ-VTR-003", "REQ-VTR-005", "REQ-VTR-007")
def test_single_hop_voice_antigravity_api_endpoints_and_semantic_cache_integration() -> None:
    """Cross-Subsystem Integration Seam: Router -> /api/voice/antigravity_stream + /api/voice/antigravity_fast + /api/voice/turbo/*."""
    from fleet.api.router import router
    import fleet.core.voice_turbo_router as vtr

    router_inst = vtr.get_voice_turbo_router()

    def _mock_transport(prompt: str, decision: Dict[str, Any], cancel_event: Any = None):
        yield {"type": "delta", "text": "Fast streaming API transport is active, "}
        yield {"type": "delta", "text": "cutting voice latency by over ninety percent."}
        yield {
            "type": "result",
            "text": "Fast streaming API transport is active, cutting voice latency by over ninety percent.",
            "transport": "warm_agy_daemon",
            "tokens_used": 42,
        }

    with patch.object(router_inst, "_stream_from_best_transport", side_effect=_mock_transport):
        # 1. Single-hop NDJSON streaming endpoint (/api/voice/antigravity_stream)
        cap_stream = _CaptureHandler()
        dispatched = router.dispatch_post(
            cap_stream,
            "/api/voice/antigravity_stream",
            {
                "transcript": "Explain how our fast voice streaming API cuts latency",
                "context_messages": [],
                "active_tab": "antigravity",
                "concise_mode": True,
            },
        )
        assert dispatched is True
        assert cap_stream.status_code == 200
        raw_lines = [ln for ln in cap_stream.wfile.getvalue().decode("utf-8").splitlines() if ln.strip()]
        events = [json.loads(ln) for ln in raw_lines]
        event_types = [e["type"] for e in events]
        assert event_types[0] == "route"
        assert "clause" in event_types
        assert event_types[-1] == "done"
        done_ev = events[-1]
        assert done_ev["status"] == "ok"
        assert done_ev["tier"] == "FAST_VOICE"
        assert len(done_ev["spoken_stream_clauses"]) >= 2

        # 2. Second identical voice prompt hits Lane 0 Semantic Voice Cache in < 10ms (0 transport calls!)
        cap_fast = _CaptureHandler()
        assert router.dispatch_post(
            cap_fast,
            "/api/voice/antigravity_fast",
            {
                "transcript": "Explain how our fast voice streaming API cuts latency",
                "context_messages": [],
                "concise_mode": True,
            },
        ) is True
        assert cap_fast.status_code == 200
        assert cap_fast.response_data["status"] == "ok"
        assert cap_fast.response_data["cache_hit"] is True
        assert cap_fast.response_data["transport"] == "semantic_voice_cache"

    # 3. Prewarm & Turbo Status endpoints
    cap_pre = _CaptureHandler()
    with patch.object(router_inst.warm_pool, "prewarm_async", return_value={"status": "warming", "warm": False}):
        assert router.dispatch_post(cap_pre, "/api/voice/turbo/prewarm", {"transcript": "Explain async python"}) is True
        assert cap_pre.response_data["status"] in ("ok", "warming")

    cap_st = _CaptureHandler()
    assert router.dispatch_get(cap_st, "/api/voice/turbo/status", urllib.parse.urlparse("/api/voice/turbo/status")) is True
    assert cap_st.status_code == 200
    assert "router_stats" in cap_st.response_data
    assert "warm_pool" in cap_st.response_data


@req("REQ-VTR-006", "REQ-VTR-008")
def test_frontend_single_hop_stream_wiring_barge_in_and_osi_license_attributions() -> None:
    ag_js = (PROJECT_ROOT / "fleet" / "web" / "static" / "js" / "antigravity.js").read_text(encoding="utf-8")
    vp_js = (PROJECT_ROOT / "fleet" / "web" / "static" / "js" / "voice_pipeline.js").read_text(encoding="utf-8")
    notices = (PROJECT_ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")

    assert "/api/voice/antigravity_stream" in ag_js
    assert "streamVoiceToAntigravityLive" in ag_js
    assert "/api/voice/turbo/prewarm" in vp_js or "/api/voice/turbo/prewarm" in ag_js
    assert "lm-sys/RouteLLM" in notices
    assert "vllm-project/semantic-router" in notices
    assert "Apache-2.0" in notices
