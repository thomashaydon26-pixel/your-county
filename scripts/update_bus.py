"""Turns County Transit's public timetable (GTFS, published by Quinte Transit, which runs the buses) into bus.json for the Buses page.

The bus makes one long loop: Belleville, Bloomfield, Picton, Base31, back through Picton, Belleville. The feed cuts it at Metro in
Picton. The County's own schedule cuts it at Base31: every stop up to there is "S", every stop after is "N, toward Belleville".
This follows the County's schedule, so a stop never shows the wrong direction. Only weekday Route 1 runs outside summer.
If anything looks wrong it stops, and the site keeps the last good file.
Usage: update_bus.py [TIMETABLE_FOLDER]     (no folder: download it)
"""
import collections as C, csv, datetime as D, io, json, sys, urllib.request, zipfile
from pathlib import Path
OUT = Path(__file__).resolve().parent.parent / 'public' / 'bus.json'; FEED = 'https://myride.quintetransit.ca/gtfs/google_transit.zip'
if sys.argv[1:]: read = lambda n: (Path(sys.argv[1]) / n).read_text(encoding='utf-8-sig')
else:
    Z = zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(urllib.request.Request(FEED, headers={'User-Agent': 'YourCounty/1.0 (community site; yourcommunitydashboard@gmail.com)'}), timeout=60).read())); read = lambda n: Z.read(n).decode('utf-8-sig')
R = lambda n: list(csv.DictReader(io.StringIO(read(n + '.txt')))); sec = lambda x: sum(int(a) * b for a, b in zip(x.split(':'), (3600, 60, 1)))
# days with no service, from the County's transit page
OFF = ['2026-12-25', '2026-12-26', '2027-01-01', '2027-02-15', '2027-03-26', '2027-05-24', '2027-07-01', '2027-08-02', '2027-09-06', '2027-10-11']
CUT = {'12-24': 17 * 60 + 55, '12-31': 17 * 60 + 55}      # "Service ends in Belleville at 5:55 pm": the last loop does not run
# the County's schedule: these are untimed (be there by the time of the timed stop before) or by request (phone ahead). The rest are timed
ASK = ('Rossmore Plaza', 'Huff Estates', 'The Waring House'); LOOSE = ('Prinzen Ford', 'Loyalist Parkway', 'Mary Street', 'Macaulay Museum, toward Base31', 'Macaulay Village', 'Picton Harbour', 'King Street')
kind = lambda n: 2 if n in ASK else 1 if n.startswith(LOOSE) else 0
NAME = {'Belleville Transit Terminal': 'Belleville Transit Terminal', 'Rossmore Plaza': 'Rossmore Plaza', 'Huff Estates': 'Huff Estates', 'Bloomfield S': 'Bloomfield, toward Picton', 'BloomField N': 'Bloomfield, toward Belleville', 'Prinzen Ford S': 'Prinzen Ford, toward Picton', 'Prinzen Ford N': 'Prinzen Ford, toward Belleville', 'Waring House': 'The Waring House',
        'Loyalist at GW Blvd S': 'Loyalist Parkway at George Wright Boulevard, toward Picton', 'Loyalist at GW Blvd N': 'Loyalist Parkway at George Wright Boulevard, toward Belleville', '86 Main St (KFC)': '86 Picton Main Street, across from Metro', 'Mary St. at Elizabeth': 'Mary Street at Elizabeth Street', 'Macauley Museum S': 'Macaulay Museum, toward Base31', 'Base 31 Commissary': 'Base31', 'Macaulay Village': 'Macaulay Village',
        'Macaulay Museum N': 'Macaulay Museum, toward Belleville', 'Picton Harbour': 'Picton Harbour', 'Crystal Palace': 'Crystal Palace', 'Paul St & Barker': 'Paul Street near Barker Street', 'King St. at Ross St.': 'King Street near Ross Street', 'King St. at Bowery St.': 'King Street near Bowery Street', 'Metro Picton': 'Metro in Picton'}
def nice(s):
    s = s.strip(); k = next((k for k in sorted(NAME, key=len, reverse=True) if s.startswith(k)), None)
    if not k: print('CHECK BY HAND: a stop with no plain name:', s)
    return NAME.get(k, s)
def thin(P, e=8):           # drop points that sit within 8 m of a straight line
    if len(P) < 3: return P
    a, b = P[0], P[-1]; X = lambda p: ((p[0] - a[0]) * 110574, (p[1] - a[1]) * 80000); bx, by = X(b); n = (bx * bx + by * by) or 1; m = k = 0
    for i, p in enumerate(P[1:-1], 1):
        x, y = X(p); t = max(0, min(1, (x * bx + y * by) / n)); d = ((x - t * bx) ** 2 + (y - t * by) ** 2) ** .5
        if d > m: m, k = d, i
    return [a, b] if m < e else thin(P[:k + 1], e)[:-1] + thin(P[k:], e)
S = {s['stop_id']: s for s in R('stops')}; T = {t['trip_id']: t for t in R('trips') if t['route_id'] == 'CT-1'}; L = C.defaultdict(list); H = C.defaultdict(list)
for x in R('stop_times'):
    if x['trip_id'] in T: L[x['trip_id']].append(x)
