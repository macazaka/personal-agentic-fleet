"""
Fleet Settings & Dynamic Customization API for Personal Agentic Fleet.
Enables browser-based configuration of system preferences, timezone, notifications,
hyperscaler defaults, and runtime activation/deactivation of agents.
"""

from datetime import datetime
import json
import os
from pathlib import Path
import re
import shutil
import threading
from typing import Any, Dict, List, Optional
import urllib.parse

from fleet.api.router import router
from fleet.config import DATA_DIR, load_fleet_config
import fleet.server as srv

_VOICEPRINT_CACHE_LOCK = threading.RLock()
MAX_VOICEPRINT_AUDIO_BYTES = 12 * 1024 * 1024
_ALLOWED_VOICEPRINT_AUDIO_MIMES = frozenset({"audio/wav", "audio/webm", "audio/ogg"})


DEFAULT_SETTINGS = {
    "timezone": "Asia/Kolkata (IST, UTC+05:30)",
    "notifications_enabled": "true",
    "quiet_hours_enabled": "false",
    "quiet_hours_start": "22:00",
    "quiet_hours_end": "07:00",
    "default_provider": "auto",
    "default_model": "gemini-2.5-flash",
    "ollama_url": "http://localhost:11434",
    "cost_policy": "PREFER_ZERO_TOKEN_CODE",
    "auto_backup_enabled": "true",
    "theme": "dark",
    "layout": "sidebar_dock",
    "density": "comfortable",
    "gpu_eco": "false",
    "default_agent": "overview",
    "voice_wake_word": "Mahadev",
    "voice_wake_word_required": "true",
    "voice_speech_rate": "1.25",
    "voice_language": "en",
    "voice_gender": "female",
    "voice_accent": "IN",
    "voice_continuous_mode": "true",
    "voice_speaker_lock": "true",
}

AVAILABLE_LAYOUTS = [
    {
        "id": "sidebar_dock",
        "name": "IDE Left Activity Dock & Sidebar (Default)",
        "badge": "Best for 100+ Agents",
        "description": "VS Code / Linear style collapsible vertical sidebar with live search, pinned favorites, and collapsible domain category tree. Keeps the top header ultra-clean.",
    },
    {
        "id": "command_deck",
        "name": "Compact Pinned Bar + Spotlight Command Deck",
        "badge": "Max Screen Width",
        "description": "Raycast / Terminal style two-tier top command deck displaying up to 5 pinned agents, an automatic +N overflow counter, a prominent Ctrl+K omni-search bar, and the off-canvas Fleet Hub drawer.",
    },
    {
        "id": "launchpad_grid",
        "name": "Mission Control Bento Matrix / Launchpad",
        "badge": "Multi-Domain Matrix",
        "description": "Datadog / Launchpad style collapsible multi-column agent matrix dock at the top of the workspace with instant domain category tabs, live search, and high-density status chips.",
    },
    {
        "id": "zen_focus",
        "name": "Zen Focus Mode (Distraction-Free Canvas)",
        "badge": "Deep Work",
        "description": "Collapses top header bars, sidebars, and docks into a minimal floating exit pill so the active agent workspace expands to 100% viewport width.",
    },
]

AVAILABLE_THEMES = [
    {"id": "dark", "name": "Cyber Neon Dark (Default)"},
    {"id": "midnight", "name": "Deep Midnight Slate"},
    {"id": "aurora", "name": "Emerald Aurora Matrix"},
    {"id": "solar", "name": "High-Contrast Obsidian Gold"},
    {"id": "light", "name": "Clean Daylight (WCAG AAA Light)"},
    {"id": "cyberpunk", "name": "Neon Synthwave Cyberpunk"},
]


def _get_merged_settings() -> Dict[str, str]:
    """Retrieves all settings from SQLite DB merged with factory defaults."""
    settings = dict(DEFAULT_SETTINGS)
    try:
        if hasattr(srv, "db") and srv.db:
            db_settings = srv.db.get_all_settings()
            settings.update(db_settings)
    except Exception:
        pass
    return settings


@router.get("/api/settings")
def get_fleet_settings(handler: Any, parsed_url: urllib.parse.ParseResult):
    """Returns global fleet settings, preferences, and all discovered agents with activation state."""
    settings = _get_merged_settings()
    all_manifests = []
    active_manifests = []

    if hasattr(srv, "agent_registry") and srv.agent_registry:
        all_manifests = srv.agent_registry.get_manifests(include_disabled=True)
        active_manifests = srv.agent_registry.get_manifests(include_disabled=False)

    handler._send_json({
        "status": "ok",
        "settings": settings,
        "available_layouts": AVAILABLE_LAYOUTS,
        "available_themes": AVAILABLE_THEMES,
        "agents": all_manifests,
        "active_agents_count": len(active_manifests),
        "total_agents_count": len(all_manifests),
        "timestamp": datetime.now().isoformat(),
    })


@router.post("/api/settings")
def update_fleet_settings(handler: Any, body: Dict[str, Any]):
    """Updates global fleet settings and preferences in the database."""
    if not isinstance(body, dict):
        handler._send_json({"status": "error", "message": "Expected a JSON object of settings"}, status=400)
        return

    settings_to_update = body.get("settings", body)
    if not isinstance(settings_to_update, dict):
        handler._send_json({"status": "error", "message": "Expected a JSON object of settings"}, status=400)
        return

    updated_keys = []
    for k, v in settings_to_update.items():
        if k in ("status", "agents", "active_agents_count", "total_agents_count", "timestamp"):
            continue
        str_val = str(v).lower() if isinstance(v, bool) else str(v)
        try:
            if hasattr(srv, "db") and srv.db:
                srv.db.set_setting(k, str_val)
                updated_keys.append(k)
            if k == "default_agent" and str_val and hasattr(srv, "agent_registry") and srv.agent_registry:
                try:
                    srv.agent_registry.customize_agent(str_val, {"is_default": True})
                except Exception:
                    pass
        except Exception:
            pass

    if hasattr(srv, "bus") and srv.bus:
        try:
            from fleet.core.event_bus import FleetEvent
            srv.bus.dispatch(FleetEvent(sender="settings_api", target="system", action="settings_updated", payload={"keys": updated_keys}))
        except Exception:
            pass

    handler._send_json({
        "status": "success",
        "message": f"Updated {len(updated_keys)} settings.",
        "settings": _get_merged_settings(),
    })


@router.post("/api/settings/agents/toggle")
def toggle_agent_activation(handler: Any, body: Dict[str, Any]):
    """Activates or deactivates an agent by ID at runtime and persists state."""
    agent_id = str(body.get("id", "") or body.get("agent_id", "")).strip()
    if not agent_id:
        handler._send_json({"status": "error", "message": "Missing required field 'id'"}, status=400)
        return

    if not hasattr(srv, "agent_registry") or not srv.agent_registry:
        handler._send_json({"status": "error", "message": "Agent registry unavailable"}, status=503)
        return

    enabled = bool(body.get("enabled", True))
    try:
        manifest = srv.agent_registry.customize_agent(agent_id, {"enabled": enabled})
        active_count = len(srv.agent_registry.get_manifests(include_disabled=False))
        total_count = len(srv.agent_registry.get_manifests(include_disabled=True))

        if hasattr(srv, "db") and srv.db:
            action = "activated" if enabled else "deactivated"
            srv.db.log_activity("FleetSettings", "agent_toggle", f"Agent '{agent_id}' {action}")

        handler._send_json({
            "status": "success",
            "agent": manifest,
            "active_agents_count": active_count,
            "total_agents_count": total_count,
            "message": f"Agent '{agent_id}' {'activated' if enabled else 'deactivated'} successfully.",
        })
    except KeyError:
        handler._send_json({"status": "error", "message": f"Agent '{agent_id}' not found"}, status=404)
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)


@router.post("/api/settings/agents/customize")
def customize_agent_settings(handler: Any, body: Dict[str, Any]):
    """Customizes an agent's display properties, LLM model, prompt, or default status."""
    agent_id = str(body.get("id", "") or body.get("agent_id", "")).strip()
    if not agent_id:
        handler._send_json({"status": "error", "message": "Missing required field 'id'"}, status=400)
        return

    if not hasattr(srv, "agent_registry") or not srv.agent_registry:
        handler._send_json({"status": "error", "message": "Agent registry unavailable"}, status=503)
        return

    allowed = {
        "name", "icon", "order", "is_default", "enabled",
        "provider", "model", "system_prompt", "prompt", "custom_panel_path", "settings"
    }
    updates = {k: v for k, v in body.items() if k in allowed}

    try:
        manifest = srv.agent_registry.customize_agent(agent_id, updates)
        if hasattr(srv, "db") and srv.db:
            if updates.get("is_default"):
                srv.db.set_setting("default_agent", agent_id)
            srv.db.log_activity("FleetSettings", "agent_customize", f"Customized agent '{agent_id}'")

        handler._send_json({
            "status": "success",
            "agent": manifest,
            "message": f"Agent '{agent_id}' customization saved.",
        })
    except KeyError:
        handler._send_json({"status": "error", "message": f"Agent '{agent_id}' not found"}, status=404)
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)


@router.post("/api/settings/agents/reset")
def reset_agent_settings(handler: Any, body: Dict[str, Any]):
    """Resets an agent back to factory built-in configuration."""
    agent_id = str(body.get("id", "") or body.get("agent_id", "")).strip()
    if not agent_id:
        handler._send_json({"status": "error", "message": "Missing required field 'id'"}, status=400)
        return

    if not hasattr(srv, "agent_registry") or not srv.agent_registry:
        handler._send_json({"status": "error", "message": "Agent registry unavailable"}, status=503)
        return

    try:
        manifest = srv.agent_registry.reset_agent(agent_id)
        if hasattr(srv, "db") and srv.db:
            srv.db.log_activity("FleetSettings", "agent_reset", f"Reset agent '{agent_id}' to defaults")

        handler._send_json({
            "status": "success",
            "agent": manifest,
            "message": f"Agent '{agent_id}' reset to factory defaults.",
        })
    except KeyError:
        handler._send_json({"status": "error", "message": f"Agent '{agent_id}' not found"}, status=404)
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)


@router.post("/api/settings/agents/delete")
def delete_custom_agent_endpoint(handler: Any, body: Dict[str, Any]):
    """Permanently deletes a custom/catalog agent from custom_agents and unregisters it live."""
    if not isinstance(body, dict):
        handler._send_json({"status": "error", "message": "Expected a JSON object"}, status=400)
        return

    agent_id = str(body.get("id", "") or body.get("agent_id", "")).strip()
    if not agent_id:
        handler._send_json({"status": "error", "message": "Missing required field 'id'"}, status=400)
        return

    if not hasattr(srv, "agent_registry") or not srv.agent_registry:
        handler._send_json({"status": "error", "message": "Agent registry unavailable"}, status=503)
        return

    try:
        res = srv.agent_registry.delete_custom_agent(agent_id)
        removed_schedules = 0
        try:
            from fleet.core.scheduler import get_fleet_scheduler
            active_sched = getattr(srv, "scheduler", None) or get_fleet_scheduler()
            if active_sched and hasattr(active_sched, "remove_agent_schedules"):
                removed_schedules = active_sched.remove_agent_schedules(agent_id)
        except Exception:
            pass
        removed_playbooks = 0
        try:
            from fleet.core.playbook_engine import remove_custom_agent_playbooks
            removed_playbooks = remove_custom_agent_playbooks(agent_id)
        except Exception:
            pass
        active_count = len(srv.agent_registry.get_manifests(include_disabled=False))
        total_count = len(srv.agent_registry.get_manifests(include_disabled=True))
        if hasattr(srv, "db") and srv.db:
            srv.db.log_activity("FleetSettings", "agent_deleted", f"Deleted custom agent '{agent_id}' ({res.get('name', agent_id)})")
        handler._send_json({
            "status": "success",
            "deleted": res,
            "removed_schedules": removed_schedules,
            "removed_playbooks": removed_playbooks,
            "active_agents_count": active_count,
            "total_agents_count": total_count,
            "message": f"Agent '{res.get('name', agent_id)}' permanently deleted.",
        })
    except KeyError:
        handler._send_json({"status": "error", "message": f"Agent '{agent_id}' not found"}, status=404)
    except ValueError as ve:
        handler._send_json({"status": "error", "message": str(ve)}, status=400)
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)


@router.post("/api/settings/backup/snapshot")
def create_backup_snapshot(handler: Any, body: Dict[str, Any]):
    """Creates an immediate snapshot backup of the database and agent overrides."""
    backup_dir = DATA_DIR / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    db_file = DATA_DIR / "fleet.db"
    dest_name = f"fleet_snapshot_{timestamp}.db"
    dest_path = backup_dir / dest_name

    file_size = 0
    if db_file.is_file():
        try:
            shutil.copy2(db_file, dest_path)
            file_size = dest_path.stat().st_size
        except Exception as e:
            handler._send_json({"status": "error", "message": f"Failed to snapshot DB: {e}"}, status=500)
            return

    if hasattr(srv, "db") and srv.db:
        srv.db.log_activity("FleetSettings", "backup_snapshot", f"Created database snapshot {dest_name} ({file_size} bytes)")

    handler._send_json({
        "status": "success",
        "snapshot_file": dest_name,
        "path": str(dest_path),
        "size_bytes": file_size,
        "timestamp": datetime.now().isoformat(),
        "message": f"Backup snapshot created successfully: {dest_name}",
    })


# --- Version & GitHub Update APIs ---

@router.get("/api/settings/version")
def get_fleet_version_status(handler: Any, parsed_url: urllib.parse.ParseResult):
    """Returns the current running version, latest GitHub release version, and update status."""
    try:
        from fleet.core.updater import check_github_for_updates
        status = check_github_for_updates(timeout_sec=3.0)
        handler._send_json(status)
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)


@router.post("/api/settings/version/check")
def check_fleet_version_update(handler: Any, body: Dict[str, Any]):
    """Forces an immediate check against GitHub Releases for new updates."""
    try:
        from fleet.core.updater import check_github_for_updates
        status = check_github_for_updates(timeout_sec=5.0)
        handler._send_json(status)
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)


@router.post("/api/settings/version/upgrade")
def apply_fleet_update(handler: Any, body: Dict[str, Any]):
    """Downloads/applies the latest release from GitHub (via git pull or zipball)."""
    try:
        from fleet.core.updater import download_and_apply_update
        res = download_and_apply_update()
        if hasattr(srv, "db") and srv.db:
            srv.db.log_activity("FleetUpdater", "apply_update", f"Update applied: {res.get('message')}")
        handler._send_json(res)
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)


# --- Agent Catalog & Remote Download APIs ---

@router.get("/api/settings/agents/catalog")
def get_agent_catalog_list(handler: Any, parsed_url: urllib.parse.ParseResult):
    """Returns downloadable agents catalog with current installation status."""
    try:
        from fleet.core.agent_catalog import get_agent_catalog
        installed_ids = set()
        if hasattr(srv, "agent_registry") and srv.agent_registry:
            manifests = srv.agent_registry.get_manifests(include_disabled=True)
            installed_ids = {m["id"] for m in manifests}

        catalog = get_agent_catalog(installed_agent_ids=installed_ids)
        handler._send_json({
            "status": "ok",
            "catalog": catalog,
            "total_available": len(catalog),
            "total_installed": len([c for c in catalog if c["is_installed"]]),
        })
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)


@router.post("/api/settings/agents/catalog/install")
def install_catalog_agent(handler: Any, body: Dict[str, Any]):
    """Downloads and installs a new agent from the catalog into custom_agents."""
    agent_id = str(body.get("id", "")).strip()
    if not agent_id:
        handler._send_json({"status": "error", "message": "Missing required field 'id'"}, status=400)
        return

    if not hasattr(srv, "agent_registry") or not srv.agent_registry:
        handler._send_json({"status": "error", "message": "Agent registry unavailable"}, status=503)
        return

    from fleet.core.agent_catalog import install_agent_from_catalog
    from fleet.core.database import is_test_environment
    custom_dir = getattr(srv.agent_registry, "custom_agents_dir", None)
    if not custom_dir:
        from fleet.config import DATA_DIR
        sub_vault = "test_user" if is_test_environment() else "user"
        custom_dir = DATA_DIR / sub_vault / "custom_agents"

    try:
        res = install_agent_from_catalog(agent_id, custom_dir, agent_registry=srv.agent_registry)
        if hasattr(srv, "db") and srv.db:
            srv.db.log_activity("FleetSettings", "agent_install", f"Installed agent '{agent_id}' from catalog")

        from fleet.tools.system_tools import send_notification
        send_notification("⚡ New Agent Installed", f"Agent '{res.get('name', agent_id)}' was downloaded and activated.")

        handler._send_json(res)
    except ValueError as ve:
        handler._send_json({"status": "error", "message": str(ve)}, status=404)
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)


def _sync_custom_agent_schedule(
    agent_id: str,
    name: str,
    icon: str,
    routine_task: str,
    schedule_cadence: str,
    schedule_info: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    """Registers, updates, or clears a custom agent's live rule in FleetScheduler."""
    scheduler = getattr(srv, "scheduler", None)
    if not scheduler:
        try:
            from fleet.core.scheduler import get_fleet_scheduler
            scheduler = get_fleet_scheduler()
        except Exception:
            scheduler = None
    if not scheduler:
        return None
    if schedule_cadence == "manual_only":
        if hasattr(scheduler, "remove_agent_schedules"):
            scheduler.remove_agent_schedules(agent_id)
        return {"enabled": False, "mode": "manual_only"}
    if not hasattr(scheduler, "upsert_custom_schedule"):
        return None

    return scheduler.upsert_custom_schedule(
        agent_id=agent_id,
        task_name=routine_task or "run_check",
        cadence=schedule_cadence or "daily_morning",
        schedule_info=schedule_info,
        description=f"{icon} {name} ({routine_task or 'run_check'})",
        enabled=True,
        notify=True,
    )


def _sync_custom_agent_events(
    agent_id: str,
    name: str,
    icon: str,
    routine_task: str,
    event_triggers: Any,
) -> list[Dict[str, Any]]:
    """Phase 3: Registers or clears deterministic EventBus playbooks for a custom agent."""
    try:
        from fleet.core.playbook_engine import sync_custom_agent_event_playbooks
        triggers_list = event_triggers if isinstance(event_triggers, list) else []
        return sync_custom_agent_event_playbooks(
            agent_id=agent_id,
            name=name,
            icon=icon,
            routine_task=routine_task or "run_check",
            event_triggers=triggers_list,
        )
    except Exception:
        return []


@router.get("/api/studio/blueprints")
def get_studio_blueprints_endpoint(handler: Any, parsed_url: urllib.parse.ParseResult):
    """Phase 2-6: Returns curated 1-click starter blueprints, Multi-Agent Squads, UI blocks, EventBus triggers, Outbound Actions, and Document Scenarios."""
    try:
        from fleet.core.agent_studio import (
            SUPPORTED_UI_BLOCKS,
            get_starter_blueprints,
            get_supported_event_triggers,
        )
        from fleet.core.document_extractor import (
            get_document_scenario_profiles,
            resolve_afcc_connected_llm,
        )
        from fleet.core.studio_phase6 import (
            get_squad_blueprints,
            get_supported_outbound_actions,
        )
        bps = get_starter_blueprints()
        handler._send_json({
            "status": "ok",
            "blueprints": bps,
            "squad_blueprints": get_squad_blueprints(),
            "supported_ui_blocks": list(SUPPORTED_UI_BLOCKS.values()),
            "supported_event_triggers": get_supported_event_triggers(),
            "supported_outbound_actions": get_supported_outbound_actions(),
            "document_scenarios": get_document_scenario_profiles(),
            "connected_llm": resolve_afcc_connected_llm(),
            "total": len(bps),
        })
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)


