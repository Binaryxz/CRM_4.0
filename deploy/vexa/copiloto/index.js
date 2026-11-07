// Copiloto da call (Vexa): follows every meeting a Vexa bot is in, and when someone asks the bot
// ("Binary, como funciona …?" said in the call, or "@binary …" typed in the Meet chat) answers from
// the Binary XZ knowledge base, in the Meet chat and on the seller's page.
// Node 22, no dependencies. Config by environment (see deploy/vexa/README.md).
'use strict';
const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');

const env = (k, d) => (process.env[k] ?? d);
const VEXA = env('VEXA_URL', 'http://vexa_vexa:8056').replace(/\/$/, '');
const VEXA_KEY = env('VEXA_API_KEY', '');
const IA_URL = env('IA_URL', '');
const IA_KEY = env('IA_KEY', '');
const KB_DIR = env('KB_DIR', '/kb');
const DATA_DIR = env('DATA_DIR', '/data');
const PORT = +env('PORT', 3000);
const BASE = env('BASE_PATH', '/copiloto').replace(/\/$/, '');
const PAGE_TOKEN = env('PAGE_TOKEN', '');
const POST_TO_CHAT = env('POST_TO_CHAT', 'true') !== 'false';
const POLL_MS = +env('POLL_MS', 3000);
const KB_MAX_CHARS = +env('KB_MAX_CHARS', 250000);
// how the bot is called: spoken name variants the transcriber produces for "Binary"
const WAKE = new RegExp(env('WAKE_REGEX', '\\b(binary|bin[aá]r[iy]|bainar[iy]|b[ae]in[aá]ri|bin[aá]ri[oa])\\b[\\s,:.!?-]*(.*)'), 'i');
const CHAT_WAKE = /^\s*@?(binary|bot)\b[\s,:.-]*(.+)$/i;
// n8n side: API_TOKEN guards /api/agendar (n8n -> Vexa plan with auto-join); END_WEBHOOK receives the
// transcript when a meeting ends (n8n writes summary and transcript to the CRM Reunião)
const API_TOKEN = env('API_TOKEN', '');
const END_WEBHOOK = env('END_WEBHOOK', '');
const END_KEY = env('END_KEY', '');

const log = (...a) => console.log(new Date().toISOString(), ...a);
const meetings = new Map(); // key platform/native_id -> state
let kb = { text: '', files: [], loadedAt: 0 };

function loadKb() {
  try {
    const files = fs.readdirSync(KB_DIR).filter(f => /\.(md|txt)$/i.test(f)).sort();
    let text = '';
    for (const f of files) text += `\n\n### Fonte: ${f}\n\n` + fs.readFileSync(path.join(KB_DIR, f), 'utf8');
    if (text.length > KB_MAX_CHARS) text = text.slice(0, KB_MAX_CHARS) + '\n[base truncada]';
    kb = { text, files, loadedAt: Date.now() };
    log('base de conhecimento:', files.length, 'arquivos,', text.length, 'caracteres');
  } catch (e) { log('base de conhecimento indisponível:', e.message); }
}

async function vexa(method, p, body) {
  const r = await fetch(VEXA + p, { method, headers: { 'X-API-Key': VEXA_KEY, 'Content-Type': 'application/json' },
    body: body ? JSON.stringify(body) : undefined, signal: AbortSignal.timeout(20000) });
  const t = await r.text();
  let j; try { j = JSON.parse(t); } catch { j = { raw: t }; }
  if (!r.ok) throw new Error(`${method} ${p} -> ${r.status} ${t.slice(0, 200)}`);
  return j;
}

function running(status) {
  const list = status.running || status.running_bots || status.bots || [];
  return list.map(b => ({ platform: b.platform, nativeId: b.native_meeting_id || b.native_id || b.meeting_native_id }))
    .filter(b => b.platform && b.nativeId);
}

function stateFor(platform, nativeId) {
  const key = platform + '/' + nativeId;
  if (!meetings.has(key)) meetings.set(key, { key, platform, nativeId, seen: new Set(), chatSeen: new Set(), segments: [],
    qa: [], pending: null, active: true, startedAt: Date.now() });
  return meetings.get(key);
}

