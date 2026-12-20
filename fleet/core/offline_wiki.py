"""
Offline Wiki & Documentation Engine for Personal Agentic Fleet (AFCC).

Provides 100% offline, zero-token ($0.00) access to all repository Wiki pages (`wiki/`),
deep-dive architecture & engineering specs (`docs/`, `fleet/docs/`), and root guides
(`README.md`, `CHANGELOG.md`, `INSTALL.md`, `SECURITY.md`, `CONTRIBUTING.md`):
  1. In-memory mtime-cached corpus indexer parsed in `wiki/_Sidebar.md` hierarchy order
  2. Fast multi-term ranked full-text search with heading anchor matching & contextual snippets
  3. Table of Contents (TOC) extraction, reading-time calculation & `[[Wiki]]` cross-link resolution
  4. Standalone single-file Offline HTML Exporter (`AFCC_Offline_Wiki.html`) saved to internal
     laptop SSD (`%LOCALAPPDATA%/PersonalAgenticFleet/offline_wiki/AFCC_Offline_Wiki.html`) so
     the entire searchable Wiki works even when AFCC is stopped, Wi-Fi is off, or USB drives are unplugged.
"""

from __future__ import annotations

import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import re
import threading
from typing import Any, Dict, List, Optional, Tuple

from fleet.config import BASE_DIR

PROJECT_ROOT = BASE_DIR.parent
WIKI_DIR = PROJECT_ROOT / "wiki"
DOCS_DIR = PROJECT_ROOT / "docs"
FLEET_DOCS_DIR = PROJECT_ROOT / "fleet" / "docs"
ROOT_GUIDE_FILES = (
    "README.md",
    "DISCLAIMER.md",
    "INSTALL.md",
    "CHANGELOG.md",
    "SECURITY.md",
    "CONTRIBUTING.md",
)


def get_default_offline_export_path() -> Path:
    """Returns internal laptop SSD path for the standalone offline HTML Wiki bundle."""
    local_app = os.environ.get("LOCALAPPDATA", "").strip()
    if local_app:
        return Path(local_app) / "PersonalAgenticFleet" / "offline_wiki" / "AFCC_Offline_Wiki.html"
    return Path.home() / ".personal_agentic_fleet" / "offline_wiki" / "AFCC_Offline_Wiki.html"


def _slugify_heading(text: str) -> str:
    clean = re.sub(r"`[^`]*`", lambda m: m.group(0).strip("`"), str(text or ""))
    clean = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", clean)
    clean = re.sub(r"[^\w\s-]", "", clean.lower()).strip()
    clean = re.sub(r"[\s_]+", "-", clean)
    return clean or "section"


def _strip_markdown_plain(md: str) -> str:
    txt = re.sub(r"```[\s\S]*?```", " ", md)
    txt = re.sub(r"`([^`]*)`", r"\1", txt)
    txt = re.sub(r"!\[\[?[^\]]*\]\]?(?:\([^)]*\))?", " ", txt)
    txt = re.sub(r"\[\[([^\]|]+)\|([^\]]+)\]\]", r"\2", txt)
    txt = re.sub(r"\[\[([^\]]+)\]\]", r"\1", txt)
    txt = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", txt)
    txt = re.sub(r"^#{1,6}\s+", "", txt, flags=re.MULTILINE)
    txt = re.sub(r"[*_~>|]", " ", txt)
    txt = re.sub(r"\s+", " ", txt)
    return txt.strip()


def _extract_headings(md: str) -> List[Dict[str, Any]]:
    headings: List[Dict[str, Any]] = []
    seen_ids: Dict[str, int] = {}
    in_code = False
    for line in md.splitlines():
        s = line.strip()
        if s.startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        m = re.match(r"^(#{1,4})\s+(.+?)\s*#*$", s)
        if not m:
            continue
        level = len(m.group(1))
        raw_title = m.group(2).strip()
        # Strip inline markdown links from heading text
        clean_title = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", raw_title)
        clean_title = re.sub(r"[`*_]", "", clean_title).strip()
        base_id = _slugify_heading(clean_title)
        cnt = seen_ids.get(base_id, 0)
        seen_ids[base_id] = cnt + 1
        hid = base_id if cnt == 0 else f"{base_id}-{cnt}"
        headings.append({"level": level, "title": clean_title, "id": hid})
    return headings


def _parse_sidebar_order(wiki_dir: Path) -> Tuple[Dict[str, Tuple[str, str, int]], List[str]]:
    """
    Parses `wiki/_Sidebar.md` to preserve official section grouping, display titles, and order.
    Returns:
      - slug_meta: {slug -> (section_name, display_label, order_idx)}
      - section_order: ordered list of section names
    """
    sidebar_file = wiki_dir / "_Sidebar.md"
    slug_meta: Dict[str, Tuple[str, str, int]] = {}
    section_order: List[str] = []
    if not sidebar_file.is_file():
        return slug_meta, section_order

    current_section = "Core Architecture"
    order_idx = 0
    try:
        for line in sidebar_file.read_text(encoding="utf-8", errors="replace").splitlines():
            s = line.strip()
            if s.startswith("### "):
                sec = s[4:].strip()
                if sec.startswith("[[") and sec.endswith("]]"):
                    continue
                if sec.lower() == "quick reference":
                    break
                current_section = sec
                if current_section not in section_order:
                    section_order.append(current_section)
            elif s.startswith("- [["):
                m = re.match(r"^- \[\[([^\]|]+)(?:\|([^\]]+))?\]\]", s)
                if m:
                    slug = m.group(1).strip()
                    label = (m.group(2) or slug.replace("-", " ")).strip()
                    if slug not in slug_meta:
                        slug_meta[slug] = (current_section, label, order_idx)
                        order_idx += 1
    except Exception:
        pass
    return slug_meta, section_order


