/**
 * Localhost-Only WhatsApp Web QR Bridge Sidecar for Personal Agentic Fleet (AFCC).
 * Uses @whiskeysockets/baileys + qrcode installed in gitignored `fleet/data/user/whatsapp_bridge/`.
 *
 * Security Invariants:
 *  - Binds strictly to 127.0.0.1 (never exposed to LAN/internet).
 *  - Requires matching `X-Bridge-Token` header on every HTTP request (32-byte per-session token).
 *  - Auth credentials stored exclusively inside local `AUTH_DIR` (`fleet/data/user/whatsapp_bridge/auth_state/`).
 */

import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';

const PORT = parseInt(process.env.WA_BRIDGE_PORT || '7894', 10);
const BRIDGE_TOKEN = String(process.env.WA_BRIDGE_TOKEN || '').trim();
const AUTH_DIR = String(process.env.WA_AUTH_DIR || path.resolve(process.cwd(), 'auth_state'));
const RUNTIME_DIR = String(process.env.WA_RUNTIME_DIR || process.cwd());
const AFCC_PUSH_URL = String(process.env.WA_AFCC_PUSH_URL || '');

const requireFromRuntime = createRequire(path.join(RUNTIME_DIR, 'package.json'));

let makeWASocket = null;
let useMultiFileAuthState = null;
let DisconnectReason = null;
let fetchLatestBaileysVersion = null;
let QRCode = null;
let pino = null;

try {
  const baileys = requireFromRuntime('@whiskeysockets/baileys');
  makeWASocket = baileys.default || baileys.makeWASocket;
  useMultiFileAuthState = baileys.useMultiFileAuthState;
  DisconnectReason = baileys.DisconnectReason;
  fetchLatestBaileysVersion = baileys.fetchLatestBaileysVersion;
  QRCode = requireFromRuntime('qrcode');
  pino = requireFromRuntime('pino');
} catch (err) {
  console.error('[WA-Bridge] Missing Baileys/qrcode runtime packages in', RUNTIME_DIR, err?.message || err);
  process.exit(2);
}

const state = {
  connection: 'starting', // starting | qr_ready | connecting | connected | disconnected
  qrText: '',
  qrDataUrl: '',
  me: null,
  lastError: '',
  startedAt: new Date().toISOString(),
  chats: new Map(), // jid -> { chat_id, title, chat_type, last_message, last_timestamp, unread_count }
  messages: [], // bounded newest-first array of up to 400 normalized messages
  msgIds: new Set(),
};

let sock = null;
let reconnectTimer = null;

function _extractText(msgObj) {
  if (!msgObj || typeof msgObj !== 'object') return '';
  if (msgObj.conversation) return String(msgObj.conversation);
  if (msgObj.extendedTextMessage?.text) return String(msgObj.extendedTextMessage.text);
  if (msgObj.imageMessage?.caption) return `[Photo] ${msgObj.imageMessage.caption}`;
  if (msgObj.imageMessage) return '[Photo]';
  if (msgObj.videoMessage?.caption) return `[Video] ${msgObj.videoMessage.caption}`;
  if (msgObj.videoMessage) return '[Video]';
  if (msgObj.documentMessage?.fileName) return `[Document] ${msgObj.documentMessage.fileName}`;
  if (msgObj.audioMessage) return '[Voice / Audio]';
  if (msgObj.stickerMessage) return '[Sticker]';
  if (msgObj.reactionMessage?.text) return `[Reaction ${msgObj.reactionMessage.text}]`;
  return '';
}

function _friendlyTitle(jid, pushName) {
  if (pushName && String(pushName).trim()) return String(pushName).trim();
  const base = String(jid || '').split('@')[0];
  return base ? `+${base}` : 'WhatsApp Chat';
}