def _seed_studio_documents_and_records(
    clean_id: str,
    payload_source: Dict[str, Any],
    default_recurrence: str = "none",
) -> tuple[int, int]:
    """
    Promotes staged Studio documents into `fleet/data/user/agent_docs/<clean_id>/`
    and seeds extracted tracking records into `custom_agent_records`.
    Shared by both `POST /api/settings/agents/create` and `POST /api/studio/deep_build`.
    """
    active_db: Any = getattr(srv, "db", None)
    if active_db is None and hasattr(srv, "agent_registry") and srv.agent_registry is not None:
        resolver = getattr(srv.agent_registry, "_resolve_db", None)
        active_db = resolver() if callable(resolver) else getattr(srv.agent_registry, "db", None)
    if active_db is None:
        return 0, 0

    from fleet.core.document_extractor import (
        normalize_extracted_date,
        normalize_extracted_number,
        promote_staged_document_to_agent_vault,
    )

    init_docs_list: list[Dict[str, Any]] = []
    if isinstance(payload_source.get("initial_documents"), list):
        init_docs_list.extend(d for d in payload_source["initial_documents"] if isinstance(d, dict) and d.get("filename"))
    init_doc_single = payload_source.get("initial_document")
    if isinstance(init_doc_single, dict) and init_doc_single.get("filename") and not init_docs_list:
        init_docs_list.append(init_doc_single)

    doc_id_by_filename: Dict[str, int] = {}
    default_doc_rec_id = 0
    default_doc_filename = ""
    seeded_documents_count = 0
    seeded_records_count = 0

    for d_meta in init_docs_list[:15]:
        d_fname = str(d_meta["filename"])
        staged_rel = str(
            d_meta.get("vault_rel_path")
            or ((d_meta.get("vault") or {}).get("vault_rel_path") if isinstance(d_meta.get("vault"), dict) else "")
            or ""
        )
        promoted_rel = promote_staged_document_to_agent_vault(staged_rel, clean_id) if staged_rel else ""
        sha_hex = str(
            d_meta.get("sha256")
            or ((d_meta.get("vault") or {}).get("sha256") if isinstance(d_meta.get("vault"), dict) else "")
            or ""
        )
        d_rec_id = active_db.add_custom_agent_record(
            agent_id=clean_id,
            title=d_fname[:160],
            record_type="document",
            data={
                "filename": d_fname,
                "sha256": sha_hex,
                "ingestion_source": "studio_creation_workflow",
                "detected_scenario": str(d_meta.get("detected_scenario") or ""),
                "scenario_title": str(
                    d_meta.get("scenario_title")
                    or ((d_meta.get("scenario_profile") or {}).get("title") if isinstance(d_meta.get("scenario_profile"), dict) else "")
                    or ""
                ),
                "scenario_icon": str(
                    d_meta.get("scenario_icon")
                    or ((d_meta.get("scenario_profile") or {}).get("icon") if isinstance(d_meta.get("scenario_profile"), dict) else "")
                    or "📄"
                ),
                "summary": str(d_meta.get("document_summary") or d_meta.get("summary") or ""),
                "items_count": int(d_meta.get("items_count") or 0),
                "engine_used": str(d_meta.get("engine_used") or ""),
                "model_used": str(d_meta.get("model_used") or ""),
                "vault_rel_path": promoted_rel or staged_rel,
            },
            status="ok",
            numeric_value=float(d_meta.get("items_count") or 0),
        )
        doc_id_by_filename[d_fname] = d_rec_id
        seeded_documents_count += 1
        if default_doc_rec_id == 0:
            default_doc_rec_id = d_rec_id
            default_doc_filename = d_fname

    init_records = payload_source.get("initial_records")
    if isinstance(init_records, list):
        for item in init_records[:100]:
            if not isinstance(item, dict):
                continue
            it_title = str(item.get("title") or "").strip()
            if not it_title:
                continue
            extra_d = dict(item.get("extra_fields") or {}) if isinstance(item.get("extra_fields"), dict) else {}
            src_fn = str(item.get("source_document") or extra_d.get("source_document") or default_doc_filename or "").strip()
            if src_fn:
                extra_d["source_document"] = src_fn
            linked_doc_id = doc_id_by_filename.get(src_fn, default_doc_rec_id)
            if linked_doc_id > 0:
                extra_d.setdefault("doc_record_id", linked_doc_id)
            if default_recurrence and default_recurrence != "none":
                extra_d.setdefault("recurrence", default_recurrence)
            active_db.add_custom_agent_record(
                agent_id=clean_id,
                title=it_title[:160],
                record_type="entry",
                data=extra_d,
                status="ok",
                due_date=normalize_extracted_date(item.get("due_date")),
                numeric_value=normalize_extracted_number(item.get("numeric_value")),
            )
            seeded_records_count += 1

    return seeded_documents_count, seeded_records_count


@router.post("/api/studio/squads/deploy")
def deploy_agent_squad_endpoint(handler: Any, body: Dict[str, Any]):
    """Phase 6: Scaffolds, registers, schedules, and wires an entire Multi-Agent Squad in 1 click."""
    if not isinstance(body, dict):
        handler._send_json({"status": "error", "message": "Expected a JSON object"}, status=400)
        return
    squad_id = str(body.get("squad_id") or body.get("id") or "").strip()
    if not squad_id:
        handler._send_json({"status": "error", "message": "Missing required field 'squad_id'"}, status=400)
        return
    if not hasattr(srv, "agent_registry") or not srv.agent_registry:
        handler._send_json({"status": "error", "message": "Agent registry unavailable"}, status=503)
        return

    try:
        from fleet.core.studio_phase6 import get_squad_blueprints
        squad = next((s for s in get_squad_blueprints() if s.get("id") == squad_id), None)
        if not squad:
            handler._send_json({"status": "error", "message": f"Unknown squad blueprint '{squad_id}'"}, status=404)
            return

        deployed: list[Dict[str, Any]] = []
        base_order = int(body.get("initial_order", 72))
        for idx, member in enumerate(squad.get("agents") or []):
            base_id = re.sub(r"[^a-zA-Z0-9_]", "_", str(member.get("id") or f"squad_agent_{idx+1}").lower()).strip("_")
            clean_id = base_id
            suffix = 2
            while clean_id in srv.agent_registry.agents:
                clean_id = f"{base_id}_{suffix}"
                suffix += 1

            m_name = str(member.get("name") or clean_id)
            if clean_id != base_id:
                m_name = f"{m_name} ({suffix - 1})"
            m_icon = str(member.get("icon") or squad.get("icon") or "✨")
            m_routine = str(member.get("routine_task") or "run_check")
            m_cadence = str(member.get("schedule_cadence") or "daily_morning")
            m_sched = member.get("schedule") if isinstance(member.get("schedule"), dict) else {}

            manifest = srv.agent_registry.create_custom_agent(
                agent_id=clean_id,
                name=m_name,
                icon=m_icon,
                permissions=member.get("permissions"),
                description=str(member.get("description") or ""),
                initial_order=base_order + idx,
                ui_blocks=member.get("ui_blocks"),
                routine_task=m_routine,
                schedule_display=str(m_sched.get("display") or "Daily at 09:00"),
                category=str(member.get("category") or squad.get("category") or "Productivity"),
                archetype=str(member.get("archetype") or "tracker"),
                intelligence_mode=str(member.get("intelligence_mode") or "hybrid"),
                fields=member.get("fields"),
                checklist_items=member.get("checklist_items"),
                event_triggers=member.get("event_triggers"),
                outbound_actions=member.get("outbound_actions"),
                auto_ingest_inbox=bool(member.get("auto_ingest_inbox", False)),
                default_recurrence=str(member.get("default_recurrence") or "none"),
                schedule_cadence=m_cadence,
                schedule=m_sched,
            )
            sched_res = _sync_custom_agent_schedule(
                agent_id=clean_id,
                name=m_name,
                icon=m_icon,
                routine_task=m_routine,
                schedule_cadence=m_cadence,
                schedule_info=m_sched,
            )
            ev_res = _sync_custom_agent_events(
                agent_id=clean_id,
                name=m_name,
                icon=m_icon,
                routine_task=m_routine,
                event_triggers=manifest.get("event_triggers"),
            )
            deployed.append({
                "id": clean_id,
                "name": m_name,
                "icon": m_icon,
                "manifest": manifest,
                "schedule": sched_res,
                "event_playbooks": ev_res,
            })

        if hasattr(srv, "db") and srv.db:
            srv.db.log_activity(
                "FleetAgentCreator",
                "squad_deployed",
                f"Deployed Multi-Agent Squad '{squad['title']}' ({len(deployed)} agents: {', '.join(a['id'] for a in deployed)})",
            )
        from fleet.tools.system_tools import send_notification
        send_notification(
            f"{squad.get('icon', '🤝')} Squad Deployed",
            f"Activated {len(deployed)} coordinated agents in '{squad['title']}'.",
        )
        handler._send_json({
            "status": "success",
            "squad_id": squad["id"],
            "squad_title": squad["title"],
            "deployed_count": len(deployed),
            "primary_agent_id": deployed[0]["id"] if deployed else "",
            "agents": deployed,
            "message": f"Deployed '{squad['title']}' ({len(deployed)} coordinated agents).",
        })
    except ValueError as ve:
        handler._send_json({"status": "error", "message": str(ve)}, status=400)
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)


@router.post("/api/studio/documents/analyze")
def analyze_studio_document_endpoint(handler: Any, body: Dict[str, Any]):
    """
    Phase 5 & Multi-Attachment Studio Workflow: Analyzes one or multiple uploaded attachments
    during Step 1 of Zero-Code Agent Studio via AFCC's connected LLM to guide the agent creation
    workflow, synthesize a unified cross-document Blueprint, and pre-stage tracking items.
    """
    if not isinstance(body, dict):
        handler._send_json({"status": "error", "message": "Expected JSON object"}, status=400)
        return
    try:
        from fleet.core.document_extractor import analyze_multiple_documents_for_studio_creation

        raw_docs = body.get("documents")
        if isinstance(raw_docs, list) and len(raw_docs) > 0:
            doc_list = [d for d in raw_docs if isinstance(d, dict)]
        else:
            doc_list = [
                {
                    "filename": str(body.get("filename") or ""),
                    "content_base64": str(body.get("content_base64") or ""),
                    "text_content": str(body.get("text_content") or ""),
                }
            ]

        result = analyze_multiple_documents_for_studio_creation(
            documents=doc_list,
            user_prompt=str(body.get("prompt") or ""),
            custom_id=str(body.get("id") or "").strip() or None,
            provider=str(body.get("provider") or "auto"),
            model=str(body.get("model") or "").strip() or None,
        )
        handler._send_json(result)
    except ValueError as ve:
        handler._send_json({"status": "error", "message": str(ve)}, status=400)
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)


@router.post("/api/studio/dry_run")
def dry_run_agent_studio_endpoint(handler: Any, body: Dict[str, Any]):
    """Phase 2: Validates AST, sandbox permissions, and simulates an agent dry-run before activation."""
    if not isinstance(body, dict):
        handler._send_json({"status": "error", "message": "Expected JSON object"}, status=400)
        return
    raw_spec = body.get("spec")
    spec: Dict[str, Any] = raw_spec if isinstance(raw_spec, dict) else body
    sample_input = str(body.get("sample_input") or "")
    try:
        from fleet.core.agent_studio import dry_run_agent_spec
        result = dry_run_agent_spec(spec=spec, sample_input=sample_input)
        handler._send_json(result, status=200 if result.get("status") == "ok" else 400)
    except ValueError as ve:
        handler._send_json({"status": "error", "message": str(ve)}, status=400)
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)


@router.post("/api/studio/synthesize")
def synthesize_agent_studio_endpoint(handler: Any, body: Dict[str, Any]):
    """UX-01: Zero-Code Natural-Language Agent Studio synthesizer endpoint."""
    if not isinstance(body, dict):
        handler._send_json({"status": "error", "message": "Expected JSON object"}, status=400)
        return
    prompt = str(body.get("prompt", "")).strip()
    if not prompt:
        handler._send_json({"status": "error", "message": "Field 'prompt' is required"}, status=400)
        return
    custom_id = body.get("id")
    requested_blocks = body.get("ui_blocks") if isinstance(body.get("ui_blocks"), list) else None
    try:
        from fleet.core.agent_studio import synthesize_agent_from_prompt
        spec = synthesize_agent_from_prompt(prompt=prompt, custom_id=custom_id, requested_blocks=requested_blocks)
        handler._send_json(spec)
    except ValueError as ve:
        handler._send_json({"status": "error", "message": str(ve)}, status=400)
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)


def _resolve_evolve_manifest_and_runtime(body: Dict[str, Any]) -> tuple[Dict[str, Any], Dict[str, Any]]:
    """Loads an agent's live manifest (overlaid with any draft Studio spec) and non-PII SQLite telemetry."""
    raw_spec = body.get("spec")
    spec_dict: Dict[str, Any] = raw_spec if isinstance(raw_spec, dict) else {}
    agent_id = str(
        body.get("id")
        or body.get("agent_id")
        or spec_dict.get("id")
        or spec_dict.get("agent_id")
        or ""
    ).strip()

    live_manifest: Dict[str, Any] = {}
    if agent_id and hasattr(srv, "agent_registry") and srv.agent_registry:
        ag = srv.agent_registry.get_agent(agent_id)
        if not ag:
            all_ag = getattr(srv.agent_registry, "_all_discovered_agents", {})
            if isinstance(all_ag, dict):
                ag = all_ag.get(agent_id)
        if ag and hasattr(ag, "get_ui_manifest"):
            raw_m = ag.get_ui_manifest()
            if isinstance(raw_m, dict):
                live_manifest = dict(raw_m)

    if not live_manifest and not spec_dict:
        if agent_id:
            raise KeyError(agent_id)
        raise ValueError("Field 'id' or 'spec' is required.")

    effective_manifest: Dict[str, Any] = dict(live_manifest)
    for k, v in spec_dict.items():
        if v is not None:
            effective_manifest[k] = v
    if agent_id and not effective_manifest.get("id"):
        effective_manifest["id"] = agent_id

    runtime_summary: Dict[str, Any] = {}
    eff_id = str(effective_manifest.get("id") or agent_id or "").strip()
    active_db = getattr(srv, "db", None)
    if eff_id and active_db and hasattr(active_db, "get_custom_agent_dashboard_state"):
        try:
            st = active_db.get_custom_agent_dashboard_state(eff_id, manifest=effective_manifest)
            if isinstance(st, dict):
                raw_kpis = st.get("kpis")
                kpis: Dict[str, Any] = raw_kpis if isinstance(raw_kpis, dict) else {}
                raw_cds = st.get("countdowns")
                cds: list[Any] = raw_cds if isinstance(raw_cds, list) else []
                overdue_cnt = sum(1 for c in cds if isinstance(c, dict) and c.get("urgency") == "overdue")
                runtime_summary = {
                    "entries_count": int(kpis.get("entries_count") or 0),
                    "documents_count": int(kpis.get("documents_count") or 0),
                    "due_soon_count": int(kpis.get("due_soon") or 0),
                    "overdue_count": overdue_cnt,
                    "numeric_sum": kpis.get("numeric_sum", 0),
                    "runs_count": int(kpis.get("runs_count") or 0),
                }
        except Exception:
            runtime_summary = {}

    return effective_manifest, runtime_summary


@router.post("/api/studio/evolve/suggestions")
def generate_studio_evolve_suggestions_endpoint(handler: Any, body: Dict[str, Any]):
    """
    AI Evolution Advisor: Automatically analyzes an existing custom agent via AFCC's connected LLM
    when 'Evolve in Studio' is clicked and returns 10 tailored, selectable improvements.
    """
    if not isinstance(body, dict):
        handler._send_json({"status": "error", "message": "Expected JSON object"}, status=400)
        return
    try:
        from fleet.core.agent_studio import generate_agent_evolution_suggestions

        effective_manifest, runtime_summary = _resolve_evolve_manifest_and_runtime(body)
        provider = str(body.get("provider") or "auto").strip() or "auto"
        model = str(body.get("model") or "").strip() or None
        raw_count = body.get("count", 10)
        target_count = int(raw_count) if isinstance(raw_count, (int, float, str)) and str(raw_count).isdigit() else 10

        result = generate_agent_evolution_suggestions(
            agent_manifest=effective_manifest,
            runtime_summary=runtime_summary,
            provider=provider,
            model=model,
            target_count=target_count,
            force_refresh=bool(body.get("force_refresh", False)),
        )
        handler._send_json(result)
    except KeyError as ke:
        handler._send_json({"status": "error", "message": f"Agent {ke} not found"}, status=404)
    except ValueError as ve:
        handler._send_json({"status": "error", "message": str(ve)}, status=400)
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)


@router.post("/api/studio/evolve/parse_custom")
def parse_custom_evolve_improvement_endpoint(handler: Any, body: Dict[str, Any]):
    """
    Parses a user-entered custom evolution improvement into a structured Studio blueprint patch
    so users can add their own custom improvements alongside the 10 LLM suggestions.
    """
    if not isinstance(body, dict):
        handler._send_json({"status": "error", "message": "Expected JSON object"}, status=400)
        return
    text = str(body.get("text") or body.get("improvement") or "").strip()
    if not text:
        handler._send_json({"status": "error", "message": "Field 'text' is required"}, status=400)
        return
    try:
        from fleet.core.agent_studio import parse_custom_improvement_to_patch

        effective_manifest: Dict[str, Any] = {}
        try:
            effective_manifest, _ = _resolve_evolve_manifest_and_runtime(body)
        except (KeyError, ValueError):
            raw_spec = body.get("spec")
            if isinstance(raw_spec, dict):
                effective_manifest = raw_spec

        suggestion = parse_custom_improvement_to_patch(text=text, current_manifest=effective_manifest)
        handler._send_json({"status": "ok", "suggestion": suggestion})
    except ValueError as ve:
        handler._send_json({"status": "error", "message": str(ve)}, status=400)
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)


@router.post("/api/studio/evolve/improvise")
def improvise_evolve_prompt_endpoint(handler: Any, body: Dict[str, Any]):
    """
    Context-Aware Prompt Improviser: Enhances/improvises the user's manual improvement text
    using AFCC's connected LLM grounded in the exact agent where the button was clicked
    (e.g., Health & Wellness, Overview & Tasks, PC Optimizer, Feature Backlog, or any Custom Agent).
    """
    if not isinstance(body, dict):
        handler._send_json({"status": "error", "message": "Expected JSON object"}, status=400)
        return
    raw_text = str(body.get("text") or body.get("prompt") or "").strip()
    provider = str(body.get("provider") or "auto").strip() or "auto"
    model = str(body.get("model") or "").strip() or None
    try:
        from fleet.core.agent_studio import improvise_agent_improvement_prompt

        effective_manifest: Dict[str, Any] = {}
        runtime_summary: Dict[str, Any] = {}
        try:
            effective_manifest, runtime_summary = _resolve_evolve_manifest_and_runtime(body)
        except (KeyError, ValueError):
            raw_spec = body.get("spec")
            if isinstance(raw_spec, dict):
                effective_manifest = raw_spec
            else:
                aid = str(body.get("id") or body.get("agent_id") or "overview").strip() or "overview"
                effective_manifest = {"id": aid, "name": aid.replace("_", " ").title()}

        result = improvise_agent_improvement_prompt(
            agent_manifest=effective_manifest,
            raw_text=raw_text,
            runtime_summary=runtime_summary,
            provider=provider,
            model=model,
        )
        handler._send_json(result)
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)


@router.get("/api/studio/evolve/status")
def get_agent_evolve_status_endpoint(handler: Any, parsed_url_or_query: Any):
    """
    Returns live self-improvement status, Feature Backlog linkage (#BL-id), step-by-step execution
    pipeline, and LLM textual responses for the specified agent.
    """
    if isinstance(parsed_url_or_query, dict):
        query = parsed_url_or_query
    else:
        query = urllib.parse.parse_qs(getattr(parsed_url_or_query, "query", "") or "")
    agent_id = (query.get("id", [""])[0] or query.get("agent_id", [""])[0] or "overview").strip()
    try:
        import fleet.server as srv
        from fleet.core.agent_studio import get_agent_improvement_context, undertake_agent_self_improvements

        reg = getattr(srv, "agent_registry", None)
        agent = reg.get_agent(agent_id) if reg else None
        if not agent:
            handler._send_json({"status": "error", "message": f"Agent '{agent_id}' not found"}, status=404)
            return

        mf = agent.get_ui_manifest()
        evo_items = mf.get("evolution_improvements") or []
        if evo_items and any(
            isinstance(it, dict) and (not it.get("llm_response") or not it.get("backlog_id"))
            for it in evo_items
        ):
            undertaken = undertake_agent_self_improvements(agent, evo_items, db=getattr(srv, "db", None))
            if isinstance(undertaken.get("improvements"), list):
                evo_items = undertaken["improvements"]

        ctx = get_agent_improvement_context(mf)
        handler._send_json({
            "status": "ok",
            "agent_id": agent.id,
            "agent_name": agent.display_name,
            "domain_title": ctx["domain_title"],
            "context_summary": ctx["context_summary"],
            "undertaken_count": len(evo_items),
            "improvements": evo_items,
        })
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)


@router.post("/api/studio/evolve/dismiss")
def dismiss_agent_self_improvement_endpoint(handler: Any, body: Dict[str, Any]):
    """
    Removes a completed self-improvement item from the active agent_evolution list
    (while keeping it permanently logged in the Personal Fleet Feature Backlog).
    """
    agent_id = str(body.get("id") or body.get("agent_id") or "").strip()
    item_id = str(body.get("item_id") or "").strip()
    item_title = str(body.get("title") or "").strip().lower()
    dismiss_all = bool(body.get("dismiss_all_completed", False))

    if not agent_id:
        handler._send_json({"status": "error", "message": "Missing agent_id"}, status=400)
        return
    try:
        import fleet.server as srv
        reg = getattr(srv, "agent_registry", None)
        agent = reg.get_agent(agent_id) if reg else None
        if not agent:
            handler._send_json({"status": "error", "message": f"Agent '{agent_id}' not found"}, status=404)
            return

        mf = agent.get_ui_manifest()
        cur_list = mf.get("evolution_improvements") or []
        kept = []
        for it in cur_list:
            if not isinstance(it, dict):
                continue
            it_id = str(it.get("id") or "").strip()
            it_title = str(it.get("title") or "").strip().lower()
            if dismiss_all and str(it.get("status") or "completed").lower() == "completed":
                continue
            if item_id and it_id == item_id:
                continue
            if item_title and it_title == item_title:
                continue
            kept.append(it)

        agent.manifest_meta["evolution_improvements"] = kept
        agent.config["evolution_improvements"] = kept
        db = getattr(srv, "db", None)
        if db is not None and hasattr(db, "set_setting"):
            raw_evo = db.get_setting(f"agent_evolution_{agent.id}")
            evo_obj = json.loads(raw_evo) if isinstance(raw_evo, str) and raw_evo else {}
            if not isinstance(evo_obj, dict):
                evo_obj = {}
            evo_obj["evolution_improvements"] = kept
            db.set_setting(f"agent_evolution_{agent.id}", json.dumps(evo_obj))

        handler._send_json({
            "status": "ok",
            "agent_id": agent.id,
            "improvements": kept,
            "undertaken_count": len(kept),
        })
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)



