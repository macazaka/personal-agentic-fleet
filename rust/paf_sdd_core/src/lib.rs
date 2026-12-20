#![deny(unsafe_op_in_unsafe_fn)]

use pyo3::prelude::*;
use serde::Serialize;
use sha2::{Digest, Sha256};
use std::collections::{HashMap, HashSet};

const D_IN: usize = 16;
const H_DIM: usize = 32;
const NUM_EDGE_TYPES: usize = 8;

// Total parameters:
// W_self1: 16*32 = 512
// W_edge1: 8*16*32 = 4096
// b1: 32
// W_self2: 32*32 = 1024
// W_edge2: 8*32*32 = 8192
// b2: 32
// w_out: 32
// b_out: 1
// Total = 13,921 (<< 32,000 budget)
pub const TOTAL_GNN_PARAMS: usize =
    (D_IN * H_DIM) + (NUM_EDGE_TYPES * D_IN * H_DIM) + H_DIM
    + (H_DIM * H_DIM) + (NUM_EDGE_TYPES * H_DIM * H_DIM) + H_DIM
    + H_DIM + 1;

#[derive(Serialize, Clone)]
pub struct CpgNodeOut {
    pub idx: usize,
    pub layer: String,
    pub kind: String,
    pub symbol: String,
    pub line_start: usize,
    pub line_end: usize,
    pub complexity: usize,
    pub features: [f32; D_IN],
}

#[derive(Serialize, Clone)]
pub struct CpgEdgeOut {
    pub src: usize,
    pub dst: usize,
    pub edge_kind: String,
    pub kind_idx: usize,
    pub weight: f32,
}

#[derive(Serialize)]
pub struct CpgExtractOut {
    pub rel_path: String,
    pub lang: String,
    pub sha256: String,
    pub loc: usize,
    pub nodes: Vec<CpgNodeOut>,
    pub edges: Vec<CpgEdgeOut>,
}

fn sha256_hex(input: &str) -> String {
    let mut hasher = Sha256::new();
    hasher.update(input.as_bytes());
    let digest = hasher.finalize();
    let mut out = String::with_capacity(64);
    for b in digest {
        use std::fmt::Write;
        let _ = write!(&mut out, "{:02x}", b);
    }
    out
}

fn extract_quoted_after(line: &str, needle: &str) -> Option<String> {
    let pos = line.find(needle)?;
    let rest = &line[pos + needle.len()..];
    for q in ['"', '\''] {
        if let Some(s) = rest.find(q) {
            let after_q = &rest[s + 1..];
            if let Some(e) = after_q.find(q) {
                let candidate = after_q[..e].trim();
                if !candidate.is_empty() {
                    return Some(candidate.to_string());
                }
            }
        }
    }
    None
}

fn extract_identifier_after<'a>(trimmed: &'a str, prefix: &str) -> Option<&'a str> {
    if !trimmed.starts_with(prefix) {
        return None;
    }
    let rest = trimmed[prefix.len()..].trim_start();
    let end = rest
        .find(|c: char| !(c.is_alphanumeric() || c == '_'))
        .unwrap_or(rest.len());
    if end == 0 {
        None
    } else {
        Some(&rest[..end])
    }
}

