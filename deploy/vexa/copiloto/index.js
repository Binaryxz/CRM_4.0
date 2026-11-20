// Copiloto da call (Vexa): sends the bot ("Felipe") to the planned meetings, follows every meeting it
// is in, and when someone asks it in the Meet chat ("Felipe, como funciona …?" or "@felipe …") answers
// from the Binary XZ knowledge base (the CRM "Base de conhecimento" + /kb files), in the Meet chat and
// on the seller's page. When the call ends it sends transcript, recording link and Q&A to n8n.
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
const BOT_NAME = env('BOT_NAME', 'Felipe');
// questions only in the Meet chat by default; SPOKEN_TRIGGER=true also listens for "Felipe, …" said aloud
const SPOKEN = env('SPOKEN_TRIGGER', 'false') === 'true';
const WAKE = new RegExp(env('WAKE_REGEX', '\\b(felipe|binary)\\b[\\s,:.!?-]*(.*)'), 'i');
const CHAT_WAKE = new RegExp(env('CHAT_WAKE_REGEX', '^\\s*@?(felipe|binary|bot)\\b[\\s,:.!?-]*(.+)$'), 'is');
// transcription language: "auto" (default) lets Whisper detect any language; a list like "pt,en,es"
// restricts detection to those codes (first one is the fallback)
const LANGS = env('LANGUAGES', 'auto').split(',').map(x => x.trim()).filter(x => x && x !== 'auto');
const LEAVE_ALONE_MS = +env('LEAVE_ALONE_MS', 300000);      // leave 5 min after everyone else left
const NO_ONE_JOINED_MS = +env('NO_ONE_JOINED_MS', 900000);  // leave if nobody shows up in 15 min
const MAX_BOT_MS = +env('MAX_BOT_MS', 4 * 3600e3);
const RETRIES = +env('BOT_RETRIES', 4);                         // re-send the bot if it leaves without hearing anything
const RETRY_WINDOW_MS = +env('BOT_RETRY_WINDOW_MS', 25 * 60000); // ... while the meeting may still be starting
const RETRY_DELAY_MS = +env('BOT_RETRY_DELAY_MS', 60000);        // wait between attempts
// Whisper used directly when Vexa's live transcript comes back empty (transcribes the recording)
const WHISPER = env('WHISPER_URL', 'http://whisper:8000');
// CRM knowledge base (object "Base de conhecimento", only Ativo = sim)
const CRM_URL = env('CRM_URL', 'https://sales.app.runonflux.io').replace(/\/$/, '');
const CRM_KEY = env('CRM_API_KEY', '');
const PUBLIC_URL = env('PUBLIC_URL', 'https://chat.binaryxz.com').replace(/\/$/, '');
// documentation sites searched on every question (llms-full.txt, Mintlify/GitBook style); comma-separated
const DOCS_URLS = env('DOCS_URLS', 'https://docs.binaryxz.com/llms-full.txt').split(',').map(x => x.trim()).filter(Boolean);
const DOCS_TOP = +env('DOCS_TOP', 4);
// n8n side: API_TOKEN guards /api/agendar (n8n -> Vexa plan with auto-join); END_WEBHOOK receives the
// transcript when a meeting ends (n8n writes summary and transcript to the CRM Reunião)
const API_TOKEN = env('API_TOKEN', '');
const END_WEBHOOK = env('END_WEBHOOK', '');
const END_KEY = env('END_KEY', '');

const log = (...a) => console.log(new Date().toISOString(), ...a);
const meetings = new Map(); // key platform/native_id -> state
let kb = { text: '', instructions: '', files: [], loadedAt: 0 };

async function crmArticles() {
  if (!CRM_KEY) return null;
  const out = []; let cursor = null;
  for (let page = 0; page < 20; page++) {
    const q = `${CRM_URL}/rest/basesConhecimento?limit=60&filter=${encodeURIComponent('ativo[eq]:true')}` + (cursor ? `&starting_after=${encodeURIComponent(cursor)}` : '');
    const r = await fetch(q, { headers: { Authorization: 'Bearer ' + CRM_KEY }, signal: AbortSignal.timeout(30000) });
    if (!r.ok) throw new Error('CRM ' + r.status);
    const j = await r.json();
    out.push(...((j.data || {}).basesConhecimento || []));
    if (!(j.pageInfo || {}).hasNextPage) break;
    cursor = j.pageInfo.endCursor;
  }
  return out;
}

