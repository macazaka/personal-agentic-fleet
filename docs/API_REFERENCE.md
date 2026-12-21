# 📡 Personal Agentic Fleet — Complete API, MCP & Command Reference

This document provides a comprehensive reference for the Fleet REST API, Model Context Protocol (FastMCP) tools, and Dashboard Console slash commands.

---

## 1. REST API Reference (Base URL: `http://127.0.0.1:7890`)

All responses return standard JSON with `Content-Type: application/json` unless otherwise specified.

### 1.1 Core System & Health Endpoints

| Method | Endpoint | Description | Request Body / Parameters | Response Schema |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/` | Web Dashboard Single Page Application (SPA). | None | HTML Document (`text/html`) |
| `GET` | `/api/status` | System status, version, server timestamp, and primary drive disk usage. | None | `{"status": "online", "version": "2.0.0", "time": "ISO-8601", "disk": {...}}` |
| `GET` | `/api/version` | Semantic versioning metadata. | None | `{"version": "2.0.0", "name": "Personal Agentic Fleet", ...}` |
| `GET` | `/api/release_notes` | Current version release notes and changelog markdown. | None | `{"version": "2.0.0", "changelog_markdown": "..."}` |
| `GET` | `/api/logs` | Returns recent system and audit activities. | Query: `limit=15` | `[{"id": 1, "agent": "...", "action": "...", "timestamp": "..."}]` |
| `GET` | `/api/diagnostics/logs` | Returns recent structured JSON telemetry from the in-memory ring buffer. | Query: `limit=100`, `min_level=WARNING`, `level=ERROR`, `agent=...`, `search=...` | `{"status": "success", "logs": [...], "count": 10}` |
| `GET` | `/api/diagnostics/errors` | Error isolation endpoint returning recent warnings, errors, and failures from memory and disk. | Query: `limit=50`, `source=ring\|disk\|both` | `{"status": "success", "ring_buffer_errors": [...], "disk_error_log": [...], "count": 2}` |
| `GET` | `/api/diagnostics/log-analysis` | Returns latest proactive log scan triage, active diagnostic issues, and system health index. | None | `{"status": "success", "report": {"scan_id": "...", "system_health_index": 100.0, "findings": [...]}}` |
| `POST` | `/api/diagnostics/log-analysis/run` | Triggers immediate on-demand proactive log scan and autonomous self-healing improvements. | `{}` | `{"status": "success", "report": {"scan_id": "...", "improvements_applied_count": 1, ...}}` |
| `GET` | `/api/diagnostics/auto-improvements` | Historical ledger of automated self-healing improvements executed by the system. | Query: `limit=50` | `{"status": "success", "improvements": [...], "stats": {...}, "count": 12}` |
| `GET` | `/api/diagnostics/crashes` | Lists recorded sanitized crash forensic dump reports in `fleet/data/crash_reports/`. | None | `{"status": "success", "reports": [...], "count": 3}` |
| `GET` | `/api/mind/status` | Holistic telemetry for the 4 cognitive layers (Brain, Consciousness, Subconsciousness, Soul) and Cognitive Harmony Index. | None | `{"status": "success", "cognitive_harmony_index": 100.0, "overall_state": "ENLIGHTENED", "layers": {...}}` |
| `GET` | `/api/mind/insights` | Distilled subconscious dream insights, latent habits, and friction patterns. | Query: `limit=30` | `{"status": "success", "insights": [...], "count": 3}` |
| `GET` | `/api/mind/critiques` | Conscious executive self-critique evaluations stream. | Query: `limit=30` | `{"status": "success", "critiques": [...], "count": 12}` |
| `GET` | `/api/mind/soul/audits` | Moral alignment audits against Sovereign Privacy, $0.00 Frugality, and Metabolic Care. | Query: `limit=10` | `{"status": "success", "audits": [...], "count": 2}` |
| `POST` | `/api/mind/critique` | Evaluates an agent action execution against structural soundness and intent fidelity. | `{"agent": "...", "action": "...", "input": {...}, "result": {...}}` | `{"status": "success", "critique": {"score": 95.0, "passed": true, ...}}` |
| `POST` | `/api/mind/dream` | Executes a subconscious dream cycle consolidating episodic memory into actionable wisdom. | `{"max_activities": 200}` | `{"status": "success", "insight": {"cycle_id": "...", "events_consolidated": 200, ...}}` |
| `POST` | `/api/mind/soul/audit` | Audits fleet actions against foundational ethical and wellbeing tenets. | `{}` | `{"status": "success", "audit": {"alignment_score": 100.0, "status": "PURE", ...}}` |
| `POST` | `/api/mind/self_improve` | Ascends the fleet to the next evolutionary generation with calibrated directives. | `{}` | `{"status": "ASCENDING", "generation": 2, "evolutionary_directives_applied": [...]}` |
| `POST` | `/api/mind/heal` | Triggers the brainstem autonomic self-healing reflex arc. | `{}` | `{"status": "HEALTHY", "health_score": 100.0, "anomalies_detected": [...], ...}` |

---

### 1.2 Multi-Hyperscaler & AI Developer Tool Endpoints

| Method | Endpoint | Description | Request Body / Parameters | Response Schema |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/hyperscalers/providers` | Lists all 7 hyperscaler providers and their configuration status. | None | `{"status": "success", "providers": [...]}` |
| `GET` | `/api/hyperscalers/dev_tools` | Probes for installed AI developer CLI tools (`agy`, `gemini`, `claude`, `gh`, `q`, `cursor`, `ollama`). | None | `{"status": "success", "tools": {...}}` |
| `POST` | `/api/hyperscalers/generate` | Dispatches prompt to any cloud hyperscaler or Tier 0 local engine. | `{"prompt": "...", "provider": "google\|microsoft\|aws\|anthropic\|openai\|ollama", "model": "..."}` | `{"status": "SUCCESS", "text": "...", "tokens_used": 0, "cost_usd": "$0.00"}` |
| `POST` | `/api/hyperscalers/dev_tools/claude_code` | Executes a terminal coding query via Anthropic Claude Code CLI (`claude -p`). | `{"prompt": "Refactor auth module"}` | `{"status": "success", "tool": "claude_code", "output": "..."}` |
| `POST` | `/api/hyperscalers/dev_tools/copilot` | Executes a shell query via GitHub Copilot CLI (`gh copilot suggest`). | `{"prompt": "git squash command", "type": "suggest"}` | `{"status": "success", "tool": "github_copilot_cli", "output": "..."}` |
| `POST` | `/api/hyperscalers/dev_tools/gemini_cli` | Executes a task via Google Gemini CLI (`gemini -p`). | `{"prompt": "Deploy Cloud Run"}` | `{"status": "success", "tool": "google_gemini_cli", "output": "..."}` |
| `POST` | `/api/hyperscalers/dev_tools/aws_q` | Executes a query via Amazon Q Developer CLI (`q chat`). | `{"prompt": "Create IAM role"}` | `{"status": "success", "tool": "aws_q_developer_cli", "output": "..."}` |
| `POST` | `/api/hyperscalers/dev_tools/sync_all_instructions` | Synchronizes `.github/copilot-instructions.md`, `CLAUDE.md`, and `GEMINI.md`. | `{}` | `{"status": "synced", "synced_files": [...]}` |
| `POST` | `/api/hyperscalers/configure_key` | Securely stores an API key in the Windows DPAPI hardware vault. | `{"provider": "google", "key": "AIza..."}` | `{"status": "success", "message": "Key securely stored"}` |

---

### 1.3 Tasks, Agenda & Routines Endpoints

| Method | Endpoint | Description | Request Body / Parameters | Response Schema |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/tasks` | Lists tasks with optional status filter (`pending`, `completed`). | Query: `status=pending` | `[{"id": 1, "title": "...", "priority": "P1", "status": "pending"}]` |
| `POST` | `/api/tasks` | Creates a new task. | `{"title": "Deploy v2", "description": "Release", "priority": "P1"}` | `{"id": 1, "status": "created"}` |
| `POST` | `/api/tasks/toggle` | Toggles a task between pending and completed. | `{"id": 1}` | `{"status": "updated", "task_id": 1, "new_status": "completed"}` |
| `POST` | `/api/tasks/delete` | Permanently deletes a task. | `{"id": 1}` | `{"status": "deleted", "id": 1}` |
| `GET` | `/api/routines` | Lists daily habits and completion status for today. | None | `[{"id": 1, "title": "Coffee", "time_target": "08:00", "completed_today": true}]` |
| `POST` | `/api/routines/toggle` | Toggles today's completion status for a habit routine. | `{"id": 1}` | `{"status": "toggled", "id": 1}` |
| `GET` | `/api/briefing` | Generates today's dynamic morning briefing. | None | `{"headline": "...", "top_focus": [...], "upcoming_meetings": [...]}` |

---

### 1.5 Automated Agent Schedules Endpoints

| Method | Endpoint | Description | Request Body / Parameters | Response Schema |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/schedules` | Lists all automated agent schedules with next/last run times and active status. | None | `{"status": "success", "schedules": [...], "timezone": "Asia/Kolkata"}` |
| `POST` | `/api/schedules/toggle` | Enables or disables an automated agent schedule. | `{"id": "overview_morning_briefing", "enabled": false}` | `{"status": "success", "id": "...", "enabled": false}` |
| `POST` | `/api/schedules/run` | Triggers an immediate ad-hoc or scheduled agent task run. | `{"id": "health_smoothie_reminder"}` or `{"agent": "health", "task": "smoothie_reminder"}` | `{"id": "...", "agent": "health", "status": "SUCCESS", "duration": 0.05, ...}` |
| `POST` | `/api/schedules/reload` | Dynamically reloads schedule configurations from `schedules.yaml` and `fleet.yaml`. | `{}` | `{"status": "success", "count": 13}` |

---

| Method | Endpoint | Description | Request Body / Parameters | Response Schema |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/antigravity/models` | Lists available LLM models and currently active model. | None | `{"models": [...], "active_model": "gemini-3.8-flash-high"}` |
| `POST` | `/api/antigravity/models` | Changes the active model across all agents. | `{"model": "claude-3-7-sonnet"}` | `{"status": "success", "active_model": "claude-3-7-sonnet"}` |
| `GET` | `/api/antigravity/usage` | Detailed session token usage, token limit, and cost breakdown. | None | `{"cost_usd": "$0.00", "tokens_used": 18450, "context_window": "1,000,000 Tokens"}` |
| `GET` | `/api/antigravity/tokens` | Live token health status and warning state. | Query: `simulate=warning\|exhausted` | `{"status": "ok", "percent_used": 1.8, "is_exhausted": false}` |
| `POST` | `/api/antigravity/command` | Dispatches user prompt from the Command Console. | `{"command": "/briefing", "images": []}` | `{"status": "success", "type": "briefing", "message": "..."}` |
| `POST` | `/api/antigravity/upload` | Uploads an image with SHA-256 deduplication to prevent duplicate token spend. | `{"filename": "shot.png", "data": "data:image/png;base64,..."}` | `{"filename": "shot.png", "url": "/api/antigravity/media/shot.png"}` |
| `GET` | `/api/antigravity/queue` | Returns active parallel agent workers and pending queue. | None | `{"status": "idle", "active_agents_count": 0, "queue_length": 0}` |
| `POST` | `/api/antigravity/fast_track` | Drains queue into available parallel agent slots. | `{}` | `{"status": "success", "launched_count": 2}` |
| `POST` | `/api/antigravity/parallel_limit`| Sets max concurrent parallel worker agents (1–8). | `{"limit": 4}` | `{"max_parallel_agents": 4}` |

---

### 1.5 PC Performance Optimizer Endpoints

| Method | Endpoint | Description | Request Body | Response Schema |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/optimizer/diagnostics` | Full system health score (0–100), RAM, disk, temp bloat, and top processes. | None | `{"health_score": 92, "score_status": "Excellent", "top_processes": [...]}` |
| `POST` | `/api/optimizer/clean_temp` | Purges stale temporary files from user temp directory. | `{}` | `{"status": "success", "deleted_files": 12, "reclaimed_mb": 45.2}` |
| `POST` | `/api/optimizer/flush_dns` | Flushes native Windows DNS resolver cache (`ipconfig /flushdns`). | `{}` | `{"status": "success", "message": "Successfully flushed..."}` |
| `POST` | `/api/optimizer/purge_caches` | Purges workspace `__pycache__` and `.pyc` files. | `{}` | `{"status": "success", "removed_files": 25, "reclaimed_mb": 4.1}` |
| `POST` | `/api/optimizer/optimize_ram` | Performs garbage collection and sweeps process working sets (`EmptyWorkingSet`). | `{}` | `{"status": "success", "freed_mb": 180.5, "memory_load": 42}` |
| `POST` | `/api/optimizer/auto_tune` | 1-Click complete optimization (Temp + DNS + Caches + RAM). | `{}` | `{"status": "success", "reclaimed_mb": 49.3}` |

