# 03 — High-Level Design (`SDD-BATCH-RELEASE-010`)

## 1. Stage-Specific Deep Research (`HLD` Creation — Objective Complexity Tier `OCT-3`, `SCI = 0.56`, 3 Rounds)
- **Round 1 (Cohesion & Zero-Bloat Placement)**: Extending `AutonomousSDDPipeline` (`HLD-BAT-PIPE`) with batch queue management keeps all Phase A/B/C lifecycle state in one cohesive orchestrator without adding unnecessary database tables (reuses `sdd_specs.stage` + `settings` key `sdd_commit_cadence_mode`).
- **Round 2 (Hook Gatekeeper Multi-Spec Invariant)**: `HLD-BAT-HOOK` evaluates the full active spec set (`list_sdd_specs(limit=50)`): `git commit/push` requires `len(verified_unsigned) == 0 and len(signed_or_live) >= 1`, guaranteeing no unsigned `VERIFIED` upgrade ever leaks to GitHub prematurely while allowing unlimited local upgrades beforehand.
- **Round 3 (Polar-Obsidian Batch UX)**: `HLD-BAT-UI` embeds a 1-click **`✍️ Sign Off Entire Batch (N)`** action right inside the SDD Cockpit header & dossier API.

## 2. Container Architecture & Component Allocation (`[HLD-BAT-*]`)

```mermaid
flowchart LR
    PIPE["HLD-BAT-PIPE: AutonomousSDDPipeline Batch Queue Manager"] --> HOOK["HLD-BAT-HOOK: Multi-Spec Antigravity Hook Gatekeeper"]
    PIPE --> API["HLD-BAT-API: /api/sdd/batch/* + Dossier Endpoints"]
    API --> UI["HLD-BAT-UI: Polar-Obsidian Batch Bar (sdd.js) & Mahadev Voice"]
    PIPE --> GOV["HLD-BAT-GOV: CONSTITUTION.md & .agents Rules"]
```

| HLD Component ID | Component Name | Allocated LLRs (`Forward & Reverse`) | Responsibility |
| :--- | :--- | :--- | :--- |
| `HLD-BAT-PIPE` | `Batch Queue & Go-Live Orchestrator` | `LLR-BAT-001A`, `LLR-BAT-003A`, `LLR-BAT-004A` (`REQ-BAT-001`, `REQ-BAT-003`, `REQ-BAT-004`) | Manages `manual_batch` cadence, `get_batch_queue_status`, `batch_signoff_verified_specs`, and `execute_batch_post_signoff_github_golive`. |
| `HLD-BAT-HOOK` | `Multi-Spec Hook Gatekeeper` | `LLR-BAT-002A` (`REQ-BAT-002`) | Allows multi-upgrade local coding while hard-blocking `git commit/push` until batch sign-off. |
| `HLD-BAT-API` | `Batch REST Endpoints` | `LLR-BAT-004A`, `LLR-BAT-005A` (`REQ-BAT-004`, `REQ-BAT-005`) | Exposes `/api/sdd/batch/status`, `/api/sdd/batch/mode`, and `/api/sdd/batch/signoff`. |
| `HLD-BAT-UI` | `SDD Cockpit Batch Banner & Voice` | `LLR-BAT-005A` (`REQ-BAT-005`) | Renders Polar-Obsidian batch queue bar in `sdd.js` and handles `sdd:batch_status` in `omnibar_dispatcher.py`. |
| `HLD-BAT-GOV` | `Constitution & Workflow Rules` | `LLR-BAT-006A` (`REQ-BAT-006`) | Codifies user-controlled batch commits across `CONSTITUTION.md` and `.agents/`. |

## 3. Bidirectional Verification Gate 2: `HLD <-> LLR` (+ Objective-Complexity Deep Research)
- **Verification Deep Research (`OCT-3`, 3 Axes Verified)**:
  1. *Zero Schema Migration Risk*: Reusing `sdd_specs` + `settings` requires `0` SQLite `ALTER TABLE` changes.
  2. *Idempotency*: Calling `batch_signoff_verified_specs()` twice is idempotent (returns already-signed specs cleanly without throwing stage errors).
  3. *CodeQL Stdout Invariant*: `HLD-BAT-HOOK` preserves `_STATIC_HOOK_REASONS` compile-time constants (`0` CodeQL logging taint).
- **Forward Check (`LLR -> HLD`)**: `6/6` LLR items (`LLR-BAT-001A`..`LLR-BAT-006A`) allocated across `HLD-BAT-PIPE`, `HLD-BAT-HOOK`, `HLD-BAT-API`, `HLD-BAT-UI`, and `HLD-BAT-GOV` (`100.0%`).
- **Reverse Check (`LLR <- HLD`)**: `5/5` HLD components trace back to authorizing LLRs (`0` unjustified HLD components, `100.0%`).
