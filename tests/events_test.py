"""The rules that read prices, repeat days, places and times out of event write-ups. No visits are made."""
import sys; from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts')); import json, update_events as u
bad = []
def ck(n, got, want): print(('  ok    ' if got == want else '  FAIL  ') + n + ('' if got == want else f' -> {got!r}, not {want!r}')); got == want or bad.append(n)
for s, w in (('December 26 | 6-8pm $12 + the cost of your pottery', 'From $12'), ('No cover, just a $10 deposit to reserve', '$10 deposit'), ('Weekend passes: $65', '$65'), ('Adults $20, children $10', 'From $10'), ('Win a $500 prize', ''), ('We raised $4,000 last year', ''), ('Come on out', ''), ('Tickets are $1,250.50', '$1250.50')): ck('Price: ' + s, u.told(s), w)
for s, d, w in (('every first Friday of the month', '2027-01-03', True), ('every first Friday of the month', '2027-02-05', False), ('on the 2nd Friday of every month', '2027-01-10', True), ('on the 2nd Friday of every month', '2027-01-08', False), ('the last Sunday of the month', '2027-01-31', False), ('the last Sunday of the month', '2027-01-24', True), ('every first and third Friday', '2027-01-15', False), ('Every Friday night', '2027-01-15', False)): ck(f'Repeat: {s}, {d}', u.off_day(dict(d=s, w=[d])), w)
E_ = dict(title='Soups On Picton', start_date='2099-01-01 11:00:00', end_date='2099-01-01 13:00:00', venue=[], url='x', description='<p>With the Andrew, the HOPE Centre and the Lions Club we offer a free soup lunch every Thursday from 11:30am to 1:00 p.m. at the HOPE Centre, 46 King Street, Picton.</p>', cost='')
u.get = lambda url: json.dumps(dict(events=[E_], total_pages=1)); o = u.county()[0]; ck('A lunch is at the place it says it is', o['p'], 'H.O.P.E. Centre'); ck('and at the time it says', o['w'][1:], ['11:30', '13:00']); ck('and is free', o['f'], True)
R_ = dict(status='Public', slug='fest', name='Winter Fest', start='2099-03-13T10:00:00.000-05:00', end='2099-03-13T17:00:00.000-05:00', rrule=dict(freq='DAILY', until='2099-03-15T04:00:00.000Z', interval=None), description='', tags=[])
u.LAST = '2099-12-31'; u.get = lambda url: '<script id="__NEXT_DATA__">' + json.dumps(dict(props=dict(pageProps=dict(dehydratedState=dict(queries=[dict(queryKey=['events'], state=dict(data=dict(records=[R_], current_page=1, total_pages=1)))]))))) + '</script>'
ck('A run that ends at midnight does not take in the next day', [o['w'][0] for o in u.visit()], ['2099-03-13', '2099-03-14'])
u.get = lambda url: '<article class="eventlist-event eventlist-event--upcoming"><a href="/events/duo" class="eventlist-title-link">A Winter Concert.</a><time class="event-date" datetime="2099-03-07"></time><time class="event-time-localized-start" datetime="x">2:30 p.m.</time><time class="event-time-localized-end" datetime="x">12:15 a.m.</time><div class="eventlist-description">Tickets $30 at the door.</div></article>'
o = u.andrew()[0]; ck('The Andrew: name, date, times and price', (o['t'], o['w'], o['m']), ('A Winter Concert', ['2099-03-07', '14:30', '00:15'], '$30'))
B_ = [dict(id=1, title='Uncorked: A Wine Education Series', slug='uncorked', startDateTime='2099-01-28T22:30:00.000Z', endDateTime='2099-04-22T23:30:00.000Z'), dict(id=2, title='Winter Talks', slug='winter-talks', startDateTime='2099-01-28T22:30:00.000Z', endDateTime='2099-04-22T23:30:00.000Z')]
u.get = lambda url: 'self.__next_f.push([1,"' + json.dumps(json.dumps(B_))[1:-1] + '"])'; u.HANDMADE[:] = [dict(t='Uncorked: Wine, Simplified', link='https://www.base31.ca/district/events/uncorked')]
import contextlib, io, health
with contextlib.redirect_stdout(io.StringIO()) as said: u.base31()
ck('Base31: only a series that is not listed yet asks for its dates', [x.split(': ', 1)[1] for x in said.getvalue().splitlines()], ['Winter Talks'])
def told(note):
    now = health.NOW().isoformat(); st = dict(at=now, hand={}, jobs=dict(e=dict(name='Events', good=now, error='', note=note, limit=74))); td = {k: dict(at=now) for k in health.PARTS} | dict(at=now, news=[])
    return health.look(lambda a: json.dumps(st if 'status' in a else td), '', '')
ck('A blocked source stays quiet', told('Last good copy used for Eventbrite (www.eventbrite.ca did not answer (curl: (22) error: 405))'), ({}, {}))
ck('but never hides a job to do', told('Last good copy used for Eventbrite (www.eventbrite.ca did not answer). New Base31 series, add its dates by hand: Winter Talks'), ({}, {'Events': 'New Base31 series, add its dates by hand: Winter Talks'}))
print('All event rules read correctly' if not bad else f'{len(bad)} FAILED'); sys.exit(bool(bad))