pub fn extract_cpg_native(rel_path: &str, source: &str, lang: &str) -> CpgExtractOut {
    let lines: Vec<&str> = source.lines().collect();
    let loc = lines.len();
    let sha = sha256_hex(source);

    let mut nodes: Vec<CpgNodeOut> = Vec::with_capacity(64);
    let mut edges: Vec<CpgEdgeOut> = Vec::with_capacity(128);

    // Root module node (idx = 0)
    nodes.push(CpgNodeOut {
        idx: 0,
        layer: "AST".to_string(),
        kind: "MODULE".to_string(),
        symbol: rel_path.to_string(),
        line_start: 1,
        line_end: loc.max(1),
        complexity: 1,
        features: [0.0; D_IN],
    });

    let mut func_by_name: HashMap<String, usize> = HashMap::new();
    let mut func_calls_raw: Vec<(usize, Vec<String>)> = Vec::new();
    let mut pending_reqs: Vec<String> = Vec::new();
    let mut pending_routes: Vec<String> = Vec::new();

    let lang_low = lang.to_ascii_lowercase();
    let is_css = lang_low == "css" || rel_path.ends_with(".css");
    let is_md = lang_low == "markdown" || rel_path.ends_with(".md");

    if is_css {
        for (i, raw_line) in lines.iter().enumerate() {
            let line_no = i + 1;
            let trimmed = raw_line.trim();
            if let Some(pos) = trimmed.find("--") {
                let sub = &trimmed[pos..];
                let end = sub
                    .find(|c: char| !(c.is_alphanumeric() || c == '-' || c == '_'))
                    .unwrap_or(sub.len());
                if end > 2 {
                    let tok = &sub[..end];
                    let is_def = trimmed[pos + end..].trim_start().starts_with(':');
                    let idx = nodes.len();
                    let mut feats = [0.0f32; D_IN];
                    feats[12] = if is_def { 0.0 } else { 0.05 };
                    nodes.push(CpgNodeOut {
                        idx,
                        layer: "DESIGN_TOKEN".to_string(),
                        kind: if is_def { "TOKEN_DEF" } else { "TOKEN_USE" }.to_string(),
                        symbol: tok.to_string(),
                        line_start: line_no,
                        line_end: line_no,
                        complexity: 1,
                        features: feats,
                    });
                    edges.push(CpgEdgeOut {
                        src: 0,
                        dst: idx,
                        edge_kind: "DESIGN_TOKEN".to_string(),
                        kind_idx: 6,
                        weight: 1.0,
                    });
                }
            }
        }
    } else if is_md {
        for (i, raw_line) in lines.iter().enumerate() {
            let line_no = i + 1;
            for prefix in ["REQ-", "HLR-"] {
                let mut search = *raw_line;
                while let Some(p) = search.find(prefix) {
                    let sub = &search[p..];
                    let end = sub
                        .find(|c: char| !(c.is_alphanumeric() || c == '-'))
                        .unwrap_or(sub.len());
                    if end > prefix.len() {
                        let req_id = &sub[..end];
                        let idx = nodes.len();
                        let mut feats = [0.0f32; D_IN];
                        feats[11] = 1.0;
                        nodes.push(CpgNodeOut {
                            idx,
                            layer: "TRACEABILITY".to_string(),
                            kind: "SPEC_REQ".to_string(),
                            symbol: req_id.to_string(),
                            line_start: line_no,
                            line_end: line_no,
                            complexity: 1,
                            features: feats,
                        });
                        edges.push(CpgEdgeOut {
                            src: 0,
                            dst: idx,
                            edge_kind: "TRACEABILITY".to_string(),
                            kind_idx: 7,
                            weight: 1.0,
                        });
                    }
                    search = &sub[end..];
                }
            }
        }
    } else {
        // Python / JavaScript / HTML unified structural 6-layer extraction
        let mut current_fn_idx: Option<usize> = None;
        let mut current_fn_indent: usize = 0;

        for (i, raw_line) in lines.iter().enumerate() {
            let line_no = i + 1;
            let trimmed = raw_line.trim();
            if trimmed.is_empty() || trimmed.starts_with('#') || trimmed.starts_with("//") {
                continue;
            }
            let indent = raw_line.len() - raw_line.trim_start().len();

            if let Some(_fn_idx) = current_fn_idx {
                if indent <= current_fn_indent
                    && !trimmed.starts_with('@')
                    && !trimmed.starts_with("elif ")
                    && !trimmed.starts_with("else")
                    && !trimmed.starts_with("except")
                    && !trimmed.starts_with("finally")
                    && !trimmed.starts_with('}')
                {
                    current_fn_idx = None;
                }
            }

            // Decorator / Route / @req detection
            if trimmed.starts_with('@') {
                if trimmed.contains("req(") {
                    let mut rest = trimmed;
                    while let Some(p) = rest.find("REQ-") {
                        let sub = &rest[p..];
                        let end = sub
                            .find(|c: char| !(c.is_alphanumeric() || c == '-'))
                            .unwrap_or(sub.len());
                        if end > 4 {
                            pending_reqs.push(sub[..end].to_string());
                        }
                        rest = &sub[end..];
                    }
                }
                if trimmed.contains(".get(")
                    || trimmed.contains(".post(")
                    || trimmed.contains(".get_prefix(")
                    || trimmed.contains(".post_prefix(")
                {
                    if let Some(route) = extract_quoted_after(trimmed, "(") {
                        if route.starts_with("/api/") {
                            pending_routes.push(route);
                        }
                    }
                }
                continue;
            }

            // Class or Function definition
            let class_name = extract_identifier_after(trimmed, "class ");
            let fn_name = extract_identifier_after(trimmed, "def ")
                .or_else(|| extract_identifier_after(trimmed, "async def "))
                .or_else(|| extract_identifier_after(trimmed, "function "))
                .or_else(|| extract_identifier_after(trimmed, "async function "));

            if let Some(cname) = class_name {
                let idx = nodes.len();
                nodes.push(CpgNodeOut {
                    idx,
                    layer: "AST".to_string(),
                    kind: "CLASS".to_string(),
                    symbol: cname.to_string(),
                    line_start: line_no,
                    line_end: line_no,
                    complexity: 1,
                    features: [0.0; D_IN],
                });
                edges.push(CpgEdgeOut {
                    src: 0,
                    dst: idx,
                    edge_kind: "AST".to_string(),
                    kind_idx: 0,
                    weight: 1.0,
                });
                continue;
            }

            if let Some(fname) = fn_name {
                let idx = nodes.len();
                let is_async = trimmed.starts_with("async ");
                let has_types = trimmed.contains("->") || trimmed.contains(':');
                let has_req = !pending_reqs.is_empty();

                let mut feats = [0.0f32; D_IN];
                feats[0] = 1.0; // function node
                feats[5] = if has_types { 0.0 } else { 0.6 };
                feats[9] = if is_async { 1.0 } else { 0.0 };
                feats[11] = if has_req { 1.0 } else { 0.0 };

                nodes.push(CpgNodeOut {
                    idx,
                    layer: "AST".to_string(),
                    kind: "FUNC".to_string(),
                    symbol: fname.to_string(),
                    line_start: line_no,
                    line_end: line_no,
                    complexity: 1,
                    features: feats,
                });
                edges.push(CpgEdgeOut {
                    src: 0,
                    dst: idx,
                    edge_kind: "AST".to_string(),
                    kind_idx: 0,
                    weight: 1.0,
                });

                func_by_name.insert(fname.to_string(), idx);
                func_calls_raw.push((idx, Vec::new()));

                for req_id in pending_reqs.drain(..) {
                    let r_idx = nodes.len();
                    let mut r_feats = [0.0f32; D_IN];
                    r_feats[11] = 1.0;
                    nodes.push(CpgNodeOut {
                        idx: r_idx,
                        layer: "TRACEABILITY".to_string(),
                        kind: "REQ_TAG".to_string(),
                        symbol: req_id,
                        line_start: line_no,
                        line_end: line_no,
                        complexity: 1,
                        features: r_feats,
                    });
                    edges.push(CpgEdgeOut {
                        src: r_idx,
                        dst: idx,
                        edge_kind: "TRACEABILITY".to_string(),
                        kind_idx: 7,
                        weight: 1.0,
                    });
                }

                for route in pending_routes.drain(..) {
                    let rt_idx = nodes.len();
                    let mut rt_feats = [0.0f32; D_IN];
                    rt_feats[0] = 1.0;
                    rt_feats[11] = feats[11];
                    rt_feats[13] = 1.0;
                    nodes.push(CpgNodeOut {
                        idx: rt_idx,
                        layer: "CROSS_SEAM".to_string(),
                        kind: "ROUTE_DEF".to_string(),
                        symbol: route,
                        line_start: line_no,
                        line_end: line_no,
                        complexity: 1,
                        features: rt_feats,
                    });
                    edges.push(CpgEdgeOut {
                        src: rt_idx,
                        dst: idx,
                        edge_kind: "CROSS_SEAM".to_string(),
                        kind_idx: 4,
                        weight: 1.0,
                    });
                }

                current_fn_idx = Some(idx);
                current_fn_indent = indent;
                continue;
            }

            // Inside function body or top-level statement analysis
            let owner_idx = current_fn_idx.unwrap_or(0);
            if owner_idx < nodes.len() {
                nodes[owner_idx].line_end = line_no;
                let fn_loc = (nodes[owner_idx].line_end - nodes[owner_idx].line_start + 1) as f32;
                nodes[owner_idx].features[8] = (fn_loc / 80.0).min(1.0);
                let rel_indent = indent.saturating_sub(current_fn_indent) as f32;
                if (rel_indent / 20.0).min(1.0) > nodes[owner_idx].features[2] {
                    nodes[owner_idx].features[2] = (rel_indent / 20.0).min(1.0);
                }

                // CFG branching complexity
                if trimmed.starts_with("if ")
                    || trimmed.starts_with("elif ")
                    || trimmed.starts_with("for ")
                    || trimmed.starts_with("while ")
                    || trimmed.starts_with("except")
                    || trimmed.contains(" && ")
                    || trimmed.contains(" || ")
                {
                    nodes[owner_idx].complexity += 1;
                    let c = nodes[owner_idx].complexity as f32;
                    nodes[owner_idx].features[1] = (c / 12.0).min(1.0);
                    nodes[owner_idx].features[14] = (c / fn_loc.max(1.0)).min(1.0);
                }

                // Swallowed exception detection
                if trimmed == "pass" && i > 0 && lines[i - 1].trim().starts_with("except") {
                    nodes[owner_idx].features[6] = 1.0;
                }

                // Dangerous sink / Taint Flow detection
                if trimmed.contains("eval(")
                    || trimmed.contains("exec(")
                    || trimmed.contains("shell=True")
                    || trimmed.contains("os.system(")
                    || trimmed.contains("subprocess.Popen")
                {
                    nodes[owner_idx].features[7] = 1.0;
                    let sink_idx = nodes.len();
                    let mut s_feats = [0.0f32; D_IN];
                    s_feats[7] = 1.0;
                    s_feats[15] = 1.0 - nodes[owner_idx].features[11];
                    nodes.push(CpgNodeOut {
                        idx: sink_idx,
                        layer: "PDG".to_string(),
                        kind: "TAINT_SINK".to_string(),
                        symbol: "dangerous_sink".to_string(),
                        line_start: line_no,
                        line_end: line_no,
                        complexity: 1,
                        features: s_feats,
                    });
                    edges.push(CpgEdgeOut {
                        src: owner_idx,
                        dst: sink_idx,
                        edge_kind: "TAINT_FLOW".to_string(),
                        kind_idx: 3,
                        weight: 1.0,
                    });
                }

                if trimmed.contains("SELECT ")
                    || trimmed.contains("INSERT ")
                    || trimmed.contains("UPDATE ")
                    || trimmed.contains("sqlite3")
                {
                    nodes[owner_idx].features[10] = 1.0;
                }

                let has_req = nodes[owner_idx].features[11];
                let has_sink = nodes[owner_idx].features[7];
                let swallow = nodes[owner_idx].features[6];
                nodes[owner_idx].features[15] = ((has_sink + 0.6 * swallow) * (1.0 - has_req)).min(1.0);
            }

            // JS fetch('/api/...') cross-seam detection
            if trimmed.contains("fetch(") && trimmed.contains("/api/") {
                if let Some(api_url) = extract_quoted_after(trimmed, "fetch(") {
                    let clean_route = api_url.split('?').next().unwrap_or(&api_url).to_string();
                    if clean_route.starts_with("/api/") {
                        let f_idx = nodes.len();
                        let mut f_feats = [0.0f32; D_IN];
                        f_feats[13] = 1.0;
                        nodes.push(CpgNodeOut {
                            idx: f_idx,
                            layer: "CROSS_SEAM".to_string(),
                            kind: "JS_FETCH".to_string(),
                            symbol: clean_route,
                            line_start: line_no,
                            line_end: line_no,
                            complexity: 1,
                            features: f_feats,
                        });
                        edges.push(CpgEdgeOut {
                            src: owner_idx,
                            dst: f_idx,
                            edge_kind: "CROSS_SEAM".to_string(),
                            kind_idx: 4,
                            weight: 1.0,
                        });
                    }
                }
            }

            // Intra-file function call harvesting: `ident(`
            if let Some(fn_slot) = func_calls_raw.iter_mut().find(|(id, _)| *id == owner_idx) {
                let bytes = trimmed.as_bytes();
                let mut pos = 0;
                while pos < bytes.len() {
                    if bytes[pos] == b'(' && pos > 0 {
                        let mut start = pos;
                        while start > 0
                            && (bytes[start - 1].is_ascii_alphanumeric() || bytes[start - 1] == b'_')
                        {
                            start -= 1;
                        }
                        if start < pos {
                            let callee = &trimmed[start..pos];
                            if !matches!(
                                callee,
                                "if" | "for" | "while" | "return" | "except" | "print" | "len" | "str" | "int" | "float"
                            ) {
                                fn_slot.1.push(callee.to_string());
                            }
                        }
                    }
                    pos += 1;
                }
            }
        }

        // Resolve intra-file CALL & DEF_USE edges and compute fan-in / fan-out
        let mut fan_in: Vec<usize> = vec![0; nodes.len()];
        let mut fan_out: Vec<usize> = vec![0; nodes.len()];
        let mut seen_calls: HashSet<(usize, usize)> = HashSet::new();

        for (caller_idx, callees) in func_calls_raw {
            for callee_name in callees {
                if let Some(&callee_idx) = func_by_name.get(&callee_name) {
                    if caller_idx != callee_idx && seen_calls.insert((caller_idx, callee_idx)) {
                        fan_out[caller_idx] += 1;
                        fan_in[callee_idx] += 1;
                        edges.push(CpgEdgeOut {
                            src: caller_idx,
                            dst: callee_idx,
                            edge_kind: "CALL".to_string(),
                            kind_idx: 5,
                            weight: 1.0,
                        });
                    }
                }
            }
        }

        for n in &mut nodes {
            n.features[3] = (fan_in[n.idx] as f32 / 8.0).min(1.0);
            n.features[4] = (fan_out[n.idx] as f32 / 8.0).min(1.0);
        }
    }

    CpgExtractOut {
        rel_path: rel_path.to_string(),
        lang: lang.to_string(),
        sha256: sha,
        loc,
        nodes,
        edges,
    }
}