@router.post("/api/settings/agents/create")
def create_new_agent_endpoint(handler: Any, body: Dict[str, Any]):
    """Scaffolds, registers, schedules, and activates a brand-new custom agent package."""
    if not isinstance(body, dict):
        handler._send_json({"status": "error", "message": "Expected a JSON object"}, status=400)
        return

    # Support 1-step Express creation directly from natural-language prompt
    nl_prompt = str(body.get("nl_prompt", "")).strip()
    if nl_prompt and not body.get("name"):
        from fleet.core.agent_studio import synthesize_agent_from_prompt
        synth = synthesize_agent_from_prompt(nl_prompt, custom_id=body.get("id"))
        body = {**synth, **body, "name": synth["name"], "id": body.get("id") or synth["agent_id"]}

    name = str(body.get("name", "")).strip()
    if not name:
        handler._send_json({"status": "error", "message": "Agent name is required"}, status=400)
        return

    raw_id = str(body.get("id", "")).strip() or name
    clean_id = re.sub(r"[^a-zA-Z0-9_]", "_", raw_id.lower()).strip("_")
    clean_id = re.sub(r"_+", "_", clean_id)
    if not clean_id:
        handler._send_json({"status": "error", "message": f"Invalid agent ID '{raw_id}'"}, status=400)
        return

    if not hasattr(srv, "agent_registry") or not srv.agent_registry:
        handler._send_json({"status": "error", "message": "Agent registry unavailable"}, status=503)
        return

    if clean_id in srv.agent_registry.agents:
        handler._send_json({"status": "error", "message": f"Agent with ID '{clean_id}' already exists"}, status=409)
        return

    icon = str(body.get("icon", "⚡")).strip() or "⚡"
    category = str(body.get("category", "Productivity")).strip() or "Productivity"
    description = str(body.get("description", "")).strip() or f"User custom agent: {name}"
    archetype = str(body.get("archetype", "tracker")).strip() or "tracker"
    intelligence_mode = str(body.get("intelligence_mode", "hybrid")).strip() or "hybrid"
    model = str(body.get("model", "")).strip() or None
    system_prompt = body.get("system_prompt")

    from fleet.core.plugin_sandbox import ALLOWED_AGENT_PERMISSIONS
    perm_aliases = {
        "network:http": "network:outbound",
        "notifications:send": "event_bus:publish",
        "system:exec": "system:diagnostics",
        "storage:data_read": "db:read",
        "storage:data_write": "db:write",
        "storage:read": "db:read",
        "storage:write": "db:write",
    }
    raw_perms = body.get("permissions")
    if not isinstance(raw_perms, list) or not raw_perms:
        permissions: list[str] = ["db:read", "db:write", "ui:render"]
    else:
        permissions = [str(perm_aliases.get(p, p)) for p in raw_perms if p is not None]
        invalid = [p for p in permissions if p not in ALLOWED_AGENT_PERMISSIONS]
        if invalid:
            handler._send_json({"status": "error", "message": f"Invalid permissions: {invalid}"}, status=400)
            return

    initial_order = int(body.get("order", 70))
    ui_blocks = body.get("ui_blocks") if isinstance(body.get("ui_blocks"), list) else None
    fields = body.get("fields") if isinstance(body.get("fields"), list) else None
    checklist_items = body.get("checklist_items") if isinstance(body.get("checklist_items"), list) else None
    event_triggers = body.get("event_triggers") if isinstance(body.get("event_triggers"), list) else None
    outbound_actions = body.get("outbound_actions") if isinstance(body.get("outbound_actions"), list) else None
    auto_ingest_inbox = bool(body.get("auto_ingest_inbox", False))
    default_recurrence = str(body.get("default_recurrence", "none")).strip().lower() or "none"
    routine_task = str(body.get("routine_task", "run_check")).strip() or "run_check"
    schedule_cadence = str(body.get("schedule_cadence", "daily_morning")).strip() or "daily_morning"
    schedule_info: Dict[str, Any] = body.get("schedule") if isinstance(body.get("schedule"), dict) else {}  # type: ignore[assignment]
    schedule_display = str(schedule_info.get("display", "Daily at 09:00"))
    workflow_ir = body.get("workflow_ir") if isinstance(body.get("workflow_ir"), dict) else None
    requirements_doc = body.get("requirements_doc") if isinstance(body.get("requirements_doc"), dict) else None
    recording_id = str(body.get("recording_id") or "").strip()

    try:
        manifest = srv.agent_registry.create_custom_agent(
            agent_id=clean_id,
            name=name,
            icon=icon,
            permissions=permissions,
            description=description,
            initial_order=initial_order,
            ui_blocks=ui_blocks,
            routine_task=routine_task,
            schedule_display=schedule_display,
            category=category,
            archetype=archetype,
            intelligence_mode=intelligence_mode,
            model=model,
            system_prompt=str(system_prompt) if system_prompt else None,
            fields=fields,
            checklist_items=checklist_items,
            event_triggers=event_triggers,
            outbound_actions=outbound_actions,
            auto_ingest_inbox=auto_ingest_inbox,
            default_recurrence=default_recurrence,
            schedule_cadence=schedule_cadence,
            schedule=schedule_info,
            workflow_ir=workflow_ir,
            requirements_doc=requirements_doc,
            recording_id=recording_id,
        )

        custom_settings = body.get("settings")
        prompt = body.get("prompt")
        provider = body.get("provider")
        overrides: Dict[str, Any] = {}
        if custom_settings and isinstance(custom_settings, dict):
            overrides["settings"] = custom_settings
        if system_prompt:
            overrides["system_prompt"] = str(system_prompt)
        if prompt:
            overrides["prompt"] = str(prompt)
        if model:
            overrides["model"] = model
        if provider:
            overrides["provider"] = str(provider)
        if overrides:
            manifest = srv.agent_registry.customize_agent(clean_id, overrides)

        # Register live FleetScheduler rule automatically
        registered_schedule = _sync_custom_agent_schedule(
            agent_id=clean_id,
            name=name,
            icon=icon,
            routine_task=routine_task,
            schedule_cadence=schedule_cadence,
            schedule_info=schedule_info,
        )

        # Phase 3: Wire deterministic EventBus trigger playbooks automatically
        synced_playbooks = _sync_custom_agent_events(
            agent_id=clean_id,
            name=name,
            icon=icon,
            routine_task=routine_task,
            event_triggers=manifest.get("event_triggers") if isinstance(manifest, dict) else event_triggers,
        )

        # Phase 5 & Multi-Attachment Workflow: Seed all uploaded documents, promote vaulted files, and seed extracted records
        seeded_documents_count, seeded_records_count = _seed_studio_documents_and_records(
            clean_id=clean_id,
            payload_source=body,
            default_recurrence=default_recurrence,
        )

        # Optional immediate initial run upon activation
        initial_run = None
        if body.get("run_immediately"):
            created_agent = srv.agent_registry.get_agent(clean_id)
            if created_agent:
                try:
                    initial_run = created_agent.execute_task(routine_task, payload={"skip_llm": True})
                except Exception as run_exc:
                    initial_run = {"status": "warning", "message": str(run_exc)}

        if hasattr(srv, "db") and srv.db:
            srv.db.log_activity("FleetAgentCreator", "agent_created", f"Created and registered custom agent '{clean_id}' ({name})")

        from fleet.tools.system_tools import send_notification
        send_notification("⚡ New Agent Created", f"Agent '{name}' was created and activated in your fleet.")

        handler._send_json({
            "status": "success",
            "message": f"Agent '{name}' successfully created and activated.",
            "agent_id": clean_id,
            "manifest": manifest,
            "schedule": registered_schedule,
            "event_playbooks": synced_playbooks,
            "seeded_documents_count": seeded_documents_count,
            "seeded_records_count": seeded_records_count,
            "initial_run": initial_run,
        })
    except ValueError as ve:
        handler._send_json({"status": "error", "message": str(ve)}, status=400)
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)


@router.post("/api/settings/agents/evolve")
def evolve_custom_agent_endpoint(handler: Any, body: Dict[str, Any]):
    """Phase 2 & 3: Evolves an existing custom agent's UI blocks, fields, schedule, triggers, and code in-place."""
    if not isinstance(body, dict):
        handler._send_json({"status": "error", "message": "Expected a JSON object"}, status=400)
        return

    agent_id = str(body.get("id") or body.get("agent_id") or "").strip()
    if not agent_id:
        handler._send_json({"status": "error", "message": "Missing required field 'id'"}, status=400)
        return

    if not hasattr(srv, "agent_registry") or not srv.agent_registry:
        handler._send_json({"status": "error", "message": "Agent registry unavailable"}, status=503)
        return

    try:
        manifest = srv.agent_registry.evolve_custom_agent(agent_id, body, allow_builtin=True)
        raw_sched = manifest.get("schedule")
        sched_info: Dict[str, Any] = raw_sched if isinstance(raw_sched, dict) else {}
        registered_schedule = _sync_custom_agent_schedule(
            agent_id=manifest["id"],
            name=manifest["name"],
            icon=manifest["icon"],
            routine_task=str(manifest.get("routine_task") or "run_check"),
            schedule_cadence=str(manifest.get("schedule_cadence") or "daily_morning"),
            schedule_info=sched_info,
        )
        synced_playbooks = _sync_custom_agent_events(
            agent_id=manifest["id"],
            name=manifest["name"],
            icon=manifest["icon"],
            routine_task=str(manifest.get("routine_task") or "run_check"),
            event_triggers=manifest.get("event_triggers"),
        )
        if hasattr(srv, "db") and srv.db:
            srv.db.log_activity("FleetAgentCreator", "agent_evolved", f"Evolved agent '{manifest['id']}' with self-improvements")
        handler._send_json({
            "status": "success",
            "message": f"Agent '{manifest['name']}' undertook selected improvements and hot-reloaded while preserving existing data.",
            "agent_id": manifest["id"],
            "manifest": manifest,
            "undertaken_summary": manifest.get("undertaken_summary", {}),
            "schedule": registered_schedule,
            "event_playbooks": synced_playbooks,
        })
    except KeyError:
        handler._send_json({"status": "error", "message": f"Agent '{agent_id}' not found"}, status=404)
    except ValueError as ve:
        handler._send_json({"status": "error", "message": str(ve)}, status=400)
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)


@router.get("/api/settings/agents/revisions")
def list_custom_agent_revisions_endpoint(handler: Any, parsed_url: urllib.parse.ParseResult):
    """Phase 4: Lists saved blueprint revision snapshots for an evolved custom agent."""
    query = urllib.parse.parse_qs(parsed_url.query)
    agent_id = (query.get("id") or query.get("agent_id") or [""])[0].strip()
    if not agent_id:
        handler._send_json({"status": "error", "message": "Missing query parameter 'id'"}, status=400)
        return
    if not hasattr(srv, "agent_registry") or not srv.agent_registry:
        handler._send_json({"status": "error", "message": "Agent registry unavailable"}, status=503)
        return
    try:
        revisions = srv.agent_registry.list_custom_agent_revisions(agent_id)
        handler._send_json({
            "status": "ok",
            "agent_id": agent_id,
            "count": len(revisions),
            "revisions": revisions,
        })
    except KeyError:
        handler._send_json({"status": "error", "message": f"Agent '{agent_id}' not found"}, status=404)
    except ValueError as ve:
        handler._send_json({"status": "error", "message": str(ve)}, status=400)
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)


@router.post("/api/settings/agents/rollback")
def rollback_custom_agent_endpoint(handler: Any, body: Dict[str, Any]):
    """Phase 4: Restores a custom agent's blueprint from a saved revision while preserving SQLite records."""
    if not isinstance(body, dict):
        handler._send_json({"status": "error", "message": "Expected a JSON object"}, status=400)
        return
    agent_id = str(body.get("id") or body.get("agent_id") or "").strip()
    if not agent_id:
        handler._send_json({"status": "error", "message": "Missing required field 'id'"}, status=400)
        return
    if not hasattr(srv, "agent_registry") or not srv.agent_registry:
        handler._send_json({"status": "error", "message": "Agent registry unavailable"}, status=503)
        return

    revision_id = str(body.get("revision_id") or "").strip() or None
    try:
        manifest = srv.agent_registry.rollback_custom_agent(agent_id, revision_id=revision_id)
        raw_sched = manifest.get("schedule")
        sched_info: Dict[str, Any] = raw_sched if isinstance(raw_sched, dict) else {}
        registered_schedule = _sync_custom_agent_schedule(
            agent_id=manifest["id"],
            name=manifest["name"],
            icon=manifest["icon"],
            routine_task=str(manifest.get("routine_task") or "run_check"),
            schedule_cadence=str(manifest.get("schedule_cadence") or "daily_morning"),
            schedule_info=sched_info,
        )
        synced_playbooks = _sync_custom_agent_events(
            agent_id=manifest["id"],
            name=manifest["name"],
            icon=manifest["icon"],
            routine_task=str(manifest.get("routine_task") or "run_check"),
            event_triggers=manifest.get("event_triggers"),
        )
        if hasattr(srv, "db") and srv.db:
            srv.db.log_activity(
                "FleetAgentCreator",
                "agent_rollback",
                f"Rolled back custom agent '{manifest['id']}' to revision '{manifest.get('restored_revision_id', 'latest')}'",
            )
        handler._send_json({
            "status": "success",
            "agent_id": manifest["id"],
            "restored_revision_id": manifest.get("restored_revision_id"),
            "manifest": manifest,
            "schedule": registered_schedule,
            "event_playbooks": synced_playbooks,
            "message": f"Restored '{manifest['name']}' from revision '{manifest.get('restored_revision_id', 'latest')}' (SQLite records preserved).",
        })
    except KeyError as ke:
        handler._send_json({"status": "error", "message": str(ke)}, status=404)
    except ValueError as ve:
        handler._send_json({"status": "error", "message": str(ve)}, status=400)
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)


@router.post("/api/settings/agents/clone")
def clone_custom_agent_endpoint(handler: Any, body: Dict[str, Any]):
    """Phase 3: Clones an existing agent into a fresh custom agent blueprint without copying private SQLite data."""
    if not isinstance(body, dict):
        handler._send_json({"status": "error", "message": "Expected a JSON object"}, status=400)
        return

    source_id = str(body.get("source_id") or body.get("id") or body.get("agent_id") or "").strip()
    if not source_id:
        handler._send_json({"status": "error", "message": "Missing required field 'source_id'"}, status=400)
        return

    if not hasattr(srv, "agent_registry") or not srv.agent_registry:
        handler._send_json({"status": "error", "message": "Agent registry unavailable"}, status=503)
        return

    target_id = str(body.get("target_id") or "").strip() or None
    new_name = str(body.get("name") or "").strip() or None

    try:
        manifest = srv.agent_registry.clone_custom_agent(
            source_agent_id=source_id,
            target_agent_id=target_id,
            new_name=new_name,
        )
        raw_sched = manifest.get("schedule")
        sched_info: Dict[str, Any] = raw_sched if isinstance(raw_sched, dict) else {}
        registered_schedule = _sync_custom_agent_schedule(
            agent_id=manifest["id"],
            name=manifest["name"],
            icon=manifest["icon"],
            routine_task=str(manifest.get("routine_task") or "run_check"),
            schedule_cadence=str(manifest.get("schedule_cadence") or "daily_morning"),
            schedule_info=sched_info,
        )
        synced_playbooks = _sync_custom_agent_events(
            agent_id=manifest["id"],
            name=manifest["name"],
            icon=manifest["icon"],
            routine_task=str(manifest.get("routine_task") or "run_check"),
            event_triggers=manifest.get("event_triggers"),
        )
        if hasattr(srv, "db") and srv.db:
            srv.db.log_activity("FleetAgentCreator", "agent_cloned", f"Cloned '{source_id}' -> '{manifest['id']}' ({manifest['name']})")
        handler._send_json({
            "status": "success",
            "message": f"Cloned '{source_id}' into '{manifest['name']}' ({manifest['id']}).",
            "agent_id": manifest["id"],
            "manifest": manifest,
            "schedule": registered_schedule,
            "event_playbooks": synced_playbooks,
        })
    except KeyError:
        handler._send_json({"status": "error", "message": f"Source agent '{source_id}' not found"}, status=404)
    except ValueError as ve:
        handler._send_json({"status": "error", "message": str(ve)}, status=400)
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)


@router.post("/api/studio/deep_build")
def deep_build_agent_studio_endpoint(handler: Any, body: Dict[str, Any]):
    """
    Phase 3: 1-Click 'Deep-Build with Antigravity' Direct Bridge.
    Optionally scaffolds/evolves the custom agent package first, builds an engineering brief,
    and dispatches directly to Antigravity Live (`srv.execute_dashboard_command`).
    """
    if not isinstance(body, dict):
        handler._send_json({"status": "error", "message": "Expected a JSON object"}, status=400)
        return

    nested_spec = body.get("spec")
    raw_spec: Dict[str, Any] = nested_spec if isinstance(nested_spec, dict) else body
    spec: Dict[str, Any] = dict(raw_spec)

    if not spec.get("name"):
        nl_prompt = str(spec.get("nl_prompt") or spec.get("prompt") or spec.get("description") or "").strip()
        if nl_prompt:
            from fleet.core.agent_studio import synthesize_agent_from_prompt
            synth = synthesize_agent_from_prompt(nl_prompt, custom_id=spec.get("id") or spec.get("agent_id"))
            spec = {**synth, **spec, "name": synth["name"], "id": spec.get("id") or synth["agent_id"]}

    name = str(spec.get("name") or "").strip()
    if not name:
        handler._send_json({"status": "error", "message": "Agent 'name' or 'prompt' is required for Deep-Build."}, status=400)
        return

    raw_id = str(spec.get("id") or spec.get("agent_id") or name).strip()
    clean_id = re.sub(r"[^a-zA-Z0-9_]", "_", raw_id.lower()).strip("_")
    clean_id = re.sub(r"_+", "_", clean_id) or "custom_agent"
    spec["id"] = clean_id
    spec["agent_id"] = clean_id

    scaffold_first = bool(body.get("scaffold_first", True))
    is_evolve = bool(body.get("is_evolve", False))
    manifest: Optional[Dict[str, Any]] = None

    try:
        seeded_documents_count = 0
        seeded_records_count = 0
        if scaffold_first and hasattr(srv, "agent_registry") and srv.agent_registry:
            existing = srv.agent_registry.agents.get(clean_id)
            if existing:
                spec["is_builtin"] = not bool(getattr(existing, "is_custom", False))
                manifest = srv.agent_registry.evolve_custom_agent(clean_id, spec, allow_builtin=True)
            else:
                raw_sched_obj = spec.get("schedule")
                sched_obj: Dict[str, Any] = raw_sched_obj if isinstance(raw_sched_obj, dict) else {}
                def_rec = str(spec.get("default_recurrence") or body.get("default_recurrence") or "none").strip().lower()
                manifest = srv.agent_registry.create_custom_agent(
                    agent_id=clean_id,
                    name=name,
                    icon=str(spec.get("icon") or "⚡").strip() or "⚡",
                    permissions=spec.get("permissions") if isinstance(spec.get("permissions"), list) else ["db:read", "db:write", "ui:render"],
                    description=str(spec.get("description") or f"User custom agent: {name}"),
                    ui_blocks=spec.get("ui_blocks") if isinstance(spec.get("ui_blocks"), list) else None,
                    routine_task=str(spec.get("routine_task") or "run_check"),
                    schedule_display=str(sched_obj.get("display", "Daily at 09:00")),
                    category=str(spec.get("category") or "Productivity"),
                    archetype=str(spec.get("archetype") or "tracker"),
                    intelligence_mode=str(spec.get("intelligence_mode") or "hybrid"),
                    model=str(spec.get("model") or "").strip() or None,
                    system_prompt=str(spec.get("system_prompt")) if spec.get("system_prompt") else None,
                    fields=spec.get("fields") if isinstance(spec.get("fields"), list) else None,
                    checklist_items=spec.get("checklist_items") if isinstance(spec.get("checklist_items"), list) else None,
                    event_triggers=spec.get("event_triggers") if isinstance(spec.get("event_triggers"), list) else None,
                    outbound_actions=spec.get("outbound_actions") if isinstance(spec.get("outbound_actions"), list) else None,
                    auto_ingest_inbox=bool(spec.get("auto_ingest_inbox", False)),
                    default_recurrence=def_rec,
                    schedule_cadence=str(spec.get("schedule_cadence") or "daily_morning"),
                    schedule=sched_obj,
                )
                seed_source = body if ("initial_documents" in body or "initial_records" in body or "initial_document" in body) else spec
                seeded_documents_count, seeded_records_count = _seed_studio_documents_and_records(
                    clean_id=clean_id,
                    payload_source=seed_source,
                    default_recurrence=def_rec,
                )

            if manifest:
                raw_sched_info = manifest.get("schedule")
                sched_info: Dict[str, Any] = raw_sched_info if isinstance(raw_sched_info, dict) else {}
                _sync_custom_agent_schedule(
                    agent_id=manifest["id"],
                    name=manifest["name"],
                    icon=manifest["icon"],
                    routine_task=str(manifest.get("routine_task") or "run_check"),
                    schedule_cadence=str(manifest.get("schedule_cadence") or "daily_morning"),
                    schedule_info=sched_info,
                )
                _sync_custom_agent_events(
                    agent_id=manifest["id"],
                    name=manifest["name"],
                    icon=manifest["icon"],
                    routine_task=str(manifest.get("routine_task") or "run_check"),
                    event_triggers=manifest.get("event_triggers"),
                )

        from fleet.core.agent_studio import build_antigravity_deep_build_prompt
        deep_prompt = build_antigravity_deep_build_prompt(spec)
        chosen_model = str(body.get("model") or spec.get("model") or "").strip() or None

        dispatch_result: Dict[str, Any] = {"status": "queued"}
        if hasattr(srv, "execute_dashboard_command") and callable(srv.execute_dashboard_command):
            try:
                raw_dispatch = srv.execute_dashboard_command(
                    deep_prompt, images=[], model=chosen_model, bypass_tier0=True
                )
            except TypeError:
                raw_dispatch = srv.execute_dashboard_command(deep_prompt, images=[], model=chosen_model)
            if isinstance(raw_dispatch, dict):
                dispatch_result = raw_dispatch

        dispatch_status = str(dispatch_result.get("status") or "success").strip().lower()
        dispatch_type = str(dispatch_result.get("type") or "").strip().lower()
        dispatch_msg = str(dispatch_result.get("message") or "").strip()

        if dispatch_status in ("error", "failed", "blocked", "busy"):
            http_code = 409 if dispatch_status == "busy" else 502
            err_msg = dispatch_msg or f"Deep-Build dispatch failed ({dispatch_status})."
            if hasattr(srv, "db") and srv.db:
                srv.db.log_activity(
                    "FleetAgentCreator",
                    "studio_deep_build_failed",
                    f"Deep-Build dispatch failed for '{clean_id}' ({name}): {err_msg}",
                )
            handler._send_json(
                {
                    "status": "error",
                    "dispatch_status": dispatch_status,
                    "agent_id": clean_id,
                    "manifest": manifest,
                    "dispatch": dispatch_result,
                    "message": err_msg,
                },
                status=http_code,
            )
            return

        if hasattr(srv, "db") and srv.db:
            srv.db.log_activity(
                "FleetAgentCreator",
                "studio_deep_build",
                f"Dispatched Antigravity Deep-Build for custom agent '{clean_id}' ({name}) [{dispatch_status}]",
            )

        if dispatch_status == "vaulted" or dispatch_type == "token_exhausted":
            user_message = (
                dispatch_msg
                or f"Scaffolded '{name}', and vaulted Deep-Build prompt safely due to active token quota limit."
            )
        elif dispatch_status == "queued" or dispatch_type in ("queued", "note_logged"):
            user_message = (
                dispatch_msg
                or f"Scaffolded '{name}' and queued Deep-Build brief in Antigravity Live."
            )
        else:
            user_message = (
                f"Scaffolded '{name}' and launched Deep-Build in Antigravity Live."
                + (f" ({dispatch_msg})" if dispatch_msg else "")
            )

        handler._send_json({
            "status": "success",
            "dispatch_status": dispatch_status,
            "agent_id": clean_id,
            "manifest": manifest,
            "seeded_documents_count": seeded_documents_count,
            "seeded_records_count": seeded_records_count,
            "prompt": deep_prompt,
            "dispatch": dispatch_result,
            "message": user_message,
        })
    except ValueError as ve:
        handler._send_json({"status": "error", "message": str(ve)}, status=400)
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)


