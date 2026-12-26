"""The rules that read prices, repeat days, places and times out of event write-ups. No visits are made."""
import sys; from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts')); import json, update_events as u
bad = []
def ck(n, got, want): print(('  ok    ' if got == want else '  FAIL  ') + n + ('' if got == want else f' -> {got!r}, not {want!r}')); got == want or bad.append(n)
for s, w in (('December 26 | 6-8pm $12 + the cost of your pottery', 'From $12'), ('No cover, just a $10 deposit to reserve', '$10 deposit'), ('Weekend passes: $65', '$65'), ('Adults $20, children $10', 'From $10'), ('Win a $500 prize', ''), ('We raised $4,000 last year', ''), ('Come on out', ''), ('Tickets are $1,250.50', '$1250.50')): ck('Price: ' + s, u.told(s), w)
for s, d, w in (('every first Friday of the month', '2027-01-03', True), ('every first Friday of the month', '2027-02-05', False), ('on the 2nd Friday of every month', '2027-01-10', True), ('on the 2nd Friday of every month', '2027-01-08', False), ('the last Sunday of the month', '2027-01-31', False), ('the last Sunday of the month', '2027-01-24', True), ('every first and third Friday', '2027-01-15', False), ('Every Friday night', '2027-01-15', False)): ck(f'Repeat: {s}, {d}', u.off_day(dict(d=s, w=[d])), w)
E_ = dict(title='Soups On Picton', start_date='2099-01-01 11:00:00', end_date='2099-01-01 13:00:00', venue=[], url='x', description='<p>With the Andrew, the HOPE Centre and the Lions Club we offer a free soup lunch every Thursday from 11:30am to 1:00 p.m. at the HOPE Centre, 46 King Street, Picton.</p>', cost='')
u.get = lambda url: json.dumps(dict(events=[E_], total_pages=1)); o = u.county()[0]; ck('A lunch is at the place it says it is', o['p'], 'H.O.P.E. Centre'); ck('and at the time it says', o['w'][1:], ['11:30', '13:00']); ck('and is free', o['f'], True)
print('All event rules read correctly' if not bad else f'{len(bad)} FAILED'); sys.exit(bool(bad))
