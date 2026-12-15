/**
 * Unified Telegram & WhatsApp Messaging Hub Client Engine for AFCC (`remote_chat`).
 * Drives:
 *  - Telegram Personal (MTProto Telethon OTP/2FA login + live chats & replies)
 *  - Telegram Bot API (@BotFather token validation, polling, auto-commands)
 *  - WhatsApp Web QR Bridge (Localhost Node.js Baileys sidecar + live QR scan)
 *  - Official Meta WhatsApp Cloud API + wa.me click-to-chat fallback
 *  - Split-pane Unified Inbox, + Add to Tasks, OK/Mark Read, and Push Daily Briefing
 */

(function () {
  const RCState = {
    status: null,
    chats: [],
    messages: [],
    channelFilter: 'all',
    activeChatKey: '',
    activeChat: null,
    qrPollTimer: null,
    setupOpen: false,
    activeSetupTab: 'tg_personal',
  };

  function _esc(s) {
    if (typeof escapeHtml === 'function') return escapeHtml(String(s == null ? '' : s));
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function _setBanner(msg, color = '#7dd3fc') {
    const el = document.getElementById('rcStatusBanner');
    if (el) {
      el.textContent = msg;
      el.style.color = color;
    }
  }

  function _stopQrPolling() {
    if (RCState.qrPollTimer) {
      clearInterval(RCState.qrPollTimer);
      RCState.qrPollTimer = null;
    }
  }

  function _startQrPolling() {
    _stopQrPolling();
    RCState.qrPollTimer = setInterval(async () => {
      const panel = document.getElementById('panel-remote_chat');
      if (!panel) {
        _stopQrPolling();
        return;
      }
      try {
        const res = await fetch('/api/remote_chat/whatsapp/bridge/status');
        if (!res.ok) return;
        const data = await res.json();
        const br = data.bridge || {};
        renderWaBridgeCard(br);
        if (br.connection === 'connected') {
          _stopQrPolling();
          _setBanner('✅ WhatsApp Web QR Bridge linked! Syncing personal WhatsApp chats...', '#34d399');
          await syncAllChannels();
        } else if (!br.running || br.connection === 'stopped') {
          _stopQrPolling();
        }
      } catch {
        // ignore transient poll errors
      }
    }, 3000);
  }

  function _setBadge(id, text, color) {
    const el = document.getElementById(id);
    if (!el) return;
    el.textContent = text;
    el.style.color = color;
    el.style.background = `${color}22`;
    el.style.border = `1px solid ${color}55`;
  }

  function renderWaBridgeCard(br) {
    const conn = String(br?.connection || 'stopped');
    const qrBox = document.getElementById('rcWaQrBox');
    const meta = document.getElementById('rcMetaWaWeb');

    if (conn === 'connected') {
      _setBadge('rcBadgeWaWeb', '● Connected', '#34d399');
      const who = br?.me?.name || br?.me?.id || 'Linked Phone';
      if (meta) meta.textContent = `Linked: ${who} • ${br.chats_count || 0} chats cached`;
      if (qrBox) {
        qrBox.innerHTML = `<div style="color:#34d399; font-weight:700; font-size:13px;">✅ WhatsApp Linked!</div><div style="color:#cbd5e1; margin-top:6px;">Account: ${_esc(who)}</div><div style="color:var(--text-muted); margin-top:4px;">${br.chats_count || 0} chats • ${br.messages_count || 0} messages live</div>`;
      }
    } else if (conn === 'qr_ready' && br.qr_data_url) {
      _setBadge('rcBadgeWaWeb', '📷 Scan QR', '#fbbf24');
      if (meta) meta.textContent = 'QR ready! Open WhatsApp → Linked Devices → Scan QR.';
      if (qrBox) {
        qrBox.innerHTML = `
          <img src="${_esc(br.qr_data_url)}" alt="WhatsApp QR Code" style="width:205px; height:205px; border-radius:8px; background:#fff; padding:6px;">
          <div style="color:#fde047; font-size:10.5px; margin-top:6px; font-weight:600;">Scan with WhatsApp → Linked Devices</div>
        `;
      }
    } else if (conn === 'connecting' || conn === 'starting') {
      _setBadge('rcBadgeWaWeb', '⏳ Starting...', '#38bdf8');
      if (meta) meta.textContent = 'Connecting local WhatsApp Web bridge...';
      if (qrBox) qrBox.innerHTML = `<div style="color:#38bdf8;">⏳ Generating WhatsApp QR code...</div>`;
    } else {
      _setBadge('rcBadgeWaWeb', br?.baileys_installed === false ? 'Setup Needed' : 'Stopped', '#94a3b8');
      if (meta) {
        meta.textContent = br?.last_error
          ? `Last error: ${br.last_error}`
          : 'Click "Start & QR" to link personal WhatsApp locally.';
      }
      if (qrBox) {
        qrBox.innerHTML = `<div style="color:var(--text-muted);">Bridge stopped. Click <strong>"🚀 Start Bridge &amp; Show QR"</strong> to link your phone.</div>`;
      }
    }
  }

  function renderStatusCards() {
    const st = RCState.status;
    if (!st) return;
    const tg = st.telegram || {};
    const tgP = tg.personal || {};
    const tgB = tg.bot || {};
    const wa = st.whatsapp || {};
    const waC = wa.cloud || {};
    const waW = wa.web_bridge || {};
    const unr = st.unread || {};

    const unreadBadge = document.getElementById('rcUnreadTotalBadge');
    if (unreadBadge) {
      unreadBadge.textContent = `${unr.total_unread || 0} Unread • ${unr.total_chats || 0} Chats`;
    }

    // 1. Telegram Personal
    const metaP = document.getElementById('rcMetaTgPersonal');
    if (tgP.authorized) {
      _setBadge('rcBadgeTgPersonal', '● Linked', '#34d399');
      if (metaP) metaP.textContent = `${tgP.user_name || 'Personal Account'} ${tgP.username || ''}`.trim();
    } else if (tgP.awaiting_code) {
      _setBadge('rcBadgeTgPersonal', '🔑 Enter OTP', '#fbbf24');
      if (metaP) metaP.textContent = 'OTP sent to your Telegram app — enter code in Setup.';
    } else if (!tgP.telethon_installed) {
      _setBadge('rcBadgeTgPersonal', 'Install Needed', '#fb7185');
      if (metaP) metaP.textContent = 'Telethon library missing in vault py_libs.';
    } else {
      _setBadge('rcBadgeTgPersonal', 'Not Linked', '#94a3b8');
      if (metaP) metaP.textContent = tgP.last_error ? `Error: ${tgP.last_error}` : 'Click "Link / OTP" to sign in to all personal Telegram chats.';
    }

    // 2. Telegram Bot API
    const metaB = document.getElementById('rcMetaTgBot');
    if (tgB.configured) {
      _setBadge('rcBadgeTgBot', '● Connected', '#34d399');
      if (metaB) metaB.textContent = `${tgB.username || tgB.first_name || 'Bot Active'} • Chat: ${tgB.default_chat_id || 'auto'}`;
    } else {
      _setBadge('rcBadgeTgBot', 'Not Configured', '#94a3b8');
      if (metaB) metaB.textContent = tgB.last_error ? `Error: ${tgB.last_error}` : 'Paste your @BotFather token to receive & auto-reply to commands.';
    }

    // 3. WhatsApp Web QR Bridge
    renderWaBridgeCard(waW);
    if (waW.running && (waW.connection === 'qr_ready' || waW.connection === 'connecting' || waW.connection === 'starting')) {
      _startQrPolling();
    }

    // 4. WhatsApp Cloud API
    const metaC = document.getElementById('rcMetaWaCloud');
    if (waC.configured) {
      _setBadge('rcBadgeWaCloud', '● Connected', '#34d399');
      if (metaC) metaC.textContent = `${waC.display_phone || waC.phone_number_id} • Webhook ready`;
    } else {
      _setBadge('rcBadgeWaCloud', 'Not Configured', '#94a3b8');
      if (metaC) metaC.textContent = waC.last_error ? `Error: ${waC.last_error}` : 'Configure Meta Graph API token + Phone ID or use wa.me fallback.';
    }

    // Pre-fill non-secret fields
    const defChat = document.getElementById('rcTgDefaultChatId');
    if (defChat && !defChat.value && tgB.default_chat_id) defChat.value = tgB.default_chat_id;
    const autoRep = document.getElementById('rcTgAutoReply');
    if (autoRep) autoRep.checked = tgB.auto_reply_commands !== false;
    const waPid = document.getElementById('rcWaPhoneNumberId');
    if (waPid && !waPid.value && waC.phone_number_id) waPid.value = waC.phone_number_id;
    const waDef = document.getElementById('rcWaDefaultRecipient');
    if (waDef && !waDef.value && waC.default_recipient_phone) waDef.value = waC.default_recipient_phone;
    const waVer = document.getElementById('rcWaVerifyToken');
    if (waVer && !waVer.value && waC.webhook_verify_token) waVer.value = waC.webhook_verify_token;
  }

  function _transportLabel(transport) {
    const m = {
      telegram_personal: '✈️ TG Personal',
      telegram_bot: '🤖 TG Bot',
      whatsapp_web: '💬 WA QR',
      whatsapp_cloud: '☁️ WA Cloud',
    };
    return m[transport] || transport || 'Chat';
  }

  function renderChatList() {
    const el = document.getElementById('rcChatListContainer');
    if (!el) return;
    const q = String(document.getElementById('rcChatSearchInput')?.value || '').trim().toLowerCase();

    document.querySelectorAll('#rcChannelFilterBar button[data-rc-chan]').forEach(btn => {
      btn.classList.toggle('btn-primary', btn.getAttribute('data-rc-chan') === RCState.channelFilter);
    });

    const filtered = (RCState.chats || []).filter(c => {
      if (RCState.channelFilter !== 'all' && c.channel !== RCState.channelFilter) return false;
      if (q && !String(c.title || '').toLowerCase().includes(q) && !String(c.last_message || '').toLowerCase().includes(q)) {
        return false;
      }
      return true;
    });

    if (filtered.length === 0) {
      el.innerHTML = `
        <div style="padding: 18px 14px; text-align: center; color: var(--text-muted); font-size: 11.5px; line-height: 1.55;">
          <div style="font-size: 22px; margin-bottom: 6px;">📭</div>
          No synced conversations yet.<br>
          Click <strong>"⚙️ Connect Accounts"</strong> above to link your Telegram or WhatsApp, then click <strong>"🔄 Sync All"</strong>.
        </div>
      `;
      return;
    }

    el.innerHTML = filtered.map(c => {
      const active = c.chat_key === RCState.activeChatKey;
      const accent = c.channel === 'whatsapp' ? '#34d399' : '#38bdf8';
      const tsShort = String(c.last_timestamp || '').slice(5, 16).replace('T', ' ');
      const unreadDot = c.unread_count > 0
        ? `<span style="background:${accent}; color:#020617; border-radius:999px; padding:1px 6px; font-size:9.5px; font-weight:800;">${c.unread_count}</span>`
        : '';
      return `
        <div onclick="window.RemoteChatUI.selectChat('${_esc(c.chat_key)}')"
          style="padding: 10px 12px; cursor: pointer; border-bottom: 1px solid rgba(148,163,184,0.1); background: ${active ? 'rgba(56,189,248,0.14)' : 'transparent'}; border-left: 3px solid ${active ? accent : 'transparent'};">
          <div style="display: flex; justify-content: space-between; align-items: center; gap: 6px;">
            <strong style="font-size: 12px; color: #f8fafc; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">${_esc(c.title)}</strong>
            ${unreadDot}
          </div>
          <div style="display: flex; justify-content: space-between; align-items: center; gap: 6px; margin-top: 3px;">
            <span style="font-size: 10px; color: ${accent};">${_esc(_transportLabel(c.transport))}</span>
            <span style="font-size: 9.5px; color: #64748b; font-family: monospace;">${_esc(tsShort)}</span>
          </div>
          <div style="font-size: 11px; color: var(--text-muted); margin-top: 3px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">${_esc(c.last_message || 'No messages yet')}</div>
        </div>
      `;
    }).join('');
  }

  function renderThreadPane() {
    const hdr = document.getElementById('rcThreadHeader');
    const body = document.getElementById('rcThreadMessages');
    if (!hdr || !body) return;

    const c = RCState.activeChat;
    if (c) {
      const accent = c.channel === 'whatsapp' ? '#34d399' : '#38bdf8';
      hdr.innerHTML = `
        <div>
          <div style="display:flex; align-items:center; gap:7px; flex-wrap:wrap;">
            <strong style="font-size:13.5px; color:#f8fafc;">${_esc(c.title)}</strong>
            <span class="badge" style="font-size:9.5px; background:${accent}20; color:${accent}; border:1px solid ${accent}44;">${_esc(_transportLabel(c.transport))}</span>
            <span style="font-size:10px; color:#64748b; font-family:monospace;">ID: ${_esc(c.chat_id)}</span>
          </div>
        </div>
        <div style="display:flex; gap:6px; flex-wrap:wrap;">
          <button type="button" class="btn" style="font-size:10.5px; padding:3px 8px;" onclick="window.RemoteChatUI.markActiveChatRead()">✓ Mark Read</button>
          <button type="button" class="btn" style="font-size:10.5px; padding:3px 8px; border-color:rgba(56,189,248,0.4); color:#7dd3fc;" onclick="window.RemoteChatUI.pushBriefingToActiveChat()">📋 Push Briefing</button>
        </div>
      `;
    } else {
      hdr.innerHTML = `
        <div>
          <strong style="font-size:13px; color:#f8fafc;">Unified Recent Messages (${(RCState.messages || []).length})</strong>
          <div style="font-size:10.5px; color:var(--text-muted);">Select any chat on the left to open the thread and reply directly.</div>
        </div>
      `;
    }

    const msgs = Array.isArray(RCState.messages) ? RCState.messages : [];
    if (msgs.length === 0) {
      body.innerHTML = `<div style="margin:auto; text-align:center; color:var(--text-muted); font-size:12px; padding:24px;">No messages in this view yet.</div>`;
      return;
    }

    body.innerHTML = msgs.map(m => {
      const isOut = m.direction === 'outbound';
      const accent = m.channel === 'whatsapp' ? '#10b981' : '#38bdf8';
      const tsStr = String(m.timestamp || '').slice(0, 16).replace('T', ' ');
      const taskTag = m.task_id > 0
        ? `<span class="badge" style="font-size:9px; background:rgba(16,185,129,0.18); color:#34d399;">✅ Task #${m.task_id}</span>`
        : '';
      const okTag = m.status === 'ok'
        ? `<span class="badge" style="font-size:9px; background:rgba(56,189,248,0.16); color:#7dd3fc;">👍 OK</span>`
        : '';
      const actions = !isOut ? `
        <div style="display:flex; gap:4px; margin-top:5px; flex-wrap:wrap;">
          ${m.task_id > 0 ? '' : `<button type="button" class="btn" style="font-size:9.5px; padding:1px 6px;" onclick="window.RemoteChatUI.messageAction(${m.id},'add_task')">➕ Add to Tasks</button>`}
          ${m.status === 'ok' ? '' : `<button type="button" class="btn" style="font-size:9.5px; padding:1px 6px; color:#34d399; border-color:rgba(16,185,129,0.35);" onclick="window.RemoteChatUI.messageAction(${m.id},'ok')">👍 OK</button>`}
          <button type="button" class="btn" style="font-size:9.5px; padding:1px 6px; color:#94a3b8;" onclick="window.RemoteChatUI.messageAction(${m.id},'ignore')">🚫 Ignore</button>
        </div>
      ` : '';
      return `
        <div style="align-self:${isOut ? 'flex-end' : 'flex-start'}; max-width:82%; padding:9px 12px; border-radius:11px; background:${isOut ? 'rgba(14,116,144,0.34)' : 'rgba(15,23,42,0.88)'}; border:1px solid ${isOut ? accent + '55' : 'rgba(148,163,184,0.2)'};">
          <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; margin-bottom:3px; font-size:10px;">
            <strong style="color:${isOut ? '#7dd3fc' : '#f8fafc'};">${_esc(m.sender_name || m.chat_id)}</strong>
            <span style="color:#64748b; font-family:monospace;">${_esc(tsStr)}</span>
          </div>
          <div style="font-size:12px; color:#e2e8f0; white-space:pre-wrap; word-break:break-word; line-height:1.45;">${_esc(m.text)}</div>
          <div style="display:flex; gap:5px; align-items:center; margin-top:4px; flex-wrap:wrap;">
            <span style="font-size:9px; color:#64748b;">${_esc(_transportLabel(m.transport))}</span>
            ${taskTag} ${okTag}
          </div>
          ${actions}
        </div>
      `;
    }).join('');
    body.scrollTop = body.scrollHeight;
  }

  async function loadRemoteChatPanel() {
    try {
      const [stRes, chRes] = await Promise.all([
        fetch('/api/remote_chat/status'),
        fetch(`/api/remote_chat/chats?channel=${encodeURIComponent(RCState.channelFilter)}`),
      ]);
      if (stRes.ok) {
        RCState.status = await stRes.json();
        renderStatusCards();
      }
      if (chRes.ok) {
        const chData = await chRes.json();
        RCState.chats = chData.chats || [];
        renderChatList();
      }
      if (RCState.activeChatKey) {
        await selectChat(RCState.activeChatKey, false);
      } else {
        const msgRes = await fetch(`/api/remote_chat/messages?channel=${encodeURIComponent(RCState.channelFilter)}&limit=50`);
        if (msgRes.ok) {
          const md = await msgRes.json();
          RCState.messages = md.messages || [];
          renderThreadPane();
        }
      }
      const tg = RCState.status?.telegram || {};
      const wa = RCState.status?.whatsapp || {};
      const activeCount = (tg.personal?.authorized ? 1 : 0) + (tg.bot?.configured ? 1 : 0) + (wa.web_bridge?.connection === 'connected' ? 1 : 0) + (wa.cloud?.configured ? 1 : 0);
      _setBanner(
        activeCount > 0
          ? `✅ ${activeCount}/4 messaging bridges connected • ${(RCState.chats || []).length} conversation(s) synced ($0.00 / 0 Tokens).`
          : '💡 Connect Telegram (Personal OTP or @BotFather) and/or WhatsApp (QR Bridge or Cloud API) via "⚙️ Connect Accounts" to start syncing messages.',
        activeCount > 0 ? '#34d399' : '#7dd3fc'
      );
    } catch (e) {
      _setBanner(`⚠️ Failed to load Messaging Hub: ${e.message}`, '#fb7185');
    }
  }

  async function selectChat(chatKey, markRead = true) {
    RCState.activeChatKey = chatKey;
    RCState.activeChat = (RCState.chats || []).find(c => c.chat_key === chatKey) || null;
    renderChatList();
    try {
      const res = await fetch(`/api/remote_chat/messages?chat_key=${encodeURIComponent(chatKey)}&mark_read=${markRead ? '1' : '0'}&limit=80`);
      if (!res.ok) return;
      const data = await res.json();
      RCState.messages = data.messages || [];
      if (markRead && RCState.activeChat) RCState.activeChat.unread_count = 0;
      renderChatList();
      renderThreadPane();
    } catch (e) {
      _setBanner(`⚠️ Could not load conversation: ${e.message}`, '#fb7185');
    }
  }

  async function syncAllChannels() {
    const btn = document.getElementById('btnRcSyncAll');
    if (btn) btn.disabled = true;
    _setBanner('🔄 Syncing Telegram Personal, Telegram Bot, and WhatsApp Web Bridge...', '#38bdf8');
    try {
      const res = await fetch('/api/remote_chat/sync', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
      const data = await res.json();
      const newTot = (data.telegram_personal?.new_messages || 0) + (data.telegram_bot?.new_messages || 0) + (data.whatsapp_web?.new_messages || 0);
      await loadRemoteChatPanel();
      _setBanner(`✅ Sync complete: ${newTot} new message(s) ingested across connected channels.`, '#34d399');
    } catch (e) {
      _setBanner(`⚠️ Sync error: ${e.message}`, '#fb7185');
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  async function sendReply() {
    const inp = document.getElementById('rcReplyInput');
    const text = String(inp?.value || '').trim();
    if (!text) return;
    if (!RCState.activeChat) {
      _setBanner('⚠️ Select a conversation on the left (or click "✏️ New") before sending a reply.', '#fbbf24');
      return;
    }
    const c = RCState.activeChat;
    _setBanner(`📤 Sending via ${_transportLabel(c.transport)}...`, '#38bdf8');
    try {
      const res = await fetch('/api/remote_chat/send', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          channel: c.channel,
          transport: c.transport,
          chat_id: c.chat_id,
          chat_title: c.title,
          text,
        }),
      });
      const data = await res.json();
      if (!res.ok || data.status !== 'ok') throw new Error(data.message || `HTTP ${res.status}`);
      if (inp) inp.value = '';
      _setBanner(`✅ ${data.message || 'Sent!'}`, '#34d399');
      await selectChat(c.chat_key, false);
    } catch (e) {
      _setBanner(`⚠️ Send failed: ${e.message}`, '#fb7185');
    }
  }

  async function sendNewMessage() {
    const chanCombo = String(document.getElementById('rcNewMsgChannel')?.value || 'telegram|auto').split('|');
    const channel = chanCombo[0] || 'telegram';
    const transport = chanCombo[1] || 'auto';
    const target = String(document.getElementById('rcNewMsgTarget')?.value || '').trim();
    const text = String(document.getElementById('rcNewMsgText')?.value || '').trim();
    if (!target || !text) {
      _setBanner('⚠️ Enter both recipient Chat ID / Phone and message text.', '#fbbf24');
      return;
    }
    _setBanner(`📤 Sending ${channel} message to ${target}...`, '#38bdf8');
    try {
      const res = await fetch('/api/remote_chat/send', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ channel, transport, chat_id: target, text }),
      });
      const data = await res.json();
      if (!res.ok || data.status !== 'ok') {
        if (data.wa_me_url) {
          _setBanner(`ℹ️ ${data.message} — Opening wa.me click-to-chat fallback...`, '#fbbf24');
          window.open(data.wa_me_url, '_blank', 'noopener,noreferrer');
          return;
        }
        throw new Error(data.message || `HTTP ${res.status}`);
      }
      document.getElementById('rcNewMsgText').value = '';
      toggleNewMsgBox(false);
      _setBanner(`✅ ${data.message}`, '#34d399');
      await loadRemoteChatPanel();
    } catch (e) {
      _setBanner(`⚠️ Send failed: ${e.message}`, '#fb7185');
    }
  }

  async function messageAction(messageId, action) {
    try {
      const res = await fetch('/api/remote_chat/message/action', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message_id: messageId, action }),
      });
      const data = await res.json();
      if (!res.ok || data.status !== 'ok') throw new Error(data.message || `HTTP ${res.status}`);
      if (action === 'add_task') {
        _setBanner(`✅ Added Task #${data.task_id}: ${data.title}`, '#34d399');
      } else {
        _setBanner(`✅ Marked message (${action}).`, '#34d399');
      }
      if (RCState.activeChatKey) await selectChat(RCState.activeChatKey, false);
      else await loadRemoteChatPanel();
    } catch (e) {
      _setBanner(`⚠️ Action failed: ${e.message}`, '#fb7185');
    }
  }

  async function markActiveChatRead() {
    if (!RCState.activeChatKey) return;
    await fetch('/api/remote_chat/message/action', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ chat_key: RCState.activeChatKey, action: 'mark_chat_read' }),
    });
    await loadRemoteChatPanel();
  }

  async function pushBriefingToActiveChat() {
    if (!RCState.activeChat) return;
    const c = RCState.activeChat;
    _setBanner(`📋 Pushing live AFCC Daily Briefing to ${c.title}...`, '#38bdf8');
    try {
      const res = await fetch('/api/remote_chat/briefing/push', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ channel: c.channel, transport: c.transport, chat_id: c.chat_id }),
      });
      const data = await res.json();
      if (!res.ok || data.status !== 'ok') throw new Error(data.message || `HTTP ${res.status}`);
      _setBanner(`✅ Daily Briefing delivered to ${c.title}!`, '#34d399');
      await selectChat(c.chat_key, false);
    } catch (e) {
      _setBanner(`⚠️ Briefing push failed: ${e.message}`, '#fb7185');
    }
  }

  // --- Setup Drawer & Auth Flows ---
  function toggleSetupDrawer(forceVal) {
    RCState.setupOpen = typeof forceVal === 'boolean' ? forceVal : !RCState.setupOpen;
    const el = document.getElementById('rcSetupDrawer');
    if (el) el.style.display = RCState.setupOpen ? 'block' : 'none';
  }

  function openSetupTab(tabName) {
    RCState.activeSetupTab = tabName;
    toggleSetupDrawer(true);
    document.querySelectorAll('.rc-setup-tab').forEach(div => {
      div.style.display = div.id === `rcTab_${tabName}` ? 'block' : 'none';
    });
    document.querySelectorAll('#rcSetupTabBar button[data-rc-tab]').forEach(btn => {
      btn.classList.toggle('btn-primary', btn.getAttribute('data-rc-tab') === tabName);
    });
  }

  function toggleNewMsgBox(forceVal) {
    const el = document.getElementById('rcNewMsgBox');
    if (!el) return;
    const show = typeof forceVal === 'boolean' ? forceVal : el.style.display === 'none';
    el.style.display = show ? 'block' : 'none';
  }

  async function requestTgOtp() {
    const api_id = String(document.getElementById('rcTgApiId')?.value || '').trim();
    const api_hash = String(document.getElementById('rcTgApiHash')?.value || '').trim();
    const phone = String(document.getElementById('rcTgPhone')?.value || '').trim();
    _setBanner('📩 Requesting Telegram OTP code via MTProto...', '#38bdf8');
    try {
      const res = await fetch('/api/remote_chat/telegram/personal/request_code', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ api_id, api_hash, phone }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.message || `HTTP ${res.status}`);
      _setBanner(`✅ ${data.message}`, '#34d399');
      await loadRemoteChatPanel();
    } catch (e) {
      _setBanner(`⚠️ ${e.message}`, '#fb7185');
    }
  }

  async function verifyTgOtp() {
    const code = String(document.getElementById('rcTgOtpCode')?.value || '').trim();
    const password = String(document.getElementById('rcTg2faPassword')?.value || '');
    _setBanner('🔑 Verifying Telegram OTP...', '#38bdf8');
    try {
      const res = await fetch('/api/remote_chat/telegram/personal/verify_code', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ code, password }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.message || `HTTP ${res.status}`);
      _setBanner(data.status === 'authorized' ? `✅ ${data.message}` : `🔐 ${data.message}`, data.status === 'authorized' ? '#34d399' : '#fbbf24');
      if (data.status === 'authorized') {
        await syncAllChannels();
      } else {
        await loadRemoteChatPanel();
      }
    } catch (e) {
      _setBanner(`⚠️ ${e.message}`, '#fb7185');
    }
  }

  async function logoutTgPersonal() {
    await fetch('/api/remote_chat/telegram/personal/logout', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
    _setBanner('🔓 Personal Telegram session disconnected.', '#fbbf24');
    await loadRemoteChatPanel();
  }

  async function saveTgBotConfig() {
    const bot_token = String(document.getElementById('rcTgBotToken')?.value || '').trim();
    const default_chat_id = String(document.getElementById('rcTgDefaultChatId')?.value || '').trim();
    const auto_reply_commands = Boolean(document.getElementById('rcTgAutoReply')?.checked);
    _setBanner('🤖 Validating Telegram Bot Token via /getMe...', '#38bdf8');
    try {
      const res = await fetch('/api/remote_chat/telegram/bot/config', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ bot_token: bot_token || null, default_chat_id, auto_reply_commands }),
      });
      const data = await res.json();
      if (!res.ok || data.status !== 'ok') throw new Error(data.message || `HTTP ${res.status}`);
      _setBanner(`✅ ${data.message}`, '#34d399');
      await loadRemoteChatPanel();
    } catch (e) {
      _setBanner(`⚠️ ${e.message}`, '#fb7185');
    }
  }

  async function startWaBridge() {
    openSetupTab('wa_web');
    _setBanner('🚀 Starting Local WhatsApp Web QR Bridge (127.0.0.1:7894)...', '#38bdf8');
    try {
      const res = await fetch('/api/remote_chat/whatsapp/bridge/start', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
      const data = await res.json();
      if (!res.ok || data.status !== 'ok') throw new Error(data.message || `HTTP ${res.status}`);
      renderWaBridgeCard(data.bridge || {});
      _setBanner(`✅ ${data.message}`, '#34d399');
      if (data.bridge?.connection !== 'connected') {
        _startQrPolling();
      } else {
        await syncAllChannels();
      }
    } catch (e) {
      _setBanner(`⚠️ ${e.message}`, '#fb7185');
    }
  }

  async function stopWaBridge() {
    _stopQrPolling();
    await fetch('/api/remote_chat/whatsapp/bridge/stop', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
    _setBanner('⏹ WhatsApp Web QR Bridge stopped.', '#94a3b8');
    await loadRemoteChatPanel();
  }

  async function logoutWaBridge() {
    _stopQrPolling();
    await fetch('/api/remote_chat/whatsapp/bridge/logout', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
    _setBanner('🔓 WhatsApp Web QR session unlinked.', '#fbbf24');
    await loadRemoteChatPanel();
  }

  async function saveWaCloudConfig() {
    const cloud_access_token = String(document.getElementById('rcWaCloudToken')?.value || '').trim();
    const phone_number_id = String(document.getElementById('rcWaPhoneNumberId')?.value || '').trim();
    const default_recipient_phone = String(document.getElementById('rcWaDefaultRecipient')?.value || '').trim();
    const webhook_verify_token = String(document.getElementById('rcWaVerifyToken')?.value || '').trim();
    const app_secret = String(document.getElementById('rcWaAppSecret')?.value || '').trim();
    _setBanner('☁️ Validating Meta WhatsApp Cloud API...', '#38bdf8');
    try {
      const res = await fetch('/api/remote_chat/whatsapp/cloud/config', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          cloud_access_token: cloud_access_token || null,
          phone_number_id,
          default_recipient_phone,
          webhook_verify_token,
          app_secret: app_secret || null,
        }),
      });
      const data = await res.json();
      if (!res.ok || data.status !== 'ok') throw new Error(data.message || `HTTP ${res.status}`);
      _setBanner(`✅ ${data.message}`, '#34d399');
      await loadRemoteChatPanel();
    } catch (e) {
      _setBanner(`⚠️ ${e.message}`, '#fb7185');
    }
  }

  function filterChannel(chan) {
    RCState.channelFilter = chan || 'all';
    loadRemoteChatPanel();
  }

  async function simulateRemoteChatCmd(cmdText) {
    const channel = document.getElementById('remoteChatChannelSelect')?.value || 'telegram';
    const text = cmdText || document.getElementById('remoteChatInput')?.value || '/status';
    const histEl = document.getElementById('remoteChatHistoryContainer');
    try {
      const res = await fetch('/api/remote_chat/simulate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ channel, sender_id: 'owner_local', text }),
      });
      const data = await res.json();
      if (histEl) {
        histEl.innerHTML = `
          <div style="padding:9px 11px; border-radius:8px; background:rgba(2,6,23,0.65); border:1px solid rgba(56,189,248,0.28);">
            <div style="font-size:10.5px; color:#7dd3fc; margin-bottom:4px;"><strong>${_esc(channel.toUpperCase())}</strong> · <code>${_esc(text)}</code> ($0.00 / 0 Tokens)</div>
            <div style="white-space:pre-wrap; color:#e2e8f0; font-size:11.5px;">${_esc(data.reply || data.message || '')}</div>
          </div>
        `;
      }
    } catch (e) {
      if (histEl) histEl.textContent = `⚠️ Simulator error: ${e.message}`;
    }
  }

  window.loadRemoteChatPanel = loadRemoteChatPanel;
  window.simulateRemoteChatCmd = simulateRemoteChatCmd;
  window.sendSimulatedRemoteChat = () => simulateRemoteChatCmd();
  window.RemoteChatUI = {
    load: loadRemoteChatPanel,
    syncAll: syncAllChannels,
    selectChat,
    filterChannel,
    renderChatList,
    sendReply,
    sendNewMessage,
    messageAction,
    markActiveChatRead,
    pushBriefingToActiveChat,
    toggleSetupDrawer,
    openSetupTab,
    toggleNewMsgBox,
    requestTgOtp,
    verifyTgOtp,
    logoutTgPersonal,
    saveTgBotConfig,
    startWaBridge,
    stopWaBridge,
    logoutWaBridge,
    saveWaCloudConfig,
  };
})();
