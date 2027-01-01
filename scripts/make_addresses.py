"""Builds public/addr.json, public/map.json and public/labels.json for the address box. Run by hand when a source changes.

  addresses     Statistics Canada, National Address Register, December 2026 (Statistics Canada Open Licence)
  wards         County of Prince Edward Open Data, Current Voting Ward Boundaries (Open Government Licence)
  house numbers Ontario Road Network, Segment with Address: which numbers are on each side of each stretch of road (Open Government Licence - Ontario)
  licensed rentals  the County's public Active STAs list: its own location for about 800 addresses
  property lines County of Prince Edward Open Data, Parcel Boundaries (Open Government Licence)
  garbage day   the County's Curbside Collection Map (July 2025, the one its garbage page links to), read by colour
  roads, water  Ontario Road Network and Ontario Hydro Network (Open Government Licence - Ontario)
Usage: make_addresses.py RAW_FOLDER MAP.png FIT.json [MAP_300DPI.png INSETS.json]   (the map's close-ups of Bloomfield and Picton)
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

# the map's own close-ups, about six times sharper
CLOSE = []
if len(sys.argv) > 5:
    big = cv2.imread(sys.argv[4])
    for n, o in json.loads(Path(sys.argv[5]).read_text()).items():
        x0, y0, x1, y1 = o['box']; g = big[y0:y1, x0:x1]; hh, ss, vv = cv2.split(cv2.cvtColor(g, cv2.COLOR_BGR2HSV)); good = (ss > 14) & (ss < 85) & (vv > 200)
        CLOSE.append((n, o, np.stack([cv2.distanceTransform((cv2.morphologyEx((good & (hh >= a) & (hh < b)).astype(np.uint8), cv2.MORPH_OPEN, np.ones((9, 9), np.uint8)) == 0).astype(np.uint8), cv2.DIST_L2, 5).astype(np.float64) for a, b in ((86, 104), (160, 181), (116, 138), (15, 35))]) * o['S']))
def close(X, Y, margin):
    for n, o, d in CLOSE:
        x, y = int(round((X - o['X0']) / o['S'])), int(round((o['Y0'] - Y) / o['S']))
        if 20 <= x < d.shape[2] - 20 and 20 <= y < d.shape[1] - 20:
            e = d[:, y, x]; o_ = np.argsort(e)
            if e[o_[0]] < 60 and e[o_[1]] - e[o_[0]] > margin: return int(o_[0])
    return -1
def nearest(X, Y):
    x, y = (int(round(q)) for q in px(X, Y)); return int(np.argmin(D[:, min(max(y, 0), H - 1), min(max(x, 0), W - 1)]))

# ---- wards
WD = [(int(f['properties']['DISTRICTID']), shape(f['geometry']).buffer(0)) for f in json.loads((RAW / 'wards.json').read_text())['features']]
from shapely.geometry import Point
def ward(lon, lat):
    p = Point(lon, lat); w = min(WD, key=lambda w: w[1].distance(p))[0]
    if min(g.distance(p) for n, g in WD if n != w) > .0008: return w
    q = Point(xy(lon, lat)); c = [LOTS[i] for i in LOT.query(q.buffer(40)) if LOTS[i].distance(q) <= 40 and 250 < LOTS[i].area < 40000]      # close to a ward line: the ward that most of the property is in
    if not c: return w
    lot = min(c, key=lambda g: g.distance(q)); return max(WU, key=lambda g: g[1].intersection(lot).area)[0]

# ---- the second opinion: where the province says each house number is
LOTS = [g for g in (shape(f['geometry']).buffer(0) for f in json.loads((RAW / 'parcels.json').read_text()) if f['geometry']) if not g.is_empty]; LOT = STRtree(LOTS)
from shapely.ops import transform
WU = [(n, transform(T.transform, g).buffer(0)) for n, g in WD]
LONG = dict(RD='ROAD', ST='STREET', DR='DRIVE', PKWY='PARKWAY', LN='LANE', AVE='AVENUE', CRES='CRESCENT', CRT='COURT', BLVD='BOULEVARD', PL='PLACE', CIR='CIRCLE', FIRST='1ST', SECOND='2ND', THIRD='3RD')
OTHER = {'CEMETARYLANE': 'CEMETERYLANE', 'BETHESEDAROAD': 'BETHESDAROAD', 'HIGHWAY49': 'COUNTYROAD49', 'HENNESSEYSTREET': 'HENNESSYSTREET', 'HERMONROAD': 'HERMONLANE', 'JACKSONLANE': 'JACKSONSLANE',
         'ORTONACRESCENT': 'ORTONACIRCLE', 'ROGERSTREET': 'ROGERSSTREET', 'STIRLINGCRESCENT': 'STIRLINGCOURT', 'WEXFORDDRIVE': 'WEXFORDCOURT'}      # the two registers spell these differently
def key(n): w = re.sub(r"[.’'-]", '', n.upper()).split(); k = ''.join(LONG.get(x, x) if i or x in ('FIRST', 'SECOND', 'THIRD') else x for i, x in enumerate(w)); return OTHER.get(k, k)
ROAD = C.defaultdict(list)
for o in json.loads((RAW / 'orn_numbers.json').read_text()):
    for n in {key(n) for n in o['n']}: ROAD[n].append((o, LineString(o['g'])))
def province(n, k):
    """Every place the province's road network has number k of street n: (x, y, road, metres from its start)."""
    out = []
    for o, l in ROAD.get(key(n), []):
        for (a, b, how), side in ((o['l'], 1), (o['r'], -1)):
            if not (a and b and min(a, b) <= k <= max(a, b)) or (how != 'Mixed' and k % 2 != a % 2): continue
            d = min(max((k - a) / (b - a) * l.length if a != b else l.length / 2, 1), l.length - 1) if l.length > 2 else l.length / 2
            p, q = l.interpolate(max(d - 1, 0)), l.interpolate(d + 1); m = math.dist(p.coords[0], q.coords[0]) or 1; c = l.interpolate(d)
            out.append((c.x - side * (q.y - p.y) / m * 20, c.y + side * (q.x - p.x) / m * 20, l, d))
    return out

