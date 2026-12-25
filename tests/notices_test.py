"""Checks how water and burning notices are read, with made-up and past notices.   python3 tests/notices_test.py"""
import datetime as D, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import update_today as T
bad = 0
def check(n, got, want):
    global bad; ok = got == want; bad += not ok; print('  ok   ' if ok else '  FAIL ', n, '' if ok else f'-> {got}')
N = lambda d, t, c='': dict(date=d + 'T09:00:00', link='https://www.thecounty.ca/' + str(abs(hash(d + t))), title=dict(rendered=t), content=dict(rendered=c)); day = D.date.fromisoformat
W = lambda J, d: [(x['w'], x['k'], x['d']) for x in T.boil(J, day(d))]
A = N('2027-01-04', 'Boil water advisory for Consecon/Carrying Place Drinking Water System'); B = N('2027-01-05', 'Boil water advisory remains in effect for Consecon/Carrying Place Drinking Water System'); C = N('2027-01-07', 'Boil water advisory lifted for all users in Consecon/Carrying Place Drinking Water System')
CC = 'Consecon and Carrying Place'
check('a boil-water notice shows', W([A], '2027-01-04'), [(CC, 'boil', '2027-01-04')])
check('an update keeps the first date', W([B, A], '2027-01-06'), [(CC, 'boil', '2027-01-04')])
check('it goes away when lifted', W([C, B, A], '2027-01-07'), [])
check('lifting one place leaves another up', W([A, N('2027-01-05', 'Boil water advisory for Wellington'), C], '2027-01-08'), [('Wellington', 'boil', '2027-01-05')])
check('Wellington on the Lake is not Wellington', W([N('2027-01-05', 'Boil water advisory in Wellington on the Lake')], '2027-01-05')[0][0], 'Wellington on the Lake')
check('partly lifted stays up', len(W([A, N('2027-01-06', 'Boil water advisory partially lifted in Consecon')], '2027-01-06')), 1)
check('a place it does not know still shows', W([N('2027-01-05', 'Boil water advisory in effect')], '2027-01-06'), [('', 'boil', '2027-01-05')])
check('“do not drink” shows as its own kind', W([N('2027-01-05', 'Do not drink water notice for Picton')], '2027-01-06')[0][1], 'drink')
check('beach notices are left out', W([N('2027-01-05', 'Water quality advisory at Wellington beach')], '2027-01-06'), [])
K = lambda t, posted, d, c='': [(x['k'], x['w'], x['a'], x['b']) for x in T.works([N(posted, t, c)], day(d))]
check('a repair', K('Emergency water service repairs on Church Street (Picton) December 16', '2026-12-15', '2026-12-16'), [('Emergency repair', 'Church Street, Picton', '2026-12-16', '2026-12-16')])
check('gone the day after', K('Emergency water service repairs on Church Street (Picton) December 16', '2026-12-15', '2026-12-17'), [])
check('no town in brackets', K('Watermain repairs on Bloomfield Main Street December 3', '2026-12-02', '2026-12-03'), [('Water work', 'Bloomfield Main Street', '2026-12-03', '2026-12-03')])
check('flushing over a week', K('Watermain flushing and hydrant maintenance program (Picton) October 5 – 9', '2026-10-02', '2026-10-07'), [('Flushing', 'Picton', '2026-10-05', '2026-10-09')])
check('flushing over a month end', K('Watermain flushing & hydrant maintenance in Picton continues April 27 – May 1', '2026-04-24', '2026-04-30'), [('Flushing', 'Picton', '2026-04-27', '2026-05-01')])
check('flushing with the end date in the text', K('Watermain flushing and hydrant maintenance program to begin in Wellington August 31', '2026-08-28', '2026-09-08', 'August 31 – September 11, 2026 : all addresses'), [('Flushing', 'Wellington', '2026-08-31', '2026-09-11')])
check('project updates are left out', K('Update on Wellington trunk watermain and sanitary sewer project', '2026-11-10', '2026-11-10'), [])
P = lambda s: f'<div id="RiskLevelGauge" style="x"></div>\n<h4 style="y">{s}</h4>'; Q = lambda s, J=(), d='2027-04-03': T.burning(P(s), J, day(d))
check('fires allowed', Q('All fires are permitted at this time.'), 'ok')
check('partial ban', Q('Partial burn ban. Small campfires only.'), 'partial')
check('full ban', [Q('No fires are permitted at this time.'), Q('Fires are not permitted at this time.'), Q('Full burn ban in effect.')], ['no'] * 3)
check('words it does not know are never read as fine', [Q('All fires are permitted except brush piles.'), Q('Extreme'), Q(''), T.burning('<html></html>', [], day('2027-04-03'))], [''] * 4)
check('a fresh ban notice beats an old page', Q('All fires are permitted at this time.', [N('2027-04-02', 'Full burn ban in effect April 2')]), '')
check('a lifted notice does not', Q('All fires are permitted at this time.', [N('2027-04-02', 'Full burn ban in effect April 2'), N('2027-04-03', 'NOTICE: Partial burn ban lifted')]), 'ok')
G = lambda s: T.sailings('<p>Glenora Ferry schedule</p> <p>Ferries operate from 06:00 to 01:15 (6 a.m. to 1:15 a.m.)</p>' + s + ' Contact information for the Glenora Ferry')
check('winter sailings', G('Beginning October 13, 2026, the ferry departs: Glenora at :00 and :30 each hour Adolphustown at :15 and :45 each hour'), 'half')
check('summer sailings', G('Between 10:15 a.m. and 7:45 p.m. ferries depart every 15 minutes. All other times: Glenora on the hour and half-hour, Adolphustown at :45 and :15'), 'quarter')
check('sailings it does not know show no times', [G('Glenora at :10 and :40 Adolphustown at :25 and :55'), T.sailings(''), G('Glenora at :00 and :30, Adolphustown at :15 and :45, every 15 minutes at busy times')], [''] * 3)
F = lambda s, d='None': T.status511([dict(LocationDescription='Wolfe Island', Status='Not In Service', Details=''), dict(LocationDescription='Glenora Ferry Service (Adolphustown - Glenora)', Status=s, Details=d)])
check('ferry status', [F(s)['k'] for s in ('In Service', 'In Service Off Schedule', 'Not In Service', 'Not in Service', 'No Status Available', 'Surprise')], ['on', 'late', 'off', 'off', '', ''])
check('ferry details', [F('In Service', 'The ferry is in regular service')['x'], F('Not In Service', 'Out of service due to high winds')['x']], ['', 'Out of service due to high winds'])
check('a planned ferry change shows the week before', [(x['a'], x['b']) for x in T.ferry_notices([N('2026-02-06', 'NOTICE: Glenora Ferry temporary service change February 10')], day('2026-02-07'))], [('2026-02-10', '2026-02-10')])
check('and goes after', T.ferry_notices([N('2026-02-06', 'NOTICE: Glenora Ferry temporary service change February 10'), N('2026-02-10', 'Glenora Ferry returns to service')], day('2026-02-11')), [])
R = lambda c: T.conditions([dict(RoadwayName='62', LocationDescription='From Crofton to Bloomfield ', Condition=c, Visibility='Good', Drifting='No', LastUpdated=1798148313)])[0]
check('highway conditions', [(R(c)['c'], R(c)['bad']) for c in (['Bare and dry road'], ['Bare and wet road', 'Partly ice covered'], ['Something New'])], [(['dry'], False), (['wet', 'some ice'], True), (['something new'], True)])
E_ = lambda **k: T.incidents([{**dict(RoadwayName='Highway 62', Latitude=44.05, Longitude=-77.3, EventType='closures', IsFullClosure=True, Description='Closed at Crofton', StartDate=1, PlannedEndDate=None), **k}], T.NOW)
check('highway closures, in the County only', [len(E_()), E_()[0]['k'], len(E_(RoadwayName='401')), len(E_(Latitude=44.5)), len(E_(PlannedEndDate=5)), len(E_(Latitude=None))], [1, 'Closed', 0, 0, 0, 0])
import datetime as D_
FK = [('WATERSHED CONDITIONS STATEMENT – WATER SAFETY ISSUED FOR THE QUINTE WATERSHED', 'safety'), ('QUINTE CONSERVATION REMOVES FLOOD WATCH DUE TO RECEDING WATER LEVELS', ''), ('QUINTE CONSERVATION EXTENDS FLOOD WATCH DUE TO WEEKEND RAINFALL', 'watch'), ('WATER CONDITIONS STATEMENT - FLOOD OUTLOOK DUE TO RAINFALL', 'outlook'),
      ('FLOOD OUTLOOK REDUCED TO WATER SAFETY STATEMENT FOR INLAND LAKES', 'safety'), ('QUINTE CONSERVATION ISSUES SHORELINE CONDITIONS STATEMENT – STORM SURGE AND WAVES', 'shore'), ('QUINTE CONSERVATION ISSUES FLOOD WARNING', 'warning'), ('WINTER/SPRING CONDITIONS OUTLOOK', '')]
