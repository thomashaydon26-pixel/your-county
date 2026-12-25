"""Builds today.json for the "Today in the County" section. Each part is separate: if a source fails it is left out and the page says to check the source.

  weather, wx  Environment and Climate Change Canada, public API (Prince Edward; warnings for both areas that cover the County)
  roads        road notices the County posts on its own website, while their dates still hold
  water        boil-water notices, repairs and flushing from the same County notices
  burn         what the fire department's burn permit page says about fires right now
  ferry, hwy   Ontario 511: is the Glenora ferry running, and how the provincial highways in the County are. Needs a free key in
               ONTARIO_511_KEY, which is kept as a GitHub secret and never in a file. Sailing times come from ontario.ca
  qc           Quinte Conservation: flood, high water and dry-well notices for the County, while they are in effect
  bus          Tri-Board's public notices page (school days)
  news         local newsroom feeds. Stories about crime, courts and deaths are left out
Usage: python3 scripts/update_today.py public/today.json
"""
import datetime as D, html, json, os, re, sys, urllib.request, xml.etree.ElementTree as X
from email.utils import parsedate_to_datetime
from pathlib import Path
from zoneinfo import ZoneInfo
UA = {'User-Agent': 'YourCounty/1.0 (community site; yourcommunitydashboard@gmail.com)'}; NOW = D.datetime.now(D.timezone.utc); TODAY = NOW.astimezone(ZoneInfo('America/Toronto')).date()
Z = lambda t: t.astimezone(D.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
def get(u, data=None):
    h = dict(UA); h.update({'Content-Type': 'application/json; charset=utf-8'} if data else {})
    return urllib.request.urlopen(urllib.request.Request(u, json.dumps(data).encode() if data else None, h), timeout=30).read().decode('utf8', 'replace')
txt = lambda s: re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', html.unescape(s or '')))).strip()

def weather():
    p = json.loads(get('https://api.weather.gc.ca/collections/citypageweather-realtime/items/on-27?f=json'))['properties']
    assert p['name']['en'] == 'Prince Edward'; return p
def alerts():
    d = json.loads(get('https://api.weather.gc.ca/collections/weather-alerts/items?f=json&bbox=-77.6,43.88,-77.0,44.1&limit=50'))
    return dict(at=Z(NOW), list=[f['properties'] for f in d['features'] if re.search('Picton|Consecon', f['properties'].get('feature_name_en') or '')])

MON = {m: i + 1 for i, m in enumerate('january february march april may june july august september october november december'.split())}; MR = '|'.join(m.title() for m in MON)
def dates(t, year):
    """Every date in the words, with both ends of ranges such as "December 29-31" or "November 30 to December 11"."""
    o = []
    for m in re.finditer(rf'\b({MR}) (\d{{1,2}})(?:(?: ?[-–] ?| and | to )(?:({MR}) )?(\d{{1,2}})(?! ?(?:am|pm|:)))?(?:, (20\d\d))?', t):
        for a, b in ((m[1], m[2]), (m[3] or m[1], m[4])):
            if b:
                try: d = D.date(int(m[5] or year), MON[a.lower()], int(b))
                except ValueError: continue
                o.append(d)
    return o
ROAD = re.compile(r"\b((?:County Road|Highway) \d+|Loyalist Parkway|(?:[A-Z][\w'’]+ ){1,3}(?:Street|Road|Avenue|Drive|Crescent|Lane|Boulevard|Parkway|Bridge))\b")
NOTICES = 'https://www.thecounty.ca/wp-json/wp/v2/county_news_notices?_fields=date,link,title,content&per_page='
_latest = []
def latest():
    if not _latest:
        J = json.loads(get(NOTICES + '40')); assert isinstance(J, list) and len(J) >= 10, 'the County sent almost no notices'      # an empty answer is never read as "nothing is wrong"
        _latest.extend(J)
    return _latest

# The places with their own drinking water system. The first match wins, so the longer name comes first.
SYSTEMS = ((r'Wellington on the Lake', 'Wellington on the Lake'), (r'Consecon|Carrying Place', 'Consecon and Carrying Place'), (r'Rossmore|Fenwood', 'Rossmore and Fenwood Gardens'), (r'Peats? Point', 'Peats Point'), (r'Ameliasburgh', 'Ameliasburgh'), (r'Picton|Bloomfield', 'Picton and Bloomfield'), (r'Wellington', 'Wellington'))
UNSAFE = re.compile(r"boil.?water|do not (?:drink|use|consume)|drinking water (?:advisory|warning)|water (?:quality )?advisory", re.I); OVER = re.compile(r'\b(?:lifted|rescinded|cancelled|ended|over|removed)\b', re.I)
def boil(J, today):
    """Notices that tap water is not safe. One stays up until the County says it is lifted, for that place or for everyone."""
    on = {}
    for x in sorted(J, key=lambda x: x['date']):
        t, c, day = txt(x['title']['rendered']), txt(x['content']['rendered']), D.date.fromisoformat(x['date'][:10])
        if not UNSAFE.search(t) or re.search(r'beach|swim|flood|recreation', t, re.I) or not 0 <= (today - day).days <= 180: continue
        name = lambda s: next((n for r, n in SYSTEMS if re.search(r, s)), ''); w = name(t) or name(c[:400])
        if OVER.search(t) and not re.search(r'partial|remains|some (?:users|areas)', t, re.I):
            if w: on.pop(w, None); on.pop('', None)
            else: on.clear()
        else: on[w] = dict(w=w, k='drink' if re.search(r'do not', t, re.I) else 'boil', d=on.get(w, {}).get('d') or day.isoformat(), u=x['link'])
    return list(on.values())
def works(J, today):
    """Repairs and flushing happening now or in the next week."""
    L = []
    for x in J:
        t, c, day = txt(x['title']['rendered']), txt(x['content']['rendered']), D.date.fromisoformat(x['date'][:10])
        if UNSAFE.search(t) or not re.search(r'water ?main|water service|water (?:shut|outage|interruption|disruption|pressure)|hydrant|bulk water', t, re.I) or re.search(r'^update on|treatment plant|geotechnical|sewer flushing|rates?\b|seasonal|completed?\b', t, re.I): continue
        flush = bool(re.search('flush', t, re.I)); ds = dates(t, day.year)
        if not ds or (len(set(ds)) < 2 and re.search(r'\bbegins?\b|continues?\b', t, re.I)): ds = ds + [d for d in dates(c, day.year) if 0 <= (d - day).days <= 60]
        a, b = (min(ds), max(ds)) if ds else (day, day); more = flush and a == b       # flushing with no end given goes on for days
        if more: b = a + D.timedelta(days=6)
        if b < today or a > today + D.timedelta(days=7): continue
        m = re.search(rf'\b(?:on|in) (?!{MR})(.+?)(?: \(([^)]+)\))?(?= (?:to begin|begins?|continues?|{MR})\b|$)', re.sub(r'\bto begin in\b', 'in', t)); g = re.search(r'\(([^)]+)\)', t)
        town = next((n for z in (t, c) for n in ('Consecon and Carrying Place', 'Picton', 'Bloomfield', 'Wellington', 'Rossmore', 'Consecon', 'Carrying Place', 'Ameliasburgh') if n.lower() in z.lower()), '')
        w = (town if flush else m[1] if m else '') or (g[1] if g else ''); tn = (m and m[2] or g and g[1] or '') if not flush else ''
        if tn and tn not in w: w += ', ' + tn
        fx = [n for r_, n in ((r'loss of (?:water|pressure)|no water pressure|without water|interruption to service|shut ?off', 'Water may be off for a while.'), (r'pressure', 'Pressure may drop.'), (r'colou?red water|discolou?r', 'Water may look coloured.'), (r'not (?:expected to )?(?:impact|affect) water quality', 'The County does not expect it to affect water quality.')) if re.search(r_, c, re.I)]
        if re.search('bulk', t, re.I): w, fx = town, ['This is the station where people fill tanks. Taps at home are not part of it.']
        L.append(dict(k='Flushing' if flush else 'Bulk water station' if re.search('bulk', t, re.I) else 'Emergency repair' if re.search('emergency', t, re.I) else 'Water work', w=w, a=a.isoformat(), b='' if more else b.isoformat(), x=' '.join(fx), u=x['link']))
    return sorted(L, key=lambda x: x['a'])
def water():
    J = latest() + json.loads(get(NOTICES + '20&search=boil+water')) + json.loads(get(NOTICES + '10&search=water+advisory')); J = list({x['link']: x for x in J}.values())
    return dict(at=Z(NOW), boil=boil(J, TODAY), work=works(J, TODAY))

def burning(page, J, today):
    """'ok', 'partial' or 'no' only when the page says so plainly. Anything else is '', and the site tells people to check."""
    m = re.search(r'id="RiskLevelGauge".*?<h4[^>]*>(.*?)</h4>', page, re.S); s = txt(m[1]) if m else ''; k = ''
    if re.search(r'\bpartial\b', s, re.I): k = 'partial'
    elif re.search(r"\bno (?:fires|burning|open)|not (?:be )?(?:permitted|allowed)|prohibited|full (?:burn|fire) ban|(?:burn|fire) ban (?:is )?in effect", s, re.I): k = 'no'
    elif re.fullmatch(r'all (?:open.air )?(?:fires|burning) (?:are|is) permitted(?: at this time)?\.?', s, re.I): k = 'ok'
    # a ban announced in the last 3 days, while the page still says fires are fine, means one of them is out of date
    N = [t for d, t in sorted((x['date'], txt(x['title']['rendered'])) for x in J if re.search(r'burn(?:ing)? ban|fire ban|open.air burning', txt(x['title']['rendered']), re.I) and (today - D.date.fromisoformat(x['date'][:10])).days <= 3)]
    if k == 'ok' and N and not re.search(r'lifted|permitted|over\b|ended', N[-1], re.I): k = ''
    return k
def burn():
    return dict(at=Z(NOW), k=burning(get('https://pec.burnpermits.com/'), latest(), TODAY))
KEY = os.environ.get('ONTARIO_511_KEY', '').strip(); S511 = 'https://511on.ca/api/v2/get/'
def on511(what):
    if not KEY: raise RuntimeError('no 511 key set')
    try: return json.loads(get(f'{S511}{what}?format=json&key={KEY}'))
    except Exception as e: raise RuntimeError('511 did not answer: ' + type(e).__name__) from None      # the address holds the key, so it is never printed
def sailings(page):
    """'half' or 'quarter' (every 15 minutes, 10:15 am to 7:45 pm) only when the Province's page says exactly that. Otherwise '', and no times are shown."""
    t = txt(re.sub(r'<script.*?</script>|<style.*?</style>', ' ', page, flags=re.S)); i = t.find('Glenora Ferry schedule'); t = t[i:i + 900].split('Contact information')[0] if i >= 0 else ''
    if not re.search(r'06:00 to 01:15|6 a\.?m\.? to 1:15 a\.?m', t): return ''
    if not re.search(r'Glenora (?:at|on) (?::00 and :30|the hour and (?:the )?half)', t, re.I) or not re.search(r'Adolphustown (?:at|on) (?::15 and :45|:45 and :15|(?:a )?quarter)', t, re.I): return ''
    B = re.findall(r'[Bb]eginning (\w+ \d+)', t)
    if len(B) > 1 or (B and dates(B[0], TODAY.year) and TODAY < dates(B[0], TODAY.year)[0] < TODAY + D.timedelta(days=60)): return ''      # it is announcing a change to come
    if re.search(r'15.minute|every 15|10:15', t): return 'quarter' if re.search(r'10:15 ?a', t) and re.search(r'7:45 ?p', t) else ''
    return 'half'
FS = {'in service': 'on', 'in service off schedule': 'late', 'not in service': 'off'}
def status511(L):
    x = next(x for x in L if 'Glenora' in x['LocationDescription']); d = txt(x.get('Details'))
    return dict(k=FS.get(str(x.get('Status')).strip().lower(), ''), x='' if d.lower() in ('', 'none') or re.search('regular service', d, re.I) else d[:240])
def ferry_notices(J, today):
    """Changes the County has posted for today or the next week."""
    L = []
    for x in J:
        t = txt(x['title']['rendered']); day = D.date.fromisoformat(x['date'][:10])
        if not re.search(r'glenora ferry', t, re.I) or re.search(r'returns? to|back in|resum', t, re.I): continue
        ds = dates(t, day.year); a, b = (min(ds), max(ds)) if ds else (day, day)
        if b >= today and a <= today + D.timedelta(days=7): L.append(dict(a=a.isoformat(), b=b.isoformat(), u=x['link']))
    return sorted(L, key=lambda x: x['a'])
def ferry():
    o = dict(at=Z(NOW), k='', x='', s='', n=ferry_notices(latest(), TODAY))
    try: o.update(status511(on511('ferryterminals')))
    except Exception as e: print('  ferry status:', e)
    try: o['s'] = sailings(get('https://www.ontario.ca/page/ferry-services'))
    except Exception as e: print('  ferry times:', type(e).__name__)
    return o

# The provincial highways in the County, as 511 names them. County roads are not part of it.
HWY = (('33', r'Glenora Ferry to Bloomfield', 'Highway 33, Glenora to Bloomfield'), ('62', r'Crofton to Bloomfield', 'Highway 62, Crofton to Bloomfield'), ('62', r'Belleville to Crofton', 'Highway 62, Belleville to Crofton'), ('49', r'Marysville to Tyendinaga', 'Highway 49, Skyway Bridge to Marysville'))
SURE = {'bare and dry road': 'dry', 'bare and wet road': 'wet', 'partly snow covered': 'some snow', 'snow covered': 'snow covered', 'partly snow packed': 'some packed snow', 'snow packed': 'packed snow', 'partly ice covered': 'some ice', 'ice covered': 'ice covered'}
def conditions(L):
    o = []
    for n, r_, w in HWY:
        x = next((x for x in L if str(x['RoadwayName']).strip() == n and re.search(r_, x['LocationDescription'], re.I)), None)
        if not x or not x.get('Condition'): continue
        C = [str(c).strip().lower() for c in x['Condition']]; c = [SURE.get(c, c) for c in C]
        o.append(dict(w=w, c=c, bad=any(k not in ('bare and dry road', 'bare and wet road') for k in C), v=str(x.get('Visibility') or '').lower(), d=str(x.get('Drifting') or '').lower() == 'yes', at=Z(D.datetime.fromtimestamp(int(x['LastUpdated']), D.timezone.utc))))
    assert o, 'no County highway found'; return o
def incidents(L, now):
    """Crashes, closures and work on those highways, inside the County only."""
    o = []
    for x in L:
        try: la, lo = float(x['Latitude']), float(x['Longitude'])
        except (TypeError, ValueError): continue
        n = re.sub(r'\D', '', str(x.get('RoadwayName')))
        if n not in ('33', '49', '62') or not (43.80 <= la <= 44.17 and -77.70 <= lo <= -76.93): continue
        if (x.get('PlannedEndDate') or 9e12) < now.timestamp() or (x.get('StartDate') or 0) > now.timestamp() + 7 * 86400: continue
        o.append(dict(w='Highway ' + n, k='Closed' if x.get('IsFullClosure') else 'Crash or hazard' if x.get('EventType') == 'accidentsAndIncidents' else 'Road work', x=txt(x.get('Description'))[:200]))
    return o
def hwy():
    c = conditions(on511('roadconditions')); w = []
    try: w = incidents(on511('event') + on511('constructionprojects'), NOW)
    except Exception as e: print('  highway events:', e); w = None
    return dict(at=Z(NOW), c=c, w=w)
QC = 'https://www.quinteconservation.ca'; QM = {m[:3].lower(): i for m, i in MON.items()}
def qc_posts(page):
    """[(date, title, address)] from one of Quinte Conservation's notice lists, newest first."""
    o = []
    for b in re.split(r'class="gs-feed-list-item\b', page)[1:]:
        a = re.search(r'<a href="(/news/posts/[^"]+)"[^>]*class="gs-feed-list-title[^>]*>(.*?)</a>', b, re.S); d = re.search(r'gs-feed-list-date">\s*([A-Z][a-z]{2})\w* (\d+), (20\d\d)', b)
        if a and d: o.append((D.date(int(d[3]), QM[d[1].lower()], int(d[2])), txt(a[2]), QC + a[1]))
    assert o, 'no notices found'; return sorted(o, reverse=True)
OFF = re.compile(r'\b(?:remov\w+|end(?:s|ed)|lift\w*|cancel\w*|terminat\w*|returned? to normal|normal (?:water )?condition)', re.I)
def flood_kind(t, shore=False):
    if OFF.search(t) and not re.search(r'reduced to', t, re.I): return ''
    if re.search(r'reduced to', t, re.I): t = re.split(r'reduced to', t, flags=re.I)[1]
    for r_, k in ((r'flood warning', 'warning'), (r'flood watch', 'watch'), (r'flood outlook', 'outlook'), (r'shoreline|storm surge|high water', 'shore'), (r'water safety|conditions? statement', 'safety')):
        if re.search(r_, t, re.I): return k
    return ''
def until(body, day):
    """When a notice says it runs out, or 7 days after it was posted."""
    m = re.search(r'in effect until[^.]{0,60}?((?:%s) \d{1,2}(?:, 20\d\d)?)' % MR, body); ds = dates(m[1], day.year) if m else []
    if ds: return ds[0] if ds[0] >= day else ds[0].replace(year=day.year + 1)
    return day + D.timedelta(days=7)
def flood(posts, read, today):
    """The newest notice decides. `read` fetches a notice's words."""
    if not posts: return None
    d, t, u = posts[0]; k = flood_kind(t)
    if not k or (today - d).days > 45: return None
    e = until(txt(re.sub(r'<(script|style).*?</\1>', ' ', read(u), flags=re.S)), d); return dict(k=k, d=d.isoformat(), until=e.isoformat(), u=u) if e >= today else None
def low(posts, today):
    d, t, u = posts[0]; m = re.search(r'level\s*(\d)', t, re.I); l = int(m[1]) if m and not re.search(r'normal|ends?\b|lifted', t, re.I) else 0
    return dict(l=l, d=d.isoformat(), u=u) if l in (1, 2, 3) and (today - d).days <= 120 else None
RANK = ('warning', 'watch', 'shore', 'outlook', 'safety')
def creeks():
    F = [flood(qc_posts(get(f'{QC}/news/{x}/')), get, TODAY) for x in ('flooding-alerts-prince-edward-county', 'flooding-alerts-bay-of-quinte-and-lake-ontario')]
    return dict(at=Z(NOW), flood=min(filter(None, F), key=lambda x: RANK.index(x['k']), default=None), low=low(qc_posts(get(QC + '/news/low-water-alerts-prince-edward-county/')), TODAY))
def roads():
    J = latest(); L = []
    for x in J:
        t, c = txt(x['title']['rendered']), txt(x['content']['rendered']).split('For more information')[0]; day = D.date.fromisoformat(x['date'][:10])
        if not re.search(r'traffic|road|closed|closure|bridge|watermain|emergency (?:water|construction)', t, re.I) or re.search(r'rehabilitation report|overnight parking|sidewalk|reconstruction to continue|ends for|parking lot|permit|sewer flushing', t, re.I): continue
        r = ROAD.search(re.sub(r'^(?:REMINDER|UPDATE|Emergency|Section of|Traffic|Pedestrian and traffic) ?:?', '', t)) or ROAD.search(c)
        if not r: continue
        ds = dates(t, day.year) or dates(c, day.year); end = max(ds) if ds else day; start = min(ds) if ds else day     # no date given: only the day it was posted
        m = re.search(r'completion date of (?:\w+day, )?(\w+ \d+)', c)
        if m and dates(m[1], day.year): end = max(end, dates(m[1], day.year)[0])
        if end < TODAY or start > TODAY + D.timedelta(days=7): continue
        w = c + ' ' + t; k = 'Closed' if re.search(r'\b(?:is|will be|road|section of [\w ]+|fully?) clos', w, re.I) and not re.search('remain open', w) else 'One lane open' if 'one lane' in w else 'Traffic delays'
        md = lambda d: f'{d:%B} {d.day}'; L.append(dict(Street_Name=re.sub(r'^\d+ ', '', r[1]), Closure_Type=k, Start_Date=md(start), End_Date=md(end), u=x['link']))
    return dict(at=Z(NOW), list=L)
def bus():
    q = dict(draw=1, start=0, length=50, order=[dict(column=1, dir='desc')], search=dict(value='', regex=False),
             columns=[dict(data=c, name='', searchable=True, orderable=True, search=dict(value='', regex=False)) for c in ('AppliesTo', 'Message', 'CreateTimeDisplay')], alertCondition=dict(RangeType='0'))
    q['dataTableData'] = dict(draw=1, length=50, start=0, columns=q['columns'], order=q['order'], search=q['search'], SortFieldName='Message')
    d = json.loads(get('https://triboard.mybusplanner.ca/Alerts.aspx/GetGeneralNotices', q))['d']; rows = d['data']; assert len(rows) == d['recordsTotal'] or len(rows) == 50
    return dict(at=Z(NOW), list=[dict(when=txt(str(r.get('AppliesTo'))), text=txt(str(r.get('Message')))[:400]) for r in rows])

SKIP = re.compile(r"\b(charg\w+|arrest\w*|polic\w*|opp|rcmp|murder\w*|homicid\w*|manslaughter|assault\w*|death\w*|dead|deadly|fatal\w*|die[sd]?|dying|kill\w*|obituar\w*|funeral\w*|court\w*|guilty|sentenc\w*|trial|inmate|prison\w*|jail\w*|missing|stab\w*|shot|shooting\w*|gun\w*|weapon\w*|drug\w*|fentanyl|overdos\w*|traffick\w*|sex\w*|abuse\w*|violen\w*|impaired|suspect\w*|robber\w*|theft\w*|stolen|thie\w+|fraud\w*|crash\w*|collision\w*|accident\w*|victim\w*|injur\w*|tragic\w*|tragedy|mourn\w*|contraband|tribute\w*|outbreak\w*)\b", re.I)
HERE = re.compile(r'Prince Edward County|\bPicton\b|\bBloomfield\b|\bConsecon\b|Ameliasburgh|Sandbanks|\bPEC\b|\bthe County\b|Wellington (?:Dukes|on the Lake|Main)|Base31|Cherry Valley|Rossmore|Demorestville')
FEEDS = (('https://www.countylive.ca/feed/', 'County Live', True), ('https://www.quintenews.com/feed/', 'Quinte News', False), ('https://www.inquinte.ca/feed/', 'InQuinte', False), ('https://quinteist.com/feed/', 'The Quinteist', False))
MISS = []       # newsrooms that did not answer this time
def news():
    out, seen = [], set(); MISS.clear()
    for u, o, local in FEEDS:
        try:
            I = list(X.fromstring(get(u).strip()).iter('item')); assert I, 'no stories'
        except Exception as e: print('  news feed skipped:', o, type(e).__name__); MISS.append(o); continue
        for i in I:
            t, s, c = txt(i.findtext('title')), txt(i.findtext('description')), [k.text or '' for k in i.findall('category')]; at = parsedate_to_datetime(i.findtext('pubDate')); k = re.sub(r'\W', '', t.lower())[:40]
            if {'COMING EVENTS', 'Shop Local', 'Local Services', 'Opinion', 'Sponsored'} & set(c) or t.upper().startswith(('LOOKING BACK', 'HELP WANTED')) or at < NOW - D.timedelta(days=4): continue
            if not (local or HERE.search(t + ' ' + s) or 'Prince Edward County' in c) or 'Prince Edward Island' in t or SKIP.search(t + ' ' + s[:300]) or k in seen: continue
            if not k: continue      # a story posted with no headline
            seen.add(k); out.append(dict(t=t[:160], u=i.findtext('link').strip().split('?')[0], o=o, at=Z(at)))
    if len(MISS) == len(FEEDS): raise OSError('no newsroom answered')
    return sorted(out, key=lambda x: x['at'], reverse=True)[:5]
if __name__ == '__main__':
    r = {'at': Z(NOW)}
    for n, f in (('weather', weather), ('wx', alerts), ('roads', roads), ('water', water), ('burn', burn), ('ferry', ferry), ('hwy', hwy), ('bus', bus), ('news', news), ('qc', creeks)):
        try: r[n] = f()
        except Exception as e: r[n] = None; print('skipped', n, type(e).__name__, str(e)[:120])
    r['news_miss'] = MISS
    Path(sys.argv[1]).write_text(json.dumps(r, ensure_ascii=False, separators=(',', ':')))
    print({k: v if k == 'news_miss' else (len(v['list']) if isinstance(v, dict) and 'list' in v else len(v) if k == 'news' and v else bool(v)) for k, v in r.items()})