# ---- addresses
TY = dict(RD='Rd', ST='St', DR='Dr', PKY='Pkwy', LANE='Ln', AVE='Ave', CRES='Cres', CRT='Crt', HWY='Hwy', CRSSRD='Crossroad', WAY='Way', BLVD='Blvd', TRAIL='Trail', PL='Pl', CIR='Cir')
R = list(csv.DictReader(open(RAW / 'nar' / 'pec.csv')))
def name(d):
    n, t, w = d['OFFICIAL_STREET_NAME'].strip(), TY.get(d['OFFICIAL_STREET_TYPE'], ''), d['OFFICIAL_STREET_DIR']
    if t == 'Hwy': return 'Highway ' + n
    m = re.fullmatch(r'(?:County|Prince Edward)(?: Rd)? (\d+)', n)      # the register writes one road several ways
    if m: return ('Highway ' if m[1] == '49' else 'County Road ') + m[1]
    n = {'Betheseda': 'Bethesda', 'Cemetary': 'Cemetery'}.get(n, n)
    return ' '.join(x for x in ({'N': 'North', 'S': 'South', 'E': 'East', 'W': 'West'}.get(w, '') if n in ('Big Island',) else '', n, t, w if n not in ('Big Island',) else '') if x)
SAME = {'Hermon Rd': 'Hermon Ln', 'McFarland Crt': 'McFarland Dr', 'Wexford Dr': 'Wexford Crt', 'Barkers Ln': (318541 + 1258 * 2.11, 4873617 - 700 * 2.11)}    # listed with no location: the road they are on, or the spot on the County's map
BACK = Transformer.from_crs(26918, 4326, always_xy=True)
S = C.defaultdict(dict); far = 0
for d in R:
    if not d['CIVIC_NO'].isdigit(): continue
    b = (float(d['BG_LONGITUDE']), float(d['BG_LATITUDE'])) if d['BG_LATITUDE'] else None; f = (float(d['BF_REPPOINT_LONGITUDE']), float(d['BF_REPPOINT_LATITUDE'])) if d['BF_REPPOINT_LATITUDE'] else None
    if b and f and math.dist(xy(*b), xy(*f)) > 4000: far += 1; b = None       # a building placed far from its own block is a mistake
    o = S[name(d)].setdefault(int(d['CIVIC_NO']), [None, None]); o[0] = o[0] or b; o[1] = o[1] or f
