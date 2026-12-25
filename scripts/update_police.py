"""Daily updater for the County Safety page.

The Prince Edward County OPP has no news feed of its own. Its releases are printed in full by countylive.ca (one page a
year), and in part by the Quinteist and InQuinte. This reads each of them once a day and keeps only the kind of report, the date, the time, a
rough place and a link. Names, ages, charges and story text are never saved. Reports about family or partner violence,
sexual offences, children or health are only counted.

A report is read once. What was read stays in data/police_kept.json, so a correction made there by hand is never undone.

    python3 scripts/update_police.py                                  the daily run
    python3 scripts/update_police.py --files 2026=page.html Q=posts.json    test with saved copies (a year, Q or I)
"""
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
import datetime as D, hashlib, html, http.client, json, re, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
KEPT, OUT = ROOT / 'data' / 'police_kept.json', ROOT / 'public' / 'police.json'
AGENT = 'YourCounty/1.0 (community site; reads police reports once a day; yourcommunitydashboard@gmail.com)'
YEARLY = 'https://www.countylive.ca/prince-edward-opp-reports-{}/'
INQUINTE = 'https://www.inquinte.ca/feed/'
QUINTEIST = 'https://quinteist.com/wp-json/wp/v2/posts?categories=12&per_page=20&_fields=date,link,title,content'
NOW = D.datetime.now(ZoneInfo('America/Toronto')); TODAY = NOW.date()

M = {m: i + 1 for i, m in enumerate('jan feb mar apr may jun jul aug sep oct nov dec'.split())}
DATE = re.compile(r'\b(Jan|Feb|Mar|Apr|May|June?|July?|Aug|Sept?|Oct|Nov|Dec)(?:uary|ruary|ch|il|ust|ember|ober)?\.? (\d{1,2})\b(?:, ?(20\d\d))?')
TIME = re.compile(r'\b(\d{1,2})(?::(\d\d))? ?([ap])\.? ?m\b|\b(midnight|noon)\b', re.I)
# what to call it, by the words of the report; the first match wins
KIND = [(r'\bfatal|has died|was pronounced|succumbed', 'Fatal collision', 'car'), (r'canoe|kayak|capsiz|marine incident', 'Water rescue', 'other'),
        (r'operation while impaired|impaired driv|impaired operation|screening device|refusal to comply with (?:a )?demand', 'Impaired driving', 'car'),
        (r'traffick|schedule i\b|cocaine|fentanyl|drugs?\b(?! paraphernalia)', 'Drugs', 'other'), (r'stunt|km/h', 'Dangerous driving', 'car'), (r'flight from|dangerous operation|road rage', 'Dangerous driving', 'car'),
        (r'prohibited weapon|firearm|weapons', 'Weapons', 'person'), (r'robbery', 'Robbery', 'hand'),
        (r'break.and.enter|break-?in|broken into|unlawfully in a dwelling|inside their home', 'Break-in', 'door'), (r'stolen|theft|shoplift', 'Theft', 'hand'), (r'fraud|scam', 'Fraud', 'hand'),
        (r'animal welfare', 'Animal welfare', 'other'), (r'obstruct', 'Obstructing police', 'other'), (r'assault', 'Assault', 'person'), (r'mischief|graffiti|vandal|damage', 'Property damage', 'door'),
        (r'collision|crash|rollover', 'Collision', 'car'), (r'missing', 'Missing person', 'person'), (r'disturbance|trespass', 'Disturbance', 'other'), (r'traffic stop|highway traffic act', 'Traffic offence', 'car')]
