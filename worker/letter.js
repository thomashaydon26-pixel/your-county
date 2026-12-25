// The weekly email: events, council and road work. People sign up on the site, confirm by email, and can stop with one tap.
// Only the email address is kept, and stopping deletes it. It is written from the site's own files. No AI is used, and opens and taps are not tracked.
// It uses the same settings as Add an Event, plus WORKER_URL (this server's own address). LETTER_MAX is how many people can be on the list: Resend's free plan sends 100 emails a day in all.
import { mail, pageOf, sha, today } from './events.js';
const J = (o, status = 200) => new Response(JSON.stringify(o), { status, headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store' } });
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';'), max = env => Math.max(0, parseInt(env.LETTER_MAX) || 70);
export const leOpen = env => !!(env.RESEND_KEY && /^https:\/\//.test(env.SITE_URL || '') && env.MAIL_FROM && /^https?:\/\//.test(env.WORKER_URL || '') && (env.REVIEW_KEY || '').trim().length >= 10);
export const leInit = sql => sql.exec('CREATE TABLE IF NOT EXISTS letter(email TEXT PRIMARY KEY,id TEXT,state TEXT,t0 INTEGER,ip TEXT,sent TEXT)');
export const leTidy = sql => sql.exec("DELETE FROM letter WHERE state='new' AND t0<?", Math.floor(Date.now() / 1000) - 2 * 86400);
const count = sql => [...sql.exec("SELECT COUNT(*) n FROM letter WHERE state='on'")][0].n, key = (env, id, what) => sha(env.REVIEW_KEY + '|' + what + '|' + id);
const same = (a, b) => { let d = a.length ^ b.length; for (let i = 0; i < b.length; i++) d |= (a.charCodeAt(i) || 0) ^ b.charCodeAt(i); return !d; };

const dow = d => new Date(d + 'T12:00:00Z').getUTCDay(), say = (d, o) => new Date(d + 'T12:00:00Z').toLocaleDateString('en-CA', { timeZone: 'UTC', ...o }), day = d => say(d, { weekday: 'long', month: 'long', day: 'numeric' });
const plus = (d, n) => new Date(Date.parse(d + 'T12:00:00Z') + n * 864e5).toISOString().slice(0, 10), hm = t => { const [h, m] = t.split(':').map(Number); return `${h % 12 || 12}${m ? ':' + String(m).padStart(2, '0') : ''} ${h < 12 ? 'am' : 'pm'}`; };
// What goes in: [heading, [[title, detail]], [link words, address]]
export function compose({ ev, po, td }, site, t = today()) {
  const S = [], end = plus(t, 6);
  if (ev?.events) {
    const L = ev.events.filter(e => !e.on).flatMap(e => { const w = e.when.find(w => w[0] >= t && w[0] <= end); return w ? [{ e, w }] : []; });
    const once = L.filter(x => x.e.when.filter(w => w[0] >= t).length < 5), P = (once.length >= 6 ? once : L).sort((a, b) => (a.w[0] + a.w[1]).localeCompare(b.w[0] + b.w[1]));
    const by = {}; for (const x of P) (by[x.w[0]] ??= []).push(x); const pick = []; for (let i = 0; i < 4 && pick.length < 12; i++) for (const d in by) if (by[d][i] && pick.length < 12) pick.push(by[d][i]);
    pick.sort((a, b) => (a.w[0] + a.w[1]).localeCompare(b.w[0] + b.w[1])); const v = e => ev.venues?.[e.v]?.[0];
    if (pick.length) S.push(['Things to Do', pick.map(({ e, w }) => [e.t, `${say(w[0], { weekday: 'long', month: 'short', day: 'numeric' }).replace('.', '')}${w[1] && w[1] !== '00:00' ? ', ' + hm(w[1]) : ''}${v(e) && v(e) !== e.t ? ', ' + v(e) : ''}${e.free ? '. Free' : ''}`, `${site}/#event-${e.id}`]), ['See every event', site + '/events/']]);
  }
  const boil = td?.water?.boil || [], rd = (td?.roads?.list || []).slice(0, 8), q = td?.qc, N = [];
  for (const b of boil) N.push([b.k === 'drink' ? 'Do not drink the tap water' : 'Boil your tap water', (b.w || 'Part of the County') + ', until the County lifts the notice']);
  if (q?.flood && q.flood.until >= t) N.push([{ warning: 'Flood warning', watch: 'Flood watch', outlook: 'Flood outlook', safety: 'Creeks are high and fast', shore: 'High lake water' }[q.flood.k] || 'Water notice', 'In effect until ' + day(q.flood.until)]);
  if (q?.low?.l) N.push(['Low water, level ' + q.low.l, `Use ${q.low.l * 10}% less water if you have a well`]);
  for (const r of rd) N.push([r.Street_Name, `${r.Closure_Type}, ${r.Start_Date === r.End_Date ? r.Start_Date : r.Start_Date + ' to ' + r.End_Date}`]);
  if (N.length) S.push(['Roads and Water', N, ['See today’s notices', site + '/']]);
  if (po) {
    const U = (po.up || []).filter(x => x[0] >= t && x[0] <= plus(t, 13)).map(x => [x[1], day(x[0]) + ((x[2] || '').match(/^\d[^.]* (?:am|pm) at [^.]+/)?.[0].replace(/^/, ', ') || '')]), D = po.latest && po.latest.date >= plus(t, -9) ? po.latest.items.slice(0, 6).map(x => [x[1], x[0]]) : [];
    if (D.length) S.push([`What Council Decided on ${say(po.latest.date, { month: 'long', day: 'numeric' })}`, D, ['Read the decisions', site + '/politics/']]);
    if (U.length) S.push(['Council Dates', U, ['See council', site + '/politics/']]);
  }
  return S;
}
const top = '<div style="background:#0d5470;color:#fff;padding:18px 20px;border-radius:8px 8px 0 0"><div style="font-weight:600">Your County</div>';
export function render(S, t, stop, site) {
  const w = `The week of ${say(t, { month: 'long', day: 'numeric' })}`, html = `<div style="font:16px/1.5 system-ui,-apple-system,sans-serif;color:#12242c;max-width:600px;margin:0 auto">${top}<h1 style="font-size:26px;line-height:1.2;margin:4px 0 0">${w}</h1></div><div style="padding:4px 20px 20px;border:1px solid #d5dde0;border-top:0;border-radius:0 0 8px 8px">` +
    S.map(([h, L, [a, u]]) => `<h2 style="font-size:20px;margin:22px 0 6px">${esc(h)}</h2>${L.map(([x, y, z]) => `<p style="margin:0;padding:9px 0;border-top:1px solid #e3e8ea">${z ? `<a href="${esc(z)}" style="color:#0d5470;font-weight:600">${esc(x)}</a>` : `<b>${esc(x)}</b>`}<br><span style="color:#54656d">${esc(y)}</span></p>`).join('')}<p style="margin:10px 0 0"><a href="${esc(u)}" style="color:#0d5470;font-weight:600">${esc(a)}</a></p>`).join('') +
    `</div><p style="font-size:14px;color:#54656d;padding:0 20px">You signed up for this at <a href="${esc(site)}" style="color:#0d5470">${esc(site.replace('https://', ''))}</a>. Plans change, so check before you go. A local resident runs Your County, not the municipality.<br><a href="${esc(site)}/contact/" style="color:#0d5470">Contact us</a> or <a href="${esc(stop)}" style="color:#0d5470">stop these emails</a></p></div>`;
  const text = [`Your County: ${w}`, ...S.map(([h, L, [a, u]]) => `${h.toUpperCase()}\n${L.map(([x, y]) => `- ${x} (${y})`).join('\n')}\n${a}: ${u}`), `Stop these emails: ${stop}`, 'A local resident runs Your County, not the municipality.'].join('\n\n');
  return { html, text, subject: `Your County this week: ${say(t, { month: 'long', day: 'numeric' })}` };
}
const read = async u => { try { const r = await fetch(u, { headers: { 'user-agent': 'your-county' }, signal: AbortSignal.timeout(10000) }); return r.ok ? await r.json() : null; } catch { return null; } };

export async function leHandle(me, req, u) {
  const { sql, env } = me, p = u.pathname, base = req.headers.get('x-base') || '', now = Math.floor(Date.now() / 1000);
  if (p === '/let/new') {
    if (!leOpen(env)) return J({ error: 'The weekly email is not open yet.' }, 503);
    let b; try { b = JSON.parse(await req.text()); } catch { } if (!b || typeof b !== 'object' || b.website2) return J({ error: 'That did not work. Please try again.' }, 400);
    const email = String(b.email ?? '').trim().toLowerCase(); if (email.length > 120 || !/^[^\s@<>",;:()]+@[^\s@<>",;:()]+\.[a-z]{2,}$/.test(email)) return J({ error: 'Check your email address.' }, 400);
    const was = [...sql.exec('SELECT * FROM letter WHERE email=?', email)][0]; if (was?.state === 'on') return J({ ok: 1 });        // the same answer either way, so nobody can check who is on the list
    if (was && now - was.t0 < 600) return J({ ok: 1 });
    if (count(sql) >= max(env)) return J({ error: 'The list is full for now. Please try again in a few weeks.' }, 409);
    const ip = (await sha(env.REVIEW_KEY + (req.headers.get('x-from') || ''))).slice(0, 16), n = [...sql.exec('SELECT SUM(ip=?) a,COUNT(*) c FROM letter WHERE t0>?', ip, now - 86400)][0];
    if (n.a >= 3 || n.c >= 20) return J({ error: 'Too many people signed up today. Please try again tomorrow.' }, 429);
    const id = (await sha(env.REVIEW_KEY + '|' + email)).slice(0, 24);
    try { await mail(env, email, 'Confirm your weekly email from Your County', ['You asked for the weekly email from Your County: events, council decisions and road closures, every Thursday.', ['Confirm', `${base}/letter/confirm?id=${id}&k=${await key(env, id, 'yes')}`], 'If you did not ask for this, ignore this email and we will delete your address in two days.']); }
    catch { return J({ error: 'We could not send the email. Check the address, or try again later.' }, 502); }
    sql.exec("INSERT OR REPLACE INTO letter VALUES(?,?,'new',?,?,'')", email, id, now, ip); return J({ ok: 1 });
  }
  const id = u.searchParams.get('id') || '', k = u.searchParams.get('k') || '', r = [...sql.exec('SELECT * FROM letter WHERE id=?', id)][0];
  if (p === '/let/confirm') {
    if (!r || !same(k, await key(env, id, 'yes'))) return pageOf(env, 'That link did not work', '<p>It may be more than two days old. Please sign up again.</p>');
    if (r.state === 'new') { if (count(sql) >= max(env)) return pageOf(env, 'The list is full', '<p>Sorry, the last place just went. Please try again in a few weeks.</p>'); sql.exec("UPDATE letter SET state='on' WHERE id=?", id); }
    return pageOf(env, 'You are signed up', '<p>The next email comes on Thursday. Every email has a link to stop.</p>');
  }
  if (p === '/let/stop') {
    if (!r) return pageOf(env, 'You are off the list', '<p>We do not have your email address.</p>');
    if (!same(k, await key(env, id, 'stop'))) return pageOf(env, 'That link did not work', '<p>Please use the link at the bottom of the newest email.</p>');
    if (req.method !== 'POST') return pageOf(env, 'Stop the weekly email?', '<form method="post"><button style="font:inherit;font-weight:600;background:#b8381f;color:#fff;border:0;border-radius:8px;padding:12px 18px;cursor:pointer">Stop the emails</button></form>');
    sql.exec('DELETE FROM letter WHERE id=?', id); return pageOf(env, 'You are off the list', '<p>We deleted your email address. You can sign up again at any time.</p>');
  }
  if (p === '/let/send') {                                        // every day. It does something only on Thursday, or on Friday if Thursday failed
    const t = env.LETTER_TODAY || today(), wd = dow(t); if (!leOpen(env) || ![4, 5].includes(wd)) return J({ sent: 0 });
    const thu = plus(t, 4 - wd), R = [...sql.exec("SELECT email,id FROM letter WHERE state='on' AND sent<? ORDER BY t0 LIMIT 100", thu)]; if (!R.length) return J({ sent: 0 });
    const site = env.SITE_URL.replace(/\/$/, ''), at = env.LETTER_DATA || site, [ev, po, td] = await Promise.all([read(at + '/events.json'), read(at + '/politics.json'), read(env.LETTER_DATA ? at + '/today.json' : `https://raw.githubusercontent.com/${env.REPO}/today/today.json`)]);
    const S = compose({ ev, po, td }, site, t); if (!S.some(x => x[0] === 'Things to Do')) return J({ sent: 0, why: 'no events' }, 503);       // never send an empty letter
    const M = []; for (const x of R) { const stop = `${env.WORKER_URL.replace(/\/$/, '')}/letter/stop?id=${x.id}&k=${await key(env, x.id, 'stop')}`, m = render(S, t, stop, site); M.push({ from: env.MAIL_FROM, to: [x.email], ...m, headers: { 'List-Unsubscribe': `<${stop}>`, 'List-Unsubscribe-Post': 'List-Unsubscribe=One-Click' } }); }
    const f = await fetch((env.MAIL_URL || 'https://api.resend.com/emails') + '/batch', { method: 'POST', headers: { authorization: 'Bearer ' + env.RESEND_KEY, 'content-type': 'application/json', 'idempotency-key': 'letter-' + thu + '-' + R.length }, body: JSON.stringify(M), signal: AbortSignal.timeout(25000) });
    if (!f.ok) return J({ sent: 0, why: 'mail ' + f.status }, 502);
    for (const x of R) sql.exec('UPDATE letter SET sent=? WHERE id=?', t, x.id); return J({ sent: R.length });
  }
  return J({}, 404);
}
