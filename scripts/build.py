"""Runs every updater safely, then writes status.json.

  python scripts/build.py KEEP_FOLDER [--all]

KEEP_FOLDER holds the last good copy of each file (the `data` branch), and what each reader remembers between runs.
For each one: put the last good copy in place, run its updater, check the result. If anything went wrong, the last good
copy goes back and the others carry on. One site having a bad day never blocks the rest or puts a broken file online.
Without --all (a code change, not a timed run), anything refreshed in the last 3 hours is left alone,
unless its own updater or its hand-kept list changed. No AI is used.
"""
import datetime as D, hashlib, json, shutil, subprocess as S, sys
from pathlib import Path
from zoneinfo import ZoneInfo
R = Path(__file__).resolve().parent.parent; PUB = R / 'public'; DATA = R / 'data'; KEEP = Path(sys.argv[1]); KEEP.mkdir(exist_ok=True, parents=True); ALL = '--all' in sys.argv; PY = sys.executable
NOW = D.datetime.now(D.timezone.utc); TODAY = NOW.astimezone(ZoneInfo('America/Toronto')).date(); iso = lambda d: d.strftime('%Y-%m-%dT%H:%M:%SZ'); load = lambda p: json.loads(Path(p).read_text()); days_to = lambda s: (D.date.fromisoformat(s) - TODAY).days
def run(*a, limit=400, ok=(0,)):
    p = S.run([str(x) for x in a], cwd=R, capture_output=True, text=True, timeout=limit); out = (p.stdout + p.stderr).strip(); print(out[-3000:])
    if p.returncode not in ok: raise RuntimeError((out.splitlines() or ['no message'])[-1][:200])
    return out
note = lambda out: out.split('NOTE: ')[-1].splitlines()[0] if 'NOTE: ' in out else ''
def remembered(name, fn):
    """Give a reader what it remembered last time, and keep what it learned only if it worked."""
    k = KEEP / name; home = DATA / name; was = home.read_bytes()
    try: load(k); shutil.copy(k, home); was = k.read_bytes()
    except FileNotFoundError: pass
    except ValueError: print('PROBLEM: the kept copy of', name, 'is damaged. Starting from the one in the project')
    try: r = fn(); shutil.copy(home, k); return r
    except BaseException: home.write_bytes(was); raise
def police():
    remembered('police_kept.json', lambda: run(PY, 'scripts/update_police.py')); d = load(PUB / 'police.json'); assert len(d['items']) >= 10, f'only {len(d["items"])} reports'
    late = -days_to(max(x['e'] for x in d['items'])); return f'The newest police report is {late} days old' if late > 14 else ''
def bus():
    run(PY, 'scripts/update_bus.py'); left = days_to(load(PUB / 'bus.json')['end']); assert left >= 0, 'the timetable has ended'; return f'The bus timetable ends in {left} days. Holidays are listed by hand in update_bus.py' if left < 21 else ''
def events():
    out = remembered('events_kept.json', lambda: run(PY, 'scripts/update_events.py', 'data/events_hand.json', 'data/events_kept.json', 'public/events.json', limit=900, ok=(0, 3)))
    n = sum(1 for e in load(PUB / 'events.json')['events'] for w in e['when'] if w[0] >= TODAY.isoformat()); assert n >= 40, f'only {n} dates'
    series = [x.split(':', 1)[1].strip() for x in out.splitlines() if 'dates to check by hand' in x]; known = {'GIVE A LITTLE BIT - Holiday Group Show', 'Uncorked', 'Flashback February'}; new = [x for x in series if x not in known]
    return '. '.join(x for x in ('Last good copy used for ' + note(out) if note(out) else '', 'New Base31 series, add its dates by hand: ' + ', '.join(new) if new else '') if x)
def rentals():
    run(PY, 'scripts/update_rentals.py')
def council():
    return note(run(PY, 'scripts/check_council.py', KEEP))
