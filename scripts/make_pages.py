"""Makes the finished site in site/: a copy of public/, plus a page for every tab, the site map, a privacy page and a not-found page.
Usage: make_pages.py https://THE-SITE-ADDRESS [ADDRESS_OF_today.json [ADDRESS_OF_THE_EVENT_FORM]]
"""
import datetime as D, html, json, re, shutil, sys
from pathlib import Path
from zoneinfo import ZoneInfo
R = Path(__file__).resolve().parent.parent; P = R / 'site'; SITE = sys.argv[1].rstrip('/'); TODAY = D.datetime.now(ZoneInfo('America/Toronto')).date().isoformat(); q = html.escape
assert re.fullmatch(r'https://[a-z0-9.-]+', SITE), 'the site address must look like https://name.ca, with nothing after it'
shutil.rmtree(P, ignore_errors=True); shutil.copytree(R / 'public', P)
base = (P / 'index.html').read_text(); pages = json.loads(re.search(r'<script type="application/json" id="pages">(.*?)</script>', base, re.S)[1])
(P / 'config.json').write_text(json.dumps({k: v for k, v in zip(('today', 'add'), sys.argv[2:]) if v}))
def swap(s, pat, new):
    s, n = re.subn(pat, lambda m: new, s, count=1, flags=re.S); assert n == 1, pat; return s
base = swap(base, r'<meta name="claude:search"[^>]*>\n?', '')
COUNT = len(sys.argv) > 3 and sys.argv[3].rstrip('/')
if COUNT:      # the visit counter runs on the event form's server
    assert re.fullmatch(r'https?://[a-z0-9.:-]+', COUNT), 'the form address must look like https://name.workers.dev'
    host = re.sub(r'^https://(www\.)?', '', SITE).replace('.', '\\.')
    (P / 'visits.js').write_text((R / 'web/visits.js').read_text().replace('__FORM__', COUNT).replace('__HOST__', '/(^|\\.)' + host + '$/'))
    base = swap(base, r'<p id="vcn" hidden>', '<p id="vcn">'); base = swap(base, r'</head>', '<script src="/visits.js" defer></script></head>')
def listing():
    """A plain list of what is coming up, for readers and search engines that do not run scripts."""
    d = json.loads((P / 'events.json').read_text()); L = []
    for e in d['events']:
        w = next((w for w in e['when'] if w[0] >= TODAY), None)
        if w: L.append((w[0], w[1] or '', e['t'], ', '.join(x for x in d['venues'][e['v']][:3] if x), e['d']))
    day = lambda s: f'{D.date.fromisoformat(s):%A, %B} {int(s[8:])}, {s[:4]}'
    return ''.join(f'<li><h3>{q(t)}</h3><p><time datetime="{a}{"T" + b if b else ""}">{day(a)}{", " + b if b else ""}</time>. {q(v)}. {q(x)}</p></li>' for a, b, t, v, x in sorted(L))
