// --- Morning Briefing Engine & Calendar Agenda Action Controls ---
let globalBriefingMeetings = [];

function _briefingToast(msg, kind = 'info') {
  if (typeof AFCCUI !== 'undefined' && typeof AFCCUI.showToast === 'function') {
    AFCCUI.showToast(msg, kind);
  }
}

async function fetchBriefing(forceRefresh = false) {
  try {
    const res = await fetch('/api/briefing');
    const data = await res.json();
    if (!forceRefresh && typeof window._afccHasPayloadChanged === 'function' && !window._afccHasPayloadChanged('briefing', data)) {
      return;
    }
    document.getElementById('greetingText').innerText = `${data.greeting} • ${data.date} (${data.time})`;
    document.getElementById('briefingHeadline').innerText = data.headline;

    const stats = data.summary_stats || {};
    const customAlerts = Array.isArray(data.custom_agent_alerts) ? data.custom_agent_alerts : [];
    const customCount = Number(stats.custom_alerts_count || customAlerts.length || 0);
    const customPillHtml = customCount > 0 ? `
      <div class="stat-pill">
        <span class="label">Custom Alerts</span>
        <span class="val" style="color: #fbbf24;">${customCount}</span>
      </div>
    ` : '';

    document.getElementById('statsContainer').innerHTML = `
      <div class="stat-pill">
        <span class="label">High Priority</span>
        <span class="val" style="color: var(--accent-pink);">${stats.p1_count || 0}</span>
      </div>
      <div class="stat-pill">
        <span class="label">Open Tasks</span>
        <span class="val">${stats.pending_count || 0}</span>
      </div>
      <div class="stat-pill">
        <span class="label">Completed</span>
        <span class="val" style="color: var(--accent-green);">${stats.completed_count || 0}</span>
      </div>
      <div class="stat-pill">
        <span class="label">Habits Done</span>
        <span class="val" style="color: var(--accent-cyan);">${stats.routines_done || 0}/${stats.routines_total || 0}</span>
      </div>
      ${customPillHtml}
    `;

    globalBriefingMeetings = Array.isArray(data.upcoming_meetings) ? data.upcoming_meetings : [];
    renderBriefingMeetings();

    // Phase 4: Custom Studio Agent Alerts & Upcoming Renewals Rollup ($0.00 SQLite)
    let customContainer = document.getElementById('briefingCustomAgentsContainer');
    if (!customContainer) {
      const briefingBox = document.getElementById('briefingBox');
      if (briefingBox) {
        customContainer = document.createElement('div');
        customContainer.id = 'briefingCustomAgentsContainer';
        customContainer.style.cssText = 'display: none; margin-top: 12px; padding: 11px 14px; border-radius: 8px; background: rgba(245, 158, 11, 0.09); border: 1px solid rgba(245, 158, 11, 0.3);';
        briefingBox.appendChild(customContainer);
      }
    }
    if (customContainer) {
      if (customAlerts.length > 0) {
        customContainer.style.display = 'block';
        customContainer.innerHTML = `
          <div style="display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px; margin-bottom: 8px;">
            <span style="font-weight: 700; font-size: 12.5px; color: #fbbf24; display: flex; align-items: center; gap: 6px;">
              🛡️ Custom Agent Alerts & Upcoming Renewals (${customCount})
            </span>
            <span style="font-size: 11px; color: var(--text-muted);">Click any alert to open agent workspace</span>
          </div>
          <div style="display: flex; flex-wrap: wrap; gap: 8px;">
            ${customAlerts.map(al => {
              const isOverdue = al.urgency === 'overdue' || (typeof al.days_left === 'number' && al.days_left < 0);
              const badgeCol = isOverdue ? '#f87171' : '#fbbf24';
              let timing = '';
              if (al.kind === 'deadline') {
                const dl = Number(al.days_left || 0);
                timing = dl < 0 ? `${Math.abs(dl)}d OVERDUE` : (dl === 0 ? 'DUE TODAY' : `in ${dl}d`);
              } else {
                timing = 'WARNING';
              }
              const safeAgId = escapeHtml(al.agent_id || '');
              return `
                <button type="button" class="btn" title="Open ${escapeHtml(al.agent_name || al.agent_id)}"
                  onclick="if(window.FleetNavigator){FleetNavigator.switchAgent('${safeAgId}');}"
                  style="padding: 6px 11px; font-size: 11.5px; border-radius: 8px; background: rgba(15, 23, 42, 0.78); border: 1px solid ${badgeCol}55; color: var(--text); display: inline-flex; align-items: center; gap: 7px;">
                  <span>${escapeHtml(al.agent_icon || '✨')}</span>
                  <strong style="color: #f8fafc;">${escapeHtml(al.title || '')}</strong>
                  <span style="color: var(--text-muted); font-size: 10.5px;">(${escapeHtml(al.agent_name || al.agent_id)})</span>
                  <span style="padding: 1px 6px; border-radius: 999px; font-size: 10px; font-weight: 700; background: ${badgeCol}22; color: ${badgeCol};">${escapeHtml(timing)}</span>
                </button>
              `;
            }).join('')}
          </div>
        `;
      } else {
        customContainer.style.display = 'none';
      }
    }
  } catch (e) {
    console.error(e);
  }
}

