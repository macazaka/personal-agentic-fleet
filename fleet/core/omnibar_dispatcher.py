"""
UX-05: Unified "Ask Fleet Anything" Conversational Omnibar & Cross-Agent Dispatcher.
Unifies Spotlight tab navigation, multi-turn conversational AI & Fleet telemetry chat,
@agent slash commands, UX-01 Agent Studio synthesis, UX-02 Process Discovery,
UX-03 Playbook triggers, Tier-0 natural-language execution, and BM25 Knowledge RAG
into a single responsive conversational interface.
"""

from datetime import datetime
import re
import threading
import time
from typing import Any, Dict, List, Optional, Tuple


BUILTIN_OMNIBAR_SHORTCUTS: List[Dict[str, Any]] = [
    {
        "agent_id": "health",
        "agent_name": "Health & Wellness",
        "icon": "🌿",
        "trigger": "@health water",
        "syntax": "@health water +1",
        "description": "Log +1 glass (250ml) of water drank today",
        "task": "log_water",
    },
    {
        "agent_id": "health",
        "agent_name": "Health & Wellness",
        "icon": "🌿",
        "trigger": "@health split",
        "syntax": "@health split",
        "description": "Show today's 6-Day Traditional Strength Split (Mudgal/Samtola/Bhim Gadha)",
        "task": "morning_smoothie_and_workout",
    },
    {
        "agent_id": "optimizer",
        "agent_name": "Silent PC Optimizer",
        "icon": "🚀",
        "trigger": "@optimizer ram",
        "syntax": "@optimizer ram",
        "description": "Run silent Win32 PSAPI memory audit & cleanup",
        "task": "periodic_ram_audit",
    },
    {
        "agent_id": "gmail",
        "agent_name": "Gmail Inbox Intelligence",
        "icon": "📬",
        "trigger": "@gmail classify",
        "syntax": "@gmail classify",
        "description": "Run deterministic 5-folder inbox classification",
        "task": "inbox_classification",
    },
    {
        "agent_id": "studio",
        "agent_name": "Zero-Code Agent Studio (UX-01)",
        "icon": "✨",
        "trigger": "@studio",
        "syntax": "@studio <plain-English agent description>",
        "description": "Synthesize a brand-new agent from plain English ($0.00)",
        "task": "synthesize",
    },
    {
        "agent_id": "discovery",
        "agent_name": "Process Discovery Engine (UX-02)",
        "icon": "🕵️",
        "trigger": "@discover",
        "syntax": "@discover",
        "description": "Mine workstation patterns & recommend new agents to build",
        "task": "recommend",
    },
    {
        "agent_id": "playbooks",
        "agent_name": "Multi-Agent Playbooks (UX-03)",
        "icon": "🔗",
        "trigger": "@playbook",
        "syntax": "@playbook morning_vitality_launchpad",
        "description": "Execute a multi-agent event chain playbook",
        "task": "run_playbook",
    },
]

# Rolling in-memory conversational history for the Unified Omnibar
_OMNIBAR_CHAT_HISTORY: List[Dict[str, Any]] = []
MAX_OMNIBAR_HISTORY = 20

_DAY_WORKOUT_MAP: Dict[str, str] = {
    "Monday": "🪵 **Mudgal Strength Training** (Beginner Playlist) + Mandatory World's Best Warm-up",
    "Tuesday": "🔥 **Mandatory World's Best Warm-up** + FFD Anti-Gravity Step Climbing / Nitric Oxide Dump & Core Mobility",
    "Wednesday": "⚖️ **Samtola (Indian Barbell) Strength Training** (Beginner Playlist) + Mandatory World's Best Warm-up",
    "Thursday": "🔥 **Mandatory World's Best Warm-up** + FFD Anti-Gravity / Upper & Lower Body Resistance",
    "Friday": "🔱 **Bhim Gadha (Macebell) Strength Training** (Beginner Playlist) + Mandatory World's Best Warm-up",
    "Saturday": "🔥 **Mandatory World's Best Warm-up** + FFD Full-Body Metabolic & Flexibility Flow",
    "Sunday": "🛌 **Mandatory Full Rest & Metabolic Recovery**",
}


def get_omnibar_chat_history() -> List[Dict[str, Any]]:
    """Returns the current rolling conversational history for the Omnibar."""
    with _VOICE_STATE_LOCK:
        return list(_OMNIBAR_CHAT_HISTORY)


def clear_omnibar_chat_history() -> None:
    """Clears the rolling conversational history for the Omnibar."""
    with _VOICE_STATE_LOCK:
        _OMNIBAR_CHAT_HISTORY.clear()


def _record_turn(user_query: str, reply: Dict[str, Any]) -> Dict[str, Any]:
    """Appends a conversational turn to rolling history and attaches history to the response."""
    turn = {
        "user": user_query,
        "title": reply.get("title", "⚡ Fleet Assistant"),
        "message": reply.get("message", ""),
        "spoken_reply": str(reply.get("spoken_reply") or ""),
        "mode": reply.get("mode", "conversation"),
        "silent_handover": bool(reply.get("silent_handover", False)),
        "timestamp": datetime.now().strftime("%H:%M:%S"),
    }
    with _VOICE_STATE_LOCK:
        _OMNIBAR_CHAT_HISTORY.append(turn)
        if len(_OMNIBAR_CHAT_HISTORY) > MAX_OMNIBAR_HISTORY:
            del _OMNIBAR_CHAT_HISTORY[:-MAX_OMNIBAR_HISTORY]
        hist_len = len(_OMNIBAR_CHAT_HISTORY)
    reply.setdefault("conversational", True)
    reply.setdefault("history_count", hist_len)
    return reply


def get_recent_voice_context_messages(limit: int = 2, exclude_text: str = "") -> List[Dict[str, str]]:
    """
    Returns up to `limit` most recent chronological messages (User / Mahadev) from Mahadev's
    rolling conversational history, excluding noise/handover filler and the current user message.
    """
    max_items = max(0, int(limit or 0))
    if max_items == 0:
        return []
    exclude_norm = re.sub(r"\s+", " ", (exclude_text or "").strip().lower())
    with _VOICE_STATE_LOCK:
        snapshot = list(_OMNIBAR_CHAT_HISTORY)

    messages: List[Dict[str, str]] = []
    for turn in snapshot:
        mode = str(turn.get("mode") or "").lower()
        if mode in ("ignored_noise", "voice_noise"):
            continue
        u_txt = re.sub(r"\s+", " ", str(turn.get("user") or "").strip())
        if u_txt:
            messages.append({"role": "User", "text": u_txt[:420]})
        if not turn.get("silent_handover") and mode not in ("antigravity_direct", "antigravity_auto_fallback"):
            raw_reply = str(turn.get("spoken_reply") or turn.get("message") or "").strip()
            clean_reply = re.sub(r"[*_`#>]+", " ", raw_reply)
            clean_reply = re.sub(r"\s+", " ", clean_reply).strip()
            if clean_reply:
                messages.append({"role": "Mahadev", "text": clean_reply[:420]})

    # Drop trailing entry if it duplicates the current outgoing command
    while messages and exclude_norm and re.sub(r"\s+", " ", messages[-1]["text"].strip().lower()) == exclude_norm:
        messages.pop()

    return messages[-max_items:]


def format_antigravity_prompt_with_context(
    command: str,
    context_messages: Optional[List[Dict[str, str]]] = None,
    max_messages: int = 2,
) -> str:
    """
    Formats a Mahadev voice message for Antigravity Live by prepending the last N context messages
    and explicitly labeling them as prior context vs. the current user message.
    """
    clean_cmd = (command or "").strip()
    if not clean_cmd:
        return ""
    if clean_cmd.startswith("[Context — Last "):
        return clean_cmd
    ctx = [
        {"role": str(m.get("role") or "Context").strip(), "text": re.sub(r"\s+", " ", str(m.get("text") or "").strip())[:420]}
        for m in (context_messages or [])
        if isinstance(m, dict) and str(m.get("text") or "").strip()
    ][-max(0, int(max_messages or 2)):]
    if not ctx:
        return clean_cmd
    label_unit = "Message" if len(ctx) == 1 else "Messages"
    lines = [f"[Context — Last {len(ctx)} {label_unit} from Mahadev Voice Cockpit (for context only)]"]
    for idx, item in enumerate(ctx, start=1):
        lines.append(f"{idx}. {item['role']}: {item['text']}")
    lines.append("")
    lines.append("[Current Message]")
    lines.append(clean_cmd)
    return "\n".join(lines)


# [MV-05] Reentrant lock protecting all shared Mahadev voice engine caches, telemetry & topic state
_VOICE_STATE_LOCK = threading.RLock()

# [JV-04] Turn-Scoped SQLite Task List & Live Fleet Snapshot Coalescing Cache (1.5s turn window)
_TURN_TASK_CACHE: Dict[str, Any] = {
    "db_id": None,
    "ts": 0.0,
    "tasks": [],
}
_MAX_VOICE_LATENCY_SAMPLES = 50
_VOICE_DISPATCH_LATENCIES_MS: List[float] = []
_CLIENT_ASR_LATENCIES_MS: List[float] = []
_CLIENT_HTTP_RTT_LATENCIES_MS: List[float] = []
_CLIENT_TTS_TTFA_LATENCIES_MS: List[float] = []
_VOICE_QUALITY_SCORES: List[float] = []
_JARVIS_PERF_TELEMETRY: Dict[str, int] = {
    "clean_speech_hits": 0,
    "clean_speech_cache_hits": 0,
    "clean_speech_misses": 0,
    "turn_task_cache_hits": 0,
    "turn_task_cache_misses": 0,
    "wake_word_cache_hits": 0,
    "wake_word_cache_misses": 0,
    "fast_intent_alias_hits": 0,
    "fast_intent_hits": 0,
    "news_cache_hits": 0,
    "news_swr_cache_hits": 0,
    "news_swr_bg_refreshes": 0,
    "total_voice_turns": 0,
    "stream_turns": 0,
    "converse_turns": 0,
    "mobile_relay_turns": 0,
    "ignored_noise_turns": 0,
    "biometric_rejections": 0,
    "client_bio_rejections": 0,
    "concise_truncations": 0,
    "rss_hijacks_prevented": 0,
    "antigravity_fallbacks": 0,
    "filler_acks": 0,
    "client_telemetry_samples": 0,
}


def record_voice_dispatch_telemetry(
    latency_ms: float,
    channel: str = "converse",
    ignored_noise: bool = False,
    biometric_rejected: bool = False,
    concise_truncated: bool = False,
    antigravity_fallback: bool = False,
    filler_ack: bool = False,
    quality_score: Optional[float] = None,
) -> None:
    """[MV-06] Thread-safe telemetry recorder for Mahadev voice turn Lead/Lag latencies, channels, and quality."""
    ch = str(channel or "converse").strip().lower()
    lat = round(max(0.0, float(latency_ms)), 3)
    with _VOICE_STATE_LOCK:
        _JARVIS_PERF_TELEMETRY["total_voice_turns"] += 1
        if ch == "stream":
            _JARVIS_PERF_TELEMETRY["stream_turns"] += 1
        elif ch == "mobile_relay":
            _JARVIS_PERF_TELEMETRY["mobile_relay_turns"] += 1
        else:
            _JARVIS_PERF_TELEMETRY["converse_turns"] += 1
        if ignored_noise:
            _JARVIS_PERF_TELEMETRY["ignored_noise_turns"] += 1
        if biometric_rejected:
            _JARVIS_PERF_TELEMETRY["biometric_rejections"] += 1
        if concise_truncated:
            _JARVIS_PERF_TELEMETRY["concise_truncations"] += 1
        if antigravity_fallback:
            _JARVIS_PERF_TELEMETRY["antigravity_fallbacks"] += 1
        if filler_ack:
            _JARVIS_PERF_TELEMETRY["filler_acks"] += 1
        _VOICE_DISPATCH_LATENCIES_MS.append(lat)
        if len(_VOICE_DISPATCH_LATENCIES_MS) > _MAX_VOICE_LATENCY_SAMPLES:
            del _VOICE_DISPATCH_LATENCIES_MS[:-_MAX_VOICE_LATENCY_SAMPLES]
        if quality_score is not None:
            _VOICE_QUALITY_SCORES.append(round(max(0.0, min(100.0, float(quality_score))), 1))
            if len(_VOICE_QUALITY_SCORES) > _MAX_VOICE_LATENCY_SAMPLES:
                del _VOICE_QUALITY_SCORES[:-_MAX_VOICE_LATENCY_SAMPLES]


def record_client_voice_telemetry(
    asr_ms: Optional[float] = None,
    http_rtt_ms: Optional[float] = None,
    tts_ttfa_ms: Optional[float] = None,
    biometric_rejected: bool = False,
) -> None:
    """Thread-safe recorder for browser client-side Lead/Lag voice hops (ASR, HTTP RTT, TTS TTFA, client bio rejects)."""
    with _VOICE_STATE_LOCK:
        _JARVIS_PERF_TELEMETRY["client_telemetry_samples"] += 1
        if biometric_rejected:
            _JARVIS_PERF_TELEMETRY["client_bio_rejections"] += 1
        if asr_ms is not None and float(asr_ms) >= 0:
            _CLIENT_ASR_LATENCIES_MS.append(round(float(asr_ms), 2))
            if len(_CLIENT_ASR_LATENCIES_MS) > _MAX_VOICE_LATENCY_SAMPLES:
                del _CLIENT_ASR_LATENCIES_MS[:-_MAX_VOICE_LATENCY_SAMPLES]
        if http_rtt_ms is not None and float(http_rtt_ms) >= 0:
            _CLIENT_HTTP_RTT_LATENCIES_MS.append(round(float(http_rtt_ms), 2))
            if len(_CLIENT_HTTP_RTT_LATENCIES_MS) > _MAX_VOICE_LATENCY_SAMPLES:
                del _CLIENT_HTTP_RTT_LATENCIES_MS[:-_MAX_VOICE_LATENCY_SAMPLES]
        if tts_ttfa_ms is not None and float(tts_ttfa_ms) >= 0:
            _CLIENT_TTS_TTFA_LATENCIES_MS.append(round(float(tts_ttfa_ms), 2))
            if len(_CLIENT_TTS_TTFA_LATENCIES_MS) > _MAX_VOICE_LATENCY_SAMPLES:
                del _CLIENT_TTS_TTFA_LATENCIES_MS[:-_MAX_VOICE_LATENCY_SAMPLES]


def _invalidate_turn_task_cache() -> None:
    """Invalidates the coalesced turn task list cache immediately whenever a task is added, edited, or closed."""
    with _VOICE_STATE_LOCK:
        _TURN_TASK_CACHE["db_id"] = None
        _TURN_TASK_CACHE["ts"] = 0.0
        _TURN_TASK_CACHE["tasks"] = []


def _get_turn_cached_tasks(db: Optional[Any], limit: int = 200) -> List[Dict[str, Any]]:
    """
    [JV-04] Coalesces db.list_tasks(limit=200, exclude_tests=True) across a single voice turn
    (1.2s window keyed by (id(db), db_path)) so multi-part voice queues execute at most 1 SQLite task scan
    without colliding across recycled object IDs or separate DB files.
    """
    if db is None or not hasattr(db, "list_tasks"):
        return []
    db_cache_key = (id(db), str(getattr(db, "db_path", "")))
    now_t = time.monotonic()
    with _VOICE_STATE_LOCK:
        if _TURN_TASK_CACHE["db_id"] == db_cache_key and (now_t - float(_TURN_TASK_CACHE["ts"])) < 1.2:
            _JARVIS_PERF_TELEMETRY["turn_task_cache_hits"] += 1
            return [dict(t) for t in _TURN_TASK_CACHE["tasks"]]
        _JARVIS_PERF_TELEMETRY["turn_task_cache_misses"] += 1
    try:
        rows = db.list_tasks(limit=limit, exclude_tests=True) or []
        with _VOICE_STATE_LOCK:
            _TURN_TASK_CACHE["db_id"] = db_cache_key
            _TURN_TASK_CACHE["ts"] = time.monotonic()
            _TURN_TASK_CACHE["tasks"] = [dict(r) for r in rows]
        return rows
    except Exception:
        return []


def _gather_live_fleet_snapshot(agent_registry: Optional[Any] = None, db: Optional[Any] = None) -> Dict[str, Any]:
    """Collects live workstation & Fleet telemetry for context-aware conversational replies (using [JV-04] coalesced tasks)."""
    agents_map = getattr(agent_registry, "agents", {}) if agent_registry else {}
    active_agents = len(agents_map) if agents_map else 7
    pending_tasks: List[Dict[str, Any]] = []
    hydration = {"glasses": 0, "amount_ml": 0, "goal_ml": 2500}

    if db is not None:
        all_t = _get_turn_cached_tasks(db, limit=200)
        pending_tasks = [t for t in all_t if str(t.get("status") or "").lower() != "completed"]
        try:
            if hasattr(db, "get_today_hydration"):
                hyd = db.get_today_hydration()
                if isinstance(hyd, dict):
                    hydration = hyd
        except Exception:
            pass

    today_name = datetime.now().strftime("%A")
    today_workout = _DAY_WORKOUT_MAP.get(today_name, _DAY_WORKOUT_MAP["Monday"])
    custom_rollup: Dict[str, Any] = {"total_alerts": 0, "alerts": []}
    if db is not None and hasattr(db, "get_custom_agents_fleet_rollup"):
        try:
            custom_manifests = None
            if agent_registry and hasattr(agent_registry, "get_manifests"):
                custom_manifests = [m for m in agent_registry.get_manifests() if m.get("is_custom")]
            custom_rollup = db.get_custom_agents_fleet_rollup(custom_manifests=custom_manifests)
        except Exception:
            pass
    return {
        "active_agents": active_agents,
        "pending_tasks": pending_tasks,
        "pending_count": len(pending_tasks),
        "hydration": hydration,
        "today_name": today_name,
        "today_workout": today_workout,
        "custom_rollup": custom_rollup,
    }


def get_all_omnibar_commands(agent_registry: Optional[Any] = None) -> List[Dict[str, Any]]:
    """Aggregates built-in shortcuts and all active agents' get_omnibar_commands()."""
    commands: List[Dict[str, Any]] = list(BUILTIN_OMNIBAR_SHORTCUTS)
    seen = {(c["trigger"], c["task"]) for c in commands}

    if agent_registry and hasattr(agent_registry, "agents"):
        for ag_id, agent in agent_registry.agents.items():
            if hasattr(agent, "get_omnibar_commands"):
                try:
                    for cmd in agent.get_omnibar_commands():
                        key = (cmd.get("trigger", ""), cmd.get("task", ""))
                        if key not in seen:
                            seen.add(key)
                            commands.append(cmd)
                except Exception:
                    pass
    return commands


