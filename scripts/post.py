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
if __name__ == '__main__':
    try: old = json.loads(Path(sys.argv[3]).read_text())
    except Exception: old = {}
    c, w = verdict(json.loads(Path(sys.argv[2]).read_text()), old, D.datetime.now(D.timezone.utc)); print(w); sys.exit(c)
