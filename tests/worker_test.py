"""Tests for the Add an Event server and the owner's review page.

Runs the real worker code on this machine with a stand-in for the email service,
so no real email is sent and nothing live is touched.   python tests/worker_test.py
"""
import datetime, http.server, json, os, signal, re, shutil, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; U = 'http://127.0.0.1:8799'; M = 'http://127.0.0.1:8801'; KEY = 'local-test-only-1'
SITE = 'https://yourcounty.test'; mails, fails, batch = [], [], []

class Stand(http.server.BaseHTTPRequestHandler):
    def log_message(s, *a): pass
    def out(s, o):
        b = json.dumps(o).encode(); s.send_response(200); s.send_header('content-type', 'application/json'); s.send_header('content-length', str(len(b))); s.end_headers(); s.wfile.write(b)
    def do_GET(s): s.out(json.loads((ROOT / 'public' / (re.search(r'(\w+\.json)', s.path) or ['', 'events.json'])[1]).read_text()))
    def do_POST(s):
        b = json.loads(s.rfile.read(int(s.headers['content-length'])))
        if s.path == '/mail': mails.append(b); return s.out({'id': 'x'})
        if s.path == '/mail/batch': batch.append((b, dict(s.headers))); return s.out({'data': []})

_d = datetime.date.today(); THU = (_d + datetime.timedelta((3 - _d.weekday()) % 7)).isoformat()
def call(p, b=None, h=None, m=None, raw=None):
    data = raw if raw is not None else json.dumps(b).encode() if b is not None else None
    r = urllib.request.Request(U + p, data=data, headers={'content-type': 'application/json', 'origin': SITE, **(h or {})}, method=m or ('POST' if data is not None else 'GET'))
    try:
        x = urllib.request.urlopen(r, timeout=30); return x.status, x.read().decode(), dict(x.headers)
    except urllib.error.HTTPError as e: return e.code, e.read().decode(), dict(e.headers)
def check(name, ok, got=''):
    print(('  ok    ' if ok else '  FAIL  ') + name + ('' if ok else f'   -> {str(got)[:300]}'))
    if not ok: fails.append(name)

def main():
    threading.Thread(target=http.server.ThreadingHTTPServer(('127.0.0.1', 8801), Stand).serve_forever, daemon=True).start()
    keep = tempfile.mkdtemp(); V = {'REVIEW_KEY': KEY, 'RESEND_KEY': 'stand-in', 'SITE_URL': SITE, 'MAIL_FROM': 'Your County <events@yourcounty.test>', 'MAIL_URL': M + '/mail', 'WORKER_URL': U, 'LETTER_DATA': M, 'LETTER_TODAY': THU, 'LETTER_MAX': '2', 'OWNER_EMAIL': 'owner@yourcounty.test', 'SITE_EVENTS': M + '/events.json'}
    cmd = [*(['npx', '--yes', 'wrangler@4'] if not os.environ.get('WRANGLER') else [os.environ['WRANGLER']]), 'dev', '--local', '--test-scheduled', '--port', '8799', '--ip', '127.0.0.1', '--persist-to', keep, '--show-interactive-dev-session=false'] + [x for k, v in V.items() for x in ('--var', f'{k}:{v}')]
    w = subprocess.Popen(cmd, cwd=ROOT / 'worker', stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True, env={**os.environ, 'WRANGLER_SEND_METRICS': 'false', 'CI': '1'})
    try:
        for _ in range(90):
            try: urllib.request.urlopen(U + '/event/open', timeout=2); break
            except Exception: time.sleep(1)
        else: print('The worker did not start'); os.killpg(w.pid, 9); print(w.stdout.read()[-3000:]); return 1
        run()
    finally:
        os.killpg(w.pid, 15); w.wait(20); shutil.rmtree(keep, ignore_errors=True)
    print(f'\n{len(fails)} failed' if fails else '\nAll worker tests passed'); return bool(fails)