check('creek and flood headlines', [T.flood_kind(t) for t, _ in FK], [k for _, k in FK])
d = D_.date(2026, 12, 21); check('when a creek notice ends', [T.until('This message will be in effect until (or updated before) January 5, 2027', d).isoformat(), T.until('No date here', d).isoformat()], ['2027-01-05', '2026-12-28'])
W_ = lambda t, day=d: (T.low([(day, t, 'u')], D_.date(2026, 12, 25)) or {}).get('l', 0)
check('low water levels', [W_('QUINTE CONSERVATION DECLARES LEVEL 3 LOW WATER CONDITION'), W_('2025 - 08 -14 Level 1 - Low Water Condition'), W_('2026-01-15 Normal Water Condition'), W_('LEVEL 2 LOW WATER CONDITION', D_.date(2026, 6, 1))], [3, 1, 0, 0])
check('an ended creek notice is not shown', T.flood([(d, 'FLOOD WATCH', 'u')], lambda u: 'in effect until December 23, 2026', D_.date(2026, 12, 25)), None)
import update_rentals as RN
check('rentals: address and licence only, inside the County', RN.rows({'features': [{'attributes': {'LicenceID': 'ST-1', 'StreetAdd': '12 Main St ', 'Status': 'Active', 'Owner': 'x'}, 'geometry': {'x': -77.1, 'y': 44.0}}, {'attributes': {'LicenceID': 'ST-2', 'StreetAdd': '5 Far Rd'}, 'geometry': {'x': -79, 'y': 44}}, {'attributes': {'LicenceID': 'ST-3', 'StreetAdd': '9 Elm St', 'Status': 'Expired'}, 'geometry': {'x': -77.1, 'y': 44}}]}), [['ST-1', '12 Main St', 44.0, -77.1]])
import post
P_ = lambda new, at: post.verdict(new, dict(at=at) if at else {}, D_.datetime(2026, 12, 25, 10, 30, tzinfo=D_.timezone.utc))[0]
check('a missed run is quiet, a long gap is not', [P_(dict(weather=1, news=[]), None), P_(dict(news=[1]), '2026-12-25T09:25:00Z'), P_(dict(news=[1]), '2026-12-25T05:00:00Z'), P_(dict(news=[1]), None)], [0, 3, 1, 1])
print('All notices read correctly' if not bad else f'{bad} PROBLEMS'); sys.exit(bool(bad))
