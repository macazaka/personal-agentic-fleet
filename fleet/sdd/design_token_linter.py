"""
AFCC Polar-Obsidian Design System W3C DTCG Token Registry Exporter & UI Compliance Linter.
Merges PAF's existing 3-tier, 6-theme Design System directly into Spec-Driven Development (`SDD`).
Traces to: `REQ-DS-001`, `REQ-DS-002`, `LEAD-04`.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
from typing import Any, Dict, List, Optional

from fleet.config import BASE_DIR
from fleet.sdd import req
from fleet.sdd.native_bridge import scan_design_tokens_and_secrets

CSS_PATH = BASE_DIR / "web" / "static" / "css" / "dashboard.css"
TOKENS_JSON_PATH = BASE_DIR / "web" / "design_tokens.json"

SEMANTIC_TOKEN_RECOMMENDATIONS: Dict[str, str] = {
    "surface": "var(--ds-surface-1)",
    "accent": "var(--accent-cyan)",
    "danger": "var(--accent-pink)",
    "success": "var(--accent-green)",
    "warning": "var(--accent-amber)",
    "text": "var(--text-primary)",
    "muted": "var(--text-muted)",
}


def _parse_dashboard_css_tokens(css_text: str) -> Dict[str, Any]:
    root_vars: Dict[str, str] = {}
    themes: Dict[str, Dict[str, str]] = {"polar_default": {}}

    root_match = re.search(r":root\s*\{([^}]+)\}", css_text, re.DOTALL)
    if root_match:
        for name, val in re.findall(r"(--[A-Za-z0-9_-]+)\s*:\s*([^;]+);", root_match.group(1)):
            root_vars[name.strip()] = val.strip()
            themes["polar_default"][name.strip()] = val.strip()

    for tm in re.finditer(r'body\[data-theme="([A-Za-z0-9_-]+)"\][^{]*\{([^}]+)\}', css_text, re.DOTALL):
        t_name = tm.group(1).strip()
        t_map = themes.setdefault(t_name, {})
        for name, val in re.findall(r"(--[A-Za-z0-9_-]+)\s*:\s*([^;]+);", tm.group(2)):
            t_map[name.strip()] = val.strip()

    return {
        "$schema": "https://tr.designtokens.org/format/",
        "system": "AFCC Polar-Obsidian Design System v1.0",
        "source_css": "fleet/web/static/css/dashboard.css",
        "source_sha256": hashlib.sha256(css_text.encode("utf-8")).hexdigest(),
        "css_variables": root_vars,
        "themes": themes,
    }


@req("REQ-DS-001")
def export_canonical_design_tokens(
    css_path: Path = CSS_PATH,
    out_path: Path = TOKENS_JSON_PATH,
) -> Dict[str, Any]:
    css_text = css_path.read_text(encoding="utf-8")
    doc = _parse_dashboard_css_tokens(css_text)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return doc


@req("REQ-DS-001")
def verify_design_token_sync(
    css_path: Path = CSS_PATH,
    tokens_path: Path = TOKENS_JSON_PATH,
) -> Dict[str, Any]:
    if not tokens_path.is_file():
        export_canonical_design_tokens(css_path=css_path, out_path=tokens_path)
    css_text = css_path.read_text(encoding="utf-8")
    live_doc = _parse_dashboard_css_tokens(css_text)
    saved_doc = json.loads(tokens_path.read_text(encoding="utf-8"))
    saved_vars = saved_doc.get("css_variables") or {}
    live_vars = live_doc.get("css_variables") or {}
    missing = sorted(set(live_vars.keys()) - set(saved_vars.keys()))
    drifted = sorted(k for k in live_vars if saved_vars.get(k) != live_vars.get(k))
    return {
        "in_sync": len(missing) == 0 and len(drifted) == 0,
        "token_count": len(live_vars),
        "theme_count": len(live_doc.get("themes") or {}),
        "missing_tokens": missing,
        "drifted_tokens": drifted,
    }


@req("REQ-DS-002")
def lint_ui_design_tokens(
    rel_path: str,
    content: str,
    allowed_tokens: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    raw_findings = scan_design_tokens_and_secrets(rel_path, content, allowed_tokens=allowed_tokens)
    structured: List[Dict[str, Any]] = []
    for line_no, kind, detail in raw_findings:
        rec_tok = "var(--ds-surface-1)"
        if "ff00" in detail.lower() or "f43f" in detail.lower():
            rec_tok = "var(--accent-pink)"
        elif "00f2" in detail.lower() or "38bd" in detail.lower():
            rec_tok = "var(--accent-cyan)"
        elif "10b9" in detail.lower() or "ff34" in detail.lower():
            rec_tok = "var(--accent-green)"
        structured.append(
            {
                "rel_path": rel_path,
                "line": int(line_no),
                "kind": kind,
                "detail": detail,
                "recommended_token": rec_tok,
            }
        )
    return structured