#        file           name                updater    alert after this many hours without a good update
JOBS = [('police.json', 'Police reports', police, 74), ('bus.json', 'Bus timetable', bus, 170), ('events.json', 'Events', events, 74), ('rentals.json', 'Licensed rentals', rentals, 0),      # 0: no alarm, because the County's map is sometimes down
         ('', 'Council papers', council, 0)]
MADE_FROM = {'events.json': ('scripts/update_events.py', 'data/events_hand.json')}      # a change to one of these shows on the site right away
mark = lambda f: hashlib.sha256(b''.join((R / x).read_bytes() for x in MADE_FROM.get(f, ()))).hexdigest()[:16] if f in MADE_FROM else ''
def by_hand():
    """Things kept by hand that are about to run out."""
    out = {}; H = load(DATA / 'events_hand.json'); last = max((w[0] for h in H if h.get('src') == 'dukes' for w in h['when']), default=''); g = load(PUB / 'days.json'); f = load(DATA / 'council_facts.json')
    if last and 0 <= days_to(last) < 10: out['Wellington Dukes games'] = f'The list ends {last}. Add playoffs or next season to data/events_hand.json'
    h = load(PUB / 'help.json')
    if -days_to(h['checked']) > 92: out['Community Support'] = f'Phone numbers and hours were last checked on {h["checked"]}'
    if days_to(g['gto']) < 21: out['Garbage days'] = f'The schedule we have ends {g["gto"]}'
    if -days_to(f['checked']) > 45: out['Politics'] = f'Council facts were last checked by hand on {f["checked"]}'
    m = load(PUB / 'more.json')
    if -days_to(m['checked']) > 45: out['Big projects'] = f'Costs and dates were last checked on {m["checked"]}. Update scripts/make_more.py'
    if days_to(m['ice']['b']) < 0 and 9 <= TODAY.month: out['Ice times'] = 'Add the new season to scripts/make_more.py'
    if TODAY.month in (4, 5) and max(x.get('c', '') for x in m['farm']) < TODAY.isoformat(): out['Farmers’ markets'] = 'Add this year’s dates to scripts/make_more.py'
    if days_to(max(g['svc'])) < -7: out['Holiday hours'] = 'Add the next County holidays to days.json'
    return out
def safely(f):
    try: return f()
    except Exception as x: print('PROBLEM: the list of things to do by hand', x); return {'Things kept by hand': f'The reminders could not be worked out ({type(x).__name__}: {str(x)[:80]})'}
if __name__ == '__main__':
    try: st = load(KEEP / 'status.json'); st['jobs']
    except Exception: st = {'jobs': {}}
    for f, name, fn, limit in JOBS:
        k = f or 'council'; o = st['jobs'].get(k, {}); m = mark(f); good = KEEP / f if f else None
        if f and good.exists():
            try: load(good); shutil.copy(good, PUB / f)
            except ValueError: print('PROBLEM: the kept copy of', f, 'is damaged. Starting from the one in the project')
        if not ALL and o.get('good') and not o.get('error') and o.get('from', '') == m and NOW - D.datetime.fromisoformat(o['good'].replace('Z', '+00:00')) < D.timedelta(hours=3): print('==', name, 'is fresh'); continue
        print('==', name); before = (PUB / f).read_bytes() if f and (PUB / f).exists() else None
        try:
            n = fn() or ''
            if f: load(PUB / f); shutil.copy(PUB / f, good)
            st['jobs'][k] = dict(name=name, good=iso(NOW), tried=iso(NOW), error='', note=n, limit=limit, **({'from': m} if m else {}))
        except Exception as x:
            print('PROBLEM:', name, x)
            if before is not None: (PUB / f).write_bytes(before)
            st['jobs'][k] = {'good': '', **o, 'name': name, 'tried': iso(NOW), 'error': str(x)[:200], 'limit': limit}
    st['at'] = iso(NOW); st['hand'] = safely(by_hand); (KEEP / 'status.json').write_text(json.dumps(st, ensure_ascii=False, indent=1))
    print(json.dumps({v['name']: v.get('error') or 'ok' for v in st['jobs'].values()}, ensure_ascii=False)); [print('BY HAND:', a, '-', b) for a, b in st['hand'].items()]
