/**
 * Offline Wiki & Docs Reader + Full-Text Search Client for AFCC (`wiki`).
 * 100% local, zero external CDN dependencies, zero LLM tokens ($0.00).
 */

(function () {
  const WikiState = {
    index: null,
    scope: 'all',
    activeSlug: 'Home',
    history: [],
    searchTimer: null,
    lastQuery: '',
  };

  function _esc(s) {
    if (typeof escapeHtml === 'function') return escapeHtml(String(s == null ? '' : s));
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function _setStatus(msg, color = '#7dd3fc') {
    const el = document.getElementById('wikiStatusLine');
    if (el) {
      el.textContent = msg;
      el.style.color = color;
    }
  }

  function _slugifyHeading(t) {
    return String(t || '')
      .replace(/`[^`]*`/g, m => m.replace(/`/g, ''))
      .replace(/\[([^\]]+)\]\([^)]+\)/g, '$1')
      .toLowerCase()
      .replace(/[^\w\s-]/g, '')
      .trim()
      .replace(/[\s_]+/g, '-') || 'section';
  }

  function _renderInlineMd(text) {
    let s = _esc(text);
    s = s.replace(/`([^`]+)`/g, '<code style="background:rgba(15,23,42,0.9);color:#7dd3fc;padding:1px 5px;border-radius:4px;font-family:monospace;font-size:0.9em;">$1</code>');
    s = s.replace(/\[\[([^\]|]+)\|([^\]]+)\]\]/g, (_, target, lbl) =>
      `<a href="#wiki:${encodeURIComponent(target)}" onclick="window.OfflineWikiUI.openLink('${_esc(target)}');return false;" style="color:#38bdf8;text-decoration:none;border-bottom:1px dotted rgba(56,189,248,0.5);">${lbl}</a>`
    );
    s = s.replace(/\[\[([^\]]+)\]\]/g, (_, target) =>
      `<a href="#wiki:${encodeURIComponent(target)}" onclick="window.OfflineWikiUI.openLink('${_esc(target)}');return false;" style="color:#38bdf8;text-decoration:none;border-bottom:1px dotted rgba(56,189,248,0.5);">${target.replace(/-/g, ' ')}</a>`
    );
    s = s.replace(/\[([^\]]+)\]\(([^)]+)\)/g, (_, lbl, href) => {
      if (/^https?:\/\//i.test(href)) {
        return `<a href="${href}" target="_blank" rel="noopener noreferrer" style="color:#38bdf8;">${lbl}</a>`;
      }
      return `<a href="#wiki:${encodeURIComponent(href)}" onclick="window.OfflineWikiUI.openLink('${_esc(href)}');return false;" style="color:#38bdf8;">${lbl}</a>`;
    });
    s = s.replace(/\*\*([^*]+)\*\*/g, '<strong style="color:#f8fafc;">$1</strong>');
    s = s.replace(/\*([^*]+)\*/g, '<em>$1</em>');
    return s;
  }

  function _renderMarkdown(md) {
    const lines = String(md || '').split(/\r?\n/);
    const html = [];
    let inCode = false, codeBuf = [], inUl = false, inOl = false, inTable = false, tableRows = [];
    const seenIds = {};

    const flushLists = () => {
      if (inUl) { html.push('</ul>'); inUl = false; }
      if (inOl) { html.push('</ol>'); inOl = false; }
    };
    const flushTable = () => {
      if (!inTable) return;
      const rows = tableRows.filter(r => !/^\|?\s*[-:| ]+\|?$/.test(r));
      if (rows.length) {
        const heads = rows[0].replace(/^\||\|$/g, '').split('|');
        let t = '<div style="overflow-x:auto;margin:12px 0;"><table style="width:100%;border-collapse:collapse;font-size:12px;"><thead><tr>';
        t += heads.map(c => `<th style="border:1px solid rgba(148,163,184,0.25);padding:6px 9px;background:rgba(15,23,42,0.85);color:#f8fafc;text-align:left;">${_renderInlineMd(c.trim())}</th>`).join('');
        t += '</tr></thead><tbody>';
        for (let i = 1; i < rows.length; i++) {
          const cols = rows[i].replace(/^\||\|$/g, '').split('|');
          t += '<tr>' + cols.map(c => `<td style="border:1px solid rgba(148,163,184,0.18);padding:6px 9px;color:#cbd5e1;">${_renderInlineMd(c.trim())}</td>`).join('') + '</tr>';
        }
        t += '</tbody></table></div>';
        html.push(t);
      }
      tableRows = [];
      inTable = false;
    };

    for (const line of lines) {
      const tr = line.trim();
      if (tr.startsWith('```')) {
        flushLists();
        flushTable();
        if (!inCode) {
          inCode = true;
          codeBuf = [];
        } else {
          const codeTxt = codeBuf.join('\n');
          html.push(`<pre style="background:rgba(2,6,23,0.92);border:1px solid rgba(148,163,184,0.22);border-radius:8px;padding:11px 13px;overflow-x:auto;font-size:11.5px;color:#e2e8f0;margin:10px 0;"><code>${_esc(codeTxt)}</code></pre>`);
          inCode = false;
        }
        continue;
      }
      if (inCode) {
        codeBuf.push(line);
        continue;
      }
      if (tr.startsWith('|') && tr.endsWith('|')) {
        flushLists();
        inTable = true;
        tableRows.push(tr);
        continue;
      }
      flushTable();
      if (!tr) {
        flushLists();
        continue;
      }
      if (/^---+$/.test(tr)) {
        flushLists();
        html.push('<hr style="border:none;border-top:1px solid rgba(148,163,184,0.2);margin:16px 0;">');
        continue;
      }
      const hm = tr.match(/^(#{1,4})\s+(.+?)\s*#*$/);
      if (hm) {
        flushLists();
        const lvl = hm[1].length;
        const base = _slugifyHeading(hm[2]);
        seenIds[base] = (seenIds[base] || 0) + 1;
        const hid = seenIds[base] === 1 ? base : `${base}-${seenIds[base] - 1}`;
        const sizes = { 1: '1.65em', 2: '1.28em', 3: '1.08em', 4: '0.98em' };
        const border = lvl <= 2 ? 'border-bottom:1px solid rgba(148,163,184,0.2);padding-bottom:5px;' : '';
        html.push(`<h${lvl} id="wiki-h-${_esc(hid)}" style="color:#f8fafc;font-size:${sizes[lvl]};margin:16px 0 8px 0;${border}">${_renderInlineMd(hm[2])}</h${lvl}>`);
        continue;
      }
      if (tr.startsWith('> ')) {
        flushLists();
        html.push(`<blockquote style="margin:10px 0;padding:8px 12px;border-left:3px solid #38bdf8;background:rgba(15,23,42,0.65);border-radius:0 7px 7px 0;color:#cbd5e1;">${_renderInlineMd(tr.slice(2))}</blockquote>`);
        continue;
      }
      if (/^[-*+]\s+/.test(tr)) {
        if (inOl) { html.push('</ol>'); inOl = false; }
        if (!inUl) { html.push('<ul style="margin:6px 0 10px 0;padding-left:20px;">'); inUl = true; }
        html.push(`<li style="margin-bottom:4px;">${_renderInlineMd(tr.replace(/^[-*+]\s+/, ''))}</li>`);
        continue;
      }
      if (/^\d+\.\s+/.test(tr)) {
        if (inUl) { html.push('</ul>'); inUl = false; }
        if (!inOl) { html.push('<ol style="margin:6px 0 10px 0;padding-left:20px;">'); inOl = true; }
        html.push(`<li style="margin-bottom:4px;">${_renderInlineMd(tr.replace(/^\d+\.\s+/, ''))}</li>`);
        continue;
      }
      flushLists();
      html.push(`<p style="margin:8px 0;">${_renderInlineMd(tr)}</p>`);
    }
    flushLists();
    flushTable();
    return html.join('\n');
  }

  function _highlightTerms(text, terms) {
    let out = _esc(text);
    for (const t of (terms || [])) {
      if (!t || t.length < 2) continue;
      const re = new RegExp(`(${t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})`, 'gi');
      out = out.replace(re, '<mark style="background:rgba(250,204,21,0.3);color:#fef08a;padding:0 2px;border-radius:3px;">$1</mark>');
    }
    return out;
  }

  function renderSidebar() {
    const el = document.getElementById('wikiSidebarTree');
    const idx = WikiState.index;
    if (!el || !idx || !Array.isArray(idx.sections)) return;

    document.querySelectorAll('#wikiScopeBar button[data-wiki-scope]').forEach(btn => {
      btn.classList.toggle('btn-primary', btn.getAttribute('data-wiki-scope') === WikiState.scope);
    });

    el.innerHTML = idx.sections.map(sec => {
      const items = (sec.pages || []).filter(p => WikiState.scope === 'all' || p.scope === WikiState.scope);
      if (items.length === 0) return '';
      return `
        <div style="font-size:10px;font-weight:800;text-transform:uppercase;letter-spacing:0.05em;color:var(--text-muted);margin:12px 0 5px 4px;">
          ${_esc(sec.name)} <span style="opacity:0.65;">(${items.length})</span>
        </div>
        ${items.map(p => {
          const act = p.slug === WikiState.activeSlug && !WikiState.lastQuery;
          return `
            <button type="button" onclick="window.OfflineWikiUI.openPage('${_esc(p.slug)}')"
              style="display:block;width:100%;text-align:left;border:none;border-radius:6px;padding:5px 8px;margin-bottom:2px;cursor:pointer;font-size:11.5px;background:${act ? 'rgba(56,189,248,0.18)' : 'transparent'};color:${act ? '#38bdf8' : '#cbd5e1'};font-weight:${act ? '700' : '400'};">
              ${_esc(p.title)}
            </button>
          `;
        }).join('')}
      `;
    }).join('');
  }

  async function loadOfflineWikiPanel(forceRefresh = false) {
    try {
      const res = await fetch(`/api/wiki/index${forceRefresh ? '?refresh=1' : ''}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      WikiState.index = await res.json();
      const st = WikiState.index.stats || {};
      const exp = WikiState.index.standalone_export || {};

      const badge = document.getElementById('wikiStatsBadge');
      if (badge) {
        badge.textContent = `${st.total_pages || 0} Pages (${st.wiki_pages || 0} Wiki · ${st.docs_pages || 0} Docs · ${st.guide_pages || 0} Guides) • ${(st.total_words || 0).toLocaleString()} words`;
      }
      const meta = document.getElementById('wikiSsdExportMeta');
      if (meta) {
        meta.innerHTML = exp.exists
          ? `✅ Laptop SSD Offline Bundle Ready (${_esc(exp.size_kb)} KB): <code style="color:#7dd3fc;">${_esc(exp.path)}</code> — double-click anytime, even with Wi-Fi &amp; AFCC off.`
          : `Click <strong>"💾 Sync C:\\ Offline Copy"</strong> to generate a single-file standalone HTML copy on your laptop's internal SSD.`;
      }

      renderSidebar();
      const target = WikiState.activeSlug || WikiState.index.default_slug || 'Home';
      await openWikiPage(target, '', false);
      _setStatus(`✅ Offline Wiki indexed (${st.total_pages || 0} pages ready for instant local search).`, '#34d399');
    } catch (e) {
      _setStatus(`⚠️ Failed to load Offline Wiki: ${e.message}`, '#fb7185');
    }
  }

  async function openWikiPage(slug, anchorId = '', pushHistory = true) {
    if (!slug) return;
    if (pushHistory && WikiState.activeSlug && WikiState.activeSlug !== slug) {
      WikiState.history.push(WikiState.activeSlug);
      if (WikiState.history.length > 30) WikiState.history.shift();
    }
    WikiState.activeSlug = slug;
    WikiState.lastQuery = '';
    const inp = document.getElementById('wikiSearchInput');
    if (inp && inp.value) inp.value = '';
    renderSidebar();

    try {
      const res = await fetch(`/api/wiki/page?slug=${encodeURIComponent(slug)}`);
      const data = await res.json();
      if (!res.ok || data.status !== 'ok') throw new Error(data.message || `HTTP ${res.status}`);

      WikiState.activeSlug = data.slug;
      const art = document.getElementById('wikiArticleContent');
      if (art) {
        art.innerHTML = `
          <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;font-size:11px;color:var(--text-muted);margin-bottom:12px;padding-bottom:8px;border-bottom:1px solid rgba(148,163,184,0.16);">
            <span class="badge" style="background:rgba(56,189,248,0.14);color:#38bdf8;font-size:10px;">${_esc(data.section)}</span>
            <span style="font-family:monospace;">📄 ${_esc(data.source_path)}</span>
            <span>⏱ ${data.reading_time_min} min read (${data.word_count} words)</span>
          </div>
          ${_renderMarkdown(data.markdown)}
          <div style="display:flex;justify-content:space-between;gap:10px;margin-top:26px;padding-top:12px;border-top:1px solid rgba(148,163,184,0.18);">
            <div>${data.prev_page ? `<button type="button" class="btn" style="font-size:11.5px;" onclick="window.OfflineWikiUI.openPage('${_esc(data.prev_page.slug)}')">← ${_esc(data.prev_page.title)}</button>` : ''}</div>
            <div>${data.next_page ? `<button type="button" class="btn" style="font-size:11.5px;" onclick="window.OfflineWikiUI.openPage('${_esc(data.next_page.slug)}')">${_esc(data.next_page.title)} →</button>` : ''}</div>
          </div>
        `;
      }

      const toc = document.getElementById('wikiTocContainer');
      if (toc) {
        const hs = (data.headings || []).filter(h => h.level >= 2 && h.level <= 3);
        toc.innerHTML = hs.length === 0
          ? `<div style="color:var(--text-muted);font-size:11px;">No subsections.</div>`
          : hs.map(h => `
            <a href="#wiki-h-${_esc(h.id)}" onclick="window.OfflineWikiUI.scrollToHeading('${_esc(h.id)}');return false;"
              style="display:block;color:#94a3b8;text-decoration:none;padding:3px 4px 3px ${(h.level - 2) * 10 + 4}px;border-radius:4px;margin-bottom:2px;font-size:11px;">
              ${_esc(h.title)}
            </a>
          `).join('');
      }

      const pane = document.getElementById('wikiReaderPane');
      if (anchorId) {
        setTimeout(() => scrollToHeading(anchorId), 40);
      } else if (pane) {
        pane.scrollTop = 0;
      }
    } catch (e) {
      _setStatus(`⚠️ Could not open page '${slug}': ${e.message}`, '#fb7185');
    }
  }

  function openLink(rawTarget) {
    const parts = String(rawTarget || '').split('#');
    openWikiPage(parts[0], parts[1] || '', true);
  }

  function scrollToHeading(hid) {
    const el = document.getElementById(`wiki-h-${hid}`);
    if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  function goBack() {
    const prev = WikiState.history.pop();
    if (prev) openWikiPage(prev, '', false);
  }

  function setScope(sc) {
    WikiState.scope = sc || 'all';
    renderSidebar();
    const q = String(document.getElementById('wikiSearchInput')?.value || '').trim();
    if (q) executeSearch(q);
  }

  function onSearchInput(val) {
    if (WikiState.searchTimer) clearTimeout(WikiState.searchTimer);
    const q = String(val || '').trim();
    if (!q) {
      clearSearch();
      return;
    }
    WikiState.searchTimer = setTimeout(() => executeSearch(q), 140);
  }

  function clearSearch() {
    WikiState.lastQuery = '';
    openWikiPage(WikiState.activeSlug || 'Home', '', false);
  }

  async function executeSearch(query) {
    WikiState.lastQuery = query;
    renderSidebar();
    try {
      const res = await fetch(`/api/wiki/search?q=${encodeURIComponent(query)}&scope=${encodeURIComponent(WikiState.scope)}&limit=30`);
      const data = await res.json();
      const hits = Array.isArray(data.results) ? data.results : [];
      const terms = Array.isArray(data.terms) ? data.terms : [query];
      _setStatus(`🔍 Found ${data.total_matches || 0} offline match(es) for "${query}" (scope: ${WikiState.scope}).`, '#38bdf8');

      const art = document.getElementById('wikiArticleContent');
      if (art) {
        art.innerHTML = `
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:14px;">
            <h2 style="margin:0;color:#f8fafc;font-size:1.25em;">🔍 Offline Search Results (${data.total_matches || 0}) for "${_esc(query)}"</h2>
            <button type="button" class="btn" style="font-size:11px;padding:3px 9px;" onclick="window.OfflineWikiUI.clearSearch()">✕ Back to Page</button>
          </div>
          ${hits.length === 0
            ? `<div style="padding:18px;border-radius:10px;background:rgba(15,23,42,0.65);border:1px solid rgba(148,163,184,0.2);color:var(--text-muted);">No matching pages found in scope <strong>${_esc(WikiState.scope)}</strong>. Try switching scope to <strong>All</strong>.</div>`
            : hits.map(h => `
              <div onclick="window.OfflineWikiUI.openPage('${_esc(h.slug)}')" style="cursor:pointer;padding:12px 14px;border-radius:9px;background:rgba(15,23,42,0.72);border:1px solid rgba(148,163,184,0.2);margin-bottom:9px;">
                <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
                  <strong style="font-size:13.5px;color:#f8fafc;">${_highlightTerms(h.title, terms)}</strong>
                  <div style="display:flex;gap:5px;align-items:center;">
                    <span class="badge" style="font-size:9.5px;background:rgba(56,189,248,0.14);color:#7dd3fc;">${_esc(h.section)}</span>
                    <span style="font-size:10px;color:#64748b;font-family:monospace;">Score ${h.score}</span>
                  </div>
                </div>
                <div style="font-size:12px;color:#cbd5e1;margin-top:5px;line-height:1.45;">${_highlightTerms(h.snippet, terms)}</div>
                ${(h.matched_headings && h.matched_headings.length) ? `
                  <div style="display:flex;gap:5px;flex-wrap:wrap;margin-top:7px;">
                    ${h.matched_headings.map(hd => `
                      <button type="button" class="btn" style="font-size:10px;padding:2px 7px;border-color:rgba(56,189,248,0.35);color:#7dd3fc;" onclick="event.stopPropagation();window.OfflineWikiUI.openPage('${_esc(h.slug)}','${_esc(hd.id)}')">§ ${_esc(hd.title)}</button>
                    `).join('')}
                  </div>
                ` : ''}
              </div>
            `).join('')
          }
        `;
      }
      const toc = document.getElementById('wikiTocContainer');
      if (toc) toc.innerHTML = `<div style="color:var(--text-muted);font-size:11px;">Showing ${hits.length} search hit(s).</div>`;
    } catch (e) {
      _setStatus(`⚠️ Search error: ${e.message}`, '#fb7185');
    }
  }

  async function exportOfflineSsd() {
    const btn = document.getElementById('btnWikiSyncSsd');
    if (btn) btn.disabled = true;
    _setStatus('💾 Exporting standalone searchable Offline Wiki to C:\\ SSD...', '#38bdf8');
    try {
      const res = await fetch('/api/wiki/export_offline', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
      const data = await res.json();
      if (!res.ok || data.status !== 'ok') throw new Error(data.message || `HTTP ${res.status}`);
      _setStatus(`✅ Exported ${data.total_pages} pages (${data.size_kb} KB) to ${data.path}`, '#34d399');
      await loadOfflineWikiPanel(false);
    } catch (e) {
      _setStatus(`⚠️ Export error: ${e.message}`, '#fb7185');
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  window.loadOfflineWikiPanel = loadOfflineWikiPanel;
  window.OfflineWikiUI = {
    load: loadOfflineWikiPanel,
    openPage: openWikiPage,
    openLink,
    scrollToHeading,
    goBack,
    setScope,
    onSearchInput,
    clearSearch,
    exportOfflineSsd,
  };
})();
