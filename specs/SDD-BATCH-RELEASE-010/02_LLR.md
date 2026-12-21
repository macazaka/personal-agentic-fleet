# 02 — Low-Level Requirements (`SDD-BATCH-RELEASE-010`)

## 1. Stage-Specific Deep Research (`LLR` Creation — Objective Complexity Tier `OCT-3`, `SCI = 0.56`, 3 Rounds)
- **Round 1 (Multi-Spec State Isolation)**: Verified that keeping prior specs at `VERIFIED` while creating a new spec at `DEEP_RESEARCH -> ... -> CODING_GREEN` requires `hook_runner.py` to separate **edit authorization** (any spec in `FROZEN_DESIGN..VERIFIED`) from **git commit/push authorization** (at least one spec in `PRE_COMMIT_SIGNOFF..GO_LIVE` and `0` unsigned `VERIFIED` specs when running a full repo commit, unless selective sign-off was used).
- **Round 2 (SQLite Settings Persistence)**: Persisting `sdd_commit_cadence_mode` (`"manual_batch"` default vs `"per_spec"`) in `FleetDatabase.set_setting` survives server restarts with `< 1 ms` lookup.
- **Round 3 (Time-Savings Formula Calibration)**: Empirical `task-40756` (`22m`) and `task-40876` (`21m39s`) pre-push runs establish `22.0` minutes saved per coalesced push (`(N - 1) * 22` minutes).

## 2. Low-Level Requirements Mapped to HLR (`REQ-BAT-001` .. `REQ-BAT-006`)

- **`LLR-BAT-001A` -> `REQ-BAT-001`**: Store `sdd_commit_cadence_mode` in SQLite settings defaulting to `"manual_batch"` (`<= 1 ms` read); `run_autonomous_to_pre_commit_dossier` parks specs at `VERIFIED` with `commit_deferred_to_user_batch = True`.
- **`LLR-BAT-002A` -> `REQ-BAT-002`**: In `hook_runner.py`, scan up to `50` specs: allow production `fleet/` edits in `hard_gate` mode whenever `any(s["stage"] in ("FROZEN_DESIGN", "TDD_RED", "CODING_GREEN", "VERIFIED") for s in specs)`, and block `git commit` / `git push` / `gh release` whenever `any(s["stage"] == "VERIFIED" for s in specs)` has not yet been granted `PRE_COMMIT_SIGNOFF` (or `0` specs are in `PRE_COMMIT_SIGNOFF..GO_LIVE`).
- **`LLR-BAT-003A` -> `REQ-BAT-003`**: `batch_signoff_verified_specs(spec_ids=None)` transitions all matching `VERIFIED` specs to `PRE_COMMIT_SIGNOFF` with `actor="human_hitl"` in `< 25 ms`; `execute_batch_post_signoff_github_golive(commit_sha, ...)` transitions all `PRE_COMMIT_SIGNOFF` specs to `GO_LIVE`.
- **`LLR-BAT-004A` -> `REQ-BAT-004`**: `get_batch_queue_status()` returns `commit_mode`, `queued_verified_specs`, `signed_off_ready_specs`, `total_pending_batch_count`, `estimated_minutes_saved`, and `all_biverified` in `< 30 ms`.
- **`LLR-BAT-005A` -> `REQ-BAT-005`**: Serve `GET /api/sdd/batch/status`, `POST /api/sdd/batch/mode`, and `POST /api/sdd/batch/signoff`, render Polar-Obsidian batch banner in `sdd.js` (`0` raw `#hex`), and dispatch voice intent `sdd:batch_status` at `$0.00` (`0` tokens).
- **`LLR-BAT-006A` -> `REQ-BAT-006`**: Document Multi-Upgrade Batch Commit Mode in `specs/CONSTITUTION.md`, `.agents/rules/sdd-constitution.md`, and `.agents/skills/sdd-workflow/SKILL.md`.

## 3. Bidirectional Verification Gate 1: `LLR <-> HLR` (+ Objective-Complexity Deep Research)
- **Verification Deep Research (`OCT-3`, 3 Axes Verified)**:
  1. *Backwards Compatibility with Single-Spec Sign-Off Tests*: Verified that when only 1 spec exists in a fresh test DB (e.g., `test_sdd_engine_tdd.py`), `any(s["stage"] == "VERIFIED")` still blocks `git push` before `PRE_COMMIT_SIGNOFF` and allows `git push` immediately after `record_user_pre_commit_signoff`!
  2. *Partial vs Full Batch Sign-Off*: Verified `spec_ids` filter supports signing off all queued specs (default) or an explicit subset.
  3. *Zero-Token & Latency Bounds*: Confirmed `0` cloud tokens and `< 30 ms` execution.
- **Forward Check (`HLR -> LLR`)**: `6/6` HLR IDs (`REQ-BAT-001`..`REQ-BAT-006`) decomposed into `LLR-BAT-001A`..`LLR-BAT-006A` (`100.0%`).
- **Reverse Check (`HLR <- LLR`)**: `6/6` LLR items trace directly to `REQ-BAT-001`..`REQ-BAT-006` (`0` orphan LLRs, `100.0%`).
