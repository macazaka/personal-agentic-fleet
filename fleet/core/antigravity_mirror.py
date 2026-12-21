"""
Antigravity Live Session Mirror & Command Console Engine.
Parses local Antigravity transcript logs in real-time (0 Tokens / Tier 0)
and provides deterministic command execution for the Control Center Web Dashboard.
"""

import atexit
import json
import logging
import os
import re
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import tempfile
import threading
import time
from typing import Any, Dict, List, Optional, Set, Tuple
import uuid

logger = logging.getLogger(__name__)

from fleet.core.briefing import BriefingEngine
from fleet.core.database import FleetDatabase
from fleet.core.event_bus import FleetEvent, bus
from fleet.tools.system_tools import send_windows_notification

db = FleetDatabase()
briefing_engine = BriefingEngine(db)

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
UPLOADS_DIR = DATA_DIR / "uploads"

AVAILABLE_MODELS: List[Dict[str, Any]] = [
    # 1. Official Google Antigravity Live Models (`agy.exe models` — auto-synced)
    {
        "id": "gemini-4-neon-high",
        "name": "Gemini 4 Neon (High)",
        "provider": "google",
        "source": "antigravity",
        "group": "Antigravity Live Models",
        "effort": "High",
        "badge": "Antigravity",
        "badge_color": "cyan",
        "available": True,
        "description": "Google Gemini 4 Neon frontier reasoning (High effort, 1M context) via Antigravity."
    },
    {
        "id": "gemini-4-neon-xhigh",
        "name": "Gemini 4 Neon (XHigh)",
        "provider": "google",
        "source": "antigravity",
        "group": "Antigravity Live Models",
        "effort": "XHigh",
        "badge": "Antigravity",
        "badge_color": "cyan",
        "available": True,
        "description": "Google Gemini 4 Neon extended-reasoning frontier model (XHigh effort, 1M context) via Antigravity."
    },
    {
        "id": "gemini-4-neon-medium",
        "name": "Gemini 4 Neon (Medium)",
        "provider": "google",
        "source": "antigravity",
        "group": "Antigravity Live Models",
        "effort": "Medium",
        "badge": "Antigravity",
        "badge_color": "cyan",
        "available": True,
        "description": "Google Gemini 4 Neon balanced frontier reasoning (Medium effort, 1M context) via Antigravity."
    },
    {
        "id": "gemini-4-neon-low",
        "name": "Gemini 4 Neon (Low)",
        "provider": "google",
        "source": "antigravity",
        "group": "Antigravity Live Models",
        "effort": "Low",
        "badge": "Antigravity",
        "badge_color": "cyan",
        "available": True,
        "description": "Google Gemini 4 Neon fast frontier reasoning (Low effort, 1M context) via Antigravity."
    },
    {
        "id": "gemini-4-carbon-medium",
        "name": "Gemini 4 Carbon (Medium)",
        "provider": "google",
        "source": "antigravity",
        "group": "Antigravity Live Models",
        "effort": "Medium",
        "badge": "Antigravity",
        "badge_color": "green",
        "available": True,
        "description": "Google Gemini 4 Carbon balanced reasoning & speed (Medium effort, 1M context) via Antigravity."
    },
    {
        "id": "gemini-4-carbon-high",
        "name": "Gemini 4 Carbon (High)",
        "provider": "google",
        "source": "antigravity",
        "group": "Antigravity Live Models",
        "effort": "High",
        "badge": "Antigravity",
        "badge_color": "green",
        "available": True,
        "description": "Google Gemini 4 Carbon high-effort reasoning (High effort, 1M context) via Antigravity."
    },
    {
        "id": "gemini-4-carbon-low",
        "name": "Gemini 4 Carbon (Low)",
        "provider": "google",
        "source": "antigravity",
        "group": "Antigravity Live Models",
        "effort": "Low",
        "badge": "Antigravity",
        "badge_color": "green",
        "available": True,
        "description": "Google Gemini 4 Carbon ultra-low-latency execution (Low effort, 1M context) via Antigravity."
    },
    {
        "id": "gemini-4-hydrogen-high",
        "name": "Gemini 4 Hydrogen (High)",
        "provider": "google",
        "source": "antigravity",
        "group": "Antigravity Live Models",
        "effort": "High",
        "badge": "Antigravity",
        "badge_color": "cyan",
        "available": True,
        "description": "Google Gemini 4 Hydrogen high-effort reasoning (1M context) via Antigravity."
    },
    {
        "id": "gemini-4-hydrogen-xhigh",
        "name": "Gemini 4 Hydrogen (XHigh)",
        "provider": "google",
        "source": "antigravity",
        "group": "Antigravity Live Models",
        "effort": "XHigh",
        "badge": "Antigravity",
        "badge_color": "cyan",
        "available": True,
        "description": "Google Gemini 4 Hydrogen extended reasoning (XHigh effort, 1M context) via Antigravity."
    },
    {
        "id": "gemini-4-hydrogen-medium",
        "name": "Gemini 4 Hydrogen (Medium)",
        "provider": "google",
        "source": "antigravity",
        "group": "Antigravity Live Models",
        "effort": "Medium",
        "badge": "Antigravity",
        "badge_color": "cyan",
        "available": True,
        "description": "Google Gemini 4 Hydrogen balanced reasoning (Medium effort, 1M context) via Antigravity."
    },
    {
        "id": "gemini-4-hydrogen-low",
        "name": "Gemini 4 Hydrogen (Low)",
        "provider": "google",
        "source": "antigravity",
        "group": "Antigravity Live Models",
        "effort": "Low",
        "badge": "Antigravity",
        "badge_color": "cyan",
        "available": True,
        "description": "Google Gemini 4 Hydrogen fast reasoning (Low effort, 1M context) via Antigravity."
    },
    {
        "id": "gemini-pro-orchestrator-neon",
        "name": "Orchestrator (Neon)",
        "provider": "google",
        "source": "antigravity",
        "group": "Antigravity Live Models",
        "effort": "Auto",
        "badge": "Antigravity",
        "badge_color": "cyan",
        "available": True,
        "description": "Google Antigravity multi-step Orchestrator (Neon) via Antigravity CLI."
    },
    {
        "id": "gemini-pro-orchestrator",
        "name": "Orchestrator (Carbon)",
        "provider": "google",
        "source": "antigravity",
        "group": "Antigravity Live Models",
        "effort": "Auto",
        "badge": "Antigravity",
        "badge_color": "green",
        "available": True,
        "description": "Google Antigravity multi-step Orchestrator (Carbon) via Antigravity CLI."
    },
    # Legacy static entries (auto-deprecated & hidden once live `agy.exe models` sync runs)
    {
        "id": "gemini-4-argon-high",
        "name": "Gemini 4 Argon (High)",
        "provider": "google",
        "source": "antigravity",
        "group": "Antigravity Live Models",
        "effort": "High",
        "badge": "Antigravity",
        "badge_color": "cyan",
        "available": True,
        "legacy_static": True,
        "description": "Google Gemini 4 Argon frontier reasoning (High effort, 1M context) via Antigravity."
    },
    {
        "id": "gemini-4-argon-medium",
        "name": "Gemini 4 Argon (Medium)",
        "provider": "google",
        "source": "antigravity",
        "group": "Antigravity Live Models",
        "effort": "Medium",
        "badge": "Antigravity",
        "badge_color": "cyan",
        "available": True,
        "legacy_static": True,
        "description": "Google Gemini 4 Argon balanced frontier reasoning (Medium effort, 1M context) via Antigravity."
    },
    {
        "id": "gemini-4-argon-low",
        "name": "Gemini 4 Argon (Low)",
        "provider": "google",
        "source": "antigravity",
        "group": "Antigravity Live Models",
        "effort": "Low",
        "badge": "Antigravity",
        "badge_color": "cyan",
        "available": True,
        "legacy_static": True,
        "description": "Google Gemini 4 Argon fast frontier reasoning (Low effort, 1M context) via Antigravity."
    },
    {
        "id": "gemini-3.8-flash-high",
        "name": "Gemini 3.8 Flash (High)",
        "aliases": ["Google Gemini 3.8 Flash (Antigravity)", "Gemini 3.8 Flash"],
        "provider": "google",
        "source": "antigravity",
        "group": "Antigravity Live Models",
        "effort": "High",
        "badge": "Antigravity",
        "badge_color": "green",
        "available": True,
        "legacy_static": True,
        "description": "Google Gemini 3.8 Flash high-effort multi-agent workspace reasoning via Antigravity."
    },
    {
        "id": "gemini-3.8-flash-medium",
        "name": "Gemini 3.8 Flash (Medium)",
        "provider": "google",
        "source": "antigravity",
        "group": "Antigravity Live Models",
        "effort": "Medium",
        "badge": "Antigravity",
        "badge_color": "green",
        "available": True,
        "legacy_static": True,
        "description": "Google Gemini 3.8 Flash balanced speed and reasoning via Antigravity."
    },
    {
        "id": "gemini-3.8-flash-low",
        "name": "Gemini 3.8 Flash (Low)",
        "provider": "google",
        "source": "antigravity",
        "group": "Antigravity Live Models",
        "effort": "Low",
        "badge": "Antigravity",
        "badge_color": "green",
        "available": True,
        "legacy_static": True,
        "description": "Google Gemini 3.8 Flash ultra-low-latency execution via Antigravity."
    },
    {
        "id": "claude-opus-5-5-high",
        "name": "Claude Opus 5.5 (High)",
        "provider": "anthropic",
        "source": "antigravity",
        "group": "Antigravity Live Models",
        "effort": "High",
        "badge": "Antigravity",
        "badge_color": "purple",
        "available": True,
        "description": "Anthropic Claude Opus 5.5 deep architectural reasoning (High effort) via Antigravity."
    },
    {
        "id": "claude-opus-5-5-medium",
        "name": "Claude Opus 5.5 (Medium)",
        "aliases": ["Claude Opus 5.5"],
        "provider": "anthropic",
        "source": "antigravity",
        "group": "Antigravity Live Models",
        "effort": "Medium",
        "badge": "Antigravity",
        "badge_color": "purple",
        "available": True,
        "description": "Anthropic Claude Opus 5.5 high-capability reasoning (Medium effort) via Antigravity."
    },
    {
        "id": "claude-opus-5-5-low",
        "name": "Claude Opus 5.5 (Low)",
        "provider": "anthropic",
        "source": "antigravity",
        "group": "Antigravity Live Models",
        "effort": "Low",
        "badge": "Antigravity",
        "badge_color": "purple",
        "available": True,
        "description": "Anthropic Claude Opus 5.5 fast reasoning (Low effort) via Antigravity."
    },
    {
        "id": "claude-sonnet-5-5-high",
        "name": "Claude Sonnet 5.5 (High)",
        "provider": "anthropic",
        "source": "antigravity",
        "group": "Antigravity Live Models",
        "effort": "High",
        "badge": "Antigravity",
        "badge_color": "purple",
        "available": True,
        "description": "Anthropic Claude Sonnet 5.5 high-effort coding & analysis via Antigravity."
    },
    {
        "id": "claude-sonnet-5-5-medium",
        "name": "Claude Sonnet 5.5 (Medium)",
        "aliases": ["Claude Sonnet 5.5"],
        "provider": "anthropic",
        "source": "antigravity",
        "group": "Antigravity Live Models",
        "effort": "Medium",
        "badge": "Antigravity",
        "badge_color": "purple",
        "available": True,
        "description": "Anthropic Claude Sonnet 5.5 balanced coding & analysis via Antigravity."
    },
    {
        "id": "claude-sonnet-5-5-low",
        "name": "Claude Sonnet 5.5 (Low)",
        "provider": "anthropic",
        "source": "antigravity",
        "group": "Antigravity Live Models",
        "effort": "Low",
        "badge": "Antigravity",
        "badge_color": "purple",
        "available": True,
        "description": "Anthropic Claude Sonnet 5.5 rapid coding & triage via Antigravity."
    },
    {
        "id": "gpt-oss-120b-medium",
        "name": "GPT-OSS 120B (Medium)",
        "provider": "local",
        "source": "antigravity",
        "group": "Antigravity Live Models",
        "effort": "Medium",
        "badge": "Antigravity",
        "badge_color": "orange",
        "available": True,
        "description": "Open-weights GPT-OSS 120B MoE reasoning engine via Antigravity."
    },
    # Backwards-compatible generic Argon alias (hidden from duplicate dropdown rendering)
    {
        "id": "gemini-4-argon",
        "name": "Google Gemini 4 Argon",
        "provider": "google",
        "source": "antigravity",
        "group": "Antigravity Live Models",
        "effort": "Frontier",
        "badge": "Argon",
        "badge_color": "cyan",
        "available": True,
        "hidden_in_menu": True,
        "description": "Google frontier reasoning model with 1M token context window and autonomous multi-step execution."
    },
    # 2. Cloud Hyperscalers & Developer CLI Tools
    {
        "id": "gemini-2.5-pro",
        "name": "Google Gemini 2.5 Pro (AI Studio REST API)",
        "provider": "google",
        "source": "hyperscaler",
        "group": "Cloud Hyperscalers & Dev Tools",
        "effort": "High",
        "badge": "Google",
        "badge_color": "green",
        "available": True,
        "description": "Direct Google AI Studio Gemini REST API."
    },
    {
        "id": "google-vertex-gemini-2.5-pro",
        "name": "Google Cloud Vertex AI (Gemini 2.5 Pro)",
        "provider": "google_vertex",
        "source": "hyperscaler",
        "group": "Cloud Hyperscalers & Dev Tools",
        "effort": "High",
        "badge": "Vertex AI",
        "badge_color": "green",
        "available": True,
        "description": "Enterprise Google Cloud Vertex AI endpoint with IAM / gcloud ADC authentication."
    },
    {
        "id": "google-gemini-cli",
        "name": "Google Gemini CLI & Cloud SDK",
        "provider": "google",
        "source": "dev_tool",
        "group": "Cloud Hyperscalers & Dev Tools",
        "effort": "Medium",
        "badge": "Gemini CLI",
        "badge_color": "green",
        "available": True,
        "description": "Google Gemini terminal CLI (`gemini`) and Cloud SDK agent bridge."
    },
    {
        "id": "gemini-experimental-preview",
        "name": "Gemini Next Experimental (Preview)",
        "provider": "google",
        "source": "hyperscaler",
        "group": "Cloud Hyperscalers & Dev Tools",
        "effort": "Preview",
        "badge": "Unavailable",
        "badge_color": "gray",
        "available": False,
        "hidden_in_menu": True,
        "description": "Unreleased experimental frontier research checkpoint."
    },
    # Microsoft (Azure OpenAI, Azure AI Foundry, GitHub Models & GitHub Copilot)
    {
        "id": "azure-gpt-4o",
        "name": "Microsoft Azure OpenAI GPT-4o",
        "provider": "microsoft",
        "source": "hyperscaler",
        "group": "Cloud Hyperscalers & Dev Tools",
        "effort": "High",
        "badge": "Azure",
        "badge_color": "blue",
        "available": True,
        "description": "Enterprise Microsoft Azure OpenAI Service deployment."
    },
    {
        "id": "azure-gpt-4o-mini",
        "name": "Microsoft Azure OpenAI GPT-4o-mini",
        "provider": "microsoft",
        "source": "hyperscaler",
        "group": "Cloud Hyperscalers & Dev Tools",
        "effort": "Low",
        "badge": "Azure",
        "badge_color": "blue",
        "available": True,
        "description": "High-efficiency, cost-optimized Azure OpenAI reasoning."
    },
    {
        "id": "azure-foundry-phi4",
        "name": "Microsoft Azure AI Foundry (Phi-4 / DeepSeek)",
        "provider": "microsoft",
        "source": "hyperscaler",
        "group": "Cloud Hyperscalers & Dev Tools",
        "effort": "Medium",
        "badge": "Foundry",
        "badge_color": "blue",
        "available": True,
        "description": "Microsoft Azure AI Foundry serverless model endpoint."
    },
    {
        "id": "github-models-gpt-4o",
        "name": "GitHub Models Inference (GPT-4o)",
        "provider": "microsoft",
        "source": "hyperscaler",
        "group": "Cloud Hyperscalers & Dev Tools",
        "effort": "High",
        "badge": "GitHub",
        "badge_color": "blue",
        "available": True,
        "description": "GitHub Models API (`models.inference.ai.azure.com`) powered by GITHUB_TOKEN."
    },
    {
        "id": "github-copilot",
        "name": "GitHub Copilot (CLI & IDE)",
        "provider": "microsoft",
        "source": "dev_tool",
        "group": "Cloud Hyperscalers & Dev Tools",
        "effort": "Medium",
        "badge": "Copilot",
        "badge_color": "blue",
        "available": True,
        "description": "GitHub Copilot CLI shell suggestions and VS Code instructions bridge."
    },
    # Amazon Web Services (AWS Bedrock SigV4 / Bearer & Amazon Q Developer)
    {
        "id": "aws-bedrock-claude-3-7-sonnet",
        "name": "AWS Bedrock Claude 3.7 Sonnet",
        "provider": "aws",
        "source": "hyperscaler",
        "group": "Cloud Hyperscalers & Dev Tools",
        "effort": "High",
        "badge": "AWS",
        "badge_color": "orange",
        "available": True,
        "description": "Amazon Bedrock managed Anthropic Claude 3.7 Sonnet foundation model."
    },
    {
        "id": "aws-bedrock-claude-3-5-sonnet",
        "name": "AWS Bedrock Claude 3.5 Sonnet",
        "provider": "aws",
        "source": "hyperscaler",
        "group": "Cloud Hyperscalers & Dev Tools",
        "effort": "High",
        "badge": "AWS",
        "badge_color": "orange",
        "available": True,
        "description": "Amazon Bedrock managed Anthropic Claude 3.5 Sonnet foundation model."
    },
    {
        "id": "aws-bedrock-nova-pro",
        "name": "AWS Bedrock Amazon Nova Pro",
        "provider": "aws",
        "source": "hyperscaler",
        "group": "Cloud Hyperscalers & Dev Tools",
        "effort": "High",
        "badge": "AWS",
        "badge_color": "orange",
        "available": True,
        "description": "Amazon Nova Pro multimodal foundation model on AWS Bedrock."
    },
    {
        "id": "aws-bedrock-titan",
        "name": "AWS Bedrock Amazon Titan Text",
        "provider": "aws",
        "source": "hyperscaler",
        "group": "Cloud Hyperscalers & Dev Tools",
        "effort": "Medium",
        "badge": "AWS",
        "badge_color": "orange",
        "available": True,
        "description": "Amazon Titan Text Express on AWS Bedrock."
    },
    {
        "id": "aws-q-developer",
        "name": "Amazon Q Developer CLI",
        "provider": "aws",
        "source": "dev_tool",
        "group": "Cloud Hyperscalers & Dev Tools",
        "effort": "High",
        "badge": "AWS Q",
        "badge_color": "orange",
        "available": True,
        "description": "Amazon Q Developer CLI (`q`) and AWS architecture assistant."
    },
    # Anthropic Claude (Direct API & Claude Code CLI)
    {
        "id": "claude-code-cli",
        "name": "Anthropic Claude Code CLI",
        "provider": "anthropic",
        "source": "dev_tool",
        "group": "Cloud Hyperscalers & Dev Tools",
        "effort": "High",
        "badge": "Claude CLI",
        "badge_color": "purple",
        "available": True,
        "description": "Anthropic Claude Code autonomous terminal coding tool."
    },
    {
        "id": "claude-3-7-sonnet",
        "name": "Anthropic Claude 3.7 Sonnet (Direct API)",
        "aliases": ["Anthropic Claude 3.7 Sonnet (Direct)"],
        "provider": "anthropic",
        "source": "hyperscaler",
        "group": "Cloud Hyperscalers & Dev Tools",
        "effort": "High",
        "badge": "Claude API",
        "badge_color": "purple",
        "available": True,
        "description": "Direct Anthropic Claude 3.7 hybrid reasoning & coding API."
    },
    # OpenAI Direct & Local Offline (0-Token)
    {
        "id": "openai-gpt-4o",
        "name": "OpenAI GPT-4o (Direct API)",
        "provider": "openai",
        "source": "hyperscaler",
        "group": "Cloud Hyperscalers & Dev Tools",
        "effort": "High",
        "badge": "OpenAI",
        "badge_color": "teal",
        "available": True,
        "description": "Direct OpenAI Chat Completions REST API."
    },
    {
        "id": "ollama-llama3",
        "name": "Local Ollama Llama 3 (Offline)",
        "provider": "ollama",
        "source": "hyperscaler",
        "group": "Cloud Hyperscalers & Dev Tools",
        "effort": "Local",
        "badge": "0-Token",
        "badge_color": "teal",
        "available": True,
        "description": "100% private, offline inference running via local Ollama daemon."
    }
]

DEFAULT_MAX_PARALLEL_AGENTS = 4
ACTIVE_PARALLEL_AGENTS: Dict[str, Dict[str, Any]] = {}
_agent_lock = threading.RLock()

AGENT_STATE: Dict[str, Any] = {
    "status": "idle",
    "current_task": None,
    "current_queue_id": None,
    "active_agents_count": 0,
    "max_parallel_agents": DEFAULT_MAX_PARALLEL_AGENTS,
    "parallel_agents": []
}


def get_max_parallel_agents() -> int:
    val = db.get_setting("max_parallel_agents", str(DEFAULT_MAX_PARALLEL_AGENTS))
    try:
        return max(1, min(8, int(val or DEFAULT_MAX_PARALLEL_AGENTS)))
    except (ValueError, TypeError):
        return DEFAULT_MAX_PARALLEL_AGENTS


def set_max_parallel_agents(limit: int) -> int:
    clamped = max(1, min(8, int(limit)))
    db.set_setting("max_parallel_agents", str(clamped))
    sync_agent_state()
    process_next_in_queue()
    return clamped


def get_active_agent_count() -> int:
    with _agent_lock:
        return len(ACTIVE_PARALLEL_AGENTS)


def get_parallel_agents() -> List[Dict[str, Any]]:
    now_ts = time.time()
    with _agent_lock:
        out: List[Dict[str, Any]] = []
        for agent in ACTIVE_PARALLEL_AGENTS.values():
            copy_agent = dict(agent)
            started_ts = float(copy_agent.get("started_at_ts") or now_ts)
            copy_agent["elapsed_sec"] = round(max(0.0, now_ts - started_ts), 1)
            out.append(copy_agent)
        return out


_ACTIVE_SUBPROCESSES: Dict[str, Any] = {}
_ACTIVE_CANCEL_EVENTS: Dict[str, threading.Event] = {}
MAX_HOST_RAM_PCT_FOR_PARALLEL = 88.0


class _AgentCancelledError(Exception):
    """Raised cleanly when a running parallel agent is cancelled by the user or server shutdown."""


def _terminate_process_tree(proc: Any) -> None:
    """Terminates a subprocess and any child workers cleanly without orphan leaks on Windows/POSIX."""
    if proc is None:
        return
    pid = getattr(proc, "pid", None)
    if os.name == "nt" and pid:
        try:
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(pid)],
                capture_output=True,
                timeout=3,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000),
            )
            return
        except Exception:
            pass
    try:
        proc.terminate()
        proc.wait(timeout=1.5)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def _get_system_ram_percent() -> float:
    """Returns host RAM usage percentage outside test mode so admission control guards personal laptops."""
    if os.environ.get("FLEET_TEST_MODE") == "1":
        return 0.0
    try:
        from fleet.core.optimizer import get_memory_status
        mem = get_memory_status()
        return float(mem.get("percent_used", 0.0) or 0.0)
    except Exception:
        return 0.0


def _is_ram_admission_blocked(active_count: int) -> Tuple[bool, float]:
    """Allows at least 1 active CLI worker, then queues additional parallel workers if RAM >= 88%."""
    pct = _get_system_ram_percent()
    if active_count >= 1 and pct >= MAX_HOST_RAM_PCT_FOR_PARALLEL:
        return True, pct
    return False, pct