@router.post("/api/studio/events/emit")
def emit_studio_event_trigger_endpoint(handler: Any, body: Dict[str, Any]):
    """Phase 3: Dispatches a canonical Fleet EventBus trigger to all subscribed playbooks & custom agents."""
    if not isinstance(body, dict):
        handler._send_json({"status": "error", "message": "Expected a JSON object"}, status=400)
        return
    event_name = str(body.get("event") or body.get("event_name") or "").strip()
    if not event_name:
        handler._send_json({"status": "error", "message": "Field 'event' is required"}, status=400)
        return
    payload = body.get("payload") if isinstance(body.get("payload"), dict) else None
    try:
        from fleet.core.playbook_engine import dispatch_event_trigger
        res = dispatch_event_trigger(
            event_name=event_name,
            payload=payload,
            agent_registry=getattr(srv, "agent_registry", None),
            db=getattr(srv, "db", None),
        )
        handler._send_json(res)
    except ValueError as ve:
        handler._send_json({"status": "error", "message": str(ve)}, status=400)
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)


# =========================================================================
# UX-02: Autonomous Process Discovery & Agent Recommendation Endpoints
# =========================================================================

@router.get("/api/discovery/recommendations")
def get_discovery_recommendations_endpoint(handler: Any, parsed_url: urllib.parse.ParseResult):
    """UX-02: Returns ranked agent recommendations mined from local workstation telemetry ($0.00)."""
    try:
        from fleet.core.process_miner import mine_workstation_recommendations
        installed = set()
        if hasattr(srv, "agent_registry") and srv.agent_registry:
            installed = set(getattr(srv.agent_registry, "agents", {}).keys())
        report = mine_workstation_recommendations(
            db=getattr(srv, "db", None),
            installed_agent_ids=installed,
        )
        handler._send_json(report)
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)


@router.post("/api/discovery/spawn")
def spawn_discovery_recommendation_endpoint(handler: Any, body: Dict[str, Any]):
    """UX-02 -> UX-01: Scaffolds, schedules, and activates a recommended agent in 1 click."""
    if not isinstance(body, dict):
        handler._send_json({"status": "error", "message": "Expected JSON object"}, status=400)
        return
    rec_id = str(body.get("recommendation_id", "")).strip()
    if not rec_id:
        handler._send_json({"status": "error", "message": "Field 'recommendation_id' is required"}, status=400)
        return
    if not hasattr(srv, "agent_registry") or not srv.agent_registry:
        handler._send_json({"status": "error", "message": "Agent registry unavailable"}, status=503)
        return
    try:
        from fleet.core.process_miner import spawn_recommended_agent
        res = spawn_recommended_agent(
            recommendation_id=rec_id,
            agent_registry=srv.agent_registry,
            db=getattr(srv, "db", None),
        )
        manifest = res.get("manifest") if isinstance(res.get("manifest"), dict) else None
        if manifest:
            sched_info = manifest.get("schedule") if isinstance(manifest.get("schedule"), dict) else {}
            res["schedule"] = _sync_custom_agent_schedule(
                agent_id=manifest["id"],
                name=manifest["name"],
                icon=manifest.get("icon", "⚡"),
                routine_task=str(manifest.get("routine_task") or "run_check"),
                schedule_cadence=str(manifest.get("schedule_cadence") or "daily_morning"),
                schedule_info=sched_info,
            )
            res["event_playbooks"] = _sync_custom_agent_events(
                agent_id=manifest["id"],
                name=manifest["name"],
                icon=manifest.get("icon", "⚡"),
                routine_task=str(manifest.get("routine_task") or "run_check"),
                event_triggers=manifest.get("event_triggers"),
            )
        handler._send_json(res)
    except ValueError as ve:
        handler._send_json({"status": "error", "message": str(ve)}, status=400)
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)


# =========================================================================
# UX-03: Visual Multi-Agent Playbook & Event-Chain Endpoints
# =========================================================================

@router.get("/api/playbooks")
def get_playbooks_endpoint(handler: Any, parsed_url: urllib.parse.ParseResult):
    """UX-03: Lists all configured multi-agent playbooks."""
    try:
        from fleet.core.playbook_engine import list_playbooks
        pbs = list_playbooks()
        handler._send_json({"status": "ok", "playbooks": pbs, "total": len(pbs)})
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)


@router.post("/api/playbooks")
def save_playbook_endpoint(handler: Any, body: Dict[str, Any]):
    """UX-03: Creates or updates a multi-agent playbook."""
    if not isinstance(body, dict):
        handler._send_json({"status": "error", "message": "Expected JSON object"}, status=400)
        return
    try:
        from fleet.core.playbook_engine import add_or_update_playbook
        saved = add_or_update_playbook(body)
        handler._send_json({"status": "success", "playbook": saved})
    except ValueError as ve:
        handler._send_json({"status": "error", "message": str(ve)}, status=400)
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)


@router.post("/api/playbooks/run")
def run_playbook_endpoint(handler: Any, body: Dict[str, Any]):
    """UX-03: Executes a multi-agent playbook immediately."""
    if not isinstance(body, dict):
        handler._send_json({"status": "error", "message": "Expected JSON object"}, status=400)
        return
    pb_id = str(body.get("id") or body.get("playbook_id") or "").strip()
    if not pb_id:
        handler._send_json({"status": "error", "message": "Field 'playbook_id' is required"}, status=400)
        return
    try:
        from fleet.core.playbook_engine import execute_playbook
        res = execute_playbook(
            playbook_id=pb_id,
            agent_registry=getattr(srv, "agent_registry", None),
            db=getattr(srv, "db", None),
        )
        handler._send_json(res)
    except ValueError as ve:
        handler._send_json({"status": "error", "message": str(ve)}, status=404)
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)


# =========================================================================
# UX-04: Portable .fleetagent Share Pack Export & Import Endpoints
# =========================================================================

@router.get("/api/agents/export")
def export_agent_pack_endpoint(handler: Any, parsed_url: urllib.parse.ParseResult):
    """UX-04: Exports an agent as a SHA-256 verified .fleetagent JSON bundle."""
    query = urllib.parse.parse_qs(parsed_url.query)
    agent_id = (query.get("id", [""])[0] or "").strip()
    if not agent_id:
        handler._send_json({"status": "error", "message": "Query parameter 'id' is required"}, status=400)
        return
    try:
        from fleet.core.agent_catalog import export_agent_pack
        pack = export_agent_pack(agent_id, getattr(srv, "agent_registry", None))
        handler._send_json({"status": "ok", "pack": pack})
    except ValueError as ve:
        handler._send_json({"status": "error", "message": str(ve)}, status=404)
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)


@router.post("/api/agents/import")
def import_agent_pack_endpoint(handler: Any, body: Dict[str, Any]):
    """UX-04: Audits and imports a .fleetagent JSON bundle into custom_agents, syncing schedule & triggers."""
    if not isinstance(body, dict):
        handler._send_json({"status": "error", "message": "Expected JSON object"}, status=400)
        return
    nested_pack = body.get("pack")
    pack_data: Dict[str, Any] = nested_pack if isinstance(nested_pack, dict) else body
    from fleet.core.database import is_test_environment
    from fleet.config import DATA_DIR
    custom_dir = getattr(getattr(srv, "agent_registry", None), "custom_agents_dir", None)
    if not custom_dir:
        sub_vault = "test_user" if is_test_environment() else "user"
        custom_dir = DATA_DIR / sub_vault / "custom_agents"
    try:
        from fleet.core.agent_catalog import import_agent_pack
        res = import_agent_pack(pack_data, custom_dir, agent_registry=getattr(srv, "agent_registry", None))
        raw_manifest = pack_data.get("manifest")
        manifest: Dict[str, Any] = raw_manifest if isinstance(raw_manifest, dict) else {}
        imported_id = str(res.get("agent_id") or manifest.get("id") or "")
        if imported_id and manifest:
            raw_sched_info = manifest.get("schedule")
            sched_info: Dict[str, Any] = raw_sched_info if isinstance(raw_sched_info, dict) else {}
            if manifest.get("schedule_cadence") or sched_info:
                res["schedule"] = _sync_custom_agent_schedule(
                    agent_id=imported_id,
                    name=str(manifest.get("name") or imported_id),
                    icon=str(manifest.get("icon") or "⚡"),
                    routine_task=str(manifest.get("routine_task") or "run_check"),
                    schedule_cadence=str(manifest.get("schedule_cadence") or "daily_morning"),
                    schedule_info=sched_info,
                )
            if manifest.get("event_triggers"):
                res["event_playbooks"] = _sync_custom_agent_events(
                    agent_id=imported_id,
                    name=str(manifest.get("name") or imported_id),
                    icon=str(manifest.get("icon") or "⚡"),
                    routine_task=str(manifest.get("routine_task") or "run_check"),
                    event_triggers=manifest.get("event_triggers"),
                )
        handler._send_json(res)
    except ValueError as ve:
        handler._send_json({"status": "error", "message": str(ve)}, status=400)
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)


# =========================================================================
# UX-05: Unified Ask-Fleet Omnibar Commands & Dispatcher Endpoints
# =========================================================================

@router.get("/api/omnibar/commands")
def get_omnibar_commands_endpoint(handler: Any, parsed_url: urllib.parse.ParseResult):
    """UX-05: Lists all @agent slash commands and omnibar shortcuts across active agents."""
    try:
        from fleet.core.omnibar_dispatcher import get_all_omnibar_commands
        cmds = get_all_omnibar_commands(getattr(srv, "agent_registry", None))
        handler._send_json({"status": "ok", "commands": cmds, "total": len(cmds)})
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)


@router.post("/api/omnibar/execute")
def execute_omnibar_query_endpoint(handler: Any, body: Dict[str, Any]):
    """UX-05: Executes an Omnibar @agent command or Tier-0 query and returns an inline card."""
    if not isinstance(body, dict):
        handler._send_json({"status": "error", "message": "Expected JSON object"}, status=400)
        return
    query = str(body.get("query", "")).strip()
    if not query:
        handler._send_json({"status": "error", "message": "Field 'query' is required"}, status=400)
        return
    try:
        from fleet.core.omnibar_dispatcher import dispatch_omnibar_query
        res = dispatch_omnibar_query(
            query=query,
            agent_registry=getattr(srv, "agent_registry", None),
            db=getattr(srv, "db", None),
        )
        handler._send_json(res)
    except ValueError as ve:
        handler._send_json({"status": "error", "message": str(ve)}, status=400)
    except Exception as e:
        handler._send_json({"status": "error", "message": str(e)}, status=500)



# =========================================================================
# UX-06: Interactive First-Run Persona Onboarding & Goal-Driven Auto-Setup
# =========================================================================

@router.get("/api/settings/onboarding")
def get_onboarding_state_endpoint(handler: Any, parsed_url: urllib.parse.ParseResult):
    """UX-06: Returns persona profiles and current onboarding state."""
    from fleet.core.onboarding_engine import get_onboarding_state

    handler._send_json(get_onboarding_state(db=getattr(srv, "db", None)))


@router.post("/api/settings/onboarding")
def post_onboarding_apply_endpoint(handler: Any, body: Dict[str, Any]):
    """UX-06: Atomically applies persona bundle, daily rhythm, layout, theme, and pinned tabs."""
    from fleet.core.onboarding_engine import apply_persona_onboarding

    payload = body if isinstance(body, dict) else {}
    res = apply_persona_onboarding(payload=payload, db=getattr(srv, "db", None))
    handler._send_json(res)


# =========================================================================
# UX-07: Focus-Aware Smart Nudges & Actionable Notification Cards
# =========================================================================

@router.get("/api/notifications/nudges")
def get_smart_nudges_endpoint(handler: Any, parsed_url: urllib.parse.ParseResult):
    """UX-07: Lists batched Smart Nudge Digest items and delivered actionable notification cards."""
    from fleet.core.focus_guard import list_smart_nudges

    handler._send_json(list_smart_nudges(db=getattr(srv, "db", None)))


@router.post("/api/notifications/nudges")
def post_smart_nudge_endpoint(handler: Any, body: Dict[str, Any]):
    """UX-07: Dispatches or batches a notification card based on FocusGuard state."""
    from fleet.core.focus_guard import dispatch_or_batch_nudge

    payload = body if isinstance(body, dict) else {}
    res = dispatch_or_batch_nudge(
        title=str(payload.get("title") or "Fleet Nudge"),
        message=str(payload.get("message") or ""),
        agent_id=str(payload.get("agent_id") or "system"),
        priority=str(payload.get("priority") or "P2"),
        actions=payload.get("actions") if isinstance(payload.get("actions"), list) else None,
        force_immediate=bool(payload.get("force_immediate", False)),
        db=getattr(srv, "db", None),
    )
    handler._send_json(res)


@router.post("/api/notifications/nudges/flush")
def post_flush_nudges_endpoint(handler: Any, body: Dict[str, Any]):
    """UX-07: Flushes all queued Smart Nudge Digest notifications."""
    from fleet.core.focus_guard import flush_nudge_digest

    handler._send_json(flush_nudge_digest(db=getattr(srv, "db", None)))


@router.post("/api/notifications/nudges/action")
def post_nudge_action_endpoint(handler: Any, body: Dict[str, Any]):
    """UX-07: Executes a 1-click button action on a Smart Nudge notification card."""
    from fleet.core.focus_guard import execute_nudge_action

    payload = body if isinstance(body, dict) else {}
    res = execute_nudge_action(
        nudge_id=str(payload.get("nudge_id") or ""),
        action_id=str(payload.get("action_id") or "dismiss"),
        db=getattr(srv, "db", None),
    )
    handler._send_json(res)


@router.post("/api/notifications/focus")
def post_focus_mode_endpoint(handler: Any, body: Dict[str, Any]):
    """UX-07: Toggles Focus Mode / Do-Not-Disturb for a specified duration."""
    from fleet.core.focus_guard import set_focus_mode

    payload = body if isinstance(body, dict) else {}
    res = set_focus_mode(
        enabled=bool(payload.get("enabled", True)),
        duration_minutes=int(payload.get("duration_minutes") or 60),
        db=getattr(srv, "db", None),
    )
    handler._send_json(res)


# =========================================================================
# UX-08: Agent Time-Machine, 1-Click Undo Rollback & Safe Dry-Run Sandbox
# =========================================================================

@router.post("/api/agents/dry_run")
def post_agent_dry_run_endpoint(handler: Any, body: Dict[str, Any]):
    """UX-08: Simulates an agent task in a dry-run savepoint sandbox without persisting DB writes."""
    from fleet.core.plugin_sandbox import simulate_agent_task_dry_run

    payload = body if isinstance(body, dict) else {}
    agent_id = str(payload.get("agent_id") or "").strip()
    task = str(payload.get("task") or "default").strip()
    reg = getattr(srv, "agent_registry", None)
    agent = reg.get_agent(agent_id) if reg and hasattr(reg, "get_agent") else None
    if not agent and reg and hasattr(reg, "agents"):
        agent = reg.agents.get(agent_id)
    if not agent:
        handler._send_json({"status": "error", "message": f"Agent '{agent_id}' not found"}, status=404)
        return
    res = simulate_agent_task_dry_run(agent=agent, task=task, payload=payload.get("payload") or {})
    handler._send_json(res)


@router.get("/api/agents/undo")
def get_agent_undo_journal_endpoint(handler: Any, parsed_url: urllib.parse.ParseResult):
    """UX-08: Lists recent reversible mutations in `agent_undo_journal`."""
    db_inst = getattr(srv, "db", None)
    entries = db_inst.list_agent_undo_journal(limit=30) if db_inst and hasattr(db_inst, "list_agent_undo_journal") else []
    handler._send_json({"status": "ok", "entries": entries, "count": len(entries)})


@router.post("/api/agents/undo")
def post_agent_undo_endpoint(handler: Any, body: Dict[str, Any]):
    """UX-08: Reverts a specific `journal_id` (or the latest unreverted mutation) in 1 click."""
    payload = body if isinstance(body, dict) else {}
    raw_jid = payload.get("journal_id")
    jid = int(raw_jid) if raw_jid is not None and str(raw_jid).isdigit() else None
    db_inst = getattr(srv, "db", None)
    if not db_inst or not hasattr(db_inst, "undo_agent_mutation"):
        handler._send_json({"status": "error", "message": "Undo journal unavailable"}, status=503)
        return
    res = db_inst.undo_agent_mutation(journal_id=jid)
    status_code = 200 if res.get("status") == "ok" else 400
    handler._send_json(res, status=status_code)


# =========================================================================
# UX-09: Pin-to-Overview Micro-Widgets & Customizable Executive Bento Grid
# =========================================================================

@router.get("/api/overview/widgets")
def get_overview_micro_widgets_endpoint(handler: Any, parsed_url: urllib.parse.ParseResult):
    """UX-09: Aggregates `get_micro_widget()` payloads for all user-pinned agents in <15ms."""
    reg = getattr(srv, "agent_registry", None)
    db_inst = getattr(srv, "db", None)
    pinned_ids: List[str] = ["health", "overview", "optimizer", "gmail", "pr_review", "backlog"]
    if db_inst and hasattr(db_inst, "get_setting"):
        raw = db_inst.get_setting("pinned_widgets", "")
        if raw:
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, list) and parsed:
                    pinned_ids = [str(x) for x in parsed]
            except Exception:
                pass

    widgets: List[Dict[str, Any]] = []
    agents_map = getattr(reg, "agents", {}) if reg else {}
    for aid in pinned_ids:
        ag = agents_map.get(aid)
        if ag and hasattr(ag, "get_micro_widget"):
            w = ag.get_micro_widget()
            w["pinned"] = True
            widgets.append(w)

    if not widgets:
        for aid in pinned_ids[:6]:
            widgets.append({
                "agent_id": aid,
                "title": aid.replace("_", " ").title(),
                "icon": "⚡",
                "size": "1x1",
                "primary_metric": "Ready",
                "secondary_label": "Pinned Tile",
                "pinned": True,
                "quick_action": {"label": "▶ Run", "task": "default"},
            })

    handler._send_json({
        "status": "ok",
        "pinned_ids": pinned_ids,
        "widgets": widgets,
        "count": len(widgets),
    })


@router.post("/api/overview/widgets/pin")
def post_pin_overview_widget_endpoint(handler: Any, body: Dict[str, Any]):
    """UX-09: Pins, unpins, or reorders agent micro-widgets on the Overview Executive Cockpit."""
    payload = body if isinstance(body, dict) else {}
    db_inst = getattr(srv, "db", None)
    pinned_ids: List[str] = ["health", "overview", "optimizer", "gmail", "pr_review", "backlog"]
    if db_inst and hasattr(db_inst, "get_setting"):
        raw = db_inst.get_setting("pinned_widgets", "")
        if raw:
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    pinned_ids = [str(x) for x in parsed]
            except Exception:
                pass

    if isinstance(payload.get("pinned_ids"), list):
        pinned_ids = [str(x).strip() for x in payload["pinned_ids"] if str(x).strip()]
    else:
        aid = str(payload.get("agent_id") or "").strip()
        action = str(payload.get("action") or "toggle").lower()
        if aid:
            if action == "pin" and aid not in pinned_ids:
                pinned_ids.append(aid)
            elif action == "unpin" and aid in pinned_ids:
                pinned_ids.remove(aid)
            elif action == "toggle":
                if aid in pinned_ids:
                    pinned_ids.remove(aid)
                else:
                    pinned_ids.append(aid)

    if db_inst and hasattr(db_inst, "set_setting"):
        db_inst.set_setting("pinned_widgets", json.dumps(pinned_ids))

    handler._send_json({
        "status": "ok",
        "pinned_ids": pinned_ids,
        "count": len(pinned_ids),
    })


# =========================================================================
# UX-10: Ambient System Tray Companion, Global Hotkey & Voice Capture
# =========================================================================

@router.get("/api/voice/activities")
def get_voice_activities_endpoint(handler: Any, parsed_url: urllib.parse.ParseResult):
    """Returns the catalog of bi-directional voice-linked AFCC activities across all agents."""
    from fleet.core.omnibar_dispatcher import get_omnibar_chat_history, get_voice_activities_catalog

    activities = get_voice_activities_catalog()
    handler._send_json({
        "status": "ok",
        "activities": activities,
        "count": len(activities),
        "history": get_omnibar_chat_history()[-10:],
    })