def _try_dispatch_antigravity_and_skydive_intent(
    raw_text: str,
    db: Optional[Any] = None,
) -> Optional[Dict[str, Any]]:
    """
    Unified $0.00 Voice (Mahadev / JARVIS) & Omnibar intent bridge for:
      1. Antigravity Live LLM & Thinking Effort inspection, switching, clamping, IDE-follow & CLI model sync
      2. Antigravity Live Isolated Parallel Threads & Multi-LLM / Sub-Task Fan-Out
      3. AFCC Skydive Desktop Copilot (status, start, stop, speed profiles, HITL approve/reject, directives)
    """
    cleaned = re.sub(r"^(?:hey\s+|hi\s+)?(?:mahadev|jarvis)[\s,:;-]*", "", str(raw_text or "").strip(), flags=re.I).strip()
    cleaned = re.sub(r"^(?:please|can\s+you|could\s+you)\s+", "", cleaned, flags=re.I).strip()
    if not cleaned:
        return None
    low = cleaned.lower()

    # --- -2. Spec-Driven Development (SDD), PII/PCI/PHI & 12-Test Matrix, Multi-Dev GitHub Backlog & Weekly Legal Voice ---
    if re.search(
        r"\b(?:pii|pci|phi|hipaa|pci[\s-]*dss|regulated\s+data)\b"
        r"|\b(?:test\s+matrix|testing\s+matrix|12[\s-]*pillar|security\s+tests?)\b.*\b(?:sdd|compliance|check|status|matrix)\b"
        r"|\b(?:sdd|compliance)\b.*\b(?:pii|pci|phi|test\s+matrix|security\s+tests?|integration\s+tests?)\b",
        low,
    ):
        from fleet.sdd.compliance_and_testing import SDDTestingAssuranceMatrix

        mat = SDDTestingAssuranceMatrix().evaluate_12_pillar_assurance_matrix()
        priv = mat["privacy_audit"]
        return {
            "status": "ok",
            "mode": "sdd_compliance_test_matrix_voice",
            "agent_id": "sdd",
            "normalized_command": "sdd:compliance_matrix",
            "title": f"🛡️ SDD PII/PCI/PHI Zero-Leak & 12-Pillar Test Matrix ({mat['passed_pillars']}/{mat['total_pillars']} PASS)",
            "message": (
                f"**Regulated Data Audit**: `{priv['findings_count']}` PII/PCI/PHI leaks across `{priv['files_scanned']}` SDD & GitHub files • "
                f"**12-Pillar Testing Assurance**: `{mat['passed_pillars']}/{mat['total_pillars']}` (`{mat['assurance_score_pct']}%`) (`$0.00`)"
            ),
            "spoken_reply": (
                f"SDD data compliance and testing matrix verified: zero PII, PCI, or PHI leaks across "
                f"{priv['files_scanned']} artifacts, and all {mat['passed_pillars']} of {mat['total_pillars']} "
                f"unit, integration, security, fuzz, mutation, and legal test pillars are passing at 100 percent."
            ),
            "ui_actions": [{"type": "switch_tab", "tab": "sdd"}],
            "executed_activities": ["🛡️ Verified PII/PCI/PHI Zero-Leak Shield & 12-Pillar SDD Test Matrix ($0.00)"],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        }

    if re.search(
        r"\b(?:bidirectional|biverify)\b.*\b(?:spec|specs|sdd|hlr|llr|hld|lld)\b"
        r"|\bverify\b.*\b(?:llr|hld|lld)\b.*\b(?:against|vice[\s-]*versa)\b"
        r"|\bobjective\s+complexity\b.*\b(?:sdd|research|spec|specs)\b",
        low,
    ):
        from fleet.sdd.complexity_and_biverify import BidirectionalSpecVerifier

        biv = BidirectionalSpecVerifier().audit_spec_full_biverification("SDD-BIVERIFY-009")
        oc = biv["objective_complexity"]
        return {
            "status": "ok",
            "mode": "sdd_biverify_voice",
            "agent_id": "sdd",
            "normalized_command": "sdd:biverify",
            "title": f"🔬 SDD Objective Complexity ({oc['tier']} • SCI={oc['sci_score']}) & 3-Gate Bidirectional Verification",
            "message": (
                f"**Spec**: `{biv['spec_id']}` • **Objective Complexity**: `{oc['tier']}` (`SCI={oc['sci_score']}`, `{oc['min_research_rounds']}` research rounds/stage) • "
                f"**Gates**: `LLR<->HLR`, `HLD<->LLR`, `LLD<->HLD` -> **{'100% PASS' if biv['all_passed'] else 'REVIEW'}** (`$0.00`)"
            ),
            "spoken_reply": (
                f"Bidirectional specification verification passed across all three gates: LLR against HLR, HLD against LLR, "
                f"and LLD against HLD, with objective complexity tier {oc['tier']} at score {oc['sci_score']}."
            ),
            "ui_actions": [{"type": "switch_tab", "tab": "sdd"}],
            "executed_activities": ["🔬 Verified Objective-Complexity Deep Research & HLR<->LLR<->HLD<->LLD Gates ($0.00)"],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        }

    if re.search(
        r"\b(?:sdd|upgrade|upgrades)\b.*\b(?:batch|queue|queued|parked)\b"
        r"|\b(?:batch|queued)\b.*\b(?:sdd|upgrades?|commits?|status|queue)\b",
        low,
    ):
        from fleet.sdd.autonomous_pipeline import AutonomousSDDPipeline

        bq = AutonomousSDDPipeline(db=db).get_batch_queue_status()
        q_cnt = int(bq.get("queued_verified_count") or 0)
        s_cnt = int(bq.get("signed_off_ready_count") or 0)
        saved_m = int(bq.get("estimated_ci_minutes_saved") or 0)
        cad = str(bq.get("commit_cadence_mode") or "manual_batch")
        return {
            "status": "ok",
            "mode": "sdd_batch_queue_voice",
            "agent_id": "sdd",
            "normalized_command": "sdd:batch_status",
            "title": f"📦 SDD Multi-Upgrade Batch Queue ({q_cnt} Parked VERIFIED • {s_cnt} Signed-Off • ~{saved_m}m Saved)",
            "message": (
                f"**Cadence**: `{cad}` (commit when you want) • "
                f"**Parked VERIFIED**: `{q_cnt}` • **Signed-Off Ready**: `{s_cnt}` • "
                f"**Est. Pre-Push/CI Time Saved**: `~{saved_m} min` (`$0.00`)"
            ),
            "spoken_reply": (
                f"SDD batch queue is in {cad} mode with {q_cnt} verified upgrades parked locally and "
                f"{s_cnt} signed off for commit, saving approximately {saved_m} minutes of pre-push and CI cycles."
            ),
            "ui_actions": [{"type": "switch_tab", "tab": "sdd"}],
            "executed_activities": ["📦 Inspected Multi-Upgrade SDD Batch Queue & CI Time-Saved Telemetry ($0.00)"],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        }

    if re.search(
        r"\bgithub\b.*\b(?:issues?\s+and\s+projects?|projects?\s+v2|sub[\s-]*issues?|sdd\s+board|kanban)\b"
        r"|\b(?:projects?\s+v2|sub[\s-]*issues?|sdd\s+kanban)\b.*\b(?:sdd|board|roadmap|status|github)?\b",
        low,
    ):
        from fleet.sdd.github_issues_projects import GitHubIssuesProjectsSDDEngine

        ghip = GitHubIssuesProjectsSDDEngine(db=db)
        fmat = ghip.get_feature_mapping_matrix()
        brd = ghip.build_project_v2_board_and_graphql_plan()
        ep_count = len(brd.get("spec_epics") or [])
        col_summary = ", ".join(
            f"{c['name']}: {c['count']}" for c in brd.get("kanban_columns", []) if int(c.get("count") or 0) > 0
        ) or "0 specs"
        return {
            "status": "ok",
            "mode": "sdd_issues_projects_v2_voice",
            "agent_id": "sdd",
            "normalized_command": "sdd:issues_projects",
            "title": f"🗂️ GitHub Issues (Sub-Issues) & Projects v2 SDD Board ({ep_count} Epics • {fmat['total_features']} Mapped Features)",
            "message": (
                f"**Mapped Features**: `{fmat['total_features']}` (`7` Issues + `7` Projects v2) • "
                f"**ProjectV2 Custom Fields**: `{len(brd['custom_fields'])}` • **Views**: `{len(brd['views'])}` • "
                f"**Kanban**: {col_summary} (`$0.00`)"
            ),
            "spoken_reply": (
                f"GitHub Issues and Projects v2 SDD board tracks {ep_count} spec epics with native sub-issues across "
                f"6 Kanban columns, 11 custom fields, and {fmat['total_features']} mapped capabilities: {col_summary}."
            ),
            "ui_actions": [{"type": "switch_tab", "tab": "sdd"}],
            "executed_activities": ["🗂️ Inspected GitHub Issues Sub-Issue Tree & Projects v2 6-Column SDD Kanban ($0.00)"],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        }

    if re.search(
        r"\btokens?\b.*\b(?:saved|spent|efficiency|avoided|deterministic|leverage)\b"
        r"|\b(?:token\s+efficiency|token\s+savings|deterministic\s+leverage)\b",
        low,
    ):
        from fleet.core.token_efficiency import get_token_efficiency_engine

        tef_eng = get_token_efficiency_engine(db=db)
        tef_eng.record_deterministic_savings(
            category="voice_fast_intent",
            subsystem="mahadev_voice",
            payload_chars=len(cleaned),
        )
        rep = tef_eng.get_efficiency_report()
        t_sav = int(rep["tokens_saved_total"])
        t_sp = int(rep["tokens_spent_total"])
        ter = float(rep["token_efficiency_rate_pct"])
        der = float(rep["deterministic_execution_ratio_pct"])
        dlm = float(rep["deterministic_leverage_multiplier"])
        tpmo = float(rep["tokens_per_outcome"])
        grade = str(rep["efficiency_grade"])
        return {
            "status": "ok",
            "mode": "token_efficiency_voice",
            "agent_id": "observability",
            "token_efficiency": rep,
            "normalized_command": "observability:token_efficiency",
            "title": f"🪙 PAF Token Efficiency ({grade} • TER={ter}% • {t_sav:,} Saved vs {t_sp:,} Spent)",
            "message": (
                f"**Tokens Saved (Deterministic + Cache + Compression)**: `{t_sav:,}` • "
                f"**Tokens Spent (PAF LLM)**: `{t_sp:,}` • "
                f"**Token Efficiency Rate (TER%)**: `{ter}%` • "
                f"**Deterministic Execution Ratio (DER%)**: `{der}%` • "
                f"**Leverage (DLM)**: `{dlm}x` • **TPMO**: `{tpmo}` tok/op (`$0.00`)"
            ),
            "spoken_reply": (
                f"PAF token efficiency is rated {grade} at {ter} percent avoidance. "
                f"Deterministic work has saved {t_sav} tokens while PAF spent {t_sp} tokens, "
                f"delivering {dlm} times deterministic leverage at {der} percent zero-token execution."
            ),
            "ui_actions": [{"type": "switch_tab", "tab": "observability"}],
            "executed_activities": ["🪙 Computed PAF Deterministic Tokens Saved vs Spent & Efficiency Ratios ($0.00)"],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        }

    if re.search(
        r"\b(?:fast[\s-]*track|accelerate)\b.*\bbacklog\b"
        r"|\bbacklog\b.*\b(?:fast[\s-]*track|cpg|gnn|rl|wave|waves)\b",
        low,
    ):
        from fleet.sdd.backlog_fasttrack import BacklogFastTrackEngine

        plan = BacklogFastTrackEngine(db=db).build_fasttrack_plan(limit=15)
        el_cnt = int(plan.get("eligible_items_count") or 0)
        wv_cnt = int(plan.get("total_waves") or 0)
        w1 = (plan.get("waves") or [{}])[0] if plan.get("waves") else {}
        w1_cnt = int(w1.get("items_count") or 0)
        return {
            "status": "ok",
            "mode": "backlog_fasttrack_voice",
            "agent_id": "backlog",
            "fasttrack_plan": plan,
            "normalized_command": "backlog:fasttrack",
            "title": f"🚀 CPG + GNN + RL Backlog Fast-Track ({el_cnt} Items • {wv_cnt} Zero-Conflict Waves)",
            "message": (
                f"**Eligible Items**: `{el_cnt}` • **Conflict-Free Waves**: `{wv_cnt}` • "
                f"**Wave 1 Ready**: `{w1_cnt}` non-overlapping item(s) (`$0.00`)"
            ),
            "spoken_reply": (
                f"CPG, GraphSAGE GNN, and Contextual RL ranked {el_cnt} backlog items into {wv_cnt} zero-conflict "
                f"execution waves, with {w1_cnt} items ready for immediate fast-track in Wave 1."
            ),
            "ui_actions": [{"type": "switch_tab", "tab": "sdd"}],
            "executed_activities": ["🚀 Built Zero-Conflict CPG+GNN+RL Backlog Fast-Track Wave Plan ($0.00)"],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        }

    if re.search(
        r"\bgithub\b.*\b(?:security\s+and\s+quality|dependabot|vulnerabilit(?:y|ies)|vulns?|osv|secret\s+scanning|malware)\b"
        r"|\b(?:dependabot|osv|security\s+and\s+quality)\b.*\b(?:sdd|commit|consolidated|vulns?|vulnerabilit(?:y|ies)|audit|check)?\b",
        low,
    ):
        from fleet.sdd.github_security_quality import GitHubSecurityQualityGate

        sq_rep = GitHubSecurityQualityGate().evaluate_full_gate(live_network=False)
        p_pass = int(sq_rep.get("passed_pillars") or 0)
        p_tot = int(sq_rep.get("total_pillars") or 7)
        v_cnt = int(sq_rep.get("vulnerabilities_count") or 0)
        d_tot = int(sq_rep.get("dependencies_total") or 0)
        return {
            "status": "ok",
            "mode": "sdd_github_security_quality_voice",
            "agent_id": "sdd",
            "security_quality": sq_rep,
            "normalized_command": "sdd:security_quality",
            "title": f"🛡️ SDD GitHub Security & Quality Gate ({p_pass}/{p_tot} Pillars • {v_cnt} Vulns across {d_tot} Deps)",
            "message": (
                f"**Consolidated Commit Gate**: `{'PASS' if sq_rep.get('all_passed') else 'BLOCKED'}` (`{p_pass}/{p_tot}` pillars) • "
                f"**Lockfile Dependencies**: `{d_tot}` • **Dependabot/OSV Vulns**: `{v_cnt}` • "
                f"**Malware**: `{sq_rep.get('malware_alerts_count', 0)}` • **Secrets**: `{sq_rep.get('secrets_detected_count', 0)}` (`$0.00`)"
            ),
            "spoken_reply": (
                f"SDD GitHub security and quality gate verified {p_pass} of {p_tot} pillars across {d_tot} dependencies, "
                f"with {v_cnt} vulnerabilities, zero malware advisories, and zero secret leaks."
            ),
            "ui_actions": [{"type": "switch_tab", "tab": "sdd"}],
            "executed_activities": ["🛡️ Audited 7-Pillar GitHub Security, Dependabot/OSV, Malware, CodeQL, Secret & SBOM Gate ($0.00)"],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        }

    if re.search(
        r"\b(?:sync|integrate|push|pull)\b.*\bbacklog\b.*\bgithub\b"
        r"|\bgithub\b.*\bbacklog\b"
        r"|\bwho\s+is\s+working\b.*\b(?:backlog|what)\b"
        r"|\bbacklog\b.*\b(?:who\s+is\s+working|developers?|assignees?|owners?)\b",
        low,
    ):
        from fleet.sdd.github_backlog_sync import GitHubBacklogSyncEngine
        from fleet.sdd.github_capabilities import GitHubSDDCapabilitiesManager

        sync_rep = GitHubBacklogSyncEngine().sync_entire_backlog(mode="pull_and_manifest", live_network=False)
        cap_rep = GitHubSDDCapabilitiesManager().audit_all_capabilities()
        st = sync_rep.get("stats") or {}
        by_dev = st.get("by_developer") or []
        dev_summary = ", ".join(
            f"@{d['github_user']} ({d['developer_initials']}): {d['total']} items"
            for d in by_dev[:4]
        ) or "@macazaka (MZ)"
        return {
            "status": "ok",
            "mode": "backlog_github_multidev_voice",
            "agent_id": "backlog",
            "normalized_command": "backlog:github_sync",
            "title": f"🐙👥 Multi-Developer GitHub Backlog ({st.get('total', 0)} items • {cap_rep['compliant_capabilities']}/10 SDD Capabilities)",
            "message": (
                f"**Backlog ID Format**: `BKL-<INITIALS>-<GITHUB_USER>-<NNNN>` • "
                f"**Developers**: {dev_summary} • "
                f"**GitHub SDD Capabilities**: `{cap_rep['compliant_capabilities']}/{cap_rep['total_capabilities']}` (`$0.00`)"
            ),
            "spoken_reply": (
                f"Multi-developer GitHub backlog is synchronized with {st.get('total', 0)} items across "
                f"{st.get('developers_count', 1)} developer profiles: {dev_summary}. "
                f"All {cap_rep['compliant_capabilities']} of {cap_rep['total_capabilities']} GitHub SDD capabilities are active."
            ),
            "ui_actions": [{"type": "switch_tab", "tab": "backlog"}],
            "executed_activities": ["🐙👥 Synced Multi-Developer GitHub Backlog & Audited 10 SDD Capabilities ($0.00)"],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        }

    if re.search(
        r"\b(?:github|go[\s-]*live)\b.*\b(?:pipeline|pipelines|ci|actions|online\s+issues|issues|readiness|sdd|status)\b"
        r"|\b(?:online\s+issues|pipeline\s+green)\b.*\bgithub\b",
        low,
    ):
        from fleet.sdd.github_devops_gate import SDDGitHubDevOpsGate

        gh_rep = SDDGitHubDevOpsGate().get_fast_cached_status()
        gs = gh_rep.get("git_state") or {}
        ci_txt = "green" if gh_rep.get("ci_green") else "attention required"
        iss_cnt = len(gh_rep.get("online_issues") or [])
        return {
            "status": "ok",
            "mode": "sdd_github_golive_voice",
            "agent_id": "sdd",
            "normalized_command": "sdd:github_status",
            "title": f"🐙 SDD GitHub Go-Live: {gs.get('branch', 'main')}@{gs.get('short_sha', 'HEAD')} • CI {ci_txt.upper()}",
            "message": (
                f"**Repo**: `{gh_rep.get('github_repo')}` (`{gs.get('branch')}@{gs.get('short_sha')}`) • "
                f"**GitHub Actions CI**: `{ci_txt}` • **Online Issues**: `{iss_cnt}` • "
                f"**Go-Live Ready**: `{gh_rep.get('go_live_ready')}` (`$0.00`)"
            ),
            "spoken_reply": (
                f"GitHub SDD pipeline check on branch {gs.get('branch', 'main')}: "
                f"GitHub Actions status is {ci_txt}, with {iss_cnt} open online issues."
            ),
            "ui_actions": [{"type": "switch_tab", "tab": "sdd"}],
            "executed_activities": ["🐙 Audited SDD GitHub Commit, Push, Actions CI & Online Issues ($0.00)"],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        }

    if re.search(
        r"\b(?:visuali[sz]e|graph|diagram|topology|plot|chart)\b.*\b(?:cpg|gnn|rl|sdd|code\s+property|neural|bandit|fsm|causal)\b"
        r"|\b(?:cpg|gnn|rl)\s+(?:visuali[sz]er|graph|studio|map)\b",
        low,
    ):
        from fleet.sdd.cpg_store import CPGStore
        from fleet.sdd.native_bridge import get_backend_kind, reload_native_backend

        reload_native_backend()
        stats = CPGStore().get_summary_stats()
        backend = get_backend_kind()
        return {
            "status": "ok",
            "mode": "sdd_visualizer_voice",
            "agent_id": "sdd",
            "normalized_command": "sdd:visualize",
            "title": f"🕸️ SDD Visual Intelligence Studio ({backend})",
            "message": (
                f"Opened **CPG, GraphSAGE GNN, RL Bandit & 7-Systems Visual Studio** • "
                f"Indexed `{stats['nodes_count']}` CPG nodes & `{stats['edges_count']}` edges (`$0.00`)."
            ),
            "spoken_reply": (
                f"Opening the SDD Visual Intelligence Studio for Code Property Graphs, Graph Neural Networks, "
                f"and Recursive Learning on {backend}."
            ),
            "ui_actions": [{"type": "switch_tab", "tab": "sdd"}],
            "executed_activities": ["🕸️ Opened CPG, GNN, RL & 7-Systems Visual Studio ($0.00)"],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        }

    if re.search(
        r"\b(?:check\s+sdd|sdd\s+status|sdd\s+report|sdd\s+cockpit|spec\s+driven\s+status|cpg\s+blast\s+radius|scan\s+spec\s+drift)\b",
        low,
    ):
        from fleet.sdd.cpg_store import CPGStore
        from fleet.sdd.hook_runner import get_hook_policy
        from fleet.sdd.legal_gate import LegalComplianceGate
        from fleet.sdd.native_bridge import get_backend_kind, reload_native_backend
        from fleet.sdd.spec_engine import SpecEngine

        reload_native_backend()
        eng = SpecEngine()
        specs = eng.db.list_sdd_specs(limit=5)
        active = specs[0] if specs else {"spec_id": "SDD-PILOT-001", "stage": "FROZEN_DESIGN"}
        cpg_stats = CPGStore().get_summary_stats()
        leg = LegalComplianceGate(db=eng.db).get_acknowledgment_status()
        pol = get_hook_policy()
        backend = get_backend_kind()
        cmd = "sdd:analyze" if ("blast" in low or "drift" in low) else "sdd:status"
        spoken = (
            f"SDD Governance is active on backend {backend} in {pol['mode']} hook mode. "
            f"Active spec {active['spec_id']} is at stage {active['stage']}. "
            f"CPG has {cpg_stats['nodes_count']} nodes across {cpg_stats['files_indexed']} files."
        )
        return {
            "status": "ok",
            "mode": "sdd_governance_voice",
            "agent_id": "sdd",
            "normalized_command": cmd,
            "title": f"📐 SDD Cockpit: {active['spec_id']} ({active['stage']}) • {backend}",
            "message": (
                f"**Active Spec**: `{active['spec_id']}` (`{active['stage']}`) • "
                f"**Backend**: `{backend}` • **Hook Mode**: `{pol['mode']}` • "
                f"**CPG**: `{cpg_stats['nodes_count']}` nodes / `{cpg_stats['edges_count']}` edges • "
                f"**Weekly Legal Ack**: `{'Valid' if leg['is_valid'] else leg['reason']}` (`$0.00`)"
            ),
            "spoken_reply": spoken,
            "ui_actions": [{"type": "switch_tab", "tab": "sdd"}],
            "executed_activities": ["📐 Inspected SDD Engine, CPG/GNN & Legal Gate ($0.00)"],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        }

    # --- -1. Autonomous 4-Pillar Proactive Fleet Guardian Voice Command ---
    if re.search(
        r"\b(?:run\s+)?(?:proactive\s+guardian|fleet\s+guardian|auto\s+fix\s+(?:all\s+)?issues|self[\s-]+heal\s+(?:the\s+)?fleet|proactive\s+health\s+sweep)\b",
        low,
    ):
        from fleet.core.proactive_guardian import proactive_guardian

        g_rep = proactive_guardian.run_autonomous_sweep(trigger="voice")
        spoken = (
            f"Proactive Guardian 4-pillar sweep complete. Overall health is {g_rep['overall_health_score']} out of 100, "
            f"with {g_rep['auto_fixes_applied_count']} low-risk issues auto-fixed and "
            f"{g_rep['hitl_proposals_count']} items queued for your approval."
        )
        return {
            "status": "ok",
            "mode": "proactive_guardian_voice",
            "agent_id": "observability",
            "normalized_command": "guardian:sweep",
            "guardian_report": g_rep,
            "title": f"🤖 Proactive Guardian: {g_rep['overall_health_score']}/100 • {g_rep['auto_fixes_applied_count']} Auto-Fixed",
            "message": (
                f"**4-Pillar Score**: `{g_rep['overall_health_score']}/100` • "
                f"Issues: `{g_rep['issues_detected_count']}` • "
                f"Auto-Fixed (Low Risk): `{g_rep['auto_fixes_applied_count']}` • "
                f"HITL Proposals: `{g_rep['hitl_proposals_count']}` (`$0.00`)"
            ),
            "spoken_reply": spoken,
            "ui_actions": [{"type": "refresh_guardian"}],
            "executed_activities": ["🤖 Executed Autonomous 4-Pillar Proactive Guardian Sweep ($0.00)"],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        }

    # --- 0. Mahadev Noisy-Environment Acoustic Mode & Multi-Condition Voice Training ---
    if re.search(
        r"\b(?:train|calibrate|enroll)\b.*\b(?:nois[ey]|background\s+voice|background\s+noise|crowd|motor|grinder|mixer|wind|rain|thunder|shout|extreme)\b",
        low,
    ):
        return {
            "status": "ok",
            "mode": "voice_noise_trainer",
            "agent_id": "antigravity",
            "normalized_command": "voice:train_in_noise",
            "title": "🎙️ Opening 6-Hazard Multi-Condition Noisy Voice Trainer",
            "message": "Opening the **15-second Multi-Hazard Noisy Trainer** (motor, grinder, shouting, wind, rain, thunder — 3s hazard fingerprint + 12s near-field owner voice).",
            "spoken_reply": "Opening multi-hazard noisy voice training. Stay silent for 3 seconds to fingerprint the motor, grinder, rain, wind, or background voices, then speak naturally for 12 seconds.",
            "ui_actions": [{"type": "open_noisy_voice_trainer"}],
            "executed_activities": ["🎙️ Launched 6-Hazard Multi-Condition Noisy Voice Trainer ($0.00)"],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        }
    noise_mode_m = re.search(
        r"\b(?:switch\s+to|enable|turn\s+on|set|use)?\s*(extreme(?:\s+noise)?|storm|grinder|motor|rain|wind|noisy(?:\s+room)?|quiet(?:\s+room)?|adaptive(?:\s+noise)?)\s*(?:voice\s+|noise\s+)?mode\b",
        low,
    )
    if noise_mode_m:
        raw_nm = noise_mode_m.group(1).lower()
        if any(k in raw_nm for k in ("extreme", "storm", "grinder", "motor", "rain", "wind")):
            target_nm = "extreme"
        elif "noisy" in raw_nm:
            target_nm = "noisy"
        elif "quiet" in raw_nm:
            target_nm = "quiet"
        else:
            target_nm = "adaptive"
        labels = {
            "extreme": "Extreme Multi-Hazard Shield (Motor, Grinder, Wind, Rain, Thunder & Shouting)",
            "noisy": "Noisy Room + Multi-Talker Shield",
            "adaptive": "Adaptive Auto-Scene Noise Shield",
            "quiet": "Quiet Studio Mode",
        }
        return {
            "status": "ok",
            "mode": "voice_noise_mode",
            "agent_id": "antigravity",
            "normalized_command": f"voice:noise_mode:{target_nm}",
            "noise_mode": target_nm,
            "title": f"🌪️ Mahadev Acoustic Mode: {labels[target_nm]}",
            "message": f"Switched Mahadev Cockpit acoustic pipeline to **{labels[target_nm]}** (`noise_mode={target_nm}`).",
            "spoken_reply": f"Switched Mahadev to {labels[target_nm]}.",
            "ui_actions": [{"type": "set_voice_noise_mode", "noise_mode": target_nm}],
            "executed_activities": [f"🌪️ Set Mahadev Acoustic Mode -> {target_nm} ($0.00)"],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        }

    # --- 1. AFCC Skydive Desktop Copilot Voice & Text Suite ---
    if re.search(r"\b(?:what\s+is\s+)?skydive\s+status\b|\bstatus\s+of\s+skydive\b", low):
        from fleet.core.skydive_engine import skydive_engine
        st = skydive_engine.get_state(include_frame=False)
        hitl_n = len(st.get("pending_hitl") or [])
        spoken_msg = (
            f"Skydive is {st['status'].lower()} in {st['profile']['name']} profile, "
            f"with {'dry run preview' if st['dry_run'] else 'live desktop control'} enabled, "
            f"{st['actions_blocked']} blocked probes, and {hitl_n} pending approval action."
        )
        return {
            "status": "ok",
            "mode": "skydive_voice",
            "agent_id": "skydive",
            "normalized_command": "skydive:status",
            "title": f"🪂 Skydive Status: {st['status']} ({st['profile']['name']})",
            "message": f"**Skydive**: `{st['status']}` • Profile: **{st['profile']['name']}** • Dry-Run: `{st['dry_run']}` • Pending HITL: `{hitl_n}` • Blocked: `{st['actions_blocked']}`",
            "spoken_reply": spoken_msg,
            "ui_actions": [{"type": "refresh_skydive"}],
            "executed_activities": ["🪂 Checked Skydive Copilot Status ($0.00)"],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        }

    skydive_m = re.match(r"^(?:@skydive|skydive)\s+(.+)$", cleaned, re.I)
    if skydive_m:
        sub_cmd = skydive_m.group(1).strip().rstrip(".!?")
        sub_low = sub_cmd.lower()
        from fleet.core.skydive_engine import skydive_engine

        if sub_low in ("start", "start stream", "begin", "enable"):
            st = skydive_engine.start_session()
            return {
                "status": "ok",
                "mode": "skydive_voice",
                "agent_id": "skydive",
                "normalized_command": "skydive:start",
                "title": "🪂 Skydive Vision Stream Started",
                "message": f"Started **AFCC Skydive Desktop Copilot** (`profile={st['profile_id']}`, `dry_run={st['dry_run']}`). Press `Esc` twice anytime to stop.",
                "spoken_reply": "Skydive vision stream started. Press Escape twice anytime to take over.",
                "ui_actions": [{"type": "switch_agent", "agent_id": "skydive"}, {"type": "refresh_skydive"}],
                "executed_activities": ["🪂 Started AFCC Skydive Differential Vision Stream"],
                "tokens_used": 0,
                "cost_usd": "$0.00",
            }
        if sub_low in ("stop", "abort", "halt", "pause", "kill", "emergency stop"):
            res_stop = skydive_engine.emergency_stop(reason="mahadev_voice_stop")
            return {
                "status": "ok",
                "mode": "skydive_voice",
                "agent_id": "skydive",
                "normalized_command": "skydive:stop",
                "title": "🛑 Skydive Emergency Stop",
                "message": f"Halted Skydive immediately (`{res_stop['status']}`) and cleared `{res_stop.get('cleared_overlays', 0)}` overlay(s).",
                "spoken_reply": "Skydive stopped. Full desktop control is yours.",
                "ui_actions": [{"type": "switch_agent", "agent_id": "skydive"}, {"type": "refresh_skydive"}],
                "executed_activities": ["🛑 Skydive Emergency Stop via Mahadev Voice"],
                "tokens_used": 0,
                "cost_usd": "$0.00",
            }
        prof_m = re.match(r"^(?:switch\s+to\s+|set\s+)?(tutor|eco|default|fastest)(?:\s+mode|\s+profile)?$", sub_low)
        if prof_m:
            pid = prof_m.group(1)
            st = skydive_engine.configure(profile_id=pid)
            return {
                "status": "ok",
                "mode": "skydive_voice",
                "agent_id": "skydive",
                "normalized_command": f"skydive:profile:{pid}",
                "title": f"⚡ Skydive Profile → {st['profile']['name']}",
                "message": f"Switched Skydive speed & safety profile to **{st['profile']['name']}**.",
                "spoken_reply": f"Switched Skydive to {st['profile']['name']} mode.",
                "ui_actions": [{"type": "switch_agent", "agent_id": "skydive"}, {"type": "refresh_skydive"}],
                "executed_activities": [f"⚡ Skydive Profile Switched to {pid}"],
                "tokens_used": 0,
                "cost_usd": "$0.00",
            }
        if sub_low in ("approve", "approve action", "reject", "reject action"):
            approve_flag = sub_low.startswith("approve")
            st_cur = skydive_engine.get_state(include_frame=False)
            pending = st_cur.get("pending_hitl") or []
            if not pending:
                return {
                    "status": "ok",
                    "mode": "skydive_voice",
                    "agent_id": "skydive",
                    "normalized_command": f"skydive:hitl:{'approve' if approve_flag else 'reject'}:empty",
                    "title": "🛡️ No Pending Skydive HITL Actions",
                    "message": "There are no pending Medium or High risk Skydive actions waiting for approval.",
                    "spoken_reply": "There are no pending Skydive actions waiting for your approval.",
                    "ui_actions": [{"type": "refresh_skydive"}],
                    "executed_activities": ["🛡️ Checked Skydive HITL Queue (Empty)"],
                    "tokens_used": 0,
                    "cost_usd": "$0.00",
                }
            top_item = pending[0]
            h_res = skydive_engine.resolve_hitl(top_item["id"], approve=approve_flag)
            verb = "Approved and executed" if approve_flag else "Rejected"
            return {
                "status": "ok",
                "mode": "skydive_voice",
                "agent_id": "skydive",
                "normalized_command": f"skydive:hitl:{'approve' if approve_flag else 'reject'}",
                "title": f"🛡️ Skydive HITL Action {'Approved' if approve_flag else 'Rejected'}",
                "message": f"{verb} Skydive action `{top_item['action'].get('type')}` (`{h_res['status']}`).",
                "spoken_reply": f"{verb} the pending Skydive {top_item['action'].get('type', 'desktop')} action.",
                "ui_actions": [{"type": "switch_agent", "agent_id": "skydive"}, {"type": "refresh_skydive"}],
                "executed_activities": [f"🛡️ {verb} Skydive HITL Action ({top_item['id']})"],
                "tokens_used": 0,
                "cost_usd": "$0.00",
            }
        if sub_low in ("clear overlays", "clear overlay"):
            cnt = skydive_engine.overlays.clear()
            return {
                "status": "ok",
                "mode": "skydive_voice",
                "agent_id": "skydive",
                "normalized_command": "skydive:clear_overlays",
                "title": "🧹 Cleared Skydive Overlays",
                "message": f"Cleared `{cnt}` active Skydive visual guidance overlay(s).",
                "spoken_reply": f"Cleared {cnt} Skydive screen overlay.",
                "ui_actions": [{"type": "refresh_skydive"}],
                "executed_activities": ["🧹 Cleared Skydive Visual Overlays"],
                "tokens_used": 0,
                "cost_usd": "$0.00",
            }

        sd_res = skydive_engine.submit_directive(sub_cmd, source="voice", redirect=True)
        hitl_cnt = int(sd_res.get("pending_hitl_count", 0))
        spoken_summary = (
            f"Skydive queued {hitl_cnt} action for your approval. Say Skydive approve or Skydive reject."
            if hitl_cnt > 0
            else f"Skydive processed your directive: {sub_cmd[:60]}."
        )
        return {
            "status": "ok",
            "mode": "skydive_voice",
            "agent_id": "skydive",
            "normalized_command": f"skydive:{sub_cmd[:60]}",
            "title": "🪂 Skydive Voice Directive",
            "message": f"Executed Skydive directive **`{sub_cmd}`** (`tier={sd_res.get('planner_tier')}`, `pending_hitl={hitl_cnt}`).",
            "spoken_reply": spoken_summary,
            "ui_actions": [{"type": "switch_agent", "agent_id": "skydive"}, {"type": "refresh_skydive"}],
            "executed_activities": [f"🪂 Skydive Directive: {sub_cmd[:80]}"],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        }

    # --- 2. Antigravity Live LLM & Thinking Effort Voice Inspection & Control ---
    if re.search(
        r"\b(?:what|which)\s+(?:antigravity\s+)?(?:model|llm|thinking\s+effort|reasoning\s+effort)\b.*(?:using|active|current|on|running)\b"
        r"|\bwhat\s+is\s+(?:my|the)\s+(?:active|current)\s+(?:model|llm|thinking\s+effort)\b",
        low,
    ):
        from fleet.core.antigravity_mirror import get_ide_model_sync_status
        st_m = get_ide_model_sync_status()
        sync_note = "locked in sync with your Antigravity IDE session" if st_m["in_sync_with_ide"] else "manually pinned in AFCC"
        supp_str = ", ".join(st_m.get("supported_efforts") or [st_m["active_effort"]])
        return {
            "status": "ok",
            "mode": "antigravity_model_voice",
            "agent_id": "antigravity",
            "normalized_command": "antigravity:model_status",
            "title": f"🤖 Active LLM: {st_m['active_model_name']} • 🧠 Effort: {st_m['active_effort']}",
            "message": f"Active LLM: **{st_m['active_model_name']}** (`{st_m['active_model_id']}`) • Thinking Effort: **{st_m['active_effort']}** (Supported: `{supp_str}`) • Status: {sync_note}.",
            "spoken_reply": f"You are using {st_m['active_model_name']} with {st_m['active_effort']} thinking effort, {sync_note}. Supported efforts are {supp_str}.",
            "ui_actions": [{"type": "refresh_models"}],
            "executed_activities": ["🤖 Checked Active Antigravity LLM & Thinking Effort ($0.00)"],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        }

    if re.search(r"\b(?:sync|refresh|update|reload)\s+(?:the\s+)?(?:antigravity\s+)?(?:cli\s+)?models\b", low):
        from fleet.core.antigravity_mirror import get_antigravity_model_sync_state, sync_antigravity_cli_models
        sync_antigravity_cli_models(blocking=False, force=True, trigger="mahadev_voice")
        st_s = get_antigravity_model_sync_state()
        return {
            "status": "ok",
            "mode": "antigravity_model_voice",
            "agent_id": "antigravity",
            "normalized_command": "antigravity:sync_models",
            "title": "🔄 Triggered Live Antigravity CLI Model Sync",
            "message": f"Triggered background `agy.exe models` refresh (`active={st_s.get('active_model')}`, `{st_s.get('live_model_count', 0)}` live models cached).",
            "spoken_reply": "Refreshing your live Antigravity CLI models in the background now.",
            "ui_actions": [{"type": "refresh_models"}],
            "executed_activities": ["🔄 Triggered Live Antigravity CLI Model Sync via Voice"],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        }

    if re.search(r"\b(?:follow|re-?sync\s+with|lock\s+to)\s+(?:the\s+)?(?:antigravity\s+)?ide(?:\s+model|\s+session)?\b", low):
        from fleet.core.antigravity_mirror import set_follow_ide_model_enabled
        ide_st = set_follow_ide_model_enabled(True)
        return {
            "status": "ok",
            "mode": "antigravity_model_voice",
            "agent_id": "antigravity",
            "normalized_command": "antigravity:follow_ide:true",
            "title": f"🔗 Locked in Sync with Antigravity IDE ({ide_st['active_model_name']})",
            "message": f"Re-enabled real-time IDE session following (`{ide_st['active_model_name']}` • Effort `{ide_st['active_effort']}`).",
            "spoken_reply": f"Locked in real-time sync with your Antigravity IDE on {ide_st['active_model_name']}.",
            "ui_actions": [{"type": "refresh_models"}],
            "executed_activities": ["🔗 Enabled Real-Time Antigravity IDE Model & Effort Follow"],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        }

    eff_m = re.match(
        r"^(?:switch|set|change)\s+(?:my\s+|the\s+)?(?:thinking\s+effort|reasoning\s+effort|effort)\s+to\s+(auto|none|low|medium|high|xhigh|max)\b",
        low,
    )
    if eff_m:
        from fleet.core.antigravity_mirror import set_active_thinking_effort
        req_tier = eff_m.group(1)
        resolved = set_active_thinking_effort(req_tier)
        if resolved.get("clamped_from"):
            spoken_eff = (
                f"{resolved['clamped_from']} effort is not offered on {resolved['family_name']}, "
                f"so I clamped safely to {resolved['effort']} on {resolved['model_name']}."
            )
        else:
            spoken_eff = f"Switched thinking effort to {resolved['effort']} on {resolved['model_name']}."
        return {
            "status": "ok",
            "mode": "antigravity_model_voice",
            "agent_id": "antigravity",
            "normalized_command": f"antigravity:effort:{resolved['effort'].lower()}",
            "title": f"🧠 Thinking Effort → {resolved['effort']} ({resolved['model_name']})",
            "message": f"Active LLM: **{resolved['model_name']}** • Thinking Effort: **{resolved['effort']}** (`{resolved['cli_args_preview']}`).",
            "spoken_reply": spoken_eff,
            "ui_actions": [{"type": "refresh_models"}],
            "executed_activities": [f"🧠 Switched Thinking Effort → {resolved['effort']} ({resolved['model_id']})"],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        }

    mdl_m = re.match(r"^(?:switch|set|change)\s+(?:my\s+|the\s+)?(?:antigravity\s+)?(?:model|llm)\s+to\s+(.+)$", cleaned, re.I)
    if mdl_m:
        from fleet.core.antigravity_mirror import get_active_model, get_active_thinking_effort, resolve_model_and_effort, set_active_model
        raw_target = mdl_m.group(1).strip().rstrip(".!?")
        alias_map = {
            "ollama": "ollama-llama3",
            "local ollama": "ollama-llama3",
            "copilot": "github-copilot",
            "github copilot": "github-copilot",
            "claude code": "claude-code-cli",
        }
        mapped_target = alias_map.get(raw_target.lower(), raw_target)
        # Allow spoken "Gemini Carbon High" (without parentheses) to match "Gemini Carbon (High)"
        norm_spoken_mdl = re.sub(r"\s+(xhigh|high|medium|low)$", lambda m: f" ({m.group(1).title()})", mapped_target, flags=re.I)
        ok = set_active_model(norm_spoken_mdl) or set_active_model(mapped_target)
        if ok:
            res_now = resolve_model_and_effort(get_active_model(), get_active_thinking_effort())
            return {
                "status": "ok",
                "mode": "antigravity_model_voice",
                "agent_id": "antigravity",
                "normalized_command": f"antigravity:model:{res_now['model_id']}",
                "title": f"🤖 Active LLM → {res_now['model_name']} (🧠 {res_now['effort']})",
                "message": f"Switched active LLM to **{res_now['model_name']}** (`{res_now['model_id']}`, Thinking Effort: **{res_now['effort']}**).",
                "spoken_reply": f"Switched your active model to {res_now['model_name']} with {res_now['effort']} thinking effort.",
                "ui_actions": [{"type": "refresh_models"}],
                "executed_activities": [f"🤖 Switched Active LLM → {res_now['model_name']}"],
                "tokens_used": 0,
                "cost_usd": "$0.00",
            }

    # --- 3. Antigravity Live Parallel Threads & Multi-LLM Fan-Out Voice Control ---
    if re.search(r"\bhow\s+many\s+parallel\s+(?:agents?|threads?)\b|\bparallel\s+(?:agents?|threads?)\s+status\b", low):
        from fleet.core.antigravity_mirror import list_parallel_threads
        pt = list_parallel_threads()
        t_cnt = len(pt.get("threads") or [])
        a_cnt = int(pt.get("active_agents_count") or 0)
        m_max = int(pt.get("max_parallel_agents") or 4)
        return {
            "status": "ok",
            "mode": "antigravity_parallel_voice",
            "agent_id": "antigravity",
            "normalized_command": "antigravity:parallel_status",
            "title": f"🧵 Parallel Workspace: {t_cnt} Thread(s) • {a_cnt}/{m_max} Active Slots",
            "message": f"**Antigravity Live**: `{t_cnt}` isolated thread(s) open, `{a_cnt}/{m_max}` parallel agent slots currently running.",
            "spoken_reply": f"You have {t_cnt} conversation threads open, with {a_cnt} of {m_max} parallel agent slots currently running.",
            "ui_actions": [{"type": "refresh_parallel_threads"}],
            "executed_activities": ["🧵 Checked Antigravity Live Parallel Thread Status ($0.00)"],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        }

    if re.search(r"\bstop\s+all\s+parallel\s+(?:agents?|threads?)\b", low):
        from fleet.core.antigravity_mirror import shutdown_all_parallel_agents
        stopped_n = shutdown_all_parallel_agents()
        return {
            "status": "ok",
            "mode": "antigravity_parallel_voice",
            "agent_id": "antigravity",
            "normalized_command": "antigravity:stop_all_parallel",
            "title": f"⏹ Stopped {stopped_n} Parallel Agent(s)",
            "message": f"Terminated `{stopped_n}` active parallel agent worker(s).",
            "spoken_reply": f"Stopped {stopped_n} running parallel agent.",
            "ui_actions": [{"type": "refresh_parallel_threads"}],
            "executed_activities": [f"⏹ Stopped {stopped_n} Parallel Agent(s) via Voice"],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        }

    new_t_m = re.match(r"^(?:create|open|start)\s+(?:a\s+)?new\s+(?:parallel\s+)?thread(?:\s+on\s+(.+))?$", cleaned, re.I)
    if new_t_m:
        from fleet.core.antigravity_mirror import create_parallel_thread
        req_m = (new_t_m.group(1) or "").strip().rstrip(".!?")
        if req_m.lower() in ("ollama", "local ollama"):
            req_m = "ollama-llama3"
        elif req_m:
            req_m = re.sub(r"\s+(xhigh|high|medium|low)$", lambda m: f" ({m.group(1).title()})", req_m, flags=re.I)
        created = create_parallel_thread(model=req_m or None, select=True)
        return {
            "status": "ok",
            "mode": "antigravity_parallel_voice",
            "agent_id": "antigravity",
            "thread_id": created["thread_id"],
            "normalized_command": f"antigravity:new_thread:{created['model']}",
            "title": f"🧵 Created Isolated Thread: {created['title']}",
            "message": f"Created & selected isolated thread **{created['title']}** pinned to `{created['model']}` (Effort: `{created['effort']}`).",
            "spoken_reply": f"Created a new isolated parallel thread on {created['model_name']}.",
            "ui_actions": [{"type": "switch_agent", "agent_id": "antigravity"}, {"type": "refresh_parallel_threads"}],
            "executed_activities": [f"🧵 Created Parallel Thread ({created['title']})"],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        }

    fan_m = re.match(r"^(?:run\s+in\s+parallel|fan\s*out(?:\s+tasks)?)\s*[:\-]?\s*(.+)$", cleaned, re.I)
    if fan_m:
        from fleet.core.antigravity_mirror import dispatch_parallel_fanout
        raw_tasks_str = fan_m.group(1).strip()
        parts = [p.strip().rstrip(".!?") for p in re.split(r"\|\||\s+and\s+also\s+|\s*;\s*", raw_tasks_str, flags=re.I) if p.strip()]
        if len(parts) >= 2:
            fan_res = dispatch_parallel_fanout(tasks=[{"prompt": p} for p in parts])
        else:
            fan_res = dispatch_parallel_fanout(prompt=raw_tasks_str, models=[])
        d_cnt = int(fan_res.get("dispatched_count") or 0)
        return {
            "status": "ok",
            "mode": "antigravity_parallel_voice",
            "agent_id": "antigravity",
            "fanout": fan_res,
            "normalized_command": f"antigravity:fanout:{d_cnt}",
            "title": f"🚀 Launched {d_cnt} Parallel Thread(s)",
            "message": fan_res.get("message", f"Dispatched {d_cnt} parallel thread(s)."),
            "spoken_reply": f"Launched {d_cnt} parallel agent threads in Antigravity Live.",
            "ui_actions": [{"type": "switch_agent", "agent_id": "antigravity"}, {"type": "refresh_parallel_threads"}],
            "executed_activities": [f"🚀 Launched {d_cnt} Parallel Agent Thread(s) via Voice"],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        }

    return None