def run():
    d = (datetime.date.today() + datetime.timedelta(days=20)).isoformat(); A = {'authorization': 'Bearer ' + KEY, 'origin': U}
    ok = dict(t='Winter Craft Night', d='Bring a project and craft with neighbours. Supplies to share.', org='County Crafters', place='Picton Branch Library', addr='208 Picton Main St', town='Picton', cat='Clubs & social', cost='Free', link='', when=[[d, '18:00', '20:00']], name='Pat Example', email='pat@example.com', phone='(613) 555-0188', public=True, show={'on': True, 'email': True})

    print('The form opens and refuses bad entries')
    s, t, _ = call('/event/open'); check('the form says it is open', s == 200 and json.loads(t) == {'open': True, 'waiting': 0, 'letter': True}, t)
    for k, v, want in (('t', 'ab', 'event name'), ('phone', '123', '10-digit'), ('phone', '613-555-0100', '10-digit'), ('email', 'x', 'email'), ('public', False, 'open to the public'), ('town', 'Toronto', 'town'), ('town', 'Belleville', 'town'), ('cat', 'Nonsense', 'kind'),
                       ('when', [['2020-01-01', '10:00', None]], 'already passed'), ('when', [[(datetime.date.today() + datetime.timedelta(days=300)).isoformat(), '10:00', None]], 'six months'), ('when', [[d, '18:00', '17:00']], 'end time'), ('when', [[d, '10:00', None]] * 11, 'up to 10'), ('when', 'x', 'date'),
                       ('website2', 'x', 'went wrong'), ('name', 'aaaa', 'full name'), ('d', 'short', 'sentence'), ('org', '', 'organizing'), ('show', {'on': True}, 'which details'),
                       ('link', 'javascript:alert(1)', 'link'), ('link', 'https://a.co/"onmouseover="alert(1)', 'link'), ('link', 'data:text/html,<script>alert(1)</script>', 'link'), ('link', 'https://localhost/x y', 'link')):
        s, t, _ = call('/event', {**ok, k: v}); check(f'refuses {k} = {str(v)[:34]}', s == 400 and want in t, (s, t))
    check('refuses a body that is not JSON', call('/event', raw=b'{nope')[0] == 400)
    check('refuses a body that is too long', call('/event', {**ok, 'd': 'x' * 7000})[0] == 413)
    check('refuses a list instead of a form', call('/event', [1, 2])[0] == 400)
    check('refuses another website', call('/event', ok, {'origin': 'https://evil.example'})[0] == 403)
    check('refuses no website at all', call('/event', ok, {'origin': ''})[0] == 403)
    check('nothing was emailed or stored by any of those', not mails and json.loads(call('/stats/data', h=A)[1])['ev']['wait'] == [])

    print('Unsafe text is made harmless')
    bad = {**ok, 't': '<script>alert(1)</script>Robert"); DROP TABLE sub;--', 'd': '<img src=x onerror=alert(1)> A normal sentence about it. \u0000\u202e', 'org': '<b>Org</b> & "Sons"', 'place': "O'Neil <i>Hall</i>", 'name': 'Sam <svg/onload=alert(1)> Tester', 'email': 'hostile@example.com', 'show': {'on': True, 'name': True}}
    s, t, _ = call('/event', bad); check('takes it, with the code stripped out', s == 200, (s, t))
    m = mails[-1]; check('the email has no working tags', '<script' not in m['html'] and '<img' not in m['html'] and '<svg' not in m['html'], m['html'][:400])
    link = re.search(r'/event/confirm\?id=\w+&k=\w+', m['text'])[0]
    s, t, h = call(link); check('the confirm page has no working tags', s == 200 and not re.search(r'<(script|img|svg|b|i)\b', t.split('<body')[1]), t[-500:])
    check('the confirm page cannot be framed or load outside files', h.get('x-frame-options') == 'DENY' and "default-src 'none'" in h.get('content-security-policy', ''), h)
    E = json.loads(call('/stats/data', h=A)[1])['ev']; r = next(x for x in E['wait'] if x['who']['email'] == 'hostile@example.com')
    check('stored text has no angle brackets or control characters', not re.search(r'[<>\x00-\x1f\u202e]', json.dumps(r['ev'], ensure_ascii=False) + r['who']['name']), r)
    check('the database survived', json.loads(call('/event/open')[1])['waiting'] == 1)
    check('a made-up link does not confirm anything', 'did not work' in call('/event/confirm?id=' + r['id'] + "&k='%20OR%201=1--")[1] and 'did not work' in call("/event/confirm?id=x'%20OR%20'1'='1&k=x")[1])
    call('/stats/event', {'id': r['id'], 'do': 'refuse', 'why': 'Test'}, A)

    print('A real event, start to finish')
    ok['d'] = ('Bring a project and craft with neighbours. ' * 20)[:480].strip() + ' The end.'
    n = len(mails); s, t, _ = call('/event', ok); check('the form is accepted', s == 200 and json.loads(t) == {'ok': 1}, t)
    check('one confirmation email goes to the person', len(mails) == n + 1 and mails[-1]['to'] == ['pat@example.com'] and mails[-1]['from'].endswith('<events@yourcounty.test>'), mails[-1:])
    check('nothing is public before they confirm', call('/events/added.json')[1] == '[]' and json.loads(call('/event/open')[1])['waiting'] == 0)
    link = re.search(r'/event/confirm\?id=\w+&k=\w+', mails[-1]['text'])[0]
    check('confirming sends it for review', 'being reviewed' in call(link)[1] and json.loads(call('/event/open')[1])['waiting'] == 1)
    check('confirming twice does nothing new', 'Already confirmed' in call(link)[1] and json.loads(call('/event/open')[1])['waiting'] == 1)
    check('still not public while it waits', call('/events/added.json')[1] == '[]')
    check('the owner is emailed that one is waiting, with no contact details', mails[-1]['to'] == ['owner@yourcounty.test'] and '/stats' in mails[-1]['text'] and '555' not in mails[-1]['text'] and 'pat@' not in mails[-1]['text'], mails[-1:])
    E = json.loads(call('/stats/data', h=A)[1])['ev']; r = E['wait'][0]; check('the dashboard says the form is open', E['open'] is True)
    check('the owner sees it with the contact details', r['ev']['t'] == 'Winter Craft Night' and r['who']['phone'] == '613-555-0188' and not any('new to the site' in x for x in r['rec']['why']), r)
    check('approving needs the password', call('/stats/event', {'id': r['id'], 'do': 'approve'}, {'origin': U})[0] == 401 and call('/stats/event', {'id': r['id'], 'do': 'approve'}, {'authorization': 'Bearer wrong-wrong-1', 'origin': U})[0] == 401)
    check('approving from another website is refused', call('/stats/event', {'id': r['id'], 'do': 'approve'}, {**A, 'origin': 'https://evil.example'})[0] == 405)
    check('still waiting after those tries', json.loads(call('/event/open')[1])['waiting'] == 1)
    n = len(mails); check('the owner approves it, fixing the wording and the kind', call('/stats/event', {'id': r['id'], 'do': 'approve', 't': 'Winter Craft Evening<b>', 'd': 'x', 'cat': 'Art & film', 'place': ''}, A)[0] == 200)
    L = json.loads(call('/events/added.json')[1]); check('now it is public', len(L) == 1 and L[0]['t'] == 'Winter Craft Evening b' and L[0]['cat'] == 'Art & film' and L[0]['place'] == 'Picton Branch Library' and L[0]['org'] == 'County Crafters', L)
    check('a long description comes through whole', L[0]['d'] == ok['d'] and len(ok['d']) > 450, (len(L[0]['d']), len(ok['d'])))
    check('only the contact detail they chose is public', L[0]['pc'] == {'email': 'pat@example.com'} and '555' not in json.dumps(L) and 'Pat Example' not in json.dumps(L), L)
    check('they are emailed, with a private link to take it down', len(mails) == n + 1 and '/event/remove?id=' in mails[-1]['text'], mails[-1:])
    rm = re.search(r'/event/remove\?id=\w+&k=\w+', mails[-1]['text'])[0]
    check('the old confirm link cannot take it down', 'Nothing to remove' in call(link.replace('confirm', 'remove'), m='POST', raw=b'')[1] and len(json.loads(call('/events/added.json')[1])) == 1)
    check('opening the link only asks', 'Remove this event?' in call(rm)[1] and len(json.loads(call('/events/added.json')[1])) == 1)
    check('pressing the button removes it', 'is removed' in call(rm, m='POST', raw=b'')[1] and call('/events/added.json')[1] == '[]')

    X = json.loads(call('/stats/export', h=A)[1])['events']; check('the owner can download every record, without the private link codes', len(X) >= 2 and not any({'tok', 'ip'} & set(x) for x in X) and call('/stats/export', h={'origin': U})[0] == 401, X[:1])
    check('the old review address opens the dashboard', 'Events to Review' in call('/review')[1])

    print('The owner and the limits')
    call('/event', {**ok, 'biz': True, 't': 'Huge Mattress Sale', 'd': 'Everything must go, mattress sale all weekend long.', 'place': 'Sleep Store', 'addr': '1 Bell Blvd'})
    call(re.search(r'/event/confirm\?id=\w+&k=\w+', mails[-1]['text'])[0]); r = json.loads(call('/stats/data', h=A)[1])['ev']['wait'][0]
    check('the owner sees that a business is holding it', r['ev']['biz'] is True); check('the owner is told what to look at', any('new to the site' in x for x in r['rec']['why']) and any('No link' in x for x in r['rec']['why']) and call('/events/added.json')[1] == '[]', r['rec'])
    n = len(mails); call('/stats/event', {'id': r['id'], 'do': 'refuse', 'why': 'It reads as advertising'}, A)
    check('refusing emails the reason', len(mails) == n + 1 and 'It reads as advertising' in mails[-1]['text'] and call('/events/added.json')[1] == '[]')
    check('one email address can send three a day', call('/event', {**ok, 't': 'A Third Night'})[0] == 200 and call('/event', {**ok, 't': 'A Fourth Night'})[0] == 429)
    check('one place can send five a day', call('/event', {**ok, 't': 'Fifth From Here', 'email': 'other@example.com'})[0] == 200 and call('/event', {**ok, 't': 'Sixth From Here', 'email': 'more@example.com'})[0] == 429)

    print('The weekly email')
    n = len(mails); a = [call('/letter', {'email': e}, {'cf-connecting-ip': '9.9.9.%d' % i})[0] for i, e in enumerate(('Pat@Example.com', 'sam@example.com', 'no', 'a@b.co,c@d.co', 'lee@example.com'))]
    check('takes good addresses and refuses bad ones', a == [200, 200, 400, 400, 200] and len(mails) == n + 3, (a, len(mails) - n))
    check('refuses robots, nonsense and other websites', [call('/letter', {'email': 'x@y.co', 'website2': 'x'})[0], call('/letter', raw=b'{')[0], call('/letter', {'email': 'x@y.co'}, {'origin': 'https://evil.example'})[0]] == [400, 400, 403])
    call('/letter', {'email': 'pat@example.com'}); check('asking twice does not send twice', len(mails) == n + 3)
    links = [re.search(r'/letter/confirm[?]\S+', m['text'])[0] for m in mails[n:]]
    call('/__scheduled'); check('nobody is emailed before they confirm', not batch, batch)
    check('a changed link does not work', 'did not work' in call(links[0][:-1] + ('0' if links[0][-1] != '0' else '1'))[1])
    r = [call(l)[1] for l in links]; check('confirming works, and the list stops when full', 'signed up' in r[0] and 'signed up' in r[1] and 'full' in r[2], r)
    call('/__scheduled'); L = batch[-1][0] if batch else []; check('the letter goes to each person on their own', [x['to'] for x in L] == [['pat@example.com'], ['sam@example.com']], [x.get('to') for x in L])
    check('it has events, a way to stop, and no tracking', L and 'THINGS TO DO' in L[0]['text'] and 'List-Unsubscribe' in L[0]['headers'] and '<img' not in L[0]['html'] and 'undefined' not in L[0]['html'] + L[0]['text'], L and L[0]['text'][:400])
    if L: Path('/tmp/letter.html').write_text(L[0]['html']); Path('/tmp/letter.txt').write_text(L[0]['text'])
    call('/__scheduled'); check('it is sent once a week', len(batch) == 1, len(batch))
    stop = L[0]['headers']['List-Unsubscribe'].strip('<>').replace(U, '') if L else '/'; check('opening the stop link only asks', 'Stop the weekly email?' in call(stop)[1])
    check('stopping deletes the address', 'deleted' in call(stop, m='POST', h={'origin': ''})[1] and 'do not have' in call(stop)[1])

    print('The visit counter')
    now = int(time.time() * 1000); hit = dict(i='abcdefghij1234', t=now, n=2, s='Facebook', g='', d='Phone', v=30, p={'My Street': 20, 'Community Support': 10, 'Made Up': 5}, a={'Opened an event|<b>Skate</b>': 1})
    check('takes a visit from the site', call('/hit', hit)[0] == 204)
    check('refuses a visit from another website', call('/hit', hit, {'origin': 'https://evil.example'})[0] == 403)
    check('refuses nonsense, old times and oversize', [call('/hit', raw=b'{x')[0], call('/hit', {**hit, 't': now - 2 * 864 * 10 ** 5})[0], call('/hit', {**hit, 'g': 'x' * 9000})[0]] == [400, 400, 413])
    call('/hit', {**hit, 'v': 45}); s, t, _ = call('/stats/data?days=7', h=A); R = json.loads(t)['rows'] if s == 200 else []
    check('the owner sees one row, updated, with tags stripped', len(R) == 1 and R[0][6] == 45 and 'Made Up' not in R[0][7] and 'Community Support' in R[0][7] and '<' not in R[0][8], (s, t))
    check('no internet address is kept', '127.0.0.1' not in t and '::1' not in t)
    check('the numbers need the password', call('/stats/data')[0] == 401)
    check('the page itself holds no numbers', call('/stats')[0] == 200 and 'abcdefghij1234' not in call('/stats')[1])

    print('What the public can and cannot read')
    for p in ('/stats/data',):
        check(f'{p} needs the password', call(p, h={'origin': U})[0] == 401 and call(p, h={'authorization': 'Bearer nope-nope-nope', 'origin': U})[0] == 401)
    P = call('/events/added.json')[1] + call('/event/open')[1] + call('/stats')[1]
    check('no public address shows anyone’s contact details', not re.search(r'example\.com|555-01|Pat Example|Sam ', P), P[:200])
    check('the dashboard page cannot be framed', call('/stats')[2].get('x-frame-options') == 'DENY')

    print('Guessing the password')
    call('/stats/data', h=A)                                       # a right password clears earlier wrong ones
    x = [call('/stats/data', h={'authorization': f'Bearer guess-number-{i}', 'origin': U})[0] for i in range(12)]; check('ten wrong guesses lock the door', x[:10] == [401] * 10 and x[10:] == [429, 429], x)
    check('and it stays locked, even for the right one', call('/stats/data', h=A)[0] == 429)

if __name__ == '__main__': sys.exit(main())
