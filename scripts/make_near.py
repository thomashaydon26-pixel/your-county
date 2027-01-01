"""Builds near.json (bus stops, parks, waste sites), days.json and sum.json's holiday hours. Checked by hand December 24, 2026."""
import csv, json, sys
from pathlib import Path
PUB = Path(__file__).resolve().parent.parent / 'public'; GT = Path(sys.argv[1])
A = json.loads((PUB / 'addr.json').read_text())
def at(s, num):
    a = A['a'][s]; n = y = x = 0; L = []
    for i in range(0, len(a), 4): n += a[i]; y += a[i + 1]; x += a[i + 2]; L.append((abs(n - num), n, y, x))
    d, n, y, x = min(L)
    if d > 30:       # not in the list: work it out from the house numbers around it
        far = sorted(L, key=lambda q: q[0]); b = next((q for q in far if abs(q[1] - n) > 40), None)
        if b and d < 160: t = (num - n) / (b[1] - n); print('  ', s, num, 'estimated from', n, 'and', b[1]); return [round(y + t * (b[2] - y)), round(x + t * (b[3] - x))]
        print('  LEFT OUT, too far from a known number:', s, num); return None
    return [y, x]
r = lambda f: list(csv.DictReader(open(GT / f, encoding='utf-8-sig')))
T = {t['trip_id']: t['route_id'] for t in r('trips.txt')}; use = {x['stop_id'] for x in r('stop_times.txt') if T[x['trip_id']] == 'CT-1'}
NICE = {'Rossmore Plaza - On Request,': 'Rossmore Plaza', 'Huff Estates - On Request ': 'Huff Estates', 'Waring House - On request': 'The Waring House', 'Loyalist at GW Blvd S': 'Loyalist Parkway at George Wright Boulevard', 'Loyalist at GW Blvd N': 'Loyalist Parkway at George Wright Boulevard', '86 Main St (KFC)': 'Picton Main Street, across from Metro', 'Metro Picton': 'Metro in Picton', 'Mary St. at Elizabeth': 'Mary Street at Elizabeth Street', 'Macauley Museum S': 'Macaulay Museum', 'Macaulay Museum N': 'Macaulay Museum', 'Base 31 Commissary': 'Base31', 'Paul St & Barker': 'Paul Street at Barker Street', 'King St. at Ross St.': 'King Street at Ross Street', 'King St. at Bowery St.': 'King Street at Bowery Street', 'Bloomfield S': 'Bloomfield', 'BloomField N': 'Bloomfield', 'Prinzen Ford S': 'Prinzen Ford, Bloomfield'}
stops = [[round(float(s['stop_lat']) * 1e5), round(float(s['stop_lon']) * 1e5), NICE.get(s['stop_name'], NICE.get(s['stop_name'] + ' ', s['stop_name'])), 'On Request' in s['stop_name'] or 'On request' in s['stop_name'], ['1'], 0] for s in r('stops.txt') if s['stop_id'] in use and 'Belleville' not in s['stop_name']]
PARK = [('Argyle Crescent Park', 'Argyle Cres', 10), ('Benson Park', 'King St', 56), ('Exhibition Grounds and Youth Park', 'Picton Main St', 375), ('Johnson Street Soccer Fields', 'Johnson St', 38), ('London Avenue Park', 'London Ave', 26), ('Millennium Lookout', 'County Road 22', 244), ('Rotary Park', 'Ontario St', 3), ('Mill Pond Park', 'Brick St', 17), ('Wellington Park', 'Wellington Main St', 251), ('Wellington Baseball Park', 'Niles St', 170), ('Westfall Memorial Park', 'County Road 64', 2525), ('Roblin Lake Park', 'Coleman St', 38), ('Rossmore Community Park', 'County Road 28', 744), ('Athol Park', 'County Road 10', 1685), ('Milford Fairgrounds', 'County Road 17', 2719), ('Mariners Museum Park', 'County Road 13', 2065), ('Wilkinson Memorial Park', 'County Road 8', 2699), ('Jack Taylor Park', 'Station Rd', 79), ('Consecon Park', 'Porter St', 25), ('Centennial Park', 'County Road 15', 1417), ('Demorestville Park', 'County Road 5', 2771), ('Wellington Rotary Beach', 'Beach St', 1)]
# name, street, number, open Wednesdays too, takes leaves and yard waste
WASTE = [('Sophiasburgh', 'County Road 14', 35, 1, 1), ('Hillier', 'Bakker Rd', 450, 0, 1), ('South Marysburgh', 'Old Milford Rd', 1132, 0, 1), ('Wellington', 'Consecon St', 275, 1, 1), ('Picton', 'Church St', 37, 1, 0), ('Hallowell', 'Shannon Rd', 1080, 0, 1), ('Ameliasburgh', None, 0, 0, 1)]
def find(s, n):
    if s in A['a']: return at(s, n)
    print('  STREET NOT FOUND', s, [k for k in A['a'] if s.split()[0].lower() in k.lower()][:6]); return None
