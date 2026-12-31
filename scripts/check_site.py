"""The last gate before the site goes online. Any failure here stops the release, and the live site stays as it is. Run after make_pages.py."""
import datetime as D, json, re, subprocess as S, sys, tempfile
from pathlib import Path
P = Path(__file__).resolve().parent.parent / 'site'; bad = []; J = {}; TODAY = D.date.today().isoformat()
def need(ok, m):
    if not ok: bad.append(m)
for f in 'addr ask bins bus config crime days events help labels map near notices police politics sum today'.split():
    try: J[f] = json.loads((P / f'{f}.json').read_text())
    except Exception as x: bad.append(f'{f}.json: {x}')
if not bad:
    E = J['events']; KINDS = 'Music & shows|Seasonal & markets|Sports|Kids & family|Art & film|Classes & talks|Clubs & social|Food & drink|Health & outdoors|Community & causes|Pets & animals|Other'.split('|')
    need(len(J['addr']['a']) > 300, 'too few streets with addresses'); need(len(E['events']) >= 20, 'too few events')
    need(all(e['v'] in E['venues'] and e['when'] and all(re.fullmatch(r'\d{4}-\d\d-\d\d', w[0]) and re.fullmatch(r'(\d\d:\d\d)?', w[1]) for w in e['when']) for e in E['events']), 'an event is missing its place or date')
    odd = {e['cat'] for e in E['events']} - set(KINDS); need(not odd, f'an event has an unknown kind: {odd}'); need(len({e['id'] for e in E['events']}) == len(E['events']), 'two events share an id')
    need(all(re.match(r'https?://', e['link']) for e in E['events']), 'an event has a bad link')
    need(len(J["politics"]["council"]) == 14 and J['politics']['votes'], 'council is incomplete'); need(len(J['bus']['pats']) >= 2 and len(J['bus']['stops']) >= 15 and J['bus']['end'] >= TODAY, 'the bus timetable is incomplete')
    H = [x for t in J['help']['t'] for x in t['s']]; need(len(J['help']['t']) == 8 and all(t['s'] for t in J['help']['t']) and all(x['call'] or x['web'] for x in H), 'a Community Support topic is empty')
    need(all(re.fullmatch(r'\d{3}|1?\d{10}(,\d+)?', n) and n.split(',')[0][-4:] in re.sub(r'\D', '', l) for x in H for l, n in x['call']), 'a Community Support phone number does not match its button')
    src = (P.parent / 'worker/events.js').read_text(); hh = (P / 'index.html').read_text(); opts = re.findall(r'<option>([^<]+)</option>', re.search(r'<select id="ae_w">.*?</select>', hh, re.S)[0]); need(all(f"'{o}'" in src for o in opts) and all(f"'{k}'" in src and f'<option>{k.replace("&", "&amp;")}</option>' in hh for k in KINDS), 'the towns or kinds do not match between the form and its server')
    need(len(J['police']['items']) >= 10, 'too few police reports'); txt = ' '.join(str(x.get(k, '')) for x in J['police']['items'] for k in 'kitw'); need(not re.search(r'year-old|charged|arrest', txt), 'police wording got through')
h = (P / 'index.html').read_text(); need(len(h) > 150000 and all(f'id="{i}"' in h for i in ('nh', 'nb', 'ne', 'np', 'ny', 'nz')), 'the page is incomplete'); need('claude:search' not in h, 'draft-only text is still in the page')
for f in ('leaflet.js', 'leaflet.css', 'favicon.svg', 'privacy/index.html', '404.html'): need((P / f).exists(), f'missing file {f}')
PG = json.loads(re.search(r'id="pages">(.*?)</script>', h, re.S)[1]); xml = (P / 'sitemap.xml').read_text(); SITE = re.search(r'<loc>(https://[^/<]+)', xml)[1]
for k, v in PG.items():
    t = (P / v[0].strip('/') / 'index.html').read_text(); u = SITE + v[0]; need(f'<link rel="canonical" href="{u}">' in t and f'<loc>{u}</loc>' in xml and 'noindex' not in t.split('</head>')[0], f'the {k} page is not ready for search engines')
need('Disallow' not in (P / 'robots.txt').read_text(), 'robots.txt turns search engines away')
for i, s in enumerate(re.findall(r'<script>(.*?)</script>', re.sub(r'<style>.*?</style>', '', h, flags=re.S), re.S)):
    with tempfile.NamedTemporaryFile('w', suffix='.js') as t:
        t.write(s); t.flush(); r = S.run(['node', '--check', t.name], capture_output=True, text=True); need(r.returncode == 0, f'script {i} has an error: ' + r.stderr[-300:])
print('\n'.join('STOPPED: ' + b for b in bad) or 'All checks passed'); sys.exit(bool(bad))