PRIV = re.compile(r'intimate|family|domestic|spous|ex-(?:girl|boy|wife|husb|partner)|dating|sexual|luring|indecent|child|youth|young pass|\ba minor\b|minors|teen|\b1[0-7]-year|suicid|self-harm|mental health|overdose|sudden death|missing person|human traffick|elder abuse', re.I)
SKIP = re.compile(r'court|appear|bail|remind|media release|police say on|opp say on|\bsince\b|campaign|initiative|effective|took effect|crisis line|crime stoppers|if you (?:know|suspect)|anyone', re.I)
VILLAGES = 'Picton|Wellington|Bloomfield|Consecon|Milford|Cherry Valley|Demorestville|Carrying Place|Rossmore|Ameliasburgh?|Hillier|Athol|West Lake|East Lake|Waupoos|Cressy|Glenora|Northport|Black River|Rednersville|Sophiasburgh?|Hallowell|Big Island|Salmon Point|Point Petre'.split('|')
ROAD = r'(?:Highway (?:62|49|33)|County Road \d+|Loyalist Parkway)'

def get(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': AGENT}), timeout=60) as x: return x.read().decode('utf-8')
    except (OSError, http.client.HTTPException, ValueError) as e:     # one site having a bad day never stops the others
        print(f'  no answer from {urllib.parse.urlsplit(url).netloc} ({e})'); return ''

plain = lambda s: ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'(?s)<(script|style|figcaption).*?</\1>|/\*.*?\*/', ' ', s))).split())
paras = lambda s: [p for p in map(plain, re.findall(r'(?s)<(?:p|li)\b[^>]*>(.*?)</(?:p|li)>', s)) if p]
key = lambda *a: hashlib.sha256('|'.join(a).encode()).hexdigest()[:12]

def yearly(page, year):
    """The yearly page as reports: (heading, paragraphs, link, newest date a report can have)."""
    if '<h1>' not in page: return []
    body = page[page.index('<h1>'):]; body = re.split(r'Click here for Prince Edward', body)[0]; R = []
    for p in re.findall(r'(?s)<p\b[^>]*>(.*?)</p>', body):
        m = re.match(r'(?s)\s*<(strong|b)>(.*?)</\1>(.*)', p); head = plain(m[2]) if m else ''
        if m and 5 < len(head) < 140: R.append((head, [t for t in [plain(m[3])] if t]))
        elif R and plain(p): R[-1][1].append(plain(p))
    last = min(TODAY, D.date(year, 12, 31)); src = YEARLY.format(year)
    return [(h, P, src + '#:~:text=' + urllib.parse.quote(h, safe='').replace('-', '%2D'), last) for h, P in R]

def quinteist(raw):
    try: J = json.loads(raw)
    except ValueError: return []
    R = []
    for x in J:
        h, P = plain(x['title']['rendered']), paras(x['content']['rendered'])
        if not re.search(r'Prince Edward County', h + ' ' + ' '.join(P[:2])): continue
        if re.search(r'sentence|judge|trial|guilty|warn|fraudster|scammer', h, re.I): continue
        R.append((h, P, x['link'], D.date.fromisoformat(x['date'][:10])))
    return R

def inquinte(raw):
    try: root = ET.fromstring(raw)
    except ET.ParseError: return []
    J = [dict(title=dict(rendered=i.findtext('title') or ''), link=(i.findtext('link') or '').split('?')[0], date=parsedate_to_datetime(i.findtext('pubDate')).astimezone(NOW.tzinfo).isoformat(),
              content=dict(rendered=(i.findtext('{http://purl.org/rss/1.0/modules/content/}encoded') or i.findtext('description') or '').replace('PEC OPP', 'Prince Edward County OPP'))) for i in root.iter('item') if i.findtext('pubDate')]
    return quinteist(json.dumps([x for x in J if re.search(r'PEC|Prince Edward|OPP|police|charge|crash|collision', x['title']['rendered'], re.I)]))

def day(m, last):
    try: d = D.date(int(m[3] or last.year), M[m[1][:3].lower()], int(m[2]))
    except ValueError: return None
    return d if d <= last else None if m[3] else d.replace(year=d.year - 1)