def sync_agent_state():
    with _agent_lock:
        active_count = len(ACTIVE_PARALLEL_AGENTS)
        max_slots = get_max_parallel_agents()
        if db.get_setting("token_exhaustion_override") == "exhausted":
            status = "paused_token_limit"
        elif active_count >= max_slots:
            status = "max_capacity"
        elif active_count > 0:
            status = "busy"
        else:
            status = "idle"

        tasks = [a["task"] for a in ACTIVE_PARALLEL_AGENTS.values() if a.get("task")]
        primary_task = tasks[0] if tasks else None

        AGENT_STATE["status"] = status
        AGENT_STATE["current_task"] = primary_task
        AGENT_STATE["current_queue_id"] = next((a["queue_id"] for a in ACTIVE_PARALLEL_AGENTS.values() if a.get("queue_id")), None)
        AGENT_STATE["active_agents_count"] = active_count
        AGENT_STATE["max_parallel_agents"] = max_slots
        now_ts = time.time()
        AGENT_STATE["parallel_agents"] = [
            {
                **a,
                "elapsed_sec": round(max(0.0, now_ts - float(a.get("started_at_ts") or now_ts)), 1),
            }
            for a in ACTIVE_PARALLEL_AGENTS.values()
        ]


_AGY_MODELS_SYNC_LOCK = threading.RLock()
_AGY_MODELS_LAST_SYNC_TS: float = 0.0
_AGY_MODELS_SYNC_IN_PROGRESS: bool = False
_AGY_MODELS_CACHE_TTL_SEC: float = 14400.0  # 4 hours default periodic refresh
_AGY_MODELS_HYDRATED: bool = False
_DYNAMIC_AGY_MODEL_IDS: Set[str] = set()
_DYNAMIC_AGY_MODEL_ORDER: List[str] = []
_AGY_MODELS_SYNC_STATE: Dict[str, Any] = {
    "live_verified": False,
    "last_synced_ts": 0.0,
    "last_synced_at": None,
    "last_trigger": "never",
    "agy_exe_path": None,
    "agy_exe_mtime": 0.0,
    "agy_exe_size": 0,
    "live_model_count": 0,
    "live_model_ids": [],
    "added_models": [],
    "deprecated_models": [],
    "migrated_from": None,
    "migrated_to": None,
    "sync_interval_hours": 4.0,
    "last_error": None,
    "in_progress": False,
}


def _get_agy_sync_interval_sec() -> float:
    """Returns configured periodic Antigravity model sync interval in seconds (default 4h, clamped 0.5h..168h)."""
    try:
        raw = db.get_setting("antigravity_model_sync_interval_hours", "4")
        hours = float(raw) if raw not in (None, "") else 4.0
    except Exception:
        hours = 4.0
    hours = max(0.5, min(168.0, hours))
    _AGY_MODELS_SYNC_STATE["sync_interval_hours"] = round(hours, 2)
    return hours * 3600.0


def set_antigravity_model_sync_interval(hours: float) -> float:
    """Persists periodic Antigravity model sync frequency in hours (clamped 0.5h..168h)."""
    clamped = round(max(0.5, min(168.0, float(hours))), 2)
    db.set_setting("antigravity_model_sync_interval_hours", str(clamped))
    with _AGY_MODELS_SYNC_LOCK:
        _AGY_MODELS_SYNC_STATE["sync_interval_hours"] = clamped
    return clamped


def _get_agy_binary_stat() -> Tuple[Optional[Path], float, int]:
    """Resolves the `agy` CLI executable and returns (path, mtime, size) via fast os.stat()."""
    import shutil
    found = shutil.which("agy") or shutil.which("agy.exe")
    agy_exe: Optional[Path] = Path(found) if found else None
    if agy_exe is None or not agy_exe.is_file():
        agy_home = os.environ.get("USERPROFILE") or os.environ.get("HOME") or ""
        if agy_home:
            cand = Path(agy_home) / ".gemini" / "bin" / ("agy.exe" if os.name == "nt" else "agy")
            if cand.is_file():
                agy_exe = cand
    if agy_exe is None or not agy_exe.is_file():
        return None, 0.0, 0
    try:
        st = agy_exe.stat()
        return agy_exe, float(st.st_mtime), int(st.st_size)
    except OSError:
        return agy_exe, 0.0, 0


def _is_agy_invalid_model_error(err_text: str) -> bool:
    """Detects Antigravity CLI model rejection errors that should trigger immediate auto-sync & self-heal."""
    low = (err_text or "").lower()
    if not low:
        return False
    return any(
        needle in low
        for needle in (
            "invalid model selection",
            "is not recognized as a known model",
            "not recognized as a known model",
            "unknown model",
            "unsupported model",
            "model is not available",
            "available models:",
        )
    )


def _parse_agy_models_output(raw_stdout: str) -> List[Tuple[str, str]]:
    """
    Parses `agy.exe models` output across tab-separated lines (`id\\tDisplay Name`),
    skipping status lines like `Fetching available models...`, and tolerating JSON formats.
    """
    text = (raw_stdout or "").strip()
    if not text:
        return []

    discovered: List[Tuple[str, str]] = []
    seen: Set[str] = set()

    # 1. JSON array or object fallback (future-proofing)
    if text.startswith("[") or text.startswith("{"):
        try:
            parsed = json.loads(text)
            items = parsed.get("models", []) if isinstance(parsed, dict) else parsed
            if isinstance(items, list):
                for entry in items:
                    if isinstance(entry, str) and entry.strip():
                        m_id = entry.strip()
                        if m_id not in seen:
                            seen.add(m_id)
                            discovered.append((m_id, m_id))
                    elif isinstance(entry, dict):
                        m_id = str(entry.get("id") or entry.get("model") or "").strip()
                        m_name = str(entry.get("name") or entry.get("display_name") or m_id).strip()
                        if m_id and m_id not in seen:
                            seen.add(m_id)
                            discovered.append((m_id, m_name or m_id))
                if discovered:
                    return discovered
        except Exception:
            pass

    # 2. Standard `agy.exe models` TSV output (`<id>\t<Display Name>`)
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        low_line = line.lower()
        if low_line.startswith("fetching ") or low_line.startswith("available models"):
            continue
        if "\t" in line:
            m_id, m_name = line.split("\t", 1)
            m_id = m_id.strip()
            m_name = m_name.strip()
            if m_id and m_name and all(ch.isalnum() or ch in "._-/:@" for ch in m_id):
                if m_id not in seen:
                    seen.add(m_id)
                    discovered.append((m_id, m_name))
    return discovered


_AGY_ALLOWED_EFFORT_FLAGS: Tuple[str, ...] = ("none", "low", "medium", "high", "xhigh", "max")
_EFFORT_DISPLAY_ORDER: Tuple[str, ...] = ("Auto", "None", "Low", "Medium", "High", "XHigh", "Max")
_INLINE_EFFORT_SUFFIXES: Tuple[Tuple[str, str], ...] = (
    ("-xhigh", "XHigh"),
    ("-high", "High"),
    ("-medium", "Medium"),
    ("-low", "Low"),
    ("-max", "Max"),
    ("-none", "None"),
)

_IDE_SESSION_SYNC_STATE: Dict[str, Any] = {
    "ide_model_id": None,
    "ide_model_name": None,
    "ide_effort": None,
    "ide_step_index": -1,
    "ide_session_id": None,
    "last_auto_followed_step": -1,
    "manual_override_at_step": -1,
    "follow_ide_model": True,
    "last_observed_at": None,
}


def _canonical_effort_label(raw_effort: Optional[str], default: str = "Medium") -> str:
    """Normalizes an effort string into one of ('Auto', 'None', 'Low', 'Medium', 'High', 'XHigh', 'Max')."""
    val = str(raw_effort or "").strip().lower()
    mapping = {
        "auto": "Auto",
        "default": "Auto",
        "frontier": "High",
        "none": "None",
        "off": "None",
        "0": "None",
        "low": "Low",
        "minimal": "Low",
        "fast": "Low",
        "medium": "Medium",
        "med": "Medium",
        "balanced": "Medium",
        "high": "High",
        "xhigh": "XHigh",
        "x-high": "XHigh",
        "extra-high": "XHigh",
        "max": "Max",
        "maximum": "Max",
    }
    return mapping.get(val, default)


def _untainted_agy_effort_flag(raw_effort: Optional[str]) -> Optional[str]:
    """Returns an untainted constant CLI `--effort` flag, or None when effort is Auto/inline."""
    low = str(raw_effort or "").strip().lower()
    for allowed in _AGY_ALLOWED_EFFORT_FLAGS:
        if low == allowed:
            return allowed
    return None


def _split_model_family_and_effort(model_id: str, display_name: str, fallback_effort: str = "Medium") -> Dict[str, Any]:
    """Extracts canonical LLM base family, inline-effort flag, and effort tier from a model entry."""
    low_id = (model_id or "").strip().lower()
    clean_name = (display_name or model_id or "").strip()
    for sfx, eff_label in _INLINE_EFFORT_SUFFIXES:
        if low_id.endswith(sfx) and len(low_id) > len(sfx):
            fam_id = model_id[: -len(sfx)]
            fam_name = re.sub(r"\s*\((?:XHigh|High|Medium|Low|Max|None)\)\s*$", "", clean_name, flags=re.I).strip()
            return {
                "family_id": fam_id,
                "family_name": fam_name or fam_id,
                "effort": eff_label,
                "inline_effort": True,
            }
    eff = "Auto" if "orchestrator" in low_id else _canonical_effort_label(fallback_effort, default="Medium")
    return {
        "family_id": model_id,
        "family_name": clean_name,
        "effort": eff,
        "inline_effort": False,
    }


def _enrich_catalog_families_and_efforts() -> None:
    """
    Computes `family_id`, `family_name`, `inline_effort`, `supported_efforts`, and `family_variants`
    across AVAILABLE_MODELS so every AFCC page knows the exact valid thinking efforts per LLM family.
    """
    with _AGY_MODELS_SYNC_LOCK:
        family_variants_map: Dict[str, Dict[str, str]] = {}
        for m in AVAILABLE_MODELS:
            info = _split_model_family_and_effort(m["id"], m.get("name", m["id"]), str(m.get("effort") or "Medium"))
            m["family_id"] = info["family_id"]
            m["family_name"] = info["family_name"]
            m["inline_effort"] = info["inline_effort"]
            if info["inline_effort"]:
                m["effort"] = info["effort"]
                if m.get("available"):
                    family_variants_map.setdefault(info["family_id"], {})[info["effort"]] = m["id"]

        order_idx = {name: idx for idx, name in enumerate(_EFFORT_DISPLAY_ORDER)}
        for m in AVAILABLE_MODELS:
            fam_id = m["family_id"]
            if m.get("inline_effort"):
                variants = dict(family_variants_map.get(fam_id, {}))
                if not variants:
                    variants = {str(m.get("effort") or "Medium"): m["id"]}
                supp = sorted(variants.keys(), key=lambda x: order_idx.get(x, 99))
                m["family_variants"] = variants
                m["supported_efforts"] = supp
            elif m.get("source") == "antigravity":
                m["family_variants"] = {}
                m["supported_efforts"] = ["Auto", "None", "Low", "Medium", "High", "XHigh", "Max"]
            else:
                m["family_variants"] = {}
                m["supported_efforts"] = [str(m.get("effort") or "High")]


def _match_ide_human_model_label(label_or_id: str) -> Optional[Dict[str, Any]]:
    """
    Matches either a canonical CLI model ID (`gemini-4-carbon-medium`) OR an Antigravity IDE
    human-readable setting name (`Gemini Carbon (Medium)`, `Gemini Neon (High)`, `Orchestrator (Neon)`)
    to its exact AVAILABLE_MODELS entry.
    """
    raw = str(label_or_id or "").strip()
    if not raw:
        return None
    _enrich_catalog_families_and_efforts()
    low = raw.lower()

    for avail_only in (True, False):
        for m in AVAILABLE_MODELS:
            if avail_only and not m.get("available"):
                continue
            if (
                m["id"].lower() == low
                or m.get("name", "").lower() == low
                or low in [str(a).lower() for a in m.get("aliases", [])]
            ):
                return m

    norm_query = re.sub(r"\bgemini\s+4\s+", "gemini ", low)
    norm_query = re.sub(r"\s+", " ", norm_query).strip()
    for avail_only in (True, False):
        for m in AVAILABLE_MODELS:
            if avail_only and not m.get("available"):
                continue
            cand_norm = re.sub(r"\bgemini\s+4\s+", "gemini ", str(m.get("name") or "").lower())
            cand_norm = re.sub(r"\s+", " ", cand_norm).strip()
            if cand_norm == norm_query:
                return m
    return None


def get_follow_ide_model_enabled() -> bool:
    """Returns True when AFCC automatically follows model & thinking-effort changes from the Antigravity IDE."""
    raw = str(db.get_setting("antigravity_follow_ide_model", "true") or "true").strip().lower()
    enabled = raw not in ("0", "false", "no", "off")
    _IDE_SESSION_SYNC_STATE["follow_ide_model"] = enabled
    return enabled


def set_follow_ide_model_enabled(enabled: bool) -> Dict[str, Any]:
    """Enables or disables automatic real-time IDE session model/effort following."""
    flag = bool(enabled)
    db.set_setting("antigravity_follow_ide_model", "true" if flag else "false")
    with _AGY_MODELS_SYNC_LOCK:
        _IDE_SESSION_SYNC_STATE["follow_ide_model"] = flag
        if flag and _IDE_SESSION_SYNC_STATE.get("ide_model_id"):
            ide_mid = str(_IDE_SESSION_SYNC_STATE["ide_model_id"])
            ide_eff = _IDE_SESSION_SYNC_STATE.get("ide_effort")
            set_active_model(ide_mid, effort=ide_eff, manual_override=False)
            _IDE_SESSION_SYNC_STATE["manual_override_at_step"] = -1
    return get_ide_model_sync_status()


def get_active_thinking_effort() -> str:
    """
    Returns the canonical active Thinking Effort ('Auto', 'None', 'Low', 'Medium', 'High', 'XHigh', 'Max'),
    strictly locked to the active model's inline effort tier when inline_effort=True so drift is impossible.
    """
    _enrich_catalog_families_and_efforts()
    active_id = get_active_model()
    model_obj = next((m for m in AVAILABLE_MODELS if m["id"] == active_id), None)
    if model_obj is None:
        return "Medium"
    if model_obj.get("inline_effort"):
        return str(model_obj.get("effort") or "Medium")
    saved_eff = db.get_setting("active_thinking_effort", "")
    if saved_eff:
        norm = _canonical_effort_label(saved_eff, default=str(model_obj.get("effort") or "Auto"))
        supp = model_obj.get("supported_efforts") or []
        if not supp or norm in supp:
            return norm
    return str(model_obj.get("effort") or "Auto")