plain = {'events': f'<noscript><div class="w"><h2>Coming up in Prince Edward County</h2><ul>{listing()}</ul></div></noscript>'}
name = json.dumps({'@context': 'https://schema.org', '@type': 'WebSite', 'name': 'Your County', 'url': SITE + '/', 'inLanguage': 'en-CA', 'description': pages['home'][3]}, ensure_ascii=False).replace('<', '\\u003c')
for k, (path, _, title, about, h1) in pages.items():
    u = SITE + path; s = swap(base, r'<title>.*?</title>', f'<title>{q(title)}</title>'); s = swap(s, r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{q(about)}">\n<link rel="canonical" href="{u}">')
    s = swap(s, r'<meta property="og:title" content="[^"]*">', f'<meta property="og:title" content="{q(title.split(" | ")[0])}">\n<meta property="og:url" content="{u}">\n<meta property="og:image" content="{SITE}/share.png">\n<meta property="og:image:width" content="1200">\n<meta property="og:image:height" content="630">\n<meta property="og:image:alt" content="Your County. What’s happening in Prince Edward County.">'); s = swap(s, r'<meta property="og:description" content="[^"]*">', f'<meta property="og:description" content="{q(about)}">')
    if k == 'home': s = swap(s, r'</head>', f'<script type="application/ld+json">{name}</script></head>')
    else: s = swap(s, r'<h1 id="h">.*?</h1>', f'<h1 id="h">{q(h1)}</h1>'); s = swap(s, r'<footer', plain.get(k, '') + '<footer')
    (P / path.strip('/')).mkdir(exist_ok=True); (P / path.strip('/') / 'index.html').write_text(s)
(P / 'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + ''.join(f'<url><loc>{SITE}{v[0]}</loc><lastmod>{TODAY}</lastmod></url>\n' for v in pages.values()) + '</urlset>\n')
(P / 'robots.txt').write_text(f'User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n')
# Keep this page true: change it whenever what we collect changes.
MAIL = 'yourcommunitydashboard@gmail.com'
PRIVACY = [('The short version', ['You do not need an account. We do not sell anything, show ads or set cookies.' + ('' if COUNT else ' We do not count visits.'), 'Your home address stays on your own phone or computer. It is never sent to us.']),
    ('What stays on your device', ['Your address, saved events and choices are kept only in your browser. Press Forget everything under Make It Yours, or clear your browser’s data, to remove them.']),
    *([('Counting visits', ['We count visits and what gets tapped, to make the site better. We keep the pages opened, the kind of device, the site you came from and the time spent. We do not keep your name, home address or internet address.', 'Your device remembers the date of your last visit, so we can tell new visits from returning ones. Counts are deleted after 400 days. To opt out, press “Don’t count my visits” at the bottom of any page. We also skip browsers that ask not to be tracked.'])] if COUNT else []),
    ('If you add an event', ['We ask for your name, email and phone number so someone is responsible for the event. They are stored privately and shown on the site only if you choose that.', 'They are deleted 30 days after the event. Entries you do not confirm are deleted after 2 days, and refused ones after 30 days. We send the confirmation through an email service called Resend, and the form runs on Cloudflare.']),
    *([('If you get the weekly email', ['We keep your email address only to send it. Every email has a link to stop, and stopping deletes your address. We never share it.'])] if COUNT else []),
    ('If you write to us', ['We see your email address and what you write. The bug report also adds your browser and screen size, which you can delete before you send it.']),
    ('Community Support', ['We never record which kind of help you look at.']),
    ('Other services', ['The site is hosted by GitHub. Weather comes straight from Environment Canada, and lettering from Google Fonts. Like any website, each of these can see your device’s internet address when it loads.', 'Links to other websites follow those websites’ own privacy rules.']),
    ('Police reports', ['We list the kind of incident, the date and a rough place. We do not list names, ages or charges. Family, sexual, child and health matters are only counted, never listed.']),
    ('Who runs this', ['Your County is an independent project by a local resident. It is not run by the County, the OPP or County Transit.']), ('Questions', [f'<a href="/contact/">Contact us</a>, or write to <a href="mailto:{MAIL}">{MAIL}</a>.'])]
NEAR = [x for x in json.loads((R / 'data/sites.json').read_text()) if x['on']]
def near(page=''):
    """Nearby Sites for the two plain pages. The other pages draw it themselves."""
    return '<footer><nav class="nb_" aria-label="Nearby Sites"><h2>Nearby Sites</h2><div id="nbs">' + ''.join(f'<a href="{x["url"]}{x["pages"].get(page, "/")}"><img src="/{x["icon"]}" alt="" width="48" height="48"><span><b>{x["name"]}</b>{x["place"]}</span></a>' for x in NEAR) + '</div></nav></footer>'
CSS = 'footer{background:#0d5470;color:#fff;padding:24px 20px 32px}footer>*{max-width:680px;margin:0 auto}#nbs{display:flex;flex-wrap:wrap;gap:8px}.nb_ h2{font-size:18px;margin:0 0 10px}#nbs a{display:flex;align-items:center;gap:12px;min-height:64px;box-sizing:border-box;padding:8px 18px 8px 8px;border:1px solid #ffffff70;border-radius:12px;color:#fff;text-decoration:none;font-size:15px;line-height:1.25}#nbs a:hover b{text-decoration:underline}#nbs b{display:block;font-size:17px}#nbs img{border-radius:10px;flex:none}@media(max-width:700px){#nbs a{width:100%}}:root{color-scheme:light dark;--bg:#fff;--ink:#0f2430;--link:#0d5470}@media(prefers-color-scheme:dark){:root{--bg:#0c1a20;--ink:#eef4f6;--link:#a9d3e2}}body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.55 "Familjen Grotesk",system-ui,sans-serif}header{background:#0d5470;color:#fff;padding:20px 20px 24px}header>*,main{max-width:680px;margin:0 auto}header a,li a{display:inline-flex;align-items:center;min-height:44px}header a{color:#fff;font-weight:600}h1{font-size:30px;line-height:1.15;margin:0 auto}main{padding:8px 20px 56px}h2{font-size:20px;margin:28px 0 4px}p{margin:8px 0}a{color:var(--link)}ul{padding-left:20px}'
def small(title, head, body, extra='', page=''):
    return f'<!DOCTYPE html><html lang="en-CA"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} | Your County</title>{extra}<link rel="icon" href="/favicon.svg"><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Familjen+Grotesk:wght@400;600&display=swap"><style>{CSS}</style></head><body><header><a href="/">‹ Your County</a><h1>{head}</h1></header><main>{body}</main>{near(page)}</body></html>'
(P / 'privacy').mkdir(exist_ok=True); (P / 'privacy/index.html').write_text(small('Privacy', 'Privacy', ''.join(f'<h2>{h}</h2>' + ''.join(f'<p>{x}</p>' for x in ps) for h, ps in PRIVACY), f'<link rel="canonical" href="{SITE}/privacy/">', 'privacy'))
NAV = dict(home='My Street', buses='Transit', events='Events', politics='Politics', safety='Safety', help='Community Support', contact='Contact Us', beaches='Beaches', farms='Farm Stands and Markets', new='New to the County')
(P / '404.html').write_text(small('Page Not Found', 'We could not find that page', '<p>The link may be old, or the address may have a typo. Try one of these.</p><ul>' + ''.join(f'<li><a href="{pages[k][0]}">{n}</a></li>' for k, n in NAV.items()) + '</ul>', '<meta name="robots" content="noindex">'))
print('Made', ', '.join(v[0] for v in pages.values()), 'and the site map in site/')

# a visitor on the plain http address is moved to the secure one straight away, on every page
HOP = "<script>if(location.protocol==='http:'&&location.hostname.replace(/^www\\./,'')==='" + SITE[8:] + "')location.replace('https:'+location.href.slice(5))</script>"
for f in P.rglob('*.html'):
    s = f.read_text(); assert s.count('<meta charset="utf-8">') == 1, f; f.write_text(s.replace('<meta charset="utf-8">', '<meta charset="utf-8">' + HOP))