pub fn build_default_gnn_weights() -> Vec<f32> {
    let mut w = vec![0.0f32; TOTAL_GNN_PARAMS];

    // Layer 1 offsets
    let off_w_self1 = 0;
    let off_w_edge1 = off_w_self1 + D_IN * H_DIM;
    let off_b1 = off_w_edge1 + NUM_EDGE_TYPES * D_IN * H_DIM;
    // Layer 2 offsets
    let off_w_self2 = off_b1 + H_DIM;
    let off_w_edge2 = off_w_self2 + H_DIM * H_DIM;
    let off_b2 = off_w_edge2 + NUM_EDGE_TYPES * H_DIM * H_DIM;
    // Output head offsets
    let off_w_out = off_b2 + H_DIM;
    let off_b_out = off_w_out + H_DIM;

    // Calibrated structural priors across channels:
    // Hidden units 0..15 capture structural/taint/complexity risk signals
    // Hidden units 16..31 capture test-traceability & type-safety protective signals
    let risk_priors: [(usize, f32); 8] = [
        (1, 0.95),  // complexity
        (2, 0.85),  // nesting depth
        (5, 0.35),  // untyped/dynamic
        (6, 1.35),  // swallows_exception
        (7, 1.75),  // dangerous sink
        (8, 0.45),  // loc
        (14, 0.55), // branch density
        (15, 1.65), // untested sink interaction
    ];
    for (feat_i, val) in risk_priors {
        for h in 0..16 {
            let scale = 1.0 - (h as f32) * 0.03;
            w[off_w_self1 + feat_i * H_DIM + h] = val * scale * 0.25;
            for e_kind in 0..NUM_EDGE_TYPES {
                let e_mult = match e_kind {
                    3 => 1.4, // TAINT_FLOW
                    5 => 0.8, // CALL
                    4 => 0.7, // CROSS_SEAM
                    _ => 0.35,
                };
                w[off_w_edge1 + (e_kind * D_IN * H_DIM) + feat_i * H_DIM + h] = val * e_mult * 0.18;
            }
        }
    }

    // Protective signals (feature 11 = @req traceability tag)
    for h in 16..H_DIM {
        let scale = 1.0 - ((h - 16) as f32) * 0.025;
        w[off_w_self1 + 11 * H_DIM + h] = 1.50 * scale * 0.35;
        w[off_w_edge1 + (7 * D_IN * H_DIM) + 11 * H_DIM + h] = 1.60 * scale * 0.35; // TRACEABILITY edge
    }

    // Layer 2 identity + neighborhood propagation
    for h in 0..H_DIM {
        w[off_w_self2 + h * H_DIM + h] = 0.85;
        for e_kind in 0..NUM_EDGE_TYPES {
            let e_mult = if e_kind == 3 { 0.55 } else if e_kind == 7 { 0.50 } else { 0.22 };
            w[off_w_edge2 + (e_kind * H_DIM * H_DIM) + h * H_DIM + h] = e_mult;
        }
    }

    // Output logistic head
    for h in 0..16 {
        w[off_w_out + h] = 0.42;
    }
    for h in 16..H_DIM {
        w[off_w_out + h] = -0.38;
    }
    w[off_b_out] = -1.35; // Low baseline defect probability (~0.20) for clean normal code

    w
}

