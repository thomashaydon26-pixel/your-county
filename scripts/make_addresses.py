"""Builds public/addr.json, public/map.json and public/labels.json for the address box. Run by hand when a source changes.

  addresses     Statistics Canada, National Address Register, December 2026 (Statistics Canada Open Licence)
  wards         County of Prince Edward Open Data, Current Voting Ward Boundaries (Open Government Licence)
  garbage day   the County's Curbside Collection Map (July 2025, the one its garbage page links to), read by colour
  roads, water  Ontario Road Network and Ontario Hydro Network (Open Government Licence - Ontario)
Usage: make_addresses.py RAW_FOLDER MAP.png FIT.json
"""
import collections as C, csv, json, math, re, sys
from pathlib import Path
import cv2, numpy as np
from pyproj import Transformer
from shapely.geometry import Polygon, MultiPolygon, LineString, box, shape
from shapely.ops import unary_union
from shapely.strtree import STRtree
ROOT = Path(__file__).resolve().parent.parent; RAW = Path(sys.argv[1]); PUB = ROOT / 'public'
T = Transformer.from_crs(4326, 26918, always_xy=True); FIT = json.loads(Path(sys.argv[3]).read_text())
xy = lambda lon, lat: T.transform(lon, lat)
px = lambda X, Y: ((X - FIT['x0']) / FIT['S'] + FIT['ox'], (FIT['y1'] - Y) / FIT['S'] + FIT['oy'])

# ---- garbage zones from the map's colours: 0 Tuesday (blue), 1 Wednesday (pink), 2 Thursday (purple), 3 Friday (yellow)
im = cv2.imread(sys.argv[2]); H, W = im.shape[:2]; h, s, v = cv2.split(cv2.cvtColor(im, cv2.COLOR_BGR2HSV))
Z = np.full((H, W), 255, np.uint8); ok = (s > 22) & (s < 75) & (v > 215)
for z, (a, b) in enumerate(((86, 104), (160, 181), (116, 138), (15, 35))): Z[ok & (h >= a) & (h < b)] = z
for x0, y0, x1, y1 in ((0, 0, 935, 880), (3905, 0, W, 848), (0, 2548, 1228, H), (3943, 2882, W, H)): Z[y0:y1, x0:x1] = 255
full = np.zeros_like(Z)
D = np.stack([cv2.distanceTransform((cv2.morphologyEx((Z == z).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) == 0).astype(np.uint8), cv2.DIST_L2, 5) for z in range(4)]) * FIT['S']   # metres to each zone
def zone(X, Y, margin):
    x, y = (int(round(q)) for q in px(X, Y))
    if not (0 <= x < W and 0 <= y < H): return -1, 9e9
    d = D[:, y, x]; o = np.argsort(d); a, b = o[0], o[1]
    return (int(a) if d[a] < 400 and d[b] - d[a] > margin else -1), float(d[b])

# ---- wards
WD = [(int(f['properties']['DISTRICTID']), shape(f['geometry']).buffer(0)) for f in json.loads((RAW / 'wards.json').read_text())['features']]
from shapely.geometry import Point
def ward(lon, lat):
    p = Point(lon, lat); return min(WD, key=lambda w: w[1].distance(p))[0]

# ---- addresses
TY = dict(RD='Rd', ST='St', DR='Dr', PKY='Pkwy', LANE='Ln', AVE='Ave', CRES='Cres', CRT='Crt', HWY='Hwy', CRSSRD='Crossroad', WAY='Way', BLVD='Blvd', TRAIL='Trail', PL='Pl', CIR='Cir')
R = list(csv.DictReader(open(RAW / 'nar' / 'pec.csv')))
def name(d):
    n, t, w = d['OFFICIAL_STREET_NAME'].strip(), TY.get(d['OFFICIAL_STREET_TYPE'], ''), d['OFFICIAL_STREET_DIR']
    if t == 'Hwy': return 'Highway ' + n
    m = re.fullmatch(r'County (\d+)', n)
    if m: return 'County Road ' + m[1]
    return ' '.join(x for x in ({'N': 'North', 'S': 'South', 'E': 'East', 'W': 'West'}.get(w, '') if n in ('Big Island',) else '', n, t, w if n not in ('Big Island',) else '') if x)