@router.get("/api/voice/action_items")
def get_voice_action_items_endpoint(handler: Any, parsed_url: urllib.parse.ParseResult):
    """Returns open and closed action items for the Mahadev <15ms Client Reflex Cache."""
    db_inst = getattr(srv, "db", None)
    all_tasks: List[Dict[str, Any]] = []
    if db_inst and hasattr(db_inst, "list_tasks"):
        try:
            all_tasks = db_inst.list_tasks(limit=200, exclude_tests=True)
        except Exception:
            all_tasks = []
    q_params = urllib.parse.parse_qs(parsed_url.query or "") if parsed_url else {}
    status_filter = str((q_params.get("status") or ["all"])[0] or "all").lower()
    if status_filter == "open" or status_filter == "pending":
        items = [t for t in all_tasks if str(t.get("status") or "").lower() != "completed"]
    elif status_filter == "closed" or status_filter == "completed":
        items = [t for t in all_tasks if str(t.get("status") or "").lower() == "completed"]
    else:
        items = all_tasks
    open_cnt = sum(1 for t in all_tasks if str(t.get("status") or "").lower() != "completed")
    closed_cnt = sum(1 for t in all_tasks if str(t.get("status") or "").lower() == "completed")
    handler._send_json({
        "status": "ok",
        "items": items,
        "count": len(items),
        "open_count": open_cnt,
        "closed_count": closed_cnt,
    })


def _execute_voice_turn_request(handler: Any, body: Dict[str, Any], channel: str, default_concise: bool = False) -> Optional[Dict[str, Any]]:
    """Shared request parser, optional server-side 12-D biometric enforcement, and dispatcher for voice endpoints."""
    from fleet.core.omnibar_dispatcher import (
        record_voice_dispatch_telemetry,
        transcribe_and_dispatch_voice_command,
    )

    payload = body if isinstance(body, dict) else {}
    raw_transcript = str(payload.get("transcript") or payload.get("query") or "").strip()
    if not raw_transcript:
        handler._send_json({"status": "error", "message": "Field 'transcript' is required"}, status=400)
        return None

    from fleet.core.voice_pipeline import (
        apply_domain_asr_corrections,
        speculative_voice_cache,
        voice_pipeline_metrics,
    )

    from fleet.core.voice_pipeline import extract_wake_anchored_command, select_best_noisy_alternative

    db_inst = getattr(srv, "db", None)
    configured_wake = "Mahadev"
    if db_inst and hasattr(db_inst, "get_setting"):
        configured_wake = str(db_inst.get_setting("voice_wake_word", "Mahadev") or "Mahadev").strip() or "Mahadev"
    raw_alts_pre = payload.get("alternatives")
    pre_alts = [str(a).strip() for a in raw_alts_pre if str(a).strip()] if isinstance(raw_alts_pre, list) else []
    best_raw, alt_recovered = select_best_noisy_alternative(raw_transcript, pre_alts, wake_word=configured_wake)
    transcript, chatter_trimmed = extract_wake_anchored_command(best_raw, wake_word=configured_wake)
    if transcript != raw_transcript:
        voice_pipeline_metrics.record_asr_correction()

    bio_audit: Optional[Dict[str, Any]] = None
    bio_sample = payload.get("biometric_sample")
    enforce_bio = bool(payload.get("enforce_biometric", False))
    if isinstance(bio_sample, dict):
        enrolled = _get_cached_decrypted_voiceprint(db_inst, "jarvis_voiceprint_profile")
        if enrolled:
            bio_audit = evaluate_speaker_biometric_match(
                enrolled_profile=enrolled,
                candidate_sample=bio_sample,
                strictness_threshold=int(enrolled.get("strictnessThreshold") or 78),
            )
            if enforce_bio and not bio_audit.get("allowed"):
                record_voice_dispatch_telemetry(0.0, channel=channel, biometric_rejected=True)
                handler._send_json(
                    {
                        "status": "rejected",
                        "biometric_rejected": True,
                        "verification": bio_audit,
                        "message": bio_audit.get("reason", "Speaker biometric verification rejected."),
                    },
                    status=403,
                )
                return None

    language = str(payload.get("language") or "en").strip().lower()
    gender = str(payload.get("gender") or "female").strip().lower()
    accent = str(payload.get("accent") or "IN").strip().upper()
    routing_mode = str(payload.get("routing_mode") or "zero_token").strip().lower()
    concise_mode = bool(payload.get("concise_mode", default_concise))
    whisper_mode: Optional[bool] = bool(payload["whisper_mode"]) if "whisper_mode" in payload and payload["whisper_mode"] is not None else None
    raw_alts = payload.get("alternatives")
    alternatives = [str(a).strip() for a in raw_alts if str(a).strip()] if isinstance(raw_alts, list) else []

    # [VP-3] LiveKit-inspired Pre-Emptive Speculative Cache Hit (<1ms dispatch when pre-warmed!)
    spec_key = speculative_voice_cache.normalize_key(transcript, language, routing_mode, concise_mode)
    cached_res = speculative_voice_cache.pop_valid(spec_key) if channel in ("stream", "converse") else None
    if cached_res is not None:
        saved_ms = float(cached_res.get("dispatch_latency_ms") or 0.0)
        voice_pipeline_metrics.record_speculative_hit(saved_ms=saved_ms)
        voice_pipeline_metrics.record_dispatch_latency(0.5)
        res = dict(cached_res)
        res["speculative_cache_hit"] = True
        res["dispatch_latency_ms"] = 0.5
    else:
        res = transcribe_and_dispatch_voice_command(
            transcript=transcript,
            agent_registry=getattr(srv, "agent_registry", None),
            db=db_inst,
            language=language,
            gender=gender,
            accent=accent,
            routing_mode=routing_mode,
            alternatives=alternatives,
            concise_mode=concise_mode,
            whisper_mode=whisper_mode,
            channel=channel,
        )
        voice_pipeline_metrics.record_dispatch_latency(float(res.get("dispatch_latency_ms") or 0.0))
    if bio_audit is not None:
        res["biometric_audit"] = bio_audit
    if chatter_trimmed:
        res["background_chatter_trimmed"] = True
        res["raw_transcript_before_trim"] = raw_transcript
    if alt_recovered:
        res["noisy_alternative_recovered"] = True
    return {
        "res": res,
        "transcript": transcript,
        "language": language,
        "gender": gender,
        "accent": accent,
        "concise_mode": concise_mode,
    }


def _log_voice_turn_activity(meta: Dict[str, Any], action_name: str = "voice_turn") -> None:
    """Best-effort post-send SQLite activity log skipped on filtered background chatter."""
    res = meta["res"]
    if hasattr(srv, "db") and srv.db and not res.get("ignored_noise"):
        try:
            srv.db.log_activity(
                "VoiceCopilot",
                action_name,
                f"Voice ({meta['language']}/{meta['gender']}/{meta['accent']}): '{meta['transcript'][:80]}' -> {res.get('title', 'OK')}",
            )
        except Exception:
            pass


@router.post("/api/voice/converse")
def post_voice_converse_endpoint(handler: Any, body: Dict[str, Any]):
    """Bi-Directional Audio Conversation endpoint: executes linked activities and returns spoken reply + streaming clauses."""
    meta = _execute_voice_turn_request(handler, body, channel="converse", default_concise=False)
    if meta is None:
        return
    # Send response immediately so browser TTS begins on the very first microtask before SQLite log_activity fsync
    handler._send_json(meta["res"])
    _log_voice_turn_activity(meta, action_name="voice_turn")


@router.post("/api/voice/stream")
def post_voice_stream_endpoint(handler: Any, body: Dict[str, Any]):
    """
    Ultra-Low-Latency Clause-Streaming Voice Endpoint:
    Returns ordered streaming speech clauses (`events: [ack, clause_0, clause_1, ..., complete]`)
    so the client audio engine can play Clause #0 within <15ms while subsequent clauses stream/queue.
    """
    from fleet.core.omnibar_dispatcher import split_speech_into_stream_clauses
    from fleet.core.voice_pipeline import split_prosody_stream_clauses

    meta = _execute_voice_turn_request(handler, body, channel="stream", default_concise=True)
    if meta is None:
        return
    res = meta["res"]
    transcript = meta["transcript"]
    concise_mode = meta["concise_mode"]
    active_speech = (
        res.get("spoken_reply_concise")
        if concise_mode and res.get("spoken_reply_concise")
        else res.get("spoken_reply")
    ) or ""
    if res.get("whisper_mode"):
        clauses = res.get("spoken_stream_clauses") or ([str(active_speech)] if active_speech else [])
    else:
        clauses = split_prosody_stream_clauses(str(active_speech)) or res.get("spoken_stream_clauses") or split_speech_into_stream_clauses(str(active_speech))

    stream_events = [
        {
            "type": "ack",
            "selected_transcript": res.get("selected_transcript") or transcript,
            "mode": res.get("mode", "conversation"),
            "concise_mode": concise_mode,
        }
    ]
    for idx, cl in enumerate(clauses):
        stream_events.append(
            {
                "type": "clause",
                "index": idx,
                "is_first": idx == 0,
                "is_last": idx == len(clauses) - 1,
                "text": cl,
            }
        )
    stream_events.append(
        {
            "type": "complete",
            "title": res.get("title", ""),
            "ui_actions": res.get("ui_actions", []),
            "executed_activities": res.get("executed_activities", []),
            "active_action_item": res.get("active_action_item"),
        }
    )

    handler._send_json(
        {
            **res,
            "streaming": True,
            "spoken_stream_clauses": clauses,
            "stream_events": stream_events,
        }
    )
    _log_voice_turn_activity(meta, action_name="voice_stream_turn")


@router.post("/api/voice/speculate")
def post_voice_speculate_endpoint(handler: Any, body: Dict[str, Any]):
    """
    LiveKit-Inspired Pre-Emptive Speculative Read-Only Voice Pre-Warm Endpoint.
    Strictly whitelists pure read-only queries (zero side effects!), computes the deterministic
    response while the user finishes speaking, and caches it for 8s so final commit hits in <1ms.
    """
    from fleet.core.omnibar_dispatcher import split_speech_into_stream_clauses
    from fleet.core.voice_pipeline import (
        apply_domain_asr_corrections,
        is_speculative_read_only_query,
        speculative_voice_cache,
        split_prosody_stream_clauses,
        voice_pipeline_metrics,
    )

    payload = body if isinstance(body, dict) else {}
    transcript = apply_domain_asr_corrections(str(payload.get("transcript") or payload.get("query") or "").strip())
    if not is_speculative_read_only_query(transcript):
        voice_pipeline_metrics.record_speculative_prefetch(allowed=False)
        handler._send_json({
            "status": "skipped",
            "speculation_skipped": True,
            "reason": "Query is not strictly read-only — awaiting explicit final turn.",
        })
        return

    voice_pipeline_metrics.record_speculative_prefetch(allowed=True)
    meta = _execute_voice_turn_request(handler, payload, channel="speculate", default_concise=True)
    if meta is None:
        return
    res = meta["res"]
    active_speech = (
        res.get("spoken_reply_concise")
        if meta["concise_mode"] and res.get("spoken_reply_concise")
        else res.get("spoken_reply")
    ) or ""
    if res.get("whisper_mode"):
        clauses = res.get("spoken_stream_clauses") or ([str(active_speech)] if active_speech else [])
    else:
        clauses = split_prosody_stream_clauses(str(active_speech)) or res.get("spoken_stream_clauses") or split_speech_into_stream_clauses(str(active_speech))
    enriched = {
        **res,
        "streaming": True,
        "speculative_prefetched": True,
        "spoken_stream_clauses": clauses,
    }
    cache_key = speculative_voice_cache.normalize_key(
        meta["transcript"], meta["language"], str(payload.get("routing_mode") or "zero_token"), meta["concise_mode"]
    )
    speculative_voice_cache.put(cache_key, enriched)
    handler._send_json(enriched)


def _get_voiceprint_storage_paths() -> Dict[str, Path]:
    user_dir = DATA_DIR / "user"
    user_dir.mkdir(parents=True, exist_ok=True)
    return {
        "user_dir": user_dir,
        "vault_json": user_dir / "voiceprint_audio_vault.json",
        "wav_file": user_dir / "voiceprint_sample.wav",
        "webm_file": user_dir / "voiceprint_sample.webm",
    }


def _atomic_write_bytes(path: Path, data: bytes) -> None:
    """[MV-01] Writes encrypted bytes atomically via sibling temp file and os.replace."""
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with _VOICEPRINT_CACHE_LOCK:
        tmp_path.write_bytes(data)
        os.replace(tmp_path, path)


def _save_voiceprint_audio_data_url(audio_data_url: str, profile: Optional[Dict[str, Any]] = None, staged: bool = False) -> Dict[str, Any]:
    """[MV-01] Validates MIME/12MB ceiling and writes ONLY encrypted audio & vault files atomically (zero plaintext disk touch)."""
    import base64

    paths = _get_voiceprint_storage_paths()
    clean_url = str(audio_data_url or "").strip()
    if not clean_url.startswith("data:audio/"):
        return {"audio_saved": False, "audio_file": "", "mime_type": "", "error": "Unsupported audio data URL.", "status_code": 400}

    header, _, b64_data = clean_url.partition(",")
    if not b64_data:
        return {"audio_saved": False, "audio_file": "", "mime_type": "", "error": "Empty base64 audio payload.", "status_code": 400}

    header_low = header.lower()
    if "webm" in header_low:
        mime_type = "audio/webm"
    elif "ogg" in header_low:
        mime_type = "audio/ogg"
    elif "wav" in header_low or "wave" in header_low:
        mime_type = "audio/wav"
    else:
        return {"audio_saved": False, "audio_file": "", "mime_type": "", "error": "Unsupported audio MIME type (allowed: wav, webm, ogg).", "status_code": 400}

    if mime_type not in _ALLOWED_VOICEPRINT_AUDIO_MIMES:
        return {"audio_saved": False, "audio_file": "", "mime_type": mime_type, "error": "Audio MIME not permitted.", "status_code": 400}

    try:
        raw_bytes = base64.b64decode(b64_data, validate=False)
    except Exception:
        return {"audio_saved": False, "audio_file": "", "mime_type": mime_type, "error": "Invalid base64 audio payload.", "status_code": 400}

    if len(raw_bytes) > MAX_VOICEPRINT_AUDIO_BYTES:
        return {"audio_saved": False, "audio_file": "", "mime_type": mime_type, "error": "Voiceprint audio exceeds 12MB limit.", "status_code": 413}

    target_file = paths["webm_file"] if "webm" in mime_type else paths["wav_file"]
    try:
        from fleet.core.crypto_vault import encrypt_binary_bytes_at_rest, write_encrypted_json_file

        encrypted_audio = encrypt_binary_bytes_at_rest(raw_bytes)
        _atomic_write_bytes(target_file, encrypted_audio)

        vault_record = {
            "audio_data_url": clean_url,
            "mime_type": mime_type,
            "byte_length": len(raw_bytes),
            "audio_file": f"fleet/data/user/{target_file.name}",
            "staged": bool(staged),
            "profile": profile or {},
            "saved_at": datetime.now().isoformat(),
        }
        with _VOICEPRINT_CACHE_LOCK:
            write_encrypted_json_file(paths["vault_json"], vault_record)
    except Exception as exc:
        return {"audio_saved": False, "audio_file": "", "mime_type": mime_type, "error": f"Encrypted vault write failed: {exc}", "status_code": 500}

    return {
        "audio_saved": True,
        "audio_file": f"fleet/data/user/{target_file.name}",
        "mime_type": mime_type,
        "byte_length": len(raw_bytes),
    }


def _load_voiceprint_audio_record() -> Dict[str, Any]:
    paths = _get_voiceprint_storage_paths()
    vault_path = paths["vault_json"]
    with _VOICEPRINT_CACHE_LOCK:
        if not vault_path.exists():
            return {}
        try:
            from fleet.core.crypto_vault import read_encrypted_json_file

            data = read_encrypted_json_file(vault_path, default={})
            return data if isinstance(data, dict) else {}
        except Exception:
            try:
                return json.loads(vault_path.read_text(encoding="utf-8"))
            except Exception:
                return {}


