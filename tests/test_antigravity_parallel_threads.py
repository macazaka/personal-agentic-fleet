"""
Tests for isolated multi-thread & multi-LLM parallel agent execution in Antigravity Live:
  1. Concurrent per-thread CLI conversation leases (zero cross-thread collision)
  2. Thread CRUD, per-thread LLM + Thinking Effort pinning, and main-thread protection
  3. Multi-LLM Arena Fan-Out (`dispatch_parallel_fanout(prompt=..., models=[...])`) running
     Antigravity CLI + Hyperscaler (Ollama) + Developer Tool (GitHub Copilot) in parallel
  4. Multi-Task Sub-Agent Swarm (`/fanout` & `tasks=[...]`) and REST API endpoints
"""

import copy
import time
from unittest.mock import MagicMock, patch
import urllib.parse

import pytest


@pytest.fixture(autouse=True)
def _isolate_parallel_threads():
    import fleet.core.antigravity_mirror as agm

    orig_threads = copy.deepcopy(agm._PARALLEL_THREADS)
    orig_active_tid = agm._ACTIVE_UI_THREAD_ID
    orig_leases = dict(agm._THREAD_CONV_LEASE_OWNERS)
    orig_usage = copy.deepcopy(agm._SESSION_USAGE_TELEMETRY)
    orig_limit = agm.get_max_parallel_agents()
    agm.set_max_parallel_agents(6)
    try:
        yield
    finally:
        agm.shutdown_all_parallel_agents()
        agm._PARALLEL_THREADS.clear()
        agm._PARALLEL_THREADS.update(orig_threads)
        agm._ACTIVE_UI_THREAD_ID = orig_active_tid
        agm._THREAD_CONV_LEASE_OWNERS.clear()
        agm._THREAD_CONV_LEASE_OWNERS.update(orig_leases)
        agm._SESSION_USAGE_TELEMETRY.clear()
        agm._SESSION_USAGE_TELEMETRY.update(orig_usage)
        agm.set_max_parallel_agents(orig_limit)


def test_per_thread_isolated_cli_conversation_leases():
    import fleet.core.antigravity_mirror as agm

    t1 = agm.create_parallel_thread(title="Thread Neon", model="gemini-4-neon-high")
    t2 = agm.create_parallel_thread(title="Thread Claude", model="claude-opus-5-5-high")

    # Two parallel workers on two distinct threads BOTH get primary lease continuity simultaneously!
    ok1, conv1 = agm._acquire_cli_conversation_lease("Agent-1", thread_id=t1["thread_id"])
    ok2, conv2 = agm._acquire_cli_conversation_lease("Agent-2", thread_id=t2["thread_id"])
    assert ok1 is True and conv1 is None
    assert ok2 is True and conv2 is None

    # Release with distinct conversation IDs -> each thread remembers its OWN conversation ID!
    agm._release_cli_conversation_lease("Agent-1", "conv-neon-111", thread_id=t1["thread_id"])
    agm._release_cli_conversation_lease("Agent-2", "conv-claude-222", thread_id=t2["thread_id"])

    ok1_again, conv1_again = agm._acquire_cli_conversation_lease("Agent-3", thread_id=t1["thread_id"])
    ok2_again, conv2_again = agm._acquire_cli_conversation_lease("Agent-4", thread_id=t2["thread_id"])
    assert ok1_again is True and conv1_again == "conv-neon-111"
    assert ok2_again is True and conv2_again == "conv-claude-222"
    agm._release_cli_conversation_lease("Agent-3", "conv-neon-111", thread_id=t1["thread_id"])
    agm._release_cli_conversation_lease("Agent-4", "conv-claude-222", thread_id=t2["thread_id"])


