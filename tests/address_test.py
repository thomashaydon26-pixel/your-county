"""Every address is where its house number says. Started after 12702 Loyalist Parkway was shown on the wrong side of Picton (December 31, 2026). No visits are made."""
import json, math, sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent; J = json.loads((R / 'public' / 'addr.json').read_text()); bad = []
def ck(n, ok, more=''): print(('  ok    ' if ok else '  FAIL  ') + n + ('' if ok else f' -> {more}')); ok or bad.append(n)
S = {}
for n, a in J['a'].items():
    k = y = x = 0
    for i in range(0, len(a), 4): k += a[i]; y += a[i + 1]; x += a[i + 2]; S.setdefault(n, {})[k] = (y / 1e5, x / 1e5, J['c'][a[i + 3]])
d = lambda p, q: math.hypot((p[0] - q[0]) * 111200, (p[1] - q[1]) * 80000)
# street, number, ward, a point it is near (from the County's or the province's maps, or the owner), and how near in metres
for n, k, w, p, m in (('Loyalist Pkwy', 12702, 1, (44.0135, -77.1289), 60), ('Loyalist Pkwy', 12698, 1, (44.01362, -77.12875), 60), ('Bridge St', 103, 1, (44.0127, -77.1297), 120), ('Bridge St', 110, 1, (44.0132, -77.1287), 80),
                      ('Picton Main St', 316, 1, (44.0089, -77.1388), 80), ('Crowes Rd', 575, 9, (43.9456, -77.1096), 60), ('County Road 2', 1522, 2, (44.0154, -77.3637), 250), ('Owen St', 48, 2, (44.0092, -77.1266), 80),
                      ('John St', 21, 1, (44.0106, -77.1283), 80), ('John St', 36, 2, (44.0108, -77.1278), 80), ('County Road 10', 1075, 5, (43.9594, -77.1654), 200)):
    q = S[n][k]; ck(f'{k} {n} is in ward {w} and in the right place', q[2][2] == w and d(p, q) <= m, f'ward {q[2][2]}, {d(p, q):.0f} m away')
far = []      # a home may not be far from both the numbers just below and above it when those two are close together
for n, L in S.items():
    K = sorted(L)
    for a, b, c in zip(K, K[1:], K[2:]):
        if c - a <= 60 and d(L[a], L[c]) < 600 and min(d(L[a], L[b]), d(L[b], L[c])) > 900: far.append((n, b))
ck('No address is far from the numbers on both sides of it', not far, far[:8])
ck('No address was lost', sum(map(len, S.values())) >= 12474, sum(map(len, S.values())))
ck('Every address is in the County, with a ward and a garbage day', all(43.82 < q[0] < 44.2 and -77.77 < q[1] < -76.78 and 1 <= q[2][2] <= 9 and 0 <= q[2][0] <= 3 for L in S.values() for q in L.values()))
ck('Streets with no listed homes are there too', len([n for n in J['r'] if n not in J['a']]) >= 60 and all(n in J['r'] for n in ('Clara Dr', 'Port Picton Blvd', 'Evans St')), len(J['r']))
print('All addresses check out' if not bad else f'{len(bad)} FAILED'); sys.exit(bool(bad))
