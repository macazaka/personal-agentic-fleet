/**
 * AFCC Skydive Copilot Frontend Controller (OpenAI Skydive Best Practices for Windows).
 * Supports live differential screen preview + SVG vector overlay mirroring,
 * 4 speed profiles, 2-tier safety probe visibility, 1-click HITL approvals,
 * unified Voice+Text directives, and browser-side Double-Escape kill switch.
 */
(function () {
  let _skydivePollTimer = null;
  let _lastEscPressMs = 0;
  let _skydiveState = null;

  function _esc(v) {
    if (typeof escapeHtml === 'function') return escapeHtml(String(v ?? ''));
    return String(v ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function _toast(msg, level) {
    if (typeof showToast === 'function') showToast(msg, level || 'info');
  }

  function _statusColor(status) {
    const s = String(status || '').toUpperCase();
    if (s === 'STREAMING' || s === 'EXECUTING') return '#34d399';
    if (s.includes('TAKEOVER') || s.includes('GUARDRAIL')) return '#fbbf24';
    if (s === 'STOPPED') return '#f87171';
    return '#94a3b8';
  }

  function _riskBadge(risk) {
    const r = String(risk || 'LOW').toUpperCase();
    const palette = {
      LOW: 'background:rgba(16,185,129,0.18);color:#34d399;border:1px solid rgba(16,185,129,0.4);',
      MEDIUM: 'background:rgba(56,189,248,0.18);color:#38bdf8;border:1px solid rgba(56,189,248,0.4);',
      HIGH: 'background:rgba(245,158,11,0.2);color:#fbbf24;border:1px solid rgba(245,158,11,0.45);',
      CRITICAL: 'background:rgba(239,68,68,0.22);color:#f87171;border:1px solid rgba(239,68,68,0.5);',
    };
    const st = palette[r] || palette.LOW;
    return `<span style="${st} font-size:10px; font-weight:700; padding:1px 6px; border-radius:999px;">${_esc(r)}</span>`;
  }

  function _renderOverlaysSvg(overlays, screenW, screenH) {
    const svg = document.getElementById('skydiveOverlaySvg');
    if (!svg) return;
    const sw = Math.max(1, Number(screenW) || 1920);
    const sh = Math.max(1, Number(screenH) || 1080);
    svg.setAttribute('viewBox', `0 0 ${sw} ${sh}`);
    if (!Array.isArray(overlays) || overlays.length === 0) {
      svg.innerHTML = '';
      return;
    }
    svg.innerHTML = overlays.map((ov) => {
      const x = Number(ov.x || 0);
      const y = Number(ov.y || 0);
      const w = Number(ov.width || 220);
      const h = Number(ov.height || 60);
      const col = /^#[0-9a-fA-F]{6}$/.test(String(ov.color || '')) ? ov.color : '#00f2fe';
      const lbl = ov.step_num ? `Step ${ov.step_num}: ${ov.label || ''}` : (ov.label || '');
      const lblY = Math.max(24, y - 10);
      return `
        <g>
          <rect x="${x}" y="${y}" width="${w}" height="${h}" rx="10" fill="rgba(0,242,254,0.08)" stroke="${col}" stroke-width="5"></rect>
          <rect x="${x}" y="${lblY - 22}" width="${Math.min(540, Math.max(140, lbl.length * 11 + 24))}" height="28" rx="6" fill="rgba(15,23,42,0.92)" stroke="${col}" stroke-width="2"></rect>
          <text x="${x + 12}" y="${lblY - 3}" fill="${col}" font-size="18" font-weight="700" font-family="Segoe UI, sans-serif">${_esc(lbl)}</text>
        </g>
      `;
    }).join('');
  }

  function _renderState(data) {
    _skydiveState = data;
    if (!data) return;

    const statusBadge = document.getElementById('skydiveStatusBadge');
    if (statusBadge) {
      statusBadge.textContent = `● ${data.status || 'IDLE'}`;
      statusBadge.style.color = _statusColor(data.status);
    }

    const startBtn = document.getElementById('btnSkydiveStart');
    if (startBtn) {
      startBtn.textContent = data.active ? '🟢 Vision Stream Active' : '▶️ Start Live Vision Stream';
    }

    const kpiFrames = document.getElementById('skydiveKpiFrames');
    if (kpiFrames) {
      const cap = Number(data.frames_captured || 0);
      const skip = Number(data.frames_skipped_unchanged || 0);
      kpiFrames.textContent = `${cap} cap / ${skip} diff-skipped`;
    }
    const kpiActions = document.getElementById('skydiveKpiActions');
    if (kpiActions) {
      kpiActions.textContent = `${data.session_actions_total || 0} / ${data.max_actions_per_session || 50}`;
    }
    const kpiBlocked = document.getElementById('skydiveKpiBlocked');
    if (kpiBlocked) kpiBlocked.textContent = String(data.actions_blocked || 0);
    const kpiTakeovers = document.getElementById('skydiveKpiTakeovers');
    if (kpiTakeovers) kpiTakeovers.textContent = String(data.human_takeover_count || 0);

    // Speed Profiles
    const profGrid = document.getElementById('skydiveProfileGrid');
    if (profGrid && Array.isArray(data.profiles)) {
      profGrid.innerHTML = data.profiles.map((p) => {
        const isAct = p.id === data.profile_id;
        return `
          <button type="button" onclick="SkydiveUI.setProfile('${_esc(p.id)}')" style="text-align:left; padding:10px 12px; border-radius:10px; cursor:pointer; background:${isAct ? 'rgba(0,242,254,0.14)' : 'rgba(15,23,42,0.6)'}; border:1px solid ${isAct ? 'rgba(0,242,254,0.6)' : 'rgba(148,163,184,0.22)'}; color:#f8fafc;">
            <div style="display:flex; justify-content:space-between; align-items:center; gap:6px;">
              <strong style="font-size:12px;">${_esc(p.name)}</strong>
              <span style="font-size:10px; padding:1px 6px; border-radius:999px; background:rgba(168,85,247,0.2); color:#d8b4fe;">${_esc(p.badge)}</span>
            </div>
            <div style="font-size:10.5px; color:var(--text-muted); margin-top:4px; line-height:1.35;">${_esc(p.description)}</div>
          </button>
        `;
      }).join('');
    }

    // Checkboxes & Config fields (only update when not focused)
    const dryChk = document.getElementById('skydiveDryRunChk');
    if (dryChk) dryChk.checked = Boolean(data.dry_run);
    const ovChk = document.getElementById('skydiveNativeOverlayChk');
    if (ovChk) ovChk.checked = Boolean(data.native_overlay);
    const maxActEl = document.getElementById('skydiveMaxActionsInput');
    if (maxActEl && document.activeElement !== maxActEl) maxActEl.value = String(data.max_actions_per_session || 50);
    const denyEl = document.getElementById('skydiveDenylistInput');
    if (denyEl && document.activeElement !== denyEl) denyEl.value = (data.app_denylist || []).join(', ');
    const instEl = document.getElementById('skydiveCustomInstructionsInput');
    if (instEl && document.activeElement !== instEl) instEl.value = data.custom_instructions || '';

    // Live Desktop Vision Frame
    const frame = data.latest_frame || {};
    const imgEl = document.getElementById('skydiveLiveFrameImg');
    const emptyEl = document.getElementById('skydiveFramePlaceholder');
    const fgBadge = document.getElementById('skydiveForegroundBadge');
    if (fgBadge) {
      const fg = frame.foreground_window || {};
      const title = fg.title || fg.process_name || 'No desktop frame captured yet';
      const redTag = frame.redacted ? ' 🛡️ PRIVACY MASKED' : '';
      fgBadge.textContent = `Active Window: ${title.substring(0, 65)}${redTag}`;
    }
    if (imgEl && emptyEl) {
      if (frame.png_b64 && !frame.redacted) {
        imgEl.src = 'data:image/png;base64,' + frame.png_b64;
        imgEl.style.display = 'block';
        emptyEl.style.display = 'none';
      } else {
        imgEl.style.display = 'none';
        emptyEl.style.display = 'flex';
        emptyEl.textContent = frame.redacted
          ? `🛡️ Privacy Redaction Active: ${frame.redaction_reason || 'Sensitive window focused'}`
          : 'Click "Start Live Vision Stream" or "Capture Frame" to stream your Windows desktop (differential 0-token diff engine).';
      }
    }
    _renderOverlaysSvg(data.overlays || [], frame.screen_width || 1920, frame.screen_height || 1080);

    // Pending HITL Queue
    const hitlBox = document.getElementById('skydiveHitlQueue');
    if (hitlBox) {
      const pending = data.pending_hitl || [];
      if (pending.length === 0) {
        hitlBox.innerHTML = '<div style="font-size:11.5px; color:var(--text-muted); padding:8px;">No pending Medium/High-risk actions waiting for approval.</div>';
      } else {
        hitlBox.innerHTML = pending.map((item) => {
          const act = item.action || {};
          const saf = item.safety || {};
          return `
            <div style="display:flex; justify-content:space-between; align-items:center; gap:10px; padding:9px 11px; border-radius:8px; background:rgba(245,158,11,0.08); border:1px solid rgba(245,158,11,0.35); margin-bottom:7px;">
              <div style="min-width:0;">
                <div style="display:flex; align-items:center; gap:6px; flex-wrap:wrap;">
                  ${_riskBadge(saf.risk)}
                  <strong style="font-size:12px; color:#f8fafc;">${_esc(act.type || 'action')}: ${_esc(act.label || act.app || act.keys || act.text || '')}</strong>
                </div>
                <div style="font-size:11px; color:var(--text-muted); margin-top:3px;">${_esc(saf.reason || '')}</div>
              </div>
              <div style="display:flex; gap:6px; flex-shrink:0;">
                <button type="button" class="btn btn-primary" onclick="SkydiveUI.resolveHitl('${_esc(item.id)}', true)" style="padding:4px 10px; font-size:11px;">✅ Approve</button>
                <button type="button" class="btn" onclick="SkydiveUI.resolveHitl('${_esc(item.id)}', false)" style="padding:4px 9px; font-size:11px; border-color:rgba(239,68,68,0.45); color:#fca5a5;">✕ Reject</button>
              </div>
            </div>
          `;
        }).join('');
      }
    }

    // Synchronous Safety Probe & Action History
    const histBox = document.getElementById('skydiveAuditLog');
    if (histBox) {
      const hist = data.action_history || [];
      if (hist.length === 0) {
        histBox.innerHTML = '<div style="font-size:11.5px; color:var(--text-muted); padding:8px;">No Skydive actions recorded yet. Try typing or speaking a directive above.</div>';
      } else {
        histBox.innerHTML = hist.slice(0, 14).map((rec) => {
          const act = rec.action || {};
          const saf = rec.safety || {};
          const detail = (rec.execution && rec.execution.detail) || saf.reason || '';
          const probeMs = saf.probe_ms !== undefined ? `${saf.probe_ms}ms probe` : '';
          return `
            <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; padding:6px 9px; border-bottom:1px solid rgba(148,163,184,0.12); font-size:11.5px;">
              <div style="display:flex; align-items:center; gap:7px; flex-wrap:wrap;">
                ${_riskBadge(saf.risk)}
                <code style="color:#7dd3fc;">${_esc(act.type || 'step')}</code>
                <span style="color:#e2e8f0;">${_esc(detail)}</span>
              </div>
              <div style="display:flex; align-items:center; gap:6px; color:var(--text-muted); font-size:10.5px; flex-shrink:0;">
                <span>${_esc(rec.status || '')}</span>
                ${probeMs ? `<span>• ${_esc(probeMs)}</span>` : ''}
              </div>
            </div>
          `;
        }).join('');
      }
    }
  }

  async function refresh(includeFrame) {
    try {
      const q = includeFrame === false ? '?frame=0' : '?frame=1';
      const res = await fetch('/api/skydive/state' + q);
      const data = await res.json();
      _renderState(data);
    } catch (e) {
      console.error('Skydive state refresh failed:', e);
    }
  }

  function startPolling() {
    stopPolling();
    refresh(true);
    _skydivePollTimer = setInterval(() => {
      if (document.hidden) return;
      const view = document.getElementById('viewSkydive');
      if (!view || view.style.display === 'none') {
        stopPolling();
        return;
      }
      refresh(Boolean(_skydiveState && _skydiveState.active));
    }, 1500);
  }

  function stopPolling() {
    if (_skydivePollTimer) {
      clearInterval(_skydivePollTimer);
      _skydivePollTimer = null;
    }
  }

  async function startStream() {
    try {
      const dryChk = document.getElementById('skydiveDryRunChk');
      const res = await fetch('/api/skydive/start', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ dry_run: dryChk ? dryChk.checked : true }),
      });
      const data = await res.json();
      if (data.state) _renderState(data.state);
      _toast('🪂 Skydive differential vision stream started (Double-Esc to stop anytime)', 'success');
      startPolling();
    } catch (e) {
      _toast('Failed to start Skydive stream: ' + e.message, 'error');
    }
  }

  async function emergencyStop(reason) {
    try {
      await fetch('/api/skydive/stop', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ reason: reason || 'dashboard_stop_button' }),
      });
      _toast('🛑 Skydive Emergency Stop triggered — control returned to you.', 'warning');
      await refresh(false);
    } catch (e) {
      console.error('Skydive stop failed:', e);
    }
  }

  async function captureFrame() {
    try {
      await fetch('/api/skydive/capture', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({}),
      });
      await refresh(true);
    } catch (e) {
      _toast('Frame capture failed: ' + e.message, 'error');
    }
  }

  async function setProfile(profileId) {
    try {
      const res = await fetch('/api/skydive/config', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ profile_id: profileId }),
      });
      const data = await res.json();
      if (data.state) _renderState(data.state);
      _toast(`⚡ Skydive speed profile switched to ${profileId}`, 'info');
    } catch (e) {
      console.error('Profile update failed:', e);
    }
  }

  async function saveConfig() {
    try {
      const dryChk = document.getElementById('skydiveDryRunChk');
      const ovChk = document.getElementById('skydiveNativeOverlayChk');
      const maxActEl = document.getElementById('skydiveMaxActionsInput');
      const denyEl = document.getElementById('skydiveDenylistInput');
      const instEl = document.getElementById('skydiveCustomInstructionsInput');
      const res = await fetch('/api/skydive/config', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          dry_run: dryChk ? dryChk.checked : true,
          native_overlay: ovChk ? ovChk.checked : true,
          max_actions_per_session: maxActEl ? Number(maxActEl.value || 50) : 50,
          app_denylist: denyEl ? denyEl.value : '',
          custom_instructions: instEl ? instEl.value : '',
        }),
      });
      const data = await res.json();
      if (data.state) _renderState(data.state);
      _toast('✅ Skydive guardrails & custom instructions saved', 'success');
    } catch (e) {
      _toast('Failed saving Skydive config: ' + e.message, 'error');
    }
  }

  async function submitDirective(overrideText) {
    const input = document.getElementById('skydiveDirectiveInput');
    const text = String(overrideText !== undefined ? overrideText : (input ? input.value : '')).trim();
    if (!text) return;
    if (input && overrideText === undefined) input.value = '';
    try {
      const res = await fetch('/api/skydive/directive', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ directive: text, source: 'text', redirect: true }),
      });
      const data = await res.json();
      const hitlCnt = Number(data.pending_hitl_count || 0);
      if (data.status === 'stopped') {
        _toast('🛑 Skydive stopped by directive.', 'warning');
      } else if (hitlCnt > 0) {
        _toast(`🛡️ Safety Stack queued ${hitlCnt} action(s) for your 1-click HITL approval.`, 'info');
      } else {
        _toast(`🪂 Skydive processed directive (${data.planner_tier || 'OK'})`, 'success');
      }
      await refresh(true);
    } catch (e) {
      _toast('Directive error: ' + e.message, 'error');
    }
  }

  async function triggerSampleOverlay() {
    try {
      await fetch('/api/skydive/overlay', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          x: 260,
          y: 180,
          width: 340,
          height: 76,
          step_num: 1,
          label: 'Skydive Interactive Visual Pointer',
          color: '#00f2fe',
          ttl_sec: 10,
        }),
      });
      _toast('🎯 Visual overlay projected on screen (click-through, auto-clears in 10s)', 'info');
      await refresh(true);
    } catch (e) {
      console.error('Overlay error:', e);
    }
  }

  async function clearOverlays() {
    try {
      await fetch('/api/skydive/overlay', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ clear: true }),
      });
      await refresh(true);
    } catch (e) {
      console.error('Clear overlays error:', e);
    }
  }

  async function resolveHitl(itemId, approve) {
    try {
      const res = await fetch('/api/skydive/hitl', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: itemId, approve: Boolean(approve) }),
      });
      const data = await res.json();
      _toast(approve ? `✅ Approved & executed (${data.status})` : '❌ Action rejected', approve ? 'success' : 'info');
      await refresh(true);
    } catch (e) {
      _toast('HITL action failed: ' + e.message, 'error');
    }
  }

  // Global Double-Escape Kill Switch inside the AFCC Browser UI
  if (typeof window !== 'undefined') {
    window.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape') {
        const now = Date.now();
        if (now - _lastEscPressMs <= 1000 && _skydiveState && _skydiveState.active) {
          _lastEscPressMs = 0;
          emergencyStop('browser_double_escape');
        } else {
          _lastEscPressMs = now;
        }
      }
    });
  }

  window.SkydiveUI = {
    refresh,
    startPolling,
    stopPolling,
    startStream,
    emergencyStop,
    captureFrame,
    setProfile,
    saveConfig,
    submitDirective,
    triggerSampleOverlay,
    clearOverlays,
    resolveHitl,
  };
})();
