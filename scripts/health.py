"""Looks for trouble and keeps one GitHub issue up to date while something is wrong. GitHub emails the owner when it opens.
The issue closes itself when all is well. SITE_URL is the live address; before launch it is empty and only the updates are checked."""
import datetime as D, json, os, subprocess as S, sys, time, urllib.request
SITE = os.environ.get('SITE_URL', '').rstrip('/'); FORM = os.environ.get('WORKER_URL', '').rstrip('/'); REPO = os.environ.get('GITHUB_REPOSITORY', ''); RAW = f'https://raw.githubusercontent.com/{REPO}/'; TITLE = 'Your County needs a look'; NOW = lambda: D.datetime.now(D.timezone.utc)
def get(u):
    with urllib.request.urlopen(urllib.request.Request(f'{u}?t={int(time.time())}', headers={'User-Agent': 'YourCounty-health/1.0', 'Cache-Control': 'no-cache'}), timeout=30) as r: return r.read().decode()
hours = lambda s: (NOW() - D.datetime.fromisoformat(s.replace('Z', '+00:00'))).total_seconds() / 3600
PARTS = dict(weather='weather', wx='weather warnings', roads='road notices', water='water notices', burn='burning rules', ferry='the ferry', hwy='highways', bus='school buses', news='news', qc='creeks and wells')
def look(get=get, site=SITE, form=FORM):
    bad, todo = {}, {}
    def test(k, f):
        try: m = f()
        except Exception as x: m = f'It did not answer ({type(x).__name__}: {str(x)[:80]})'
        if m: bad[k] = m
    if site: test('The website', lambda: '' if 'Your County' in get(site + '/') else 'The page came back wrong')
    def status():
        d = json.loads(get(RAW + 'data/status.json'))
        for j in d['jobs'].values():
            if j['limit'] and (not j.get('good') or hours(j['good']) > j['limit']): bad[j['name']] = f"No good update since {j.get('good') or 'it started'}. Visitors see the last good copy. Reason: {j.get('error') or 'none given'}"
            elif j.get('error') and not j['limit']: todo[j['name']] = j['error']
            elif n := '. '.join(x for x in j.get('note', '').split('. ') if x and not x.startswith('Last good copy')): todo[j['name']] = n   # a blocked source is not news, but never hides a job
        todo.update(d.get('hand', {})); return f'The daily update last ran {hours(d["at"]):.0f} hours ago' if hours(d['at']) > 30 else ''
    test('Daily update', status); test('Weather, roads and news', lambda: '' if (h := hours(json.loads(get(RAW + 'today/today.json'))['at'])) < 4 else f'Last updated {h:.1f} hours ago')
    def parts():
        d = json.loads(get(RAW + 'today/today.json')); old = []
        for k, n in PARTS.items():
            v = d.get(k); t = v and (v.get('at') or v.get('lastUpdated')) if k != 'news' else v is not None and d['at']
            if not t or hours(t) > 12: old.append(n)
        return 'Could not be read for 12 hours or more: ' + ', '.join(old) + '. The page tells people to check the source' if old else ''
    test('Parts of Today', parts)
    def review():
        d = json.loads(get(form + '/event/open')); n = d['waiting']
        if n: todo['Events to review'] = f"{n} event{'s are' if n > 1 else ' is'} waiting for you at {form}/stats"
        return '' if d['open'] else 'The form is closed. One of its settings in Cloudflare is missing'
    if form: test('Add an Event', review)
    return bad, todo
def main():
    bad, todo = look()
    for wait in (240, 720):                                     # a passing outage stays quiet
        if bad: time.sleep(wait); bad, todo = look()
    print(json.dumps(dict(bad=bad, todo=todo), ensure_ascii=False, indent=1)); gh = lambda *a: S.run(['gh', *a, '-R', REPO], capture_output=True, text=True, check=True).stdout
    old = [i for i in json.loads(gh('issue', 'list', '--state', 'open', '--json', 'number,title,body')) if i['title'] == TITLE]
    if not bad and not todo:
        for i in old: gh('issue', 'close', str(i['number']), '-c', 'All is well again.')
        return
    body = ''.join(f'## {h}\n' + ''.join(f'- **{k}:** {v}\n' for k, v in d.items()) + '\n' for h, d in (('Broken now', bad), ('To do by hand', todo)) if d)
    if not old: gh('issue', 'create', '--title', TITLE, '--body', body)
    elif {l.split(':**')[0] for l in old[0]['body'].splitlines() if l.startswith('- **')} != {l.split(':**')[0] for l in body.splitlines() if l.startswith('- **')}: gh('issue', 'edit', str(old[0]['number']), '--body', body); gh('issue', 'comment', str(old[0]['number']), '--body', body)
if __name__ == '__main__': main()