class OfflineWikiEngine:
    """In-memory cached offline Wiki & Docs indexer, full-text search engine, and HTML exporter."""

    def __init__(self, project_root: Optional[Path] = None) -> None:
        self.project_root = Path(project_root) if project_root else PROJECT_ROOT
        self._lock = threading.RLock()
        self._pages_by_slug: Dict[str, Dict[str, Any]] = {}
        self._ordered_slugs: List[str] = []
        self._sections: List[Dict[str, Any]] = []
        self._last_fingerprint: str = ""
        self._last_loaded_at: str = ""

    def _collect_source_files(self) -> List[Tuple[str, str, str, Path]]:
        """Returns list of (slug, scope, default_section, file_path)."""
        out: List[Tuple[str, str, str, Path]] = []
        wiki_dir = self.project_root / "wiki"
        docs_dir = self.project_root / "docs"
        fleet_docs_dir = self.project_root / "fleet" / "docs"

        if wiki_dir.is_dir():
            for p in sorted(wiki_dir.glob("*.md")):
                if p.name.startswith("_"):
                    continue
                out.append((p.stem, "wiki", "Wiki Guides", p))

        if docs_dir.is_dir():
            for p in sorted(docs_dir.glob("*.md")):
                out.append((f"docs/{p.stem}", "docs", "Deep-Dive Engineering Docs", p))

        if fleet_docs_dir.is_dir():
            for p in sorted(fleet_docs_dir.glob("*.md")):
                out.append((f"docs/{p.stem}", "docs", "Deep-Dive Engineering Docs", p))

        for fname in ROOT_GUIDE_FILES:
            fp = self.project_root / fname
            if fp.is_file():
                out.append((f"guide/{fp.stem}", "guides", "Project Guides & Policies", fp))

        return out

    def _compute_fingerprint(self, entries: List[Tuple[str, str, str, Path]]) -> str:
        parts: List[str] = []
        sidebar_p = self.project_root / "wiki" / "_Sidebar.md"
        if sidebar_p.is_file():
            st = sidebar_p.stat()
            parts.append(f"_Sidebar:{int(st.st_mtime_ns)}:{st.st_size}")
        for slug, _, _, fp in entries:
            try:
                st = fp.stat()
                parts.append(f"{slug}:{int(st.st_mtime_ns)}:{st.st_size}")
            except Exception:
                continue
        return "|".join(parts)

    def ensure_indexed(self, force: bool = False) -> None:
        """Loads or refreshes all markdown pages whenever any source file changes on disk."""
        with self._lock:
            entries = self._collect_source_files()
            fp = self._compute_fingerprint(entries)
            if not force and fp == self._last_fingerprint and self._pages_by_slug:
                return

            sidebar_meta, section_order = _parse_sidebar_order(self.project_root / "wiki")
            pages: Dict[str, Dict[str, Any]] = {}
            sortable: List[Tuple[int, int, str]] = []

            for slug, scope, default_sec, path in entries:
                try:
                    raw_md = path.read_text(encoding="utf-8", errors="replace")
                    mtime_iso = datetime.fromtimestamp(path.stat().st_mtime).isoformat()
                except Exception:
                    continue

                headings = _extract_headings(raw_md)
                h1_title = next((h["title"] for h in headings if h["level"] == 1), "")
                plain_text = _strip_markdown_plain(raw_md)
                words = len(plain_text.split())
                read_min = max(1, int(round(words / 220.0)))

                if slug in sidebar_meta:
                    sec_name, label, ord_idx = sidebar_meta[slug]
                    scope_rank = 0
                else:
                    sec_name = default_sec
                    label = h1_title or path.stem.replace("-", " ").replace("_", " ").title()
                    ord_idx = 1000
                    scope_rank = 1 if scope == "wiki" else (2 if scope == "docs" else 3)

                rel_path = ""
                try:
                    rel_path = str(path.relative_to(self.project_root)).replace("\\", "/")
                except Exception:
                    rel_path = path.name

                pages[slug] = {
                    "slug": slug,
                    "title": label,
                    "h1_title": h1_title or label,
                    "scope": scope,
                    "section": sec_name,
                    "source_path": rel_path,
                    "modified_at": mtime_iso,
                    "word_count": words,
                    "reading_time_min": read_min,
                    "headings": headings,
                    "markdown": raw_md,
                    "plain_text": plain_text,
                    "plain_lower": plain_text.lower(),
                    "title_lower": label.lower(),
                    "slug_lower": slug.lower(),
                }
                sortable.append((scope_rank, ord_idx, slug))

            sortable.sort(key=lambda t: (t[0], t[1], t[2].lower()))
            ordered_slugs = [t[2] for t in sortable]

            # Build ordered section tree
            sec_buckets: Dict[str, List[Dict[str, Any]]] = {}
            ordered_sec_names: List[str] = list(section_order)
            for slug in ordered_slugs:
                p = pages[slug]
                sname = p["section"]
                if sname not in ordered_sec_names:
                    ordered_sec_names.append(sname)
                sec_buckets.setdefault(sname, []).append({
                    "slug": p["slug"],
                    "title": p["title"],
                    "scope": p["scope"],
                    "word_count": p["word_count"],
                    "reading_time_min": p["reading_time_min"],
                })

            sections_out = [
                {"name": sname, "pages": sec_buckets[sname]}
                for sname in ordered_sec_names
                if sec_buckets.get(sname)
            ]

            self._pages_by_slug = pages
            self._ordered_slugs = ordered_slugs
            self._sections = sections_out
            self._last_fingerprint = fp
            self._last_loaded_at = datetime.now().isoformat()

    def get_index_payload(self, force: bool = False) -> Dict[str, Any]:
        """Returns complete offline sidebar navigation tree, corpus stats, and SSD export status."""
        self.ensure_indexed(force=force)
        export_path = get_default_offline_export_path()
        export_exists = export_path.is_file()
        export_size_kb = round(export_path.stat().st_size / 1024.0, 1) if export_exists else 0.0
        export_updated = (
            datetime.fromtimestamp(export_path.stat().st_mtime).isoformat()
            if export_exists
            else ""
        )

        with self._lock:
            pages = list(self._pages_by_slug.values())
            wiki_cnt = sum(1 for p in pages if p["scope"] == "wiki")
            docs_cnt = sum(1 for p in pages if p["scope"] == "docs")
            guides_cnt = sum(1 for p in pages if p["scope"] == "guides")
            total_words = sum(int(p["word_count"]) for p in pages)
            return {
                "status": "ok",
                "offline_ready": True,
                "indexed_at": self._last_loaded_at,
                "stats": {
                    "total_pages": len(pages),
                    "wiki_pages": wiki_cnt,
                    "docs_pages": docs_cnt,
                    "guide_pages": guides_cnt,
                    "total_words": total_words,
                },
                "sections": self._sections,
                "default_slug": "Home" if "Home" in self._pages_by_slug else (self._ordered_slugs[0] if self._ordered_slugs else ""),
                "standalone_export": {
                    "path": str(export_path),
                    "exists": export_exists,
                    "size_kb": export_size_kb,
                    "updated_at": export_updated,
                },
            }

    def resolve_slug(self, raw_slug: str) -> Optional[str]:
        """Resolves case-insensitive wiki links, `.md` suffixes, or basenames to canonical slugs."""
        self.ensure_indexed()
        cand = str(raw_slug or "").strip().split("#")[0].strip()
        if not cand:
            return "Home" if "Home" in self._pages_by_slug else (self._ordered_slugs[0] if self._ordered_slugs else None)
        if cand.endswith(".md"):
            cand = cand[:-3]
        cand_norm = cand.replace("\\", "/").lstrip("./")
        with self._lock:
            if cand_norm in self._pages_by_slug:
                return cand_norm
            low = cand_norm.lower()
            for slug in self._ordered_slugs:
                if slug.lower() == low:
                    return slug
            # Match by basename (e.g. `ARCHITECTURE` -> `docs/ARCHITECTURE`)
            base_low = cand_norm.split("/")[-1].lower()
            for slug in self._ordered_slugs:
                if slug.split("/")[-1].lower() == base_low:
                    return slug
        return None

    def get_page(self, raw_slug: str) -> Dict[str, Any]:
        """Returns full markdown, TOC headings, metadata, and Prev/Next neighbors for a page."""
        slug = self.resolve_slug(raw_slug)
        if not slug:
            return {"status": "error", "message": f"Wiki page '{raw_slug}' not found offline."}
        with self._lock:
            p = self._pages_by_slug[slug]
            idx = self._ordered_slugs.index(slug) if slug in self._ordered_slugs else -1
            prev_page = None
            next_page = None
            if idx > 0:
                ps = self._pages_by_slug[self._ordered_slugs[idx - 1]]
                prev_page = {"slug": ps["slug"], "title": ps["title"]}
            if 0 <= idx < len(self._ordered_slugs) - 1:
                ns = self._pages_by_slug[self._ordered_slugs[idx + 1]]
                next_page = {"slug": ns["slug"], "title": ns["title"]}

            return {
                "status": "ok",
                "slug": p["slug"],
                "title": p["title"],
                "h1_title": p["h1_title"],
                "scope": p["scope"],
                "section": p["section"],
                "source_path": p["source_path"],
                "modified_at": p["modified_at"],
                "word_count": p["word_count"],
                "reading_time_min": p["reading_time_min"],
                "headings": p["headings"],
                "markdown": p["markdown"],
                "prev_page": prev_page,
                "next_page": next_page,
            }

    def search(self, query: str, scope: str = "all", limit: int = 25) -> Dict[str, Any]:
        """
        Ranked full-text offline search across all Wiki, Docs & Guide pages.
        Scores exact title, heading anchors, slug, phrase, and multi-term body matches.
        """
        self.ensure_indexed()
        raw_q = str(query or "").strip()
        clean_scope = str(scope or "all").strip().lower()
        cap = max(1, min(60, int(limit)))
        if not raw_q:
            return {"status": "ok", "query": "", "scope": clean_scope, "total_matches": 0, "results": []}

        q_low = raw_q.lower()
        terms = [t for t in re.split(r"[\s,./:_-]+", q_low) if len(t) >= 2]
        if not terms:
            terms = [q_low]

        results: List[Dict[str, Any]] = []
        with self._lock:
            for slug in self._ordered_slugs:
                p = self._pages_by_slug[slug]
                if clean_scope != "all" and p["scope"] != clean_scope:
                    continue

                score = 0.0
                title_l = p["title_lower"]
                slug_l = p["slug_lower"]
                plain_l = p["plain_lower"]

                if title_l == q_low or slug_l == q_low:
                    score += 120.0
                elif q_low in title_l:
                    score += 65.0
                if q_low in slug_l:
                    score += 35.0
                if q_low in plain_l:
                    score += 40.0

                matched_terms = 0
                for term in terms:
                    t_hits = plain_l.count(term)
                    in_title = term in title_l
                    in_slug = term in slug_l
                    if t_hits > 0 or in_title or in_slug:
                        matched_terms += 1
                    if in_title:
                        score += 28.0
                    if in_slug:
                        score += 16.0
                    if t_hits > 0:
                        score += min(30.0, t_hits * 4.5)

                # Heading matches & best section jump target
                matched_headings: List[Dict[str, str]] = []
                for h in p["headings"]:
                    hl = h["title"].lower()
                    if q_low in hl or any(t in hl for t in terms):
                        score += 32.0 if q_low in hl else 14.0
                        if len(matched_headings) < 3:
                            matched_headings.append({"id": h["id"], "title": h["title"]})

                if matched_terms == 0 and score <= 0:
                    continue

                # Bonus when every query token matches in the page
                if len(terms) > 1 and matched_terms == len(terms):
                    score += 45.0

                # Extract best contextual snippet
                plain = p["plain_text"]
                pos = plain_l.find(q_low)
                if pos < 0:
                    for term in terms:
                        pos = plain_l.find(term)
                        if pos >= 0:
                            break
                if pos < 0:
                    snippet = plain[:200]
                else:
                    start = max(0, pos - 75)
                    end = min(len(plain), pos + 145)
                    prefix = "…" if start > 0 else ""
                    suffix = "…" if end < len(plain) else ""
                    snippet = f"{prefix}{plain[start:end].strip()}{suffix}"

                results.append({
                    "slug": p["slug"],
                    "title": p["title"],
                    "scope": p["scope"],
                    "section": p["section"],
                    "source_path": p["source_path"],
                    "score": round(score, 1),
                    "word_count": p["word_count"],
                    "reading_time_min": p["reading_time_min"],
                    "matched_terms": matched_terms,
                    "total_terms": len(terms),
                    "matched_headings": matched_headings,
                    "snippet": snippet,
                })

        results.sort(key=lambda r: (-r["score"], r["title"].lower()))
        return {
            "status": "ok",
            "query": raw_q,
            "scope": clean_scope,
            "terms": terms,
            "total_matches": len(results),
            "results": results[:cap],
        }

    # ------------------------------------------------------------------
    # Standalone Zero-Dependency Offline HTML Bundle Generator
    # ------------------------------------------------------------------
    def build_standalone_html(self) -> str:
        """
        Generates a single self-contained HTML file containing ALL Wiki, Docs & Guide pages,
        a full Markdown renderer, instant full-text search (Ctrl+K / /), sidebar navigation,
        Table of Contents, and Dark/Light theme toggle. Requires ZERO network & ZERO server.
        """
        self.ensure_indexed(force=True)
        with self._lock:
            bundle_pages = [
                {
                    "slug": p["slug"],
                    "title": p["title"],
                    "scope": p["scope"],
                    "section": p["section"],
                    "source_path": p["source_path"],
                    "word_count": p["word_count"],
                    "reading_time_min": p["reading_time_min"],
                    "headings": p["headings"],
                    "markdown": p["markdown"],
                    "plain_text": p["plain_text"],
                }
                for slug in self._ordered_slugs
                for p in (self._pages_by_slug[slug],)
            ]
            bundle_obj = {
                "generated_at": datetime.now().isoformat(),
                "default_slug": "Home" if "Home" in self._pages_by_slug else (self._ordered_slugs[0] if self._ordered_slugs else ""),
                "sections": self._sections,
                "pages": bundle_pages,
            }

        safe_json = json.dumps(bundle_obj, ensure_ascii=False).replace("</", "<\\/")
        return _STANDALONE_OFFLINE_WIKI_HTML.replace("__OFFLINE_WIKI_DATA__", safe_json)

    def export_standalone_html(self, output_path: Optional[Path] = None) -> Dict[str, Any]:
        """Writes the standalone searchable offline HTML Wiki bundle to disk (default: C:\\ LocalAppData)."""
        target = Path(output_path) if output_path else get_default_offline_export_path()
        target.parent.mkdir(parents=True, exist_ok=True)
        html_content = self.build_standalone_html()
        target.write_text(html_content, encoding="utf-8")
        size_kb = round(target.stat().st_size / 1024.0, 1)
        return {
            "status": "ok",
            "path": str(target),
            "size_kb": size_kb,
            "total_pages": len(self._pages_by_slug),
            "generated_at": datetime.now().isoformat(),
        }


