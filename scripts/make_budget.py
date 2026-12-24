"""Builds data/budget_2026.json: where each $100 of County spending goes, with the parts of each box.

Source: the approved 2026 Tax Operating Budget (PEC-2026-TAX-OPERATING-BUDGET-UPDATED-FOR-WEBSITE.pdf). Figures are the cost
of each service after its own fees and grants, 2025 and 2026. The County files some costs, such as the library, social housing
and road savings, under "Corporate Management"; here they sit with the service they pay for. Nothing is left out: the script
stops unless both years add up exactly to the County's "Total To Be Raised", and unless every figure is printed in the budget.
Usage: make_budget.py BUDGET_TEXT (from pdftotext -layout)
"""
import json, re, sys
from pathlib import Path
T = Path(sys.argv[1]).read_text(); NUM = {int(x.replace(',', '')) for x in re.findall(r'\d[\d,]*\d|\d', T)}
RAISED = (54011445, 56867895)
# name on the box, longer name, icon, one line about it, note, then [part, 2025, 2026]. A tuple is several printed lines added up (minus for income)
A = [
 ('Roads and transit', 'Roads, bridges and transit', 'road', 'Getting around the County in every season.', 'Savings are set aside now for bigger road jobs later. Parking is not here because its fees cover its cost.', [
  ['Road crews and running costs, after fees', (3847480, -315000), (4915565, -155000)], ['Savings for rebuilding roads', 4832724, 3943256], ['Plowing and salting', 2817468, 2642425], ['Fixing road surfaces', 2307700, 2291162], ['Engineering staff', 1244496, 1447739],
  ['Trucks, equipment and garages', 849309, 953445], ['Ditches, mowing and roadsides', 819500, 840000], ['Mapping', 360758, 566958], ['Loan payments for roads and gravel pits', (319492, 157618), (328652, 157618)], ['Finding buried pipes and cables', 237105, 300491], ['Buses, after fares and grants', 251125, 245724],
  ['Streetlights', 201600, 211600], ['Bridges', 148000, 148000], ['Road signs', 86000, 86000], ['Rural internet and other costs', (241131, 3000), (29162, 3000)], ['Gravel pits', 12940, 0]]),
 ('Police and fire', 'Police, fire and protection', 'shield', 'Keeping people safe, including police, firefighters and flood control.', 'Building permits are not here because permit fees cover their cost.', [
  ['Police (OPP), after savings and grants', 4585704, 4818397], ['Fire service', 3723542, 4130200], ['Savings for fire trucks and equipment', 600000, 713815], ['Quinte Conservation, for flood control and local rivers', 719485, 732446], ['Bylaw enforcement', 483666, 598971], ['Loan payments for fire services', 220723, 220723]]),
 ('County hall', 'County hall', 'hall', 'The people and systems that keep the County running.', '', [
  ['Computers and technology', 2516799, 2522410], ['Finance and tax billing', 1800330, 2066216], ['Human resources', 986267, 1463402], ['Savings for buildings and other projects', 935000, 1085000], ['Insurance', 841572, 984254], ['Clerk’s office', 1124796, 942584], ['Council', 887957, 882440], ['Chief Administrative Officer’s office', 569058, 754776],
  ['Property assessment, done by MPAC', 551880, 562918], ['Studies', 225000, 225000], ['The 2026 election, after savings', 48200, 132500], ['Bank fees and tax rebates', (18000, 22000), (35000, 18000)], ['One-time 2025 costs: builder fee discounts, climate work and savings', (400000, 100000, 275000), 0]]),
 ('Parks and recreation', 'Recreation, parks and culture', 'tree', 'Places to play, skate, read and remember.', 'These are the costs left after fees such as ice rentals.', [
  ['Arenas and community centres', 1711889, 2264827], ['Prince Edward County Public Library', 1802570, 1852031], ['Looking after County buildings and grounds', 1041809, 1184259], ['Museums', 1009159, 1072103], ['Trails and outdoor spaces', 550075, 901194], ['Parks', 647520, 336206], ['Community halls', 279150, 303800], ['Harbours, docks and marina', 242400, 259554],
  ['Loan payments for the Wellington community centre', 184171, 184171], ['Prince Edward Fitness and Aquatic Centre', 70000, 150000]]),
 ('Social services', 'Social and family services', 'people', 'Help for people who need housing, income or long-term care, and grants to local groups.', 'Prince Edward-Lennox and Addington Social Services runs social housing and social assistance, and the County pays a share.', [
  ['Social housing', 1414072, 1442353], ['Loan payments for the new H.J. McFarland long-term care home', 0, 1330000], ['Grants to community groups', 1054799, 1016741], ['H.J. McFarland Memorial Home, after fees and grants', 27429, 919930], ['Social assistance', 843503, 860373], ['Affordable housing', (140892, 100000), (423085, 100000)], ['Savings for the long-term care home', 596186, 461083], ['Community safety plan', 0, 52000]]),
 ('Health', 'Health and ambulance', 'heart', 'Paramedics and public health. Most health care is paid for by the Province, not the County.', '', [
  ['Paramedics, after provincial grants', 2743703, 3192447], ['Public health unit', 595043, 603688], ['Bringing doctors here', 390000, 400500], ['Hospital support and building', (40000, 120238), (40000, 120238)], ['Cemeteries', 190700, 157300], ['Loan payments for ambulances', 57072, 57072]]),
 ('Planning and business', 'Planning, business and community programs', 'plan', 'Deciding what gets built, and working with businesses and residents.', '', [
  ['Community programs, communications and business support', 1955693, 2230193], ['Planning and development approvals', 909924, 900045]]),
 ('Waste', 'Garbage and recycling', 'bin', 'Curbside pickup and the seven waste sites.', 'Bag tags and waste site fees bring in $1.4 million, which is already taken off.', [
  ['Garbage pickup and waste sites, after fees', (2123636, -1441184), (2443365, -1414022)], ['Green bin pickup', 294103, 299400], ['Recycling', 1060484, 266500], ['Savings for waste services', 65000, 65000], ['Trash Bash clean-up', 3800, 4900]])]
