"""Collects Prince Edward County events from every source that allows it, joins duplicates, and writes the list the site shows.

  python scripts/update_events.py HAND.json KEPT.json OUT.json [--join]

HAND  events added by hand (may be missing or empty). Their wording always wins.
KEPT  what each source gave last time, plus the detail pages already read. If a source is down, or suddenly lists far
      fewer events, last time's copy is used. Detail pages are read once and remembered, so each run makes few visits.
OUT   what the site shows.

Only the name, time, place, price, a one-line description and a link back are taken. No AI is used.
The same event is often listed in several places. Copies are matched on day, start time, place and name, and joined
into one. The wording of the source highest in ORDER is kept, gaps are filled from the others, and every source is credited.
"""
import ast, datetime as D, html, json, os, re, subprocess, sys, time
from pathlib import Path
from zoneinfo import ZoneInfo
TZ = ZoneInfo('America/Toronto'); NOW = D.datetime.now(TZ); TODAY = NOW.date().isoformat(); LAST = (NOW.date() + D.timedelta(days=120)).isoformat()
AGENT = 'YourCounty/1.0 (community events list; yourcommunitydashboard@gmail.com)'
ADDED = os.environ.get('WORKER_URL', '').rstrip('/') + '/events/added.json' if os.environ.get('WORKER_URL') else ''      # residents' approved events (worker/)
PAUSE = 1.2                                                     # seconds between visits to the same site
_last = {}

def get(url):
    host = url.split('/')[2]; wait = PAUSE - (time.time() - _last.get(host, 0))
    if wait > 0: time.sleep(wait)
    r = subprocess.run(['curl', '-sS', '-L', '--fail', '-m', '45', '--max-filesize', '9000000', '-A', AGENT, url], capture_output=True); _last[host] = time.time()
    if r.returncode: raise OSError(f'{host} did not answer ({r.stderr.decode("utf-8", "replace").strip()[:80]})')
    return r.stdout.decode('utf-8', 'replace')
def clean(s):
    s = html.unescape(html.unescape(str(s or ''))).replace('\\n', ' ').replace('\xa0', ' ')
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]*>', ' ', s)).strip()
def short(s):
    s = clean(s); m = re.match(r'(.{20,150}?[.!?])(\s|$)', s); return m[1] if m else (s if 20 <= len(s) <= 150 else '')
def local(s):
    """A date and time from a source, as Toronto time."""
    d = D.datetime.fromisoformat(str(s).replace('Z', '+00:00').replace(' ', 'T'))
    return d.astimezone(TZ) if d.tzinfo else d.replace(tzinfo=TZ)
def when(a, b=None, allday=False):
    a = local(a); b = b and local(b)
    if allday or a.strftime('%H:%M') == '00:00' and (not b or b.strftime('%H:%M') in ('00:00', '23:59')): return [a.date().isoformat(), '', None]
    end = b.strftime('%H:%M') if b and b > a and (b - a) < D.timedelta(hours=16) and b.strftime('%H:%M') != '23:59' else None
    return [a.date().isoformat(), a.strftime('%H:%M'), end]
def price(s, text=''):
    s = clean(s); free = bool(re.search(r'\bfree\b|no charge|by donation|pay what you can', s + ' ' + text[:300], re.I)) and not re.search(r'\$\s?\d', s)
    m = re.search(r'(From )?\$\s?\d+(\.\d\d)?( deposit)?', s); return free, ('' if free else (re.sub(r'\$ ', '$', m[0]) if m else ''))
def told(s):
    """The price a write-up gives, when its own price box is empty. Deposits, gift cards and savings are not prices."""
    s = clean(s); got = [(float(m[1].replace(',', '')), s[max(0, m.start() - 22):m.end() + 26].lower(), s[m.end():m.end() + 3]) for m in re.finditer(r'\$\s?(\d[\d,]*(?:\.\d\d)?)', s)]
    dep = [n for n, c, _ in got if 'deposit' in c]; got = [(n, a) for n, c, a in got if n and not re.search(r'deposit|gift card|\boff\b|save|value|prize|raised|voucher|credit|budget|million|donat', c)]; say = lambda n: f'${n:.2f}'.replace('.00', '')
    if got: low = min(n for n, _ in got); return say(low) if len({n for n, _ in got}) == 1 and not re.match(r'\s*\+', got[0][1]) else 'From ' + say(low)
    return say(dep[0]) + ' deposit' if dep else ''
