"""Opens the finished site (site/) in Chrome's and Safari's engines, on phone and desktop sizes. Nothing outside is reached, so the
result never depends on another service being up. Also checks each page still opens when one of its files is missing."""
import json, mimetypes, os, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
O = Path(__file__).resolve().parent.parent / 'site'; SITE = re.search(r'<loc>(https://[^/<]+)', (O / 'sitemap.xml').read_text())[1]; TABS = dict(nh='/', nb='/transit/', ne='/events/', np='/politics/', ny='/safety/', nz='/help/', ctv='/contact/'); bad = []; gone = [None]
def route(r):
    u = r.request.url.split('?')[0].split('#')[0]
    if not u.startswith(SITE): return r.abort()
    p = u[len(SITE):].strip('/'); f = O / (p or 'index.html'); f = f / 'index.html' if f.is_dir() else f
    if f.name == gone[0] or not f.exists(): return r.fulfill(status=404, body='')
    body = b'{}' if f.name == 'config.json' else f.read_bytes(); r.fulfill(status=200, body=body, content_type=mimetypes.guess_type(f.name)[0] or 'text/plain')
def look(b, name, w, h, tabs=TABS):
    c = b.new_context(viewport=dict(width=w, height=h), timezone_id='America/Toronto'); c.route('**/*', route)
    for t, path in tabs.items():
        g = c.new_page(); er = []; g.on('pageerror', lambda e: er.append(str(e)[:200])); g.goto(SITE + path); g.wait_for_timeout(900)
        x = g.evaluate("({n:document.getElementById('%s')?.getAttribute('aria-current')??'',t:document.body.innerText,o:document.documentElement.scrollWidth-innerWidth})" % t); say = lambda m: bad.append(f'{name} {path}: {m}')
        if er: say(er)
        if gone[0] is None:
            if len(x['t']) < 500: say('almost empty')
            if x['o'] > 0: say(f'{x["o"]}px too wide')
            m = re.search(r'.{0,40}(\bundefined\b|\bNaN\b|\[object Object\]).{0,40}', x['t']); m and say(m[0])
            m = re.search(r'.{0,30}(Belleville Police|City of Belleville|Your Belleville(?!\s*Belleville, Ontario)|Belleville Transit(?! Terminal| Route|\s*$|\n)|Belleville Alerts|in Belleville\?).{0,30}', x['t']); m and say('Belleville wording: ' + m[0])
        g.close()
    c.close()
with sync_playwright() as p:
    for kind in (p.chromium,) if os.environ.get('CHROME_ONLY') else (p.chromium, p.webkit):
        try: b = kind.launch(executable_path=os.environ.get('CHROME') if kind is p.chromium else None)
        except Exception as e:
            if os.environ.get('CI'): raise
            print('skipped', kind.name, 'here'); continue
        for n, w, h in (('phone', 390, 844), ('small phone', 360, 640), ('desktop', 1280, 900)): look(b, f'{kind.name} {n}', w, h)
        if kind is p.chromium:
            for f in ('events.json', 'bus.json', 'police.json', 'politics.json', 'today.json', 'near.json', 'days.json', 'notices.json', 'help.json'): gone[0] = f; look(b, f'without {f}', 390, 844)
            gone[0] = None
        b.close()
print('\n'.join('FAIL ' + x for x in bad) or 'Every page opened with no errors'); sys.exit(bool(bad))