#[inline]
fn sigmoid(x: f32) -> f32 {
    if x >= 0.0 {
        let z = (-x).exp();
        1.0 / (1.0 + z)
    } else {
        let z = x.exp();
        z / (1.0 + z)
    }
}

pub fn gnn_forward_core(
    nodes_features: &[Vec<f32>],
    edges: &[(usize, usize, usize, f32)],
    weights: &[f32],
    skip_edge_idx: Option<usize>,
) -> Vec<f32> {
    let n = nodes_features.len();
    if n == 0 {
        return Vec::new();
    }

    let off_w_self1 = 0;
    let off_w_edge1 = off_w_self1 + D_IN * H_DIM;
    let off_b1 = off_w_edge1 + NUM_EDGE_TYPES * D_IN * H_DIM;
    let off_w_self2 = off_b1 + H_DIM;
    let off_w_edge2 = off_w_self2 + H_DIM * H_DIM;
    let off_b2 = off_w_edge2 + NUM_EDGE_TYPES * H_DIM * H_DIM;
    let off_w_out = off_b2 + H_DIM;
    let off_b_out = off_w_out + H_DIM;

    // Degree normalization counts (undirected message passing so risk flows both sink->fn and req->fn)
    let mut deg = vec![0usize; n];
    for (ei, &(u, v, _, _)) in edges.iter().enumerate() {
        if Some(ei) == skip_edge_idx || u >= n || v >= n {
            continue;
        }
        deg[v] += 1;
        deg[u] += 1;
    }

    // Layer 1: h1 [n x H_DIM]
    let mut h1 = vec![0.0f32; n * H_DIM];
    for v in 0..n {
        let xv = &nodes_features[v];
        let base_h = v * H_DIM;
        for h in 0..H_DIM {
            h1[base_h + h] = weights[off_b1 + h];
        }
        for i in 0..D_IN.min(xv.len()) {
            let xi = xv[i];
            if xi != 0.0 {
                let w_row = off_w_self1 + i * H_DIM;
                for h in 0..H_DIM {
                    h1[base_h + h] += xi * weights[w_row + h];
                }
            }
        }
    }

    for (ei, &(u, v, ek, ew)) in edges.iter().enumerate() {
        if Some(ei) == skip_edge_idx || u >= n || v >= n {
            continue;
        }
        let ek_clamped = ek.min(NUM_EDGE_TYPES - 1);
        let e_off = off_w_edge1 + ek_clamped * D_IN * H_DIM;

        // Message u -> v
        let norm_v = ew / (deg[v].max(1) as f32);
        let xu = &nodes_features[u];
        let dst_v = v * H_DIM;
        for i in 0..D_IN.min(xu.len()) {
            let val = xu[i] * norm_v;
            if val != 0.0 {
                let w_row = e_off + i * H_DIM;
                for h in 0..H_DIM {
                    h1[dst_v + h] += val * weights[w_row + h];
                }
            }
        }

        // Reverse message v -> u (so TAINT_SINK child / REQ_TAG decorator informs parent FUNC!)
        let norm_u = ew / (deg[u].max(1) as f32);
        let xv = &nodes_features[v];
        let dst_u = u * H_DIM;
        for i in 0..D_IN.min(xv.len()) {
            let val = xv[i] * norm_u;
            if val != 0.0 {
                let w_row = e_off + i * H_DIM;
                for h in 0..H_DIM {
                    h1[dst_u + h] += val * weights[w_row + h];
                }
            }
        }
    }

    for val in &mut h1 {
        if *val < 0.0 {
            *val = 0.0; // ReLU
        }
    }

    // Layer 2: h2 [n x H_DIM]
    let mut h2 = vec![0.0f32; n * H_DIM];
    for v in 0..n {
        let base_h = v * H_DIM;
        for h in 0..H_DIM {
            h2[base_h + h] = weights[off_b2 + h];
        }
        for i in 0..H_DIM {
            let hi = h1[base_h + i];
            if hi != 0.0 {
                let w_row = off_w_self2 + i * H_DIM;
                for h in 0..H_DIM {
                    h2[base_h + h] += hi * weights[w_row + h];
                }
            }
        }
    }

    for (ei, &(u, v, ek, ew)) in edges.iter().enumerate() {
        if Some(ei) == skip_edge_idx || u >= n || v >= n {
            continue;
        }
        let ek_clamped = ek.min(NUM_EDGE_TYPES - 1);
        let e_off = off_w_edge2 + ek_clamped * H_DIM * H_DIM;

        let norm_v = ew / (deg[v].max(1) as f32);
        let src_u = u * H_DIM;
        let dst_v = v * H_DIM;
        for i in 0..H_DIM {
            let val = h1[src_u + i] * norm_v;
            if val != 0.0 {
                let w_row = e_off + i * H_DIM;
                for h in 0..H_DIM {
                    h2[dst_v + h] += val * weights[w_row + h];
                }
            }
        }

        let norm_u = ew / (deg[u].max(1) as f32);
        let src_v = v * H_DIM;
        let dst_u = u * H_DIM;
        for i in 0..H_DIM {
            let val = h1[src_v + i] * norm_u;
            if val != 0.0 {
                let w_row = e_off + i * H_DIM;
                for h in 0..H_DIM {
                    h2[dst_u + h] += val * weights[w_row + h];
                }
            }
        }
    }

    let mut scores = Vec::with_capacity(n);
    let b_out = weights[off_b_out];
    for v in 0..n {
        let base_h = v * H_DIM;
        let mut logit = b_out;
        for h in 0..H_DIM {
            let act = h2[base_h + h].max(0.0);
            logit += act * weights[off_w_out + h];
        }
        scores.push(sigmoid(logit));
    }
    scores
}

