"""Puts two things into public/politics.json: the "Compare with" lines, and the road work the County planned for 2026.

Every number is dollars out of each $100 of what services cost after their own fees and grants, before general income such as provincial
grants. The County's come from the budget already in politics.json. Usage: python scripts/make_compare.py
"""
import json
from pathlib import Path
F = Path(__file__).resolve().parent.parent / 'public/politics.json'; P = json.loads(F.read_text()); S = {x[3]: x[2] for x in P['budget']['spend']}
BYLAW = round(next(v for n, v in P['parts']['Police and fire'][1] if n == 'Bylaw enforcement'))      # moved to planning: the others count it there
ROWS = ['Police, fire and flood control', 'Roads, transit and repairs', 'Parks, recreation and culture', 'Housing and social services', 'City or County hall', 'Planning and business', 'Garbage and environment', 'Health']
ME = [S['Police and fire'] - BYLAW, S['Roads and transit'], S['Parks and recreation'], S['Social services'], S['County hall'], S['Planning and business'] + BYLAW, S['Waste'], S['Health']]
# Why two numbers differ. A sentence marked with a place shows only beside that place.
WHY = [[['', 'The County pays the OPP. Belleville and Kingston run their own police.']],
       [['Belleville', 'The County looks after about 1,100 kilometres of roads.'], ['Kingston', 'Kingston’s fund for all big repairs is counted here, and it covers buildings and vehicles too.']],
       [['', 'Both include the library.']],
       [['Belleville', 'Belleville pays Hastings County to run these.'], ['Kingston', 'Kingston runs its own.'], ['', 'The County pays a shared service and runs its own long-term care home.']],
       [['', 'The County counts insurance and savings for buildings here.'], ['Kingston', 'Kingston counts building savings with roads.']],
       [['', 'The County counts community programs and communications here. By-law enforcement is here too, not with police.'], ['Kingston', 'Kingston counts communications with City hall.']],
       [['Belleville', 'Belleville’s includes storm drains.'], ['Kingston', 'Both include garbage and green bin pickup.']],
       [['Belleville', 'The County and Belleville pay for paramedics here.'], ['Kingston', 'The County pays for paramedics here. Kingston homes pay for them through a separate County of Frontenac charge.']]]
# Add a city here: one line, thousands of dollars in the order of ROWS.
CITIES = [
    ('Belleville', [52_788, 32_602 + 505, 24_646, 14_822, 9_369, 4_836, 2_658, 7_093], 'https://www.yourbelleville.ca/politics/'),      # the 2026 column of its 2027 working draft budget, December 15, 2026. Engineering is with roads
    ('Kingston', [96_994, 107_580, 33_437, 32_749, 31_844, 8_152, 8_936, 3_959], 'https://www.cityofkingston.ca/council-and-city-administration/budgets-and-finances/'),      # its 2026 budget, final January 21, 2026
]
share = lambda L: [round(v / sum(L) * 100, 2) for v in L]
P['compare'] = dict(me='Your County', rows=ROWS, why=WHY, v=share(ME), cities=[dict(name=n, v=share(L), site=u) for n, L, u in CITIES])
assert all(len(c['v']) == len(ROWS) and abs(sum(c['v']) - 100) < .05 for c in P['compare']['cities'])
# Road and bridge jobs in the 2026 Tax Supported Capital Budget, dollars. Bowery Street is two lines there
FIX = [('Rural roads', 4_500_000), ('Barker Street rebuild, Picton', 3_899_453), ('County Road 3 rebuild', 3_107_800), ('Outlet bridge, County Road 18', 2_190_100), ('Bowery Street rebuild, Picton', 1_345_700 + 487_900), ('Fry Road culvert', 600_000), ('King Street parking lot, Picton', 264_500),
       ('Disraeli Street extension', 183_200), ('Consecon sidewalk', 136_200), ('Lights at intersections', 85_800), ('Slowing traffic', 48_800)]
assert sum(v for _, v in FIX) == 14_059_353 + 2_790_100      # the plan's own totals for roads and for bridges
P['budget']['fix'] = dict(text='The $22.6 million plan for 2026 had $14.1 million for roads and $2.8 million for bridges. About half was to come from savings and half from grants, so it is not part of the amount above.', rows=FIX)
F.write_text(json.dumps(P, ensure_ascii=False, separators=(',', ':')))
for i, r in enumerate(ROWS): print(f'{r:34}', *(f'{L[i]:7.2f}' for L in [P['compare']['v']] + [c['v'] for c in P['compare']['cities']]))
