// --- Email Intelligence v2: Folder Move, Threaded Gmail Drafts, Urgency SLA, VIP Rules & Cleanup ---
let globalEmails = [];
let globalEmailProposals = [];
let globalEmailAnalytics = {};
let globalEmailRules = [];
let activeFilter = 'ALL';
let emailSearchQuery = '';
let emailSortMode = 'urgency';
const expandedEmailBodies = new Set();
const openDraftComposers = new Set();

function _emailNotify(msg, kind = 'info') {
  if (typeof AFCCUI !== 'undefined' && typeof AFCCUI.showToast === 'function') {
    AFCCUI.showToast(msg, kind);
  }
}

async function fetchEmails() {
  try {
    const res = await fetch('/api/emails');
    const data = await res.json();

    const counts = data.counts || {};
    globalEmails = data.classified_sample || [];
    globalEmailAnalytics = data.analytics || {};

    // Update live status badges
    const isLive = Boolean(data.connected_to_live_gmail);
    const liveEl = document.getElementById('emailLiveStatus');
    if (liveEl) {
      liveEl.innerText = isLive ? '🟢 Live Gmail' : '⚡ Simulation Active';
    }
    const agentLiveEl = document.getElementById('gmailAgentLiveBadge');
    if (agentLiveEl) {
      agentLiveEl.innerText = isLive ? '🟢 Live Gmail Connected' : '⚡ Local / Offline Cache';
      agentLiveEl.style.color = isLive ? '#34d399' : '#fbbf24';
    }

    // Hydrate automation preference toggles
    const prefs = data.automation_prefs || {};
    const autoMoveEl = document.getElementById('prefEmailAutoMove');
    if (autoMoveEl && typeof prefs.move_to_folders === 'boolean') autoMoveEl.checked = prefs.move_to_folders;
    const autoDraftEl = document.getElementById('prefEmailAutoDraft');
    if (autoDraftEl && typeof prefs.auto_draft_respond === 'boolean') autoDraftEl.checked = prefs.auto_draft_respond;
    const styleEl = document.getElementById('prefEmailLabelStyle');
    if (styleEl && prefs.label_style) styleEl.value = prefs.label_style;
    const toneEl = document.getElementById('prefEmailDraftTone');
    if (toneEl && prefs.draft_tone) toneEl.value = prefs.draft_tone;

    const pillsHtml = `
      <div class="email-pill" onclick="filterEmails('Meetings')">
        <span class="label" style="color: var(--accent-purple);">0) Meetings</span>
        <span class="val" style="color: var(--accent-purple);">${counts.Meetings || 0}</span>
      </div>
      <div class="email-pill" onclick="filterEmails('Respond')">
        <span class="label" style="color: var(--accent-pink);">1) Respond</span>
        <span class="val" style="color: var(--accent-pink);">${counts.Respond || 0}</span>
      </div>
      <div class="email-pill" onclick="filterEmails('Note')">
        <span class="label" style="color: var(--accent-amber);">2) Note</span>
        <span class="val" style="color: var(--accent-amber);">${counts.Note || 0}</span>
      </div>
      <div class="email-pill" onclick="filterEmails('FYI')">
        <span class="label" style="color: var(--accent-green);">3) FYI</span>
        <span class="val" style="color: var(--accent-green);">${counts.FYI || 0}</span>
      </div>
      <div class="email-pill" onclick="filterEmails('Ignore')">
        <span class="label" style="color: var(--text-muted);">4) Ignore</span>
        <span class="val" style="color: var(--text-muted);">${counts.Ignore || 0}</span>
      </div>
    `;

    const gridEl = document.getElementById('emailPillGrid');
    if (gridEl) gridEl.innerHTML = pillsHtml;
    const agentGridEl = document.getElementById('gmailAgentPillGrid');
    if (agentGridEl) agentGridEl.innerHTML = pillsHtml;

    renderEmailHealthBar();
    renderNoisySenders();
    renderEmailList();
    await fetchEmailBackfillStatus();
    await fetchEmailProposals();
  } catch (e) {
    console.error('Error fetching emails:', e);
  }
}

async function fetchEmailBackfillStatus() {
  try {
    const res = await fetch('/api/emails/backfill/status');
    if (!res.ok) return;
    const data = await res.json();
    renderGmailBackfillCard(data);
  } catch (err) {
    console.error('Error fetching Gmail backfill status:', err);
  }
}

function renderGmailBackfillCard(bf) {
  const badge = document.getElementById('gmailBackfillStatusBadge');
  const body = document.getElementById('gmailBackfillBody');
  if (!body || !bf) return;

  const st = String(bf.status || 'idle');
  const statusMap = {
    completed: { txt: '✅ Completed (All 3 Months)', col: '#34d399', bg: 'rgba(16,185,129,0.16)' },
    running: { txt: '🔄 Running (Auto-Paced)', col: '#38bdf8', bg: 'rgba(56,189,248,0.16)' },
    paused_quota: { txt: '⏳ Paused — Daily Quota Cap (Auto-Resumes)', col: '#fbbf24', bg: 'rgba(251,191,36,0.16)' },
    paused_auth: { txt: '🔐 OAuth Re-Auth Needed', col: '#fb7185', bg: 'rgba(244,63,94,0.16)' },
    paused_error: { txt: '⚠️ Paused on Error (Auto-Retries)', col: '#f87171', bg: 'rgba(239,68,68,0.16)' },
    paused_user: { txt: '⏸️ Paused by User', col: '#94a3b8', bg: 'rgba(148,163,184,0.16)' },
    idle: { txt: 'Ready (Dec • Nov • Oct)', col: '#38bdf8', bg: 'rgba(56,189,248,0.14)' }
  };
  const meta = statusMap[st] || statusMap.idle;
  if (badge) {
    badge.innerText = meta.txt;
    badge.style.color = meta.col;
    badge.style.background = meta.bg;
  }

  const budgetInput = document.getElementById('gmailBackfillDailyBudget');
  if (budgetInput && bf.daily_api_budget) {
    budgetInput.value = Number(bf.daily_api_budget);
  }

  const months = Array.isArray(bf.months) ? bf.months : [];
  const perMonth = bf.per_month_stats || {};
  const monthPills = months.map(mk => {
    const ms = perMonth[mk] || {};
    const mSt = String(ms.status || 'pending');
    const col = mSt === 'completed' ? '#34d399' : (mSt === 'running' ? '#38bdf8' : '#94a3b8');
    return `
      <div style="padding: 6px 10px; border-radius: 7px; background: rgba(255,255,255,0.03); border: 1px solid ${col}44; font-size: 11px;">
        <strong style="color: ${col};">${escapeHtml(mk)}</strong>
        <span style="color: #94a3b8;"> • ${escapeHtml(mSt)}</span>
        <div style="color: #cbd5e1; margin-top: 2px;">
          Processed: <strong>${Number(ms.processed || 0)}</strong> • Moved: <strong>${Number(ms.moved || 0)}</strong> • Drafts: <strong>${Number(ms.drafted || 0)}</strong>${ms.errors ? ` • <span style="color:#f87171;">Errors: ${Number(ms.errors)}</span>` : ''}
        </div>
      </div>
    `;
  }).join('');

  const apiToday = Number(bf.api_calls_today || 0);
  const apiBudget = Number(bf.daily_api_budget || 400);
  const pct = Math.min(100, Math.round((apiToday / Math.max(1, apiBudget)) * 100));
  const authAlert = (st === 'paused_auth' || !bf.connected_to_live_gmail) ? `
    <div style="margin-top: 8px; padding: 9px 11px; border-radius: 7px; background: rgba(244,63,94,0.12); border: 1px solid rgba(244,63,94,0.38); color: #fecdd3; font-size: 11.5px;">
      <div style="display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap; margin-bottom: 6px;">
        <strong>🔐 Gmail OAuth Re-Authorization Required:</strong>
        <div style="display: inline-flex; gap: 6px; flex-wrap: wrap;">
          <button type="button" id="btnGmailReauthBrowser" class="btn btn-primary" onclick="reauthorizeGmailInBrowser()" title="Open Google Sign-In directly in your browser and auto-resume Email Intelligence &amp; backfill" style="font-size: 10.5px; padding: 3px 10px; background: linear-gradient(135deg, #10b981, #06b6d4); border: none; color: #0f172a; font-weight: 800;">
            🔐 Re-Authorize in Browser (1-Click)
          </button>
          <a href="https://console.cloud.google.com/apis/credentials/consent" target="_blank" rel="noopener noreferrer" class="btn" title="Switch Google Cloud OAuth Consent Screen from Testing to In Production so Google stops expiring tokens every 7 days" style="font-size: 10.5px; padding: 3px 9px; border-color: rgba(251,191,36,0.55); color: #fde68a; text-decoration: none;">
            🚀 Stop 7-Day Expiry (Publish App)
          </a>
        </div>
      </div>
      <div style="margin-bottom: 4px;">${escapeHtml(bf.last_auth_error || bf.last_error || 'Token expired or disconnected.')}</div>
      <div style="font-size: 10.5px; color: #cbd5e1;">
        💡 <strong>Permanent Fix:</strong> Switch your Google Cloud OAuth Consent Screen from <em>Testing</em> → <em>In production</em> (free, no verification needed for personal use), then click <strong>🔐 Re-Authorize in Browser</strong> above (or run <code>C:\\Python314\\python.exe -m fleet.setup_gmail</code>). FleetDaemon will proactively keep your token refreshed automatically thereafter.
      </div>
    </div>
  ` : '';
  const nextRunNote = bf.next_scheduled_run_at
    ? `<div style="margin-top: 6px; font-size: 11px; color: #94a3b8;">⏱️ Next automatic multi-day daemon continuation: <strong>${escapeHtml(bf.next_scheduled_run_at)}</strong></div>`
    : '';
  const recentErrs = Array.isArray(bf.recent_errors) ? bf.recent_errors : [];
  const errNote = recentErrs.length > 0
    ? `<div style="margin-top: 6px; font-size: 11px; color: #fca5a5;">⚠️ Last error (${escapeHtml(recentErrs[recentErrs.length - 1].category || '')}): ${escapeHtml(recentErrs[recentErrs.length - 1].detail || '')}</div>`
    : '';

  body.innerHTML = `
    <div style="display: flex; align-items: center; gap: 12px; flex-wrap: wrap; margin-bottom: 8px; font-size: 11.5px;">
      <span>📊 Today's Google API Quota: <strong>${apiToday} / ${apiBudget}</strong> calls (${pct}%)</span>
      <span>• Total Processed: <strong>${Number(bf.total_processed || 0)}</strong></span>
      <span>• Moved to Labels: <strong>${Number(bf.total_moved || 0)}</strong></span>
      <span>• Reply Drafts: <strong>${Number(bf.total_drafted || 0)}</strong></span>
    </div>
    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 8px;">
      ${monthPills}
    </div>
    ${authAlert}
    ${nextRunNote}
    ${errNote}
  `;
}