print('streets', len(S), 'addresses', sum(map(len, S.values())), 'buildings far from their block', far)
# Every address gets a pickup day. In order: the close-up map, the main map when it is clear, the houses on the same side of the
# same road, and last the nearest colour. The last two are marked 1, and the page says
# the address is close to a line. A place taken from the house next door is marked 2.
import difflib
SHORT = {v: k.title() for k, v in LONG.items() if v[0].isalpha()}
def title(n): w = n.split(); return ' '.join([SHORT.get(x, x.title()) if i and i == len(w) - 1 else x.title() for i, x in enumerate(w)])
OURS = {key(n): n for n in S}; NEW = {}        # streets the province has with house numbers and the register does not have at all
for o in json.loads((RAW / 'orn_numbers.json').read_text()):
    if o['n'] and (o['l'][0] or o['r'][0]) and not any(key(n) in OURS for n in o['n']): n = o['n'][0]; NEW[key(n)] = {'12 TREES COURT': 'Twelve Trees Crt', "JACKSONS FALLS ROAD": "Jackson's Falls Rd", 'MCAULEY LANE': 'McAuley Ln', 'MCFARLAND PARK LANE': 'McFarland Park Ln', 'MACDONALD LANE': 'MacDonald Ln'}.get(n, title(n))
ROAD[key('Twelve Trees Crt')] = ROAD[key('12 TREES COURT')]; NEW = {key(v): v for v in NEW.values()}; HAS = {**OURS, **NEW}
HAS.pop('KELLARSCROSSROAD', None); NEW.pop('KELLARSCROSSROAD', None); ROAD[key('Kellers Crossroad')] += ROAD['KELLARSCROSSROAD']
spots = C.defaultdict(list)
for n, A in S.items():
    for v in A.values(): v[0] and spots[n].append(xy(*v[0]))
COUNTY = {}; added = []; unsure = []
for a, y, x in json.loads((RAW / 'rental_places.json').read_text()):
    m = re.match(r'(\d+)(?:\s*[/&-]\s*(\d+))?\s*(?:1/2)?\s*[A-Za-z]?\s+(.+)', (a or '').strip())
    if not m: unsure.append(a); continue
    r = re.sub(r'^(?:county|cty) (?:rd|road)\b\.?', 'County Road', m[3].strip(), flags=re.I); r = re.sub(r'^hwy\b\.?', 'Highway', r, flags=re.I); r = re.sub(r'\bPwky$', 'Pkwy', r); r = re.sub(r'\bCr$', 'Cres', r); r = re.sub(r'\bX-?Rd$', 'Crossroad', r); r = re.sub(r'^(County Road \d+).*', r'\1', r); r = re.sub(r'^(Highway \d+) S$', r'\1', r)
    q = key(r)
    if q not in HAS:       # the County's list has a few typing slips: the closest street name, if the spot is on that street
        for c in difflib.get_close_matches(q, HAS, 4, .72):
            L = [l for _, l in ROAD.get(c, [])]
            if L and min(l.distance(Point(xy(x, y))) for l in L) < 250: q = c; break
        else: unsure.append(a); continue
    for k in {int(m[1]), int(m[2] or m[1])}:
        if k not in S.get(HAS[q], {}):
            if (q in ROAD) and min((l.distance(Point(xy(x, y))) for _, l in ROAD[q]), default=0) > 900: unsure.append(a); continue
            S[HAS[q]][k] = [(x, y), None]; added.append(f'{k} {HAS[q]}')
        COUNTY[q, k] = (x, y)
print('added from the County’s list', len(added), added); print('could not place', unsure); print('streets only the province has', len(NEW))
def county(n, k, near):
    """The County's own point, unless it is nowhere near that number's stretch of road."""
    c = COUNTY.get((key(n), k)); return c if c and (not near or min(math.dist(xy(*c), q[:2]) for q in near) < 800) else None
def off(P, l, d):
    """How badly a building fits number's spot on its road: over 1 is on the wrong stretch. Far back from the road is fine, far along it is not."""
    at = l.project(P); along = abs(at - d); gone = P.distance(l)
    if at < 1 or at > l.length - 1:       # past the end of this stretch: measure how far past
        e, i = (0, min(5, l.length)) if at < 1 else (l.length, max(l.length - 5, 0)); E, I = l.interpolate(e), l.interpolate(i); m = E.distance(I) or 1
        past = abs((P.x - E.x) * (E.x - I.x) + (P.y - E.y) * (E.y - I.y)) / m; along += past; gone = math.sqrt(max(gone ** 2 - past ** 2, 0))
    return max(gone / 400, along / min(max(.35 * l.length, 60), 250))