#[pyfunction]
fn backend_kind() -> &'static str {
    "rust_native_pyo3"
}

#[pyfunction]
fn default_gnn_weights() -> Vec<f32> {
    build_default_gnn_weights()
}

#[pyfunction]
fn extract_cpg_fast(py: Python<'_>, rel_path: &str, source: &str, lang: &str) -> PyResult<String> {
    let rp = rel_path.to_string();
    let src = source.to_string();
    let lg = lang.to_string();
    let json_str = py.allow_threads(move || {
        let out = extract_cpg_native(&rp, &src, &lg);
        serde_json::to_string(&out).unwrap_or_else(|_| "{}".to_string())
    });
    Ok(json_str)
}

#[pyfunction]
#[pyo3(signature = (nodes_features, edges, weights_opt=None, top_k=3))]
fn gnn_forward_and_explain(
    py: Python<'_>,
    nodes_features: Vec<Vec<f32>>,
    edges: Vec<(usize, usize, usize, f32)>,
    weights_opt: Option<Vec<f32>>,
    top_k: usize,
) -> PyResult<(Vec<f32>, Vec<Vec<(usize, usize, usize, f32)>>)> {
    let res = py.allow_threads(move || {
        let weights = match weights_opt {
            Some(w) if w.len() == TOTAL_GNN_PARAMS => w,
            _ => build_default_gnn_weights(),
        };
        let n = nodes_features.len();
        let base_scores = gnn_forward_core(&nodes_features, &edges, &weights, None);

        // Fast analytical / incident edge attribution for top-risk nodes (or all nodes if small graph <= 64)
        let mut attributions: Vec<Vec<(usize, usize, usize, f32)>> = vec![Vec::new(); n];
        if top_k > 0 && !edges.is_empty() {
            if edges.len() <= 96 {
                // Exact leave-one-edge-out causal sensitivity on compact subgraphs
                for (ei, &(u, v, ek, _)) in edges.iter().enumerate() {
                    let perturbed = gnn_forward_core(&nodes_features, &edges, &weights, Some(ei));
                    if u < n {
                        let du = (base_scores[u] - perturbed[u]).abs();
                        attributions[u].push((u, v, ek, du));
                    }
                    if v < n && v != u {
                        let dv = (base_scores[v] - perturbed[v]).abs();
                        attributions[v].push((u, v, ek, dv));
                    }
                }
            } else {
                // Fast first-order edge energy score on large (>96 edge) modules (< 1 ms!)
                for &(u, v, ek, ew) in &edges {
                    if u < n && v < n {
                        let impact = ew * (base_scores[u] + base_scores[v]) * 0.5;
                        attributions[u].push((u, v, ek, impact));
                        if v != u {
                            attributions[v].push((u, v, ek, impact));
                        }
                    }
                }
            }
            for attr in &mut attributions {
                attr.sort_by(|a, b| b.3.partial_cmp(&a.3).unwrap_or(std::cmp::Ordering::Equal));
                attr.truncate(top_k);
            }
        }
        (base_scores, attributions)
    });
    Ok(res)
}