async function runGmailBackfillBatch(reset = false) {
  const btn = document.getElementById('btnGmailBackfillRun');
  if (btn) {
    btn.disabled = true;
    btn.innerText = '⏳ Processing Batch...';
  }
  const budget = Number(document.getElementById('gmailBackfillDailyBudget')?.value || 400);
  try {
    const res = await fetch('/api/emails/backfill/start', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        months_back: 2,
        batch_size: 50,
        daily_api_budget: budget,
        move_to_folders: true,
        auto_draft_respond: true,
        reset: Boolean(reset)
      })
    });
    const data = await res.json();
    if (res.ok) {
      renderGmailBackfillCard(data);
      const bs = data.batch_summary || {};
      _emailNotify(
        `Backfill [${data.status}]: processed ${bs.batch_processed || 0}, moved ${bs.batch_moved || 0}, drafted ${bs.batch_drafted || 0}`,
        data.status === 'paused_auth' ? 'info' : 'success'
      );
      await fetchEmails();
    } else {
      _emailNotify(`Backfill error: ${data.error || res.statusText}`, 'error');
    }
  } catch (err) {
    console.error('Backfill batch error:', err);
    _emailNotify('Backfill batch failed to reach server', 'error');
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerText = '▶ Run / Resume Batch';
    }
  }
}

async function pauseGmailBackfill() {
  try {
    const res = await fetch('/api/emails/backfill/pause', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
    const data = await res.json();
    if (res.ok) {
      renderGmailBackfillCard(data);
      _emailNotify('Gmail backfill paused (cursor saved)', 'info');
    }
  } catch (err) {
    console.error('Pause backfill failed:', err);
  }
}

async function reconnectGmailFromUI() {
  try {
    const res = await fetch('/api/emails/reconnect', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
    const data = await res.json();
    if (data.connected_to_live_gmail) {
      _emailNotify('🟢 Live Gmail OAuth connected!', 'success');
    } else {
      _emailNotify(`🔐 Gmail needs 1-click browser sign-in (${data.auth_status || 'reauth_required'}) — click "Re-Authorize in Browser"`, 'error');
    }
    await fetchEmails();
  } catch (err) {
    console.error('Reconnect Gmail error:', err);
  }
}

async function reauthorizeGmailInBrowser() {
  const btn = document.getElementById('btnGmailReauthBrowser');
  if (btn) {
    btn.disabled = true;
    btn.textContent = '🌐 Opening Google Sign-In...';
  }
  try {
    const res = await fetch('/api/emails/reauthorize', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: '{}'
    });
    const data = await res.json();
    if (res.ok && (data.status === 'launched' || data.status === 'in_progress')) {
      _emailNotify('🌐 Opened Google Sign-In in your browser — click Allow and Email Intelligence will auto-resume!', 'info');
      let polls = 0;
      const pollTimer = setInterval(async () => {
        polls += 1;
        try {
          const hRes = await fetch('/api/emails/auth_health');
          const hData = await hRes.json();
          if (hData.connected_to_live_gmail) {
            clearInterval(pollTimer);
            _emailNotify('🟢 Gmail Re-Authorized & Backfill Auto-Resumed!', 'success');
            if (btn) { btn.disabled = false; btn.textContent = '🔐 Re-Authorize in Browser (1-Click)'; }
            await fetchEmails();
            return;
          }
          if (!hData.reauth_in_progress && polls >= 3) {
            clearInterval(pollTimer);
            if (btn) { btn.disabled = false; btn.textContent = '🔐 Re-Authorize in Browser (1-Click)'; }
            await fetchEmailBackfillStatus();
          }
        } catch (e) {}
        if (polls >= 30) {
          clearInterval(pollTimer);
          if (btn) { btn.disabled = false; btn.textContent = '🔐 Re-Authorize in Browser (1-Click)'; }
        }
      }, 2500);
    } else {
      if (data && data.needs_byo_oauth_client) {
        toggleByoGoogleOauthDrawer(true);
      }
      _emailNotify(`⚠️ Re-Auth error: ${data.message || data.error || 'Could not start OAuth flow'}`, 'error');
      if (btn) { btn.disabled = false; btn.textContent = '🔐 Re-Authorize in Browser (1-Click)'; }
    }
  } catch (err) {
    console.error('Reauthorize Gmail error:', err);
    _emailNotify('⚠️ Could not reach local AFCC server to launch Gmail OAuth', 'error');
    if (btn) { btn.disabled = false; btn.textContent = '🔐 Re-Authorize in Browser (1-Click)'; }
  }
}

async function loadByoGoogleOauthStatus() {
  const box = document.getElementById('byoOauthCurrentStatusBox');
  if (!box) return;
  try {
    const res = await fetch('/api/oauth/google/status');
    const st = await res.json();
    if (st.configured) {
      box.innerHTML =
        `🟢 <strong>Configured on This Laptop:</strong> Project <code>${escapeHtml(st.project_id || 'local')}</code> • ` +
        `Client ID <code>${escapeHtml(st.masked_client_id || '')}</code> • ` +
        `Encrypted at Rest: <strong>${st.encrypted_at_rest ? 'Yes (DPAPI + AES-256-GCM)' : 'Local'}</strong> • ` +
        `Gmail Token: <strong>${st.gmail_token_present ? 'Present' : 'Click Authorize My Gmail'}</strong>`;
    } else {
      box.innerHTML =
        `🟡 <strong>Not Configured on This Laptop Yet (Zero Shared Developer Credentials):</strong> ` +
        `Create your own free Google Cloud <em>Desktop app</em> OAuth Client ID and paste <code>credentials.json</code> (or Client ID + Secret) below.`;
    }
  } catch (err) {
    box.textContent = 'Could not read local Google OAuth vault status.';
  }
}

function toggleByoGoogleOauthDrawer(forceOpen = null) {
  const el = document.getElementById('gmailByoOauthDrawer');
  if (!el) return;
  const shouldShow = forceOpen !== null ? Boolean(forceOpen) : (el.style.display === 'none' || el.style.display === '');
  el.style.display = shouldShow ? 'block' : 'none';
  if (shouldShow) {
    loadByoGoogleOauthStatus();
  }
}

async function saveByoGoogleOauthClient() {
  const rawJson = (document.getElementById('byoOauthRawJsonInput')?.value || '').trim();
  const cid = (document.getElementById('byoOauthClientIdInput')?.value || '').trim();
  const sec = (document.getElementById('byoOauthClientSecretInput')?.value || '').trim();
  const proj = (document.getElementById('byoOauthProjectIdInput')?.value || '').trim();
  try {
    const res = await fetch('/api/oauth/google/configure', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        credentials_json: rawJson || null,
        client_id: cid,
        client_secret: sec,
        project_id: proj,
        reset_existing_tokens: true
      })
    });
    const data = await res.json();
    if (res.ok && data.status === 'configured') {
      if (document.getElementById('byoOauthRawJsonInput')) document.getElementById('byoOauthRawJsonInput').value = '';
      if (document.getElementById('byoOauthClientSecretInput')) document.getElementById('byoOauthClientSecretInput').value = '';
      _emailNotify(`🔒 Saved & DPAPI-encrypted your own Google OAuth Client (${data.masked_client_id})! Now click 'Authorize My Gmail'.`, 'success');
      await loadByoGoogleOauthStatus();
    } else {
      _emailNotify(`⚠️ ${data.error || 'Invalid Google OAuth credentials'}`, 'error');
    }
  } catch (err) {
    _emailNotify('⚠️ Failed to save Google OAuth credentials', 'error');
  }
}