function _recordMessage(rawMsg) {
  try {
    const key = rawMsg?.key || {};
    const jid = String(key.remoteJid || '');
    if (!jid || jid === 'status@broadcast') return null;
    const text = _extractText(rawMsg?.message);
    if (!text) return null;

    const msgId = String(key.id || `${Date.now()}_${Math.random().toString(36).slice(2, 7)}`);
    const extId = `wa_web:${jid}:${msgId}`;
    if (state.msgIds.has(extId)) return null;
    state.msgIds.add(extId);

    const fromMe = Boolean(key.fromMe);
    const tsSec = Number(rawMsg?.messageTimestamp?.low ?? rawMsg?.messageTimestamp ?? Math.floor(Date.now() / 1000));
    const tsIso = new Date(tsSec * 1000).toISOString();
    const isGroup = jid.endsWith('@g.us');
    const existingChat = state.chats.get(jid);
    const title = existingChat?.title || _friendlyTitle(jid, fromMe ? '' : rawMsg?.pushName);
    const senderName = fromMe ? (state.me?.name || 'Me') : _friendlyTitle(key.participant || jid, rawMsg?.pushName);

    const normalized = {
      external_id: extId,
      channel: 'whatsapp',
      transport: 'whatsapp_web',
      chat_id: jid,
      chat_title: title,
      sender_id: fromMe ? (state.me?.id || 'me') : String(key.participant || jid),
      sender_name: senderName,
      direction: fromMe ? 'outbound' : 'inbound',
      text: text.slice(0, 4000),
      timestamp: tsIso,
      raw_message_id: msgId,
    };

    state.messages.unshift(normalized);
    if (state.messages.length > 400) {
      const removed = state.messages.pop();
      if (removed) state.msgIds.delete(removed.external_id);
    }

    const prevUnread = Number(existingChat?.unread_count || 0);
    state.chats.set(jid, {
      channel: 'whatsapp',
      transport: 'whatsapp_web',
      chat_id: jid,
      title,
      chat_type: isGroup ? 'group' : 'private',
      last_message: text.slice(0, 200),
      last_timestamp: tsIso,
      unread_count: fromMe ? 0 : prevUnread + 1,
    });
    return normalized;
  } catch {
    return null;
  }
}

async function _pushToAfcc(items) {
  if (!AFCC_PUSH_URL || !BRIDGE_TOKEN || !Array.isArray(items) || items.length === 0) return;
  try {
    await fetch(AFCC_PUSH_URL, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-Bridge-Token': BRIDGE_TOKEN,
      },
      body: JSON.stringify({ messages: items, chats: Array.from(state.chats.values()) }),
    });
  } catch {
    // AFCC will pull on next sync if offline/busy
  }
}