def place(t):
    t = re.sub(r'[^.;:]*\byears?[- ]old[^.;:]*|\b[\w ]+ resident\b', ' ', t)      # where somebody lives is not where it happened
    m = re.search(rf'({ROAD}) (?:and|near|at) ({ROAD})', t)
    if m: return f'Near {m[1]} and {m[2]}'
    m = re.search(ROAD, t)
    if m: return 'On ' + m[0]
    if 'Sandbanks' in t: return 'At Sandbanks Provincial Park'
    if 'Glenora Ferry' in t: return 'At the Glenora Ferry'
    m = re.search(r'\b(in|near|of|on) (' + '|'.join(VILLAGES) + r')\b', t)
    return ('Near ' if m[1] == 'near' else 'In ') + m[2] if m else ''

def clock(t):
    m = TIME.search(t)
    if not m: return ''
    v = m[4].lower() if m[4] else f"{int(m[1])}{':' + m[2] if m[2] and m[2] != '00' else ''} {m[3].lower()}m"
    return 'About ' + v

def incidents(head, P, link, last, live=False):
    """The incidents in one report. A new one starts at a paragraph that gives a date."""
    keep = lambda p: ' '.join(s for s in re.split(r'(?<=[a-z\d)]\.) (?=[A-Z“])', p) if not SKIP.search(s))
    U, intro = [], ''
    for p in P:
        q = keep(p); d = next((x for x in (day(m, last) for m in DATE.finditer(q)) if x), None)
        if d and not (U and U[-1][0] == d and not re.match(r'On ', q)): U.append([d, q])
        elif U: U[-1][1] += ' ' + q
        else: intro += ' ' + q
    out = []
    if not U and live and re.search(r'charged|arrested', intro): U = [[last, intro]]     # police gave no date: use the day it was reported
    for d, t in U:
        whole = head + ' ' + (intro + ' ' if len(U) == 1 else '') + t
        if PRIV.search(whole): out.append(dict(e=d.isoformat(), p=1)); continue
        k = next(((n, i) for r, n, i in KIND if re.search(r, t, re.I)), None) or next(((n, i) for r, n, i in KIND if re.search(r, whole, re.I)), None)
        if not k: out.append(dict(e=d.isoformat(), p=1)); print('  could not sort, counted only:', head); continue
        x = dict(k=k[0], i=k[1], e=d.isoformat(), t=clock(t), w=place(t) or place(intro if len(U) == 1 else ''), u=link); out.append({a: b for a, b in x.items() if b})
    return out

def same(a, b):
    """The same incident told by two reports: same day, and the same time or the same kind."""
    if bool(a.get('p')) != bool(b.get('p')): return False
    if a.get('p'):     # counted-only reports carry no details to compare, so two newsrooms within three days are taken as one
        return a['e'] == b['e'] or a.get('s') != b.get('s') and abs(D.date.fromisoformat(a['e']) - D.date.fromisoformat(b['e'])).days <= 3
    return a['e'] == b['e'] and (a['t'] == b['t'] if a.get('t') and b.get('t') else a['k'] == b['k'])

# Police ask for help on an open case. The usual line about drug tips or impaired drivers is not an appeal.
WANT = [(r'dash.?cam', 'dashcam video'), (r'surveillance|security camera|doorbell|video footage|\bfootage\b', 'video from the area'), (r'witness|may have seen|saw (?:the|what)', 'people who saw what happened'),
        (r'additional victims|other victims|have not (?:yet )?reported', 'people it also happened to'), (r'(?:identify|recogni[sz]e)s? (?:the|this|a|these) (?:person|people|individual|suspect|driver|vehicle)', 'help naming someone')]