async function ask(m, question, origin, who) {
  question = question.trim();
  if (question.length < 6) return;
  // the same question (spoken and typed, or repeated) is answered once per minute
  const norm = question.toLowerCase().replace(/[^a-z0-9à-ú ]/g, '').trim();
  if (m.qa.some(q => q.norm === norm && Date.now() - Date.parse(q.at) < 60000)) return;
  const recent = m.segments.slice(-30).map(s => `${s.speaker || '?'}: ${s.text}`).join('\n');
  const item = { at: new Date().toISOString(), origin, who, question, norm, answer: null, inBase: null, posted: null };
  m.qa.push(item); if (m.qa.length > 100) m.qa.shift();
  log(m.key, 'pergunta', origin, who, question);
  try {
    const r = await fetch(IA_URL, { method: 'POST', headers: { 'x-vs-key': IA_KEY, 'Content-Type': 'application/json' },
      signal: AbortSignal.timeout(90000), body: JSON.stringify({ messages: [
        { role: 'system', content: 'Você é o assistente técnico da Binary XZ numa reunião de vendas. Responda em português do Brasil, ' +
          'de forma direta e curta (no máximo 600 caracteres), usando SOMENTE as informações da BASE DE CONHECIMENTO. ' +
          'Se a resposta não estiver na base, não invente: diga que o time vai confirmar e retornar. Nunca cite preços ou prazos que não estejam na base. ' +
          'Responda em JSON: {"resposta": "...", "na_base": true|false}' },
        { role: 'user', content: `BASE DE CONHECIMENTO:\n${kb.text || '(vazia)'}\n\nTRECHO RECENTE DA REUNIÃO:\n${recent}\n\nPERGUNTA (${origin === 'chat' ? 'chat' : 'falada'} por ${who || 'participante'}): ${question}` },
      ] }) });
    const j = await r.json();
    const out = JSON.parse(j.content || '{}');
    item.answer = String(out.resposta || '').slice(0, 1900);
    item.inBase = out.na_base !== false;
  } catch (e) { item.answer = null; item.error = e.message; log(m.key, 'erro IA', e.message); }
  if (item.answer && POST_TO_CHAT) {
    try {
      const r = await vexa('POST', `/bots/${m.platform}/${m.nativeId}/chat`, { text: '🤖 ' + item.answer });
      item.posted = r.status || 'queued'; item.requestId = r.request_id;
    } catch (e) { item.posted = 'erro: ' + e.message; log(m.key, 'erro chat', e.message); }
  }
  fs.appendFile(path.join(DATA_DIR, 'copiloto.jsonl'), JSON.stringify({ meeting: m.key, ...item }) + '\n', () => {});
}

async function pollMeeting(m) {
  // spoken questions: completed segments only (drafts get replaced)
  const t = await vexa('GET', `/transcripts/${m.platform}/${m.nativeId}`);
  for (const s of t.segments || []) {
    if (!s.completed) continue;
    const id = s.segment_id || `${s.speaker}:${s.start}`;
    if (m.seen.has(id)) continue;
    m.seen.add(id);
    if (s.source === 'chat') continue;
    m.segments.push({ speaker: s.speaker, text: s.text, start: s.start }); if (m.segments.length > 400) m.segments.shift();
    if (m.pending && m.pending.speaker === s.speaker) m.pending.text += ' ' + s.text;
    const hit = String(s.text || '').match(WAKE);
    if (hit && !m.pending) m.pending = { speaker: s.speaker, text: hit[2] || '', at: Date.now() };
  }
  // a spoken question may continue in the next segments: ask on "?" or after 6 s
  if (m.pending && (/[?？]\s*$/.test(m.pending.text) || Date.now() - m.pending.at > 6000)) {
    const p = m.pending; m.pending = null; await ask(m, p.text, 'fala', p.speaker);
  }
  // typed questions in the Meet chat
  const c = await vexa('GET', `/bots/${m.platform}/${m.nativeId}/chat`).catch(() => ({ messages: [] }));
  for (const msg of c.messages || []) {
    const id = `${msg.timestamp}:${msg.sender}:${msg.text}`;
    if (m.chatSeen.has(id)) continue;
    m.chatSeen.add(id);
    if (msg.is_from_bot || String(msg.text || '').startsWith('🤖')) continue;
    const hit = String(msg.text || '').match(CHAT_WAKE);
    if (hit) await ask(m, hit[2], 'chat', msg.sender);
  }
}