def test_thread_crud_and_per_thread_model_effort_pinning():
    import fleet.core.antigravity_mirror as agm

    t = agm.create_parallel_thread(title="Backend Refactor", model="gemini-4-carbon-low")
    tid = t["thread_id"]
    assert t["model"] == "gemini-4-carbon-low"
    assert t["effort"] == "Low"

    updated = agm.update_parallel_thread(tid, title="Backend Deep Dive", effort="High")
    assert updated is not None
    assert updated["title"] == "Backend Deep Dive"
    assert updated["model"] == "gemini-4-carbon-high"
    assert updated["effort"] == "High"

    # Main thread cannot be deleted
    assert agm.delete_parallel_thread("main") is False
    assert agm.delete_parallel_thread(tid) is True


def test_multi_llm_parallel_arena_fanout_across_backends():
    """Runs one prompt concurrently across Ollama (Hyperscaler) + GitHub Copilot + Claude API in isolated threads."""
    import fleet.core.antigravity_mirror as agm

    def _fake_hs_complete(self_gw, prompt, provider="google", model=None, **kwargs):
        time.sleep(0.05)
        return {
            "status": "SUCCESS",
            "provider": provider,
            "model": model or provider,
            "tokens_used": 42,
            "text": f"Reply from {provider}:{model}",
        }

    def _fake_copilot(prompt):
        time.sleep(0.05)
        return {"status": "success", "output": "Reply from GitHub Copilot CLI"}

    with patch("fleet.core.hyperscalers.HyperscalerGateway.complete", new=_fake_hs_complete), \
         patch("fleet.core.dev_tools.execute_github_copilot_command", side_effect=_fake_copilot):
        res = agm.dispatch_parallel_fanout(
            prompt="Compare event loop architectures",
            models=["ollama-llama3", "azure-gpt-4o-mini", "github-copilot"],
        )

        assert res["status"] == "success"
        assert res["dispatched_count"] == 3
        assert res["queued_count"] == 0
        tids = [d["thread_id"] for d in res["dispatched"]]
        assert len(set(tids)) == 3

        # Wait for all 3 parallel background threads to complete
        deadline = time.time() + 5.0
        while time.time() < deadline and agm.get_active_agent_count() > 0:
            time.sleep(0.05)

    assert agm.get_active_agent_count() == 0
    state = agm.list_parallel_threads()
    by_tid = {t["thread_id"]: t for t in state["threads"]}
    for tid in tids:
        msgs = by_tid[tid]["messages"]
        assert len(msgs) == 2
        assert msgs[0]["role"] == "user"
        assert msgs[1]["role"] == "assistant"
        assert "Reply from" in msgs[1]["text"]


def test_parallel_subtask_swarm_and_threads_api():
    import fleet.core.antigravity_mirror as agm
    from fleet.api.antigravity_api import get_threads, post_parallel_dispatch, post_threads

    def _fake_hs_complete(self_gw, prompt, provider="google", model=None, **kwargs):
        return {"status": "SUCCESS", "provider": provider, "model": model, "tokens_used": 10, "text": f"Done: {prompt}"}

    sent = []
    handler = MagicMock()
    handler._send_json.side_effect = lambda p, *a: sent.append(p)

    with patch("fleet.core.hyperscalers.HyperscalerGateway.complete", new=_fake_hs_complete):
        post_parallel_dispatch(handler, {
            "tasks": [
                {"prompt": "Audit SQLite indexes", "model": "ollama-llama3"},
                {"prompt": "Audit CSS bundle size", "model": "ollama-llama3"},
            ]
        })
        assert sent[-1]["status"] == "success"
        assert sent[-1]["dispatched_count"] == 2

        deadline = time.time() + 5.0
        while time.time() < deadline and agm.get_active_agent_count() > 0:
            time.sleep(0.05)

    post_threads(handler, {"action": "create", "title": "API Thread", "model": "gemini-4-carbon-medium"})
    created_tid = sent[-1]["thread"]["thread_id"]

    get_threads(handler, urllib.parse.urlparse("/api/antigravity/threads"))
    assert any(t["thread_id"] == created_tid for t in sent[-1]["threads"])

    post_threads(handler, {"action": "clear", "thread_id": created_tid})
    assert sent[-1]["status"] == "success"

    post_threads(handler, {"action": "delete", "thread_id": created_tid})
    assert sent[-1]["status"] == "success"
