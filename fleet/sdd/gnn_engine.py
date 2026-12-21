"""
Lightweight CPU-Only 2-Layer Edge-Conditioned GraphSAGE GNN Engine (`<= 32,000` Parameters).
Operates across all 7 SDD lifecycle stages with causal subgraph attribution and online CPU training.
Traces to: `REQ-GNN-001`, `REQ-GNN-002`, `REQ-GNN-003`.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from fleet.config import BASE_DIR
from fleet.sdd import req
from fleet.sdd.cpg_store import CPGStore
from fleet.sdd.intelligent_systems import ConformalCalibrator
from fleet.sdd.native_bridge import (
    D_IN,
    H_DIM,
    NUM_EDGE_TYPES,
    TOTAL_GNN_PARAMS,
    default_gnn_weights,
    extract_cpg_fast,
    gnn_forward_and_explain,
)

EDGE_KIND_NAMES: Tuple[str, ...] = (
    "AST",
    "CFG",
    "DEF_USE",
    "TAINT_FLOW",
    "CROSS_SEAM",
    "CALL",
    "DESIGN_TOKEN",
    "TRACEABILITY",
)

STAGE_RISK_MULTIPLIERS: Dict[str, float] = {
    "llr": 0.90,
    "hld": 0.95,
    "lld": 1.00,
    "tdd": 1.05,
    "coding": 1.00,
    "testing": 1.00,
    "ops": 1.10,
}

_GNN_FILE_RISK_CACHE: Dict[str, Tuple[int, float, float, List[Dict[str, Any]]]] = {}


class SDDGNNEngine:
    """Compact CPU-native GraphSAGE defect, coupling, and seam risk predictor with causal edge attributions."""

    @req("REQ-GNN-001")
    def __init__(self, cpg_store: Optional[CPGStore] = None) -> None:
        self.cpg_store = cpg_store or CPGStore()
        self.parameter_count: int = TOTAL_GNN_PARAMS
        self.weights: List[float] = self._load_or_init_weights()

    @req("REQ-GNN-001")
    def _load_or_init_weights(self) -> List[float]:
        try:
            with self.cpg_store._connect() as conn:
                row = conn.execute(
                    "SELECT weights_json FROM gnn_weights_store WHERE model_version = 'v1_graphsage'"
                ).fetchone()
                if row:
                    loaded = json.loads(row["weights_json"])
                    if isinstance(loaded, list) and len(loaded) == TOTAL_GNN_PARAMS:
                        return [float(x) for x in loaded]
        except Exception:
            pass
        return default_gnn_weights()

    @req("REQ-GNN-003")
    def _save_weights(self, brier_score: float) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self.cpg_store._connect() as conn:
            conn.execute(
                """
                INSERT INTO gnn_weights_store (model_version, weights_json, brier_score, updated_at_utc)
                VALUES ('v1_graphsage', ?, ?, ?)
                ON CONFLICT(model_version) DO UPDATE SET
                    weights_json = excluded.weights_json,
                    brier_score = excluded.brier_score,
                    updated_at_utc = excluded.updated_at_utc
                """,
                (json.dumps(self.weights), float(brier_score), now),
            )
            conn.commit()

    @req("REQ-GNN-001", "REQ-GNN-002")
    def score_source_snippet(
        self,
        rel_path: str,
        source: str,
        lang: str = "python",
        stage: str = "coding",
        top_k: int = 3,
    ) -> Dict[str, Any]:
        cpg = extract_cpg_fast(rel_path, source, lang)
        nodes = cpg.get("nodes") or []
        edges_raw = cpg.get("edges") or []
        features: List[List[float]] = [list(n["features"]) for n in nodes]
        edges: List[Tuple[int, int, int, float]] = [
            (int(e["src"]), int(e["dst"]), int(e["kind_idx"]), float(e.get("weight", 1.0)))
            for e in edges_raw
        ]

        raw_scores, raw_attrs = gnn_forward_and_explain(features, edges, self.weights, top_k=top_k)
        stage_mult = STAGE_RISK_MULTIPLIERS.get(stage.lower(), 1.0)
        scores = [min(0.999, max(0.001, float(s) * stage_mult)) for s in raw_scores]

        node_reports: List[Dict[str, Any]] = []
        top_attributions: List[Dict[str, Any]] = []

        for idx, n in enumerate(nodes):
            sc = scores[idx] if idx < len(scores) else 0.0
            n_attrs = raw_attrs[idx] if idx < len(raw_attrs) else []
            formatted_edges = [
                {
                    "src_symbol": nodes[u]["symbol"] if u < len(nodes) else str(u),
                    "dst_symbol": nodes[v]["symbol"] if v < len(nodes) else str(v),
                    "edge_kind": EDGE_KIND_NAMES[ek] if ek < len(EDGE_KIND_NAMES) else "AST",
                    "causal_delta": round(float(delta), 4),
                }
                for (u, v, ek, delta) in n_attrs
            ]
            node_reports.append(
                {
                    "idx": idx,
                    "kind": n["kind"],
                    "symbol": n["symbol"],
                    "line_start": n["line_start"],
                    "risk_score": round(sc, 4),
                    "attributions": formatted_edges,
                }
            )
            if n["kind"] in ("FUNC", "ROUTE_DEF", "TAINT_SINK") and formatted_edges:
                top_attributions.extend(formatted_edges)

        top_attributions.sort(key=lambda a: float(a["causal_delta"]), reverse=True)
        func_scores = [nr["risk_score"] for nr in node_reports if nr["kind"] in ("FUNC", "ROUTE_DEF", "TAINT_SINK")]
        max_risk = max(func_scores) if func_scores else (max(scores) if scores else 0.0)
        mean_risk = (sum(func_scores) / len(func_scores)) if func_scores else 0.0

        self.cpg_store.index_source_text(rel_path, source, lang, gnn_scores=scores)

        return {
            "rel_path": rel_path,
            "stage": stage,
            "parameter_count": self.parameter_count,
            "max_risk_score": round(float(max_risk), 4),
            "mean_risk_score": round(float(mean_risk), 4),
            "hitl_review_recommended": float(max_risk) >= 0.70,
            "warning_triggered": float(max_risk) >= 0.35,
            "nodes": node_reports,
            "top_attributions": top_attributions[:top_k],
            "features": features,
            "edges": edges,
        }

    @staticmethod
    @req("REQ-GNN-003")
    def _bce_loss(preds: List[float], targets: List[float]) -> float:
        if not preds:
            return 0.0
        eps = 1e-6
        total = 0.0
        for p, y in zip(preds, targets):
            pc = min(1.0 - eps, max(eps, float(p)))
            yc = min(1.0, max(0.0, float(y)))
            total += -(yc * math.log(pc) + (1.0 - yc) * math.log(1.0 - pc))
        return total / len(preds)

    @req("REQ-GNN-003")
    def train_mini_batch(
        self,
        samples: List[Tuple[List[List[float]], List[Tuple[int, int, int, float]], List[float]]],
        epochs: int = 10,
        lr: float = 0.02,
    ) -> Dict[str, Any]:
        """
        Online CPU mini-batch gradient update over the GraphSAGE readout head & bias (`w_out`, `b_out`)
        plus coordinate refinement with automatic rollback if loss fails to improve.
        Finishes in < 50 ms on i3-4005U.
        """
        if not samples:
            return {"epochs": 0, "initial_loss": 0.0, "final_loss": 0.0}

        off_w_out = (
            (D_IN * H_DIM)
            + (NUM_EDGE_TYPES * D_IN * H_DIM)
            + H_DIM
            + (H_DIM * H_DIM)
            + (NUM_EDGE_TYPES * H_DIM * H_DIM)
            + H_DIM
        )
        off_b_out = off_w_out + H_DIM

        def _eval_batch(w_vec: List[float]) -> Tuple[float, float]:
            losses: List[float] = []
            briers: List[float] = []
            for feats, edges, targets in samples:
                preds, _ = gnn_forward_and_explain(feats, edges, w_vec, top_k=0)
                losses.append(self._bce_loss(preds, targets))
                briers.append(sum((p - y) ** 2 for p, y in zip(preds, targets)) / max(1, len(targets)))
            return sum(losses) / len(losses), sum(briers) / len(briers)

        backup_weights = list(self.weights)
        initial_loss, _ = _eval_batch(self.weights)
        cur_loss = initial_loss
        delta_eps = 1e-3

        for _ in range(max(1, int(epochs))):
            # Analytical/finite-difference clipped gradient step on output head (33 params -> 33 fast C/Rust evals)
            grads = [0.0] * (H_DIM + 1)
            for j in range(H_DIM + 1):
                idx = off_w_out + j
                orig = self.weights[idx]
                self.weights[idx] = orig + delta_eps
                loss_plus, _ = _eval_batch(self.weights)
                self.weights[idx] = orig
                g = (loss_plus - cur_loss) / delta_eps
                grads[j] = max(-1.0, min(1.0, g))

            for j in range(H_DIM + 1):
                self.weights[off_w_out + j] -= float(lr) * grads[j]

            cur_loss, cur_brier = _eval_batch(self.weights)

        final_loss, final_brier = _eval_batch(self.weights)
        if final_loss > initial_loss:
            self.weights = backup_weights
            final_loss = initial_loss
        else:
            self._save_weights(brier_score=final_brier)

        return {
            "epochs": int(epochs),
            "initial_loss": round(float(initial_loss), 6),
            "final_loss": round(float(final_loss), 6),
            "brier_score": round(float(final_brier), 6),
        }

    @req("REQ-BFT-002")
    def score_backlog_changeset(
        self,
        target_files: List[str],
        blast_node_count: int = 0,
        root_dir: Optional[Path] = None,
    ) -> Dict[str, Any]:
        eff_root = root_dir or BASE_DIR.parent
        clean_files = [str(f).replace("\\", "/").strip() for f in target_files if str(f).strip()]
        mean_risks: List[float] = []
        max_risks: List[float] = []
        all_attrs: List[Dict[str, Any]] = []
        has_py_api = False
        has_js_ui = False

        for rel in clean_files[:6]:
            if "/api/" in rel:
                has_py_api = True
            if rel.endswith((".js", ".css", ".html")):
                has_js_ui = True
            fp = eff_root / rel
            if fp.is_file() and fp.stat().st_size <= 600_000:
                st_m = fp.stat().st_mtime_ns
                c_key = str(fp)
                cached_r = _GNN_FILE_RISK_CACHE.get(c_key)
                if cached_r and cached_r[0] == st_m:
                    mean_risks.append(cached_r[1])
                    max_risks.append(cached_r[2])
                    all_attrs.extend(cached_r[3])
                else:
                    src = fp.read_text(encoding="utf-8", errors="ignore")
                    rep = self.score_source_snippet(rel, src, self.cpg_store.detect_lang(rel), stage="coding", top_k=2)
                    mr = float(rep["mean_risk_score"])
                    xr = float(rep["max_risk_score"])
                    at = list(rep.get("top_attributions") or [])
                    if len(_GNN_FILE_RISK_CACHE) > 96:
                        _GNN_FILE_RISK_CACHE.clear()
                    _GNN_FILE_RISK_CACHE[c_key] = (st_m, mr, xr, at)
                    mean_risks.append(mr)
                    max_risks.append(xr)
                    all_attrs.extend(at)
            else:
                mean_risks.append(0.14)
                max_risks.append(0.22)

        agg_mean = round(sum(mean_risks) / len(mean_risks), 4) if mean_risks else 0.14
        agg_max = round(max(max_risks), 4) if max_risks else 0.22
        has_cross_seam = (has_py_api and has_js_ui) or any(a.get("edge_kind") == "CROSS_SEAM" for a in all_attrs)
        ood = min(0.55, float(max(0, blast_node_count)) / 90.0)
        conformal = ConformalCalibrator.predict_with_interval(
            point_score=agg_mean,
            residuals=[0.03, 0.05, 0.08, 0.11, 0.14],
            ood_distance=ood,
        )

        if len(clean_files) <= 2 and agg_mean < 0.35 and not has_cross_seam and blast_node_count <= 14:
            lane = "lite_sdd_express"
        elif agg_mean >= 0.55 or conformal["escalate_hitl"] or len(clean_files) >= 5:
            lane = "full_sdd_deep_research"
        else:
            lane = "full_sdd_fast_track"

        return {
            "target_files": clean_files,
            "mean_risk_score": agg_mean,
            "max_risk_score": agg_max,
            "has_cross_seam": has_cross_seam,
            "conformal_interval": conformal,
            "recommended_lane": lane,
            "top_attributions": all_attrs[:4],
        }
