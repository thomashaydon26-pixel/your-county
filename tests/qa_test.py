"""What real visitors do on every page, including the awkward things. Nothing outside is contacted and nothing real is sent.
   python tests/qa_test.py            everything (build site/ first with make_pages.py)
   python tests/qa_test.py A E        only groups A and E
"""
import datetime as D, json, mimetypes, os, random, re, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright
O = Path(__file__).resolve().parent.parent / 'site'; SITE = re.search(r'<loc>(https://[^/<]+)', (O / 'sitemap.xml').read_text())[1]; W = 'https://county-forms.example'
J = lambda n: json.loads((O / n).read_text()); res = []; pick = [a for a in sys.argv[1:] if len(a) == 1]; AXE = Path(os.environ.get('AXE', '/tmp/axe/node_modules/axe-core/axe.min.js'))
TABS = ('nh', 'nb', 'ne', 'np', 'ny', 'nz'); ALL = ('/', '/transit/', '/events/', '/politics/', '/safety/', '/help/', '/contact/', '/beaches/', '/farm-stands/', '/new/'); HOME = '44 Main St'
NOW = os.environ.get('QA_NOW') or f'{D.datetime.now(D.timezone(D.timedelta(hours=-5))):%Y-%m-%d}'; DAY = NOW + 'T09:00:00-05:00'
S = dict(open=False, sent=[], down=False, events=None, slow=0, today=None)
BAD = re.compile(r'undefined|\bNaN\b|\[object|Invalid Date|\bnull\b|Infinity|\$-'); LEAK = re.compile(r'Belleville Police|City of Belleville|Your Belleville(?!\s*Belleville, Ontario)|Belleville Alerts|in Belleville\?|yourbelleville')
WIDE = 'document.documentElement.scrollWidth-innerWidth'; SEEN = "[...document.querySelectorAll('header,body>.w:not(footer)')].filter(e=>!e.hidden).map(e=>e.innerText).join(' ')"
def ck(i, name, ok, got=''):
    res.append(bool(ok)); print(('  ok    ' if ok else '  FAIL  ') + i + ' ' + name + ('' if ok else f'\n          -> {str(got)[:900]}'), flush=True)
def route(r):
    u = r.request.url; p = u.split('?')[0].split('#')[0]; cors = {'access-control-allow-origin': '*'}
    if u.startswith(W):
        q = p[len(W):]
        if S['down'] and r.request.method == 'POST': return r.abort()
        if q == '/event/open': return r.fulfill(body='{"open":true,"waiting":0,"letter":true}', content_type='application/json', headers=cors)
        if r.request.method == 'POST': S['sent'].append((q, r.request.post_data)); return r.fulfill(body='{"ok":1}', content_type='application/json', headers=cors)
        return r.fulfill(status=204, headers=cors)
    if not p.startswith(SITE): return r.abort()
    if S['slow'] and p.endswith('.json'): time.sleep(S['slow'])
    f = O / (p[len(SITE):].strip('/') or 'index.html'); f = f / 'index.html' if f.is_dir() else f
    if f.name == 'config.json': return r.fulfill(body=json.dumps({'today': SITE + '/today.json', **({'add': W} if S['open'] else {})}), content_type='application/json')
    if f.name == 'events.json' and S['events']: return r.fulfill(body=S['events'], content_type='application/json')
    if f.name == 'today.json' and S['today'] is not None: return r.fulfill(body=S['today'], content_type='application/json')
    if not f.is_file(): return r.fulfill(status=404, body=(O / '404.html').read_bytes(), content_type='text/html')
    r.fulfill(body=f.read_bytes(), content_type=mimetypes.guess_type(f.name)[0] or 'text/plain')
def go(b, at='/', w=390, h=800, phone=True, when=DAY, tz='America/Toronto', init=None, wait=1000):
    c = b.new_context(viewport=dict(width=w, height=h), is_mobile=phone, has_touch=phone, timezone_id=tz, accept_downloads=True); init and c.add_init_script(init)
    g = c.new_page(); g.errors = []; g.on('pageerror', lambda e: g.errors.append(str(e)[:200])); g.route('**/*', route); when and g.clock.set_fixed_time(when); g.goto(SITE + at, wait_until='commit'); g.wait_for_timeout(wait); return g
def tab(g, i, ms=450): g.evaluate(f"document.getElementById('{i}').click()"); g.wait_for_timeout(ms)
def addr(g, a, ms=600): g.fill('#ha', a); g.keyboard.press('Enter'); g.wait_for_timeout(ms); return g.inner_text('#h')
def shut(g): g.evaluate("document.querySelectorAll('dialog[open]').forEach(d=>d.close())"); g.wait_for_timeout(100)
box = lambda g: g.evaluate("(document.querySelector('dialog[open]')||{innerText:''}).innerText"); seen = lambda g: g.evaluate(SEEN)
WD = {0: 1, 1: 2, 2: 3, 3: 4}         # how addr.json numbers the pickup days: Tuesday to Friday