ASK = re.compile(r'\bask|appeal|encourag|urged?\b|seek|contact|looking for|call ', re.I)
def appeals(R):
    out = []
    for head, P, link, last in R:
        if (TODAY - last).days > 30 and 'countylive' not in link: continue
        want = [n for r, n in WANT if any(ASK.search(q) and re.search(r, q, re.I) for t in P for q in re.split(r'(?<=[a-z\d)]\.) (?=[A-Z“])', t))]
        x = next((x for x in incidents(head, P, link, last, True) if not x.get('p')), None) if want else None
        if not x or PRIV.search(head) or (TODAY - D.date.fromisoformat(x['e'])).days > 30: continue
        if len(want) > 1 and want[0] == 'dashcam video' and want[1] == 'video from the area': want.pop(1)
        out.append(dict(k=x['k'], e=x['e'], t=x.get('t', ''), w=x.get('w', ''), a=want, u=link))
    keep = []
    for x in sorted(out, key=lambda x: x['e'], reverse=True):
        if not any(y['e'] == x['e'] and y['k'] == x['k'] for y in keep): keep.append(x)
    return keep

def main():
    A = sys.argv[1:]; kept = json.loads(KEPT.read_text()) if KEPT.exists() else dict(seen=[], items=[])
    if A[:1] == ['--files']: src = [(a.split('=')[0], Path(a.split('=', 1)[1]).read_text(errors='replace')) for a in A[1:]]
    else:
        years = [TODAY.year] + ([TODAY.year - 1] if TODAY.month == 1 else [])
        src = []
        for y in years: src.append((str(y), get(YEARLY.format(y)))); time.sleep(10)     # its rules ask for ten seconds between pages
        src += [('Q', get(QUINTEIST)), ('I', get(INQUINTE))]
    R = [r for n, raw in src if raw for r in (quinteist(raw) if n == 'Q' else inquinte(raw) if n == 'I' else yearly(raw, int(n)))]
    if not R: sys.exit('STOPPED: no police reports could be read. The live site was not changed.')
    new, live = 0, bool(kept['items']) and A[:1] != ['--files']
    for head, P, link, last in R:
        s = key(link.split('#')[0], head)
        if s in kept['seen']: continue
        kept['seen'].append(s); got = [dict(x, s=urllib.parse.urlsplit(link).netloc) for x in incidents(head, P, link, last, live)]; before = list(kept['items'])
        for x in got:
            old = next((o for o in before if same(o, x)), None)
            if old: before.remove(old); [old.setdefault(a, b) for a, b in x.items() if not x.get('p')]
            else: kept['items'].append(x); new += 1
        if not got: print('  no dated incident in:', head)
    cut = (TODAY - D.timedelta(days=365)).isoformat(); kept['items'] = sorted((x for x in kept['items'] if x['e'] >= cut), key=lambda x: (x['e'], x.get('k', '')), reverse=True)
    KEPT.write_text('{"seen": ' + json.dumps(kept['seen']) + ',\n "items": [\n' + ',\n'.join('  ' + json.dumps(x, ensure_ascii=False) for x in kept['items']) + '\n]}\n')
    N = {str(n): sum(1 for x in kept['items'] if x.get('p') and x['e'] >= (TODAY - D.timedelta(days=n)).isoformat()) for n in (7, 30, 365)}
    I = [{a: b for a, b in x.items() if a != 's'} for x in kept['items'] if not x.get('p')]
    if any(set(x) - set('kietwu') or re.search(r'year-old|\bhe\b|\bshe\b|charged|arrest', ' '.join(x.get(a, '') for a in 'kitw')) for x in I): sys.exit('STOPPED: report wording got into the output. The live site was not changed.')
    HELP = appeals(R)
    if any(re.search(r'year-old|charged|arrest', json.dumps({a: x[a] for a in 'kwa'})) for x in HELP): sys.exit('STOPPED: report wording got into the appeals. The live site was not changed.')
    print(len(HELP), 'open appeals:', '; '.join(f"{x['e']} {x['k']}" for x in HELP))
    OUT.write_text(json.dumps(dict(checked=TODAY.isoformat(), private=N, help=HELP, items=I), ensure_ascii=False, separators=(',', ':')))
    print(f'{new} new. {len(I)} listed and {N["365"]} counted only in the last 12 months. Newest: {I[0]["e"]} {I[0]["k"]}')

if __name__ == '__main__': main()