async function resetLocalGoogleOauth() {
  if (!window.confirm('Wipe local Google OAuth Client credentials and tokens from this laptop?')) return;
  try {
    const res = await fetch('/api/oauth/google/reset', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ wipe_tokens: true })
    });
    if (res.ok) {
      _emailNotify('🗑️ Cleared local Google OAuth Client & tokens from this laptop.', 'info');
      await loadByoGoogleOauthStatus();
    }
  } catch (err) {
    _emailNotify('⚠️ Failed to reset local Google OAuth vault', 'error');
  }
}
window.toggleByoGoogleOauthDrawer = toggleByoGoogleOauthDrawer;
window.saveByoGoogleOauthClient = saveByoGoogleOauthClient;
window.resetLocalGoogleOauth = resetLocalGoogleOauth;

function renderEmailHealthBar() {
  const el = document.getElementById('gmailAgentHealthBar');
  if (!el) return;
  const a = globalEmailAnalytics || {};
  const health = Number(a.inbox_health_score ?? 100);
  const healthColor = health >= 80 ? '#34d399' : (health >= 60 ? '#fbbf24' : '#fb7185');
  const pendingReplies = Number(a.pending_replies ?? 0);
  const draftsReady = Number(a.drafts_ready ?? 0);
  const gmailDrafts = Number(a.gmail_drafts_synced ?? 0);
  const movedCount = Number(a.moved_to_folders_count ?? 0);
  const urgentCount = Number(a.urgent_count ?? 0);
  const rulesCount = Number(a.rules_count ?? 0);

  const cardStyle = 'padding: 8px 10px; border-radius: 8px; background: rgba(15, 23, 42, 0.5); border: 1px solid rgba(255,255,255,0.07);';
  el.innerHTML = `
    <div style="${cardStyle}">
      <div style="font-size: 10.5px; color: #94a3b8;">💚 Inbox Health</div>
      <div style="font-size: 16px; font-weight: 800; color: ${healthColor};">${health}/100</div>
    </div>
    <div style="${cardStyle} cursor: pointer;" onclick="filterEmails('Respond')">
      <div style="font-size: 10.5px; color: #94a3b8;">💬 Pending Replies</div>
      <div style="font-size: 16px; font-weight: 800; color: #f472b6;">${pendingReplies}</div>
    </div>
    <div style="${cardStyle} cursor: pointer;" onclick="filterEmails('DRAFTS')">
      <div style="font-size: 10.5px; color: #94a3b8;">✍️ Reply Drafts</div>
      <div style="font-size: 16px; font-weight: 800; color: #38bdf8;">${draftsReady} <span style="font-size: 10px; font-weight: 500; color: #94a3b8;">(${gmailDrafts} in Gmail)</span></div>
    </div>
    <div style="${cardStyle}">
      <div style="font-size: 10.5px; color: #94a3b8;">📦 Filed to Labels</div>
      <div style="font-size: 16px; font-weight: 800; color: #34d399;">${movedCount}</div>
    </div>
    <div style="${cardStyle}">
      <div style="font-size: 10.5px; color: #94a3b8;">🔥 High / Critical</div>
      <div style="font-size: 16px; font-weight: 800; color: #fbbf24;">${urgentCount}</div>
    </div>
    <div style="${cardStyle} cursor: pointer;" onclick="toggleEmailRulesDrawer()">
      <div style="font-size: 10.5px; color: #94a3b8;">🧠 Learned Rules</div>
      <div style="font-size: 16px; font-weight: 800; color: #d8b4fe;">${rulesCount}</div>
    </div>
  `;
}

async function saveEmailPreference(key, value) {
  try {
    const res = await fetch('/api/emails/preferences', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ [key]: value })
    });
    if (res.ok) {
      _emailNotify('Email automation preference updated', 'success');
    }
  } catch (err) {
    console.error('Failed to update email preference:', err);
  }
}

async function toggleEmailRulesDrawer() {
  const drawer = document.getElementById('gmailAgentRulesDrawer');
  if (!drawer) return;
  const opening = drawer.style.display === 'none' || !drawer.style.display;
  drawer.style.display = opening ? 'block' : 'none';
  if (opening) {
    await fetchEmailRules();
    renderNoisySenders();
  }
}

async function fetchEmailRules() {
  try {
    const res = await fetch('/api/emails/rules');
    const data = await res.json();
    globalEmailRules = Array.isArray(data.rules) ? data.rules : [];
    renderEmailRules();
  } catch (err) {
    console.error('Error fetching email rules:', err);
  }
}

function renderEmailRules() {
  const el = document.getElementById('gmailAgentRulesList');
  if (!el) return;
  if (!globalEmailRules.length) {
    el.innerHTML = `<div style="font-size: 11.5px; color: #94a3b8; padding: 8px 0;">No custom rules yet. Add a sender/domain rule above or move an email with "Learn rule" checked.</div>`;
    return;
  }
  el.innerHTML = globalEmailRules.map(r => `
    <div style="display: flex; justify-content: space-between; align-items: center; gap: 8px; padding: 6px 8px; border-radius: 6px; background: rgba(15,23,42,0.7); border: 1px solid rgba(255,255,255,0.06); font-size: 11.5px;">
      <div>
        <span class="badge" style="font-size: 10px; background: rgba(168,85,247,0.18); color: #d8b4fe;">${escapeHtml(r.match_type)}</span>
        <strong style="color: #f8fafc; margin-left: 4px;">${escapeHtml(r.match_value)}</strong>
        <span style="color: #94a3b8;"> → </span>
        <span class="badge badge-cat-${Number(r.target_category_id)}">${escapeHtml(r.target_category_name)}</span>
        ${r.is_vip ? '<span class="badge" style="font-size: 10px; background: rgba(251,191,36,0.18); color: #fbbf24; margin-left: 4px;">⭐ VIP</span>' : ''}
      </div>
      <button class="btn" style="font-size: 10px; padding: 2px 6px; color: #f87171;" onclick="deleteEmailRule(${Number(r.id)})">✕</button>
    </div>
  `).join('');
}

async function addEmailRuleFromUI() {
  const typeEl = document.getElementById('newEmailRuleType');
  const valEl = document.getElementById('newEmailRuleValue');
  const catEl = document.getElementById('newEmailRuleCategory');
  const vipEl = document.getElementById('newEmailRuleVip');
  const val = (valEl?.value || '').trim();
  if (!val) {
    _emailNotify('Enter a sender email, domain, or subject keyword', 'error');
    return;
  }
  try {
    const res = await fetch('/api/emails/rules', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        match_type: typeEl?.value || 'sender',
        match_value: val,
        target_category_id: Number(catEl?.value || 1),
        is_vip: Boolean(vipEl?.checked),
        auto_move: true
      })
    });
    const data = await res.json();
    if (res.ok) {
      if (valEl) valEl.value = '';
      if (vipEl) vipEl.checked = false;
      globalEmailRules = data.rules || [];
      renderEmailRules();
      _emailNotify(`Saved routing rule for "${val}"`, 'success');
    }
  } catch (err) {
    console.error('Failed to add email rule:', err);
  }
}

async function deleteEmailRule(ruleId) {
  try {
    const res = await fetch('/api/emails/rules/delete', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id: Number(ruleId) })
    });
    const data = await res.json();
    if (res.ok) {
      globalEmailRules = data.rules || [];
      renderEmailRules();
      _emailNotify('Email rule removed', 'info');
    }
  } catch (err) {
    console.error('Failed to delete email rule:', err);
  }
}

