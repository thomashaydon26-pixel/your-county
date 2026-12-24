"""Builds today.json for the "Today in the County" section. Each part is separate: if a source fails it is left out and the page says to check the source.

  weather, wx  Environment and Climate Change Canada, public API (Prince Edward; warnings for both areas that cover the County)
  roads        road notices the County posts on its own website, while their dates still hold
  bus          Tri-Board's public notices page (school days)
  news         local newsroom feeds. Stories about crime, courts and deaths are left out
Usage: python3 scripts/update_today.py public/today.json
"""
import datetime as D, html, json, re, sys, urllib.request, xml.etree.ElementTree as X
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
def roads():
    J = json.loads(get('https://www.thecounty.ca/wp-json/wp/v2/county_news_notices?per_page=40&_fields=date,link,title,content')); L = []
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
def news():
    out, seen = [], set()
    for u, o, local in FEEDS:
        try: I = list(X.fromstring(get(u).strip()).iter('item'))
        except Exception as e: print('  news feed skipped:', o, type(e).__name__); continue
        for i in I:
            t, s, c = txt(i.findtext('title')), txt(i.findtext('description')), [k.text or '' for k in i.findall('category')]; at = parsedate_to_datetime(i.findtext('pubDate')); k = re.sub(r'\W', '', t.lower())[:40]
            if {'COMING EVENTS', 'Shop Local', 'Local Services', 'Opinion', 'Sponsored'} & set(c) or t.upper().startswith(('LOOKING BACK', 'HELP WANTED')) or at < NOW - D.timedelta(days=4): continue
            if not (local or HERE.search(t + ' ' + s) or 'Prince Edward County' in c) or 'Prince Edward Island' in t or SKIP.search(t + ' ' + s[:300]) or k in seen: continue
            seen.add(k); out.append(dict(t=t[:160], u=i.findtext('link').strip().split('?')[0], o=o, at=Z(at)))
    return sorted(out, key=lambda x: x['at'], reverse=True)[:5]
if __name__ == '__main__':
    r = {'at': Z(NOW)}
    for n, f in (('weather', weather), ('wx', alerts), ('roads', roads), ('bus', bus), ('news', news)):
        try: r[n] = f()
        except Exception as e: r[n] = None; print('skipped', n, type(e).__name__, str(e)[:120])
    Path(sys.argv[1]).write_text(json.dumps(r, ensure_ascii=False, separators=(',', ':')))
    print({k: (len(v['list']) if isinstance(v, dict) and 'list' in v else len(v) if k == 'news' and v else bool(v)) for k, v in r.items()})
