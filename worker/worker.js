// Your County's only server: it takes in residents' events, sends the weekly email (/letter), and counts visits without saying who anyone is.
// The owner sees both, and approves events, on one dashboard: /stats.
import { evInit, evTidy, evHandle, evList, evAll, evOpen } from './events.js';
import { stInit, stTidy, stAdd, stList, health } from './stats.js';
import { leInit, leTidy, leHandle, leOpen } from './letter.js';
import board from './stats.html';
const J = (o, status = 200, h = {}) => new Response(JSON.stringify(o), { status, headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store', 'x-content-type-options': 'nosniff', ...h } });
const same = async (a, b) => { const h = async s => new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s))), [x, y] = [await h(a), await h(b)]; let d = 0; for (let i = 0; i < 32; i++) d |= x[i] ^ y[i]; return !d; };

export class Events {
  constructor(state, env) { this.sql = state.storage.sql; this.env = env; this.day = ''; this.miss = new Map(); this.hits = 0; evInit(this.sql); stInit(this.sql); leInit(this.sql); }
  async fetch(req) {
    const u = new URL(req.url), day = new Date().toISOString().slice(0, 10);
    if (day !== this.day) { this.day = day; this.miss.clear(); this.hits = 0; evTidy(this.sql); stTidy(this.sql); leTidy(this.sql); }
    if (u.pathname === '/tidy') return J({ ok: 1 });
    if (u.pathname === '/hit') return ++this.hits > 60000 ? J({ ok: 0 }, 429) : stAdd(this.sql, await req.text()) ? J({ ok: 1 }) : J({ ok: 0 }, 400);     // the limit keeps it inside the free plan
    if (u.pathname.startsWith('/let/')) return leHandle(this, req, u);
    if (u.pathname.startsWith('/ev/') && u.pathname !== '/ev/act') return evHandle(this, req, u);
    // the owner's part, after the password check. Ten wrong tries from one place pause that place until the next day.
    const key = (this.env.REVIEW_KEY || '').trim(), got = (req.headers.get('authorization') || '').replace(/^Bearer /, '').trim(), ip = req.headers.get('x-from') || '';
    if (key.length < 10) return J({ setup: key ? 'short' : 'none' }, 503);
    if ((this.miss.get(ip) || 0) >= 10) return J({ wait: 1 }, 429);
    if (!got || !await same(got, key)) { if (got && this.miss.size < 5000) this.miss.set(ip, (this.miss.get(ip) || 0) + 1); return J({ wrong: 1 }, 401); }
    this.miss.delete(ip);
    if (u.pathname === '/ev/act') return evHandle(this, req, u);
    if (u.pathname === '/stats') return J({ ...stList(this.sql, u.searchParams.get('days')), ev: { ...evList(this.sql), open: evOpen(this.env) } });
    if (u.pathname === '/export') return J({ at: new Date().toISOString(), events: evAll(this.sql) });
    return J({}, 404);
  }
}
export default {
  async fetch(req, env) {
    const u = new URL(req.url), p = u.pathname, o = req.headers.get('origin') || '', box = env.EVENTS.get(env.EVENTS.idFromName('all'));
    const h = { 'x-base': u.origin, 'x-from': req.headers.get('cf-connecting-ip') || '', authorization: req.headers.get('authorization') || '' }, any = { 'access-control-allow-origin': '*' };
    const to = (path, init = {}) => box.fetch('https://x' + path + u.search, { ...init, headers: h });
    if (p === '/event/open' && req.method === 'GET') { const r = await to('/ev/open'); return J({ ...await r.json(), letter: leOpen(env) }, 200, any); }
    if (p === '/events/added.json' && req.method === 'GET') { const r = await to('/ev/added'); return J(await r.json(), 200, { ...any, 'cache-control': 'public, max-age=60' }); }
    const ours = () => { try { const s = new URL(env.SITE_URL).hostname.replace(/^www\./, ''), q = new URL(o); return q.protocol === 'https:' && q.hostname.replace(/^www\./, '') === s; } catch { return false; } };
    if (p === '/hit') {
      if (req.method !== 'POST' || !ours()) return new Response('Not allowed', { status: 403 });
      const b = await req.text(); if (b.length > 8000) return new Response('Too long', { status: 413 });
      const r = await box.fetch('https://x/hit', { method: 'POST', body: b });                      // no internet address or password is passed on
      return new Response(null, { status: r.ok ? 204 : r.status, headers: { 'access-control-allow-origin': o, vary: 'origin' } });
    }
    if (p === '/event' || p === '/letter') {
      if (!ours()) return new Response('Not allowed', { status: 403 });
      const cors = { 'access-control-allow-origin': o, vary: 'origin' };
      if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: { ...cors, 'access-control-allow-headers': 'content-type', 'access-control-max-age': '86400' } });
      if (req.method !== 'POST') return new Response('Not allowed', { status: 405 });
      const b = await req.text(); if (b.length > 6000) return J({ error: 'That is too long.' }, 413, cors);
      const r = await to(p === '/letter' ? '/let/new' : '/ev/new', { method: 'POST', body: b }); return J(await r.json(), r.status, cors);
    }
    if (p === '/letter/confirm' && req.method === 'GET') return to('/let/confirm');
    if (p === '/letter/stop' && ['GET', 'POST'].includes(req.method)) return to('/let/stop', { method: req.method });
    if (p === '/event/confirm' && req.method === 'GET') return to('/ev/confirm');
    if (p === '/event/remove' && ['GET', 'POST'].includes(req.method)) return to('/ev/remove', { method: req.method });
    if (p === '/stats/export' && req.method === 'GET') return to('/export');
    if (p === '/stats/event') {                                   // approve, refuse or remove a resident's event
      if (req.method !== 'POST' || o && o !== u.origin) return new Response('Not allowed', { status: 405 });
      const b = await req.text(); if (b.length > 4000) return J({}, 413); return to('/ev/act', { method: 'POST', body: b });
    }
    if (p === '/stats/data' && req.method === 'GET') { const r = await to('/stats'); return r.ok ? J({ ...await r.json(), site: env.SITE_URL, health: await health(env.REPO) }) : r; }
    if (p === '/review') return Response.redirect(u.origin + '/stats', 302);      // the old address
    if (p === '/stats' && req.method === 'GET') return new Response(board, { headers: { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store', 'x-robots-tag': 'noindex', 'x-frame-options': 'DENY', 'referrer-policy': 'no-referrer', 'x-content-type-options': 'nosniff', 'content-security-policy': "default-src 'none';style-src 'unsafe-inline';script-src 'unsafe-inline';connect-src 'self';img-src data:;frame-ancestors 'none';base-uri 'none';form-action 'none'" } });
    return new Response('Your County', { status: 404 });
  },
  async scheduled(ev, env) { const box = env.EVENTS.get(env.EVENTS.idFromName('all')); await box.fetch('https://x/tidy'); await box.fetch('https://x/let/send', { headers: { 'x-base': env.WORKER_URL || '' } }); },      // once a day: old contact details go, and on Thursday the weekly email
};