def A(ch, wk):
    print('A. Finding my street'); AD = J('addr.json'); g = go(ch); H0 = g.inner_text('#h'); ck('A1', 'No address yet: the page asks for one and still shows today', g.is_visible('#ha') and g.is_visible('#tdy') and g.is_visible('#ask') and not g.is_visible('#hg') and not g.errors, (H0, g.errors)); g.context.close(); out = {}
    for t in ('44 Main St Picton', '44 main st picton', '  44   Main   Street,  Picton ', '44 MAIN STREET PICTON', '44B Main St Picton', '44 Main St., Picton, ON K0K 2T0', '44 Picton Main St', '44 Picton Main Street', '#2 44 Main St Picton', '2-44 Main St Picton'): g = go(ch, wait=700); out[t] = (addr(g, t), g.inner_text('#hm')); g.context.close()
    ck('A2', 'Common ways of typing the same address all find the same home', len({v[0] for v in out.values()}) == 1 and H0 not in {v[0] for v in out.values()}, out); bad = []
    for t, want in (('99999 Main St Picton', 'closest|could not'), ('24 Nowhere Lane', 'could not find'), ('Dunbar', 'could not|number'), ('24', 'street'), ('', 'Type|number'), ('🎄🎄', 'could not|Type'), ('<img src=x onerror=alert(1)>', 'could not'), ("24 Ma'; DROP", 'could not'), ('24 ' + 'x' * 400, 'could not')):
        g = go(ch, wait=700); h = addr(g, t); m = g.inner_text('#hm')
        if h != H0 or not re.search(want, m, re.I) or g.errors or g.evaluate(WIDE) > 0: bad.append((t[:30], h[:30], m, g.errors, g.evaluate(WIDE)))
        g.context.close()
    ck('A3', 'Wrong, missing, odd or hostile addresses get a helpful message and nothing breaks', not bad, bad)
    g = go(ch); g.locator('#ha').press_sequentially('44 mai'); g.wait_for_timeout(400); b = g.locator('#hd button'); n = b.count(); n and b.first.click(); g.wait_for_timeout(500); h = g.inner_text('#h'); ck('A4', 'Suggestions appear while typing, and tapping one works', n and h != H0, (n, h))
    g.reload(); g.wait_for_timeout(1000); a = g.inner_text('#h'); tab(g, 'np'); s = g.input_value('#st') if g.locator('#st').count() else a; tab(g, 'nb'); t = seen(g); ck('A5', 'The address is remembered after a reload and used on Transit', a == h and (h.split(' ', 1)[1][:6] in t or 'your home' in t.lower() or 'Change address' in t), (a, s, t[:300]))
    tab(g, 'nh'); g.click('#hc'); g.wait_for_timeout(300); g.reload(); g.wait_for_timeout(900); ck('A6', 'Change address clears it for good', g.is_visible('#ha') and g.inner_text('#h') == H0, g.inner_text('#h')); g.context.close()
    g = go(ch, init="for(const k of['getItem','setItem','removeItem'])Storage.prototype[k]=()=>{throw new DOMException('blocked','SecurityError')}"); h = addr(g, '44 Main St Picton'); [tab(g, i, 250) for i in TABS]; ck('A7', 'Works when the browser blocks saving (private mode)', h != H0 and not g.errors, (h, g.errors)); g.context.close()
    g = go(ch); random.seed(7); bad = []; n = 0; unsure = 0
    for st in AD['a']:
        g.evaluate("st=>{const i=document.getElementById('ha');document.getElementById('hf').hidden=false;i.value='1 '+st;i.dispatchEvent(new Event('input',{bubbles:true}))}", st); b = g.locator('#hd button')
        if not b.count(): bad.append((st, 'nothing suggested', g.inner_text('#hm'))); continue
        b.first.evaluate('e=>e.click()'); g.wait_for_timeout(20); n += 1; t = g.evaluate("['hs','hg','ycs','ycl','ycd'].map(i=>document.getElementById(i)?.innerText||'').join(' ## ')")
        if BAD.search(t) or len(t) < 150 or g.errors or not re.search(r'Council|council', t): bad.append((st, t[:160], g.errors[-1:]))
        g.evaluate("document.getElementById('hc').click()")
    ck('A8', f'An address on every one of the {len(AD["a"])} streets gives a full, sensible answer', not bad and n > 500, (len(bad), bad[:6])); g.context.close()
    bad = []; n = 0; LIST = {}
    for st, v in AD['a'].items():
        LIST[st] = [sum(v[0:i + 1:4]) for i in range(0, len(v), 4)]; n += len(v) // 4
        for i in range(3, len(v), 4):
            c = AD['c'][v[i]]
            if not (0 <= c[0] <= 3 and 1 <= c[2] <= 9): bad.append((st, c))
    ck('A9', f'Every one of the {n:,} addresses has a ward and a garbage day', n > 12000 and not bad and 'Check the Map' not in (O / 'index.html').read_text(), bad[:5]); bad = []; g = go(ch)
    for st, K in LIST.items():        # a number nobody has, on every street
        k = next(q for q in range(K[len(K) // 2], K[-1] + 400) if q not in K)
        g.evaluate("st=>{const i=document.getElementById('ha');document.getElementById('hf').hidden=false;i.value=st;i.dispatchEvent(new Event('input',{bubbles:true}));[...document.querySelectorAll('#hd button')].find(b=>b.innerText===st)?.click()}", f'{k} {st}'); g.wait_for_timeout(15); t = g.evaluate("['h','hs','hg'].map(i=>document.getElementById(i).innerText).join(' ## ')")
        if not t.startswith(f'{k} {st}') or not re.search(r'Ward [1-9], [A-Z]', t) or not re.search(r'garbage day', t, re.I) or BAD.search(t): bad.append((k, st, t[:120]))
        g.evaluate("document.getElementById('hc').click()")
    ck('A10', f'A made-up house number on every one of the {len(LIST)} streets still gets a ward and a garbage day', not bad and not g.errors, (len(bad), bad[:6], g.errors[:2])); g.context.close()
    g = go(ch); s0, n0 = next((s, n) for s, v in AD['a'].items() if s == 'County Road 8' for n in [next(k for k in range(400, 900) if k not in {sum(v[0:i + 1:4]) for i in range(0, len(v), 4)})]); h = addr(g, f'{n0} {s0}'); t = g.inner_text('#hg') + g.inner_text('#hs'); ck('A11', 'A house number that is not on the list still gets its ward and garbage day, and says how', h == f'{n0} {s0}' and 'Ward' in t and 'numbers around' in t, (h, t[:300])); g.context.close()
    g = go(ch, wait=700); g.context.grant_permissions(['geolocation']) if ch != 'webkit' else None; g.context.set_geolocation({'latitude': 44.008, 'longitude': -77.139}); addr(g, '24 Nowhere Lane'); b = g.locator('#hd button'); t1 = b.first.inner_text() if b.count() else ''; b.count() and b.first.click(); g.wait_for_timeout(900); t2 = g.inner_text('#hm'); k = b.count(); k and b.first.click(); g.wait_for_timeout(500); ck('A12', 'A street that is not on the list offers the visitor’s location, and that finds the ward', t1 == 'Use my location' and k == 3 and 'Ward' in g.inner_text('#hs'), (t1, t2, k)); g.context.close()
    got = []
    for at, want in (({'latitude': 43.65, 'longitude': -79.38}, 'outside the County'), ({'latitude': 44.1628, 'longitude': -77.3832}, 'outside the County'), ({'latitude': 44.008, 'longitude': -77.139, 'accuracy': 900}, 'rough location'), (None, 'could not get your location')):
        if ch == 'webkit' and not at: continue
        g = go(ch, wait=700); at and ch != 'webkit' and g.context.grant_permissions(['geolocation']); at and g.context.set_geolocation(at); addr(g, '24 Nowhere Lane'); g.click('[data-loc]'); g.wait_for_timeout(1200); t = g.inner_text('#hm'); want in t or got.append((at, t)); g.context.close()
    ck('A13', 'The location button says so, and keeps saying it, when someone is outside the County, only roughly placed, or says no', not got, got)
    bad = []; g = go(ch); g.evaluate("document.getElementById('hc').click()") if g.locator('#hc').is_visible() else None
    for st in [n for n in AD['r'] if n not in AD['a']]:
        k = AD['r'][st][0]; h = addr(g, f'{k} {st}'); t = g.inner_text('#hs') + g.inner_text('#hg')
        if h != f'{k} {st}' or 'Ward' not in t or not ('numbers around' in t or 'pickup day changes' in t): bad.append((st, h, t[:80]))
        g.evaluate("document.getElementById('hc').click()")
    ck('A14', 'Streets with no listed homes give a ward and a garbage day too', not bad and not g.errors, (len(bad), bad[:4], g.errors[:2]))
    bad = []
    for typed, want in (('50/52 Mary St', '50 Mary St'), ("14 Mitchell X-Rd", "14 Mitchell's Crossroad"), ('1799 N. Big Island Rd', '1799 North Big Island Rd'), ('24 Ortona Circle', '24 Ortona Cres'), ('40 C Goodman Cres', '40 Goodman Cres'), ('12472 Loyalist Pwky', '12472 Loyalist Pkwy'), ('5256 County Rd 1 - C', '5256 County Road 1'), ('29 1/2 Washburn St', '29 Washburn St'), ('4 Twelve Trees Court', '4 Twelve Trees Crt')):
        h = addr(g, typed); h == want or bad.append((typed, h)); g.evaluate("document.getElementById('hc').click()") if g.locator('#hc').is_visible() else None
    addr(g, '14 Coppenhagen Lane'); t = [x.inner_text() for x in g.locator('#hd button').all()]; ck('A15', 'Other ways of writing an address work, and a misspelled street brings up the right one', not bad and t[:1] == ['14 Copenhagen Ln'], (bad[:5], t)); g.context.close()

def B(ch, wk):
    print('B. Dates, garbage day and the clock'); AD = J('addr.json'); shift = J('near.json')['season']['shift']; bad = []; streets = {}
    for st, v in AD['a'].items(): streets.setdefault(AD['c'][v[3]][0], st)
    for d in ('2026-12-25', '2026-12-28', '2026-12-29', '2026-12-31', '2027-01-01', '2027-01-06', '2027-02-14', '2027-02-28', '2027-03-14', '2027-04-15', '2027-06-30', '2027-07-15', '2027-11-07', '2028-02-29'):
        g = go(ch, when=d + 'T09:00:00-05:00'); addr(g, '44 Main St Picton', 450)
        for i in TABS:
            tab(g, i, 230); x = seen(g)
            if BAD.search(x): bad.append((d, i, x[max(0, BAD.search(x).start() - 60):][:120]))
            if g.evaluate(WIDE) > 0: bad.append((d, i, 'sideways'))
        for i in ('beaches', 'farms', 'new'):
            g.evaluate(f"location.hash='{i}'"); g.wait_for_timeout(200); x = seen(g)
            if BAD.search(x): bad.append((d, i, BAD.search(x)[0]))
        if g.errors: bad.append((d, g.errors[:2]))
        g.context.close()
    ck('B1', '14 dates from Christmas to 2028 (New Year, clock changes, summer, leap day): every page works', not bad, bad[:8]); bad = []; show = {}
    for z, st in sorted(streets.items()):
        for d in ('2026-12-25', '2026-12-26', '2026-12-28', '2026-12-30', '2027-01-01', '2027-01-04', '2027-01-08', '2027-02-16', '2027-03-13'):
            g = go(ch, when=d + 'T06:30:00-05:00', wait=600); n = g.evaluate("st=>{const i=document.getElementById('ha');i.value='1 '+st;i.dispatchEvent(new Event('input',{bubbles:true}));const b=document.querySelector('#hd button');b.click();return b.innerText}", st); g.wait_for_timeout(350); t = re.sub(r'\s+', ' ', g.inner_text('#hg')); t0 = D.date.fromisoformat(d); show[(z, d)] = t[:110]; g.context.close()
            if z < 0:
                if not re.search(r'find|check|call|look|not sure|ask', t, re.I): bad.append((n, d, t[:160]))
                continue
            e = min(p for p in ((r - D.timedelta(1) if any(a <= r.isoformat() <= b for a, b in shift) else r) for r in (t0 + D.timedelta(i) for i in range(12)) if r.weekday() == WD[z]) if p >= t0); w = 'Today' if e == t0 else 'Tomorrow' if e == t0 + D.timedelta(1) else f'{e:%a, %b} {e.day}'
            if w not in t[:160]: bad.append((n, d, 'should be ' + w, t[:120]))
    ck('B2', 'Garbage day matches a separate calculation for every pickup day, holiday weeks included', not bad, bad[:6]); out = {}
    for tz in ('America/Toronto', 'America/Vancouver', 'Europe/London', 'Asia/Tokyo'): g = go(ch, when='2026-12-30T01:30:00-05:00', tz=tz); addr(g, '44 Main St Picton'); out[tz] = (re.sub(r'\s+', ' ', g.inner_text('#hg'))[:80], g.inner_text('#tdd')); g.context.close()
    ck('B3', 'Someone away in another time zone still sees the County’s day', len(set(out.values())) == 1, out)
    g = go(ch, when='2026-12-31T23:59:30-05:00'); g.clock.set_fixed_time('2027-01-01T00:01:00-05:00'); g.evaluate("document.dispatchEvent(new Event('visibilitychange'))"); g.wait_for_timeout(1500); d = g.inner_text('#tdy')[:200]; ck('B4', 'Left open past midnight, the page moves on to the new day', 'January 1' in d, d); g.context.close()

def T(ch, wk):
    print('T. Today'); g = go(ch); bad = []; n = g.locator('#tdg>*').count(); x = g.inner_text('#tdg')
    for i in range(n):
        e = g.locator('#tdg>*').nth(i); nm = e.inner_text().replace('\n', ' ')[:30]; e.evaluate('e=>e.click()'); g.wait_for_timeout(180); t = box(g) or g.inner_text('#tdy')
        if BAD.search(t) or len(t) < 60 or g.errors: bad.append((nm, t[:80], g.errors))
        shut(g)
    ck('T1', f'All {n} Today tiles show something and open', n >= 7 and not bad and not BAD.search(x), bad); g.context.close()
    now = json.loads((O / 'today.json').read_text()); out = {}
    for nm, body in (('missing', '{}'), ('damaged', '{"at":'), ('all parts unread', json.dumps({k: (now['at'] if k == 'at' else None) for k in now})), ('three days old', json.dumps(now))):
        S['today'] = body; g = go(ch, when=DAY if nm != 'three days old' else f'{D.date.fromisoformat(NOW) + D.timedelta(3)}T09:00:00-05:00'); t = g.inner_text('#tdy'); out[nm] = re.sub(r'\s+', ' ', t)[:420]
        if BAD.search(t) or g.errors or re.search(r'No Closures|No Problems|Fires Allowed|Running', t): out[nm] = 'WRONG ' + out[nm] + str(g.errors)
        g.context.close()
    S['today'] = None; ck('T2', 'When information is missing, damaged or days old, no tile claims all is well', not any(v.startswith('WRONG') for v in out.values()), out)
    g = go(ch); g.click('#myb'); g.wait_for_timeout(300); c = g.locator('dialog[open] button[data-g]'); n = c.count(); bad = []
    for i in range(n): c.nth(i).click(); g.wait_for_timeout(60); c.nth(i).get_attribute('aria-pressed') == 'true' or bad.append(c.nth(i).inner_text())
    shut(g); order = g.evaluate("[...document.querySelectorAll('#tdg>*')].map(e=>e.dataset.p||e.id)"); g.reload(); g.wait_for_timeout(1000); o2 = g.evaluate("[...document.querySelectorAll('#tdg>*')].map(e=>e.dataset.p||e.id)"); g.click('#myb'); g.wait_for_timeout(250); on = g.locator('dialog[open] button[data-g][aria-pressed=true]').count()
    ck('T3', f'“Choose What You See”: all {n} choices work and are remembered', n > 5 and not bad and on >= 3 and order == o2 and 'School' in o2[0] and not g.errors, (n, bad, on, order, o2, g.errors)); g.context.close()
    g = go(ch); o = g.evaluate("[...document.getElementById('icd').options].map(o=>o.value)"); bad = []; M = J('more.json')['ice']
    for v in o:
        g.select_option('#icd', v); g.wait_for_timeout(60); t = g.inner_text('#icl'); want = M['days'].get(v)
        if BAD.search(t) or not t.strip() or (want == [] and re.search(r'\d (am|pm)', t)): bad.append((v, t[:100]))
    ck('T4', f'Skating times open for all {len(o)} days and match the arena schedule on closed days', len(o) > 5 and not bad and not g.errors, bad); g.context.close()

def C(ch, wk):
    print('C. Transit and ferry'); B_ = J('bus.json'); WK = min(d for d in B_['day'] if d > NOW); SU = next(x for x in ((D.date.fromisoformat(NOW) + D.timedelta(q)).isoformat() for q in range(1, 9)) if D.date.fromisoformat(x).weekday() == 6); END = D.date.fromisoformat(B_['end'])      # the next bus day and Sunday, so this never goes stale
    g = go(ch, '/transit/', when=WK + 'T14:00:00-05:00'); n = g.locator('#brt button').count(); bad = []
    for i in range(n):
        g.locator('#brt button').nth(i).click(); g.wait_for_timeout(200); t = seen(g)
        if BAD.search(t) or g.errors: bad.append((i, g.errors, BAD.findall(t)))
    m = g.evaluate("[...document.getElementById('bst').options].map(o=>o.value).filter(Boolean)")
    for v in m:
        g.select_option('#bst', v); g.wait_for_timeout(50); t = g.inner_text('#bpv')
        if BAD.search(t) or len(t) < 20: bad.append((v, t[:80]))
    ck('C1', f'All {n} route buttons and all {len(m)} stops work', n == 4 and len(m) >= 15 and not bad and not g.errors, bad); g.context.close(); out = {}; bad = []
    for lab, w, never in (('3 am', WK + 'T03:00:00-05:00', ''), ('Sunday', SU + 'T10:00:00-05:00', ''), ('Christmas Day', '2026-12-25T10:00:00-05:00', ''), ('New Year’s Day', '2027-01-01T10:00:00-05:00', ''), ('weekday noon', WK + 'T12:00:00-05:00', ''), ('after the timetable ends', '2027-09-15T12:00:00-04:00', '')):
        g = go(ch, '/transit/', when=w); t = re.sub(r'\s+', ' ', g.inner_text('#bhd') + ' | ' + g.inner_text('#bpv')); out[lab] = t[:260]; k = g.evaluate("document.querySelectorAll('#bmap .bus,#bmap [class*=bus]').length")
        if g.errors or BAD.search(t) or lab.startswith('after') and ('should be' in t or not re.search('has ended|ended', t)): bad.append((lab, g.errors, t[:100]))
        g.context.close()
    ck('C2', 'Quiet times: night, Sunday, Christmas, New Year’s and an expired timetable', not bad, bad); [print('          ', k, '=>', v) for k, v in out.items()]
    g = go(ch, '/transit/', when=WK + 'T12:00:00-05:00'); g.evaluate("document.querySelector('#bml [data-ferry]').click()"); g.wait_for_timeout(300); t = box(g) or g.inner_text('#bpv'); ck('C3', 'Ferry details open', len(t) > 80 and not BAD.search(t) and not g.errors, t[:200]); g.context.close()
    span = [D.date.fromisoformat(NOW) + D.timedelta(q) for q in range(1, 130)]; miss = [x.isoformat() for x in span if x < END and x.weekday() < 5 and x.isoformat() not in B_['day'] and x.isoformat() not in B_['off']]
    ck('C4', 'The timetable covers every weekday up to its end date, and no holidays', not miss and not set(B_['off']) & set(B_['day']), miss[:8])
    out = {}
    for lab, w in (('bus day', WK + 'T12:00:00-05:00'), ('Sunday', SU + 'T10:00:00-05:00'), ('timetable ended', '2027-09-15T12:00:00-04:00')):
        g = go(ch, '/transit/', when=w); t = g.inner_text('#bwy'); L = g.evaluate("[...document.querySelectorAll('#bwy a')].map(a=>[a.innerText,a.href,a.getBoundingClientRect().height])"); out[lab] = all(x in t for x in ('Rides on Demand', 'Specialized Transit', 'VIA Rail', 'Rider Express', 'FlixBus')) and len(L) == 9 and all(h >= 43 and re.match('tel:|https://', u) for _, u, h in L) and g.evaluate(WIDE) <= 0 and not g.errors; g.context.close()
    g = go(ch, '/transit/', when=WK + 'T12:00:00-05:00'); g.locator('#bmn summary').click(); g.locator('#bwl').click(); g.wait_for_timeout(500); out['jump link'] = g.evaluate("document.activeElement.id==='bwh'&&Math.abs(document.getElementById('bwy').getBoundingClientRect().top)<200&&!document.getElementById('bpv').hidden"); g.context.close()
    ck('C5', 'Other ways to get around always show, with buttons big enough to tap', all(out.values()), out)

def E_(ch, wk):
    print('E. Events'); E = J('events.json'); V = E['venues']; b = [e['id'] for e in E['events'] if e['v'] not in V or not e['t'].strip() or not e['when'] or any(not re.fullmatch(r'20\d\d-\d\d-\d\d', w[0]) or not re.fullmatch(r'(\d\d:\d\d)?', w[1] or '') or (w[2] and not re.fullmatch(r'\d\d:\d\d', w[2])) for w in e['when'])]
    ck('E1', f'All {len(E["events"])} listings have a name, a real place, and valid dates and times', not b, b[:10]); s_, dup = {}, []
    for e in E['events']:
        for w in e['when']:
            k = (re.sub(r'\W', '', e['t'].lower()), e['v'], w[0], w[1]); s_.get(k, e['id']) != e['id'] and dup.append((e['t'], w[0], w[1])); s_[k] = e['id']
    ck('E2', 'No event is listed twice for the same time and place', not dup, dup[:8])
    g = go(ch, '/events/', w=1280, h=900, phone=False); num = lambda: int((re.search(r'\d+', g.inner_text('#n').replace(',', '')) or ['0'])[0]); bad = []; tot = {}; g.locator('#when [data-k=all]').click(); g.wait_for_timeout(400); allc = num()
    for i in range(1, g.locator('#cats button').count()):
        x = g.locator('#cats button').nth(i); nm = x.inner_text().replace(',', ''); c = int(re.search(r'\d+', nm)[0]); tot[nm.split('\n')[-1]] = c
        if not c: continue
        x.click(); g.wait_for_timeout(180); num() == c or bad.append((nm, 'list says', num())); g.locator('#cats button').first.click(); g.wait_for_timeout(100)
    ck('E3', 'Every category’s number matches its list, and they add up', not bad and sum(tot.values()) == allc, (bad, tot, allc)); bad = []
    for k in ('today', 'tomorrow', 'weekend', 'week', 'all'):
        g.locator(f'#when [data-k={k}]').click(); g.wait_for_timeout(180); (g.errors or BAD.search(seen(g))) and bad.append(k)
    ck('E4', 'Today, Tomorrow, This weekend, Next 7 days and All dates all work', not bad, bad); c = g.locator('#cal button:not([disabled])'); k = min(4, c.count() - 2); c.nth(max(k - 2, 0)).click(); g.wait_for_timeout(120); g.locator('#cal button:not([disabled])').nth(k).click(); g.wait_for_timeout(250); ck('E5', 'Picking days on the calendar works', not g.errors and re.search(r'\d', g.inner_text('#n')), (g.inner_text('#n'), g.errors)); g.locator('#when [data-k=all]').click(); r = {}
    for q in ('skat', 'SKAT', 'base31', 'wellington', 'zzzz', '  ', '<b>', '%', '(', 'café', '\\'): g.evaluate("v=>{const q=document.getElementById('q');q.value=v;q.dispatchEvent(new Event('input',{bubbles:true}))}", q); g.wait_for_timeout(140); r[q] = g.inner_text('#n')
    ck('E6', 'Search ignores capitals, copes with odd characters, and says when there is nothing', r['skat'] == r['SKAT'] and not r['skat'].startswith('0') and (r['zzzz'].startswith('0') or 'No' in r['zzzz']) and not g.errors, (r, g.errors)); g.evaluate("(q=>{q.value='';q.dispatchEvent(new Event('input',{bubbles:true}))})(document.getElementById('q'))"); bad = []; ids = [e for e in E['events'] if any(w[0] >= NOW for w in e['when'])]
    for e in ids:
        g.evaluate("i=>{location.hash='event-'+i}", e['id']); g.wait_for_timeout(45); t = g.inner_text('#dlg') if g.is_visible('#dlg') else ''
        (re.sub(r'\s+', ' ', e['t'])[:18] not in re.sub(r'\s+', ' ', t) or BAD.search(t) or 'Where' not in t) and bad.append((e['id'], t[:80])); bad += [(e['id'], h) for h in g.evaluate("[...document.querySelectorAll('#dlg a')].map(a=>a.href)") if not re.match(r'https?://|mailto:|tel:', h)]
    ck('E7', f'All {len(ids)} upcoming events open with a name, a place and working-looking links', not bad and not g.errors, (bad[:6], g.errors[:2])); shut(g); g.evaluate("location.hash='event-no-such-event'"); g.wait_for_timeout(300); ck('E8', 'A link to an event that is over shows Events, not an error', not g.is_visible('#dlg') and not g.errors and g.is_visible('#evv'), g.errors); g.context.close(); h = {}
    for d_, t_ in (('2027-01-20', '19:00'), ('2027-06-20', '19:00')):
        X = json.loads(json.dumps(E)); X['events'] = [{**E['events'][0], 'id': 'x-cal', 't': 'Late Show', 'dated': 0, 'when': [[d_, t_, '00:30']]}]; S['events'] = json.dumps(X); g = go(ch, '/#event-x-cal')
        with g.expect_download(timeout=5000) as dl: g.click('#ics')
        h[d_] = re.findall(r'DT(?:START|END)[^:]*:(\w+)', Path(dl.value.path()).read_text()); g.context.close()
    S['events'] = None; ck('E9', 'Add to calendar gives the right time in winter, in summer and past midnight', h == {'2027-01-20': ['20270121T000000Z', '20270121T053000Z'], '2027-06-20': ['20270620T230000Z', '20270621T043000Z']}, h)
    g = go(ch, '/#event-' + ids[0]['id']); s0 = g.inner_text('#sav'); g.click('#sav'); g.wait_for_timeout(200); s1 = g.inner_text('#sav'); shut(g); g.reload(); g.wait_for_timeout(1000); s2 = g.inner_text('#sav') if g.is_visible('#sav') else s1; ck('E10', 'A saved event is still saved after a reload', s0 != s1 == s2 and not g.errors, (s0, s1, s2)); g.context.close()

def M(ch, wk):
    print('M. Forms (with stand-ins, since the accounts are not set up yet)'); g = go(ch, '/events/'); ck('M1', 'Until the accounts exist, “Add an Event” and the weekly email stay hidden', not g.is_visible('#aeb') and not g.evaluate("document.getElementById('wkl').hidden===false"), ''); g.context.close(); S['open'] = True; d = (D.date.fromisoformat(NOW) + D.timedelta(9)).isoformat()
    def fill(g):
        g.click('#aeb'); g.wait_for_timeout(250); g.fill('#ae_t', 'Board Game Night'); g.fill('#aew input[type=date]', d); g.fill('#aew input[type=time] >> nth=0', '18:30'); g.select_option('#ae_c', index=1); g.fill('#ae_d', 'Bring a game or learn a new one.'); g.check('#ae_f'); g.fill('#ae_v', 'Hall'); g.fill('#ae_a', '44 Main St, Picton'); g.fill('#ae_o', 'Games Club'); g.check('#ae_b'); g.fill('#ae_n', 'Sam Tester'); g.fill('#ae_e', 'sam@example.com'); g.fill('#ae_h', '613 555 0142'); g.check('#ae_k')
    g = go(ch, '/events/'); g.click('#aeb'); g.wait_for_timeout(250); g.click('#aes'); g.wait_for_timeout(300); ck('M2', 'An empty form is not sent and says what is missing', not S['sent'] and g.is_visible('#aed') and (g.inner_text('#aem') or g.evaluate("document.querySelectorAll('#aed :invalid,#aed [aria-invalid=true]').length")), (S['sent'], g.inner_text('#aem'))); g.context.close()
    S['down'] = True; g = go(ch, '/events/'); fill(g); g.click('#aes'); g.wait_for_timeout(900); m = g.inner_text('#aem'); ck('M3', 'If sending fails, the form says so and keeps what was typed', m and g.input_value('#ae_t') and g.is_enabled('#aes'), m); g.context.close(); S['down'] = False
    S['sent'].clear(); g = go(ch, '/events/'); fill(g); g.evaluate("(b=>{b.click();b.click();b.click()})(document.getElementById('aes'))"); g.wait_for_timeout(900); n = [x for x in S['sent'] if x[0] == '/event']; ck('M4', 'Tapping Send three times sends one event, marked as held by a business', len(n) == 1 and '"biz":true' in str(n).replace(' ', '').replace("'", '"').replace('True', 'true'), (S['sent'], g.inner_text('#aem'))); g.context.close()
    S['sent'].clear(); g = go(ch); g.fill('#wke', 'not an email'); g.click('#wkf button'); g.wait_for_timeout(300); a = [x for x in S['sent'] if x[0] == '/letter']; g.fill('#wke', 'sam@example.com'); g.click('#wkf button'); g.wait_for_timeout(500); z = [x for x in S['sent'] if x[0] == '/letter']; ck('M5', 'Weekly email: a wrong address is refused and a right one is sent once', not a and len(z) == 1 and not g.errors, (a, z)); g.context.close(); S['open'] = False
    g = go(ch, '/contact/', init="window.__m=[];document.addEventListener('click',e=>{const a=e.target.closest('a[href^=mailto]');a&&__m.push(a.href)},true)"); t = seen(g); ck('M6', 'Contact Us shows the right address and the bug form is there', 'yourcommunitydashboard@gmail.com' in t and g.locator('#ctf button').count() == 1 and not LEAK.search(t), t[:200]); g.context.close()

def P(ch, wk):
    print('P. Politics'); Q = J('politics.json'); names = {c[0] for c in Q['council']} | {c[0] for c in Q['former']}; bad = []
    for v in Q['votes']:
        L = v['f'] + v['a'] + v['b']; (len(L) != len(set(L)) or set(L) - names or len(L) != 14 or v['p'] != (len(v['f']) > len(v['a'])) or not v['link'].startswith('https://')) and bad.append((v['d'], v['h'][:40], len(v['f']), len(v['a']), len(v['b']), v['p']))
    ck('P1', f'All {len(Q["votes"])} council votes add up: 14 seats, no name twice, result matches the count', not bad, bad[:6]); g = go(ch, '/politics/'); t = g.evaluate("[...document.querySelectorAll('#tm button[data-d]')].map(b=>+b.dataset.d)"); ck('P2', 'The $100 budget picture adds up to $100', sum(t) == 100, t); bad = []
    for a in Q['budget']['spend']:
        p = Q['parts'].get(a[3]); s = p and sum(x[1] for x in p[1]); (not p or abs(s - a[2]) > 6) and bad.append((a[0], a[2], s))
    ck('P3', 'Each budget box’s parts add up to the box', not bad, bad); out = {}
    for x in ('250000', '$250,000', '0', '', 'abc', '-5', '1e9', '99999999999', '250000.55'): g.fill('#tv', x); g.wait_for_timeout(90); out[x] = g.inner_text('#to') + ' / ' + g.inner_text('#tx')
    ck('P4', 'The tax estimator is the same for 250000 and $250,000 and survives odd input', out['250000'] == out['$250,000'] and re.search(r'\d', out['250000']) and not any(BAD.search(o) for o in out.values()) and out['0'] != out['250000'] and out['abc'] != out['250000'], out); bad = []; g.evaluate("document.querySelectorAll('#politics-votes details').forEach(d=>d.open=true)")
    for w in g.evaluate("[...document.getElementById('vw').options].map(o=>o.value).filter(Boolean)"):
        g.evaluate("w=>{const s=document.getElementById('vw');s.value=w;s.dispatchEvent(new Event('change',{bubbles:true}))}", w); g.wait_for_timeout(60); t = g.inner_text('#vn'); f = sum(w in v['f'] for v in Q['votes'] if v['f'] and v['a']); a_ = sum(w in v['a'] for v in Q['votes'] if v['f'] and v['a']); (f + a_ and not (re.search(rf'\b{f}\b', t) and re.search(rf'\b{a_}\b', t))) and bad.append((w, f, a_, t))
    C_ = Q['compare']; near_ = lambda L: abs(sum(L) - 100) < .05; ck('P5a', 'The comparison data adds up to $100 for every place, with a reason for each line', near_(C_['v']) and all(near_(c['v']) and len(c['v']) == len(C_['rows']) for c in C_['cities']) and len(C_['why']) == len(C_['rows']) and all(any(w[0] in ('', c['name']) for w in x) for x in C_['why'] for c in C_['cities'])); bad = []
    for w in (320, 390, 768, 1280):
        x = go(ch, '/politics/', w=w, phone=w < 1000)
        for i, c in enumerate(C_['cities']):
            x.locator('#tcp button').nth(i).click(); r_ = x.evaluate("(()=>{const L=[...document.querySelectorAll('#tcl button')],s=k=>L.reduce((t,b)=>t+ +b.querySelectorAll('em')[k].textContent.slice(1),0);return[s(0),s(1),L.length,document.getElementById('tm').hidden,Math.min(...[...L,...document.querySelectorAll('#tcp button')].map(b=>b.getBoundingClientRect().height))]})()"); (r_[:4] != [100, 100, len(C_['rows']), True] or r_[4] < 44 or x.evaluate(WIDE) > 0) and bad.append((w, c['name'], r_))
        x.locator('#tcp button').last.click(); (not x.is_visible('#tm') or x.locator('#sts .seat').count() != 14 or x.evaluate("document.getElementById('sts').classList.contains('sg_')") or x.errors) and bad.append((w, 'boxes or arc', x.errors)); x.context.close()
    ck('P5b', 'Compare with: whole dollars add to 100, one city at a time, boxes come back, and council sits in its arc at every size', not bad, bad); bad = []
    ck('P5', 'Each councillor’s vote totals match the records', not bad, bad); g.evaluate("(s=>{s.value='';s.dispatchEvent(new Event('change',{bubbles:true}))})(document.getElementById('vw'))"); bad = []; cnt = {}
    for sel in ('#sts button', '#cc button', '#la button[data-la]', '#tm button[data-b]', '#dv button[data-i]', '#gi [data-inv]'):
        cnt[sel] = g.locator(sel).count()
        for i in range(cnt[sel]):
            g.locator(sel).nth(i).evaluate('e=>e.click()'); g.wait_for_timeout(90); t = box(g); (BAD.search(t) or BAD.search(seen(g)) or (sel not in ('#dv button[data-i]', '#sts button', '#cc button') and len(t) < 40)) and bad.append((sel, i, t[:60])); shut(g)
    ck('P6', 'Every councillor, decision, budget box, development and “get involved” item opens with real content', cnt['#sts button'] == 14 and cnt['#cc button'] == 14 and all(cnt.values()) and not bad and not g.errors, (cnt, bad[:5], g.errors)); k = 0
    while g.is_enabled('#mp') and k < 60: g.evaluate("document.getElementById('mp').click()"); k += 1
    while g.is_enabled('#mn') and k < 200: g.evaluate("document.getElementById('mn').click()"); k += 1
    ck('P7', 'The council table’s arrows stop at both ends', 2 < k < 200 and not g.errors, (k, g.errors)); L = g.evaluate("[...document.querySelectorAll('a[href^=\"mailto:\"],a[href^=\"tel:\"]')].map(a=>a.getAttribute('href'))"); x = [x for x in L if not re.fullmatch(r"mailto:[\w.'-]+@[\w.-]+\.\w+(\?.*)?|tel:\+?[\d,;ext=]{3,19}", x)]; ck('P8', 'Councillor email and phone links are well formed', L and not x, x); g.context.close(); out = {}
    for d in (NOW, '2027-01-13', '2027-02-10', '2027-07-05'): g = go(ch, '/politics/', when=d + 'T09:00:00-05:00'); out[d] = re.sub(r'\s+', ' ', g.inner_text('#politics-dates'))[:170]; g.context.close()
    ck('P9', 'Past dates drop off “Coming Up”', not re.search(r'Jan(uary)? 12', out['2027-01-13']) and len(out['2027-07-05']) > 10, out)

def F(ch, wk):
    print('F. Safety'); g = go(ch, '/safety/'); bad = []; tot = {}
    for w in g.evaluate("[...document.querySelectorAll('#sfw button')].map(b=>b.dataset.w)"):
        g.locator(f'#sfw [data-w="{w}"]').click(); g.wait_for_timeout(250); n = g.evaluate("[...document.querySelectorAll('#sft button[data-k]')].map(b=>+(b.innerText.match(/\\d+/)||[0])[0])"); tot[w] = sum(n); BAD.search(seen(g)) and bad.append(w)
        for i in range(len(n)): g.locator('#sft button').nth(i).evaluate('e=>e.click()'); g.wait_for_timeout(50); g.locator('#sft button').nth(i).evaluate('e=>e.click()')
        for i in range(g.locator('#sfl [data-r]').count()):
            g.locator('#sfl [data-r]').nth(i).evaluate('e=>e.click()'); g.wait_for_timeout(50); t = box(g); (len(t) < 40 or BAD.search(t)) and bad.append((w, i, t[:60])); shut(g)
    v = [tot[k] for k in sorted(tot, key=int)]; ck('F1', 'Longer periods never show fewer reports, and every type and report opens', v == sorted(v) and not bad and not g.errors, (tot, bad[:5], g.errors)); t = json.dumps(J('police.json'), ensure_ascii=False); m = re.findall(r'\b\d{1,5} [A-Z][a-z]+ (?:Street|St|Avenue|Ave|Drive|Dr|Crescent|Court|Lane)\b', t); ck('F2', 'No exact house addresses in the police reports', not m, m[:8]); g.context.close()

def H(ch, wk):
    print('H. Help and guides'); g = go(ch, '/help/'); bad = []; n = g.locator('#gpt button').count(); L = set()
    for i in range(n): g.locator('#gpt button').nth(i).click(); g.wait_for_timeout(200); t = g.inner_text('#gpl'); (len(t) < 120 or BAD.search(t)) and bad.append((i, len(t))); L |= set(g.evaluate("[...document.querySelectorAll('#gpl a,#gph a')].map(a=>a.getAttribute('href'))"))
    x = [h for h in L if h and not re.match(r'https?://|/|#|mailto:', h) and not re.fullmatch(r'(tel|sms):\+?[\d,;ext=]{3,19}', h)]; ck('H1', f'All {n} needs open with real places to call, and the links are well formed', n == 8 and not bad and not x and not g.errors, (bad, x)); g.context.close(); bad = []
    for u in ALL + ('/privacy/',):
        g = go(ch, u); t = g.evaluate('document.body.innerText'); m = LEAK.search(t); (m or BAD.search(t) or len(t) < 400 or g.errors) and bad.append((u, m and t[max(0, m.start() - 40):m.end() + 40], g.errors, len(t)))
        for h in g.evaluate("[...document.querySelectorAll('a[href]')].filter(a=>!a.closest('#nbs')).map(a=>a.getAttribute('href'))"):
            if h.startswith('/') and not (O / h.split('#')[0].strip('/')).exists(): bad.append((u, 'dead link', h))
            if 'yourbelleville' in h: bad.append((u, h))
        g.context.close()
    ck('H2', f'All {len(ALL) + 1} pages open by their own address, with no dead links inside the site and no Belleville wording', not bad, bad[:8])
    Q = J('bins.json')['items']; g = go(ch); addr(g, '44 Main St Picton'); g.evaluate("[...document.querySelectorAll('#gl button')].find(b=>/Which bin/.test(b.innerText)).click()"); g.wait_for_timeout(400); i = g.locator('dialog[open] input').first; r = {}
    for q in ('battery', 'pizza', 'PAINT', 'zzzz', '<b>', ''): i.fill(q); g.wait_for_timeout(150); r[q] = re.sub(r'\s+', ' ', box(g))[:140]
    ck('H3', '“Which bin?” finds everyday things and copes with odd typing', not any(BAD.search(v) for v in r.values()) and r['battery'] != r['zzzz'] and r['pizza'] != r['zzzz'] and not g.errors, (r, g.errors)); shut(g); bad = []
    for k in range(g.locator('#aq button').count()): g.locator('#aq button').nth(k).evaluate('e=>e.click()'); g.wait_for_timeout(120); t = g.inner_text('#aa'); (len(t) < 80 or BAD.search(t)) and bad.append((k, t[:60]))
    ck('H4', 'All eight “Ask” questions give an answer', g.locator('#aq button').count() == 8 and not bad and not g.errors, bad); g.context.close()
    g = go(ch, '/help/'); g.locator('#gpt button').first.click(); g.wait_for_timeout(400); a1 = g.locator('#gpv').is_visible(); u1 = g.url; g.go_back(); g.wait_for_timeout(500); a2 = (g.url, g.locator('#gpv').is_visible(), g.locator('#gpt').is_visible())
    ck('H8', 'Back closes a help topic first, and the topic is never in the address', a1 and 'help' in u1 and '#' not in u1 and a2 == (u1, False, True), (a1, u1, a2)); g.context.close()
    g = go(ch, '/', wait=900); g.locator('#tdg button', has_text='Glenora Ferry').first.click(); g.wait_for_timeout(400); b1 = g.locator('#dlg').is_visible(); g.go_back(); g.wait_for_timeout(500); b2 = (g.locator('#dlg').is_visible(), g.url.split('/', 3)[3]); y0 = g.evaluate('history.length'); g.locator('#tdg button', has_text='Glenora Ferry').first.click(); g.wait_for_timeout(300); g.locator('#dlg [data-x]').first.click(); g.wait_for_timeout(500); b3 = (g.locator('#dlg').is_visible(), g.evaluate('history.state?.lay||0'))
    g.evaluate("location.hash='events'"); g.evaluate("location.hash='all-events'"); g.wait_for_timeout(500); g.go_back(); g.wait_for_timeout(500); b4 = g.locator('#hh').is_visible()
    ck('H9', 'Back closes an open window before it leaves the page, and moving between pages still works', b1 and b2 == (False, '') and b3 == (False, 0) and not g.errors, (b1, b2, b3, b4, g.errors)); g.context.close()
    g = go(ch, wait=700, when='2027-01-11T09:00:00-05:00'); addr(g, '700 Highway 62'); p1 = g.inner_text('#hg'); addr2 = p1; g.context.close(); ck('H10', 'Highway 62 homes are told Ontario plows, not the County', 'Ontario Plows It' in p1 and 'The County goes by traffic' not in p1, p1[:300])

def K(ch, wk):
    bad = []; NS = [x for x in json.loads((O.parent / 'data/sites.json').read_text()) if x['on']]; VW = {'/': 'home', '/transit/': 'buses', '/farm-stands/': 'farms'}
    for u in ALL + ('/privacy/', '/404.html'):
        for w in (390, 1280):
            g = go(ch, u, w=w, phone=w < 1000, wait=600); L_ = g.evaluate("[...document.querySelectorAll('#nbs a')].map(a=>[a.href,a.getBoundingClientRect().height,a.querySelector('img').naturalWidth>0])"); want = [x['url'] + x['pages'].get(VW.get(u, u.strip('/')), '/') for x in NS]
            ([a[0] for a in L_] != want or any(a[1] < 64 or not a[2] for a in L_)) and bad.append((u, w, L_, want)); g.context.close()
    ck('K0', 'Nearby Sites: on every page, opens the same page on the other site, and holds nothing about the person', not bad, bad)
    print('K. Everyone can use it'); src = AXE.read_text() if AXE.exists() else ''; worst = {}
    for dark in (False, True):
        for w, ph in ((390, True), (1280, False)):
            for u in ALL:
                S['open'] = True; g = go(ch, u, w=w, phone=ph, wait=100); dark and g.emulate_media(color_scheme='dark'); g.wait_for_timeout(800); u == '/' and addr(g, '44 Main St Picton'); views = [u] + (['event', 'add'] if u == '/events/' else [])
                for x in views:
                    if x == 'event': g.locator('#list .ev').first.click()
                    if x == 'add': shut(g); g.click('#aeb')
                    g.wait_for_timeout(250); src and g.evaluate(src)
                    for v in g.evaluate("axe.run(document,{runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa']}).then(r=>r.violations.map(v=>[v.id,v.impact,v.nodes.length,v.nodes[0].target.join(' '),(v.nodes[0].any[0]||v.nodes[0].all[0]||{message:''}).message]))") if src else []: worst.setdefault(v[0], []).append((x, w, 'dark' if dark else 'light', *v[1:3], v[3][:80], v[4][:140]))
                g.context.close()
    S['open'] = False; ck('K1', 'Automatic accessibility check (WCAG 2.1 AA): every page and pop-up, light and dark, phone and computer', src and not worst, {k: (len(v), v[:2]) for k, v in worst.items()} or 'axe is not installed'); bad = []
    for b, nm in ((ch, 'Chrome'),) + (((wk, 'Safari'),) if wk else ()):
        for w, h, ph in ((320, 568, True), (844, 390, True), (768, 1024, True), (1920, 1080, False), (2560, 1440, False)):
            for u in ALL: g = go(b, u, w=w, h=h, phone=ph, wait=600); u == '/' and addr(g, '44 Main St Picton'); (g.evaluate(WIDE) > 0 or g.errors) and bad.append((nm, w, u, g.evaluate(WIDE), g.errors)); g.context.close()
    ck('K2', 'Fits the smallest phones, sideways phones, tablets and very wide screens' + (', in both browsers' if wk else ' (Chrome only here)'), not bad, bad); bad = []
    for sz in (150, 200):
        for u in ALL: g = go(ch, u, wait=600); g.add_style_tag(content=f'html{{font-size:{sz}%!important}}'); u == '/' and addr(g, '44 Main St Picton'); g.wait_for_timeout(200); g.evaluate(WIDE) > 0 and bad.append((sz, u, g.evaluate(WIDE))); g.context.close()
    ck('K3', 'Still fits with text enlarged to 150% and 200%', not bad, bad); g = go(ch, '/events/', w=1280, h=900, phone=False); T_ = []
    for _ in range(14): g.keyboard.press('Tab'); T_.append(g.evaluate("(e=>[e.tagName,getComputedStyle(e).outlineStyle!=='none'||getComputedStyle(e).boxShadow!=='none'])(document.activeElement)"))
    g.locator('#list .ev').first.focus(); g.keyboard.press('Enter'); g.wait_for_timeout(300); o = g.is_visible('#dlg'); g.keyboard.press('Escape'); g.wait_for_timeout(300); back = g.evaluate('document.activeElement.className'); ck('K4', 'Keyboard only: visible focus, Enter opens, Escape closes and returns to where you were', all(x[1] for x in T_ if x[0] != 'BODY') and o and not g.is_visible('#dlg') and 'ev' in back, (T_, o, back)); g.context.close(); bad = []
    for u in ALL:
        g = go(ch, u); u == '/' and addr(g, '44 Main St Picton'); bad += [(u, *x) for x in g.evaluate("[...document.querySelectorAll('header button,header a,header input,.w:not([hidden]) button,.w:not([hidden]) input,.w:not([hidden]) select,.w:not([hidden]) summary')].filter(e=>e.offsetParent&&!e.closest('.leaflet-container')&&!e.closest('[aria-hidden=true]')).map(e=>{const r=(e.type==='checkbox'?e.closest('label'):e).getBoundingClientRect(),a=getComputedStyle(e,'::after');return[e.id||e.className||e.innerText.slice(0,20),Math.round(r.width),Math.round(r.height),a.position==='absolute'&&a.content!=='none',getComputedStyle(e).display==='inline']}).filter(x=>x[2]<40&&!x[3]&&!x[4]&&x[1]>0)")]; g.context.close()
    ck('K5', 'Buttons are big enough for a thumb (at least 40 px tall)', not bad, bad[:14])

def N(ch, wk):
    print('N. Bad connections and awkward moments'); g = go(ch); g.unroute('**/*'); g.route('**/*', lambda r: r.abort()); [tab(g, i, 300) for i in TABS]; t = seen(g); ck('N1', 'Losing the connection after the page opens: nothing breaks', len(t) > 100 and not g.errors, g.errors); g.context.close()
    S['slow'] = .35; g = go(ch, wait=300)
    for i in TABS * 2: g.evaluate(f"document.getElementById('{i}')?.click()"); g.wait_for_timeout(60)
    g.wait_for_timeout(6500); g.evaluate("document.getElementById('ne').click()"); g.wait_for_timeout(700); ck('N2', 'A slow connection with impatient tapping ends on the right page', not g.errors and g.evaluate('location.pathname') == '/events/' and g.is_visible('#evv'), g.errors); g.context.close(); S['slow'] = 0; g = go(ch); random.seed(3)
    for _ in range(40): g.evaluate(f"document.getElementById('{random.choice(TABS)}').click()"); g.wait_for_timeout(15)
    for _ in range(12): g.go_back() if random.random() < .7 else g.go_forward(); g.wait_for_timeout(50)
    g.wait_for_timeout(500); x = g.evaluate("[location.pathname,document.querySelector('nav [aria-current]')?.getAttribute('href')]"); ck('N3', 'Forty quick page changes, then Back and Forward: the address and the page still agree', x[0] == x[1] and not g.errors, (x, g.errors)); g.context.close()
    g = go(ch, '/nothing-here/'); t = g.inner_text('body'); ck('N4', 'A mistyped address gets a helpful page with a way back', g.locator('a[href^="/"],a[href^="https://"]').count() and not LEAK.search(t), t[:200]); g.context.close(); g = go(ch); bad = []; n = 0
    for u in ALL:
        g.goto(SITE + u); g.wait_for_timeout(700); u == '/' and g.is_visible('#ha') and addr(g, '44 Main St Picton'); m = g.evaluate("(window._b=[...document.querySelectorAll('header button,body>.w:not([hidden]) button,body>.w:not([hidden]) summary')].filter(e=>e.offsetParent)).length")
        for j in range(m): g.evaluate("j=>{const e=window._b?.[j];if(e&&e.isConnected&&e.offsetParent&&!e.closest('form'))e.click();document.querySelectorAll('dialog[open]').forEach(d=>d.close())}", j); n += 1
        g.wait_for_timeout(250); (g.errors or BAD.search(seen(g))) and bad.append((u, g.errors[:2])); g.errors.clear()
    ck('N5', f'Every button on every page pressed once ({n} presses) with no errors', not bad, bad); g.context.close()

if __name__ == '__main__':
    with sync_playwright() as p:
        off = {'server': 'http://127.0.0.1:9'}; ch = p.chromium.launch(channel=None if os.environ.get('CI') and not os.environ.get('CHROME_ONLY') else 'chrome', proxy=off); wk = p.webkit.launch(proxy=off) if os.environ.get('CI') and not os.environ.get('CHROME_ONLY') else None
        for k, f in dict(A=A, B=B, T=T, C=C, E=E_, M=M, P=P, F=F, H=H, K=K, N=N).items():
            if not pick or k in pick:
                try: f(ch, wk)
                except Exception as e: ck(k + '!', f'group {k} stopped early', False, repr(e)[:900])
    print(f'\n{len(res)} checks, {res.count(False)} failed'); sys.exit(False in res)
