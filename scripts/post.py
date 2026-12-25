"""keep NEW OLD: stops the update if too little was read, so the last copy stays up. Each part carries its own time, so an old part is never passed off as new.
One missed run is common, because a source sometimes does not answer GitHub. It exits with 3, which is quiet, while the last copy is under 4 hours old. After that it fails, and GitHub emails the owner."""
import datetime as D, json, sys
from pathlib import Path
def verdict(new, old, now):
    """(exit code, words)"""
    got = [k for k in ('weather', 'wx', 'roads', 'news') if new.get(k) is not None]
    if len(got) >= 2: return 0, 'Read ' + ', '.join(got)
    try: h = (now - D.datetime.fromisoformat(old['at'].replace('Z', '+00:00'))).total_seconds() / 3600
    except Exception: h = 1e9
    return (3, f'SKIPPED: only {got} could be read. The last copy is {h:.1f} hours old and stays up') if h < 4 else (1, f'STOPPED: only {got} could be read, and the last copy is too old')
def carry(new, old, now):
    """A part that could not be read keeps its last good copy, with the time it was really read. The page hides each part once it is too old."""
    age = lambda t: (now - D.datetime.fromisoformat(t.replace('Z', '+00:00'))).total_seconds() / 3600; kept = []
    for k, v in new.items():
        o = old.get(k)
        try:
            if k != 'news' and v is None and isinstance(o, dict) and age(o.get('at') or o['lastUpdated']) < 72: new[k] = o; kept.append(k)
        except Exception: pass          # an old copy that cannot be read is no use
    miss = new.pop('news_miss', [])     # newsrooms that did not answer: their stories from last time stay, while they are under 4 days old
    try:
        all_ = 'news' in new and new['news'] is None; have = {x['u'] for x in new.get('news') or []}; was = [x for x in old.get('news') or [] if (all_ or x['o'] in miss) and x['u'] not in have and age(x['at']) < 96]
        if was: new['news'] = sorted((new.get('news') or []) + was, key=lambda x: x['at'], reverse=True)[:5]; kept.append('news')
    except Exception: pass
    return kept
if __name__ == '__main__':
    try: old = json.loads(Path(sys.argv[3]).read_text())
    except Exception: old = {}
    new = json.loads(Path(sys.argv[2]).read_text()); now = D.datetime.now(D.timezone.utc); c, w = verdict(new, old, now) if sys.argv[1] == 'keep' else (0, 'Carry only'); print(w)
    if not c: k = carry(new, old, now); Path(sys.argv[2]).write_text(json.dumps(new, ensure_ascii=False, separators=(',', ':'))); print('Kept from last time:', ', '.join(k) or 'nothing')
    sys.exit(c)