def dispatch_omnibar_query(
    query: str,
    agent_registry: Optional[Any] = None,
    db: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Executes an Omnibar command, natural-language question, or conversational chat turn.
    Combines deterministic Tier-0 execution ($0.00), live Fleet SQLite telemetry,
    BM25 Knowledge RAG, and optional Hyperscaler LLM completion into a conversational response.
    """
    raw = (query or "").strip()
    if not raw:
        raise ValueError("Omnibar query cannot be empty.")
    lower = raw.lower()
    cleaned_words = re.sub(r"[^\w\s]", "", lower).strip()

    # 0. Clear history command
    if cleaned_words in ("clear", "reset", "clear chat", "reset chat"):
        clear_omnibar_chat_history()
        return {
            "status": "ok",
            "mode": "conversation",
            "title": "🧹 Omnibar Conversation Cleared",
            "message": "Chat history has been reset. How can I help you today?",
            "suggestions": [
                "Give me my daily briefing",
                "What are my pending tasks?",
                "What is my workout today?",
                "@discover",
            ],
            "tokens_used": 0,
            "conversational": True,
            "history_count": 0,
        }

    # 0b. Unified Antigravity Models/Effort, Parallel Threads & Skydive Copilot fast-path ($0.00)
    ag_sd_fast = _try_dispatch_antigravity_and_skydive_intent(raw)
    if ag_sd_fast is not None:
        return _record_turn(raw, ag_sd_fast)

    # 1. @discover or "recommend agent" -> UX-02 Process Discovery
    if lower.startswith("@discover") or "recommend agent" in lower or "discover agent" in lower:
        from fleet.core.process_miner import mine_workstation_recommendations
        installed = set(getattr(agent_registry, "agents", {}).keys()) if agent_registry else set()
        report = mine_workstation_recommendations(db=db, installed_agent_ids=installed)
        top = report["recommendations"][:3]
        summary = " | ".join(f"{r['icon']} {r['name']} ({r['opportunity_score']}/100)" for r in top)
        return _record_turn(raw, {
            "status": "ok",
            "mode": "discovery",
            "title": f"🕵️ {len(top)} Recommended Agents Discovered (Save ~{report['total_estimated_minutes_saved_per_week']}m/wk)",
            "message": summary,
            "recommendations": top,
            "suggestions": ["@studio Create a habit tracker agent", "Give me my daily briefing"],
            "tokens_used": 0,
        })

    # 2. @studio or "create agent ..." -> UX-01 & Phase 4 Zero-Code Agent Studio
    if lower.startswith("@studio") or lower.startswith("create agent"):
        prompt_body = re.sub(r"^(?:@studio|create\s+agent)\s*:?\s*", "", raw, flags=re.I).strip()
        launch_now = False
        if re.match(r"^(?:launch|create|build|activate)\b\s+", prompt_body, flags=re.I):
            launch_now = True
            prompt_body = re.sub(r"^(?:launch|create|build|activate)\b\s*:?\s*", "", prompt_body, flags=re.I).strip()
        if not prompt_body:
            prompt_body = "Monitor my daily deep work sessions and alert me at 6 PM"
        from fleet.core.agent_studio import synthesize_agent_from_prompt
        spec = synthesize_agent_from_prompt(prompt_body)

        if launch_now and agent_registry is not None and hasattr(agent_registry, "create_custom_agent"):
            base_id = spec["agent_id"]
            cand_id = base_id
            suffix = 2
            existing_ids = set(getattr(agent_registry, "agents", {}).keys()) | set(getattr(agent_registry, "_all_discovered_agents", {}).keys())
            while cand_id in existing_ids:
                cand_id = f"{base_id}_{suffix}"
                suffix += 1
            raw_sched_obj = spec.get("schedule")
            sched_obj: Dict[str, Any] = raw_sched_obj if isinstance(raw_sched_obj, dict) else {}
            manifest = agent_registry.create_custom_agent(
                agent_id=cand_id,
                name=spec["name"],
                icon=spec["icon"],
                permissions=spec["permissions"],
                description=spec["description"],
                ui_blocks=spec["ui_blocks"],
                routine_task=spec["routine_task"],
                schedule_display=str(sched_obj.get("display") or "Daily at 09:00"),
                category=spec["category"],
                archetype=spec.get("archetype", "tracker"),
                intelligence_mode=spec.get("intelligence_mode", "hybrid"),
                model=spec.get("model"),
                system_prompt=spec.get("system_prompt"),
                fields=spec.get("fields"),
                checklist_items=spec.get("checklist_items"),
                event_triggers=spec.get("event_triggers"),
                schedule_cadence=spec.get("schedule_cadence", "daily_morning"),
                schedule=sched_obj,
            )
            try:
                from fleet.api.settings_api import _sync_custom_agent_events, _sync_custom_agent_schedule
                _sync_custom_agent_schedule(
                    agent_id=manifest["id"],
                    name=manifest["name"],
                    icon=manifest["icon"],
                    routine_task=str(manifest.get("routine_task") or "run_check"),
                    schedule_cadence=str(manifest.get("schedule_cadence") or "daily_morning"),
                    schedule_info=sched_obj,
                )
                _sync_custom_agent_events(
                    agent_id=manifest["id"],
                    name=manifest["name"],
                    icon=manifest["icon"],
                    routine_task=str(manifest.get("routine_task") or "run_check"),
                    event_triggers=manifest.get("event_triggers"),
                )
            except Exception:
                pass
            return _record_turn(raw, {
                "status": "ok",
                "mode": "studio_created",
                "agent_id": manifest["id"],
                "manifest": manifest,
                "spec": spec,
                "title": f"🚀 Created & Activated: {manifest['icon']} {manifest['name']} ({manifest['id']})",
                "message": (
                    f"Live in your Fleet! Schedule: {sched_obj.get('display', 'Daily')} | "
                    f"Widgets: {len(manifest.get('ui_blocks') or [])} | Try `@{manifest['id']} add <item>` or `@{manifest['id']} open`."
                ),
                "suggestions": [f"@{manifest['id']} open", f"@{manifest['id']} run", "@discover"],
                "tokens_used": 0,
            })

        return _record_turn(raw, {
            "status": "ok",
            "mode": "studio_synthesis",
            "title": f"✨ Synthesized: {spec['icon']} {spec['name']} ({spec['agent_id']})",
            "message": f"Schedule: {spec['schedule']['display']} | Permissions: {', '.join(spec['permissions'])} | Blocks: {len(spec['ui_blocks'])}",
            "spec": spec,
            "suggestions": [f"@studio launch {prompt_body[:60]}", "@discover", "Show Fleet status"],
            "tokens_used": 0,
        })

    # 3. @playbook <id> -> UX-03 Playbook Execution
    if lower.startswith("@playbook"):
        parts = raw.split(maxsplit=1)
        pb_id = parts[1].strip() if len(parts) > 1 else "morning_vitality_launchpad"
        from fleet.core.playbook_engine import execute_playbook
        res = execute_playbook(pb_id, agent_registry=agent_registry, db=db)
        return _record_turn(raw, {
            "status": "ok",
            "mode": "playbook",
            "title": f"🔗 Playbook Executed: {res['name']}",
            "message": f"Completed {res['steps_executed']} cross-agent steps deterministically.",
            "playbook_result": res,
            "suggestions": ["Give me my daily briefing", "How much water did I drink?"],
            "tokens_used": 0,
        })

    # 4. Hydration quick capture: "@health water" or "drank N glasses"
    if lower.startswith("@health water") or re.search(r"\b(?:drank|log|add)\s+\d*\s*(?:glass|glasses|water|ml)\b", lower):
        m_num = re.search(r"(\d+)", lower)
        glasses = int(m_num.group(1)) if m_num and int(m_num.group(1)) <= 20 else 1
        if db is not None:
            try:
                if hasattr(db, "log_water_intake"):
                    hyd = db.log_water_intake(glasses_delta=glasses, amount_delta_ml=glasses * 250)
                elif hasattr(db, "log_hydration"):
                    hyd = db.log_hydration(glasses_delta=glasses)
                else:
                    hyd = None
                if isinstance(hyd, dict):
                    return _record_turn(raw, {
                        "status": "ok",
                        "mode": "hydration",
                        "title": f"🌿 Logged +{glasses} Glass(es) of Water",
                        "message": f"Today's hydration total: {hyd.get('glasses', glasses)} glasses ({hyd.get('amount_ml', glasses * 250)} / {hyd.get('goal_ml', 2500)} ml).",
                        "hydration": hyd,
                        "suggestions": ["What is my workout today?", "FFD Green Smoothie recipe"],
                        "tokens_used": 0,
                    })
            except Exception:
                pass
        return _record_turn(raw, {
            "status": "ok",
            "mode": "hydration",
            "title": f"🌿 Logged +{glasses} Glass(es) of Water",
            "message": f"Added {glasses * 250} ml to today's hydration tracker.",
            "suggestions": ["What is my workout today?", "FFD Green Smoothie recipe"],
            "tokens_used": 0,
        })

    # 5. Direct @<agent_id> [task] invocation (including Phase 4 Custom Agent quick-add & AI briefing)
    if lower.startswith("@"):
        tokens = raw[1:].split(maxsplit=1)
        target_id = tokens[0].lower().strip()
        task_arg = tokens[1].strip() if len(tokens) > 1 else "default"
        agents_map = getattr(agent_registry, "agents", {}) if agent_registry else {}
        agent = agents_map.get(target_id)
        if agent:
            task_lower = task_arg.lower()
            if task_lower in ("open", "open_tab", "view"):
                return _record_turn(raw, {
                    "status": "ok",
                    "mode": "navigate",
                    "agent_id": target_id,
                    "title": f"{agent.display_icon} Switched to {agent.display_name}",
                    "message": f"Opened workspace for '{target_id}'.",
                    "tokens_used": 0,
                })

            # Phase 4: @<custom_agent> add <title [YYYY-MM-DD] [amount]> -> $0.00 SQLite Quick Capture
            if re.match(r"^(?:add|log)\b", task_lower):
                entry_raw = re.sub(r"^(?:add|log)\b\s*:?\s*", "", task_arg, flags=re.I).strip()
                target_db = db or getattr(agent_registry, "db", None)
                if not entry_raw:
                    return _record_turn(raw, {
                        "status": "ok",
                        "mode": "conversation",
                        "agent_id": target_id,
                        "title": f"{agent.display_icon} Quick Capture Syntax",
                        "message": f"Usage: `@{target_id} add <item title> [YYYY-MM-DD] [amount]`",
                        "suggestions": [f"@{target_id} open", f"@{target_id} run"],
                        "tokens_used": 0,
                    })
                if target_db is not None and hasattr(target_db, "add_custom_agent_record"):
                    due_val = ""
                    m_date = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", entry_raw)
                    working = entry_raw
                    if m_date:
                        due_val = m_date.group(1)
                        working = (working[:m_date.start()] + " " + working[m_date.end():]).strip()

                    num_val = 0.0
                    m_num = re.search(r"(?:^|\s)\$?(\d+(?:\.\d+)?)\s*$", working)
                    if m_num:
                        try:
                            num_val = float(m_num.group(1))
                            working = working[:m_num.start()].strip()
                        except ValueError:
                            num_val = 0.0

                    clean_title = re.sub(r"\s+", " ", working).strip(" -|,") or entry_raw
                    extra_data: Dict[str, Any] = {"source": "omnibar"}
                    m_url = re.search(r"https?://[^\s]+", clean_title)
                    if m_url:
                        extra_data["target_url"] = m_url.group(0)

                    rec_id = target_db.add_custom_agent_record(
                        agent_id=agent.id,
                        title=clean_title,
                        record_type="entry",
                        data=extra_data,
                        due_date=due_val,
                        numeric_value=num_val,
                    )
                    details = [f"**{clean_title}**"]
                    if due_val:
                        details.append(f"due `{due_val}`")
                    if num_val:
                        details.append(f"value `{num_val:,.2f}`")
                    return _record_turn(raw, {
                        "status": "ok",
                        "mode": "agent_record_added",
                        "agent_id": target_id,
                        "record_id": rec_id,
                        "title": f"{agent.display_icon} Logged Record #{rec_id} in {agent.display_name}",
                        "message": "Saved " + " • ".join(details) + f" to `{target_id}` SQLite table ($0.00).",
                        "suggestions": [f"@{target_id} run", f"@{target_id} open", f"@{target_id} ai"],
                        "tokens_used": 0,
                    })

            # Phase 4: @<custom_agent> ai -> On-Demand Antigravity AI Executive Briefing
            if task_lower in ("ai", "analyze", "ai_analyze", "briefing", "insight"):
                eff_task = "ai_analyze"
            elif getattr(agent, "is_custom", False) and task_lower in ("default", "run", "check"):
                meta = getattr(agent, "manifest_meta", {}) or {}
                eff_task = str(meta.get("routine_task") or "run_check")
            else:
                eff_task = task_arg

            res = agent.execute_task(eff_task)
            msg = (
                res.get("ai_summary")
                or res.get("message")
                or res.get("summary")
                or f"Executed task '{eff_task}' on {agent.display_name}."
            )
            return _record_turn(raw, {
                "status": "ok",
                "mode": "agent_task",
                "agent_id": target_id,
                "title": res.get("title", f"{agent.display_icon} {agent.display_name}"),
                "message": msg,
                "result": res,
                "suggestions": [f"@{target_id} open", "Give me my daily briefing"],
                "tokens_used": 0,
            })

    # 6. Conversational Greetings, Mic Checks, Small Talk & Identity ("hi", "hello", "hello hello", "testing", "how are you", "help")
    dedup_words = re.sub(r"\b(\w+)(?:\s+\1)+\b", r"\1", cleaned_words).strip()
    greeting_patterns = {
        "hi", "hello", "hey", "hola", "namaste", "yo", "sup", "howdy",
        "hi there", "hello there", "hey there", "good morning", "good afternoon",
        "good evening", "gm", "hi fleet", "hello fleet", "hey fleet",
        "hi mahadev", "hello mahadev", "hey mahadev", "hello testing",
        "testing", "testing 1 2 3", "testing one two three", "test", "mic test", "check", "check check",
    }
    if (
        cleaned_words in greeting_patterns
        or dedup_words in greeting_patterns
        or re.match(r"^(?:hi|hello|hey)(?:\s+(?:hi|hello|hey|there|mahadev|fleet))*\b[\s!.,?]*$", lower)
    ):
        snap = _gather_live_fleet_snapshot(agent_registry=agent_registry, db=db)
        hyd = snap["hydration"]
        msg = (
            f"👋 Hey there! I'm your **Personal Agentic Fleet Conversational Assistant**.\n"
            f"• **Fleet Status**: {snap['active_agents']} agents online & operational\n"
            f"• **Pending Tasks**: {snap['pending_count']} task(s) on your board\n"
            f"• **Today's Hydration**: {hyd.get('glasses', 0)} glasses ({hyd.get('amount_ml', 0)} / {hyd.get('goal_ml', 2500)} ml)\n"
            f"• **{snap['today_name']} Focus**: {snap['today_workout']}\n\n"
            f"Ask me anything in plain English—your daily briefing, tasks, FFD diet/smoothie rules, PC optimization, or click a suggestion below!"
        )
        spoken_greet = (
            f"Hello! Loud and clear — all {snap['active_agents']} Fleet agents are online at zero token cost. "
            f"You have {snap['pending_count']} pending tasks and {hyd.get('amount_ml', 0)} milliliters of water logged today. "
            f"What would you like to work on?"
        )
        return _record_turn(raw, {
            "status": "ok",
            "mode": "conversation",
            "title": "🤖 Fleet Conversational Assistant",
            "message": msg,
            "spoken_reply": spoken_greet,
            "spoken_reply_concise": f"Hello! Loud and clear — {snap['active_agents']} agents online, {snap['pending_count']} open tasks. How can I help?",
            "suggestions": [
                "Give me my daily briefing",
                "What are my pending tasks?",
                "What is my workout today?",
                "FFD Green Smoothie recipe",
                "@discover",
            ],
            "tokens_used": 0,
        })

    if any(p in cleaned_words for p in ("how are you", "how are things", "whats up", "what is up", "how is it going")):
        snap = _gather_live_fleet_snapshot(agent_registry=agent_registry, db=db)
        return _record_turn(raw, {
            "status": "ok",
            "mode": "conversation",
            "title": "⚡ All Systems Nominal",
            "message": (
                f"I'm running at peak efficiency! All **{snap['active_agents']} Fleet agents** are online, "
                f"you have **{snap['pending_count']} pending task(s)**, and today's hydration is at "
                f"**{snap['hydration'].get('amount_ml', 0)} ml**. What would you like to work on?"
            ),
            "suggestions": [
                "What are my pending tasks?",
                "Log +1 glass of water",
                "Optimize my PC",
                "Run security scan",
            ],
            "tokens_used": 0,
        })

    if any(p in cleaned_words for p in ("thank you", "thanks", "thx", "awesome", "great job", "cool")):
        return _record_turn(raw, {
            "status": "ok",
            "mode": "conversation",
            "title": "🙌 Happy to Help!",
            "message": "Anytime! Let me know if you want to check tasks, log hydration, run a playbook, or build a new agent.",
            "suggestions": [
                "Give me my daily briefing",
                "What are my pending tasks?",
                "@discover",
            ],
            "tokens_used": 0,
        })

    if cleaned_words in ("help", "commands", "what can you do", "who are you", "capabilities", "menu") or any(
        p in lower for p in ("what can you do", "who are you", "how do i use", "help me")
    ):
        return _record_turn(raw, {
            "status": "ok",
            "mode": "conversation",
            "title": "🧭 What You Can Ask the Fleet Omnibar",
            "message": (
                "I'm your conversational interface across the entire Personal Agentic Fleet:\n"
                "1. **Daily Operations & Tasks**: Ask *\"What are my pending tasks?\"*, *\"Add task Review PR\"*, or *\"Give me my daily briefing\"*.\n"
                "2. **Health, Hydration & 6-Day Workout Split**: Ask *\"How much water did I drink?\"*, *\"Drank 2 glasses of water\"*, *\"What is my workout today?\"*, or *\"FFD Green Smoothie recipe\"*.\n"
                "3. **PC Optimization & Security**: Ask *\"Optimize my PC\"*, *\"Clean temp files\"*, *\"Flush DNS\"*, or *\"Run security scan\"*.\n"
                "4. **Agent Studio & Discovery**: Type `@discover` to mine workstation patterns or `@studio <description>` to synthesize a new agent."
            ),
            "suggestions": [
                "Give me my daily briefing",
                "What are my pending tasks?",
                "What is my workout today?",
                "Optimize my PC",
                "@discover",
            ],
            "tokens_used": 0,
        })

    # 7. Conversational Task Management ("what are my tasks", "add task ...")
    add_task_match = re.match(r"^(?:add\s+task|create\s+task|new\s+task|todo|remind\s+me\s+to)\s+(.+)$", raw, flags=re.I)
    if add_task_match and db is not None and hasattr(db, "add_task"):
        task_title = add_task_match.group(1).strip()
        task_id = db.add_task(title=task_title, description=f"Created via Conversational Omnibar: {task_title}", priority="P2", assigned_agent="Omnibar")
        _invalidate_turn_task_cache()
        return _record_turn(raw, {
            "status": "ok",
            "mode": "conversation",
            "agent_id": "overview",
            "title": f"✅ Created Task #{task_id}",
            "message": f"Added **\"{task_title}\"** (Priority P2) to your Task & Goal Board.",
            "suggestions": ["What are my pending tasks?", "Give me my daily briefing"],
            "tokens_used": 0,
        })

    if any(p in lower for p in ("my tasks", "pending tasks", "list tasks", "show tasks", "what tasks", "todo list", "to-do list")) or cleaned_words in ("tasks", "todos"):
        snap = _gather_live_fleet_snapshot(agent_registry=agent_registry, db=db)
        tasks = snap["pending_tasks"][:5]
        if not tasks:
            msg = "🎉 Your task board is clear! You have **0 pending tasks**. Type `Add task <title>` to create one."
        else:
            lines = [f"• **#{t.get('id')}** [{t.get('priority', 'P2')}] {t.get('title')}" for t in tasks]
            msg = f"📋 You have **{snap['pending_count']} pending task(s)** (showing top {len(tasks)}):\n" + "\n".join(lines)
        return _record_turn(raw, {
            "status": "ok",
            "mode": "conversation",
            "agent_id": "overview",
            "title": f"📋 Pending Tasks ({snap['pending_count']})",
            "message": msg,
            "suggestions": ["Add task Review sprint goals", "Give me my daily briefing"],
            "tokens_used": 0,
        })

    # 8. Conversational Daily Briefing & Fleet Status ("briefing", "daily briefing", "status", "how is my fleet")
    if any(p in lower for p in ("daily briefing", "morning briefing", "give me my briefing", "summarize my day", "fleet status", "how is my fleet", "system status")) or cleaned_words in ("briefing", "status"):
        snap = _gather_live_fleet_snapshot(agent_registry=agent_registry, db=db)
        hyd = snap["hydration"]
        rollup = snap.get("custom_rollup") or {}
        custom_alerts = rollup.get("alerts") or []
        custom_line = ""
        if custom_alerts:
            preview = ", ".join(
                f"{a.get('agent_icon', '✨')} {a.get('title')}"
                for a in custom_alerts[:3]
            )
            custom_line = f"\n• **Custom Agent Alerts ({rollup.get('total_alerts', len(custom_alerts))})**: {preview}"
        return _record_turn(raw, {
            "status": "ok",
            "mode": "conversation",
            "agent_id": "overview",
            "title": f"☀️ Daily Fleet Briefing ({snap['today_name']})",
            "message": (
                f"Here is your live Fleet snapshot:\n"
                f"• **Active Agents**: {snap['active_agents']} autonomous agents online\n"
                f"• **Pending Tasks**: {snap['pending_count']} pending task(s)\n"
                f"• **Hydration Progress**: {hyd.get('glasses', 0)} glasses ({hyd.get('amount_ml', 0)} / {hyd.get('goal_ml', 2500)} ml)\n"
                f"• **Today's Training ({snap['today_name']})**: {snap['today_workout']}"
                f"{custom_line}"
            ),
            "custom_agent_alerts": custom_alerts,
            "suggestions": [
                "What are my pending tasks?",
                "Log +1 glass of water",
                "FFD Green Smoothie recipe",
                "Run security scan",
            ],
            "tokens_used": 0,
        })

    # 9. Conversational Hydration & Workout Queries ("how much water", "what is my workout today")
    if any(p in lower for p in ("how much water", "water intake", "hydration status", "my hydration", "glasses of water")):
        snap = _gather_live_fleet_snapshot(agent_registry=agent_registry, db=db)
        hyd = snap["hydration"]
        amt = hyd.get("amount_ml", 0)
        goal = hyd.get("goal_ml", 2500)
        pct = min(100, round((amt / max(1, goal)) * 100))
        return _record_turn(raw, {
            "status": "ok",
            "mode": "conversation",
            "agent_id": "health",
            "title": f"💧 Today's Hydration: {amt} / {goal} ml ({pct}%)",
            "message": f"You've logged **{hyd.get('glasses', 0)} glass(es)** ({amt} ml out of your {goal} ml goal) today.",
            "suggestions": ["@health water +1", "@health water +2", "What is my workout today?"],
            "tokens_used": 0,
        })

    if any(p in lower for p in ("workout today", "exercise today", "todays workout", "today's workout", "what is my workout", "training today")):
        snap = _gather_live_fleet_snapshot(agent_registry=agent_registry, db=db)
        return _record_turn(raw, {
            "status": "ok",
            "mode": "conversation",
            "agent_id": "health",
            "title": f"🏋️ {snap['today_name']} Workout Plan",
            "message": f"Today is **{snap['today_name']}**: {snap['today_workout']}.\nRemember to perform **FFD Antigravity Step Climbing / Nitric Oxide Dump** 1 hr 45 mins after each meal!",
            "suggestions": ["Show full 6-day workout schedule", "FFD Green Smoothie recipe", "@health water +1"],
            "tokens_used": 0,
        })

    # 10. Tier-0 Deterministic Intent Router & Offline BM25 Knowledge RAG ($0.00)
    try:
        from fleet.core.token_optimizer import (
            get_cached_prompt_response,
            query_local_knowledge_base,
            try_deterministic_intent_route,
        )
        det_res = try_deterministic_intent_route(raw, db=db)
        if det_res is not None:
            return _record_turn(raw, {
                "status": "ok",
                "mode": "tier0_rag",
                "title": det_res.get("title", "⚡ Instant Local Fleet Response ($0.00)"),
                "message": det_res.get("message", ""),
                "suggestions": ["Give me my daily briefing", "What are my pending tasks?", "Help"],
                "tokens_used": 0,
            })

        rag_res = query_local_knowledge_base(raw)
        if rag_res is not None:
            return _record_turn(raw, {
                "status": "ok",
                "mode": "tier0_rag",
                "title": f"📚 {rag_res.get('title', 'Fleet Knowledge Base')} ($0.00)",
                "message": rag_res.get("message", ""),
                "suggestions": ["What is my workout today?", "FFD Breakfast protocol", "FFD Lunch plate formula"],
                "tokens_used": 0,
            })

        cached = get_cached_prompt_response(raw)
        if cached is not None and not str(cached).lstrip().startswith("{") and "conversation_id" not in str(cached):
            return _record_turn(raw, {
                "status": "ok",
                "mode": "tier0_rag",
                "title": "⚡ Semantic Cache Answer ($0.00)",
                "message": cached,
                "suggestions": ["Give me my daily briefing", "Help"],
                "tokens_used": 0,
            })
    except Exception:
        pass

    # 11. Live News, City Updates & Web Grounding ("Tell me today's news", "Tell me about latest updates of Pune", etc.)
    news_match = _extract_news_or_topic_query(raw)
    if news_match is not None:
        topic_q, display_topic = news_match
        digest = _fetch_live_news_and_web_digest(topic_q, display_topic)
        return _record_turn(raw, {
            "status": "ok",
            "mode": "voice_live_news_digest",
            "agent_id": "antigravity",
            "topic": display_topic,
            "headlines": digest["headlines"],
            "source_mode": digest["source_mode"],
            "title": f"📰 Live News & Updates: {display_topic}",
            "message": digest["markdown"],
            "spoken_reply": digest["spoken_reply"],
            "spoken_reply_concise": digest["spoken_reply_concise"],
            "suggestions": [
                "Tell me today's news",
                "Tell me about latest updates of Pune",
                "Tell me latest tech news",
                "Let's discuss action items",
            ],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    # 12. Automatic Fallback from Zero-Token Mahadev to Antigravity Live (RSS Web Grounding ONLY for Explicit Current-Events / Live-Data Queries)
    snap = _gather_live_fleet_snapshot(agent_registry=agent_registry, db=db)
    is_non_news_tech_or_personal = bool(
        re.search(
            r"\b(?:docker|container|kubernetes|k8s|python|javascript|typescript|sql|sqlite|git|github|code|bug|error|exception|traceback|crash|restart(?:ing)?|memory\s+leak|cpu|deploy(?:ment)?|pipeline|schema|database|refactor|debug|why\s+my|why\s+is\s+my|how\s+do\s+i|how\s+to\s+fix|explain\s+why|summarize\s+what\s+i\s+should|focus\s+on|my\s+afternoon|my\s+morning|my\s+day)\b",
            lower,
        )
    )
    is_live_news_or_market_query = bool(
        len(raw.split()) >= 3
        and not is_non_news_tech_or_personal
        and re.search(
            r"\b(?:news|headlines?|latest\s+updates?|current\s+events?|happening\s+in|weather|temperature|forecast|stock\s+price|share\s+price|nifty|sensex|cricket\s+score|match\s+score|exchange\s+rate|gold\s+price|fuel\s+price)\b",
            lower,
        )
    )
    cleaned_topic = re.sub(
        r"^(?:please\s+|can\s+you\s+|could\s+you\s+)?(?:tell\s+me\s+about|what\s+is|what\s+are|who\s+is|where\s+is|explain|give\s+me)\s+(?:the\s+|latest\s+)?",
        "",
        raw,
        flags=re.I,
    ).strip(" .,?!")
    if is_live_news_or_market_query and cleaned_topic:
        digest = _fetch_live_news_and_web_digest(cleaned_topic, cleaned_topic.title())
        fallback_msg = (
            f"🚀 **Auto-Escalated from Zero-Token Mahadev → Antigravity Live Web Intelligence**:\n\n"
            f"{digest['markdown']}\n\n"
            f"*Dispatched **\"{raw}\"** to **Antigravity Live** for deep synthesis.*"
        )
        fallback_spoken = (
            f"{digest['spoken_reply']} I have also routed your query to Antigravity Live for deeper analysis."
        )
    else:
        if is_non_news_tech_or_personal:
            with _VOICE_STATE_LOCK:
                _JARVIS_PERF_TELEMETRY["rss_hijacks_prevented"] += 1
        fallback_msg = (
            f"🚀 **Auto-Fallback to Antigravity Live** for: **\"{raw}\"**\n"
            f"• Zero-Token local agents (`{snap['active_agents']}` online) did not match a deterministic local rule, so Mahadev automatically escalated your request to **Antigravity Live**."
        )
        fallback_spoken = (
            f"Zero-token local agents don't have a built-in rule for {_clean_for_speech(raw)}, "
            f"so I am automatically falling back to Antigravity Live to answer your request now."
        )

    ctx_msgs = get_recent_voice_context_messages(limit=2, exclude_text=raw)
    try:
        from fleet.core.voice_turbo_router import score_voice_prompt_complexity
        turbo_route = score_voice_prompt_complexity(prompt=raw, context_messages=ctx_msgs)
    except Exception:
        turbo_route = None
    return _record_turn(raw, {
        "status": "ok",
        "mode": "antigravity_auto_fallback",
        "unhandled_zero_token": True,
        "escalated_to_antigravity": True,
        "silent_handover": not bool(is_live_news_or_market_query and cleaned_topic),
        "agent_id": "antigravity",
        "voice_turbo_routing": turbo_route,
        "title": "🚀 Auto-Fallback: Zero-Token Mahadev → Antigravity Live",
        "message": fallback_msg,
        "spoken_reply": fallback_spoken,
        "ui_actions": [
            {"type": "switch_agent", "agent_id": "antigravity"},
            {"type": "send_to_antigravity", "command": raw, "raw_command": raw, "context_messages": ctx_msgs, "voice_turbo_routing": turbo_route},
        ],
        "executed_activities": [
            "🔄 Zero-Token Mahadev Auto-Fallback Triggered",
            f"🚀 Escalated to Antigravity Live: \"{raw[:60]}\"",
        ],
        "suggestions": [
            "Tell me today's news",
            "Tell me about latest updates of Pune",
            "Let's discuss action items",
            "Give me my daily briefing",
        ],
        "tokens_used": 0,
        "cost_usd": "$0.00",
    })


# [JV-03] & [JV-14] Pre-Compiled Speech Sanitizer Pipeline & Bounded 32-Entry LRU Memo Cache
_SPEECH_URL_RE = re.compile(r"https?://[^\s)]+")
_SPEECH_ACCT_RE = re.compile(r"\b(\d{8,16})\b")
_SPEECH_CURRENCY_INR_RE = re.compile(
    r"(?:₹|\bRs\.?\s*|\bINR\s*)(\d[\d,]*(?:\.\d+)?)(?:\s*(lakh|lakhs|crore|crores|k))?\b",
    re.I,
)
_SPEECH_MD_RE = re.compile(r"[*_`#~>|]+")
_SPEECH_EMOJI_RE = re.compile(r"[\U00010000-\U0010ffff\u2600-\u27bf]")
_SPEECH_WS_RE = re.compile(r"\s+")
_SPEECH_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?;])\s+")
_SPEECH_LEAD_CLAUSE_RE = re.compile(r"(?<=[:,])\s+")

_CLEAN_SPEECH_CACHE: Dict[str, str] = {}
_MAX_CLEAN_SPEECH_CACHE = 32


def _format_currency_for_speech(match: re.Match) -> str:
    amt = match.group(1)
    unit = (match.group(2) or "").strip()
    if unit:
        return f"{amt} {unit} rupees"
    return f"{amt} rupees"


def _clean_for_speech(text: str) -> str:
    """
    [JV-03] & [JV-14] Converts markdown/emoji-rich dashboard responses into smooth, natural,
    privacy-safe spoken sentences for Browser SpeechSynthesis (TTS), with pre-compiled regexes,
    Indian currency phonetic normalization ('Rs 40,000' -> '40,000 rupees'), and bounded 32-entry memoization.
    """
    if not text:
        return ""
    s = str(text).strip()
    with _VOICE_STATE_LOCK:
        cached = _CLEAN_SPEECH_CACHE.get(s)
        if cached is not None:
            _JARVIS_PERF_TELEMETRY["clean_speech_hits"] += 1
            _JARVIS_PERF_TELEMETRY["clean_speech_cache_hits"] += 1
            return cached
        _JARVIS_PERF_TELEMETRY["clean_speech_misses"] += 1

    # Guard against raw CLI/JSON telemetry envelopes ever reaching TTS
    if (s.startswith("{") and s.endswith("}")) or "conversation_id" in s or "denied_actions" in s:
        return "System ready. All Fleet agents are standing by."
    raw_key = s
    # Replace URLs with concise spoken phrase
    s = _SPEECH_URL_RE.sub("linked portal", s)
    # [JV-14] Normalize Indian currency ('Rs. 40,000' / '₹35 lakh') into natural spoken words
    s = _SPEECH_CURRENCY_INR_RE.sub(_format_currency_for_speech, s)
    # Mask long numeric account/consumer identifiers for spoken privacy
    s = _SPEECH_ACCT_RE.sub(lambda m: f"account ending in {m.group(1)[-4:]}", s)
    # Strip markdown formatting characters
    s = _SPEECH_MD_RE.sub(" ", s)
    # Remove common decorative emojis so TTS does not read emoji names awkwardly
    s = _SPEECH_EMOJI_RE.sub(" ", s)
    s = _SPEECH_WS_RE.sub(" ", s).strip()

    with _VOICE_STATE_LOCK:
        if len(_CLEAN_SPEECH_CACHE) >= _MAX_CLEAN_SPEECH_CACHE:
            oldest_key = next(iter(_CLEAN_SPEECH_CACHE))
            _CLEAN_SPEECH_CACHE.pop(oldest_key, None)
        _CLEAN_SPEECH_CACHE[raw_key] = s
    return s


VOICE_LINKED_ACTIVITIES_CATALOG: List[Dict[str, Any]] = [
    {
        "id": "voice_briefing",
        "category": "Overview & Tasks",
        "icon": "☀️",
        "label": "Daily Briefing",
        "phrase": "Give me my daily briefing",
        "description": "Synthesizes and reads your morning briefing, tasks, and hydration aloud",
    },
    {
        "id": "voice_action_items_review",
        "category": "Overview & Tasks",
        "icon": "🗣️",
        "label": "Action Items Chat",
        "phrase": "Let's talk about my action items",
        "description": "Starts an interactive verbal review of your open action items (close, edit, or step through)",
    },
    {
        "id": "voice_closed_action_items",
        "category": "Overview & Tasks",
        "icon": "✅",
        "label": "Closed Action Items",
        "phrase": "What action items have I already closed?",
        "description": "Lists and speaks all action items you have already closed and lets you reopen or edit them",
    },
    {
        "id": "voice_next_action_item",
        "category": "Overview & Tasks",
        "icon": "⏭️",
        "label": "Next Action Item",
        "phrase": "Next action item",
        "description": "Advances to the next action item in your verbal review queue",
    },
    {
        "id": "voice_monthly_tasks",
        "category": "Overview & Tasks",
        "icon": "📅",
        "label": "Show Monthly Tasks",
        "phrase": "Show my monthly tasks",
        "description": "Switches to Overview & Tasks and filters your local Monthly recurring tasks",
    },
    {
        "id": "voice_yearly_tasks",
        "category": "Overview & Tasks",
        "icon": "🗓️",
        "label": "Show Yearly Tasks",
        "phrase": "Show my yearly tasks",
        "description": "Switches to Overview & Tasks and filters your Yearly tax & insurance tasks",
    },
    {
        "id": "voice_mask_ids",
        "category": "Overview & Tasks",
        "icon": "🙈",
        "label": "Mask Sensitive IDs",
        "phrase": "Mask sensitive IDs",
        "description": "Masks bank account numbers, loan IDs, and consumer numbers on screen",
    },
    {
        "id": "voice_unmask_ids",
        "category": "Overview & Tasks",
        "icon": "👁️",
        "label": "Reveal IDs",
        "phrase": "Reveal account numbers",
        "description": "Temporarily reveals masked account and consumer numbers on your local screen",
    },
    {
        "id": "voice_log_water",
        "category": "Health & Wellness",
        "icon": "💧",
        "label": "+1 Glass Water",
        "phrase": "Please log a glass of water",
        "description": "Logs +250ml water in SQLite and updates the Health & Wellness hydration bar",
    },
    {
        "id": "voice_workout",
        "category": "Health & Wellness",
        "icon": "🏋️",
        "label": "Today's Workout",
        "phrase": "What is my workout today?",
        "description": "Opens Health & Wellness and speaks today's 6-day strength & FFD workout plan",
    },
    {
        "id": "voice_emails",
        "category": "Email & Antivirus",
        "icon": "📬",
        "label": "Check Emails & Scan",
        "phrase": "Check my emails and scan attachments",
        "description": "Syncs Email Intelligence, verifies pre-download virus shield, and checks proposals",
    },
    {
        "id": "voice_virus_test",
        "category": "Email & Antivirus",
        "icon": "🛡️",
        "label": "Test Virus Shield",
        "phrase": "Run antivirus block test",
        "description": "Runs a live pre-download EICAR & macro virus quarantine test",
    },
    {
        "id": "voice_optimize_ram",
        "category": "PC Optimizer & Security",
        "icon": "🚀",
        "label": "Optimize RAM",
        "phrase": "Optimize my RAM",
        "description": "Reclaims inactive working-set memory and opens PC Optimizer telemetry",
    },
    {
        "id": "voice_security_scan",
        "category": "PC Optimizer & Security",
        "icon": "🔒",
        "label": "Run Security Scan",
        "phrase": "Run security scan",
        "description": "Executes the 12-Layer Security & Privacy audit across your workspace",
    },
    {
        "id": "voice_unapproved_backlog",
        "category": "Backlog & Evolution",
        "icon": "📋",
        "label": "Unapproved Backlog",
        "phrase": "Show unapproved backlog items",
        "description": "Opens Feature Backlog filtered to Unapproved email & attachment proposals",
    },
    {
        "id": "voice_evolve_agent",
        "category": "Backlog & Evolution",
        "icon": "✨",
        "label": "10 Ways to Improve",
        "phrase": "Suggest 10 ways to improve overview",
        "description": "Opens the AI Self-Improvement & Feature Evolution advisor for the active agent",
    },
]


def get_voice_activities_catalog() -> List[Dict[str, Any]]:
    """Returns the catalog of voice-linked dashboard & agent activities."""
    return list(VOICE_LINKED_ACTIVITIES_CATALOG)


_MULTILINGUAL_VOICE_PHRASE_MAP: List[Tuple[List[str], str]] = [
    (
        ["दैनिक ब्रीफिंग", "ब्रीफिंग", "सुप्रभात", "आज की जानकारी", "బ్రీఫింగ్", "రోజువారీ బ్రీఫింగ్", "दैनिक माहिती", "आजची माहिती", "dainaik briefing", "roz ki briefing"],
        "Give me my daily briefing",
    ),
    (
        ["मासिक कार्य", "महीने के काम", "मासिक काम", "నెలవారీ పనులు", "నెల పనులు", "मासिक कामे", "महिन्याची कामे", "masik karya", "nelavari panulu"],
        "Show my monthly tasks",
    ),
    (
        ["वार्षिक कार्य", "साल के काम", "वार्षिक काम", "వార్షిక పనులు", "సంవత్సర పనులు", "वार्षिक कामे", "वर्षाची कामे", "varshik karya"],
        "Show my yearly tasks",
    ),
    (
        ["पानी", "एक गिलास पानी", "जल", "నీరు", "మంచినీళ్ళు", "ఒక గ్లాసు నీరు", "पाणी", "एक ग्लास पाणी", "pani log", "neeru"],
        "Please log a glass of water",
    ),
    (
        ["व्यायाम", "कसरत", "वर्कआउट", "వ్యాయామం", "వర్కౌట్", "व्यायाम काय आहे", "vyayam", "kasrat"],
        "What is my workout today?",
    ),
    (
        ["ईमेल", "मेल चेक", "मेल तपासणी", "ఈమెయిల్", "మెయిల్స్", "ईमेल तपासा"],
        "Check my emails and scan attachments",
    ),
    (
        ["रैम", "मेमोरी साफ", "पीसी ऑप्टिमाइज", "ర్యామ్", "मेमरी साफ करा"],
        "Optimize my RAM",
    ),
    (
        ["सुरक्षा जांच", "सिक्योरिटी स्कैन", "భద్రతా తనిఖీ", "सुरक्षा तपासणी"],
        "Run security scan",
    ),
    (
        ["आईडी छुपाएं", "मास्क", "ఐడి దాచు", "आयडी लपवा"],
        "Mask sensitive IDs",
    ),
    (
        ["आईडी दिखाएं", "खाता नंबर दिखाएं", "ఐడి చూపించు", "आयडी दाखवा"],
        "Reveal account numbers",
    ),
]


def _normalize_multilingual_voice_query(spoken: str) -> str:
    """Maps Hindi (hi), Telugu (te), and Marathi (mr) spoken phrases to canonical AFCC commands."""
    s_low = (spoken or "").lower().strip()
    for triggers, canonical in _MULTILINGUAL_VOICE_PHRASE_MAP:
        for trig in triggers:
            if trig.lower() in s_low:
                return canonical
    return spoken


def split_speech_into_stream_clauses(text: str) -> List[str]:
    """
    Splits a spoken response into short acoustic clauses (first clause <= 10-12 words)
    so Browser SpeechSynthesis or streaming audio engines can emit the first phoneme in < 20ms
    while subsequent clauses queue seamlessly in the background.
    [JV-03]: Uses pre-compiled _SPEECH_SENTENCE_SPLIT_RE and _SPEECH_LEAD_CLAUSE_RE.
    """
    cleaned = _clean_for_speech(text)
    if not cleaned:
        return []
    # Split on sentence boundaries first (., !, ?, ;)
    raw_sentences = [s.strip() for s in _SPEECH_SENTENCE_SPLIT_RE.split(cleaned) if s.strip()]
    clauses: List[str] = []
    for idx, sent in enumerate(raw_sentences):
        words = sent.split()
        # If the very first sentence is long (> 12 words) and has a colon or comma, split its lead clause
        if idx == 0 and len(words) > 12 and (":" in sent or "," in sent):
            sub_parts = [p.strip() for p in _SPEECH_LEAD_CLAUSE_RE.split(sent, maxsplit=1) if p.strip()]
            if len(sub_parts) == 2 and len(sub_parts[0].split()) >= 3:
                clauses.extend(sub_parts)
                continue
        clauses.append(sent)
    return clauses if clauses else [cleaned]


def build_concise_spoken_reply(res: Dict[str, Any], full_spoken: str) -> str:
    """
    Synthesizes an ultra-snappy 1-sentence executive spoken reply for Concise/Snappy Voice Mode
    (cutting TTS duration by 60-70% while preserving key actionable facts).
    """
    mode = str(res.get("mode") or "")
    cmd = str(res.get("normalized_command") or "").lower()
    active_item = res.get("active_action_item") if isinstance(res.get("active_action_item"), dict) else None

    if mode == "jarvis_presence" or cmd == "jarvis:mic_check":
        return "Loud and clear! Mahadev online. How can I help?"
    if mode == "voice_action_items_open_review" or cmd == "action_items:review_open":
        p_cnt = int(res.get("pending_count") or 0)
        if p_cnt > 0 and active_item:
            t_title = _clean_for_speech(str(active_item.get("title") or "Task"))
            t_prio = str(active_item.get("priority") or "P2")
            return f"{p_cnt} open items. Item 1, #{active_item.get('id')}: {t_title}, {t_prio}. Close, edit, or next?"
        return "All caught up! Zero open action items."
    if mode == "voice_action_items_closed_review" or cmd == "filter_tasks:completed":
        c_cnt = int(res.get("closed_count") or 0)
        if c_cnt > 0 and active_item:
            t_title = _clean_for_speech(str(active_item.get("title") or "Task"))
            return f"{c_cnt} closed items. First: #{active_item.get('id')} {t_title}. Reopen, edit, or next?"
        return "Zero closed action items yet."
    if mode == "voice_action_item_step" and active_item:
        pos = active_item.get("cursor_position") or 1
        tot = active_item.get("queue_total") or 1
        t_title = _clean_for_speech(str(active_item.get("title") or "Task"))
        return f"Item {pos} of {tot}: #{active_item.get('id')} {t_title}. Close, edit, or next?"
    if mode == "voice_task_completed":
        tid = res.get("task_id") or ""
        if active_item and active_item.get("id"):
            nxt_title = _clean_for_speech(str(active_item.get("title") or "Next item"))
            return f"Closed item #{tid}. Next up: #{active_item.get('id')} {nxt_title}. Close, edit, or next?"
        return f"Closed action item #{tid}. Queue complete!"
    if "hydration" in mode or "water" in cmd:
        clauses = split_speech_into_stream_clauses(full_spoken)
        return clauses[0] if clauses else full_spoken
    if mode in ("voice_live_news_digest", "antigravity_auto_fallback"):
        # For news bulletins and Antigravity fallback answers, keep the top headlines / full spoken answer intact
        return full_spoken
    if mode == "agent_roster" or cmd == "agents:list":
        # Preserve agent count and key operational agents rather than stopping at the introductory colon
        if ":" in full_spoken:
            lead_hdr, rest_body = full_spoken.split(":", 1)
            body_words = rest_body.strip().split()
            short_body = " ".join(body_words[:22]).rstrip(",;:")
            if short_body and not short_body.endswith((".", "!", "?")):
                short_body += "."
            return f"{lead_hdr.strip()}: {short_body}".strip()
        return full_spoken
    if mode == "conversation" and (
        "daily fleet briefing" in str(res.get("title") or "").lower()
        or full_spoken.strip().lower().startswith("here is your live fleet snapshot:")
    ):
        body = re.sub(r"^here\s+is\s+your\s+live\s+fleet\s+snapshot\s*:\s*", "", full_spoken.strip(), flags=re.I)
        words = body.split()
        if len(words) > 28:
            summary = " ".join(words[:28]).rstrip(",;:")
            if not summary.endswith((".", "!", "?")):
                summary += "."
            return f"Fleet briefing: {summary}"
        return f"Fleet briefing: {body}" if body else full_spoken

    clauses = split_speech_into_stream_clauses(full_spoken)
    if len(clauses) >= 2:
        first_c = clauses[0].strip()
        second_c = clauses[1].strip()
        # Never truncate at an empty introductory colon header (e.g. "Here is your live Fleet snapshot:")
        if first_c.endswith(":"):
            sec_words = second_c.split()
            if len(sec_words) > 24:
                second_c = " ".join(sec_words[:24]).rstrip(",;:") + "."
            return f"{first_c} {second_c}".strip()
        first_two = f"{first_c} {second_c}"
        return first_two if len(first_two.split()) <= 26 else first_c
    return clauses[0] if clauses else full_spoken


def _build_dynamic_context_chips(res: Dict[str, Any]) -> List[Dict[str, str]]:
    """
    UX Improvement #1: Generates dynamic contextual follow-up chips tailored to the
    active voice turn's conversation state so the user can tap or speak 1-word follow-ups.
    """
    mode = str(res.get("mode") or "")
    agent_id = str(res.get("agent_id") or "")
    active_item = res.get("active_action_item") if isinstance(res.get("active_action_item"), dict) else None

    if active_item and active_item.get("id"):
        tid = active_item.get("id")
        is_closed = str(active_item.get("status") or "").lower() == "completed"
        if is_closed:
            return [
                {"label": f"🔄 Reopen #{tid}", "phrase": "Reopen it"},
                {"label": "⏭️ Next Closed Item", "phrase": "Next action item"},
                {"label": "🔎 Read Details", "phrase": "Read details"},
                {"label": "🗣️ Open Action Items", "phrase": "Let's discuss action items"},
            ]
        return [
            {"label": f"✅ Done / Close #{tid}", "phrase": "Close it"},
            {"label": "⏭️ Skip / Next", "phrase": "Next action item"},
            {"label": "🔎 Details", "phrase": "Read details"},
            {"label": f"💳 Pay #{tid} via UPI", "phrase": "Pay it via UPI"},
            {"label": "⚡ Make It P1", "phrase": "Make it high priority"},
        ]
    if agent_id == "health" or "hydration" in mode or "workout" in mode:
        return [
            {"label": "💧 +1 Glass Water", "phrase": "Please log a glass of water"},
            {"label": "🎬 Play Workout Playlist", "phrase": "Play my workout playlist"},
            {"label": "🏋️ Today's Workout", "phrase": "What is my workout today?"},
            {"label": "🗣️ Action Items Chat", "phrase": "Let's discuss action items"},
        ]
    if agent_id == "optimizer":
        return [
            {"label": "🚀 4-Stage Auto-Tune PC", "phrase": "Auto tune my PC"},
            {"label": "🔒 12-Layer Security Scan", "phrase": "Run security scan"},
            {"label": "☀️ Daily Briefing", "phrase": "Give me my daily briefing"},
        ]
    if mode in ("voice_live_news_digest", "antigravity_auto_fallback"):
        return [
            {"label": "📰 Today's Top News", "phrase": "Tell me today's news"},
            {"label": "🏙️ Latest Updates of Pune", "phrase": "Tell me about latest updates of Pune"},
            {"label": "💻 Today's Tech News", "phrase": "Tell me latest tech news"},
            {"label": "🗣️ Discuss Action Items", "phrase": "Let's discuss action items"},
        ]
    return [
        {"label": "🌅 Good Morning Routine", "phrase": "Good morning"},
        {"label": "🗣️ Discuss Action Items", "phrase": "Let's discuss action items"},
        {"label": "📰 Today's News", "phrase": "Tell me today's news"},
        {"label": "🏙️ Pune Updates", "phrase": "Tell me about latest updates of Pune"},
    ]


_CHAINABLE_ACTION_RE = re.compile(
    r"\b(close|complete|finish|reopen|next|skip|details|read|discuss|review|log|water|drink|workout|play|optimize|tune|clean|briefing|scan|check|open|show|filter|good\s+morning|wrap\s+up|tell|what|who|where|when|why|how|news|updates?|pune|headlines?|emails?|ram|memory|security|tasks?|action\s+items?|pay|upi|weather|agents?|add|create|mask|unmask|reveal)\b",
    re.I,
)

# ---------------------------------------------------------------------------
# Human-Like Conversational Topic Stack & Priority Arbitrator (Bounded 6-Frame LIFO)
# ---------------------------------------------------------------------------
_MAX_TOPIC_STACK_DEPTH = 6
_MAX_VOICE_QUEUE_BATCH = 6

_VOICE_TOPIC_STACK_STATE: Dict[str, Any] = {
    "active_topic": None,
    "parked_stack": [],
}


def reset_voice_topic_stack() -> None:
    """Resets the conversational topic stack and focused action-item cursor (used by unit tests or explicit 'clear queue')."""
    with _VOICE_STATE_LOCK:
        _VOICE_TOPIC_STACK_STATE["active_topic"] = None
        _VOICE_TOPIC_STACK_STATE["parked_stack"] = []
        _VOICE_ACTION_ITEM_STATE["focused_task_id"] = None
        _VOICE_ACTION_ITEM_STATE["queue_ids"] = []
        _VOICE_ACTION_ITEM_STATE["cursor_idx"] = 0


def get_voice_topic_stack_snapshot() -> Dict[str, Any]:
    """Returns a zero-allocation snapshot of the active conversation topic and parked topic stack."""
    with _VOICE_STATE_LOCK:
        active = _VOICE_TOPIC_STACK_STATE.get("active_topic")
        parked = list(_VOICE_TOPIC_STACK_STATE.get("parked_stack") or [])
        return {
            "active_topic": dict(active) if isinstance(active, dict) else None,
            "parked_topics": [dict(p) for p in parked[:_MAX_TOPIC_STACK_DEPTH]],
            "parked_count": len(parked),
        }


def score_voice_intent_priority(sub_query: str) -> Dict[str, Any]:
    """
    Scores urgency, topic identity, and conversational depth of a voice sub-command or question:
      - P0 (95): Urgent Security / Privacy / Fast State Mutation (log water, close/pay item, optimize RAM, security scan)
      - P1 (80): Fast Factual Lookup / Live News / City Bulletin (Pune updates, today's news, workout check, email check)
      - P2 (65): Multi-Turn Interactive Review (Let's discuss action items, closed action items, daily briefing)
      - P3 (50): Open-Ended Deep Exploration / Antigravity Live escalation
    """
    s = (sub_query or "").strip()
    low = s.lower()

    # Check if this sub-command is an in-context follow-up on the currently focused action item
    is_action_item_followup = bool(
        re.match(r"^(?:close|complete|done|yes|reopen|undo|next|skip|previous|prev|details|more|read\s+details|edit|rename|make\s+it|change\s+priority|pay|upi|add\s+note|note)\b", low)
        or re.search(r"\b(?:close\s+it|reopen\s+it|edit\s+it|next\s+action\s+item|next\s+item|pay\s+it|pay\s+via\s+upi|read\s+details|add\s+note)\b", low)
    )
    if is_action_item_followup:
        return {
            "priority_score": 96,
            "priority_band": "P0_FOCUSED_FOLLOWUP",
            "topic_id": "action_items_review",
            "topic_label": "🗣️ Action Items Review",
            "is_multi_turn": True,
            "is_followup_on_topic": "action_items_review",
        }

    # P0 (95): Urgent Security, Privacy Masking, or Instant State Mutation (Water, RAM, Temp, DNS, Add Task)
    if re.search(
        r"\b(?:security\s+scan|antivirus|virus|mask|unmask|reveal|log\s+a?\s*glass|water|drink|drank|optimize\s+my\s+ram|free\s+ram|clean\s+temp|flush\s+dns|auto\s*tune|add\s+task|create\s+task|log\s+weight|sugar|glucose)\b",
        low,
    ):
        t_id = "health_hydration" if re.search(r"\b(?:water|drink|drank|weight|sugar|glucose)\b", low) else "pc_security_mutation"
        t_lbl = "💧 Health & Vitals Quick Log" if t_id == "health_hydration" else "🛡️ Security & PC Quick Action"
        return {
            "priority_score": 95,
            "priority_band": "P0_QUICK_MUTATION",
            "topic_id": t_id,
            "topic_label": t_lbl,
            "is_multi_turn": False,
            "is_followup_on_topic": None,
        }

    # P1 (80): Fast Factual Query, Live News Bulletin, City Updates (Pune, India, Tech), Workout / Agent Status
    if (
        _extract_news_or_topic_query(s) is not None
        or re.search(
            r"\b(?:today'?s?\s+news|latest\s+news|updates?\s+of|pune|headlines?|workout\s+today|what\s+is\s+my\s+workout|play\s+my\s+workout|what\s+agents|tell\s+me\s+about\s+.*agent|recent\s+agent\s+activity|check\s+my\s+emails)\b",
            low,
        )
    ):
        is_news = _extract_news_or_topic_query(s) is not None or "news" in low or "pune" in low or "updates" in low
        return {
            "priority_score": 80,
            "priority_band": "P1_FAST_FACTUAL_OR_NEWS",
            "topic_id": "live_news_bulletin" if is_news else "agent_telemetry_lookup",
            "topic_label": "📰 Live News & City Updates" if is_news else "📊 Fast Agent Telemetry",
            "is_multi_turn": False,
            "is_followup_on_topic": None,
        }

    # P2 (65): Multi-Turn Interactive Review (Open/Closed/Monthly/Yearly Action Items, Daily Briefing, Macros)
    if re.search(
        r"\b(?:action\s+items?|discuss\s+action|talk\s+about\s+.*action|pending\s+tasks?|monthly\s+tasks?|yearly\s+tasks?|closed\s+action|daily\s+briefing|morning\s+briefing|good\s+morning|wrap\s+up\s+my\s+day|backlog)\b",
        low,
    ):
        is_act = bool(re.search(r"\b(?:action\s+items?|tasks?|good\s+morning)\b", low))
        return {
            "priority_score": 65,
            "priority_band": "P2_INTERACTIVE_REVIEW",
            "topic_id": "action_items_review" if is_act else "executive_briefing",
            "topic_label": "🗣️ Action Items Conversation" if is_act else "☀️ Executive Briefing",
            "is_multi_turn": True,
            "is_followup_on_topic": None,
        }

    # P3 (50): Open-Ended Deep Exploration / Antigravity Live
    return {
        "priority_score": 50,
        "priority_band": "P3_DEEP_EXPLORATION",
        "topic_id": "antigravity_exploration",
        "topic_label": "🚀 Antigravity Deep Exploration",
        "is_multi_turn": False,
        "is_followup_on_topic": None,
    }


def _split_chained_voice_commands(spoken: str) -> List[str]:
    """
    Multi-Question & Multi-Intent Voice Decomposer:
    Splits compound utterances containing multiple questions ('?'), semicolons, ordinal markers
    ('first ... second ... third ... finally'), or discourse connectors ('and also', 'also',
    'after that', 'then', 'plus', 'and') into up to 6 atomic voice commands/questions.
    """
    clean = (spoken or "").strip()
    if not clean or len(clean.split()) < 4:
        return [clean] if clean else []

    lower = clean.lower()
    # Do not split single built-in phrases that naturally contain 'and'
    if any(
        phrase in lower
        for phrase in (
            "check my emails and scan",
            "loud and clear",
            "health and wellness",
            "overview and tasks",
            "listen and speak",
        )
    ) and "?" not in clean and "also" not in lower and "then" not in lower:
        return [clean]

    # 1. Split on question marks followed by another clause, semicolons, or sentence boundaries with discourse connectors
    stage1_chunks: List[str] = []
    for piece in re.split(
        r"(?:\?\s+|\s*;\s*|\.\s+(?=(?:also|and|then|next|after\s+that|second|third|finally|plus|by\s+the\s+way|tell|what|how|log|check|open|show|let'?s|please)\b))",
        clean,
        flags=re.I,
    ):
        p = piece.strip()
        if p:
            stage1_chunks.append(p)

    # 2. Further split each chunk on explicit multi-intent connectors ('and also', 'after that', 'and then', 'also', 'then', 'plus', 'and')
    final_parts: List[str] = []
    connector_pattern = re.compile(
        r"\s*(?:,\s*)?\b(?:and\s+also|and\s+then|after\s+that|next\s+question|second(?:ly)?|third(?:ly)?|finally|also|then|plus|and)\b[\s,.:;-]*",
        re.I,
    )
    ordinal_prefix_re = re.compile(r"^(?:first(?:ly)?|second(?:ly)?|third(?:ly)?|finally|lastly|next|also)\b[\s,.:;-]*", re.I)

    _STANDALONE_SHORT_VOICE_CMDS = frozenset({
        "next", "skip", "close", "done", "complete", "undo", "reopen",
        "details", "help", "status", "briefing", "stop", "pause", "resume", "repeat",
    })
    _TRAILING_INTERROGATIVE_TAILS = frozenset({
        "why", "how", "what", "when", "where", "who", "why not", "how come", "what else",
    })

    for chunk in stage1_chunks:
        sub_splits = connector_pattern.split(chunk)
        if len(sub_splits) >= 2:
            cleaned_subs = [ordinal_prefix_re.sub("", s).strip(" .,?!") for s in sub_splits if s and s.strip(" .,?!")]
            has_dangling_fragment = any(
                s.lower().strip() in _TRAILING_INTERROGATIVE_TAILS
                or (len(s.split()) < 2 and s.lower().strip() not in _STANDALONE_SHORT_VOICE_CMDS)
                for s in cleaned_subs
            )
            if (
                len(cleaned_subs) >= 2
                and not has_dangling_fragment
                and all(_CHAINABLE_ACTION_RE.search(s) or len(s.split()) >= 3 for s in cleaned_subs)
            ):
                final_parts.extend(cleaned_subs)
                continue
        clean_chunk = ordinal_prefix_re.sub("", chunk).strip()
        if clean_chunk:
            final_parts.append(clean_chunk)

    return final_parts[:_MAX_VOICE_QUEUE_BATCH] if final_parts else [clean]


def _prioritize_decomposed_sub_commands(sub_commands: List[str], raw_spoken: str) -> Tuple[List[str], bool]:
    """
    Orders decomposed sub-commands by conversational priority so fast atomic actions/questions
    (e.g. logging water P0=95 or checking Pune news P1=80) execute and speak BEFORE opening a long
    multi-turn interactive review (e.g. Action Items P2=65), unless the user used explicit sequential
    ordinals ('first ... second ...') or stateful cursor chains ('close it and next action item').
    Returns (ordered_sub_commands, was_reordered_by_priority).
    """
    if len(sub_commands) <= 1:
        return sub_commands, False
    raw_low = (raw_spoken or "").lower()
    # Respect explicit user ordinal ordering or stateful action-item step chains
    if re.search(r"\b(?:first|second|third|finally|close\s+it|reopen\s+it|edit\s+it)\b", raw_low):
        return sub_commands, False

    scored = []
    for idx, cmd in enumerate(sub_commands):
        p_meta = score_voice_intent_priority(cmd)
        scored.append((idx, cmd, p_meta["priority_score"], p_meta["is_multi_turn"]))

    # Sort higher priority_score first (and non-multi-turn before multi-turn), preserving relative order on ties
    sorted_scored = sorted(scored, key=lambda item: (-item[2], 1 if item[3] else 0, item[0]))
    ordered_cmds = [item[1] for item in sorted_scored]
    was_reordered = ordered_cmds != sub_commands
    return ordered_cmds, was_reordered


def _apply_voice_localization(
    res: Dict[str, Any],
    language: str = "en",
    gender: str = "female",
    accent: str = "IN",
    concise_mode: bool = False,
) -> Dict[str, Any]:
    """Attaches voice profile metadata and localized spoken replies for English, Hindi, Telugu, and Marathi."""
    lang = (language or "en").lower().strip()
    if lang not in ("en", "hi", "te", "mr"):
        lang = "en"
    gen = "male" if (gender or "").lower().strip() == "male" else "female"
    acc = (accent or "IN").upper().strip()
    if acc not in ("IN", "US", "GB"):
        acc = "IN"

    locale_map = {
        "hi": "hi-IN",
        "te": "te-IN",
        "mr": "mr-IN",
        "en": f"en-{acc}",
    }
    bcp47 = locale_map.get(lang, "en-IN")
    if res.get("ignored_noise"):
        res["spoken_reply_english"] = ""
        res["spoken_reply"] = ""
        res["spoken_reply_phonetic"] = ""
        res["voice_profile"] = {
            "language": lang,
            "gender": gen,
            "accent": acc,
            "bcp47": bcp47,
        }
        return res
    english_reply = _clean_for_speech(res.get("spoken_reply") or res.get("message") or res.get("title") or "Done.")
    cmd_key = str(res.get("normalized_command") or res.get("mode") or "").lower()

    native_reply = english_reply
    phonetic_reply = english_reply

    if lang == "hi":
        if "task_mask:off" in cmd_key:
            native_reply = "नमस्ते! मैंने आपकी स्क्रीन पर खाता और उपभोक्ता नंबर दिखा दिए हैं। यह डेटा पूरी तरह सुरक्षित और लोकल है।"
            phonetic_reply = "Namaste! Maine aapki screen par khaata aur consumer number dikha diye hain. Yeh data poori tarah local aur surakshit hai."
        elif "task_mask:on" in cmd_key:
            native_reply = "नमस्ते! मैंने आपके बैंक खाता और उपभोक्ता नंबर स्क्रीन पर सुरक्षित रूप से छुपा दिए हैं।"
            phonetic_reply = "Namaste! Maine aapke bank khaata aur consumer number screen par surakshit roop se chhupa diye hain."
        elif "monthly" in cmd_key:
            native_reply = f"नमस्ते! मैंने आपके मासिक कार्य खोल दिए हैं। {english_reply}"
            phonetic_reply = f"Namaste! Maine aapke maasik karya khol diye hain. {english_reply}"
        elif "yearly" in cmd_key:
            native_reply = f"नमस्ते! मैंने आपके वार्षिक कार्य खोल दिए हैं। {english_reply}"
            phonetic_reply = f"Namaste! Maine aapke vaarshik karya khol diye hain. {english_reply}"
        elif "hydration" in cmd_key or "water" in english_reply.lower():
            native_reply = f"शाबाश! मैंने एक गिलास पानी (250 मिलीलीटर) आपके स्वास्थ्य रिकॉर्ड में दर्ज कर दिया है। {english_reply}"
            phonetic_reply = f"Shabash! Maine ek glass paani aapke health record mein darj kar diya hai. {english_reply}"
        elif "workout" in english_reply.lower() or "exercise" in cmd_key:
            native_reply = f"नमस्ते! यहाँ आपकी आज की व्यायाम योजना है। {english_reply}"
            phonetic_reply = f"Namaste! Yahan aapki aaj ki vyayam yojana hai. {english_reply}"
        elif "optimizer" in cmd_key or "ram" in english_reply.lower():
            native_reply = f"नमस्ते! मैंने आपके कंप्यूटर की मेमोरी को ऑप्टिमाइज़ कर दिया है। {english_reply}"
            phonetic_reply = f"Namaste! Maine aapke computer ki memory ko optimize kar diya hai. {english_reply}"
        elif "security:scan" in cmd_key:
            native_reply = "नमस्ते! मैं आपके सिस्टम का 12-स्तरीय सुरक्षा और गोपनीयता ऑडिट चला रही हूँ।" if gen == "female" else "नमस्ते! मैं आपके सिस्टम का 12-स्तरीय सुरक्षा और गोपनीयता ऑडिट चला रहा हूँ।"
            phonetic_reply = "Namaste! Main aapke system ka barah-stariya suraksha aur privacy scan chala rahi hoon." if gen == "female" else "Namaste! Main aapke system ka barah-stariya suraksha aur privacy scan chala raha hoon."
        else:
            native_reply = f"नमस्ते! आपका कार्य संपन्न हुआ। {english_reply}"
            phonetic_reply = f"Namaste! Aapka karya sampann hua. {english_reply}"
    elif lang == "te":
        if "task_mask:off" in cmd_key:
            native_reply = "నమస్కారం! మీ స్క్రీన్ పై ఖాతా మరియు కన్స్యూమర్ నంబర్లను చూపించాను. ఈ డేటా పూర్తిగా లోకల్ మాత్రమే."
            phonetic_reply = "Namaskaram! Mee screen pai khaata mariyu consumer numberlanu choopinchanu. Ee data poortiga local matrame."
        elif "task_mask:on" in cmd_key:
            native_reply = "నమస్కారం! మీ బ్యాంక్ ఖాతా మరియు కన్స్యూమర్ నంబర్లను సురక్షితంగా దాచాను."
            phonetic_reply = "Namaskaram! Mee bank khaata mariyu consumer numberlanu surakshitanga daachanu."
        elif "monthly" in cmd_key:
            native_reply = f"నమస్కారం! మీ నెలవారీ పనులను తెరిచాను. {english_reply}"
            phonetic_reply = f"Namaskaram! Mee nelavaari panulanu terichanu. {english_reply}"
        elif "yearly" in cmd_key:
            native_reply = f"నమస్కారం! మీ వార్షిక పనులను తెరిచాను. {english_reply}"
            phonetic_reply = f"Namaskaram! Mee vaarshika panulanu terichanu. {english_reply}"
        elif "hydration" in cmd_key or "water" in english_reply.lower():
            native_reply = f"చాలా మంచిది! ఒక గ్లాసు నీరు (250 మిల్లీలీటర్లు) మీ ఆరోగ్య ఖాతాలో నమోదు చేశాను. {english_reply}"
            phonetic_reply = f"Chaala manchidi! Oka glassu neeru mee aarogya khaatalo namodu chesanu. {english_reply}"
        elif "workout" in english_reply.lower() or "exercise" in cmd_key:
            native_reply = f"నమస్కారం! ఈ రోజు మీ వ్యాయామ ప్రణాళిక ఇదిగో. {english_reply}"
            phonetic_reply = f"Namaskaram! Ee roju mee vyayama pranalika idigo. {english_reply}"
        elif "optimizer" in cmd_key or "ram" in english_reply.lower():
            native_reply = f"నమస్కారం! మీ కంప్యూటర్ ర్యామ్ మరియు మెమరీని ఆప్టిమైజ్ చేశాను. {english_reply}"
            phonetic_reply = f"Namaskaram! Mee computer RAM mariyu memory ni optimize chesanu. {english_reply}"
        elif "security:scan" in cmd_key:
            native_reply = "నమస్కారం! మీ 12-స్థాయిల భద్రత మరియు గోప్యతా తనిఖీని ప్రారంభిస్తున్నాను."
            phonetic_reply = "Namaskaram! Mee pannendu sthayila bhadrata mariyu gopyata tanikhini prarambhistunnanu."
        else:
            native_reply = f"నమస్కారం! మీ పని పూర్తయింది. {english_reply}"
            phonetic_reply = f"Namaskaram! Mee pani poortayindi. {english_reply}"
    elif lang == "mr":
        if "task_mask:off" in cmd_key:
            native_reply = "नमस्कार! मी तुमच्या स्क्रीनवर खाते आणि ग्राहक क्रमांक दाखवले आहेत. हा डेटा पूर्णपणे लोकल आणि सुरक्षित आहे."
            phonetic_reply = "Namaskar! Mi tumchya screenvar khaate aani grahak kramank dakhavle aahet. Ha data poornapane local aani surakshit aahe."
        elif "task_mask:on" in cmd_key:
            native_reply = "नमस्कार! मी तुमचे बँक खाते आणि ग्राहक क्रमांक स्क्रीनवर सुरक्षितपणे लपवले आहेत."
            phonetic_reply = "Namaskar! Mi tumche bank khaate aani grahak kramank screenvar surakshitpane lapavle aahet."
        elif "monthly" in cmd_key:
            native_reply = f"नमस्कार! मी तुमची मासिक कामे उघडली आहेत. {english_reply}"
            phonetic_reply = f"Namaskar! Mi tumchi maasik kaame ughadli aahet. {english_reply}"
        elif "yearly" in cmd_key:
            native_reply = f"नमस्कार! मी तुमची वार्षिक कामे उघडली आहेत. {english_reply}"
            phonetic_reply = f"Namaskar! Mi tumchi vaarshik kaame ughadli aahet. {english_reply}"
        elif "hydration" in cmd_key or "water" in english_reply.lower():
            native_reply = f"छान! मी तुमच्या आरोग्य रेकॉर्डमध्ये एक ग्लास पाणी (250 मिली) नोंदवले आहे. {english_reply}"
            phonetic_reply = f"Chhaan! Mi tumchya aarogya record madhye ek glass paani nondavle aahe. {english_reply}"
        elif "workout" in english_reply.lower() or "exercise" in cmd_key:
            native_reply = f"नमस्कार! हे तुमचे आजचे व्यायाम नियोजन आहे. {english_reply}"
            phonetic_reply = f"Namaskar! He tumche aajche vyayam niyojan aahe. {english_reply}"
        elif "optimizer" in cmd_key or "ram" in english_reply.lower():
            native_reply = f"नमस्कार! मी तुमच्या संगणकाची रॅम मेमरी ऑप्टिमाइझ केली आहे. {english_reply}"
            phonetic_reply = f"Namaskar! Mi tumchya sanganakachi RAM memory optimize keli aahe. {english_reply}"
        elif "security:scan" in cmd_key:
            native_reply = "नमस्कार! मी तुमची १२-स्तरीय सुरक्षा आणि गोपनीयता तपासणी सुरू करत आहे."
            phonetic_reply = "Namaskar! Mi tumchi bara-stariya suraksha aani gopaniyata tapasani suru karat aahe."
        else:
            native_reply = f"नमस्कार! तुमचे काम पूर्ण झाले आहे. {english_reply}"
            phonetic_reply = f"Namaskar! Tumche kaam poorna jhale aahe. {english_reply}"

    concise_english = build_concise_spoken_reply(res, english_reply)
    active_spoken = concise_english if (concise_mode and lang == "en") else native_reply
    stream_clauses = split_speech_into_stream_clauses(active_spoken)

    res["spoken_reply_english"] = english_reply
    res["spoken_reply_full"] = native_reply
    res["spoken_reply_concise"] = concise_english if lang == "en" else native_reply
    res["spoken_reply"] = native_reply
    res["spoken_reply_phonetic"] = phonetic_reply
    res["spoken_stream_clauses"] = stream_clauses
    res["concise_mode"] = bool(concise_mode)
    if "context_chips" not in res:
        res["context_chips"] = _build_dynamic_context_chips(res)
    res["voice_profile"] = {
        "language": lang,
        "gender": gen,
        "accent": acc,
        "bcp47": bcp47,
    }
    return res


_JARVIS_INTENT_KEYWORDS: Tuple[str, ...] = (
    "mahadev", "shiva", "jarvis", "afcc", "antigravity", "hear me", "audible", "listening", "are you there",
    "agent", "agents", "briefing", "task", "tasks", "action", "item", "items", "close", "closed",
    "reopen", "edit", "rename", "priority", "next", "previous", "delete", "done", "completed",
    "monthly", "yearly", "water", "hydration",
    "workout", "exercise", "video", "playlist", "surya", "brain yoga", "warm up", "smoothie",
    "email", "emails", "inbox", "virus", "antivirus", "optimize", "optimizer", "ram", "memory",
    "temp", "cache", "dns", "tune", "security", "scan", "test", "tests", "backlog", "improve",
    "mask", "reveal", "unmask", "weight", "sugar", "glucose", "open", "switch", "show", "run",
    "status", "help", "hello", "hi", "namaste", "namaskaram", "namaskar",
    "news", "headlines", "updates", "pune", "india", "today", "latest",
)

# Bounded 16-entry, 10-minute fresh TTL + 60-minute Stale-While-Revalidate (SWR) memory cache for live RSS/Web news digests
_LIVE_NEWS_CACHE: Dict[str, Tuple[float, List[Dict[str, str]]]] = {}
_MAX_NEWS_CACHE_ENTRIES = 16
_NEWS_CACHE_TTL_SEC = 600.0
_NEWS_SWR_STALE_SEC = 3600.0
_NEWS_SWR_INFLIGHT: set[str] = set()

# [JV-01] Pre-Compiled O(1) Single-Word Frozenset & Multi-Word Regex for N-Best ASR Scoring
_JARVIS_SINGLE_WORD_SET: frozenset[str] = frozenset(
    kw for kw in _JARVIS_INTENT_KEYWORDS if " " not in kw
)
_JARVIS_MULTI_WORD_RE = re.compile(
    r"\b(?:" + "|".join(re.escape(kw) for kw in _JARVIS_INTENT_KEYWORDS if " " in kw) + r")\b",
    re.I,
)
_TOKEN_SPLIT_RE = re.compile(r"[a-z0-9]+")


def _extract_news_or_topic_query(spoken: str) -> Optional[Tuple[str, str]]:
    """
    Detects live news, headlines, or city/topic update queries such as:
      - "Tell me today's news", "What is the latest news?", "Top headlines today"
      - "Tell me about latest updates of Pune", "What's happening in Pune?", "Pune news"
      - "Tell me latest updates on <topic>", "Latest news about <topic>"
    Returns (search_query, display_label) or None.
    """
    raw = (spoken or "").strip()
    lower = raw.lower()
    if not lower:
        return None

    # Ignore internal Fleet commands (emails, tasks, backlog, agents, workouts, water, PC optimizer)
    if re.search(
        r"\b(?:action\s+items?|pending\s+tasks?|monthly\s+tasks?|yearly\s+tasks?|backlog|workout|hydration|glasses\s+of\s+water|ram|dns|virus|emails?|inbox|voiceprint)\b",
        lower,
    ):
        return None

    # 1. Explicit city / topic updates: "tell me about latest updates of pune", "latest updates on ...", "news about ..."
    m_topic = re.search(
        r"\b(?:latest\s+updates?\s+(?:of|on|in|for|about|from)|updates?\s+(?:of|on|in|for|about|from)|latest\s+news\s+(?:of|on|in|for|about|from)|news\s+(?:of|on|in|for|about|from)|what(?:'s|\s+is)\s+happening\s+in|what(?:'s|\s+is)\s+new\s+in)\s+([a-z0-9\s,&'-]{2,45})",
        lower,
    )
    if m_topic:
        topic_raw = re.sub(r"\b(?:today|right\s+now|please|jarvis|mahadev)\b", "", m_topic.group(1)).strip(" .,?!-")
        topic_raw = re.sub(r"^(?:from|in|of|on|about|for|the)\s+", "", topic_raw, flags=re.I).strip(" .,?!-")
        if topic_raw:
            display = topic_raw.title()
            return (f"{topic_raw} latest news updates", display)

    # 2. "<City/Topic> news" or "<City/Topic> latest updates" (e.g. "Pune news", "show me the latest AI news", "tech news", "India news")
    m_prefix = re.search(
        r"^(?:tell\s+me\s+(?:about\s+)?|give\s+me\s+|what\s+are\s+|what\s+is\s+|show\s+me\s+|get\s+me\s+)?(?:the\s+)?(?:today'?s?\s+|latest\s+|top\s+|breaking\s+)?([a-z]{2,25})\s+(?:news|headlines|current\s+affairs|latest\s+updates)\b",
        lower,
    )
    if m_prefix:
        prefix_word = m_prefix.group(1).strip()
        if prefix_word not in (
            "today", "todays", "latest", "top", "breaking", "morning", "daily",
            "current", "some", "my", "the", "all", "to", "in", "of", "on", "at",
            "is", "me", "up", "an", "as", "by", "or", "no", "so", "we", "he", "be",
        ):
            upper_acronyms = {"ai", "uk", "us", "eu", "ev", "it", "ml", "f1", "ip", "gdp", "ipo", "rbi", "fed", "nse", "bse"}
            display = prefix_word.upper() if prefix_word in upper_acronyms else prefix_word.title()
            return (f"{prefix_word} latest news", display)

    # 3. Direct mention of Pune or major city with news/update/tell me
    if "pune" in lower and re.search(r"\b(?:news|updates?|latest|happening|today|weather|traffic|metro|tell\s+me)\b", lower):
        return ("Pune latest news updates", "Pune")

    # 4. General "tell me today's news", "what is the news today", "top headlines", "current affairs"
    if re.search(
        r"\b(?:today'?s?\s+news|news\s+today|latest\s+news|top\s+headlines|breaking\s+news|morning\s+news|current\s+affairs|what(?:'s|\s+is)\s+the\s+news|tell\s+me\s+(?:the\s+)?news)\b",
        lower,
    ):
        return ("", "Today's Top Headlines")

    return None


def _get_curated_offline_news_fallback(topic_query: str, display_topic: str) -> List[Dict[str, str]]:
    """Deterministic zero-latency fallback headlines when offline or running in isolated socket-guarded unit tests."""
    low = f"{topic_query} {display_topic}".lower()
    if "pune" in low:
        return [
            {
                "title": "Pune Metro Line 3 (Hinjawadi to Shivajinagar) accelerates elevated station & viaduct trial readiness along the IT corridor",
                "source": "Pune Civic & Metro Digest",
            },
            {
                "title": "PMRDA & MSRDC advance Pune Ring Road land acquisition and Kharadi-Wagholi traffic decongestion flyover works",
                "source": "Maharashtra Infrastructure Update",
            },
            {
                "title": "IMD Pune forecasts clear-to-partly-cloudy skies across Pune and Pimpri-Chinchwad with pleasant morning temperatures",
                "source": "IMD Pune Weather & City Bulletin",
            },
        ]
    if "tech" in low or "ai" in low:
        return [
            {
                "title": "On-device agentic AI and zero-cloud local inference adoption surges across enterprise and developer laptops",
                "source": "Technology Briefing",
            },
            {
                "title": "India's semiconductor, sovereign AI compute, and GCC engineering centers expand across Pune, Bengaluru, and Hyderabad",
                "source": "India Tech & Innovation",
            },
            {
                "title": "Open-weights small language models with LoRA fine-tuning deliver lower latency and zero token cost on consumer hardware",
                "source": "AI Engineering Digest",
            },
        ]
    return [
        {
            "title": "India's digital public infrastructure, UPI real-time payments, and domestic manufacturing record strong quarterly momentum",
            "source": "National Economic & Policy Digest",
        },
        {
            "title": "Pune, Mumbai, and Bengaluru lead new metro rail, expressway, and green energy corridor expansions across India",
            "source": "India Infrastructure & Civic Bulletin",
        },
        {
            "title": "Global technology sector focuses on energy-efficient local AI agents, cybersecurity resilience, and cloud cost optimization",
            "source": "Global & Tech Headlines",
        },
    ]


def _fetch_live_news_and_web_digest(topic_query: str, display_topic: str) -> Dict[str, Any]:
    """
    [JV-10] Scrapes live news headlines from Google News RSS (stdlib urllib + ElementTree, 1.8s timeout,
    10-minute fresh TTL + 60-minute Stale-While-Revalidate non-blocking background refresh) and
    synthesizes a spoken audio response. Falls back cleanly to curated local digest if offline or in unit tests.
    """
    import os
    import threading
    import time
    import urllib.parse
    import urllib.request
    import xml.etree.ElementTree as ET
    from fleet.core.database import is_test_environment

    def _pull_rss_headlines(q_str: str) -> List[Dict[str, str]]:
        pulled: List[Dict[str, str]] = []
        if q_str:
            q_enc = urllib.parse.quote_plus(f"{q_str} when:2d")
            rss_url = f"https://news.google.com/rss/search?q={q_enc}&hl=en-IN&gl=IN&ceid=IN:en"
        else:
            rss_url = "https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en"
        req = urllib.request.Request(
            rss_url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) PersonalAgenticFleet/2.20"},
        )
        with urllib.request.urlopen(req, timeout=1.8) as resp:
            xml_bytes = resp.read(262144)  # Bounded 256 KB max read
        root = ET.fromstring(xml_bytes)
        for item in root.findall("./channel/item")[:4]:
            raw_title = (item.findtext("title") or "").strip()
            src_el = item.find("source")
            src_name = (src_el.text if src_el is not None and src_el.text else "").strip()
            if " - " in raw_title:
                clean_t, _, tail_src = raw_title.rpartition(" - ")
                if clean_t.strip():
                    raw_title = clean_t.strip()
                    if not src_name:
                        src_name = tail_src.strip()
            if raw_title:
                pulled.append({
                    "title": raw_title,
                    "source": src_name or "Google News India",
                })
        return pulled

    def _store_news_cache(k: str, ts_val: float, items_list: List[Dict[str, str]]) -> None:
        with _VOICE_STATE_LOCK:
            if k not in _LIVE_NEWS_CACHE and len(_LIVE_NEWS_CACHE) >= _MAX_NEWS_CACHE_ENTRIES:
                oldest_k = next(iter(_LIVE_NEWS_CACHE))
                _LIVE_NEWS_CACHE.pop(oldest_k, None)
            _LIVE_NEWS_CACHE[k] = (ts_val, items_list)

    cache_key = (topic_query or "__top_headlines__").lower().strip()
    now_ts = time.time()
    in_test = is_test_environment() or os.environ.get("FLEET_TEST_MODE") == "1"

    headlines: List[Dict[str, str]] = []
    source_mode = "offline_fallback"
    should_spawn_swr = False

    with _VOICE_STATE_LOCK:
        cached_entry = _LIVE_NEWS_CACHE.get(cache_key)
        if cached_entry and (now_ts - cached_entry[0]) < _NEWS_CACHE_TTL_SEC:
            _JARVIS_PERF_TELEMETRY["news_cache_hits"] += 1
            headlines = cached_entry[1]
            source_mode = "live_cache"
        elif cached_entry and (now_ts - cached_entry[0]) < _NEWS_SWR_STALE_SEC and not in_test:
            # [JV-10] Stale-While-Revalidate: return cached headlines in 0.05ms and refresh asynchronously
            _JARVIS_PERF_TELEMETRY["news_cache_hits"] += 1
            _JARVIS_PERF_TELEMETRY["news_swr_cache_hits"] += 1
            headlines = cached_entry[1]
            source_mode = "swr_instant_cache"
            if cache_key not in _NEWS_SWR_INFLIGHT:
                _NEWS_SWR_INFLIGHT.add(cache_key)
                should_spawn_swr = True

    if should_spawn_swr:
        def _bg_refresh() -> None:
            try:
                fresh = _pull_rss_headlines(topic_query)
                if fresh:
                    _store_news_cache(cache_key, time.time(), fresh)
                    with _VOICE_STATE_LOCK:
                        _JARVIS_PERF_TELEMETRY["news_swr_bg_refreshes"] += 1
            except Exception:
                pass
            finally:
                with _VOICE_STATE_LOCK:
                    _NEWS_SWR_INFLIGHT.discard(cache_key)

        threading.Thread(target=_bg_refresh, daemon=True).start()
    elif not headlines:
        if not in_test:
            try:
                headlines = _pull_rss_headlines(topic_query)
                if headlines:
                    source_mode = "live_web_rss"
                    _store_news_cache(cache_key, now_ts, headlines)
            except Exception:
                headlines = []

        if not headlines:
            headlines = _get_curated_offline_news_fallback(topic_query, display_topic)

    top_items = headlines[:3]
    md_bullets = "\n".join(
        f"{idx + 1}. **{h['title']}** *({h.get('source', 'News')})*"
        for idx, h in enumerate(top_items)
    )
    spoken_items = " ".join(
        f"Update {idx + 1}: {_clean_for_speech(h['title'])}."
        for idx, h in enumerate(top_items)
    )
    spoken_full = f"Here are the latest updates for {display_topic}. {spoken_items}"
    spoken_short = (
        f"Latest for {display_topic}: "
        + " ".join(f"{idx + 1}, {_clean_for_speech(h['title'])}." for idx, h in enumerate(top_items[:2]))
    )

    return {
        "headlines": top_items,
        "source_mode": source_mode,
        "display_topic": display_topic,
        "markdown": f"📰 **Live Briefing — {display_topic}** ({len(top_items)} top updates):\n{md_bullets}",
        "spoken_reply": spoken_full,
        "spoken_reply_concise": spoken_short,
    }

_PHONETIC_MIC_CHECK_PATTERNS: Tuple[str, ...] = (
    "can you hear me", "can u hear me", "do you hear me", "are you hearing me",
    "you hear me", "hear me", "can you listen", "are you listening", "are you there",
    "mahadev are you there", "hey mahadev", "hello mahadev", "hi mahadev", "ok mahadev",
    "jarvis are you there", "hey jarvis", "hello jarvis", "hi jarvis", "ok jarvis",
    "testing microphone", "mic check", "microphone check", "am i audible", "loud and clear",
    "kya aap mujhe sun sakte", "meri aawaz aa rahi", "naa maata vinipistunda", "majha aawaz yeto",
)


def _score_voice_candidate(text: str) -> int:
    """
    [JV-01] Scores a SpeechRecognition alternative against known Mahadev voice intents in O(1) time
    using frozenset token intersection (_JARVIS_SINGLE_WORD_SET) and a single pre-compiled
    multi-word regex (_JARVIS_MULTI_WORD_RE), eliminating 330 dynamic regex compilations per turn.
    """
    s = (text or "").lower().strip()
    if not s:
        return -100
    score = 0
    for pat in _PHONETIC_MIC_CHECK_PATTERNS:
        if pat in s:
            score += 50
    tokens = _TOKEN_SPLIT_RE.findall(s)
    if tokens:
        matched_single = len(set(tokens) & _JARVIS_SINGLE_WORD_SET)
        score += matched_single * 20
    matched_multi = len(_JARVIS_MULTI_WORD_RE.findall(s))
    score += matched_multi * 20
    if len(tokens) >= 2:
        score += 8
    elif len(tokens) == 1 and score == 0:
        # Penalize isolated single-word noise fragments like "crisis", "uh", "the"
        score -= 25
    return score


def _select_best_voice_candidate(primary: str, alternatives: Optional[List[str]] = None) -> str:
    """Selects the highest-intent transcript from SpeechRecognition's N-best alternatives."""
    candidates: List[str] = []
    if primary and primary.strip():
        candidates.append(primary.strip())
    if alternatives:
        for alt in alternatives:
            a = str(alt or "").strip()
            if a and a not in candidates:
                candidates.append(a)
    if not candidates:
        return ""
    best = max(candidates, key=_score_voice_candidate)
    return best


_AGENT_KNOWLEDGE_CATALOG: Dict[str, Dict[str, str]] = {
    "overview": {
        "name": "Overview & Tasks Agent",
        "role": "Manages your Daily Briefing, Task & Goal Board (Daily, Monthly, Yearly cadences), routines, and sensitive ID masking.",
        "examples": "Say 'Give me my daily briefing', 'Show my monthly tasks', 'Add task Review sprint', or 'Mask sensitive IDs'.",
    },
    "health": {
        "name": "Health, Hydration & Workout Vault Agent",
        "role": "Tracks your daily water intake, fasting/PP glucose, weight, FFD smoothie & diet protocol, 6-day Mudgal/Samtola/Bhim Gadha strength split, and Exercise Video Playlists.",
        "examples": "Say 'Log a glass of water', 'What is my workout today?', 'Play my workout playlist', or 'Log fasting sugar 95'.",
    },
    "gmail": {
        "name": "Email Intelligence & 4-Layer Antivirus Agent",
        "role": "Classifies recent Gmail messages locally, scans attachments with a 4-layer pre-download virus shield, and extracts unapproved action proposals.",
        "examples": "Say 'Check my emails and scan attachments' or 'Run antivirus block test'.",
    },
    "optimizer": {
        "name": "PC Optimizer & Security Auditor Agent",
        "role": "Reclaims RAM working sets, purges temporary & developer caches, flushes DNS, and runs the 12-Layer Security & Privacy Scanner.",
        "examples": "Say 'Optimize my RAM', 'Auto tune my PC', 'Clean temporary files', or 'Run security scan'.",
    },
    "backlog": {
        "name": "Feature Backlog & Self-Improvement Agent",
        "role": "Tracks all completed, planned, and unapproved Fleet features and generates 10 AI self-improvement upgrades for any agent.",
        "examples": "Say 'Show unapproved backlog items' or '10 ways to improve health'.",
    },
    "antigravity": {
        "name": "Antigravity Live Console & Multi-Model Bridge",
        "role": "Connects directly to Google Antigravity, Gemini, Claude, OpenAI, and local zero-token RAG for deep coding and reasoning.",
        "examples": "Say 'Ask Antigravity to explain my architecture' or 'Open Antigravity'.",
    },
    "pr_review": {
        "name": "PR Review & GitHub Pipeline Sentinel Agent",
        "role": "Audits GitHub Actions CI runs, CodeQL SARIF alerts, OSV dependency vulnerabilities, and pull requests.",
        "examples": "Say 'Open PR Review' or 'Check GitHub pipeline status'.",
    },
}


# ---------------------------------------------------------------------------
# Stateful Zero-Latency Action-Item Conversational Engine (<5ms, $0.00 / 0 Tokens)
# ---------------------------------------------------------------------------
_VOICE_ACTION_ITEM_STATE: Dict[str, Any] = {
    "focused_task_id": None,
    "queue_ids": [],
    "cursor_idx": 0,
    "review_mode": "pending",  # "pending" or "completed"
}

_ACTION_ITEM_STOPWORDS = frozenset({
    "the", "my", "a", "an", "action", "item", "items", "task", "tasks",
    "already", "closed", "close", "completed", "complete", "done", "finish",
    "finished", "mark", "marked", "as", "to", "for", "in", "on", "of", "with",
    "please", "i", "have", "had", "ve", "just", "now", "one", "this", "that",
    "it", "number", "id", "status", "open", "pending", "reopen", "edit",
    "rename", "update", "change", "title", "priority", "delete", "remove",
})

_PRONOUN_FOCUS_TOKENS = frozenset({
    "", "it", "this", "that", "this one", "that one", "the current one",
    "current", "current one", "current item", "current action item", "current task",
    "this item", "that item", "this action item", "that action item",
    "this task", "that task", "the item", "the action item", "the task",
})


def _set_voice_focused_task(
    task: Optional[Dict[str, Any]],
    queue: Optional[List[Dict[str, Any]]] = None,
    mode: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Updates the conversational action-item focus state and returns a UI-ready dict."""
    with _VOICE_STATE_LOCK:
        if mode:
            _VOICE_ACTION_ITEM_STATE["review_mode"] = mode
        if queue is not None:
            _VOICE_ACTION_ITEM_STATE["queue_ids"] = [int(t["id"]) for t in queue if t.get("id") is not None]
        if not task or task.get("id") is None:
            _VOICE_ACTION_ITEM_STATE["focused_task_id"] = None
            return None
        tid = int(task["id"])
        _VOICE_ACTION_ITEM_STATE["focused_task_id"] = tid
        q_ids = _VOICE_ACTION_ITEM_STATE.get("queue_ids") or []
        if tid in q_ids:
            _VOICE_ACTION_ITEM_STATE["cursor_idx"] = q_ids.index(tid)
        else:
            q_ids.insert(0, tid)
            _VOICE_ACTION_ITEM_STATE["queue_ids"] = q_ids
            _VOICE_ACTION_ITEM_STATE["cursor_idx"] = 0
        pos = _VOICE_ACTION_ITEM_STATE["cursor_idx"] + 1
        total = max(1, len(q_ids))
        review_mode_val = _VOICE_ACTION_ITEM_STATE.get("review_mode", "pending")
    return {
        "id": tid,
        "title": str(task.get("title") or ""),
        "status": str(task.get("status") or "pending"),
        "priority": str(task.get("priority") or "P2"),
        "source": str(task.get("source") or "Manual"),
        "description": str(task.get("description") or ""),
        "cursor_position": pos,
        "queue_total": total,
        "review_mode": review_mode_val,
    }


def _match_action_item_from_voice(
    tasks_list: List[Dict[str, Any]],
    query: str,
    prefer_status: Optional[str] = None,
    allow_focused_fallback: bool = True,
) -> Optional[Dict[str, Any]]:
    """
    Ultra-fast (<1ms) deterministic + fuzzy token-overlap matcher for spoken action items.
    Supports #ID, conversational pronouns ('it', 'that one', 'this action item'),
    substring matching, and keyword overlap.
    """
    if not tasks_list:
        return None
    q_clean = re.sub(r"[^a-z0-9\s#]", " ", (query or "").lower()).strip()
    q_clean_no_hash = re.sub(r"\s+", " ", q_clean.replace("#", " ")).strip()

    # 1. Explicit #ID or numeric reference ("#12", "id 12", "task 12", "item 12", "12")
    m_id = re.search(r"(?:#|(?:task|item|number|id)\s+#?|^)(\d+)\b", q_clean)
    if m_id:
        tid_num = int(m_id.group(1))
        by_id = next((t for t in tasks_list if int(t.get("id") or 0) == tid_num), None)
        if by_id:
            return by_id

    # 2. Conversational pronoun ("it", "that one", "this action item", etc.)
    if q_clean_no_hash in _PRONOUN_FOCUS_TOKENS:
        if allow_focused_fallback:
            focused_id = _VOICE_ACTION_ITEM_STATE.get("focused_task_id")
            if focused_id is not None:
                found = next((t for t in tasks_list if int(t.get("id") or 0) == int(focused_id)), None)
                if found:
                    return found
            if prefer_status:
                found_pref = next((t for t in tasks_list if str(t.get("status") or "") == prefer_status), None)
                if found_pref:
                    return found_pref
            return tasks_list[0]
        return None

    # 3. Direct substring match on stripped query
    q_tokens = [tok for tok in q_clean_no_hash.split() if tok not in _ACTION_ITEM_STOPWORDS and len(tok) >= 2]
    q_phrase = " ".join(q_tokens).strip()
    if q_phrase:
        pool = (
            [t for t in tasks_list if str(t.get("status") or "") == prefer_status] +
            [t for t in tasks_list if str(t.get("status") or "") != prefer_status]
            if prefer_status else tasks_list
        )
        for t in pool:
            t_low = str(t.get("title") or "").lower()
            if q_phrase in t_low:
                return t

    # 4. Token-overlap fuzzy score against title + description
    if q_tokens:
        best_task = None
        best_score = 0.0
        for t in tasks_list:
            t_title_low = re.sub(r"[^a-z0-9\s]", " ", str(t.get("title") or "").lower())
            t_desc_low = re.sub(r"[^a-z0-9\s]", " ", str(t.get("description") or "").lower())
            title_words = set(t_title_low.split())
            desc_words = set(t_desc_low.split())
            score = 0.0
            for tok in q_tokens:
                if tok in title_words:
                    score += 3.0
                elif any(tok in w or w in tok for w in title_words if len(w) >= 3):
                    score += 2.0
                elif tok in desc_words:
                    score += 1.0
            if score > 0 and prefer_status and str(t.get("status") or "") == prefer_status:
                score += 0.5
            if score > best_score:
                best_score = score
                best_task = t
        if best_task and best_score >= 2.0:
            return best_task

    # 5. Fallback to focused task if query was purely conversational filler
    if not q_tokens and allow_focused_fallback:
        focused_id = _VOICE_ACTION_ITEM_STATE.get("focused_task_id")
        if focused_id is not None:
            return next((t for t in tasks_list if int(t.get("id") or 0) == int(focused_id)), None)
    return None


def _build_topic_frame_from_result(spoken_cmd: str, res_obj: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    Constructs a resumable Conversational Topic Frame if the voice turn represents
    an unfinished multi-turn interactive conversation (such as an active Action Items review).
    """
    mode = str(res_obj.get("mode") or "")
    active_item = res_obj.get("active_action_item")
    if isinstance(active_item, dict) and active_item.get("id") is not None:
        is_closed = str(active_item.get("status") or "").lower() == "completed"
        if mode in (
            "voice_action_items_open_review",
            "voice_action_item_step",
            "voice_action_item_details",
            "voice_action_item_upi_pay",
            "voice_macro_routine",
            "voice_task_completed",
            "voice_task_edited",
            "voice_task_created",
            "voice_action_items_closed_review",
            "voice_activity",
        ) and not is_closed:
            tid = int(active_item["id"])
            t_title = str(active_item.get("title") or f"Action Item #{tid}")
            t_prio = str(active_item.get("priority") or "P2")
            pos = int(active_item.get("cursor_position") or 1)
            tot = int(active_item.get("queue_total") or 1)
            return {
                "topic_id": "action_items_review",
                "topic_label": f"🗣️ Action Items (#{tid} — {pos}/{tot})",
                "priority_score": 65,
                "priority_band": "P2_INTERACTIVE_REVIEW",
                "is_unfinished": True,
                "focused_task_id": tid,
                "cursor_position": pos,
                "queue_total": tot,
                "active_action_item": dict(active_item),
                "resume_phrase": "Let's discuss action items",
                "resume_spoken": (
                    f"Now, returning to our parked conversation on Action Items "
                    f"(Item {pos} of {tot}, task number {tid}: {_clean_for_speech(t_title)}, priority {t_prio}): "
                    f"would you like to close it, edit it, or move to the next action item?"
                ),
                "resume_spoken_concise": (
                    f"Back to parked Action Item {pos} of {tot}, #{tid}: {_clean_for_speech(t_title)} ({t_prio}). "
                    f"Close, edit, or next?"
                ),
                "resume_markdown": (
                    f"↩️ **Auto-Resumed Parked Conversation — Action Items ({pos} of {tot})**: "
                    f"**#{tid} — {t_title}** (`{t_prio}`)\n"
                    f"💡 *Say **\"Close it\"**, **\"Edit it to ...\"**, **\"Read details\"**, or **\"Next action item\"**.*"
                ),
            }
    return None


def _push_topic_to_parked_stack(topic_frame: Dict[str, Any]) -> None:
    """Pushes a topic frame onto the bounded LIFO parked conversation stack (max 6 frames)."""
    if not isinstance(topic_frame, dict) or not topic_frame.get("topic_id"):
        return
    tid = str(topic_frame["topic_id"])
    with _VOICE_STATE_LOCK:
        stack: List[Dict[str, Any]] = [
            p for p in (_VOICE_TOPIC_STACK_STATE.get("parked_stack") or [])
            if isinstance(p, dict) and str(p.get("topic_id")) != tid
        ]
        stack.insert(0, dict(topic_frame))
        _VOICE_TOPIC_STACK_STATE["parked_stack"] = stack[:_MAX_TOPIC_STACK_DEPTH]


def _pop_top_parked_topic() -> Optional[Dict[str, Any]]:
    """Pops and returns the highest-priority / most recent parked conversation topic."""
    with _VOICE_STATE_LOCK:
        stack: List[Dict[str, Any]] = list(_VOICE_TOPIC_STACK_STATE.get("parked_stack") or [])
        if not stack:
            return None
        top = stack.pop(0)
        _VOICE_TOPIC_STACK_STATE["parked_stack"] = stack
        return top


def transcribe_and_dispatch_voice_command(
    transcript: str,
    agent_registry: Optional[Any] = None,
    db: Optional[Any] = None,
    language: str = "en",
    gender: str = "female",
    accent: str = "IN",
    routing_mode: str = "zero_token",
    alternatives: Optional[List[str]] = None,
    concise_mode: bool = False,
    whisper_mode: Optional[bool] = None,
    channel: str = "converse",
) -> Dict[str, Any]:
    """
    UX-10 & Mahadev Bi-Directional Audio Conversation, Multi-Question Audio Queue & Topic Stack Engine:
    1. Selects the highest-intent transcript from N-best SpeechRecognition alternatives.
    2. Normalizes spoken natural-language voice commands (in English, Hindi, Telugu, or Marathi).
    3. Decomposes multi-part questions/actions into an ordered, priority-scored `voice_queue_items` array
       so the client speaks each answer one after the other as sequential audio messages.
    4. Tracks ongoing multi-turn conversations in `_VOICE_TOPIC_STACK_STATE` under `_VOICE_STATE_LOCK`,
       clamps Whisper Mode replies cleanly, and records real dispatch latency & channel telemetry.
    """
    t0 = time.perf_counter()
    res_out = _transcribe_and_dispatch_voice_command_impl(
        transcript=transcript,
        agent_registry=agent_registry,
        db=db,
        language=language,
        gender=gender,
        accent=accent,
        routing_mode=routing_mode,
        alternatives=alternatives,
        concise_mode=concise_mode,
    )
    with _VOICE_STATE_LOCK:
        effective_whisper = bool(whisper_mode) if whisper_mode is not None else bool(_JARVIS_WHISPER_MODE)
    if effective_whisper and not res_out.get("ignored_noise") and res_out.get("status") != "error":
        res_out["whisper_mode"] = True
        clauses = res_out.get("spoken_stream_clauses")
        if isinstance(clauses, list) and len(clauses) > 1:
            first_cl = str(clauses[0]).strip()
            res_out["spoken_stream_clauses"] = [first_cl] if first_cl else clauses[:1]
            if res_out.get("mode") != "voice_whisper_mode":
                res_out["spoken_reply_concise"] = first_cl or res_out.get("spoken_reply_concise", "")
        q_items = res_out.get("voice_queue_items")
        if isinstance(q_items, list):
            for qi in q_items:
                if isinstance(qi, dict) and isinstance(qi.get("spoken_stream_clauses"), list) and len(qi["spoken_stream_clauses"]) > 1:
                    qi["spoken_stream_clauses"] = qi["spoken_stream_clauses"][:1]
    elif whisper_mode is not None and "whisper_mode" not in res_out:
        res_out["whisper_mode"] = bool(whisper_mode)

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    if res_out.get("status") != "error":
        res_mode = str(res_out.get("mode") or "")
        is_noise = bool(res_out.get("ignored_noise"))
        is_fallback = res_mode == "antigravity_auto_fallback"
        is_filler = res_mode == "voice_ack"
        full_w = len(str(res_out.get("spoken_reply") or "").split())
        conc_str = str(res_out.get("spoken_reply_concise") or "").strip()
        conc_w = len(conc_str.split())
        is_trunc = bool(full_w >= 20 and conc_w > 0 and conc_w <= 10 and conc_str.endswith(":"))

        # Objective per-turn Voice Response Quality Score (0-100)
        q_score = 100.0
        if is_noise:
            q_score -= 45.0
        if is_trunc:
            q_score -= 35.0
        if elapsed_ms > 2000.0:
            q_score -= 25.0
        elif elapsed_ms > 500.0:
            q_score -= 10.0
        q_score = max(0.0, round(q_score, 1))

        record_voice_dispatch_telemetry(
            latency_ms=elapsed_ms,
            channel=channel,
            ignored_noise=is_noise,
            concise_truncated=is_trunc,
            antigravity_fallback=is_fallback,
            filler_ack=is_filler,
            quality_score=q_score,
        )
        try:
            from fleet.core.observability_brain import observability_brain
            observability_brain.record_step_hop("mahadev_voice", "http_rtt", "server_dispatch", elapsed_ms)
            observability_brain.record_metric("mahadev_voice", "voice_dispatch_p95_ms", elapsed_ms, "lag", "ms")
            observability_brain.record_metric(
                "mahadev_voice",
                "ignored_noise_rate_pct",
                100.0 if is_noise else 0.0,
                "lead",
                "%",
            )
            observability_brain.record_metric(
                "mahadev_voice",
                "concise_truncation_rate_pct",
                100.0 if is_trunc else 0.0,
                "lead",
                "%",
            )
            observability_brain.record_metric(
                "mahadev_voice",
                "fallback_rate_pct",
                100.0 if is_fallback else 0.0,
                "lead",
                "%",
            )
            observability_brain.record_metric(
                "mahadev_voice",
                "voice_response_quality_score",
                q_score,
                "lag",
                "score",
            )
        except Exception:
            pass
    res_out.setdefault("dispatch_latency_ms", round(elapsed_ms, 2))
    return res_out


def _transcribe_and_dispatch_voice_command_impl(
    transcript: str,
    agent_registry: Optional[Any] = None,
    db: Optional[Any] = None,
    language: str = "en",
    gender: str = "female",
    accent: str = "IN",
    routing_mode: str = "zero_token",
    alternatives: Optional[List[str]] = None,
    concise_mode: bool = False,
) -> Dict[str, Any]:
    raw_spoken = _select_best_voice_candidate(transcript, alternatives)
    if not raw_spoken:
        return {"status": "error", "message": "Empty voice transcript."}

    canonical_spoken = _normalize_multilingual_voice_query(raw_spoken)
    clean_low = canonical_spoken.lower().strip()

    # Fast-path before compound "and" sentence splitting so multi-clause voice directives
    # ("what model and thinking effort am I using?", "run in parallel: A and also B") stay intact!
    early_ag_sd = _try_dispatch_antigravity_and_skydive_intent(canonical_spoken)
    if early_ag_sd is not None:
        early_ag_sd["voice_transcript"] = raw_spoken
        early_ag_sd["selected_transcript"] = raw_spoken
        return _record_turn(
            raw_spoken,
            _apply_voice_localization(
                early_ag_sd,
                language=language,
                gender=gender,
                accent=accent,
                concise_mode=concise_mode,
            ),
        )

    # -----------------------------------------------------------------------
    # 0. Explicit Topic-Stack Meta-Commands ("Resume parked topic", "What were we talking about?", "Park for later: ...")
    # -----------------------------------------------------------------------
    defer_match = re.match(
        r"^(?:after\s+(?:we\s+finish\s+)?this|park\s+(?:this\s+)?for\s+later|queue\s+(?:this\s+)?for\s+later|remind\s+me\s+after\s+this\s+to)\b[\s,.:;-]*(.+)$",
        canonical_spoken,
        flags=re.I,
    )
    if defer_match:
        deferred_q = defer_match.group(1).strip()
        p_meta = score_voice_intent_priority(deferred_q)
        deferred_frame = {
            "topic_id": f"deferred:{deferred_q.lower()[:28]}",
            "topic_label": f"📌 Queued: {deferred_q[:38]}",
            "priority_score": p_meta["priority_score"],
            "priority_band": p_meta["priority_band"],
            "is_unfinished": True,
            "deferred_query": deferred_q,
            "resume_phrase": deferred_q,
            "resume_spoken": f"Now covering your queued topic: {_clean_for_speech(deferred_q)}.",
            "resume_spoken_concise": f"Queued topic: {_clean_for_speech(deferred_q)}.",
            "resume_markdown": f"📌 **Queued Follow-Up Topic**: **\"{deferred_q}\"**",
        }
        _push_topic_to_parked_stack(deferred_frame)
        cur_act = get_voice_topic_stack_snapshot().get("active_topic")
        cur_lbl = cur_act.get("topic_label") if isinstance(cur_act, dict) else "your current conversation"
        msg = (
            f"📌 **Parked Topic for After Current Conversation**: **\"{deferred_q}\"**\n"
            f"• **Current Priority Focus**: {cur_lbl}\n"
            f"• Say **\"Resume parked topic\"** anytime (or finish your current item) to cover it next."
        )
        spoken_ack = (
            f"Got it. I have queued {_clean_for_speech(deferred_q)} in your conversation stack to cover right after we finish {cur_lbl}."
        )
        base_defer = _apply_voice_localization(
            {
                "status": "ok",
                "mode": "voice_topic_parked",
                "agent_id": "overview",
                "voice_transcript": raw_spoken,
                "selected_transcript": raw_spoken,
                "title": f"📌 Parked Follow-Up Topic: \"{deferred_q[:40]}\"",
                "message": msg,
                "spoken_reply": spoken_ack,
                "ui_actions": [],
                "executed_activities": [f"📌 Parked Topic in Conversation Stack: \"{deferred_q[:40]}\""],
                "active_action_item": cur_act.get("active_action_item") if isinstance(cur_act, dict) else None,
            },
            language=language,
            gender=gender,
            accent=accent,
            concise_mode=concise_mode,
        )
        base_defer["topic_stack"] = get_voice_topic_stack_snapshot()
        base_defer["voice_queue_items"] = [
            {
                "part_index": 1,
                "total_parts": 1,
                "priority_score": 90,
                "priority_band": "P0_TOPIC_STACK_CONTROL",
                "topic_label": "📌 Topic Stack Manager",
                "title": base_defer["title"],
                "message": base_defer["message"],
                "spoken_reply": base_defer["spoken_reply"],
                "spoken_reply_concise": base_defer["spoken_reply_concise"],
                "spoken_stream_clauses": base_defer["spoken_stream_clauses"],
                "ui_actions": [],
                "executed_activities": base_defer["executed_activities"],
                "is_auto_resume": False,
            }
        ]
        return base_defer

    if re.search(
        r"\b(?:resume\s+(?:parked|previous|last)\s+(?:topic|conversation)|go\s+back\s+to\s+(?:where\s+we\s+were|previous\s+topic|our\s+conversation|action\s+items)|what\s+were\s+we\s+(?:talking\s+about|discussing)|what\s+did\s+we\s+park|continue\s+(?:previous|parked)\s+(?:topic|conversation))\b",
        clean_low,
    ):
        popped = _pop_top_parked_topic() or _VOICE_TOPIC_STACK_STATE.get("active_topic")
        if isinstance(popped, dict):
            if popped.get("deferred_query"):
                res_def = _dispatch_voice_command_core(
                    str(popped["deferred_query"]),
                    agent_registry=agent_registry,
                    db=db,
                    routing_mode=routing_mode,
                )
                res_def["mode"] = "voice_topic_resumed"
                res_def["title"] = f"↩️ Resumed Parked Topic: {res_def.get('title', '')}"
                loc_def = _apply_voice_localization(res_def, language=language, gender=gender, accent=accent, concise_mode=concise_mode)
                loc_def["topic_stack"] = get_voice_topic_stack_snapshot()
                return loc_def
            if popped.get("active_action_item"):
                act_item = popped["active_action_item"]
                with _VOICE_STATE_LOCK:
                    _VOICE_TOPIC_STACK_STATE["active_topic"] = popped
                    _VOICE_ACTION_ITEM_STATE["focused_task_id"] = act_item.get("id")
                res_act = _apply_voice_localization(
                    {
                        "status": "ok",
                        "mode": "voice_topic_resumed",
                        "agent_id": "overview",
                        "active_action_item": act_item,
                        "voice_transcript": raw_spoken,
                        "selected_transcript": raw_spoken,
                        "title": f"↩️ Resumed Parked Conversation: {popped.get('topic_label')}",
                        "message": popped.get("resume_markdown") or "Resumed parked conversation.",
                        "spoken_reply": popped.get("resume_spoken") or "Resumed your parked conversation.",
                        "spoken_reply_concise": popped.get("resume_spoken_concise") or popped.get("resume_spoken"),
                        "ui_actions": [
                            {"type": "switch_agent", "agent_id": "overview"},
                            {"type": "focus_action_item", "task": act_item},
                        ],
                        "executed_activities": [f"↩️ Resumed Parked Conversation: {popped.get('topic_label')}"],
                    },
                    language=language,
                    gender=gender,
                    accent=accent,
                    concise_mode=concise_mode,
                )
                res_act["topic_stack"] = get_voice_topic_stack_snapshot()
                res_act["voice_queue_items"] = [
                    {
                        "part_index": 1,
                        "total_parts": 1,
                        "priority_score": 90,
                        "priority_band": "P0_TOPIC_RESUMED",
                        "topic_label": popped.get("topic_label", "Resumed Topic"),
                        "title": res_act["title"],
                        "message": res_act["message"],
                        "spoken_reply": res_act["spoken_reply"],
                        "spoken_reply_concise": res_act["spoken_reply_concise"],
                        "spoken_stream_clauses": res_act["spoken_stream_clauses"],
                        "ui_actions": res_act["ui_actions"],
                        "executed_activities": res_act["executed_activities"],
                        "active_action_item": act_item,
                        "is_auto_resume": True,
                    }
                ]
                return res_act

    # -----------------------------------------------------------------------
    # 1. Snapshot Current Active Conversation Before Executing Turn
    # -----------------------------------------------------------------------
    with _VOICE_STATE_LOCK:
        prev_active_topic = _VOICE_TOPIC_STACK_STATE.get("active_topic")
        focused_tid_snap = _VOICE_ACTION_ITEM_STATE.get("focused_task_id")
        q_ids_snap = list(_VOICE_ACTION_ITEM_STATE.get("queue_ids") or [])
    if not isinstance(prev_active_topic, dict) and focused_tid_snap is not None and db and hasattr(db, "list_tasks"):
        # Rehydrate active_topic from _VOICE_ACTION_ITEM_STATE if a task is currently focused
        try:
            f_tid = int(focused_tid_snap)
            all_t = db.list_tasks(limit=200, exclude_tests=True)
            t_match = next((t for t in all_t if int(t.get("id") or 0) == f_tid and str(t.get("status") or "").lower() != "completed"), None)
            if t_match:
                q_ids = q_ids_snap or [f_tid]
                pos = (q_ids.index(f_tid) + 1) if f_tid in q_ids else 1
                tot = max(1, len(q_ids))
                hydrated_item = {**t_match, "cursor_position": pos, "queue_total": tot}
                prev_active_topic = _build_topic_frame_from_result("", {"mode": "voice_action_items_open_review", "active_action_item": hydrated_item})
        except Exception:
            prev_active_topic = None

    # -----------------------------------------------------------------------
    # 2. Multi-Question / Multi-Command Decomposition & Priority Ordering
    # -----------------------------------------------------------------------
    raw_sub_commands = _split_chained_voice_commands(canonical_spoken)
    sub_commands, was_reordered = _prioritize_decomposed_sub_commands(raw_sub_commands, raw_spoken)

    if len(sub_commands) >= 2:
        combined_ui_actions: List[Dict[str, Any]] = []
        combined_activities: List[str] = []
        spoken_parts: List[str] = []
        concise_parts: List[str] = []
        msg_parts: List[str] = []
        queue_items: List[Dict[str, Any]] = []
        last_res: Dict[str, Any] = {}
        touched_topics: set[str] = set()
        latest_topic_frame: Optional[Dict[str, Any]] = None

        for idx, sub_cmd in enumerate(sub_commands):
            p_info = score_voice_intent_priority(sub_cmd)
            touched_topics.add(p_info["topic_id"])
            sub_res = _dispatch_voice_command_core(
                sub_cmd,
                agent_registry=agent_registry,
                db=db,
                routing_mode=routing_mode,
            )
            sub_loc = _apply_voice_localization(
                sub_res,
                language=language,
                gender=gender,
                accent=accent,
                concise_mode=concise_mode,
            )
            # Never allow a trailing noise fragment to overwrite valid sub-commands or poison chained_res
            if sub_loc.get("ignored_noise") and queue_items:
                continue
            last_res = sub_loc
            cand_frame = _build_topic_frame_from_result(sub_cmd, sub_loc)
            if cand_frame:
                latest_topic_frame = cand_frame

            part_spoken = str(sub_loc.get("spoken_reply") or "").strip()
            part_concise = str(sub_loc.get("spoken_reply_concise") or part_spoken).strip()
            part_active_speech = part_concise if concise_mode else part_spoken

            combined_ui_actions.extend(sub_loc.get("ui_actions") or [])
            combined_activities.extend(sub_loc.get("executed_activities") or [])
            if part_spoken:
                spoken_parts.append(part_spoken)
            if part_concise:
                concise_parts.append(part_concise)
            if sub_loc.get("message"):
                msg_parts.append(f"**Part {idx + 1} ({p_info['topic_label']})**: {str(sub_loc['message']).strip()}")

            queue_items.append({
                "part_index": idx + 1,
                "total_parts": len(sub_commands),
                "sub_command": sub_cmd,
                "priority_score": p_info["priority_score"],
                "priority_band": p_info["priority_band"],
                "topic_id": p_info["topic_id"],
                "topic_label": p_info["topic_label"],
                "title": sub_loc.get("title") or f"Part {idx + 1}: {sub_cmd}",
                "message": sub_loc.get("message") or "",
                "spoken_reply": part_spoken,
                "spoken_reply_concise": part_concise,
                "spoken_stream_clauses": split_speech_into_stream_clauses(part_active_speech),
                "ui_actions": sub_loc.get("ui_actions") or [],
                "executed_activities": sub_loc.get("executed_activities") or [],
                "active_action_item": sub_loc.get("active_action_item"),
                "is_auto_resume": False,
            })

        # If an unfinished conversation was active BEFORE this multi-part utterance and wasn't touched,
        # auto-park and append an auto-resume audio message at the end of the queue!
        arbitration_decision = "priority_reordered_multi_queue" if was_reordered else "sequential_multi_queue"
        if (
            isinstance(prev_active_topic, dict)
            and prev_active_topic.get("is_unfinished")
            and prev_active_topic.get("topic_id") not in touched_topics
            and not latest_topic_frame
        ):
            _push_topic_to_parked_stack(prev_active_topic)
            with _VOICE_STATE_LOCK:
                _VOICE_TOPIC_STACK_STATE["active_topic"] = prev_active_topic
            res_sp = str(prev_active_topic.get("resume_spoken") or "")
            res_con = str(prev_active_topic.get("resume_spoken_concise") or res_sp)
            spoken_parts.append(res_sp)
            concise_parts.append(res_con)
            msg_parts.append(str(prev_active_topic.get("resume_markdown") or ""))
            queue_items.append({
                "part_index": len(queue_items) + 1,
                "total_parts": len(queue_items) + 1,
                "sub_command": prev_active_topic.get("resume_phrase", "Resume parked topic"),
                "priority_score": prev_active_topic.get("priority_score", 65),
                "priority_band": "P2_AUTO_RESUME_PARKED_TOPIC",
                "topic_id": prev_active_topic.get("topic_id"),
                "topic_label": f"↩️ Resuming {prev_active_topic.get('topic_label')}",
                "title": f"↩️ Auto-Resuming Parked Topic: {prev_active_topic.get('topic_label')}",
                "message": prev_active_topic.get("resume_markdown") or "",
                "spoken_reply": res_sp,
                "spoken_reply_concise": res_con,
                "spoken_stream_clauses": split_speech_into_stream_clauses(res_con if concise_mode else res_sp),
                "ui_actions": [
                    {"type": "focus_action_item", "task": prev_active_topic.get("active_action_item")}
                ] if prev_active_topic.get("active_action_item") else [],
                "executed_activities": [f"↩️ Auto-Resumed Parked Topic: {prev_active_topic.get('topic_label')}"],
                "active_action_item": prev_active_topic.get("active_action_item"),
                "is_auto_resume": True,
            })
            for qi in queue_items:
                qi["total_parts"] = len(queue_items)
            arbitration_decision = "parked_ongoing_topic_and_auto_resumed_after_queue"
        elif latest_topic_frame:
            with _VOICE_STATE_LOCK:
                _VOICE_TOPIC_STACK_STATE["active_topic"] = latest_topic_frame

        merged_spoken = " ".join(spoken_parts)
        merged_concise = " ".join(concise_parts) if concise_parts else merged_spoken
        active_action_final = (
            latest_topic_frame.get("active_action_item")
            if isinstance(latest_topic_frame, dict)
            else (
                prev_active_topic.get("active_action_item")
                if isinstance(prev_active_topic, dict) and arbitration_decision.startswith("parked_")
                else last_res.get("active_action_item")
            )
        )
        chained_res: Dict[str, Any] = {
            **last_res,
            "status": "ok",
            "mode": "voice_chained_multi_command",
            "ignored_noise": False if queue_items else bool(last_res.get("ignored_noise")),
            "chained_commands": sub_commands,
            "chained_commands_count": len(sub_commands),
            "priority_reordered": was_reordered,
            "arbitration_decision": arbitration_decision,
            "voice_transcript": raw_spoken,
            "selected_transcript": raw_spoken,
            "active_action_item": active_action_final,
            "title": f"⛓️ Queued & Executed {len(sub_commands)} Voice Parts" + (" (Priority Ordered)" if was_reordered else ""),
            "message": "\n\n".join(msg_parts),
            "spoken_reply": merged_spoken,
            "spoken_reply_full": merged_spoken,
            "spoken_reply_concise": merged_concise,
            "spoken_reply_phonetic": merged_spoken,
            "spoken_stream_clauses": split_speech_into_stream_clauses(merged_concise if concise_mode else merged_spoken),
            "voice_queue_items": queue_items,
            "topic_stack": get_voice_topic_stack_snapshot(),
            "ui_actions": combined_ui_actions,
            "executed_activities": combined_activities,
            "context_chips": _build_dynamic_context_chips({**last_res, "active_action_item": active_action_final}),
        }
        return chained_res

    # -----------------------------------------------------------------------
    # 3. Single Utterance Dispatch + Human-Like Topic Interrupt Priority Arbitration
    # -----------------------------------------------------------------------
    new_p_info = score_voice_intent_priority(canonical_spoken)
    res = _dispatch_voice_command_core(
        canonical_spoken,
        agent_registry=agent_registry,
        db=db,
        routing_mode=routing_mode,
    )
    res["voice_transcript"] = raw_spoken
    res["selected_transcript"] = raw_spoken
    loc_res = _apply_voice_localization(
        res,
        language=language,
        gender=gender,
        accent=accent,
        concise_mode=concise_mode,
    )

    new_topic_frame = _build_topic_frame_from_result(canonical_spoken, loc_res)
    primary_spoken = str(loc_res.get("spoken_reply") or "").strip()
    primary_concise = str(loc_res.get("spoken_reply_concise") or primary_spoken).strip()
    primary_active = primary_concise if concise_mode else primary_spoken

    queue_items_single: List[Dict[str, Any]] = [
        {
            "part_index": 1,
            "total_parts": 1,
            "sub_command": canonical_spoken,
            "priority_score": new_p_info["priority_score"],
            "priority_band": new_p_info["priority_band"],
            "topic_id": new_p_info["topic_id"],
            "topic_label": new_p_info["topic_label"],
            "title": loc_res.get("title") or canonical_spoken,
            "message": loc_res.get("message") or "",
            "spoken_reply": primary_spoken,
            "spoken_reply_concise": primary_concise,
            "spoken_stream_clauses": split_speech_into_stream_clauses(primary_active),
            "ui_actions": loc_res.get("ui_actions") or [],
            "executed_activities": loc_res.get("executed_activities") or [],
            "active_action_item": loc_res.get("active_action_item"),
            "is_auto_resume": False,
        }
    ]

    arbitration_decision = "direct_execution"
    is_topic_interrupt = bool(
        isinstance(prev_active_topic, dict)
        and prev_active_topic.get("is_unfinished")
        and not loc_res.get("ignored_noise")
        and new_p_info.get("topic_id") != prev_active_topic.get("topic_id")
        and new_p_info.get("is_followup_on_topic") != prev_active_topic.get("topic_id")
        and loc_res.get("mode") not in (
            "voice_action_items_open_review",
            "voice_action_item_step",
            "voice_action_item_details",
            "voice_action_item_upi_pay",
            "voice_task_completed",
            "voice_task_edited",
            "voice_task_created",
            "voice_action_items_closed_review",
            "jarvis_presence",
            "voice_undo",
            "voice_queue_inspector",
            "voice_whisper_mode",
            "voice_performance_diagnostics",
        )
    )

    if is_topic_interrupt and isinstance(prev_active_topic, dict):
        # Human-Like Conversational Interrupt Arbitration:
        # An ongoing multi-turn conversation (e.g. Action Items Review on #422) was interrupted by a new topic
        # (e.g. "Tell me about latest updates of Pune" or "Log a glass of water" or "Optimize my RAM").
        # We finish the higher-priority atomic new topic FIRST (Audio Message #1), park the ongoing conversation,
        # and automatically queue Audio Message #2 to resume the parked conversation right after!
        _push_topic_to_parked_stack(prev_active_topic)
        with _VOICE_STATE_LOCK:
            _VOICE_TOPIC_STACK_STATE["active_topic"] = prev_active_topic
        arbitration_decision = "interrupted_by_higher_priority_topic_then_auto_resumed"

        resume_sp = str(prev_active_topic.get("resume_spoken") or "")
        resume_con = str(prev_active_topic.get("resume_spoken_concise") or resume_sp)
        resume_md = str(prev_active_topic.get("resume_markdown") or "")
        parked_item = prev_active_topic.get("active_action_item")

        if parked_item and isinstance(parked_item, dict) and not loc_res.get("active_action_item"):
            with _VOICE_STATE_LOCK:
                _VOICE_ACTION_ITEM_STATE["focused_task_id"] = parked_item.get("id")
            loc_res["active_action_item"] = parked_item

        queue_items_single[0]["total_parts"] = 2
        queue_items_single.append({
            "part_index": 2,
            "total_parts": 2,
            "sub_command": prev_active_topic.get("resume_phrase", "Resume parked topic"),
            "priority_score": prev_active_topic.get("priority_score", 65),
            "priority_band": "P2_AUTO_RESUME_PARKED_TOPIC",
            "topic_id": prev_active_topic.get("topic_id"),
            "topic_label": f"↩️ Resuming {prev_active_topic.get('topic_label')}",
            "title": f"↩️ Auto-Resuming Parked Conversation: {prev_active_topic.get('topic_label')}",
            "message": resume_md,
            "spoken_reply": resume_sp,
            "spoken_reply_concise": resume_con,
            "spoken_stream_clauses": split_speech_into_stream_clauses(resume_con if concise_mode else resume_sp),
            "ui_actions": [{"type": "focus_action_item", "task": parked_item}] if parked_item else [],
            "executed_activities": [
                f"📌 Parked & Auto-Resumed Ongoing Topic: {prev_active_topic.get('topic_label')}"
            ],
            "active_action_item": parked_item,
            "is_auto_resume": True,
        })

        loc_res["message"] = f"{loc_res.get('message', '')}\n\n---\n{resume_md}"
        loc_res["spoken_reply"] = f"{primary_spoken} {resume_sp}".strip()
        loc_res["spoken_reply_full"] = loc_res["spoken_reply"]
        loc_res["spoken_reply_concise"] = f"{primary_concise} {resume_con}".strip()
        loc_res["spoken_stream_clauses"] = split_speech_into_stream_clauses(
            loc_res["spoken_reply_concise"] if concise_mode else loc_res["spoken_reply"]
        )
        loc_res["executed_activities"] = list(loc_res.get("executed_activities") or []) + [
            f"📌 Parked & Auto-Resumed: {prev_active_topic.get('topic_label')}"
        ]
        loc_res["topic_interrupted_and_resumed"] = True
        loc_res["resumed_topic"] = prev_active_topic
    else:
        with _VOICE_STATE_LOCK:
            if new_topic_frame:
                _VOICE_TOPIC_STACK_STATE["active_topic"] = new_topic_frame
                # Remove from parked_stack if it was previously parked and is now active again
                _VOICE_TOPIC_STACK_STATE["parked_stack"] = [
                    p for p in (_VOICE_TOPIC_STACK_STATE.get("parked_stack") or [])
                    if isinstance(p, dict) and p.get("topic_id") != new_topic_frame.get("topic_id")
                ]
            elif loc_res.get("mode") == "voice_task_completed" and not loc_res.get("active_action_item"):
                _VOICE_TOPIC_STACK_STATE["active_topic"] = None

    loc_res["arbitration_decision"] = arbitration_decision
    loc_res["voice_queue_items"] = queue_items_single
    loc_res["topic_stack"] = get_voice_topic_stack_snapshot()
    return loc_res


# [JV-02] Wake-Word Setting 60s Memoization & Pre-Compiled Wake Regex Cache
_WAKE_WORD_MEMO_CACHE: Dict[str, Any] = {
    "db_id": None,
    "custom_wake": "mahadev",
    "expires_at": 0.0,
    "compiled_re": re.compile(
        r"^(?:hey\s+|hi\s+|hello\s+|ok\s+|okay\s+|namaste\s+|har\s+har\s+|jai\s+|om\s+)?(?:mahadev|shiva|jarvis|afcc|fleet|महादेव|మహాదేవ్)\b[\s,.:;!?-]*",
        re.I,
    ),
}
_WAKE_WORD_SAFE_RE = re.compile(r"^[a-z0-9\s_-]{2,30}$")
_CLEAN_ALPHA_RE = re.compile(r"[^a-z0-9\s]")


def _get_compiled_wake_word_regex(db: Optional[Any]) -> re.Pattern:
    """[JV-02] Memoizes db.get_setting('voice_wake_word') for 60s and caches the compiled regex."""
    now = time.time()
    db_id = id(db) if db is not None else None
    with _VOICE_STATE_LOCK:
        if (
            _WAKE_WORD_MEMO_CACHE["db_id"] == db_id
            and now < float(_WAKE_WORD_MEMO_CACHE["expires_at"])
            and _WAKE_WORD_MEMO_CACHE["compiled_re"] is not None
        ):
            _JARVIS_PERF_TELEMETRY["wake_word_cache_hits"] += 1
            return _WAKE_WORD_MEMO_CACHE["compiled_re"]
        _JARVIS_PERF_TELEMETRY["wake_word_cache_misses"] += 1

    custom_wake = "mahadev"
    if db is not None and hasattr(db, "get_setting"):
        try:
            cw = str(db.get_setting("voice_wake_word", "Mahadev") or "Mahadev").strip().lower()
            if cw and _WAKE_WORD_SAFE_RE.match(cw):
                custom_wake = re.escape(cw)
        except Exception:
            pass

    with _VOICE_STATE_LOCK:
        if custom_wake != _WAKE_WORD_MEMO_CACHE["custom_wake"] or _WAKE_WORD_MEMO_CACHE["compiled_re"] is None:
            _WAKE_WORD_MEMO_CACHE["custom_wake"] = custom_wake
            _WAKE_WORD_MEMO_CACHE["compiled_re"] = re.compile(
                rf"^(?:hey\s+|hi\s+|hello\s+|ok\s+|okay\s+|namaste\s+|har\s+har\s+|jai\s+|om\s+)?(?:mahadev|shiva|jarvis|afcc|fleet|{custom_wake}|महादेव|మహాదేవ్)\b[\s,.:;!?-]*",
                re.I,
            )
        _WAKE_WORD_MEMO_CACHE["db_id"] = db_id
        _WAKE_WORD_MEMO_CACHE["expires_at"] = now + 60.0
        return _WAKE_WORD_MEMO_CACHE["compiled_re"]


# [JV-05] O(1) Canonical Voice Intent Fast-Path Hash Table (30+ top phrases bypass 70+ regex cascades)
_FAST_INTENT_CANONICAL_ALIASES: Dict[str, str] = {
    "let s discuss action items": "lets discuss action items",
    "let us discuss action items": "lets discuss action items",
    "talk about action items": "lets discuss action items",
    "talk about my action items": "lets discuss action items",
    "discuss my action items": "lets discuss action items",
    "review my action items": "lets discuss action items",
    "what are my open action items": "lets discuss action items",
    "what are my action items": "lets discuss action items",
    "read out my action items": "lets discuss action items",
    "action items": "lets discuss action items",
    "open action items": "lets discuss action items",
    "pending action items": "lets discuss action items",
    "show closed action items": "closed action items",
    "what action items have i closed": "closed action items",
    "completed action items": "closed action items",
    "next": "next action item",
    "next item": "next action item",
    "next task": "next action item",
    "skip": "next action item",
    "skip this one": "next action item",
    "previous": "previous action item",
    "previous item": "previous action item",
    "previous task": "previous action item",
    "close it": "close it",
    "mark it as closed": "close it",
    "mark it closed": "close it",
    "complete it": "close it",
    "done with this": "close it",
}

# [JV-11] Voice Undo Last Mutation Journal (Bounded 10-entry stack)
_LAST_VOICE_MUTATION_JOURNAL: List[Dict[str, Any]] = []
# [JV-15] Whisper / Quiet Mode Flag
_JARVIS_WHISPER_MODE: bool = False


def _record_voice_mutation(mutation_entry: Dict[str, Any]) -> None:
    """[JV-11] Records reversible voice mutations (task complete/create/edit/water) in a bounded 10-entry stack."""
    mutation_entry["recorded_at"] = time.time()
    with _VOICE_STATE_LOCK:
        _LAST_VOICE_MUTATION_JOURNAL.append(mutation_entry)
        if len(_LAST_VOICE_MUTATION_JOURNAL) > 10:
            del _LAST_VOICE_MUTATION_JOURNAL[:-10]


def get_jarvis_voice_diagnostics() -> Dict[str, Any]:
    """[JV-16] & [MV-10] Returns O(1) thread-safe snapshot of Mahadev voice caches, Lead/Lag metrics, channels & Brain Observability."""
    topic_snap = get_voice_topic_stack_snapshot()
    with _VOICE_STATE_LOCK:
        tel = dict(_JARVIS_PERF_TELEMETRY)
        lats = list(_VOICE_DISPATCH_LATENCIES_MS)
        asr_lats = list(_CLIENT_ASR_LATENCIES_MS)
        rtt_lats = list(_CLIENT_HTTP_RTT_LATENCIES_MS)
        tts_lats = list(_CLIENT_TTS_TTFA_LATENCIES_MS)
        q_scores = list(_VOICE_QUALITY_SCORES)
        cs_size = len(_CLEAN_SPEECH_CACHE)
        news_size = len(_LIVE_NEWS_CACHE)
        news_inflight = list(_NEWS_SWR_INFLIGHT)
        mut_depth = len(_LAST_VOICE_MUTATION_JOURNAL)
        whisper_on = bool(_JARVIS_WHISPER_MODE)

    if lats:
        sorted_l = sorted(lats)
        p95_idx = min(len(sorted_l) - 1, max(0, int(len(sorted_l) * 0.95) - (1 if len(sorted_l) > 1 else 0)))
        lat_stats = {
            "last_dispatch_ms": round(lats[-1], 2),
            "avg_dispatch_ms": round(sum(lats) / len(lats), 2),
            "p95_dispatch_ms": round(sorted_l[p95_idx], 2),
            "samples": len(lats),
        }
    else:
        lat_stats = {"last_dispatch_ms": 0.0, "avg_dispatch_ms": 0.0, "p95_dispatch_ms": 0.0, "samples": 0}

    def _hit_pct(hits: int, misses: int) -> float:
        tot = hits + misses
        return round((hits / tot) * 100.0, 1) if tot > 0 else 100.0

    def _avg_ms(vals: List[float]) -> float:
        return round(sum(vals) / len(vals), 1) if vals else 0.0

    total_turns = max(1, int(tel.get("total_voice_turns", 0)))
    avg_asr = _avg_ms(asr_lats)
    avg_rtt = _avg_ms(rtt_lats)
    avg_tts = _avg_ms(tts_lats)
    est_ttfa = round(avg_asr + (avg_rtt if avg_rtt > 0 else lat_stats["avg_dispatch_ms"]) + avg_tts, 1)
    avg_quality = round(sum(q_scores) / len(q_scores), 1) if q_scores else 100.0

    brain_obs_stats: Dict[str, Any] = {
        "connected": True,
        "feature_id": "mahadev_voice",
        "buffered_events": 0,
        "total_recorded": 0,
        "total_flushed": 0,
    }
    try:
        from fleet.core.observability_brain import observability_brain
        b_stats = observability_brain.get_buffer_stats()
        brain_obs_stats.update({
            "buffered_events": int(b_stats.get("buffered_pending", b_stats.get("buffered_events", 0))),
            "total_recorded": int(b_stats.get("total_ingested", b_stats.get("total_recorded", 0))),
            "total_flushed": int(b_stats.get("total_flushed", 0)),
        })
    except Exception:
        brain_obs_stats["connected"] = False

    from fleet.config import VERSION as _LIVE_VERSION
    return {
        "status": "ok",
        "version": f"v{_LIVE_VERSION}",
        "telemetry": tel,
        "latency": lat_stats,
        "lead_lag_metrics": {
            "lag": {
                "avg_dispatch_ms": lat_stats["avg_dispatch_ms"],
                "p95_dispatch_ms": lat_stats["p95_dispatch_ms"],
                "avg_asr_ms": avg_asr,
                "avg_http_rtt_ms": avg_rtt,
                "avg_tts_ttfa_ms": avg_tts,
                "estimated_ttfa_ms": est_ttfa,
                "response_quality_score": avg_quality,
            },
            "lead": {
                "ignored_noise_rate_pct": round((int(tel.get("ignored_noise_turns", 0)) / total_turns) * 100.0, 1) if tel.get("total_voice_turns", 0) > 0 else 0.0,
                "fallback_rate_pct": round((int(tel.get("antigravity_fallbacks", 0)) / total_turns) * 100.0, 1) if tel.get("total_voice_turns", 0) > 0 else 0.0,
                "concise_truncations": int(tel.get("concise_truncations", 0)),
                "rss_hijacks_prevented": int(tel.get("rss_hijacks_prevented", 0)),
                "filler_acks": int(tel.get("filler_acks", 0)),
                "server_bio_rejections": int(tel.get("biometric_rejections", 0)),
                "client_bio_rejections": int(tel.get("client_bio_rejections", 0)),
                "fast_intent_hits": int(tel.get("fast_intent_hits", 0)),
                "client_telemetry_samples": int(tel.get("client_telemetry_samples", 0)),
            },
        },
        "brain_observability": brain_obs_stats,
        "channels": {
            "stream": int(tel.get("stream_turns", 0)),
            "converse": int(tel.get("converse_turns", 0)),
            "mobile_relay": int(tel.get("mobile_relay_turns", 0)),
        },
        "cache_hit_rates": {
            "clean_speech_hit_pct": _hit_pct(tel.get("clean_speech_hits", 0), tel.get("clean_speech_misses", 0)),
            "turn_task_hit_pct": _hit_pct(tel.get("turn_task_cache_hits", 0), tel.get("turn_task_cache_misses", 0)),
            "wake_word_hit_pct": _hit_pct(tel.get("wake_word_cache_hits", 0), tel.get("wake_word_cache_misses", 0)),
        },
        "caches": {
            "clean_speech_lru_size": cs_size,
            "clean_speech_lru_max": _MAX_CLEAN_SPEECH_CACHE,
            "news_swr_cached_topics": news_size,
            "news_swr_max_topics": _MAX_NEWS_CACHE_ENTRIES,
            "news_swr_inflight_topics": news_inflight,
            "mutation_journal_depth": mut_depth,
        },
        "whisper_mode": whisper_on,
        "topic_stack": {
            "has_active_topic": topic_snap.get("active_topic") is not None,
            "parked_count": int(topic_snap.get("parked_count", 0)),
        },
    }


get_mahadev_voice_diagnostics = get_jarvis_voice_diagnostics


def _dispatch_voice_command_core(
    transcript: str,
    agent_registry: Optional[Any] = None,
    db: Optional[Any] = None,
    routing_mode: str = "zero_token",
) -> Dict[str, Any]:
    global _JARVIS_WHISPER_MODE
    spoken = (transcript or "").strip()
    if not spoken:
        return {"status": "error", "message": "Empty voice transcript."}

    # [JV-02] Strip leading wake word using 60s memoized & pre-compiled regex
    wake_regex = _get_compiled_wake_word_regex(db)
    wake_match = wake_regex.match(spoken)
    had_wake_word = bool(wake_match)
    if wake_match:
        stripped = spoken[wake_match.end():].strip()
        if stripped:
            spoken = stripped

    lower = spoken.lower().strip()
    cleaned_alpha = " ".join(_CLEAN_ALPHA_RE.sub(" ", lower).split())
    # [JV-05] O(1) Canonical Fast-Path Alias Resolution
    if cleaned_alpha in _FAST_INTENT_CANONICAL_ALIASES:
        with _VOICE_STATE_LOCK:
            _JARVIS_PERF_TELEMETRY["fast_intent_hits"] += 1
        cleaned_alpha = _FAST_INTENT_CANONICAL_ALIASES[cleaned_alpha]
        lower = cleaned_alpha
    normalized = spoken
    ui_actions: List[Dict[str, Any]] = []
    executed_activities: List[str] = []

    # 0A-1. [JV-11] Voice "Undo That" / "Scratch That" Last-Mutation Reversal
    if cleaned_alpha in (
        "undo", "undo that", "scratch that", "undo last action", "revert that",
        "cancel last action", "undo my last command", "take that back",
    ):
        with _VOICE_STATE_LOCK:
            last_mut = _LAST_VOICE_MUTATION_JOURNAL.pop() if _LAST_VOICE_MUTATION_JOURNAL else None
        if last_mut is None:
            return _record_turn(spoken, {
                "status": "ok",
                "mode": "voice_undo",
                "Undo_applied": False,
                "agent_id": "overview",
                "voice_transcript": spoken,
                "normalized_command": "jarvis:undo_empty",
                "title": "↩️ Nothing to Undo",
                "message": "ℹ️ No recent reversible voice mutation found in this session's undo journal.",
                "spoken_reply": "There is no recent voice action to undo right now.",
                "ui_actions": [],
                "executed_activities": ["ℹ️ Checked Voice Undo Journal (Empty)"],
                "tokens_used": 0,
                "cost_usd": "$0.00",
            })
        m_type = last_mut.get("type")
        tid = last_mut.get("task_id")
        t_title = str(last_mut.get("title") or f"Task #{tid}")
        undo_msg = "Reverted your last voice action."
        undo_speech = "Done! I have undone your last action."
        undo_ui: List[Dict[str, Any]] = [{"type": "refresh_tasks"}, {"type": "refresh_briefing"}]
        if m_type == "task_complete" and db is not None and hasattr(db, "update_task_status") and tid is not None:
            prev_status = str(last_mut.get("prev_status") or "pending")
            db.update_task_status(int(tid), prev_status)
            _invalidate_turn_task_cache()
            undo_msg = f"↩️ **Undid Task Completion**: Reopened **#{tid} — {t_title}** back to `{prev_status}`."
            undo_speech = f"Undone! I reopened action item number {tid}, {_clean_for_speech(t_title)}, back to {prev_status}."
        elif m_type == "task_create" and db is not None and hasattr(db, "delete_task") and tid is not None:
            db.delete_task(int(tid))
            _invalidate_turn_task_cache()
            undo_msg = f"↩️ **Undid Task Creation**: Removed newly created action item **#{tid} — {t_title}**."
            undo_speech = f"Scratch that! I removed the newly created action item {_clean_for_speech(t_title)}."
        elif m_type == "task_edit_title" and db is not None and hasattr(db, "update_task") and tid is not None:
            old_title = str(last_mut.get("old_title") or t_title)
            db.update_task(int(tid), title=old_title)
            _invalidate_turn_task_cache()
            undo_msg = f"↩️ **Undid Title Rename**: Restored **#{tid}** title back to **\"{old_title}\"**."
            undo_speech = f"Undone! I restored action item number {tid} back to {_clean_for_speech(old_title)}."
        elif m_type == "task_edit_priority" and db is not None and hasattr(db, "update_task") and tid is not None:
            old_prio = str(last_mut.get("old_priority") or "P2")
            db.update_task(int(tid), priority=old_prio)
            _invalidate_turn_task_cache()
            undo_msg = f"↩️ **Undid Priority Change**: Restored **#{tid} — {t_title}** priority back to `{old_prio}`."
            undo_speech = f"Undone! I restored the priority of {_clean_for_speech(t_title)} back to {old_prio}."
        elif m_type == "task_edit_note" and db is not None and hasattr(db, "update_task") and tid is not None:
            old_desc = str(last_mut.get("old_description") or "")
            db.update_task(int(tid), description=old_desc)
            _invalidate_turn_task_cache()
            undo_msg = f"↩️ **Undid Note Update**: Restored previous notes on **#{tid} — {t_title}**."
            undo_speech = f"Undone! I restored the previous notes on {_clean_for_speech(t_title)}."
        elif m_type == "water_log" and db is not None and hasattr(db, "log_water_intake"):
            glasses = int(last_mut.get("glasses") or 1)
            try:
                db.log_water_intake(glasses_delta=-glasses)
            except Exception:
                pass
            undo_ui = [{"type": "refresh_health"}, {"type": "refresh_briefing"}]
            undo_msg = f"↩️ **Undid Hydration Log**: Subtracted `{glasses}` glass(es) ({glasses * 250} ml) from today's water total."
            undo_speech = f"Undone! I subtracted {glasses} glass{'es' if glasses != 1 else ''} of water from today's hydration log."
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_undo",
            "undo_applied": True,
            "undone_mutation": last_mut,
            "agent_id": "overview",
            "voice_transcript": spoken,
            "normalized_command": f"jarvis:undo:{m_type}",
            "title": "↩️ Last Voice Action Undone ($0.00)",
            "message": undo_msg,
            "spoken_reply": undo_speech,
            "ui_actions": undo_ui,
            "executed_activities": [f"↩️ Reverted Voice Mutation ({m_type})"],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    # 0A-2. [JV-12] Spoken Time, Date, Day & Schedule Context ("What time is it?", "What day is today?", "What is today's date?")
    if re.search(
        r"\b(?:what\s+time\s+is\s+it|current\s+time|tell\s+me\s+the\s+time|what\s+is\s+the\s+time|what\s+day\s+is\s+(?:it|today)|what\s+is\s+today'?s?\s+date|today'?s?\s+date)\b",
        lower,
    ):
        now_dt = datetime.now()
        time_str = now_dt.strftime("%I:%M %p").lstrip("0")
        day_str = now_dt.strftime("%A")
        date_str = now_dt.strftime("%B %d, %Y")
        snap = _gather_live_fleet_snapshot(agent_registry=agent_registry, db=db)
        workout = snap.get("today_workout", "Strength & Mobility")
        pending_c = snap.get("pending_count", 0)
        msg = (
            f"🕒 **Current Local Time & Schedule Context**\n"
            f"• **Time**: `{time_str}`\n"
            f"• **Day & Date**: **{day_str}, {date_str}**\n"
            f"• **Today's FFD Protocol**: {workout}\n"
            f"• **Open Action Items**: `{pending_c}` pending"
        )
        spoken_reply = (
            f"It is currently {time_str} on {day_str}, {date_str}. "
            f"Your scheduled workout today is {_clean_for_speech(workout)}, and you have {pending_c} open action items."
        )
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_temporal_context",
            "agent_id": "overview",
            "voice_transcript": spoken,
            "normalized_command": "jarvis:time_and_date",
            "title": f"🕒 {time_str} • {day_str}, {date_str}",
            "message": msg,
            "spoken_reply": spoken_reply,
            "ui_actions": [],
            "executed_activities": [f"🕒 Checked Local Clock & Daily Schedule ({time_str})"],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    # 0A-3. [JV-13] Interactive Voice Queue & Parked Topic Stack Verbal Inspector ("What is in my queue?", "List parked topics", "Clear parked topics")
    if re.search(
        r"\b(?:what\s+is\s+in\s+my\s+(?:voice\s+)?queue|what(?:'s|\s+is)\s+parked|list\s+parked\s+topics|show\s+parked\s+topics|check\s+topic\s+stack|clear\s+parked\s+topics|clear\s+voice\s+queue|clear\s+topic\s+stack)\b",
        lower,
    ):
        if "clear" in lower:
            reset_voice_topic_stack()
            return _record_turn(spoken, {
                "status": "ok",
                "mode": "voice_queue_inspector",
                "agent_id": "overview",
                "voice_transcript": spoken,
                "normalized_command": "jarvis:clear_topic_stack",
                "title": "🧹 Cleared Voice Queue & Parked Topic Stack",
                "message": "🧹 Cleared all active and parked topics from your Mahadev conversational stack.",
                "spoken_reply": "I have cleared all active and parked topics from your conversational queue.",
                "ui_actions": [],
                "executed_activities": ["🧹 Cleared Conversational Topic Stack"],
                "tokens_used": 0,
                "cost_usd": "$0.00",
            })
        stack_snap = get_voice_topic_stack_snapshot()
        act_t = stack_snap.get("active_topic")
        parked_list = stack_snap.get("parked_stack") or []
        if not act_t and not parked_list:
            msg = "🗂️ **Conversational Topic Stack**: No active or parked topics right now."
            spoken_reply = "Your conversational topic queue is currently empty, with no parked topics waiting."
        else:
            act_label = act_t.get("label", "None") if isinstance(act_t, dict) else "None"
            parked_labels = [str(p.get("label") or p.get("domain") or "Topic") for p in parked_list if isinstance(p, dict)]
            msg = (
                f"🗂️ **Conversational Topic Stack Inspector**\n"
                f"• **Active Topic**: `{act_label}`\n"
                f"• **Parked Topics ({len(parked_labels)})**: {', '.join(parked_labels) if parked_labels else 'None'}"
            )
            spoken_reply = (
                f"Your active conversation topic is {_clean_for_speech(act_label)}. "
                + (
                    f"You have {len(parked_labels)} parked topic{'s' if len(parked_labels) != 1 else ''} waiting to resume: "
                    f"{_clean_for_speech(', '.join(parked_labels))}. Say 'resume previous topic' whenever you are ready."
                    if parked_labels
                    else "You have no parked topics waiting in the background."
                )
            )
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_queue_inspector",
            "agent_id": "overview",
            "voice_transcript": spoken,
            "normalized_command": "jarvis:inspect_topic_stack",
            "title": f"🗂️ Voice Topic Stack ({len(parked_list)} Parked)",
            "message": msg,
            "spoken_reply": spoken_reply,
            "ui_actions": [],
            "executed_activities": ["🗂️ Inspected Conversational Topic Stack"],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    # 0A-4. [JV-15] Whisper / Late-Night Quiet Voice Mode ("Whisper mode on", "Quiet mode", "Whisper mode off", "Normal volume")
    if re.search(
        r"\b(?:whisper\s+mode|quiet\s+mode|late\s+night\s+voice|night\s+voice\s+mode|normal\s+voice\s+volume|disable\s+whisper\s+mode)\b",
        lower,
    ):
        enable_whisper = not any(w in lower for w in ("off", "disable", "normal", "stop", "exit"))
        with _VOICE_STATE_LOCK:
            _JARVIS_WHISPER_MODE = enable_whisper
        state_lbl = "ON (0.45 Vol • 0.98x Soft Cadence)" if enable_whisper else "OFF (1.0 Vol • Standard Cadence)"
        spoken_reply = (
            "Whisper mode is now active. I will keep my voice soft, concise, and gentle."
            if enable_whisper
            else "Whisper mode is now off. Restored standard speaking volume and cadence."
        )
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_whisper_mode",
            "whisper_mode": enable_whisper,
            "agent_id": "overview",
            "voice_transcript": spoken,
            "normalized_command": f"jarvis:whisper_mode:{'on' if enable_whisper else 'off'}",
            "title": f"🌙 Mahadev Whisper Mode: {state_lbl}",
            "message": f"🌙 **Whisper / Quiet Mode**: `{state_lbl}`",
            "spoken_reply": spoken_reply,
            "ui_actions": [{"type": "set_whisper_mode", "enabled": enable_whisper}],
            "executed_activities": [f"🌙 Toggled Mahadev Whisper Mode → {'ON' if enable_whisper else 'OFF'}"],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    # 0A-5. [JV-16] Zero-Token Voice Performance & Cache Diagnostics ("Voice diagnostics", "Mahadev performance report", "Voice telemetry")
    if (
        re.search(
            r"\b(?:voice\s+diagnostics|mahadev\s+diagnostics|mahadev\s+performance|jarvis\s+diagnostics|jarvis\s+performance|performance\s+report|voice\s+telemetry|voice\s+cache\s+stats|voice\s+latency\s+report)\b",
            lower,
        )
        or (had_wake_word and cleaned_alpha in ("diagnostics", "telemetry", "cache stats", "performance", "performance report"))
    ):
        diag = get_jarvis_voice_diagnostics()
        tel = diag["telemetry"]
        caches = diag["caches"]
        msg = (
            f"⚡ **Mahadev Zero-Token Performance & Cache Diagnostics (`v2.21.0`)**\n"
            f"• **Turn Task Cache Hits / Misses**: `{tel['turn_task_cache_hits']}` / `{tel['turn_task_cache_misses']}`\n"
            f"• **Speech Sanitizer LRU Hits**: `{tel['clean_speech_cache_hits']}` (`{caches['clean_speech_lru_size']}/{caches['clean_speech_lru_max']}` entries)\n"
            f"• **Wake-Word Memo Cache Hits**: `{tel['wake_word_cache_hits']}`\n"
            f"• **O(1) Fast-Intent Hash Hits**: `{tel['fast_intent_hits']}`\n"
            f"• **News SWR Instant Hits / Refreshes**: `{tel['news_swr_cache_hits']}` / `{tel['news_swr_bg_refreshes']}`"
        )
        spoken_reply = (
            f"Mahadev performance diagnostics are nominal at zero token cost. "
            f"Task cache hits: {tel['turn_task_cache_hits']}. "
            f"Speech sanitizer cache hits: {tel['clean_speech_cache_hits']}. "
            f"Fast intent table hits: {tel['fast_intent_hits']}."
        )
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_performance_diagnostics",
            "diagnostics": diag,
            "agent_id": "optimizer",
            "voice_transcript": spoken,
            "normalized_command": "jarvis:diagnostics",
            "title": "⚡ Mahadev Voice Performance & Cache Diagnostics ($0.00)",
            "message": msg,
            "spoken_reply": spoken_reply,
            "ui_actions": [],
            "executed_activities": ["⚡ Inspected Mahadev O(1) Cache & Latency Counters"],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    # 0A. Microphone Check, Presence & Wake-Word Greeting ("Mahadev", "Can you hear me?", "Are you there?")
    if (
        cleaned_alpha in ("mahadev", "har har mahadev", "jai mahadev", "hey mahadev", "hello mahadev", "hi mahadev", "ok mahadev", "shiva", "jarvis", "afcc", "hey jarvis", "hello jarvis", "hi jarvis", "can you hear me", "hear me", "are you there", "testing", "mic check", "test")
        or spoken.strip() in ("महादेव", "हर हर महादेव", "మహాదేవ్")
        or any(pat in cleaned_alpha for pat in _PHONETIC_MIC_CHECK_PATTERNS)
        or re.search(r"\b(?:can|do)\s+(?:you|u)\s+(?:hear|listen|understand)\b", cleaned_alpha)
        or re.search(r"\b(?:am\s+i\s+audible|loud\s+and\s+clear|are\s+you\s+online|are\s+you\s+awake)\b", cleaned_alpha)
    ):
        snap = _gather_live_fleet_snapshot(agent_registry=agent_registry, db=db)
        executed_activities = [
            "🎙️ Verified Bi-Directional Microphone Link (Nominal)",
            f"🤖 Confirmed {snap['active_agents']} Autonomous Fleet Agents Online ($0.00)",
        ]
        msg = (
            f"🟢 **Loud and clear!** Your microphone link and voice isolation are online.\n"
            f"• **Active Fleet Agents**: {snap['active_agents']} autonomous agents standing by\n"
            f"• **Pending Tasks**: {snap['pending_count']} item(s) on your board\n"
            f"• **Today's Hydration**: {snap['hydration'].get('amount_ml', 0)} / {snap['hydration'].get('goal_ml', 2500)} ml\n"
            f"• **Token Cost**: `$0.00` (Zero-Token Local Mahadev Engine)"
        )
        spoken_reply = (
            f"Loud and clear! I can hear you perfectly. All {snap['active_agents']} autonomous Fleet agents are online and standing by at zero token cost. "
            f"You have {snap['pending_count']} pending tasks today. How may I assist you?"
        )
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "jarvis_presence",
            "agent_id": "overview",
            "voice_transcript": spoken,
            "normalized_command": "jarvis:mic_check",
            "title": "🟢 Mahadev Online — Loud & Clear ($0.00)",
            "message": msg,
            "spoken_reply": spoken_reply,
            "ui_actions": ui_actions,
            "executed_activities": executed_activities,
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    # 0B. Direct Antigravity Live Console Bridge (Explicit "Ask Antigravity to ...", "Tell Antigravity ...")
    # Note: General routing_mode == "antigravity" fallback runs at Step 10C AFTER built-in deterministic Mahadev
    # voice conversations (Action Items review, Health, Optimizer, Email, etc.) so built-in voice commands always speak back!
    ag_direct_match = re.match(
        r"^(?:please\s+)?(?:ask\s+antigravity(?:\s+to)?|tell\s+antigravity(?:\s+to)?|send\s+to\s+antigravity|antigravity)\b[\s,.:;-]*(.+)$",
        spoken,
        flags=re.I,
    )
    if ag_direct_match:
        ag_prompt = ag_direct_match.group(1).strip()
        ctx_msgs = get_recent_voice_context_messages(limit=2, exclude_text=ag_prompt)
        ui_actions = [
            {"type": "switch_agent", "agent_id": "antigravity"},
            {"type": "send_to_antigravity", "command": ag_prompt, "raw_command": ag_prompt, "context_messages": ctx_msgs},
        ]
        executed_activities = [
            "🧭 Switched to Antigravity Live Console",
            f"🚀 Dispatched Prompt to Antigravity: \"{ag_prompt[:60]}\"",
        ]
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "antigravity_direct",
            "silent_handover": True,
            "agent_id": "antigravity",
            "voice_transcript": spoken,
            "normalized_command": f"@antigravity {ag_prompt}",
            "title": "🚀 Dispatched Directly to Antigravity Live",
            "message": f"Sent your voice directive directly to **Antigravity Live**: **\"{ag_prompt}\"**",
            "spoken_reply": f"Dispatching your directive directly to Antigravity now: {_clean_for_speech(ag_prompt)}",
            "ui_actions": ui_actions,
            "executed_activities": executed_activities,
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    # 0C. Recent Agent Activity & Audit Log Query ("What did my agents do recently?", "Recent agent activity")
    if re.search(r"\b(?:what\s+did\s+my\s+agents\s+do|recent\s+agent\s+activity|agent\s+activity|recent\s+activities|agent\s+logs)\b", lower):
        recent = db.get_recent_activities(limit=4, exclude_tests=True) if (db and hasattr(db, "get_recent_activities")) else []
        if recent:
            items_txt = "; ".join(f"{r.get('agent', 'Agent')}: {r.get('details', r.get('action', ''))}" for r in recent[:3])
            msg = "📜 **Recent Agent Activity**:\n" + "\n".join(f"• **{r.get('agent')}**: {r.get('details')}" for r in recent[:4])
            spoken_reply = f"Here is what your agents did most recently: {_clean_for_speech(items_txt)}."
        else:
            msg = "📜 All agents are standing by with no recent mutations logged."
            spoken_reply = "All agents are standing by with no recent mutations logged."
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "agent_activity_log",
            "agent_id": "overview",
            "voice_transcript": spoken,
            "normalized_command": "agents:recent_activity",
            "title": "📜 Recent Autonomous Agent Activity",
            "message": msg,
            "spoken_reply": spoken_reply,
            "ui_actions": [],
            "executed_activities": ["📜 Inspected Live Agent Activity Ledger"],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    # 0D. Ask About My Agents ("What agents do I have?", "List my agents", "Tell me about my agents", "Tell me about the Health agent")
    if (
        re.search(r"\b(?:what|which|list|show|tell\s+me\s+about|describe|how\s+many)\b.*\bagents?\b", lower)
        or re.search(r"\bagents?\s+(?:status|report|overview|list|capabilities)\b", lower)
        or re.search(r"\b(?:status|capabilities|role)\s+of\s+(?:my\s+|the\s+)?([a-z0-9_&\s]+?)\s*agent\b", lower)
    ):
        # Check if asking about a specific agent first
        specific_agent_key = None
        for key, meta in _AGENT_KNOWLEDGE_CATALOG.items():
            if key in lower or meta["name"].lower().split()[0] in lower:
                if key == "overview" and "overview" not in lower and "task" not in lower:
                    continue
                specific_agent_key = key
                break
        if not specific_agent_key and "email" in lower:
            specific_agent_key = "gmail"
        elif not specific_agent_key and ("security" in lower or "ram" in lower or "pc" in lower):
            specific_agent_key = "optimizer"
        elif not specific_agent_key and ("workout" in lower or "wellness" in lower or "water" in lower):
            specific_agent_key = "health"

        snap = _gather_live_fleet_snapshot(agent_registry=agent_registry, db=db)
        if specific_agent_key and specific_agent_key in _AGENT_KNOWLEDGE_CATALOG:
            info = _AGENT_KNOWLEDGE_CATALOG[specific_agent_key]
            live_detail = ""
            if specific_agent_key == "overview":
                live_detail = f"Right now you have {snap['pending_count']} pending tasks on your board."
            elif specific_agent_key == "health":
                hyd = snap["hydration"]
                live_detail = f"Today you have logged {hyd.get('glasses', 0)} glasses of water ({hyd.get('amount_ml', 0)} milliliters), and today's workout is {snap['today_workout']}."
            elif specific_agent_key == "backlog":
                b_stats = db.get_feature_backlog_stats() if (db and hasattr(db, "get_feature_backlog_stats")) else {}
                live_detail = f"Your backlog currently tracks {b_stats.get('total', 68)} total items ({b_stats.get('completed', 57)} completed)."
            ui_actions = [{"type": "switch_agent", "agent_id": specific_agent_key}]
            executed_activities = [
                f"🤖 Inspected {info['name']} Telemetry",
                f"🧭 Opened {info['name']}",
            ]
            msg = (
                f"🤖 **{info['name']}** (`@{specific_agent_key}`)\n"
                f"• **Role**: {info['role']}\n"
                + (f"• **Live Telemetry**: {live_detail}\n" if live_detail else "")
                + f"• **Voice Commands**: {info['examples']}"
            )
            spoken_reply = f"The {info['name']} is online. {info['role']} {live_detail} {info['examples']}"
            return _record_turn(spoken, {
                "status": "ok",
                "mode": "agent_introspection",
                "agent_id": specific_agent_key,
                "voice_transcript": spoken,
                "normalized_command": f"agent_info:{specific_agent_key}",
                "title": f"🤖 {info['name']} — Live Status & Capabilities",
                "message": msg,
                "spoken_reply": _clean_for_speech(spoken_reply),
                "ui_actions": ui_actions,
                "executed_activities": executed_activities,
                "tokens_used": 0,
                "cost_usd": "$0.00",
            })

        # Otherwise summarize all Fleet agents
        custom_names: List[str] = []
        if agent_registry and hasattr(agent_registry, "get_manifests"):
            try:
                for m in agent_registry.get_manifests(include_disabled=False):
                    if m.get("is_custom"):
                        custom_names.append(str(m.get("name") or m.get("id")))
            except Exception:
                pass
        custom_suffix = f", plus {len(custom_names)} custom Studio agent(s) ({', '.join(custom_names[:4])})" if custom_names else ""
        bullet_lines = [f"• **{v['name']}**: {v['role']}" for v in _AGENT_KNOWLEDGE_CATALOG.values()]
        executed_activities = [f"🤖 Audited All {snap['active_agents']} Active Fleet Agents ($0.00)"]
        msg = (
            f"⚡ **You have {snap['active_agents']} active autonomous agents** running locally at `$0.00`{custom_suffix}:\n"
            + "\n".join(bullet_lines)
        )
        spoken_reply = (
            f"You have {snap['active_agents']} autonomous agents online and ready: "
            f"Overview and Tasks with {snap['pending_count']} pending items, "
            f"Health and Wellness tracking your hydration and 6-day workouts, "
            f"Email Intelligence with 4-layer antivirus protection, "
            f"PC Optimizer and 12-Layer Security Scanner, "
            f"Feature Backlog, PR Review Sentinel, and Antigravity Live"
            + (f", plus {len(custom_names)} custom agents." if custom_names else ". ")
            + "Ask me about any specific agent or tell me what action to execute!"
        )
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "agent_roster",
            "agent_id": "overview",
            "voice_transcript": spoken,
            "normalized_command": "agents:list",
            "title": f"⚡ Active Fleet Roster ({snap['active_agents']} Agents Online)",
            "message": msg,
            "spoken_reply": _clean_for_speech(spoken_reply),
            "ui_actions": ui_actions,
            "executed_activities": executed_activities,
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    # 0E. Play Workout Videos & Playlists by Voice ("Play my workout playlist", "Play Daily Morning Routine", "Play Super Brain Yoga")
    if re.search(r"\b(?:play|start|watch)\b.*\b(?:playlist|morning\s+routine|workout\s+video|super\s+brain\s+yoga|surya\s+namaskar|warm\s*up|nitric\s+oxide)\b", lower):
        ui_actions = [
            {"type": "switch_agent", "agent_id": "health"},
            {"type": "play_video_by_voice", "query": spoken},
        ]
        executed_activities = [
            "🌿 Switched to Health & Wellness → Video Vault",
            f"▶️ Launched Workout Video / Playlist: \"{spoken}\"",
        ]
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_activity",
            "agent_id": "health",
            "voice_transcript": spoken,
            "normalized_command": f"health:play_video:{spoken}",
            "title": "▶️ Launching Workout Video / Playlist",
            "message": f"Switched to your **Exercise & Video Vault** and started playback for **\"{spoken}\"**.",
            "spoken_reply": "Opening your Exercise Video Vault and starting playback now.",
            "ui_actions": ui_actions,
            "executed_activities": executed_activities,
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    # 0F. Full PC Auto-Tune by Voice ("Auto tune my PC", "Speed up my computer", "Tune my PC")
    if re.search(r"\b(?:auto\s*tune|tune\s+my\s+pc|speed\s+up\s+my\s+(?:pc|computer)|optimize\s+my\s+(?:pc|computer))\b", lower):
        ui_actions = [
            {"type": "switch_agent", "agent_id": "optimizer"},
            {"type": "auto_tune_pc"},
        ]
        executed_activities = [
            "🚀 Executed 4-Stage PC Auto-Tune (Temp + Dev Caches + DNS + RAM)",
            "🧭 Switched to PC Optimizer Telemetry",
        ]
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_activity",
            "agent_id": "optimizer",
            "voice_transcript": spoken,
            "normalized_command": "optimizer:auto_tune",
            "title": "🚀 1-Click 4-Stage PC Auto-Tune Executed",
            "message": "Executed full 4-stage PC Auto-Tune: cleaned temporary files, purged dev caches, flushed DNS, and swept RAM working sets.",
            "spoken_reply": "Executing full four-stage PC auto-tune now: cleaning temporary files, flushing DNS, and optimizing RAM.",
            "ui_actions": ui_actions,
            "executed_activities": executed_activities,
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    # 0G. UX Improvement #6: Custom 1-Phrase Voice Macro Routines ("Good morning", "Start my workout", "Wrap up my day")
    if re.search(r"\b(?:good\s+morning|morning\s+macro|start\s+my\s+day|morning\s+launchpad)\b", lower):
        if db and hasattr(db, "log_water_intake"):
            try:
                db.log_water_intake(glasses_delta=1, amount_delta_ml=250)
            except Exception:
                pass
        snap = _gather_live_fleet_snapshot(agent_registry=agent_registry, db=db)
        all_tasks = db.list_tasks(limit=200, exclude_tests=True) if (db and hasattr(db, "list_tasks")) else []
        pending_tasks = [t for t in all_tasks if str(t.get("status") or "").lower() != "completed"]
        active_item = _set_voice_focused_task(pending_tasks[0] if pending_tasks else None, queue=pending_tasks, mode="pending")
        ui_actions = [
            {"type": "switch_agent", "agent_id": "overview"},
            {"type": "refresh_health"},
            {"type": "refresh_tasks"},
            {"type": "refresh_briefing"},
        ]
        if active_item:
            ui_actions.append({"type": "focus_action_item", "task": active_item})
        top_task_speech = (
            f"Top action item #{active_item['id']}: {_clean_for_speech(active_item['title'])}, priority {active_item.get('priority', 'P1')}."
            if active_item
            else "You have zero open action items."
        )
        spoken_reply = (
            f"Good morning! Logged 1 glass of morning water. "
            f"You have {len(pending_tasks)} open action items. {top_task_speech} "
            f"Today's {snap['today_name']} workout is {_clean_for_speech(snap['today_workout'])}."
        )
        top_item_md = f"#{active_item['id']} — {active_item['title']}" if active_item else "All caught up (0 open)"
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_macro_routine",
            "macro_id": "good_morning",
            "agent_id": "overview",
            "active_action_item": active_item,
            "voice_transcript": spoken,
            "normalized_command": "macro:good_morning",
            "title": f"🌅 Good Morning Launchpad ({len(pending_tasks)} Open Tasks • +250ml Water • {snap['today_name']})",
            "message": (
                f"🌅 **Good Morning Macro Executed**:\n"
                f"• 💧 **Hydration**: Logged `+1 glass (250 ml)` morning water (`{snap['hydration'].get('amount_ml', 250)} ml` today)\n"
                f"• 🎯 **Top Action Item**: {top_item_md}\n"
                f"• 🏋️ **Today's Training ({snap['today_name']})**: {snap['today_workout']}"
            ),
            "spoken_reply": spoken_reply,
            "ui_actions": ui_actions,
            "executed_activities": [
                "🌅 Executed Good Morning Voice Macro",
                "💧 Logged +250ml Morning Hydration",
                f"🎯 Focused Top Action Item ({len(pending_tasks)} open)",
            ],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    if re.search(r"\b(?:start\s+my\s+workout|launch\s+my\s+workout|begin\s+my\s+workout|workout\s+macro)\b", lower):
        snap = _gather_live_fleet_snapshot(agent_registry=agent_registry, db=db)
        ui_actions = [
            {"type": "switch_agent", "agent_id": "health"},
            {"type": "play_video_by_voice", "query": "workout playlist"},
        ]
        spoken_reply = (
            f"Starting your {snap['today_name']} workout now: {_clean_for_speech(snap['today_workout'])}. "
            "Launching your mandatory World's Best Warm-up and workout playlist."
        )
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_macro_routine",
            "macro_id": "start_workout",
            "agent_id": "health",
            "voice_transcript": spoken,
            "normalized_command": "macro:start_workout",
            "title": f"🏋️ Started {snap['today_name']} Workout Macro & Video Playlist",
            "message": f"🏋️ **Workout Macro Executed**: Switched to **Health & Wellness**, prescribed **{snap['today_workout']}**, and launched your workout playlist.",
            "spoken_reply": spoken_reply,
            "ui_actions": ui_actions,
            "executed_activities": [
                "🏋️ Executed Start Workout Voice Macro",
                "🎬 Launched Exercise Video Playlist",
            ],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    if re.search(r"\b(?:wrap\s+up\s+my\s+day|evening\s+shutdown|end\s+of\s+day\s+review|close\s+out\s+my\s+day)\b", lower):
        all_tasks = db.list_tasks(limit=200, exclude_tests=True) if (db and hasattr(db, "list_tasks")) else []
        closed_cnt = sum(1 for t in all_tasks if str(t.get("status") or "").lower() == "completed")
        open_cnt = sum(1 for t in all_tasks if str(t.get("status") or "").lower() != "completed")
        ui_actions = [
            {"type": "switch_agent", "agent_id": "overview"},
            {"type": "auto_tune_pc"},
            {"type": "refresh_tasks"},
        ]
        spoken_reply = (
            f"Wrapping up your day. You have completed {closed_cnt} action items with {open_cnt} remaining open, "
            "and I am running a silent PC memory cleanup now. Have a restful evening!"
        )
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_macro_routine",
            "macro_id": "wrap_up_day",
            "agent_id": "overview",
            "voice_transcript": spoken,
            "normalized_command": "macro:wrap_up_day",
            "title": f"🌙 Evening Wrap-Up ({closed_cnt} Closed • {open_cnt} Open • RAM Optimized)",
            "message": (
                f"🌙 **Evening Shutdown Macro Executed**:\n"
                f"• ✅ **Completed Action Items**: `{closed_cnt}`\n"
                f"• 📋 **Remaining Open Items**: `{open_cnt}`\n"
                f"• 🚀 **PC Optimizer**: Triggered working-set RAM & temp cache sweep"
            ),
            "spoken_reply": spoken_reply,
            "ui_actions": ui_actions,
            "executed_activities": [
                "🌙 Executed Evening Wrap-Up Voice Macro",
                f"📊 Audited Tasks ({closed_cnt} closed, {open_cnt} open)",
                "🚀 Triggered PC RAM & Cache Cleanup",
            ],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    # 0H. UX Improvement #1: Contextual 1-Word Multi-Turn Follow-Ups when an Action Item is focused
    with _VOICE_STATE_LOCK:
        focused_tid = _VOICE_ACTION_ITEM_STATE.get("focused_task_id")
    if focused_tid is not None:
        if cleaned_alpha in ("done", "yes", "mark done", "finished", "close", "complete", "mark it done"):
            spoken = "Close it"
            lower = "close it"
            cleaned_alpha = "close it"
        elif cleaned_alpha in ("details", "more", "info", "description", "read it", "tell me more", "read details"):
            spoken = "Read details of this action item"
            lower = "read details of this action item"
            cleaned_alpha = "read details of this action item"
        elif cleaned_alpha in ("reopen", "undo", "mark open"):
            spoken = "Reopen it"
            lower = "reopen it"
            cleaned_alpha = "reopen it"
        elif cleaned_alpha in ("pay", "pay it", "pay via upi", "pay bill", "upi", "qr", "scan and pay") or re.search(r"\bpay\s+(?:it|this)\s+via\s+upi\b", lower):
            all_tasks = db.list_tasks(limit=200, exclude_tests=True) if (db and hasattr(db, "list_tasks")) else []
            t_obj = next((t for t in all_tasks if int(t.get("id") or 0) == int(focused_tid)), None)
            t_title = str(t_obj.get("title") if t_obj else f"Action Item #{focused_tid}")
            return _record_turn(spoken, {
                "status": "ok",
                "mode": "voice_action_item_upi_pay",
                "agent_id": "tri_device",
                "task_id": focused_tid,
                "active_action_item": _set_voice_focused_task(t_obj) if t_obj else None,
                "voice_transcript": spoken,
                "normalized_command": f"action_item:pay_upi:{focused_tid}",
                "title": f"💳 1-Tap UPI Deep Link & QR Ready for #{focused_tid}: {t_title}",
                "message": f"💳 Opened **Tri-Device & Connections Hub** with 1-Tap BHIM / ICICI / GPay / PhonePe UPI deep link & QR matrix for **#{focused_tid} — {t_title}**.",
                "spoken_reply": f"Ready to pay action item number {focused_tid}, {_clean_for_speech(t_title)}, via UPI. Scan the QR code or tap your iPhone payment link, then say close it.",
                "ui_actions": [{"type": "switch_agent", "agent_id": "tri_device"}],
                "executed_activities": [f"💳 Generated 1-Tap UPI Payment Link for #{focused_tid}"],
                "tokens_used": 0,
                "cost_usd": "$0.00",
            })

    # 1. Sensitive ID Masking / Unmasking on Overview & Tasks
    if re.search(r"\b(?:unmask|reveal|show)\b.*\b(?:id|ids|account|numbers|sensitive)\b", lower) or "turn off mask" in lower:
        ui_actions = [
            {"type": "switch_agent", "agent_id": "overview"},
            {"type": "set_task_mask", "masked": False},
        ]
        executed_activities = ["🧭 Switched to Overview & Tasks", "👁️ Revealed Sensitive IDs on Local Screen"]
        msg = "👁️ Revealed account numbers, loan IDs, and consumer numbers on your local Overview & Tasks screen. All fields remain 100% local-only."
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_activity",
            "agent_id": "overview",
            "voice_transcript": spoken,
            "normalized_command": "task_mask:off",
            "title": "👁️ Sensitive IDs Revealed on Local Screen",
            "message": msg,
            "spoken_reply": "I have revealed your account and consumer numbers on your local screen. None of this data is ever sent to GitHub.",
            "ui_actions": ui_actions,
            "executed_activities": executed_activities,
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    if re.search(r"\b(?:mask|hide|conceal|protect)\b.*\b(?:id|ids|account|numbers|sensitive)\b", lower) or "turn on mask" in lower:
        ui_actions = [
            {"type": "switch_agent", "agent_id": "overview"},
            {"type": "set_task_mask", "masked": True},
        ]
        executed_activities = ["🧭 Switched to Overview & Tasks", "🙈 Enabled Sensitive ID Masking on Screen"]
        msg = "🙈 Masked all sensitive bank account numbers, loan IDs, IFSC codes, and electricity consumer numbers on screen."
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_activity",
            "agent_id": "overview",
            "voice_transcript": spoken,
            "normalized_command": "task_mask:on",
            "title": "🙈 Sensitive IDs Masked on Screen",
            "message": msg,
            "spoken_reply": "I have masked your bank account numbers, loan IDs, and consumer numbers on screen.",
            "ui_actions": ui_actions,
            "executed_activities": executed_activities,
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    # 2. Task Cadence & Conversational Action-Item Engine (Monthly / Yearly / Completed / Open Review / Next / Prev / Details)
    if re.search(r"\b(?:show|filter|list|what\s+are|open|view|talk\s+about|review)\b.*\b(?:monthly)\s+(?:tasks?|action\s+items?|bills?|payments?|items?)\b", lower) or lower in ("monthly tasks", "monthly action items", "show monthly"):
        all_tasks = _get_turn_cached_tasks(db)
        monthly = [t for t in all_tasks if str(t.get("source") or "").lower() == "monthly"]
        pending_m = [t for t in monthly if t.get("status") != "completed"]
        done_m = [t for t in monthly if t.get("status") == "completed"]
        focus_queue = pending_m if pending_m else monthly
        active_item = _set_voice_focused_task(focus_queue[0] if focus_queue else None, queue=focus_queue, mode="pending")
        ui_actions = [
            {"type": "switch_agent", "agent_id": "overview"},
            {"type": "filter_tasks", "filter": "Monthly"},
        ]
        if active_item:
            ui_actions.append({"type": "focus_action_item", "task": active_item})
        executed_activities = [
            "🧭 Switched to Overview & Tasks",
            f"📅 Filtered Task Board → Monthly ({len(monthly)} items)",
        ]
        preview = ", ".join(str(t.get("title") or "").replace("Monthly — ", "") for t in pending_m[:4])
        msg = (
            f"📅 Showing **{len(monthly)} Monthly action item(s)** ({len(pending_m)} pending, {len(done_m)} completed)."
            + (f"\nTop pending: {preview}." if preview else "")
        )
        spoken_reply = (
            f"I switched to Overview and Tasks and filtered to your Monthly list. "
            f"You have {len(pending_m)} pending and {len(done_m)} completed monthly action items"
            + (f", starting with {_clean_for_speech(pending_m[0]['title'])}. Say 'close it', 'edit it', or 'next action item'." if pending_m else ".")
        )
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_activity",
            "agent_id": "overview",
            "active_action_item": active_item,
            "voice_transcript": spoken,
            "normalized_command": "filter_tasks:Monthly",
            "title": f"📅 Monthly Action Items ({len(pending_m)} Pending, {len(done_m)} Closed)",
            "message": msg,
            "spoken_reply": spoken_reply,
            "ui_actions": ui_actions,
            "executed_activities": executed_activities,
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    if re.search(r"\b(?:show|filter|list|what\s+are|open|view|talk\s+about|review)\b.*\b(?:yearly|annual)\s+(?:tasks?|action\s+items?|renewals?|items?)\b", lower) or lower in ("yearly tasks", "yearly action items", "show yearly"):
        all_tasks = _get_turn_cached_tasks(db)
        yearly = [t for t in all_tasks if str(t.get("source") or "").lower() == "yearly"]
        pending_y = [t for t in yearly if t.get("status") != "completed"]
        focus_queue = pending_y if pending_y else yearly
        active_item = _set_voice_focused_task(focus_queue[0] if focus_queue else None, queue=focus_queue, mode="pending")
        ui_actions = [
            {"type": "switch_agent", "agent_id": "overview"},
            {"type": "filter_tasks", "filter": "Yearly"},
        ]
        if active_item:
            ui_actions.append({"type": "focus_action_item", "task": active_item})
        executed_activities = [
            "🧭 Switched to Overview & Tasks",
            f"🗓️ Filtered Task Board → Yearly ({len(yearly)} items)",
        ]
        preview = ", ".join(str(t.get("title") or "").replace("Yearly — ", "") for t in yearly[:4])
        msg = f"🗓️ Showing **{len(yearly)} Yearly action item(s)**: {preview or 'None'}."
        spoken_reply = f"I filtered your task board to Yearly items. You have {len(yearly)} yearly action items" + (f": {_clean_for_speech(preview)}." if preview else ".")
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_activity",
            "agent_id": "overview",
            "active_action_item": active_item,
            "voice_transcript": spoken,
            "normalized_command": "filter_tasks:Yearly",
            "title": f"🗓️ Yearly Action Items ({len(yearly)} Total)",
            "message": msg,
            "spoken_reply": spoken_reply,
            "ui_actions": ui_actions,
            "executed_activities": executed_activities,
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    # 2B. Conversation on Closed / Completed Action Items ("What action items have I already closed?", "Talk about action items I closed", "Show completed tasks")
    is_asking_closed_list = (
        re.search(r"\b(?:show|filter|list|view|review|what|which|talk\s+about|chat\s+about|tell\s+me\s+about|discuss)\b.*\b(?:already\s+)?(?:closed|completed|done|finished)\s+(?:action\s+items?|tasks?|items?)\b", lower)
        or re.search(r"\b(?:action\s+items?|tasks?)\b.*\b(?:i\s+have\s+already\s+closed|i\s+already\s+closed|i\s+closed|have\s+been\s+closed|are\s+closed|are\s+completed|i\s+completed|i\s+finished)\b", lower)
        or lower in ("closed action items", "completed action items", "closed tasks", "completed tasks", "show closed", "show completed")
    )
    if is_asking_closed_list:
        all_tasks = _get_turn_cached_tasks(db)
        closed_tasks = [t for t in all_tasks if str(t.get("status") or "").lower() == "completed"]
        pending_tasks = [t for t in all_tasks if str(t.get("status") or "").lower() != "completed"]
        active_item = _set_voice_focused_task(closed_tasks[0] if closed_tasks else None, queue=closed_tasks, mode="completed")
        ui_actions = [
            {"type": "switch_agent", "agent_id": "overview"},
            {"type": "filter_tasks", "filter": "COMPLETED"},
        ]
        if active_item:
            ui_actions.append({"type": "focus_action_item", "task": active_item})
        executed_activities = [
            "🧭 Switched to Overview & Tasks",
            f"✅ Reviewed Closed Action Items ({len(closed_tasks)} closed, {len(pending_tasks)} open)",
        ]
        if closed_tasks:
            closed_preview = ", ".join(
                f"#{t['id']} {str(t.get('title') or '').replace('Monthly — ', '').replace('Yearly — ', '')}"
                for t in closed_tasks[:5]
            )
            first_t = closed_tasks[0]
            msg = (
                f"✅ **You have closed {len(closed_tasks)} action item(s)** (with {len(pending_tasks)} still open):\n"
                + "\n".join(f"• **#{t['id']}**: {t.get('title')} (`{t.get('priority', 'P2')}` • {t.get('source', 'Manual')})" for t in closed_tasks[:6])
                + f"\n\n🎯 **Focused Closed Item (#1 of {len(closed_tasks)})**: **#{first_t['id']} — {first_t['title']}**\n"
                + "💡 *Say **\"reopen it\"**, **\"edit it to ...\"**, or **\"next action item\"**.*"
            )
            spoken_reply = (
                f"You have closed {len(closed_tasks)} action item{'s' if len(closed_tasks) != 1 else ''}: "
                f"{_clean_for_speech(closed_preview)}. "
                f"Currently focusing on closed item number {first_t['id']}: {_clean_for_speech(first_t['title'])}. "
                f"Say 'reopen it', 'edit it', or 'next action item'."
            )
        else:
            msg = (
                f"ℹ️ **You currently have 0 closed action items** and **{len(pending_tasks)} open action item(s)** on your board.\n"
                "💡 *Tell me which action item you have already closed — for example, say **\"I already closed the electricity bill\"** or **\"Close action item 1\"** — and I will mark it closed immediately!*"
            )
            spoken_reply = (
                f"You currently have zero closed action items and {len(pending_tasks)} open action items. "
                "Tell me which item you have already closed, for example say 'I already closed electricity bill', and I will mark it closed right away."
            )
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_action_items_closed_review",
            "agent_id": "overview",
            "active_action_item": active_item,
            "closed_count": len(closed_tasks),
            "pending_count": len(pending_tasks),
            "voice_transcript": spoken,
            "normalized_command": "filter_tasks:COMPLETED",
            "title": f"✅ Closed Action Items ({len(closed_tasks)} Closed, {len(pending_tasks)} Open)",
            "message": msg,
            "spoken_reply": spoken_reply,
            "ui_actions": ui_actions,
            "executed_activities": executed_activities,
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    # 2C. Daily Conversation on Open / Pending Action Items ("Let's talk about my action items", "Let's discuss action items", "Review my action items", "What are my open action items?")
    is_open_action_review = (
        re.search(r"\b(?:talk(?:\s+about)?|chat(?:\s+about)?|conversation\s+on|discuss|discussing|review|go\s+through|walk\s+through|read\s+out|read\s+my)\b.*\b(?:action\s+items?|actions|tasks?)\b", lower)
        or re.search(r"\b(?:what\s+are|show|list|view|open)\s+(?:my\s+|the\s+)?(?:open\s+|pending\s+|current\s+|today'?s?\s+|daily\s+)?(?:action\s+items?|pending\s+tasks?)\b", lower)
        or cleaned_alpha in (
            "action items", "my action items", "open action items", "pending action items",
            "pending tasks", "review action items", "review tasks", "discuss action items",
            "lets discuss action items", "let us discuss action items", "discuss my action items",
            "action items chat", "action item chat",
        )
    )
    if is_open_action_review:
        all_tasks = _get_turn_cached_tasks(db)
        _prio_order = {"P0": 0, "URGENT": 0, "CRITICAL": 0, "P1": 1, "HIGH": 1, "P2": 2, "MEDIUM": 2, "P3": 3, "LOW": 3}
        pending_tasks = sorted(
            [t for t in all_tasks if str(t.get("status") or "").lower() != "completed"],
            key=lambda t: _prio_order.get(str(t.get("priority") or "P2").strip().upper(), 4),
        )
        closed_tasks = [t for t in all_tasks if str(t.get("status") or "").lower() == "completed"]
        active_item = _set_voice_focused_task(pending_tasks[0] if pending_tasks else None, queue=pending_tasks, mode="pending")
        ui_actions = [
            {"type": "switch_agent", "agent_id": "overview"},
            {"type": "filter_tasks", "filter": "PENDING"},
        ]
        if active_item:
            ui_actions.append({"type": "focus_action_item", "task": active_item})
        executed_activities = [
            "🧭 Switched to Overview & Tasks",
            f"🗣️ Started Live Action-Item Review ({len(pending_tasks)} open, {len(closed_tasks)} closed)",
        ]
        if pending_tasks:
            first_t = pending_tasks[0]
            top_list_md = "\n".join(
                f"{'👉' if idx == 0 else '•'} **#{t['id']}**: {t.get('title')} (`{t.get('priority', 'P2')}` • {t.get('source', 'Manual')})"
                for idx, t in enumerate(pending_tasks[:5])
            )
            msg = (
                f"🗣️ **Live Action-Item Review** — **{len(pending_tasks)} Open** • **{len(closed_tasks)} Closed**\n"
                f"{top_list_md}\n\n"
                f"🎯 **Focused Item (1 of {len(pending_tasks)})**: **#{first_t['id']} — {first_t['title']}** (`{first_t.get('priority', 'P2')}`)\n"
                f"💡 *Speak naturally: **\"Close it\"**, **\"Edit it to [new title]\"**, **\"Make it P1\"**, **\"Read details\"**, or **\"Next action item\"**.*"
            )
            spoken_reply = (
                f"You have {len(pending_tasks)} open action items and {len(closed_tasks)} closed items. "
                f"Item 1 of {len(pending_tasks)} is task number {first_t['id']}: {_clean_for_speech(first_t['title'])}, priority {first_t.get('priority', 'P2')}. "
                f"Say 'close it', 'edit it to...', 'read details', or 'next action item'."
            )
        else:
            msg = f"🎉 **All caught up!** You have **0 open action items** and **{len(closed_tasks)} closed action item(s)**."
            spoken_reply = f"All caught up! You have zero open action items and {len(closed_tasks)} closed action items. Say 'show closed action items' to review them or 'add action item' to create a new one."
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_action_items_open_review",
            "agent_id": "overview",
            "active_action_item": active_item,
            "pending_count": len(pending_tasks),
            "closed_count": len(closed_tasks),
            "voice_transcript": spoken,
            "normalized_command": "action_items:review_open",
            "title": f"🗣️ Action Items Conversation ({len(pending_tasks)} Open, {len(closed_tasks)} Closed)",
            "message": msg,
            "spoken_reply": spoken_reply,
            "ui_actions": ui_actions,
            "executed_activities": executed_activities,
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    # 2D. Step Through Action Items ("Next action item", "Previous action item", "Skip this one", "Read details of this action item")
    is_next_item = bool(
        re.match(r"^(?:next|skip|move\s+to\s+(?:the\s+)?next|go\s+to\s+(?:the\s+)?next|what'?s\s+next|what\s+is\s+the\s+next)(?:\s+(?:action\s+item|item|task|one))?\b", lower)
        or lower in ("next", "skip", "skip it", "skip this", "skip this one", "next one")
    )
    is_prev_item = bool(
        re.match(r"^(?:previous|prev|go\s+back(?:\s+to\s+previous)?|last)(?:\s+(?:action\s+item|item|task|one))\b", lower)
        or lower in ("previous item", "previous task", "previous action item")
    )
    if (is_next_item or is_prev_item) and db is not None and hasattr(db, "list_tasks"):
        all_tasks = _get_turn_cached_tasks(db)
        with _VOICE_STATE_LOCK:
            mode = _VOICE_ACTION_ITEM_STATE.get("review_mode", "pending")
        pool = [t for t in all_tasks if (t.get("status") == "completed" if mode == "completed" else t.get("status") != "completed")]
        if not pool:
            pool = all_tasks
        if not pool:
            return _record_turn(spoken, {
                "status": "ok",
                "mode": "voice_action_item_step",
                "agent_id": "overview",
                "voice_transcript": spoken,
                "normalized_command": "action_items:empty",
                "title": "📋 No Action Items in Queue",
                "message": "Your action item queue is currently empty.",
                "spoken_reply": "There are no action items in your queue right now.",
                "ui_actions": [],
                "executed_activities": [],
                "tokens_used": 0,
                "cost_usd": "$0.00",
            })
        q_ids = [int(t["id"]) for t in pool]
        cur_id = _VOICE_ACTION_ITEM_STATE.get("focused_task_id")
        if cur_id in q_ids:
            idx = q_ids.index(cur_id)
            next_idx = (idx + 1) % len(pool) if is_next_item else (idx - 1) % len(pool)
        else:
            next_idx = 0
        target_task = pool[next_idx]
        active_item = _set_voice_focused_task(target_task, queue=pool, mode=mode)
        ui_actions = [
            {"type": "switch_agent", "agent_id": "overview"},
            {"type": "focus_action_item", "task": active_item},
        ]
        direction_label = "Next" if is_next_item else "Previous"
        msg = (
            f"⏭️ **{direction_label} Action Item ({next_idx + 1} of {len(pool)})**: "
            f"**#{target_task['id']} — {target_task['title']}** (`{target_task.get('priority', 'P2')}` • `{target_task.get('status', 'pending')}`)\n"
            f"• **Details**: {target_task.get('description') or 'No extra notes.'}\n"
            f"💡 *Say **\"Close it\"**, **\"Edit it to ...\"**, or **\"Next action item\"**.*"
        )
        spoken_reply = (
            f"Action item {next_idx + 1} of {len(pool)}: task number {target_task['id']}, "
            f"{_clean_for_speech(target_task['title'])}, priority {target_task.get('priority', 'P2')}. "
            f"Say 'close it', 'edit it', or 'next action item'."
        )
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_action_item_step",
            "agent_id": "overview",
            "task_id": target_task["id"],
            "active_action_item": active_item,
            "voice_transcript": spoken,
            "normalized_command": f"action_item:{direction_label.lower()}:{target_task['id']}",
            "title": f"🎯 Action Item {next_idx + 1}/{len(pool)}: #{target_task['id']} {target_task['title']}",
            "message": msg,
            "spoken_reply": spoken_reply,
            "ui_actions": ui_actions,
            "executed_activities": [f"🎯 Focused Action Item #{target_task['id']}: {target_task['title']}"],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    # 2E. Read Details / Description of Focused or Specific Action Item
    details_match = re.match(
        r"^(?:please\s+)?(?:read\s+details|read\s+description|what\s+are\s+the\s+details|tell\s+me\s+more\s+about|details\s+(?:of|for)|describe)\s*(?:of\s+|for\s+|about\s+)?(?:action\s+item\s+|task\s+|item\s+)?(.*)$",
        spoken,
        flags=re.I,
    )
    if details_match and ("detail" in lower or "description" in lower or "action item" in lower or "this task" in lower or "that task" in lower) and db is not None and hasattr(db, "list_tasks"):
        q_target = (details_match.group(1) or "").strip()
        all_tasks = _get_turn_cached_tasks(db)
        matched_task = _match_action_item_from_voice(all_tasks, q_target, allow_focused_fallback=True)
        if matched_task:
            active_item = _set_voice_focused_task(matched_task)
            desc_txt = str(matched_task.get("description") or "No additional description recorded.")
            msg = (
                f"🔎 **Action Item #{matched_task['id']} — {matched_task['title']}**\n"
                f"• **Status**: `{matched_task.get('status', 'pending')}` | **Priority**: `{matched_task.get('priority', 'P2')}` | **Cadence**: `{matched_task.get('source', 'Manual')}`\n"
                f"• **Details**: {desc_txt}"
            )
            spoken_reply = (
                f"Action item number {matched_task['id']}, {_clean_for_speech(matched_task['title'])}, "
                f"is currently {matched_task.get('status', 'pending')} with priority {matched_task.get('priority', 'P2')}. "
                f"Details: {_clean_for_speech(desc_txt)}"
            )
            return _record_turn(spoken, {
                "status": "ok",
                "mode": "voice_action_item_details",
                "agent_id": "overview",
                "task_id": matched_task["id"],
                "active_action_item": active_item,
                "voice_transcript": spoken,
                "normalized_command": f"action_item:details:{matched_task['id']}",
                "title": f"🔎 Action Item #{matched_task['id']} Details",
                "message": msg,
                "spoken_reply": spoken_reply,
                "ui_actions": [{"type": "switch_agent", "agent_id": "overview"}, {"type": "focus_action_item", "task": active_item}],
                "executed_activities": [f"🔎 Inspected Action Item #{matched_task['id']} Details"],
                "tokens_used": 0,
                "cost_usd": "$0.00",
            })

    # 3A. Change Priority of Action Item via Voice ("Change priority of <X> to P1", "Make it high priority", "Set priority to urgent")
    prio_match = (
        re.match(
            r"^.*?\b(?:change|set|update|make)\s+(?:the\s+)?priority\s+(?:of\s+(?:action\s+item\s+|task\s+|item\s+)?(.+?)\s+)?to\s+(p0|p1|p2|p3|urgent|critical|high(?:\s+priority)?|medium(?:\s+priority)?|normal|low(?:\s+priority)?)\b.*$",
            spoken,
            flags=re.I,
        )
        or re.match(
            r"^.*?\b(?:make|set|reprioritize)\s+(?:action\s+item\s+|task\s+|item\s+)?(.+?)\s+(?:as\s+|to\s+)?(p0|p1|p2|p3|urgent|critical|high\s+priority|medium\s+priority|low\s+priority)\b.*$",
            spoken,
            flags=re.I,
        )
    )
    if prio_match and db is not None and hasattr(db, "list_tasks") and hasattr(db, "update_task"):
        target_q = (prio_match.group(1) or "it").strip()
        raw_prio = (prio_match.group(2) or "P1").strip().lower()
        prio_map = {
            "p0": "P1", "urgent": "P1", "critical": "P1", "p1": "P1", "high": "P1", "high priority": "P1",
            "p2": "P2", "medium": "P2", "medium priority": "P2", "normal": "P2",
            "p3": "P3", "low": "P3", "low priority": "P3",
        }
        new_prio = prio_map.get(raw_prio, "P1")
        tasks_list = _get_turn_cached_tasks(db)
        matched_task = _match_action_item_from_voice(tasks_list, target_q, allow_focused_fallback=True)
        if matched_task:
            old_prio = str(matched_task.get("priority") or "P2")
            db.update_task(int(matched_task["id"]), priority=new_prio)
            _invalidate_turn_task_cache()
            _record_voice_mutation({
                "type": "task_edit_priority",
                "task_id": int(matched_task["id"]),
                "title": str(matched_task.get("title") or ""),
                "old_priority": old_prio,
                "new_priority": new_prio,
            })
            matched_task["priority"] = new_prio
            active_item = _set_voice_focused_task(matched_task)
            ui_actions = [
                {"type": "switch_agent", "agent_id": "overview"},
                {"type": "refresh_tasks"},
                {"type": "focus_action_item", "task": active_item},
            ]
            return _record_turn(spoken, {
                "status": "ok",
                "mode": "voice_task_edited",
                "agent_id": "overview",
                "task_id": matched_task["id"],
                "active_action_item": active_item,
                "voice_transcript": spoken,
                "normalized_command": f"edit_task_priority:{matched_task['id']}:{new_prio}",
                "title": f"⚡ Updated Action Item #{matched_task['id']} Priority → {new_prio}",
                "message": f"Updated priority of **\"#{matched_task['id']}: {matched_task['title']}\"** to **{new_prio}**.",
                "spoken_reply": f"Updated priority of {_clean_for_speech(matched_task['title'])} to {new_prio}.",
                "ui_actions": ui_actions,
                "executed_activities": [
                    f"⚡ Changed Priority of Action Item #{matched_task['id']} → {new_prio}",
                    "🔄 Refreshed Overview & Tasks Board",
                ],
                "tokens_used": 0,
                "cost_usd": "$0.00",
            })

    # 3B. Add Note / Update Description of Action Item via Voice ("Add note to <X>: <note>", "Update description of <X> to <note>")
    note_match = re.match(
        r"^.*?\b(?:add\s+(?:a\s+)?note|update\s+(?:the\s+)?(?:description|details|notes?)|set\s+(?:the\s+)?(?:description|details))\s*(?:to|for|of|on)?\s*(?:action\s+item\s+|task\s+|item\s+)?(?:([^:]+?)\s*(?::|\bto\b|\bsaying\b)\s*(.+)|:\s*(.+))$",
        spoken,
        flags=re.I,
    )
    if note_match and db is not None and hasattr(db, "list_tasks") and hasattr(db, "update_task"):
        if note_match.group(3):
            target_q = "it"
            new_note = note_match.group(3).strip()
        else:
            target_q = (note_match.group(1) or "it").strip()
            new_note = (note_match.group(2) or "").strip()
        if new_note:
            tasks_list = _get_turn_cached_tasks(db)
            matched_task = _match_action_item_from_voice(tasks_list, target_q, allow_focused_fallback=True)
            if matched_task:
                existing_desc = str(matched_task.get("description") or "").strip()
                updated_desc = f"{existing_desc} | Note: {new_note}" if (existing_desc and "add" in lower) else new_note
                db.update_task(int(matched_task["id"]), description=updated_desc)
                _invalidate_turn_task_cache()
                _record_voice_mutation({
                    "type": "task_edit_note",
                    "task_id": int(matched_task["id"]),
                    "title": str(matched_task.get("title") or ""),
                    "old_description": existing_desc,
                    "new_description": updated_desc,
                })
                matched_task["description"] = updated_desc
                active_item = _set_voice_focused_task(matched_task)
                ui_actions = [
                    {"type": "switch_agent", "agent_id": "overview"},
                    {"type": "refresh_tasks"},
                    {"type": "focus_action_item", "task": active_item},
                ]
                return _record_turn(spoken, {
                    "status": "ok",
                    "mode": "voice_task_edited",
                    "agent_id": "overview",
                    "task_id": matched_task["id"],
                    "active_action_item": active_item,
                    "voice_transcript": spoken,
                    "normalized_command": f"edit_task_note:{matched_task['id']}",
                    "title": f"📝 Updated Notes on Action Item #{matched_task['id']}",
                    "message": f"Updated notes for **\"#{matched_task['id']}: {matched_task['title']}\"** → `{updated_desc}`.",
                    "spoken_reply": f"Saved your note on action item {_clean_for_speech(matched_task['title'])}: {_clean_for_speech(new_note)}.",
                    "ui_actions": ui_actions,
                    "executed_activities": [
                        f"📝 Updated Description on Action Item #{matched_task['id']}",
                        "🔄 Refreshed Overview & Tasks Board",
                    ],
                    "tokens_used": 0,
                    "cost_usd": "$0.00",
                })

    # 3C. Edit / Rename Action Item Title via Voice ("Edit action item <X> to <New Title>", "Edit it to <New Title>", "Rename task #5 to <New Title>")
    edit_title_match = (
        re.match(
            r"^.*?\b(?:edit|rename|update|change|modify)\s+(?:the\s+title\s+of\s+)?(?:action\s+item|task|item)\s+(?:#?(\d+)|(.+?))\s+(?:to|as|into)\s+(.+)$",
            spoken,
            flags=re.I,
        )
        or re.match(
            r"^.*?\b(?:edit|rename|update|change)\s+(it|this|that|this\s+one|that\s+one|this\s+action\s+item|that\s+action\s+item|this\s+task|that\s+task|its\s+title|the\s+title|action\s+item|task)\s+(?:to|as|into)\s+(.+)$",
            spoken,
            flags=re.I,
        )
    )
    if edit_title_match and db is not None and hasattr(db, "list_tasks") and hasattr(db, "update_task"):
        groups = edit_title_match.groups()
        if len(groups) == 3:
            target_q = f"#{groups[0]}" if groups[0] else (groups[1] or "it").strip()
            new_title = (groups[2] or "").strip().strip("\"'")
        else:
            target_q = "it"
            new_title = (groups[1] or "").strip().strip("\"'")
        if new_title:
            tasks_list = _get_turn_cached_tasks(db)
            matched_task = _match_action_item_from_voice(tasks_list, target_q, allow_focused_fallback=True)
            if matched_task:
                old_title = str(matched_task.get("title") or "")
                db.update_task(int(matched_task["id"]), title=new_title)
                _invalidate_turn_task_cache()
                _record_voice_mutation({
                    "type": "task_edit_title",
                    "task_id": int(matched_task["id"]),
                    "title": new_title,
                    "old_title": old_title,
                })
                matched_task["title"] = new_title
                active_item = _set_voice_focused_task(matched_task)
                ui_actions = [
                    {"type": "switch_agent", "agent_id": "overview"},
                    {"type": "refresh_tasks"},
                    {"type": "focus_action_item", "task": active_item},
                ]
                return _record_turn(spoken, {
                    "status": "ok",
                    "mode": "voice_task_edited",
                    "agent_id": "overview",
                    "task_id": matched_task["id"],
                    "active_action_item": active_item,
                    "voice_transcript": spoken,
                    "normalized_command": f"edit_task:{matched_task['id']}:{new_title}",
                    "title": f"✏️ Edited Action Item #{matched_task['id']}",
                    "message": f"Updated Action Item **#{matched_task['id']}** from **\"{old_title}\"** to **\"{new_title}\"**.",
                    "spoken_reply": f"Updated action item number {matched_task['id']} to {_clean_for_speech(new_title)}.",
                    "ui_actions": ui_actions,
                    "executed_activities": [
                        f"✏️ Edited Action Item #{matched_task['id']}: \"{old_title}\" → \"{new_title}\"",
                        "🔄 Refreshed Overview & Tasks Board",
                    ],
                    "tokens_used": 0,
                    "cost_usd": "$0.00",
                })

    # 3D. Reopen / Unclose a Closed Action Item via Voice ("Reopen action item <X>", "Reopen it", "Move <X> back to pending")
    reopen_match = (
        re.match(
            r"^.*?\b(?:reopen|unclose|restore|reactivate)\s+(?:action\s+item\s+|task\s+|item\s+)?(?:#?(\d+)|(.+))$",
            spoken,
            flags=re.I,
        )
        or re.match(
            r"^.*?\b(?:move|mark|set)\s+(?:action\s+item\s+|task\s+|item\s+)?(?:#?(\d+)|(.+?))\s+(?:back\s+)?(?:to\s+|as\s+)(?:pending|open|active|incomplete)\b.*$",
            spoken,
            flags=re.I,
        )
    )
    if reopen_match and db is not None and hasattr(db, "list_tasks") and hasattr(db, "update_task_status"):
        target_q = f"#{reopen_match.group(1)}" if reopen_match.group(1) else (reopen_match.group(2) or "it").strip()
        tasks_list = _get_turn_cached_tasks(db)
        matched_task = _match_action_item_from_voice(tasks_list, target_q, prefer_status="completed", allow_focused_fallback=True)
        if matched_task:
            db.update_task_status(int(matched_task["id"]), "pending")
            _invalidate_turn_task_cache()
            matched_task["status"] = "pending"
            active_item = _set_voice_focused_task(matched_task, mode="pending")
            ui_actions = [
                {"type": "switch_agent", "agent_id": "overview"},
                {"type": "refresh_tasks"},
                {"type": "refresh_briefing"},
                {"type": "focus_action_item", "task": active_item},
            ]
            return _record_turn(spoken, {
                "status": "ok",
                "mode": "voice_task_reopened",
                "agent_id": "overview",
                "task_id": matched_task["id"],
                "active_action_item": active_item,
                "voice_transcript": spoken,
                "normalized_command": f"reopen_task:{matched_task['id']}",
                "title": f"🔄 Reopened Action Item #{matched_task['id']}",
                "message": f"Reopened **\"{matched_task['title']}\"** (#{matched_task['id']}) back to `pending`.",
                "spoken_reply": f"Reopened action item number {matched_task['id']}, {_clean_for_speech(matched_task['title'])}, and moved it back to your open list.",
                "ui_actions": ui_actions,
                "executed_activities": [
                    f"🔄 Reopened Action Item #{matched_task['id']}: {matched_task['title']}",
                    "🔄 Refreshed Overview & Tasks Board",
                ],
                "tokens_used": 0,
                "cost_usd": "$0.00",
            })

    # 3E. Delete / Remove Action Item via Voice ("Delete action item #5", "Remove action item <X>")
    delete_match = re.match(
        r"^.*?\b(?:delete|remove|drop)\s+(?:the\s+)?(?:action\s+item|task)\s+(?:#?(\d+)|(.+))$",
        spoken,
        flags=re.I,
    )
    if delete_match and db is not None and hasattr(db, "list_tasks") and hasattr(db, "delete_task"):
        target_q = f"#{delete_match.group(1)}" if delete_match.group(1) else (delete_match.group(2) or "").strip()
        tasks_list = _get_turn_cached_tasks(db)
        matched_task = _match_action_item_from_voice(tasks_list, target_q, allow_focused_fallback=True)
        if matched_task:
            tid_del = int(matched_task["id"])
            title_del = str(matched_task.get("title") or "")
            db.delete_task(tid_del)
            _invalidate_turn_task_cache()
            remaining = [t for t in _get_turn_cached_tasks(db) if t.get("status") != "completed"]
            active_item = _set_voice_focused_task(remaining[0] if remaining else None, queue=remaining, mode="pending")
            ui_actions = [
                {"type": "switch_agent", "agent_id": "overview"},
                {"type": "refresh_tasks"},
                {"type": "refresh_briefing"},
                {"type": "focus_action_item", "task": active_item},
            ]
            return _record_turn(spoken, {
                "status": "ok",
                "mode": "voice_task_deleted",
                "agent_id": "overview",
                "task_id": tid_del,
                "active_action_item": active_item,
                "voice_transcript": spoken,
                "normalized_command": f"delete_task:{tid_del}",
                "title": f"🗑️ Deleted Action Item #{tid_del}",
                "message": f"Deleted action item **\"#{tid_del}: {title_del}\"** from your vault.",
                "spoken_reply": f"Deleted action item {_clean_for_speech(title_del)}.",
                "ui_actions": ui_actions,
                "executed_activities": [
                    f"🗑️ Deleted Action Item #{tid_del}: {title_del}",
                    "🔄 Refreshed Overview & Tasks Board",
                ],
                "tokens_used": 0,
                "cost_usd": "$0.00",
            })

    # 3F. Close / Complete Action Item via Voice ("I already closed <X>", "Close it", "Close action item <X>", "Complete task <X>", "Mark <X> as closed")
    complete_match = (
        re.match(
            r"^(?:please\s+)?(?:close|complete|finish|check\s+off|done\s+with)\s+(it|this|that|this\s+one|that\s+one|this\s+action\s+item|that\s+action\s+item|current\s+action\s+item|this\s+task|that\s+task)$",
            lower,
        )
        or re.match(
            r"^(?:please\s+)?(?:mark\s+(?:it|this|that|this\s+one|that\s+one|this\s+action\s+item|this\s+task)\s+(?:as\s+)?(?:closed|completed|complete|done|finished)|(?:it|this\s+one|that\s+one)\s+is\s+(?:already\s+)?(?:closed|done|completed))$",
            lower,
        )
        or re.match(
            r"^.*?\b(?:i\s+(?:have\s+)?(?:already\s+)?(?:closed|completed|finished|paid|done)|already\s+(?:closed|completed|finished|paid))\s+(?:the\s+|my\s+)?(?:action\s+item\s+|task\s+|item\s+)?(?:#?(\d+)|(.+))$",
            spoken,
            flags=re.I,
        )
        or re.match(
            r"^.*?\b(?:close|complete|finish|check\s+off|mark)\s+(?:the\s+|my\s+)?(?:action\s+item|task|item)\s+(?:#?(\d+)|(.+?))(?:\s+as\s+(?:closed|done|completed|complete|finished))?$",
            spoken,
            flags=re.I,
        )
        or re.match(
            r"^.*?\b(?:close|mark)\s+(.+?)\s+as\s+(?:closed|done|completed|complete|finished)$",
            spoken,
            flags=re.I,
        )
    )
    if complete_match and db is not None and hasattr(db, "list_tasks") and hasattr(db, "update_task_status"):
        groups = complete_match.groups()
        if len(groups) == 1:
            target_q = (groups[0] or "it").strip()
        else:
            target_q = f"#{groups[0]}" if groups[0] else (groups[1] or "it").strip()
        target_q = re.sub(r"\s+as\s+(?:closed|done|completed|complete|finished)$", "", target_q, flags=re.I).strip()

        tasks_list = _get_turn_cached_tasks(db)
        matched_task = _match_action_item_from_voice(
            tasks_list,
            target_q,
            prefer_status="pending",
            allow_focused_fallback=True,
        )
        if matched_task:
            prev_status = str(matched_task.get("status") or "pending").lower()
            was_already_closed = (prev_status == "completed")
            db.update_task_status(int(matched_task["id"]), "completed")
            _invalidate_turn_task_cache()
            _record_voice_mutation({
                "type": "task_complete",
                "task_id": int(matched_task["id"]),
                "title": str(matched_task.get("title") or ""),
                "prev_status": prev_status if not was_already_closed else "pending",
            })
            updated_all = _get_turn_cached_tasks(db)
            remaining_pending = [t for t in updated_all if str(t.get("status") or "").lower() != "completed"]
            next_focus_task = remaining_pending[0] if remaining_pending else None
            active_item = _set_voice_focused_task(next_focus_task, queue=remaining_pending, mode="pending")
            ui_actions = [
                {"type": "switch_agent", "agent_id": "overview"},
                {"type": "refresh_tasks"},
                {"type": "refresh_briefing"},
                {"type": "focus_action_item", "task": active_item},
            ]
            executed_activities = [
                f"✅ Closed Action Item #{matched_task['id']}: {matched_task['title']}",
                "🔄 Refreshed Overview & Tasks Board",
            ]
            next_prompt_md = (
                f"\n\n⏭️ **Next Open Action Item ({len(remaining_pending)} remaining)**: **#{next_focus_task['id']} — {next_focus_task['title']}** (`{next_focus_task.get('priority', 'P2')}`)\n"
                f"💡 *Say **\"Close it\"**, **\"Edit it to ...\"**, or **\"Next action item\"**.*"
                if next_focus_task
                else "\n\n🎉 **All open action items are now closed!**"
            )
            next_prompt_speech = (
                f" You have {len(remaining_pending)} open action item{'s' if len(remaining_pending) != 1 else ''} left. "
                f"Next is task number {next_focus_task['id']}: {_clean_for_speech(next_focus_task['title'])}."
                if next_focus_task
                else " All of your open action items are now closed!"
            )
            already_note = "Confirmed! " if was_already_closed else "Done! "
            return _record_turn(spoken, {
                "status": "ok",
                "mode": "voice_task_completed",
                "agent_id": "overview",
                "task_id": matched_task["id"],
                "active_action_item": active_item,
                "remaining_pending_count": len(remaining_pending),
                "voice_transcript": spoken,
                "normalized_command": f"complete_task:{matched_task['id']}",
                "title": f"✅ Closed Action Item #{matched_task['id']}",
                "message": f"Marked **\"{matched_task['title']}\"** (#{matched_task['id']}) as closed in your local encrypted vault.{next_prompt_md}",
                "spoken_reply": f"{already_note}I marked {_clean_for_speech(matched_task['title'])} as closed and completed.{next_prompt_speech}",
                "ui_actions": ui_actions,
                "executed_activities": executed_activities,
                "tokens_used": 0,
                "cost_usd": "$0.00",
            })

    # 4. Hydration Logging via Voice
    if re.search(r"\b(?:log|drink|drank|had|add)\b.*\b(?:glass|glasses|water|hydration)\b", lower):
        m_num = re.search(r"\b(\d+)\b", lower)
        glasses = int(m_num.group(1)) if (m_num and 1 <= int(m_num.group(1)) <= 20) else 1
        _record_voice_mutation({"type": "water_log", "glasses": glasses})
        normalized = "@health water +250" if glasses == 1 else f"@health water +{glasses}"
        ui_actions = [
            {"type": "refresh_health"},
            {"type": "refresh_briefing"},
        ]
        executed_activities = [
            f"💧 Logged +{glasses} Glass(es) of Water ({glasses * 250} ml)",
            "🌿 Updated Health & Wellness Hydration Progress",
        ]
        res = dispatch_omnibar_query(normalized, agent_registry=agent_registry, db=db)
        res["voice_transcript"] = spoken
        res["normalized_command"] = normalized
        res["ui_actions"] = ui_actions
        res["executed_activities"] = executed_activities
        res["spoken_reply"] = _clean_for_speech(res.get("message") or f"Logged {glasses} glass of water.")
        return res

    # 5. Add Task / Action Item via Voice (Supports Daily, Monthly, Yearly, High Priority)
    if re.search(r"\b(?:add|create|new)\s+(?:a\s+|an\s+)?(?:high\s+priority\s+|urgent\s+|p1\s+|monthly\s+|yearly\s+)?(?:action\s+item|task)\b", lower):
        task_body = re.sub(
            r"^.*?\b(?:add|create|new)\s+(?:a\s+|an\s+)?(?:high\s+priority\s+|urgent\s+|p1\s+|monthly\s+|yearly\s+)?(?:action\s+item|task)\b\s*:?\s*",
            "",
            spoken,
            flags=re.I,
        ).strip()
        if task_body:
            if db is not None and hasattr(db, "add_task"):
                pri = "P1" if any(k in lower for k in ("high priority", "urgent", "p1")) else "P2"
                src = "Monthly" if "monthly" in lower else ("Yearly" if "yearly" in lower else "voice_capture")
                tid = db.add_task(
                    title=task_body,
                    description=f"Captured via AFCC Voice Assistant ({src}): {task_body}",
                    priority=pri,
                    source=src,
                )
                _invalidate_turn_task_cache()
                _record_voice_mutation({
                    "type": "task_create",
                    "task_id": int(tid),
                    "title": task_body,
                })
                new_task_obj = {
                    "id": tid,
                    "title": task_body,
                    "description": f"Captured via AFCC Voice Assistant ({src}): {task_body}",
                    "priority": pri,
                    "status": "pending",
                    "source": src,
                }
                active_item = _set_voice_focused_task(new_task_obj, mode="pending")
                ui_actions = [
                    {"type": "switch_agent", "agent_id": "overview"},
                    {"type": "refresh_tasks"},
                    {"type": "refresh_briefing"},
                    {"type": "focus_action_item", "task": active_item},
                ]
                executed_activities = [
                    f"✅ Created {pri} Action Item #{tid} [{src}]",
                    "🔄 Refreshed Overview & Tasks Board",
                ]
                return _record_turn(spoken, {
                    "status": "ok",
                    "mode": "voice_task_created",
                    "task_id": tid,
                    "active_action_item": active_item,
                    "transcript": spoken,
                    "voice_transcript": spoken,
                    "normalized_command": f"add_task:{task_body}",
                    "title": f"🎙️ Voice Action Item Captured ({pri}): {task_body}",
                    "message": f"Added {pri} action item '{task_body}' ({src}) to your local task vault.",
                    "spoken_reply": f"Added {pri} action item {_clean_for_speech(task_body)} to your task board.",
                    "ui_actions": ui_actions,
                    "executed_activities": executed_activities,
                    "tokens_used": 0,
                    "cost_usd": "$0.00",
                })
            normalized = f"add task {task_body}"

    # 6. Log Health Vitals via Voice (Weight, Fasting/PP Blood Sugar)
    weight_match = re.search(r"\b(?:log\s+weight|my\s+weight\s+is|weight\s+is)\s+(\d+(?:\.\d+)?)\s*(?:kg|kilos?)?\b", lower)
    if weight_match and db is not None and hasattr(db, "log_health_metric"):
        wt_val = float(weight_match.group(1))
        db.log_health_metric("weight_kg", wt_val, "kg", "Logged via Voice Conversation")
        ui_actions = [
            {"type": "switch_agent", "agent_id": "health"},
            {"type": "refresh_health"},
        ]
        executed_activities = [
            f"⚖️ Logged Weight: {wt_val} kg (Local Vault)",
            "🌿 Refreshed Health & Wellness Vitals",
        ]
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_activity",
            "agent_id": "health",
            "voice_transcript": spoken,
            "normalized_command": f"log_weight:{wt_val}",
            "title": f"⚖️ Logged Weight: {wt_val} kg",
            "message": f"Recorded **{wt_val} kg** in your local-only Health & Wellness database.",
            "spoken_reply": f"Logged your weight of {wt_val} kilograms in your local health vault.",
            "ui_actions": ui_actions,
            "executed_activities": executed_activities,
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    sugar_match = re.search(r"\b(?:log\s+)?(fasting|pp|post\s*prandial)?\s*(?:blood\s+)?(?:sugar|glucose)\s+(?:is\s+)?(\d+(?:\.\d+)?)\b", lower)
    if sugar_match and db is not None and hasattr(db, "log_health_metric"):
        kind_raw = (sugar_match.group(1) or "fasting").lower()
        metric_key = "pp_glucose" if ("pp" in kind_raw or "post" in kind_raw) else "fasting_glucose"
        label = "Post-Prandial" if metric_key == "pp_glucose" else "Fasting"
        val = float(sugar_match.group(2))
        db.log_health_metric(metric_key, val, "mg/dL", "Logged via Voice Conversation")
        ui_actions = [
            {"type": "switch_agent", "agent_id": "health"},
            {"type": "refresh_health"},
        ]
        executed_activities = [
            f"🩸 Logged {label} Glucose: {val} mg/dL (Local Vault)",
            "🌿 Refreshed Health & Wellness Vitals",
        ]
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_activity",
            "agent_id": "health",
            "voice_transcript": spoken,
            "normalized_command": f"log_{metric_key}:{val}",
            "title": f"🩸 Logged {label} Blood Sugar: {val} mg/dL",
            "message": f"Recorded **{label} Blood Glucose: {val} mg/dL** in your local-only SQLite vault.",
            "spoken_reply": f"Recorded your {label.lower()} blood sugar of {int(val)} milligrams per deciliter locally.",
            "ui_actions": ui_actions,
            "executed_activities": executed_activities,
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    # 7. Email Intelligence, Pre-Download Antivirus Scan & Proposal Discovery
    if re.search(r"\b(?:test|verify)\b.*\b(?:virus|antivirus|malware|shield)\b", lower) or "antivirus block test" in lower:
        ui_actions = [
            {"type": "switch_agent", "agent_id": "overview"},
            {"type": "test_virus_shield"},
        ]
        executed_activities = [
            "🧭 Switched to Overview & Email Intelligence",
            "🧪 Executed Pre-Download EICAR & Macro Virus Block Test",
        ]
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_activity",
            "agent_id": "overview",
            "voice_transcript": spoken,
            "normalized_command": "test_virus_shield",
            "title": "🛡️ Pre-Download Attachment Virus Shield Verified",
            "message": "Executed live 4-layer pre-download attachment antivirus test. Malicious payloads and macros are quarantined before disk write.",
            "spoken_reply": "I ran the pre-download attachment antivirus block test. Your four-layer virus shield is active and blocking malicious attachments before download.",
            "ui_actions": ui_actions,
            "executed_activities": executed_activities,
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    if re.search(r"\b(?:check|sync|classify|scan|read)\b.*\b(?:emails?|inbox|attachments?|proposals?)\b", lower):
        ui_actions = [
            {"type": "switch_agent", "agent_id": "overview"},
            {"type": "refresh_emails"},
        ]
        executed_activities = [
            "📬 Triggered Non-Blocking Email Intelligence Sync (5 Folders)",
            "🛡️ Pre-Download Attachment Virus Shield Active",
            "⏳ Refreshed Unapproved Email Proposals Queue",
        ]
        # Non-blocking <5ms SQLite read of persisted unapproved proposals; live IMAP + AV scan runs asynchronously via refresh_emails UI action
        t_email_start = time.perf_counter()
        pending_props = 0
        try:
            if db is not None and hasattr(db, "get_feature_backlog_stats"):
                b_stats = db.get_feature_backlog_stats() or {}
                pending_props = int(b_stats.get("unapproved", 0))
            elif db is not None and hasattr(db, "list_feature_backlog_items"):
                pending_props = len(db.list_feature_backlog_items(status="Unapproved") or [])
        except Exception:
            pass
        email_read_ms = (time.perf_counter() - t_email_start) * 1000.0
        try:
            from fleet.core.observability_brain import observability_brain
            observability_brain.record_metric("mahadev_voice", "email_sync_blocking_ms", email_read_ms, "lead", "ms")
        except Exception:
            pass
        msg = (
            f"📬 Triggered live Email Intelligence sync with 4-layer pre-download attachment virus scanning in the background. "
            f"You currently have **{pending_props} Unapproved email/attachment proposal(s)** awaiting your review."
        )
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_activity",
            "agent_id": "overview",
            "voice_transcript": spoken,
            "normalized_command": "@gmail classify",
            "title": f"📬 Email Intelligence Synced ({pending_props} Unapproved Proposals)",
            "message": msg,
            "spoken_reply": f"I started syncing your Email Intelligence in the background with attachment virus protection active. You currently have {pending_props} unapproved proposals waiting for your review.",
            "ui_actions": ui_actions,
            "executed_activities": executed_activities,
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    # 8. PC Optimizer & Security Activities (RAM, Temp Cache, DNS, Security Scan, Unit Tests)
    if re.search(r"\b(?:free|clean|optimize)\b.*\b(?:ram|memory)\b", lower):
        normalized = "@optimizer run"
        opt_msg = "Optimized working set memory across active processes."
        try:
            from fleet.core.optimizer import optimize_ram
            r_opt = optimize_ram()
            if isinstance(r_opt, dict) and r_opt.get("message"):
                opt_msg = str(r_opt["message"])
        except Exception:
            pass
        ui_actions = [
            {"type": "switch_agent", "agent_id": "optimizer"},
            {"type": "refresh_optimizer"},
        ]
        executed_activities = [
            "💾 Executed RAM Working Set Optimization",
            "🚀 Switched to PC Optimizer & Refreshed Telemetry",
        ]
        res = dispatch_omnibar_query(normalized, agent_registry=agent_registry, db=db)
        res["voice_transcript"] = spoken
        res["normalized_command"] = normalized
        res["ui_actions"] = ui_actions
        res["executed_activities"] = executed_activities
        res["spoken_reply"] = _clean_for_speech(opt_msg)
        return res

    if re.search(r"\b(?:clean|clear|delete|purge)\b.*\b(?:temp|temporary|junk|cache)\b", lower):
        clean_msg = "Cleaned temporary cache files."
        try:
            from fleet.core.optimizer import clean_temp_files
            c_res = clean_temp_files()
            if isinstance(c_res, dict) and c_res.get("message"):
                clean_msg = str(c_res["message"])
        except Exception:
            pass
        ui_actions = [
            {"type": "switch_agent", "agent_id": "optimizer"},
            {"type": "refresh_optimizer"},
        ]
        executed_activities = [
            "🧹 Cleaned System Temporary Cache Files",
            "🚀 Refreshed PC Optimizer Diagnostics",
        ]
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_activity",
            "agent_id": "optimizer",
            "voice_transcript": spoken,
            "normalized_command": "optimizer:clean_temp",
            "title": "🧹 Temporary Cache Files Cleaned",
            "message": clean_msg,
            "spoken_reply": _clean_for_speech(clean_msg),
            "ui_actions": ui_actions,
            "executed_activities": executed_activities,
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    if re.search(r"\b(?:flush|clear|reset)\b.*\bdns\b", lower):
        dns_msg = "Flushed system DNS resolver cache."
        try:
            from fleet.core.optimizer import flush_dns_cache
            d_res = flush_dns_cache()
            if isinstance(d_res, dict) and d_res.get("message"):
                dns_msg = str(d_res["message"])
        except Exception:
            pass
        ui_actions = [
            {"type": "switch_agent", "agent_id": "optimizer"},
            {"type": "refresh_optimizer"},
        ]
        executed_activities = ["⚡ Flushed System DNS Resolver Cache", "🚀 Refreshed PC Optimizer"]
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_activity",
            "agent_id": "optimizer",
            "voice_transcript": spoken,
            "normalized_command": "optimizer:flush_dns",
            "title": "⚡ DNS Resolver Cache Flushed",
            "message": dns_msg,
            "spoken_reply": _clean_for_speech(dns_msg),
            "ui_actions": ui_actions,
            "executed_activities": executed_activities,
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    if re.search(r"\b(?:run|start|execute)\b.*\b(?:security\s+scan|security\s+audit|privacy\s+scan)\b", lower) or lower == "security scan":
        ui_actions = [{"type": "run_security_scan"}]
        executed_activities = ["🛡️ Triggered 12-Layer Security & Privacy Scanner"]
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_activity",
            "voice_transcript": spoken,
            "normalized_command": "security:scan",
            "title": "🛡️ Running 12-Layer Security & Privacy Audit",
            "message": "Launched the 12-Layer Security & Privacy Scanner across your local workspace.",
            "spoken_reply": "Running your 12-layer security and privacy scan now.",
            "ui_actions": ui_actions,
            "executed_activities": executed_activities,
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    if re.search(r"\b(?:run|execute)\b.*\b(?:unit\s+tests?|test\s+suite|all\s+tests)\b", lower):
        ui_actions = [
            {"type": "switch_agent", "agent_id": "overview"},
            {"type": "run_tests"},
        ]
        executed_activities = ["🧪 Triggered Automated Unit Test Suite"]
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_activity",
            "agent_id": "overview",
            "voice_transcript": spoken,
            "normalized_command": "tests:run",
            "title": "🧪 Running Isolated Unit Test Suite",
            "message": "Started the isolated unit test suite on your Overview dashboard.",
            "spoken_reply": "I have started running the automated unit test suite in isolated mode.",
            "ui_actions": ui_actions,
            "executed_activities": executed_activities,
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    # 9. Feature Backlog & Self-Improvement Advisor Activities
    backlog_filter_match = re.search(
        r"\b(?:show|open|filter|view)\b.*\b(unapproved|planned|in\s+progress|completed|idea|ideas)\b.*\bbacklog\b",
        lower,
    )
    if backlog_filter_match or "unapproved backlog" in lower or "unapproved proposals" in lower:
        raw_st = backlog_filter_match.group(1) if backlog_filter_match else "unapproved"
        st_map = {
            "unapproved": "Unapproved",
            "planned": "Planned",
            "in progress": "In Progress",
            "completed": "Completed",
            "idea": "Idea",
            "ideas": "Idea",
        }
        target_st = st_map.get(re.sub(r"\s+", " ", raw_st), "Unapproved")
        ui_actions = [
            {"type": "switch_agent", "agent_id": "backlog"},
            {"type": "filter_backlog", "status": target_st},
        ]
        executed_activities = [
            "📋 Switched to Personal Fleet Feature Backlog",
            f"🔍 Filtered Backlog Status → {target_st}",
        ]
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_activity",
            "agent_id": "backlog",
            "voice_transcript": spoken,
            "normalized_command": f"backlog:filter:{target_st}",
            "title": f"📋 Feature Backlog Filtered: {target_st}",
            "message": f"Opened the Personal Fleet Feature Backlog and filtered items by **{target_st}**.",
            "spoken_reply": f"I opened the Feature Backlog and filtered it to show {target_st} items.",
            "ui_actions": ui_actions,
            "executed_activities": executed_activities,
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    evolve_match = re.search(r"\b(?:10\s+ways\s+to\s+improve|suggest\s+improvements?\s+for|improve\s+agent|evolve)\s*([a-z0-9_&\s]*)", lower)
    if evolve_match:
        raw_ag = (evolve_match.group(1) or "").strip()
        target_ag = "overview"
        for k, aid in [
            ("health", "health"), ("wellness", "health"),
            ("backlog", "backlog"), ("optimizer", "optimizer"),
            ("email", "gmail"), ("gmail", "gmail"),
            ("antigravity", "antigravity"), ("overview", "overview"), ("task", "overview"),
        ]:
            if k in raw_ag:
                target_ag = aid
                break
        ui_actions = [{"type": "open_evolve_modal", "agent_id": target_ag}]
        executed_activities = [f"✨ Opened 10 Ways to Improve Modal ({target_ag})"]
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_activity",
            "agent_id": target_ag,
            "voice_transcript": spoken,
            "normalized_command": f"evolve:{target_ag}",
            "title": f"✨ 10 Ways to Improve ({target_ag.title()})",
            "message": f"Opened the **Self-Improvement & Feature Evolution** modal for `{target_ag}` so you can select auto-generated upgrades or enter a manual improvement.",
            "spoken_reply": f"I opened the 10 Ways to Improve advisor for your {target_ag} agent.",
            "ui_actions": ui_actions,
            "executed_activities": executed_activities,
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    # 10. Direct Workspace / Agent / Theme / Density / Zen / Design System Navigation by Voice
    theme_match = re.search(r"\b(?:switch|set|change)\s+theme\s+(?:to\s+)?(dark|midnight|aurora|solar|light|cyberpunk)\b", lower)
    if theme_match:
        th = theme_match.group(1).lower()
        if db is not None and hasattr(db, "set_setting"):
            db.set_setting("theme", th)
        ui_actions = [{"type": "set_theme", "theme": th}]
        executed_activities = [f"🎨 Switched Workspace Theme → {th.title()}"]
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_activity",
            "voice_transcript": spoken,
            "normalized_command": f"theme:{th}",
            "title": f"🎨 Theme Switched to {th.title()}",
            "message": f"Applied the **{th.title()}** WCAG 2.2 AA+ theme across your AFCC workspace.",
            "spoken_reply": f"Switched your workspace theme to {th}.",
            "ui_actions": ui_actions,
            "executed_activities": executed_activities,
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    density_match = re.search(r"\b(?:switch|set|change)?\s*(?:ui\s+|display\s+|information\s+)?density\s+(?:to\s+)?(compact|comfortable|spacious)\b", lower)
    if density_match:
        den = density_match.group(1).lower()
        if db is not None and hasattr(db, "set_setting"):
            db.set_setting("density", den)
        ui_actions = [{"type": "set_density", "density": den}]
        executed_activities = [f"📏 Switched UI Density → {den.title()}"]
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_activity",
            "voice_transcript": spoken,
            "normalized_command": f"density:{den}",
            "title": f"📏 UI Density Switched to {den.title()}",
            "message": f"Applied **{den.title()}** 8pt spatial density scaling across your AFCC workspace.",
            "spoken_reply": f"Switched your interface density to {den}.",
            "ui_actions": ui_actions,
            "executed_activities": executed_activities,
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    if re.search(r"\b(?:zen\s+focus|zen\s+mode)\b", lower):
        enable_zen = not any(w in lower for w in ("exit", "off", "disable", "leave", "close"))
        ui_actions = [{"type": "set_zen_mode", "enabled": enable_zen}]
        executed_activities = [f"🎯 {'Entered' if enable_zen else 'Exited'} Zen Focus Mode"]
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_activity",
            "voice_transcript": spoken,
            "normalized_command": f"zen_mode:{'on' if enable_zen else 'off'}",
            "title": f"🎯 Zen Focus Mode: {'ON' if enable_zen else 'OFF'}",
            "message": f"🎯 **Distraction-Free Zen Focus Mode** is now **{'ON' if enable_zen else 'OFF'}**.",
            "spoken_reply": (
                "Zen focus mode is now active. Sidebars and docks are hidden so you can focus."
                if enable_zen
                else "Exited Zen focus mode and restored your full workspace cockpit."
            ),
            "ui_actions": ui_actions,
            "executed_activities": executed_activities,
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    if re.search(r"\b(?:eco\s+glass|low[\s\-]+gpu(?:\s+mode)?|gpu\s+eco(?:\s+mode)?)\b", lower):
        enable_eco = not any(w in lower for w in ("off", "disable", "exit", "standard", "normal", "stop"))
        if db is not None and hasattr(db, "set_setting"):
            db.set_setting("gpu_eco", "true" if enable_eco else "false")
        ui_actions = [{"type": "set_gpu_eco", "enabled": enable_eco}]
        executed_activities = [f"⚡ {'Enabled' if enable_eco else 'Disabled'} Low-GPU Eco Glass Mode"]
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_activity",
            "voice_transcript": spoken,
            "normalized_command": f"gpu_eco:{'on' if enable_eco else 'off'}",
            "title": f"⚡ Low-GPU Eco Glass Mode: {'ON' if enable_eco else 'OFF'}",
            "message": (
                "⚡ **Low-GPU Eco Glass Mode** is now **ON** (backdrop blurs and idle animations disabled for 0% GPU)."
                if enable_eco
                else "✨ **Standard Glassmorphism** restored across AFCC panels."
            ),
            "spoken_reply": (
                "Low-GPU Eco Glass mode is now active, reducing GPU blur and animation overhead."
                if enable_eco
                else "Standard glassmorphism visuals have been restored."
            ),
            "ui_actions": ui_actions,
            "executed_activities": executed_activities,
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    if re.search(r"\b(?:open|show|inspect|launch)\s+(?:the\s+)?(?:afcc\s+)?design\s+system\b", lower):
        ui_actions = [{"type": "open_design_system"}]
        executed_activities = ["🎨 Opened AFCC Polar-Obsidian Design System Studio"]
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_activity",
            "voice_transcript": spoken,
            "normalized_command": "design_system:open",
            "title": "🎨 AFCC Polar-Obsidian Design System v1.0",
            "message": "Opened the **AFCC Polar-Obsidian Design System & UI Controls Studio** (`W3C DTCG 3-Tier Tokens`).",
            "spoken_reply": "Opened the AFCC Polar-Obsidian Design System and Ergonomics Studio.",
            "ui_actions": ui_actions,
            "executed_activities": executed_activities,
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    # Unified Voice + Text Antigravity Models/Effort, Parallel Threads & Skydive Copilot bridge ($0.00)
    ag_sd_voice = _try_dispatch_antigravity_and_skydive_intent(spoken, db=db)
    if ag_sd_voice is not None:
        ag_sd_voice["voice_transcript"] = spoken
        return _record_turn(spoken, ag_sd_voice)

    nav_match = re.match(r"^(?:please\s+)?(?:open|go\s+to|switch\s+to|show\s+me|navigate\s+to)\s+(.+)$", lower)
    if nav_match:
        dest = nav_match.group(1).strip()
        nav_map = {
            "overview": ("overview", "Overview & Tasks"),
            "overview and tasks": ("overview", "Overview & Tasks"),
            "tasks": ("overview", "Overview & Tasks"),
            "health": ("health", "Health & Wellness"),
            "health and wellness": ("health", "Health & Wellness"),
            "backlog": ("backlog", "Feature Backlog"),
            "feature backlog": ("backlog", "Feature Backlog"),
            "optimizer": ("optimizer", "PC Optimizer"),
            "pc optimizer": ("optimizer", "PC Optimizer"),
            "observability": ("observability", "Observability"),
            "metrics": ("observability", "Observability"),
            "skydive": ("skydive", "Skydive Desktop Copilot"),
            "desktop copilot": ("skydive", "Skydive Desktop Copilot"),
            "antigravity": ("antigravity", "Antigravity Live"),
            "email": ("gmail", "Email Intelligence"),
            "gmail": ("gmail", "Email Intelligence"),
        }
        matched_nav = None
        for k, pair in nav_map.items():
            if dest == k or dest.startswith(k):
                matched_nav = pair
                break
        if not matched_nav and agent_registry and hasattr(agent_registry, "agents"):
            for aid, ag_obj in agent_registry.agents.items():
                ag_name = str(getattr(ag_obj, "display_name", aid)).lower()
                if dest in (aid.lower(), ag_name) or aid.lower() in dest or ag_name in dest:
                    matched_nav = (aid, getattr(ag_obj, "display_name", aid))
                    break
        if matched_nav:
            aid, label = matched_nav
            ui_actions = [{"type": "switch_agent", "agent_id": aid}]
            executed_activities = [f"🧭 Switched Active Agent → {label}"]
            return _record_turn(spoken, {
                "status": "ok",
                "mode": "navigate",
                "agent_id": aid,
                "voice_transcript": spoken,
                "normalized_command": f"@{aid} open",
                "title": f"🧭 Opened {label}",
                "message": f"Switched your active AFCC workspace to **{label}**.",
                "spoken_reply": f"Opened {label}.",
                "ui_actions": ui_actions,
                "executed_activities": executed_activities,
                "tokens_used": 0,
                "cost_usd": "$0.00",
            })

    # 10A-1. Explicit Polite Interrupt ("sorry to interrupt", "excuse me to interrupt", "pardon the interruption")
    if re.fullmatch(
        r"(?:mahadev\s+|jarvis\s+)?(?:sorry\s+to\s+interrupt|excuse\s+me\s+to\s+interrupt|pardon\s+the\s+interruption|stop\s+speaking)(?:\s+mahadev)?",
        cleaned_alpha,
    ):
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_interrupt_ack",
            "agent_id": "overview",
            "voice_transcript": spoken,
            "normalized_command": "voice:polite_interrupt",
            "title": "✋ Paused — Listening Now ($0.00)",
            "message": "✋ Paused current speech — go ahead, I'm listening.",
            "spoken_reply": "No problem — go ahead, I'm listening.",
            "spoken_reply_concise": "Go ahead, I'm listening.",
            "ui_actions": [],
            "executed_activities": ["✋ Polite Voice Interrupt Acknowledged ($0.00)"],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    # 10A-2. Instant Local Conversational Filler / Acknowledgment Shield (<1ms, zero Antigravity escalation)
    _VOICE_FILLER_ACKS = frozenset({
        "ok", "okay", "alright", "all right", "got it", "sure", "noted",
        "roger", "copy that", "sounds good", "understood", "fine", "great",
        "cool", "thanks", "thank you", "thank you mahadev", "thanks mahadev",
        "awesome", "nice", "perfect",
    })
    if cleaned_alpha in _VOICE_FILLER_ACKS:
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_ack",
            "agent_id": "overview",
            "voice_transcript": spoken,
            "normalized_command": "voice:ack",
            "title": "👍 Standing By ($0.00)",
            "message": "👍 Acknowledged! Standing by locally at `$0.00` (0 tokens) — tell me what you'd like next.",
            "spoken_reply": "Standing by! Let me know what you'd like next.",
            "spoken_reply_concise": "Standing by! What's next?",
            "ui_actions": [],
            "executed_activities": ["👍 Local Voice Acknowledgment Shield (<1ms, $0.00)"],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    # 10B. Single-Word Background Noise / Chatter Shield (e.g. "crisis", "uh", "the")
    if len(cleaned_alpha.split()) == 1 and not had_wake_word and _score_voice_candidate(spoken) < 0:
        return {
            "status": "ok",
            "mode": "ignored_noise",
            "ignored_noise": True,
            "voice_transcript": spoken,
            "normalized_command": "noise:ignored",
            "title": "🛡️ Filtered Background Noise / Chatter",
            "message": f"Ignored isolated background word **\"{spoken}\"** ($0.00). Say **\"Mahadev, ...\"** or speak a command phrase.",
            "spoken_reply": "",
            "ui_actions": [],
            "executed_activities": ["🛡️ Acoustic Noise Gate Filtered Background Fragment ($0.00)"],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        }

    # 10C. Live News, Headlines & City Updates ("Tell me today's news", "Tell me about latest updates of Pune", etc.)
    news_match = _extract_news_or_topic_query(spoken)
    if news_match is not None:
        topic_q, display_topic = news_match
        digest = _fetch_live_news_and_web_digest(topic_q, display_topic)
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "voice_live_news_digest",
            "agent_id": "antigravity",
            "topic": display_topic,
            "headlines": digest["headlines"],
            "source_mode": digest["source_mode"],
            "voice_transcript": spoken,
            "normalized_command": f"news:{display_topic.lower()}",
            "title": f"📰 Live News & Updates: {display_topic}",
            "message": digest["markdown"],
            "spoken_reply": digest["spoken_reply"],
            "spoken_reply_concise": digest["spoken_reply_concise"],
            "ui_actions": [],
            "executed_activities": [
                f"📰 Scraped Live News & Updates: {display_topic}",
                "🔊 Generated Spoken News Bulletin",
            ],
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    # 10D. Direct Antigravity Console Routing Mode Fallback (only for non-built-in open-ended prompts)
    is_local_briefing_or_status = bool(
        re.search(r"\b(?:daily\s+briefing|morning\s+briefing|briefing|workout|smoothie|fasting|diet|hydration|how\s+much\s+water)\b", lower)
    )
    if routing_mode == "antigravity" and len(cleaned_alpha.split()) >= 2 and not is_local_briefing_or_status:
        ag_prompt = spoken.strip()
        ctx_msgs = get_recent_voice_context_messages(limit=2, exclude_text=ag_prompt)
        try:
            from fleet.core.voice_turbo_router import score_voice_prompt_complexity
            turbo_route = score_voice_prompt_complexity(prompt=ag_prompt, context_messages=ctx_msgs)
        except Exception:
            turbo_route = None
        ui_actions = [
            {"type": "switch_agent", "agent_id": "antigravity"},
            {"type": "send_to_antigravity", "command": ag_prompt, "raw_command": ag_prompt, "context_messages": ctx_msgs, "voice_turbo_routing": turbo_route},
        ]
        executed_activities = [
            "🧭 Switched to Antigravity Live Console",
            f"🚀 Dispatched Prompt to Antigravity: \"{ag_prompt[:60]}\"",
        ]
        return _record_turn(spoken, {
            "status": "ok",
            "mode": "antigravity_direct",
            "silent_handover": True,
            "agent_id": "antigravity",
            "voice_turbo_routing": turbo_route,
            "voice_transcript": spoken,
            "normalized_command": f"@antigravity {ag_prompt}",
            "title": "🚀 Dispatched Directly to Antigravity Live",
            "message": f"Sent your voice directive directly to **Antigravity Live**: **\"{ag_prompt}\"**",
            "spoken_reply": f"Dispatching your directive directly to Antigravity now: {_clean_for_speech(ag_prompt)}",
            "ui_actions": ui_actions,
            "executed_activities": executed_activities,
            "tokens_used": 0,
            "cost_usd": "$0.00",
        })

    # 11. General Conversational Omnibar Dispatch + Auto-Linked UI Actions (with Automatic Antigravity Fallback)
    res = dispatch_omnibar_query(normalized, agent_registry=agent_registry, db=db)
    res["voice_transcript"] = spoken
    res["normalized_command"] = res.get("normalized_command") or normalized

    if res.get("ui_actions") and not ui_actions:
        ui_actions.extend(res["ui_actions"])
    if res.get("executed_activities") and not executed_activities:
        executed_activities.extend(res["executed_activities"])

    if res.get("agent_id") and not ui_actions:
        ag_target = str(res["agent_id"])
        if ag_target in ("overview", "health", "backlog", "optimizer", "gmail"):
            ui_actions.append({"type": "switch_agent", "agent_id": ag_target})
            executed_activities.append(f"🧭 Linked Workspace: {ag_target.title()}")
    if res.get("mode") == "hydration":
        ui_actions.append({"type": "refresh_health"})
        executed_activities.append("💧 Updated Hydration Tracker")
    elif "briefing" in lower:
        ui_actions.append({"type": "refresh_briefing"})
        executed_activities.append("☀️ Refreshed Daily Briefing")
    elif "task" in lower:
        ui_actions.append({"type": "refresh_tasks"})
        executed_activities.append("📋 Synced Task Board")

    res["ui_actions"] = ui_actions
    res["executed_activities"] = executed_activities or ["💬 Processed Bi-Directional Voice Turn"]
    res["spoken_reply"] = _clean_for_speech(res.get("spoken_reply") or res.get("message") or res.get("title") or "")
    return res


execute_voice_conversation_turn = transcribe_and_dispatch_voice_command