parks = [[*p, n] for n, s, k in PARK if (p := find(s, k))]; waste = []
for n, s, k, w, y in WASTE:
    p = at(s, k) if s in A['a'] else None
    if n == 'Ameliasburgh': s, k = 'Valley Rd', json.loads(Path(sys.argv[2]).read_text())['ameliasburgh']; p = at(s, k) if s in A['a'] else None
    if p: waste.append([*p, n, f'{k} {s}', w, y])
    else: print('  WASTE SITE NOT FOUND', n, s)
PINS = json.loads((PUB.parent / 'data' / 'pins.json').read_text())       # placed from the province's house number ranges, December 31, 2026
for q in parks + waste: q[:2] = PINS.get(q[2], q[:2])
(PUB / 'near.json').write_text(json.dumps(dict(season=dict(shift=[['2026-12-21', '2026-12-25'], ['2026-12-28', '2027-01-01']], tree={}), stops=stops, parks=parks, waste=waste, work=json.loads((PUB / 'near.json').read_text()).get('work', [])), ensure_ascii=False, separators=(',', ':')))
B = json.loads(Path(sys.argv[3]).read_text())      # the public school board is the same one
SRC = 'https://www.thecounty.ca/county_news_notices/county-of-prince-edward-holiday-hours-2026-27/'
g = lambda d: [f'Garbage and recycling pickup for {d} homes']
(PUB / 'days.json').write_text(json.dumps(dict(svc={'2026-12-23': g('Thursday'), '2026-12-24': g('Friday') + ['County offices open 8:30 am to noon'], '2026-12-25': ['County offices closed', 'No County Transit'], '2026-12-26': ['Waste sites open', 'No County Transit'], '2026-12-28': g('Tuesday') + ['County offices closed'], '2026-12-29': g('Wednesday'), '2026-12-30': g('Thursday'), '2026-12-31': g('Friday') + ['County Transit ends early'], '2027-01-01': ['County offices closed', 'No County Transit'], '2027-01-02': ['Waste sites open']}, src=SRC, school=B['school'], gto=B['gto']), ensure_ascii=False))
(PUB / 'sum.json').write_text(json.dumps(dict(inv={}, hol=[['County offices', 'Open 8:30 am to noon on December 24. Closed December 25, 28 and January 1. Open 8:30 am to 5 pm on December 29 to 31.'], ['Garbage and recycling', 'Pickup is one day early through December 31.'], ['Waste sites', 'Open their usual hours, including December 26 and January 2. Wellington, Sophiasburgh and Picton are also open December 30.'], ['Picton arena', 'Open 7 am to noon on December 24 and 12:30 to 3 pm on January 1. Closed December 25.'], ['Wellington arena', 'Open 7 am to noon on December 24, and 9:30 am to noon on December 26 and January 1. Closed December 25.'], ['County Transit', 'No buses December 25, 26 or January 1. On December 31, service ends in Belleville at 5:55 pm.'], ['Road, water or sewer emergency', 'Call 613-967-8777. For roads, you can also call 613-476-6505.']]), ensure_ascii=False))
C = json.loads((PUB / 'crime.json').read_text()); ci = 'https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3510018801'
# ask.json (Big Questions) is edited by hand in public/ask.json. Road and building projects come from make_work.py.
print(len(stops), 'stops', len(parks), 'parks', len(waste), 'waste sites')