def _score_single_voiceprint_cluster(
    enrolled_profile: Dict[str, Any],
    candidate_sample: Dict[str, Any],
    strictness_threshold: int = 78,
) -> Dict[str, Any]:
    """
    Scores a candidate 12-D vocal signature against ONE enrolled owner voiceprint cluster
    (primary baseline or a saved owner voice variant such as post-sleep / throat infection).
    """
    import math

    threshold = max(60, min(95, int(strictness_threshold or enrolled_profile.get("strictnessThreshold") or 78)))
    base_f0 = float(enrolled_profile.get("pitchMeanHz") or 135.0)
    base_std = max(10.0, min(22.0, float(enrolled_profile.get("pitchStdHz") or 16.0)))
    base_min = float(enrolled_profile.get("pitchMinHz") or max(75.0, base_f0 - 24.0))
    base_max = float(enrolled_profile.get("pitchMaxHz") or (base_f0 + 28.0))
    base_centroid = float(enrolled_profile.get("centroidMeanHz") or 1250.0)
    base_f1 = float(enrolled_profile.get("f1MeanHz") or 490.0)
    base_f2 = float(enrolled_profile.get("f2MeanHz") or 1480.0)
    base_f3 = float(enrolled_profile.get("f3MeanHz") or 2580.0)
    base_vtl = float(enrolled_profile.get("vtlCm") or round((34300.0 / (4.0 * base_f1) + (3.0 * 34300.0) / (4.0 * base_f2) + (5.0 * 34300.0) / (4.0 * base_f3)) / 3.0, 2))
    base_chest = float(enrolled_profile.get("chestResonanceRatio") or 1.35)
    base_rolloff = float(enrolled_profile.get("rolloffMeanHz") or 2350.0)
    base_vec = enrolled_profile.get("subBandVector")
    if not isinstance(base_vec, list) or len(base_vec) != 8:
        base_vec = [0.46, 0.42, 0.39, 0.36, 0.33, 0.28, 0.24, 0.18]

    cand_f0 = float(candidate_sample.get("pitchMeanHz") or candidate_sample.get("uttMeanPitch") or 0.0)
    cand_centroid = float(candidate_sample.get("centroidMeanHz") or candidate_sample.get("uttCentroid") or base_centroid)
    cand_f1 = float(candidate_sample.get("f1MeanHz") or (cand_centroid * 0.42 if cand_centroid > 0 else base_f1))
    cand_f2 = float(candidate_sample.get("f2MeanHz") or (cand_centroid * 1.22 if cand_centroid > 0 else base_f2))
    cand_f3 = float(candidate_sample.get("f3MeanHz") or (cand_centroid * 2.12 if cand_centroid > 0 else base_f3))
    cand_vtl = float(
        candidate_sample.get("vtlCm")
        or round(
            (
                34300.0 / max(200.0, 4.0 * cand_f1)
                + (3.0 * 34300.0) / max(600.0, 4.0 * cand_f2)
                + (5.0 * 34300.0) / max(1200.0, 4.0 * cand_f3)
            )
            / 3.0,
            2,
        )
    )
    cand_chest = float(
        candidate_sample.get("chestResonanceRatio")
        or (0.45 if cand_f0 >= 210 else (1.35 if cand_f0 <= 165 else 0.85))
    )
    cand_rolloff = float(candidate_sample.get("rolloffMeanHz") or (cand_centroid * 1.85))
    cand_vec = candidate_sample.get("subBandVector")

    if cand_f0 <= 0:
        return {
            "allowed": False,
            "match_pct": 0,
            "threshold_pct": threshold,
            "verdict": "REJECTED_NO_VOICE",
            "reason": "No clear voiced fundamental frequency (F0) detected in sample.",
        }

    # Noise-Aware Context (Multi-Condition + pVAD + 6-Hazard Extreme Noise Resilience)
    _raw_nc = candidate_sample.get("noiseContext")
    raw_noise_ctx: Dict[str, Any] = _raw_nc if isinstance(_raw_nc, dict) else {}
    noise_mode = str(
        candidate_sample.get("noiseMode")
        or raw_noise_ctx.get("noiseMode")
        or enrolled_profile.get("noiseMode")
        or "adaptive"
    ).strip().lower()
    detected_scene = str(
        candidate_sample.get("detectedScene")
        or raw_noise_ctx.get("detectedScene")
        or enrolled_profile.get("environment")
        or ""
    ).strip().lower()
    ambient_rms = float(
        candidate_sample.get("ambientNoiseRms")
        or raw_noise_ctx.get("ambientNoiseRms")
        or 0.0
    )
    bg_filtered = int(
        candidate_sample.get("backgroundFramesFiltered")
        or raw_noise_ctx.get("backgroundFramesFiltered")
        or 0
    )
    hazards_filtered = int(
        candidate_sample.get("hazardFramesFiltered")
        or raw_noise_ctx.get("hazardFramesFiltered")
        or 0
    )
    extreme_scenes = {
        "grinder_machinery",
        "rain_broadband",
        "wind_gust",
        "motor_hum",
        "thunder_impulse",
        "extreme_mixed",
        "extreme",
    }
    is_extreme_hazard = bool(
        noise_mode == "extreme"
        or ambient_rms >= 0.045
        or detected_scene in extreme_scenes
        or hazards_filtered >= 2
    )
    is_noisy_condition = bool(
        is_extreme_hazard
        or noise_mode == "noisy"
        or ambient_rms >= 0.012
        or bg_filtered > 0
        or bool(candidate_sample.get("noisyClusterIsolated"))
        or str(enrolled_profile.get("environment") or "").lower() in ("noisy", "extreme", *extreme_scenes)
    )
    is_subbass_hazard = detected_scene in ("wind_gust", "motor_hum", "thunder_impulse", "extreme_mixed")

    # 1. Pitch F0 Gaussian Z-score & tight dynamic envelope (30% quiet / 36% noisy / 40% extreme hazard)
    f0_diff = abs(cand_f0 - base_f0)
    vtl_diff_cm = abs(cand_vtl - base_vtl)
    # If vocal tract length matches the owner and adult chest resonance holds, allow natural conversational pitch inflection
    vtl_owner_tol = 1.65 if is_extreme_hazard else (1.55 if is_noisy_condition else 1.4)
    chest_owner_floor = 0.68 if is_extreme_hazard else (0.72 if is_noisy_condition else 0.80)
    same_vocal_tract_owner = (vtl_diff_cm <= vtl_owner_tol and cand_f0 < 195.0 and cand_chest >= chest_owner_floor)
    effective_std = max(base_std, 25.0 if is_extreme_hazard else (23.0 if is_noisy_condition else 22.0)) if same_vocal_tract_owner else base_std
    z_f0 = f0_diff / effective_std
    in_tight_envelope = (base_min - 14.0 if is_extreme_hazard else base_min - 12.0) <= cand_f0 <= (
        base_max + (30.0 if is_extreme_hazard and same_vocal_tract_owner else (26.0 if same_vocal_tract_owner else 12.0))
    )
    f0_score = 100.0 * math.exp(-0.32 * (z_f0 ** 1.65))
    if not in_tight_envelope:
        f0_score = max(0.0, f0_score - (10.0 if same_vocal_tract_owner else 22.0))

    # 2. Formant Triad (F1, F2, F3) & Vocal Tract Length (VTL cm) Score (25% quiet / 30% noisy / 34% extreme)
    f1_rel = abs(cand_f1 - base_f1) / max(120.0, base_f1 * (0.28 if is_extreme_hazard else (0.25 if is_noisy_condition else 0.22)))
    f2_rel = abs(cand_f2 - base_f2) / max(220.0, base_f2 * (0.26 if is_extreme_hazard else (0.23 if is_noisy_condition else 0.20)))
    f3_rel = abs(cand_f3 - base_f3) / max(320.0, base_f3 * (0.26 if is_extreme_hazard else (0.22 if is_noisy_condition else 0.18)))
    formant_dist = 0.35 * f1_rel + 0.40 * f2_rel + 0.25 * f3_rel
    formant_score = max(0.0, min(100.0, 100.0 * math.exp(-0.55 * (formant_dist ** 1.5)) - max(0.0, (vtl_diff_cm - 0.85) * 14.0)))

    # 3. 8-Band Bark Spectral Cosine Similarity (25% quiet / 18% noisy / 14% extreme broadband)
    if isinstance(cand_vec, list) and len(cand_vec) == 8 and isinstance(base_vec, list) and len(base_vec) == 8:
        dot = sum(float(a) * float(b) for a, b in zip(base_vec, cand_vec))
        norm_a = math.sqrt(sum(float(a) ** 2 for a in base_vec)) or 1.0
        norm_b = math.sqrt(sum(float(b) ** 2 for b in cand_vec)) or 1.0
        cos_sim = max(0.0, min(1.0, dot / (norm_a * norm_b)))
        cos_floor = 0.38 if is_extreme_hazard else (0.46 if is_noisy_condition else 0.55)
        spectral_score = max(0.0, min(100.0, ((cos_sim - cos_floor) / (1.0 - cos_floor)) * 100.0))
    else:
        c_diff = abs(cand_centroid - base_centroid)
        spectral_score = max(0.0, min(100.0, 100.0 - (c_diff / (12.0 if is_extreme_hazard else (9.5 if is_noisy_condition else 6.5)))))

    # 4. Chest-to-Treble Resonance Ratio (10% quiet/noisy / 8% extreme; soften upward wind/motor sub-bass boost only)
    raw_chest_delta = abs(cand_chest - base_chest)
    if is_subbass_hazard and cand_chest > base_chest:
        raw_chest_delta *= 0.45
    chest_diff = raw_chest_delta / max(0.35, base_chest)
    chest_score = max(0.0, min(100.0, 100.0 * math.exp(-(0.65 if is_extreme_hazard else (0.75 if is_noisy_condition else 0.9)) * chest_diff)))

    # 5. Centroid & Rolloff Proximity (10% quiet / 6% noisy / 4% extreme — grinder/rain dominate upper bands)
    centroid_diff = abs(cand_centroid - base_centroid)
    rolloff_diff = abs(cand_rolloff - base_rolloff)
    timbre_score = max(
        0.0,
        min(
            100.0,
            100.0
            - (centroid_diff / (18.0 if is_extreme_hazard else (13.0 if is_noisy_condition else 8.0)))
            - (rolloff_diff / (36.0 if is_extreme_hazard else (28.0 if is_noisy_condition else 18.0))),
        ),
    )

    if is_extreme_hazard:
        raw_composite = (
            0.40 * f0_score
            + 0.34 * formant_score
            + 0.14 * spectral_score
            + 0.08 * chest_score
            + 0.04 * timbre_score
        )
    elif is_noisy_condition:
        raw_composite = (
            0.36 * f0_score
            + 0.30 * formant_score
            + 0.18 * spectral_score
            + 0.10 * chest_score
            + 0.06 * timbre_score
        )
    else:
        raw_composite = (
            0.30 * f0_score
            + 0.25 * formant_score
            + 0.25 * spectral_score
            + 0.10 * chest_score
            + 0.10 * timbre_score
        )

    # Explicit Child / High-Pitch / Short Vocal-Tract Impostor Guard (NEVER relaxed in any noise level!)
    impostor_flags: List[str] = []
    penalty = 0.0
    if base_f0 < 185.0 and cand_f0 >= max(205.0, base_max + 22.0):
        penalty += 42.0
        impostor_flags.append(f"High/Child F0 Pitch ({int(round(cand_f0))}Hz vs {int(round(base_f0))}Hz adult baseline)")
    if vtl_diff_cm >= 2.1:
        penalty += 28.0
        impostor_flags.append(f"Vocal Tract Length mismatch ({cand_vtl:.1f}cm vs {base_vtl:.1f}cm enrolled)")
    if base_chest >= 0.95 and cand_chest < 0.62:
        penalty += 18.0
        impostor_flags.append(f"Low adult chest resonance ({cand_chest:.2f} vs {base_chest:.2f})")
    max_f0_dev = max(55.0 if is_extreme_hazard else 52.0, base_std * 3.0) if same_vocal_tract_owner else max(32.0, base_std * 2.1)
    if f0_diff > max_f0_dev:
        penalty += 22.0
        impostor_flags.append(f"F0 deviation {int(round(f0_diff))}Hz exceeds tight ±{int(round(max_f0_dev))}Hz lock")

    # Bounded Noise-Aware Threshold Relief (up to -9% in Extreme Hazard / -6% in Noisy, strict floor 65%)
    # ONLY when owner vocal tract matches AND 0 impostor flags!
    effective_threshold = threshold
    if is_noisy_condition and same_vocal_tract_owner and len(impostor_flags) == 0:
        relief = 9 if is_extreme_hazard else (6 if noise_mode == "noisy" or bg_filtered > 0 else 4)
        effective_threshold = max(65, threshold - relief)

    match_pct = int(round(max(1.0, min(99.0, raw_composite - penalty))))
    allowed = bool(match_pct >= effective_threshold and len(impostor_flags) == 0)

    if allowed:
        verdict = "AUTHORIZED_OWNER"
        noise_tag = f" • Extreme Shield ({detected_scene or 'hazard'})" if is_extreme_hazard else (" • Noisy-Room Shield" if is_noisy_condition else "")
        reason = (
            f"Verified Owner Voice ({match_pct}% ≥ {effective_threshold}% lock{noise_tag}) • "
            f"F0 {int(round(cand_f0))}Hz (baseline {int(round(base_f0))}Hz) • VTL {cand_vtl:.1f}cm"
        )
    else:
        verdict = "REJECTED_IMPOSTOR_OR_CHILD" if impostor_flags else "REJECTED_BELOW_THRESHOLD"
        flag_str = " • ".join(impostor_flags) if impostor_flags else f"Composite score {match_pct}% below {effective_threshold}% strict lock"
        reason = f"Voice Rejected ({match_pct}% < {effective_threshold}%): {flag_str}"

    return {
        "allowed": allowed,
        "match_pct": match_pct,
        "threshold_pct": effective_threshold,
        "base_threshold_pct": threshold,
        "noise_adapted": is_noisy_condition,
        "extreme_hazard_adapted": is_extreme_hazard,
        "detected_scene": detected_scene or ("extreme" if is_extreme_hazard else ("noisy" if is_noisy_condition else "quiet")),
        "verdict": verdict,
        "reason": reason,
        "impostor_flags": impostor_flags,
        "is_child_or_octave_impostor": len(impostor_flags) > 0,
        "breakdown": {
            "f0_pitch_score": int(round(f0_score)),
            "formant_vtl_score": int(round(formant_score)),
            "bark_spectral_score": int(round(spectral_score)),
            "chest_resonance_score": int(round(chest_score)),
            "timbre_rolloff_score": int(round(timbre_score)),
            "candidate_f0_hz": int(round(cand_f0)),
            "enrolled_f0_hz": int(round(base_f0)),
            "candidate_vtl_cm": round(cand_vtl, 2),
            "enrolled_vtl_cm": round(base_vtl, 2),
            "candidate_chest_ratio": round(cand_chest, 2),
            "enrolled_chest_ratio": round(base_chest, 2),
            "candidate_f1_f2_f3_hz": [int(round(cand_f1)), int(round(cand_f2)), int(round(cand_f3))],
            "enrolled_f1_f2_f3_hz": [int(round(base_f1)), int(round(base_f2)), int(round(base_f3))],
            "noise_adapted": is_noisy_condition,
            "extreme_hazard_adapted": is_extreme_hazard,
        },
    }


def evaluate_speaker_biometric_match(
    enrolled_profile: Dict[str, Any],
    candidate_sample: Dict[str, Any],
    strictness_threshold: int = 78,
) -> Dict[str, Any]:
    """
    Multi-Variant 12-Dimensional Acoustic Biometric Speaker Verification Engine.
    Evaluates the candidate utterance against the enrolled Primary Baseline PLUS every saved
    Owner Voice Variant (e.g. Morning / Post-Sleep, Throat Infection / Cold, Headset) using
    nearest-cluster max similarity while enforcing strict child/impostor rejection on every cluster.
    """
    threshold = max(60, min(95, int(strictness_threshold or enrolled_profile.get("strictnessThreshold") or 78)))
    clusters: List[tuple[str, str, Dict[str, Any]]] = [
        ("primary", str(enrolled_profile.get("label") or "Primary Baseline"), enrolled_profile),
    ]
    raw_variants = enrolled_profile.get("variants")
    if isinstance(raw_variants, list):
        for idx, var in enumerate(raw_variants[:12]):
            if isinstance(var, dict) and float(var.get("pitchMeanHz") or 0) > 0:
                vid = str(var.get("id") or f"variant_{idx + 1}")
                vlabel = str(var.get("label") or f"Voice Variant {idx + 1}")
                clusters.append((vid, vlabel, var))

    best_res: Optional[Dict[str, Any]] = None
    best_id = "primary"
    best_label = "Primary Baseline"

    for cid, clabel, cprof in clusters:
        res = _score_single_voiceprint_cluster(cprof, candidate_sample, threshold)
        if best_res is None:
            best_res = res
            best_id = cid
            best_label = clabel
            continue
        # Prefer any authorized cluster; among equal authorization states, pick highest match_pct
        if (bool(res["allowed"]) and not bool(best_res["allowed"])) or (
            bool(res["allowed"]) == bool(best_res["allowed"])
            and int(res["match_pct"]) > int(best_res["match_pct"])
        ):
            best_res = res
            best_id = cid
            best_label = clabel

    final_res = dict(best_res or _score_single_voiceprint_cluster(enrolled_profile, candidate_sample, threshold))
    final_res["matched_variant_id"] = best_id
    final_res["matched_variant_label"] = best_label
    final_res["variants_evaluated"] = len(clusters)
    if final_res.get("allowed") and best_id != "primary":
        final_res["reason"] = f"{final_res['reason']} [{best_label}]"

    # Practice #24 (Positive-Negative Background Speaker Contrastive Check):
    # Reject utterances that match an enrolled Negative Background Speaker profile closer than the owner.
    raw_negatives = enrolled_profile.get("negativeProfiles")
    best_neg_pct = 0
    best_neg_label = ""
    if isinstance(raw_negatives, list) and raw_negatives:
        for idx, neg in enumerate(raw_negatives[:8]):
            if isinstance(neg, dict) and float(neg.get("pitchMeanHz") or 0) > 0:
                n_res = _score_single_voiceprint_cluster(neg, candidate_sample, 72)
                n_pct = int(n_res.get("match_pct") or 0)
                if n_pct > best_neg_pct:
                    best_neg_pct = n_pct
                    best_neg_label = str(neg.get("label") or f"Background Voice {idx + 1}")
        final_res["negative_profile_max_match_pct"] = best_neg_pct
        final_res["negative_profile_label"] = best_neg_label
        owner_pct = int(final_res.get("match_pct") or 0)
        if best_neg_pct >= 78 and best_neg_pct >= owner_pct + 4 and owner_pct < 86:
            final_res["allowed"] = False
            final_res["verdict"] = "REJECTED_NEGATIVE_BACKGROUND_PROFILE"
            final_res["reason"] = (
                f"Background Voice Rejected: matched enrolled negative profile '{best_neg_label}' "
                f"({best_neg_pct}% vs owner {owner_pct}%)."
            )
    return final_res


def _compute_voice_range_summary(profile: Dict[str, Any]) -> Dict[str, Any]:
    """Computes the covered vocal pitch, VTL, noisy-condition & negative-profile summary."""
    all_clusters: List[Dict[str, Any]] = [profile]
    raw_vars = profile.get("variants")
    var_list = [v for v in raw_vars if isinstance(v, dict) and float(v.get("pitchMeanHz") or 0) > 0] if isinstance(raw_vars, list) else []
    all_clusters.extend(var_list)
    noisy_vars = [
        v for v in var_list
        if str(v.get("environment") or "").lower() == "noisy" or "noisy" in str(v.get("label") or "").lower()
    ]
    raw_negs = profile.get("negativeProfiles")
    neg_count = len([n for n in raw_negs if isinstance(n, dict)]) if isinstance(raw_negs, list) else 0
    pitches = [float(c.get("pitchMeanHz") or 0) for c in all_clusters if float(c.get("pitchMeanHz") or 0) > 0]
    vtls = [float(c.get("vtlCm") or 0) for c in all_clusters if float(c.get("vtlCm") or 0) > 0]
    return {
        "totalProfiles": len(all_clusters),
        "variantsCount": max(0, len(all_clusters) - 1),
        "noisyVariantsCount": len(noisy_vars),
        "negativeProfilesCount": neg_count,
        "noiseMode": str(profile.get("noiseMode") or "adaptive"),
        "hasAmbientNoiseProfile": isinstance(profile.get("ambientNoiseProfile"), dict),
        "minPitchHz": int(round(min(pitches))) if pitches else 0,
        "maxPitchHz": int(round(max(pitches))) if pitches else 0,
        "minVtlCm": round(min(vtls), 2) if vtls else 0.0,
        "maxVtlCm": round(max(vtls), 2) if vtls else 0.0,
    }


_VOICEPRINT_ANCHOR_KEYS = (
    "pitchMeanHz",
    "pitchStdHz",
    "pitchMinHz",
    "pitchMaxHz",
    "centroidMeanHz",
    "f1MeanHz",
    "f2MeanHz",
    "f3MeanHz",
    "vtlCm",
    "chestResonanceRatio",
    "rolloffMeanHz",
    "subBandVector",
    "strictnessThreshold",
)


def _build_enrolled_anchor(profile: Dict[str, Any]) -> Dict[str, Any]:
    """[MV-09] Builds an immutable baseline biometric anchor preventing long-term EMA drift."""
    anchor: Dict[str, Any] = {}
    for k in _VOICEPRINT_ANCHOR_KEYS:
        if k in profile:
            val = profile[k]
            anchor[k] = list(val) if isinstance(val, list) else val
    anchor.setdefault("pitchMeanHz", 135)
    anchor.setdefault("pitchStdHz", 15)
    anchor.setdefault("vtlCm", 17.0)
    anchor.setdefault("chestResonanceRatio", 1.35)
    anchor.setdefault("strictnessThreshold", 78)
    anchor["anchoredAt"] = str(profile.get("confirmedAt") or datetime.now().isoformat())
    return anchor


def auto_refine_voiceprint_profile(
    enrolled_profile: Dict[str, Any],
    observation: Dict[str, Any],
    learning_rate: float = 0.08,
    negative_feedback: bool = False,
) -> Dict[str, Any]:
    """
    [MV-09] Continuous Adaptive EMA Voiceprint Refinement Engine with immutable anchor drift clamps.
    """
    import math

    updated = dict(enrolled_profile)
    existing_anchor = enrolled_profile.get("enrolledAnchor")
    anchor = dict(existing_anchor) if isinstance(existing_anchor, dict) else _build_enrolled_anchor(enrolled_profile)
    updated["enrolledAnchor"] = anchor
    alpha = max(0.02, min(0.25, float(learning_rate)))

    if negative_feedback:
        cur_thresh = int(updated.get("strictnessThreshold") or 78)
        updated["strictnessThreshold"] = min(90, cur_thresh + 2)
        cur_std = float(updated.get("pitchStdHz") or 16.0)
        updated["pitchStdHz"] = round(max(10.0, cur_std * 0.92), 1)
        updated["negativeTightenCount"] = int(updated.get("negativeTightenCount") or 0) + 1
        updated["lastRefinedAt"] = datetime.now().isoformat()
        return updated

    obs_f0 = float(observation.get("pitchMeanHz") or observation.get("uttMeanPitch") or 0.0)
    base_f0 = float(updated.get("pitchMeanHz") or 135.0)
    if obs_f0 <= 0 or abs(obs_f0 - base_f0) > 28.0:
        return updated

    anchor_f0 = float(anchor.get("pitchMeanHz") or base_f0)
    next_f0 = (1.0 - alpha) * base_f0 + alpha * obs_f0
    next_f0 = max(anchor_f0 - 14.0, min(anchor_f0 + 14.0, next_f0))
    updated["pitchMeanHz"] = int(round(next_f0))

    cur_std = float(updated.get("pitchStdHz") or 16.0)
    obs_dev = abs(obs_f0 - base_f0)
    updated["pitchStdHz"] = int(round(max(11.0, min(20.0, (1.0 - alpha * 0.5) * cur_std + (alpha * 0.5) * max(11.0, obs_dev)))))

    for key, fallback in (
        ("centroidMeanHz", 1250),
        ("f1MeanHz", 490),
        ("f2MeanHz", 1480),
        ("f3MeanHz", 2580),
        ("rolloffMeanHz", 2350),
    ):
        obs_v = float(observation.get(key) or 0.0)
        base_v = float(updated.get(key) or fallback)
        if obs_v > 0:
            updated[key] = int(round((1.0 - alpha) * base_v + alpha * obs_v))

    anchor_vtl = float(anchor.get("vtlCm") or updated.get("vtlCm") or 17.0)
    obs_vtl = float(observation.get("vtlCm") or 0.0)
    base_vtl = float(updated.get("vtlCm") or 17.0)
    if obs_vtl > 0:
        next_vtl = (1.0 - alpha) * base_vtl + alpha * obs_vtl
        updated["vtlCm"] = round(max(anchor_vtl - 0.9, min(anchor_vtl + 0.9, next_vtl)), 2)

    anchor_chest = float(anchor.get("chestResonanceRatio") or updated.get("chestResonanceRatio") or 1.35)
    obs_chest = float(observation.get("chestResonanceRatio") or 0.0)
    base_chest = float(updated.get("chestResonanceRatio") or 1.35)
    if obs_chest > 0:
        next_chest = (1.0 - alpha) * base_chest + alpha * obs_chest
        updated["chestResonanceRatio"] = round(max(max(0.2, anchor_chest - 0.25), min(anchor_chest + 0.25, next_chest)), 2)

    obs_vec = observation.get("subBandVector")
    base_vec = updated.get("subBandVector")
    if isinstance(obs_vec, list) and len(obs_vec) == 8 and isinstance(base_vec, list) and len(base_vec) == 8:
        blended = [(1.0 - alpha) * float(b) + alpha * float(o) for b, o in zip(base_vec, obs_vec)]
        norm = math.sqrt(sum(x * x for x in blended)) or 1.0
        updated["subBandVector"] = [round(x / norm, 4) for x in blended]

    updated["autoRefinementCount"] = int(updated.get("autoRefinementCount") or 0) + 1
    updated["totalVerifiedFrames"] = int(updated.get("totalVerifiedFrames") or updated.get("samplesCount") or 60) + int(observation.get("samplesCount") or 12)
    updated["calibrationStandard"] = "NIST-5Phase-FineVector-v3"
    updated["lastRefinedAt"] = datetime.now().isoformat()
    return updated


# [JV-07] & [MV-05] Thread-safe In-Memory AES-256-GCM Voiceprint Profile & Sandbox History Memoization Cache
_VOICEPRINT_MEM_CACHE: Dict[str, Any] = {
    "profile_raw": None,
    "profile_parsed": None,
    "pending_raw": None,
    "pending_parsed": None,
    "history_raw": None,
    "history_parsed": None,
    "cache_hits": 0,
    "cache_misses": 0,
}


def _invalidate_voiceprint_mem_cache() -> None:
    """[JV-07] & [MV-05] Invalidates in-memory decrypted voiceprint cache on write/update/clear."""
    with _VOICEPRINT_CACHE_LOCK:
        _VOICEPRINT_MEM_CACHE["profile_raw"] = None
        _VOICEPRINT_MEM_CACHE["profile_parsed"] = None
        _VOICEPRINT_MEM_CACHE["pending_raw"] = None
        _VOICEPRINT_MEM_CACHE["pending_parsed"] = None
        _VOICEPRINT_MEM_CACHE["history_raw"] = None
        _VOICEPRINT_MEM_CACHE["history_parsed"] = None