function renderNoisySenders() {
  const el = document.getElementById('gmailAgentNoisyList');
  if (!el) return;
  const noisy = (globalEmailAnalytics && Array.isArray(globalEmailAnalytics.top_noisy_senders))
    ? globalEmailAnalytics.top_noisy_senders
    : [];
  if (!noisy.length) {
    el.innerHTML = `<div style="font-size: 11.5px; color: #94a3b8; padding: 8px 0;">Inbox looks clean — no recurring bulk/ignore senders detected.</div>`;
    return;
  }
  el.innerHTML = noisy.map(n => `
    <div style="display: flex; justify-content: space-between; align-items: center; gap: 8px; padding: 6px 8px; border-radius: 6px; background: rgba(15,23,42,0.7); border: 1px solid rgba(255,255,255,0.06); font-size: 11.5px; flex-wrap: wrap;">
      <div style="flex: 1; min-width: 150px;">
        <strong style="color: #f8fafc;">${escapeHtml(n.sender)}</strong>
        <span style="color: #94a3b8; font-size: 10.5px;"> (${Number(n.count)} email${Number(n.count) > 1 ? 's' : ''} • ${escapeHtml(n.category_name)})</span>
      </div>
      <div style="display: flex; gap: 4px;">
        <button class="btn" style="font-size: 10px; padding: 2px 7px; color: #fbbf24;" onclick="bulkCleanSender('${encodeURIComponent(n.sender)}', 'move_ignore')">🚫 Ignore All</button>
        <button class="btn" style="font-size: 10px; padding: 2px 7px; color: #f87171;" onclick="bulkCleanSender('${encodeURIComponent(n.sender)}', 'unsubscribe_all')">🔕 Unsub All</button>
      </div>
    </div>
  `).join('');
}

async function bulkCleanSender(encodedSender, action) {
  const sender = decodeURIComponent(encodedSender || '');
  if (!sender) return;
  try {
    const res = await fetch('/api/emails/bulk_action', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ sender, action })
    });
    const data = await res.json();
    if (res.ok) {
      _emailNotify(`Processed ${data.processed_count || 0} email(s) from ${sender}`, 'success');
      await fetchEmails();
    }
  } catch (err) {
    console.error('Bulk sender cleanup error:', err);
  }
}

async function moveEmailToFolder(encodedId, targetCategory, learnRule = false) {
  const id = decodeURIComponent(encodedId || '');
  if (!id) return;
  try {
    const res = await fetch('/api/emails/move', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        id,
        target_category: targetCategory,
        remove_from_inbox: true,
        learn_rule: Boolean(learnRule),
        auto_draft_if_respond: true
      })
    });
    const data = await res.json();
    if (!res.ok || data.error) {
      _emailNotify(`Move failed: ${data.error || res.statusText}`, 'error');
      return;
    }
    const extra = data.draft ? ' + Reply draft created!' : '';
    const liveTag = data.moved_in_gmail ? ' (Moved in Gmail)' : ' (Updated locally)';
    _emailNotify(`Moved to ${data.label || data.category_name}${liveTag}${extra}`, 'success');
    await fetchEmails();
  } catch (err) {
    console.error('Failed to move email:', err);
    _emailNotify('Failed to move email', 'error');
  }
}

async function moveAllEmailsToGmailLabels() {
  const btn = document.getElementById('btnGmailMoveAll');
  if (btn) {
    btn.disabled = true;
    btn.innerText = '⏳ Moving...';
  }
  try {
    const res = await fetch('/api/emails/move_all', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ remove_from_inbox: true })
    });
    const data = await res.json();
    if (res.ok) {
      const mode = data.connected_to_live_gmail ? 'in live Gmail' : 'in local cache';
      _emailNotify(`Moved ${data.moved_count || 0} email(s) to their folder labels ${mode}`, 'success');
      await fetchEmails();
    }
  } catch (err) {
    console.error('Move all failed:', err);
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerText = '📦 Move All to Labels';
    }
  }
}

async function draftAllRespondEmails() {
  const btn = document.getElementById('btnGmailDraftRespond');
  if (btn) {
    btn.disabled = true;
    btn.innerText = '⏳ Drafting...';
  }
  const tone = document.getElementById('prefEmailDraftTone')?.value || 'professional';
  try {
    const res = await fetch('/api/emails/draft_respond_batch', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ tone, only_missing: false })
    });
    const data = await res.json();
    if (res.ok) {
      _emailNotify(
        `Drafted ${data.drafts_created || 0} reply draft(s) for Respond emails (${data.synced_to_gmail || 0} saved in Gmail Drafts)`,
        'success'
      );
      await fetchEmails();
    }
  } catch (err) {
    console.error('Batch draft failed:', err);
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerText = '✍️ Draft All Respond';
    }
  }
}

async function openOrGenerateDraftComposer(encodedId, forceRegenerate = false) {
  const id = decodeURIComponent(encodedId || '');
  const email = globalEmails.find(x => x.id === id);
  if (!email) return;

  openDraftComposers.add(id);
  if (!email.draft_body || forceRegenerate) {
    const toneEl = document.getElementById(`draftTone_${id}`);
    const tone = toneEl?.value || document.getElementById('prefEmailDraftTone')?.value || 'professional';
    try {
      const res = await fetch('/api/emails/draft_reply', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id, tone, force_regenerate: forceRegenerate })
      });
      const data = await res.json();
      if (res.ok && data.status === 'success') {
        email.draft_id = data.draft_id;
        email.draft_subject = data.draft_subject;
        email.draft_body = data.draft_body;
        email.draft_tone = data.draft_tone;
        email.draft_synced_to_gmail = Boolean(data.draft_synced_to_gmail);
        email.followup_status = 'draft_ready';
        _emailNotify(
          data.draft_synced_to_gmail
            ? 'Reply draft saved directly in Gmail Drafts!'
            : 'Reply draft generated (ready to sync to Gmail)',
          'success'
        );
      }
    } catch (err) {
      console.error('Failed to generate draft:', err);
    }
  }
  renderEmailList();
}

function closeDraftComposer(encodedId) {
  const id = decodeURIComponent(encodedId || '');
  openDraftComposers.delete(id);
  renderEmailList();
}

async function saveDraftToGmail(encodedId) {
  const id = decodeURIComponent(encodedId || '');
  const subjEl = document.getElementById(`draftSubject_${id}`);
  const bodyEl = document.getElementById(`draftBody_${id}`);
  const toneEl = document.getElementById(`draftTone_${id}`);
  const draftSubject = subjEl?.value || '';
  const draftBody = bodyEl?.value || '';
  const tone = toneEl?.value || 'professional';
  if (!draftBody.trim()) {
    _emailNotify('Draft body cannot be empty', 'error');
    return;
  }
  try {
    const res = await fetch('/api/emails/draft_reply', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        id,
        tone,
        draft_subject: draftSubject,
        draft_body: draftBody
      })
    });
    const data = await res.json();
    if (res.ok && data.status === 'success') {
      _emailNotify(
        data.draft_synced_to_gmail
          ? `Saved in Gmail Drafts (ID: ${data.draft_id})`
          : 'Draft saved locally (connect Gmail to sync to Drafts)',
        'success'
      );
      await fetchEmails();
    } else {
      _emailNotify(`Failed to save draft: ${data.error || 'Unknown error'}`, 'error');
    }
  } catch (err) {
    console.error('Error saving draft:', err);
  }
}

async function acknowledgeEmail(encodedId) {
  const id = decodeURIComponent(encodedId || '');
  const email = globalEmails.find(x => x.id === id);
  if (!email) return;

  // Optimistic instant acknowledgment & clear out of active unread feed
  const prevStatus = email.followup_status || 'none';
  email.followup_status = 'done';
  expandedEmailBodies.delete(id);
  openDraftComposers.delete(id);
  renderEmailList();

  try {
    const res = await fetch('/api/emails/followup', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id, followup_status: 'done', snooze_hours: 0 })
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || data.error) {
      email.followup_status = prevStatus;
      renderEmailList();
      _emailNotify(`Failed to mark read: ${data.error || res.statusText}`, 'error');
      return;
    }
    const gmailTag = data.marked_read_in_gmail ? ' & marked Read in Gmail' : '';
    _emailNotify(`👍 OK — cleared "${(email.subject || '').slice(0, 40)}"${gmailTag}`, 'success');
    await fetchEmails();
    if (typeof fetchBriefing === 'function') fetchBriefing(true);
  } catch (err) {
    email.followup_status = prevStatus;
    renderEmailList();
    console.error('Acknowledge email failed:', err);
    _emailNotify('Failed to mark email as read', 'error');
  }
}

async function setEmailFollowup(encodedId, statusVal, snoozeHours = 0) {
  const id = decodeURIComponent(encodedId || '');
  try {
    const res = await fetch('/api/emails/followup', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id, followup_status: statusVal, snooze_hours: snoozeHours })
    });
    if (res.ok) {
      _emailNotify(
        statusVal === 'snoozed' ? `Email snoozed for ${snoozeHours}h` : `Marked email as ${statusVal}`,
        'success'
      );
      await fetchEmails();
    }
  } catch (err) {
    console.error('Follow-up update failed:', err);
  }
}