NTH = {w: i for i, p in enumerate((('first', '1st'), ('second', '2nd'), ('third', '3rd'), ('fourth', '4th')), 1) for w in p} | {'last': -1}; WEEK = 'monday tuesday wednesday thursday friday saturday sunday'.split()
def off_day(o):
    """True when a write-up says 'every first Friday' and the listing's own date is some other day. The calendar's repeat is wrong, so the date is not shown."""
    m = re.search(r'\b(?:every|each)\s+(?:month on the\s+)?(' + '|'.join(NTH) + r')\s+(' + '|'.join(WEEK) + r')s?\b(?!\s*(?:and|&|or)\b)', o['d'], re.I) or re.search(r'\b(' + '|'.join(NTH) + r')\s+(' + '|'.join(WEEK) + r')\s+of\s+(?:the|each|every)\s+month', o['d'], re.I)
    if not m: return False
    d = D.date.fromisoformat(o['w'][0]); n = NTH[m[1].lower()]; return d.weekday() != WEEK.index(m[2].lower()) or (n > 0 and (d.day - 1) // 7 + 1 != n) or (n < 0 and (d + D.timedelta(days=7)).month == d.month)
def item(src, t, w, p='', s='', c='', u='', d='', cost='', lat=None, lon=None, hint='', fam=0, text=''):
    f, m = price(cost, clean(t) + ' ' + text); return dict(src=src, t=re.sub(r'\s+', ' ', re.sub(r'[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200D]', '', re.sub(r'^[^\w"“(]+', '', clean(t)))).strip(), w=w, p=clean(p), s=clean(s), c=clean(c), u=u, d=short(d), f=f, m=m, lat=lat, lon=lon, hint=hint, fam=fam)

# ---------- where the County is ----------
TOWNS = ['Picton', 'Wellington', 'Bloomfield', 'Consecon', 'Ameliasburgh', 'Milford', 'Cherry Valley', 'Hillier', 'Carrying Place', 'Rossmore', 'Rednersville', 'Demorestville', 'Waupoos', 'Northport',
         'Lake on the Mountain', 'Glenora', 'Black River', 'West Lake', 'Cressy', 'South Bay', 'Point Petre', 'Sandbanks', 'Allisonville', 'Rosehall', 'Salmon Point', 'Big Island', 'Mountain View', 'Greenbush']
AWAY = r'\b(Belleville|Trenton|Quinte West|Kingston|Napanee|Deseronto|Brighton|Tweed|Stirling|Madoc|Frankford|Toronto|Ottawa|Cobourg|Tyendinaga|Shannonville|Bath)\b'
def town(*texts):
    """The County village named in an address, or '' if the address is clearly somewhere else. None if it cannot tell."""
    t = ' '.join(x for x in texts if x)
    for n in TOWNS:
        if re.search(r'\b' + n + r'\b', t, re.I): return n
    if re.search(r'Prince Edward(?! Island)|\bK0K\b|\bPEC\b|\bThe County\b', t): return 'Prince Edward County'
    return '' if re.search(AWAY, t) else None

# Places that go by several names. The first name is the one shown.
PLACES = [('regent', 'The Regent Theatre', '', 'Picton', r'regent theatre|\bthe regent\b'),
          ('pecc', 'Prince Edward Community Centre', '', 'Picton', r'prince edward (county )?community centre|picton (arena|community centre)|huff estates arena|rotary (room|hall)'),
          ('wdcc', 'Wellington and District Community Centre', '', 'Wellington', r'wellington (and|&) district community|lehigh arena|wellington arena|highline hall'),
          ('crystal', 'Crystal Palace', '', 'Picton', r'crystal palace'), ('pth', 'Picton Town Hall', '', 'Picton', r'picton town hall'),
          ('base31', 'Base31', '', 'Picton', r'base\s?31|drill hall|sergeants.? mess'), ('macaulay', 'Macaulay Heritage Park', '', 'Picton', r'macaulay'),
          ('lib-picton', 'Picton Branch Library', '', 'Picton', r'picton (branch|public) library|picton library'), ('lib-wellington', 'Wellington Branch Library', '', 'Wellington', r'wellington (branch|public) library|wellington library'),
          ('lib-bloomfield', 'Bloomfield Branch Library', '', 'Bloomfield', r'bloomfield (branch )?library'), ('lib-milford', 'Milford Branch Library', '', 'Milford', r'milford (branch )?library|ann farwell'),
          ('lib-consecon', 'Consecon Branch Library', '', 'Consecon', r'consecon (branch )?library'), ('lib-ameliasburgh', 'Ameliasburgh Branch Library', '', 'Ameliasburgh', r'ameliasburgh (branch )?library|al purdy library'),
          ('leg78', 'Picton Legion, Branch 78', '', 'Picton', r'branch 78|picton legion'), ('leg160', 'Wellington Legion, Branch 160', '', 'Wellington', r'branch 160|wellington legion'), ('leg509', 'Consecon Legion, Branch 509', '', 'Consecon', r'branch 509|consecon legion'),
          ('elks', 'Wellington Elks Hall', '', 'Allisonville', r'elks (hall|lodge)'), ('waring', 'The Waring House', '', 'Picton', r'waring house'), ('royal', 'The Royal Hotel', '', 'Picton', r'royal hotel|\bthe royal\b'),
          ('wuc', 'Wellington United Church', '', 'Wellington', r'wellington united'), ('puc', 'Picton United Church', '', 'Picton', r'picton united'), ('smm', 'St. Mary Magdalene Anglican Church', '', 'Picton', r'mary magdalene'),
          ('standrew', 'St. Andrew’s Church', '', 'Picton', r'st\.? andrew'), ('tabor', 'Mount Tabor Playhouse', '', 'Milford', r'mount tabor|mt\.? tabor'), ('curl', 'Prince Edward Curling Club', '', 'Picton', r'curling club'),
          ('isaiah', 'Isaiah Tubbs Resort', '', 'West Lake', r'isaiah tubbs'), ('artsmain', 'Arts on Main Gallery', '', 'Picton', r'arts on main'), ('oeno', 'Oeno Gallery', '', 'Bloomfield', r'oeno gallery'),
          ('whm', 'Wellington Heritage Museum', '', 'Wellington', r'wellington heritage museum'), ('rose', 'Rose House Museum', '', 'Waupoos', r'rose house'), ('ath', 'Ameliasburgh Town Hall', '', 'Ameliasburgh', r'ameliasburgh town hall'),
          ('wotl', 'Wellington on the Lake Community Centre', '', 'Wellington', r'wellington on the lake'), ('pelc', 'Prince Edward Learning Centre', '', 'Picton', r'learning centre'), ('hope', 'H.O.P.E. Centre', '46 King Street', 'Picton', r'\bh\.?o\.?p\.?e\.? centre'), ('andrew', 'The Andrew', '', 'Picton', r'\bthe andrew\b')]
def named(text):
    """A hall, church, park or similar named in a write-up, such as 'Hillier Town Hall'."""
    m = re.search(r"\b((?:(?:St\.|[A-Z][\w’'&]+) ){1,4}(?:Town Hall|Community Hall|Hall|United Church|Church|Community Centre|Centre|Arena|Park|Legion|Museum|Fairgrounds|Conservation Area|Winery|Brewery|Brewing Company))\b", text)
    return re.sub(r'^(At|The|Join Us At|In|From) ', '', m[1]) if m else ''
vslug = lambda n: re.sub(r'[^a-z0-9]+', '-', re.sub(r'^the ', '', n.lower())).strip('-')[:40]
def place(o):
    """(id, [name, street, village]) for an event's place. '' when the source gave no place."""
    look = o['p'] + ' ' + o['s']
    for k, n, s, c, r in PLACES:
        if re.search(r, look, re.I): return k, [n, o['s'].split(',')[0], c]
    if not o['p'] and not o['s']: return '', None
    name = re.split(r' [–-] \d|,', o['p'])[0].strip() or o['s'].split(',')[0]
    if re.fullmatch(r'(prince edward( county)?|the county|multiple locations.*|various locations.*)', name, re.I): return 'all', ['Across the County', '', 'Prince Edward County']
    return 'x-' + vslug(name), [name, o['s'].split(',')[0] if o['p'] else '', o['c'] or town(look) or 'Prince Edward County']

# ---------- the sources ----------
def county():
    out = []; p = 1
    while p <= 12:
        j = json.loads(get(f'https://events.thecounty.ca/wp-json/tribe/events/v1/events?per_page=50&start_date={TODAY}&end_date={LAST}&page={p}'))
        for e in j.get('events', []):
            v = e.get('venue') if isinstance(e.get('venue'), dict) else {}; body = clean(e.get('description')); cats = ' '.join(clean(c.get('name')) for c in e.get('categories') or [])
            o = item('county', e['title'], when(e['start_date'], e['end_date'], e.get('all_day')), v.get('venue', ''), v.get('address', ''), v.get('city', ''), e.get('url', ''), body, e.get('cost', ''), v.get('geo_lat'), v.get('geo_lng'), hint=cats, text=body)
            if not o['p']:                                      # the County often leaves the place blank and names it in the text
                o['p'] = next((n for _, n, _, _, r in PLACES if re.search(r'\bat (?:the )?(?:' + r + ')', body, re.I)), '') or next((n for _, n, _, _, r in PLACES if re.search(r, body + ' ' + o['t'], re.I)), '') or named(o['t'] + '. ' + body)      # 'at the ...' beats a name mentioned in passing
                o['c'] = o['c'] or town(o['p'], o['t']) or ''
            m = re.search(r'\bfrom (\d{1,2}(?::\d\d)?\s*[ap]\.?m)\.?\s*(?:to|until|[–-])\s*(\d{1,2}(?::\d\d)?\s*[ap]\.?m)', body, re.I)      # the calendar rounds a start time that the text gives exactly
            if m and len(re.findall(r'\d\s*[ap]\.?m', body, re.I)) == 2 and o['w'][1] and clock(m[2]) == o['w'][2] and 0 < abs(mins(clock(m[1])) - mins(o['w'][1])) <= 45: o['w'][1] = clock(m[1])
            out.append(o)
        if p >= j.get('total_pages', 1): break
        p += 1
    return out
def library():
    j = json.loads(get(f'https://princeedwardcounty.librarycalendar.com/events/feed/json?start={TODAY}&end={LAST}')); out = []
    def val(s):
        if isinstance(s, str) and s.startswith('{'): s = ast.literal_eval(s)
        return [str(x) for x in s.values()] if isinstance(s, dict) else []
    for e in j:
        if e.get('type') != 'lc_event' or str(e.get('public')) != 'True' or e.get('moderation_state') != 'published': continue
        br = [b for b in val(e.get('branch')) if b not in ('Virtual', 'Off Site')]; off = clean(e.get('offsite_address')) if e.get('offsite_address') not in (None, 'None', '') else ''; age = ' '.join(val(e.get('age_group')))
        if len(br) > 1 or not br and not off: continue          # a notice for every branch, or online only
        br = br[0].replace(' - Archives', ' Branch') if br else ''
        out.append(item('library', e['title'], when(e['start_date'], e['end_date']), (br + ' Library') if br else off.split(',')[0], '' if br else off, br.replace(' Branch', '') if br else '', e.get('url', ''), e.get('description'), 'Free',
                        hint=' '.join(val(e.get('program_type'))) + ' ' + age, fam=1 if re.search('Babies|Toddler|Children|Famil', age) else 0))
    return out
def visit():
    out = []; p = 1; pages = 1; had = set(); runs = set()
    while p <= min(pages, 30):
        page = get('https://visitthecounty.com/events' + (f'?page={p}' if p > 1 else '')); m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', page, re.S)
        d = next((q['state']['data'] for q in json.loads(m[1])['props']['pageProps']['dehydratedState']['queries'] if q['queryKey'][0] == 'events' and isinstance(q['state'].get('data'), dict) and 'records' in q['state']['data']), None) if m else None
        if not d: raise ValueError('the events were not in the page')
        if d.get('current_page') != p: break                    # the site ignored the page number: stop, do not loop
        pages = d.get('total_pages', 1)
        for r in d['records']:
            if r.get('status') != 'Public' or r['start'][:10] > LAST: continue
            loc = (r.get('locations') or [{}])[0].get('name', ''); tags = ' '.join(t.get('name', '') for t in r.get('tags') or []); xy = re.match(r'POINT \((-?[\d.]+) (-?[\d.]+)\)', r.get('lonlat') or '')
            reg = r.get('region_name') or ''; w0 = when(r['start'], r.get('end'), r.get('all_day')); rr = r.get('rrule') or {}; days = [w0[0]]
            if rr.get('freq') in ('DAILY', 'WEEKLY') and rr.get('until') and r['slug'] not in runs:   # a run: one entry for each day it is on
                runs.add(r['slug'])
                step = (7 if rr['freq'] == 'WEEKLY' else 1) * (rr.get('interval') or 1); end = min(local(rr['until']).date().isoformat(), LAST); x = D.date.fromisoformat(w0[0])
                while (x := x + D.timedelta(days=step)).isoformat() <= end and len(days) < 130:
                    if x.isoformat() + (w0[1] or '00:00') <= local(rr['until']).strftime('%Y-%m-%d%H:%M'): days.append(x.isoformat())      # "until" midnight does not take in that day
            for day in days:
                if (r['slug'], day, w0[1]) in had: continue
                had.add((r['slug'], day, w0[1]))
                if off_day(dict(d=clean(r.get('description')), w=[day])): print('  Left out', day, clean(r['name']) + ': the write-up names another day'); continue
                out.append(item('visit', r['name'], [day, w0[1], w0[2]], loc, '', '' if reg == 'The County' else reg, 'https://visitthecounty.com/events/' + r['slug'], r.get('short_description') or r.get('description'), 'Free' if re.search(r'\bFree\b', tags) else told(r.get('description')), float(xy[2]) if xy else None, float(xy[1]) if xy else None,
                                hint=tags + (' run' if rr.get('freq') == 'DAILY' else ''), fam=1 if 'Family' in tags else 0, text=clean(r.get('description'))))
        if not d.get('next_page') or d['records'] and d['records'][-1]['start'][:10] > LAST: break
        p += 1
    return out
MONTHS = {m: i for i, m in enumerate('january february march april may june july august september october november december'.split(), 1)}
def day_of(text, near=None):
    """'January 23, 2027' or 'December 31' as a date. A date with no year is taken as the next time it comes round."""
    m = re.search(r'\b(' + '|'.join(MONTHS) + r')\.? (\d{1,2})(?:(?:st|nd|rd|th)?,? (20\d\d))?', text, re.I)
    if not m: return None
    y = int(m[3]) if m[3] else NOW.year; d = D.date(y, MONTHS[m[1].lower()], int(m[2]))
    if not m[3] and d < NOW.date() - D.timedelta(days=30): d = d.replace(year=y + 1)
    return d.isoformat()
def clock(t):
    m = re.match(r'(\d{1,2})(?::(\d\d))?\s*([ap])\.?m', t.strip(), re.I)
    return m and f'{(int(m[1]) % 12 + (12 if m[3].lower() == "p" else 0)):02d}:{m[2] or "00"}'
def countyfm(seen):
    out = []; links = []
    for p in range(1, 7):
        page = get('https://www.993countyfm.ca/events/' + (f'?wpv_view_count=66168&wpv_paged={p}' if p > 1 else '')); got = [u for u in dict.fromkeys(re.findall(r'href="(https://www\.993countyfm\.ca/community-event/[^"]+)"', page)) if u not in links]
        if not got: break
        links += got
    for u in links:
        if u not in seen:
            raw = get(u); h1 = re.search(r'<h1[^>]*>(.*?)</h1>', raw, re.S); text = clean(re.sub(r'<script.*?</script>|<style.*?</style>', ' ', raw, flags=re.S))
            m = re.search(r'((?:' + '|'.join(MONTHS) + r') \d{1,2}, 20\d\d)\s*\|\s*(\d{1,2}(?::\d\d)?\s*[ap]m)\s*(?:[–-]\s*(\d{1,2}(?::\d\d)?\s*[ap]m))?\s*\|\s*(.*)', text, re.I)
            rest = m[4] if m else ''; t = clean(h1[1]) if h1 else ''
            pc = re.search(r'[A-Z]\d[A-Z] ?\d[A-Z]\d', rest[:170]); tw = re.search(r'\b(' + '|'.join(TOWNS) + '|' + AWAY[3:-3] + r')\b(,? (Ontario|ON)\b)?', rest[:170])
            cut = pc.end() if pc else tw.end() if tw else 100       # the place ends at the postal code, or at the village's name
            seen[u] = dict(t=t, day=day_of(m[1]) if m else None, a=clock(m[2]) if m else None, b=clock(m[3]) if m and m[3] else None, where=rest[:cut].replace(' – ', ', ').strip(' ,'), body=rest[cut:cut + 400].strip())
    for u in links:
        r = seen[u]
        if not r.get('day') or town(r['where']) == '': continue
        slug = u.rstrip('/').split('/')[-1].replace('-', ' '); parts = [x.strip() for x in r['where'].split(',')]
        out.append(item('countyfm', r.get('t') or slug.title(), [r['day'], r['a'] or '', r['b']], parts[0], parts[1] if len(parts) > 1 else '', town(r['where']) or '', u, r['body'], '', text=r['body'] + ' ' + r['where']))
    for u in [k for k in seen if k.startswith('https://www.993countyfm.ca/') and k not in links]: del seen[u]
    return out
def gazette(seen):
    page = get('https://pictongazette.ca/around-the-island/events'); out = []
    cards = re.findall(r'href="(/around-the-island/events/listing/[^"]+)"><h4[^>]*>(.*?)</h4><h3[^>]*>(.*?)</h3>', page, re.S)
    for path, t, date in dict.fromkeys(cards):
        u = 'https://pictongazette.ca' + path
        if u not in seen:
            text = clean(re.sub(r'<script.*?</script>|<style.*?</style>', ' ', get(u), flags=re.S)); i = text.find(clean(t)); seen[u] = dict(body=text[i:i + 900] if i >= 0 else '')
        body = seen[u]['body']; d = day_of(clean(date)); pl = next((n for _, n, _, _, r in PLACES if re.search(r, body + ' ' + t, re.I)), '')
        if d and not re.search(r'\bonline\b', clean(t), re.I): out.append(item('gazette', t, [d, '', None], pl, '', town(body) or '', u, '', '', text=body))
    return out
def eventbrite():
    page = get('https://www.eventbrite.ca/d/canada--prince-edward-county/events/'); out = []
    for x in re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', page, re.S):
        try: j = json.loads(x)
        except ValueError: continue
        for it in (j.get('itemListElement') or []) if isinstance(j, dict) else []:
            e = it.get('item', it); loc = e.get('location') or {}; a = loc.get('address') or {}; where = ' '.join(str(a.get(k, '')) for k in ('streetAddress', 'addressLocality', 'postalCode')) + ' ' + str(loc.get('name', ''))
            if not e.get('startDate') or not town(where) or re.search(AWAY, str(a.get('addressLocality', ''))): continue      # online, or outside the County
            s = e['startDate']; w = when(s, e.get('endDate')) if 'T' in s else [s[:10], '', None]
            out.append(item('eventbrite', e.get('name'), w, loc.get('name', ''), a.get('streetAddress', ''), town(where), e.get('url', '').split('?')[0], e.get('description'), '', text=clean(e.get('description'))))
    return out
def regent():
    """The theatre's own home page. Its ticket seller asks not to be read, so films get their dates here but not their showtimes."""
    page = get('https://theregenttheatre.org/'); out = []; M = '|'.join(MONTHS)
    for cls, body in re.findall(r'<article class="([^"]*dt_portfolio[^"]*)"[^>]*>(.*?)</article>', page, re.S):
        t = re.search(r'<h3 class="entry-title">\s*<a href="\s*([^"]+)"[^>]*>(.*?)</a>', body, re.S); x = re.search(r'<div class="entry-excerpt">(.*?)</div>', body, re.S); x = clean(x[1]) if x else ''; a = day_of(x)
        if not t or not a: continue
        film = 'category-movies' in cls; name = clean(t[2]).split(' // ')[-1]; days = [a]; m = re.match(rf'(?:{M}) \d+ ?[–-] ?({M})? ?(\d+)', x, re.I)
        if m:
            b = day_of(f'{m[1] or x.split()[0]} {m[2]}'); y = D.date.fromisoformat(a)
            if b and b > a:
                while (y := y + D.timedelta(days=1)).isoformat() <= min(b, LAST): days.append(y.isoformat())
        tail = x.split('@')[1] if '@' in x else ''; half = (re.findall(r'[AP]M', tail, re.I) or [''])[-1]
        times = [clock(q if re.search('[ap]m', q, re.I) else q + half) for q in re.findall(r'\d{1,2}(?::\d\d)?(?:\s*[AP]M)?', tail, re.I)] or ['']
        for d in days:
            for c in times: out.append(item('regent', name, [d, c or '', None], 'The Regent Theatre', '224 Picton Main Street', 'Picton', t[1], '' if c else 'Showtimes change by day, and some days may have none. Check the Regent’s site.', '', hint=('Film' if film else 'Concert') + (' run' if len(days) > 1 else '')))
    return out
def base31():
    """One-day events only. A series' real dates are on its own page, so those are checked by hand (events_hand.json)."""
    page = get('https://www.base31.ca/district/events'); f = ''.join(json.loads('"' + x + '"') for x in re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', page, re.S)); got = {}; out = []
    for m in re.finditer('"startDateTime"', f):
        i = m.start()
        for _ in range(40):                                     # step back to the start of this event's record
            i = f.rfind('{', 0, i)
            if i < 0: break
            try: o = json.JSONDecoder().raw_decode(f[i:])[0]
            except ValueError: continue
            if 'startDateTime' in o: got[o.get('id')] = o; break
    for o in got.values():
        a, b = o['startDateTime'], o.get('endDateTime') or o['startDateTime']
        if local(b) - local(a) > D.timedelta(hours=20):
            if not any(alike(clean(o['title']), h['t']) or h.get('link', '').rstrip('/').endswith('/' + o['slug']) for h in HANDMADE) and 'art-walk' not in o['slug']: print('  Base31 series, dates to check by hand:', clean(o['title']))
            continue
        out.append(item('base31', o['title'], when(a, b), 'The Regent Theatre' if 'regent' in str((o.get('venue') or {}).get('slug')).lower() + str(o.get('venueManualInput')).lower() else 'Base31', '', 'Picton', 'https://www.base31.ca/district/events/' + o['slug'], o.get('shortDescription'), f"${o['priceOfEvent']:.2f}".replace('.00', '') if o.get('priceOfEvent') else o.get('ticketTextOverwrite') or '', hint=clean((o.get('eventType') or {}).get('eventType')), text=clean(o.get('shortDescription'))))
    return out
def arts(seen):
    """The Arts Council's listings. Each page is read once. Calls for artists, and listings that name no County place, are left out."""
    old = (NOW - D.timedelta(days=150)).date().isoformat(); links = []; out = []
    for i in ('', '2'): links += [u for u, m in re.findall(r'<loc>([^<]+/whats-on-events/[^<]+)</loc>\s*<lastmod>([^<]+)', get(f'https://countyarts.ca/ca_whats_on-sitemap{i}.xml')) if m[:10] >= old]
    for u in links:
        if u not in seen:
            page = get(u); m = re.search(r'<section class="events-list">(.*?)</section>', page, re.S); b = m[1] if m else ''; g = lambda p: clean((re.search(p, b, re.S) or ['', ''])[1])
            seen[u] = dict(t=g(r'<h3[^>]*>(.*?)</h3>'), mon=g(r'<h2[^>]*>(.*?)</h2>'), day=g(r'event-date">(.*?)</div>'), body=re.sub(r'\s*([.!?:,])(\s*\.)+', r'\1', clean(re.sub(r'<br ?/?>|</p>', '. ', b.split('</h3>')[-1])))[:1500])
    for u in links:
        r = seen[u]; m = re.match(r'(\d+)(?: Through (\w+) (\d+))?', r['day']); body = r['body']; look = r['t'] + '. ' + body
        if not m or not r['mon'] or re.search(r'\bcalls? for\b|open call|request for|rental|wanted|opportunit|applications?\b|series|schedule', r['t'] + ' ' + u, re.I): continue
        full = {k[:3]: k for k in MONTHS}; y = re.search(r'20\d\d', r['mon']); a = f"{r['mon'].split()[0]} {m[1]}"; a = day_of(a + (', ' + y[0] if y else ''))
        pl = next((n for _, n, _, _, x in PLACES if re.search(x, look, re.I)), '') or named(body); c = town(pl, body)
        if not a or not c or re.search(r'parrott gallery|belleville club', look, re.I): continue
        pl = pl or (re.search(r'\b(?:at|@) (?:the )?([A-Z][\w’\']+(?: [A-Z&][\w’\']*){1,3})', body) or ['', ''])[1]; days = [a]; tm = re.search(r'(\d{1,2}(?::\d\d)?)\s*([ap]\.?m\.?)?\s*(?:[–-]|to)\s*(\d{1,2}(?::\d\d)?\s*[ap]\.?m)|(\d{1,2}(?::\d\d)?\s*[ap]\.?m)', body, re.I); w = ['', None]
        if m[2]:
            if not pl or not re.search(r'exhibit|\bshow\b|galler|paintings|new work', look, re.I) or re.search(r'\bsessions?\b|\bclass|workshop|\bcourse|in residence', look, re.I): continue      # several dates that are not a daily run
            b = day_of(f'{full.get(m[2][:3].lower(), "x")} {m[3]}'); y = D.date.fromisoformat(a)
            if not b: continue
            if b < a: a = days[0] = f'{int(a[:4]) - 1}{a[4:]}'; y = D.date.fromisoformat(a)       # it began last year
            while (y := y + D.timedelta(days=1)).isoformat() <= min(b, LAST): days.append(y.isoformat())
        elif tm: w = [clock(tm[4]), None] if tm[4] else [clock(tm[1] + (tm[2] or tm[3][-2:])), clock(tm[3])]
        for d in days: out.append(item('arts', r['t'].title() if r['t'].isupper() else r['t'], [d, w[0] or '', w[1]], pl, '', c, u, body, '', hint='Exhibition' + (' run' if m[2] else '') if m[2] else '', text=body[:300]))
    for u in [k for k in seen if k.startswith('https://countyarts.ca/') and k not in links]: del seen[u]
    return out
# Highest first: whose wording is kept when the same event is listed more than once.
ORDER = ['hand', 'resident', 'library', 'county', 'visit', 'regent', 'base31', 'andrew', 'arts', 'gazette', 'countyfm', 'eventbrite']
def andrew():
    """The Andrew's own calendar page, one entry for each date."""
    out = []; tm = lambda x: (lambda m: f"{int(m[1]) % 12 + (12 if m[3] == 'p' else 0):02d}:{m[2]}" if m else '')(re.match(r'(\d+):(\d\d)\s*([ap])', clean(x).lower()))
    for b in re.findall(r'<article class="eventlist-event.*?</article>', get('https://theandrew.ca/events'), re.S):
        t = re.search(r'<a href="(/events/[^"]+)"[^>]*eventlist-title-link[^>]*>(.*?)</a>', b, re.S); d = re.search(r'class="event-date" datetime="([\d-]+)"', b); h = [tm(x) for x in re.findall(r'<time class="event-time-localized[^>]*>(.*?)</time>', b, re.S)]
        if not t or not d: continue
        body = clean(re.sub(r'<style.*?</style>', '', (b.split('eventlist-description', 1) + [''])[1], flags=re.S)); name = clean(t[2]).rstrip('. ').replace('Celebrate of Music of', 'Celebrating the Music of').replace('Candelit', 'Candlelit')
        name = 'Yoga with Kelly Cade' if name == 'Kelly Cade Yoga' else name; seats = re.findall(r'session\W+(\d+:\d\d [ap]m)', body)
        say = 'Tuesday mornings, with registration through the instructor.' if name.startswith('Yoga') else 'Three sessions: ' + ', '.join(seats[:-1]) + ' and ' + seats[-1] + ', about an hour each.' if len(seats) == 3 else 'The County’s community choir, which welcomes new members.' if 'Choir' in name else ''
        out.append(item('andrew', name, [d[1], h[0] if h else '', h[1] if len(h) > 1 else None], 'The Andrew', '31 King Street', 'Picton', 'https://theandrew.ca' + t[1], say, (re.search(r'\$\s?\d+(?:\.\d\d)?', body) or [''])[0], hint='Concert' if re.search(r'concert|musicians|live music', body, re.I) else '', text=body[:400]))
    return out
SOURCES = {'county': ('The County’s community calendar', county, 0), 'library': ('County of Prince Edward Public Library', library, 0), 'visit': ('Visit The County', visit, 0),
           'countyfm': ('99.3 County FM', countyfm, 1), 'gazette': ('The Picton Gazette', gazette, 1), 'eventbrite': ('Eventbrite', eventbrite, 0),
           'regent': ('The Regent Theatre', regent, 0), 'base31': ('Base31', base31, 0), 'arts': ('Prince Edward County Arts Council', arts, 1), 'andrew': ('The Andrew', andrew, 0)}
NAMES = {k: v[0] for k, v in SOURCES.items()} | {'hand': 'Added by hand', 'resident': 'A resident', 'dukes': 'Wellington Dukes', 'royal': 'The Royal Hotel', 'eddie': 'The Eddie Hotel & Farm'}
HANDMADE = []

# ---------- sorting into kinds ----------
CATS = [('Sports', r'\bvs\.?\b|hockey|\bdukes\b|pirates|basketball|volleyball|curling|bonspiel|\brace\b|wrestling|pickleball|tournament|gran fondo'),
        ('Kids & family', r'storytime|story time|babytime|baby bookworm|\bkids?\b|\bfamily|toddler|children|youth|\bteens?\b|lego|homeschool|sass club|discover youth'),
        ('Art & film', r'\bfilm|movie|screening|cinema|art show|exhibit|gallery|paintings?\b|\bartists?\b|sculpture|photograph'),
        ('Health & outdoors', r'yoga|meditation|mobility|wellness|\bretreat|\bhike|\bwalk\b|fitness|pilates|blood donor|skat(e|ing)|shinny|\bswim|bird|nature|exercise|tai chi|mindful'),
        ('Community & causes', r'fundrais|charity|\bgala\b|town hall meeting|public meeting|volunteer|memorial|remembrance|(food|toy|blood) drive|soups? on|\bgrief|bereavement|support group|food ?bank|tag day|angel tree'),
        ('Food & drink', r'\bdinner|supper|brunch|breakfast|\blunch|tasting|fondue|potluck|food (truck|fest)|cook-off|fish fry|\bbbq|barbe?que|buffet|wine|cider|brew'),
        ('Clubs & social', r'\bclub\b|\bgroup\b|circle\b|chess|mah ?jongg|needlework|crochet|darts|euchre|bridge\b|bingo|cribbage|trivia|ukulele|social\b|knit|games? night|meet ?up|drop.?in|conversation|newcomers|guild'),
        ('Classes & talks', r'workshop|heritage|genealog|trace your roots|show (&|and) tell|awards|\bclass|lesson|learn|\btalk\b|lecture|open house|book club|\btour\b|author|history|tech help|seminar|training'),
        ('Seasonal & markets', r'market|festival|christmas|holiday|parade|craft (show|sale)|halloween|easter|santa|new year|\bnye\b|fireworks|pumpkin|\bfair\b|canada day'),
        ('Music & shows', r'concert|\bband\b|singalong|tribute|\bplay\b|comedy|open mic|poetry|dance|music|\blive\b|symphony|choir|opera|theatre|jazz|\bdj\b|karaoke|hymn|\bjam\b|jukebox|\b(trio|duo|solo|quartet)\b')]
HINTS = [('Art & film', r'\bFilm'), ('Kids & family', r'Early Literacy|Children|Family friendly'), ('Music & shows', r'Live Entertainment|Live entertainment|Concert'), ('Food & drink', r'Food (&|and) Drink'), ('Art & film', r'Exhibition|Arts and Culture|Arts, Culture'),
         ('Health & outdoors', r'Wellness|Outdoor'), ('Classes & talks', r'Education|Learning|Workshop|Heritage|History|flashback'), ('Seasonal & markets', r'Seasonal|Holiday|Market'), ('Clubs & social', r'Club Hosted')]
HOME = dict(regent='Music & shows', tabor='Music & shows', artsmain='Art & film', oeno='Art & film')
INSIDE = r'library|theatre|arena|\bhall\b|church|legion|centre|center|gallery|hotel|museum|playhouse|school|\bclub\b|\binn\b|house'
OUTSIDE = r'\bpark\b|trail|beach|farm\b|fairground|harbour|conservation|provincial park'
def kind(t, hint, k):
    if hint == 'Pets & animals' or hint in [c for c, _ in CATS]: return hint      # the kind a person chose always wins
    if k == 'regent' and hint.startswith('Film'): return 'Art & film'
    if k in ('regent', 'tabor', 'base31') and not re.search(r'\bkids?\b|children|storytime|workshop|market', t, re.I):   # on a stage it is a show, a film or a talk
        return 'Art & film' if re.search(r'\bFilm|Cinema|Movie', hint + ' ' + t) else 'Classes & talks' if re.search(r'\bwith [A-Z]|history|lecture|\btalk\b', t) and not re.search(r'Live|Concert|Music', hint) else 'Music & shows'
    c = next((c for c, r in CATS if re.search(r, t, re.I)), None) or next((c for c, r in HINTS if re.search(r, hint)), None)
    return c or HOME.get(k, 'Other')

# ---------- joining copies ----------
STOP = set('a an the at in on of and with for by to play show night presents live new free pec picton county prince edward annual event'.split())
words = lambda t: {re.sub(r'(?<=\w{3}[^s])s$', '', w) for w in re.sub(r'[^a-z0-9 ]', ' ', t.lower().replace('’', '').replace("'", '')).split() if w not in STOP and not w.isdigit()}
def alike(a, b):
    a, b = words(a), words(b); n = len(a & b); small = min(len(a), len(b))
    return bool(a) and a == b or small >= 2 and n / small >= .75 or small == 1 and n == 1 and max(len(a), len(b)) <= 2
mins = lambda h: int(h[:2]) * 60 + int(h[3:5])
def same(a, b):
    if a['w'][0] != b['w'][0]: return False
    if a['w'][1] and b['w'][1] and abs(mins(a['w'][1]) - mins(b['w'][1])) > 30: return False
    if a['w'][1] and a['w'] == b['w'] and alike(a['t'], b['t']) and len(words(a['t']) & words(b['t'])) >= 3: return True    # two hosts, each naming its own hall
    if a['k'] and b['k'] and a['k'] != b['k'] and not alike(a['v'][0], b['v'][0]): return False
    if a['k'] == b['k'] in ('regent', 'tabor') and a['w'][1] and a['w'][1] == b['w'][1] and words(a['t']) & words(b['t']): return True    # one stage, one start time
    return alike(a['t'], b['t'])
def join(got, hand):
    occ = []; log = dict(read=0, away=0, copies=0); odd = {}
    # a film's run ends when the Regent says it does, whatever another site lists
    films = {}
    for o in got.get('regent', {}).get('e', []):
        if ' run' in o['hint']: films.setdefault(o['t'], set()).add(o['w'][0])
    late = lambda o: ' run' in o['hint'] and o['src'] != 'regent' and 'regent' in o['p'].lower() and any(alike(t, o['t']) and o['w'][0] > max(d) for t, d in films.items())
    for sid in ORDER:
        for o in (got.get(sid, {}).get('e', []) if sid != 'hand' else hand):
            log['read'] += 1
            if late(o): continue
            if off_day(o): odd[(o['t'], o['src'])] = odd.get((o['t'], o['src']), 0) + 1; continue
            if o['src'] != 'regent' and ' run' in o['hint'] + ' ' and re.search('regent', o['p'], re.I) and o['w'][1] and o['w'][2] and mins(o['w'][2]) - mins(o['w'][1]) > 240: o = dict(o, w=[o['w'][0], '', None], d='Showtimes change by day. Check the Regent’s site.')      # opening to closing, not one showing
            if not (TODAY <= o['w'][0] <= LAST) or not (4 < len(o['t']) < 120): continue
            if town(o['p'], o['s'], o['c']) == '' or re.search(r'\b(online|virtual|zoom|webinar)\b', o['t'], re.I) and not re.search(r'in.person', o['t'], re.I): log['away'] += 1; continue
            o = dict(o, also=[]); o['k'], o['v'] = place(o)
            hit = next((x for x in occ if same(x, o)), None)
            if o['src'] == 'arts' and ' run' in o['hint'] and not hit and any(x['src'] != 'arts' and alike(x['t'], o['t']) for x in occ): log['copies'] += 1; continue    # another source knows which days it is really open
            if not hit: occ.append(o); continue
            log['copies'] += 1                                   # a copy: keep the first wording, fill the gaps
            if o['src'] != hit['src'] and o['src'] not in hit['also']: hit['also'].append(o['src'])
            for f in ('d', 'm', 'lat', 'lon'):
                if not hit[f] and o[f]: hit[f] = o[f]
            if o['f'] and not hit['m']: hit['f'] = True
            if not hit['w'][1] and o['w'][1]: hit['w'] = o['w']
            if not hit['w'][2] and o['w'][2] and hit['w'][1] == o['w'][1]: hit['w'] = o['w']
            if not hit['k'] and o['k']: hit['k'], hit['v'] = o['k'], o['v']
            hit['fam'] = hit['fam'] or o['fam']; hit['hint'] += ' ' + o['hint']
    for (t, s), n in odd.items(): print(f'  Left out {n} dates of {t} ({NAMES[s]}): the write-up names another day')
    V = {}; E = {}
    for o in occ:
        k = o['k'] or 'tbc'; v = o['v'] or ['Place to be confirmed', '', 'Prince Edward County']
        if k not in V or V[k][3] is None and o['lat']: V[k] = [*v[:3], o['lat'], o['lon']]
        t = re.sub(r'\s+(at|@) (the )?' + re.escape(re.sub(r'^the ', '', v[0], flags=re.I)) + '$', '', o['t'], flags=re.I).strip(' -–')
        key = next((x for x in E if x[1] == k and alike(x[0], t)), None)
        if key:
            e = E[key]; e['when'].append(o['w']); e['also'] = sorted(set(e['also']) | {NAMES[s] for s in o['also']} - {e['src']}); continue
        cat = kind(t, o['hint'], k); i = o['src'] + '-' + re.sub(r'[^a-z0-9]+', '-', t.lower()).strip('-')[:60]
        while any(e['id'] == i for e in E.values()): i += '-2'
        look = v[0] + ' ' + t
        E[(t, k)] = dict(id=i, t=t, v=k, cat=cat, cost='Free' if o['f'] else o['m'], free=o['f'], d=o['d'], when=[o['w']], inn='in' if re.search(INSIDE, look, re.I) and not re.search(OUTSIDE, look, re.I) else 'out' if re.search(OUTSIDE, look, re.I) else None,
                         fam=1 if cat == 'Kids & family' or o['fam'] else 0, dated=1 if ' run' in o['hint'] else 0, note='', url=i, src=NAMES[o['src']], also=sorted({NAMES[s] for s in o['also']}), link=o['u'], **({'by': o['by'], 'pc': o.get('pc') or {}} if o.get('by') else {}))
    out = []
    for e in E.values():
        e['when'] = sorted({(w[0], w[1], w[2]) for w in e['when']}, key=lambda w: (w[0], w[1])); e['when'] = [list(w) for w in e['when']]; out.append(e)
    out.sort(key=lambda e: (e['when'][0][0], e['when'][0][1], e['t'])); used = {e['v'] for e in out}
    return dict(updated=TODAY, venues={k: v for k, v in V.items() if k in used}, events=out), log

def main(hand, kept, out, how=''):
    hp = Path(hand); H = json.loads(hp.read_text()) if hp.exists() else []; HANDMADE.extend(H)
    kept = Path(kept); old = json.loads(kept.read_text()) if kept.exists() else {}; bad = []; seen = old.setdefault('pages', {})
    for sid, (name, f, pages) in SOURCES.items() if how != '--join' else ():   # --join: use what was kept, visit no sites
        was = [o for o in old.get(sid, {}).get('e', []) if o['w'][0] >= TODAY]
        try:
            e = [o for o in (f(seen) if pages else f()) if o['w'][0] >= TODAY]
            if len(was) >= 6 and len(e) < len(was) * .4: raise ValueError(f'only {len(e)} dates, down from {len(was)}')
            if not e: raise ValueError('no events found')      # an empty answer is never trusted
            old[sid] = dict(at=NOW.isoformat(timespec='minutes'), e=e); print(f'{name}: {len(e)} dates')
        except Exception as x:
            old[sid] = dict(at=old.get(sid, {}).get('at', ''), e=was); bad.append(f'{name} ({str(x)[:90]})'); print(f'KEPT LAST COPY of {name}: {x}')
    if ADDED and how != '--join':
        try:
            e = json.loads(get(ADDED)); old['resident'] = dict(at=NOW.isoformat(timespec='minutes'), e=[dict(item('resident', r['t'], w, r['place'], r['addr'], 'Prince Edward County' if r['town'].startswith('Somewhere') else r['town'], r.get('link') or '', '', r['cost'], hint=r['cat']), d=clean(r['d']), m='' if r['cost'].strip().lower() == 'free' else clean(r['cost']), f=r['cost'].strip().lower() == 'free', by=r['org'], pc=r.get('pc') or {}) for r in e for w in r['when']]); print(f'Residents: {len(e)} events')
        except Exception as x: bad.append(f'Residents’ events ({str(x)[:90]})')
    D_, log = join(old, [dict(item('hand', h['t'], w, h.get('place', ''), h.get('addr', ''), h.get('town', ''), h.get('link', ''), h.get('d', ''), h.get('cost', '')), hint=h.get('cat', ''), src=h.get('src', 'hand')) for h in H for w in h['when']])
    ice(D_); unsure(D_); n = sum(len(e['when']) for e in D_['events'])
    if len(D_['events']) < 5: sys.exit(f'STOPPED: only {len(D_["events"])} events')
    for x in old['pages'].values():      # this file is public: people's email addresses and phone numbers are taken out
        for k in ('body', 'where'):
            if isinstance(x.get(k), str): x[k] = re.sub(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+|\(?\b\d{3}\)?[-. ]\d{3}[-. ]\d{4}\b', '', x[k])
    kept.write_text(json.dumps(old, ensure_ascii=False, separators=(',', ':'))); Path(out).write_text(json.dumps(D_, ensure_ascii=False, separators=(',', ':')))
    print(f'{len(D_["events"])} events, {n} dates, last {max(w[0] for e in D_["events"] for w in e["when"])} | read {log["read"]} listings, joined {log["copies"]} copies, left out {log["away"]} outside the County or online')
    if bad: print('NOTE: ' + '; '.join(bad)); sys.exit(4 if len(bad) > len(SOURCES) / 2 else 3)
def ice(D_, more='public/more.json'):
    """The County's events calendar and its arena schedule sometimes disagree. The arena schedule wins, so both parts of the site say the same."""
    try: I = json.loads(Path(more).read_text())['ice']
    except Exception: return
    R = {'wdcc': 'W', 'pecc': 'P'}
    def ok(v, d, a, b):
        if not I['a'] <= d <= I['b']: return True
        if d in I['shut']: return False
        L = I['days'].get(d); L = [x for x in I['week'][str((D.date.fromisoformat(d).weekday() + 1) % 7)] if d not in I['off'][x[0]]] if L is None else L
        return any(x[0] == R[v] and x[1] == 'p' and x[2] == a for x in L)
    for e in D_['events']:
        if e['v'] in R and re.search(r'public skating', e['t'], re.I): e['when'] = [w for w in e['when'] if ok(e['v'], *w[:3])]
    D_['events'] = [e for e in D_['events'] if e['when']]
def unsure(D_):
    """The winegrowers run Élevage. While their own page says the dates are not final, say so. The note goes once they confirm."""
    for e in D_['events']:
        if re.match(r'.levage: Winter Wine Festival', e['t']):
            try:
                if re.search(r'Final dates[^<]{0,60}to be confirmed', get('https://www.pecwines.com/events/elevage')): e['note'] = 'The winegrowers’ association says the dates are not final yet. Check before you go.'
            except Exception as x: print('  Could not check the festival dates:', str(x)[:80])
if __name__ == '__main__': main(*sys.argv[1:5])