def _get_cached_decrypted_voiceprint(db_inst: Any, setting_key: str = "jarvis_voiceprint_profile") -> Optional[Dict[str, Any]]:
    """[JV-07] & [MV-05] Thread-safely returns decrypted voiceprint dict from in-memory cache if raw ciphertext is unchanged."""
    if not db_inst or not hasattr(db_inst, "get_setting"):
        return None
    raw = db_inst.get_setting(setting_key, "")
    if not raw:
        return None
    raw_key = "profile_raw" if setting_key == "jarvis_voiceprint_profile" else "pending_raw"
    parsed_key = "profile_parsed" if setting_key == "jarvis_voiceprint_profile" else "pending_parsed"
    with _VOICEPRINT_CACHE_LOCK:
        if _VOICEPRINT_MEM_CACHE.get(raw_key) == raw and isinstance(_VOICEPRINT_MEM_CACHE.get(parsed_key), dict):
            _VOICEPRINT_MEM_CACHE["cache_hits"] = int(_VOICEPRINT_MEM_CACHE.get("cache_hits", 0)) + 1
            return dict(_VOICEPRINT_MEM_CACHE[parsed_key])
    try:
        from fleet.core.crypto_vault import decrypt_sensitive_text

        parsed = json.loads(decrypt_sensitive_text(str(raw)))
        if isinstance(parsed, dict):
            with _VOICEPRINT_CACHE_LOCK:
                _VOICEPRINT_MEM_CACHE[raw_key] = raw
                _VOICEPRINT_MEM_CACHE[parsed_key] = dict(parsed)
                _VOICEPRINT_MEM_CACHE["cache_misses"] = int(_VOICEPRINT_MEM_CACHE.get("cache_misses", 0)) + 1
            return parsed
    except Exception:
        pass
    return None


def _load_voiceprint_sandbox_history(db_inst: Any) -> List[Dict[str, Any]]:
    if not db_inst or not hasattr(db_inst, "get_setting"):
        return []
    raw = db_inst.get_setting("jarvis_voiceprint_sandbox_history", "")
    if not raw:
        return []
    with _VOICEPRINT_CACHE_LOCK:
        if _VOICEPRINT_MEM_CACHE.get("history_raw") == raw and isinstance(_VOICEPRINT_MEM_CACHE.get("history_parsed"), list):
            _VOICEPRINT_MEM_CACHE["cache_hits"] = int(_VOICEPRINT_MEM_CACHE.get("cache_hits", 0)) + 1
            return list(_VOICEPRINT_MEM_CACHE["history_parsed"])
    try:
        from fleet.core.crypto_vault import decrypt_sensitive_text

        parsed = json.loads(decrypt_sensitive_text(str(raw)))
        if isinstance(parsed, list):
            with _VOICEPRINT_CACHE_LOCK:
                _VOICEPRINT_MEM_CACHE["history_raw"] = raw
                _VOICEPRINT_MEM_CACHE["history_parsed"] = list(parsed)
                _VOICEPRINT_MEM_CACHE["cache_misses"] = int(_VOICEPRINT_MEM_CACHE.get("cache_misses", 0)) + 1
            return parsed
        return []
    except Exception:
        return []


def _compute_sandbox_accuracy_metrics(history: List[Dict[str, Any]]) -> Dict[str, Any]:
    total = len(history)
    if total == 0:
        return {
            "total_tests": 0,
            "owner_matches": 0,
            "impostor_rejections": 0,
            "owner_acceptance_rate_pct": 100,
            "impostor_rejection_rate_pct": 100,
            "overall_accuracy_pct": 100,
        }
    owner_trials = [h for h in history if h.get("expected_role") in ("owner", None)]
    impostor_trials = [h for h in history if h.get("expected_role") in ("child", "impostor", "other")]
    owner_ok = sum(1 for h in owner_trials if h.get("allowed") is True)
    impostor_ok = sum(1 for h in impostor_trials if h.get("allowed") is False)
    correct_total = sum(
        1
        for h in history
        if (h.get("expected_role") in ("child", "impostor", "other") and h.get("allowed") is False)
        or (h.get("expected_role") in ("owner", None) and h.get("allowed") is True)
    )
    return {
        "total_tests": total,
        "owner_matches": sum(1 for h in history if h.get("allowed") is True),
        "impostor_rejections": sum(1 for h in history if h.get("allowed") is False),
        "owner_acceptance_rate_pct": int(round((owner_ok / len(owner_trials)) * 100)) if owner_trials else 100,
        "impostor_rejection_rate_pct": int(round((impostor_ok / len(impostor_trials)) * 100)) if impostor_trials else 100,
        "overall_accuracy_pct": int(round((correct_total / total) * 100)),
    }


@router.get("/api/voice/voiceprint")
def get_voiceprint_profile_endpoint(handler: Any, parsed_url: urllib.parse.ParseResult):
    """Returns the user's enrolled biometric speaker voiceprint profile, 5-phase script, and sandbox accuracy metrics."""
    db_inst = getattr(srv, "db", None)
    qs = urllib.parse.parse_qs(parsed_url.query or "") if parsed_url else {}
    include_audio_raw = str((qs.get("include_audio") or ["1"])[0] or "1").strip().lower()
    include_audio = include_audio_raw not in ("0", "false", "no")

    profile = _get_cached_decrypted_voiceprint(db_inst, "jarvis_voiceprint_profile")
    pending_profile = _get_cached_decrypted_voiceprint(db_inst, "jarvis_voiceprint_pending")

    audio_rec = _load_voiceprint_audio_record()
    if not profile and isinstance(audio_rec.get("profile"), dict) and not audio_rec.get("staged"):
        profile = audio_rec.get("profile")
    has_audio = bool(audio_rec.get("audio_data_url"))
    wake_word = "Mahadev"
    speech_rate = ""
    if db_inst and hasattr(db_inst, "get_setting"):
        wake_word = db_inst.get_setting("voice_wake_word", "Mahadev") or "Mahadev"
        speech_rate = db_inst.get_setting("voice_speech_rate", "") or ""
    sandbox_history = _load_voiceprint_sandbox_history(db_inst)
    sandbox_metrics = _compute_sandbox_accuracy_metrics(sandbox_history)
    handler._send_json(
        {
            "status": "ok",
            "enrolled": bool(profile),
            "voiceprint": profile,
            "profile": profile,
            "pending_profile": pending_profile,
            "awaiting_confirmation": bool(pending_profile),
            "audio_saved": has_audio,
            "audio_file": audio_rec.get("audio_file", ""),
            "audio_url": "/api/voice/voiceprint/audio" if has_audio else "",
            "audio_data_url": audio_rec.get("audio_data_url", "") if include_audio else "",
            "wake_word": wake_word,
            "speech_rate": speech_rate,
            "recommended_duration_sec": 60,
            "supported_durations_sec": [10, 12, 15, 20, 25, 30, 45, 60],
            "sandbox_history": sandbox_history[:15],
            "sandbox_metrics": sandbox_metrics,
            "noise_mode": str((profile or {}).get("noiseMode") or "adaptive"),
            "ambient_noise_profile": (profile or {}).get("ambientNoiseProfile"),
            "negative_profiles": (profile or {}).get("negativeProfiles") or [],
            "noisy_training_script": {
                "standard": "Multi-Condition 6-Hazard Acoustic Calibration (RNNoise / WebRTC / pVAD / SpeechBrain)",
                "stage_1_ambient_sec": 3,
                "stage_2_owner_sec": 12,
                "scenarios": [
                    {"id": "multi_talker", "label": "Background Voices / Shouting"},
                    {"id": "motor_hum", "label": "Running Motor / Fan / AC Hum"},
                    {"id": "grinder_machinery", "label": "Kitchen Grinder / Mixer / Vacuum"},
                    {"id": "wind_gust", "label": "Wind Blowing / Outdoor Gusts"},
                    {"id": "rain_broadband", "label": "Heavy Rain / Water / Thunder"},
                    {"id": "extreme_mixed", "label": "Extreme Mixed Noise (All Hazards)"},
                ],
                "prompts": [
                    f"{wake_word}, check my action items and daily briefing right now.",
                    f"{wake_word}, what model and thinking effort am I using today?",
                    f"{wake_word}, log a glass of water and keep listening over background noise.",
                ],
            },
            "calibration_script": {
                "standard": "NIST-SRE / IEEE 5-Phase High-Precision Multi-Variation Speaker Calibration",
                "phases": [
                    {
                        "phase": 1,
                        "window": "0s – 12s",
                        "focus": "Wake Word, Deep Chest Resonance & Nasal Attack (85–180 Hz)",
                        "text": f"{wake_word}, lock my personal biometric voiceprint and verify my deep chest resonance.",
                    },
                    {
                        "phase": 2,
                        "window": "12s – 24s",
                        "focus": "Rising Question Inflection & Upper Pitch Ceiling (F0 Dynamic Envelope)",
                        "text": "Can you hear my voice clearly right now? What are my top priority action items and readiness score today?",
                    },
                    {
                        "phase": 3,
                        "window": "24s – 36s",
                        "focus": "Full Cardinal Vowel Triangle & Sibilant Fricatives (F1/F2/F3 & Vocal Tract Length)",
                        "text": "Blue ocean, bright morning sun, fresh green smoothie, warm golden light, and zero cloud data.",
                    },
                    {
                        "phase": 4,
                        "window": "36s – 48s",
                        "focus": "Rapid Numerals, Plosives & Cadence Variation (Dynamic Articulation)",
                        "text": "Count one, two, three, five, seven, nine, zero — close item number four and log two fifty milliliters of water.",
                    },
                    {
                        "phase": 5,
                        "window": "48s – 60s",
                        "focus": "Soft-to-Firm Projection & Declarative Glottal Closure (SNR Floor & Timbre Lock)",
                        "text": f"Speaking softly first, then firm and clear: only my voice commands this fleet. Har Har {wake_word}.",
                    },
                ],
            },
        }
    )


@router.get("/api/voice/voiceprint/audio")
def get_voiceprint_audio_replay_endpoint(handler: Any, parsed_url: urllib.parse.ParseResult):
    """Streams or returns the saved voiceprint audio sample for replay."""
    import base64

    audio_rec = _load_voiceprint_audio_record()
    data_url = str(audio_rec.get("audio_data_url") or "")
    qs = urllib.parse.parse_qs(parsed_url.query or "")
    if qs.get("format", [""])[0] == "json" or not hasattr(handler, "send_response") or not hasattr(handler, "wfile"):
        handler._send_json(
            {
                "status": "ok" if data_url else "not_found",
                "audio_saved": bool(data_url),
                "audio_file": audio_rec.get("audio_file", ""),
                "mime_type": audio_rec.get("mime_type", "audio/wav"),
                "audio_data_url": data_url,
            }
        )
        return

    if not data_url:
        handler._send_json({"status": "not_found", "message": "No recorded voiceprint audio sample found."}, status=404)
        return

    _, _, b64_payload = data_url.partition(",")
    try:
        raw_bytes = base64.b64decode(b64_payload)
    except Exception:
        raw_bytes = b""

    mime_type = str(audio_rec.get("mime_type") or "audio/wav")
    handler.send_response(200)
    handler.send_header("Content-Type", mime_type)
    handler.send_header("Content-Length", str(len(raw_bytes)))
    handler.send_header("X-Content-Type-Options", "nosniff")
    handler.send_header("Cache-Control", "no-store")
    handler.end_headers()
    handler.wfile.write(raw_bytes)


@router.post("/api/voice/voiceprint")
def save_voiceprint_profile_endpoint(handler: Any, body: Dict[str, Any]):
    """
    Stages a recorded voiceprint audio file for replay & user confirmation (`stage_only: True`),
    or confirms & enrolls the biometric speaker voiceprint profile (`confirmed: True`).
    """
    payload = body if isinstance(body, dict) else {}
    db_inst = getattr(srv, "db", None)
    paths = _get_voiceprint_storage_paths()

    if payload.get("clear"):
        _invalidate_voiceprint_mem_cache()
        if db_inst and hasattr(db_inst, "set_setting"):
            db_inst.set_setting("jarvis_voiceprint_profile", "")
            db_inst.set_setting("jarvis_voiceprint_pending", "")
        for p in (paths["vault_json"], paths["wav_file"], paths["webm_file"]):
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
        handler._send_json({"status": "cleared", "enrolled": False, "voiceprint": None, "profile": None, "audio_saved": False})
        return

    if payload.get("cancel_pending"):
        _invalidate_voiceprint_mem_cache()
        if db_inst and hasattr(db_inst, "set_setting"):
            db_inst.set_setting("jarvis_voiceprint_pending", "")
        handler._send_json({"status": "pending_cancelled", "awaiting_confirmation": False})
        return

    if payload.get("add_variant"):
        existing_profile = _get_cached_decrypted_voiceprint(db_inst, "jarvis_voiceprint_profile")
        if not existing_profile:
            audio_rec = _load_voiceprint_audio_record()
            if isinstance(audio_rec.get("profile"), dict):
                existing_profile = dict(audio_rec["profile"])
        if not existing_profile:
            handler._send_json(
                {"status": "not_enrolled", "enrolled": False, "message": "Enroll your primary voiceprint first before adding voice variants."},
                status=400,
            )
            return

        raw_var_candidate = payload.get("variant")
        if not isinstance(raw_var_candidate, dict):
            raw_var_candidate = payload.get("profile")
        raw_var: Dict[str, Any] = dict(raw_var_candidate) if isinstance(raw_var_candidate, dict) else {}
        pitch_val = float(raw_var.get("pitchMeanHz") or 0.0)
        if pitch_val < 55.0 or pitch_val > 420.0:
            handler._send_json(
                {"status": "error", "message": "Invalid voice variant sample: clear voiced pitch (F0) is required."},
                status=400,
            )
            return

        label = str(payload.get("label") or raw_var.get("label") or "Alternate Voice").strip()[:60] or "Alternate Voice"
        clean_var: Dict[str, Any] = {
            k: v for k, v in raw_var.items()
            if k not in ("audio_data_url", "variants", "enrolledAnchor", "add_variant", "remove_variant_id")
        }
        clean_var["id"] = str(raw_var.get("id") or f"vp_var_{int(datetime.now().timestamp() * 1000)}")
        clean_var["label"] = label
        clean_var["environment"] = str(payload.get("environment") or raw_var.get("environment") or ("noisy" if "noisy" in label.lower() else "standard")).strip().lower()
        clean_var["addedAt"] = datetime.now().isoformat()

        updated = dict(existing_profile)
        if isinstance(payload.get("ambient_noise_profile"), dict):
            updated["ambientNoiseProfile"] = dict(payload["ambient_noise_profile"])
        if payload.get("noise_mode") in ("quiet", "adaptive", "noisy", "extreme"):
            updated["noiseMode"] = str(payload["noise_mode"])
        variants_list = [dict(v) for v in (updated.get("variants") or []) if isinstance(v, dict)]
        # Update existing variant with identical label (case-insensitive) or append up to 12 owner voice states
        replaced = False
        for i, v in enumerate(variants_list):
            if str(v.get("label") or "").strip().lower() == label.lower():
                clean_var["id"] = str(v.get("id") or clean_var["id"])
                variants_list[i] = clean_var
                replaced = True
                break
        if not replaced:
            if len(variants_list) >= 12:
                variants_list.pop(0)
            variants_list.append(clean_var)

        updated["variants"] = variants_list
        updated["voiceRangeSummary"] = _compute_voice_range_summary(updated)
        if db_inst and hasattr(db_inst, "set_setting"):
            from fleet.core.crypto_vault import encrypt_aes256_gcm
            enc_val = encrypt_aes256_gcm(json.dumps(updated))
            db_inst.set_setting("jarvis_voiceprint_profile", enc_val)
            with _VOICEPRINT_CACHE_LOCK:
                _VOICEPRINT_MEM_CACHE["profile_raw"] = enc_val
                _VOICEPRINT_MEM_CACHE["profile_parsed"] = dict(updated)
        handler._send_json(
            {
                "status": "variant_added",
                "enrolled": True,
                "variant": clean_var,
                "variants_count": len(variants_list),
                "voice_range": updated["voiceRangeSummary"],
                "voiceprint": updated,
                "profile": updated,
            }
        )
        return

    if payload.get("remove_variant_id"):
        target_vid = str(payload.get("remove_variant_id") or "").strip()
        existing_profile = _get_cached_decrypted_voiceprint(db_inst, "jarvis_voiceprint_profile")
        if not existing_profile:
            handler._send_json({"status": "not_enrolled", "enrolled": False}, status=400)
            return
        updated = dict(existing_profile)
        orig_vars = [dict(v) for v in (updated.get("variants") or []) if isinstance(v, dict)]
        new_vars = [v for v in orig_vars if str(v.get("id") or "") != target_vid]
        updated["variants"] = new_vars
        updated["voiceRangeSummary"] = _compute_voice_range_summary(updated)
        if db_inst and hasattr(db_inst, "set_setting"):
            from fleet.core.crypto_vault import encrypt_aes256_gcm
            enc_val = encrypt_aes256_gcm(json.dumps(updated))
            db_inst.set_setting("jarvis_voiceprint_profile", enc_val)
            with _VOICEPRINT_CACHE_LOCK:
                _VOICEPRINT_MEM_CACHE["profile_raw"] = enc_val
                _VOICEPRINT_MEM_CACHE["profile_parsed"] = dict(updated)
        handler._send_json(
            {
                "status": "variant_removed",
                "enrolled": True,
                "removed_id": target_vid,
                "variants_count": len(new_vars),
                "voice_range": updated["voiceRangeSummary"],
                "voiceprint": updated,
                "profile": updated,
            }
        )
        return

    if payload.get("add_negative_profile"):
        existing_profile = _get_cached_decrypted_voiceprint(db_inst, "jarvis_voiceprint_profile")
        if not existing_profile:
            audio_rec = _load_voiceprint_audio_record()
            if isinstance(audio_rec.get("profile"), dict):
                existing_profile = dict(audio_rec["profile"])
        if not existing_profile:
            handler._send_json(
                {"status": "not_enrolled", "enrolled": False, "message": "Enroll your primary voiceprint first before adding background voice rejection profiles."},
                status=400,
            )
            return
        raw_neg_cand = payload.get("negative_profile") or payload.get("sample") or payload.get("profile")
        raw_neg: Dict[str, Any] = dict(raw_neg_cand) if isinstance(raw_neg_cand, dict) else {}
        neg_label = str(payload.get("label") or raw_neg.get("label") or "Background Voice / TV").strip()[:60] or "Background Voice / TV"
        clean_neg: Dict[str, Any] = {
            k: v for k, v in raw_neg.items()
            if k not in ("audio_data_url", "variants", "negativeProfiles", "enrolledAnchor")
        }
        clean_neg["id"] = str(raw_neg.get("id") or f"vp_neg_{int(datetime.now().timestamp() * 1000)}")
        clean_neg["label"] = neg_label
        clean_neg["addedAt"] = datetime.now().isoformat()

        updated = dict(existing_profile)
        neg_list = [dict(n) for n in (updated.get("negativeProfiles") or []) if isinstance(n, dict)]
        replaced_neg = False
        for i, n in enumerate(neg_list):
            if str(n.get("label") or "").strip().lower() == neg_label.lower():
                clean_neg["id"] = str(n.get("id") or clean_neg["id"])
                neg_list[i] = clean_neg
                replaced_neg = True
                break
        if not replaced_neg:
            if len(neg_list) >= 8:
                neg_list.pop(0)
            neg_list.append(clean_neg)
        updated["negativeProfiles"] = neg_list
        if isinstance(payload.get("ambient_noise_profile"), dict):
            updated["ambientNoiseProfile"] = dict(payload["ambient_noise_profile"])
        updated["voiceRangeSummary"] = _compute_voice_range_summary(updated)
        if db_inst and hasattr(db_inst, "set_setting"):
            from fleet.core.crypto_vault import encrypt_aes256_gcm
            enc_val = encrypt_aes256_gcm(json.dumps(updated))
            db_inst.set_setting("jarvis_voiceprint_profile", enc_val)
            with _VOICEPRINT_CACHE_LOCK:
                _VOICEPRINT_MEM_CACHE["profile_raw"] = enc_val
                _VOICEPRINT_MEM_CACHE["profile_parsed"] = dict(updated)
        handler._send_json(
            {
                "status": "negative_profile_added",
                "enrolled": True,
                "negative_profile": clean_neg,
                "negative_profiles_count": len(neg_list),
                "voice_range": updated["voiceRangeSummary"],
                "voiceprint": updated,
                "profile": updated,
            }
        )
        return

    if payload.get("remove_negative_profile_id"):
        target_nid = str(payload.get("remove_negative_profile_id") or "").strip()
        existing_profile = _get_cached_decrypted_voiceprint(db_inst, "jarvis_voiceprint_profile")
        if not existing_profile:
            handler._send_json({"status": "not_enrolled", "enrolled": False}, status=400)
            return
        updated = dict(existing_profile)
        orig_negs = [dict(n) for n in (updated.get("negativeProfiles") or []) if isinstance(n, dict)]
        new_negs = [n for n in orig_negs if str(n.get("id") or "") != target_nid]
        updated["negativeProfiles"] = new_negs
        updated["voiceRangeSummary"] = _compute_voice_range_summary(updated)
        if db_inst and hasattr(db_inst, "set_setting"):
            from fleet.core.crypto_vault import encrypt_aes256_gcm
            enc_val = encrypt_aes256_gcm(json.dumps(updated))
            db_inst.set_setting("jarvis_voiceprint_profile", enc_val)
            with _VOICEPRINT_CACHE_LOCK:
                _VOICEPRINT_MEM_CACHE["profile_raw"] = enc_val
                _VOICEPRINT_MEM_CACHE["profile_parsed"] = dict(updated)
        handler._send_json(
            {
                "status": "negative_profile_removed",
                "enrolled": True,
                "removed_id": target_nid,
                "negative_profiles_count": len(new_negs),
                "voice_range": updated["voiceRangeSummary"],
                "voiceprint": updated,
                "profile": updated,
            }
        )
        return

    if payload.get("save_noise_profile"):
        existing_profile = _get_cached_decrypted_voiceprint(db_inst, "jarvis_voiceprint_profile")
        updated = dict(existing_profile) if isinstance(existing_profile, dict) else {}
        nm = str(payload.get("noise_mode") or updated.get("noiseMode") or "adaptive").strip().lower()
        if nm not in ("quiet", "adaptive", "noisy", "extreme"):
            nm = "adaptive"
        updated["noiseMode"] = nm
        if isinstance(payload.get("ambient_noise_profile"), dict):
            updated["ambientNoiseProfile"] = dict(payload["ambient_noise_profile"])
        if updated.get("pitchMeanHz"):
            updated["voiceRangeSummary"] = _compute_voice_range_summary(updated)
            if db_inst and hasattr(db_inst, "set_setting"):
                from fleet.core.crypto_vault import encrypt_aes256_gcm
                enc_val = encrypt_aes256_gcm(json.dumps(updated))
                db_inst.set_setting("jarvis_voiceprint_profile", enc_val)
                with _VOICEPRINT_CACHE_LOCK:
                    _VOICEPRINT_MEM_CACHE["profile_raw"] = enc_val
                    _VOICEPRINT_MEM_CACHE["profile_parsed"] = dict(updated)
        elif db_inst and hasattr(db_inst, "set_setting"):
            db_inst.set_setting("voice_noise_mode", nm)
        handler._send_json(
            {
                "status": "noise_profile_saved",
                "noise_mode": nm,
                "ambient_noise_profile": updated.get("ambientNoiseProfile"),
                "profile": updated if updated.get("pitchMeanHz") else None,
            }
        )
        return

    if payload.get("reset_to_anchor"):
        existing_profile = _get_cached_decrypted_voiceprint(db_inst, "jarvis_voiceprint_profile")
        if not existing_profile:
            handler._send_json({"status": "not_enrolled", "enrolled": False}, status=400)
            return
        anchor = existing_profile.get("enrolledAnchor")
        if not isinstance(anchor, dict) or not anchor.get("pitchMeanHz"):
            anchor = _build_enrolled_anchor(existing_profile)
        restored = dict(existing_profile)
        for k in _VOICEPRINT_ANCHOR_KEYS:
            if k in anchor:
                restored[k] = list(anchor[k]) if isinstance(anchor[k], list) else anchor[k]
        restored["enrolledAnchor"] = dict(anchor)
        restored["autoRefinementCount"] = 0
        restored["negativeTightenCount"] = 0
        restored["resetToAnchorAt"] = datetime.now().isoformat()
        if db_inst and hasattr(db_inst, "set_setting"):
            from fleet.core.crypto_vault import encrypt_aes256_gcm

            enc_val = encrypt_aes256_gcm(json.dumps(restored))
            db_inst.set_setting("jarvis_voiceprint_profile", enc_val)
            with _VOICEPRINT_CACHE_LOCK:
                _VOICEPRINT_MEM_CACHE["profile_raw"] = enc_val
                _VOICEPRINT_MEM_CACHE["profile_parsed"] = dict(restored)
        handler._send_json(
            {
                "status": "reset_to_anchor",
                "enrolled": True,
                "voiceprint": restored,
                "profile": restored,
                "strictness_threshold": int(restored.get("strictnessThreshold") or 78),
            }
        )
        return

    if payload.get("auto_refine") or payload.get("negative_tighten"):
        existing_profile = _get_cached_decrypted_voiceprint(db_inst, "jarvis_voiceprint_profile")
        if not existing_profile:
            audio_rec = _load_voiceprint_audio_record()
            if isinstance(audio_rec.get("profile"), dict):
                existing_profile = dict(audio_rec["profile"])
        if not existing_profile:
            handler._send_json({"status": "not_enrolled", "enrolled": False}, status=400)
            return

        raw_obs = payload.get("observation")
        raw_prof = payload.get("profile")
        obs: Dict[str, Any] = (
            dict(raw_obs)
            if isinstance(raw_obs, dict)
            else (dict(raw_prof) if isinstance(raw_prof, dict) else dict(payload))
        )
        refined_vp = auto_refine_voiceprint_profile(
            enrolled_profile=existing_profile,
            observation=obs,
            learning_rate=float(payload.get("learning_rate") or 0.08),
            negative_feedback=bool(payload.get("negative_tighten", False)),
        )
        if db_inst and hasattr(db_inst, "set_setting"):
            from fleet.core.crypto_vault import encrypt_aes256_gcm

            enc_val = encrypt_aes256_gcm(json.dumps(refined_vp))
            db_inst.set_setting("jarvis_voiceprint_profile", enc_val)
            with _VOICEPRINT_CACHE_LOCK:
                _VOICEPRINT_MEM_CACHE["profile_raw"] = enc_val
                _VOICEPRINT_MEM_CACHE["profile_parsed"] = dict(refined_vp)
        handler._send_json(
            {
                "status": "auto_refined" if not payload.get("negative_tighten") else "boundary_tightened",
                "enrolled": True,
                "voiceprint": refined_vp,
                "profile": refined_vp,
                "auto_refinement_count": int(refined_vp.get("autoRefinementCount") or 0),
                "strictness_threshold": int(refined_vp.get("strictnessThreshold") or 78),
            }
        )
        return

    raw_vp = (
        payload.get("profile")
        if isinstance(payload.get("profile"), dict)
        else (payload.get("voiceprint") if isinstance(payload.get("voiceprint"), dict) else dict(payload))
    )
    # Strip large audio payload out of the lightweight profile dict itself
    vp: Dict[str, Any] = {
        k: v for k, v in (raw_vp if isinstance(raw_vp, dict) else {}).items()
        if k not in ("audio_data_url", "stage_only", "confirmed", "clear", "cancel_pending", "auto_refine", "negative_tighten", "reset_to_anchor")
    }

    audio_data_url = str(payload.get("audio_data_url") or "")
    stage_only = bool(payload.get("stage_only", False))

    audio_meta: Dict[str, Any] = {"audio_saved": False, "audio_file": ""}
    if audio_data_url:
        audio_meta = _save_voiceprint_audio_data_url(audio_data_url, profile=vp, staged=stage_only)
        if audio_meta.get("error"):
            handler._send_json(
                {"status": "error", "message": audio_meta["error"], "audio_saved": False},
                status=int(audio_meta.get("status_code") or 400),
            )
            return
    else:
        existing_rec = _load_voiceprint_audio_record()
        if existing_rec.get("audio_data_url"):
            audio_meta = {
                "audio_saved": True,
                "audio_file": existing_rec.get("audio_file", "fleet/data/user/voiceprint_sample.wav"),
            }
            if not stage_only and existing_rec.get("staged"):
                existing_rec["staged"] = False
                existing_rec["profile"] = vp
                try:
                    from fleet.core.crypto_vault import write_encrypted_json_file

                    with _VOICEPRINT_CACHE_LOCK:
                        write_encrypted_json_file(paths["vault_json"], existing_rec)
                except Exception:
                    pass

    if audio_meta.get("audio_saved"):
        vp["hasAudioReplay"] = True
        vp["audioFile"] = audio_meta.get("audio_file", "fleet/data/user/voiceprint_sample.wav")

    if stage_only:
        if db_inst and hasattr(db_inst, "set_setting"):
            from fleet.core.crypto_vault import encrypt_aes256_gcm
            enc_pending = encrypt_aes256_gcm(json.dumps(vp))
            db_inst.set_setting("jarvis_voiceprint_pending", enc_pending)
            with _VOICEPRINT_CACHE_LOCK:
                _VOICEPRINT_MEM_CACHE["pending_raw"] = enc_pending
                _VOICEPRINT_MEM_CACHE["pending_parsed"] = dict(vp)
        existing_enrolled = False
        if db_inst and hasattr(db_inst, "get_setting"):
            existing_enrolled = bool(db_inst.get_setting("jarvis_voiceprint_profile", ""))
        handler._send_json(
            {
                "status": "staged_awaiting_confirmation",
                "staged": True,
                "confirmed": False,
                "awaiting_confirmation": True,
                "enrolled": existing_enrolled,
                "pending_profile": vp,
                "audio_saved": bool(audio_meta.get("audio_saved")),
                "audio_file": audio_meta.get("audio_file", ""),
                "audio_url": "/api/voice/voiceprint/audio" if audio_meta.get("audio_saved") else "",
            }
        )
        return

    # Preserve existing saved owner voice variants when re-calibrating primary baseline (unless explicitly overwritten)
    if "variants" not in vp:
        prev_prof = _get_cached_decrypted_voiceprint(db_inst, "jarvis_voiceprint_profile")
        if isinstance(prev_prof, dict) and isinstance(prev_prof.get("variants"), list) and prev_prof["variants"]:
            vp["variants"] = list(prev_prof["variants"])
    vp["voiceRangeSummary"] = _compute_voice_range_summary(vp)
    # [MV-09] Stamp immutable baseline anchor whenever an enrollment is confirmed
    vp["enrolledAnchor"] = _build_enrolled_anchor(vp)
    if db_inst and hasattr(db_inst, "set_setting"):
        from fleet.core.crypto_vault import encrypt_aes256_gcm
        enc_prof = encrypt_aes256_gcm(json.dumps(vp))
        db_inst.set_setting("jarvis_voiceprint_profile", enc_prof)
        db_inst.set_setting("jarvis_voiceprint_pending", "")
        with _VOICEPRINT_CACHE_LOCK:
            _VOICEPRINT_MEM_CACHE["profile_raw"] = enc_prof
            _VOICEPRINT_MEM_CACHE["profile_parsed"] = dict(vp)
            _VOICEPRINT_MEM_CACHE["pending_raw"] = None
            _VOICEPRINT_MEM_CACHE["pending_parsed"] = None
    handler._send_json(
        {
            "status": "ok",
            "confirmed": True,
            "awaiting_confirmation": False,
            "enrolled": True,
            "voiceprint": vp,
            "profile": vp,
            "audio_saved": bool(audio_meta.get("audio_saved")),
            "audio_file": audio_meta.get("audio_file", ""),
            "audio_url": "/api/voice/voiceprint/audio" if audio_meta.get("audio_saved") else "",
        }
    )


