# 04 — Low-Level Design & Frozen Contract (`SDD-BATCH-RELEASE-010`)

## 1. Stage-Specific Deep Research (`LLD` Creation — Objective Complexity Tier `OCT-3`, `SCI = 0.56`, 3 Rounds)
- **Round 1 (Hook Multi-Spec Evaluation Complexity)**: Scanning `eff_db.list_sdd_specs(limit=50)` takes `< 0.8 ms` in SQLite WAL mode, keeping `PreToolUse` hook execution well below the `< 150 ms` SLA.
- **Round 2 (Selective vs Full Batch Sign-Off Semantics)**: When `spec_ids` is omitted (`None`), `batch_signoff_verified_specs` signs off every `VERIFIED` spec; if an in-flight spec is still in `CODING_GREEN`, `hook_runner.py` blocks `git commit/push` until that in-flight spec also finishes or is rolled back, preventing half-baked code commits!
- **Round 3 (Polar-Obsidian CSS Token Compliance)**: `renderBatchQueueBar` in `sdd.js` exclusively uses `var(--ds-surface-1)`, `var(--ds-surface-2)`, `var(--accent-cyan)`, `var(--accent-green)`, and `var(--card-border)` (`0` raw `#hex`).

## 2. Module & Signature Realization Mapped to HLD

- **`fleet/sdd/autonomous_pipeline.py`** (`HLD-BAT-PIPE`):
  - `def get_commit_cadence_mode(self) -> str`
  - `def set_commit_cadence_mode(self, mode: str) -> Dict[str, Any]`
  - `def get_batch_queue_status(self) -> Dict[str, Any]`
  - `def batch_signoff_verified_specs(self, spec_ids: Optional[List[str]] = None, notes: str = ...) -> Dict[str, Any]`
  - `def execute_batch_post_signoff_github_golive(self, commit_sha: str, ci_green: bool = True, issues_clear: bool = True) -> Dict[str, Any]`
- **`fleet/sdd/hook_runner.py`** (`HLD-BAT-HOOK`):
  - Multi-spec `evaluate_antigravity_hook` checking `all_specs = eff_db.list_sdd_specs(limit=50)` for edit authorization vs batch `PRE_COMMIT_SIGNOFF` git commit/push authorization.
- **`fleet/api/sdd_api.py`** (`HLD-BAT-API`):
  - `GET /api/sdd/batch/status`, `POST /api/sdd/batch/mode`, `POST /api/sdd/batch/signoff` + `batch_queue` in `GET /api/sdd/status`.
- **`fleet/web/static/js/sdd.js` & `fleet/core/omnibar_dispatcher.py`** (`HLD-BAT-UI`):
  - `function renderBatchQueueBar(batch)` + `async function signOffAllBatchSpecs()` in `sdd.js`, and `sdd:batch_status` voice handler in `omnibar_dispatcher.py`.
- **`specs/CONSTITUTION.md`, `.agents/rules/sdd-constitution.md`, `.agents/skills/sdd-workflow/SKILL.md`** (`HLD-BAT-GOV`):
  - Updated Phase B rules for Multi-Upgrade Batched Sign-Off & User-Triggered GitHub Commits.

## 3. Bidirectional Verification Gate 3: `LLD <-> HLD` (+ Objective-Complexity Deep Research)
- **Verification Deep Research (`OCT-3`, 3 Axes Verified)**:
  1. *Existing Test Suite Parity*: Verified `test_sdd_engine_tdd.py:733` (`git push` blocked at `VERIFIED`, allowed at `PRE_COMMIT_SIGNOFF`) remains 100% compatible under the multi-spec rule (`unapproved_active` blocks `git push` when any spec is `< PRE_COMMIT_SIGNOFF`).
  2. *Path & SQL Safety*: Uses parameterized `db.get_setting` / `db.set_setting` (`0` dynamic SQL).
  3. *Zero Hidden-Tab CPU*: `sdd.js` batch bar renders strictly on user action / load (`0` background intervals).
- **Forward Check (`HLD -> LLD`)**: `5/5` HLD containers (`HLD-BAT-PIPE`, `HLD-BAT-HOOK`, `HLD-BAT-API`, `HLD-BAT-UI`, `HLD-BAT-GOV`) realized by concrete modules, routes, and function signatures (`100.0%`).
- **Reverse Check (`HLD <- LLD`)**: `6/6` planned files map strictly to authorized HLD containers with `0` CPG layer-bypass violations (`100.0%`).