// meeting ended: send the full transcript and the Q&A to n8n (retries for a few minutes, the
// transcript may still be finalizing right after the bot leaves)
async function finish(m, attempt = 0) {
  if (!END_WEBHOOK) return;
  try {
    await new Promise(r => setTimeout(r, attempt ? 60000 : 20000));
    const t = await vexa('GET', `/transcripts/${m.platform}/${m.nativeId}`);
    const segs = (t.segments || []).filter(s => s.completed !== false && s.source !== 'chat')
      .map(s => ({ speaker: s.speaker, text: s.text, start: s.start, end: s.end }));
    const chat = (t.segments || []).filter(s => s.source === 'chat').map(s => ({ speaker: s.speaker, text: s.text }));
    const r = await fetch(END_WEBHOOK, { method: 'POST', signal: AbortSignal.timeout(60000),
      headers: { 'Content-Type': 'application/json', 'x-vs-key': END_KEY },
      body: JSON.stringify({ platform: m.platform, nativeId: m.nativeId, meetingUrl: t.constructed_meeting_url || null,
        meetingId: t.id || null, start: t.start_time || null, end: t.end_time || null, segments: segs, chat,
        qa: m.qa.map(({ question, answer, who, origin, inBase }) => ({ question, answer, who, origin, inBase })) }) });
    if (!r.ok) throw new Error('n8n ' + r.status);
    log(m.key, 'reunião encerrada enviada ao n8n:', segs.length, 'falas');
  } catch (e) {
    log(m.key, 'erro ao enviar fim da reunião', e.message);
    if (attempt < 4) finish(m, attempt + 1);
  }
}

// n8n asks the bot to join a planned meeting (auto-join ~60 s before start)
async function agendar(body) {
  const req = { meeting_url: body.meetingUrl, scheduled_at: body.scheduledAt, title: body.title || undefined, auto_join: true };
  try { return await vexa('POST', '/meetings', req); }
  catch (e) {
    // 409: a plan for this link already exists -> move it to the new time
    if (!/ 409 /.test(e.message)) throw e;
    const id = String(body.meetingUrl).split('/').pop().split('?')[0];
    return vexa('PATCH', `/meetings/google_meet/${id}`, { scheduled_at: body.scheduledAt, title: body.title || undefined });
  }
}

let busy = false;
async function tick() {
  if (busy) return; busy = true;
  try {
    const live = running(await vexa('GET', '/bots/status'));
    const keys = new Set(live.map(b => b.platform + '/' + b.nativeId));
    for (const m of meetings.values()) if (!keys.has(m.key) && m.active) { m.active = false; m.endedAt = Date.now(); finish(m); }
    for (const b of live) {
      const m = stateFor(b.platform, b.nativeId); m.active = true;
      await pollMeeting(m).catch(e => log(m.key, 'erro', e.message));
    }
    // forget meetings that ended more than 6 h ago
    for (const [k, m] of meetings) if (!m.active && Date.now() - m.startedAt > 6 * 3600e3) meetings.delete(k);
  } catch (e) { log('erro status', e.message); }
  busy = false;
}