FIXED = json.loads((ROOT / 'data' / 'address_fixes.json').read_text())
kind = C.Counter(); OUT = {}; AWAY = []; combos = []; days = C.Counter(); by = C.Counter(); line = []; REC = {}; LOST = []
for n, A in S.items():
    BF = sorted({xy(*v[1]) for v in A.values() if v[1]}); gap = lambda f: min((math.dist(xy(*f), q) for q in BF if math.dist(xy(*f), q) > 25), default=600)    # how far to the next block: how long this one can be
    K = sorted(A); same = C.defaultdict(list); PR = {k: province(n, k) for k in K}
    for k in K: A[k][0] and same[A[k][0]].append(k)
    for k in K:
        b = A[k][0]; P_ = b and Point(xy(*b))       # a building counts only if it is on the stretch of road that has its number
        if b and PR[k] and min(map(lambda c: off(P_, *c[2:]), PR[k])) > 1: AWAY.append((n, k)); A[k][0] = None
    B = [(k, A[k][0]) for k in K if A[k][0]]
    for k in K:
        b, f = A[k]; fix = FIXED.get(n, {}).get(str(k))
        if fix: p, m, how = (fix[1], fix[0]), 40, 'checked by hand'
        elif county(n, k, PR[k]): p, m, how = county(n, k, PR[k]), 40, 'County'
        elif b: p, m, how = b, 40, 'building'
        else:
            lo = max((q for q in B if q[0] < k), default=None); hi = min((q for q in B if q[0] > k), default=None)
            if PR[k] and not (lo and hi and lo[0] % 2 == k % 2 == hi[0] % 2 and math.dist(xy(*lo[1]), xy(*hi[1])) < 150):      # neighbours help only from the same side: some ward and pickup lines run down the middle of a road
                at = [xy(*q[1]) for q in (lo, hi) if q] or ([xy(*f)] if f else []); x, y = min(PR[k], key=lambda c: min((math.dist(c[:2], q) for q in at), default=0))[:2]; p, m, how = BACK.transform(x, y), 60, 'province'
            elif lo and hi and math.dist(xy(*lo[1]), xy(*hi[1])) < 1500: t = (k - lo[0]) / (hi[0] - lo[0]); p = tuple(lo[1][i] + t * (hi[1][i] - lo[1][i]) for i in (0, 1)); m, how = 100, 'between neighbours'
            elif f: p, m, how = f, max(60, min(300, gap(f) * .6)), 'block'
            else: LOST.append((n, k)); continue
        kind[how] += 1; P = xy(*p); z = close(*P, 12 if how in ('building', 'checked by hand', 'County') else 60); src = 'close-up'
        if z < 0: z, _ = zone(*P, m); src = 'main map'
        REC.setdefault(n, []).append([k, p, P, z, src])
for n, k in LOST:          # no location in the register: next to the closest number on the same road
    s = SAME.get(n, n)
    if isinstance(s, tuple): P = s; p = BACK.transform(*P)
    elif REC.get(s): r = min((r for r in REC[s] if r[4] != 'next door'), key=lambda r: abs(r[0] - k)); p, P = r[1], r[2]
    else: kind['no place'] += 1; print('no place', n, k); continue
    kind['next door'] += 1; z = close(*P, 12)
    if z < 0: z, _ = zone(*P, 40)
    REC.setdefault(n, []).append([k, p, P, z, 'next door'])
for rs in REC.values(): rs.sort(key=lambda r: r[0])
for n, rs in REC.items():
    sure = [r for r in rs if r[3] >= 0]
    for r in rs:
        if r[3] < 0:
            side = sorted((q for q in sure if q[0] % 2 == r[0] % 2 and math.dist(q[2], r[2]) < 1500), key=lambda q: abs(q[0] - r[0]))
            below, above = [q for q in side if q[0] < r[0]][:2], [q for q in side if q[0] > r[0]][:2]; v = {q[3] for q in below + above}
            if below and above and len(v) == 1: r[3], r[4] = v.pop(), 'same side'
            else: r[3], r[4] = nearest(*r[2]), 'nearest'
