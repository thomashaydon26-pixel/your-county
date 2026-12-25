// Your County visit counter. It keeps one short row per visit and nothing that says who the visitor is:
// no name, address, IP address, cookie or lasting ID. The owner reads it at /stats with the same password as /review.
export const PAGES = ['My Street', 'Transit', 'Events', 'Politics', 'Safety', 'Community Support', 'Contact', 'Beaches', 'Farm Stands', 'New to the County'];
const clean = (s, n) => String(s ?? '').replace(/[\u0000-\u001f<>]/g, ' ').replace(/\s+/g, ' ').trim().slice(0, n);
const int = (x, hi) => Math.max(0, Math.min(hi, Math.floor(+x) || 0));

// Turns what the site sent into a row, or null if it does not look right.
export function row(b, now = Date.now()) {
  if (!b || typeof b !== 'object' || !/^[a-z0-9]{10,24}$/.test(b.i || '')) return null;
  const t = +b.t; if (!(t > now - 864e5 && t < now + 3e5)) return null;
  const p = {}, a = {};
  for (const k of PAGES) { const v = int(b.p?.[k], 36000); if (k in (b.p || {})) p[k] = v; }
  for (const [k, v] of Object.entries(b.a || {}).slice(0, 60)) { const c = clean(k, 110); if (c) a[c] = int(v, 500); }
  if (!Object.keys(p).length) return null;
  return [Math.floor(t / 36e5), b.i, Math.floor(t / 1000), Math.floor(now / 1000), int(b.n, 2), clean(b.s, 40) || 'Unknown', clean(b.g, 24), ['Phone', 'Tablet', 'Computer'].includes(b.d) ? b.d : 'Computer', int(b.v, 36000), JSON.stringify(p), JSON.stringify(a)];
}
export const stInit = sql => sql.exec('CREATE TABLE IF NOT EXISTS v(h INTEGER,i TEXT,t0 INTEGER,t1 INTEGER,n INTEGER,s TEXT,g TEXT,d TEXT,sec INTEGER,p TEXT,a TEXT,PRIMARY KEY(h,i)) WITHOUT ROWID');
export const stTidy = (sql, now = Date.now()) => sql.exec('DELETE FROM v WHERE h<?', Math.floor(now / 36e5) - 400 * 24);     // 400 days
export function stAdd(sql, text, now = Date.now()) {
  let r; try { r = row(JSON.parse(text), now); } catch { } if (!r) return false;
  sql.exec('INSERT INTO v VALUES(?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(h,i) DO UPDATE SET t1=excluded.t1,sec=MAX(sec,excluded.sec),p=excluded.p,a=excluded.a WHERE excluded.sec>=sec', ...r); return true;
}
export function stList(sql, want, now = Date.now()) {
  const days = Math.max(1, Math.min(400, +want || 7)), rows = [...sql.exec('SELECT t0,t1,n,s,g,d,sec,p,a FROM v WHERE h>=? ORDER BY h DESC LIMIT 40000', Math.floor(now / 36e5) - days * 24).raw()];
  return { now: Math.floor(now / 1000), rows, full: rows.length === 40000 };
}
// How fresh each source is, from the files the daily jobs leave behind.
export async function health(repo) {
  if (!/^[\w.-]+\/[\w.-]+$/.test(repo || '')) return [];
  const raw = `https://raw.githubusercontent.com/${repo}/`, one = async u => { try { const r = await fetch(u, { cf: { cacheTtl: 60, cacheEverything: true }, signal: AbortSignal.timeout(6000) }); return r.ok ? await r.json() : null; } catch { return null; } };
  const [s, t] = await Promise.all([one(raw + 'data/status.json'), one(raw + 'today/today.json')]), out = [['Weather, roads and news', t?.at || '', 4, '']];
  for (const j of Object.values(s?.jobs || {})) if (j.limit) out.push([j.name, j.good || '', j.limit, j.error || j.note || '']);
  if (!s) out.push(['Daily update', '', 30, 'It did not answer']);
  return out;
}
