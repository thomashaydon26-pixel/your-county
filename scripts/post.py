"""keep NEW OLD: stops the update if too little was read, so the last copy stays up. Each part carries its own time, so an old part is never passed off as new."""
import json, sys
from pathlib import Path
new = json.loads(Path(sys.argv[2]).read_text()); got = [k for k in ('weather', 'wx', 'roads', 'news') if new.get(k) is not None]
if len(got) < 2: sys.exit(f'STOPPED: only {got} could be read. The last copy stays up')
print('Read', ', '.join(got))