---

### 1.6 Health, Metabolic & Strength Endpoints

| Method | Endpoint | Description | Request Body | Response Schema |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/health/summary` | Today's hydration, medication checklist, vitals, and strength workout. | None | `{"hydration": {...}, "medications": [...], "workout": {...}}` |
| `POST` | `/api/health/water` | Logs water intake delta. | `{"delta_glasses": 1, "delta_ml": 250}` | `{"glasses": 4, "percentage": 50.0}` |
| `POST` | `/api/health/water/goal` | Updates daily hydration goal. | `{"goal_ml": 3000}` | `{"goal_ml": 3000}` |
| `POST` | `/api/health/medications/toggle`| Marks prescription as taken/unmarked today. | `{"id": 1}` | `{"status": "toggled", "taken": true}` |
| `POST` | `/api/health/metrics/log` | Logs vital metric (`weight_kg`, `fasting_bg`, `resting_hr`). | `{"metric_type": "weight_kg", "value": 72.5}` | `{"status": "logged", "id": 1}` |

---

### 1.7 Security, Audit & CycloneDX SBOM Endpoints

| Method | Endpoint | Description | Request Body | Response Schema |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/security/scan` | Runs full 12-layer security audit locally and returns results. | None | `{"status": "PASS", "score": 100, "checks": [...], "findings": []}` |
| `GET` | `/api/security/latest` | Returns cached results of the most recent security scan. | None | `{"status": "PASS", "score": 100, ...}` |
| `GET` | `/api/security/sbom` | Generates on-demand CycloneDX v1.5 SBOM with SHA-256 digests. | None | Standard CycloneDX v1.5 JSON |

---

### 1.8 Agent Registry, Customization & Package Scaffolding Endpoints

