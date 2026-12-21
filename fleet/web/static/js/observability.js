/**
 * Fleet Brain Observability Dashboard Engine (Zero External Dependencies, Lazy-Rendered SVG Charts)
 * Renders only when #viewObservability is active (0% background CPU when hidden).
 * Features:
 *  - Daily Refreshed Executive Digest & Idle Resource Guard
 *  - Feature / Agent Selector across all built-in + auto-discovered custom agents
 *  - SVG Chart 1: Step-to-Step Hop Latency Waterfall (P50 / P95 / % Share / SLO Breaches)
 *  - SVG Chart 2: Lead vs. Lag Dual-Series Time Trend Overlay
 *  - SVG Chart 3: P50 / P95 / P99 Latency & SLO Burn Bars
 *  - 5-Gate Correlation-to-Causation Proof Board (Verified Causations vs. Rejected Spurious)
 *  - Objective 4-Level Criticality Matrix (L1-L4), Overnight Upgrade Ledger & L4 Owner Decision Queue
 */

(function () {
  const ObsState = {
    overview: null,
    activeFeatureId: 'mahadev_voice',
    featureData: null,
    loading: false,
    eventsSeverityFilter: 'ALL',
    eventsOpenOnly: false,
    lastCustomHypResult: null,
  };

  function _esc(s) {
    if (typeof escapeHtml === 'function') return escapeHtml(String(s == null ? '' : s));
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function _critColor(level) {
    const m = { L1: '#34d399', L2: '#38bdf8', L3: '#fbbf24', L4: '#fb7185' };
    return m[level] || '#94a3b8';
  }

  function _statusBadge(status) {
    const map = {
      AUTO_UPGRADED_OVERNIGHT: { bg: 'rgba(16,185,129,0.18)', fg: '#34d399', lbl: '🌙 Upgraded Overnight' },
      OWNER_APPROVED_APPLIED: { bg: 'rgba(16,185,129,0.18)', fg: '#34d399', lbl: '✅ Owner Approved' },
      QUEUED_FOR_OVERNIGHT_UPGRADE: { bg: 'rgba(56,189,248,0.16)', fg: '#38bdf8', lbl: '⏳ Queued Overnight' },
      AWAITING_OWNER_DECISION: { bg: 'rgba(244,63,94,0.2)', fg: '#fb7185', lbl: '🛑 Awaiting Your Decision' },
      OWNER_DEFERRED: { bg: 'rgba(245,158,11,0.16)', fg: '#fbbf24', lbl: '⏸ Deferred' },
      OWNER_REJECTED: { bg: 'rgba(148,163,184,0.16)', fg: '#94a3b8', lbl: '✕ Rejected' },
      REJECTED_SPURIOUS: { bg: 'rgba(148,163,184,0.16)', fg: '#cbd5e1', lbl: '🛡️ Spurious Rejected' },
    };
    const st = map[status] || { bg: 'rgba(148,163,184,0.14)', fg: '#cbd5e1', lbl: status || 'OPEN' };
    return `<span class="badge" style="background:${st.bg}; color:${st.fg}; border:1px solid ${st.fg}44; font-size:10px; padding:2px 7px;">${_esc(st.lbl)}</span>`;
  }

  async function fetchObservabilityDashboard(forceRefresh = false, preserveStatusText = false) {
    if (ObsState.loading) return;
    ObsState.loading = true;
    const statusBanner = document.getElementById('obsActionStatusText');
    if (statusBanner && forceRefresh && !preserveStatusText) {
      statusBanner.textContent = '⏳ Refreshing daily observability snapshot...';
    }
    try {
      const ovRes = await fetch(`/api/observability/overview${forceRefresh ? '?refresh=1' : ''}`);
      if (!ovRes.ok) throw new Error(`HTTP ${ovRes.status}`);
      ObsState.overview = await ovRes.json();

      const feats = (ObsState.overview && Array.isArray(ObsState.overview.features)) ? ObsState.overview.features : [];
      if (feats.length > 0 && !feats.some(f => f.feature_id === ObsState.activeFeatureId)) {
        ObsState.activeFeatureId = feats[0].feature_id;
      }

      renderObservabilityOverview();
      await selectObservabilityFeature(ObsState.activeFeatureId);
      if (statusBanner && !preserveStatusText) {
        const dt = ObsState.overview.digest_date || '';
        const cacheTag = ObsState.overview.served_from_daily_cache ? 'Daily Snapshot Cache' : 'Freshly Refreshed';
        statusBanner.textContent = `✅ Daily Digest ${dt} (${cacheTag})`;
      }
    } catch (err) {
      if (statusBanner) statusBanner.textContent = `⚠️ Observability load error: ${err.message}`;
    } finally {
      ObsState.loading = false;
    }
  }

  async function selectObservabilityFeature(featureId) {
    if (!featureId) return;
    ObsState.activeFeatureId = featureId;
    renderFeatureSelectorPills();
    try {
      const res = await fetch(`/api/observability/feature?feature_id=${encodeURIComponent(featureId)}`);
      if (!res.ok) return;
      ObsState.featureData = await res.json();
      renderStepHopWaterfallChart();
      renderLeadVsLagTrendChart();
      renderPercentileSloChart();
    } catch (e) {
      console.warn('Feature charts fetch warning:', e);
    }
  }

  function renderObservabilityOverview() {
    const ov = ObsState.overview;
    if (!ov) return;
    const kpis = ov.kpis || {};
    const idle = ov.idle_guard || {};
    const cfg = ov.config || {};
    const buf = ov.buffer_stats || {};

    const digestBadge = document.getElementById('obsDailyDigestDateBadge');
    if (digestBadge) {
      digestBadge.textContent = `📅 Daily Digest: ${ov.digest_date || '--'} • Refreshed ${(ov.refreshed_at || '').slice(11, 16) || 'Today'}`;
    }
    const idleBadge = document.getElementById('obsIdleGuardBadge');
    if (idleBadge) {
      idleBadge.textContent = idle.idle
        ? `🟢 Laptop Idle Guard: Ready (CPU ${idle.cpu_pct || 0}% • RAM ${idle.ram_pct || 0}%)`
        : `🟡 Busy Guard Active (CPU ${idle.cpu_pct || 0}% • RAM ${idle.ram_pct || 0}% — Heavy Scans Deferred)`;
      idleBadge.style.color = idle.idle ? '#34d399' : '#fbbf24';
      idleBadge.style.borderColor = idle.idle ? 'rgba(16,185,129,0.4)' : 'rgba(245,158,11,0.45)';
    }

    const sleepStart = document.getElementById('obsSleepStartHour');
    const sleepEnd = document.getElementById('obsSleepEndHour');
    const autoToggle = document.getElementById('obsAutoUpgradeToggle');
    if (sleepStart) sleepStart.value = String(cfg.sleep_start_hour ?? 1);
    if (sleepEnd) sleepEnd.value = String(cfg.sleep_end_hour ?? 5);
    if (autoToggle) autoToggle.checked = cfg.auto_upgrade_overnight !== false;

    const kpiGrid = document.getElementById('obsKpiSummaryGrid');
    if (kpiGrid) {
      const openAlerts = Number(kpis.open_alerts_warnings ?? 0);
      const openCrit = Number(kpis.open_critical_alerts ?? 0);
      const hypCount = Number(kpis.hypotheses_tracked ?? (Array.isArray(ov.hypothesis_board) ? ov.hypothesis_board.length : 0));
      const leadTotal = Number(kpis.lead_metrics_total ?? 0);
      const lagTotal = Number(kpis.lag_metrics_total ?? 0);
      const tef = ov.token_efficiency || {};
      const tSaved = Number(tef.tokens_saved_total ?? 0);
      const tSpent = Number(tef.tokens_spent_total ?? 0);
      const terPct = Number(tef.token_efficiency_rate_pct ?? 100);
      const derPct = Number(tef.deterministic_execution_ratio_pct ?? 100);
      const dlmVal = Number(tef.deterministic_leverage_multiplier ?? 1);
      const tpmoVal = Number(tef.tokens_per_outcome ?? 0);
      const cards = [
        { lbl: 'Tokens Saved (Deterministic)', val: tSaved.toLocaleString(), sub: `TER ${terPct}% · DER ${derPct}% · Grade ${tef.efficiency_grade || 'A+'}`, color: '#34d399' },
        { lbl: 'Tokens Spent (PAF LLM)', val: tSpent.toLocaleString(), sub: `${dlmVal}x Leverage · ${tpmoVal} tok/outcome`, color: '#38bdf8' },
        { lbl: 'Monitored Features & Agents', val: kpis.monitored_features ?? 0, sub: `${leadTotal} Lead · ${lagTotal} Lag · ${kpis.total_samples_stored ?? 0} samples`, color: '#38bdf8' },
        { lbl: 'Open Alerts & Warnings', val: openAlerts, sub: openCrit > 0 ? `${openCrit} critical/alert threshold(s) active` : 'All fleet thresholds within SLA', color: openCrit > 0 ? '#fb7185' : (openAlerts > 0 ? '#fbbf24' : '#34d399') },
        { lbl: 'Verified Causal Issues', val: kpis.verified_causal_issues ?? 0, sub: `${hypCount} fleet hypotheses tested (5-gate)`, color: '#fbbf24' },
        { lbl: 'Spurious Correlations Rejected', val: kpis.spurious_correlations_rejected ?? 0, sub: 'Blocked confounded / non-causal noise', color: '#a78bfa' },
        { lbl: 'Overnight Upgrades Delivered', val: kpis.overnight_upgrades_delivered ?? 0, sub: `Sleep window ${String(cfg.sleep_start_hour ?? 1).padStart(2, '0')}:00–${String(cfg.sleep_end_hour ?? 5).padStart(2, '0')}:00`, color: '#34d399' },
        { lbl: 'L4 Decisions Awaiting You', val: kpis.l4_owner_decisions_pending ?? 0, sub: `Buffer ${buf.estimated_ram_kb ?? 0} KB (${buf.buffered_pending ?? 0}/${buf.buffer_max ?? 512})`, color: (kpis.l4_owner_decisions_pending || 0) > 0 ? '#fb7185' : '#22d3ee' },
      ];
      kpiGrid.innerHTML = cards.map(c => `
        <div class="ds-card" style="padding: 12px 14px; border-radius: 10px; background: rgba(15,23,42,0.7); border: 1px solid rgba(148,163,184,0.18);">
          <div style="font-size: 11px; color: var(--text-muted); margin-bottom: 4px;">${_esc(c.lbl)}</div>
          <div style="font-size: 22px; font-weight: 800; color: ${c.color}; font-variant-numeric: tabular-nums;">${_esc(c.val)}</div>
          <div style="font-size: 10.5px; color: var(--text-muted); margin-top: 3px;">${_esc(c.sub)}</div>
        </div>
      `).join('');
    }

    renderFleetEventsConsole();
    renderLeadLagScorecard();
    renderFeatureSelectorPills();
    renderL4OwnerDecisionQueue();
    renderCausationProofBoard();
    populateHypothesisSelectors();
    renderHypothesisBoard();
    renderCriticalityRubricMatrix();
    renderOvernightUpgradeLedger();
  }

  function _severityStyle(sev) {
    const s = String(sev || 'INFO').toUpperCase();
    if (s === 'CRITICAL') return { bg: 'rgba(244,63,94,0.22)', fg: '#fb7185', icon: '🔴' };
    if (s === 'ALERT') return { bg: 'rgba(249,115,22,0.2)', fg: '#fb923c', icon: '🟠' };
    if (s === 'WARNING') return { bg: 'rgba(251,191,36,0.18)', fg: '#fbbf24', icon: '🟡' };
    return { bg: 'rgba(56,189,248,0.14)', fg: '#38bdf8', icon: '🔵' };
  }

  function renderFleetEventsConsole() {
    const el = document.getElementById('obsFleetEventsConsole');
    const sumWrap = document.getElementById('obsFleetEventsSummaryBadges');
    const ov = ObsState.overview;
    if (!el || !ov) return;

    const sum = ov.fleet_events_summary || {};
    if (sumWrap) {
      sumWrap.innerHTML = [
        { lbl: `CRIT: ${sum.open_critical || 0}`, col: (sum.open_critical || 0) > 0 ? '#fb7185' : '#64748b' },
        { lbl: `ALERT: ${sum.open_alert || 0}`, col: (sum.open_alert || 0) > 0 ? '#fb923c' : '#64748b' },
        { lbl: `WARN: ${sum.open_warning || 0}`, col: (sum.open_warning || 0) > 0 ? '#fbbf24' : '#64748b' },
        { lbl: `TOTAL: ${sum.total || 0}`, col: '#94a3b8' },
      ].map(b => `<span class="badge" style="font-size:9.5px; padding:1px 6px; background:rgba(15,23,42,0.7); color:${b.col}; border:1px solid ${b.col}44;">${_esc(b.lbl)}</span>`).join('');
    }

    const filterBtns = document.querySelectorAll('#obsEventsFilterBar button[data-obs-sev]');
    filterBtns.forEach(btn => {
      const isAct = btn.getAttribute('data-obs-sev') === ObsState.eventsSeverityFilter;
      btn.classList.toggle('btn-primary', isAct);
    });

    const rawEvents = Array.isArray(ov.fleet_events) ? ov.fleet_events : [];
    const filtered = rawEvents.filter(ev => {
      const evStatus = String(ev.status || 'OPEN').toUpperCase();
      if (ObsState.eventsOpenOnly && evStatus === 'RESOLVED') return false;
      if (ObsState.eventsSeverityFilter !== 'ALL' && String(ev.severity || '').toUpperCase() !== ObsState.eventsSeverityFilter) {
        return false;
      }
      return true;
    });

    if (filtered.length === 0) {
      el.innerHTML = `<div style="padding:12px; border-radius:8px; background:rgba(16,185,129,0.08); border:1px solid rgba(16,185,129,0.25); color:#34d399; font-size:12px;">✅ No matching fleet events or threshold breaches in this view. Click <strong>"🔍 Evaluate Thresholds Now"</strong> to run a fresh fleet-wide threshold check.</div>`;
      return;
    }

    el.innerHTML = filtered.map(ev => {
      const st = _severityStyle(ev.severity);
      const evStatus = String(ev.status || 'OPEN').toUpperCase();
      const isResolved = evStatus === 'RESOLVED';
      const isAcked = evStatus === 'ACKNOWLEDGED';
      const tsStr = String(ev.last_seen_at || ev.first_seen_at || '').slice(0, 19).replace('T', ' ');
      const occ = Number(ev.occurrence_count || 1);
      const occTag = occ > 1 ? `<span class="badge" style="font-size:9px; background:rgba(148,163,184,0.16); color:#e2e8f0;">×${occ}</span>` : '';
      const stateTag = isResolved
        ? `<span class="badge" style="font-size:9.5px; background:rgba(16,185,129,0.14); color:#34d399;">✅ Resolved</span>`
        : (isAcked
          ? `<span class="badge" style="font-size:9.5px; background:rgba(56,189,248,0.14); color:#7dd3fc;">✓ Acked</span>`
          : `<span class="badge" style="font-size:9.5px; background:rgba(244,63,94,0.16); color:#fda4af;">● Open</span>`);
      const threshNote = (ev.metric_key && ev.threshold_value != null)
        ? `<span style="font-family:monospace; font-size:10px; color:#cbd5e1; margin-left:6px;">${_esc(ev.metric_key)}=${_esc(ev.metric_value)} (thresh ${_esc(ev.threshold_value)})</span>`
        : '';
      const actions = isResolved ? '' : `
        <div style="display:flex; gap:4px; flex-shrink:0;">
          ${!isAcked ? `<button type="button" class="btn" style="font-size:10px; padding:2px 7px;" onclick="window.ObservabilityUI.resolveEvent('${_esc(ev.event_id)}','ack')">✓ Ack</button>` : ''}
          <button type="button" class="btn" style="font-size:10px; padding:2px 7px; border-color:rgba(16,185,129,0.4); color:#34d399;" onclick="window.ObservabilityUI.resolveEvent('${_esc(ev.event_id)}','resolve')">✅ Resolve</button>
        </div>
      `;
      return `
        <div style="padding:8px 11px; border-radius:8px; background:rgba(2,6,23,0.48); border:1px solid ${isResolved ? 'rgba(148,163,184,0.14)' : st.fg + '44'}; margin-bottom:6px; opacity:${isResolved ? '0.68' : '1'};">
          <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:8px; flex-wrap:wrap;">
            <div style="flex:1; min-width:220px;">
              <div style="display:flex; align-items:center; gap:6px; flex-wrap:wrap; margin-bottom:3px;">
                <span class="badge" style="background:${st.bg}; color:${st.fg}; font-size:9.5px; font-weight:800;">${st.icon} ${_esc(ev.severity)}</span>
                <span class="badge" style="background:rgba(148,163,184,0.12); color:#cbd5e1; font-size:9.5px;">${_esc(ev.feature_id)}</span>
                <span style="font-size:10px; color:var(--text-muted); font-family:monospace;">${_esc(ev.agent_id || ev.feature_id)}/${_esc(ev.event_type || 'event')}</span>
                ${stateTag}
                ${occTag}
                ${threshNote}
              </div>
              <div style="font-size:12px; font-weight:700; color:#f8fafc;">${_esc(ev.title)}</div>
              <div style="font-size:11px; color:#cbd5e1; margin-top:2px;">${_esc(ev.message)}</div>
              <div style="font-size:9.5px; color:#64748b; margin-top:2px; font-family:monospace;">${_esc(tsStr)}</div>
            </div>
            ${actions}
          </div>
        </div>
      `;
    }).join('');
  }

  function renderLeadLagScorecard() {
    const el = document.getElementById('obsLeadLagScorecardContainer');
    const ov = ObsState.overview;
    if (!el || !ov) return;
    const rows = Array.isArray(ov.lead_lag_scorecard) ? ov.lead_lag_scorecard : [];
    if (rows.length === 0) {
      el.innerHTML = `<div style="color:var(--text-muted); font-size:12px; padding:10px;">Click <strong>"🔄 Refresh Daily Digest"</strong> to populate the Fleet-Wide Lead &amp; Lag Scorecard.</div>`;
      return;
    }

    const badgeForLead = (m) => {
      const col = m.status === 'CRIT' ? '#fb7185' : (m.status === 'WARN' ? '#fbbf24' : (m.status === 'OK' ? '#34d399' : '#64748b'));
      const valTxt = m.latest == null ? '—' : `${m.latest}${m.unit || ''}`;
      return `<span class="badge" title="${_esc(m.label)} · Warn ${m.warn}${_esc(m.unit || '')} · Crit ${m.crit}${_esc(m.unit || '')}" style="background:${col}18; color:${col}; border:1px solid ${col}44; font-size:9.5px; margin:2px 3px 2px 0; display:inline-block;">${_esc(m.label)}: <strong>${_esc(valTxt)}</strong></span>`;
    };

    const badgeForLag = (m) => {
      const col = m.status === 'BREACH' ? '#fb7185' : (m.status === 'OK' ? '#38bdf8' : '#64748b');
      const valTxt = m.latest == null ? '—' : `${m.latest}${m.unit || ''}`;
      const sloCmp = m.higher_is_better ? `≥${m.slo}` : `≤${m.slo}`;
      return `<span class="badge" title="${_esc(m.label)} · SLO ${sloCmp}${_esc(m.unit || '')}" style="background:${col}18; color:${col}; border:1px solid ${col}44; font-size:9.5px; margin:2px 3px 2px 0; display:inline-block;">${_esc(m.label)}: <strong>${_esc(valTxt)}</strong> <span style="opacity:0.75;">(${_esc(sloCmp)})</span></span>`;
    };

    el.innerHTML = `
      <table style="width:100%; border-collapse:collapse; font-size:11.5px;">
        <thead>
          <tr style="border-bottom:1px solid rgba(148,163,184,0.22); text-align:left; color:var(--text-muted); font-size:10.5px;">
            <th style="padding:7px 8px;">Agent / Feature</th>
            <th style="padding:7px 8px;">Health</th>
            <th style="padding:7px 8px;">Lead Indicators (Early Warning X)</th>
            <th style="padding:7px 8px;">Lag Outcomes (User SLO Y)</th>
            <th style="padding:7px 8px;">Open Alerts</th>
          </tr>
        </thead>
        <tbody>
          ${rows.map(r => {
            const hCol = r.overall_status === 'CRITICAL' ? '#fb7185' : (r.overall_status === 'DEGRADED' ? '#fbbf24' : '#34d399');
            const openCnt = (r.open_events?.critical || 0) + (r.open_events?.alert || 0) + (r.open_events?.warning || 0);
            return `
              <tr onclick="window.ObservabilityUI.selectFeature('${_esc(r.feature_id)}')" style="cursor:pointer; border-bottom:1px solid rgba(148,163,184,0.1); transition:background 0.15s;" onmouseover="this.style.background='rgba(56,189,248,0.08)'" onmouseout="this.style.background='transparent'">
                <td style="padding:8px; white-space:nowrap;">
                  <strong style="color:#f8fafc;">${_esc(r.icon)} ${_esc(r.name)}</strong>
                  <div style="font-size:9.5px; color:var(--text-muted);">${_esc(r.category)}</div>
                </td>
                <td style="padding:8px; white-space:nowrap;">
                  <span class="badge" style="background:${hCol}20; color:${hCol}; border:1px solid ${hCol}55; font-weight:800; font-size:10.5px;">${r.health_score}/100 · ${_esc(r.overall_status)}</span>
                </td>
                <td style="padding:8px;">${(r.lead_metrics || []).map(badgeForLead).join('') || '<span style="color:var(--text-muted);">—</span>'}</td>
                <td style="padding:8px;">${(r.lag_metrics || []).map(badgeForLag).join('') || '<span style="color:var(--text-muted);">—</span>'}</td>
                <td style="padding:8px; text-align:center; font-family:monospace; color:${openCnt > 0 ? '#fb7185' : '#34d399'}; font-weight:700;">${openCnt}</td>
              </tr>
            `;
          }).join('')}
        </tbody>
      </table>
    `;
  }

  function populateHypothesisSelectors() {
    const featSel = document.getElementById('obsHypFeatureSelect');
    const ov = ObsState.overview;
    if (!featSel || !ov || !Array.isArray(ov.features)) return;
    const prevVal = featSel.value;
    featSel.innerHTML = ov.features.map(f => `<option value="${_esc(f.feature_id)}">${_esc(f.icon || '🔭')} ${_esc(f.name)}</option>`).join('');
    if (prevVal && ov.features.some(f => f.feature_id === prevVal)) {
      featSel.value = prevVal;
    } else if (ObsState.activeFeatureId && ov.features.some(f => f.feature_id === ObsState.activeFeatureId)) {
      featSel.value = ObsState.activeFeatureId;
    }
    syncHypothesisMetricSelectors();
  }

  function syncHypothesisMetricSelectors() {
    const featSel = document.getElementById('obsHypFeatureSelect');
    const leadSel = document.getElementById('obsHypLeadSelect');
    const lagSel = document.getElementById('obsHypLagSelect');
    const ov = ObsState.overview;
    if (!featSel || !leadSel || !lagSel || !ov) return;
    const fid = featSel.value;
    const scRow = (ov.lead_lag_scorecard || []).find(r => r.feature_id === fid);
    const featRow = (ov.features || []).find(f => f.feature_id === fid);
    const leads = (scRow && Array.isArray(scRow.lead_metrics) && scRow.lead_metrics.length)
      ? scRow.lead_metrics
      : ((featRow && Array.isArray(featRow.lead_metrics)) ? featRow.lead_metrics : []);
    const lags = (scRow && Array.isArray(scRow.lag_metrics) && scRow.lag_metrics.length)
      ? scRow.lag_metrics
      : ((featRow && Array.isArray(featRow.lag_metrics)) ? featRow.lag_metrics : []);
    leadSel.innerHTML = leads.map(m => `<option value="${_esc(m.key)}">${_esc(m.label || m.key)}</option>`).join('') || '<option value="">No lead metrics</option>';
    lagSel.innerHTML = lags.map(m => `<option value="${_esc(m.key)}">${_esc(m.label || m.key)}</option>`).join('') || '<option value="">No lag metrics</option>';
  }

  function _gatePillsHtml(gates) {
    const g = gates || {};
    const list = [
      { k: 'gate1_statistical_association', lbl: 'G1: r & p<0.05' },
      { k: 'gate2_temporal_precedence', lbl: 'G2: Lead→Lag Δt' },
      { k: 'gate3_confounder_control', lbl: 'G3: Partial r|CPU' },
      { k: 'gate4_structural_mechanism', lbl: 'G4: DAG Edge' },
      { k: 'gate5_dose_response', lbl: "G5: Cohen's d" },
    ];
    return list.map(item => {
      const ok = Boolean(g[item.k]);
      return `<span class="badge" style="font-size:9.5px; padding:1px 6px; margin-right:4px; background:${ok ? 'rgba(16,185,129,0.16)' : 'rgba(244,63,94,0.14)'}; color:${ok ? '#34d399' : '#fda4af'}; border:1px solid ${ok ? 'rgba(16,185,129,0.35)' : 'rgba(244,63,94,0.3)'};">${ok ? '✓' : '✕'} ${item.lbl}</span>`;
    }).join('');
  }

  function renderHypothesisBoard() {
    const el = document.getElementById('obsHypothesisBoardContainer');
    const ov = ObsState.overview;
    if (!el || !ov) return;
    const board = Array.isArray(ov.hypothesis_board) ? ov.hypothesis_board : [];
    if (board.length === 0) {
      el.innerHTML = `<div style="color:var(--text-muted); font-size:12px; padding:10px;">No hypotheses tracked yet.</div>`;
      return;
    }

    el.innerHTML = `
      <table style="width:100%; border-collapse:collapse; font-size:11px;">
        <thead>
          <tr style="border-bottom:1px solid rgba(148,163,184,0.22); text-align:left; color:var(--text-muted); font-size:10px;">
            <th style="padding:7px 8px;">Agent &amp; Hypothesis (Lead → Lag)</th>
            <th style="padding:7px 8px;">Correlation &amp; Causal Stats</th>
            <th style="padding:7px 8px;">5-Gate Proof</th>
            <th style="padding:7px 8px;">Verdict</th>
            <th style="padding:7px 8px;">Improvement Action</th>
          </tr>
        </thead>
        <tbody>
          ${board.map((h, idx) => {
            const vCol = h.verdict === 'VERIFIED_CAUSAL' ? '#34d399' : (h.verdict === 'COLLECTING_SAMPLES' ? '#38bdf8' : '#94a3b8');
            return `
              <tr style="border-bottom:1px solid rgba(148,163,184,0.1);">
                <td style="padding:8px; max-width:290px;">
                  <div style="font-weight:700; color:#f8fafc;">${_esc(h.feature_icon)} ${_esc(h.feature_name)}</div>
                  <div style="color:#e2e8f0; margin-top:2px;">${_esc(h.hypothesis_statement)}</div>
                  <div style="font-size:9.5px; color:var(--text-muted); font-family:monospace; margin-top:2px;">${_esc(h.lead_metric)} → ${_esc(h.lag_metric)} (n=${h.sample_count})</div>
                </td>
                <td style="padding:8px; font-family:monospace; font-size:10px; color:#cbd5e1; white-space:nowrap;">
                  <div>r=${h.pearson_r} · r_fwd=${h.r_forward_lag1} · r_rev=${h.r_reverse_lag1}</div>
                  <div>partial r|CPU=${h.partial_r_controlled} · d=${h.cohens_d} · p=${h.p_value}</div>
                </td>
                <td style="padding:8px;">${_gatePillsHtml(h.gates)}</td>
                <td style="padding:8px; white-space:nowrap;">
                  <span class="badge" style="background:${vCol}20; color:${vCol}; border:1px solid ${vCol}44; font-weight:800; font-size:9.5px;">${_esc(h.verdict)}</span>
                  <div style="font-size:9.5px; color:var(--text-muted); margin-top:2px;">Conf ${h.causal_confidence_pct}% · ${_esc(h.criticality_level)}</div>
                </td>
                <td style="padding:8px; white-space:nowrap;">
                  <button type="button" class="btn" style="font-size:10px; padding:3px 8px; border-color:rgba(168,85,247,0.45); color:#d8b4fe;" onclick="window.ObservabilityUI.promoteBoardHypothesis(${idx})">📌 Promote to Backlog</button>
                </td>
              </tr>
            `;
          }).join('')}
        </tbody>
      </table>
    `;
  }

  async function runCustomHypothesisTest() {
    const fid = document.getElementById('obsHypFeatureSelect')?.value || '';
    const leadK = document.getElementById('obsHypLeadSelect')?.value || '';
    const lagK = document.getElementById('obsHypLagSelect')?.value || '';
    const signVal = parseInt(document.getElementById('obsHypDirectionSelect')?.value || '1', 10);
    const outEl = document.getElementById('obsCustomHypothesisResult');
    if (!fid || !leadK || !lagK) {
      if (outEl) outEl.innerHTML = `<div style="color:#fbbf24; font-size:11.5px;">Select a feature, lead metric, and lag metric first.</div>`;
      return;
    }
    if (outEl) outEl.innerHTML = `<div style="color:#7dd3fc; font-size:11.5px;">⏳ Running 5-Gate Causal Proof for ${_esc(leadK)} → ${_esc(lagK)}...</div>`;
    try {
      const res = await fetch('/api/observability/hypothesis/test', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ feature_id: fid, lead_metric: leadK, lag_metric: lagK, expected_sign: signVal }),
      });
      const data = await res.json();
      if (!res.ok || data.status !== 'ok') throw new Error(data.message || `HTTP ${res.status}`);
      ObsState.lastCustomHypResult = data;
      const p = data.proof || {};
      const vCol = p.is_causal ? '#34d399' : (p.verdict === 'INSUFFICIENT_DATA' ? '#38bdf8' : '#fbbf24');
      if (outEl) {
        outEl.innerHTML = `
          <div style="padding:10px 12px; border-radius:8px; background:rgba(2,6,23,0.65); border:1px solid ${vCol}55;">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:6px;">
              <div>
                <span class="badge" style="background:${vCol}22; color:${vCol}; font-weight:800; font-size:10.5px;">${_esc(p.verdict)} · Conf ${p.causal_confidence_pct ?? 0}%</span>
                <strong style="color:#f8fafc; font-size:12px; margin-left:6px;">${_esc(data.hypothesis_statement)}</strong>
              </div>
              <button type="button" class="btn btn-primary" style="font-size:10.5px; padding:3px 10px;" onclick="window.ObservabilityUI.promoteCustomHypothesis()">📌 Promote to Backlog Improvement</button>
            </div>
            <div style="margin-bottom:6px;">${_gatePillsHtml(p.gates)}</div>
            <div style="font-family:monospace; font-size:10.5px; color:#cbd5e1; margin-bottom:5px;">
              n=${p.sample_count ?? 0} · r=${p.pearson_r ?? 0} · r_fwd=${p.r_forward_lag1 ?? 0} · r_rev=${p.r_reverse_lag1 ?? 0} · Partial r|CPU=${p.partial_r_controlled ?? 0} · Cohen's d=${p.cohens_d ?? 0} · p=${p.p_value ?? 1}
            </div>
            ${p.failed_gate ? `<div style="font-size:11px; color:#fda4af;">Gate Note: ${_esc(p.failed_gate)}</div>` : `<div style="font-size:11px; color:#6ee7b7;">✅ Passed all 5 causal gates! Suggested improvement: ${_esc(data.suggested_improvement_title)}</div>`}
          </div>
        `;
      }
      // Refresh fleet events list quietly to reflect logged hypothesis test
      await fetchObservabilityDashboard(false, true);
    } catch (e) {
      if (outEl) outEl.innerHTML = `<div style="color:#fb7185; font-size:11.5px;">⚠️ Hypothesis test failed: ${_esc(e.message)}</div>`;
    }
  }

  async function _promoteImprovementPayload(payload) {
    const st = document.getElementById('obsActionStatusText');
    if (st) st.textContent = '📌 Promoting hypothesis improvement to Feature Backlog...';
    try {
      const res = await fetch('/api/observability/hypothesis/promote', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok || data.status !== 'ok') throw new Error(data.message || `HTTP ${res.status}`);
      if (st) {
        st.textContent = data.already_existed
          ? `ℹ️ Improvement already tracked in Feature Backlog (#${data.backlog_item_id}).`
          : `✅ Promoted to Feature Backlog (#${data.backlog_item_id}, ${data.priority}): ${data.title}`;
      }
      await fetchObservabilityDashboard(false, true);
    } catch (e) {
      if (st) st.textContent = `⚠️ Promote error: ${e.message}`;
    }
  }

  async function promoteBoardHypothesis(idx) {
    const board = (ObsState.overview && Array.isArray(ObsState.overview.hypothesis_board)) ? ObsState.overview.hypothesis_board : [];
    const h = board[idx];
    if (!h) return;
    await _promoteImprovementPayload({
      feature_id: h.feature_id,
      title: `Observability: ${h.suggested_improvement_title || (h.feature_name + ' — ' + h.lead_metric)}`,
      description: `${h.hypothesis_statement} Verdict: ${h.verdict} (${h.causal_confidence_pct}% conf, r=${h.pearson_r}, r_fwd=${h.r_forward_lag1}, partial_r=${h.partial_r_controlled}, d=${h.cohens_d}). Solution: ${h.suggested_improvement_solution || h.mechanism}`,
      criticality_level: h.criticality_level || 'L2',
      remediation_id: h.remediation_id || '',
    });
  }

  async function promoteCustomHypothesis() {
    const d = ObsState.lastCustomHypResult;
    if (!d) return;
    await _promoteImprovementPayload({
      feature_id: d.feature_id,
      title: d.suggested_improvement_title,
      description: d.suggested_improvement_description,
      criticality_level: (d.proof && d.proof.is_causal) ? 'L2' : 'L1',
      remediation_id: '',
    });
  }

  function filterEvents(sev) {
    ObsState.eventsSeverityFilter = String(sev || 'ALL').toUpperCase();
    renderFleetEventsConsole();
  }

  function toggleOpenEventsOnly(checked) {
    ObsState.eventsOpenOnly = Boolean(checked);
    renderFleetEventsConsole();
  }

  async function resolveFleetEvent(eventId, action = 'resolve') {
    const st = document.getElementById('obsActionStatusText');
    try {
      const res = await fetch('/api/observability/events/resolve', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ event_id: eventId, action }),
      });
      const data = await res.json();
      if (!res.ok || data.status !== 'ok') throw new Error(data.message || `HTTP ${res.status}`);
      if (st) st.textContent = action === 'ack' ? '✓ Event acknowledged.' : '✅ Fleet event resolved.';
      await fetchObservabilityDashboard(false, true);
    } catch (e) {
      if (st) st.textContent = `⚠️ Event update error: ${e.message}`;
    }
  }

  async function evaluateThresholdsNow() {
    const st = document.getElementById('obsActionStatusText');
    const btn = document.getElementById('btnObsEvalThresholds');
    if (btn) btn.disabled = true;
    if (st) st.textContent = '🔍 Harvesting live Lead/Lag telemetry & evaluating all fleet thresholds...';
    try {
      const res = await fetch('/api/observability/thresholds/evaluate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({}),
      });
      const data = await res.json();
      if (!res.ok || data.status !== 'ok') throw new Error(data.message || `HTTP ${res.status}`);
      const ev = data.evaluation || {};
      if (st) {
        st.textContent = `✅ Threshold evaluation complete: ${ev.evaluated ?? 0} metrics checked, ${ev.breaches_active ?? 0} active breach(es), ${ev.auto_resolved ?? 0} auto-resolved.`;
      }
      await fetchObservabilityDashboard(true, true);
    } catch (e) {
      if (st) st.textContent = `⚠️ Threshold check error: ${e.message}`;
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  function renderFeatureSelectorPills() {
    const wrap = document.getElementById('obsFeatureSelectorBar');
    const ov = ObsState.overview;
    if (!wrap || !ov || !Array.isArray(ov.features)) return;
    wrap.innerHTML = ov.features.map(f => {
      const active = f.feature_id === ObsState.activeFeatureId;
      const issueDot = f.l4_pending > 0
        ? `<span style="background:#fb7185;color:#0b0f19;border-radius:999px;padding:0 5px;font-size:9.5px;font-weight:800;margin-left:4px;">L4:${f.l4_pending}</span>`
        : (f.verified_issues > 0 ? `<span style="background:rgba(251,191,36,0.22);color:#fbbf24;border-radius:999px;padding:0 5px;font-size:9.5px;margin-left:4px;">${f.verified_issues}</span>` : '');
      return `
        <button type="button" class="btn ${active ? 'btn-primary' : ''}"
          onclick="window.ObservabilityUI.selectFeature('${_esc(f.feature_id)}')"
          style="font-size:11.5px; padding:5px 11px; display:inline-flex; align-items:center; gap:5px; ${active ? 'border-color: var(--accent-cyan);' : ''}">
          <span>${_esc(f.icon || '🔭')}</span>
          <span>${_esc(f.name)}</span>
          ${issueDot}
        </button>
      `;
    }).join('');
  }

  // SVG Chart 1: Step-to-Step Hop Latency Waterfall (Gantt)
  function renderStepHopWaterfallChart() {
    const el = document.getElementById('obsStepHopChartContainer');
    const fd = ObsState.featureData;
    if (!el || !fd) return;
    const wf = fd.step_hop_waterfall || {};
    const hops = Array.isArray(wf.hops) ? wf.hops : [];
    const totalP50 = Math.max(1, Number(wf.total_p50_ms || 0));

    if (hops.length === 0) {
      el.innerHTML = `<div style="color:var(--text-muted); font-size:12px; padding:12px;">No step-hop telemetry recorded for this feature yet.</div>`;
      return;
    }

    const rowH = 38;
    const svgH = hops.length * rowH + 34;
    const svgW = 680;
    const labelW = 175;
    const barAreaW = 355;
    let cumMs = 0;

    const rowsSvg = hops.map((h, idx) => {
      const y = 16 + idx * rowH;
      const startX = labelW + (cumMs / totalP50) * barAreaW;
      const barW = Math.max(8, (h.p50_ms / totalP50) * barAreaW);
      cumMs += h.p50_ms;
      const color = h.slo_breached ? '#fb7185' : (h.share_pct >= 45 ? '#fbbf24' : '#38bdf8');
      const sloTag = h.slo_breached ? '⚠️ >SLO' : '✓ OK';
      return `
        <g>
          <text x="6" y="${y + 15}" fill="#e2e8f0" font-size="11.5" font-weight="600">${_esc(h.label)}</text>
          <text x="6" y="${y + 28}" fill="#94a3b8" font-size="9.5" font-family="monospace">${_esc(h.from)} → ${_esc(h.to)}</text>
          <rect x="${labelW}" y="${y + 4}" width="${barAreaW}" height="20" rx="4" fill="rgba(148,163,184,0.08)" />
          <rect x="${startX.toFixed(1)}" y="${y + 4}" width="${Math.min(barAreaW - (startX - labelW), barW).toFixed(1)}" height="20" rx="4" fill="${color}" opacity="0.88" />
          <text x="${labelW + barAreaW + 10}" y="${y + 15}" fill="#f8fafc" font-size="11" font-family="monospace" font-weight="700">P50 ${h.p50_ms}ms · P95 ${h.p95_ms}ms</text>
          <text x="${labelW + barAreaW + 10}" y="${y + 28}" fill="${h.slo_breached ? '#fb7185' : '#34d399'}" font-size="9.5" font-family="monospace">${h.share_pct}% share · SLO ${h.slo_ms}ms (${sloTag})</text>
        </g>
      `;
    }).join('');

    el.innerHTML = `
      <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px; font-size:11.5px; color:var(--text-muted);">
        <span>Cumulative Step-Hop Waterfall for <strong style="color:var(--text);">${_esc(fd.feature?.name || '')}</strong></span>
        <span style="font-family:monospace; color:var(--accent-cyan);">Total E2E P50: <strong>${wf.total_p50_ms} ms</strong></span>
      </div>
      <svg viewBox="0 0 ${svgW} ${svgH}" style="width:100%; height:auto; display:block; background:rgba(2,6,23,0.45); border-radius:8px; border:1px solid rgba(148,163,184,0.14);">
        ${rowsSvg}
      </svg>
    `;
  }

  // SVG Chart 2: Lead vs. Lag Dual-Series Trend Overlay
  function renderLeadVsLagTrendChart() {
    const el = document.getElementById('obsLeadLagTrendContainer');
    const fd = ObsState.featureData;
    if (!el || !fd) return;
    const lead = (fd.lead_metrics || [])[0];
    const lag = (fd.lag_metrics || [])[0];
    if (!lead || !lag || !lead.values?.length || !lag.values?.length) {
      el.innerHTML = `<div style="color:var(--text-muted); font-size:12px; padding:12px;">Accumulating Lead/Lag time-series buckets...</div>`;
      return;
    }

    const n = Math.min(lead.values.length, lag.values.length);
    const lVals = lead.values.slice(-n);
    const gVals = lag.values.slice(-n);
    const lMax = Math.max(1, ...lVals);
    const gMax = Math.max(1, ...gVals);

    const W = 540, H = 185, padL = 36, padR = 36, padT = 18, padB = 26;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;
    const xAt = (i) => padL + (n > 1 ? (i / (n - 1)) * plotW : plotW / 2);
    const yLead = (v) => padT + plotH - (v / lMax) * plotH;
    const yLag = (v) => padT + plotH - (v / gMax) * plotH;

    const leadPts = lVals.map((v, i) => `${xAt(i).toFixed(1)},${yLead(v).toFixed(1)}`).join(' ');
    const lagPts = gVals.map((v, i) => `${xAt(i).toFixed(1)},${yLag(v).toFixed(1)}`).join(' ');

    el.innerHTML = `
      <div style="display:flex; justify-content:space-between; flex-wrap:wrap; gap:8px; margin-bottom:6px; font-size:11px;">
        <span style="color:#fbbf24;">● <strong>Lead:</strong> ${_esc(lead.label)} (Latest: ${lead.latest}${_esc(lead.unit)})</span>
        <span style="color:#38bdf8;">● <strong>Lag:</strong> ${_esc(lag.label)} (Latest: ${lag.latest}${_esc(lag.unit)} · SLO ${lag.slo}${_esc(lag.unit)})</span>
      </div>
      <svg viewBox="0 0 ${W} ${H}" style="width:100%; height:auto; display:block; background:rgba(2,6,23,0.45); border-radius:8px; border:1px solid rgba(148,163,184,0.14);">
        <line x1="${padL}" y1="${padT + plotH}" x2="${W - padR}" y2="${padT + plotH}" stroke="rgba(148,163,184,0.25)" />
        <line x1="${padL}" y1="${padT}" x2="${padL}" y2="${padT + plotH}" stroke="rgba(251,191,36,0.35)" />
        <line x1="${W - padR}" y1="${padT}" x2="${W - padR}" y2="${padT + plotH}" stroke="rgba(56,189,248,0.35)" />
        <polyline fill="none" stroke="#fbbf24" stroke-width="2.2" stroke-dasharray="5,3" points="${leadPts}" />
        <polyline fill="none" stroke="#38bdf8" stroke-width="2.5" points="${lagPts}" />
        ${lVals.map((v, i) => `<circle cx="${xAt(i).toFixed(1)}" cy="${yLead(v).toFixed(1)}" r="2.6" fill="#fbbf24" />`).join('')}
        ${gVals.map((v, i) => `<circle cx="${xAt(i).toFixed(1)}" cy="${yLag(v).toFixed(1)}" r="2.8" fill="#38bdf8" />`).join('')}
        <text x="4" y="${padT + 8}" fill="#fbbf24" font-size="9.5" font-family="monospace">${Math.round(lMax)}</text>
        <text x="4" y="${padT + plotH}" fill="#fbbf24" font-size="9.5" font-family="monospace">0</text>
        <text x="${W - padR + 4}" y="${padT + 8}" fill="#38bdf8" font-size="9.5" font-family="monospace">${Math.round(gMax)}</text>
        <text x="${W - padR + 4}" y="${padT + plotH}" fill="#38bdf8" font-size="9.5" font-family="monospace">0</text>
        <text x="${padL}" y="${H - 6}" fill="#94a3b8" font-size="9.5" font-family="monospace">Older (${n} buckets)</text>
        <text x="${W - padR - 58}" y="${H - 6}" fill="#94a3b8" font-size="9.5" font-family="monospace">Most Recent</text>
      </svg>
    `;
  }

  // SVG Chart 3: P50 / P95 / P99 & SLO Burn Bars
  function renderPercentileSloChart() {
    const el = document.getElementById('obsPercentileSloContainer');
    const fd = ObsState.featureData;
    if (!el || !fd) return;
    const lags = Array.isArray(fd.lag_metrics) ? fd.lag_metrics : [];
    const leads = Array.isArray(fd.lead_metrics) ? fd.lead_metrics : [];
    const allRows = [
      ...lags.map(m => ({ kind: 'LAG', label: m.label, unit: m.unit, p50: m.p50, p95: m.p95, p99: m.p99, target: m.slo, breached: m.slo_breached })),
      ...leads.map(m => ({ kind: 'LEAD', label: m.label, unit: m.unit, p50: m.p50, p95: m.p95, p99: m.p95, target: m.warn, breached: m.latest >= m.warn })),
    ];
    if (allRows.length === 0) {
      el.innerHTML = `<div style="color:var(--text-muted); font-size:12px;">No SLO metrics yet.</div>`;
      return;
    }
    el.innerHTML = allRows.map(r => {
      const denom = Math.max(1, r.target * 1.5, r.p99 * 1.1);
      const p50Pct = Math.min(100, Math.round((r.p50 / denom) * 100));
      const p95Pct = Math.min(100, Math.round((r.p95 / denom) * 100));
      const sloPct = Math.min(98, Math.round((r.target / denom) * 100));
      const barCol = r.breached ? '#fb7185' : '#34d399';
      return `
        <div style="padding:8px 10px; border-radius:8px; background:rgba(2,6,23,0.42); border:1px solid rgba(148,163,184,0.12); margin-bottom:7px;">
          <div style="display:flex; justify-content:space-between; font-size:11px; margin-bottom:5px; gap:6px; flex-wrap:wrap;">
            <span>
              <span class="badge" style="font-size:9px; padding:1px 5px; background:${r.kind === 'LEAD' ? 'rgba(251,191,36,0.15)' : 'rgba(56,189,248,0.15)'}; color:${r.kind === 'LEAD' ? '#fbbf24' : '#38bdf8'};">${r.kind}</span>
              <strong style="color:var(--text); margin-left:4px;">${_esc(r.label)}</strong>
            </span>
            <span style="font-family:monospace; color:${barCol};">P50 ${r.p50}${_esc(r.unit)} · P95 ${r.p95}${_esc(r.unit)} · Target ${r.target}${_esc(r.unit)}</span>
          </div>
          <div style="position:relative; height:10px; background:rgba(148,163,184,0.14); border-radius:5px; overflow:hidden;">
            <div style="position:absolute; left:0; top:0; bottom:0; width:${p95Pct}%; background:${barCol}; opacity:0.35;"></div>
            <div style="position:absolute; left:0; top:0; bottom:0; width:${p50Pct}%; background:${barCol};"></div>
            <div title="SLO / Warn Target" style="position:absolute; left:${sloPct}%; top:0; bottom:0; width:2px; background:#f8fafc;"></div>
          </div>
        </div>
      `;
    }).join('');
  }

  function _renderPlainEnglishBlocks(it, accentBorder) {
    const pe = (it && typeof it.plain_english === 'object' && it.plain_english) ? it.plain_english : {};
    const problem = pe.problem_statement || it.mechanism || 'A recurring pattern was detected affecting performance or quality.';
    const solution = pe.solution || 'Apply a verified, reversible optimization to fix the root cause.';
    const notes = pe.relevant_notes || '';
    const confSummary = pe.confidence_summary || '';
    return `
      <div style="display:grid; gap:6px; margin:7px 0 8px 0; font-size:11.5px; line-height:1.45;">
        <div style="padding:7px 10px; border-radius:7px; background:rgba(2,6,23,0.48); border-left:3px solid ${accentBorder || '#38bdf8'};">
          <div style="font-size:10px; font-weight:800; text-transform:uppercase; letter-spacing:0.04em; color:#f8fafc; margin-bottom:2px;">📌 Problem Statement (In Simple Words)</div>
          <div style="color:#e2e8f0;">${_esc(problem)}</div>
        </div>
        <div style="padding:7px 10px; border-radius:7px; background:rgba(16,185,129,0.08); border-left:3px solid #34d399;">
          <div style="font-size:10px; font-weight:800; text-transform:uppercase; letter-spacing:0.04em; color:#6ee7b7; margin-bottom:2px;">🛠️ Proposed Solution</div>
          <div style="color:#e2e8f0;">${_esc(solution)}</div>
        </div>
        ${notes ? `
        <div style="padding:6px 10px; border-radius:7px; background:rgba(148,163,184,0.08); border-left:3px solid #94a3b8;">
          <div style="font-size:10px; font-weight:800; text-transform:uppercase; letter-spacing:0.04em; color:#cbd5e1; margin-bottom:2px;">📝 Relevant Notes</div>
          <div style="color:#cbd5e1;">${_esc(notes)}</div>
        </div>` : ''}
        ${confSummary ? `<div style="font-size:10.5px; color:#7dd3fc;">✅ <strong>Why we're sure:</strong> ${_esc(confSummary)}</div>` : ''}
      </div>
    `;
  }

  // L4 Critical Owner Decision Queue (ONLY L4 items!)
  function renderL4OwnerDecisionQueue() {
    const el = document.getElementById('obsL4DecisionQueue');
    const ov = ObsState.overview;
    if (!el || !ov) return;
    const queue = Array.isArray(ov.l4_owner_decision_queue) ? ov.l4_owner_decision_queue : [];
    if (queue.length === 0) {
      el.innerHTML = `<div style="padding:12px; border-radius:8px; background:rgba(16,185,129,0.08); border:1px solid rgba(16,185,129,0.28); color:#34d399; font-size:12px;">✅ Zero L4 Critical decisions pending. All L1–L3 causal optimizations are handled automatically during your overnight sleep window.</div>`;
      return;
    }
    el.innerHTML = queue.map(item => {
      const pe = item.plain_english || {};
      const title = pe.simple_title || `${item.feature_id}: ${item.lead_metric} → ${item.lag_metric}`;
      const featLbl = pe.feature_friendly_name || item.feature_id;
      return `
      <div style="padding:12px 14px; border-radius:10px; background:rgba(244,63,94,0.08); border:1px solid rgba(244,63,94,0.4); margin-bottom:10px;">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px; margin-bottom:6px;">
          <div style="display:flex; align-items:center; gap:6px; flex-wrap:wrap;">
            <span class="badge" style="background:rgba(244,63,94,0.22); color:#fb7185; font-weight:800;">L4 CRITICAL · Score ${item.criticality_score}/100</span>
            <strong style="font-size:13px; color:#f8fafc;">${_esc(title)}</strong>
          </div>
          <span class="badge" style="background:rgba(15,23,42,0.7); color:#cbd5e1; border:1px solid rgba(148,163,184,0.25); font-size:10px;">${_esc(featLbl)}</span>
        </div>
        ${_renderPlainEnglishBlocks(item, '#fb7185')}
        ${(item.criticality?.hard_triggers?.length) ? `<div style="font-size:10.5px; color:#fda4af; margin-bottom:8px;">🔒 Safety Hold Reason: <code>${_esc(item.criticality.hard_triggers.join(', '))}</code> (never changed without your approval)</div>` : ''}
        <details style="margin-bottom:9px; font-size:10px; color:#94a3b8;">
          <summary style="cursor:pointer; color:#fda4af;">🔬 View Technical Proof &amp; Metric IDs (Confidence ${item.causal_confidence_pct}%)</summary>
          <div style="margin-top:4px; font-family:monospace; color:#cbd5e1; padding:6px 8px; background:rgba(2,6,23,0.45); border-radius:6px;">
            <div>Metric Pair: ${_esc(item.feature_id)} · ${_esc(item.lead_metric)} → ${_esc(item.lag_metric)}</div>
            <div>5/5 Gates Passed • r_fwd=${item.r_forward_lag1} vs r_rev=${item.r_reverse_lag1} • Partial r|CPU=${item.partial_r_controlled} • Cohen's d=${item.cohens_d}</div>
            <div>Technical Note: ${_esc(item.mechanism)}</div>
          </div>
        </details>
        <div style="display:flex; gap:8px; flex-wrap:wrap;">
          <button type="button" class="btn btn-primary" style="font-size:11px; padding:4px 11px;" onclick="window.ObservabilityUI.decideL4('${_esc(item.insight_id)}','approve')">✅ Approve &amp; Apply</button>
          <button type="button" class="btn" style="font-size:11px; padding:4px 10px; border-color:rgba(251,191,36,0.45); color:#fbbf24;" onclick="window.ObservabilityUI.decideL4('${_esc(item.insight_id)}','defer')">⏸ Defer to Tomorrow</button>
          <button type="button" class="btn" style="font-size:11px; padding:4px 10px; border-color:rgba(148,163,184,0.4); color:#cbd5e1;" onclick="window.ObservabilityUI.decideL4('${_esc(item.insight_id)}','reject')">✕ Reject Change</button>
        </div>
      </div>
    `;
    }).join('');
  }

  // 5-Gate Correlation-to-Causation Proof Board
  function renderCausationProofBoard() {
    const verifiedEl = document.getElementById('obsVerifiedCausationsList');
    const rejectedEl = document.getElementById('obsRejectedSpuriousList');
    const ov = ObsState.overview;
    if (!ov) return;

    const verified = Array.isArray(ov.verified_causal_insights) ? ov.verified_causal_insights : [];
    const rejected = Array.isArray(ov.rejected_spurious_correlations) ? ov.rejected_spurious_correlations : [];

    if (verifiedEl) {
      verifiedEl.innerHTML = verified.length === 0
        ? `<div style="color:var(--text-muted); font-size:12px;">No verified causal issues detected yet.</div>`
        : verified.map(it => {
          const cCol = _critColor(it.criticality_level);
          const pe = it.plain_english || {};
          const simpleTitle = pe.simple_title || `${it.feature_id} · ${it.lead_metric} → ${it.lag_metric}`;
          const featLbl = pe.feature_friendly_name || it.feature_id;
          const critPlain = pe.criticality_plain_label || it.criticality_level;
          return `
            <div style="padding:12px 14px; border-radius:10px; background:rgba(15,23,42,0.78); border:1px solid ${cCol}44; margin-bottom:10px;">
              <div style="display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:6px; margin-bottom:4px;">
                <div>
                  <div style="display:flex; align-items:center; gap:6px; flex-wrap:wrap; margin-bottom:3px;">
                    <span class="badge" style="background:${cCol}22; color:${cCol}; font-weight:800;">${_esc(it.criticality_level)} (${it.criticality_score}) · ${_esc(critPlain)}</span>
                    <span class="badge" style="background:rgba(148,163,184,0.12); color:#cbd5e1; font-size:10px;">${_esc(featLbl)}</span>
                  </div>
                  <div style="font-size:13px; font-weight:700; color:#f8fafc;">${_esc(simpleTitle)}</div>
                </div>
                ${_statusBadge(it.status)}
              </div>
              ${_renderPlainEnglishBlocks(it, cCol)}
              <details style="font-size:10px; color:#94a3b8; margin-top:4px;">
                <summary style="cursor:pointer; color:#7dd3fc;">🔬 Technical Proof (5/5 Gates Passed • ${it.causal_confidence_pct}% Conf)</summary>
                <div style="margin-top:5px; font-family:monospace; color:#cbd5e1; padding:6px 8px; background:rgba(2,6,23,0.45); border-radius:6px; line-height:1.5;">
                  <div>Metric Link: ${_esc(it.feature_id)} · ${_esc(it.lead_metric)} → ${_esc(it.lag_metric)}</div>
                  <div>Math Proof: r_fwd=${it.r_forward_lag1} vs r_rev=${it.r_reverse_lag1} • Partial r|CPU=${it.partial_r_controlled} • Cohen's d=${it.cohens_d} • Conf=${it.causal_confidence_pct}%</div>
                  <div>Engineering Note: ${_esc(it.mechanism)}</div>
                </div>
              </details>
            </div>
          `;
        }).join('');
    }

    if (rejectedEl) {
      rejectedEl.innerHTML = rejected.length === 0
        ? `<div style="color:var(--text-muted); font-size:12px;">No spurious correlations logged in this window.</div>`
        : rejected.map(it => {
          const pe = it.plain_english || {};
          const simpleTitle = pe.simple_title || `${it.lead_metric} ⇏ ${it.lag_metric}`;
          return `
          <div style="padding:11px 13px; border-radius:9px; background:rgba(15,23,42,0.55); border:1px solid rgba(148,163,184,0.22); margin-bottom:9px;">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px; margin-bottom:4px;">
              <strong style="font-size:12px; color:#e2e8f0;">${_esc(simpleTitle)}</strong>
              ${_statusBadge('REJECTED_SPURIOUS')}
            </div>
            ${_renderPlainEnglishBlocks(it, '#94a3b8')}
            <details style="font-size:10px; color:#94a3b8; margin-top:3px;">
              <summary style="cursor:pointer; color:#cbd5e1;">🔬 Technical Rejection Proof (Blocked at: ${_esc(it.failed_gate || 'Causal Proof Gate')})</summary>
              <div style="margin-top:4px; font-family:monospace; color:#94a3b8; padding:5px 8px; background:rgba(2,6,23,0.45); border-radius:6px;">
                ${_esc(it.lead_metric)} ⇏ ${_esc(it.lag_metric)} • Raw r=${it.pearson_r} • r_fwd=${it.r_forward_lag1} • Partial r|CPU=${it.partial_r_controlled}
              </div>
            </details>
          </div>
        `;
        }).join('');
    }
  }

  // Objective 4-Level Criticality Matrix
  function renderCriticalityRubricMatrix() {
    const el = document.getElementById('obsCriticalityRubricGrid');
    const ov = ObsState.overview;
    if (!el || !ov || !Array.isArray(ov.criticality_definitions)) return;
    el.innerHTML = ov.criticality_definitions.map(d => `
      <div style="padding:10px 12px; border-radius:9px; background:rgba(15,23,42,0.7); border:1px solid ${d.color}44;">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px;">
          <strong style="color:${d.color}; font-size:12.5px;">${_esc(d.level)} · ${_esc(d.name)}</strong>
          <span style="font-family:monospace; font-size:10px; color:var(--text-muted);">Score ${d.score_range}</span>
        </div>
        <div style="font-size:11px; color:#cbd5e1; margin-bottom:6px;">${_esc(d.description)}</div>
        <div style="font-size:10px; font-weight:700; color:${d.owner_approval_required ? '#fb7185' : '#34d399'};">
          Policy: ${d.owner_approval_required ? '🛑 Escalate to Owner (Never Auto-Apply)' : '🌙 Autonomous Overnight Upgrade + Verify/Rollback'}
        </div>
      </div>
    `).join('');
  }

  // Overnight Upgrade Ledger
  function renderOvernightUpgradeLedger() {
    const el = document.getElementById('obsOvernightLedger');
    const ov = ObsState.overview;
    if (!el || !ov) return;
    const runs = Array.isArray(ov.overnight_upgrade_runs) ? ov.overnight_upgrade_runs : [];
    if (runs.length === 0) {
      el.innerHTML = `<div style="color:var(--text-muted); font-size:12px;">No overnight upgrade runs executed yet. Click <strong>"🌙 Dry-Run Overnight Upgrade"</strong> to preview what will run tonight.</div>`;
      return;
    }
    el.innerHTML = runs.map(r => `
      <div style="padding:8px 11px; border-radius:8px; background:rgba(2,6,23,0.45); border:1px solid rgba(148,163,184,0.15); margin-bottom:6px; font-size:11.5px;">
        <div style="display:flex; justify-content:space-between; gap:8px; flex-wrap:wrap;">
          <span>
            <span class="badge" style="background:${_critColor(r.criticality_level)}22; color:${_critColor(r.criticality_level)}; font-size:9.5px;">${_esc(r.criticality_level)}</span>
            <strong style="color:#f8fafc; margin-left:4px;">${_esc(r.feature_id)}</strong>
            <span style="color:var(--text-muted); margin-left:5px;">(${_esc(r.mode)})</span>
          </span>
          <span style="font-family:monospace; font-size:10px; color:${r.rolled_back ? '#fb7185' : '#34d399'};">${_esc(r.status)} · ${(r.completed_at || '').slice(0, 16).replace('T', ' ')}</span>
        </div>
        <div style="color:#cbd5e1; margin-top:4px; font-size:11px;">${_esc(r.summary)}</div>
      </div>
    `).join('');
  }

  async function runCausalScanNow(force = true) {
    const st = document.getElementById('obsActionStatusText');
    if (st) st.textContent = '🧠 Running 5-Gate Correlation-to-Causation sweep...';
    try {
      const res = await fetch('/api/observability/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ force: Boolean(force) }),
      });
      const data = await res.json();
      if (st) {
        st.textContent = data.status === 'COMPLETED'
          ? `✅ Causal scan complete: ${data.verified_causal_count} verified, ${data.rejected_spurious_count} spurious rejected.`
          : `⏸ ${data.message || data.status}`;
      }
      await fetchObservabilityDashboard(true);
    } catch (e) {
      if (st) st.textContent = `⚠️ Causal scan error: ${e.message}`;
    }
  }

  async function runOvernightUpgrade(dryRun = true) {
    const st = document.getElementById('obsActionStatusText');
    const btnNow = document.getElementById('btnObsUpgradeNow');
    const btnDry = document.getElementById('btnObsDryRunOvernight');
    if (btnNow) btnNow.disabled = true;
    if (btnDry) btnDry.disabled = true;
    const origNowLabel = btnNow ? btnNow.innerHTML : '⚡ Initiate Upgrade Now';
    if (!dryRun && btnNow) btnNow.innerHTML = '⏳ Upgrading Fleet...';
    if (st) {
      st.textContent = dryRun
        ? '🌙 Simulating queued L1–L3 upgrades (dry-run preview)...'
        : '⚡ Initiating verified L1–L3 Fleet upgrades now (L4 items remain held for your explicit approval)...';
    }
    try {
      const res = await fetch('/api/observability/overnight/run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ force: true, dry_run: Boolean(dryRun) }),
      });
      const data = await res.json();
      const applied = Number(data.applied_count || 0);
      const l4Held = Number(data.escalated_l4_count || 0);
      if (st) {
        if (dryRun) {
          st.textContent = applied > 0
            ? `🌙 Dry-Run Ready: ${applied} verified L1–L3 upgrade(s) queued to apply, ${l4Held} L4 critical item(s) held for your decision.`
            : `🌙 Dry-Run Complete: No pending L1–L3 upgrades right now (${l4Held} L4 critical item(s) awaiting your decision).`;
        } else {
          st.textContent = applied > 0
            ? `✅ Upgrade Complete: Applied & verified ${applied} L1–L3 upgrade(s) now (${l4Held} L4 critical item(s) held for your approval).`
            : `✅ Fleet Already Up to Date: All verified L1–L3 upgrades are already applied (${l4Held} L4 critical item(s) awaiting your decision).`;
        }
      }
      await fetchObservabilityDashboard(true, true);
    } catch (e) {
      if (st) st.textContent = `⚠️ Upgrade error: ${e.message}`;
    } finally {
      if (btnNow) {
        btnNow.disabled = false;
        btnNow.innerHTML = origNowLabel;
      }
      if (btnDry) btnDry.disabled = false;
    }
  }

  async function initiateUpgradeNow() {
    return await runOvernightUpgrade(false);
  }

  async function decideL4(insightId, decision) {
    const st = document.getElementById('obsActionStatusText');
    if (st) st.textContent = `⏳ Recording L4 owner decision (${decision})...`;
    try {
      const res = await fetch('/api/observability/decision', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ insight_id: insightId, decision }),
      });
      const data = await res.json();
      if (st) st.textContent = data.status === 'ok' ? `✅ L4 Decision '${decision}' recorded (${data.new_status}).` : `⚠️ ${data.message}`;
      await fetchObservabilityDashboard(true);
    } catch (e) {
      if (st) st.textContent = `⚠️ Decision error: ${e.message}`;
    }
  }

  async function saveObservabilityConfig() {
    const startH = parseInt(document.getElementById('obsSleepStartHour')?.value || '1', 10);
    const endH = parseInt(document.getElementById('obsSleepEndHour')?.value || '5', 10);
    const autoOn = Boolean(document.getElementById('obsAutoUpgradeToggle')?.checked);
    const st = document.getElementById('obsActionStatusText');
    try {
      const res = await fetch('/api/observability/config', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ sleep_start_hour: startH, sleep_end_hour: endH, auto_upgrade_overnight: autoOn }),
      });
      if (res.ok && st) {
        st.textContent = `✅ Saved sleep window (${String(startH).padStart(2, '0')}:00–${String(endH).padStart(2, '0')}:00, Auto-Upgrade: ${autoOn ? 'ON' : 'OFF'}).`;
      }
      await fetchObservabilityDashboard(false);
    } catch (e) {
      if (st) st.textContent = `⚠️ Config save error: ${e.message}`;
    }
  }

  window.fetchObservabilityDashboard = fetchObservabilityDashboard;
  window.ObservabilityUI = {
    refresh: () => fetchObservabilityDashboard(true),
    selectFeature: selectObservabilityFeature,
    runCausalScanNow,
    runOvernightUpgrade,
    initiateUpgradeNow,
    decideL4,
    saveConfig: saveObservabilityConfig,
    filterEvents,
    toggleOpenEventsOnly,
    resolveEvent: resolveFleetEvent,
    evaluateThresholdsNow,
    syncHypothesisMetricSelectors,
    runCustomHypothesisTest,
    promoteBoardHypothesis,
    promoteCustomHypothesis,
  };
})();