async function loadKb() {
  let text = '', instructions = '', files = [], arts = null;
  try {
    files = fs.readdirSync(KB_DIR).filter(f => /\.(md|txt)$/i.test(f)).sort();
  } catch { files = []; }
  try { arts = await crmArticles(); } catch (e) { log('base do CRM indisponível:', e.message); }
  if (arts && arts.length) {
    for (const a of arts) {
      const body = [a.conteudo, a.textoArquivos].filter(Boolean).join('\n\n');
      // "Instrução (prompt)" articles shape how Felipe behaves; the rest is what he knows
      if (a.tipo === 'INSTRUCAO') instructions += `\n${body}`;
      else text += `\n\n### ${a.name || 'Artigo'}\n\n${body}`;
    }
  } else {
    // CRM not configured or unreachable: fall back to the files in /kb
    for (const f of files) text += `\n\n### Fonte: ${f}\n\n` + fs.readFileSync(path.join(KB_DIR, f), 'utf8');
  }
  if (text.length > KB_MAX_CHARS) text = text.slice(0, KB_MAX_CHARS) + '\n[base truncada]';
  if (text) kb = { text, instructions: instructions.trim(), files: arts && arts.length ? arts.map(a => a.name) : files, source: arts && arts.length ? 'CRM' : 'arquivos', loadedAt: Date.now() };
  log('base de conhecimento:', kb.source, kb.files.length, 'itens,', kb.text.length, 'caracteres');
}