| Method | Endpoint | Description | Request Body | Response Schema |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/fleet/agents` | Lists UI manifests for all loaded agents in sorted tab order. | None | `{"status": "ok", "count": 7, "agents": [...]}` |
| `GET` | `/api/fleet/agents/{id}/config` | Returns an agent's active configuration, preferred provider/model, and prompt. | None | `{"status": "ok", "id": "health", "config": {...}, "preferred_provider": "auto"}` |
| `POST` | `/api/fleet/agents/{id}/config` | Dynamically customizes any agent (name, icon, order, provider, model, prompt). | `{"name": "...", "icon": "...", "provider": "anthropic", "model": "..."}` | `{"status": "success", "agent": {...}}` |
| `POST` | `/api/fleet/agents/{id}/reset` | Resets an agent's configuration back to built-in package defaults. | `{}` | `{"status": "success", "agent": {...}}` |
| `POST` | `/api/fleet/agents/custom/create` | Scaffolds a new isolated custom agent in `fleet/data/user/custom_agents/`. | `{"id": "my_agent", "name": "...", "icon": "✨", "permissions": ["db:read", "ui:render"]}` | `{"status": "success", "agent": {...}}` |
| `GET` | `/api/fleet/agents/{id}/style.css` | Serves scoped CSS styling for the agent's isolated UI panel. | None | `text/css` |
| `GET` | `/api/fleet/agents/{id}/script.js` | Serves scoped JavaScript for the agent's isolated UI panel. | None | `application/javascript` |
| `GET` | `/api/settings` | Returns global fleet settings, agent list, active/disabled counts. | None | `{"status": "ok", "settings": {...}, "active_agents_count": 7, "total_agents_count": 8}` |
| `POST` | `/api/settings` | Updates global fleet settings, preferences, and notifications. | `{"settings": {"timezone": "Asia/Kolkata", "theme": "dark"}}` | `{"status": "success", "updated_keys": [...]}` |
| `POST` | `/api/settings/agents/toggle` | Activates or disables an agent dynamically at runtime. | `{"id": "optimizer", "enabled": false}` | `{"status": "success", "agent_id": "optimizer", "enabled": false}` |
| `GET` | `/api/settings/agents/schema` | Retrieves an agent's manifest and dynamic settings schema. | Query: `id=health` | `{"status": "ok", "schema": {...}}` |
| `POST` | `/api/settings/agents/configure` | Saves agent-specific custom settings schema values. | `{"id": "weather", "settings": {"default_city": "Tokyo"}}` | `{"status": "success", "saved": true}` |
| `GET` | `/api/settings/agents/catalog` | Lists downloadable remote agents catalog with installation status. | None | `{"status": "ok", "catalog": [...], "total_available": 10}` |
| `POST` | `/api/settings/agents/catalog/install` | Downloads and installs an agent package from the catalog into custom agents. | `{"id": "home_assistant"}` | `{"status": "success", "installed": true, "name": "Home Assistant"}` |
| `GET` | `/api/settings/updates` | Checks GitHub releases for newer version availability. | Query: `refresh=true` | `{"status": "ok", "update_available": true, "latest_version": "2.1.0", "current_version": "2.0.0"}` |
| `POST` | `/api/settings/updates/apply` | Downloads and applies release updates from GitHub with automatic pre-update backup. | `{}` | `{"status": "success", "message": "Updated to v2.1.0"}` |

---

## 2. Model Context Protocol (FastMCP) Tools Reference

Personal Agentic Fleet registers as an MCP server under the name `personal-fleet`. Connect via `mcp.run(transport="stdio")` in `fleet/mcp_server.py`.

```json
{
  "mcpServers": {
    "personal-fleet": {
      "command": "python",
      "args": ["-m", "fleet.mcp_server"],
      "env": {
        "PYTHONPATH": "C:\\path\\to\\personal-agentic-fleet"
      }
    }
  }
}
```

### Available MCP Tools

| MCP Tool Name | Description | Key Parameters |
| :--- | :--- | :--- |
| `fleet_get_daily_briefing` | Returns today's morning briefing, high-priority (P1) tasks, habit completion %, and focus summary. Uses delta-only caching. | None |
| `fleet_add_task` | Adds a new task to your personal task board. | `title` (str, req), `priority` ('P1'/'P2'/'P3'), `description` (str), `due_date` (str) |
| `fleet_list_tasks` | Lists tasks with optional status filter (`pending`, `completed`, or None for all). | `status` (str, opt), `limit` (int, default=15) |
| `fleet_complete_task` | Marks a task as completed by its integer ID. | `task_id` (int, req) |
| `fleet_list_routines` | Lists daily habits and completion checkmarks for today. | None |
| `fleet_toggle_routine` | Toggles today's completed status of a daily routine by its ID. | `routine_id` (int, req) |
| `fleet_send_notification` | Sends an immediate native Windows Toast alert. | `title` (str, req), `message` (str, req) |
| `fleet_scan_directory` | Scans a folder on your machine and categorizes file types, sizes, and count. | `path` (str, default="~/Downloads") |
| `fleet_classify_recent_emails`| Deterministically classifies Gmail threads from this month and last month into 5 folders. | `dry_run` (bool, default=False), `auto_archive_ignore` (bool) |
| `fleet_list_hyperscalers_and_tools`| Lists all supported hyperscalers (Google, Microsoft, AWS, Anthropic, OpenAI, Ollama) and detected dev tools. | None |
| `fleet_query_hyperscaler` | Dispatches an inference prompt through the Fleet Multi-Hyperscaler Gateway with Tier 0 local caching. | `prompt` (str, req), `provider` ('google'/'microsoft'/'aws'/'anthropic'/'openai'/'ollama'), `model` (str) |
| `fleet_run_developer_tool` | Invokes an AI developer tool across `'copilot'`, `'claude_code'`, `'gemini_cli'`, or `'aws_q'`. | `tool_name` (str, req), `prompt` (str, req) |
| `fleet_customize_agent` | Dynamically customizes any agent's display name, icon, order, provider, model, or system prompt. | `agent_id` (str, req), `name` (str), `icon` (str), `order` (int), `provider` (str), `model` (str), `system_prompt` (str) |
| `fleet_create_custom_agent` | Scaffolds a new isolated custom agent with manifest, backend logic, and UI pane in user vault. | `agent_id` (str, req), `name` (str, req), `icon` (str), `description` (str), `order` (int) |
| `fleet_list_schedules` | Lists all recurring automated agent schedules, frequencies, trigger times, and live status. | None |
| `fleet_toggle_schedule` | Enables or disables an automated agent schedule by its unique ID. | `schedule_id` (str, req), `enabled` (bool, opt) |
| `fleet_run_scheduled_task` | Triggers an immediate manual execution of any agent schedule on demand. | `schedule_id` (str, opt), `agent` (str, opt), `task` (str, opt) |

---

## 3. Web Dashboard Command Console & Slash Commands

Enter these commands into the Web Dashboard Console at the bottom of the screen:

- `/task <title> | <description>`: Creates a new task.
- `/tasks`: Lists your top pending tasks.
- `/briefing`: Generates a fresh morning briefing on demand.
- `/sync`: Runs a 2-month Gmail classification sweep.
- `/notify <message>`: Dispatches an immediate Windows Toast notification.
- `/providers` or `/tools`: Shows live connection status across all hyperscalers and dev tools.
- `/copilot <query>`: Runs prompt through GitHub Copilot CLI.
- `/claude <query>`: Runs prompt through Anthropic Claude Code CLI.
- `/gemini <query>`: Runs prompt through Google Gemini CLI.
- `/vertex <query>`: Dispatches prompt to Google Cloud Vertex AI.
- `/azure <query>`: Dispatches prompt to Microsoft Azure OpenAI / Foundry.
- `/aws <query>` or `/bedrock <query>`: Dispatches prompt to Amazon Bedrock Runtime.
- `/ollama <query>`: Dispatches prompt to Local Ollama (0 cloud tokens).
- `/security`: Runs the 12-layer security scanner and displays health score.
- `/optimizer`: Shows current RAM, disk, and performance diagnostics.

---

## 4. Unified Fleet Command Line Interface (CLI)

The Personal Agentic Fleet provides a comprehensive terminal interface accessible directly via `fleet <command>` or `python -m fleet <command>`:

| Command | Arguments / Flags | Description |
| :--- | :--- | :--- |
| `fleet start` | `--port <int>`, `--host <str>`, `--no-browser`, `-d/--daemon` | Launches the web dashboard and background routine daemon. Supports foreground or silent background daemon modes. |
| `fleet stop` | None | Gracefully signals and stops running Fleet background processes and frees listening ports. |
| `fleet status` | `--json` | Checks daemon liveness, memory WorkingSet (MB), database size, active agents, and Cognitive Harmony Index. |
| `fleet doctor` | `--strict`, `--json` | Executes the strict 7-point Fleet Doctor invariant checks (Python version, TLS 1.3, NTFS ACLs, SQLite integrity). |
| `fleet mind` | `--status`, `--dream`, `--soul`, `--heal`, `--improve`, `--critique <agent> <action>`, `--json` | Introspects or commands the 4-layer Cognitive Fleet Mind (Brain, Consciousness, Subconsciousness, Soul). |
| `fleet agents list` | None | Displays formatted terminal table of all registered modular agents, versions, enabled status, and permissions. |
| `fleet agents enable` | `<agent_id>` | Dynamically activates an agent at runtime. |
| `fleet agents disable` | `<agent_id>` | Dynamically deactivates an agent at runtime without server restart. |
| `fleet agents info` | `<agent_id>` | Outputs complete UI and configuration manifest for the designated agent. |
| `fleet agents create` | Interactive | Launches terminal wizard to scaffold a new isolated agent in the user vault. |
| `fleet security` | `--strict`, `--json` | Runs the deterministic 12-layer security, secret, and PII scanner (target score: 100/100). |
| `fleet heal` | `--force`, `--json` | Analyzes application and crash logs proactively, executing autonomous self-healing routines. |
| `fleet test` | `--coverage`, `--fast` | Executes the comprehensive unit test suite and optional code coverage report. |
| `fleet wiki` | `--dry-run` | Synchronizes documentation corpus to the GitHub Wiki git repository. |
| `fleet version` | None | Displays version, Python interpreter details, and operating system platform. |

<!-- AUTO-API-ROUTES:START -->
## 🔄 Complete Live REST API Route Inventory (`326` Endpoints — `v2.27.1`)

This table is **automatically introspected from `fleet/api/*.py` AST decorators** on every release by `fleet.tools.doc_wiki_enhancer`:

| Method | Endpoint Path | Handler & Source File | Description |
| :---: | :--- | :--- | :--- |
| `GET` | `/api/antigravity/transcript` | `get_transcript` ([`fleet/api/antigravity_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/antigravity_api.py)) | Handler `get_transcript` in `fleet/api/antigravity_api.py`. |
| `GET` | `/api/antigravity/models` | `get_models` ([`fleet/api/antigravity_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/antigravity_api.py)) | Handler `get_models` in `fleet/api/antigravity_api.py`. |
| `POST` | `/api/antigravity/models` | `post_models` ([`fleet/api/antigravity_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/antigravity_api.py)) | Handler `post_models` in `fleet/api/antigravity_api.py`. |
| `POST` | `/api/antigravity/models/sync` | `post_models_sync` ([`fleet/api/antigravity_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/antigravity_api.py)) | Handler `post_models_sync` in `fleet/api/antigravity_api.py`. |
| `GET` | `/api/antigravity/usage` | `get_usage` ([`fleet/api/antigravity_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/antigravity_api.py)) | Handler `get_usage` in `fleet/api/antigravity_api.py`. |
| `GET` | `/api/antigravity/tokens` | `get_tokens` ([`fleet/api/antigravity_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/antigravity_api.py)) | Handler `get_tokens` in `fleet/api/antigravity_api.py`. |
| `GET` | `/api/antigravity/queue` | `get_queue` ([`fleet/api/antigravity_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/antigravity_api.py)) | Handler `get_queue` in `fleet/api/antigravity_api.py`. |
| `GET` | `/api/antigravity/diagnostics` | `get_diagnostics` ([`fleet/api/antigravity_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/antigravity_api.py)) | Handler `get_diagnostics` in `fleet/api/antigravity_api.py`. |
| `POST` | `/api/antigravity/command` | `post_command` ([`fleet/api/antigravity_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/antigravity_api.py)) | Handler `post_command` in `fleet/api/antigravity_api.py`. |
| `GET` | `/api/antigravity/threads` | `get_threads` ([`fleet/api/antigravity_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/antigravity_api.py)) | Handler `get_threads` in `fleet/api/antigravity_api.py`. |
| `POST` | `/api/antigravity/threads` | `post_threads` ([`fleet/api/antigravity_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/antigravity_api.py)) | Handler `post_threads` in `fleet/api/antigravity_api.py`. |
| `POST` | `/api/antigravity/parallel_dispatch` | `post_parallel_dispatch` ([`fleet/api/antigravity_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/antigravity_api.py)) | Handler `post_parallel_dispatch` in `fleet/api/antigravity_api.py`. |
| `POST` | `/api/antigravity/upload` | `post_upload` ([`fleet/api/antigravity_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/antigravity_api.py)) | Handler `post_upload` in `fleet/api/antigravity_api.py`. |
| `POST` | `/api/antigravity/queue/cancel` | `cancel_queue` ([`fleet/api/antigravity_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/antigravity_api.py)) | Handler `cancel_queue` in `fleet/api/antigravity_api.py`. |
| `POST` | `/api/antigravity/agents/cancel` | `cancel_agent` ([`fleet/api/antigravity_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/antigravity_api.py)) | Handler `cancel_agent` in `fleet/api/antigravity_api.py`. |
| `POST` | `/api/antigravity/tokens/resume` | `resume_tokens` ([`fleet/api/antigravity_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/antigravity_api.py)) | Handler `resume_tokens` in `fleet/api/antigravity_api.py`. |
| `POST` | `/api/antigravity/fast_track` | `post_fast_track` ([`fleet/api/antigravity_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/antigravity_api.py)) | Handler `post_fast_track` in `fleet/api/antigravity_api.py`. |
| `POST` | `/api/antigravity/parallel_limit` | `post_parallel_limit` ([`fleet/api/antigravity_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/antigravity_api.py)) | Handler `post_parallel_limit` in `fleet/api/antigravity_api.py`. |
| `POST` | `/api/antigravity/tokens/simulate` | `post_simulate_tokens` ([`fleet/api/antigravity_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/antigravity_api.py)) | Handler `post_simulate_tokens` in `fleet/api/antigravity_api.py`. |
| `GET` | `/api/voice/turbo/status` | `get_voice_turbo_status` ([`fleet/api/antigravity_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/antigravity_api.py)) | Handler `get_voice_turbo_status` in `fleet/api/antigravity_api.py`. |
| `POST` | `/api/voice/turbo/prewarm` | `post_voice_turbo_prewarm` ([`fleet/api/antigravity_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/antigravity_api.py)) | Handler `post_voice_turbo_prewarm` in `fleet/api/antigravity_api.py`. |
| `POST` | `/api/voice/antigravity_fast` | `post_voice_antigravity_fast` ([`fleet/api/antigravity_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/antigravity_api.py)) | Handler `post_voice_antigravity_fast` in `fleet/api/antigravity_api.py`. |
| `POST` | `/api/voice/antigravity_stream` | `post_voice_antigravity_stream` ([`fleet/api/antigravity_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/antigravity_api.py)) | Single-Hop Streaming NDJSON Voice-to-Antigravity Endpoint (`SDD-VOICE-TURBO-008`): |
| `GET` | `/api/backlog` | `get_backlog` ([`fleet/api/backlog_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/backlog_api.py)) | Handler `get_backlog` in `fleet/api/backlog_api.py`. |
| `POST` | `/api/backlog` | `add_backlog_item` ([`fleet/api/backlog_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/backlog_api.py)) | Handler `add_backlog_item` in `fleet/api/backlog_api.py`. |
| `POST` | `/api/backlog/update` | `update_backlog_item` ([`fleet/api/backlog_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/backlog_api.py)) | Handler `update_backlog_item` in `fleet/api/backlog_api.py`. |
| `POST` | `/api/backlog/delete` | `delete_backlog_item` ([`fleet/api/backlog_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/backlog_api.py)) | Handler `delete_backlog_item` in `fleet/api/backlog_api.py`. |
| `POST` | `/api/backlog/github_sync` | `post_backlog_github_sync` ([`fleet/api/backlog_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/backlog_api.py)) | Handler `post_backlog_github_sync` in `fleet/api/backlog_api.py`. |
| `POST` | `/api/backlog/promote_sdd` | `post_backlog_promote_sdd` ([`fleet/api/backlog_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/backlog_api.py)) | Handler `post_backlog_promote_sdd` in `fleet/api/backlog_api.py`. |
| `GET` | `/api/backlog/fasttrack/plan` | `get_backlog_fasttrack_plan` ([`fleet/api/backlog_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/backlog_api.py)) | Handler `get_backlog_fasttrack_plan` in `fleet/api/backlog_api.py`. |
| `POST` | `/api/backlog/fasttrack/execute` | `post_backlog_fasttrack_execute` ([`fleet/api/backlog_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/backlog_api.py)) | Handler `post_backlog_fasttrack_execute` in `fleet/api/backlog_api.py`. |
| `GET` | `/api/emails` | `get_emails` ([`fleet/api/email_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/email_api.py)) | Handler `get_emails` in `fleet/api/email_api.py`. |
| `GET` | `/api/emails/body` | `get_email_body` ([`fleet/api/email_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/email_api.py)) | Handler `get_email_body` in `fleet/api/email_api.py`. |
| `POST` | `/api/emails/sync` | `sync_emails` ([`fleet/api/email_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/email_api.py)) | Handler `sync_emails` in `fleet/api/email_api.py`. |
| `POST` | `/api/emails/move` | `move_email_to_folder` ([`fleet/api/email_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/email_api.py)) | Upgrade #1: Move a single email to Meetings/Respond/Note/FYI/Ignore label in Gmail & SQLite. |
| `POST` | `/api/emails/move_all` | `move_all_emails_to_folders` ([`fleet/api/email_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/email_api.py)) | Upgrade #1: Batch move all classified emails into their assigned Gmail folder labels. |
| `POST` | `/api/emails/draft_reply` | `draft_reply_endpoint` ([`fleet/api/email_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/email_api.py)) | Upgrade #2: Generate or update a threaded reply draft and store it directly in Gmail Drafts. |
| `POST` | `/api/emails/draft_respond_batch` | `draft_respond_batch_endpoint` ([`fleet/api/email_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/email_api.py)) | Upgrade #2: Auto-draft replies in Gmail Drafts for all emails classified as Respond. |
| `POST` | `/api/emails/followup` | `set_email_followup_endpoint` ([`fleet/api/email_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/email_api.py)) | Upgrade #7: Update follow-up state (needs_reply, draft_ready, snoozed, done) with optional snooze. |
| `GET` | `/api/emails/analytics` | `get_email_analytics_endpoint` ([`fleet/api/email_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/email_api.py)) | Upgrade #9 & #10: Returns Inbox Health Score, reply SLA backlog, draft status & noisy sender rollup. |
| `GET` | `/api/emails/rules` | `get_email_rules_endpoint` ([`fleet/api/email_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/email_api.py)) | Upgrade #4: Lists learned & user-defined VIP / folder routing rules. |
| `POST` | `/api/emails/rules` | `upsert_email_rule_endpoint` ([`fleet/api/email_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/email_api.py)) | Upgrade #4: Creates or updates a VIP or custom sender/domain/subject routing rule. |
| `POST` | `/api/emails/rules/delete` | `delete_email_rule_endpoint` ([`fleet/api/email_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/email_api.py)) | Upgrade #4: Deletes a custom email routing rule. |
| `POST` | `/api/emails/bulk_action` | `bulk_email_sender_action_endpoint` ([`fleet/api/email_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/email_api.py)) | Upgrade #9: 1-click bulk cleanup for a noisy sender (move_ignore or unsubscribe_all). |
| `POST` | `/api/emails/preferences` | `update_email_preferences_endpoint` ([`fleet/api/email_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/email_api.py)) | Updates Email Intelligence automation toggles (auto-move, auto-draft, label style, tone, signature). |
| `GET` | `/api/emails/backfill/status` | `get_email_backfill_status_endpoint` ([`fleet/api/email_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/email_api.py)) | Returns multi-day Gmail backfill progress, per-month stats (Dec/Nov/Oct), daily API quota & error diagnostics. |
| `POST` | `/api/emails/backfill/start` | `start_email_backfill_endpoint` ([`fleet/api/email_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/email_api.py)) | Starts or resumes a quota-paced multi-day Gmail backfill batch (default: current month + 2 prior months). |
| `POST` | `/api/emails/backfill/pause` | `pause_email_backfill_endpoint` ([`fleet/api/email_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/email_api.py)) | Pauses an active multi-day Gmail backfill while preserving exact pagination cursor. |
| `POST` | `/api/emails/reconnect` | `reconnect_gmail_endpoint` ([`fleet/api/email_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/email_api.py)) | Re-checks or refreshes Gmail OAuth credentials without blocking and returns structured auth diagnostics. |
| `GET` | `/api/emails/auth_health` | `get_gmail_auth_health_endpoint` ([`fleet/api/email_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/email_api.py)) | Returns proactive Gmail OAuth token health, age, 7-day Testing-mode detection & re-auth status. |
| `POST` | `/api/emails/reauthorize` | `post_reauthorize_gmail_endpoint` ([`fleet/api/email_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/email_api.py)) | 1-Click Dashboard Browser OAuth Re-Authorization: opens Google Sign-In directly & auto-resumes backfill. |
| `GET` | `/api/oauth/google/status` | `get_byo_google_oauth_status` ([`fleet/api/email_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/email_api.py)) | Returns per-laptop Bring-Your-Own Google OAuth 2.0 Client isolation & DPAPI vault status. |
| `POST` | `/api/oauth/google/configure` | `post_byo_google_oauth_configure` ([`fleet/api/email_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/email_api.py)) | Saves & DPAPI-encrypts the user's own Google Cloud OAuth 2.0 Desktop Client into their local laptop vault. |
| `POST` | `/api/oauth/google/reset` | `post_byo_google_oauth_reset` ([`fleet/api/email_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/email_api.py)) | Wipes local Google OAuth Client & tokens from this laptop. |
| `POST` | `/api/emails/unsubscribe` | `unsubscribe_email` ([`fleet/api/email_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/email_api.py)) | Handler `unsubscribe_email` in `fleet/api/email_api.py`. |
| `GET` | `/api/emails/proposals` | `get_email_proposals_endpoint` ([`fleet/api/email_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/email_api.py)) | Discovers and returns AFCC tracking additions (`track_addition`) and new agent proposals |
| `POST` | `/api/emails/proposals/approve` | `approve_email_proposal_endpoint` ([`fleet/api/email_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/email_api.py)) | Approves an `Unapproved` email/attachment proposal after verifying its attachment virus scan |
| `POST` | `/api/emails/proposals/reject` | `reject_email_proposal_endpoint` ([`fleet/api/email_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/email_api.py)) | Rejects/defers an `Unapproved` email/attachment proposal and marks its Feature Backlog item `Deferred`. |
| `POST` | `/api/emails/attachments/scan` | `scan_email_attachment_endpoint` ([`fleet/api/email_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/email_api.py)) | Executes the 4-Layer Pre-Download / Pre-Use Antivirus & Malware Scanner on an attachment payload. |
| `GET` | `/api/health/summary` | `get_health_summary` ([`fleet/api/health_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/health_api.py)) | Handler `get_health_summary` in `fleet/api/health_api.py`. |
| `GET` | `/api/health/water` | `get_water` ([`fleet/api/health_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/health_api.py)) | Handler `get_water` in `fleet/api/health_api.py`. |
| `POST` | `/api/health/water` | `log_water` ([`fleet/api/health_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/health_api.py)) | Handler `log_water` in `fleet/api/health_api.py`. |
| `POST` | `/api/health/water/goal` | `set_water_goal` ([`fleet/api/health_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/health_api.py)) | Handler `set_water_goal` in `fleet/api/health_api.py`. |
| `GET` | `/api/health/medications` | `get_medications` ([`fleet/api/health_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/health_api.py)) | Handler `get_medications` in `fleet/api/health_api.py`. |
| `POST` | `/api/health/medications` | `add_medication` ([`fleet/api/health_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/health_api.py)) | Handler `add_medication` in `fleet/api/health_api.py`. |
| `POST` | `/api/health/medications/toggle` | `toggle_medication` ([`fleet/api/health_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/health_api.py)) | Handler `toggle_medication` in `fleet/api/health_api.py`. |
| `POST` | `/api/health/medications/delete` | `delete_medication` ([`fleet/api/health_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/health_api.py)) | Handler `delete_medication` in `fleet/api/health_api.py`. |
| `POST` | `/api/health/medications/update` | `update_medication` ([`fleet/api/health_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/health_api.py)) | Handler `update_medication` in `fleet/api/health_api.py`. |
| `GET` | `/api/health/trends` | `get_health_trends` ([`fleet/api/health_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/health_api.py)) | Handler `get_health_trends` in `fleet/api/health_api.py`. |
| `POST` | `/api/health/metrics/log` | `log_health_metric` ([`fleet/api/health_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/health_api.py)) | Handler `log_health_metric` in `fleet/api/health_api.py`. |
| `GET` | `/api/health/profile` | `get_health_profile` ([`fleet/api/health_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/health_api.py)) | Handler `get_health_profile` in `fleet/api/health_api.py`. |
| `POST` | `/api/health/profile` | `update_health_profile` ([`fleet/api/health_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/health_api.py)) | Handler `update_health_profile` in `fleet/api/health_api.py`. |
| `GET` | `/api/health/videos` | `get_exercise_videos` ([`fleet/api/health_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/health_api.py)) | Handler `get_exercise_videos` in `fleet/api/health_api.py`. |
| `GET` | `/api/health/video/thumbnail` | `get_video_thumbnail` ([`fleet/api/health_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/health_api.py)) | Handler `get_video_thumbnail` in `fleet/api/health_api.py`. |
| `POST` | `/api/health/video/thumbnail` | `save_video_thumbnail_endpoint` ([`fleet/api/health_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/health_api.py)) | Handler `save_video_thumbnail_endpoint` in `fleet/api/health_api.py`. |
| `GET` | `/api/health/image` | `get_health_image` ([`fleet/api/health_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/health_api.py)) | Handler `get_health_image` in `fleet/api/health_api.py`. |
| `GET` | `/api/health/video/stream` | `stream_video` ([`fleet/api/health_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/health_api.py)) | Handler `stream_video` in `fleet/api/health_api.py`. |
| `POST` | `/api/health/video/open_folder` | `open_video_vault_folder` ([`fleet/api/health_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/health_api.py)) | Handler `open_video_vault_folder` in `fleet/api/health_api.py`. |
| `POST` | `/api/health/video/open_system` | `open_video_in_system` ([`fleet/api/health_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/health_api.py)) | Handler `open_video_in_system` in `fleet/api/health_api.py`. |
| `GET` | `/api/health/strength_plan` | `get_strength_plan` ([`fleet/api/health_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/health_api.py)) | Handler `get_strength_plan` in `fleet/api/health_api.py`. |
| `GET` | `/api/health/exercise_plan` | `get_exercise_plan` ([`fleet/api/health_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/health_api.py)) | Handler `get_exercise_plan` in `fleet/api/health_api.py`. |
| `GET` | `/api/health/playlists` | `get_video_playlists` ([`fleet/api/health_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/health_api.py)) | Handler `get_video_playlists` in `fleet/api/health_api.py`. |
| `POST` | `/api/health/playlists/save` | `save_video_playlist_endpoint` ([`fleet/api/health_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/health_api.py)) | Handler `save_video_playlist_endpoint` in `fleet/api/health_api.py`. |
| `POST` | `/api/health/playlists/delete` | `delete_video_playlist_endpoint` ([`fleet/api/health_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/health_api.py)) | Handler `delete_video_playlist_endpoint` in `fleet/api/health_api.py`. |
| `POST` | `/api/health/videos/youtube/add` | `add_youtube_video_endpoint` ([`fleet/api/health_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/health_api.py)) | Handler `add_youtube_video_endpoint` in `fleet/api/health_api.py`. |
| `POST` | `/api/health/videos/youtube/delete` | `delete_youtube_video_endpoint` ([`fleet/api/health_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/health_api.py)) | Handler `delete_youtube_video_endpoint` in `fleet/api/health_api.py`. |
| `GET` | `/api/health/youtube/oauth/status` | `get_youtube_oauth_status` ([`fleet/api/health_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/health_api.py)) | Handler `get_youtube_oauth_status` in `fleet/api/health_api.py`. |
| `GET` | `/api/health/youtube/oauth/callback` | `youtube_oauth_callback_endpoint` ([`fleet/api/health_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/health_api.py)) | Handles the browser redirect from Google OAuth2 consent and writes encrypted youtube_token.json. |
| `POST` | `/api/health/youtube/oauth/sync` | `sync_personal_youtube_playlists_oauth` ([`fleet/api/health_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/health_api.py)) | Authenticates with the user's personal Google login via OAuth2 (using fleet/data/credentials.json |
| `GET` | `/api/hyperscalers/providers` | `get_hyperscaler_providers` ([`fleet/api/hyperscalers_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/hyperscalers_api.py)) | Returns list of supported hyperscalers and their configured models. |
| `GET` | `/api/hyperscalers/dev_tools` | `get_developer_tools_status` ([`fleet/api/hyperscalers_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/hyperscalers_api.py)) | Returns detection status for GitHub Copilot, Claude Code, Antigravity, Gemini CLI, Amazon Q, Cursor, VS Code, and Ollama. |
| `POST` | `/api/hyperscalers/generate` | `post_hyperscaler_generate` ([`fleet/api/hyperscalers_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/hyperscalers_api.py)) | Executes a completion request through the unified HyperscalerGateway. |
| `POST` | `/api/hyperscalers/dev_tools/claude_code` | `post_execute_claude_code` ([`fleet/api/hyperscalers_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/hyperscalers_api.py)) | Executes a command via Claude Code CLI with Anthropic Direct fallback. |
| `POST` | `/api/hyperscalers/dev_tools/copilot` | `post_execute_copilot` ([`fleet/api/hyperscalers_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/hyperscalers_api.py)) | Executes a command via GitHub Copilot CLI with Azure OpenAI / GitHub Models fallback. |
| `POST` | `/api/hyperscalers/dev_tools/gemini_cli` | `post_execute_gemini_cli` ([`fleet/api/hyperscalers_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/hyperscalers_api.py)) | Executes a command via Google Gemini CLI with Gemini REST / Vertex AI fallback. |
| `POST` | `/api/hyperscalers/dev_tools/aws_q` | `post_execute_aws_q` ([`fleet/api/hyperscalers_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/hyperscalers_api.py)) | Executes a command via Amazon Q Developer CLI with AWS Bedrock fallback. |
| `POST` | `/api/hyperscalers/dev_tools/sync_copilot_instructions` | `post_sync_copilot_instructions` ([`fleet/api/hyperscalers_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/hyperscalers_api.py)) | Syncs .github/copilot-instructions.md for VS Code & Copilot alignment. |
| `POST` | `/api/hyperscalers/dev_tools/sync_all_instructions` | `post_sync_all_instructions` ([`fleet/api/hyperscalers_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/hyperscalers_api.py)) | Syncs .github/copilot-instructions.md, CLAUDE.md, and GEMINI.md across workspace. |
| `POST` | `/api/hyperscalers/configure_key` | `post_configure_hyperscaler_key` ([`fleet/api/hyperscalers_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/hyperscalers_api.py)) | Stores an API key or endpoint in Windows Credential Manager (DPAPI keyring) and runtime environment. |
| `GET` | `/api/mobile/gateway/status` | `get_mobile_gateway_status_endpoint` ([`fleet/api/mobile_tri_device_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/mobile_tri_device_api.py)) | TD-01: Returns Phase 1 Mobile Gateway & Tailscale WireGuard Mesh provisioning status, |
| `POST` | `/api/mobile/gateway/token` | `post_mobile_gateway_token_endpoint` ([`fleet/api/mobile_tri_device_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/mobile_tri_device_api.py)) | TD-01: Retrieves or rotates the 256-bit Mobile Bearer Token for iOS Shortcuts & Apple Watch. |
| `GET` | `/api/security/ca.crt` | `get_local_root_ca_certificate_endpoint` ([`fleet/api/mobile_tri_device_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/mobile_tri_device_api.py)) | TD-01: Serves `afcc_root_ca.crt` so iPhone/iPad Safari or Chrome can install the AFCC Root CA in 1 tap. |
| `POST` | `/api/mobile/health/ingest` | `post_mobile_health_ingest_endpoint` ([`fleet/api/mobile_tri_device_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/mobile_tri_device_api.py)) | TD-02: Receives Apple Watch & iPhone HealthKit telemetry, logs metrics to SQLite, |
| `GET` | `/api/mobile/health/status` | `get_mobile_health_status_endpoint` ([`fleet/api/mobile_tri_device_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/mobile_tri_device_api.py)) | TD-02: Returns the latest Apple Watch & iPhone HealthKit sync snapshot from the |
| `POST` | `/api/mobile/watch/verify_and_sync` | `post_verify_and_sync_apple_watch_endpoint` ([`fleet/api/mobile_tri_device_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/mobile_tri_device_api.py)) | Executes a transparent 5-step Apple Watch & iPhone connection verification and sync check: |
| `POST` | `/api/mobile/gateway/fix_firewall` | `post_fix_windows_firewall_for_mobile_bridge_endpoint` ([`fleet/api/mobile_tri_device_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/mobile_tri_device_api.py)) | Launches the standard Windows UAC elevation prompt (`ShellExecuteW(..., "runas", ...)`) |
| `POST` | `/api/mobile/gateway/open_wifi_settings` | `post_open_windows_wifi_or_firewall_settings_endpoint` ([`fleet/api/mobile_tri_device_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/mobile_tri_device_api.py)) | Opens Windows 10 Wi-Fi Network Settings (`ms-settings:network-wifi`) or Firewall Allowed Apps. |
| `POST` | `/api/mobile/health/import_export` | `post_import_apple_health_export_endpoint` ([`fleet/api/mobile_tri_device_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/mobile_tri_device_api.py)) | Imports a real Apple Health `export.xml` or `.json` file uploaded from the browser or iPhone. |
| `GET` | `/mobile-pair` | `get_mobile_pair_bridge_page_endpoint` ([`fleet/api/mobile_tri_device_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/mobile_tri_device_api.py)) | TD-04, TD-06, TD-08 & TD-11: Serves the responsive iOS 26.3.1 Safari Standalone PWA Shell & |
| `GET` | `/api/mobile/watch/complication` | `get_watch_complication_snapshot_endpoint` ([`fleet/api/mobile_tri_device_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/mobile_tri_device_api.py)) | TD-10: Ultra-compact (<2 KB, <5ms) watchOS Smart Stack Complication & iOS Lock Screen Widget snapshot. |
| `POST` | `/api/mobile/watch/complication` | `post_watch_complication_quick_action_endpoint` ([`fleet/api/mobile_tri_device_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/mobile_tri_device_api.py)) | TD-10: Executes a 1-tap Apple Watch complication quick action (+250ml Water or Close Top Action Item). |
| `POST` | `/api/mobile/payments/deeplink` | `post_mobile_payment_deeplink_endpoint` ([`fleet/api/mobile_tri_device_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/mobile_tri_device_api.py)) | TD-08 & TD-09: Generates RFC-compliant 1-Tap Open Payment Deep Links for iPhone |
| `POST` | `/api/mobile/payments/parse_receipt` | `post_mobile_parse_payment_receipt_endpoint` ([`fleet/api/mobile_tri_device_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/mobile_tri_device_api.py)) | TD-09 (EC-02, EC-06): Parses an iOS 26.3.1 Share Sheet receipt or Bank/UPI SMS confirmation |
| `GET` | `/api/mobile/workout/adaptation` | `get_mobile_workout_adaptation_endpoint` ([`fleet/api/mobile_tri_device_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/mobile_tri_device_api.py)) | TD-04: Automatically correlates Apple Watch overnight HRV (SDNN), Sleep duration, and Resting HR |
| `POST` | `/api/mobile/voice/relay` | `post_mobile_voice_relay_endpoint` ([`fleet/api/mobile_tri_device_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/mobile_tri_device_api.py)) | TD-05 & TD-11 (EC-07): Zero-Cert Mobile & Apple Watch Action Button Voice Relay ('Ask Mahadev'). |
| `GET` | `/api/mobile/outbox/status` | `get_mobile_outbox_status_endpoint` ([`fleet/api/mobile_tri_device_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/mobile_tri_device_api.py)) | TD-06: Returns the encrypted Offline Outbox replay ledger and last sync statistics. |
| `POST` | `/api/mobile/outbox/sync` | `post_mobile_outbox_sync_endpoint` ([`fleet/api/mobile_tri_device_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/mobile_tri_device_api.py)) | TD-06 (EC-08): Flushes offline mutations queued on the iPhone 15 (`localStorage` / IndexedDB / Shortcuts Spool) |
| `GET` | `/api/mobile/widgets/scriptable` | `get_mobile_scriptable_widget_endpoint` ([`fleet/api/mobile_tri_device_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/mobile_tri_device_api.py)) | TD-07 (EC-03): Zero-Xcode iOS 26.3.1 Home Screen & Lock Screen Widget generator + |
| `GET` | `/api/mobile/presence/nudge` | `get_mobile_presence_nudge_endpoint` ([`fleet/api/mobile_tri_device_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/mobile_tri_device_api.py)) | TD-12 (EC-02, EC-05): Evaluates Windows 10 Laptop Lock/Idle state + <2ms Bluetooth Registry |
| `POST` | `/api/mobile/presence/nudge` | `post_mobile_presence_nudge_endpoint` ([`fleet/api/mobile_tri_device_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/mobile_tri_device_api.py)) | TD-12: Dispatches an immediate Tri-Device Haptic / Bot / Toast Nudge to the user's |
| `GET` | `/api/mobile/audio/routing` | `get_mobile_audio_routing_endpoint` ([`fleet/api/mobile_tri_device_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/mobile_tri_device_api.py)) | EC-09 & TD-12: Returns the split multi-peripheral Bluetooth acoustic routing profile |
| `POST` | `/api/mobile/audio/routing` | `post_mobile_audio_routing_endpoint` ([`fleet/api/mobile_tri_device_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/mobile_tri_device_api.py)) | EC-09 & TD-12: Updates the split Bluetooth audio routing profile in SQLite settings. |
| `GET` | `/api/mobile/shortcuts/template` | `get_mobile_shortcuts_template_endpoint` ([`fleet/api/mobile_tri_device_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/mobile_tri_device_api.py)) | TD-03, TD-09, TD-10 & TD-11: Returns ready-to-import iOS 26.3.1 Shortcuts & Apple Watch Action Button recipes. |
| `GET` | `/api/github/projects/tri-device` | `get_github_tri_device_project_endpoint` ([`fleet/api/mobile_tri_device_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/mobile_tri_device_api.py)) | TD-12: Returns live Tri-Device GitHub Project telemetry, Milestones, and Deliverable Issues. |
| `POST` | `/api/github/projects/tri-device/sync` | `post_github_tri_device_project_sync_endpoint` ([`fleet/api/mobile_tri_device_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/mobile_tri_device_api.py)) | TD-12: Synchronizes Labels, Milestones, Master Epic, Issues TD-01..TD-12, and Docs/Wiki with GitHub. |
| `GET` | `/manifest.json` | `get_pwa_manifest_endpoint` ([`fleet/api/mobile_tri_device_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/mobile_tri_device_api.py)) | TD-03: Serves the W3C Progressive Web App manifest for iPhone 'Add to Home Screen'. |
| `GET` | `/sw.js` | `get_pwa_service_worker_endpoint` ([`fleet/api/mobile_tri_device_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/mobile_tri_device_api.py)) | TD-03: Serves the local-first Service Worker script (`/sw.js`). |
| `GET` | `/api/mobile/hardware/inventory` | `get_mobile_hardware_inventory_endpoint` ([`fleet/api/mobile_tri_device_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/mobile_tri_device_api.py)) | Returns the local-only Personal Hardware & Peripheral Inventory and the 10 |
| `POST` | `/api/mobile/hardware/inventory` | `post_mobile_hardware_inventory_endpoint` ([`fleet/api/mobile_tri_device_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/mobile_tri_device_api.py)) | Adds or updates a hardware device in the user's local-only encrypted hardware |
| `GET` | `/api/observability/overview` | `get_observability_overview_endpoint` ([`fleet/api/observability_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/observability_api.py)) | Returns today's Daily Refreshed Observability Digest, 4-level criticality rubric, KPIs & L4 queue. |
| `GET` | `/api/observability/feature` | `get_observability_feature_charts_endpoint` ([`fleet/api/observability_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/observability_api.py)) | Returns step-to-step hop waterfall, Lead/Lag trends, percentiles & causal findings for a feature/agent. |
| `POST` | `/api/observability/ingest` | `post_observability_ingest_endpoint` ([`fleet/api/observability_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/observability_api.py)) | Lightweight O(1) client/agent Lead, Lag & step-hop ingestion into the bounded in-memory ring buffer. |
| `POST` | `/api/observability/analyze` | `post_observability_analyze_endpoint` ([`fleet/api/observability_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/observability_api.py)) | Runs the 5-Gate Correlation-to-Causation sweep (respecting the Idle Resource Guard unless force=True). |
| `POST` | `/api/observability/overnight/run` | `post_observability_overnight_run_endpoint` ([`fleet/api/observability_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/observability_api.py)) | Triggers or dry-runs the Overnight Sleep-Window Auto-Upgrade Orchestrator (L1-L3 auto, L4 escalated). |
| `POST` | `/api/observability/decision` | `post_observability_decision_endpoint` ([`fleet/api/observability_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/observability_api.py)) | Records owner approval/deferral/rejection for an L4 Critical insight. |
| `POST` | `/api/observability/config` | `post_observability_config_endpoint` ([`fleet/api/observability_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/observability_api.py)) | Updates night sleep window hours, autonomous overnight upgrade toggle, and idle CPU/RAM thresholds. |
| `GET` | `/api/observability/events` | `get_observability_events_endpoint` ([`fleet/api/observability_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/observability_api.py)) | Lists fleet events, errors, alerts, warnings, and threshold breaches with optional filters. |
| `POST` | `/api/observability/events/resolve` | `post_observability_events_resolve_endpoint` ([`fleet/api/observability_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/observability_api.py)) | Acknowledges or resolves a fleet event / threshold alert. |
| `POST` | `/api/observability/thresholds/evaluate` | `post_observability_thresholds_evaluate_endpoint` ([`fleet/api/observability_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/observability_api.py)) | Harvests live Lead/Lag telemetry across all agents and evaluates every warning/critical/SLO threshold. |
| `POST` | `/api/observability/hypothesis/test` | `post_observability_hypothesis_test_endpoint` ([`fleet/api/observability_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/observability_api.py)) | Runs an interactive 5-Gate Correlation-to-Causation proof test on any chosen Lead -> Lag metric pair. |
| `POST` | `/api/observability/hypothesis/promote` | `post_observability_hypothesis_promote_endpoint` ([`fleet/api/observability_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/observability_api.py)) | Promotes a tested hypothesis or causal finding directly into the Feature Backlog as a planned improvement. |
| `GET` | `/api/observability/token_efficiency` | `get_observability_token_efficiency_endpoint` ([`fleet/api/observability_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/observability_api.py)) | Returns PAF deterministic tokens saved vs LLM tokens spent and all Lead/Lag efficiency ratios. |
| `POST` | `/api/observability/token_efficiency/record` | `post_observability_token_efficiency_record_endpoint` ([`fleet/api/observability_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/observability_api.py)) | Records a deterministic token-saving event or an LLM token-spend event into the PAF efficiency ledger. |
| `GET` | `/api/optimizer/diagnostics` | `get_diagnostics` ([`fleet/api/optimizer_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/optimizer_api.py)) | Handler `get_diagnostics` in `fleet/api/optimizer_api.py`. |
| `POST` | `/api/optimizer/clean_temp` | `post_clean_temp` ([`fleet/api/optimizer_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/optimizer_api.py)) | Handler `post_clean_temp` in `fleet/api/optimizer_api.py`. |
| `POST` | `/api/optimizer/flush_dns` | `post_flush_dns` ([`fleet/api/optimizer_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/optimizer_api.py)) | Handler `post_flush_dns` in `fleet/api/optimizer_api.py`. |
| `POST` | `/api/optimizer/purge_caches` | `post_purge_caches` ([`fleet/api/optimizer_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/optimizer_api.py)) | Handler `post_purge_caches` in `fleet/api/optimizer_api.py`. |
| `POST` | `/api/optimizer/optimize_ram` | `post_optimize_ram` ([`fleet/api/optimizer_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/optimizer_api.py)) | Handler `post_optimize_ram` in `fleet/api/optimizer_api.py`. |
| `POST` | `/api/optimizer/open_startup` | `post_open_startup` ([`fleet/api/optimizer_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/optimizer_api.py)) | Handler `post_open_startup` in `fleet/api/optimizer_api.py`. |
| `GET` | `/api/optimizer/upgrades` | `get_upgrades` ([`fleet/api/optimizer_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/optimizer_api.py)) | Handler `get_upgrades` in `fleet/api/optimizer_api.py`. |
| `POST` | `/api/optimizer/upgrades/run` | `post_run_upgrades` ([`fleet/api/optimizer_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/optimizer_api.py)) | Handler `post_run_upgrades` in `fleet/api/optimizer_api.py`. |
| `POST` | `/api/optimizer/upgrades/policy` | `post_upgrade_policy` ([`fleet/api/optimizer_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/optimizer_api.py)) | Handler `post_upgrade_policy` in `fleet/api/optimizer_api.py`. |
| `POST` | `/api/optimizer/auto_tune` | `post_auto_tune` ([`fleet/api/optimizer_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/optimizer_api.py)) | Handler `post_auto_tune` in `fleet/api/optimizer_api.py`. |
| `GET` | `/api/optimizer/startup/audit` | `get_startup_audit` ([`fleet/api/optimizer_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/optimizer_api.py)) | Returns full multi-surface Windows Startup inventory, Boot Event Log telemetry, triggers & HITL proposals. |
| `POST` | `/api/optimizer/startup/policy` | `post_startup_policy` ([`fleet/api/optimizer_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/optimizer_api.py)) | Updates Windows Startup trigger thresholds, drift detection, and audit frequency. |
| `POST` | `/api/optimizer/startup/action` | `post_startup_action` ([`fleet/api/optimizer_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/optimizer_api.py)) | Executes an explicit Human-in-the-Loop Windows Startup action (disable, delay, enable, trust, snooze). |
| `POST` | `/api/optimizer/startup/rollback` | `post_startup_rollback` ([`fleet/api/optimizer_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/optimizer_api.py)) | 1-Click rollback of a previously applied Windows Startup HITL optimization snapshot. |
| `GET` | `/api/optimizer/resources/audit` | `get_resources_audit` ([`fleet/api/optimizer_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/optimizer_api.py)) | Returns 4-tier Risk-Gated CPU & Memory process audit, Low-Risk auto candidates, and Medium/High HITL queue. |
| `POST` | `/api/optimizer/resources/policy` | `post_resources_policy` ([`fleet/api/optimizer_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/optimizer_api.py)) | Updates CPU/RAM trigger thresholds and autonomous Low-Risk toggle (Medium+ always requires human approval). |
| `POST` | `/api/optimizer/resources/auto_low_risk` | `post_resources_auto_low_risk` ([`fleet/api/optimizer_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/optimizer_api.py)) | Runs autonomous non-destructive optimization ONLY on Low-Risk background helpers (Medium/High held for HITL). |
| `POST` | `/api/optimizer/resources/action` | `post_resources_action` ([`fleet/api/optimizer_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/optimizer_api.py)) | Executes an explicit human-approved process action (trim_ram, lower_priority, restore_priority, pause, resume, kill, trust, snooze). |
| `GET` | `/api/optimizer/power/diagnostics` | `get_power_diagnostics` ([`fleet/api/optimizer_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/optimizer_api.py)) | Detects whether laptop slowness is caused by insufficient power input, weak charger, dead battery buffer, or Event 37 firmware throttling. |
| `POST` | `/api/optimizer/power/plan` | `post_power_plan` ([`fleet/api/optimizer_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/optimizer_api.py)) | Explicit HITL action to switch the active Windows Power Plan (balanced, high_performance, power_saver). |
| `GET` | `/api/optimizer/services/audit` | `get_services_audit` ([`fleet/api/optimizer_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/optimizer_api.py)) | Returns 4-tier Risk-Gated Windows Services inventory, true RAM/CPU tree attribution, and HITL proposals. |
| `POST` | `/api/optimizer/services/policy` | `post_services_policy` ([`fleet/api/optimizer_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/optimizer_api.py)) | Updates Windows Services bloat threshold policy (human approval invariant always enforced). |
| `POST` | `/api/optimizer/services/action` | `post_services_action` ([`fleet/api/optimizer_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/optimizer_api.py)) | Executes an explicit HITL action on 1 or more approved Windows Services (single UAC prompt for batches). |
| `POST` | `/api/optimizer/services/rollback` | `post_services_rollback` ([`fleet/api/optimizer_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/optimizer_api.py)) | 1-Click Rollback of a previously applied Windows Services HITL snapshot. |
| `POST` | `/api/studio/recorder/recommend_modality` | `post_recorder_recommend_modality_endpoint` ([`fleet/api/recorder_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/recorder_api.py)) | Handler `post_recorder_recommend_modality_endpoint` in `fleet/api/recorder_api.py`. |
| `GET` | `/api/studio/recorder/status` | `get_recorder_status_endpoint` ([`fleet/api/recorder_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/recorder_api.py)) | Handler `get_recorder_status_endpoint` in `fleet/api/recorder_api.py`. |
| `GET` | `/api/studio/recorder/sessions` | `get_recorder_sessions_endpoint` ([`fleet/api/recorder_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/recorder_api.py)) | Handler `get_recorder_sessions_endpoint` in `fleet/api/recorder_api.py`. |
| `POST` | `/api/studio/recorder/start` | `post_recorder_start_endpoint` ([`fleet/api/recorder_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/recorder_api.py)) | Handler `post_recorder_start_endpoint` in `fleet/api/recorder_api.py`. |
| `POST` | `/api/studio/recorder/stop` | `post_recorder_stop_endpoint` ([`fleet/api/recorder_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/recorder_api.py)) | Handler `post_recorder_stop_endpoint` in `fleet/api/recorder_api.py`. |
| `POST` | `/api/studio/recorder/event` | `post_recorder_event_endpoint` ([`fleet/api/recorder_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/recorder_api.py)) | Handler `post_recorder_event_endpoint` in `fleet/api/recorder_api.py`. |
| `POST` | `/api/studio/recorder/audio_segment` | `post_recorder_audio_segment_endpoint` ([`fleet/api/recorder_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/recorder_api.py)) | Handler `post_recorder_audio_segment_endpoint` in `fleet/api/recorder_api.py`. |
| `POST` | `/api/studio/recorder/mark_input` | `post_recorder_mark_input_endpoint` ([`fleet/api/recorder_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/recorder_api.py)) | Handler `post_recorder_mark_input_endpoint` in `fleet/api/recorder_api.py`. |
| `POST` | `/api/studio/recorder/convert` | `post_recorder_convert_endpoint` ([`fleet/api/recorder_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/recorder_api.py)) | Handler `post_recorder_convert_endpoint` in `fleet/api/recorder_api.py`. |
| `POST` | `/api/studio/recorder/run_tests` | `post_recorder_run_tests_endpoint` ([`fleet/api/recorder_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/recorder_api.py)) | Handler `post_recorder_run_tests_endpoint` in `fleet/api/recorder_api.py`. |
| `POST` | `/api/studio/recorder/sandbox_run` | `post_recorder_sandbox_run_endpoint` ([`fleet/api/recorder_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/recorder_api.py)) | Handler `post_recorder_sandbox_run_endpoint` in `fleet/api/recorder_api.py`. |
| `POST` | `/api/studio/recorder/heal` | `post_recorder_heal_endpoint` ([`fleet/api/recorder_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/recorder_api.py)) | Handler `post_recorder_heal_endpoint` in `fleet/api/recorder_api.py`. |
| `POST` | `/api/studio/recorder/publish` | `post_recorder_publish_endpoint` ([`fleet/api/recorder_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/recorder_api.py)) | Handler `post_recorder_publish_endpoint` in `fleet/api/recorder_api.py`. |
| `POST` | `/api/studio/workflows/run` | `post_studio_workflow_run_endpoint` ([`fleet/api/recorder_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/recorder_api.py)) | Handler `post_studio_workflow_run_endpoint` in `fleet/api/recorder_api.py`. |
| `POST` | `/api/studio/workflows/resume` | `post_studio_workflow_resume_endpoint` ([`fleet/api/recorder_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/recorder_api.py)) | Handler `post_studio_workflow_resume_endpoint` in `fleet/api/recorder_api.py`. |
| `GET` | `/api/sdd/status` | `get_sdd_status` ([`fleet/api/sdd_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/sdd_api.py)) | Handler `get_sdd_status` in `fleet/api/sdd_api.py`. |
| `POST` | `/api/sdd/specs` | `post_sdd_create_spec` ([`fleet/api/sdd_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/sdd_api.py)) | Handler `post_sdd_create_spec` in `fleet/api/sdd_api.py`. |
| `POST` | `/api/sdd/gate_approve` | `post_sdd_gate_approve` ([`fleet/api/sdd_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/sdd_api.py)) | Handler `post_sdd_gate_approve` in `fleet/api/sdd_api.py`. |
| `POST` | `/api/sdd/cpg_query` | `post_sdd_cpg_query` ([`fleet/api/sdd_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/sdd_api.py)) | Handler `post_sdd_cpg_query` in `fleet/api/sdd_api.py`. |
| `POST` | `/api/sdd/analyze` | `post_sdd_analyze` ([`fleet/api/sdd_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/sdd_api.py)) | Handler `post_sdd_analyze` in `fleet/api/sdd_api.py`. |
| `POST` | `/api/sdd/hook_mode` | `post_sdd_hook_mode` ([`fleet/api/sdd_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/sdd_api.py)) | Handler `post_sdd_hook_mode` in `fleet/api/sdd_api.py`. |
| `GET` | `/api/sdd/metrics` | `get_sdd_metrics` ([`fleet/api/sdd_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/sdd_api.py)) | Handler `get_sdd_metrics` in `fleet/api/sdd_api.py`. |
| `GET` | `/api/legal/status` | `get_legal_status` ([`fleet/api/sdd_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/sdd_api.py)) | Handler `get_legal_status` in `fleet/api/sdd_api.py`. |
| `POST` | `/api/legal/acknowledge` | `post_legal_acknowledge` ([`fleet/api/sdd_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/sdd_api.py)) | Handler `post_legal_acknowledge` in `fleet/api/sdd_api.py`. |
| `GET` | `/api/sdd/visualize` | `get_sdd_visualize` ([`fleet/api/sdd_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/sdd_api.py)) | Handler `get_sdd_visualize` in `fleet/api/sdd_api.py`. |
| `POST` | `/api/sdd/rl_record` | `post_sdd_rl_record` ([`fleet/api/sdd_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/sdd_api.py)) | Handler `post_sdd_rl_record` in `fleet/api/sdd_api.py`. |
| `POST` | `/api/sdd/gnn_calibrate` | `post_sdd_gnn_calibrate` ([`fleet/api/sdd_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/sdd_api.py)) | Handler `post_sdd_gnn_calibrate` in `fleet/api/sdd_api.py`. |
| `GET` | `/api/sdd/github/status` | `get_sdd_github_status` ([`fleet/api/sdd_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/sdd_api.py)) | Handler `get_sdd_github_status` in `fleet/api/sdd_api.py`. |
| `POST` | `/api/sdd/github/sync` | `post_sdd_github_sync` ([`fleet/api/sdd_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/sdd_api.py)) | Handler `post_sdd_github_sync` in `fleet/api/sdd_api.py`. |
| `GET` | `/api/sdd/dossier` | `get_sdd_pre_commit_dossier` ([`fleet/api/sdd_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/sdd_api.py)) | Handler `get_sdd_pre_commit_dossier` in `fleet/api/sdd_api.py`. |
| `POST` | `/api/sdd/pre_commit_signoff` | `post_sdd_pre_commit_signoff` ([`fleet/api/sdd_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/sdd_api.py)) | Handler `post_sdd_pre_commit_signoff` in `fleet/api/sdd_api.py`. |
| `GET` | `/api/sdd/github/capabilities` | `get_sdd_github_capabilities` ([`fleet/api/sdd_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/sdd_api.py)) | Handler `get_sdd_github_capabilities` in `fleet/api/sdd_api.py`. |
| `GET` | `/api/sdd/github/sarif` | `get_sdd_github_sarif` ([`fleet/api/sdd_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/sdd_api.py)) | Handler `get_sdd_github_sarif` in `fleet/api/sdd_api.py`. |
| `GET` | `/api/sdd/compliance_matrix` | `get_sdd_compliance_matrix` ([`fleet/api/sdd_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/sdd_api.py)) | Handler `get_sdd_compliance_matrix` in `fleet/api/sdd_api.py`. |
| `POST` | `/api/sdd/privacy_scan` | `post_sdd_privacy_scan` ([`fleet/api/sdd_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/sdd_api.py)) | Handler `post_sdd_privacy_scan` in `fleet/api/sdd_api.py`. |
| `GET` | `/api/sdd/biverify` | `get_sdd_biverify` ([`fleet/api/sdd_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/sdd_api.py)) | Handler `get_sdd_biverify` in `fleet/api/sdd_api.py`. |
| `POST` | `/api/sdd/biverify` | `post_sdd_biverify` ([`fleet/api/sdd_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/sdd_api.py)) | Handler `post_sdd_biverify` in `fleet/api/sdd_api.py`. |
| `GET` | `/api/sdd/batch/status` | `get_sdd_batch_status` ([`fleet/api/sdd_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/sdd_api.py)) | Handler `get_sdd_batch_status` in `fleet/api/sdd_api.py`. |
| `POST` | `/api/sdd/batch/mode` | `post_sdd_batch_mode` ([`fleet/api/sdd_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/sdd_api.py)) | Handler `post_sdd_batch_mode` in `fleet/api/sdd_api.py`. |
| `POST` | `/api/sdd/batch/signoff` | `post_sdd_batch_signoff` ([`fleet/api/sdd_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/sdd_api.py)) | Handler `post_sdd_batch_signoff` in `fleet/api/sdd_api.py`. |
| `GET` | `/api/sdd/github/issues_projects` | `get_sdd_github_issues_projects` ([`fleet/api/sdd_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/sdd_api.py)) | Handler `get_sdd_github_issues_projects` in `fleet/api/sdd_api.py`. |
| `POST` | `/api/sdd/github/issues_projects/sync` | `post_sdd_github_issues_projects_sync` ([`fleet/api/sdd_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/sdd_api.py)) | Handler `post_sdd_github_issues_projects_sync` in `fleet/api/sdd_api.py`. |
| `POST` | `/api/sdd/github/issues_projects/triage` | `post_sdd_github_issues_projects_triage` ([`fleet/api/sdd_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/sdd_api.py)) | Handler `post_sdd_github_issues_projects_triage` in `fleet/api/sdd_api.py`. |
| `GET` | `/api/sdd/github/security_quality` | `get_sdd_github_security_quality` ([`fleet/api/sdd_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/sdd_api.py)) | Handler `get_sdd_github_security_quality` in `fleet/api/sdd_api.py`. |
| `POST` | `/api/sdd/github/security_quality/audit` | `post_sdd_github_security_quality_audit` ([`fleet/api/sdd_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/sdd_api.py)) | Handler `post_sdd_github_security_quality_audit` in `fleet/api/sdd_api.py`. |
| `GET` | `/api/settings` | `get_fleet_settings` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Returns global fleet settings, preferences, and all discovered agents with activation state. |
| `POST` | `/api/settings` | `update_fleet_settings` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Updates global fleet settings and preferences in the database. |
| `POST` | `/api/settings/agents/toggle` | `toggle_agent_activation` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Activates or deactivates an agent by ID at runtime and persists state. |
| `POST` | `/api/settings/agents/customize` | `customize_agent_settings` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Customizes an agent's display properties, LLM model, prompt, or default status. |
| `POST` | `/api/settings/agents/reset` | `reset_agent_settings` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Resets an agent back to factory built-in configuration. |
| `POST` | `/api/settings/agents/delete` | `delete_custom_agent_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Permanently deletes a custom/catalog agent from custom_agents and unregisters it live. |
| `POST` | `/api/settings/backup/snapshot` | `create_backup_snapshot` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Creates an immediate snapshot backup of the database and agent overrides. |
| `GET` | `/api/settings/version` | `get_fleet_version_status` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Returns the current running version, latest GitHub release version, and update status. |
| `POST` | `/api/settings/version/check` | `check_fleet_version_update` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Forces an immediate check against GitHub Releases for new updates. |
| `POST` | `/api/settings/version/upgrade` | `apply_fleet_update` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Downloads/applies the latest release from GitHub (via git pull or zipball). |
| `GET` | `/api/settings/agents/catalog` | `get_agent_catalog_list` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Returns downloadable agents catalog with current installation status. |
| `POST` | `/api/settings/agents/catalog/install` | `install_catalog_agent` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Downloads and installs a new agent from the catalog into custom_agents. |
| `GET` | `/api/studio/blueprints` | `get_studio_blueprints_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Phase 2-6: Returns curated 1-click starter blueprints, Multi-Agent Squads, UI blocks, EventBus triggers, Outbound Actions, and Document Scenarios. |
| `POST` | `/api/studio/squads/deploy` | `deploy_agent_squad_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Phase 6: Scaffolds, registers, schedules, and wires an entire Multi-Agent Squad in 1 click. |
| `POST` | `/api/studio/documents/analyze` | `analyze_studio_document_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Phase 5 & Multi-Attachment Studio Workflow: Analyzes one or multiple uploaded attachments |
| `POST` | `/api/studio/dry_run` | `dry_run_agent_studio_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Phase 2: Validates AST, sandbox permissions, and simulates an agent dry-run before activation. |
| `POST` | `/api/studio/synthesize` | `synthesize_agent_studio_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | UX-01: Zero-Code Natural-Language Agent Studio synthesizer endpoint. |
| `POST` | `/api/studio/evolve/suggestions` | `generate_studio_evolve_suggestions_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | AI Evolution Advisor: Automatically analyzes an existing custom agent via AFCC's connected LLM |
| `POST` | `/api/studio/evolve/parse_custom` | `parse_custom_evolve_improvement_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Parses a user-entered custom evolution improvement into a structured Studio blueprint patch |
| `POST` | `/api/studio/evolve/improvise` | `improvise_evolve_prompt_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Context-Aware Prompt Improviser: Enhances/improvises the user's manual improvement text |
| `GET` | `/api/studio/evolve/status` | `get_agent_evolve_status_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Returns live self-improvement status, Feature Backlog linkage (#BL-id), step-by-step execution |
| `POST` | `/api/studio/evolve/dismiss` | `dismiss_agent_self_improvement_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Removes a completed self-improvement item from the active agent_evolution list |
| `POST` | `/api/settings/agents/create` | `create_new_agent_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Scaffolds, registers, schedules, and activates a brand-new custom agent package. |
| `POST` | `/api/settings/agents/evolve` | `evolve_custom_agent_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Phase 2 & 3: Evolves an existing custom agent's UI blocks, fields, schedule, triggers, and code in-place. |
| `GET` | `/api/settings/agents/revisions` | `list_custom_agent_revisions_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Phase 4: Lists saved blueprint revision snapshots for an evolved custom agent. |
| `POST` | `/api/settings/agents/rollback` | `rollback_custom_agent_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Phase 4: Restores a custom agent's blueprint from a saved revision while preserving SQLite records. |
| `POST` | `/api/settings/agents/clone` | `clone_custom_agent_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Phase 3: Clones an existing agent into a fresh custom agent blueprint without copying private SQLite data. |
| `POST` | `/api/studio/deep_build` | `deep_build_agent_studio_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Phase 3: 1-Click 'Deep-Build with Antigravity' Direct Bridge. |
| `POST` | `/api/studio/events/emit` | `emit_studio_event_trigger_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Phase 3: Dispatches a canonical Fleet EventBus trigger to all subscribed playbooks & custom agents. |
| `GET` | `/api/discovery/recommendations` | `get_discovery_recommendations_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | UX-02: Returns ranked agent recommendations mined from local workstation telemetry ($0.00). |
| `POST` | `/api/discovery/spawn` | `spawn_discovery_recommendation_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | UX-02 -> UX-01: Scaffolds, schedules, and activates a recommended agent in 1 click. |
| `GET` | `/api/playbooks` | `get_playbooks_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | UX-03: Lists all configured multi-agent playbooks. |
| `POST` | `/api/playbooks` | `save_playbook_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | UX-03: Creates or updates a multi-agent playbook. |
| `POST` | `/api/playbooks/run` | `run_playbook_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | UX-03: Executes a multi-agent playbook immediately. |
| `GET` | `/api/agents/export` | `export_agent_pack_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | UX-04: Exports an agent as a SHA-256 verified .fleetagent JSON bundle. |
| `POST` | `/api/agents/import` | `import_agent_pack_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | UX-04: Audits and imports a .fleetagent JSON bundle into custom_agents, syncing schedule & triggers. |
| `GET` | `/api/omnibar/commands` | `get_omnibar_commands_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | UX-05: Lists all @agent slash commands and omnibar shortcuts across active agents. |
| `POST` | `/api/omnibar/execute` | `execute_omnibar_query_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | UX-05: Executes an Omnibar @agent command or Tier-0 query and returns an inline card. |
| `GET` | `/api/settings/onboarding` | `get_onboarding_state_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | UX-06: Returns persona profiles and current onboarding state. |
| `POST` | `/api/settings/onboarding` | `post_onboarding_apply_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | UX-06: Atomically applies persona bundle, daily rhythm, layout, theme, and pinned tabs. |
| `GET` | `/api/notifications/nudges` | `get_smart_nudges_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | UX-07: Lists batched Smart Nudge Digest items and delivered actionable notification cards. |
| `POST` | `/api/notifications/nudges` | `post_smart_nudge_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | UX-07: Dispatches or batches a notification card based on FocusGuard state. |
| `POST` | `/api/notifications/nudges/flush` | `post_flush_nudges_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | UX-07: Flushes all queued Smart Nudge Digest notifications. |
| `POST` | `/api/notifications/nudges/action` | `post_nudge_action_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | UX-07: Executes a 1-click button action on a Smart Nudge notification card. |
| `POST` | `/api/notifications/focus` | `post_focus_mode_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | UX-07: Toggles Focus Mode / Do-Not-Disturb for a specified duration. |
| `POST` | `/api/agents/dry_run` | `post_agent_dry_run_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | UX-08: Simulates an agent task in a dry-run savepoint sandbox without persisting DB writes. |
| `GET` | `/api/agents/undo` | `get_agent_undo_journal_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | UX-08: Lists recent reversible mutations in `agent_undo_journal`. |
| `POST` | `/api/agents/undo` | `post_agent_undo_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | UX-08: Reverts a specific `journal_id` (or the latest unreverted mutation) in 1 click. |
| `GET` | `/api/overview/widgets` | `get_overview_micro_widgets_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | UX-09: Aggregates `get_micro_widget()` payloads for all user-pinned agents in <15ms. |
| `POST` | `/api/overview/widgets/pin` | `post_pin_overview_widget_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | UX-09: Pins, unpins, or reorders agent micro-widgets on the Overview Executive Cockpit. |
| `GET` | `/api/voice/activities` | `get_voice_activities_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Returns the catalog of bi-directional voice-linked AFCC activities across all agents. |
| `GET` | `/api/voice/action_items` | `get_voice_action_items_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Returns open and closed action items for the Mahadev <15ms Client Reflex Cache. |
| `POST` | `/api/voice/converse` | `post_voice_converse_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Bi-Directional Audio Conversation endpoint: executes linked activities and returns spoken reply + streaming clauses. |
| `POST` | `/api/voice/stream` | `post_voice_stream_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Ultra-Low-Latency Clause-Streaming Voice Endpoint: |
| `POST` | `/api/voice/speculate` | `post_voice_speculate_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | LiveKit-Inspired Pre-Emptive Speculative Read-Only Voice Pre-Warm Endpoint. |
| `GET` | `/api/voice/voiceprint` | `get_voiceprint_profile_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Returns the user's enrolled biometric speaker voiceprint profile, 5-phase script, and sandbox accuracy metrics. |
| `GET` | `/api/voice/voiceprint/audio` | `get_voiceprint_audio_replay_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Streams or returns the saved voiceprint audio sample for replay. |
| `POST` | `/api/voice/voiceprint` | `save_voiceprint_profile_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Stages a recorded voiceprint audio file for replay & user confirmation (`stage_only: True`), |
| `POST` | `/api/voice/voiceprint/verify` | `post_verify_voiceprint_sandbox_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | Evaluates a live or simulated speaker sample against the enrolled 12-D biometric voiceprint, |
| `GET` | `/api/voice/diagnostics` | `get_voice_diagnostics_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | [JV-16] & [MV-10] Returns Mahadev zero-token performance, latency, channel, and biometric security diagnostics. |
| `POST` | `/api/omnibar/voice` | `post_omnibar_voice_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | UX-10: Transcribes/normalizes spoken voice commands into the Tier-0 Omnibar router at $0.00. |
| `GET` | `/api/tray/status` | `get_tray_status_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | UX-10: Returns System Tray Companion status, Harmony score, and hotkey bindings. |
| `POST` | `/api/tray/action` | `post_tray_action_endpoint` ([`fleet/api/settings_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/settings_api.py)) | UX-10: Executes a System Tray Companion quick-menu action. |
| `GET` | `/api/skydive/state` | `get_skydive_state` ([`fleet/api/skydive_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/skydive_api.py)) | Handler `get_skydive_state` in `fleet/api/skydive_api.py`. |
| `POST` | `/api/skydive/start` | `post_skydive_start` ([`fleet/api/skydive_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/skydive_api.py)) | Handler `post_skydive_start` in `fleet/api/skydive_api.py`. |
| `POST` | `/api/skydive/stop` | `post_skydive_stop` ([`fleet/api/skydive_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/skydive_api.py)) | Handler `post_skydive_stop` in `fleet/api/skydive_api.py`. |
| `POST` | `/api/skydive/config` | `post_skydive_config` ([`fleet/api/skydive_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/skydive_api.py)) | Handler `post_skydive_config` in `fleet/api/skydive_api.py`. |
| `POST` | `/api/skydive/capture` | `post_skydive_capture` ([`fleet/api/skydive_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/skydive_api.py)) | Handler `post_skydive_capture` in `fleet/api/skydive_api.py`. |
| `POST` | `/api/skydive/directive` | `post_skydive_directive` ([`fleet/api/skydive_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/skydive_api.py)) | Handler `post_skydive_directive` in `fleet/api/skydive_api.py`. |
| `POST` | `/api/skydive/overlay` | `post_skydive_overlay` ([`fleet/api/skydive_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/skydive_api.py)) | Handler `post_skydive_overlay` in `fleet/api/skydive_api.py`. |
| `POST` | `/api/skydive/hitl` | `post_skydive_hitl` ([`fleet/api/skydive_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/skydive_api.py)) | Handler `post_skydive_hitl` in `fleet/api/skydive_api.py`. |
| `GET` | `/api/briefing` | `get_briefing` ([`fleet/api/system_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/system_api.py)) | Handler `get_briefing` in `fleet/api/system_api.py`. |
| `GET` | `/api/logs` | `get_logs` ([`fleet/api/system_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/system_api.py)) | Handler `get_logs` in `fleet/api/system_api.py`. |
| `GET` | `/api/status` | `get_status` ([`fleet/api/system_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/system_api.py)) | Handler `get_status` in `fleet/api/system_api.py`. |
| `GET` | `/api/version` | `get_version` ([`fleet/api/system_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/system_api.py)) | Handler `get_version` in `fleet/api/system_api.py`. |
| `GET` | `/api/diagnostics/health` | `get_diagnostics_health` ([`fleet/api/system_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/system_api.py)) | Deep runtime health & feature parity verification endpoint. |
| `GET` | `/api/release_notes` | `get_release_notes` ([`fleet/api/system_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/system_api.py)) | Handler `get_release_notes` in `fleet/api/system_api.py`. |
| `POST` | `/api/notify` | `post_notify` ([`fleet/api/system_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/system_api.py)) | Handler `post_notify` in `fleet/api/system_api.py`. |
| `GET` | `/api/test_results` | `get_test_results` ([`fleet/api/system_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/system_api.py)) | Handler `get_test_results` in `fleet/api/system_api.py`. |
| `GET` | `/api/integration_coverage` | `get_integration_coverage` ([`fleet/api/system_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/system_api.py)) | Handler `get_integration_coverage` in `fleet/api/system_api.py`. |
| `POST` | `/api/run_tests` | `post_run_tests` ([`fleet/api/system_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/system_api.py)) | Handler `post_run_tests` in `fleet/api/system_api.py`. |
| `GET` | `/api/security/scan` | `get_security_scan` ([`fleet/api/system_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/system_api.py)) | Handler `get_security_scan` in `fleet/api/system_api.py`. |
| `POST` | `/api/security/scan` | `post_security_scan` ([`fleet/api/system_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/system_api.py)) | Handler `post_security_scan` in `fleet/api/system_api.py`. |
| `GET` | `/api/security/sbom` | `get_security_sbom` ([`fleet/api/system_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/system_api.py)) | Handler `get_security_sbom` in `fleet/api/system_api.py`. |
| `GET` | `/api/security/token_stats` | `get_security_token_stats` ([`fleet/api/system_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/system_api.py)) | Handler `get_security_token_stats` in `fleet/api/system_api.py`. |
| `GET` | `/api/security/doctor` | `get_security_doctor` ([`fleet/api/system_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/system_api.py)) | Handler `get_security_doctor` in `fleet/api/system_api.py`. |
| `GET` | `/api/diagnostics/log-analysis` | `get_log_analysis` ([`fleet/api/system_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/system_api.py)) | Handler `get_log_analysis` in `fleet/api/system_api.py`. |
| `POST` | `/api/diagnostics/log-analysis/run` | `post_log_analysis_run` ([`fleet/api/system_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/system_api.py)) | Handler `post_log_analysis_run` in `fleet/api/system_api.py`. |
| `GET` | `/api/diagnostics/auto-improvements` | `get_auto_improvements` ([`fleet/api/system_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/system_api.py)) | Handler `get_auto_improvements` in `fleet/api/system_api.py`. |
| `GET` | `/api/mind/status` | `get_mind_status` ([`fleet/api/system_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/system_api.py)) | Handler `get_mind_status` in `fleet/api/system_api.py`. |
| `GET` | `/api/mind/insights` | `get_mind_insights` ([`fleet/api/system_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/system_api.py)) | Handler `get_mind_insights` in `fleet/api/system_api.py`. |
| `GET` | `/api/mind/critiques` | `get_mind_critiques` ([`fleet/api/system_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/system_api.py)) | Handler `get_mind_critiques` in `fleet/api/system_api.py`. |
| `GET` | `/api/mind/soul/audits` | `get_mind_soul_audits` ([`fleet/api/system_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/system_api.py)) | Handler `get_mind_soul_audits` in `fleet/api/system_api.py`. |
| `POST` | `/api/mind/critique` | `post_mind_critique` ([`fleet/api/system_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/system_api.py)) | Handler `post_mind_critique` in `fleet/api/system_api.py`. |
| `POST` | `/api/mind/dream` | `post_mind_dream` ([`fleet/api/system_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/system_api.py)) | Handler `post_mind_dream` in `fleet/api/system_api.py`. |
| `POST` | `/api/mind/soul/audit` | `post_mind_soul_audit` ([`fleet/api/system_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/system_api.py)) | Handler `post_mind_soul_audit` in `fleet/api/system_api.py`. |
| `POST` | `/api/mind/self_improve` | `post_mind_self_improve` ([`fleet/api/system_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/system_api.py)) | Handler `post_mind_self_improve` in `fleet/api/system_api.py`. |
| `POST` | `/api/mind/heal` | `post_mind_heal` ([`fleet/api/system_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/system_api.py)) | Handler `post_mind_heal` in `fleet/api/system_api.py`. |
| `GET` | `/api/architecture/manifest` | `get_architecture_manifest_endpoint` ([`fleet/api/system_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/system_api.py)) | Returns the complete API-First & MCP-Ready Architecture Manifest and Project Badge Matrix. |
| `GET` | `/api/openapi.json` | `get_openapi_spec_endpoint` ([`fleet/api/system_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/system_api.py)) | Returns the auto-generated OpenAPI 3.1.0 specification for all registered AFCC & Fleet routes. |
| `GET` | `/api/mcp/tools` | `get_mcp_tools_endpoint` ([`fleet/api/system_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/system_api.py)) | Lists all registered FastMCP tools and their parameter schemas over HTTP JSON. |
| `POST` | `/api/mcp/call` | `post_mcp_call_endpoint` ([`fleet/api/system_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/system_api.py)) | Invokes any registered `fleet_*` FastMCP tool over HTTP JSON. |
| `GET` | `/api/guardian/status` | `get_proactive_guardian_status` ([`fleet/api/system_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/system_api.py)) | Returns latest 4-pillar autonomous health report, auto-fixes applied, HITL queue & policy. |
| `POST` | `/api/guardian/sweep` | `post_proactive_guardian_sweep` ([`fleet/api/system_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/system_api.py)) | Executes an immediate 4-pillar diagnostic & Low-Risk autonomous self-healing sweep ($0.00). |
| `POST` | `/api/guardian/policy` | `post_proactive_guardian_policy` ([`fleet/api/system_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/system_api.py)) | Updates autonomous Proactive Fleet Guardian thresholds & scheduling policy. |
| `GET` | `/api/tasks` | `get_tasks` ([`fleet/api/tasks_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/tasks_api.py)) | Handler `get_tasks` in `fleet/api/tasks_api.py`. |
| `GET` | `/api/tasks/unified` | `get_unified_tasks` ([`fleet/api/tasks_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/tasks_api.py)) | Handler `get_unified_tasks` in `fleet/api/tasks_api.py`. |
| `POST` | `/api/tasks/unified_action` | `post_unified_task_action` ([`fleet/api/tasks_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/tasks_api.py)) | Handler `post_unified_task_action` in `fleet/api/tasks_api.py`. |
| `POST` | `/api/tasks` | `create_task` ([`fleet/api/tasks_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/tasks_api.py)) | Handler `create_task` in `fleet/api/tasks_api.py`. |
| `POST` | `/api/tasks/toggle` | `toggle_task` ([`fleet/api/tasks_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/tasks_api.py)) | Handler `toggle_task` in `fleet/api/tasks_api.py`. |
| `POST` | `/api/tasks/update` | `update_task_endpoint` ([`fleet/api/tasks_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/tasks_api.py)) | Handler `update_task_endpoint` in `fleet/api/tasks_api.py`. |
| `POST` | `/api/tasks/delete` | `delete_task` ([`fleet/api/tasks_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/tasks_api.py)) | Handler `delete_task` in `fleet/api/tasks_api.py`. |
| `GET` | `/api/routines` | `get_routines` ([`fleet/api/tasks_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/tasks_api.py)) | Handler `get_routines` in `fleet/api/tasks_api.py`. |
| `POST` | `/api/routines/toggle` | `toggle_routine` ([`fleet/api/tasks_api.py`](https://github.com/macazaka/personal-agentic-fleet/blob/main/fleet/api/tasks_api.py)) | Handler `toggle_routine` in `fleet/api/tasks_api.py`. |
<!-- AUTO-API-ROUTES:END -->