post_voiceprint_profile_endpoint = save_voiceprint_profile_endpoint


@router.post("/api/voice/voiceprint/verify")
def post_verify_voiceprint_sandbox_endpoint(handler: Any, body: Dict[str, Any]):
    """
    Evaluates a live or simulated speaker sample against the enrolled 12-D biometric voiceprint,
    records the trial in the local AES-256-GCM encrypted Sandbox log, and optionally auto-refines
    the voiceprint when a high-confidence owner sample is verified.
    """
    payload = body if isinstance(body, dict) else {}
    db_inst = getattr(srv, "db", None)
    from fleet.core.crypto_vault import decrypt_sensitive_text, encrypt_aes256_gcm

    if payload.get("clear_history"):
        with _VOICEPRINT_CACHE_LOCK:
            _VOICEPRINT_MEM_CACHE["history_raw"] = None
            _VOICEPRINT_MEM_CACHE["history_parsed"] = None
        if db_inst and hasattr(db_inst, "set_setting"):
            db_inst.set_setting("jarvis_voiceprint_sandbox_history", "")
        handler._send_json(
            {
                "status": "cleared",
                "sandbox_history": [],
                "sandbox_metrics": _compute_sandbox_accuracy_metrics([]),
            }
        )
        return

    enrolled_profile = payload.get("enrolled_profile") if isinstance(payload.get("enrolled_profile"), dict) else None
    if not enrolled_profile:
        enrolled_profile = _get_cached_decrypted_voiceprint(db_inst, "jarvis_voiceprint_profile")
    if not enrolled_profile:
        audio_rec = _load_voiceprint_audio_record()
        if isinstance(audio_rec.get("profile"), dict):
            enrolled_profile = dict(audio_rec["profile"])

    if payload.get("update_settings_only"):
        if not enrolled_profile:
            enrolled_profile = {
                "pitchMeanHz": 134,
                "pitchStdHz": 14,
                "centroidMeanHz": 1240,
                "f1MeanHz": 485,
                "f2MeanHz": 1475,
                "f3MeanHz": 2560,
                "vtlCm": 17.1,
                "chestResonanceRatio": 1.42,
                "rolloffMeanHz": 2320,
                "subBandVector": [0.42, 0.48, 0.39, 0.35, 0.31, 0.28, 0.22, 0.16],
                "strictnessThreshold": 78,
                "autoRefineEnabled": True,
                "autoRefinementCount": 0,
            }
        if "strictness_threshold" in payload or "strictnessThreshold" in payload:
            thr_v = int(payload.get("strictness_threshold") or payload.get("strictnessThreshold") or 78)
            enrolled_profile["strictnessThreshold"] = max(65, min(92, thr_v))
        if "auto_refine_enabled" in payload or "autoRefineEnabled" in payload:
            ar_val = payload.get("auto_refine_enabled") if "auto_refine_enabled" in payload else payload.get("autoRefineEnabled")
            enrolled_profile["autoRefineEnabled"] = bool(ar_val)
        if db_inst and hasattr(db_inst, "set_setting"):
            enc_upd = encrypt_aes256_gcm(json.dumps(enrolled_profile))
            db_inst.set_setting("jarvis_voiceprint_profile", enc_upd)
            with _VOICEPRINT_CACHE_LOCK:
                _VOICEPRINT_MEM_CACHE["profile_raw"] = enc_upd
                _VOICEPRINT_MEM_CACHE["profile_parsed"] = dict(enrolled_profile)
        handler._send_json(
            {
                "status": "settings_updated",
                "profile": enrolled_profile,
                "strictness_threshold": int(enrolled_profile.get("strictnessThreshold") or 78),
                "auto_refine_enabled": bool(enrolled_profile.get("autoRefineEnabled", True)),
            }
        )
        return

    if not enrolled_profile:
        enrolled_profile = {
            "pitchMeanHz": 134,
            "pitchStdHz": 14,
            "centroidMeanHz": 1240,
            "f1MeanHz": 485,
            "f2MeanHz": 1475,
            "f3MeanHz": 2560,
            "vtlCm": 17.1,
            "chestResonanceRatio": 1.42,
            "rolloffMeanHz": 2320,
            "subBandVector": [0.42, 0.48, 0.39, 0.35, 0.31, 0.28, 0.22, 0.16],
            "strictnessThreshold": 78,
            "autoRefineEnabled": True,
            "autoRefinementCount": 0,
        }

    raw_cand = payload.get("candidate")
    raw_samp = payload.get("sample")
    candidate: Dict[str, Any] = (
        dict(raw_cand)
        if isinstance(raw_cand, dict)
        else (dict(raw_samp) if isinstance(raw_samp, dict) else dict(payload))
    )
    thr_override = payload.get("strictness_threshold") or payload.get("strictnessThreshold")
    threshold = int(thr_override) if thr_override is not None else int(enrolled_profile.get("strictnessThreshold") or 78)

    result = evaluate_speaker_biometric_match(
        enrolled_profile=enrolled_profile,
        candidate_sample=candidate,
        strictness_threshold=threshold,
    )

    expected_role = str(payload.get("expected_role") or ("child" if result.get("is_child_or_octave_impostor") else "owner")).lower()
    label = str(payload.get("label") or "Sandbox Verification Test")

    auto_refined = False
    if (
        bool(payload.get("auto_refine_if_matched", False))
        and bool(enrolled_profile.get("autoRefineEnabled", True))
        and result.get("allowed") is True
        and int(result.get("match_pct") or 0) >= max(82, threshold)
        and expected_role == "owner"
    ):
        enrolled_profile = auto_refine_voiceprint_profile(
            enrolled_profile=enrolled_profile,
            observation=candidate,
            learning_rate=0.08,
            negative_feedback=False,
        )
        auto_refined = True
        if db_inst and hasattr(db_inst, "set_setting"):
            enc_ref = encrypt_aes256_gcm(json.dumps(enrolled_profile))
            db_inst.set_setting("jarvis_voiceprint_profile", enc_ref)
            with _VOICEPRINT_CACHE_LOCK:
                _VOICEPRINT_MEM_CACHE["profile_raw"] = enc_ref
                _VOICEPRINT_MEM_CACHE["profile_parsed"] = dict(enrolled_profile)

    history = _load_voiceprint_sandbox_history(db_inst)
    trial_entry = {
        "timestamp": datetime.now().isoformat(),
        "label": label,
        "expected_role": expected_role,
        "allowed": bool(result.get("allowed")),
        "verdict": result.get("verdict"),
        "match_pct": int(result.get("match_pct") or 0),
        "threshold_pct": int(result.get("threshold_pct") or threshold),
        "is_child_or_octave_impostor": bool(result.get("is_child_or_octave_impostor")),
        "auto_refined": auto_refined,
        "breakdown": result.get("breakdown", {}),
    }
    history.insert(0, trial_entry)
    history = history[:30]
    if db_inst and hasattr(db_inst, "set_setting"):
        enc_hist = encrypt_aes256_gcm(json.dumps(history))
        db_inst.set_setting("jarvis_voiceprint_sandbox_history", enc_hist)
        with _VOICEPRINT_CACHE_LOCK:
            _VOICEPRINT_MEM_CACHE["history_raw"] = enc_hist
            _VOICEPRINT_MEM_CACHE["history_parsed"] = list(history)

    metrics = _compute_sandbox_accuracy_metrics(history)
    handler._send_json(
        {
            "status": "ok",
            "verification": result,
            "trial": trial_entry,
            "auto_refined": auto_refined,
            "profile": enrolled_profile,
            "sandbox_history": history[:15],
            "sandbox_metrics": metrics,
        }
    )


@router.get("/api/voice/diagnostics")
def get_voice_diagnostics_endpoint(handler: Any, parsed_url: urllib.parse.ParseResult):
    """[JV-16] & [MV-10] Returns Mahadev zero-token performance, latency, channel, and biometric security diagnostics."""
    from fleet.core.omnibar_dispatcher import get_jarvis_voice_diagnostics

    diag = get_jarvis_voice_diagnostics()
    db_inst = getattr(srv, "db", None)
    profile = _get_cached_decrypted_voiceprint(db_inst, "jarvis_voiceprint_profile")
    sandbox_history = _load_voiceprint_sandbox_history(db_inst)
    sandbox_metrics = _compute_sandbox_accuracy_metrics(sandbox_history)
    audio_rec = _load_voiceprint_audio_record()

    anchor = profile.get("enrolledAnchor") if isinstance(profile, dict) and isinstance(profile.get("enrolledAnchor"), dict) else None
    drift_hz = (
        abs(int(round(float(profile.get("pitchMeanHz") or 0))) - int(round(float(anchor.get("pitchMeanHz") or 0))))
        if (isinstance(profile, dict) and anchor)
        else 0
    )

    with _VOICEPRINT_CACHE_LOCK:
        diag["voiceprint_mem_cache"] = {
            "cache_hits": int(_VOICEPRINT_MEM_CACHE.get("cache_hits", 0)),
            "cache_misses": int(_VOICEPRINT_MEM_CACHE.get("cache_misses", 0)),
            "has_cached_profile": _VOICEPRINT_MEM_CACHE.get("profile_parsed") is not None,
        }
    diag["biometric_security"] = {
        "enrolled": bool(profile),
        "has_anchor": bool(anchor),
        "strictness_threshold": int(profile.get("strictnessThreshold") or 78) if isinstance(profile, dict) else 78,
        "auto_refinement_count": int(profile.get("autoRefinementCount") or 0) if isinstance(profile, dict) else 0,
        "drift_from_anchor_hz": drift_hz,
        "sandbox_metrics": sandbox_metrics,
        "encrypted_audio_bytes": int(audio_rec.get("byte_length") or 0),
    }
    try:
        from fleet.core.voice_pipeline import voice_pipeline_metrics

        diag["voice_pipeline_v2"] = voice_pipeline_metrics.snapshot()
    except Exception:
        pass
    handler._send_json(diag)


@router.post("/api/omnibar/voice")
def post_omnibar_voice_endpoint(handler: Any, body: Dict[str, Any]):
    """UX-10: Transcribes/normalizes spoken voice commands into the Tier-0 Omnibar router at $0.00."""
    from fleet.core.omnibar_dispatcher import transcribe_and_dispatch_voice_command

    payload = body if isinstance(body, dict) else {}
    transcript = str(payload.get("transcript") or payload.get("query") or "").strip()
    if not transcript:
        handler._send_json({"status": "error", "message": "Field 'transcript' is required"}, status=400)
        return
    language = str(payload.get("language") or "en").strip().lower()
    gender = str(payload.get("gender") or "female").strip().lower()
    accent = str(payload.get("accent") or "IN").strip().upper()
    routing_mode = str(payload.get("routing_mode") or "zero_token").strip().lower()
    raw_alts = payload.get("alternatives")
    alternatives = [str(a).strip() for a in raw_alts if str(a).strip()] if isinstance(raw_alts, list) else []
    res = transcribe_and_dispatch_voice_command(
        transcript=transcript,
        agent_registry=getattr(srv, "agent_registry", None),
        db=getattr(srv, "db", None),
        language=language,
        gender=gender,
        accent=accent,
        routing_mode=routing_mode,
        alternatives=alternatives,
    )
    handler._send_json(res)


@router.get("/api/tray/status")
def get_tray_status_endpoint(handler: Any, parsed_url: urllib.parse.ParseResult):
    """UX-10: Returns System Tray Companion status, Harmony score, and hotkey bindings."""
    from fleet.tools.tray_companion import get_tray_companion_status

    handler._send_json(get_tray_companion_status(db=getattr(srv, "db", None)))


@router.post("/api/tray/action")
def post_tray_action_endpoint(handler: Any, body: Dict[str, Any]):
    """UX-10: Executes a System Tray Companion quick-menu action."""
    from fleet.tools.tray_companion import execute_tray_action

    payload = body if isinstance(body, dict) else {}
    action_id = str(payload.get("action_id") or payload.get("action") or "open_dashboard").strip()
    res = execute_tray_action(action_id=action_id, payload=payload, db=getattr(srv, "db", None))
    status_code = 200 if res.get("status") == "ok" else 400
    handler._send_json(res, status=status_code)