function renderBriefingMeetings() {
  const meetingsContainer = document.getElementById('briefingMeetingsContainer');
  if (!meetingsContainer) return;

  if (!Array.isArray(globalBriefingMeetings) || globalBriefingMeetings.length === 0) {
    meetingsContainer.style.display = 'none';
    meetingsContainer.innerHTML = '';
    return;
  }

  meetingsContainer.style.display = 'block';
  meetingsContainer.innerHTML = `
    <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px; gap: 8px; flex-wrap: wrap;">
      <span style="font-weight: 700; font-size: 12.5px; color: var(--accent-purple); display: flex; align-items: center; gap: 6px;">
        📅 Calendar Agenda &amp; Meeting Prep (${globalBriefingMeetings.length})
      </span>
      <span style="font-size: 11px; color: var(--text-muted);">Auto-Synthesized from Inbox</span>
    </div>
    ${globalBriefingMeetings.map((m, idx) => {
      const msgId = String(m.message_id || m.id || '');
      const hasMsgId = Boolean(msgId);
      const joinUrl = (m.join_url && String(m.join_url).startsWith('https://')) ? m.join_url : '';
      const gmailSearchUrl = `https://mail.google.com/mail/u/0/#search/${encodeURIComponent(m.subject || m.title || '')}`;
      const btnBase = 'font-size: 10.5px; padding: 3px 8px; border-radius: 6px; cursor: pointer; display: inline-flex; align-items: center; gap: 4px; text-decoration: none;';

      return `
        <div id="briefingMeetingItem_${idx}" style="margin-bottom: 9px; padding-bottom: 9px; border-bottom: 1px solid rgba(168, 85, 247, 0.15);">
          <div style="display: flex; align-items: center; gap: 6px; font-weight: 600; font-size: 12.5px; color: var(--text); flex-wrap: wrap;">
            <span>${escapeHtml(m.title)}</span>
            <span style="font-size: 10px; padding: 1px 6px; border-radius: 4px; background: rgba(168, 85, 247, 0.2); color: var(--accent-purple); border: 1px solid rgba(168, 85, 247, 0.3);">${escapeHtml(m.platform)}</span>
            <span style="font-size: 11px; color: var(--text-muted); font-weight: 400;">(${escapeHtml(m.time)})</span>
            ${m.has_draft ? `<span style="font-size: 10px; padding: 1px 6px; border-radius: 4px; background: rgba(16, 185, 129, 0.16); color: #34d399; border: 1px solid rgba(16, 185, 129, 0.35);">✉️ RSVP Draft Ready</span>` : ''}
          </div>
          <div style="margin-top: 4px; padding-left: 10px;">
            ${(m.prep_notes || []).map(note => `<div style="font-size: 11.5px; color: var(--text-muted); margin-top: 2px;">💡 <span style="color: var(--text);">${escapeHtml(note)}</span></div>`).join('')}
          </div>
          <div style="margin-top: 7px; padding-left: 10px; display: flex; align-items: center; gap: 6px; flex-wrap: wrap;">
            ${joinUrl ? `
              <a href="${encodeURI(joinUrl)}" target="_blank" rel="noopener noreferrer" class="btn" title="Open meeting link"
                 style="${btnBase} background: rgba(168, 85, 247, 0.22); color: #d8b4fe; border: 1px solid rgba(168, 85, 247, 0.48);">
                🎥 Join Meeting
              </a>
            ` : ''}
            <button type="button" class="btn" title="Add a P1 preparation task to Daily Tasks & Goals"
                    onclick="createMeetingPrepTask(${idx})"
                    style="${btnBase} background: rgba(0, 242, 254, 0.12); color: var(--accent-cyan); border: 1px solid rgba(0, 242, 254, 0.35);">
              ➕ Add Prep Task
            </button>
            ${hasMsgId ? `
              <button type="button" class="btn" title="Generate a threaded RSVP / reply draft stored in Gmail Drafts"
                      onclick="draftMeetingRsvp(${idx})"
                      style="${btnBase} background: rgba(236, 72, 153, 0.14); color: #f472b6; border: 1px solid rgba(236, 72, 153, 0.38);">
                ✉️ ${m.has_draft ? 'Update RSVP Draft' : 'Draft RSVP'}
              </button>
              <button type="button" class="btn" title="Mark meeting as done and clear from agenda"
                      onclick="handleMeetingAgendaAction(${idx}, 'done')"
                      style="${btnBase} background: rgba(16, 185, 129, 0.14); color: #34d399; border: 1px solid rgba(16, 185, 129, 0.38);">
                ✅ Done
              </button>
              <button type="button" class="btn" title="Snooze this meeting reminder for 4 hours"
                      onclick="handleMeetingAgendaAction(${idx}, 'snooze')"
                      style="${btnBase} background: rgba(251, 191, 36, 0.12); color: #fbbf24; border: 1px solid rgba(251, 191, 36, 0.35);">
                ⏰ Snooze 4h
              </button>
              <button type="button" class="btn" title="Ignore this item and move email out of Meetings into Ignore label"
                      onclick="handleMeetingAgendaAction(${idx}, 'ignore')"
                      style="${btnBase} background: rgba(239, 68, 68, 0.14); color: #f87171; border: 1px solid rgba(239, 68, 68, 0.4);">
                🚫 Ignore
              </button>
            ` : ''}
            <a href="${gmailSearchUrl}" target="_blank" rel="noopener noreferrer" class="btn" title="Open original email in Gmail"
               style="${btnBase} color: var(--text-muted); border: 1px solid rgba(255,255,255,0.12);">
              🌐 Gmail
            </a>
          </div>
        </div>
      `;
    }).join('')}
  `;
}

async function handleMeetingAgendaAction(idx, action) {
  const m = globalBriefingMeetings[idx];
  if (!m) return;
  const msgId = String(m.message_id || m.id || '');
  if (!msgId) return;

  // Optimistic removal from agenda for snappy feedback
  const backup = [...globalBriefingMeetings];
  globalBriefingMeetings = globalBriefingMeetings.filter((_, i) => i !== idx);
  renderBriefingMeetings();

  try {
    let res;
    if (action === 'ignore') {
      res = await fetch('/api/emails/move', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          id: msgId,
          target_category: 'Ignore',
          remove_from_inbox: true,
          learn_rule: false,
          auto_draft_if_respond: false
        })
      });
    } else if (action === 'snooze') {
      res = await fetch('/api/emails/followup', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          id: msgId,
          followup_status: 'snoozed',
          snooze_hours: 4
        })
      });
    } else {
      res = await fetch('/api/emails/followup', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          id: msgId,
          followup_status: 'done',
          snooze_hours: 0
        })
      });
    }

    const data = await res.json().catch(() => ({}));
    if (!res.ok || data.error) {
      globalBriefingMeetings = backup;
      renderBriefingMeetings();
      _briefingToast(`Action failed: ${data.error || res.statusText}`, 'error');
      return;
    }

    if (action === 'ignore') {
      _briefingToast(`Ignored & moved "${m.title}" to Ignore`, 'success');
    } else if (action === 'snooze') {
      _briefingToast(`Snoozed "${m.title}" for 4 hours`, 'info');
    } else {
      _briefingToast(`Marked "${m.title}" as Done`, 'success');
    }

    await fetchBriefing(true);
    if (typeof fetchEmails === 'function') fetchEmails();
  } catch (err) {
    console.error('Meeting agenda action failed:', err);
    globalBriefingMeetings = backup;
    renderBriefingMeetings();
    _briefingToast('Failed to update meeting item', 'error');
  }
}

async function createMeetingPrepTask(idx) {
  const m = globalBriefingMeetings[idx];
  if (!m) return;
  const prepBullets = (m.prep_notes || []).map(n => `• ${n}`).join('\n');
  const title = `Prep & Attend: ${m.title}`;
  const desc = `Platform: ${m.platform} (${m.time})\nFrom: ${m.sender || 'Calendar Invite'}\n${m.join_url ? `Join: ${m.join_url}\n` : ''}\nPrep Notes:\n${prepBullets}`.slice(0, 500);

  try {
    const res = await fetch('/api/tasks', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        title,
        description: desc,
        priority: 'P1',
        source: 'Meeting'
      })
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok && (data.id || data.status === 'created' || data.status === 'success')) {
      _briefingToast(`Added P1 prep task: "${title}"`, 'success');
      if (typeof fetchTasks === 'function') fetchTasks(true);
      await fetchBriefing(true);
    } else {
      _briefingToast(`Failed to create prep task: ${data.error || res.statusText}`, 'error');
    }
  } catch (err) {
    console.error('Failed to create meeting prep task:', err);
    _briefingToast('Failed to create meeting prep task', 'error');
  }
}

async function draftMeetingRsvp(idx) {
  const m = globalBriefingMeetings[idx];
  if (!m) return;
  const msgId = String(m.message_id || m.id || '');
  if (!msgId) return;

  try {
    const res = await fetch('/api/emails/draft_reply', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        id: msgId,
        tone: 'professional'
      })
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok && data.status === 'success') {
      m.has_draft = true;
      renderBriefingMeetings();
      _briefingToast(
        data.draft_synced_to_gmail
          ? `RSVP draft saved directly in Gmail Drafts for "${m.title}"`
          : `RSVP draft created for "${m.title}" (view in Email Intelligence)`,
        'success'
      );
      if (typeof fetchEmails === 'function') fetchEmails();
    } else {
      _briefingToast(`Failed to draft RSVP: ${data.error || res.statusText}`, 'error');
    }
  } catch (err) {
    console.error('Failed to draft meeting RSVP:', err);
    _briefingToast('Failed to draft RSVP', 'error');
  }
}

function speakBriefing() {
  if (!('speechSynthesis' in window)) {
    alert('Text-to-speech is not supported in this browser.');
    return;
  }
  const headline = document.getElementById('briefingHeadline')?.innerText || '';
  const greeting = document.getElementById('greetingText')?.innerText || '';
  const utterText = `${greeting}. ${headline}`;
  if (typeof window.speakAfccVoiceText === 'function') {
    window.speakAfccVoiceText(utterText);
    return;
  }
  window.speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(utterText);
  utterance.lang = 'en-IN';
  utterance.rate = 1.0;
  window.speechSynthesis.speak(utterance);
}

window.fetchBriefing = fetchBriefing;
window.renderBriefingMeetings = renderBriefingMeetings;
window.handleMeetingAgendaAction = handleMeetingAgendaAction;
window.createMeetingPrepTask = createMeetingPrepTask;
window.draftMeetingRsvp = draftMeetingRsvp;
window.speakBriefing = speakBriefing;