#[pyfunction]
fn generate_diff_mutants(
    py: Python<'_>,
    source: &str,
    changed_lines: Vec<usize>,
    max_mutants: usize,
) -> PyResult<Vec<(usize, String, String, String)>> {
    let src = source.to_string();
    let res = py.allow_threads(move || {
        let line_set: HashSet<usize> = changed_lines.into_iter().collect();
        let ops: [(&str, &str, &str); 9] = [
            ("==", "!=", "eq_to_neq"),
            ("!=", "==", "neq_to_eq"),
            (" >= ", " < ", "gte_to_lt"),
            (" <= ", " > ", "lte_to_gt"),
            (" > ", " <= ", "gt_to_lte"),
            (" < ", " >= ", "lt_to_gte"),
            ("True", "False", "true_to_false"),
            ("False", "True", "false_to_true"),
            (" + ", " - ", "add_to_sub"),
        ];
        let mut out = Vec::new();
        for (idx, line) in src.lines().enumerate() {
            let line_no = idx + 1;
            if !line_set.is_empty() && !line_set.contains(&line_no) {
                continue;
            }
            let trimmed = line.trim();
            if trimmed.is_empty() || trimmed.starts_with('#') || trimmed.starts_with('@') || trimmed.starts_with("def ") {
                continue;
            }
            for (pat, rep, kind) in ops {
                if line.contains(pat) {
                    let mutated = line.replacen(pat, rep, 1);
                    out.push((line_no, kind.to_string(), line.to_string(), mutated));
                    if out.len() >= max_mutants {
                        return out;
                    }
                }
            }
        }
        out
    });
    Ok(res)
}