async function connectWhatsApp() {
  if (reconnectTimer) {
    clearTimeout(reconnectTimer);
    reconnectTimer = null;
  }
  fs.mkdirSync(AUTH_DIR, { recursive: true });
  state.connection = 'connecting';
  state.lastError = '';

  const { state: authState, saveCreds } = await useMultiFileAuthState(AUTH_DIR);
  let version = undefined;
  try {
    const vInfo = await fetchLatestBaileysVersion();
    version = vInfo?.version;
  } catch {
    version = undefined;
  }

  sock = makeWASocket({
    version,
    auth: authState,
    logger: pino({ level: 'silent' }),
    printQRInTerminal: false,
    browser: ['AFCC Personal Fleet', 'Chrome', '2.23.0'],
    syncFullHistory: false,
    markOnlineOnConnect: false,
  });

  sock.ev.on('creds.update', saveCreds);

  sock.ev.on('connection.update', async (update) => {
    const { connection, lastDisconnect, qr } = update;
    if (qr) {
      state.qrText = qr;
      try {
        state.qrDataUrl = await QRCode.toDataURL(qr, { width: 260, margin: 2 });
      } catch {
        state.qrDataUrl = '';
      }
      state.connection = 'qr_ready';
    }
    if (connection === 'open') {
      state.connection = 'connected';
      state.qrText = '';
      state.qrDataUrl = '';
      state.lastError = '';
      const u = sock.user || {};
      state.me = { id: String(u.id || ''), name: String(u.name || u.id || 'Linked WhatsApp') };
    } else if (connection === 'close') {
      const code = lastDisconnect?.error?.output?.statusCode;
      const loggedOut = code === DisconnectReason?.loggedOut;
      state.connection = 'disconnected';
      state.lastError = lastDisconnect?.error?.message || `Disconnected (code ${code || 'unknown'})`;
      if (!loggedOut) {
        reconnectTimer = setTimeout(() => {
          connectWhatsApp().catch((e) => {
            state.lastError = String(e?.message || e);
          });
        }, 4000);
      }
    }
  });

  sock.ev.on('chats.upsert', (chats) => {
    for (const c of chats || []) {
      const jid = String(c?.id || '');
      if (!jid || jid === 'status@broadcast') continue;
      const prev = state.chats.get(jid) || {};
      state.chats.set(jid, {
        channel: 'whatsapp',
        transport: 'whatsapp_web',
        chat_id: jid,
        title: String(c?.name || prev.title || _friendlyTitle(jid, '')),
        chat_type: jid.endsWith('@g.us') ? 'group' : 'private',
        last_message: prev.last_message || '',
        last_timestamp: prev.last_timestamp || new Date().toISOString(),
        unread_count: Number(c?.unreadCount ?? prev.unread_count ?? 0),
      });
    }
  });

  sock.ev.on('contacts.upsert', (contacts) => {
    for (const ct of contacts || []) {
      const jid = String(ct?.id || '');
      const name = String(ct?.name || ct?.notify || '').trim();
      if (!jid || !name) continue;
      const prev = state.chats.get(jid);
      if (prev) {
        prev.title = name;
        state.chats.set(jid, prev);
      }
    }
  });

  sock.ev.on('messaging-history.set', ({ chats, messages }) => {
    for (const c of chats || []) {
      const jid = String(c?.id || '');
      if (!jid || jid === 'status@broadcast') continue;
      const prev = state.chats.get(jid) || {};
      state.chats.set(jid, {
        channel: 'whatsapp',
        transport: 'whatsapp_web',
        chat_id: jid,
        title: String(c?.name || prev.title || _friendlyTitle(jid, '')),
        chat_type: jid.endsWith('@g.us') ? 'group' : 'private',
        last_message: prev.last_message || '',
        last_timestamp: prev.last_timestamp || new Date().toISOString(),
        unread_count: Number(c?.unreadCount ?? prev.unread_count ?? 0),
      });
    }
    const batch = [];
    for (const m of (messages || []).slice(-120)) {
      const norm = _recordMessage(m);
      if (norm) batch.push(norm);
    }
    if (batch.length > 0) {
      _pushToAfcc(batch);
    }
  });

  sock.ev.on('messages.upsert', ({ messages }) => {
    const batch = [];
    for (const m of messages || []) {
      const norm = _recordMessage(m);
      if (norm) batch.push(norm);
    }
    if (batch.length > 0) {
      _pushToAfcc(batch);
    }
  });
}

function _sendJson(res, status, obj) {
  const payload = JSON.stringify(obj);
  res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8' });
  res.end(payload);
}

function _readJsonBody(req) {
  return new Promise((resolve) => {
    const chunks = [];
    req.on('data', (c) => chunks.push(c));
    req.on('end', () => {
      try {
        resolve(JSON.parse(Buffer.concat(chunks).toString('utf-8') || '{}'));
      } catch {
        resolve({});
      }
    });
    req.on('error', () => resolve({}));
  });
}