for h in R('shapes'): H[h['shape_id']].append((int(h['shape_pt_sequence']), float(h['shape_pt_lat']), float(h['shape_pt_lon']), float(h['shape_dist_traveled'])))
for v in L.values(): v.sort(key=lambda x: int(x['stop_sequence']))
cal = {c['service_id']: c for c in R('calendar')}; ex = C.defaultdict(dict)
for c in R('calendar_dates'): ex[c['date']][c['service_id']] = c['exception_type']
def running(d):
    k = d.strftime('%Y%m%d'); s = {i for i, c in cal.items() if c['start_date'] <= k <= c['end_date'] and c[d.strftime('%A').lower()] == '1'}
    return (s - {i for i, e in ex[k].items() if e == '2'}) | {i for i, e in ex[k].items() if e == '1'}
stops, si, shapes, pats, pid = [], {}, [], [], {}
def stop(i):
    if i not in si: si[i] = len(stops); stops.append([round(float(S[i]['stop_lat']) * 1e5), round(float(S[i]['stop_lon']) * 1e5), nice(S[i]['stop_name'])]); stops[-1].append(kind(stops[-1][2]))
    return si[i]
def pat(r, to, rows, line):
    """rows: (stop, second, distance along the line); line: (lat, lon, distance)."""
    t0, d0 = rows[0][1], rows[0][2]; key = (to, tuple((stop(s), (t - t0) // 60, round(d - d0)) for s, t, d in rows))
    if key not in pid:
        g = [[round(a * 1e5), round(b * 1e5), round(c - d0)] for a, b, c in thin([p for p in line if d0 - 1 <= p[2] <= rows[-1][2] + 1])]
        pid[key] = len(pats); shapes.append(g); by, last = [], 0
        for i, m, _ in key[1]:
            if stops[i][3] == 0: last = m
            by.append(last if stops[i][3] == 1 else m)      # the time to be there
        pats.append([r, '1', to, len(shapes) - 1, [v for z in key[1] for v in z], by])
    return pid[key], t0 // 60
def day(d):
    on = running(d); out, back = [sorted((L[t] for t, x in T.items() if x['service_id'] in on and x['direction_id'] == k), key=lambda v: sec(v[0]['departure_time'])) for k in ('1', '0')]
    if not out: return None
    K = []; pairs = [(a, next((b for b in back if 0 <= sec(b[0]['departure_time']) - sec(a[-1]['arrival_time']) < 600), None)) for a in out]
    assert all(b for a, b in pairs), 'a trip to Picton has no trip back'
    for b in back:          # some days list a trip back with no trip out: show only what is listed
        if any(b is y for x, y in pairs): continue
        print('trip back with no trip out:', d, b[0]['departure_time']); o = float(b[0]['shape_dist_traveled'])
        K.append(pat(1, 'Belleville', [(x['stop_id'], sec(x['departure_time']), float(x['shape_dist_traveled']) - o) for x in b], [(p[1], p[2], p[3] - o) for p in sorted(H[T[b[0]['trip_id']]['shape_id']])]))
    for a, b in pairs:
        ta, tb = T[a[0]['trip_id']], T[b[0]['trip_id']]; assert a[-1]['stop_id'] == b[0]['stop_id']
        A = [(x['stop_id'], sec(x['departure_time']), float(x['shape_dist_traveled'])) for x in a]; off = A[-1][2]; B = [(x['stop_id'], sec(x['departure_time']), float(x['shape_dist_traveled']) - float(b[0]['shape_dist_traveled']) + off) for x in b]
        la = [p[1:] for p in sorted(H[ta['shape_id']])]; lb = [(p[1], p[2], p[3] + off) for p in sorted(H[tb['shape_id']])]; line = [p for p in la if p[2] <= off] + lb; m = next(i for i, x in enumerate(A) if 'Base 31' in S[x[0]]['stop_name'])
        K += [pat(0, 'Picton and Base31', A[:m + 1], line), pat(1, 'Belleville', A[m:-1] + B, line)]
    return tuple(sorted(K))
fi = R('feed_info')[0]; iso = lambda x: f'{x[:4]}-{x[4:6]}-{x[6:8]}'; d = D.date.today() - D.timedelta(days=1); end = min(D.date.fromisoformat(iso(fi['feed_end_date'])), d + D.timedelta(days=200)); kinds, days = {}, {}
while d <= end:
    k = day(d) if d.isoformat() not in OFF else None
    if k: days[d.isoformat()] = kinds.setdefault(k, len(kinds))
    d += D.timedelta(days=1)
assert days and 15 <= len(stops) <= 40 and all(7 <= len(k) <= 20 for k in kinds), 'the timetable looks incomplete'
for p in pats:
    q = p[4]; assert q[1::3] == sorted(q[1::3]) and q[2::3] == sorted(q[2::3]), 'stops are out of order'
OUT.write_text(json.dumps(dict(made=D.date.today().isoformat(), end=max(days), routes=[['1', '#C8102E', 'To Picton and Base31'], ['1', '#0F6E56', 'To Belleville']], stops=stops, shapes=shapes, pats=pats, ids={}, kinds=[[v for t in k for v in t] for k in kinds], day=days, cut={x: CUT[x[5:]] for x in days if x[5:] in CUT}, off=[x for x in OFF if x <= max(days)]), ensure_ascii=False, separators=(',', ':')))
print(len(stops), 'stops,', len(pats), 'patterns,', [len(k) for k in kinds], 'half trips a day, to', max(days), OUT.stat().st_size // 1000, 'KB')