S = C.defaultdict(dict); far = 0
for d in R:
    if not d['CIVIC_NO'].isdigit(): continue
    b = (float(d['BG_LONGITUDE']), float(d['BG_LATITUDE'])) if d['BG_LATITUDE'] else None; f = (float(d['BF_REPPOINT_LONGITUDE']), float(d['BF_REPPOINT_LATITUDE'])) if d['BF_REPPOINT_LATITUDE'] else None
    if b and f and math.dist(xy(*b), xy(*f)) > 4000: far += 1; b = None       # a building placed far from its own block is a mistake
    o = S[name(d)].setdefault(int(d['CIVIC_NO']), [None, None]); o[0] = o[0] or b; o[1] = o[1] or f
print('streets', len(S), 'addresses', sum(map(len, S.values())), 'buildings far from their block', far)
kind = C.Counter(); OUT = {}; combos = []; days = C.Counter(); unsure = []
for n, A in S.items():
    BF = sorted({xy(*v[1]) for v in A.values() if v[1]}); gap = lambda f: min((math.dist(xy(*f), q) for q in BF if math.dist(xy(*f), q) > 25), default=600)    # how far to the next block: how long this one can be
    K = sorted(A); B = [(k, A[k][0]) for k in K if A[k][0]]; row = []; pn = py = pxx = 0
    for k in K:
        b, f = A[k]
        if b: p, m, how = b, 50, 'building'
        else:
            lo = max((q for q in B if q[0] < k), default=None); hi = min((q for q in B if q[0] > k), default=None)
            if lo and hi and math.dist(xy(*lo[1]), xy(*hi[1])) < 1500: t = (k - lo[0]) / (hi[0] - lo[0]); p = tuple(lo[1][i] + t * (hi[1][i] - lo[1][i]) for i in (0, 1)); m, how = 100, 'between neighbours'
            elif f: p, m, how = f, max(60, min(300, gap(f) * .6)), 'block'
            else: kind['no place'] += 1; continue
        kind[how] += 1; z, d2 = zone(*xy(*p), m); w = ward(*p); days[z] += 1
        if z < 0: unsure.append((n, k))
        c = [z, 0, w, 0, 0, 0]
        if c not in combos: combos.append(c)
        y, x = round(p[1] * 1e5), round(p[0] * 1e5); row += [k - pn, y - py, x - pxx, combos.index(c)]; pn, py, pxx = k, y, x
    if row: OUT[n] = row
print('placed by', dict(kind)); print('days Tue Wed Thu Fri / unsure', [days[i] for i in (0, 1, 2, 3, -1)], C.Counter(n for n, _ in unsure).most_common(12))
PUB.joinpath('addr.json').write_text(json.dumps(dict(c=combos, a=dict(sorted(OUT.items()))), ensure_ascii=False, separators=(',', ':')))

# ---- map
roads = [(f['attributes'], LineString(l)) for f in json.loads((RAW / 'lio_orn.json').read_text()) for l in f['geometry']['paths'] if len(l) > 1]
view = box(-77.76, 43.82, -76.80, 44.19); tree = STRtree([l for _, l in roads]); near = {}
def pts(n):
    a = OUT.get(n, []); y = x = 0
    for i in range(0, len(a), 4): y += a[i + 1]; x += a[i + 2]; yield x / 1e5, y / 1e5
votes = C.defaultdict(C.Counter)
for n in OUT:
    for p in pts(n):
        i = int(tree.nearest(Point(p))); votes[i][n] += 1
named = {i: c.most_common(1)[0][0] for i, c in votes.items()}
import heapq
G = C.defaultdict(list)
for i, (a, l) in enumerate(roads): G[a['FROM_JUNCTION_ID']].append((a['TO_JUNCTION_ID'], i, a['LENGTH'])); G[a['TO_JUNCTION_ID']].append((a['FROM_JUNCTION_ID'], i, a['LENGTH']))
def join(own, limit=4000):
    """Fill the gaps along one numbered road: link its pieces by the shortest way."""
    own = set(own)
    while True:
        comp = {}; k = 0
        for i in own:
            if i in comp: continue
            st = [i]; comp[i] = k
            while st:
                j = st.pop(); a = roads[j][0]
                for J in (a['FROM_JUNCTION_ID'], a['TO_JUNCTION_ID']):
                    for _, e, _ in G[J]:
                        if e in own and e not in comp: comp[e] = k; st.append(e)
            k += 1
        if k < 2: return own
        src = {J for i in own if comp[i] == 0 for J in (roads[i][0]['FROM_JUNCTION_ID'], roads[i][0]['TO_JUNCTION_ID'])}; dst = {J for i in own if comp[i] for J in (roads[i][0]['FROM_JUNCTION_ID'], roads[i][0]['TO_JUNCTION_ID'])}
        q = [(0, J, ()) for J in src]; heapq.heapify(q); seen = set(); hit = None
        while q:
            d, J, path = heapq.heappop(q)
            if J in seen or d > limit: continue
            seen.add(J)
            if J in dst: hit = path; break
            for K_, e, L in G[J]:
                if K_ not in seen: heapq.heappush(q, (d + (0.01 * L if e in own else L), K_, path + (e,)))
        if hit is None: own = {i for i in own if comp[i]}; keep.update(i for i in comp if comp[i] == 0); continue
        own |= set(hit) or set(); 
        if not hit: return own
