# 04 — Low-Level Design & Frozen Contract (`SDD-BACKLOG-FASTTRACK-013`)

## 1. Stage-Specific Deep Research (`LLD` Creation — 4 Rounds)
- **Round 1 (GNN Node Risk Hygiene)**: Decorate all new functions/methods across `cpg_store.py`, `gnn_engine.py`, `rl_engine.py`, `backlog_fasttrack.py`, and `backlog_api.py` with `@req("REQ-BFT-...")` and avoid `except Exception: pass` so GraphSAGE GNN `mean_risk_score` remains `< 0.20`.
- **Round 2 (Strict Pyright Narrowing)**: Use explicit intermediate variables before `isinstance(..., dict)` checks to guarantee `0` Pyright errors/warnings.
- **Round 3 (Zero-Conflict Wave Proof)**: Verify mathematically in unit tests that for every generated wave $W_k$, $\forall a \neq b \in W_k,\; \text{BlastFiles}(a) \cap \text{BlastFiles}(b) = \emptyset$.
- **Round 4 (Polar-Obsidian CSS Tokens)**: `renderBacklogFastTrackHtml` in `sdd.js` uses exclusively `var(--ds-*)`, `var(--accent-*)`, and `var(--card-border)` (`0` raw `#hex`).

## 2. Module & Signature Realization Mapped to HLD

- **`fleet/sdd/cpg_store.py`, `fleet/sdd/gnn_engine.py`, `fleet/sdd/rl_engine.py`** (`HLD-BFT-KERNELS`):
  - `CPGStore.ensure_core_corpus_indexed(self) -> Dict[str, Any]`
  - `CPGStore.select_impacted_tests(self, target_files: List[str]) -> Dict[str, Any]`
  - `SDDGNNEngine.score_backlog_changeset(self, target_files: List[str], blast_node_count: int = 0) -> Dict[str, Any]`
  - `SDDRecursiveLearner.recommend_contextual_fasttrack_policy(self, context_features: Dict[str, Any]) -> Dict[str, Any]`
- **`fleet/sdd/backlog_fasttrack.py`** (`HLD-BFT-ACCEL`):
  - `class BacklogFastTrackEngine`:
    - `def localize_and_score_item(self, item: Dict[str, Any]) -> Dict[str, Any]`
    - `def build_fasttrack_plan(self, limit: int = 25) -> Dict[str, Any]`
    - `def fasttrack_promote_items(self, backlog_ids: Optional[List[int]] = None, wave_number: int = 1, max_items: int = 3) -> Dict[str, Any]`
- **`fleet/api/backlog_api.py` & `fleet/api/sdd_api.py`** (`HLD-BFT-API`):
  - `GET /api/backlog/fasttrack/plan`, `POST /api/backlog/fasttrack/execute`, and `fasttrack_summary` inside `GET /api/sdd/visualize`.
- **`fleet/web/static/js/backlog.js`, `fleet/web/static/js/sdd.js`, `fleet/core/omnibar_dispatcher.py`** (`HLD-BFT-UI`):
  - `fastTrackBacklogItem(id)` & `fastTrackBacklogWave(waveNum)` in `backlog.js`, `renderBacklogFastTrackHtml(ftData)` + `executeFastTrackWave1()` in `sdd.js`, and `$0.00` `backlog:fasttrack` voice handler in `omnibar_dispatcher.py`.

## 3. Bidirectional Verification Gate 3: `LLD <-> HLD` (+ Objective-Complexity Deep Research)
- **Verification Deep Research (4 Rounds)**: Checked all 9 planned files against `HLD-BFT-KERNELS`, `HLD-BFT-ACCEL`, `HLD-BFT-API`, and `HLD-BFT-UI` (`0` layer-bypass drift, `0` dynamic SQL, `0` raw `#hex` in `sdd.js`).
- **Forward Check (`HLD -> LLD`)**: `4/4` HLD containers realized by concrete modules, routes, and signatures (`100.0%`).
- **Reverse Check (`HLD <- LLD`)**: `9/9` planned files map strictly to authorized HLD containers (`100.0%`).