#[pyfunction]
fn scan_design_tokens_and_secrets(
    py: Python<'_>,
    rel_path: &str,
    content: &str,
    allowed_tokens: Vec<String>,
) -> PyResult<Vec<(usize, String, String)>> {
    let rp = rel_path.to_string();
    let txt = content.to_string();
    let res = py.allow_threads(move || {
        let _allowed: HashSet<String> = allowed_tokens.into_iter().collect();
        let mut findings = Vec::new();
        let is_ui = rp.ends_with(".html") || rp.ends_with(".js") || rp.ends_with(".css");
        let mut in_token_root = false;

        let secret_prefixes = [
            concat!("sk-", "live-"),
            concat!("AIza", "Sy"),
            concat!("gh", "p_"),
            concat!("AK", "IA"),
            concat!("-----BEGIN ", "RSA PRIVATE KEY-----"),
        ];

        for (idx, line) in txt.lines().enumerate() {
            let line_no = idx + 1;
            let trimmed = line.trim();

            for sp in secret_prefixes {
                if line.contains(sp) {
                    findings.push((
                        line_no,
                        "hardcoded_secret".to_string(),
                        format!("Detected potential hardcoded credential prefix '{}'", sp),
                    ));
                }
            }

            if is_ui {
                if trimmed.starts_with(":root") || trimmed.starts_with("body[data-theme") {
                    in_token_root = true;
                }
                if in_token_root && trimmed.contains('}') {
                    in_token_root = false;
                    continue;
                }
                if !in_token_root && !trimmed.starts_with("--") {
                    let bytes = line.as_bytes();
                    let mut p = 0;
                    while p + 6 < bytes.len() {
                        if bytes[p] == b'#' {
                            let hex_slice = &bytes[p + 1..p + 7];
                            if hex_slice.iter().all(|c| c.is_ascii_hexdigit()) {
                                let raw_hex = &line[p..p + 7];
                                findings.push((
                                    line_no,
                                    "raw_hex_token_drift".to_string(),
                                    format!(
                                        "Raw hex '{}' outside Polar-Obsidian token block; use var(--ds-surface-*) or var(--accent-*)",
                                        raw_hex
                                    ),
                                ));
                                p += 7;
                                continue;
                            }
                        }
                        p += 1;
                    }
                }
            }
        }
        findings
    });
    Ok(res)
}

