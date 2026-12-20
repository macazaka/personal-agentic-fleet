"""
Native Rust + PyO3 FFI Bridge (`paf_sdd_core.pyd`) with Bit-Compatible Pure-Python Parity Fallback.
Traces to: `REQ-RT-001`, `REQ-RT-002`.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from typing import Any, Dict, List, Optional, Tuple

_NATIVE_MOD: Any = None
try:
    import importlib
    _NATIVE_MOD = importlib.import_module("paf_sdd_core")
except Exception:
    _NATIVE_MOD = None

D_IN = 16
H_DIM = 32
NUM_EDGE_TYPES = 8
TOTAL_GNN_PARAMS = (
    (D_IN * H_DIM)
    + (NUM_EDGE_TYPES * D_IN * H_DIM)
    + H_DIM
    + (H_DIM * H_DIM)
    + (NUM_EDGE_TYPES * H_DIM * H_DIM)
    + H_DIM
    + H_DIM
    + 1
)


def reload_native_backend() -> str:
    """Attempts to dynamically import `paf_sdd_core` after build/install."""
    global _NATIVE_MOD
    if _NATIVE_MOD is None:
        try:
            import importlib
            importlib.invalidate_caches()
            _NATIVE_MOD = importlib.import_module("paf_sdd_core")
        except Exception:
            _NATIVE_MOD = None
    return get_backend_kind()


def get_backend_kind() -> str:
    if _NATIVE_MOD is not None and hasattr(_NATIVE_MOD, "backend_kind"):
        return str(_NATIVE_MOD.backend_kind())
    return "python_fallback"


def default_gnn_weights() -> List[float]:
    if _NATIVE_MOD is not None and hasattr(_NATIVE_MOD, "default_gnn_weights"):
        return list(_NATIVE_MOD.default_gnn_weights())
    # Pure-Python parity fallback matching Rust build_default_gnn_weights()
    w = [0.0] * TOTAL_GNN_PARAMS
    off_w_self1 = 0
    off_w_edge1 = off_w_self1 + D_IN * H_DIM
    off_b1 = off_w_edge1 + NUM_EDGE_TYPES * D_IN * H_DIM
    off_w_self2 = off_b1 + H_DIM
    off_w_edge2 = off_w_self2 + H_DIM * H_DIM
    off_b2 = off_w_edge2 + NUM_EDGE_TYPES * H_DIM * H_DIM
    off_w_out = off_b2 + H_DIM
    off_b_out = off_w_out + H_DIM

    for feat_i, val in ((1, 0.95), (2, 0.85), (5, 0.35), (6, 1.35), (7, 1.75), (8, 0.45), (14, 0.55), (15, 1.65)):
        for h in range(16):
            scale = 1.0 - h * 0.03
            w[off_w_self1 + feat_i * H_DIM + h] = val * scale * 0.25
            for ek in range(NUM_EDGE_TYPES):
                em = 1.4 if ek == 3 else (0.8 if ek == 5 else (0.7 if ek == 4 else 0.35))
                w[off_w_edge1 + (ek * D_IN * H_DIM) + feat_i * H_DIM + h] = val * em * 0.18
    for h in range(16, H_DIM):
        scale = 1.0 - (h - 16) * 0.025
        w[off_w_self1 + 11 * H_DIM + h] = 1.50 * scale * 0.35
        w[off_w_edge1 + (7 * D_IN * H_DIM) + 11 * H_DIM + h] = 1.60 * scale * 0.35
    for h in range(H_DIM):
        w[off_w_self2 + h * H_DIM + h] = 0.85
        for ek in range(NUM_EDGE_TYPES):
            em = 0.55 if ek == 3 else (0.50 if ek == 7 else 0.22)
            w[off_w_edge2 + (ek * H_DIM * H_DIM) + h * H_DIM + h] = em
    for h in range(16):
        w[off_w_out + h] = 0.42
    for h in range(16, H_DIM):
        w[off_w_out + h] = -0.38
    w[off_b_out] = -1.35
    return w


def extract_cpg_fast(rel_path: str, source: str, lang: str = "python") -> Dict[str, Any]:
    if _NATIVE_MOD is not None:
        raw_json = _NATIVE_MOD.extract_cpg_fast(rel_path, source, lang)
        parsed = json.loads(raw_json)
        if isinstance(parsed, dict):
            return parsed

    # Pure-Python parity fallback
    lines = source.splitlines()
    sha = hashlib.sha256(source.encode("utf-8")).hexdigest()
    nodes: List[Dict[str, Any]] = [
        {
            "idx": 0,
            "layer": "AST",
            "kind": "MODULE",
            "symbol": rel_path,
            "line_start": 1,
            "line_end": max(1, len(lines)),
            "complexity": 1,
            "features": [0.0] * D_IN,
        }
    ]
    edges: List[Dict[str, Any]] = []
    pending_reqs: List[str] = []
    pending_routes: List[str] = []
    func_by_name: Dict[str, int] = {}
    calls_by_fn: Dict[int, List[str]] = {}
    cur_fn: Optional[int] = None
    cur_indent = 0

    for i, raw in enumerate(lines, start=1):
        tr = raw.strip()
        if not tr or tr.startswith("#") or tr.startswith("//"):
            continue
        indent = len(raw) - len(raw.lstrip())
        if cur_fn is not None and indent <= cur_indent and not tr.startswith(("@", "elif ", "else", "except", "finally", "}")):
            cur_fn = None

        if tr.startswith("@"):
            for m in re.findall(r"REQ-[A-Z0-9-]+", tr):
                pending_reqs.append(m)
            rm = re.search(r"""\.(?:get|post|get_prefix|post_prefix)\(\s*['"](/api/[^'"]+)['"]""", tr)
            if rm:
                pending_routes.append(rm.group(1))
            continue

        fn_m = re.match(r"^(?:async\s+)?(?:def|function)\s+([A-Za-z_][A-Za-z0-9_]*)", tr)
        if fn_m:
            fname = fn_m.group(1)
            idx = len(nodes)
            feats = [0.0] * D_IN
            feats[0] = 1.0
            feats[11] = 1.0 if pending_reqs else 0.0
            nodes.append(
                {
                    "idx": idx,
                    "layer": "AST",
                    "kind": "FUNC",
                    "symbol": fname,
                    "line_start": i,
                    "line_end": i,
                    "complexity": 1,
                    "features": feats,
                }
            )
            edges.append({"src": 0, "dst": idx, "edge_kind": "AST", "kind_idx": 0, "weight": 1.0})
            func_by_name[fname] = idx
            calls_by_fn[idx] = []
            for rid in pending_reqs:
                ridx = len(nodes)
                rf = [0.0] * D_IN
                rf[11] = 1.0
                nodes.append({"idx": ridx, "layer": "TRACEABILITY", "kind": "REQ_TAG", "symbol": rid, "line_start": i, "line_end": i, "complexity": 1, "features": rf})
                edges.append({"src": ridx, "dst": idx, "edge_kind": "TRACEABILITY", "kind_idx": 7, "weight": 1.0})
            pending_reqs.clear()
            for rt in pending_routes:
                rt_idx = len(nodes)
                rtf = [0.0] * D_IN
                rtf[0] = 1.0
                rtf[11] = feats[11]
                rtf[13] = 1.0
                nodes.append({"idx": rt_idx, "layer": "CROSS_SEAM", "kind": "ROUTE_DEF", "symbol": rt, "line_start": i, "line_end": i, "complexity": 1, "features": rtf})
                edges.append({"src": rt_idx, "dst": idx, "edge_kind": "CROSS_SEAM", "kind_idx": 4, "weight": 1.0})
            pending_routes.clear()
            cur_fn = idx
            cur_indent = indent
            continue

        owner = cur_fn if cur_fn is not None else 0
        nodes[owner]["line_end"] = i
        fn_loc = float(nodes[owner]["line_end"] - nodes[owner]["line_start"] + 1)
        nodes[owner]["features"][8] = min(1.0, fn_loc / 80.0)
        rel_indent = float(max(0, indent - cur_indent))
        if min(1.0, rel_indent / 20.0) > nodes[owner]["features"][2]:
            nodes[owner]["features"][2] = min(1.0, rel_indent / 20.0)
        if tr.startswith(("if ", "elif ", "for ", "while ", "except")) or " && " in tr or " || " in tr:
            nodes[owner]["complexity"] += 1
            c_val = float(nodes[owner]["complexity"])
            nodes[owner]["features"][1] = min(1.0, c_val / 12.0)
            nodes[owner]["features"][14] = min(1.0, c_val / max(1.0, fn_loc))
        if tr == "pass" and i > 1 and lines[i - 2].strip().startswith("except"):
            nodes[owner]["features"][6] = 1.0
        _sh_flag = "shell=" + "True"
        if any(s in tr for s in ("eval(", "exec(", _sh_flag, "os.system(", "subprocess.Popen")):
            nodes[owner]["features"][7] = 1.0
            sidx = len(nodes)
            sf = [0.0] * D_IN
            sf[7] = 1.0
            sf[15] = 1.0 - nodes[owner]["features"][11]
            nodes.append({"idx": sidx, "layer": "PDG", "kind": "TAINT_SINK", "symbol": "dangerous_sink", "line_start": i, "line_end": i, "complexity": 1, "features": sf})
            edges.append({"src": owner, "dst": sidx, "edge_kind": "TAINT_FLOW", "kind_idx": 3, "weight": 1.0})
        nodes[owner]["features"][15] = min(1.0, (nodes[owner]["features"][7] + 0.6 * nodes[owner]["features"][6]) * (1.0 - nodes[owner]["features"][11]))

        fm = re.search(r"""fetch\(\s*['"](/api/[^'"?]+)""", tr)
        if fm:
            fidx = len(nodes)
            ff = [0.0] * D_IN
            ff[13] = 1.0
            nodes.append({"idx": fidx, "layer": "CROSS_SEAM", "kind": "JS_FETCH", "symbol": fm.group(1), "line_start": i, "line_end": i, "complexity": 1, "features": ff})
            edges.append({"src": owner, "dst": fidx, "edge_kind": "CROSS_SEAM", "kind_idx": 4, "weight": 1.0})

        if owner in calls_by_fn:
            for cm in re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(", tr):
                calls_by_fn[owner].append(cm)

    for caller, callees in calls_by_fn.items():
        for c in set(callees):
            if c in func_by_name and func_by_name[c] != caller:
                edges.append({"src": caller, "dst": func_by_name[c], "edge_kind": "CALL", "kind_idx": 5, "weight": 1.0})

    return {"rel_path": rel_path, "lang": lang, "sha256": sha, "loc": len(lines), "nodes": nodes, "edges": edges}


def _sigmoid_py(x: float) -> float:
    if x >= 0.0:
        z = math.exp(-x)
        return 1.0 / (1.0 + z)
    z = math.exp(x)
    return z / (1.0 + z)


def _gnn_forward_core_py(
    nodes_features: List[List[float]],
    edges: List[Tuple[int, int, int, float]],
    weights: List[float],
    skip_edge_idx: Optional[int] = None,
) -> List[float]:
    n = len(nodes_features)
    if n == 0:
        return []

    off_w_self1 = 0
    off_w_edge1 = off_w_self1 + D_IN * H_DIM
    off_b1 = off_w_edge1 + NUM_EDGE_TYPES * D_IN * H_DIM
    off_w_self2 = off_b1 + H_DIM
    off_w_edge2 = off_w_self2 + H_DIM * H_DIM
    off_b2 = off_w_edge2 + NUM_EDGE_TYPES * H_DIM * H_DIM
    off_w_out = off_b2 + H_DIM
    off_b_out = off_w_out + H_DIM

    deg = [0] * n
    for ei, (u, v, _, _) in enumerate(edges):
        if ei == skip_edge_idx or u >= n or v >= n:
            continue
        deg[v] += 1
        deg[u] += 1

    h1 = [0.0] * (n * H_DIM)
    for v in range(n):
        xv = nodes_features[v]
        base_h = v * H_DIM
        for h in range(H_DIM):
            h1[base_h + h] = float(weights[off_b1 + h])
        lim = min(D_IN, len(xv))
        for i in range(lim):
            xi = float(xv[i])
            if xi != 0.0:
                w_row = off_w_self1 + i * H_DIM
                for h in range(H_DIM):
                    h1[base_h + h] += xi * float(weights[w_row + h])

    for ei, (u, v, ek, ew) in enumerate(edges):
        if ei == skip_edge_idx or u >= n or v >= n:
            continue
        ek_clamped = min(max(0, int(ek)), NUM_EDGE_TYPES - 1)
        e_off = off_w_edge1 + ek_clamped * D_IN * H_DIM
        ew_f = float(ew)

        norm_v = ew_f / float(max(1, deg[v]))
        xu = nodes_features[u]
        dst_v = v * H_DIM
        for i in range(min(D_IN, len(xu))):
            val = float(xu[i]) * norm_v
            if val != 0.0:
                w_row = e_off + i * H_DIM
                for h in range(H_DIM):
                    h1[dst_v + h] += val * float(weights[w_row + h])

        norm_u = ew_f / float(max(1, deg[u]))
        xv = nodes_features[v]
        dst_u = u * H_DIM
        for i in range(min(D_IN, len(xv))):
            val = float(xv[i]) * norm_u
            if val != 0.0:
                w_row = e_off + i * H_DIM
                for h in range(H_DIM):
                    h1[dst_u + h] += val * float(weights[w_row + h])

    for idx_h in range(len(h1)):
        if h1[idx_h] < 0.0:
            h1[idx_h] = 0.0

    h2 = [0.0] * (n * H_DIM)
    for v in range(n):
        base_h = v * H_DIM
        for h in range(H_DIM):
            h2[base_h + h] = float(weights[off_b2 + h])
        for i in range(H_DIM):
            hi = h1[base_h + i]
            if hi != 0.0:
                w_row = off_w_self2 + i * H_DIM
                for h in range(H_DIM):
                    h2[base_h + h] += hi * float(weights[w_row + h])

    for ei, (u, v, ek, ew) in enumerate(edges):
        if ei == skip_edge_idx or u >= n or v >= n:
            continue
        ek_clamped = min(max(0, int(ek)), NUM_EDGE_TYPES - 1)
        e_off = off_w_edge2 + ek_clamped * H_DIM * H_DIM
        ew_f = float(ew)

        norm_v = ew_f / float(max(1, deg[v]))
        src_u = u * H_DIM
        dst_v = v * H_DIM
        for i in range(H_DIM):
            val = h1[src_u + i] * norm_v
            if val != 0.0:
                w_row = e_off + i * H_DIM
                for h in range(H_DIM):
                    h2[dst_v + h] += val * float(weights[w_row + h])

        norm_u = ew_f / float(max(1, deg[u]))
        src_v = v * H_DIM
        dst_u = u * H_DIM
        for i in range(H_DIM):
            val = h1[src_v + i] * norm_u
            if val != 0.0:
                w_row = e_off + i * H_DIM
                for h in range(H_DIM):
                    h2[dst_u + h] += val * float(weights[w_row + h])

    scores_out: List[float] = []
    b_out = float(weights[off_b_out])
    for v in range(n):
        base_h = v * H_DIM
        logit = b_out
        for h in range(H_DIM):
            act = h2[base_h + h]
            if act > 0.0:
                logit += act * float(weights[off_w_out + h])
        scores_out.append(_sigmoid_py(logit))
    return scores_out


def gnn_forward_and_explain(
    nodes_features: List[List[float]],
    edges: List[Tuple[int, int, int, float]],
    weights_opt: Optional[List[float]] = None,
    top_k: int = 3,
) -> Tuple[List[float], List[List[Tuple[int, int, int, float]]]]:
    if _NATIVE_MOD is not None:
        scores, attrs = _NATIVE_MOD.gnn_forward_and_explain(nodes_features, edges, weights_opt, int(top_k))
        return list(scores), [list(a) for a in attrs]

    # Bit-compatible Pure-Python 2-Layer Edge-Conditioned GraphSAGE fallback
    n = len(nodes_features)
    if n == 0:
        return [], []
    weights = (
        list(weights_opt)
        if (weights_opt is not None and len(weights_opt) == TOTAL_GNN_PARAMS)
        else default_gnn_weights()
    )
    base_scores = _gnn_forward_core_py(nodes_features, edges, weights, skip_edge_idx=None)
    attrs_out: List[List[Tuple[int, int, int, float]]] = [[] for _ in range(n)]
    if top_k > 0 and edges:
        if len(edges) <= 96:
            for ei, (u, v, ek, _) in enumerate(edges):
                perturbed = _gnn_forward_core_py(nodes_features, edges, weights, skip_edge_idx=ei)
                if u < n:
                    attrs_out[u].append((u, v, ek, abs(base_scores[u] - perturbed[u])))
                if v < n and v != u:
                    attrs_out[v].append((u, v, ek, abs(base_scores[v] - perturbed[v])))
        else:
            for u, v, ek, ew in edges:
                if u < n and v < n:
                    imp = float(ew) * 0.5 * (base_scores[u] + base_scores[v])
                    attrs_out[u].append((u, v, ek, imp))
                    if v != u:
                        attrs_out[v].append((u, v, ek, imp))
        for a in attrs_out:
            a.sort(key=lambda t: t[3], reverse=True)
            del a[top_k:]
    return base_scores, attrs_out


def generate_diff_mutants(
    source: str,
    changed_lines: List[int],
    max_mutants: int = 20,
) -> List[Tuple[int, str, str, str]]:
    if _NATIVE_MOD is not None:
        return list(_NATIVE_MOD.generate_diff_mutants(source, changed_lines, int(max_mutants)))

    line_set = set(changed_lines)
    ops = [
        ("==", "!=", "eq_to_neq"),
        ("!=", "==", "neq_to_eq"),
        (" >= ", " < ", "gte_to_lt"),
        (" <= ", " > ", "lte_to_gt"),
        (" > ", " <= ", "gt_to_lte"),
        (" < ", " >= ", "lt_to_gte"),
        ("True", "False", "true_to_false"),
        ("False", "True", "false_to_true"),
        (" + ", " - ", "add_to_sub"),
    ]
    out: List[Tuple[int, str, str, str]] = []
    for idx, line in enumerate(source.splitlines(), start=1):
        if line_set and idx not in line_set:
            continue
        for pat, rep, kind in ops:
            if pat in line:
                out.append((idx, kind, line, line.replace(pat, rep, 1)))
                if len(out) >= max_mutants:
                    return out
    return out


def scan_design_tokens_and_secrets(
    rel_path: str,
    content: str,
    allowed_tokens: Optional[List[str]] = None,
) -> List[Tuple[int, str, str]]:
    if _NATIVE_MOD is not None:
        return list(_NATIVE_MOD.scan_design_tokens_and_secrets(rel_path, content, allowed_tokens or []))

    findings: List[Tuple[int, str, str]] = []
    is_ui = rel_path.endswith((".html", ".js", ".css"))
    in_root = False
    for idx, line in enumerate(content.splitlines(), start=1):
        tr = line.strip()
        _sec_pats = (
            "sk-" + "live-",
            "AIza" + "Sy",
            "gh" + "p_",
            "AK" + "IA",
            "-----BEGIN " + "RSA PRIVATE KEY-----",
        )
        for sp in _sec_pats:
            if sp in line:
                findings.append((idx, "hardcoded_secret", f"Detected potential hardcoded credential prefix '{sp}'"))
        if is_ui:
            if tr.startswith((":root", "body[data-theme")):
                in_root = True
            if in_root and "}" in tr:
                in_root = False
                continue
            if not in_root and not tr.startswith("--"):
                for hm in re.findall(r"#[0-9a-fA-F]{6}\b", line):
                    findings.append((idx, "raw_hex_token_drift", f"Raw hex '{hm}' outside Polar-Obsidian token block; use var(--ds-surface-*) or var(--accent-*)"))
    return findings
