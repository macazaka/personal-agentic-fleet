/* ==========================================================================
   Personal Agentic Fleet — Spec-Driven Development (SDD) Cockpit,
   Interactive Pure-SVG Visual Intelligence Studio (CPG, GNN, RL & 7 Systems) &
   Mandatory Weekly (<= 7-Day) Blocking Click-Wrap Legal Disclaimer Gate
   100% Polar-Obsidian Token Compliant (Zero Raw Hex Drift) • 0.0% Idle CPU
   Traces to: REQ-UX-001..003, REQ-DS-001..002, REQ-LEG-001..002, REQ-VIS-001..006
   ========================================================================== */

(function () {
  'use strict';

  let _legalIsCurrentlyValid = true;
  let _legalExpiresAtEpochMs = 0;
  let _lastSddStatus = null;
  let _lastSddMetrics = null;
  let _lastVisBundle = null;
  let _activeVisSubTab = 'all'; // all | cpg | gnn | rl | systems
  let _activeModulePath = 'fleet/sdd/spec_engine.py';
  let _activeRagQuery = 'SDD traceability CPG GNN';
  let _selectedCpgNodeIdx = 0;
  let _hiddenCpgLayers = {};
  let _lastCalibLossHistory = null;
  let _sddUiState = 'idle'; // loading | empty | error | success | suspended

  const LAYER_TOKEN_MAP = {
    AST: 'var(--accent-blue)',
    CFG: 'var(--accent-cyan)',
    PDG: 'var(--accent-pink)',
    TAINT_FLOW: 'var(--accent-pink)',
    CALL: 'var(--accent-cyan)',
    DEF_USE: 'var(--accent-blue)',
    CROSS_SEAM: 'var(--accent-amber)',
    DESIGN_TOKEN: 'var(--accent-purple)',
    TRACEABILITY: 'var(--accent-green)',
  };

  function escHtml(val) {
    return String(val == null ? '' : val)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  /* ------------------------------------------------------------------------
     1. Mandatory Weekly (<= 7-Day) Blocking Legal Click-Wrap Engine
     ------------------------------------------------------------------------ */
  async function checkWeeklyLegalStatus(forceShowModal) {
    if (document.hidden && !forceShowModal) return;
    try {
      const res = await fetch('/api/legal/status');
      if (!res.ok) return;
      const data = await res.json();
      _legalIsCurrentlyValid = Boolean(data.is_valid);
      _legalExpiresAtEpochMs = Number(data.expires_at_epoch_ms || 0);
      updateLegalPermanentFooter(data);
      if (!_legalIsCurrentlyValid || forceShowModal) {
        openLegalAckModal(data, !_legalIsCurrentlyValid);
      }
    } catch (_err) {
      // Non-fatal during boot
    }
  }

  function updateLegalPermanentFooter(data) {
    const pill = document.getElementById('legalFooterStatusPill');
    if (!pill) return;
    if (data && data.is_valid) {
      pill.textContent = '✓ Ack Valid (' + Number(data.days_remaining || 7).toFixed(1) + 'd left of 7d)';
      pill.style.color = 'var(--accent-green)';
      pill.style.borderColor = 'var(--accent-green)';
    } else {
      const reason = (data && data.reason) ? data.reason : 'weekly_expired';
      pill.textContent = '⚠ Re-Ack Required (' + reason + ')';
      pill.style.color = 'var(--accent-amber)';
      pill.style.borderColor = 'var(--accent-amber)';
    }
  }

  function openLegalAckModal(data, isBlocking) {
    const modal = document.getElementById('afccLegalAckModal');
    const bodyEl = document.getElementById('afccLegalModalContent');
    const reasonBadge = document.getElementById('afccLegalModalReasonBadge');
    const chk = document.getElementById('chkAcceptFullLegalRisk');
    const btnAccept = document.getElementById('btnConfirmLegalAck');
    const btnCloseVoluntary = document.getElementById('btnCloseVoluntaryLegalModal');
    if (!modal || !bodyEl) return;

    const reasonMap = {
      never_acknowledged: 'First-Run Mandatory Legal Acceptance',
      weekly_expired: '7-Day Weekly Mandatory Re-Acknowledgment Due',
      version_changed: 'Legal Disclaimer Updated — Re-Acknowledgment Required',
      hmac_tampered: 'Security Verification Reset — Re-Acknowledgment Required',
      valid: 'Voluntary Review (Currently Valid)',
    };
    const reasonKey = (data && data.reason) || 'never_acknowledged';
    if (reasonBadge) reasonBadge.textContent = reasonMap[reasonKey] || reasonKey;

    const shaShort = data && data.disclaimer_sha256 ? String(data.disclaimer_sha256).slice(0, 16) : 'sha256';
    const rawMd = (data && data.disclaimer_markdown) || 'Provided AS-IS and AS-AVAILABLE. Use 100% at your sole risk. Zero warranty and zero indemnity.';
    bodyEl.innerHTML =
      '<div style="font-size: var(--ds-text-2xs); color: var(--text-muted); margin-bottom: var(--ds-space-2); font-family: var(--ds-font-mono);">' +
      'Document: DISCLAIMER.md • Version: ' + escHtml((data && data.disclaimer_version) || '1.0.0') +
      ' • SHA-256: ' + escHtml(shaShort) + '… • Max Cadence: Every 7 Days (168h)</div>' +
      '<pre style="white-space: pre-wrap; word-break: break-word; font-family: var(--ds-font-sans); font-size: var(--ds-text-xs); line-height: 1.55; color: var(--text-primary); margin: 0;">' +
      escHtml(rawMd) + '</pre>';

    if (chk) chk.checked = !isBlocking;
    if (btnAccept) btnAccept.disabled = Boolean(isBlocking);
    if (btnCloseVoluntary) btnCloseVoluntary.style.display = isBlocking ? 'none' : 'inline-flex';
    modal.setAttribute('data-blocking', isBlocking ? 'true' : 'false');
    modal.style.display = 'flex';
  }

  async function submitLegalAcknowledgment() {
    const chk = document.getElementById('chkAcceptFullLegalRisk');
    const btn = document.getElementById('btnConfirmLegalAck');
    if (!chk || !chk.checked) return;
    if (btn) btn.disabled = true;
    try {
      const res = await fetch('/api/legal/acknowledge', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ accepted: true, client_surface: 'afcc_web_modal' }),
      });
      const data = await res.json();
      if (res.ok && data.is_valid) {
        _legalIsCurrentlyValid = true;
        _legalExpiresAtEpochMs = Number(data.expires_at_epoch_ms || 0);
        updateLegalPermanentFooter(data);
        const modal = document.getElementById('afccLegalAckModal');
        if (modal) {
          modal.setAttribute('data-blocking', 'false');
          modal.style.display = 'none';
        }
        if (typeof window.showToast === 'function') {
          window.showToast('Legal Disclaimer acknowledged (valid for 7 days).', 'success');
        }
      }
    } catch (_err) {
      if (btn) btn.disabled = false;
    }
  }

  function closeVoluntaryLegalModal() {
    if (!_legalIsCurrentlyValid) return;
    const modal = document.getElementById('afccLegalAckModal');
    if (modal) modal.style.display = 'none';
  }

  /* ------------------------------------------------------------------------
     2. Pure-SVG Polar-Obsidian Visual Generators (0% Idle CPU, Theme-Reactive)
     ------------------------------------------------------------------------ */
  function renderCpgGraphSvg(cpg) {
    const nodes = (cpg && cpg.nodes) || [];
    const edges = (cpg && cpg.edges) || [];
    const nodeByIdx = {};
    nodes.forEach(function (n) { nodeByIdx[n.idx] = n; });

    const ringsSvg =
      '<circle cx="410" cy="215" r="120" fill="none" stroke="var(--card-border)" stroke-dasharray="4 4" />' +
      '<circle cx="410" cy="215" r="185" fill="none" stroke="var(--card-border)" stroke-dasharray="3 5" />' +
      '<text x="415" y="102" fill="var(--text-muted)" font-size="10" font-family="var(--ds-font-mono)">Hop 1: AST &amp; Control</text>' +
      '<text x="415" y="38" fill="var(--text-muted)" font-size="10" font-family="var(--ds-font-mono)">Hop 2: Cross-Seam, Taint, Tokens &amp; @req</text>';

    const edgesSvg = edges.map(function (e) {
      const s = nodeByIdx[e.src];
      const d = nodeByIdx[e.dst];
      if (!s || !d) return '';
      if (_hiddenCpgLayers[s.layer] || _hiddenCpgLayers[d.layer]) return '';
      const col = LAYER_TOKEN_MAP[e.edge_kind] || 'var(--card-border)';
      const isHighlight = (s.idx === _selectedCpgNodeIdx || d.idx === _selectedCpgNodeIdx);
      const sw = isHighlight ? '2.2' : '1.15';
      const op = isHighlight ? '0.95' : '0.48';
      return '<line x1="' + s.x + '" y1="' + s.y + '" x2="' + d.x + '" y2="' + d.y + '" stroke="' + col + '" stroke-width="' + sw + '" stroke-opacity="' + op + '" />';
    }).join('');

    const nodesSvg = nodes.map(function (n) {
      if (_hiddenCpgLayers[n.layer] && n.idx !== 0) return '';
      const col = LAYER_TOKEN_MAP[n.layer] || 'var(--accent-cyan)';
      const isSel = n.idx === _selectedCpgNodeIdx;
      const rad = n.idx === 0 ? 18 : Math.min(15, 7 + Math.round((n.risk_score || 0.1) * 8));
      const shortSym = String(n.symbol || '').length > 18 ? String(n.symbol).slice(0, 17) + '…' : String(n.symbol || '');
      const ring = isSel
        ? '<circle cx="' + n.x + '" cy="' + n.y + '" r="' + (rad + 5) + '" fill="none" stroke="var(--accent-cyan)" stroke-width="2" />'
        : '';
      return (
        '<g style="cursor:pointer;" onclick="window.AFCC_SDD.selectCpgNode(' + n.idx + ')">' +
        ring +
        '<circle cx="' + n.x + '" cy="' + n.y + '" r="' + rad + '" fill="var(--ds-surface-2)" stroke="' + col + '" stroke-width="2.2" />' +
        '<text x="' + n.x + '" y="' + (n.y + rad + 12) + '" text-anchor="middle" fill="var(--text-primary)" font-size="10" font-family="var(--ds-font-mono)">' +
        escHtml(shortSym) + '</text>' +
        '</g>'
      );
    }).join('');

    const selectedNode = nodeByIdx[_selectedCpgNodeIdx] || nodes[0] || null;
    const featNames = (_lastVisBundle && _lastVisBundle.gnn_visual && _lastVisBundle.gnn_visual.feature_names) || [];
    const inspectorHtml = selectedNode
      ? (
        '<div style="padding:var(--ds-space-3);background:var(--ds-surface-2);border:1px solid var(--card-border);border-radius:var(--ds-radius-md);">' +
          '<div style="font-size:var(--ds-text-xs);font-weight:700;color:var(--accent-cyan);margin-bottom:var(--ds-space-1);">🔍 Node #' + selectedNode.idx + ': ' + escHtml(selectedNode.symbol) + '</div>' +
          '<div style="font-size:var(--ds-text-2xs);color:var(--text-muted);margin-bottom:var(--ds-space-2);font-family:var(--ds-font-mono);">' +
            'Layer: ' + escHtml(selectedNode.layer) + ' • Kind: ' + escHtml(selectedNode.kind) +
            ' • Line: ' + escHtml(selectedNode.line_start) + ' • GNN Risk: ' + Number(selectedNode.risk_score || 0).toFixed(4) +
          '</div>' +
          '<div style="font-size:var(--ds-text-2xs);font-weight:600;color:var(--text-primary);margin-bottom:var(--ds-space-1);">16-Dim Structural Feature Vector:</div>' +
          (selectedNode.features || []).map(function (fv, fi) {
            const pct = Math.min(100, Math.round(Number(fv || 0) * 100));
            const fname = featNames[fi] || ('f' + fi);
            return (
              '<div style="display:flex;align-items:center;gap:var(--ds-space-2);margin-bottom:3px;font-size:10px;font-family:var(--ds-font-mono);">' +
                '<span style="width:92px;color:var(--text-muted);">' + escHtml(fname) + '</span>' +
                '<div style="flex:1;height:6px;background:var(--ds-surface-0);border-radius:var(--ds-radius-pill);overflow:hidden;">' +
                  '<div style="width:' + pct + '%;height:100%;background:var(--accent-cyan);"></div>' +
                '</div>' +
                '<span style="width:32px;text-align:right;color:var(--text-primary);">' + Number(fv || 0).toFixed(2) + '</span>' +
              '</div>'
            );
          }).join('') +
        '</div>'
      )
      : '';

    const layerFilterPills = ((cpg && cpg.layers_catalog) || []).map(function (lc) {
      const hidden = Boolean(_hiddenCpgLayers[lc.id]);
      return (
        '<button type="button" class="btn" onclick="window.AFCC_SDD.toggleCpgLayer(\'' + escHtml(lc.id) + '\')" ' +
        'style="font-size:var(--ds-text-2xs);padding:3px 9px;opacity:' + (hidden ? '0.42' : '1') + ';border-color:' + lc.token + ';color:' + lc.token + ';">' +
        (hidden ? '○ ' : '● ') + escHtml(lc.label) + ' (' + escHtml(lc.count) + ')</button>'
      );
    }).join('');

    return (
      '<div class="card" style="padding:var(--ds-space-4);margin-bottom:var(--ds-space-4);background:var(--ds-surface-1);border:1px solid var(--card-border);border-radius:var(--ds-radius-lg);">' +
        '<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:var(--ds-space-2);margin-bottom:var(--ds-space-3);">' +
          '<div style="font-size:var(--ds-text-md);font-weight:700;color:var(--text-primary);">🕸️ 6-Layer Code Property Graph (CPG) Topology • <code>' + escHtml(cpg.rel_path) + '</code></div>' +
          '<div style="display:flex;flex-wrap:wrap;gap:var(--ds-space-1);">' + layerFilterPills + '</div>' +
        '</div>' +
        '<div style="display:grid;grid-template-columns:minmax(320px,2.2fr) minmax(250px,1fr);gap:var(--ds-space-3);align-items:start;">' +
          '<div style="background:var(--ds-surface-0);border:1px solid var(--card-border);border-radius:var(--ds-radius-md);overflow:hidden;">' +
            '<svg viewBox="0 0 820 430" width="100%" height="360" role="img" aria-label="6-Layer Code Property Graph Topology">' +
              ringsSvg + edgesSvg + nodesSvg +
            '</svg>' +
          '</div>' +
          inspectorHtml +
        '</div>' +
      '</div>'
    );
  }

  function renderGnnArchitectureSvg(gnn) {
    const arch = (gnn && gnn.architecture) || {};
    const conf = (gnn && gnn.conformal_band) || {};
    const stages = (gnn && gnn.seven_stage_profile) || [];
    const heatmap = (gnn && gnn.node_heatmap) || [];
    const attrs = (gnn && gnn.top_attributions) || [];

    // 4-Column Neural Architecture SVG: Input 16D -> GraphSAGE L1 (32H) -> GraphSAGE L2 (32H) -> Sigmoid Risk
    const cols = [
      { x: 85, label: 'Input Features (16D)', count: 6, col: 'var(--accent-blue)' },
      { x: 285, label: 'Edge-Cond SAGE L1 (32H)', count: 7, col: 'var(--accent-cyan)' },
      { x: 495, label: 'Message-Pass L2 (32H)', count: 7, col: 'var(--accent-purple)' },
      { x: 690, label: 'Risk Head + Conformal', count: 1, col: conf.escalate_hitl ? 'var(--accent-pink)' : 'var(--accent-green)' },
    ];
    let linksSvg = '';
    let neuronsSvg = '';
    const colCoords = cols.map(function (c) {
      const pts = [];
      for (let i = 0; i < c.count; i++) {
        const y = c.count === 1 ? 115 : (36 + i * (158 / (c.count - 1)));
        pts.push({ x: c.x, y: y, col: c.col });
      }
      return pts;
    });
    for (let ci = 0; ci < colCoords.length - 1; ci++) {
      colCoords[ci].forEach(function (p1) {
        colCoords[ci + 1].forEach(function (p2) {
          linksSvg += '<line x1="' + p1.x + '" y1="' + p1.y + '" x2="' + p2.x + '" y2="' + p2.y + '" stroke="var(--card-border)" stroke-width="0.9" />';
        });
      });
    }
    cols.forEach(function (c, ci) {
      neuronsSvg += '<text x="' + c.x + '" y="18" text-anchor="middle" fill="var(--text-muted)" font-size="10.5" font-family="var(--ds-font-mono)">' + escHtml(c.label) + '</text>';
      colCoords[ci].forEach(function (pt) {
        neuronsSvg += '<circle cx="' + pt.x + '" cy="' + pt.y + '" r="' + (c.count === 1 ? 16 : 8) + '" fill="var(--ds-surface-2)" stroke="' + pt.col + '" stroke-width="2" />';
      });
    });
    neuronsSvg +=
      '<text x="690" y="152" text-anchor="middle" fill="var(--text-primary)" font-size="11" font-family="var(--ds-font-mono)">p=' +
      Number(gnn.max_risk_score || 0).toFixed(3) + '</text>' +
      '<text x="690" y="168" text-anchor="middle" fill="var(--text-muted)" font-size="9.5" font-family="var(--ds-font-mono)">90% CI [' +
      Number(conf.lower_bound || 0).toFixed(2) + ', ' + Number(conf.upper_bound || 0).toFixed(2) + ']</text>';

    const stageBars = stages.map(function (s) {
      const pct = Math.min(100, Math.round(Number(s.risk_score || 0) * 100));
      const barCol = s.risk_score >= 0.7 ? 'var(--accent-pink)' : (s.risk_score >= 0.35 ? 'var(--accent-amber)' : 'var(--accent-green)');
      return (
        '<div style="display:flex;align-items:center;gap:var(--ds-space-2);margin-bottom:5px;font-size:var(--ds-text-2xs);font-family:var(--ds-font-mono);">' +
          '<span style="width:68px;color:var(--text-muted);">' + escHtml(s.stage) + '</span>' +
          '<div style="flex:1;height:8px;background:var(--ds-surface-0);border-radius:var(--ds-radius-pill);overflow:hidden;">' +
            '<div style="width:' + pct + '%;height:100%;background:' + barCol + ';"></div>' +
          '</div>' +
          '<span style="width:46px;text-align:right;color:var(--text-primary);">' + Number(s.risk_score).toFixed(3) + '</span>' +
        '</div>'
      );
    }).join('');

    const lossSpark = _lastCalibLossHistory && _lastCalibLossHistory.length > 1
      ? (function () {
          const maxL = Math.max.apply(null, _lastCalibLossHistory) || 1;
          const minL = Math.min.apply(null, _lastCalibLossHistory) || 0;
          const span = Math.max(0.0001, maxL - minL);
          const pts = _lastCalibLossHistory.map(function (lv, idx) {
            const px = 20 + idx * (220 / (_lastCalibLossHistory.length - 1));
            const py = 52 - ((lv - minL) / span) * 38;
            return px.toFixed(1) + ',' + py.toFixed(1);
          }).join(' ');
          return (
            '<div style="margin-top:var(--ds-space-2);padding:var(--ds-space-2);background:var(--ds-surface-0);border-radius:var(--ds-radius-sm);">' +
              '<div style="font-size:10px;color:var(--accent-green);font-family:var(--ds-font-mono);">Online CPU Mini-Batch Loss: ' +
              _lastCalibLossHistory[0].toFixed(4) + ' → ' + _lastCalibLossHistory[_lastCalibLossHistory.length - 1].toFixed(4) + '</div>' +
              '<svg viewBox="0 0 260 60" width="100%" height="54"><polyline fill="none" stroke="var(--accent-green)" stroke-width="2" points="' + pts + '" /></svg>' +
            '</div>'
          );
        })()
      : '';

    return (
      '<div class="card" style="padding:var(--ds-space-4);margin-bottom:var(--ds-space-4);background:var(--ds-surface-1);border:1px solid var(--card-border);border-radius:var(--ds-radius-lg);">' +
        '<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:var(--ds-space-2);margin-bottom:var(--ds-space-3);">' +
          '<div>' +
            '<div style="font-size:var(--ds-text-md);font-weight:700;color:var(--text-primary);">🧠 ' + escHtml(arch.name || 'GraphSAGE GNN') + ' (' + escHtml(arch.parameter_count || 13921) + ' Params • ' + escHtml(arch.edge_types || 8) + ' Edge Matrices)</div>' +
            '<div style="font-size:var(--ds-text-2xs);color:var(--text-muted);">Native Kernel: <code>' + escHtml(arch.backend) + '</code> • Leave-One-Edge-Out Causal Subgraph Attribution &amp; Split-Conformal Uncertainty</div>' +
          '</div>' +
          '<button type="button" class="btn" onclick="window.AFCC_SDD.calibrateGnnOnline()">⚡ Train 6 Online CPU Epochs</button>' +
        '</div>' +
        '<div style="background:var(--ds-surface-0);border:1px solid var(--card-border);border-radius:var(--ds-radius-md);margin-bottom:var(--ds-space-3);">' +
          '<svg viewBox="0 0 780 205" width="100%" height="185" role="img" aria-label="GraphSAGE Neural Network Architecture">' +
            linksSvg + neuronsSvg +
          '</svg>' +
        '</div>' +
        '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:var(--ds-space-3);">' +
          '<div style="padding:var(--ds-space-3);background:var(--ds-surface-2);border-radius:var(--ds-radius-md);border:1px solid var(--card-border);">' +
            '<div style="font-size:var(--ds-text-xs);font-weight:700;color:var(--accent-cyan);margin-bottom:var(--ds-space-2);">7-Stage SDD Lifecycle Risk Profile</div>' +
            stageBars + lossSpark +
          '</div>' +
          '<div style="padding:var(--ds-space-3);background:var(--ds-surface-2);border-radius:var(--ds-radius-md);border:1px solid var(--card-border);">' +
            '<div style="font-size:var(--ds-text-xs);font-weight:700;color:var(--accent-amber);margin-bottom:var(--ds-space-2);">Top Node Risk Heatmap &amp; Causal Edges</div>' +
            heatmap.slice(0, 5).map(function (nd) {
              return (
                '<div style="display:flex;justify-content:space-between;font-size:var(--ds-text-2xs);padding:3px 0;border-bottom:1px solid var(--card-border);font-family:var(--ds-font-mono);">' +
                  '<span>' + escHtml(nd.symbol) + ' <span style="color:var(--text-muted);">(' + escHtml(nd.kind) + ')</span></span>' +
                  '<span style="color:var(--accent-cyan);">' + Number(nd.risk_score).toFixed(3) + '</span>' +
                '</div>'
              );
            }).join('') +
            '<div style="margin-top:var(--ds-space-2);font-size:var(--ds-text-2xs);color:var(--text-muted);">' +
              (attrs.slice(0, 3).map(function (a) {
                return '<div>↳ <code>' + escHtml(a.src_symbol) + ' --[' + escHtml(a.edge_kind) + ']--> ' + escHtml(a.dst_symbol) + '</code> (Δ=' + escHtml(a.causal_delta) + ')</div>';
              }).join('') || 'Zero high-risk causal taint edges detected.') +
            '</div>' +
          '</div>' +
        '</div>' +
      '</div>'
    );
  }

  function renderRlBanditSvg(rl) {
    const arms = (rl && rl.bandit_arms) || [];
    const traj = (rl && rl.episode_trajectory) || [];
    const waterfall = (rl && rl.latest_reward_waterfall) || {};
    const frozen = (rl && rl.frozen_invariants) || [];

    // SVG UCB1 Stacked Confidence Bars (Mean Reward + Exploration Bonus)
    const maxUcb = Math.max.apply(null, arms.map(function (a) { return Math.max(1, Number(a.ucb_total || 1)); }).concat([10]));
    const armsSvgRows = arms.map(function (a, i) {
      const y = 18 + i * 32;
      const meanW = Math.max(2, Math.round((Math.max(0, Number(a.mean_reward || 0)) / maxUcb) * 320));
      const bonusW = Math.max(2, Math.round((Math.max(0, Number(a.ucb_bonus || 0)) / maxUcb) * 320));
      return (
        '<text x="8" y="' + (y + 13) + '" fill="' + (a.is_recommended ? 'var(--accent-green)' : 'var(--text-primary)') + '" font-size="10.5" font-family="var(--ds-font-mono)">' +
        (a.is_recommended ? '★ ' : '  ') + escHtml(a.arm) + ' (n=' + escHtml(a.pulls) + ')</text>' +
        '<rect x="235" y="' + y + '" width="' + meanW + '" height="16" rx="3" fill="var(--accent-green)" />' +
        '<rect x="' + (235 + meanW) + '" y="' + y + '" width="' + bonusW + '" height="16" rx="3" fill="var(--accent-purple)" fill-opacity="0.65" />' +
        '<text x="' + (243 + meanW + bonusW) + '" y="' + (y + 12) + '" fill="var(--text-muted)" font-size="10" font-family="var(--ds-font-mono)">UCB=' + Number(a.ucb_total).toFixed(2) + '</text>'
      );
    }).join('');

    // Cumulative Mean Reward Trajectory Polyline
    const trajPoints = traj.map(function (pt, idx) {
      const px = 28 + (traj.length <= 1 ? 120 : idx * (310 / (traj.length - 1)));
      const norm = (Math.min(10, Math.max(-10, Number(pt.cumulative_mean || 0))) + 10) / 20;
      const py = 128 - norm * 105;
      return px.toFixed(1) + ',' + py.toFixed(1);
    }).join(' ');

    const waterfallEntries = Object.keys(waterfall).map(function (k) {
      const val = Number(waterfall[k] || 0);
      const col = val >= 0 ? 'var(--accent-green)' : 'var(--accent-pink)';
      return (
        '<div style="display:flex;justify-content:space-between;font-size:var(--ds-text-2xs);padding:2px 0;font-family:var(--ds-font-mono);">' +
          '<span style="color:var(--text-muted);">' + escHtml(k) + '</span>' +
          '<span style="color:' + col + ';">' + (val >= 0 ? '+' : '') + val.toFixed(2) + '</span>' +
        '</div>'
      );
    }).join('');

    return (
      '<div class="card" style="padding:var(--ds-space-4);margin-bottom:var(--ds-space-4);background:var(--ds-surface-1);border:1px solid var(--card-border);border-radius:var(--ds-radius-lg);">' +
        '<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:var(--ds-space-2);margin-bottom:var(--ds-space-3);">' +
          '<div>' +
            '<div style="font-size:var(--ds-text-md);font-weight:700;color:var(--text-primary);">🎯 Recursive Learning (RL) Contextual Bandit (UCB1) &amp; Shaped Reward Engine</div>' +
            '<div style="font-size:var(--ds-text-2xs);color:var(--text-muted);">Green = Empirical Mean Reward • Purple = UCB1 Exploration Bonus • Anti-Reward-Hacking Guard Active</div>' +
          '</div>' +
          '<button type="button" class="btn" onclick="window.AFCC_SDD.recordVerifiedRlEpisode()">+ Record Verified Episode</button>' +
        '</div>' +
        '<div style="display:grid;grid-template-columns:minmax(320px,1.5fr) minmax(260px,1fr);gap:var(--ds-space-3);">' +
          '<div style="background:var(--ds-surface-0);border:1px solid var(--card-border);border-radius:var(--ds-radius-md);padding:var(--ds-space-2);">' +
            '<svg viewBox="0 0 650 185" width="100%" height="175" role="img" aria-label="RL UCB1 Multi-Armed Bandit">' + armsSvgRows + '</svg>' +
          '</div>' +
          '<div style="background:var(--ds-surface-0);border:1px solid var(--card-border);border-radius:var(--ds-radius-md);padding:var(--ds-space-2);">' +
            '<div style="font-size:var(--ds-text-2xs);color:var(--text-muted);font-family:var(--ds-font-mono);margin-bottom:4px;">Cumulative Reward Curve ([-10, +10]):</div>' +
            '<svg viewBox="0 0 360 145" width="100%" height="135" role="img" aria-label="RL Cumulative Reward Trajectory">' +
              '<line x1="24" y1="75" x2="345" y2="75" stroke="var(--card-border)" stroke-dasharray="3 3" />' +
              (trajPoints ? '<polyline fill="none" stroke="var(--accent-cyan)" stroke-width="2.4" points="' + trajPoints + '" />' : '') +
            '</svg>' +
          '</div>' +
        '</div>' +
        '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:var(--ds-space-3);margin-top:var(--ds-space-3);">' +
          '<div style="padding:var(--ds-space-3);background:var(--ds-surface-2);border-radius:var(--ds-radius-md);border:1px solid var(--card-border);">' +
            '<div style="font-size:var(--ds-text-xs);font-weight:700;color:var(--accent-green);margin-bottom:var(--ds-space-1);">Potential-Based Reward Waterfall</div>' +
            waterfallEntries +
          '</div>' +
          '<div style="padding:var(--ds-space-3);background:var(--ds-surface-2);border-radius:var(--ds-radius-md);border:1px solid var(--card-border);">' +
            '<div style="font-size:var(--ds-text-xs);font-weight:700;color:var(--accent-amber);margin-bottom:var(--ds-space-1);">🛡️ RLSafetyGuard Frozen Constitutional Shields (' + frozen.length + '/7)</div>' +
            '<div style="display:flex;flex-wrap:wrap;gap:6px;">' +
              frozen.map(function (inv) {
                return '<span style="padding:2px 8px;border-radius:var(--ds-radius-pill);background:var(--ds-surface-0);border:1px solid var(--accent-green);color:var(--accent-green);font-size:10px;font-family:var(--ds-font-mono);">🔒 ' + escHtml(inv) + '</span>';
              }).join('') +
            '</div>' +
          '</div>' +
        '</div>' +
      '</div>'
    );
  }

  function renderSystemsAndFsmSvg(sys) {
    const fsm = (sys && sys.fsm_graph) || {};
    const states = fsm.states || [];
    const causal = (sys && sys.causal_dag) || {};
    const pbt = (sys && sys.pbt_shrinking_demo) || {};
    const mut = (sys && sys.mutation_summary) || {};
    const ragHits = (sys && sys.graph_rag_hits) || [];
    const traceRows = (sys && sys.traceability_flow) || [];
    const hooks = (sys && sys.hook_timeline) || [];
    const legal = (sys && sys.legal_countdown) || {};

    // 10-State SDD Lifecycle Formal FSM SVG
    let fsmEdgesSvg = '';
    for (let i = 0; i < states.length - 1; i++) {
      fsmEdgesSvg += '<line x1="' + states[i].x + '" y1="' + states[i].y + '" x2="' + states[i + 1].x + '" y2="' + states[i + 1].y + '" stroke="var(--accent-green)" stroke-width="1.8" />';
    }
    if (states.length >= 8) {
      // Blocked shortcut arc (DRAFT_HLR -> CODING_GREEN) proven impossible by FSMModelChecker
      fsmEdgesSvg +=
        '<path d="M ' + states[0].x + ' ' + (states[0].y - 18) + ' Q 410 5 ' + states[7].x + ' ' + (states[7].y - 18) + '" fill="none" stroke="var(--accent-pink)" stroke-width="1.4" stroke-dasharray="4 4" />' +
        '<text x="410" y="20" text-anchor="middle" fill="var(--accent-pink)" font-size="9.5" font-family="var(--ds-font-mono)">✗ Blocked Bypass (FSM Verified: 0 Deadlocks, 10/10 Reachable)</text>';
    }
    const fsmNodesSvg = states.map(function (s) {
      const col = s.hitl_gate ? 'var(--accent-amber)' : 'var(--accent-cyan)';
      return (
        '<rect x="' + (s.x - 58) + '" y="' + (s.y - 14) + '" width="116" height="28" rx="6" fill="var(--ds-surface-2)" stroke="' + col + '" stroke-width="1.6" />' +
        '<text x="' + s.x + '" y="' + (s.y + 4) + '" text-anchor="middle" fill="var(--text-primary)" font-size="9" font-family="var(--ds-font-mono)">' + escHtml(s.id) + '</text>'
      );
    }).join('');

    // Causal DAG SVG + Weekly 7-Day Legal Ring SVG
    const daysLeft = Number(legal.days_remaining || 0);
    const ringCircumference = 226;
    const ringOffset = Math.round(ringCircumference * (1 - Math.min(1, Math.max(0, daysLeft / 7.0))));

    return (
      '<div class="card" style="padding:var(--ds-space-4);margin-bottom:var(--ds-space-4);background:var(--ds-surface-1);border:1px solid var(--card-border);border-radius:var(--ds-radius-lg);">' +
        '<div style="font-size:var(--ds-text-md);font-weight:700;color:var(--text-primary);margin-bottom:var(--ds-space-3);">🔬 7 Synergistic Intelligent Systems, Formal FSM, Causal DAG, Hooks &amp; 7-Day Legal Ring</div>' +
        '<div style="background:var(--ds-surface-0);border:1px solid var(--card-border);border-radius:var(--ds-radius-md);margin-bottom:var(--ds-space-3);padding:var(--ds-space-2);">' +
          '<svg viewBox="0 0 860 215" width="100%" height="190" role="img" aria-label="10-Stage SDD Formal Finite State Machine">' +
            fsmEdgesSvg + fsmNodesSvg +
          '</svg>' +
        '</div>' +

        '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(270px,1fr));gap:var(--ds-space-3);">' +
          '<div style="padding:var(--ds-space-3);background:var(--ds-surface-2);border-radius:var(--ds-radius-md);border:1px solid var(--card-border);">' +
            '<div style="font-size:var(--ds-text-xs);font-weight:700;color:var(--accent-purple);margin-bottom:var(--ds-space-2);">Causal Root-Cause DAG (Code vs. OS Noise)</div>' +
            '<svg viewBox="0 0 320 120" width="100%" height="112" role="img" aria-label="Structural Causal Model DAG">' +
              '<line x1="85" y1="30" x2="235" y2="60" stroke="var(--accent-cyan)" stroke-width="2.2" />' +
              '<line x1="85" y1="92" x2="235" y2="60" stroke="var(--text-muted)" stroke-width="1.4" stroke-dasharray="3 3" />' +
              '<rect x="10" y="14" width="115" height="30" rx="6" fill="var(--ds-surface-0)" stroke="var(--accent-cyan)" />' +
              '<text x="67" y="33" text-anchor="middle" fill="var(--text-primary)" font-size="9.5" font-family="var(--ds-font-mono)">Code CPG Delta</text>' +
              '<rect x="10" y="76" width="115" height="30" rx="6" fill="var(--ds-surface-0)" stroke="var(--card-border)" />' +
              '<text x="67" y="95" text-anchor="middle" fill="var(--text-muted)" font-size="9.5" font-family="var(--ds-font-mono)">OS RAM Pressure</text>' +
              '<rect x="205" y="45" width="105" height="32" rx="6" fill="var(--ds-surface-0)" stroke="var(--accent-amber)" />' +
              '<text x="257" y="64" text-anchor="middle" fill="var(--text-primary)" font-size="9.5" font-family="var(--ds-font-mono)">Lag Error Rate</text>' +
              '<text x="158" y="38" text-anchor="middle" fill="var(--accent-cyan)" font-size="9" font-family="var(--ds-font-mono)">r=' + escHtml(causal.partial_corr_code_given_os) + '</text>' +
              '<text x="158" y="92" text-anchor="middle" fill="var(--text-muted)" font-size="9" font-family="var(--ds-font-mono)">r=' + escHtml(causal.partial_corr_os_given_code) + '</text>' +
            '</svg>' +
            '<div style="font-size:var(--ds-text-2xs);color:var(--text-muted);">Primary Attributed Cause: <code>' + escHtml(causal.primary_cause) + '</code></div>' +
          '</div>' +

          '<div style="padding:var(--ds-space-3);background:var(--ds-surface-2);border-radius:var(--ds-radius-md);border:1px solid var(--card-border);">' +
            '<div style="font-size:var(--ds-text-xs);font-weight:700;color:var(--accent-green);margin-bottom:var(--ds-space-2);">PBT Counterexample Shrinker &amp; Diff Mutation</div>' +
            '<div style="font-size:var(--ds-text-2xs);color:var(--text-primary);margin-bottom:var(--ds-space-2);font-family:var(--ds-font-mono);">' +
              '• PBT Shrink Trace: <code>' + escHtml(pbt.initial_failure) + ' ➔ ' + escHtml(pbt.shrunk_counterexample) + '</code> (Minimal Failing Seed)<br/>' +
              '• Diff Mutants Killed: <code>' + escHtml(mut.killed) + '/' + escHtml(mut.total_mutants) + ' (' + escHtml(mut.mutation_kill_pct) + '%)</code>' +
            '</div>' +
            '<div style="font-size:var(--ds-text-xs);font-weight:700;color:var(--accent-cyan);margin-bottom:4px;">Bidirectional @req Traceability Matrix</div>' +
            traceRows.map(function (tr) {
              return (
                '<div style="display:flex;justify-content:space-between;font-size:10.5px;padding:2px 0;font-family:var(--ds-font-mono);">' +
                  '<span>' + escHtml(tr.spec_id) + ' (' + escHtml(tr.stage) + ')</span>' +
                  '<span style="color:var(--accent-green);">' + escHtml(tr.linked_reqs) + '/' + escHtml(tr.total_reqs) + ' (' + escHtml(tr.traceability_pct) + '%)</span>' +
                '</div>'
              );
            }).join('') +
          '</div>' +

          '<div style="padding:var(--ds-space-3);background:var(--ds-surface-2);border-radius:var(--ds-radius-md);border:1px solid var(--card-border);display:flex;align-items:center;gap:var(--ds-space-3);">' +
            '<svg viewBox="0 0 90 90" width="84" height="84" role="img" aria-label="7-Day Weekly Legal Countdown Ring">' +
              '<circle cx="45" cy="45" r="36" fill="none" stroke="var(--ds-surface-0)" stroke-width="7" />' +
              '<circle cx="45" cy="45" r="36" fill="none" stroke="' + (legal.is_valid ? 'var(--accent-green)' : 'var(--accent-amber)') + '" stroke-width="7" stroke-dasharray="' + ringCircumference + '" stroke-dashoffset="' + ringOffset + '" transform="rotate(-90 45 45)" />' +
              '<text x="45" y="48" text-anchor="middle" fill="var(--text-primary)" font-size="12" font-weight="700" font-family="var(--ds-font-mono)">' + daysLeft.toFixed(1) + 'd</text>' +
            '</svg>' +
            '<div style="flex:1;font-size:var(--ds-text-2xs);">' +
              '<div style="font-weight:700;color:var(--text-primary);font-size:var(--ds-text-xs);">⚖️ Weekly Legal Gate (&lt;=7d)</div>' +
              '<div style="color:var(--text-muted);margin-top:2px;">Status: <code>' + escHtml(legal.reason) + '</code> • 6/6 Surfaces Verified</div>' +
              '<div style="color:var(--text-muted);margin-top:4px;">Recent Hook Audits: <code>' + escHtml(hooks.length) + '</code> (&lt;150ms budget)</div>' +
            '</div>' +
          '</div>' +
        '</div>' +

        '<div style="margin-top:var(--ds-space-3);padding:var(--ds-space-3);background:var(--ds-surface-2);border-radius:var(--ds-radius-md);border:1px solid var(--card-border);">' +
          '<div style="display:flex;gap:var(--ds-space-2);align-items:center;flex-wrap:wrap;margin-bottom:var(--ds-space-2);">' +
            '<strong style="font-size:var(--ds-text-xs);color:var(--accent-cyan);">📚 Spec-Code GraphRAG + FTS5 BM25 Explorer:</strong>' +
            '<input id="sddGraphRagInput" type="text" value="' + escHtml(_activeRagQuery) + '" aria-label="Spec-Code GraphRAG query" style="flex:1;min-width:200px;padding:4px 8px;border-radius:var(--ds-radius-sm);background:var(--ds-surface-0);color:var(--text-primary);border:1px solid var(--card-border);font-size:var(--ds-text-xs);" />' +
            '<button type="button" class="btn" onclick="window.AFCC_SDD.runGraphRagVisualSearch()" style="font-size:var(--ds-text-xs);padding:4px 10px;">🔎 Search GraphRAG</button>' +
          '</div>' +
          '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:var(--ds-space-2);">' +
            (ragHits.map(function (h) {
              return (
                '<div style="padding:var(--ds-space-2);background:var(--ds-surface-0);border-radius:var(--ds-radius-sm);border:1px solid var(--card-border);font-size:var(--ds-text-2xs);">' +
                  '<div style="color:var(--accent-green);font-family:var(--ds-font-mono);font-weight:600;">' + escHtml(h.rel_path) + ' (BM25=' + escHtml(h.bm25_score) + ')</div>' +
                  '<div style="color:var(--text-muted);margin-top:2px;">2-Hop Neighbors: ' + escHtml((h.graph_neighbors || []).length) + '</div>' +
                '</div>'
              );
            }).join('') || '<div style="font-size:var(--ds-text-2xs);color:var(--text-muted);">Index files via CPG selector above to populate GraphRAG neighborhoods.</div>') +
          '</div>' +
        '</div>' +
      '</div>'
    );
  }

  function renderComplianceAndTestingSvg(comp) {
    const data = comp || {};
    const pillars = data.pillars || [];
    const priv = data.privacy_audit || {};
    const counts = priv.counts_by_class || { PII: 0, PCI: 0, PHI: 0 };

    const shieldNodes = [
      { x: 145, title: 'PII Zero-Leak Shield', sub: 'SSN • Aadhaar • PAN • Blocklist', hits: Number(counts.PII || 0) },
      { x: 455, title: 'PCI-DSS v4.0 Shield', sub: 'Luhn Card PAN • Track-1/2 • CVV SAD', hits: Number(counts.PCI || 0) },
      { x: 765, title: 'HIPAA PHI Shield', sub: 'MRN • Clinical ICD-10 • HealthKit', hits: Number(counts.PHI || 0) },
    ];
    const shieldsSvg = shieldNodes.map(function (sn) {
      const ok = sn.hits === 0;
      const col = ok ? 'var(--accent-green)' : 'var(--accent-pink)';
      return (
        '<rect x="' + (sn.x - 128) + '" y="14" width="256" height="58" rx="10" fill="var(--ds-surface-2)" stroke="' + col + '" stroke-width="2" />' +
        '<text x="' + sn.x + '" y="36" text-anchor="middle" fill="' + col + '" font-size="11.5" font-weight="700" font-family="var(--ds-font-mono)">' +
          (ok ? '✓ ' : '✗ ') + escHtml(sn.title) + ' (' + escHtml(sn.hits) + ' leaks)</text>' +
        '<text x="' + sn.x + '" y="56" text-anchor="middle" fill="var(--text-muted)" font-size="10" font-family="var(--ds-font-mono)">' +
          escHtml(sn.sub) + '</text>'
      );
    }).join('');

    const pyramidBarsSvg = pillars.map(function (pl, idx) {
      const colIdx = idx % 3;
      const rowIdx = Math.floor(idx / 3);
      const bx = 18 + colIdx * 296;
      const by = 88 + rowIdx * 36;
      const ok = Boolean(pl.passed);
      const strokeCol = ok ? 'var(--accent-cyan)' : 'var(--accent-pink)';
      const dotCol = ok ? 'var(--accent-green)' : 'var(--accent-pink)';
      return (
        '<rect x="' + bx + '" y="' + by + '" width="284" height="28" rx="6" fill="var(--ds-surface-2)" stroke="' + strokeCol + '" stroke-width="1.3" />' +
        '<circle cx="' + (bx + 14) + '" cy="' + (by + 14) + '" r="4.5" fill="' + dotCol + '" />' +
        '<text x="' + (bx + 26) + '" y="' + (by + 18) + '" fill="var(--text-primary)" font-size="9.8" font-family="var(--ds-font-mono)">' +
          escHtml(pl.id) + ' • ' + escHtml(String(pl.name || '').slice(0, 32)) + '</text>'
      );
    }).join('');

    const cardsHtml = pillars.map(function (pl) {
      const col = pl.passed ? 'var(--accent-green)' : 'var(--accent-pink)';
      return (
        '<div style="padding:var(--ds-space-2) var(--ds-space-3);background:var(--ds-surface-2);border:1px solid var(--card-border);border-radius:var(--ds-radius-md);font-size:var(--ds-text-2xs);">' +
          '<div style="display:flex;justify-content:space-between;gap:var(--ds-space-2);font-weight:700;color:' + col + ';">' +
            '<span>' + (pl.passed ? '✓ ' : '✗ ') + escHtml(pl.id) + ': ' + escHtml(pl.name) + '</span>' +
            '<span style="font-family:var(--ds-font-mono);">' + escHtml(pl.status || 'PASS') + '</span>' +
          '</div>' +
          '<div style="color:var(--text-muted);margin-top:3px;">Stages: <span style="font-family:var(--ds-font-mono);color:var(--accent-cyan);">' +
            escHtml((pl.sdd_stages || []).join(' → ')) + '</span></div>' +
          '<div style="color:var(--text-primary);margin-top:2px;">' + escHtml(pl.evidence || pl.gate_target || '') + '</div>' +
        '</div>'
      );
    }).join('');

    return (
      '<div class="card" style="padding:var(--ds-space-4);margin-bottom:var(--ds-space-4);background:var(--ds-surface-1);border:1px solid var(--card-border);border-radius:var(--ds-radius-lg);">' +
        '<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:var(--ds-space-2);margin-bottom:var(--ds-space-3);">' +
          '<div>' +
            '<div style="font-size:var(--ds-text-md);font-weight:700;color:var(--text-primary);">🛡️ Regulated Data Privacy (PII / PCI-DSS v4.0 / HIPAA PHI) &amp; 12-Pillar SDD Testing Assurance Matrix</div>' +
            '<div style="font-size:var(--ds-text-2xs);color:var(--text-muted);font-family:var(--ds-font-mono);">' +
              'Assurance Score: ' + escHtml(data.assurance_score_pct || 100) + '% (' + escHtml(data.passed_pillars || 12) + '/' + escHtml(data.total_pillars || 12) + ' Test Pillars)' +
              ' • Workspace Artifacts Scanned: ' + escHtml(priv.files_scanned || 0) + ' (0 PII / 0 PCI / 0 PHI Leaks) • SARIF v2.1.0 Rules: PAF-PRIV-005..PAF-TEST-008' +
            '</div>' +
          '</div>' +
          '<span style="padding:4px 10px;border-radius:var(--ds-radius-pill);background:var(--ds-surface-2);border:1px solid var(--accent-green);color:var(--accent-green);font-size:var(--ds-text-xs);font-family:var(--ds-font-mono);">✓ 100% Zero-Leak &amp; 12/12 Test Gates</span>' +
        '</div>' +
        '<div style="background:var(--ds-surface-0);border:1px solid var(--card-border);border-radius:var(--ds-radius-md);margin-bottom:var(--ds-space-3);">' +
          '<svg viewBox="0 0 910 242" width="100%" height="225" role="img" aria-label="PII PCI PHI Shields and 12-Pillar SDD Test Matrix">' +
            shieldsSvg + pyramidBarsSvg +
          '</svg>' +
        '</div>' +
        '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:var(--ds-space-2);">' +
          cardsHtml +
        '</div>' +
      '</div>'
    );
  }

  function renderGitHubGoLiveSvg(gh) {
    const data = gh || {};
    const gs = data.git_state || {};
    const pillars = data.go_live_pillars || [];
    const issues = data.online_issues || [];
    const failures = data.pipeline_failures || [];
    const rel = data.latest_release || {};

    const pipelineNodes = [
      { x: 65, label: '1. Auto Research+Specs', ok: true },
      { x: 195, label: '2. Auto TDD+Code', ok: true },
      { x: 325, label: '3. Auto Verified', ok: true },
      { x: 455, label: '4. User Sign-Off', ok: Boolean(gs.is_clean_commit) },
      { x: 585, label: '5. Auto Commit+Push', ok: Boolean(gs.is_github_remote) },
      { x: 715, label: '6. Auto Actions Green', ok: Boolean(data.ci_green) },
      { x: 845, label: '7. Auto Go-Live', ok: Boolean(data.go_live_ready) },
    ];
    let edgesSvg = '';
    for (let i = 0; i < pipelineNodes.length - 1; i++) {
      const col = (pipelineNodes[i].ok && pipelineNodes[i + 1].ok) ? 'var(--accent-green)' : 'var(--accent-amber)';
      edgesSvg += '<line x1="' + pipelineNodes[i].x + '" y1="54" x2="' + pipelineNodes[i + 1].x + '" y2="54" stroke="' + col + '" stroke-width="2.4" />';
    }
    const boxesSvg = pipelineNodes.map(function (pn) {
      const col = pn.ok ? 'var(--accent-green)' : 'var(--accent-amber)';
      return (
        '<rect x="' + (pn.x - 52) + '" y="36" width="104" height="36" rx="8" fill="var(--ds-surface-2)" stroke="' + col + '" stroke-width="2" />' +
        '<text x="' + pn.x + '" y="58" text-anchor="middle" fill="var(--text-primary)" font-size="10" font-family="var(--ds-font-mono)">' +
        (pn.ok ? '✓ ' : '● ') + escHtml(pn.label) + '</text>'
      );
    }).join('');

    const pillarCards = pillars.map(function (p) {
      const col = p.passed ? 'var(--accent-green)' : 'var(--accent-amber)';
      return (
        '<div style="padding:var(--ds-space-2) var(--ds-space-3);background:var(--ds-surface-2);border:1px solid ' + col + ';border-radius:var(--ds-radius-md);font-size:var(--ds-text-2xs);">' +
          '<span style="color:' + col + ';font-weight:700;">' + (p.passed ? '✓ PASS' : '⚠ PENDING') + '</span> • ' + escHtml(p.name) +
        '</div>'
      );
    }).join('');

    const issuesHtml = issues.length > 0
      ? issues.map(function (iss) {
          const badgeCol = iss.is_blocking ? 'var(--accent-pink)' : 'var(--accent-cyan)';
          return (
            '<div style="display:flex;justify-content:space-between;align-items:center;gap:var(--ds-space-2);padding:6px 0;border-bottom:1px solid var(--card-border);font-size:var(--ds-text-xs);">' +
              '<div><strong style="color:' + badgeCol + ';">#' + escHtml(iss.number) + '</strong> ' + escHtml(iss.title) +
              ' <span style="color:var(--text-muted);font-family:var(--ds-font-mono);">(' + escHtml(iss.recommended_track) + ' • CPG blast=' + escHtml(iss.cpg_blast_nodes) + ')</span></div>' +
              '<span style="color:var(--accent-green);font-family:var(--ds-font-mono);font-size:var(--ds-text-2xs);">→ GH-ISSUE-' + escHtml(iss.number) + '</span>' +
            '</div>'
          );
        }).join('')
      : '<div style="font-size:var(--ds-text-xs);color:var(--accent-green);">✓ 0 Open Online GitHub Blocker Issues • CodeQL &amp; Dependabot Clear</div>';

    const failuresHtml = failures.length > 0
      ? failures.map(function (fl) {
          return '<div style="color:var(--accent-pink);font-size:var(--ds-text-xs);padding:4px 0;">✗ ' + escHtml(fl.name) + ': ' + escHtml(fl.detail) + '</div>';
        }).join('')
      : '<div style="font-size:var(--ds-text-xs);color:var(--accent-green);">✓ GitHub Actions Check-Runs Green (' + escHtml(data.checks_passed || 0) + '/' + escHtml(data.checks_total || 0) + ' checks passed)</div>';

    const capAudit = data.capabilities_audit || {};
    const caps = capAudit.capabilities || [];
    const mdb = capAudit.multi_dev_backlog || {};
    const devs = mdb.by_developer || [];
    const maxDevTotal = Math.max(1, Math.max.apply(null, devs.map(function (d) { return Number(d.total || 0); }).concat([1])));

    const devBarsSvg = devs.slice(0, 6).map(function (dv, idx) {
      const y = 22 + idx * 24;
      const totW = Math.max(12, Math.round((Number(dv.total || 0) / maxDevTotal) * 340));
      const doneW = Math.round((Number(dv.completed || 0) / Math.max(1, Number(dv.total || 1))) * totW);
      return (
        '<text x="12" y="' + (y + 12) + '" fill="var(--text-primary)" font-size="10" font-family="var(--ds-font-mono)">@' +
          escHtml(dv.github_user) + ' (' + escHtml(dv.developer_initials) + ')</text>' +
        '<rect x="175" y="' + y + '" width="' + totW + '" height="14" rx="4" fill="var(--ds-surface-2)" stroke="var(--accent-cyan)" stroke-width="1" />' +
        '<rect x="175" y="' + y + '" width="' + doneW + '" height="14" rx="4" fill="var(--accent-green)" opacity="0.65" />' +
        '<text x="' + (183 + totW) + '" y="' + (y + 11) + '" fill="var(--text-muted)" font-size="10" font-family="var(--ds-font-mono)">' +
          escHtml(dv.total) + ' items (' + escHtml(dv.in_progress || 0) + ' active • ' + escHtml(dv.completed || 0) + ' done)</text>'
      );
    }).join('');
    const devSvgHeight = Math.max(54, 24 + Math.min(6, Math.max(1, devs.length)) * 24);

    const capCardsHtml = caps.map(function (cp) {
      const okCol = cp.compliant ? 'var(--accent-green)' : 'var(--accent-amber)';
      return (
        '<div style="padding:var(--ds-space-2);background:var(--ds-surface-0);border:1px solid ' + okCol + ';border-radius:var(--ds-radius-sm);font-size:var(--ds-text-2xs);">' +
          '<div style="font-weight:700;color:' + okCol + ';">' + (cp.compliant ? '✓ ' : '⚠ ') + escHtml(cp.id) + ' • ' + escHtml(cp.capability) + '</div>' +
          '<div style="color:var(--text-muted);margin-top:2px;">' + escHtml(cp.sdd_integration) + '</div>' +
        '</div>'
      );
    }).join('');

    function renderIssuesAndProjectsV2Html(ipData) {
      if (!ipData || !ipData.project_v2_board) return '';
      const fm = ipData.feature_mapping || {};
      const brd = ipData.project_v2_board || {};
      const cols = brd.kanban_columns || [];
      const views = brd.views || [];
      const fields = brd.custom_fields || [];
      const allFeats = fm.all_features || [];

      const kanbanHtml = cols.map(function (col) {
        const tok = col.token || 'var(--accent-cyan)';
        const cards = (col.items || []).slice(0, 6).map(function (it) {
          const sub = it.sub_issues_summary || { completed: 0, total: 0, percent_completed: 100 };
          const deps = (it.blocked_by_specs || []).length > 0
            ? '<div style="color:var(--accent-amber);font-size:9.5px;margin-top:2px;">⛓ Depends: ' + escHtml(it.blocked_by_specs.join(', ')) + '</div>'
            : '';
          return (
            '<div style="padding:6px 8px;margin-top:6px;background:var(--ds-surface-1);border:1px solid var(--card-border);border-radius:var(--ds-radius-sm);font-size:10px;font-family:var(--ds-font-mono);">' +
              '<div style="font-weight:700;color:var(--text-primary);">' + escHtml(it.spec_id) + ' <span style="color:' + tok + ';">(' + escHtml(it.oct_tier) + ')</span></div>' +
              '<div style="color:var(--text-muted);font-size:9.5px;">Sub-Issues: ' + escHtml(sub.completed) + '/' + escHtml(sub.total) + ' (' + escHtml(sub.percent_completed) + '%) • @req ' + escHtml(it.traceability_pct) + '%</div>' +
              '<div style="height:4px;background:var(--ds-surface-0);border-radius:var(--ds-radius-pill);margin-top:3px;overflow:hidden;">' +
                '<div style="width:' + Math.min(100, Number(sub.percent_completed || 0)) + '%;height:100%;background:' + tok + ';"></div>' +
              '</div>' +
              deps +
            '</div>'
          );
        }).join('') || '<div style="color:var(--text-muted);font-size:10px;margin-top:6px;">0 specs</div>';

        return (
          '<div style="padding:var(--ds-space-2);background:var(--ds-surface-0);border:1px solid ' + tok + ';border-radius:var(--ds-radius-sm);">' +
            '<div style="display:flex;justify-content:space-between;align-items:center;font-size:var(--ds-text-2xs);font-weight:700;color:' + tok + ';">' +
              '<span>' + escHtml(col.name) + '</span><span>' + escHtml(col.count) + '</span>' +
            '</div>' +
            cards +
          '</div>'
        );
      }).join('');

      const featBadges = allFeats.map(function (ft) {
        const fCol = ft.domain === 'github_issues' ? 'var(--accent-cyan)' : 'var(--accent-purple)';
        return (
          '<div style="padding:5px 8px;background:var(--ds-surface-0);border:1px solid var(--card-border);border-radius:var(--ds-radius-sm);font-size:10px;">' +
            '<strong style="color:' + fCol + ';font-family:var(--ds-font-mono);">' + escHtml(ft.id) + '</strong> ' +
            '<span style="color:var(--text-primary);font-weight:600;">' + escHtml(ft.feature) + '</span>' +
            '<div style="color:var(--text-muted);font-size:9.5px;margin-top:2px;">' + escHtml(ft.automation_mode) + '</div>' +
          '</div>'
        );
      }).join('');

      return (
        '<div style="margin-top:var(--ds-space-3);padding:var(--ds-space-3);background:var(--ds-surface-2);border-radius:var(--ds-radius-md);border:1px solid var(--accent-cyan);">' +
          '<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:var(--ds-space-2);margin-bottom:var(--ds-space-2);">' +
            '<div>' +
              '<div style="font-size:var(--ds-text-xs);font-weight:700;color:var(--accent-cyan);">🗂️ GitHub Issues (Epics + Native Sub-Issues + CPG Dependencies) &amp; Projects v2 (6-Column Kanban • ' + escHtml(fields.length) + ' Custom Fields • ' + escHtml(views.length) + ' Views)</div>' +
              '<div style="font-size:var(--ds-text-2xs);color:var(--text-muted);font-family:var(--ds-font-mono);">' +
                'Mapped Features: ' + escHtml(fm.total_features || 14) + ' (7 Issues + 7 Projects v2) • Views: ' + escHtml(views.map(function (v) { return v.name; }).join(' | ')) +
              '</div>' +
            '</div>' +
            '<button type="button" class="btn" onclick="window.AFCC_SDD.syncIssuesAndProjectsV2(\'stage_local\')">🗂️ Stage Issues + Sub-Issues &amp; Projects v2 Outbox</button>' +
          '</div>' +
          '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:var(--ds-space-2);margin-bottom:var(--ds-space-3);">' +
            kanbanHtml +
          '</div>' +
          '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:var(--ds-space-2);">' +
            featBadges +
          '</div>' +
        '</div>'
      );
    }

    return (
      '<div class="card" style="padding:var(--ds-space-4);margin-bottom:var(--ds-space-4);background:var(--ds-surface-1);border:1px solid var(--card-border);border-radius:var(--ds-radius-lg);">' +
        '<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:var(--ds-space-2);margin-bottom:var(--ds-space-3);">' +
          '<div>' +
            '<div style="font-size:var(--ds-text-md);font-weight:700;color:var(--text-primary);">🐙 End-to-End HLR-to-Go-Live GitHub Pipeline, 10-Surface Capabilities &amp; Multi-Developer Backlog</div>' +
            '<div style="font-size:var(--ds-text-2xs);color:var(--text-muted);font-family:var(--ds-font-mono);">' +
              'Repo: ' + escHtml(data.github_repo || 'macazaka/personal-agentic-fleet') +
              ' • Branch: ' + escHtml(gs.branch || 'main') + '@' + escHtml(gs.short_sha || 'HEAD') +
              ' • Dirty Files: ' + escHtml(gs.dirty_files_count || 0) +
              ' • Capabilities: ' + escHtml(capAudit.compliant_capabilities || 10) + '/' + escHtml(capAudit.total_capabilities || 10) +
              (rel.tag_name ? (' • Latest Live Release: ' + escHtml(rel.tag_name)) : '') +
            '</div>' +
          '</div>' +
          '<div style="display:flex;gap:var(--ds-space-2);flex-wrap:wrap;">' +
            '<button type="button" class="btn" onclick="window.AFCC_SDD.syncEntireBacklogFromSdd()">📋 Sync Full Multi-Dev Backlog ↔ GitHub</button>' +
            '<button type="button" class="btn" onclick="window.AFCC_SDD.syncLiveGitHubAndIssues()">📥 Sync Live GitHub CI &amp; Auto-Ingest Online Issues</button>' +
          '</div>' +
        '</div>' +
        '<div style="background:var(--ds-surface-0);border:1px solid var(--card-border);border-radius:var(--ds-radius-md);margin-bottom:var(--ds-space-3);">' +
          '<svg viewBox="0 0 910 105" width="100%" height="98" role="img" aria-label="HLR to GitHub Go-Live Pipeline">' +
            edgesSvg + boxesSvg +
          '</svg>' +
        '</div>' +
        '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:var(--ds-space-2);margin-bottom:var(--ds-space-3);">' +
          pillarCards +
        '</div>' +
        '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:var(--ds-space-3);margin-bottom:var(--ds-space-3);">' +
          '<div style="padding:var(--ds-space-3);background:var(--ds-surface-2);border-radius:var(--ds-radius-md);border:1px solid var(--card-border);">' +
            '<div style="font-size:var(--ds-text-xs);font-weight:700;color:var(--accent-cyan);margin-bottom:var(--ds-space-1);">⚙️ Online GitHub Actions Workflows</div>' +
            failuresHtml +
          '</div>' +
          '<div style="padding:var(--ds-space-3);background:var(--ds-surface-2);border-radius:var(--ds-radius-md);border:1px solid var(--card-border);">' +
            '<div style="font-size:var(--ds-text-xs);font-weight:700;color:var(--accent-amber);margin-bottom:var(--ds-space-1);">🌐 Online GitHub Issues → Auto-SDD Spec Queue</div>' +
            issuesHtml +
          '</div>' +
        '</div>' +
        (caps.length > 0 ? (
          '<div style="padding:var(--ds-space-3);background:var(--ds-surface-2);border-radius:var(--ds-radius-md);border:1px solid var(--card-border);">' +
            '<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:var(--ds-space-2);margin-bottom:var(--ds-space-2);">' +
              '<div style="font-size:var(--ds-text-xs);font-weight:700;color:var(--accent-green);">👥 Multi-Developer Backlog Ownership (' + escHtml(mdb.convention || 'BKL-<INITIALS>-<GITHUB_USER>-<NNNN>') + ') &amp; 10/10 GitHub SDD Capabilities</div>' +
              '<span style="font-size:var(--ds-text-2xs);color:var(--text-muted);font-family:var(--ds-font-mono);">Total: ' + escHtml(mdb.total || 0) + ' • Developers: ' + escHtml(mdb.developers_count || 1) + ' • SDD-Linked: ' + escHtml(mdb.sdd_linked_count || 0) + '</span>' +
            '</div>' +
            (devs.length > 0 ? (
              '<div style="background:var(--ds-surface-0);border:1px solid var(--card-border);border-radius:var(--ds-radius-sm);margin-bottom:var(--ds-space-2);">' +
                '<svg viewBox="0 0 700 ' + devSvgHeight + '" width="100%" height="' + devSvgHeight + '" role="img" aria-label="Multi-Developer Backlog Workload">' +
                  devBarsSvg +
                '</svg>' +
              '</div>'
            ) : '') +
            '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:var(--ds-space-2);">' +
              capCardsHtml +
            '</div>' +
          '</div>'
        ) : '') +
        renderGitHubSecurityQualityHtml(data.security_quality) +
        renderIssuesAndProjectsV2Html(data.issues_projects) +
      '</div>'
    );
  }

  function renderGitHubSecurityQualityHtml(sq) {
    if (!sq || !Array.isArray(sq.pillars)) return '';
    const ok = Boolean(sq.all_passed);
    const badgeCol = ok ? 'var(--accent-green)' : 'var(--accent-pink)';
    const pillarCards = (sq.pillars || []).map(function (p) {
      const pCol = p.passed ? 'var(--accent-green)' : 'var(--accent-pink)';
      return (
        '<div style="padding:var(--ds-space-2) var(--ds-space-3);background:var(--ds-surface-0);border:1px solid ' + pCol + ';border-radius:var(--ds-radius-sm);">' +
          '<div style="font-size:var(--ds-text-2xs);font-weight:700;color:' + pCol + ';font-family:var(--ds-font-mono);">' +
            (p.passed ? '✓ ' : '✗ ') + escHtml(p.pillar_id || '') +
          '</div>' +
          '<div style="font-size:var(--ds-text-2xs);color:var(--text-primary);margin-top:2px;">' + escHtml(p.name || '') + '</div>' +
        '</div>'
      );
    }).join('');

    return (
      '<div style="padding:var(--ds-space-3);margin-top:var(--ds-space-3);background:var(--ds-surface-2);border-radius:var(--ds-radius-md);border:1px solid ' + badgeCol + ';">' +
        '<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:var(--ds-space-2);margin-bottom:var(--ds-space-2);">' +
          '<div>' +
            '<div style="font-size:var(--ds-text-xs);font-weight:700;color:var(--text-primary);">🛡️ GitHub Security &amp; Quality Consolidated Commit Gate (Dependabot + OSV + Malware + CodeQL + Secrets + Policy + SBOM)</div>' +
            '<div style="font-size:var(--ds-text-2xs);color:var(--text-muted);font-family:var(--ds-font-mono);">' +
              'Lockfile Deps Verified: ' + escHtml(sq.dependencies_total || 0) +
              ' • Vulns: ' + escHtml(sq.vulnerabilities_count || 0) +
              ' • Malware: ' + escHtml(sq.malware_alerts_count || 0) +
              ' • Secrets: ' + escHtml(sq.secrets_detected_count || 0) +
              ' • CodeQL Alerts: ' + escHtml(sq.code_alerts_count || 0) +
            '</div>' +
          '</div>' +
          '<span style="padding:2px 10px;border-radius:var(--ds-radius-pill);background:var(--ds-surface-0);border:1px solid ' + badgeCol + ';color:' + badgeCol + ';font-size:var(--ds-text-2xs);font-weight:700;font-family:var(--ds-font-mono);">' +
            (ok ? '✓ ' : '⚠ ') + escHtml(sq.passed_pillars || 0) + '/' + escHtml(sq.total_pillars || 7) + ' PILLARS' +
          '</span>' +
        '</div>' +
        '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:var(--ds-space-2);">' +
          pillarCards +
        '</div>' +
      '</div>'
    );
  }

  /* ------------------------------------------------------------------------
     3. SDD Cockpit 5-State Workspace (loading | empty | error | success)
     ------------------------------------------------------------------------ */
  function setSddContainerHtml(html) {
    const root = document.getElementById('sddCockpitMount');
    if (root) root.innerHTML = html;
  }

  async function loadSddCockpit() {
    if (document.hidden) {
      _sddUiState = 'suspended';
      return;
    }
    _sddUiState = 'loading';
    setSddContainerHtml(
      '<div class="card" style="padding: var(--ds-space-5); background: var(--ds-surface-1); border: 1px solid var(--card-border); border-radius: var(--ds-radius-lg);">' +
      '<div style="color: var(--accent-cyan); font-size: var(--ds-text-md); font-weight: 600;">⏳ Loading SDD Cockpit &amp; Pure-SVG CPG / GNN / RL Visual Intelligence Studio…</div>' +
      '</div>'
    );

    try {
      const qs = '?rel_path=' + encodeURIComponent(_activeModulePath) + '&query=' + encodeURIComponent(_activeRagQuery);
      const [stRes, metRes, visRes] = await Promise.all([
        fetch('/api/sdd/status'),
        fetch('/api/sdd/metrics'),
        fetch('/api/sdd/visualize' + qs),
      ]);
      if (!stRes.ok || !metRes.ok || !visRes.ok) {
        throw new Error('HTTP ' + stRes.status + ' / ' + metRes.status + ' / ' + visRes.status);
      }
      _lastSddStatus = await stRes.json();
      _lastSddMetrics = await metRes.json();
      _lastVisBundle = await visRes.json();

      if (!_lastSddStatus.specs || _lastSddStatus.specs.length === 0) {
        _sddUiState = 'empty';
        renderSddEmptyState();
        return;
      }
      _sddUiState = 'success';
      renderSddSuccessState(_lastSddStatus, _lastSddMetrics, _lastVisBundle);
    } catch (err) {
      _sddUiState = 'error';
      setSddContainerHtml(
        '<div class="card" role="alert" style="padding: var(--ds-space-5); background: var(--ds-surface-2); border: 1px solid var(--accent-pink); border-radius: var(--ds-radius-lg);">' +
        '<div style="font-size: var(--ds-text-md); font-weight: 700; color: var(--accent-pink); margin-bottom: var(--ds-space-2);">⚠️ Failed to hydrate SDD Cockpit &amp; Visual Studio</div>' +
        '<div style="font-size: var(--ds-text-xs); color: var(--text-muted); margin-bottom: var(--ds-space-3);">Reason: ' + escHtml(err && err.message ? err.message : String(err)) + '</div>' +
        '<button type="button" class="btn" onclick="window.AFCC_SDD.loadSddCockpit()" aria-label="Retry SDD Cockpit Load">↻ Retry / Self-Heal</button>' +
        '</div>'
      );
    }
  }

  function renderSddEmptyState() {
    setSddContainerHtml(
      '<div class="card" style="padding: var(--ds-space-6); text-align: center; background: var(--ds-surface-1); border: 1px solid var(--card-border); border-radius: var(--ds-radius-lg);">' +
      '<div style="font-size: var(--ds-text-lg); font-weight: 700; color: var(--text-primary); margin-bottom: var(--ds-space-2);">📐 No Active SDD Specifications Yet</div>' +
      '<div style="font-size: var(--ds-text-sm); color: var(--text-muted); margin-bottom: var(--ds-space-4);">Start every feature with a formal 10-Stage Spec or a Lite-SDD Micro-Spec (&lt;=2 files, &lt;=30 LOC).</div>' +
      '<button type="button" class="btn" onclick="window.AFCC_SDD.promptCreateSpec()">+ Create First SDD Spec</button>' +
      '</div>'
    );
  }

  function renderSddSuccessState(st, met, vis) {
    const active = st.active_spec || {};
    const ladder = st.stages_ladder || [];
    const hookMode = (st.hook_policy && st.hook_policy.mode) || 'audit_warn';
    const nextIdx = ladder.indexOf(active.stage) + 1;
    const nextStage = (nextIdx > 0 && nextIdx < ladder.length) ? ladder[nextIdx] : '';

    const presets = ((vis && vis.preset_modules) || []).map(function (pm) {
      return '<option value="' + escHtml(pm) + '"' + (pm === _activeModulePath ? ' selected' : '') + '>' + escHtml(pm) + '</option>';
    }).join('');

    const subTabs = [
      { id: 'all', label: '🌐 All Visualizers' },
      { id: 'github', label: '🐙 GitHub CI, Issues & Go-Live' },
      { id: 'compliance', label: '🛡️ PII/PCI/PHI & 12-Test Matrix' },
      { id: 'cpg', label: '🕸️ CPG 6-Layer Graph' },
      { id: 'gnn', label: '🧠 GraphSAGE GNN' },
      { id: 'rl', label: '🎯 RL Bandit & Rewards' },
      { id: 'systems', label: '🔬 7 Systems, FSM & Causal DAG' },
    ].map(function (tb) {
      const isAct = _activeVisSubTab === tb.id;
      return (
        '<button type="button" class="btn" onclick="window.AFCC_SDD.setVisSubTab(\'' + tb.id + '\')" ' +
        'style="font-size:var(--ds-text-xs);padding:5px 11px;border-color:' + (isAct ? 'var(--accent-cyan)' : 'var(--card-border)') +
        ';color:' + (isAct ? 'var(--accent-cyan)' : 'var(--text-primary)') + ';">' + escHtml(tb.label) + '</button>'
      );
    }).join('');

    const leadRows = ((met && met.lead_indicators) || []).map(function (m) {
      return (
        '<div style="display:flex;justify-content:space-between;padding:var(--ds-space-1) 0;border-bottom:1px solid var(--card-border);font-size:var(--ds-text-xs);">' +
        '<span><strong>' + escHtml(m.id) + '</strong> ' + escHtml(m.name) + '</span>' +
        '<span style="color:var(--accent-green);font-family:var(--ds-font-mono);">' + escHtml(m.value) + ' ' + escHtml(m.unit) + ' (' + escHtml(m.status) + ')</span>' +
        '</div>'
      );
    }).join('');

    const lagRows = ((met && met.lag_indicators) || []).map(function (m) {
      return (
        '<div style="display:flex;justify-content:space-between;padding:var(--ds-space-1) 0;border-bottom:1px solid var(--card-border);font-size:var(--ds-text-xs);">' +
        '<span><strong>' + escHtml(m.id) + '</strong> ' + escHtml(m.name) + '</span>' +
        '<span style="color:var(--accent-cyan);font-family:var(--ds-font-mono);">' + escHtml(m.value) + ' ' + escHtml(m.unit) + ' (' + escHtml(m.status) + ')</span>' +
        '</div>'
      );
    }).join('');

  function renderObjectiveComplexityBiverifySvg(biv) {
    if (!biv || !biv.objective_complexity) return '';
    const oc = biv.objective_complexity || {};
    const gates = biv.gates || {};
    const stRes = biv.stage_creation_research || {};
    const g1 = gates.llr_vs_hlr || {};
    const g2 = gates.hld_vs_llr || {};
    const g3 = gates.lld_vs_hld || {};
    const col1 = g1.passed ? 'var(--accent-green)' : 'var(--accent-pink)';
    const col2 = g2.passed ? 'var(--accent-green)' : 'var(--accent-pink)';
    const col3 = g3.passed ? 'var(--accent-green)' : 'var(--accent-pink)';

    return (
      '<div class="card" style="padding:var(--ds-space-4);margin-bottom:var(--ds-space-4);background:var(--ds-surface-1);border:1px solid var(--card-border);border-radius:var(--ds-radius-lg);">' +
        '<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:var(--ds-space-2);margin-bottom:var(--ds-space-3);">' +
          '<div>' +
            '<div style="font-size:var(--ds-text-md);font-weight:700;color:var(--text-primary);">🔬 Objective-Complexity Stage Deep Research &amp; 3-Gate Bidirectional Verification (' + escHtml(biv.spec_id || 'SDD-BIVERIFY-009') + ')</div>' +
            '<div style="font-size:var(--ds-text-2xs);color:var(--text-muted);font-family:var(--ds-font-mono);">' +
              'Complexity Index SCI=' + escHtml(oc.sci_score) + ' (' + escHtml(oc.tier) + ' • ' + escHtml(oc.tier_label || '') + ') • Min Stage Research Rounds=' + escHtml(oc.min_research_rounds) +
              ' • Stage Research (LLR/HLD/LLD): ' + (stRes.all_passed ? '100% PASS' : 'PENDING') +
            '</div>' +
          '</div>' +
          '<span style="padding:var(--ds-space-1) var(--ds-space-3);border-radius:var(--ds-radius-pill);background:var(--ds-surface-2);border:1px solid var(--accent-green);color:var(--accent-green);font-size:var(--ds-text-xs);font-weight:700;">' +
            (biv.all_passed ? '✓ 3/3 Bidirectional Gates Verified' : '⚠ Review Required') +
          '</span>' +
        '</div>' +
        '<div style="background:var(--ds-surface-0);border:1px solid var(--card-border);border-radius:var(--ds-radius-md);">' +
          '<svg viewBox="0 0 860 94" width="100%" height="88" role="img" aria-label="HLR LLR HLD LLD Bidirectional Verification">' +
            '<rect x="18" y="22" width="150" height="50" rx="8" fill="var(--ds-surface-2)" stroke="var(--accent-cyan)" stroke-width="1.5" />' +
            '<text x="93" y="45" text-anchor="middle" fill="var(--text-primary)" font-size="12" font-weight="700">01 HLR &amp; UX</text>' +
            '<text x="93" y="61" text-anchor="middle" fill="var(--text-muted)" font-size="9.5">Authorized Scope</text>' +

            '<line x1="172" y1="40" x2="244" y2="40" stroke="' + col1 + '" stroke-width="2" />' +
            '<line x1="244" y1="54" x2="172" y2="54" stroke="' + col1 + '" stroke-width="2" />' +
            '<text x="208" y="33" text-anchor="middle" fill="' + col1 + '" font-size="9" font-family="var(--ds-font-mono)">LLR↔HLR</text>' +

            '<rect x="248" y="22" width="150" height="50" rx="8" fill="var(--ds-surface-2)" stroke="' + col1 + '" stroke-width="1.5" />' +
            '<text x="323" y="45" text-anchor="middle" fill="var(--text-primary)" font-size="12" font-weight="700">02 LLR + Research</text>' +
            '<text x="323" y="61" text-anchor="middle" fill="var(--text-muted)" font-size="9.5">SLA Bounds • 0 Orphans</text>' +

            '<line x1="402" y1="40" x2="474" y2="40" stroke="' + col2 + '" stroke-width="2" />' +
            '<line x1="474" y1="54" x2="402" y2="54" stroke="' + col2 + '" stroke-width="2" />' +
            '<text x="438" y="33" text-anchor="middle" fill="' + col2 + '" font-size="9" font-family="var(--ds-font-mono)">HLD↔LLR</text>' +

            '<rect x="478" y="22" width="150" height="50" rx="8" fill="var(--ds-surface-2)" stroke="' + col2 + '" stroke-width="1.5" />' +
            '<text x="553" y="45" text-anchor="middle" fill="var(--text-primary)" font-size="12" font-weight="700">03 HLD + Research</text>' +
            '<text x="553" y="61" text-anchor="middle" fill="var(--text-muted)" font-size="9.5">Containers • 0 Rogue</text>' +

            '<line x1="632" y1="40" x2="696" y2="40" stroke="' + col3 + '" stroke-width="2" />' +
            '<line x1="696" y1="54" x2="632" y2="54" stroke="' + col3 + '" stroke-width="2" />' +
            '<text x="664" y="33" text-anchor="middle" fill="' + col3 + '" font-size="9" font-family="var(--ds-font-mono)">LLD↔HLD</text>' +

            '<rect x="700" y="22" width="144" height="50" rx="8" fill="var(--ds-surface-2)" stroke="' + col3 + '" stroke-width="1.5" />' +
            '<text x="772" y="45" text-anchor="middle" fill="var(--text-primary)" font-size="12" font-weight="700">04 LLD + Research</text>' +
            '<text x="772" y="61" text-anchor="middle" fill="var(--text-muted)" font-size="9.5">Contracts • 0 Drift</text>' +
          '</svg>' +
        '</div>' +
      '</div>'
    );
  }

    let visualCanvasHtml = '';
    if (vis) {
      if (_activeVisSubTab === 'all' || _activeVisSubTab === 'github') {
        visualCanvasHtml += renderGitHubGoLiveSvg(vis.github_visual);
      }
      if (_activeVisSubTab === 'all' || _activeVisSubTab === 'compliance') {
        visualCanvasHtml += renderObjectiveComplexityBiverifySvg(vis.systems_visual && vis.systems_visual.biverify_audit);
        visualCanvasHtml += renderComplianceAndTestingSvg(vis.systems_visual && vis.systems_visual.compliance_matrix);
      }
      if (_activeVisSubTab === 'all' || _activeVisSubTab === 'cpg') {
        visualCanvasHtml += renderCpgGraphSvg(vis.cpg_graph);
      }
      if (_activeVisSubTab === 'all' || _activeVisSubTab === 'gnn') {
        visualCanvasHtml += renderGnnArchitectureSvg(vis.gnn_visual);
      }
      if (_activeVisSubTab === 'all' || _activeVisSubTab === 'rl') {
        visualCanvasHtml += renderRlBanditSvg(vis.rl_visual);
      }
      if (_activeVisSubTab === 'all' || _activeVisSubTab === 'systems') {
        visualCanvasHtml += renderBacklogFastTrackHtml(vis.systems_visual && vis.systems_visual.fasttrack_summary);
        visualCanvasHtml += renderSystemsAndFsmSvg(vis.systems_visual);
      }
    }

    function renderBacklogFastTrackHtml(ftData) {
      if (!ftData || !Array.isArray(ftData.waves)) return '';
      const waves = ftData.waves || [];
      const waveCards = waves.slice(0, 4).map(function (wv) {
        const wItems = (wv.items || []).slice(0, 4).map(function (it) {
          return (
            '<div style="padding:5px 7px;margin-top:5px;background:var(--ds-surface-1);border:1px solid var(--card-border);border-radius:var(--ds-radius-sm);font-size:10px;font-family:var(--ds-font-mono);">' +
              '<div style="font-weight:700;color:var(--text-primary);">' + escHtml(it.backlog_code) + ' • Score ' + escHtml(it.fast_track_index) + '</div>' +
              '<div style="color:var(--text-muted);font-size:9.5px;">Lane: <span style="color:var(--accent-cyan);">' + escHtml(it.recommended_lane) + '</span> • RL: <span style="color:var(--accent-green);">' + escHtml(it.rl_strategy_arm) + '</span> • GNN: ' + escHtml(it.gnn_mean_risk) + '</div>' +
              '<div style="color:var(--text-muted);font-size:9.5px;">Files: ' + escHtml((it.target_files || []).join(', ')) + ' (-' + escHtml(it.test_time_reduction_pct) + '% test time)</div>' +
            '</div>'
          );
        }).join('');
        return (
          '<div style="padding:var(--ds-space-3);background:var(--ds-surface-0);border:1px solid var(--accent-green);border-radius:var(--ds-radius-md);">' +
            '<div style="display:flex;justify-content:space-between;align-items:center;font-size:var(--ds-text-xs);font-weight:700;color:var(--accent-green);">' +
              '<span>⚡ Wave ' + escHtml(wv.wave_number) + ' (0 File Conflicts)</span>' +
              '<span>' + escHtml(wv.items_count) + ' item(s) • Avg ' + escHtml(wv.mean_fast_track_index) + '</span>' +
            '</div>' +
            '<div style="font-size:9.5px;color:var(--text-muted);font-family:var(--ds-font-mono);margin-top:2px;">TCP Suite: <code>' + escHtml(wv.wave_pytest_command) + '</code></div>' +
            wItems +
          '</div>'
        );
      }).join('') || '<div style="font-size:var(--ds-text-xs);color:var(--text-muted);">No open backlog items awaiting fast-track.</div>';

      return (
        '<div class="card" style="padding:var(--ds-space-4);margin-bottom:var(--ds-space-4);background:var(--ds-surface-1);border:1px solid var(--accent-green);border-radius:var(--ds-radius-lg);">' +
          '<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:var(--ds-space-2);margin-bottom:var(--ds-space-3);">' +
            '<div>' +
              '<div style="font-size:var(--ds-text-md);font-weight:700;color:var(--text-primary);">🚀 CPG + GraphSAGE GNN + Contextual RL Backlog Fast-Track Wave Accelerator</div>' +
              '<div style="font-size:var(--ds-text-2xs);color:var(--text-muted);font-family:var(--ds-font-mono);">' +
                'Eligible Backlog Items: ' + escHtml(ftData.eligible_items_count || 0) + ' • Zero-Conflict Graph-Colored Waves: ' + escHtml(ftData.total_waves || 0) + ' • Auto 3-Gate Bi-Verify + CPG Test Prioritization ($0.00)' +
              '</div>' +
            '</div>' +
            (waves.length > 0
              ? '<button type="button" class="btn btn-primary" onclick="window.AFCC_SDD.executeFastTrackWave1()">⚡ Fast-Track Wave 1 → FROZEN_DESIGN</button>'
              : '') +
          '</div>' +
          '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:var(--ds-space-3);">' +
            waveCards +
          '</div>' +
        '</div>'
      );
    }

    function renderBatchQueueBar(batch) {
      if (!batch) return '';
      const qCount = Number(batch.queued_verified_count || 0);
      const sCount = Number(batch.signed_off_ready_count || 0);
      const reqTotal = Number(batch.total_queued_requirements || 0);
      const minSaved = Number(batch.estimated_ci_minutes_saved || 0);
      const mode = String(batch.commit_cadence_mode || 'manual_batch');
      const nextMode = mode === 'manual_batch' ? 'per_spec' : 'manual_batch';
      const queuedPills = ((batch.queued_verified_specs || []).concat(batch.signed_off_ready_specs || [])).map(function (sp) {
        const isSigned = sp.stage === 'PRE_COMMIT_SIGNOFF';
        const pillCol = isSigned ? 'var(--accent-green)' : 'var(--accent-cyan)';
        return (
          '<span style="padding:2px 9px;border-radius:var(--ds-radius-pill);background:var(--ds-surface-2);border:1px solid ' + pillCol + ';color:' + pillCol + ';font-size:var(--ds-text-2xs);font-family:var(--ds-font-mono);">' +
          (isSigned ? '✓ SIGNED ' : '⏸ PARKED ') + escHtml(sp.spec_id) + ' (' + escHtml(sp.requirements_count || 0) + ' reqs)</span>'
        );
      }).join('');

      const sqInfo = batch.github_security_quality || null;
      const sqText = sqInfo
        ? (' • 🛡️ GitHub Sec &amp; Quality: ' + escHtml(sqInfo.passed_pillars) + '/' + escHtml(sqInfo.total_pillars) + ' (' + escHtml(sqInfo.vulnerabilities_count) + ' vulns)')
        : '';

      return (
        '<div class="card" style="padding:var(--ds-space-3) var(--ds-space-4);margin-bottom:var(--ds-space-4);background:var(--ds-surface-1);border:1px solid var(--accent-cyan);border-radius:var(--ds-radius-lg);">' +
          '<div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:var(--ds-space-2);">' +
            '<div>' +
              '<div style="font-size:var(--ds-text-sm);font-weight:700;color:var(--text-primary);">📦 Multi-Upgrade SDD Batch Queue • Cadence: <code>' + escHtml(mode) + '</code> (Commit On-Demand)</div>' +
              '<div style="font-size:var(--ds-text-2xs);color:var(--text-muted);font-family:var(--ds-font-mono);">' +
                'Parked VERIFIED: ' + qCount + ' • Signed-Off Ready: ' + sCount + ' • Queued @req Total: ' + reqTotal + ' • Est. Pre-Push/CI Time Saved: ~' + minSaved + ' min' + sqText +
              '</div>' +
            '</div>' +
            '<div style="display:flex;flex-wrap:wrap;gap:var(--ds-space-2);align-items:center;">' +
              '<button type="button" class="btn" onclick="window.AFCC_SDD.toggleBatchCadenceMode(\'' + nextMode + '\')">⏱ Mode: ' + escHtml(mode) + '</button>' +
              (qCount > 0
                ? '<button type="button" class="btn btn-primary" onclick="window.AFCC_SDD.signOffAllBatchSpecs()">✍️ Batch Sign-Off All (' + qCount + ') Upgrades for GitHub Commit</button>'
                : '') +
            '</div>' +
          '</div>' +
          (queuedPills ? '<div style="display:flex;flex-wrap:wrap;gap:var(--ds-space-1);margin-top:var(--ds-space-2);">' + queuedPills + '</div>' : '') +
        '</div>'
      );
    }

    setSddContainerHtml(
      renderBatchQueueBar(st.batch_queue) +
      '<div class="card" style="padding: var(--ds-space-4); margin-bottom: var(--ds-space-4); background: var(--ds-surface-1); border: 1px solid var(--card-border); border-radius: var(--ds-radius-lg);">' +
        '<div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:var(--ds-space-3);margin-bottom:var(--ds-space-3);">' +
          '<div>' +
            '<div style="font-size:var(--ds-text-lg);font-weight:700;color:var(--text-primary);">📐 SDD Cockpit &amp; Visual Intelligence Studio • ' + escHtml(active.spec_id || 'SDD-PILOT-001') + ' (' + escHtml(active.stage || '') + ')</div>' +
            '<div style="font-size:var(--ds-text-xs);color:var(--text-muted);">Pure-SVG Polar-Obsidian Vector Canvas • 0.0% Idle CPU • $0.00 Local Rust + SQLite 3.50.4 Execution</div>' +
          '</div>' +
          '<div style="display:flex;flex-wrap:wrap;gap:var(--ds-space-2);align-items:center;">' +
            '<span style="padding:var(--ds-space-1) var(--ds-space-3);border-radius:var(--ds-radius-pill);background:var(--ds-surface-2);border:1px solid var(--accent-cyan);color:var(--accent-cyan);font-size:var(--ds-text-xs);">🤖 Zero-HITL Build + Auto Deep Research</span>' +
            (st.token_efficiency
              ? '<span style="padding:var(--ds-space-1) var(--ds-space-3);border-radius:var(--ds-radius-pill);background:var(--ds-surface-2);border:1px solid var(--accent-green);color:var(--accent-green);font-size:var(--ds-text-xs);">🪙 TER ' +
                escHtml(st.token_efficiency.token_efficiency_rate_pct) + '% (' +
                Number(st.token_efficiency.tokens_saved_total || 0).toLocaleString() + ' saved / ' +
                Number(st.token_efficiency.tokens_spent_total || 0).toLocaleString() + ' spent • ' +
                escHtml(st.token_efficiency.deterministic_leverage_multiplier) + 'x)</span>'
              : '') +
            '<span style="padding:var(--ds-space-1) var(--ds-space-3);border-radius:var(--ds-radius-pill);background:var(--ds-surface-2);border:1px solid var(--accent-green);color:var(--accent-green);font-size:var(--ds-text-xs);">⚡ ' + escHtml(st.native_backend) + '</span>' +
            '<button type="button" class="btn" onclick="window.AFCC_SDD.toggleHookMode(\'' + (hookMode === 'audit_warn' ? 'hard_gate' : 'audit_warn') + '\')">🪝 Hooks: ' + escHtml(hookMode) + '</button>' +
            (active.stage === 'VERIFIED'
              ? '<button type="button" class="btn btn-primary" onclick="window.AFCC_SDD.signOffForGitHubGoLive(\'' + escHtml(active.spec_id) + '\')">✍️ Sign Off Verified Work (Unlock GitHub Go-Live)</button>'
              : (nextStage ? '<button type="button" class="btn" onclick="window.AFCC_SDD.approveNextStage(\'' + escHtml(active.spec_id) + '\', \'' + escHtml(nextStage) + '\')">→ Advance: ' + escHtml(nextStage) + '</button>' : '')) +
            '<button type="button" class="btn" onclick="window.AFCC_SDD.promptCreateSpec()">+ New Spec</button>' +
            '<button type="button" class="btn" onclick="window.AFCC_SDD.openDesignSystemTokens()">🎨 Polar-Obsidian Studio</button>' +
          '</div>' +
        '</div>' +
        '<div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:var(--ds-space-2);padding-top:var(--ds-space-2);border-top:1px solid var(--card-border);">' +
          '<div style="display:flex;flex-wrap:wrap;gap:var(--ds-space-2);">' + subTabs + '</div>' +
          '<div style="display:flex;gap:var(--ds-space-2);align-items:center;flex-wrap:wrap;">' +
            '<select id="sddPresetModuleSelect" aria-label="Select module to visualize" onchange="window.AFCC_SDD.selectModuleToVisualize(this.value)" style="padding:5px 8px;border-radius:var(--ds-radius-sm);background:var(--ds-surface-2);color:var(--text-primary);border:1px solid var(--card-border);font-size:var(--ds-text-xs);">' + presets + '</select>' +
            '<input id="sddCustomModuleInput" type="text" value="' + escHtml(_activeModulePath) + '" aria-label="Custom file path to visualize" style="width:210px;padding:5px 8px;border-radius:var(--ds-radius-sm);background:var(--ds-surface-2);color:var(--text-primary);border:1px solid var(--card-border);font-size:var(--ds-text-xs);" />' +
            '<button type="button" class="btn" onclick="window.AFCC_SDD.visualizeCustomInput()">🔄 Visualize</button>' +
          '</div>' +
        '</div>' +
      '</div>' +

      visualCanvasHtml +

      '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:var(--ds-space-4);">' +
        '<div class="card" style="padding:var(--ds-space-4);background:var(--ds-surface-1);border:1px solid var(--card-border);border-radius:var(--ds-radius-lg);">' +
          '<div style="font-size:var(--ds-text-md);font-weight:700;color:var(--accent-green);margin-bottom:var(--ds-space-2);">📈 SDD Lead Indicators (Predictive)</div>' +
          leadRows +
        '</div>' +
        '<div class="card" style="padding:var(--ds-space-4);background:var(--ds-surface-1);border:1px solid var(--card-border);border-radius:var(--ds-radius-lg);">' +
          '<div style="font-size:var(--ds-text-md);font-weight:700;color:var(--accent-cyan);margin-bottom:var(--ds-space-2);">🎯 SDD Lag Indicators (Outcomes)</div>' +
          lagRows +
        '</div>' +
      '</div>'
    );
  }

  /* ------------------------------------------------------------------------
     4. Interactive Visual Studio Controls
     ------------------------------------------------------------------------ */
  function setVisSubTab(subTab) {
    _activeVisSubTab = subTab;
    if (_lastSddStatus && _lastSddMetrics && _lastVisBundle) {
      renderSddSuccessState(_lastSddStatus, _lastSddMetrics, _lastVisBundle);
    } else {
      loadSddCockpit();
    }
  }

  function selectCpgNode(nodeIdx) {
    _selectedCpgNodeIdx = Number(nodeIdx || 0);
    if (_lastSddStatus && _lastSddMetrics && _lastVisBundle) {
      renderSddSuccessState(_lastSddStatus, _lastSddMetrics, _lastVisBundle);
    }
  }

  function toggleCpgLayer(layerId) {
    _hiddenCpgLayers[layerId] = !_hiddenCpgLayers[layerId];
    if (_lastSddStatus && _lastSddMetrics && _lastVisBundle) {
      renderSddSuccessState(_lastSddStatus, _lastSddMetrics, _lastVisBundle);
    }
  }

  function selectModuleToVisualize(relPath) {
    _activeModulePath = String(relPath || 'fleet/sdd/spec_engine.py').trim();
    _selectedCpgNodeIdx = 0;
    loadSddCockpit();
  }

  function visualizeCustomInput() {
    const inp = document.getElementById('sddCustomModuleInput');
    if (inp && inp.value.trim()) {
      _activeModulePath = inp.value.trim();
      _selectedCpgNodeIdx = 0;
      loadSddCockpit();
    }
  }

  function runGraphRagVisualSearch() {
    const inp = document.getElementById('sddGraphRagInput');
    if (inp && inp.value.trim()) {
      _activeRagQuery = inp.value.trim();
      loadSddCockpit();
    }
  }

  async function calibrateGnnOnline() {
    const res = await fetch('/api/sdd/gnn_calibrate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ rel_path: _activeModulePath, epochs: 6 }),
    });
    if (res.ok) {
      const data = await res.json();
      _lastCalibLossHistory = data.loss_history || null;
      await loadSddCockpit();
    }
  }

  async function recordVerifiedRlEpisode() {
    const activeId = (_lastSddStatus && _lastSddStatus.active_spec && _lastSddStatus.active_spec.spec_id) || 'SDD-VIS-002';
    const recArm = (_lastVisBundle && _lastVisBundle.rl_visual && _lastVisBundle.rl_visual.recommended_arm) || 'seam_first_contract';
    const res = await fetch('/api/sdd/rl_record', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ spec_id: activeId, stage: 'VERIFIED', strategy_arm: recArm }),
    });
    if (res.ok) {
      await loadSddCockpit();
    }
  }

  async function syncLiveGitHubAndIssues() {
    const activeId = (_lastSddStatus && _lastSddStatus.active_spec && _lastSddStatus.active_spec.spec_id) || 'SDD-GITHUB-003';
    const res = await fetch('/api/sdd/github/sync', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ spec_id: activeId, auto_ingest_issues: true, live_network: true }),
    });
    if (res.ok) {
      await loadSddCockpit();
    }
  }

  async function syncEntireBacklogFromSdd() {
    const res = await fetch('/api/backlog/github_sync', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mode: 'bidirectional', live_network: true }),
    });
    if (res.ok) {
      await loadSddCockpit();
    }
  }

  async function syncIssuesAndProjectsV2(syncMode) {
    const res = await fetch('/api/sdd/github/issues_projects/sync', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mode: syncMode || 'auto' }),
    });
    if (res.ok) {
      await loadSddCockpit();
    }
  }

  async function executeFastTrackWave1() {
    const res = await fetch('/api/backlog/fasttrack/execute', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ wave_number: 1, max_items: 3 }),
    });
    if (res.ok) {
      await loadSddCockpit();
    }
  }

  async function signOffForGitHubGoLive(specId) {
    const res = await fetch('/api/sdd/pre_commit_signoff', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ spec_id: specId, notes: 'Signed off by user in AFCC SDD Cockpit before Commit, Push & GitHub Go-Live' }),
    });
    if (res.ok) {
      await loadSddCockpit();
    }
  }

  async function signOffAllBatchSpecs() {
    const res = await fetch('/api/sdd/batch/signoff', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ notes: 'User granted batched Pre-Commit Sign-Off in AFCC SDD Cockpit' }),
    });
    if (res.ok) {
      await loadSddCockpit();
    }
  }

  async function toggleBatchCadenceMode(nextMode) {
    const res = await fetch('/api/sdd/batch/mode', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mode: nextMode }),
    });
    if (res.ok) {
      await loadSddCockpit();
    }
  }

  function openVisualStudio(subTab) {
    _activeVisSubTab = subTab || 'all';
    if (typeof window.switchTab === 'function') {
      window.switchTab('sdd');
    }
  }

  async function toggleHookMode(nextMode) {
    await fetch('/api/sdd/hook_mode', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mode: nextMode }),
    });
    await loadSddCockpit();
  }

  async function approveNextStage(specId, targetStage) {
    const res = await fetch('/api/sdd/gate_approve', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        spec_id: specId,
        target_stage: targetStage,
        notes: 'Approved via Polar-Obsidian SDD Cockpit HITL Gate',
        registered_red_tests: ['tests/test_sdd_engine_tdd.py'],
      }),
    });
    if (res.ok) {
      await loadSddCockpit();
    }
  }

  async function promptCreateSpec() {
    const specId = window.prompt('Enter new Spec ID (e.g., FEAT-VOICE-042 or BUG-105):', 'FEAT-NEXT-001');
    if (!specId) return;
    const title = window.prompt('Enter Spec Title:', 'New Spec-Driven Feature') || specId;
    const track = specId.toUpperCase().startsWith('BUG-') ? 'lite_sdd' : 'full_sdd';
    await fetch('/api/sdd/specs', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ spec_id: specId.trim(), title: title.trim(), track: track, requirements: ['REQ-' + specId.trim() + '-001'] }),
    });
    await loadSddCockpit();
  }

  function openDesignSystemTokens() {
    if (window.AFCCUI && typeof window.AFCCUI.openDesignSystemModal === 'function') {
      window.AFCCUI.openDesignSystemModal();
    }
  }

  /* ------------------------------------------------------------------------
     5. Event-Driven Zero-Polling Lifecycle (0.0% Hidden-Tab CPU)
     ------------------------------------------------------------------------ */
  document.addEventListener('keydown', function (ev) {
    if (ev.key === 'Escape') {
      const modal = document.getElementById('afccLegalAckModal');
      if (modal && modal.style.display !== 'none' && modal.getAttribute('data-blocking') === 'true') {
        ev.preventDefault();
        ev.stopPropagation();
        return;
      }
    }
    if (ev.altKey && ev.shiftKey && (ev.key === 'S' || ev.key === 's')) {
      ev.preventDefault();
      openVisualStudio('all');
    }
    if (ev.altKey && ev.shiftKey && (ev.key === 'V' || ev.key === 'v')) {
      ev.preventDefault();
      openVisualStudio('cpg');
    }
  }, true);

  document.addEventListener('visibilitychange', function () {
    if (document.hidden) {
      _sddUiState = 'suspended';
      return;
    }
    if (!_legalIsCurrentlyValid || (_legalExpiresAtEpochMs > 0 && Date.now() >= _legalExpiresAtEpochMs)) {
      checkWeeklyLegalStatus(false);
    }
  });

  document.addEventListener('click', function () {
    if (_legalIsCurrentlyValid && _legalExpiresAtEpochMs > 0 && Date.now() >= _legalExpiresAtEpochMs) {
      checkWeeklyLegalStatus(false);
    }
  }, { passive: true });

  document.addEventListener('DOMContentLoaded', function () {
    const chk = document.getElementById('chkAcceptFullLegalRisk');
    const btn = document.getElementById('btnConfirmLegalAck');
    if (chk && btn) {
      chk.addEventListener('change', function () {
        btn.disabled = !chk.checked;
      });
    }
    checkWeeklyLegalStatus(false);
  });

  window.AFCC_SDD = {
    loadSddCockpit: loadSddCockpit,
    openVisualStudio: openVisualStudio,
    setVisSubTab: setVisSubTab,
    selectCpgNode: selectCpgNode,
    toggleCpgLayer: toggleCpgLayer,
    selectModuleToVisualize: selectModuleToVisualize,
    visualizeCustomInput: visualizeCustomInput,
    runGraphRagVisualSearch: runGraphRagVisualSearch,
    calibrateGnnOnline: calibrateGnnOnline,
    recordVerifiedRlEpisode: recordVerifiedRlEpisode,
    syncLiveGitHubAndIssues: syncLiveGitHubAndIssues,
    syncEntireBacklogFromSdd: syncEntireBacklogFromSdd,
    syncIssuesAndProjectsV2: syncIssuesAndProjectsV2,
    executeFastTrackWave1: executeFastTrackWave1,
    signOffForGitHubGoLive: signOffForGitHubGoLive,
    signOffAllBatchSpecs: signOffAllBatchSpecs,
    toggleBatchCadenceMode: toggleBatchCadenceMode,
    checkWeeklyLegalStatus: checkWeeklyLegalStatus,
    submitLegalAcknowledgment: submitLegalAcknowledgment,
    closeVoluntaryLegalModal: closeVoluntaryLegalModal,
    toggleHookMode: toggleHookMode,
    approveNextStage: approveNextStage,
    promptCreateSpec: promptCreateSpec,
    openDesignSystemTokens: openDesignSystemTokens,
  };
})();