#[pymodule]
fn paf_sdd_core(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(backend_kind, m)?)?;
    m.add_function(wrap_pyfunction!(default_gnn_weights, m)?)?;
    m.add_function(wrap_pyfunction!(extract_cpg_fast, m)?)?;
    m.add_function(wrap_pyfunction!(gnn_forward_and_explain, m)?)?;
    m.add_function(wrap_pyfunction!(generate_diff_mutants, m)?)?;
    m.add_function(wrap_pyfunction!(scan_design_tokens_and_secrets, m)?)?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_cpg_and_gnn_native_rust() {
        let py_src = "import subprocess\ndef bad(cmd):\n    try:\n        eval(cmd)\n    except Exception:\n        pass\n";
        let cpg = extract_cpg_native("fleet/bad.py", py_src, "python");
        assert!(cpg.nodes.len() >= 3);
        let feats: Vec<Vec<f32>> = cpg.nodes.iter().map(|n| n.features.to_vec()).collect();
        let edges: Vec<(usize, usize, usize, f32)> = cpg
            .edges
            .iter()
            .map(|e| (e.src, e.dst, e.kind_idx, e.weight))
            .collect();
        let w = build_default_gnn_weights();
        let scores = gnn_forward_core(&feats, &edges, &w, None);
        assert!(scores.iter().all(|&s| (0.0..=1.0).contains(&s)));
        assert!(scores[1] > 0.45);
    }
}