// ---- documentation search: pages from llms-full.txt, ranked by word overlap with the question ----
let docs = [];
const norm = t => String(t || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
const STOP = new Set('a o as os de da do das dos e em no na nos nas um uma para por com que qual quais como se ou ao the of and to in for is on with what how are your you vocês voces voce você sobre tem ter faz fazem'.split(' '));
const words = t => norm(t).match(/[a-z0-9]{3,}/g)?.filter(w => !STOP.has(w)) || [];
async function loadDocs() {
  const pages = [];
  for (const start of DOCS_URLS) {
    // llms.txt (same folder) maps each page title to its URL
    const links = {};
    try {
      const idx = await (await fetch(start.replace(/llms-full\.txt$/, 'llms.txt'), { signal: AbortSignal.timeout(30000) })).text();
      for (const mm of idx.matchAll(/\[([^\]]+)\]\((https?:[^)\s]+)\)/g)) links[norm(mm[1]).replace(/\s+/g, ' ').trim()] = mm[2].replace(/\.md$/, '');
    } catch { /* titles keep the site URL */ }
    let url = start;
    for (let part = 0; url && part < 10; part++) {
      try {
        const r = await fetch(url, { signal: AbortSignal.timeout(60000) });
        if (!r.ok) throw new Error(String(r.status));
        const text = await r.text();
        const next = (text.match(/Next part:\s*(\S+)/) || [])[1];
        const origin = new URL(start).origin;
        // each page starts with "# Title"; "Source: <url>" lines point to the page when present
        for (const chunk of text.split(/\n(?=# )/)) {
          const title = (chunk.match(/^# (.+)/) || [])[1];
          if (!title) continue;
          const src = links[norm(title).replace(/\s+/g, ' ').trim()] || (chunk.match(/Source:\s*(https?:\S+)/) || [])[1] || origin;
          const body = chunk.slice(0, 12000);
          pages.push({ title: title.trim(), url: src, body, terms: new Set(words(title + ' ' + body)) , titleTerms: new Set(words(title)) });
        }
        url = next && next !== url ? next : null;
      } catch (e) { log('docs indisponível', url, e.message); url = null; }
    }
  }
  if (pages.length) { docs = pages; log('documentação:', pages.length, 'páginas'); }
}
function searchDocs(question) {
  const q = [...new Set(words(question))];
  if (!q.length || !docs.length) return [];
  return docs.map(p => ({ p, score: q.reduce((s, w) => s + (p.titleTerms.has(w) ? 3 : 0) + (p.terms.has(w) ? 1 : 0), 0) }))
    .filter(x => x.score > 0).sort((a, b) => b.score - a.score).slice(0, DOCS_TOP).map(x => x.p);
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
    qa: [], chatLog: [], pending: null, active: true, startedAt: Date.now() });
  return meetings.get(key);
}

async function ask(m, question, origin, who) {
  question = question.trim();
  if (question.length < 6) return;
  // the same question (spoken and typed, or repeated) is answered once per minute
  const norm = question.toLowerCase().replace(/[^a-z0-9à-ú ]/g, '').trim();
  if (m.qa.some(q => q.norm === norm && Date.now() - Date.parse(q.at) < 60000)) return;
  const recent = m.segments.slice(-30).map(s => `${s.speaker || '?'}: ${s.text}`).join('\n');
  const found = searchDocs(question + ' ' + m.segments.slice(-3).map(s => s.text).join(' '));
  const docsText = found.map(p => `## ${p.title}\nLink: ${p.url}\n${p.body}`).join('\n\n');
  const item = { at: new Date().toISOString(), origin, who, question, norm, answer: null, inBase: null, posted: null, docs: [] };
  m.qa.push(item); if (m.qa.length > 100) m.qa.shift();
  log(m.key, 'pergunta', origin, who, question);
  try {
    const r = await fetch(IA_URL, { method: 'POST', headers: { 'x-vs-key': IA_KEY, 'Content-Type': 'application/json' },
      signal: AbortSignal.timeout(90000), body: JSON.stringify({ messages: [
        { role: 'system', content: `Você é ${BOT_NAME}, assistente técnico da Binary XZ numa reunião de vendas. Responda sempre no mesmo idioma em que a pergunta foi feita, seja qual for (português, inglês, espanhol, francês, alemão, italiano, chinês etc.), traduzindo o conteúdo da base quando preciso, ` +
          'de forma direta e curta (no máximo 600 caracteres), usando SOMENTE as informações da BASE DE CONHECIMENTO. ' +
          'Se a resposta não estiver na base, não invente: diga que o time vai confirmar e retornar. Nunca cite preços ou prazos que não estejam na base. ' +
          'Além da base, use a DOCUMENTAÇÃO encontrada (docs.binaryxz.com); quando a resposta vier de lá, inclua o link da página no fim. ' +
          'Responda em JSON: {"resposta": "...", "na_base": true|false}' +
          (kb.instructions ? '\n\nINSTRUÇÕES DA EQUIPE (siga sempre, sem contrariar as regras acima):\n' + kb.instructions : '') },
        { role: 'user', content: `BASE DE CONHECIMENTO:\n${kb.text || '(vazia)'}\n\nDOCUMENTAÇÃO ENCONTRADA (docs.binaryxz.com):\n${docsText || '(nada encontrado)'}\n\nTRECHO RECENTE DA REUNIÃO:\n${recent}\n\nPERGUNTA (${origin === 'chat' ? 'chat' : 'falada'} por ${who || 'participante'}): ${question}` },
      ] }) });
    const j = await r.json();
    const out = JSON.parse(j.content || '{}');
    item.answer = String(out.resposta || '').slice(0, 1900);
    item.inBase = out.na_base !== false;
  } catch (e) { item.answer = null; item.error = e.message; log(m.key, 'erro IA', e.message); }
  if (item.answer && POST_TO_CHAT) {
    try {
      const r = await vexa('POST', `/bots/${m.platform}/${m.nativeId}/chat`, { text: item.answer });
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
    if (s.source === 'chat') { await onChat(m, { sender: s.speaker, text: s.text, timestamp: s.start }); continue; }
    m.segments.push({ speaker: s.speaker, text: s.text, start: s.start }); if (m.segments.length > 400) m.segments.shift();
    if (m.pending && m.pending.speaker === s.speaker) m.pending.text += ' ' + s.text;
    const hit = SPOKEN && String(s.text || '').match(WAKE);
    if (hit && !m.pending) m.pending = { speaker: s.speaker, text: hit[2] || '', at: Date.now() };
  }
  // a spoken question may continue in the next segments: ask on "?" or after 6 s
  if (m.pending && (/[?？]\s*$/.test(m.pending.text) || Date.now() - m.pending.at > 6000)) {
    const p = m.pending; m.pending = null; await ask(m, p.text, 'fala', p.speaker);
  }
  // typed questions in the Meet chat
  const c = await vexa('GET', `/bots/${m.platform}/${m.nativeId}/chat`).catch(() => ({ messages: [] }));
  for (const msg of c.messages || []) await onChat(m, msg);
}

async function onChat(m, msg) {
  const text = String(msg.text || '').trim();
  const id = `${msg.sender}:${text}`;
  if (!text || m.chatSeen.has(id)) return;
  m.chatSeen.add(id);
  if (msg.is_from_bot || msg.sender === BOT_NAME || m.qa.some(q => q.answer === text)) return;
  m.chatLog.push({ sender: msg.sender, text, at: new Date().toISOString() }); if (m.chatLog.length > 200) m.chatLog.shift();
  log(m.key, 'chat', msg.sender, text.slice(0, 120));
  const hit = text.match(CHAT_WAKE);
  if (hit) await ask(m, hit[2], 'chat', msg.sender);
}

// meeting ended: send the full transcript and the Q&A to n8n (retries for a few minutes, the
// transcript may still be finalizing right after the bot leaves)
// Vexa's live transcript can come back empty (transcriber down or slow); then the recording is sent to Whisper
async function transcribeRecording(recId, mediaId) {
  const audio = await fetch(`${VEXA}/recordings/${recId}/media/${mediaId}/raw?type=audio`, { headers: { 'X-API-Key': VEXA_KEY },
    signal: AbortSignal.timeout(120000) });
  if (!audio.ok) throw new Error('gravação ' + audio.status);
  const form = new FormData();
  form.append('file', new Blob([await audio.arrayBuffer()], { type: 'audio/webm' }), 'reuniao.webm');
  form.append('response_format', 'verbose_json');
  if (LANGS.length === 1) form.append('language', LANGS[0]);
  const r = await fetch(`${WHISPER}/v1/audio/transcriptions`, { method: 'POST', body: form, signal: AbortSignal.timeout(3 * 3600e3) });
  const txt = await r.text();
  if (!r.ok) throw new Error(`whisper ${r.status} ${txt.slice(0, 200)}`);
  const j = JSON.parse(txt);
  return (j.segments || []).map(x => ({ speaker: 'Participante', text: String(x.text || '').trim(), start: x.start, end: x.end, language: j.language }))
    .filter(x => x.text);
}

async function finish(m, attempt = 0) {
  if (!END_WEBHOOK) return;
  try {
    await new Promise(r => setTimeout(r, attempt ? 60000 : 20000));
    const t = await vexa('GET', `/transcripts/${m.platform}/${m.nativeId}`);
    let segs = (t.segments || []).filter(s => s.completed !== false && s.source !== 'chat')
      .map(s => ({ speaker: s.speaker, text: s.text, start: s.start, end: s.end }));
    const chat = (t.segments || []).filter(s => s.source === 'chat').map(s => ({ speaker: s.speaker, text: s.text }));
    const rec = (((t.data || {}).recordings) || [])[0] || null;
    const media = rec && (rec.media_files || []).find(f => f.type === 'audio');
    if (!segs.length && !media && attempt < 2) throw new Error('gravação ainda não disponível');
    if (!segs.length && rec && media) {
      try { segs = await transcribeRecording(rec.id, media.id); log(m.key, 'transcrição pela gravação:', segs.length, 'trechos'); }
      catch (e) { log(m.key, 'erro ao transcrever a gravação', e.message); }
    }
    const langs = {}; for (const s of [...(t.segments || []), ...segs]) if (s.language) langs[s.language] = (langs[s.language] || 0) + 1;
    const language = Object.entries(langs).sort((a, b) => b[1] - a[1]).map(x => x[0])[0] || null;
    const recordingUrl = rec && media ? `${PUBLIC_URL}${BASE}/gravacao/${rec.id}/${media.id}?t=${PAGE_TOKEN}` : null;
    const r = await fetch(END_WEBHOOK, { method: 'POST', signal: AbortSignal.timeout(60000),
      headers: { 'Content-Type': 'application/json', 'x-vs-key': END_KEY },
      body: JSON.stringify({ platform: m.platform, nativeId: m.nativeId, meetingUrl: t.constructed_meeting_url || null,
        meetingId: t.id || null, start: t.start_time || null, end: t.end_time || null, segments: segs, chat, language, recordingUrl,
        qa: m.qa.map(({ question, answer, who, origin, inBase }) => ({ question, answer, who, origin, inBase })) }) });
    if (!r.ok) throw new Error('n8n ' + r.status);
    log(m.key, 'reunião encerrada enviada ao n8n:', segs.length, 'falas');
  } catch (e) {
    log(m.key, 'erro ao enviar fim da reunião', e.message);
    if (attempt < 4) finish(m, attempt + 1);
  }
}

// planned meetings (n8n -> /api/agendar). The copiloto itself sends the bot ~1 min before the start so
// it can set the name, languages and auto-leave (Vexa's own auto-join takes none of them).
const AGENDA_FILE = path.join(DATA_DIR, 'agenda.json');
let agenda = {};
try { agenda = JSON.parse(fs.readFileSync(AGENDA_FILE, 'utf8')); } catch { agenda = {}; }
const saveAgenda = () => fs.writeFile(AGENDA_FILE, JSON.stringify(agenda), () => {});
const meetId = url => (String(url).match(/meet\.google\.com\/(?:meet\/)?([a-z]{3,4}-[a-z]{3,4}-[a-z]{3,4})/i) || [])[1];

async function agendar(body) {
  const id = meetId(body.meetingUrl);
  if (!id) throw new Error('link do Meet inválido: ' + body.meetingUrl);
  const at = Date.parse(body.scheduledAt);
  if (!at) throw new Error('scheduledAt inválido');
  agenda[id] = { id, at, title: body.title || '', sent: agenda[id] && agenda[id].at === at ? agenda[id].sent : false };
  saveAgenda();
  return { nativeId: id, at: new Date(at).toISOString() };
}

async function sendBots() {
  const now = Date.now();
  for (const a of Object.values(agenda)) {
    if (now > a.at + 6 * 3600e3) { delete agenda[a.id]; saveAgenda(); continue; }
    if (a.sent || now < a.at - 90000 || now > a.at + RETRY_WINDOW_MS) continue;
    if (a.tries && a.lastTry && now - a.lastTry < RETRY_DELAY_MS) continue;
    try {
      await vexa('POST', '/bots', { platform: 'google_meet', native_meeting_id: a.id, bot_name: BOT_NAME,
        ...(LANGS.length ? { language: LANGS[0], allowed_languages: LANGS } : {}), recording_enabled: true, transcribe_enabled: true,
        automatic_leave: { max_time_left_alone: LEAVE_ALONE_MS, no_one_joined_timeout: NO_ONE_JOINED_MS, max_bot_time: MAX_BOT_MS } });
      a.sent = true; a.lastTry = now; saveAgenda(); log('bot enviado', a.id, a.title, a.tries ? `(tentativa ${a.tries + 1})` : '');
    } catch (e) {
      if (/ 409 /.test(e.message)) { a.sent = true; saveAgenda(); log('bot já estava na reunião', a.id); }
      else log('erro ao enviar bot', a.id, e.message);
    }
  }
}

let busy = false;
async function tick() {
  if (busy) return; busy = true;
  try {
    await sendBots();
    const live = running(await vexa('GET', '/bots/status'));
    const keys = new Set(live.map(b => b.platform + '/' + b.nativeId));
    for (const m of meetings.values()) if (!keys.has(m.key) && m.active) {
      m.active = false; m.endedAt = Date.now();
      // left in the first minutes with nothing heard or asked (not admitted from the lobby, or nobody there yet):
      // send it again, up to RETRIES times while the meeting can still be starting
      const a = agenda[m.nativeId];
      if (a && !m.segments.length && !m.qa.length && Date.now() < a.at + RETRY_WINDOW_MS && (a.tries || 0) < RETRIES) {
        a.sent = false; a.tries = (a.tries || 0) + 1; saveAgenda(); log(m.key, 'bot saiu sem ouvir nada; reenviando', a.tries);
        continue;
      }
      finish(m);
    }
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
    <h3>Chat da reunião</h3><div class="tr">${m.chatLog.slice(-10).map(c => `<p><b>${esc(c.sender)}:</b> ${esc(c.text)}</p>`).join('') || '<p class="muted">Nenhuma mensagem captada.</p>'}</div>
    <h3>Transcrição</h3><div class="tr">${m.segments.slice(-15).map(s => `<p><b>${esc(s.speaker)}:</b> ${esc(s.text)}</p>`).join('') || '<p class="muted">Aguardando falas…</p>'}</div></section>`).join('');
  return `<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="refresh" content="5"><title>Copiloto Binary XZ</title><style>
:root{--bg:#f7f7f8;--fg:#1d1d1f;--card:#fff;--muted:#6b6b70;--acc:#3b5bdb;--w:#c92a2a}
@media (prefers-color-scheme:dark){:root{--bg:#141416;--fg:#ececf1;--card:#1f1f23;--muted:#9a9aa3;--acc:#748ffc;--w:#ff8787}}
body{margin:0;padding:16px;font:15px/1.45 system-ui,sans-serif;background:var(--bg);color:var(--fg)}h1{font-size:20px}
section{background:var(--card);border-radius:10px;padding:12px 16px;margin:12px 0}h2{font-size:16px;margin:4px 0}h2 small{color:var(--acc);font-weight:500}
h3{font-size:13px;text-transform:uppercase;color:var(--muted);margin:14px 0 6px}.qa{margin:8px 0}.q{color:var(--muted)}.a{margin-top:2px}
.w{color:var(--w);font-size:12px}.tr p{margin:3px 0}.muted{color:var(--muted)}</style></head><body>
<h1>Copiloto Binary XZ · ${esc(BOT_NAME)}</h1><p class="muted">Base (${esc(kb.source || '')}): ${kb.files.length} item(ns). Pergunte no chat do Meet começando com "${esc(BOT_NAME)}," ou "@${esc(BOT_NAME.toLowerCase())}".</p>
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
        if (!meetId(body.meetingUrl || '') || !body.scheduledAt) throw new Error('meetingUrl (Google Meet) e scheduledAt são obrigatórios');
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
  const g = u.pathname.match(new RegExp('^' + BASE + '/gravacao/(\\d+)/(\\d+)$'));
  if (g) {
    fetch(`${VEXA}/recordings/${g[1]}/media/${g[2]}/raw?type=audio`, { headers: { 'X-API-Key': VEXA_KEY } }).then(async r => {
      res.writeHead(r.status, { 'Content-Type': r.headers.get('content-type') || 'audio/webm', 'Content-Disposition': `inline; filename="reuniao-${g[1]}.webm"` });
      for await (const chunk of r.body) res.write(chunk);
      res.end();
    }).catch(e => { res.writeHead(502); res.end(e.message); });
    return;
  }
  if (u.pathname === BASE || u.pathname === BASE + '/') { res.setHeader('Content-Type', 'text/html; charset=utf-8'); res.end(page()); return; }
  res.writeHead(404); res.end('not found');
}).listen(PORT, () => log('copiloto na porta', PORT, BASE));

for (const k of ['VEXA_API_KEY', 'IA_URL', 'IA_KEY']) if (!env(k, '')) log('AVISO: falta a variável', k);
try { fs.mkdirSync(DATA_DIR, { recursive: true }); } catch {}
loadKb(); setInterval(loadKb, 5 * 60e3);
loadDocs(); setInterval(loadDocs, 6 * 3600e3);
setInterval(tick, POLL_MS); tick();
