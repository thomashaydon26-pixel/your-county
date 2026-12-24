"""Builds public/bins.json, the "Which bin does it go in?" list, from Belleville's list and the County's own rules (read December 24, 2026).
The blue box program and the hazardous waste depot are shared. Everything else follows the County's pages. Usage: make_bins.py BELLEVILLE_BINS.json"""
import json, sys
from pathlib import Path
B = json.loads(Path(sys.argv[1]).read_text()); W = 'https://www.thecounty.ca/residents/services/garbage-recycling/'
TAG = 'Each bag needs a County bag tag. Two bags a week at most.'; CALL = 'Call the County at 613-476-2148, extension 1023.'
site = 'Free at every County waste site except Picton.'
new = {  # item: kind, tip, source. None drops it: the County has no rule we could find, so the page says to call
 'Pizza box, greasy': ('ask', 'Not named on the County’s green bin list. ' + CALL, 'g'), 'Cardboard or paper bag soiled with food': ('green', '', 'g'), 'Compostable bag, certified': ('green', 'Use it to line the green bin. Must say certified compostable.', 'g'),
 'Paper plates': ('green', '', 'g'), 'Coffee cup': ('green', 'Paper cups only. Take the lid off.', 'g'), 'Pet waste': ('trash', 'Not accepted in the green bin. ' + TAG, 'g'), 'Diapers': ('trash', TAG, 'r'), 'Pads and tampons': ('ask', 'Not on the County’s lists. ' + CALL, 'c'),
 'Real Christmas tree': ('site', 'Not picked up at the curb. In past years the Milford, Sophiasburgh, Hillier and Ameliasburgh sites took one tree under 8 feet free. Call first to check.', 'l'), 'Leaves': ('site', site, 'l'), 'Grass clippings': ('site', site, 'l'), 'Garden plants and flowers': ('site', site + ' Invasive plants go in the garbage.', 'l'), 'Branches and brush': ('site', 'Charged by size at Sophiasburgh, Hillier, South Marysburgh and Ameliasburgh.', 'l'),
 'Wrapping paper with foil': ('trash', TAG, 'n'), 'Ribbons': ('trash', TAG + ' Or keep them for next year.', 'n'), 'Artificial Christmas tree': ('ask', 'Not on the County’s lists. ' + CALL, 'c'),
 'Batteries, household': ('haz', 'Tape the ends first.', 'h'), 'Car battery': ('haz', 'Tape the ends first.', 'h'), 'Light bulbs': ('haz', 'Fluorescent tubes are on the list. For others, call first.', 'h'), 'TV or monitor': ('ewaste', '', 'h'), 'Computer, laptop or printer': ('ewaste', '', 'h'), 'Phone': ('ewaste', '', 'h'), 'Cables and speakers': ('ewaste', '', 'h'),
 'Mattress or box spring': ('site', 'Charged by size.', 'l'), 'Stove, dishwasher, washer or dryer': ('site', 'Free.', 'l'), 'Fridge or freezer': ('site', '$30, or free if a licensed technician has removed the coolant and tagged it.', 'l'), 'Air conditioner or dehumidifier': ('site', '$30, or free if a licensed technician has removed the coolant and tagged it.', 'l'), 'Scrap metal': ('site', 'Free.', 'l'), 'Tires': ('site', 'Free at every County waste site except Picton. Take the rims off first.', 'l'),
 'Wood, tied in a bundle': ('site', 'Charged by size, and not every site takes it. Call first.', 'l'), 'Drywall, shingles and building materials': ('ask', 'No County waste site takes shingles. ' + CALL, 'l'),
 **{k: ('ask', 'Not on the County’s list by name. ' + CALL, 'l') for k in ('Couch or armchair', 'Desk', 'Toilet', 'End table, TV stand or kitchen chair', 'Carpet', 'Exercise equipment', 'Microwave', 'Barbecue, no tank', 'Bathtub or shower stall')},
 **{k: ('ask', t + CALL, 'c') for k, t in (('Tissues, used', 'Not on the County’s lists. '), ('Christmas lights', 'Not on the County’s lists. '), ('Broken glass or dishes', 'Not on the County’s lists. Ask how to put it out safely. '), ('Ashes', 'Not on the County’s lists. Hot ashes can start a fire. '))}}
I = []
for n, words, k, tip, s in B['items']:
    if n in new: k, tip, s = new.pop(n)
    if 'City' in tip or 'Mudcat' in tip or k in ('pick', 'yard', 'depot'): sys.exit(f'STOPPED: Belleville wording left in "{n}": {tip}')
    I.append([n, words, k, tip, s])
if new: print('Not on Belleville’s list any more:', list(new))
I += [['Take-out container, paper', 'takeout carton box food', 'green', '', 'g'], ['Waxed cardboard', 'wax box', 'green', '', 'g'], ['Garbage bag', 'extra bags trash', 'trash', TAG + ' Extra bags are $5 each at a waste site.', 'l']]
kind = {k: v for k, v in B['kind'].items() if k not in ('pick', 'yard', 'depot')}
kind['haz'] = ['Hazardous waste depot', '#f3cf96', 'Free for County homes at 75 Wallbridge Cres., Belleville. Tue, Wed, Thu and Sat, 9 am to 4 pm. Closed December 25, 26 and January 1.']
kind['site'] = ['County waste site', '#e3d3ea', 'Open Saturday, 8 am to 4 pm. Wellington, Sophiasburgh and Picton are also open Wednesday. Cash only.']
kind['ewaste'] = ['Electronics drop-off', '#f3cf96', 'Free at the Sophiasburgh, South Marysburgh and Wellington waste sites, or the depot at 75 Wallbridge Cres. in Belleville.']
src = {**B['src'], 'g': ['County green bin list', W + 'green-bin/'], 'r': ['Blue box list for the County', 'https://www.circularmaterials.ca/resident-communities/prince-edward-county/'], 'h': ['County hazardous waste page', W + 'household-hazardous-waste/'], 'l': ['County waste sites page', W + 'landfills-transfer-sites/'], 'c': ['County garbage page', W + 'garbage-collection/']}
used = {x[4] for x in I}; src = {k: v for k, v in src.items() if k in used}
if any('belleville' in v[1] for v in src.values()): sys.exit('STOPPED: a Belleville source is still used')
(Path(__file__).resolve().parent.parent / 'public' / 'bins.json').write_text(json.dumps(dict(checked='2026-12-24', kind=kind, src=src, top=[t for t in B['top']], items=I), ensure_ascii=False, separators=(',', ':'))); print(len(I), 'items')
