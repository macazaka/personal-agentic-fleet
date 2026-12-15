"""
Unit tests for Offline Wiki & Searchable Documentation Engine (`wiki`).
Verifies:
  - Full offline corpus indexing across wiki/, docs/, fleet/docs/, and root guides
  - Ranked full-text search with scope filtering, heading anchors & contextual snippets
  - Page lookup, slug resolution, TOC headings & Prev/Next navigation
  - Zero-CDN standalone single-file Offline HTML bundle export
  - Built-in OfflineWikiAgent discovery & Dashboard UI contracts
"""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_offline_wiki_index_search_and_page_resolution():
    from fleet.core.offline_wiki import OfflineWikiEngine

    engine = OfflineWikiEngine(project_root=REPO_ROOT)
    idx = engine.get_index_payload(force=True)
    assert idx["status"] == "ok"
    assert idx["offline_ready"] is True
    assert idx["stats"]["wiki_pages"] >= 15
    assert idx["stats"]["docs_pages"] >= 10
    assert idx["stats"]["guide_pages"] >= 3
    assert idx["default_slug"] == "Home"

    # Case-insensitive & .md slug resolution + TOC + Prev/Next
    page = engine.get_page("architecture.md")
    assert page["status"] == "ok"
    assert page["slug"] == "Architecture"
    assert len(page["headings"]) >= 2
    assert page["word_count"] > 100
    assert page["next_page"] is not None

    # Full-text search across all scopes
    res_all = engine.search("DPAPI security vault", scope="all", limit=15)
    assert res_all["status"] == "ok"
    assert res_all["total_matches"] >= 1
    assert any("security" in r["slug"].lower() for r in res_all["results"])
    assert res_all["results"][0]["snippet"]

    # Scope filtering isolates wiki vs docs
    res_docs = engine.search("Architecture", scope="docs", limit=15)
    assert res_docs["total_matches"] >= 1
    assert all(r["scope"] == "docs" for r in res_docs["results"])

    res_wiki = engine.search("Architecture", scope="wiki", limit=15)
    assert res_wiki["total_matches"] >= 1
    assert all(r["scope"] == "wiki" for r in res_wiki["results"])


def test_standalone_offline_html_export_is_self_contained(tmp_path):
    from fleet.core.offline_wiki import OfflineWikiEngine

    engine = OfflineWikiEngine(project_root=REPO_ROOT)
    out_file = tmp_path / "AFCC_Offline_Wiki.html"
    exp = engine.export_standalone_html(output_path=out_file)
    assert exp["status"] == "ok"
    assert out_file.is_file()
    assert exp["total_pages"] >= 30
    assert exp["size_kb"] > 100.0

    html = out_file.read_text(encoding="utf-8")
    assert "AFCC Offline Wiki" in html
    assert "WIKI_DATA" in html
    assert "runSearch" in html
    # Strict offline guarantee: zero external CDN scripts or stylesheets
    assert '<script src="http' not in html.lower()
    assert '<link rel="stylesheet" href="http' not in html.lower()


def test_offline_wiki_agent_discovery_and_ui_contracts():
    from fleet.core.registry import AgentRegistry

    registry = AgentRegistry()
    agents = registry.discover_and_load()
    assert "wiki" in agents
    assert agents["wiki"].name == "Offline Wiki & Docs"

    panel_html = (REPO_ROOT / "fleet" / "agents" / "wiki" / "ui" / "panel.html").read_text(encoding="utf-8")
    wiki_js = (REPO_ROOT / "fleet" / "web" / "static" / "js" / "wiki.js").read_text(encoding="utf-8")
    dash_html = (REPO_ROOT / "fleet" / "web" / "templates" / "dashboard.html").read_text(encoding="utf-8")
    nav_js = (REPO_ROOT / "fleet" / "web" / "static" / "js" / "fleet_navigator.js").read_text(encoding="utf-8")

    for elem_id in (
        "panel-wiki",
        "wikiSearchInput",
        "wikiScopeBar",
        "wikiSidebarTree",
        "wikiArticleContent",
        "wikiTocContainer",
        "btnWikiSyncSsd",
    ):
        assert elem_id in panel_html
    for fn in ("loadOfflineWikiPanel", "openWikiPage", "executeSearch", "exportOfflineSsd"):
        assert fn in wiki_js
    assert "/static/js/wiki.js" in dash_html
    assert "agent.id === 'wiki'" in nav_js