_STANDALONE_OFFLINE_WIKI_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Personal Agentic Fleet — Offline Wiki &amp; Docs</title>
  <style>
    :root {
      --bg: #0b1120;
      --panel: #0f172a;
      --card: #131e35;
      --border: rgba(148, 163, 184, 0.22);
      --text: #e2e8f0;
      --heading: #f8fafc;
      --muted: #94a3b8;
      --accent: #38bdf8;
      --accent-soft: rgba(56, 189, 248, 0.15);
      --code-bg: #020617;
      --mark-bg: rgba(250, 204, 21, 0.28);
      --mark-fg: #fef08a;
    }
    body.light {
      --bg: #f8fafc;
      --panel: #ffffff;
      --card: #f1f5f9;
      --border: #cbd5e1;
      --text: #1e293b;
      --heading: #0f172a;
      --muted: #475569;
      --accent: #0284c7;
      --accent-soft: rgba(2, 132, 199, 0.12);
      --code-bg: #0f172a;
      --mark-bg: #fef08a;
      --mark-fg: #713f12;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg); color: var(--text); height: 100vh; display: flex; flex-direction: column; overflow: hidden;
    }
    header {
      display: flex; align-items: center; gap: 12px; padding: 10px 16px;
      background: var(--panel); border-bottom: 1px solid var(--border); flex-wrap: wrap;
    }
    .brand { font-weight: 800; color: var(--heading); font-size: 15px; display: flex; align-items: center; gap: 8px; white-space: nowrap; }
    .badge { font-size: 11px; padding: 2px 8px; border-radius: 999px; background: var(--accent-soft); color: var(--accent); border: 1px solid var(--border); }
    .search-wrap { flex: 1; min-width: 240px; display: flex; gap: 6px; align-items: center; }
    #searchInput {
      flex: 1; padding: 8px 12px; border-radius: 8px; border: 1px solid var(--border);
      background: var(--bg); color: var(--heading); font-size: 13px; outline: none;
    }
    #searchInput:focus { border-color: var(--accent); }
    .btn {
      padding: 6px 11px; border-radius: 7px; border: 1px solid var(--border);
      background: var(--card); color: var(--text); cursor: pointer; font-size: 12px;
    }
    .btn.active { background: var(--accent-soft); color: var(--accent); border-color: var(--accent); font-weight: 700; }
    .layout { flex: 1; display: grid; grid-template-columns: 270px 1fr 220px; min-height: 0; }
    @media (max-width: 1050px) { .layout { grid-template-columns: 240px 1fr; } #tocPane { display: none; } }
    @media (max-width: 720px) { .layout { grid-template-columns: 1fr; } #sidebarPane { display: none; } }
    aside { background: var(--panel); overflow-y: auto; padding: 12px; }
    #sidebarPane { border-right: 1px solid var(--border); }
    #tocPane { border-left: 1px solid var(--border); font-size: 12px; }
    .sec-title { font-size: 10.5px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); margin: 14px 0 6px 4px; }
    .nav-item {
      display: block; width: 100%; text-align: left; border: none; background: transparent; color: var(--text);
      padding: 6px 9px; border-radius: 6px; cursor: pointer; font-size: 12.5px; margin-bottom: 2px;
    }
    .nav-item:hover { background: var(--card); }
    .nav-item.active { background: var(--accent-soft); color: var(--accent); font-weight: 700; }
    main { overflow-y: auto; padding: 24px 32px; line-height: 1.65; }
    article { max-width: 900px; margin: 0 auto; }
    article h1, article h2, article h3, article h4 { color: var(--heading); margin-top: 1.4em; margin-bottom: 0.5em; }
    article h1 { font-size: 1.85em; border-bottom: 1px solid var(--border); padding-bottom: 8px; margin-top: 0; }
    article h2 { font-size: 1.35em; border-bottom: 1px solid var(--border); padding-bottom: 4px; }
    article a { color: var(--accent); text-decoration: none; }
    article a:hover { text-decoration: underline; }
    article code { font-family: ui-monospace, Consolas, monospace; background: var(--card); padding: 2px 5px; border-radius: 4px; font-size: 0.9em; }
    article pre { position: relative; background: var(--code-bg); color: #e2e8f0; padding: 14px; border-radius: 9px; overflow-x: auto; border: 1px solid var(--border); }
    article pre code { background: transparent; padding: 0; color: inherit; }
    article blockquote { margin: 12px 0; padding: 8px 14px; border-left: 3px solid var(--accent); background: var(--card); border-radius: 0 7px 7px 0; color: var(--muted); }
    article table { width: 100%; border-collapse: collapse; margin: 14px 0; font-size: 13px; }
    article th, article td { border: 1px solid var(--border); padding: 7px 10px; text-align: left; }
    article th { background: var(--card); color: var(--heading); }
    mark { background: var(--mark-bg); color: var(--mark-fg); border-radius: 3px; padding: 0 2px; }
    .search-card { padding: 12px 14px; border-radius: 9px; background: var(--card); border: 1px solid var(--border); margin-bottom: 10px; cursor: pointer; }
    .search-card:hover { border-color: var(--accent); }
    .toc-link { display: block; color: var(--muted); text-decoration: none; padding: 3px 4px; border-radius: 4px; }
    .toc-link:hover { color: var(--accent); background: var(--card); }
    .meta-bar { display: flex; gap: 10px; flex-wrap: wrap; font-size: 11.5px; color: var(--muted); margin-bottom: 14px; }
    .footer-nav { display: flex; justify-content: space-between; margin-top: 28px; padding-top: 14px; border-top: 1px solid var(--border); gap: 10px; }
  </style>
</head>
<body>
  <header>
    <div class="brand">📚 AFCC Offline Wiki <span class="badge" id="pageCountBadge">Offline Ready</span></div>
    <div class="search-wrap">
      <input id="searchInput" type="search" placeholder="🔍 Search all Wiki &amp; Docs offline... (Press / or Ctrl+K)" autocomplete="off">
      <button class="btn active" data-scope="all" onclick="setScope('all')">All</button>
      <button class="btn" data-scope="wiki" onclick="setScope('wiki')">Wiki</button>
      <button class="btn" data-scope="docs" onclick="setScope('docs')">Docs</button>
      <button class="btn" data-scope="guides" onclick="setScope('guides')">Guides</button>
    </div>
    <button class="btn" onclick="document.body.classList.toggle('light')" title="Toggle Dark/Light Theme">🌓 Theme</button>
  </header>
  <div class="layout">
    <aside id="sidebarPane"></aside>
    <main id="mainPane"><article id="articleRoot"></article></main>
    <aside id="tocPane"></aside>
  </div>
  <script>
    const WIKI_DATA = __OFFLINE_WIKI_DATA__;
    const PAGE_MAP = new Map(WIKI_DATA.pages.map(p => [p.slug, p]));
    let activeSlug = WIKI_DATA.default_slug || (WIKI_DATA.pages[0] && WIKI_DATA.pages[0].slug) || '';
    let activeScope = 'all';

    function esc(s) {
      return String(s == null ? '' : s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
    }
    function slugify(t) {
      return String(t || '').toLowerCase().replace(/[^\w\s-]/g,'').trim().replace(/[\s_]+/g,'-') || 'section';
    }
    function resolveSlug(raw) {
      let c = String(raw || '').trim().split('#')[0].replace(/\.md$/i, '').replace(/^\/+|\.\/+/g, '');
      if (PAGE_MAP.has(c)) return c;
      const low = c.toLowerCase();
      for (const p of WIKI_DATA.pages) {
        if (p.slug.toLowerCase() === low || p.slug.split('/').pop().toLowerCase() === low) return p.slug;
      }
      return null;
    }
    function renderInline(text) {
      let s = esc(text);
      s = s.replace(/`([^`]+)`/g, '<code>$1</code>');
      s = s.replace(/\[\[([^\]|]+)\|([^\]]+)\]\]/g, (_, target, lbl) => `<a href="#page:${encodeURIComponent(target)}" onclick="openWikiLink('${esc(target)}');return false;">${lbl}</a>`);
      s = s.replace(/\[\[([^\]]+)\]\]/g, (_, target) => `<a href="#page:${encodeURIComponent(target)}" onclick="openWikiLink('${esc(target)}');return false;">${target.replace(/-/g,' ')}</a>`);
      s = s.replace(/\[([^\]]+)\]\(([^)]+)\)/g, (_, lbl, href) => {
        if (/^https?:\/\//i.test(href)) return `<a href="${href}" target="_blank" rel="noopener noreferrer">${lbl}</a>`;
        return `<a href="#page:${encodeURIComponent(href)}" onclick="openWikiLink('${esc(href)}');return false;">${lbl}</a>`;
      });
      s = s.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
      s = s.replace(/\*([^*]+)\*/g, '<em>$1</em>');
      return s;
    }
    function renderMarkdown(md) {
      const lines = String(md || '').split(/\r?\n/);
      let html = [], inCode = false, codeBuf = [], inUl = false, inOl = false, inTable = false, tableRows = [];
      const seenIds = {};
      const flushLists = () => { if (inUl) { html.push('</ul>'); inUl = false; } if (inOl) { html.push('</ol>'); inOl = false; } };
      const flushTable = () => {
        if (!inTable) return;
        const rows = tableRows.filter(r => !/^\|?\s*[-:| ]+\|?$/.test(r));
        if (rows.length) {
          let t = '<table><thead><tr>' + rows[0].replace(/^\||\|$/g,'').split('|').map(c => `<th>${renderInline(c.trim())}</th>`).join('') + '</tr></thead><tbody>';
          for (let i = 1; i < rows.length; i++) {
            t += '<tr>' + rows[i].replace(/^\||\|$/g,'').split('|').map(c => `<td>${renderInline(c.trim())}</td>`).join('') + '</tr>';
          }
          t += '</tbody></table>';
          html.push(t);
        }
        tableRows = []; inTable = false;
      };
      for (const line of lines) {
        if (line.trim().startsWith('```')) {
          flushLists(); flushTable();
          if (!inCode) { inCode = true; codeBuf = []; }
          else { html.push(`<pre><code>${esc(codeBuf.join('\n'))}</code></pre>`); inCode = false; }
          continue;
        }
        if (inCode) { codeBuf.push(line); continue; }
        const tr = line.trim();
        if (tr.startsWith('|') && tr.endsWith('|')) { flushLists(); inTable = true; tableRows.push(tr); continue; }
        flushTable();
        if (!tr) { flushLists(); continue; }
        if (/^---+$/.test(tr)) { flushLists(); html.push('<hr>'); continue; }
        const hm = tr.match(/^(#{1,4})\s+(.+?)\s*#*$/);
        if (hm) {
          flushLists();
          const lvl = hm[1].length;
          const base = slugify(hm[2]);
          seenIds[base] = (seenIds[base] || 0) + 1;
          const id = seenIds[base] === 1 ? base : `${base}-${seenIds[base] - 1}`;
          html.push(`<h${lvl} id="${id}">${renderInline(hm[2])}</h${lvl}>`);
          continue;
        }
        if (tr.startsWith('> ')) { flushLists(); html.push(`<blockquote>${renderInline(tr.slice(2))}</blockquote>`); continue; }
        if (/^[-*+]\s+/.test(tr)) {
          if (inOl) { html.push('</ol>'); inOl = false; }
          if (!inUl) { html.push('<ul>'); inUl = true; }
          html.push(`<li>${renderInline(tr.replace(/^[-*+]\s+/,''))}</li>`);
          continue;
        }
        if (/^\d+\.\s+/.test(tr)) {
          if (inUl) { html.push('</ul>'); inUl = false; }
          if (!inOl) { html.push('<ol>'); inOl = true; }
          html.push(`<li>${renderInline(tr.replace(/^\d+\.\s+/,''))}</li>`);
          continue;
        }
        flushLists();
        html.push(`<p>${renderInline(tr)}</p>`);
      }
      flushLists(); flushTable();
      return html.join('\n');
    }
    function renderSidebar() {
      const sb = document.getElementById('sidebarPane');
      sb.innerHTML = WIKI_DATA.sections.map(sec => {
        const items = sec.pages.filter(p => activeScope === 'all' || p.scope === activeScope);
        if (!items.length) return '';
        return `<div class="sec-title">${esc(sec.name)} (${items.length})</div>` + items.map(p =>
          `<button class="nav-item ${p.slug === activeSlug ? 'active' : ''}" onclick="openPage('${esc(p.slug)}')">${esc(p.title)}</button>`
        ).join('');
      }).join('');
    }
    function openWikiLink(rawTarget) {
      const parts = String(rawTarget || '').split('#');
      const slug = resolveSlug(parts[0]);
      if (slug) openPage(slug, parts[1] || '');
    }
    function openPage(slug, anchorId = '') {
      const p = PAGE_MAP.get(slug);
      if (!p) return;
      activeSlug = slug;
      document.getElementById('searchInput').value = '';
      renderSidebar();
      const idx = WIKI_DATA.pages.findIndex(x => x.slug === slug);
      const prev = idx > 0 ? WIKI_DATA.pages[idx - 1] : null;
      const next = idx >= 0 && idx < WIKI_DATA.pages.length - 1 ? WIKI_DATA.pages[idx + 1] : null;
      document.getElementById('articleRoot').innerHTML = `
        <div class="meta-bar">
          <span>📂 ${esc(p.section)}</span>
          <span>📄 ${esc(p.source_path)}</span>
          <span>⏱ ${p.reading_time_min} min read (${p.word_count} words)</span>
        </div>
        ${renderMarkdown(p.markdown)}
        <div class="footer-nav">
          <div>${prev ? `<button class="btn" onclick="openPage('${esc(prev.slug)}')">← ${esc(prev.title)}</button>` : ''}</div>
          <div>${next ? `<button class="btn" onclick="openPage('${esc(next.slug)}')">${esc(next.title)} →</button>` : ''}</div>
        </div>
      `;
      const toc = document.getElementById('tocPane');
      toc.innerHTML = `<div class="sec-title">On This Page</div>` + (p.headings || []).filter(h => h.level >= 2 && h.level <= 3).map(h =>
        `<a class="toc-link" style="padding-left:${(h.level - 2) * 12 + 4}px" href="#${esc(h.id)}">${esc(h.title)}</a>`
      ).join('');
      const main = document.getElementById('mainPane');
      if (anchorId) {
        setTimeout(() => { const el = document.getElementById(anchorId); if (el) el.scrollIntoView({ behavior: 'smooth' }); }, 30);
      } else { main.scrollTop = 0; }
    }
    function highlightTerms(text, terms) {
      let out = esc(text);
      for (const t of terms) {
        if (t.length < 2) continue;
        const re = new RegExp(`(${t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})`, 'gi');
        out = out.replace(re, '<mark>$1</mark>');
      }
      return out;
    }
    function runSearch(q) {
      const query = String(q || '').trim();
      if (!query) { openPage(activeSlug); return; }
      const qLow = query.toLowerCase();
      const terms = qLow.split(/[\s,./:_-]+/).filter(t => t.length >= 2);
      const useTerms = terms.length ? terms : [qLow];
      const hits = [];
      for (const p of WIKI_DATA.pages) {
        if (activeScope !== 'all' && p.scope !== activeScope) continue;
        const tl = p.title.toLowerCase(), pl = p.plain_text.toLowerCase();
        let score = 0, matched = 0;
        if (tl === qLow) score += 120;
        else if (tl.includes(qLow)) score += 65;
        if (pl.includes(qLow)) score += 40;
        for (const t of useTerms) {
          const idx = pl.indexOf(t);
          if (idx >= 0 || tl.includes(t)) matched++;
          if (tl.includes(t)) score += 25;
          if (idx >= 0) score += 10;
        }
        const mHeads = (p.headings || []).filter(h => useTerms.some(t => h.title.toLowerCase().includes(t))).slice(0, 3);
        score += mHeads.length * 14;
        if (matched === 0 && score === 0) continue;
        if (useTerms.length > 1 && matched === useTerms.length) score += 45;
        let pos = pl.indexOf(qLow);
        if (pos < 0) pos = pl.indexOf(useTerms[0]);
        const start = Math.max(0, pos - 70), end = Math.min(p.plain_text.length, pos + 150);
        const snip = (start > 0 ? '…' : '') + p.plain_text.slice(start, end) + (end < p.plain_text.length ? '…' : '');
        hits.push({ p, score, snip, mHeads });
      }
      hits.sort((a, b) => b.score - a.score);
      document.getElementById('articleRoot').innerHTML = `
        <h1>🔍 Offline Search Results (${hits.length}) for "${esc(query)}"</h1>
        ${hits.length === 0 ? '<p style="color:var(--muted);">No matching pages found.</p>' : hits.slice(0, 30).map(h => `
          <div class="search-card" onclick="openPage('${esc(h.p.slug)}')">
            <div style="display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;">
              <strong style="color:var(--heading);font-size:14px;">${highlightTerms(h.p.title, useTerms)}</strong>
              <span class="badge">${esc(h.p.section)}</span>
            </div>
            <div style="font-size:12.5px;color:var(--muted);margin-top:5px;">${highlightTerms(h.snip, useTerms)}</div>
            ${h.mHeads.length ? `<div style="margin-top:6px;display:flex;gap:5px;flex-wrap:wrap;">${h.mHeads.map(hd => `<button class="btn" style="font-size:10.5px;padding:2px 7px;" onclick="event.stopPropagation();openPage('${esc(h.p.slug)}','${esc(hd.id)}')">§ ${esc(hd.title)}</button>`).join('')}</div>` : ''}
          </div>
        `).join('')}
      `;
      document.getElementById('tocPane').innerHTML = '';
    }
    function setScope(sc) {
      activeScope = sc;
      document.querySelectorAll('header button[data-scope]').forEach(b => b.classList.toggle('active', b.getAttribute('data-scope') === sc));
      renderSidebar();
      const q = document.getElementById('searchInput').value.trim();
      if (q) runSearch(q);
    }
    document.getElementById('searchInput').addEventListener('input', e => runSearch(e.target.value));
    document.addEventListener('keydown', e => {
      if ((e.ctrlKey && e.key.toLowerCase() === 'k') || (e.key === '/' && document.activeElement.tagName !== 'INPUT')) {
        e.preventDefault(); document.getElementById('searchInput').focus();
      }
    });
    document.getElementById('pageCountBadge').textContent = `${WIKI_DATA.pages.length} Pages • Offline Ready`;
    renderSidebar();
    openPage(activeSlug);
  </script>
</body>
</html>
"""


offline_wiki = OfflineWikiEngine()


def main() -> int:
    parser = argparse.ArgumentParser(description="Offline Wiki Search & Standalone HTML Exporter for AFCC.")
    parser.add_argument("--export", action="store_true", help="Export standalone offline HTML Wiki to C:\\ LocalAppData.")
    parser.add_argument("--output", type=str, default="", help="Optional custom output HTML path.")
    parser.add_argument("--search", type=str, default="", help="Run an offline full-text search query from CLI.")
    args = parser.parse_args()

    if args.search:
        res = offline_wiki.search(args.search)
        print(f"Found {res['total_matches']} matches for '{args.search}':")
        for r in res["results"][:10]:
            print(f"  [{r['score']:>5}] {r['title']} ({r['slug']}) — {r['snippet'][:110]}")
        return 0

    out_path = Path(args.output) if args.output else None
    exp = offline_wiki.export_standalone_html(output_path=out_path)
    print(f"Exported Offline Wiki ({exp['total_pages']} pages, {exp['size_kb']} KB) -> {exp['path']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