async function fetchEmailProposals() {
  try {
    const res = await fetch('/api/emails/proposals');
    const data = await res.json();
    if (data && Array.isArray(data.proposals)) {
      globalEmailProposals = data.proposals;
      const unappCount = Number(data.unapproved_count || 0);
      const cleanAttCount = Number(data.clean_attachments_count || 0);
      const blockedAttCount = Number(data.blocked_attachments_count || 0);

      const pendingBadge = document.getElementById('emailPendingApprovalsBadge');
      if (pendingBadge) {
        pendingBadge.innerText = unappCount > 0
          ? `⏳ ${unappCount} Unapproved in Backlog`
          : '✓ All Proposals Reviewed';
      }
      const agentPendingBadge = document.getElementById('gmailAgentPendingBadge');
      if (agentPendingBadge) {
        agentPendingBadge.innerText = unappCount > 0
          ? `⏳ ${unappCount} Unapproved in Backlog`
          : '✓ All Proposals Reviewed';
      }
      const shieldBadge = document.getElementById('emailVirusShieldBadge');
      if (shieldBadge) {
        shieldBadge.innerText = blockedAttCount > 0
          ? `🚨 ${blockedAttCount} Threat Blocked • ${cleanAttCount} Clean`
          : `🛡️ Virus Scan: ${cleanAttCount} Attachment(s) CLEAN`;
      }
      renderEmailProposals();
      if (typeof fetchBacklog === 'function') {
        fetchBacklog();
      }
    }
  } catch (err) {
    console.error('Error fetching email proposals:', err);
  }
}

function renderEmailProposals() {
  const containers = [
    document.getElementById('emailProposalsList'),
    document.getElementById('gmailAgentProposalsList')
  ].filter(Boolean);
  if (containers.length === 0) return;

  if (!Array.isArray(globalEmailProposals) || globalEmailProposals.length === 0) {
    const emptyHtml = `<div style="padding: 10px; font-size: 12px; color: var(--text-muted); text-align: center;">No email or attachment proposals discovered yet. Click "🔄 Refresh Proposals" to inspect recent emails.</div>`;
    containers.forEach(c => { c.innerHTML = emptyHtml; });
    return;
  }

  const sorted = [...globalEmailProposals].sort((a, b) => {
    const rank = { unapproved: 0, blocked_virus: 1, approved: 2, rejected: 3 };
    return (rank[a.approval_status] ?? 9) - (rank[b.approval_status] ?? 9);
  });

  const html = sorted.map(prop => {
    const isUnapproved = prop.approval_status === 'unapproved';
    const isApproved = prop.approval_status === 'approved';
    const isRejected = prop.approval_status === 'rejected';
    const isBlocked = prop.approval_status === 'blocked_virus';
    const isNewAgent = prop.proposal_type === 'new_agent';
    const scan = prop.attachment_scan || {};
    const scanClean = scan.safe_to_use !== false;
    const shaShort = scan.sha256 ? String(scan.sha256).slice(0, 10) : 'verified';
    const blId = Number(prop.backlog_id || 0);

    const typeBadge = isNewAgent
      ? `<span class="badge" style="background: rgba(168, 85, 247, 0.18); color: #d8b4fe; border: 1px solid rgba(168, 85, 247, 0.4); font-size: 10.5px; font-weight: 700;">🤖 New Agent Proposal</span>`
      : `<span class="badge" style="background: rgba(0, 242, 254, 0.14); color: var(--accent-cyan); border: 1px solid rgba(0, 242, 254, 0.35); font-size: 10.5px; font-weight: 700;">📌 New AFCC Track Addition</span>`;

    const scanBadge = scanClean
      ? `<span class="badge" style="background: rgba(16, 185, 129, 0.15); color: #34d399; border: 1px solid rgba(16, 185, 129, 0.35); font-size: 10px;" title="Pre-download 4-Layer Antivirus Check Passed (SHA-256: ${escapeHtml(scan.sha256 || '')})">🛡️ Virus Scan: CLEAN (${escapeHtml(scan.filename || 'Email Body')} • ${escapeHtml(shaShort)})</span>`
      : `<span class="badge" style="background: rgba(239, 68, 68, 0.2); color: #f87171; border: 1px solid rgba(239, 68, 68, 0.45); font-size: 10px;">🚨 BLOCKED: ${escapeHtml(scan.threat_code || 'MALWARE')}</span>`;

    const backlogBadge = blId > 0
      ? `<span class="badge" style="background: ${isUnapproved ? 'rgba(244, 63, 94, 0.16)' : 'rgba(16, 185, 129, 0.15)'}; color: ${isUnapproved ? '#fb7185' : '#34d399'}; border: 1px solid ${isUnapproved ? 'rgba(244, 63, 94, 0.38)' : 'rgba(16, 185, 129, 0.35)'}; font-size: 10px; cursor: pointer;" onclick="FleetNavigator.switchAgent('backlog'); setTimeout(() => filterBacklogByStatus('${isUnapproved ? 'Unapproved' : 'ALL'}'), 120);" title="Click to view #BL-${blId} in Feature Backlog">📋 #BL-${blId} • ${escapeHtml(prop.backlog_status || (isUnapproved ? 'Unapproved' : 'Completed'))}</span>`
      : '';

    let actionsHtml = '';
    if (isUnapproved && !isBlocked) {
      actionsHtml = `
        <button title="Approve and implement this proposal in AFCC" class="btn btn-primary" style="font-size: 11px; padding: 4px 10px; background: rgba(16, 185, 129, 0.22); border: 1px solid rgba(16, 185, 129, 0.5); color: #34d399; font-weight: 700;" onclick="approveEmailProposal('${encodeURIComponent(prop.id)}', ${blId})">
          ✅ Approve &amp; Implement
        </button>
        <button title="Reject and defer this proposal" class="btn" style="font-size: 11px; padding: 4px 8px; color: #f87171; border-color: rgba(239, 68, 68, 0.35);" onclick="rejectEmailProposal('${encodeURIComponent(prop.id)}', ${blId})">
          ✕ Reject
        </button>
      `;
    } else if (isApproved) {
      const impl = prop.implemented_result || {};
      const openAgentBtn = impl.agent_id
        ? `<button title="Open newly created agent in AFCC" class="btn" style="font-size: 10.5px; padding: 3px 8px; color: var(--accent-cyan); border-color: rgba(0, 242, 254, 0.35);" onclick="FleetNavigator.switchAgent('${escapeHtml(impl.agent_id)}')">↗ Open Agent</button>`
        : '';
      actionsHtml = `
        <span class="badge" style="background: rgba(16, 185, 129, 0.16); color: #34d399; border: 1px solid rgba(16, 185, 129, 0.35); font-size: 10.5px; font-weight: 700;">✓ Approved &amp; Implemented</span>
        ${openAgentBtn}
      `;
    } else if (isRejected) {
      actionsHtml = `<span class="badge" style="background: rgba(148, 163, 184, 0.15); color: #94a3b8; font-size: 10.5px;">⏸️ Rejected / Deferred</span>`;
    }

    return `
      <div style="padding: 10px 12px; border-radius: 8px; background: rgba(15, 23, 42, 0.65); border: 1px solid ${isUnapproved ? 'rgba(244, 63, 94, 0.35)' : 'rgba(255, 255, 255, 0.08)'}; display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; flex-wrap: wrap;">
        <div style="flex: 1; min-width: 240px;">
          <div style="display: flex; align-items: center; gap: 6px; flex-wrap: wrap; margin-bottom: 4px;">
            ${typeBadge}
            ${scanBadge}
            ${backlogBadge}
          </div>
          <div style="font-size: 12.5px; font-weight: 700; color: #f8fafc;">${escapeHtml(prop.title)}</div>
          <div style="font-size: 11.5px; color: var(--text-muted); margin-top: 2px; line-height: 1.35;">${escapeHtml(prop.description)}</div>
        </div>
        <div style="display: flex; align-items: center; gap: 6px; flex-wrap: wrap;">
          ${actionsHtml}
        </div>
      </div>
    `;
  }).join('');

  containers.forEach(c => { c.innerHTML = html; });
}

async function approveEmailProposal(encodedProposalId, backlogId = 0) {
  const proposalId = decodeURIComponent(encodedProposalId || '');
  try {
    const res = await fetch('/api/emails/proposals/approve', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ proposal_id: proposalId, backlog_id: Number(backlogId || 0) })
    });
    const data = await res.json();
    if (!res.ok || data.error) {
      alert(`Failed to approve proposal: ${data.error || 'Unknown error'}`);
      return;
    }
    await fetchEmailProposals();
    if (typeof fetchTasks === 'function') fetchTasks();
    if (typeof fetchBriefing === 'function') fetchBriefing();
    if (typeof fetchBacklog === 'function') fetchBacklog();
    if (typeof FleetNavigator !== 'undefined' && typeof FleetNavigator.loadManifest === 'function') {
      FleetNavigator.loadManifest();
    }
  } catch (err) {
    console.error('Error approving email proposal:', err);
  }
}

async function rejectEmailProposal(encodedProposalId, backlogId = 0) {
  const proposalId = decodeURIComponent(encodedProposalId || '');
  try {
    const res = await fetch('/api/emails/proposals/reject', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ proposal_id: proposalId, backlog_id: Number(backlogId || 0) })
    });
    const data = await res.json();
    if (!res.ok || data.error) {
      alert(`Failed to reject proposal: ${data.error || 'Unknown error'}`);
      return;
    }
    await fetchEmailProposals();
    if (typeof fetchBacklog === 'function') fetchBacklog();
  } catch (err) {
    console.error('Error rejecting email proposal:', err);
  }
}

