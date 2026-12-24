"""Looks for new council minutes on the County's meeting portal, a few times a day at most.

The portal asks robots to stay away. This runs only with the County's permission, for council papers only. So it:
  - only runs when COUNCIL_ON is 'yes' (a setting in GitHub), - never makes more than 3 checks in 24 hours,
  - names itself, waits 5 seconds between pages, - opens one page per check, and papers only for a meeting it has not read.
A normal check is one page. If the portal refuses, it stops for the day and does not try another way in.

New recorded votes go to council_new.json. They are NOT shown on the site until someone writes a plain title for each in data/votes_words.json.
Usage: check_council.py KEEP_FOLDER [--list SAVED_PAGE.html]     (--list tests with a saved page and visits nothing)
"""
import datetime as D, html, json, os, re, subprocess as S, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent)); import read_votes
B = 'https://princeedwardcounty.civicweb.net'; AGENT = 'YourCounty/1.0 (community site; council papers, by permission of the County; yourcommunitydashboard@gmail.com)'
START, MOST = 3649, 3; KEEP = Path(sys.argv[1]); STATE = KEEP / 'council_new.json'; NOW = D.datetime.now(D.timezone.utc); iso = lambda d: d.strftime('%Y-%m-%dT%H:%M:%SZ'); DATA = Path(__file__).resolve().parent.parent / 'data'
def get(path, out=None):
    time.sleep(5); r = S.run(['curl', '-sS', '-L', '--fail', '-m', '120', '--max-filesize', '60000000', '-A', AGENT, *(['-o', str(out)] if out else []), B + path], capture_output=True)
    if r.returncode: raise OSError('the portal did not answer: ' + r.stderr.decode('utf-8', 'replace').strip()[:90])
    return r.stdout.decode('utf-8', 'replace')
def meetings(page):
    return [(D.datetime.strptime(d.strip(), '%d %b %Y').date().isoformat(), i, re.sub(r'\s+', ' ', html.unescape(t)).strip()) for i, d, t in re.findall(r'MeetingButton(\d+)".*?item-button-date">([^<]+)</div>\s*<div[^>]*title="([^"]*)"', page, re.S)]
def main():
    st = json.loads(STATE.read_text()) if STATE.exists() else dict(checks=[], read=['3649', '3650', '3647'], votes=[]); saved = sys.argv[3] if sys.argv[2:3] == ['--list'] else ''
    if not saved and os.environ.get('COUNCIL_ON') != 'yes': print('Council checks are off'); return
    st['checks'] = [c for c in st['checks'] if NOW - D.datetime.fromisoformat(c.replace('Z', '+00:00')) < D.timedelta(hours=24)]
    if len(st['checks']) >= MOST: print(f'Already checked {MOST} times in 24 hours. Waiting'); return
    if not saved: st['checks'].append(iso(NOW)); STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1))      # counted before it asks, so a failure counts too
    try: M = meetings(Path(saved).read_text(errors='replace') if saved else get(f'/Portal/MeetingInformation.aspx?Id={START}'))
    except OSError as x: st['checks'] = [iso(NOW)] * MOST; STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1)); sys.exit(f'STOPPED for 24 hours: {x}')
    if len(M) < 50: sys.exit(f'STOPPED: only {len(M)} meetings in the list. The page may have changed')
    today = NOW.date().isoformat(); new = [m for m in M if m[1] not in st['read'] and '2026-12-15' < m[0] <= today]; print(len(M), 'meetings listed, newest', M[0][0], '|', len(new), 'not read yet')
    if saved: return
    done = {(v['d'], v['motion']) for v in json.loads((DATA / 'votes_read.json').read_text())}; st['votes'] = [v for v in st['votes'] if (v['d'], v['motion']) not in done]
    have = {(v['d'], v['motion']) for v in json.loads((DATA / 'votes_read.json').read_text()) + st['votes']}
    for d, i, t in sorted(new)[:1]:                             # one meeting's papers per check
        docs = re.findall(r'/document/\d+[^"\'<> ]*', get(f'/Portal/MeetingInformation.aspx?Id={i}'))
        if not docs: print('no papers yet for', d); break
        pdf, txt = Path('/tmp/council.pdf'), Path(f'/tmp/{d}_{i}.txt'); get(html.unescape(docs[0]), pdf); S.run(['pdftotext', '-layout', str(pdf), str(txt)], check=True)
        if len(txt.read_text(errors='replace')) < 2000: raise ValueError('the papers could not be read as text')
        for v in read_votes.read(str(txt)):
            if (v['d'], v['motion']) in have or not v['ok']: continue
            have.add((v['d'], v['motion'])); st['votes'].append({k: x for k, x in v.items() if k not in ('before', 'text')}); print('  new recorded vote', v['d'], v['motion'], v['res'], v['tot'])
        st['read'].append(i)
    STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1))
    if st['votes']: print(f'NOTE: {len(st["votes"])} new recorded votes need a plain title before they show on the site')
if __name__ == '__main__': main()