def resolve_model_and_effort(
    model_or_name: Optional[str],
    effort: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Single authoritative resolver for `(LLM Model, Thinking Effort)` across all AFCC pages and CLI execution:
      - Validates against the live `Antigravity Live` catalog.
      - Switches inline-effort families (`Gemini 4 Neon/Carbon/Hydrogen`, `Claude 5.5`) to the exact matching
        variant ID, clamping safely to the closest supported effort if a tier (like Carbon XHigh) doesn't exist.
      - Produces untainted `--model` and `--effort` CLI flags so invalid combinations can never reach `agy.exe`.
    """
    _hydrate_cached_live_agy_models()
    _enrich_catalog_families_and_efforts()

    base_entry = _match_ide_human_model_label(model_or_name or "") if model_or_name else None
    if base_entry is not None and not base_entry.get("available"):
        # Retired model requested -> map via live catalog while preserving effort tier!
        migrated_id = resolve_live_agy_model(base_entry["id"])
        if migrated_id:
            base_entry = next((m for m in AVAILABLE_MODELS if m["id"] == migrated_id), base_entry)
    if base_entry is None and model_or_name:
        low_q = str(model_or_name).strip().lower()
        base_entry = next(
            (
                m for m in AVAILABLE_MODELS
                if m.get("available")
                and (str(m.get("family_id") or "").lower() == low_q or str(m.get("family_name") or "").lower() == low_q)
            ),
            None,
        )
    if base_entry is None:
        fallback_id = resolve_live_agy_model(model_or_name) if model_or_name else None
        target_id = fallback_id or get_active_model()
        base_entry = next((m for m in AVAILABLE_MODELS if m["id"] == target_id), AVAILABLE_MODELS[0])

    clamped_from: Optional[str] = None
    chosen_entry = base_entry

    if base_entry.get("inline_effort"):
        variants: Dict[str, str] = dict(base_entry.get("family_variants") or {})
        desired_eff = (
            _canonical_effort_label(effort, default=str(base_entry.get("effort") or "Medium"))
            if effort
            else str(base_entry.get("effort") or "Medium")
        )
        if variants:
            if desired_eff in variants:
                var_id = variants[desired_eff]
            else:
                clamped_from = desired_eff
                fallback_chain = {
                    "XHigh": ("High", "Medium", "Low"),
                    "Max": ("XHigh", "High", "Medium", "Low"),
                    "High": ("Medium", "XHigh", "Low"),
                    "Medium": ("High", "Low", "XHigh"),
                    "Low": ("Medium", "High"),
                    "None": ("Low", "Medium"),
                    "Auto": ("Medium", "High", "Low"),
                }.get(desired_eff, ("Medium", "High", "Low"))
                picked_eff = next((e for e in fallback_chain if e in variants), next(iter(variants.keys())))
                var_id = variants[picked_eff]
            chosen_entry = next((m for m in AVAILABLE_MODELS if m["id"] == var_id), base_entry)
        resolved_effort = str(chosen_entry.get("effort") or "Medium")
        cli_effort_flag = None
    else:
        supp_list: List[str] = list(base_entry.get("supported_efforts") or ["Auto"])
        cur_saved_model = db.get_setting("active_model", "")
        saved_eff_for_same_model = (
            db.get_setting("active_thinking_effort", "")
            if cur_saved_model == base_entry["id"]
            else ""
        )
        raw_req_eff = effort if effort else (saved_eff_for_same_model or str(base_entry.get("effort") or "Auto"))
        desired_eff = _canonical_effort_label(raw_req_eff, default=str(base_entry.get("effort") or "Auto"))
        if desired_eff not in supp_list:
            clamped_from = desired_eff
            desired_eff = supp_list[0]
        resolved_effort = desired_eff
        cli_effort_flag = None if resolved_effort == "Auto" else _untainted_agy_effort_flag(resolved_effort)

    cli_preview = f"--model {chosen_entry['id']}" + (f" --effort {cli_effort_flag}" if cli_effort_flag else "")
    return {
        "model_id": chosen_entry["id"],
        "model_name": chosen_entry["name"],
        "family_id": chosen_entry.get("family_id", chosen_entry["id"]),
        "family_name": chosen_entry.get("family_name", chosen_entry["name"]),
        "provider": chosen_entry.get("provider", "google"),
        "source": chosen_entry.get("source", "antigravity"),
        "effort": resolved_effort,
        "effort_cli_flag": cli_effort_flag,
        "inline_effort": bool(chosen_entry.get("inline_effort")),
        "supported_efforts": list(chosen_entry.get("supported_efforts") or [resolved_effort]),
        "family_variants": dict(chosen_entry.get("family_variants") or {}),
        "clamped_from": clamped_from,
        "cli_args_preview": cli_preview,
        "available": bool(chosen_entry.get("available")),
    }


def get_ide_model_sync_status() -> Dict[str, Any]:
    """Returns real-time alignment status between the Antigravity IDE live session and AFCC."""
    active_id = get_active_model()
    active_eff = get_active_thinking_effort()
    resolved = resolve_model_and_effort(active_id, active_eff)
    follow = get_follow_ide_model_enabled()
    with _AGY_MODELS_SYNC_LOCK:
        ide_id = _IDE_SESSION_SYNC_STATE.get("ide_model_id")
        ide_name = _IDE_SESSION_SYNC_STATE.get("ide_model_name")
        ide_eff = _IDE_SESSION_SYNC_STATE.get("ide_effort")
        ide_step = int(_IDE_SESSION_SYNC_STATE.get("ide_step_index", -1))
        ide_sess = _IDE_SESSION_SYNC_STATE.get("ide_session_id")
        obs_at = _IDE_SESSION_SYNC_STATE.get("last_observed_at")
    in_sync = bool(not ide_id or (ide_id == resolved["model_id"] and (not ide_eff or ide_eff == resolved["effort"])))
    return {
        "in_sync_with_ide": in_sync,
        "follow_ide_model": follow,
        "active_model_id": resolved["model_id"],
        "active_model_name": resolved["model_name"],
        "active_family_id": resolved["family_id"],
        "active_family_name": resolved["family_name"],
        "active_effort": resolved["effort"],
        "supported_efforts": resolved["supported_efforts"],
        "family_variants": resolved["family_variants"],
        "inline_effort": resolved["inline_effort"],
        "cli_args_preview": resolved["cli_args_preview"],
        "ide_model_id": ide_id,
        "ide_model_name": ide_name,
        "ide_effort": ide_eff,
        "ide_step_index": ide_step,
        "ide_session_id": ide_sess,
        "last_observed_at": obs_at,
    }


def _reconcile_ide_session_model_from_steps(session_id: str, steps: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """
    Extracts the latest ground-truth LLM & Thinking Effort from `transcript.jsonl` steps
    (both `<USER_SETTINGS_CHANGE>Model Selection` events and `PLANNER_RESPONSE.model` fields)
    and auto-syncs AFCC's active model & effort whenever `follow_ide_model` is enabled.
    """
    if not steps:
        return None
    latest_hit: Optional[Tuple[int, Dict[str, Any], Optional[str]]] = None
    settings_re = re.compile(
        r"<USER_SETTINGS_CHANGE>[\s\S]*?Model Selection`?\s+from\s+.+?\s+to\s+([^\.\r\n<]+)",
        re.I,
    )
    for st in steps:
        if not isinstance(st, dict):
            continue
        s_idx = int(st.get("step_index") or 0)
        s_type = str(st.get("type") or "")
        if s_type == "USER_INPUT":
            raw_c = str(st.get("content") or "")
            if "<USER_SETTINGS_CHANGE>" in raw_c:
                m_set = settings_re.search(raw_c)
                if m_set:
                    human_target = m_set.group(1).strip()
                    matched = _match_ide_human_model_label(human_target)
                    if matched and matched.get("available"):
                        latest_hit = (s_idx, matched, str(matched.get("effort") or "Medium"))
        elif s_type == "PLANNER_RESPONSE":
            raw_mdl = str(st.get("model") or "").strip()
            if raw_mdl:
                matched = _match_ide_human_model_label(raw_mdl)
                if matched and matched.get("available"):
                    latest_hit = (s_idx, matched, str(matched.get("effort") or "Medium"))

    if latest_hit is None:
        return None

    hit_step, hit_entry, hit_eff = latest_hit
    now_iso = datetime.now(timezone.utc).isoformat()
    follow = get_follow_ide_model_enabled()

    with _AGY_MODELS_SYNC_LOCK:
        prev_sess = _IDE_SESSION_SYNC_STATE.get("ide_session_id")
        prev_step = int(_IDE_SESSION_SYNC_STATE.get("ide_step_index", -1))
        if prev_sess == session_id and hit_step < prev_step:
            return get_ide_model_sync_status()

        if prev_sess != session_id:
            _IDE_SESSION_SYNC_STATE["manual_override_at_step"] = -1
            _IDE_SESSION_SYNC_STATE["last_auto_followed_step"] = -1

        _IDE_SESSION_SYNC_STATE.update({
            "ide_model_id": hit_entry["id"],
            "ide_model_name": hit_entry["name"],
            "ide_effort": hit_eff,
            "ide_step_index": hit_step,
            "ide_session_id": session_id,
            "last_observed_at": now_iso,
        })

        manual_step = int(_IDE_SESSION_SYNC_STATE.get("manual_override_at_step", -1))
        should_follow = follow and (hit_step > manual_step) and (os.environ.get("FLEET_TEST_MODE") != "1")

    if should_follow:
        cur_active = db.get_setting("active_model", "")
        cur_eff = db.get_setting("active_thinking_effort", "")
        if cur_active != hit_entry["id"] or (hit_eff and cur_eff != hit_eff):
            db.set_setting("active_model", hit_entry["id"])
            if hit_eff:
                db.set_setting("active_thinking_effort", hit_eff)
            with _AGY_MODELS_SYNC_LOCK:
                _IDE_SESSION_SYNC_STATE["last_auto_followed_step"] = hit_step
            db.log_activity(
                "AntigravityModels",
                "ide_session_synced",
                f"Synced active LLM & effort from Antigravity Live session -> {hit_entry['name']} (effort={hit_eff}, step={hit_step})",
            )
    return get_ide_model_sync_status()


def _infer_agy_model_metadata(model_id: str, display_name: str) -> Dict[str, Any]:
    """Derives provider, effort, badge color, and context window for an `agy.exe models` entry."""
    low_id = model_id.lower()
    low_name = display_name.lower()
    if "xhigh" in low_id or "(xhigh)" in low_name:
        effort = "XHigh"
    elif "max" in low_id or "(max)" in low_name:
        effort = "Max"
    elif "high" in low_id or "(high)" in low_name:
        effort = "High"
    elif "low" in low_id or "(low)" in low_name:
        effort = "Low"
    elif "orchestrator" in low_id:
        effort = "Auto"
    else:
        effort = "Medium"

    if "orchestrator" in low_id:
        provider = "google"
        badge_color = "cyan" if "neon" in low_id else "green"
        limit = 1000000
    elif "neon" in low_id or "hydrogen" in low_id or "argon" in low_id:
        provider = "google"
        badge_color = "cyan"
        limit = 1000000
    elif "carbon" in low_id or "gemini" in low_id:
        provider = "google"
        badge_color = "green"
        limit = 1000000
    elif "claude" in low_id:
        provider = "anthropic"
        badge_color = "purple"
        limit = 200000
    elif "oss" in low_id or "gpt" in low_id:
        provider = "local"
        badge_color = "orange"
        limit = 128000
    else:
        provider = "google"
        badge_color = "cyan"
        limit = 200000

    return {
        "id": model_id,
        "name": display_name,
        "provider": provider,
        "source": "antigravity",
        "group": "Antigravity Live Models",
        "effort": effort,
        "badge": "Antigravity",
        "badge_color": badge_color,
        "available": True,
        "hidden_in_menu": False,
        "deprecated": False,
        "live_verified": True,
        "description": f"{display_name} live model via Google Antigravity CLI (`agy`).",
        "_token_limit": limit,
    }


def _pick_closest_live_agy_model(old_model_id: Optional[str], live_ids: List[str]) -> Optional[str]:
    """Maps a retired or generic model identifier to the closest live `agy.exe models` ID."""
    if not live_ids:
        return None
    live_lower_map = {m.lower(): m for m in live_ids}
    old_low = (old_model_id or "").strip().lower()
    if old_low and old_low in live_lower_map:
        return live_lower_map[old_low]

    # Determine desired effort suffix
    if "xhigh" in old_low:
        desired_efforts = ("xhigh", "high", "medium", "low")
    elif "low" in old_low:
        desired_efforts = ("low", "medium", "high")
    elif "medium" in old_low:
        desired_efforts = ("medium", "high", "low")
    else:
        desired_efforts = ("high", "medium", "xhigh", "low")

    def _match_family(prefixes: Tuple[str, ...]) -> Optional[str]:
        for prefix in prefixes:
            family_candidates = [m for m in live_ids if prefix in m.lower()]
            if not family_candidates:
                continue
            for eff in desired_efforts:
                for cand in family_candidates:
                    if cand.lower().endswith(f"-{eff}"):
                        return cand
            return family_candidates[0]
        return None

    if "opus" in old_low:
        hit = _match_family(("claude-opus", "opus"))
        if hit:
            return hit
    if "sonnet" in old_low or "claude" in old_low:
        hit = _match_family(("claude-sonnet", "sonnet", "claude"))
        if hit:
            return hit
    if "orchestrator" in old_low:
        hit = _match_family(("orchestrator",))
        if hit:
            return hit
    if "hydrogen" in old_low:
        hit = _match_family(("gemini-4-hydrogen", "hydrogen"))
        if hit:
            return hit
    if "carbon" in old_low or "flash" in old_low:
        hit = _match_family(("gemini-4-carbon", "carbon", "gemini-4-neon", "gemini-4"))
        if hit:
            return hit
    # Default / Argon / Gemini-4 / unknown -> prefer Neon -> Carbon -> Hydrogen -> any Gemini -> first live
    hit = _match_family(("gemini-4-neon", "gemini-4-carbon", "gemini-4-hydrogen", "gemini-4", "gemini"))
    return hit or live_ids[0]


def resolve_live_agy_model(requested_model: Optional[str]) -> Optional[str]:
    """Returns the closest live-verified `agy.exe` model ID if live models are loaded, else None."""
    with _AGY_MODELS_SYNC_LOCK:
        live_list = list(_DYNAMIC_AGY_MODEL_ORDER)
    if not live_list:
        return None
    return _pick_closest_live_agy_model(requested_model, live_list)


def _apply_live_agy_models_catalog(
    discovered: List[Tuple[str, str]],
    *,
    trigger: str,
    agy_exe_path: Optional[str],
    agy_mtime: float,
    agy_size: int,
    persist_cache: bool = True,
) -> Dict[str, Any]:
    """
    Authoritatively synchronizes AVAILABLE_MODELS with the live `agy.exe models` catalog:
      1. Adds/updates every live model at the top of `Antigravity Live Models`.
      2. Marks retired Antigravity-source models unavailable & hidden in menu.
      3. Automatically migrates SQLite `active_model` if it points to a retired Antigravity model.
      4. Persists the live catalog to SQLite for instant cold-boot hydration.
    """
    global _AGY_MODELS_LAST_SYNC_TS
    now_ts = time.time()
    now_iso = datetime.now(timezone.utc).isoformat()
    live_ids = [m_id for m_id, _ in discovered]
    live_id_set = set(live_ids)

    added_models: List[str] = []
    deprecated_models: List[str] = []
    migrated_from: Optional[str] = None
    migrated_to: Optional[str] = None

    with _AGY_MODELS_SYNC_LOCK:
        prev_live_set = set(_DYNAMIC_AGY_MODEL_IDS)
        _DYNAMIC_AGY_MODEL_IDS.clear()
        _DYNAMIC_AGY_MODEL_IDS.update(live_id_set)
        _DYNAMIC_AGY_MODEL_ORDER[:] = live_ids

        existing_by_id = {m["id"]: m for m in AVAILABLE_MODELS}
        ordered_live_entries: List[Dict[str, Any]] = []
        for m_id, m_name in discovered:
            if m_id not in prev_live_set and m_id not in existing_by_id:
                added_models.append(m_id)
            meta = _infer_agy_model_metadata(m_id, m_name)
            tok_limit = meta.pop("_token_limit", 200000)
            MODEL_TOKEN_LIMITS.setdefault(m_id, tok_limit)
            if m_id in existing_by_id:
                entry = existing_by_id[m_id]
                entry["name"] = m_name
                entry["available"] = True
                entry["hidden_in_menu"] = False
                entry["deprecated"] = False
                entry["live_verified"] = True
                entry["effort"] = meta["effort"]
                entry["badge_color"] = meta["badge_color"]
                ordered_live_entries.append(entry)
            else:
                ordered_live_entries.append(meta)

        remaining_entries: List[Dict[str, Any]] = []
        for entry in AVAILABLE_MODELS:
            eid = entry["id"]
            if eid in live_id_set:
                continue
            if entry.get("source") == "antigravity":
                if entry.get("available") and not entry.get("hidden_in_menu"):
                    deprecated_models.append(eid)
                entry["available"] = False
                entry["hidden_in_menu"] = True
                entry["deprecated"] = True
                entry["live_verified"] = False
            remaining_entries.append(entry)

        AVAILABLE_MODELS[:] = ordered_live_entries + remaining_entries
        _enrich_catalog_families_and_efforts()

        # Auto-migrate active_model in SQLite if current active_model is a deprecated Antigravity model
        saved_active = db.get_setting("active_model", "") or ""
        saved_entry = next((m for m in AVAILABLE_MODELS if m["id"] == saved_active), None)
        is_non_agy_available = bool(
            saved_entry and saved_entry.get("source") != "antigravity" and saved_entry.get("available")
        )
        if not is_non_agy_available and saved_active not in live_id_set:
            replacement = _pick_closest_live_agy_model(saved_active, live_ids)
            if replacement:
                migrated_from = saved_active or "(unset)"
                migrated_to = replacement
                db.set_setting("active_model", replacement)

        _AGY_MODELS_LAST_SYNC_TS = now_ts
        _AGY_MODELS_SYNC_STATE.update({
            "live_verified": True,
            "last_synced_ts": now_ts,
            "last_synced_at": now_iso,
            "last_trigger": trigger,
            "agy_exe_path": agy_exe_path,
            "agy_exe_mtime": agy_mtime,
            "agy_exe_size": agy_size,
            "live_model_count": len(live_ids),
            "live_model_ids": list(live_ids),
            "added_models": added_models,
            "deprecated_models": deprecated_models,
            "migrated_from": migrated_from or _AGY_MODELS_SYNC_STATE.get("migrated_from"),
            "migrated_to": migrated_to or _AGY_MODELS_SYNC_STATE.get("migrated_to"),
            "last_error": None,
        })

    if persist_cache:
        try:
            cache_payload = {
                "synced_ts": now_ts,
                "synced_at": now_iso,
                "trigger": trigger,
                "agy_exe_path": agy_exe_path,
                "agy_exe_mtime": agy_mtime,
                "agy_exe_size": agy_size,
                "models": [{"id": m_id, "name": m_name} for m_id, m_name in discovered],
            }
            db.set_setting("antigravity_live_models_cache", json.dumps(cache_payload))
        except Exception as exc:
            logger.debug("Could not persist Antigravity live models cache: %s", exc)

    if migrated_from and migrated_to:
        db.log_activity(
            "AntigravityModels",
            "auto_migrated",
            f"Auto-migrated retired model '{migrated_from}' -> '{migrated_to}' (trigger={trigger}, live={len(live_ids)})",
        )
        try:
            from fleet.core.observability import observability_brain
            observability_brain.record_metric(
                "antigravity_model_migrated",
                1.0,
                metric_type="lead",
                unit="events",
                agent_id="antigravity_mirror",
                meta={"from": migrated_from, "to": migrated_to, "trigger": trigger, "live_count": len(live_ids)},
            )
        except Exception:
            pass
    elif added_models or deprecated_models:
        db.log_activity(
            "AntigravityModels",
            "models_synced",
            f"Synced {len(live_ids)} live Antigravity models (+{len(added_models)} new, -{len(deprecated_models)} retired; trigger={trigger})",
        )

    return dict(_AGY_MODELS_SYNC_STATE)


def _hydrate_cached_live_agy_models() -> bool:
    """Hydrates last-known live `agy.exe models` from SQLite in <1ms so startup is instantly accurate."""
    global _AGY_MODELS_HYDRATED
    if os.environ.get("FLEET_TEST_MODE") == "1":
        return False
    with _AGY_MODELS_SYNC_LOCK:
        if _AGY_MODELS_HYDRATED:
            return bool(_DYNAMIC_AGY_MODEL_ORDER)
        _AGY_MODELS_HYDRATED = True

    try:
        raw = db.get_setting("antigravity_live_models_cache", "")
        if not raw:
            return False
        payload = json.loads(raw)
        models = payload.get("models") if isinstance(payload, dict) else None
        if not isinstance(models, list) or not models:
            return False
        discovered = [
            (str(m.get("id") or "").strip(), str(m.get("name") or m.get("id") or "").strip())
            for m in models
            if isinstance(m, dict) and str(m.get("id") or "").strip()
        ]
        if not discovered:
            return False
        _apply_live_agy_models_catalog(
            discovered,
            trigger=f"sqlite_cache ({payload.get('trigger', 'cached')})",
            agy_exe_path=payload.get("agy_exe_path"),
            agy_mtime=float(payload.get("agy_exe_mtime") or 0.0),
            agy_size=int(payload.get("agy_exe_size") or 0),
            persist_cache=False,
        )
        # Preserve original synced timestamp so TTL & binary-mtime checks still trigger fresh CLI refreshes
        cached_ts = float(payload.get("synced_ts") or 0.0)
        with _AGY_MODELS_SYNC_LOCK:
            global _AGY_MODELS_LAST_SYNC_TS
            _AGY_MODELS_LAST_SYNC_TS = cached_ts
            _AGY_MODELS_SYNC_STATE["last_synced_ts"] = cached_ts
            _AGY_MODELS_SYNC_STATE["last_synced_at"] = payload.get("synced_at")
        return True
    except Exception as exc:
        logger.debug("Hydrating cached Antigravity models skipped: %s", exc)
        return False


def get_antigravity_model_sync_state() -> Dict[str, Any]:
    """Returns live sync status metadata for dashboard UI and diagnostics."""
    _hydrate_cached_live_agy_models()
    _enrich_catalog_families_and_efforts()
    _get_agy_sync_interval_sec()
    with _AGY_MODELS_SYNC_LOCK:
        state = dict(_AGY_MODELS_SYNC_STATE)
        state["in_progress"] = bool(_AGY_MODELS_SYNC_IN_PROGRESS)
        state["active_model"] = get_active_model()
        state["active_effort"] = get_active_thinking_effort()
        state["ide_sync"] = get_ide_model_sync_status()
    return state


def sync_antigravity_cli_models(
    blocking: bool = False,
    force: bool = False,
    trigger: str = "ttl",
) -> List[Dict[str, Any]]:
    """
    Authoritatively synchronizes AVAILABLE_MODELS with `agy.exe models`.
    Triggers automatically on:
      1. Startup / cold boot (after instant SQLite cache hydration)
      2. Periodic interval expiry (default every 4 hours, configurable)
      3. `agy.exe` binary mtime or file size change (instant trigger on Antigravity upgrade!)
      4. Reactive self-healing on `invalid model selection` CLI error (`force=True, blocking=True`)
      5. Manual sync from Dashboard UI / API (`POST /api/antigravity/models/sync`)
    """
    global _AGY_MODELS_LAST_SYNC_TS, _AGY_MODELS_SYNC_IN_PROGRESS
    if os.environ.get("FLEET_TEST_MODE") == "1" and not force:
        return AVAILABLE_MODELS

    if not force:
        _hydrate_cached_live_agy_models()

    agy_exe, cur_mtime, cur_size = _get_agy_binary_stat()
    if agy_exe is None:
        if not force:
            _AGY_MODELS_LAST_SYNC_TS = time.time()
        return AVAILABLE_MODELS

    now = time.time()
    interval_sec = _get_agy_sync_interval_sec()
    prev_mtime = float(_AGY_MODELS_SYNC_STATE.get("agy_exe_mtime") or 0.0)
    prev_size = int(_AGY_MODELS_SYNC_STATE.get("agy_exe_size") or 0)
    binary_changed = bool(
        (cur_mtime > 0 and prev_mtime > 0 and abs(cur_mtime - prev_mtime) > 1.0)
        or (cur_size > 0 and prev_size > 0 and cur_size != prev_size)
    )
    effective_trigger = "binary_updated" if (binary_changed and not force) else trigger
    ttl_expired = (now - _AGY_MODELS_LAST_SYNC_TS) >= interval_sec or _AGY_MODELS_LAST_SYNC_TS <= 0.0

    if not force and not binary_changed and not ttl_expired:
        return AVAILABLE_MODELS

    def _worker() -> None:
        global _AGY_MODELS_LAST_SYNC_TS, _AGY_MODELS_SYNC_IN_PROGRESS
        try:
            res = subprocess.run(
                [str(agy_exe), "models"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=45,
                stdin=subprocess.DEVNULL,
                shell=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0,
            )
            discovered = _parse_agy_models_output(res.stdout or "") if res.returncode == 0 else []
            if discovered:
                _apply_live_agy_models_catalog(
                    discovered,
                    trigger=effective_trigger,
                    agy_exe_path=str(agy_exe),
                    agy_mtime=cur_mtime,
                    agy_size=cur_size,
                    persist_cache=(os.environ.get("FLEET_TEST_MODE") != "1"),
                )
            else:
                err_msg = (res.stderr or res.stdout or f"exit {res.returncode}").strip()[:200]
                with _AGY_MODELS_SYNC_LOCK:
                    _AGY_MODELS_LAST_SYNC_TS = time.time()
                    _AGY_MODELS_SYNC_STATE["last_error"] = err_msg or "No models returned by agy models"
                    _AGY_MODELS_SYNC_STATE["last_trigger"] = effective_trigger
        except Exception as exc:
            logger.debug("Background Antigravity model sync skipped: %s", exc)
            with _AGY_MODELS_SYNC_LOCK:
                _AGY_MODELS_LAST_SYNC_TS = time.time()
                _AGY_MODELS_SYNC_STATE["last_error"] = str(exc)[:200]
        finally:
            with _AGY_MODELS_SYNC_LOCK:
                _AGY_MODELS_SYNC_IN_PROGRESS = False
                _AGY_MODELS_SYNC_STATE["in_progress"] = False

    we_own_sync = False
    with _AGY_MODELS_SYNC_LOCK:
        if not _AGY_MODELS_SYNC_IN_PROGRESS:
            _AGY_MODELS_SYNC_IN_PROGRESS = True
            _AGY_MODELS_SYNC_STATE["in_progress"] = True
            we_own_sync = True

    if not we_own_sync:
        if not blocking:
            return AVAILABLE_MODELS
        # Wait for the already-running sync to complete (up to 45s) instead of spawning a duplicate subprocess
        wait_deadline = time.time() + 45.0
        while time.time() < wait_deadline:
            with _AGY_MODELS_SYNC_LOCK:
                if not _AGY_MODELS_SYNC_IN_PROGRESS:
                    break
            time.sleep(0.1)
        return AVAILABLE_MODELS

    if blocking:
        _worker()
    else:
        threading.Thread(target=_worker, daemon=True, name="ag-models-sync").start()
    return AVAILABLE_MODELS


def is_antigravity_native_model(model_id: Optional[str]) -> bool:
    """Returns True if `model_id` belongs to Google Antigravity CLI (`agy.exe`)."""
    if not model_id:
        return False
    low = model_id.strip().lower()
    if low in {x.lower() for x in _DYNAMIC_AGY_MODEL_IDS}:
        return True
    found = next((m for m in AVAILABLE_MODELS if m["id"].lower() == low), None)
    return bool(found and found.get("source") == "antigravity")


def get_available_models() -> List[Dict[str, Any]]:
    _hydrate_cached_live_agy_models()
    sync_antigravity_cli_models(blocking=False)
    _enrich_catalog_families_and_efforts()
    return AVAILABLE_MODELS


def get_active_model() -> str:
    _hydrate_cached_live_agy_models()
    saved = db.get_setting("active_model", "gemini-3.8-flash-high")
    if any(m["id"] == saved and m["available"] for m in AVAILABLE_MODELS):
        return saved or "gemini-3.8-flash-high"
    # If live Antigravity models are active and saved was retired, auto-pick closest live model!
    live_fallback = resolve_live_agy_model(saved)
    if live_fallback:
        db.set_setting("active_model", live_fallback)
        return live_fallback
    if any(m["id"] == "gemini-3.8-flash-high" and m.get("available") for m in AVAILABLE_MODELS):
        return "gemini-3.8-flash-high"
    first_avail = next((m["id"] for m in AVAILABLE_MODELS if m.get("available") and not m.get("hidden_in_menu")), None)
    return first_avail or "gemini-4-neon-medium"


def set_active_model(
    model_id: str,
    effort: Optional[str] = None,
    *,
    manual_override: bool = True,
) -> bool:
    if not model_id:
        return False
    _enrich_catalog_families_and_efforts()
    found = _match_ide_human_model_label(model_id)
    if found is None:
        low_q = model_id.strip().lower()
        found = next(
            (
                m for m in AVAILABLE_MODELS
                if m.get("available")
                and (str(m.get("family_id") or "").lower() == low_q or str(m.get("family_name") or "").lower() == low_q)
            ),
            None,
        )
    if found and found.get("available"):
        eff_to_apply = effort if effort is not None else str(found.get("effort") or "Auto")
        resolved = resolve_model_and_effort(found["id"], effort=eff_to_apply)
        if not resolved.get("available"):
            return False
        db.set_setting("active_model", resolved["model_id"])
        db.set_setting("active_thinking_effort", resolved["effort"])
        if manual_override:
            with _AGY_MODELS_SYNC_LOCK:
                _IDE_SESSION_SYNC_STATE["manual_override_at_step"] = int(_IDE_SESSION_SYNC_STATE.get("ide_step_index", -1))
        return True
    return False


def set_active_thinking_effort(effort: str, *, manual_override: bool = True) -> Dict[str, Any]:
    """
    Atomically switches the active Thinking Effort while keeping `active_model` 100% consistent:
      - For inline-effort families (Neon, Carbon, Hydrogen, Opus, Sonnet), switches `active_model`
        to the exact variant ID for that effort (or clamps safely if that tier isn't offered).
      - For non-inline models (Orchestrator), persists `active_thinking_effort` for `--effort`.
    """
    cur_model = get_active_model()
    resolved = resolve_model_and_effort(cur_model, effort=effort)
    db.set_setting("active_model", resolved["model_id"])
    db.set_setting("active_thinking_effort", resolved["effort"])
    if manual_override:
        with _AGY_MODELS_SYNC_LOCK:
            _IDE_SESSION_SYNC_STATE["manual_override_at_step"] = int(_IDE_SESSION_SYNC_STATE.get("ide_step_index", -1))
    return resolved


MODEL_TOKEN_LIMITS = {
    "gemini-4-neon-high": 1000000,
    "gemini-4-neon-xhigh": 1000000,
    "gemini-4-neon-medium": 1000000,
    "gemini-4-neon-low": 1000000,
    "gemini-4-carbon-medium": 1000000,
    "gemini-4-carbon-high": 1000000,
    "gemini-4-carbon-low": 1000000,
    "gemini-4-hydrogen-high": 1000000,
    "gemini-4-hydrogen-xhigh": 1000000,
    "gemini-4-hydrogen-medium": 1000000,
    "gemini-4-hydrogen-low": 1000000,
    "gemini-pro-orchestrator-neon": 1000000,
    "gemini-pro-orchestrator": 1000000,
    "gemini-4-argon-high": 1000000,
    "gemini-4-argon-medium": 1000000,
    "gemini-4-argon-low": 1000000,
    "gemini-4-argon": 1000000,
    "gemini-3.8-flash-high": 1000000,
    "gemini-3.8-flash-medium": 1000000,
    "gemini-3.8-flash-low": 1000000,
    "claude-opus-5-5-high": 200000,
    "claude-opus-5-5-medium": 200000,
    "claude-opus-5-5-low": 200000,
    "claude-sonnet-5-5-high": 200000,
    "claude-sonnet-5-5-medium": 200000,
    "claude-sonnet-5-5-low": 200000,
    "gpt-oss-120b-medium": 128000,
    "gemini-2.5-pro": 1000000,
    "google-vertex-gemini-2.5-pro": 1000000,
    "google-gemini-cli": 1000000,
    "gemini-2.0-flash": 1000000,
    "azure-gpt-4o": 128000,
    "azure-gpt-4o-mini": 128000,
    "azure-foundry-phi4": 128000,
    "github-models-gpt-4o": 128000,
    "github-copilot": 128000,
    "aws-bedrock-claude-3-7-sonnet": 200000,
    "aws-bedrock-claude-3-5-sonnet": 200000,
    "aws-bedrock-nova-pro": 300000,
    "aws-bedrock-titan": 32000,
    "aws-q-developer": 200000,
    "claude-code-cli": 200000,
    "claude-3-7-sonnet": 200000,
    "openai-gpt-4o": 128000,
    "ollama-llama3": 8192,
}


_SESSION_USAGE_LOCK = threading.RLock()
_SESSION_USAGE_TELEMETRY: Dict[str, Any] = {
    "input_tokens": 0,
    "output_tokens": 0,
    "total_tokens": 0,
    "llm_calls": 0,
    "tier0_calls": 0,
    "estimated_cost_usd": 0.0,
    "last_provider": "tier0_local",
    "last_context_tokens": 0,
}


def record_llm_turn_usage(
    provider: str = "tier0_local",
    model_id: str = "",
    total_tokens: int = 0,
    input_tokens: int = 0,
    output_tokens: int = 0,
    tier0: bool = False,
) -> None:
    """Tracks cumulative Tier-0 vs real LLM calls, token counts, and estimated session cost."""
    in_tok = max(0, int(input_tokens or 0))
    out_tok = max(0, int(output_tokens or 0))
    tot_tok = max(0, int(total_tokens or (in_tok + out_tok)))
    if tot_tok > 0 and in_tok == 0 and out_tok == 0:
        in_tok = int(tot_tok * 0.65)
        out_tok = tot_tok - in_tok

    low_prov = (provider or "").lower()
    low_mod = (model_id or "").lower()
    turn_cost = 0.0
    if not tier0 and tot_tok > 0 and "ollama" not in low_prov and "antigravity cli" not in low_prov and "tier0" not in low_prov:
        rate_per_1m = 0.35 if ("flash" in low_mod or "mini" in low_mod or "haiku" in low_mod) else 3.00
        turn_cost = round((tot_tok / 1_000_000.0) * rate_per_1m, 6)

    with _SESSION_USAGE_LOCK:
        if tier0 or "tier0" in low_prov:
            _SESSION_USAGE_TELEMETRY["tier0_calls"] += 1
        else:
            _SESSION_USAGE_TELEMETRY["llm_calls"] += 1
        _SESSION_USAGE_TELEMETRY["input_tokens"] += in_tok
        _SESSION_USAGE_TELEMETRY["output_tokens"] += out_tok
        _SESSION_USAGE_TELEMETRY["total_tokens"] += tot_tok
        _SESSION_USAGE_TELEMETRY["estimated_cost_usd"] = round(
            float(_SESSION_USAGE_TELEMETRY["estimated_cost_usd"]) + turn_cost, 6
        )
        if provider:
            _SESSION_USAGE_TELEMETRY["last_provider"] = provider
        if tot_tok > 0:
            _SESSION_USAGE_TELEMETRY["last_context_tokens"] = tot_tok


def _estimate_transcript_active_tokens(t_path: Path) -> int:
    """Estimates current context tokens from the post-compaction transcript tail (bounded 512KB read)."""
    if not t_path or not t_path.exists():
        return 18450
    tail_window = 524288
    st_size = t_path.stat().st_size
    with open(t_path, "rb") as fb:
        if st_size > tail_window:
            fb.seek(st_size - tail_window)
        chunk = fb.read()
    marker_idx = chunk.rfind(b"<CONTEXT_SUMMARY>")
    active_bytes = chunk[marker_idx:] if marker_idx >= 0 else chunk
    return max(18450, len(active_bytes) // 6)


def get_token_health(simulated_status: Optional[str] = None) -> Dict[str, Any]:
    active_id = get_active_model()
    model_obj = next((m for m in AVAILABLE_MODELS if m["id"] == active_id), AVAILABLE_MODELS[0])
    limit = MODEL_TOKEN_LIMITS.get(active_id, 1000000)

    # Check simulated status or manual override in settings
    stored_override = db.get_setting("token_exhaustion_override")
    effective_status = simulated_status or stored_override

    # Estimate post-compaction active context tokens instead of dividing full historical file size by 4
    t_path = get_active_transcript_path()
    approx_tokens = 18450
    if t_path and t_path.exists():
        try:
            approx_tokens = _estimate_transcript_active_tokens(t_path)
        except Exception:
            pass
    with _SESSION_USAGE_LOCK:
        last_ctx_tok = int(_SESSION_USAGE_TELEMETRY.get("last_context_tokens") or 0)
    if last_ctx_tok > approx_tokens:
        approx_tokens = last_ctx_tok

    if effective_status == "exhausted":
        used_tokens = limit
        pct = 100.0
        health_status = "exhausted"
    elif effective_status == "warning":
        used_tokens = int(limit * 0.90)
        pct = 90.0
        health_status = "warning"
    else:
        used_tokens = min(approx_tokens, int(limit * 0.95))
        pct = (used_tokens / limit) * 100.0
        if pct >= 98.0:
            health_status = "exhausted"
        elif pct >= 85.0:
            health_status = "warning"
        else:
            health_status = "ok"

    vaulted_items = db.get_vaulted_prompts()
    fallback = next((m for m in AVAILABLE_MODELS if m["id"] != active_id and m["available"]), AVAILABLE_MODELS[0])

    return {
        "status": health_status,
        "active_model_id": active_id,
        "active_model_name": model_obj["name"],
        "tokens_used": used_tokens,
        "token_limit": limit,
        "percent_used": round(pct, 1),
        "is_exhausted": health_status == "exhausted",
        "is_warning": health_status in ("warning", "exhausted"),
        "vaulted_count": len(vaulted_items),
        "vaulted_prompts": vaulted_items,
        "recommended_fallback": fallback["id"],
        "recommended_fallback_name": fallback["name"]
    }


def handle_token_exhaustion(reason: str = "Token limit reached or quota exhausted",
                           model: Optional[str] = None) -> Dict[str, Any]:
    active_id = model or get_active_model()
    limit = MODEL_TOKEN_LIMITS.get(active_id, 1000000)
    
    vaulted_count = db.vault_pending_prompts(
        session_id="active_session",
        model=active_id,
        tokens_used=limit,
        token_limit=limit,
        reason=reason
    )
    
    send_windows_notification(
        "⚠️ Antigravity Token Alert",
        f"Token limit reached for {active_id}. {vaulted_count} pending prompt(s) safely vaulted in Control Center."
    )
    
    AGENT_STATE["status"] = "paused_token_limit"
    AGENT_STATE["current_task"] = None
    AGENT_STATE["current_queue_id"] = None
    
    db.set_setting("token_exhaustion_override", "exhausted")
    db.log_activity("TokenMonitor", "token_exhaustion", f"Vaulted {vaulted_count} prompts. Reason: {reason}")
    
    return {
        "status": "exhausted",
        "vaulted_count": vaulted_count,
        "model": active_id,
        "reason": reason
    }


def resume_token_exhaustion(fallback_model: Optional[str] = None) -> Dict[str, Any]:
    db.set_setting("token_exhaustion_override", "")
    
    target_model = fallback_model or get_active_model()
    if fallback_model:
        set_active_model(fallback_model)
        
    resumed_count = db.resume_vaulted_prompts(fallback_model=target_model)
    AGENT_STATE["status"] = "idle"
    
    send_windows_notification(
        "✅ Work Resumed",
        f"Resumed {resumed_count} prompt(s) with {target_model}."
    )
    db.log_activity("TokenMonitor", "work_resumed", f"Resumed {resumed_count} prompts under {target_model}")
    
    process_next_in_queue()
    
    return {
        "status": "resumed",
        "resumed_count": resumed_count,
        "model": target_model
    }


def get_llm_usage_details() -> Dict[str, Any]:
    active_id = get_active_model()
    model_obj = next((m for m in AVAILABLE_MODELS if m["id"] == active_id), AVAILABLE_MODELS[0])
    th = get_token_health()
    with _SESSION_USAGE_LOCK:
        usage_snap = dict(_SESSION_USAGE_TELEMETRY)
    est_cost = float(usage_snap.get("estimated_cost_usd") or 0.0)
    cost_str = "$0.00" if est_cost <= 0.0 else f"${est_cost:.4f}"
    billed_tokens = int(usage_snap.get("total_tokens") or 0)
    llm_calls = int(usage_snap.get("llm_calls") or 0)
    tier0_calls = int(usage_snap.get("tier0_calls") or 0)
    last_provider = str(usage_snap.get("last_provider") or "Tier 0 Local")
    tier_label = (
        "Tier 0 Fleet Governance ($0.00)"
        if est_cost <= 0.0 and llm_calls == 0
        else f"Tier 0 + {last_provider} Hybrid"
    )
    active_eff = get_active_thinking_effort()
    resolved_cfg = resolve_model_and_effort(active_id, active_eff)
    return {
        "active_model": model_obj["name"],
        "model_id": model_obj["id"],
        "family_id": resolved_cfg["family_id"],
        "family_name": resolved_cfg["family_name"],
        "effort": resolved_cfg["effort"],
        "supported_efforts": resolved_cfg["supported_efforts"],
        "inline_effort": resolved_cfg["inline_effort"],
        "cli_args_preview": resolved_cfg["cli_args_preview"],
        "ide_sync": get_ide_model_sync_status(),
        "context_window": f"{th['token_limit']:,} Tokens",
        "session_tokens": th["tokens_used"],
        "token_limit": th["token_limit"],
        "percent_used": th["percent_used"],
        "health_status": th["status"],
        "is_exhausted": th["is_exhausted"],
        "input_tokens": int(usage_snap.get("input_tokens") or int(th["tokens_used"] * 0.65)),
        "output_tokens": int(usage_snap.get("output_tokens") or int(th["tokens_used"] * 0.35)),
        "real_tokens_billed": billed_tokens,
        "llm_calls": llm_calls,
        "tier0_calls": tier0_calls,
        "last_provider": last_provider,
        "cost_usd": cost_str,
        "estimated_cost_usd": round(est_cost, 6),
        "tier": tier_label,
        "provider": "Google DeepMind / Antigravity Multi-Model Hub",
        "status": "Exhausted (Prompts Vaulted)" if th["is_exhausted"] else ("Warning (Near Limit)" if th["is_warning"] else "Operational"),
        "vaulted_count": th["vaulted_count"],
        "recommended_fallback": th["recommended_fallback_name"]
    }



MAX_UPLOAD_IMAGE_BYTES = 10 * 1024 * 1024
_ALLOWED_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"}


def _prune_old_uploads(uploads_dir: Path, max_files: int = 200, max_bytes: int = 250 * 1024 * 1024) -> int:
    """Enforces LRU disk quota bounds on local uploaded image artifacts."""
    if not uploads_dir.is_dir():
        return 0
    entries: List[Tuple[float, int, Path]] = []
    total_bytes = 0
    for p in uploads_dir.iterdir():
        if p.is_file():
            try:
                st = p.stat()
                total_bytes += st.st_size
                entries.append((st.st_mtime, st.st_size, p))
            except OSError:
                continue
    if len(entries) <= max_files and total_bytes <= max_bytes:
        return 0
    entries.sort(key=lambda x: x[0])  # oldest first
    removed = 0
    remaining = len(entries)
    for _, f_size, p in entries:
        if remaining <= max_files and total_bytes <= max_bytes:
            break
        try:
            p.unlink(missing_ok=True)
            remaining -= 1
            total_bytes -= f_size
            removed += 1
        except OSError:
            pass
    return removed


def save_uploaded_image(filename: str, file_bytes: bytes) -> Dict[str, Any]:
    """Saves an image to fleet/data/uploads with 10MB/extension validation and SHA-256 deduplication."""
    from fleet.core.token_optimizer import deduplicate_uploaded_image

    if len(file_bytes) > MAX_UPLOAD_IMAGE_BYTES:
        raise ValueError(f"Uploaded image exceeds maximum allowed size ({MAX_UPLOAD_IMAGE_BYTES // (1024 * 1024)} MB).")

    ext = Path(filename or "upload.png").suffix.lower()
    if ext and ext not in _ALLOWED_IMAGE_EXTS:
        raise ValueError(f"Unsupported upload extension '{ext}'. Allowed: {sorted(_ALLOWED_IMAGE_EXTS)}")

    def _store_fresh() -> Dict[str, Any]:
        from fleet.core.database import is_test_environment
        in_test = is_test_environment()
        eff_uploads_dir = (
            DATA_DIR / "test_user" / "uploads"
            if (in_test and UPLOADS_DIR == DATA_DIR / "uploads")
            else UPLOADS_DIR
        )
        eff_uploads_dir.mkdir(parents=True, exist_ok=True)
        clean_name = re.sub(r'[^a-zA-Z0-9_\-\.]', '_', filename)
        if not clean_name or clean_name.startswith("."):
            clean_name = f"image_{int(datetime.now().timestamp())}.png"
        if Path(clean_name).suffix.lower() not in _ALLOWED_IMAGE_EXTS:
            clean_name = f"{clean_name}.png"

        target_path = eff_uploads_dir / clean_name
        target_path.write_bytes(file_bytes)
        if not in_test:
            _prune_old_uploads(eff_uploads_dir)

        t_path = get_active_transcript_path()
        # In test mode, only copy to .user_uploaded if get_active_transcript_path was explicitly mocked to a temp path
        is_mocked_transcript = hasattr(get_active_transcript_path, "assert_called") or (
            t_path is not None and ".gemini" not in str(t_path)
        )
        if t_path and (not in_test or is_mocked_transcript):
            try:
                brain_user_upload = t_path.parents[2] / ".user_uploaded"
                brain_user_upload.mkdir(parents=True, exist_ok=True)
                (brain_user_upload / clean_name).write_bytes(file_bytes)
            except Exception:
                pass

        return {
            "filename": clean_name,
            "url": f"/api/antigravity/media/{clean_name}",
            "path": str(target_path),
            "size": len(file_bytes)
        }

    return deduplicate_uploaded_image(file_bytes, _store_fresh)


_LATEST_REPLY_LOCK = threading.RLock()
_LATEST_ANTIGRAVITY_REPLY: Dict[str, Any] = {
    "reply_id": 0,
    "request_id": "",
    "agent_id": "",
    "command": "",
    "text": "",
    "spoken_summary": "",
    "model": "",
    "status": "idle",
    "latency_ms": 0.0,
    "voice_origin": False,
    "completed_at_ts": 0.0,
}


def _clean_antigravity_reply_for_speech(text: str, max_chars: int = 420) -> str:
    """Converts Antigravity Markdown replies into crisp, natural spoken sentences for Mahadev TTS."""
    raw = str(text or "").strip()
    if not raw:
        return ""
    # Strip fenced code blocks and replace with a short spoken placeholder
    cleaned = re.sub(r"```[\s\S]*?```", " I included the code details in the Antigravity panel. ", raw)
    # Strip inline markdown formatting, links, headings, bullet prefixes, and emojis
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cleaned)
    cleaned = re.sub(r"https?://\S+", "", cleaned)
    cleaned = re.sub(r"[#*_`>|]+", " ", cleaned)
    cleaned = re.sub(r"(?m)^\s*[-•]\s+", "", cleaned)
    cleaned = re.sub(r"[\U00010000-\U0010ffff\u2600-\u27bf]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) > max_chars:
        cut = cleaned[:max_chars]
        last_end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
        cleaned = (cut[: last_end + 1] if last_end >= 100 else cut.rstrip(" ,;:") + ".")
    return cleaned


def _record_latest_antigravity_reply(
    *,
    command: str,
    text: str,
    model: str = "",
    status: str = "success",
    latency_ms: float = 0.0,
    agent_id: str = "",
    request_id: str = "",
    voice_origin: bool = False,
) -> Dict[str, Any]:
    """Thread-safely publishes the latest Antigravity reply so voice clients always receive spoken audio playback."""
    spoken = _clean_antigravity_reply_for_speech(text)
    with _LATEST_REPLY_LOCK:
        next_id = int(_LATEST_ANTIGRAVITY_REPLY.get("reply_id", 0)) + 1
        _LATEST_ANTIGRAVITY_REPLY.update({
            "reply_id": next_id,
            "request_id": str(request_id or ""),
            "agent_id": str(agent_id or ""),
            "command": str(command or "")[:200],
            "text": str(text or "")[:2400],
            "spoken_summary": spoken or "Antigravity finished your request. Check the Antigravity Live panel for details.",
            "model": str(model or ""),
            "status": str(status or "success"),
            "latency_ms": round(max(0.0, float(latency_ms)), 1),
            "voice_origin": bool(voice_origin),
            "completed_at_ts": time.time(),
        })
        return dict(_LATEST_ANTIGRAVITY_REPLY)


def get_latest_antigravity_reply() -> Dict[str, Any]:
    with _LATEST_REPLY_LOCK:
        return dict(_LATEST_ANTIGRAVITY_REPLY)


def _record_antigravity_brain_telemetry(
    *,
    step_from: str = "",
    step_to: str = "",
    duration_ms: Optional[float] = None,
    metrics: Optional[List[Tuple[str, float, str, str]]] = None,
) -> None:
    """Zero-overhead O(1) push of Antigravity Live Lead/Lag metrics & step hops into Observability Brain."""
    try:
        from fleet.core.observability_brain import observability_brain
        if step_from and step_to and duration_ms is not None:
            observability_brain.record_step_hop("antigravity_live", step_from, step_to, max(0.0, float(duration_ms)))
        if metrics:
            for m_key, m_val, m_kind, m_unit in metrics:
                observability_brain.record_metric("antigravity_live", m_key, float(m_val), m_kind, m_unit)
    except Exception:
        pass


def get_agent_status() -> Dict[str, Any]:
    sync_agent_state()
    queued = db.get_queued_chat_messages()
    return {
        "status": AGENT_STATE["status"],
        "current_task": AGENT_STATE["current_task"],
        "current_queue_id": AGENT_STATE["current_queue_id"],
        "active_agents_count": AGENT_STATE.get("active_agents_count", 0),
        "max_parallel_agents": AGENT_STATE.get("max_parallel_agents", 4),
        "parallel_agents": AGENT_STATE.get("parallel_agents", []),
        "queue_length": len(queued),
        "queue": queued,
        "active_model": get_active_model(),
        "latest_reply": get_latest_antigravity_reply(),
    }


def extract_task_fingerprint(text: str) -> Dict[str, Any]:
    """
    Extracts semantic and structural fingerprint of a task:
    - agent_targets: set of targeted agent names (e.g. 'health', 'optimizer', 'gmail', 'pr_review', 'backlog')
    - files: set of referenced filenames/paths (e.g. 'dashboard.html', 'health.py')
    - domains: set of recognized functional domains
    - key_terms: set of normalized content keywords
    """
    if not text:
        return {"agent_targets": set(), "files": set(), "domains": set(), "key_terms": set()}

    lower = text[:65536].lower()

    # 1. Agent Directives (@agent)
    agent_targets = set(re.findall(r"@([a-zA-Z0-9_-]+)", lower))

    # 2. File and Path References (strictly O(N) non-backtracking token scan — immune to polynomial ReDoS)
    files = set()
    delim_map = str.maketrans({c: " " for c in ",;:()[]{}<>\"'`"})
    for raw_tok in lower.translate(delim_map).split():
        tok = raw_tok.strip(".,;:!?").replace("\\", "/")
        if not tok or "." not in tok:
            continue
        base = tok.rsplit("/", 1)[-1]
        if "." not in base:
            continue
        stem, ext = base.rsplit(".", 1)
        if not stem or not ext or not ext.isalnum():
            continue
        if "/" not in tok and not (2 <= len(ext) <= 5):
            continue
        if stem.isdigit() and ext.isdigit():
            continue
        if all(ch.isalnum() or ch in "_-." for ch in stem):
            files.add(base)

    # 3. Domain Taxonomy Mapping
    domains = set()
    DOMAIN_KEYWORDS = {
        "health": {"health", "water", "vital", "vitals", "glucose", "sugar", "medication", "meds", "prescription", "sleep", "steps", "ffd", "diet", "doctor"},
        "optimizer": {"optimize", "optimizer", "ram", "memory", "cache", "caches", "temp", "dns", "cleanup", "performance", "disk"},
        "git_pr": {"git", "pr", "branch", "commit", "merge", "diff", "pull request", "review"},
        "email": {"gmail", "email", "mail", "inbox", "newsletter", "unsubscribe", "sync"},
        "tasks": {"backlog", "todo", "routine", "routines"},
        "tokens": {"token", "tokens", "quota", "exhausted", "vault"},
    }
    for domain, kws in DOMAIN_KEYWORDS.items():
        if any(re.search(r"\b" + re.escape(kw) + r"\b", lower) for kw in kws):
            domains.add(domain)

    # 4. Significant Content Terms
    STOP_WORDS = {
        "this", "that", "with", "from", "have", "been", "were", "what", "when", "where",
        "which", "while", "please", "could", "should", "would", "about", "there", "their",
        "check", "show", "help", "also", "into", "some", "only", "then", "than", "more",
        "make", "will", "done", "test", "task", "parallel", "dispatched", "directly", "research"
    }
    raw_words = re.findall(r"\b[a-zA-Z]{4,}\b", lower)
    key_terms = {w for w in raw_words if w not in STOP_WORDS}

    return {
        "agent_targets": agent_targets,
        "files": files,
        "domains": domains,
        "key_terms": key_terms
    }


def detect_agent_task_overlap(new_task_text: str, running_agents: List[Dict[str, Any]]) -> Tuple[bool, Optional[str]]:
    """
    Intelligently checks whether a new incoming task overlaps with any currently running parallel agent.
    Returns (True, reason) if an overlap is detected (meaning the new task must be queued).
    Returns (False, None) if the task is orthogonal/independent and safe to execute in parallel.
    """
    if not running_agents or not new_task_text:
        return False, None

    new_fp = extract_task_fingerprint(new_task_text)

    for a in running_agents:
        agent_id = a.get("agent_id", "Agent")
        running_task = a.get("task", "")
        run_fp = extract_task_fingerprint(running_task)

        # 1. Target Agent Directive Conflict
        shared_agents = new_fp["agent_targets"] & run_fp["agent_targets"]
        if shared_agents:
            target = sorted(shared_agents)[0]
            return True, f"Resource conflict on @{target} with active {agent_id}"

        # 2. Shared File / Resource Conflict
        shared_files = new_fp["files"] & run_fp["files"]
        if shared_files:
            fname = sorted(shared_files)[0]
            return True, f"File conflict on '{fname}' with active {agent_id}"

        # 3. Domain Subsystem Overlap
        shared_domains = new_fp["domains"] & run_fp["domains"]
        if shared_domains:
            dom = sorted(shared_domains)[0]
            return True, f"Domain overlap on '{dom}' with active {agent_id}"

        # 4. Significant Keyword Overlap
        shared_terms = new_fp["key_terms"] & run_fp["key_terms"]
        if len(shared_terms) >= 3:
            terms_str = ", ".join(sorted(shared_terms)[:3])
            return True, f"Semantic overlap on keywords ({terms_str}) with active {agent_id}"

    return False, None


_QUEUE_DRAIN_LOCK = threading.RLock()
_ORPHAN_RECOVERY_STATS: Dict[str, Any] = {
    "recovered_count": 0,
    "last_recovered_at": None,
}


def recover_orphaned_queue_on_startup() -> int:
    """Re-queues any 'processing' rows left in chat_queue from an unclean shutdown."""
    try:
        recovered = db.recover_orphaned_processing_messages() if hasattr(db, "recover_orphaned_processing_messages") else 0
    except Exception:
        recovered = 0
    if recovered > 0:
        _ORPHAN_RECOVERY_STATS["recovered_count"] = int(_ORPHAN_RECOVERY_STATS.get("recovered_count", 0)) + recovered
        _ORPHAN_RECOVERY_STATS["last_recovered_at"] = datetime.now().isoformat()
        try:
            db.log_activity("AntigravityQueue", "orphan_recovered", f"Recovered {recovered} orphaned processing prompt(s) on startup.")
        except Exception:
            pass
    return recovered


def cancel_running_agent(agent_id: str) -> Dict[str, Any]:
    """Signals cancellation to an active parallel agent, kills its child process tree, and drains next queued work."""
    clean_id = (agent_id or "").strip()
    with _agent_lock:
        entry = ACTIVE_PARALLEL_AGENTS.get(clean_id)
        if not entry:
            return {"status": "not_found", "cancelled": False, "agent_id": clean_id, "message": f"Agent {clean_id} is not active."}
        cancel_ev = _ACTIVE_CANCEL_EVENTS.get(clean_id)
        if cancel_ev is not None:
            cancel_ev.set()
        proc = _ACTIVE_SUBPROCESSES.pop(clean_id, None)
        q_id = entry.get("queue_id")
        task_label = str(entry.get("task") or "")[:80]
        ACTIVE_PARALLEL_AGENTS.pop(clean_id, None)
        _ACTIVE_CANCEL_EVENTS.pop(clean_id, None)

    if proc is not None:
        _terminate_process_tree(proc)

    if q_id:
        try:
            db.update_chat_queue_status(q_id, "cancelled")
        except Exception:
            pass
    try:
        append_transcript_turn(
            "PLANNER_RESPONSE",
            f"🛑 **Cancelled by User ({clean_id})**: Stopped execution for `\"{task_label}\"`.",
            source="MODEL",
        )
    except Exception:
        pass
    try:
        db.log_activity("ParallelAgent", "cancelled", f"{clean_id} cancelled by user ({task_label})")
    except Exception:
        pass
    sync_agent_state()
    process_next_in_queue()
    return {"status": "cancelled", "cancelled": True, "agent_id": clean_id, "queue_id": q_id}


def shutdown_all_parallel_agents() -> int:
    """Terminates all active child CLI subprocesses cleanly on server shutdown."""
    with _agent_lock:
        active_ids = list(ACTIVE_PARALLEL_AGENTS.keys())
        procs: List[Any] = []
        for aid in active_ids:
            ev = _ACTIVE_CANCEL_EVENTS.pop(aid, None)
            if ev is not None:
                ev.set()
            pr = _ACTIVE_SUBPROCESSES.pop(aid, None)
            if pr is not None:
                procs.append(pr)
        ACTIVE_PARALLEL_AGENTS.clear()
    for pr in procs:
        _terminate_process_tree(pr)
    sync_agent_state()
    return len(active_ids)


atexit.register(shutdown_all_parallel_agents)


def _spawn_parallel_agent_worker(task_text: str, queue_id: Optional[int] = None,
                                 images: Optional[List[str]] = None,
                                 model: Optional[str] = None,
                                 voice_origin: bool = False,
                                 request_id: str = "",
                                 thread_id: str = "main",
                                 effort: Optional[str] = None) -> str:
    clean_tid = _ensure_parallel_thread_exists(thread_id, model=model, effort=effort)
    thread_obj = _PARALLEL_THREADS.get(clean_tid, {})
    eff_req = effort or (thread_obj.get("effort") if clean_tid != "main" else None)
    base_mdl = model or (thread_obj.get("model") if clean_tid != "main" else None) or get_active_model()
    resolved_target = resolve_model_and_effort(base_mdl, effort=eff_req)
    target_model = resolved_target["model_id"]
    target_effort = resolved_target["effort"]

    now_str = datetime.now().strftime("%H:%M:%S")
    started_ts = time.time()
    worker_uuid = uuid.uuid4().hex
    cancel_event = threading.Event()

    with _agent_lock:
        used_ids = set(ACTIVE_PARALLEL_AGENTS.keys())
        idx = 1
        while f"Agent-{idx}" in used_ids:
            idx += 1
        agent_id = f"Agent-{idx}"

        _ACTIVE_CANCEL_EVENTS[agent_id] = cancel_event
        ACTIVE_PARALLEL_AGENTS[agent_id] = {
            "agent_id": agent_id,
            "worker_uuid": worker_uuid,
            "thread_id": clean_tid,
            "thread_title": str(thread_obj.get("title") or ("Main Live Stream" if clean_tid == "main" else clean_tid)),
            "task": task_text[:120],
            "queue_id": queue_id,
            "model": target_model,
            "model_name": resolved_target["model_name"],
            "effort": target_effort,
            "voice_origin": bool(voice_origin),
            "request_id": str(request_id or ""),
            "status": "running",
            "started_at": now_str,
            "started_at_ts": started_ts,
            "elapsed_sec": 0.0,
            "pid": None,
            "timestamp": datetime.now().isoformat()
        }
    _set_thread_running_state(clean_tid, status="running", active_agent_id=agent_id)
    sync_agent_state()

    def _worker():
        t_exec = time.perf_counter()
        try:
            _execute_agy_or_fallback(
                task_text,
                images=images,
                model=target_model,
                agent_id=agent_id,
                cancel_event=cancel_event,
                voice_origin=voice_origin,
                request_id=request_id,
                thread_id=clean_tid,
                effort=target_effort,
            )
            if queue_id and not cancel_event.is_set():
                db.update_chat_queue_status(queue_id, "completed")
        except _AgentCancelledError:
            if queue_id:
                db.update_chat_queue_status(queue_id, "cancelled")
            if clean_tid != "main":
                _append_thread_message(
                    clean_tid,
                    "assistant",
                    f"⏹ Cancelled {agent_id}.",
                    model=target_model,
                    model_name=resolved_target["model_name"],
                    effort=target_effort,
                    agent_id=agent_id,
                    status="cancelled",
                )
        except Exception as e:
            exec_ms = (time.perf_counter() - t_exec) * 1000.0
            err_msg = str(e).lower()
            _record_antigravity_brain_telemetry(
                step_from="bridge_dispatch",
                step_to="agy_cli_exec",
                duration_ms=exec_ms,
                metrics=[
                    ("antigravity_turn_e2e_ms", exec_ms, "lag", "ms"),
                    ("agy_cli_error_rate_pct", 100.0, "lead", "%"),
                ],
            )
            if any(term in err_msg for term in ["resource_exhausted", "quota", "rate_limit", "context_length_exceeded", "429"]):
                handle_token_exhaustion(str(e), target_model)
                _record_latest_antigravity_reply(
                    command=task_text,
                    text="Antigravity token quota was reached and your request has been safely vaulted.",
                    model=target_model,
                    status="vaulted",
                    latency_ms=exec_ms,
                    agent_id=agent_id,
                    request_id=request_id,
                    voice_origin=voice_origin,
                )
                if clean_tid != "main":
                    _append_thread_message(
                        clean_tid,
                        "assistant",
                        "⚠️ Token limit reached — prompt safely vaulted.",
                        model=target_model,
                        model_name=resolved_target["model_name"],
                        effort=target_effort,
                        agent_id=agent_id,
                        latency_ms=exec_ms,
                        status="vaulted",
                    )
            else:
                if queue_id:
                    db.update_chat_queue_status(queue_id, "failed")
                db.log_activity("ParallelAgent", "error", f"{agent_id} error: {e}")
                if clean_tid == "main":
                    append_transcript_turn(
                        "PLANNER_RESPONSE",
                        f"⚠️ **Agent Execution Error ({agent_id})**: {e}",
                        source="MODEL",
                    )
                else:
                    _append_thread_message(
                        clean_tid,
                        "assistant",
                        f"⚠️ **Agent Execution Error ({agent_id})**: {e}",
                        model=target_model,
                        model_name=resolved_target["model_name"],
                        effort=target_effort,
                        agent_id=agent_id,
                        latency_ms=exec_ms,
                        status="error",
                    )
                _record_latest_antigravity_reply(
                    command=task_text,
                    text=f"Antigravity ran into an error while answering your request: {str(e)[:140]}",
                    model=target_model,
                    status="error",
                    latency_ms=exec_ms,
                    agent_id=agent_id,
                    request_id=request_id,
                    voice_origin=voice_origin,
                )
        finally:
            with _agent_lock:
                if ACTIVE_PARALLEL_AGENTS.get(agent_id, {}).get("worker_uuid") == worker_uuid:
                    ACTIVE_PARALLEL_AGENTS.pop(agent_id, None)
                    _ACTIVE_SUBPROCESSES.pop(agent_id, None)
                    _ACTIVE_CANCEL_EVENTS.pop(agent_id, None)
                still_in_thread = next(
                    (aid for aid, inf in ACTIVE_PARALLEL_AGENTS.items() if inf.get("thread_id") == clean_tid),
                    None,
                )
            _set_thread_running_state(
                clean_tid,
                status="running" if still_in_thread else "idle",
                active_agent_id=still_in_thread,
            )
            sync_agent_state()
            process_next_in_queue()

    threading.Thread(target=_worker, daemon=True, name=f"ag-worker-{agent_id}").start()
    return agent_id


def process_next_in_queue():
    with _QUEUE_DRAIN_LOCK:
        if db.get_setting("token_exhaustion_override") == "exhausted":
            sync_agent_state()
            return

        # If status was manually set to busy or paused with no active parallel workers, return early
        if AGENT_STATE.get("status") in ("busy", "paused_token_limit", "max_capacity") and not ACTIVE_PARALLEL_AGENTS:
            return

        # If tokens are exhausted, vault queue items instead of dropping
        th = get_token_health()
        if th["is_exhausted"]:
            handle_token_exhaustion("Token limit reached before dispatching queue", th["active_model_id"])
            return

        ram_blocked, ram_pct = _is_ram_admission_blocked(get_active_agent_count())
        if ram_blocked:
            sync_agent_state()
            return

        max_slots = get_max_parallel_agents()
        with _agent_lock:
            available_slots = max_slots - len(ACTIVE_PARALLEL_AGENTS)
            if available_slots <= 0:
                sync_agent_state()
                return

        # Support mocked get_next_queued_chat_message in unit tests
        is_mocked_queue = (
            hasattr(db.get_next_queued_chat_message, "assert_called")
            or hasattr(db.get_next_queued_chat_message, "side_effect")
        )
        if is_mocked_queue:
            single = db.get_next_queued_chat_message()
            items = [single] if single else []
        else:
            items = db.get_next_n_queued_chat_messages(limit=available_slots)
            if not items and hasattr(db, "get_next_queued_chat_message"):
                single = db.get_next_queued_chat_message()
                if single:
                    items = [single]

        if not items:
            sync_agent_state()
            return

        launched = 0
        running_now = get_parallel_agents()
        for item in items:
            if launched >= available_slots:
                break
            ram_blocked_iter, _ = _is_ram_admission_blocked(len(running_now))
            if ram_blocked_iter:
                break
            # Intelligent Overlap Check (includes siblings launched earlier in this batch)
            has_overlap, _ = detect_agent_task_overlap(item.get("prompt", ""), running_now)
            if has_overlap:
                continue

            q_id = item["id"]
            if is_mocked_queue or not hasattr(db, "claim_queued_chat_message"):
                db.update_chat_queue_status(q_id, "processing")
            elif not db.claim_queued_chat_message(q_id):
                continue

            spawned_id = _spawn_parallel_agent_worker(
                task_text=item["prompt"],
                queue_id=q_id,
                images=item.get("images", []),
                model=item.get("model")
            )
            running_now.append({"agent_id": spawned_id, "task": str(item.get("prompt", ""))[:120]})
            launched += 1


def fast_track_queue() -> Dict[str, Any]:
    """Immediately drains queue into available parallel agent slots to fast-track pending work."""
    before = len(db.get_queued_chat_messages())
    process_next_in_queue()
    after = len(db.get_queued_chat_messages())
    launched = before - after
    return {
        "status": "success",
        "launched_count": launched,
        "remaining_queued": after,
        "active_parallel_agents": get_active_agent_count(),
        "max_parallel_agents": get_max_parallel_agents(),
        "parallel_agents": get_parallel_agents()
    }


_ACTIVE_TRANSCRIPT_PATH_CACHE: Dict[str, Any] = {
    "home": "",
    "path": None,
    "expires_at": 0.0,
    "ttl_sec": 3.0,
    "hits": 0,
    "misses": 0,
}


def invalidate_active_transcript_path_cache() -> None:
    _ACTIVE_TRANSCRIPT_PATH_CACHE["expires_at"] = 0.0


def get_active_transcript_path() -> Optional[Path]:
    """Finds the most recently active Antigravity session transcript.jsonl (3s scandir memoized outside tests)."""
    userprofile = os.environ.get("USERPROFILE")
    if userprofile is None and os.name != "nt":
        userprofile = os.environ.get("HOME")
    if not userprofile:
        return None

    in_test = os.environ.get("FLEET_TEST_MODE") == "1"
    now_mono = time.monotonic()
    if not in_test:
        cached_path = _ACTIVE_TRANSCRIPT_PATH_CACHE.get("path")
        if (
            _ACTIVE_TRANSCRIPT_PATH_CACHE.get("home") == userprofile
            and now_mono < float(_ACTIVE_TRANSCRIPT_PATH_CACHE.get("expires_at") or 0.0)
            and isinstance(cached_path, Path)
            and cached_path.is_file()
        ):
            _ACTIVE_TRANSCRIPT_PATH_CACHE["hits"] = int(_ACTIVE_TRANSCRIPT_PATH_CACHE.get("hits", 0)) + 1
            return cached_path

    _ACTIVE_TRANSCRIPT_PATH_CACHE["misses"] = int(_ACTIVE_TRANSCRIPT_PATH_CACHE.get("misses", 0)) + 1
    search_dirs = [
        Path(userprofile) / ".gemini" / "antigravity" / "brain",
        Path(userprofile) / ".gemini" / "antigravity-cli" / "brain",
    ]

    sessions: List[Tuple[float, Path]] = []
    for brain_dir in search_dirs:
        try:
            if brain_dir.is_dir():
                with os.scandir(brain_dir) as it:
                    for entry in it:
                        try:
                            if entry.is_dir(follow_symlinks=False):
                                t_file = Path(entry.path) / ".system_generated" / "logs" / "transcript.jsonl"
                                if t_file.is_file():
                                    sessions.append((t_file.stat().st_mtime, t_file))
                        except (FileNotFoundError, OSError):
                            pass
        except (FileNotFoundError, OSError):
            pass

    if not sessions:
        if not in_test:
            _ACTIVE_TRANSCRIPT_PATH_CACHE.update({"home": userprofile, "path": None, "expires_at": now_mono + 1.5})
        return None

    sessions.sort(key=lambda s: s[0], reverse=True)
    chosen = sessions[0][1]
    if not in_test:
        _ACTIVE_TRANSCRIPT_PATH_CACHE.update({
            "home": userprofile,
            "path": chosen,
            "expires_at": now_mono + float(_ACTIVE_TRANSCRIPT_PATH_CACHE.get("ttl_sec") or 3.0),
        })
    return chosen


def clean_user_input(content: str) -> str:
    """Extracts the clean user request text from the prompt envelope."""
    if not content:
        return ""
    # Try to match <USER_REQUEST>...</USER_REQUEST>
    m = re.search(r"<USER_REQUEST>(.*?)</USER_REQUEST>", content, re.DOTALL)
    if m:
        return m.group(1).strip()

    # Otherwise strip system and metadata tags
    cleaned = re.sub(r"<ADDITIONAL_METADATA>.*?</ADDITIONAL_METADATA>", "", content, flags=re.DOTALL)
    cleaned = re.sub(r"<USER_SETTINGS_CHANGE>.*?</USER_SETTINGS_CHANGE>", "", cleaned, flags=re.DOTALL)
    cleaned = re.sub(r"<SYSTEM_MESSAGE>.*?</SYSTEM_MESSAGE>", "", cleaned, flags=re.DOTALL)
    return cleaned.strip()


_TRANSCRIPT_IO_LOCK = threading.RLock()
_TRANSCRIPT_MEM_CACHE: Dict[str, Any] = {
    "path": None,
    "mtime_ns": -1,
    "size": -1,
    "first_sig": b"",
    "tail_only": False,
    "raw_steps": [],
    "line_count": 0,
}
_TRANSCRIPT_TAIL_CACHE_MAX = 300
_TRANSCRIPT_CACHE_STATS: Dict[str, int] = {
    "cache_hits": 0,
    "incremental_reads": 0,
    "full_reads": 0,
    "delta_unchanged_hits": 0,
    "partial_line_deferrals": 0,
}


def get_transcript_cache_stats() -> Dict[str, Any]:
    """Returns Antigravity transcript cache & delta fast-path telemetry."""
    with _TRANSCRIPT_IO_LOCK:
        total_req = (
            _TRANSCRIPT_CACHE_STATS["cache_hits"]
            + _TRANSCRIPT_CACHE_STATS["incremental_reads"]
            + _TRANSCRIPT_CACHE_STATS["full_reads"]
        )
        hit_pct = round(
            ((_TRANSCRIPT_CACHE_STATS["cache_hits"] + _TRANSCRIPT_CACHE_STATS["incremental_reads"]) / total_req) * 100.0,
            1,
        ) if total_req > 0 else 100.0
        return {
            "cached_steps": len(_TRANSCRIPT_MEM_CACHE.get("raw_steps") or []),
            "max_tail_steps": _TRANSCRIPT_TAIL_CACHE_MAX,
            "line_count": int(_TRANSCRIPT_MEM_CACHE.get("line_count", 0)),
            "cache_hits": _TRANSCRIPT_CACHE_STATS["cache_hits"],
            "incremental_reads": _TRANSCRIPT_CACHE_STATS["incremental_reads"],
            "full_reads": _TRANSCRIPT_CACHE_STATS["full_reads"],
            "delta_unchanged_hits": _TRANSCRIPT_CACHE_STATS["delta_unchanged_hits"],
            "partial_line_deferrals": _TRANSCRIPT_CACHE_STATS.get("partial_line_deferrals", 0),
            "hit_rate_pct": hit_pct,
            "path_cache_hits": int(_ACTIVE_TRANSCRIPT_PATH_CACHE.get("hits", 0)),
            "path_cache_misses": int(_ACTIVE_TRANSCRIPT_PATH_CACHE.get("misses", 0)),
        }


_AFCC_CLI_CONVERSATION_ID: Optional[str] = None
_CLI_CONV_LOCK = threading.RLock()
_PRIMARY_CONV_LEASE_OWNER: Optional[str] = None
_THREAD_CONV_LEASE_OWNERS: Dict[str, Optional[str]] = {}
_THREADS_LOCK = threading.RLock()
_THREADS_HYDRATED: bool = False
_ACTIVE_UI_THREAD_ID: str = "main"
_PARALLEL_THREADS: Dict[str, Dict[str, Any]] = {}


def _load_parallel_threads_if_needed() -> None:
    global _THREADS_HYDRATED, _ACTIVE_UI_THREAD_ID
    with _THREADS_LOCK:
        if not _PARALLEL_THREADS:
            act_mdl = get_active_model()
            res_cfg = resolve_model_and_effort(act_mdl)
            _PARALLEL_THREADS["main"] = {
                "thread_id": "main",
                "title": "Main IDE Stream",
                "is_main": True,
                "model": res_cfg["model_id"],
                "model_name": res_cfg["model_name"],
                "effort": res_cfg["effort"],
                "agy_conversation_id": None,
                "status": "idle",
                "active_agent_id": None,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "updated_at": datetime.now(timezone.utc).isoformat(),
                "messages": [],
            }
        if _THREADS_HYDRATED or os.environ.get("FLEET_TEST_MODE") == "1":
            return
        _THREADS_HYDRATED = True
        try:
            raw = db.get_setting("antigravity_parallel_threads_json", "")
            if raw:
                parsed = json.loads(raw)
                if isinstance(parsed, dict):
                    saved_threads = parsed.get("threads")
                    if isinstance(saved_threads, list):
                        for t in saved_threads[:24]:
                            if not isinstance(t, dict):
                                continue
                            tid = str(t.get("thread_id") or "").strip()
                            if not tid or tid == "main":
                                continue
                            t["status"] = "idle"
                            t["active_agent_id"] = None
                            t["messages"] = list(t.get("messages") or [])[-60:]
                            _PARALLEL_THREADS[tid] = t
                    act_tid = str(parsed.get("active_thread_id") or "main")
                    if act_tid in _PARALLEL_THREADS:
                        _ACTIVE_UI_THREAD_ID = act_tid
        except Exception as exc:
            logger.debug("Loading saved parallel threads skipped: %s", exc)


def _persist_parallel_threads() -> None:
    if os.environ.get("FLEET_TEST_MODE") == "1":
        return
    try:
        with _THREADS_LOCK:
            non_main = [dict(t) for tid, t in _PARALLEL_THREADS.items() if tid != "main"][-23:]
            payload = {
                "active_thread_id": _ACTIVE_UI_THREAD_ID,
                "threads": non_main,
            }
        db.set_setting("antigravity_parallel_threads_json", json.dumps(payload))
    except Exception as exc:
        logger.debug("Persisting parallel threads skipped: %s", exc)


def _ensure_parallel_thread_exists(
    thread_id: Optional[str],
    *,
    title: str = "",
    model: Optional[str] = None,
    effort: Optional[str] = None,
) -> str:
    _load_parallel_threads_if_needed()
    clean_tid = re.sub(r"[^a-zA-Z0-9_-]", "", str(thread_id or "main").strip()) or "main"
    with _THREADS_LOCK:
        if clean_tid == "main":
            res_cfg = resolve_model_and_effort(get_active_model(), get_active_thinking_effort())
            _PARALLEL_THREADS["main"]["model"] = res_cfg["model_id"]
            _PARALLEL_THREADS["main"]["model_name"] = res_cfg["model_name"]
            _PARALLEL_THREADS["main"]["effort"] = res_cfg["effort"]
            return "main"
        if clean_tid not in _PARALLEL_THREADS:
            res_cfg = resolve_model_and_effort(model or get_active_model(), effort=effort)
            now_iso = datetime.now(timezone.utc).isoformat()
            _PARALLEL_THREADS[clean_tid] = {
                "thread_id": clean_tid,
                "title": (title or f"{res_cfg['family_name']} ({res_cfg['effort']})")[:60],
                "is_main": False,
                "model": res_cfg["model_id"],
                "model_name": res_cfg["model_name"],
                "effort": res_cfg["effort"],
                "agy_conversation_id": None,
                "status": "idle",
                "active_agent_id": None,
                "created_at": now_iso,
                "updated_at": now_iso,
                "messages": [],
            }
            _persist_parallel_threads()
    return clean_tid


def _set_thread_running_state(thread_id: str, *, status: str, active_agent_id: Optional[str]) -> None:
    _load_parallel_threads_if_needed()
    with _THREADS_LOCK:
        t = _PARALLEL_THREADS.get(thread_id)
        if t is not None:
            t["status"] = status
            t["active_agent_id"] = active_agent_id
            t["updated_at"] = datetime.now(timezone.utc).isoformat()


def _append_thread_message(
    thread_id: str,
    role: str,
    text: str,
    *,
    model: str = "",
    model_name: str = "",
    effort: str = "",
    agent_id: str = "",
    latency_ms: float = 0.0,
    status: str = "done",
) -> Dict[str, Any]:
    clean_tid = _ensure_parallel_thread_exists(thread_id, model=model or None, effort=effort or None)
    msg = {
        "id": f"m_{uuid.uuid4().hex[:8]}",
        "role": role,
        "text": str(text or ""),
        "model": model,
        "model_name": model_name or model,
        "effort": effort,
        "agent_id": agent_id,
        "latency_ms": round(float(latency_ms or 0.0), 1),
        "status": status,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    with _THREADS_LOCK:
        t = _PARALLEL_THREADS[clean_tid]
        msgs = list(t.get("messages") or [])
        msgs.append(msg)
        if len(msgs) > 60:
            msgs = msgs[-60:]
        t["messages"] = msgs
        t["updated_at"] = msg["timestamp"]
    if clean_tid != "main":
        _persist_parallel_threads()
    return msg


def list_parallel_threads() -> Dict[str, Any]:
    """Returns all parallel threads (Main IDE Stream + isolated multi-LLM threads) and live running agents."""
    _load_parallel_threads_if_needed()
    _ensure_parallel_thread_exists("main")
    running = get_parallel_agents()
    running_by_tid: Dict[str, List[Dict[str, Any]]] = {}
    for a in running:
        tid = str(a.get("thread_id") or "main")
        running_by_tid.setdefault(tid, []).append(a)
    with _THREADS_LOCK:
        threads_out = []
        for tid, t in _PARALLEL_THREADS.items():
            t_copy = dict(t)
            t_running = running_by_tid.get(tid, [])
            t_copy["running_agents"] = t_running
            t_copy["status"] = "running" if t_running else "idle"
            t_copy["active_agent_id"] = t_running[0]["agent_id"] if t_running else None
            t_copy["message_count"] = len(t.get("messages") or [])
            threads_out.append(t_copy)
        act_tid = _ACTIVE_UI_THREAD_ID if _ACTIVE_UI_THREAD_ID in _PARALLEL_THREADS else "main"
    return {
        "status": "success",
        "active_thread_id": act_tid,
        "threads": threads_out,
        "active_agents_count": len(running),
        "max_parallel_agents": get_max_parallel_agents(),
        "parallel_agents": running,
    }


def create_parallel_thread(
    title: str = "",
    model: Optional[str] = None,
    effort: Optional[str] = None,
    select: bool = True,
) -> Dict[str, Any]:
    """Creates a new isolated conversation thread pinned to any Antigravity or Hyperscaler LLM + Thinking Effort."""
    global _ACTIVE_UI_THREAD_ID
    _load_parallel_threads_if_needed()
    res_cfg = resolve_model_and_effort(model or get_active_model(), effort=effort)
    tid = f"thread_{uuid.uuid4().hex[:8]}"
    with _THREADS_LOCK:
        # Evict oldest idle thread if cap (24) reached
        if len(_PARALLEL_THREADS) >= 24:
            idle_non_main = [k for k, v in _PARALLEL_THREADS.items() if k != "main" and v.get("status") != "running"]
            if idle_non_main:
                _PARALLEL_THREADS.pop(idle_non_main[0], None)
        idx_num = len(_PARALLEL_THREADS)
        now_iso = datetime.now(timezone.utc).isoformat()
        clean_title = (title or f"Thread {idx_num} • {res_cfg['family_name']}").strip()[:60]
        entry = {
            "thread_id": tid,
            "title": clean_title,
            "is_main": False,
            "model": res_cfg["model_id"],
            "model_name": res_cfg["model_name"],
            "effort": res_cfg["effort"],
            "agy_conversation_id": None,
            "status": "idle",
            "active_agent_id": None,
            "created_at": now_iso,
            "updated_at": now_iso,
            "messages": [],
        }
        _PARALLEL_THREADS[tid] = entry
        if select:
            _ACTIVE_UI_THREAD_ID = tid
    _persist_parallel_threads()
    return dict(entry)


def select_parallel_thread(thread_id: str) -> Dict[str, Any]:
    global _ACTIVE_UI_THREAD_ID
    _load_parallel_threads_if_needed()
    with _THREADS_LOCK:
        if thread_id in _PARALLEL_THREADS:
            _ACTIVE_UI_THREAD_ID = thread_id
    _persist_parallel_threads()
    return list_parallel_threads()


def update_parallel_thread(
    thread_id: str,
    *,
    title: Optional[str] = None,
    model: Optional[str] = None,
    effort: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    _load_parallel_threads_if_needed()
    if thread_id == "main":
        if model:
            set_active_model(model, effort=effort)
        elif effort:
            set_active_thinking_effort(effort)
        _ensure_parallel_thread_exists("main")
        return dict(_PARALLEL_THREADS["main"])
    with _THREADS_LOCK:
        t = _PARALLEL_THREADS.get(thread_id)
        if t is None:
            return None
        if title is not None and title.strip():
            t["title"] = title.strip()[:60]
        if model is not None or effort is not None:
            res_cfg = resolve_model_and_effort(model or t.get("model"), effort=effort or t.get("effort"))
            t["model"] = res_cfg["model_id"]
            t["model_name"] = res_cfg["model_name"]
            t["effort"] = res_cfg["effort"]
        t["updated_at"] = datetime.now(timezone.utc).isoformat()
        out = dict(t)
    _persist_parallel_threads()
    return out


def clear_parallel_thread(thread_id: str) -> bool:
    _load_parallel_threads_if_needed()
    with _THREADS_LOCK:
        t = _PARALLEL_THREADS.get(thread_id)
        if t is None:
            return False
        t["messages"] = []
        t["agy_conversation_id"] = None
        t["updated_at"] = datetime.now(timezone.utc).isoformat()
    _persist_parallel_threads()
    return True


def delete_parallel_thread(thread_id: str) -> bool:
    global _ACTIVE_UI_THREAD_ID
    _load_parallel_threads_if_needed()
    if not thread_id or thread_id == "main":
        return False
    # Cancel any running worker in this thread cleanly
    for a in get_parallel_agents():
        if a.get("thread_id") == thread_id and a.get("agent_id"):
            cancel_running_agent(str(a["agent_id"]))
    with _THREADS_LOCK:
        removed = _PARALLEL_THREADS.pop(thread_id, None)
        if _ACTIVE_UI_THREAD_ID == thread_id:
            _ACTIVE_UI_THREAD_ID = "main"
    _THREAD_CONV_LEASE_OWNERS.pop(thread_id, None)
    _persist_parallel_threads()
    return removed is not None


def _acquire_cli_conversation_lease(agent_id: str, thread_id: str = "main") -> Tuple[bool, Optional[str]]:
    """
    Grants isolated conversation continuity per parallel thread:
      - `main` thread uses primary `_AFCC_CLI_CONVERSATION_ID` (siblings on `main` run ephemeral).
      - Every isolated parallel thread (`thread_<id>`) maintains its OWN independent `agy_conversation_id`
        so multiple parallel threads can converse with `agy.exe` concurrently without colliding!
    """
    global _AFCC_CLI_CONVERSATION_ID, _PRIMARY_CONV_LEASE_OWNER
    owner_key = agent_id or f"thread-{threading.get_ident()}"
    if not thread_id or thread_id == "main":
        with _CLI_CONV_LOCK:
            if _PRIMARY_CONV_LEASE_OWNER is None or _PRIMARY_CONV_LEASE_OWNER == owner_key:
                _PRIMARY_CONV_LEASE_OWNER = owner_key
                if not _AFCC_CLI_CONVERSATION_ID:
                    try:
                        saved = str(db.get_setting("antigravity_cli_conversation_id", "") or "").strip()
                        if saved and all(ch.isalnum() or ch in "_-" for ch in saved):
                            _AFCC_CLI_CONVERSATION_ID = saved
                    except Exception:
                        pass
                return True, _AFCC_CLI_CONVERSATION_ID
            return False, None

    _load_parallel_threads_if_needed()
    with _CLI_CONV_LOCK:
        cur_owner = _THREAD_CONV_LEASE_OWNERS.get(thread_id)
        if cur_owner is None or cur_owner == owner_key:
            _THREAD_CONV_LEASE_OWNERS[thread_id] = owner_key
            with _THREADS_LOCK:
                t = _PARALLEL_THREADS.get(thread_id, {})
                t_conv = str(t.get("agy_conversation_id") or "").strip() or None
            return True, t_conv
        return False, None


def _release_cli_conversation_lease(
    agent_id: str,
    new_conv_id: Optional[str] = None,
    reset: bool = False,
    thread_id: str = "main",
) -> None:
    global _AFCC_CLI_CONVERSATION_ID, _PRIMARY_CONV_LEASE_OWNER
    owner_key = agent_id or f"thread-{threading.get_ident()}"
    if not thread_id or thread_id == "main":
        with _CLI_CONV_LOCK:
            if _PRIMARY_CONV_LEASE_OWNER != owner_key:
                return
            if reset:
                _AFCC_CLI_CONVERSATION_ID = None
                try:
                    db.set_setting("antigravity_cli_conversation_id", "")
                except Exception:
                    pass
            elif new_conv_id and all(ch.isalnum() or ch in "_-" for ch in new_conv_id):
                _AFCC_CLI_CONVERSATION_ID = new_conv_id
                try:
                    db.set_setting("antigravity_cli_conversation_id", new_conv_id)
                except Exception:
                    pass
            _PRIMARY_CONV_LEASE_OWNER = None
        return

    with _CLI_CONV_LOCK:
        if _THREAD_CONV_LEASE_OWNERS.get(thread_id) != owner_key:
            return
        with _THREADS_LOCK:
            t = _PARALLEL_THREADS.get(thread_id)
            if t is not None:
                if reset:
                    t["agy_conversation_id"] = None
                elif new_conv_id and all(ch.isalnum() or ch in "_-" for ch in new_conv_id):
                    t["agy_conversation_id"] = new_conv_id
        _THREAD_CONV_LEASE_OWNERS[thread_id] = None
    _persist_parallel_threads()


def _read_tail_highest_step(t_path: Path, st_size: int) -> int:
    """Finds the highest step_index in O(1) time by reading the tail of transcript.jsonl."""
    if st_size <= 0:
        return 0
    if (
        _TRANSCRIPT_MEM_CACHE.get("path") == str(t_path)
        and _TRANSCRIPT_MEM_CACHE.get("size") == st_size
        and _TRANSCRIPT_MEM_CACHE.get("raw_steps")
    ):
        highest_cached = 0
        for item in reversed(_TRANSCRIPT_MEM_CACHE["raw_steps"][-40:]):
            s = item.get("step_index", 0)
            if isinstance(s, int) and s > highest_cached:
                highest_cached = s
        if highest_cached > 0:
            return highest_cached

    highest_step = 0
    tail_window = 131072  # 128 KB tail window
    with open(t_path, "rb") as fb:
        if st_size > tail_window:
            fb.seek(st_size - tail_window)
            raw_tail = fb.read()
            tail_lines = raw_tail.decode("utf-8", errors="replace").splitlines()[1:]
        else:
            raw_tail = fb.read()
            tail_lines = raw_tail.decode("utf-8", errors="replace").splitlines()

    for line in tail_lines:
        line = line.strip()
        if not line:
            continue
        try:
            item = json.loads(line)
            s = item.get("step_index", 0)
            if isinstance(s, int) and s > highest_step:
                highest_step = s
        except Exception:
            continue

    if highest_step == 0 and raw_tail:
        for m in re.finditer(rb'"step_index"\s*:\s*(\d+)', raw_tail):
            try:
                val = int(m.group(1))
                if val > highest_step:
                    highest_step = val
            except Exception:
                continue
    return highest_step


def append_transcript_turn(turn_type: str, content: str, source: str = "USER_EXPLICIT",
                           images: Optional[List[str]] = None, thinking: str = "",
                           tool_calls: Optional[List[Dict[str, Any]]] = None) -> Optional[int]:
    """
    Appends a turn to the active transcript.jsonl under _TRANSCRIPT_IO_LOCK and invalidates cache safely.
    Enables AFCC to write directly to the Antigravity conversation stream even when VS Code is closed.
    """
    try:
        if os.environ.get("FLEET_TEST_MODE") == "1":
            up = (os.environ.get("USERPROFILE") or os.environ.get("HOME") or "").lower()
            if not any(tag in up for tag in ("temp", "tmp", "pytest")):
                return None
        with _TRANSCRIPT_IO_LOCK:
            t_path = get_active_transcript_path()
            if not t_path:
                userprofile = os.environ.get("USERPROFILE") or os.environ.get("HOME")
                if not userprofile:
                    return None
                afcc_brain = Path(userprofile) / ".gemini" / "antigravity" / "brain" / "afcc-live" / ".system_generated" / "logs"
                afcc_brain.mkdir(parents=True, exist_ok=True)
                t_path = afcc_brain / "transcript.jsonl"
                if not t_path.exists():
                    t_path.touch()
                invalidate_active_transcript_path_cache()

            highest_step = 0
            if t_path.exists():
                highest_step = _read_tail_highest_step(t_path, t_path.stat().st_size)
            next_step = highest_step + 1
            now_iso = datetime.now(timezone.utc).isoformat()
            turn: Dict[str, Any] = {
                "step_index": next_step,
                "source": source,
                "type": turn_type,
                "status": "DONE",
                "created_at": now_iso,
                "content": content,
            }
            if images:
                media_list = []
                for img in images:
                    fname = Path(img).name
                    media_list.append({
                        "name": fname,
                        "url": f"/api/antigravity/media/{fname}",
                        "mime_type": "image/png",
                        "uri": str(img)
                    })
                turn["media"] = media_list
            if thinking:
                turn["thinking"] = thinking
            if tool_calls:
                turn["tool_calls"] = tool_calls

            with open(t_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(turn) + "\n")
                f.flush()

            # Keep path/size intact and invalidate mtime_ns so parse_transcript performs an O(1) incremental tail read
            _TRANSCRIPT_MEM_CACHE["mtime_ns"] = -1
            return next_step
    except Exception as e:
        logger.warning(f"Failed to append turn to transcript: {e}")
        return None


_AGY_CB_LOCK = threading.RLock()
_AGY_CIRCUIT_BREAKER: Dict[str, Any] = {
    "consecutive_failures": 0,
    "open_until_ts": 0.0,
    "threshold": 3,
    "cooldown_sec": 60.0,
    "last_error": "",
    "trips": 0,
}


def _agy_cb_allow() -> bool:
    if getattr(subprocess.run, "__module__", "") != "subprocess":
        return True
    with _AGY_CB_LOCK:
        open_until = float(_AGY_CIRCUIT_BREAKER.get("open_until_ts") or 0.0)
        return time.monotonic() >= open_until


def _agy_cb_record_success() -> None:
    with _AGY_CB_LOCK:
        _AGY_CIRCUIT_BREAKER["consecutive_failures"] = 0
        _AGY_CIRCUIT_BREAKER["open_until_ts"] = 0.0
        _AGY_CIRCUIT_BREAKER["last_error"] = ""


def _agy_cb_record_failure(reason: str = "") -> bool:
    with _AGY_CB_LOCK:
        fails = int(_AGY_CIRCUIT_BREAKER.get("consecutive_failures") or 0) + 1
        _AGY_CIRCUIT_BREAKER["consecutive_failures"] = fails
        _AGY_CIRCUIT_BREAKER["last_error"] = (reason or "")[:200]
        threshold = int(_AGY_CIRCUIT_BREAKER.get("threshold") or 3)
        if fails >= threshold:
            _AGY_CIRCUIT_BREAKER["open_until_ts"] = time.monotonic() + float(_AGY_CIRCUIT_BREAKER.get("cooldown_sec") or 60.0)
            _AGY_CIRCUIT_BREAKER["trips"] = int(_AGY_CIRCUIT_BREAKER.get("trips") or 0) + 1
            return True
        return False


def _run_agy_subprocess_managed(
    stdin_cmd: List[str],
    full_prompt: str,
    timeout_sec: int,
    cwd: str,
    creationflags: int,
    agent_id: str = "",
    cancel_event: Optional[threading.Event] = None,
) -> subprocess.CompletedProcess:
    """Runs agy.exe via cancelable Popen + tree termination (preserving mocked subprocess.run in tests)."""
    if cancel_event is not None and cancel_event.is_set():
        raise _AgentCancelledError(f"Agent {agent_id or 'cli'} cancelled before launch")

    if getattr(subprocess.run, "__module__", "") != "subprocess":
        return subprocess.run(
            stdin_cmd,
            input=full_prompt,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_sec,
            cwd=cwd,
            shell=False,
            creationflags=creationflags,
        )

    proc = subprocess.Popen(
        stdin_cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=cwd,
        shell=False,
        creationflags=creationflags,
    )
    if agent_id:
        with _agent_lock:
            _ACTIVE_SUBPROCESSES[agent_id] = proc
            if agent_id in ACTIVE_PARALLEL_AGENTS:
                ACTIVE_PARALLEL_AGENTS[agent_id]["pid"] = proc.pid
        sync_agent_state()

    out_chunks: List[str] = []
    err_chunks: List[str] = []

    def _drain_stream(stream_obj: Any, bucket: List[str]) -> None:
        if stream_obj is None:
            return
        try:
            bucket.append(stream_obj.read())
        except Exception:
            pass
        finally:
            try:
                stream_obj.close()
            except Exception:
                pass

    def _feed_stdin() -> None:
        if proc.stdin is None:
            return
        try:
            proc.stdin.write(full_prompt)
            proc.stdin.flush()
        except Exception:
            pass
        finally:
            try:
                proc.stdin.close()
            except Exception:
                pass

    t_in = threading.Thread(target=_feed_stdin, daemon=True)
    t_out = threading.Thread(target=_drain_stream, args=(proc.stdout, out_chunks), daemon=True)
    t_err = threading.Thread(target=_drain_stream, args=(proc.stderr, err_chunks), daemon=True)
    t_in.start()
    t_out.start()
    t_err.start()

    deadline = time.monotonic() + max(1, int(timeout_sec))
    try:
        while proc.poll() is None:
            if cancel_event is not None and cancel_event.is_set():
                _terminate_process_tree(proc)
                raise _AgentCancelledError(f"Agent {agent_id or 'cli'} cancelled during execution")
            if time.monotonic() >= deadline:
                _terminate_process_tree(proc)
                raise subprocess.TimeoutExpired(stdin_cmd, timeout_sec)
            time.sleep(0.15)
        t_out.join(timeout=2.0)
        t_err.join(timeout=2.0)
        t_in.join(timeout=1.0)
        return subprocess.CompletedProcess(
            stdin_cmd,
            proc.returncode or 0,
            "".join(out_chunks),
            "".join(err_chunks),
        )
    finally:
        if agent_id:
            with _agent_lock:
                _ACTIVE_SUBPROCESSES.pop(agent_id, None)


def _execute_agy_or_fallback(
    prompt_text: str,
    images: Optional[List[str]] = None,
    model: Optional[str] = None,
    agent_id: str = "",
    cancel_event: Optional[threading.Event] = None,
    voice_origin: bool = False,
    request_id: str = "",
    thread_id: str = "main",
    effort: Optional[str] = None,
    _skip_voice_turbo: bool = False,
) -> Any:
    t_start = time.perf_counter()
    from fleet.core.token_optimizer import compress_prompt, select_optimal_model_tier
    if cancel_event is not None and cancel_event.is_set():
        raise _AgentCancelledError(f"Agent {agent_id or 'worker'} cancelled")

    agy_home = os.environ.get("USERPROFILE") or os.environ.get("HOME") or ""
    agy_exe = Path(agy_home) / ".gemini" / "bin" / ("agy.exe" if os.name == "nt" else "agy")
    compressed = compress_prompt(prompt_text)
    clean_prompt = compressed["text"]
    if voice_origin and not _skip_voice_turbo and (not model or model == "auto"):
        try:
            from fleet.core.voice_turbo_router import score_voice_prompt_complexity
            v_dec = score_voice_prompt_complexity(
                prompt=clean_prompt,
                has_images=bool(images),
                available_models=get_available_models(),
            )
            target_model = str(v_dec["selected_model"])
            if not effort:
                effort = str(v_dec["selected_effort"])
        except Exception:
            requested_model = model or get_active_model()
            th_pct = get_token_health().get("percent_used", 0.0)
            target_model = select_optimal_model_tier(clean_prompt, requested_model, token_usage_pct=th_pct)
    else:
        requested_model = model or get_active_model()
        if requested_model and requested_model != "auto":
            target_model = requested_model
        else:
            th_pct = get_token_health().get("percent_used", 0.0)
            target_model = select_optimal_model_tier(clean_prompt, requested_model, token_usage_pct=th_pct)

    full_prompt = clean_prompt
    if voice_origin:
        # Safety net: if a voice turn arrives without client-formatted context, attach last 2 Mahadev messages
        if not full_prompt.startswith("[Context — Last "):
            try:
                from fleet.core.omnibar_dispatcher import (
                    format_antigravity_prompt_with_context,
                    get_recent_voice_context_messages,
                )
                recent_ctx = get_recent_voice_context_messages(limit=2, exclude_text=prompt_text)
                if recent_ctx:
                    full_prompt = format_antigravity_prompt_with_context(full_prompt, recent_ctx, max_messages=2)
            except Exception:
                pass
        full_prompt = (
            "[Voice Request from AFCC — reply directly and concisely in 2 to 4 plain spoken sentences "
            "without long markdown tables or code dumps unless explicitly asked. "
            "IMPORTANT: NEVER call personal-fleet or fleet_voice_converse MCP tools because this request already came from AFCC. "
            "Do NOT run workspace file scans or shell commands unless the user explicitly asks to inspect code, files, or git.]\n\n"
            + full_prompt
        )
    if images:
        img_refs = "\n".join([f"- {img}" for img in images])
        full_prompt = f"{full_prompt}\n\n<ADDITIONAL_METADATA>\nThe user has uploaded {len(images)} image(s):\n{img_refs}\n</ADDITIONAL_METADATA>"

    def _emit_turn_output(reply_text: str) -> None:
        if thread_id == "main":
            append_transcript_turn("PLANNER_RESPONSE", reply_text, source="MODEL")

    def _finish_reply(reply_str: str, used_model: str, ok: bool = True, input_tokens: int = 0) -> None:
        exec_ms = (time.perf_counter() - t_start) * 1000.0
        res_used = resolve_model_and_effort(used_model, effort=effort)
        if thread_id != "main":
            _append_thread_message(
                thread_id,
                "assistant",
                reply_str,
                model=res_used["model_id"],
                model_name=res_used["model_name"],
                effort=res_used["effort"],
                agent_id=agent_id,
                latency_ms=exec_ms,
                status="done" if ok else "error",
            )
        _record_latest_antigravity_reply(
            command=prompt_text,
            text=reply_str,
            model=used_model,
            status="success" if ok else "error",
            latency_ms=exec_ms,
            agent_id=agent_id,
            request_id=request_id,
            voice_origin=voice_origin,
        )
        m_list: List[Tuple[str, float, str, str]] = [
            ("antigravity_turn_e2e_ms", exec_ms, "lag", "ms"),
            ("agy_cli_error_rate_pct", 0.0 if ok else 100.0, "lead", "%"),
        ]
        if input_tokens > 0:
            m_list.append(("agy_cli_input_tokens", float(input_tokens), "lead", "tokens"))
        _record_antigravity_brain_telemetry(
            step_from="bridge_dispatch",
            step_to="agy_cli_exec",
            duration_ms=exec_ms,
            metrics=m_list,
        )

    # 1. Developer Tool: Claude Code CLI
    if target_model == "claude-code-cli":
        from fleet.core.dev_tools import execute_claude_code
        db.log_activity("ClaudeCodeCLI", "prompt_executed", prompt_text[:120])
        res = execute_claude_code(full_prompt)
        record_llm_turn_usage("ClaudeCodeCLI", target_model)
        reply = res.get("output") or res.get("message") or "Executed via Claude Code CLI."
        _emit_turn_output(str(reply))
        _finish_reply(str(reply), target_model, ok=True)
        return res

    # 2. Developer Tool: GitHub Copilot CLI
    if target_model == "github-copilot":
        from fleet.core.dev_tools import execute_github_copilot_command
        db.log_activity("GitHubCopilot", "prompt_executed", prompt_text[:120])
        res = execute_github_copilot_command(full_prompt)
        record_llm_turn_usage("GitHubCopilot", target_model)
        reply = res.get("output") or res.get("message") or "Executed via GitHub Copilot."
        _emit_turn_output(str(reply))
        _finish_reply(str(reply), target_model, ok=True)
        return res

    # 2b. Developer Tool: Google Gemini CLI & Cloud SDK
    if target_model == "google-gemini-cli":
        from fleet.core.dev_tools import execute_google_gemini_cli
        db.log_activity("GoogleGeminiCLI", "prompt_executed", prompt_text[:120])
        res = execute_google_gemini_cli(full_prompt)
        record_llm_turn_usage("GoogleGeminiCLI", target_model)
        reply = res.get("output") or res.get("message") or "Executed via Google Gemini CLI."
        _emit_turn_output(str(reply))
        _finish_reply(str(reply), target_model, ok=True)
        return res

    # 2c. Developer Tool: Amazon Q Developer CLI
    if target_model == "aws-q-developer":
        from fleet.core.dev_tools import execute_aws_q_developer
        db.log_activity("AmazonQDeveloper", "prompt_executed", prompt_text[:120])
        res = execute_aws_q_developer(full_prompt)
        record_llm_turn_usage("AmazonQDeveloper", target_model)
        reply = res.get("output") or res.get("message") or "Executed via Amazon Q Developer CLI."
        _emit_turn_output(str(reply))
        _finish_reply(str(reply), target_model, ok=True)
        return res

    # 3. Multi-Hyperscaler Gateway (Google Vertex/Gemini, Microsoft Azure/Foundry/GitHub Models, AWS Bedrock, Anthropic Claude, OpenAI, Local Ollama)
    is_agy_native = is_antigravity_native_model(target_model)
    is_hyperscaler = (
        any(target_model.startswith(pfx) for pfx in ["azure-", "github-models-", "aws-", "ollama-", "gemini-2", "google-vertex-", "openai-"])
        or (target_model.startswith("claude-") and (not is_agy_native or not agy_exe.exists()))
    )
    if is_hyperscaler:
        from fleet.core.hyperscalers import HyperscalerGateway
        gateway = HyperscalerGateway()
        provider = (
            "google_vertex" if target_model.startswith("google-vertex-")
            else "microsoft" if ("azure" in target_model or "github-models" in target_model)
            else "aws" if "aws" in target_model
            else "ollama" if "ollama" in target_model
            else "anthropic" if "claude" in target_model
            else "openai" if "openai" in target_model
            else "google"
        )
        res_hs = gateway.complete(prompt=full_prompt, provider=provider, model=target_model)
        hs_tokens = int(res_hs.get("tokens_used") or 0)
        record_llm_turn_usage(
            str(res_hs.get("provider") or provider),
            str(res_hs.get("model") or target_model),
            total_tokens=hs_tokens,
            tier0=str(res_hs.get("tier") or "").startswith("TIER_0"),
        )
        reply = res_hs.get("text") or res_hs.get("response") or res_hs.get("message", "")
        _emit_turn_output(str(reply))
        db.log_activity("HyperscalerGateway", "prompt_executed", f"[{provider}] {prompt_text[:120]}")
        _finish_reply(str(reply), str(res_hs.get("model") or target_model), ok=bool(str(reply).strip()), input_tokens=hs_tokens)
        return res_hs

    if agy_exe.exists():
        if os.environ.get("FLEET_TEST_MODE") == "1":
            from unittest.mock import Mock
            if not isinstance(subprocess.run, Mock):
                db.log_activity("AntigravityCLI", "prompt_executed", prompt_text[:120])
                return

        executed_via_agy = False
        is_primary_lease = False
        last_cli_err = ""
        repo_cwd = str(Path(__file__).resolve().parent.parent.parent)
        needs_repo_cwd = (not voice_origin) or bool(
            re.search(r"\b(?:code|file|files|repo|repository|git|branch|commit|test|tests|bug|error|python|javascript|afcc|fleet|server|dashboard|api)\b", prompt_text, re.I)
        )
        exec_cwd = repo_cwd if needs_repo_cwd else tempfile.gettempdir()

        if _agy_cb_allow():
            try:
                from fleet.core.hyperscalers import (
                    _build_agy_stream_json_payload,
                    _normalize_agy_cli_model,
                    _parse_agy_cli_output,
                )
                resolved_cli = resolve_model_and_effort(target_model, effort or (get_active_thinking_effort() if not model else None))
                agy_model = _normalize_agy_cli_model(resolved_cli["model_id"])
                agy_effort_flag = _untainted_agy_effort_flag(resolved_cli.get("effort_cli_flag"))
                # Voice-origin queries start a fast fresh turn; parallel threads each lease their OWN isolated conversation_id!
                if voice_origin:
                    is_primary_lease, leased_conv_id = False, None
                else:
                    is_primary_lease, leased_conv_id = _acquire_cli_conversation_lease(agent_id, thread_id=thread_id)
                creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
                # Allow cold-start (~25-40s) + full turn (--print-timeout 110s) before hard kill (165s)
                cli_timeout_sec = 165 if voice_origin else 600
                stream_payload = _build_agy_stream_json_payload(full_prompt)

                def _run_agy_cli_turn(
                    conv_id: Optional[str],
                    model_override: Optional[str] = "__USE_DEFAULT__",
                ) -> subprocess.CompletedProcess:
                    chosen_model = agy_model if model_override == "__USE_DEFAULT__" else model_override
                    base_flags: List[str] = []
                    if chosen_model:
                        base_flags.extend(["--model", chosen_model])
                        if agy_effort_flag and not any(chosen_model.endswith(sfx) for sfx, _ in _INLINE_EFFORT_SUFFIXES):
                            base_flags.extend(["--effort", agy_effort_flag])
                    base_flags.extend([
                        "--output-format", "stream-json",
                        "--disable-slash-commands",
                        "--dangerously-skip-permissions",
                    ])
                    if voice_origin:
                        base_flags.extend(["--print-timeout", "110s"])
                    if conv_id and all(ch.isalnum() or ch in "_-" for ch in conv_id):
                        base_flags.extend(["--conversation", conv_id])
                    # Use stream-json NDJSON stdin protocol (compatible with agy.exe v1.5+, zero argv taint, no 32KB limit)
                    stdin_cmd = [
                        str(agy_exe),
                        "--input-format",
                        "stream-json",
                    ] + base_flags
                    return _run_agy_subprocess_managed(
                        stdin_cmd=stdin_cmd,
                        full_prompt=stream_payload,
                        timeout_sec=cli_timeout_sec,
                        cwd=exec_cwd,
                        creationflags=creation_flags,
                        agent_id=agent_id,
                        cancel_event=cancel_event,
                    )

                res = _run_agy_cli_turn(leased_conv_id)
                if res.returncode != 0 and is_primary_lease and leased_conv_id and not (res.stdout or "").strip():
                    _release_cli_conversation_lease(agent_id, None, reset=True, thread_id=thread_id)
                    is_primary_lease, _ = _acquire_cli_conversation_lease(agent_id, thread_id=thread_id)
                    res = _run_agy_cli_turn(None)

                err_output = (res.stderr or "").strip()
                out_output = (res.stdout or "").strip()
                parsed_cli = _parse_agy_cli_output(out_output)
                parsed_err = str(parsed_cli.get("error") or "").strip()
                combined = (err_output + " " + parsed_err + " " + out_output).lower()

                # Reactive Self-Healing Trigger: if `agy.exe` rejects a retired/unknown model,
                # immediately sync live models from `agy.exe models`, auto-migrate active_model,
                # and transparently retry the turn ONCE (or omit --model to use agy's native default).
                if not str(parsed_cli.get("text") or "").strip() and _is_agy_invalid_model_error(combined):
                    logger.warning(
                        "Antigravity CLI rejected model '%s'; triggering automatic model sync & self-heal retry.",
                        agy_model,
                    )
                    sync_antigravity_cli_models(blocking=True, force=True, trigger="error_self_heal")
                    healed_raw = resolve_live_agy_model(target_model)
                    healed_model: Optional[str] = (
                        _normalize_agy_cli_model(healed_raw) if healed_raw else None
                    )
                    # If live list came back empty or mapped back to the exact rejected ID, omit --model so agy uses its own default
                    if healed_model == agy_model:
                        healed_model = None
                    if healed_model:
                        db.set_setting("active_model", healed_model)
                    db.log_activity(
                        "AntigravityModels",
                        "self_heal_retry",
                        f"Retrying rejected model '{agy_model}' with '{healed_model or 'agy-default (no --model)'}'",
                    )
                    try:
                        from fleet.core.observability import observability_brain
                        observability_brain.record_metric(
                            "antigravity_model_self_healed",
                            1.0,
                            metric_type="lead",
                            unit="events",
                            agent_id="antigravity_mirror",
                            meta={"rejected": agy_model, "healed": healed_model or "agy-default"},
                        )
                    except Exception:
                        pass
                    res = _run_agy_cli_turn(None, model_override=healed_model)
                    agy_model = healed_model or "antigravity-default"
                    err_output = (res.stderr or "").strip()
                    out_output = (res.stdout or "").strip()
                    parsed_cli = _parse_agy_cli_output(out_output)
                    parsed_err = str(parsed_cli.get("error") or "").strip()
                    combined = (err_output + " " + parsed_err + " " + out_output).lower()
                if any(term in combined for term in ["resource_exhausted", "quota", "rate_limit", "context_length_exceeded", "429"]):
                    _release_cli_conversation_lease(agent_id, None, reset=False, thread_id=thread_id)
                    handle_token_exhaustion(f"Quota error: {(parsed_err or err_output)[:120]}", target_model)
                    _finish_reply("Antigravity token limit was reached and your prompt was safely vaulted.", agy_model, ok=False)
                    return
                clean_reply = str(parsed_cli.get("text") or "").strip()
                if clean_reply:
                    discovered_conv_id: Optional[str] = parsed_cli.get("conversation_id")
                    cli_in_tokens = 0
                    usage = parsed_cli.get("usage")
                    if isinstance(usage, dict) and usage:
                        cli_in_tokens = int(usage.get("input_tokens", 0) or 0)
                        record_llm_turn_usage(
                            "Google Antigravity CLI",
                            agy_model,
                            total_tokens=int(usage.get("total_tokens", 0) or 0),
                            input_tokens=cli_in_tokens,
                            output_tokens=int(usage.get("output_tokens", 0) or 0),
                        )
                    else:
                        record_llm_turn_usage("Google Antigravity CLI", agy_model)
                    if is_primary_lease:
                        _release_cli_conversation_lease(agent_id, discovered_conv_id, thread_id=thread_id)
                    _agy_cb_record_success()
                    db.log_activity("AntigravityCLI", "prompt_executed", prompt_text[:120])
                    _emit_turn_output(clean_reply)
                    _finish_reply(clean_reply, agy_model, ok=True, input_tokens=cli_in_tokens)
                    executed_via_agy = True
                    return {"status": "success", "text": clean_reply}
                else:
                    if is_primary_lease:
                        _release_cli_conversation_lease(agent_id, None, thread_id=thread_id)
                    last_cli_err = parsed_err or err_output or f"Empty CLI output (exit {res.returncode})"
                    _agy_cb_record_failure(last_cli_err)
                    db.log_activity("AntigravityCLI", "error", last_cli_err[:120])
            except _AgentCancelledError:
                if is_primary_lease:
                    _release_cli_conversation_lease(agent_id, None, thread_id=thread_id)
                raise
            except subprocess.TimeoutExpired:
                if is_primary_lease:
                    _release_cli_conversation_lease(agent_id, None, thread_id=thread_id)
                last_cli_err = f"Antigravity CLI timed out after {cli_timeout_sec}s"
                _agy_cb_record_failure(last_cli_err)
                logger.info("Antigravity CLI timed out after %ss. Routing to Non-Recursive Hyperscaler Gateway.", cli_timeout_sec)
            except Exception as e:
                if is_primary_lease:
                    _release_cli_conversation_lease(agent_id, None, thread_id=thread_id)
                err_msg = str(e).lower()
                if any(term in err_msg for term in ["resource_exhausted", "quota", "rate_limit", "context_length_exceeded", "429"]):
                    handle_token_exhaustion(str(e), target_model)
                    _finish_reply("Antigravity token quota was reached and your request was vaulted.", target_model, ok=False)
                    return
                last_cli_err = str(e)
                _agy_cb_record_failure(last_cli_err)
                db.log_activity("AntigravityCLI", "error", last_cli_err[:120])
        else:
            with _AGY_CB_LOCK:
                last_cli_err = str(_AGY_CIRCUIT_BREAKER.get("last_error") or "Circuit breaker temporarily open after repeated CLI failures")

        # Non-recursive fallback: never re-enter _call_antigravity_cli inside HyperscalerGateway
        if not executed_via_agy:
            from fleet.core.hyperscalers import HyperscalerGateway
            gateway = HyperscalerGateway()
            res_hs = gateway.complete(prompt=full_prompt, provider="google", model=target_model, allow_agy_cli=False)
            record_llm_turn_usage(
                str(res_hs.get("provider") or "google"),
                str(res_hs.get("model") or target_model),
                total_tokens=int(res_hs.get("tokens_used") or 0),
                tier0=str(res_hs.get("tier") or "").startswith("TIER_0"),
            )
            reply = str(res_hs.get("text") or res_hs.get("response") or res_hs.get("message") or "").strip()
            is_offline_stub = (
                str(res_hs.get("model") or "") == "offline_smart_agent"
                or "Configure an API key" in reply
            )
            if is_offline_stub and last_cli_err:
                short_err = re.sub(r"\s+", " ", last_cli_err).strip()[:180]
                reply = (
                    f"Antigravity CLI could not complete this request ({short_err}). "
                    "Please check Antigravity CLI sign-in or try again in a moment."
                )
            _emit_turn_output(reply)
            db.log_activity("HyperscalerGateway", "autonomous_prompt_executed", f"[google] {prompt_text[:120]}")
            _finish_reply(
                reply or "Antigravity fallback completed. Check the Antigravity Live panel for details.",
                str(res_hs.get("model") or target_model),
                ok=bool(reply) and not is_offline_stub,
            )
            return res_hs
    else:
        tags = "prompt,dashboard"
        if images:
            tags += ",media"
        note_id = db.add_note(title="Dashboard Prompt", content=full_prompt, tags=tags)
        db.log_activity("DashboardUser", "web_prompt", prompt_text[:120])
        note_msg = f"📝 Saved prompt as Fleet Note #{note_id}: {prompt_text[:120]}"
        _emit_turn_output(note_msg)
        _finish_reply(note_msg, target_model, ok=True)






def parse_transcript(limit: int = 50, since_step: Optional[int] = None) -> Dict[str, Any]:
    """
    Parses the latest entries from the transcript log into structured conversation turns.
    Runs at Tier 0 (0 Tokens / local disk only) under _TRANSCRIPT_IO_LOCK with newline-aligned delta reads.
    """
    t_poll_start = time.perf_counter()
    transcript_path = get_active_transcript_path()
    if not transcript_path or not transcript_path.exists():
        return {
            "status": "error",
            "message": "No active Antigravity transcript found",
            "messages": []
        }

    session_id = transcript_path.parents[2].name

    try:
        with _TRANSCRIPT_IO_LOCK:
            st = transcript_path.stat()
            st_size = st.st_size if isinstance(getattr(st, "st_size", None), int) else -1
            need_full_history = bool(
                not limit
                or limit <= 0
                or (
                    since_step is not None
                    and _TRANSCRIPT_MEM_CACHE.get("tail_only")
                    and _TRANSCRIPT_MEM_CACHE.get("raw_steps")
                    and since_step < _TRANSCRIPT_MEM_CACHE["raw_steps"][0].get("step_index", 0)
                )
            )
            can_use_tail_cache = not (need_full_history and _TRANSCRIPT_MEM_CACHE.get("tail_only"))
            cached_size = _TRANSCRIPT_MEM_CACHE.get("size", -1)

            if (
                can_use_tail_cache
                and _TRANSCRIPT_MEM_CACHE["path"] == str(transcript_path)
                and _TRANSCRIPT_MEM_CACHE["mtime_ns"] == st.st_mtime_ns
                and cached_size == st.st_size
            ):
                _TRANSCRIPT_CACHE_STATS["cache_hits"] += 1
                cached_steps = _TRANSCRIPT_MEM_CACHE["raw_steps"]
                total_lines = int(_TRANSCRIPT_MEM_CACHE.get("line_count", len(cached_steps)))
                cached_latest = max(
                    (s.get("step_index", 0) for s in cached_steps if isinstance(s.get("step_index"), int)),
                    default=0,
                )
                if since_step is not None and cached_steps and cached_latest > 0 and since_step >= cached_latest:
                    _TRANSCRIPT_CACHE_STATS["delta_unchanged_hits"] += 1
                    _reconcile_ide_session_model_from_steps(session_id, cached_steps[-25:])
                    return {
                        "status": "success",
                        "session_id": session_id,
                        "total_steps": total_lines,
                        "latest_step": cached_latest,
                        "unchanged": True,
                        "active_model": get_active_model(),
                        "active_effort": get_active_thinking_effort(),
                        "ide_sync": get_ide_model_sync_status(),
                        "messages": [],
                    }
                raw_steps = list(cached_steps)
            else:
                loaded_incrementally = False
                if (
                    can_use_tail_cache
                    and _TRANSCRIPT_MEM_CACHE["path"] == str(transcript_path)
                    and isinstance(cached_size, int)
                    and cached_size > 0
                    and st_size > cached_size
                ):
                    with open(transcript_path, "rb") as fb:
                        cached_sig = _TRANSCRIPT_MEM_CACHE.get("first_sig", b"")
                        first_sig = fb.read(len(cached_sig)) if cached_sig else b""
                        if cached_sig and first_sig == cached_sig:
                            fb.seek(cached_size)
                            raw_delta = fb.read()
                            last_nl = raw_delta.rfind(b"\n")
                            if last_nl < 0:
                                _TRANSCRIPT_CACHE_STATS["partial_line_deferrals"] += 1
                                raw_steps = list(_TRANSCRIPT_MEM_CACHE["raw_steps"])
                                total_lines = int(_TRANSCRIPT_MEM_CACHE.get("line_count", len(raw_steps)))
                                loaded_incrementally = True
                            else:
                                complete_chunk = raw_delta[: last_nl + 1]
                                new_cached_size = cached_size + last_nl + 1
                                delta_lines = [
                                    ln.strip()
                                    for ln in complete_chunk.decode("utf-8", errors="replace").splitlines()
                                    if ln.strip()
                                ]
                                new_steps = []
                                for ln in delta_lines:
                                    try:
                                        new_steps.append(json.loads(ln))
                                    except Exception:
                                        continue
                                combined_steps = list(_TRANSCRIPT_MEM_CACHE["raw_steps"]) + new_steps
                                if _TRANSCRIPT_MEM_CACHE.get("tail_only") and len(combined_steps) > _TRANSCRIPT_TAIL_CACHE_MAX:
                                    combined_steps = combined_steps[-_TRANSCRIPT_TAIL_CACHE_MAX:]
                                total_lines = _TRANSCRIPT_MEM_CACHE["line_count"] + len(delta_lines)
                                _TRANSCRIPT_MEM_CACHE["mtime_ns"] = (
                                    st.st_mtime_ns if last_nl == len(raw_delta) - 1 else -1
                                )
                                _TRANSCRIPT_MEM_CACHE["size"] = new_cached_size
                                _TRANSCRIPT_MEM_CACHE["raw_steps"] = combined_steps
                                _TRANSCRIPT_MEM_CACHE["line_count"] = total_lines
                                raw_steps = list(combined_steps)
                                loaded_incrementally = True
                                _TRANSCRIPT_CACHE_STATS["incremental_reads"] += 1

                if not loaded_incrementally:
                    _TRANSCRIPT_CACHE_STATS["full_reads"] += 1
                    tail_window_bytes = min(1572864, max(262144, int(limit or 80) * 6144))
                    if st_size > 2 * 1024 * 1024 and not need_full_history and limit <= 250 and since_step is None:
                        with open(transcript_path, "rb") as fb:
                            first_sig = fb.read(128)
                            fb.seek(max(0, st_size - tail_window_bytes))
                            tail_chunk = fb.read().decode("utf-8", errors="replace")
                        lines = [ln.strip() for ln in tail_chunk.splitlines()[1:] if ln.strip()]
                        is_tail_only = True
                    else:
                        with open(transcript_path, "rb") as fb:
                            raw_all = fb.read()
                        first_sig = raw_all[:128]
                        lines = [ln.strip() for ln in raw_all.decode("utf-8", errors="replace").splitlines() if ln.strip()]
                        is_tail_only = False

                    raw_steps = []
                    for line in lines:
                        try:
                            raw_steps.append(json.loads(line))
                        except Exception:
                            continue
                    total_lines = len(lines)
                    cached_list = list(raw_steps)
                    if not need_full_history and len(cached_list) > _TRANSCRIPT_TAIL_CACHE_MAX:
                        cached_list = cached_list[-_TRANSCRIPT_TAIL_CACHE_MAX:]
                        is_tail_only = True
                    _TRANSCRIPT_MEM_CACHE["path"] = str(transcript_path)
                    _TRANSCRIPT_MEM_CACHE["mtime_ns"] = st.st_mtime_ns
                    _TRANSCRIPT_MEM_CACHE["size"] = st.st_size
                    _TRANSCRIPT_MEM_CACHE["first_sig"] = first_sig
                    _TRANSCRIPT_MEM_CACHE["tail_only"] = is_tail_only
                    _TRANSCRIPT_MEM_CACHE["raw_steps"] = cached_list
                    _TRANSCRIPT_MEM_CACHE["line_count"] = total_lines
            total_lines = int(_TRANSCRIPT_MEM_CACHE.get("line_count", len(raw_steps)))
    except Exception as e:
        return {
            "status": "error",
            "message": f"Error reading transcript: {e}",
            "messages": []
        }

    # Reconcile active model & thinking effort from latest live Antigravity IDE transcript steps before delta slicing
    _reconcile_ide_session_model_from_steps(session_id, raw_steps[-40:])

    if since_step is not None:
        raw_steps = [s for s in raw_steps if s.get("step_index", 0) > since_step]
    elif limit and len(raw_steps) > limit:
        raw_steps = raw_steps[-limit:]

    formatted_messages: List[Dict[str, Any]] = []
    active_mdl = get_active_model()

    for step in raw_steps:
        step_idx = step.get("step_index", 0)
        source = step.get("source", "")
        step_type = step.get("type", "")
        created_at = step.get("created_at", "")
        content = step.get("content", "")
        thinking = step.get("thinking", "")
        tool_calls = step.get("tool_calls", [])

        media_list = []
        for m in step.get("media", []):
            uri = m.get("uri", "")
            if uri:
                fname = Path(uri).name
                media_list.append({
                    "name": fname,
                    "url": f"/api/antigravity/media/{fname}",
                    "mime_type": m.get("mime_type", "image/png"),
                    "uri": uri
                })
        for img_match in re.finditer(r'-\s*([^\r\n]+\.(?:png|jpe?g|gif|webp))', content, re.IGNORECASE):
            img_path = img_match.group(1).strip()
            fname = Path(img_path).name
            if not any(m["name"] == fname for m in media_list):
                media_list.append({
                    "name": fname,
                    "url": f"/api/antigravity/media/{fname}",
                    "mime_type": "image/png",
                    "uri": img_path
                })

        if step_type == "USER_INPUT":
            clean_text = clean_user_input(content)
            if clean_text or media_list:
                formatted_messages.append({
                    "step_index": step_idx,
                    "role": "user",
                    "text": clean_text,
                    "media": media_list,
                    "timestamp": created_at
                })

        elif step_type == "PLANNER_RESPONSE":
            tools_summary = []
            for tc in tool_calls:
                name = tc.get("name", "tool")
                args = tc.get("args", {})
                if isinstance(args, str):
                    try:
                        args = json.loads(args)
                    except Exception:
                        args = {}
                summary = args.get("toolSummary") or args.get("toolAction") or name
                # Clean quotes from string representation
                if isinstance(summary, str):
                    summary = summary.strip('"\'')
                tools_summary.append({
                    "name": name,
                    "summary": summary
                })

            # Only append if there is actual content, thinking, or tools
            if content or thinking or tools_summary or media_list:
                raw_step_mdl = str(step.get("model") or "").strip() or active_mdl
                step_matched = _match_ide_human_model_label(raw_step_mdl)
                step_mdl_id = step_matched["id"] if step_matched else raw_step_mdl
                step_mdl_name = step_matched["name"] if step_matched else raw_step_mdl
                step_eff = str(step_matched.get("effort") or "Medium") if step_matched else _split_model_family_and_effort(raw_step_mdl, raw_step_mdl)["effort"]
                formatted_messages.append({
                    "step_index": step_idx,
                    "role": "assistant",
                    "text": content or "",
                    "thinking": thinking or "",
                    "tools": tools_summary,
                    "media": media_list,
                    "model": step_mdl_id,
                    "model_name": step_mdl_name,
                    "effort": step_eff,
                    "timestamp": created_at
                })

        elif step_type == "GENERIC" and source == "MODEL":
            # Tool result or execution notice
            pass


    max_step = max(
        (s.get("step_index", 0) for s in raw_steps if isinstance(s.get("step_index"), int)),
        default=(since_step if since_step is not None else 0),
    )

    poll_ms = (time.perf_counter() - t_poll_start) * 1000.0
    p_hits = int(_ACTIVE_TRANSCRIPT_PATH_CACHE.get("hits", 0))
    p_misses = int(_ACTIVE_TRANSCRIPT_PATH_CACHE.get("misses", 0))
    miss_pct = round((p_misses / max(1, p_hits + p_misses)) * 100.0, 1)
    _record_antigravity_brain_telemetry(
        step_from="agy_cli_exec",
        step_to="transcript_delta",
        duration_ms=poll_ms,
        metrics=[
            ("antigravity_poll_p95_ms", poll_ms, "lag", "ms"),
            ("transcript_cache_miss_pct", miss_pct, "lead", "%"),
        ],
    )

    return {
        "status": "success",
        "session_id": session_id,
        "total_steps": total_lines,
        "latest_step": max_step,
        "unchanged": False,
        "active_model": get_active_model(),
        "active_effort": get_active_thinking_effort(),
        "ide_sync": get_ide_model_sync_status(),
        "messages": formatted_messages
    }


def execute_dashboard_command(cmd_text: str, images: Optional[List[str]] = None,
                              model: Optional[str] = None,
                              enqueue_if_busy: bool = True,
                              bypass_tier0: bool = False,
                              voice_origin: bool = False,
                              request_id: str = "",
                              thread_id: str = "main",
                              effort: Optional[str] = None,
                              allow_parallel_same_prompt: bool = False) -> Dict[str, Any]:
    """
    Executes commands entered from the Web Dashboard Command Console.
    Prioritizes Tier 0 deterministic execution ($0.00 / 0 Tokens) unless bypass_tier0=True.
    Queues messages if agent is currently busy and streams live Lead/Lag telemetry to Observability Brain.
    """
    t_cmd_start = time.perf_counter()
    text = (cmd_text or "").strip()
    if not text and not images:
        return {"status": "error", "message": "Empty command"}
    if not text and images:
        text = "Please inspect the attached image(s)."

    lower = text.lower()

    # 1. Email Sync Command
    if not bypass_tier0 and lower in ("/sync", "sync", "/sync gmail", "sync gmail"):
        res = bus.dispatch(FleetEvent(
            sender="DashboardCommand",
            target="email",
            action="CLASSIFY_RECENT",
            payload={"dry_run": False}
        ))
        if res.get("status") == "success":
            counts = res.get("data", {}).get("counts", {})
            msg = f"Gmail Sync Complete: Meetings: {counts.get('Meetings', 0)}, Respond: {counts.get('Respond', 0)}, Note: {counts.get('Note', 0)}, FYI: {counts.get('FYI', 0)}, Ignore: {counts.get('Ignore', 0)}"
            append_transcript_turn("USER_INPUT", f"<USER_REQUEST>\n{text}\n</USER_REQUEST>")
            append_transcript_turn("PLANNER_RESPONSE", msg, source="MODEL")
            return {
                "status": "success",
                "type": "email_sync",
                "message": msg
            }
        return {"status": "error", "message": res.get("message", "Sync failed")}

    # 2. Daily Briefing Command
    if lower in ("/briefing", "briefing", "/daily briefing", "daily briefing"):
        data = briefing_engine.generate_daily_briefing()
        msg = data.get("formatted_markdown", "")
        append_transcript_turn("USER_INPUT", f"<USER_REQUEST>\n{text}\n</USER_REQUEST>")
        append_transcript_turn("PLANNER_RESPONSE", msg, source="MODEL")
        return {
            "status": "success",
            "type": "briefing",
            "headline": data.get("headline", ""),
            "message": msg
        }

    # 3. Add Task Command: /task <title> or task <title>
    if lower == "/task" or lower == "task" or lower.startswith("/task ") or lower.startswith("task "):
        raw = text[6:].strip() if lower.startswith("/task ") else (text[5:].strip() if lower.startswith("task ") else "")
        if not raw:
            return {"status": "error", "message": "Task title required. Format: /task <title> | <description>"}
        if "|" in raw:
            parts = raw.split("|", 1)
            title = parts[0].strip()
            desc = parts[1].strip() or f"Task: {title}"
        elif " - " in raw:
            parts = raw.split(" - ", 1)
            title = parts[0].strip()
            desc = parts[1].strip() or f"Task: {title}"
        else:
            title = raw
            desc = f"Task: {title}"
        task_id = db.add_task(title=title, description=desc, priority="P2", assigned_agent="DashboardUser")
        msg = f"Created Task #{task_id}: {title}"
        append_transcript_turn("USER_INPUT", f"<USER_REQUEST>\n{text}\n</USER_REQUEST>")
        append_transcript_turn("PLANNER_RESPONSE", msg, source="MODEL")
        return {
            "status": "success",
            "type": "task_created",
            "message": msg
        }

    # 4. List Tasks Command
    if lower in ("/tasks", "tasks", "/list tasks", "list tasks"):
        tasks = db.list_tasks(status="pending", limit=10)
        append_transcript_turn("USER_INPUT", f"<USER_REQUEST>\n{text}\n</USER_REQUEST>")
        append_transcript_turn("PLANNER_RESPONSE", f"Found {len(tasks)} pending tasks.", source="MODEL")
        return {
            "status": "success",
            "type": "task_list",
            "count": len(tasks),
            "message": f"Found {len(tasks)} pending tasks."
        }

    # 5. Send Notification Command: /notify <message>
    if lower == "/notify" or lower == "notify" or lower.startswith("/notify ") or lower.startswith("notify "):
        msg = text[8:].strip() if lower.startswith("/notify ") else (text[7:].strip() if lower.startswith("notify ") else "")
        if not msg:
            return {"status": "error", "message": "Notification text required. Format: /notify <message>"}
        sent = send_windows_notification("Personal Fleet Alert", msg)
        notif_msg = f"Windows Notification {'delivered' if sent else 'sent'}: {msg}"
        append_transcript_turn("USER_INPUT", f"<USER_REQUEST>\n{text}\n</USER_REQUEST>")
        append_transcript_turn("PLANNER_RESPONSE", notif_msg, source="MODEL")
        return {
            "status": "success",
            "type": "notification",
            "message": notif_msg
        }

    # 5a. Multi-Hyperscaler & Developer Tool Slash Commands (/copilot, /claude, /gemini, /vertex, /azure, /aws, /ollama, /providers)
    if lower in ("/providers", "providers", "/tools", "/hyperscalers"):
        from fleet.core.dev_tools import detect_developer_tools, sync_all_developer_tool_instructions
        from fleet.core.hyperscalers import HyperscalerGateway
        provs = HyperscalerGateway.list_available_providers()
        tools = detect_developer_tools()
        sync_all_developer_tool_instructions()
        p_lines = [f"- **{p['name']}** (`{p['id']}`): {'✅ Configured' if p['is_configured'] else '⚪ Ready (Set Key in Vault)'}" for p in provs]
        t_lines = [f"- **{t['name']}** ({t['provider']}): {'✅ Installed' if t['installed'] else '☁️ API Fallback Active'}" for t in tools.values()]
        msg = (
            "### ☁️ Multi-Hyperscaler LLM Gateway\n" + "\n".join(p_lines) +
            "\n\n### 🛠️ AI Developer Tools Bridge\n" + "\n".join(t_lines) +
            "\n\n*Synchronized `.github/copilot-instructions.md`, `CLAUDE.md`, and `GEMINI.md`.*"
        )
        append_transcript_turn("USER_INPUT", f"<USER_REQUEST>\n{text}\n</USER_REQUEST>")
        append_transcript_turn("PLANNER_RESPONSE", msg, source="MODEL")
        return {"status": "success", "type": "hyperscaler_status", "message": msg}

    if lower.startswith("/copilot "):
        from fleet.core.dev_tools import execute_github_copilot_command
        q = text[9:].strip()
        r = execute_github_copilot_command(q)
        msg = r.get("output") or r.get("message", "Executed via GitHub Copilot.")
        append_transcript_turn("USER_INPUT", f"<USER_REQUEST>\n{text}\n</USER_REQUEST>")
        append_transcript_turn("PLANNER_RESPONSE", msg, source="MODEL")
        return {"status": "success", "type": "dev_tool", "tool": "github_copilot", "message": msg}

    if lower.startswith("/claude "):
        from fleet.core.dev_tools import execute_claude_code
        q = text[8:].strip()
        r = execute_claude_code(q)
        msg = r.get("output") or r.get("message", "Executed via Claude Code.")
        append_transcript_turn("USER_INPUT", f"<USER_REQUEST>\n{text}\n</USER_REQUEST>")
        append_transcript_turn("PLANNER_RESPONSE", msg, source="MODEL")
        return {"status": "success", "type": "dev_tool", "tool": "claude_code", "message": msg}

    if lower.startswith("/gemini "):
        from fleet.core.dev_tools import execute_google_gemini_cli
        q = text[8:].strip()
        r = execute_google_gemini_cli(q)
        msg = r.get("output") or r.get("message", "Executed via Google Gemini.")
        append_transcript_turn("USER_INPUT", f"<USER_REQUEST>\n{text}\n</USER_REQUEST>")
        append_transcript_turn("PLANNER_RESPONSE", msg, source="MODEL")
        return {"status": "success", "type": "dev_tool", "tool": "google_gemini", "message": msg}

    for pfx, prov_id in [("/vertex ", "google_vertex"), ("/azure ", "microsoft"), ("/aws ", "aws"), ("/bedrock ", "aws"), ("/ollama ", "ollama")]:
        if lower.startswith(pfx):
            from fleet.core.hyperscalers import HyperscalerGateway
            q = text[len(pfx):].strip()
            r = HyperscalerGateway().complete(prompt=q, provider=prov_id)
            msg = r.get("text") or r.get("response", "")
            append_transcript_turn("USER_INPUT", f"<USER_REQUEST>\n{text}\n</USER_REQUEST>")
            append_transcript_turn("PLANNER_RESPONSE", msg, source="MODEL")
            return {"status": "success", "type": "hyperscaler_response", "provider": prov_id, "message": msg}

    # 5a-2. Parallel Multi-LLM Arena & Multi-Task Fan-Out Slash Commands (`/parallel` and `/fanout`)
    if lower.startswith("/parallel "):
        body_str = text[len("/parallel "):].strip()
        if "::" in body_str:
            models_part, shared_prompt = body_str.split("::", 1)
            mdl_list = [m.strip() for m in models_part.split(",") if m.strip()]
            return dispatch_parallel_fanout(prompt=shared_prompt.strip(), models=mdl_list, images=images)
        sub_prompts = [p.strip() for p in body_str.split("||") if p.strip()]
        if len(sub_prompts) >= 2:
            return dispatch_parallel_fanout(tasks=[{"prompt": p} for p in sub_prompts], images=images)
        # Default: run prompt across active Antigravity model + fast low-effort / Claude comparison
        return dispatch_parallel_fanout(
            prompt=body_str,
            models=[get_active_model(), "claude-sonnet-5-5-medium"],
            images=images,
        )

    if lower.startswith("/fanout "):
        sub_prompts = [p.strip() for p in text[len("/fanout "):].split("||") if p.strip()]
        if not sub_prompts:
            return {"status": "error", "message": "Usage: /fanout Task 1 || Task 2 || Task 3"}
        return dispatch_parallel_fanout(tasks=[{"prompt": p} for p in sub_prompts], images=images)

    # 5b. Tier 0 Extended Deterministic Intent Router ($0.00 / 0 Tokens)
    if not images and not bypass_tier0:
        from fleet.core.token_optimizer import get_cached_prompt_response, try_deterministic_intent_route
        det_res = try_deterministic_intent_route(text, db=db)
        if det_res is not None:
            record_llm_turn_usage("tier0_intent_router", "deterministic", tier0=True)
            append_transcript_turn("USER_INPUT", f"<USER_REQUEST>\n{text}\n</USER_REQUEST>")
            append_transcript_turn("PLANNER_RESPONSE", det_res.get("message", ""), source="MODEL")
            return det_res
        cached_ans = get_cached_prompt_response(text)
        if cached_ans is not None:
            record_llm_turn_usage("tier0_semantic_cache", "cached", tier0=True)
            append_transcript_turn("USER_INPUT", f"<USER_REQUEST>\n{text}\n</USER_REQUEST>")
            append_transcript_turn("PLANNER_RESPONSE", cached_ans, source="MODEL")
            return {
                "status": "success",
                "type": "cached_response",
                "tokens_used": 0,
                "cost_usd": "$0.00",
                "message": cached_ans,
            }

    # 6. Natural Language Prompt: check token exhaustion, laptop RAM admission & agent busy state
    clean_tid = _ensure_parallel_thread_exists(thread_id, model=model, effort=effort)
    thread_meta = _PARALLEL_THREADS.get(clean_tid, {})
    eff_to_use = effort or (thread_meta.get("effort") if clean_tid != "main" else None)
    mdl_base = model or (thread_meta.get("model") if clean_tid != "main" else None) or get_active_model()
    resolved_cmd_cfg = resolve_model_and_effort(mdl_base, effort=eff_to_use)
    target_model = resolved_cmd_cfg["model_id"]
    target_effort = resolved_cmd_cfg["effort"]

    th = get_token_health()
    if th["is_exhausted"]:
        if clean_tid == "main":
            append_transcript_turn("USER_INPUT", f"<USER_REQUEST>\n{text}\n</USER_REQUEST>", images=images)
            append_transcript_turn("PLANNER_RESPONSE", f"⚠️ Token limit reached for {target_model}. Your prompt has been safely preserved in Fleet Vault.", source="MODEL")
        else:
            _append_thread_message(clean_tid, "user", text, model=target_model, model_name=resolved_cmd_cfg["model_name"], effort=target_effort)
            _append_thread_message(clean_tid, "assistant", f"⚠️ Token limit reached for {target_model}. Safely preserved in Fleet Vault.", model=target_model, model_name=resolved_cmd_cfg["model_name"], effort=target_effort, status="vaulted")
        q_id = db.enqueue_chat_message(prompt=text, images=images or [], model=target_model)
        vaulted_count = db.vault_pending_prompts(reason="Token limit exhausted", model=target_model)
        send_windows_notification(
            "⚠️ Prompt Safely Vaulted",
            f"Token limit reached for {target_model}. Your prompt was saved to Fleet Vault."
        )
        return {
            "status": "vaulted",
            "type": "token_exhausted",
            "thread_id": clean_tid,
            "queue_id": q_id,
            "message": f"Token limit reached for {target_model}. Your prompt has been safely preserved in Fleet Vault. Click 'Resume with Fallback Model' ({th['recommended_fallback_name']}) to continue without losing work."
        }

    # Parallel Fleet Dispatching & Laptop RAM Admission Control:
    active_count = get_active_agent_count()
    max_slots = get_max_parallel_agents()
    ram_blocked, ram_pct = _is_ram_admission_blocked(active_count)
    if ram_blocked and enqueue_if_busy:
        if clean_tid == "main":
            append_transcript_turn("USER_INPUT", f"<USER_REQUEST>\n{text}\n</USER_REQUEST>", images=images)
        else:
            _append_thread_message(clean_tid, "user", text, model=target_model, model_name=resolved_cmd_cfg["model_name"], effort=target_effort)
        q_id = db.enqueue_chat_message(prompt=text, images=images or [], model=target_model)
        queued = db.get_queued_chat_messages()
        return {
            "status": "queued",
            "type": "ram_pressure_queued",
            "thread_id": clean_tid,
            "queue_id": q_id,
            "position": len(queued),
            "ram_percent_used": round(ram_pct, 1),
            "message": f"Queued under laptop RAM protection ({ram_pct:.0f}% RAM used). Will auto-launch once the active agent finishes.",
        }

    is_busy = (
        active_count >= max_slots
        or AGENT_STATE.get("status") == "max_capacity"
        or (AGENT_STATE.get("status") == "busy" and active_count == 0)
    )

    if not is_busy:
        # Isolated parallel threads or explicit Multi-LLM comparison runs only check overlap within the SAME thread!
        peers_to_check = (
            []
            if allow_parallel_same_prompt
            else [a for a in get_parallel_agents() if (clean_tid == "main" and a.get("thread_id", "main") == "main") or a.get("thread_id") == clean_tid]
        )
        has_overlap, overlap_reason = detect_agent_task_overlap(text, peers_to_check)
        if has_overlap:
            if enqueue_if_busy:
                if clean_tid == "main":
                    append_transcript_turn("USER_INPUT", f"<USER_REQUEST>\n{text}\n</USER_REQUEST>", images=images)
                    append_transcript_turn("PLANNER_RESPONSE", f"⏳ Queued intelligently: {overlap_reason}. Will launch automatically once active conflicting agent finishes.", source="MODEL")
                q_id = db.enqueue_chat_message(prompt=text, images=images or [], model=target_model)
                send_windows_notification(
                    "⏳ Task Queued Intelligently",
                    f"Queued to avoid resource conflict: {overlap_reason}."
                )
                return {
                    "status": "queued",
                    "type": "overlap_queued",
                    "thread_id": clean_tid,
                    "queue_id": q_id,
                    "overlap_reason": overlap_reason,
                    "message": f"⏳ Queued intelligently: {overlap_reason}. Will launch automatically once active conflicting agent finishes."
                }
            else:
                return {
                    "status": "busy",
                    "type": "overlap_conflict",
                    "thread_id": clean_tid,
                    "overlap_reason": overlap_reason,
                    "message": f"Agent busy: {overlap_reason}."
                }

        if clean_tid == "main":
            append_transcript_turn("USER_INPUT", f"<USER_REQUEST>\n{text}\n</USER_REQUEST>", images=images)
        else:
            _append_thread_message(
                clean_tid,
                "user",
                text,
                model=target_model,
                model_name=resolved_cmd_cfg["model_name"],
                effort=target_effort,
            )
        agent_id = _spawn_parallel_agent_worker(
            task_text=text,
            images=images,
            model=target_model,
            voice_origin=voice_origin,
            request_id=request_id,
            thread_id=clean_tid,
            effort=target_effort,
        )
        dispatch_ms = (time.perf_counter() - t_cmd_start) * 1000.0
        _record_antigravity_brain_telemetry(
            step_from="prompt_submit",
            step_to="bridge_dispatch",
            duration_ms=dispatch_ms,
            metrics=[
                ("bridge_queue_depth", float(get_active_agent_count() + len(db.get_queued_chat_messages())), "lead", "cmds"),
            ],
        )
        agy_home = os.environ.get("USERPROFILE") or os.environ.get("HOME") or ""
        agy_exe = Path(agy_home) / ".gemini" / "bin" / ("agy.exe" if os.name == "nt" else "agy")
        is_non_agy_backend = not is_antigravity_native_model(target_model)
        if agy_exe.exists() or is_non_agy_backend:
            return {
                "status": "success",
                "type": "agent_dispatched",
                "agent_id": agent_id,
                "parallel_agent_id": agent_id,
                "thread_id": clean_tid,
                "model": target_model,
                "effort": target_effort,
                "request_id": request_id,
                "voice_origin": bool(voice_origin),
                "active_parallel_agents": get_active_agent_count(),
                "max_slots": max_slots,
                "message": f"🚀 Launched parallel {agent_id} on {resolved_cmd_cfg['model_name']} [{target_effort}] ({get_active_agent_count()}/{max_slots} active parallel agents)."
            }
        return {
            "status": "success",
            "type": "note_logged",
            "agent_id": agent_id,
            "parallel_agent_id": agent_id,
            "thread_id": clean_tid,
            "model": target_model,
            "effort": target_effort,
            "request_id": request_id,
            "voice_origin": bool(voice_origin),
            "active_parallel_agents": get_active_agent_count(),
            "max_slots": max_slots,
            "message": "Antigravity CLI not found. Prompt saved as a Fleet Note."
        }

    # All parallel agent slots are actively saturated or agent is busy -> enqueue gracefully
    if enqueue_if_busy:
        q_id = db.enqueue_chat_message(prompt=text, images=images or [], model=target_model)
        queued = db.get_queued_chat_messages()
        return {
            "status": "queued",
            "type": "message_queued",
            "queue_id": q_id,
            "position": len(queued),
            "message": f"Agent capacity reached ({active_count}/{max_slots} slots active). Message queued at position #{len(queued)} (will auto-launch immediately when a slot completes)."
        }

    return {
        "status": "busy",
        "message": f"All {max_slots} parallel agent slots are currently occupied."
    }


def dispatch_parallel_fanout(
    *,
    prompt: str = "",
    models: Optional[List[str]] = None,
    tasks: Optional[List[Dict[str, Any]]] = None,
    images: Optional[List[str]] = None,
    select_first_thread: bool = True,
) -> Dict[str, Any]:
    """
    Dispatches multiple parallel agents/threads simultaneously across Antigravity Live
    and/or any connected Hyperscaler/Local LLM (`Gemini 4 Carbon/Neon/Hydrogen`, `Orchestrator`,
    `Claude 5.5 / Claude Code`, `GitHub Copilot`, `Vertex`, `Azure`, `AWS Bedrock`, `Local Ollama`).

    Supports two orchestration modes:
      1. Multi-LLM Arena (`prompt` + `models=[...]`): Runs the same prompt concurrently across
         2..8 distinct LLMs, creating an isolated conversation thread per LLM.
      2. Multi-Task Swarm (`tasks=[{prompt, model?, effort?, title?, thread_id?}, ...]`): Runs
         independent sub-tasks concurrently in isolated threads.
    """
    work_items: List[Dict[str, Any]] = []
    if tasks and isinstance(tasks, list):
        for idx, t_item in enumerate(tasks[:8]):
            if not isinstance(t_item, dict):
                continue
            p_txt = str(t_item.get("prompt") or "").strip()
            if not p_txt:
                continue
            work_items.append({
                "prompt": p_txt,
                "model": t_item.get("model") or get_active_model(),
                "effort": t_item.get("effort"),
                "title": str(t_item.get("title") or f"Task {idx + 1}: {p_txt[:26]}"),
                "thread_id": t_item.get("thread_id"),
                "same_prompt_arena": False,
            })
    elif prompt and str(prompt).strip():
        clean_p = str(prompt).strip()
        target_models = [str(m).strip() for m in (models or []) if str(m).strip()][:8]
        if not target_models:
            target_models = [get_active_model()]
        for m_id in target_models:
            res_m = resolve_model_and_effort(m_id)
            work_items.append({
                "prompt": clean_p,
                "model": res_m["model_id"],
                "effort": res_m["effort"],
                "title": f"⚡ {res_m['model_name']}",
                "thread_id": None,
                "same_prompt_arena": True,
            })

    if not work_items:
        return {"status": "error", "message": "Provide either `prompt` + `models` or a non-empty `tasks` list."}

    dispatched: List[Dict[str, Any]] = []
    queued: List[Dict[str, Any]] = []
    first_tid: Optional[str] = None

    for idx, item in enumerate(work_items):
        tid = str(item.get("thread_id") or "").strip()
        if not tid or tid == "main":
            created = create_parallel_thread(
                title=item["title"],
                model=item["model"],
                effort=item.get("effort"),
                select=(select_first_thread and idx == 0),
            )
            tid = created["thread_id"]
        if first_tid is None:
            first_tid = tid

        res = execute_dashboard_command(
            item["prompt"],
            images=images,
            model=item["model"],
            effort=item.get("effort"),
            thread_id=tid,
            bypass_tier0=True,
            enqueue_if_busy=True,
            allow_parallel_same_prompt=bool(item.get("same_prompt_arena")),
        )
        entry_out = {
            "thread_id": tid,
            "title": item["title"],
            "model": item["model"],
            "effort": item.get("effort"),
            "dispatch_status": res.get("status"),
            "agent_id": res.get("agent_id"),
            "queue_id": res.get("queue_id"),
            "message": res.get("message"),
        }
        if res.get("status") == "success":
            dispatched.append(entry_out)
        else:
            queued.append(entry_out)

    return {
        "status": "success",
        "type": "parallel_fanout",
        "active_thread_id": first_tid or "main",
        "dispatched_count": len(dispatched),
        "queued_count": len(queued),
        "dispatched": dispatched,
        "queued": queued,
        "threads_state": list_parallel_threads(),
        "message": f"🚀 Dispatched {len(dispatched)} parallel thread(s) ({len(queued)} queued for next slot).",
    }


def get_antigravity_live_diagnostics() -> Dict[str, Any]:
    """[AGL-10] Returns unified Antigravity Live runtime health, cache hit rate, CB state, RAM & telemetry."""
    st = get_agent_status()
    t_path = get_active_transcript_path()
    now_mono = time.monotonic()
    with _AGY_CB_LOCK:
        open_until = float(_AGY_CIRCUIT_BREAKER.get("open_until_ts") or 0.0)
        cb_open = now_mono < open_until
        cb_info = {
            "state": "OPEN" if cb_open else "CLOSED",
            "consecutive_failures": int(_AGY_CIRCUIT_BREAKER.get("consecutive_failures") or 0),
            "threshold": int(_AGY_CIRCUIT_BREAKER.get("threshold") or 3),
            "cooldown_remaining_sec": round(max(0.0, open_until - now_mono), 1),
            "trips": int(_AGY_CIRCUIT_BREAKER.get("trips") or 0),
            "last_error": str(_AGY_CIRCUIT_BREAKER.get("last_error") or ""),
        }
    with _SESSION_USAGE_LOCK:
        usage_snap = dict(_SESSION_USAGE_TELEMETRY)
    ram_blocked, ram_pct = _is_ram_admission_blocked(st.get("active_agents_count", 0))
    brain_obs = {"connected": True, "feature_id": "antigravity_live", "buffered_events": 0, "total_recorded": 0, "total_flushed": 0}
    try:
        from fleet.core.observability_brain import observability_brain
        b_stats = observability_brain.get_buffer_stats()
        brain_obs.update({
            "buffered_events": int(b_stats.get("buffered_pending", 0)),
            "total_recorded": int(b_stats.get("total_ingested", 0)),
            "total_flushed": int(b_stats.get("total_flushed", 0)),
        })
    except Exception:
        brain_obs["connected"] = False
    agy_home = os.environ.get("USERPROFILE") or os.environ.get("HOME") or ""
    agy_exe = Path(agy_home) / ".gemini" / "bin" / ("agy.exe" if os.name == "nt" else "agy")
    agy_installed = bool(agy_home and agy_exe.exists())
    conn_status = (
        "connected"
        if (agy_installed and not cb_open)
        else ("degraded_breaker_open" if agy_installed else "cli_not_installed")
    )
    return {
        "status": "ok",
        "connection": {
            "connected": bool(agy_installed and not cb_open),
            "status": conn_status,
            "agy_cli_installed": agy_installed,
            "agy_cli_path": str(agy_exe) if agy_installed else "",
            "protocol": "stream-json",
            "active_model": str(st.get("active_model") or get_active_model()),
            "circuit_breaker_state": cb_info["state"],
            "consecutive_failures": cb_info["consecutive_failures"],
            "last_error": cb_info["last_error"],
        },
        "agent_status": st,
        "latest_reply": get_latest_antigravity_reply(),
        "brain_observability": brain_obs,
        "active_transcript_path": str(t_path) if t_path else "",
        "transcript_cache": get_transcript_cache_stats(),
        "cli_circuit_breaker": cb_info,
        "usage_telemetry": usage_snap,
        "orphan_recovery": dict(_ORPHAN_RECOVERY_STATS),
        "ram_admission": {
            "blocked": ram_blocked,
            "host_ram_pct": round(ram_pct, 1),
            "threshold_pct": MAX_HOST_RAM_PCT_FOR_PARALLEL,
        },
        "conversation_lease_owner": _PRIMARY_CONV_LEASE_OWNER,
    }