const server = http.createServer(async (req, res) => {
  const hdrToken = String(req.headers['x-bridge-token'] || '').trim();
  if (!BRIDGE_TOKEN || hdrToken !== BRIDGE_TOKEN) {
    _sendJson(res, 401, { status: 'error', message: 'Unauthorized bridge request' });
    return;
  }

  const parsedUrl = new URL(req.url || '/', `http://127.0.0.1:${PORT}`);
  const p = parsedUrl.pathname;

  if (req.method === 'GET' && p === '/status') {
    _sendJson(res, 200, {
      status: 'ok',
      connection: state.connection,
      qr_data_url: state.qrDataUrl,
      has_qr: Boolean(state.qrDataUrl),
      me: state.me,
      last_error: state.lastError,
      chats_count: state.chats.size,
      messages_count: state.messages.length,
      started_at: state.startedAt,
    });
    return;
  }

  if (req.method === 'GET' && p === '/sync') {
    const chats = Array.from(state.chats.values()).sort((a, b) =>
      String(b.last_timestamp || '').localeCompare(String(a.last_timestamp || ''))
    );
    _sendJson(res, 200, {
      status: 'ok',
      connection: state.connection,
      chats: chats.slice(0, 60),
      messages: state.messages.slice(0, 200),
    });
    return;
  }

  if (req.method === 'POST' && p === '/send') {
    const body = await _readJsonBody(req);
    const rawTarget = String(body.chat_id || body.to || '').trim();
    const text = String(body.text || '').trim();
    if (!rawTarget || !text) {
      _sendJson(res, 400, { status: 'error', message: 'chat_id and text are required.' });
      return;
    }
    if (!sock || state.connection !== 'connected') {
      _sendJson(res, 409, { status: 'error', message: `WhatsApp Web Bridge is not connected (state: ${state.connection}).` });
      return;
    }
    let jid = rawTarget;
    if (!jid.includes('@')) {
      const digits = jid.replace(/[^\d]/g, '');
      if (!digits) {
        _sendJson(res, 400, { status: 'error', message: 'Invalid WhatsApp phone number or JID.' });
        return;
      }
      jid = `${digits}@s.whatsapp.net`;
    }
    try {
      const sent = await sock.sendMessage(jid, { text: text.slice(0, 4096) });
      const msgId = String(sent?.key?.id || Date.now());
      const tsIso = new Date().toISOString();
      const norm = {
        external_id: `wa_web:${jid}:${msgId}`,
        channel: 'whatsapp',
        transport: 'whatsapp_web',
        chat_id: jid,
        chat_title: state.chats.get(jid)?.title || _friendlyTitle(jid, ''),
        sender_id: state.me?.id || 'me',
        sender_name: state.me?.name || 'Me',
        direction: 'outbound',
        text: text.slice(0, 4096),
        timestamp: tsIso,
        raw_message_id: msgId,
      };
      state.messages.unshift(norm);
      _sendJson(res, 200, { status: 'ok', chat_id: jid, message_id: msgId, external_id: norm.external_id, timestamp: tsIso });
    } catch (err) {
      _sendJson(res, 500, { status: 'error', message: String(err?.message || err) });
    }
    return;
  }

  if (req.method === 'POST' && p === '/logout') {
    try {
      if (sock) await sock.logout();
    } catch {
      // ignore logout error if already closed
    }
    try {
      fs.rmSync(AUTH_DIR, { recursive: true, force: true });
    } catch {
      // ignore
    }
    state.connection = 'disconnected';
    state.me = null;
    state.qrDataUrl = '';
    state.chats.clear();
    state.messages = [];
    state.msgIds.clear();
    _sendJson(res, 200, { status: 'ok', message: 'WhatsApp Web session unlinked.' });
    return;
  }

  _sendJson(res, 404, { status: 'error', message: 'Not found' });
});

server.listen(PORT, '127.0.0.1', () => {
  console.log(`[WA-Bridge] Listening on http://127.0.0.1:${PORT}`);
  connectWhatsApp().catch((err) => {
    state.connection = 'disconnected';
    state.lastError = String(err?.message || err);
    console.error('[WA-Bridge] Initial connect error:', state.lastError);
  });
});

process.on('SIGINT', () => process.exit(0));
process.on('SIGTERM', () => process.exit(0));