async function testAttachmentVirusShield() {
  try {
    const eicarRes = await fetch('/api/emails/attachments/scan', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        filename: 'Urgent_Invoice_Macro.pdf.exe',
        text_content: 'X5O!P%@AP[4\\PZX54(P^)7CC)7\x7d$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*',
        mime_type: 'application/octet-stream'
      })
    });
    const eicarData = await eicarRes.json();

    const cleanRes = await fetch('/api/emails/attachments/scan', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        filename: 'Stripe_Invoice_INV-2026-10-8941.pdf',
        content_base64: 'JVBERi0xLjQKJcOkw7zDtsOfCjEgMCBvYmoKPDwvVHlwZS9DYXRhbG9nPj4KZW5kb2JqCllPRgo=',
        mime_type: 'application/pdf'
      })
    });
    const cleanData = await cleanRes.json();

    const msgHtml = `
      <div style="display: flex; justify-content: space-between; align-items: flex-start; gap: 8px;">
        <div>
          <strong style="color: #34d399;">🛡️ 4-Layer Pre-Download Antivirus Verification Complete:</strong><br>
          • <strong>Malicious Test (<code>${escapeHtml(eicarData.filename)}</code>):</strong> <span style="color: #f87171; font-weight: 700;">${escapeHtml(eicarData.status)}</span> — ${escapeHtml(eicarData.threat_reason || '')} (Blocked in memory before download/use)<br>
          • <strong>Clean PDF Test (<code>${escapeHtml(cleanData.filename)}</code>):</strong> <span style="color: #34d399; font-weight: 700;">${escapeHtml(cleanData.status)}</span> — Passed ${(cleanData.checks_passed || []).length} security layers (SHA-256: <code>${escapeHtml(String(cleanData.sha256 || '').slice(0, 12))}...</code>)
        </div>
        <button title="Dismiss antivirus test banner" class="btn" style="padding: 2px 6px; font-size: 10px;" onclick="this.parentElement.parentElement.style.display='none'">✕</button>
      </div>
    `;

    ['emailVirusTestResultBanner', 'gmailAgentVirusTestBanner'].forEach(id => {
      const el = document.getElementById(id);
      if (el) {
        el.style.display = 'block';
        el.style.background = 'rgba(16, 185, 129, 0.12)';
        el.style.border = '1px solid rgba(16, 185, 129, 0.4)';
        el.style.color = '#f8fafc';
        el.innerHTML = msgHtml;
      }
    });
  } catch (err) {
    console.error('Error testing attachment virus shield:', err);
  }
}

function filterEmails(cat) {
  activeFilter = cat;
  document.querySelectorAll('.filter-btn').forEach(btn => {
    const oc = btn.getAttribute('onclick') || '';
    if (!oc.includes('filterEmails')) return;
    btn.classList.remove('active');
    if (oc.includes(`'${cat}'`)) {
      btn.classList.add('active');
    }
  });
  renderEmailList();
}

function setEmailSearchQuery(val) {
  emailSearchQuery = String(val || '').trim().toLowerCase();
  renderEmailList();
}

function setEmailSortMode(val) {
  emailSortMode = String(val || 'urgency');
  renderEmailList();
}

function toggleEmailBody(id) {
  if (expandedEmailBodies.has(id)) {
    expandedEmailBodies.delete(id);
  } else {
    expandedEmailBodies.add(id);
  }
  renderEmailList();
}

async function createTaskFromEmail(encodedId) {
  const id = decodeURIComponent(encodedId);
  const email = globalEmails.find(x => x.id === id);
  if (!email) return;

  const intel = email.extracted_intel || {};
  const extractedDue = (intel.deadlines && intel.deadlines[0]) ? intel.deadlines[0] : '';
  const extractedAmt = (intel.amounts && intel.amounts[0]) ? ` (${intel.amounts[0]})` : '';

  let taskTitle = '';
  let priority = (Number(email.urgency_score || 0) >= 75) ? 'P1' : 'P2';
  if (email.category_id === 0) {
    taskTitle = `Prep & Attend: ${email.subject.replace(/^(Invitation:\s*|New Event:\s*|Updated invitation:\s*)/i, '').trim()}`;
    priority = 'P1';
  } else if (email.category_id === 1) {
    const senderClean = (email.from || '').split('<')[0].replace(/['"]/g, '').trim() || 'Sender';
    taskTitle = `Reply to ${senderClean}: ${email.subject}`;
    priority = 'P1';
  } else if (email.category_id === 2) {
    taskTitle = `Review Note: ${email.subject}${extractedAmt}`;
    priority = 'P2';
  } else if (email.category_id === 3) {
    taskTitle = `Review FYI: ${email.subject}`;
    priority = 'P3';
  } else {
    taskTitle = `Filter: ${email.subject}`;
    priority = 'P3';
  }

  const taskDesc = `From: ${email.from}\nSubject: ${email.subject}${extractedDue ? `\nTimeline: ${extractedDue}` : ''}\n\nEmail Summary / Body:\n${email.snippet || email.body || ''}`.slice(0, 500);

  try {
    const res = await fetch('/api/tasks', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        title: taskTitle,
        description: taskDesc,
        priority: priority,
        due_date: extractedDue || null,
        source: 'Email'
      })
    });
    const data = await res.json();
    if (data.status === 'success' || data.id) {
      _emailNotify(`Added task "${taskTitle}" (${priority})`, 'success');
      if (typeof fetchTasks === 'function') fetchTasks();
      if (typeof fetchBriefing === 'function') fetchBriefing();
    } else {
      alert(`Failed to add task: ${data.error || 'Unknown error'}`);
    }
  } catch (err) {
    console.error('Failed to create task from email:', err);
    alert('Failed to add task from email.');
  }
}

function draftEmailReply(encodedId) {
  // Now opens the inline Gmail Draft Composer & persists directly to Gmail Drafts!
  return openOrGenerateDraftComposer(encodedId, false);
}