const esc = s => String(s ?? '').replace(/[&<>"]/g, ch => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[ch]));
function page() {
  const ms = [...meetings.values()].sort((a, b) => b.startedAt - a.startedAt);
  const blocks = ms.map(m => `<section><h2>${esc(m.nativeId)} <small>${m.active ? '● ao vivo' : 'encerrada'}</small></h2>
    <h3>Perguntas e respostas</h3>${m.qa.slice().reverse().map(q => `<div class="qa"><div class="q">${esc(q.who)} (${esc(q.origin)}): ${esc(q.question)}</div>
      <div class="a">${q.answer ? esc(q.answer) : '<em>' + esc(q.error || 'pensando…') + '</em>'}${q.inBase === false ? ' <span class="w">fora da base</span>' : ''}</div></div>`).join('') || '<p class="muted">Nenhuma pergunta ainda.</p>'}
    <h3>Transcrição</h3><div class="tr">${m.segments.slice(-15).map(s => `<p><b>${esc(s.speaker)}:</b> ${esc(s.text)}</p>`).join('') || '<p class="muted">Aguardando falas…</p>'}</div></section>`).join('');
  return `<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="refresh" content="5"><title>Copiloto Binary XZ</title><style>
:root{--bg:#f7f7f8;--fg:#1d1d1f;--card:#fff;--muted:#6b6b70;--acc:#3b5bdb;--w:#c92a2a}
@media (prefers-color-scheme:dark){:root{--bg:#141416;--fg:#ececf1;--card:#1f1f23;--muted:#9a9aa3;--acc:#748ffc;--w:#ff8787}}
body{margin:0;padding:16px;font:15px/1.45 system-ui,sans-serif;background:var(--bg);color:var(--fg)}h1{font-size:20px}
section{background:var(--card);border-radius:10px;padding:12px 16px;margin:12px 0}h2{font-size:16px;margin:4px 0}h2 small{color:var(--acc);font-weight:500}
h3{font-size:13px;text-transform:uppercase;color:var(--muted);margin:14px 0 6px}.qa{margin:8px 0}.q{color:var(--muted)}.a{margin-top:2px}
.w{color:var(--w);font-size:12px}.tr p{margin:3px 0}.muted{color:var(--muted)}</style></head><body>
<h1>Copiloto Binary XZ</h1><p class="muted">Base: ${kb.files.length} arquivo(s). Pergunte falando "Binary, …" ou no chat do Meet com "@binary …".</p>
${blocks || '<p class="muted">Nenhum bot em reunião agora.</p>'}</body></html>`;
}

http.createServer((req, res) => {
  const u = new URL(req.url, 'http://x');
  if (u.pathname === BASE + '/health') { res.end('ok'); return; }
  if (u.pathname === BASE + '/api/agendar' && req.method === 'POST') {
    if (!API_TOKEN || req.headers['x-vs-key'] !== API_TOKEN) { res.writeHead(403); res.end('forbidden'); return; }
    let b = ''; req.on('data', c => b += c);
    req.on('end', async () => {
      res.setHeader('Content-Type', 'application/json');
      try {
        const body = JSON.parse(b || '{}');
        if (!/^https:\/\/meet\.google\.com\//.test(body.meetingUrl || '') || !body.scheduledAt) throw new Error('meetingUrl (Google Meet) e scheduledAt são obrigatórios');
        const r = await agendar(body); log('agendado', body.meetingUrl, body.scheduledAt); res.end(JSON.stringify({ ok: true, meeting: r }));
      } catch (e) { log('erro agendar', e.message); res.writeHead(502); res.end(JSON.stringify({ ok: false, error: e.message })); }
    });
    return;
  }
  if (PAGE_TOKEN && u.searchParams.get('t') !== PAGE_TOKEN) { res.writeHead(403); res.end('forbidden'); return; }
  if (u.pathname === BASE + '/api/state') {
    res.setHeader('Content-Type', 'application/json');
    res.end(JSON.stringify([...meetings.values()].map(m => ({ key: m.key, active: m.active, qa: m.qa, segments: m.segments.slice(-50) }))));
    return;
  }
  if (u.pathname === BASE || u.pathname === BASE + '/') { res.setHeader('Content-Type', 'text/html; charset=utf-8'); res.end(page()); return; }
  res.writeHead(404); res.end('not found');
}).listen(PORT, () => log('copiloto na porta', PORT, BASE));

for (const k of ['VEXA_API_KEY', 'IA_URL', 'IA_KEY']) if (!env(k, '')) log('AVISO: falta a variável', k);
try { fs.mkdirSync(DATA_DIR, { recursive: true }); } catch {}
loadKb(); setInterval(loadKb, 5 * 60e3);
setInterval(tick, POLL_MS); tick();
