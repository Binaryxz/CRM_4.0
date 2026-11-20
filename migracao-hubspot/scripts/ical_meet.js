// parseIcs(text, nowMs) -> [{meetingUrl, scheduledAt, title}] for events starting in [now-5min, now+40min]
function parseIcs(text, now) {
  const from = now - 5 * 60000, to = now + 40 * 60000;
  const lines = String(text || '').replace(/\r\n[ \t]/g, '').replace(/\n[ \t]/g, '').split(/\r?\n/);
  const zoned = (y, mo, d, h, mi, s, tz) => {
    const guess = Date.UTC(y, mo - 1, d, h, mi, s);
    if (!tz) return guess;
    try {
      const p = Object.fromEntries(new Intl.DateTimeFormat('en-US', { timeZone: tz, hourCycle: 'h23', year: 'numeric', month: '2-digit',
        day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit' }).formatToParts(new Date(guess)).map(x => [x.type, x.value]));
      const asTz = Date.UTC(+p.year, +p.month - 1, +p.day, +p.hour, +p.minute, +p.second);
      return guess - (asTz - guess);
    } catch (e) { return guess + 3 * 3600e3; } // unknown zone: assume Brasília
  };
  const parseDt = (params, v) => {
    const m = String(v).match(/^(\d{4})(\d{2})(\d{2})(?:T(\d{2})(\d{2})(\d{2})(Z)?)?$/);
    if (!m || !m[4]) return null; // all-day events have no time: skip
    const tz = m[7] ? null : ((params.match(/TZID=([^;:]+)/) || [])[1] || 'America/Sao_Paulo');
    return zoned(+m[1], +m[2], +m[3], +m[4], +m[5], +m[6], tz);
  };
  const out = []; let ev = null;
  for (const line of lines) {
    if (line === 'BEGIN:VEVENT') { ev = { ex: [] }; continue; }
    if (line === 'END:VEVENT') { if (ev) handle(ev); ev = null; continue; }
    if (!ev) continue;
    const i = line.indexOf(':'); if (i < 0) continue;
    const head = line.slice(0, i), val = line.slice(i + 1), name = head.split(';')[0];
    if (name === 'DTSTART') ev.start = parseDt(head, val);
    else if (name === 'SUMMARY') ev.title = val.replace(/\\,/g, ',').replace(/\\n/g, ' ');
    else if (name === 'STATUS') ev.status = val;
    else if (name === 'RRULE') ev.rrule = val;
    else if (name === 'EXDATE') for (const x of val.split(',')) ev.ex.push(parseDt(head, x));
    else if (name === 'RECURRENCE-ID') ev.recId = true;
    if (/meet\.google\.com\/[a-z]{3,4}-[a-z]{3,4}-[a-z]{3,4}/i.test(val) && !ev.meet)
      ev.meet = 'https://meet.google.com/' + val.match(/meet\.google\.com\/([a-z]{3,4}-[a-z]{3,4}-[a-z]{3,4})/i)[1];
  }
  function occurrences(ev) {
    if (!ev.rrule) return [ev.start];
    const r = Object.fromEntries(ev.rrule.split(';').map(x => x.split('=')));
    const step = (+r.INTERVAL || 1), until = r.UNTIL ? parseDt('', r.UNTIL.length === 8 ? r.UNTIL + 'T235959Z' : r.UNTIL) : Infinity;
    const DAYS = ['SU', 'MO', 'TU', 'WE', 'TH', 'FR', 'SA'], res = [];
    const base = ev.start, startDay = Math.floor(base / 86400e3);
    for (let k = -2; k <= 2; k++) {
      const t = base + (Math.floor((now - base) / 86400e3) + k) * 86400e3;
      if (t < base || t > until) continue;
      const dayDiff = Math.round(t / 86400e3) - startDay;
      const wd = DAYS[new Date(t - 3 * 3600e3).getUTCDay()];
      if (r.FREQ === 'DAILY' && dayDiff % step === 0) res.push(t);
      else if (r.FREQ === 'WEEKLY') {
        const byday = (r.BYDAY || DAYS[new Date(base - 3 * 3600e3).getUTCDay()]).split(',');
        if (byday.includes(wd) && Math.floor(dayDiff / 7) % step === 0) res.push(t);
      }
    }
    return res;
  }
  function handle(ev) {
    if (!ev.start || !ev.meet || ev.status === 'CANCELLED') return;
    for (const t of occurrences(ev)) if (t >= from && t <= to && !ev.ex.includes(t))
      out.push({ meetingUrl: ev.meet, scheduledAt: new Date(t).toISOString(), title: ev.title || 'Reunião (agenda)' });
  }
  return out;
}
if (typeof module !== 'undefined') module.exports = parseIcs;