function renderEmailList() {
  const containers = [
    document.getElementById('emailList'),
    document.getElementById('gmailAgentEmailList')
  ].filter(Boolean);
  if (containers.length === 0) return;

  // Update OK'd filter pill counts in both Dashboard and Email Intelligence panel
  const okdCount = globalEmails.filter(e => e.followup_status === 'done').length;
  ['btnFilterAcknowledgedDash', 'btnFilterAcknowledgedAgent'].forEach(bid => {
    const bEl = document.getElementById(bid);
    if (bEl) bEl.innerText = `👍 OK'd (${okdCount})`;
  });

  let filtered = globalEmails.filter(e => {
    if (activeFilter === 'OKD') {
      if (e.followup_status !== 'done') return false;
    } else if (activeFilter === 'DRAFTS') {
      if (!e.draft_body || e.followup_status === 'done') return false;
    } else {
      // Hide already-OK'd emails from active unread folders so clicking OK clears them cleanly
      if (e.followup_status === 'done') return false;
      if (activeFilter !== 'ALL' && e.category_name !== activeFilter) return false;
    }
    if (emailSearchQuery) {
      const hay = `${e.subject || ''} ${e.from || ''} ${e.snippet || ''} ${e.moved_to_label || ''}`.toLowerCase();
      if (!hay.includes(emailSearchQuery)) return false;
    }
    return true;
  });

  if (emailSortMode === 'urgency') {
    filtered = [...filtered].sort((a, b) => Number(b.urgency_score || 0) - Number(a.urgency_score || 0));
  } else if (emailSortMode === 'needs_reply') {
    const rank = e => (e.category_id === 1 && e.followup_status !== 'done') ? 0 : (e.category_id === 0 ? 1 : 2);
    filtered = [...filtered].sort((a, b) => rank(a) - rank(b) || Number(b.urgency_score || 0) - Number(a.urgency_score || 0));
  }

  if (filtered.length === 0) {
    const emptyHtml = `<div style="text-align: center; padding: 24px; color: var(--text-muted); font-size: 13px;">No emails match the current filter.</div>`;
    containers.forEach(c => { c.innerHTML = emptyHtml; });
    return;
  }

  const listHtml = filtered.map(e => {
    const badgeClass = `badge-cat-${e.category_id}`;
    const isExpanded = expandedEmailBodies.has(e.id);
    const isDraftOpen = openDraftComposers.has(e.id);
    const emailContent = (e.body || e.snippet || '(No content available)').trim();
    const isLong = emailContent.length > 150 || emailContent.includes('\n');
    const intel = (e.extracted_intel && typeof e.extracted_intel === 'object') ? e.extracted_intel : {};
    const urgency = Number(e.urgency_score || 30);
    const tier = String(e.priority_tier || 'Normal');
    const replyBy = Number(e.reply_by_hours || 0);
    const encId = encodeURIComponent(e.id);

    // Urgency & VIP badges
    const urgColor = tier === 'Critical' ? '#f87171' : (tier === 'High' ? '#fbbf24' : '#94a3b8');
    const urgBg = tier === 'Critical' ? 'rgba(239,68,68,0.18)' : (tier === 'High' ? 'rgba(251,191,36,0.16)' : 'rgba(148,163,184,0.12)');
    const urgencyBadge = `<span class="badge" style="background: ${urgBg}; color: ${urgColor}; border: 1px solid ${urgColor}44; font-size: 10px;">${tier === 'Critical' ? '🔥' : (tier === 'High' ? '⚡' : '•')} ${escapeHtml(tier)} (${urgency})</span>`;
    const vipBadge = e.is_vip ? `<span class="badge" style="background: rgba(251,191,36,0.2); color: #fbbf24; border: 1px solid rgba(251,191,36,0.45); font-size: 10px;">⭐ VIP</span>` : '';
    const slaBadge = (e.category_id === 1 && replyBy > 0 && e.followup_status !== 'done')
      ? `<span class="badge" style="background: rgba(236,72,153,0.16); color: #f472b6; border: 1px solid rgba(236,72,153,0.38); font-size: 10px;">⏱️ Reply ≤ ${replyBy}h</span>`
      : '';
    const movedBadge = e.moved_to_label
      ? `<span class="badge" style="background: rgba(56,189,248,0.14); color: #38bdf8; border: 1px solid rgba(56,189,248,0.35); font-size: 10px;" title="Moved out of Inbox into Gmail label">📁 ${escapeHtml(e.moved_to_label)}</span>`
      : '';
    const draftBadge = e.draft_body
      ? `<span class="badge" style="background: rgba(16,185,129,0.16); color: #34d399; border: 1px solid rgba(16,185,129,0.4); font-size: 10px; cursor: pointer;" onclick="openOrGenerateDraftComposer('${encId}', false)" title="Click to preview/edit reply draft">✉️ ${e.draft_synced_to_gmail ? 'Saved in Gmail Drafts' : 'Draft Ready'}</span>`
      : '';
    const followupBadge = e.followup_status === 'done'
      ? `<span class="badge" style="background: rgba(16,185,129,0.15); color: #34d399; font-size: 10px;">✅ Done</span>`
      : (e.followup_status === 'snoozed'
        ? `<span class="badge" style="background: rgba(168,85,247,0.16); color: #d8b4fe; font-size: 10px;">⏰ Snoozed</span>`
        : '');

    // Extracted intelligence chips (deadlines, amounts, ref IDs, meeting join link)
    const chips = [];
    if (Array.isArray(intel.deadlines) && intel.deadlines.length) {
      chips.push(`<span class="badge" style="background: rgba(244,63,94,0.14); color: #fda4af; font-size: 10px;">⏰ ${escapeHtml(intel.deadlines[0])}</span>`);
    }
    if (Array.isArray(intel.amounts) && intel.amounts.length) {
      chips.push(`<span class="badge" style="background: rgba(251,191,36,0.14); color: #fde68a; font-size: 10px;">💰 ${escapeHtml(intel.amounts[0])}</span>`);
    }
    if (Array.isArray(intel.reference_ids) && intel.reference_ids.length) {
      chips.push(`<span class="badge" style="background: rgba(148,163,184,0.14); color: #cbd5e1; font-size: 10px;">🧾 ${escapeHtml(intel.reference_ids[0])}</span>`);
    }
    const meetingLink = (Array.isArray(intel.meeting_links) && intel.meeting_links[0] && String(intel.meeting_links[0]).startsWith('https://'))
      ? intel.meeting_links[0]
      : '';

    const attScans = Array.isArray(e.attachment_scans) ? e.attachment_scans : [];
    const attBadgesHtml = attScans.map(s => {
      const isClean = s.safe_to_use !== false;
      return `<span class="badge" style="background: ${isClean ? 'rgba(16, 185, 129, 0.14)' : 'rgba(239, 68, 68, 0.2)'}; color: ${isClean ? '#34d399' : '#f87171'}; border: 1px solid ${isClean ? 'rgba(16, 185, 129, 0.35)' : 'rgba(239, 68, 68, 0.45)'}; font-size: 10.5px;" title="Pre-download 4-Layer Antivirus Scan: ${escapeHtml(s.status || 'CLEAN')} (SHA-256: ${escapeHtml(s.sha256 || '')})">📎 ${escapeHtml(s.filename || 'attachment')} • 🛡️ ${escapeHtml(s.status || 'CLEAN')}</span>`;
    }).join(' ');

    let unsubActionHtml = '';
    if (e.unsubscribed) {
      unsubActionHtml = `<span class="badge" style="background: rgba(16, 185, 129, 0.15); color: #10b981; border: 1px solid rgba(16, 185, 129, 0.3); font-size: 11px;">✓ Unsubscribed</span>`;
    } else if (e.can_unsubscribe || e.category_id === 4 || e.unsubscribe_url) {
      const hasWebLink = e.unsubscribe_url && e.unsubscribe_url.startsWith('http');
      unsubActionHtml = `
        <button title="Unsubscribe from this sender" class="email-act-btn email-act-btn-unsub" onclick="unsubscribeEmail('${encId}')">🔕 Unsubscribe</button>
        ${hasWebLink ? `<a href="${encodeURI(e.unsubscribe_url)}" target="_blank" rel="noopener noreferrer" class="email-act-btn" style="color: var(--text-muted); font-size: 11px;" title="Open unsubscribe web page">↗ Unsub Page</a>` : ''}
      `;
    } else {
      unsubActionHtml = `<button title="Mute or block emails from this sender" class="email-act-btn email-act-btn-unsub" style="opacity: 0.85;" onclick="unsubscribeEmail('${encId}')">🔕 Mute</button>`;
    }

    // Inline Gmail Draft Composer Drawer
    const draftDrawerHtml = isDraftOpen ? `
      <div style="margin-top: 10px; padding: 12px; border-radius: 8px; background: rgba(15, 23, 42, 0.85); border: 1px solid rgba(56, 189, 248, 0.4);">
        <div style="display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap; margin-bottom: 8px;">
          <strong style="font-size: 12px; color: #38bdf8;">✍️ Gmail Threaded Reply Draft ${e.draft_synced_to_gmail ? '• ✅ Synced in Gmail Drafts' : '• Local Preview'}</strong>
          <div style="display: flex; gap: 6px; align-items: center;">
            <select id="draftTone_${escapeHtml(e.id)}" class="input" style="font-size: 11px; padding: 2px 6px;">
              <option value="professional" ${e.draft_tone === 'professional' ? 'selected' : ''}>Professional</option>
              <option value="concise" ${e.draft_tone === 'concise' ? 'selected' : ''}>Concise</option>
              <option value="friendly" ${e.draft_tone === 'friendly' ? 'selected' : ''}>Friendly</option>
            </select>
            <button class="btn" style="font-size: 10.5px; padding: 3px 8px;" onclick="openOrGenerateDraftComposer('${encId}', true)">🔄 Regenerate</button>
            <button class="btn" style="font-size: 10.5px; padding: 3px 7px;" onclick="closeDraftComposer('${encId}')">✕</button>
          </div>
        </div>
        <input id="draftSubject_${escapeHtml(e.id)}" type="text" class="input" value="${escapeHtml(e.draft_subject || ('Re: ' + (e.subject || '')))}" style="width: 100%; font-size: 12px; padding: 5px 8px; margin-bottom: 6px; box-sizing: border-box;" />
        <textarea id="draftBody_${escapeHtml(e.id)}" rows="6" class="input" style="width: 100%; font-size: 12px; padding: 8px; line-height: 1.45; box-sizing: border-box; font-family: inherit;">${escapeHtml(e.draft_body || '')}</textarea>
        <div style="display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap; margin-top: 8px;">
          <span style="font-size: 11px; color: #94a3b8;">Draft ID: <code>${escapeHtml(e.draft_id || 'pending')}</code></span>
          <div style="display: flex; gap: 6px;">
            <a href="https://mail.google.com/mail/u/0/#drafts" target="_blank" rel="noopener noreferrer" class="btn" style="font-size: 11px; padding: 4px 9px;">🌐 Open Gmail Drafts</a>
            <button class="btn btn-primary" style="font-size: 11px; padding: 4px 11px;" onclick="saveDraftToGmail('${encId}')">💾 Save to Gmail Drafts</button>
          </div>
        </div>
      </div>
    ` : '';

    return `
      <div class="email-item">
        <div class="email-header">
          <span class="email-subject">${escapeHtml(e.subject)}</span>
          <div style="display: flex; align-items: center; gap: 5px; flex-wrap: wrap;">
            ${vipBadge}
            ${urgencyBadge}
            ${slaBadge}
            ${movedBadge}
            ${draftBadge}
            ${followupBadge}
            ${attBadgesHtml}
            <span class="badge ${badgeClass}">${escapeHtml(e.category_name)}</span>
          </div>
        </div>
        <div class="email-from">From: ${escapeHtml(e.from)}</div>
        <div class="email-reason" style="display: flex; align-items: center; gap: 6px; flex-wrap: wrap;">
          <span>Matched via: ${escapeHtml(e.reason)}</span>
          ${chips.join(' ')}
        </div>

        <!-- Email Body View -->
        <div class="email-body-box ${isExpanded || !isLong ? '' : 'email-body-collapsed'}" id="emailBodyBox_${escapeHtml(e.id)}">
          ${escapeHtml(emailContent)}
        </div>
        ${isLong ? `
          <div style="margin-top: 4px;">
            <button title="Expand or collapse full email body" class="btn" style="font-size: 11px; padding: 2px 8px; color: var(--accent-cyan); border-color: rgba(0, 242, 254, 0.3); cursor: pointer;" onclick="toggleEmailBody('${escapeHtml(e.id)}')">
              ${isExpanded ? '▲ Collapse Body' : '▼ View Full Body'}
            </button>
          </div>
        ` : ''}

        <!-- Action Buttons Toolbar -->
        <div class="email-actions" style="display: flex; align-items: center; gap: 6px; flex-wrap: wrap;">
          ${e.followup_status !== 'done' ? `
            <button title="Mark as read / OK and clear from active feed (also marks Read in Gmail)" class="email-act-btn" style="background: rgba(16, 185, 129, 0.2); color: #34d399; border-color: rgba(16, 185, 129, 0.5); font-weight: 700;" onclick="acknowledgeEmail('${encId}')">👍 OK / Mark Read</button>
          ` : `
            <button title="Move back to active feed" class="email-act-btn" style="color: #38bdf8; border-color: rgba(56, 189, 248, 0.4);" onclick="setEmailFollowup('${encId}', 'needs_reply', 0)">↩️ Reopen</button>
          `}
          ${meetingLink ? `<a href="${encodeURI(meetingLink)}" target="_blank" rel="noopener noreferrer" class="email-act-btn" style="background: rgba(168,85,247,0.2); color: #d8b4fe; border-color: rgba(168,85,247,0.45);" title="Join meeting link">🎥 Join Meeting</a>` : ''}
          <button title="Create a smart AFCC priority task with extracted deadline" class="email-act-btn email-act-btn-task" onclick="createTaskFromEmail('${encId}')">
            ➕ Add to Tasks
          </button>
          <button title="Generate or edit threaded reply draft stored in Gmail Drafts" class="email-act-btn email-act-btn-reply" onclick="draftEmailReply('${encId}')">
            ${e.draft_body ? '📝 Edit Gmail Draft' : '✉️ Draft in Gmail'}
          </button>

          <!-- 1-Click Gmail Folder Move Picker -->
          <span style="display: inline-flex; align-items: center; gap: 4px; background: rgba(15,23,42,0.55); border: 1px solid rgba(56,189,248,0.28); border-radius: 6px; padding: 2px 6px;">
            <span style="font-size: 10.5px; color: #38bdf8;">📁 Move:</span>
            <select id="moveFolderSel_${escapeHtml(e.id)}" style="background: transparent; color: #f8fafc; border: none; font-size: 11px; outline: none; cursor: pointer;">
              <option value="0" style="background:#0f172a;" ${e.category_id === 0 ? 'selected' : ''}>Meetings</option>
              <option value="1" style="background:#0f172a;" ${e.category_id === 1 ? 'selected' : ''}>Respond</option>
              <option value="2" style="background:#0f172a;" ${e.category_id === 2 ? 'selected' : ''}>Note</option>
              <option value="3" style="background:#0f172a;" ${e.category_id === 3 ? 'selected' : ''}>FYI</option>
              <option value="4" style="background:#0f172a;" ${e.category_id === 4 ? 'selected' : ''}>Ignore</option>
            </select>
            <label title="Remember this sender's folder for future syncs" style="font-size: 10px; color: #94a3b8; display: inline-flex; align-items: center; gap: 2px; cursor: pointer;">
              <input type="checkbox" id="moveLearn_${escapeHtml(e.id)}" style="margin: 0;" /> Learn
            </label>
            <button class="btn" style="font-size: 10px; padding: 1px 6px; color: #38bdf8;" onclick="moveEmailToFolder('${encId}', Number(document.getElementById('moveFolderSel_${escapeHtml(e.id)}').value), Boolean(document.getElementById('moveLearn_${escapeHtml(e.id)}').checked))">Go</button>
          </span>

          ${e.followup_status !== 'done' ? `
            <button title="Snooze this email for 4 hours" class="email-act-btn" style="color: #d8b4fe; border-color: rgba(168,85,247,0.35);" onclick="setEmailFollowup('${encId}', 'snoozed', 4)">⏰ 4h</button>
          ` : ''}

          ${unsubActionHtml}
          <a href="https://mail.google.com/mail/u/0/#search/${encodeURIComponent(e.subject || e.id)}" target="_blank" rel="noopener noreferrer" class="email-act-btn" title="Open search in Gmail">
            🌐 Gmail
          </a>
        </div>
        ${draftDrawerHtml}
      </div>
    `;
  }).join('');

  containers.forEach(c => { c.innerHTML = listHtml; });
}