INCOME = [['Provincial grants, penalties, interest and other income', 6670495, 8717300], ['Sale of surplus land and property', 75400, 595650], ['Court fines', 123921, 141011], ['Gravel pits', 0, 3329]]
add = lambda v: sum(v) if isinstance(v, tuple) else v
for _, _, _, _, _, L in A:
    for n, a, b in L:
        for v in (*(a if isinstance(a, tuple) else (a,)), *(b if isinstance(b, tuple) else (b,))):
            if v and abs(v) not in NUM: sys.exit(f'STOPPED: {v} ({n}) is not printed in the budget')
tot = [sum(add(x[y]) for z in A for x in z[5]) for y in (1, 2)]; inc = [sum(x[y] for x in INCOME) for y in (1, 2)]
for i, y in enumerate((2025, 2026)):
    print(y, f'spending {tot[i]:,} less income {inc[i]:,} = {tot[i] - inc[i]:,}; County total {RAISED[i]:,}')
if [t - i for t, i in zip(tot, inc)] != list(RAISED): sys.exit('STOPPED: the boxes do not add up to the County’s total.')
k = lambda v: round(add(v) / 1000, 1); S, P = [], {}
for s, n, ic, d, note, L in A:
    S.append([n, round(sum(add(x[1]) for x in L) / 1000), round(sum(add(x[2]) for x in L) / 1000), s, ic]); P[s] = [d, [[x[0], k(x[2])] for x in L if add(x[2])], note]
S.sort(key=lambda x: -x[2]); (Path(__file__).resolve().parent.parent / 'data' / 'budget_2026.json').write_text(json.dumps(dict(spend=S, parts=P, total=tot, income=inc, raised=RAISED), ensure_ascii=False, indent=1))
for x in S: print(f'  ${x[2] / tot[1] * 1e5:5.1f} of $100  {x[3]:24} {x[1]:>7,} -> {x[2]:>7,}  {100 * (x[2] / x[1] - 1):+.1f}%')