hw, major = set(), set()
for n in OUT:
    big = n.startswith('Highway') or n == 'Loyalist Pkwy' or n == 'County Road 49'
    if big or n.startswith('County Road'):
        own = [i for i, m in named.items() if m == n]; keep = set()
        if own: (hw if big else major).update(join(own) | keep)
major -= hw
enc = lambda c: (lambda q: [q[0][0], q[0][1]] + [v for a, b in zip(q, q[1:]) for v in (b[0] - a[0], b[1] - a[1])])([(round(x * 1e5), round(y * 1e5)) for x, y in c])
wl = unary_union([w for _, w in WD]); town = [w for n, w in WD if n in (1, 3)]
M = dict(water=[], waterd=[], parks=[], hw=[], rural=[], streets=[], major=[])
for i, (a, l) in enumerate(roads):
    if a['ROAD_ELEMENT_TYPE'] and 'FERRY' in a['ROAD_ELEMENT_TYPE'].upper(): continue
    g = l.intersection(view).simplify(0.00006)
    for q in getattr(g, 'geoms', [g]):
        if q.geom_type == 'LineString' and len(q.coords) > 1: M['hw' if i in hw else 'major' if i in major else 'streets' if named.get(i) and wl.contains(l.centroid) else 'rural'].append(enc(q.coords))
def rings(f): return [r for r in f['geometry']['rings'] if len(r) > 3]
for f in json.loads((RAW / 'lio_water.json').read_text()):
    RR = rings(f)
    if not RR: continue
    P = Polygon()
    for r in RR: P = P.symmetric_difference(Polygon(r).buffer(0))
    P = P.intersection(view); big = P.area > 2e-5; P = P.simplify(0.00025 if big else 0.0001)
    if P.area < 4e-7: continue
    for q in getattr(P, 'geoms', [P]):
        if q.geom_type == 'Polygon' and q.area > 3e-7: M['water' if big else 'waterd'].append([enc(q.exterior.coords)] + [enc(i.coords) for i in q.interiors if Polygon(i).area > 3e-7])
for f in json.loads((RAW / 'lio_provpark.json').read_text()):
    for r in rings(f):
        q = Polygon(r).buffer(0).simplify(0.0002)
        for g in getattr(q, 'geoms', [q]): M['parks'].append([enc(g.exterior.coords)])
PUB.joinpath('map.json').write_text(json.dumps(M, separators=(',', ':'))); print({k: len(v) for k, v in M.items()}, PUB.joinpath('map.json').stat().st_size // 1000, 'KB', 'water area', round(sum(Polygon(np.cumsum(np.array(p[0]).reshape(-1, 2), 0) / 1e5).area for p in M['water']), 3))
# street names on the map: at a named piece near the middle of the street's addresses, turned to follow the road
LAB = []
for n in OUT:
    own = [i for i, m in named.items() if m == n]
    for i in sorted(own, key=lambda i: -roads[i][1].length)[:max(1, len(own) // 4)]:
        l = roads[i][1]; a, b = l.interpolate(.45, normalized=True), l.interpolate(.55, normalized=True); p = l.interpolate(.5, normalized=True); r = -math.degrees(math.atan2(b.y - a.y, (b.x - a.x) * math.cos(math.radians(44)))); r = (r + 90) % 180 - 90
        if any(q[0] == re.sub(r'^Highway', 'Hwy', n) and math.hypot(q[1] - p.y, (q[2] - p.x) * .72) < .0055 for q in LAB): continue      # the same name twice in one view overlaps
        LAB.append([re.sub(r'^Highway', 'Hwy', n), round(p.y, 5), round(p.x, 5), round(r)])
PUB.joinpath('labels.json').write_text(json.dumps(LAB, ensure_ascii=False, separators=(',', ':'))); print('labels', len(LAB), 'addr', PUB.joinpath('addr.json').stat().st_size // 1000, 'KB')