async function unsubscribeEmail(encodedId) {
  const id = decodeURIComponent(encodedId);
  const email = globalEmails.find(x => x.id === id);
  if (!email) return;
  const fromName = email.from || 'this sender';
  if (!confirm(`Unsubscribe from emails sent by "${fromName}"?`)) return;

  try {
    const res = await fetch('/api/emails/unsubscribe', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        id: email.id,
        url: email.unsubscribe_url || '',
        type: email.unsubscribe_type || 'http',
        sender: email.from || '',
        subject: email.subject || ''
      })
    });
    const data = await res.json();
    if (data.status === 'success') {
      email.unsubscribed = true;
      renderEmailList();
      if (typeof fetchLogs === 'function') fetchLogs();
    }
  } catch (err) {
    console.error('Failed to unsubscribe:', err);
  }
}

async function syncEmails(forceRefresh = false) {
  const btns = [
    document.getElementById('btnSyncEmails'),
    document.getElementById('btnSyncEmailsAgent')
  ].filter(Boolean);
  btns.forEach(b => {
    b.dataset.origLabel = b.innerText;
    b.innerText = '⏳ Syncing...';
    b.disabled = true;
  });

  try {
    const res = await fetch('/api/emails/sync', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ dry_run: false, force_refresh: forceRefresh })
    });
    const data = await res.json();
    if (res.ok) {
      _emailNotify(
        `Synced ${data.total_processed || 0} emails • Moved ${data.moved_count || 0} to labels • Drafted ${data.drafts_created || 0} replies`,
        'success'
      );
    }
    await fetchEmails();
    if (typeof fetchLogs === 'function') await fetchLogs();
  } catch (e) {
    console.error(e);
  } finally {
    btns.forEach(b => {
      b.innerText = b.dataset.origLabel || '🔄 Sync & Triage';
      b.disabled = false;
    });
  }
}

window.fetchEmails = fetchEmails;
window.fetchEmailProposals = fetchEmailProposals;
window.renderEmailProposals = renderEmailProposals;
window.approveEmailProposal = approveEmailProposal;
window.rejectEmailProposal = rejectEmailProposal;
window.testAttachmentVirusShield = testAttachmentVirusShield;
window.filterEmails = filterEmails;
window.setEmailSearchQuery = setEmailSearchQuery;
window.setEmailSortMode = setEmailSortMode;
window.toggleEmailBody = toggleEmailBody;
window.createTaskFromEmail = createTaskFromEmail;
window.draftEmailReply = draftEmailReply;
window.openOrGenerateDraftComposer = openOrGenerateDraftComposer;
window.closeDraftComposer = closeDraftComposer;
window.saveDraftToGmail = saveDraftToGmail;
window.moveEmailToFolder = moveEmailToFolder;
window.moveAllEmailsToGmailLabels = moveAllEmailsToGmailLabels;
window.draftAllRespondEmails = draftAllRespondEmails;
window.acknowledgeEmail = acknowledgeEmail;
window.setEmailFollowup = setEmailFollowup;
window.toggleEmailRulesDrawer = toggleEmailRulesDrawer;
window.fetchEmailRules = fetchEmailRules;
window.addEmailRuleFromUI = addEmailRuleFromUI;
window.deleteEmailRule = deleteEmailRule;
window.bulkCleanSender = bulkCleanSender;
window.saveEmailPreference = saveEmailPreference;
window.renderEmailList = renderEmailList;
window.unsubscribeEmail = unsubscribeEmail;
window.fetchEmailBackfillStatus = fetchEmailBackfillStatus;
window.runGmailBackfillBatch = runGmailBackfillBatch;
window.pauseGmailBackfill = pauseGmailBackfill;
window.reconnectGmailFromUI = reconnectGmailFromUI;
window.syncEmails = syncEmails;
window.syncEmailsNow = () => syncEmails(true);