for rs in REC.values(): assert all(r[3] >= 0 for r in rs)
ALL = [r for rs in REC.values() for r in rs]; near_day = [STRtree([Point(r[2]) for r in ALL if r[3] != z]) for z in range(4)]
def beside(P, z): t = near_day[z]; q = Point(P); return t.geometries[t.nearest(q)].distance(q) <= 100      # a home this close has another pickup day
for n, rs in REC.items():
    row = []; pn = py = pxx = 0
    for k, p, P, z, src in rs:
        c = [z, 1 if src in ('same side', 'nearest') or beside(P, z) else 2 if src == 'next door' else 0, ward(*p), 0, 0, 0]; days[z] += 1; by[src] += 1
        if c[1] == 1: line.append((n, k, src))
        if c not in combos: combos.append(c)
        y, x = round(p[1] * 1e5), round(p[0] * 1e5); row += [k - pn, y - py, x - pxx, combos.index(c)]; pn, py, pxx = k, y, x
    OUT[n] = row
print('buildings on the wrong stretch of road', len(AWAY)); print('placed by', dict(kind)); print('days Tue Wed Thu Fri', [days[i] for i in range(4)], 'read from', dict(by)); print('close to a line', len(line), C.Counter((n, s) for n, _, s in line).most_common(20))
assert all(0 <= c[0] <= 3 and 1 <= c[2] <= 9 for c in combos)
# ---- house numbers nobody lists: the page works them out from the numbers around them. Where that would be far off, or give the
# wrong ward or pickup day, and on streets with no listed homes, the province's number ranges fill in. These are points on the road, not homes, so they are kept apart.
import bisect
def work(n, k, L):       # the same sum as guess() on the page
    T_ = [q for q in L if q[0] % 2 == k % 2]; T_ = T_ if any(abs(q[0] - k) <= 300 for q in T_) else L
    if not T_: return None
    i = bisect.bisect_left(T_, (k,)); lo, hi = T_[i - 1] if i else None, T_[i] if i < len(T_) else None; b = hi if not lo else lo if not hi else lo if k - lo[0] <= hi[0] - k else hi
    if abs(b[0] - k) > 500: return None
    f = (k - lo[0]) / (hi[0] - lo[0]) if lo and hi and math.dist(lo[1], hi[1]) < 1500 else -1
    return (b[1] if f < 0 else tuple(lo[1][i] + f * (hi[1][i] - lo[1][i]) for i in (0, 1)), b[2], b[3])
REF = {}; tried = 0
for q, n in sorted(HAS.items()):
    L = sorted((r[0], tuple(r[2]), r[3], ward(*r[1])) for r in REC.get(n, [])); R_ = []; todo = set()
    for o, l in ROAD.get(q, []):
        for a, b, how in (o['l'], o['r']):
            if a and b: step = max(1, round((abs(b - a) or 1) / max(l.length / 60, 1))); step = min(step, 200); step += step % 2 if how != 'Mixed' else 0; todo |= set(range(min(a, b), max(a, b) + 1, max(step, 1 if how == 'Mixed' else 2))) | {max(a, b)}
    listed = {r[0] for r in L}
    for turn in range(8):       # a new point shifts the sums around it, so go round again until nothing changes
        before = len(R_); known = {r[0] for r in L}
        for k in sorted(todo - known):
            at = province(n, k)
            if not at: continue
            tried += 1; g = work(n, k, L); near_ = min(L, key=lambda r: abs(r[0] - k))[1] if L else at[0][:2]; x, y = min(at, key=lambda c: math.dist(c[:2], near_))[:2]; p = BACK.transform(x, y); z = close(x, y, 60)
            if z < 0: z, _ = zone(x, y, 60)
            soft = z < 0
            if soft: z = nearest(x, y)[0] if isinstance(nearest(x, y), tuple) else nearest(x, y)
            w = ward(*p)
            if g and math.dist(g[0], (x, y)) <= 150 and g[2] == w and (soft or g[1] == z): continue
            bisect.insort(L, (k, (x, y), z, w)); R_.append((k, p, (x, y), z, w, soft))
        if len(R_) == before: break
    if R_:
        row = []; pn = py = pxx = 0
        for k, p, P, z, w, soft in sorted(R_):
            c = [z, 1 if soft or beside(P, z) else 0, w, 0, 0, 0]
            if c not in combos: combos.append(c)
            y, x = round(p[1] * 1e5), round(p[0] * 1e5); row += [k - pn, y - py, x - pxx, combos.index(c)]; pn, py, pxx = k, y, x
        REF[n] = row
print('numbers tried', tried, 'reference points', sum(len(v) // 4 for v in REF.values()), 'on', len(REF), 'streets')
PUB.joinpath('addr.json').write_text(json.dumps(dict(c=combos, a=dict(sorted(OUT.items())), r=REF), ensure_ascii=False, separators=(',', ':')))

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
