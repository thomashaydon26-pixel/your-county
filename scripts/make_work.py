"""Puts the County's own building and road projects into near.json, so My Street can show the ones near an address.
Facts are from https://www.thecounty.ca/government/construction-projects/ (checked by hand; change CHECKED and the list below, then run).
The stretch of road is traced along Ontario's road network between two house numbers.   python3 scripts/make_work.py ROADS.json
"""
import heapq, json, math, sys
from pathlib import Path
CHECKED = '2026-12-24'; PUB = Path(__file__).resolve().parent.parent / 'public'; A = json.loads((PUB / 'addr.json').read_text())['a']
def at(street, num):
    a = A[street]; n = y = x = 0; best = None
    for i in range(0, len(a), 4):
        n += a[i]; y += a[i + 1]; x += a[i + 2]
        if best is None or abs(n - num) < best[0]: best = (abs(n - num), y / 1e5, x / 1e5)
    assert best[0] <= 40, (street, num, best); return best[1:]
dist = lambda a, b: math.hypot((a[0] - b[0]) * 111200, (a[1] - b[1]) * 111200 * math.cos(math.radians(44)))
G, P = {}, {}
for r in json.loads(Path(sys.argv[1]).read_text()):
    a, b = r['attributes']['FROM_JUNCTION_ID'], r['attributes']['TO_JUNCTION_ID']; line = [(p[1], p[0]) for p in r['geometry']['paths'][0]]; P[a], P[b] = line[0], line[-1]
    G.setdefault(a, []).append((b, r['attributes']['LENGTH'], line)); G.setdefault(b, []).append((a, r['attributes']['LENGTH'], line[::-1]))
def trace(p, q):
    near = lambda z: min(P, key=lambda j: dist(P[j], z)); s, e = near(p), near(q); D, back, H = {s: 0}, {}, [(0, s)]
    while H:
        d, u = heapq.heappop(H)
        if u == e: break
        if d > D[u]: continue
        for v, w, line in G[u]:
            if d + w < D.get(v, 1e12): D[v] = d + w; back[v] = (u, line); heapq.heappush(H, (d + w, v))
    out = []; u = e
    while u != s: u, line = back[u]; out = line[:-1] + out if out else list(line)
    return out, D[e]
flat = lambda L: [round(c * 1e5) for p in L for c in p]
# title, last year of work, plain words, place: (from, to) along the road network, or one point
LIST = [
 ('County Road 49 rebuild', 2028, 'Under way, from the north end of Picton to Northport Road. The last layer of pavement is planned for spring 2027. The contract allows until November 2028.', (at('Highway 49', 684), at('County Road 15', 3117)), 17.3),
 ('Barker Street rebuild, Picton', 2027, 'Planned for spring to fall 2027, from Downes Avenue to Johnson Street. New road, sidewalks and pipes.', (at('Barker St', 1), at('Barker St', 46)), None),
 ('Bowery Street rebuild, Picton', 2027, 'Planned for 2027, from Barker Street to King Street. New road, sidewalks and pipes.', (at('Bowery St', 1), at('Bowery St', 62)), None),
 ('New long-term care home, Picton', 2027, 'Under construction. It will have 160 beds, up from 84, and is due to open in 2027.', (at('Highway 49', 603),), None),
 ('Pickleball courts, Delhi Park, Picton', 2027, 'Six courts are planned for 2027, if the players’ group raises enough money.', ((44.00546, -77.14027),), None),
 ('Fire radio tower, Ameliasburgh', 2027, 'Planned for 13 Coleman Street, between fall 2026 and spring 2027.', (at('Coleman St', 13),), None)]
W = []
for t, y, x, place, km in LIST:
    if len(place) == 1: seg, d = [place[0], place[0]], 0
    else: seg, d = trace(*place)
    if km: assert abs(d / 1000 - km) < 1.5, (t, d, km)
    if d: print(f'{t}: {d / 1000:.2f} km, {len(seg)} points')
    W.append(['Road' if d else 'Build', y, t, [flat(seg)], x])
N = json.loads((PUB / 'near.json').read_text()); N['work'] = W; N['checked'] = CHECKED
(PUB / 'near.json').write_text(json.dumps(N, ensure_ascii=False, separators=(',', ':'))); print(len(W), 'projects')
