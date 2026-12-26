from pathlib import Path
"""Writes public/politics.json, the data behind the Politics page. Facts are entered by hand from the sources named; run after editing."""
import json
BUD=__import__('json').loads((__import__('pathlib').Path(__file__).resolve().parent.parent/'data'/'budget_2026.json').read_text())   # made by make_budget.py
F=json.load(open('data/council_facts.json')); N='https://www.thecounty.ca/county_news_notices/'; P='https://princeedwardcounty.civicweb.net/Portal/MeetingInformation.aspx?Id='
PH={'Margetson':'613-476-2148 ext. 1001','Lesslie':'613-921-0741','MacNaughton':'613-921-0889','Henry':'613-921-0009','Rutgers':'613-921-0959','Engelsdorfer':'613-921-0715','Bolik':'343-645-3787','Grosso':'613-921-0705',"O'Brien":'613-921-5434','Pickstock':'613-922-9798','Roberts':'613-921-0825','Braney':'613-921-0896','Morton':'613-921-0769','Hirsch':'613-921-0746'}
NEW={'Lesslie','Henry','Rutgers','Bolik',"O'Brien",'Pickstock','Morton'}
key=lambda n:n.split()[-1]
C=[[key(n),n,0 if w=='Mayor' else int(w[5:]),'New mayor' if w=='Mayor' else 'New to council' if key(n) in NEW else 'Returning'] for n,w,_,_ in F['council']]
high=N+'council-highlights-december-15-2026/'; trunk=N+'council-approves-additional-funding-for-wellington-trunk-line-project/'; jan=N+'planning-and-development-committee-to-meet-january-20/'; app=N+'apply-now-to-serve-on-an-advisory-committee-board-or-working-group-2/'
b=F['budget2026']; v2=b['per_100k_year']*2.5; base=v2/(b['rate_increase_pct']/100)
# past votes: names and totals come straight from the minutes (scripts/read_votes.py); data/votes_words.json picks them and says what each was about
FIX={'Egelsdorfer':'Engelsdorfer','Macnaughton':'MacNaughton','St-Jean':'St-Jean',"O'Brien":"O'Brien"}; nm=lambda a:sorted(FIX.get(x,x) for x in a)
R=json.load(open('data/votes_read.json')); VOTES=[]; LATE={'2025-170':('2025-03-24','2025-168'),'2025-137':('2025-03-11','2025-137'),'2025-132':('2025-03-11','2025-132')}
for v in R:
    if v['motion'] in LATE and not v['d']: v['d'],v['motion']=LATE[v['motion']]
for i,(d,m,t,h,x) in enumerate(json.load(open('data/votes_words.json'))):
    v=[v for v in R if v['d']==d and v['motion']==m]; assert len(v)==1 and v[0]['ok'],(d,m,len(v)); v=v[0]
    passed=v['res'].startswith('CARRIED'); assert passed==(len(v['f'])>len(v['a'])),(d,m)
    pg=v['page']; VOTES.append(dict(d=d,n=i,t=t,h=h,x=x,f=nm(v['f']),a=nm(v['a']),b=nm(v['b']),p=passed,src='Council minutes'+(f', page {pg}' if pg else ''),link=P+v['file'].split('_')[1][:-4]))
FORMER=[['Ferguson','Steve Ferguson',0],['St-Jean','Phil St-Jean',1],['Nieman','Brad Nieman',2],['Prinzen','Phil Prinzen',2],['Maynard','Janice Maynard',4],['Pennell','Roy Pennell',4],['Branderhorst','Sam Branderhorst',5],['Harrison','David Harrison',8]]
who={c[0] for c in C}|{f[0] for f in FORMER}; assert all(set(v['f']+v['a']+v['b'])<=who and len(v['f']+v['a']+v['b'])==14 for v in VOTES)
D=dict(checked=F['checked'],term='2026-12-01',council=C,former=FORMER,contact={key(n):[e,PH[key(n)]] for n,_,_,e in F['council']},wards={str(int(w[5:])):p for _,w,p,_ in F['council'] if w!='Mayor'},
 meet=['2027-01-12','2027-01-26','2027-02-09','2027-02-23','2027-03-09','2027-03-23','2027-04-13','2027-04-27'],
 up=[['2027-01-12','Council meeting','Council is due to see a draft plan for a review of what went wrong on the Wellington trunk line project.'],
     ['2027-01-20','Planning meeting','6 pm at Shire Hall. Includes a public meeting on 98 homes at Folkard Lane in Picton. [See the notice]('+jan+')'],
     ['2027-01-26','Council meeting',''],['2027-02-09','Council meeting',''],['2027-02-23','Council meeting','']],
 open=[dict(t='Join a County committee',x='Eight boards and committees need members of the public, including the Library Board, the police board and the heritage committee. You must be 16 or older and live, own property or own a business in the County.',until='2027-01-12',by='Apply by 4 pm on January 12',a=[['Apply online','https://www.thecounty.ca/committees-application/'],['See every opening',app]]),
       dict(t='Speak about 98 new homes in Picton',x='A public meeting on Folkard Lane is part of the January 20 planning meeting. You can speak in person or by video, or write to the planner before the meeting.',until='2027-01-20',by='Sign up by noon on January 20',a=[['See the notice',jan]])],
 latest=dict(date='2026-12-15',note='The official minutes of December 15 are expected at the January 12 meeting.',items=[
  ['Approved','$7.2 million more for the Wellington trunk line','The extra money finishes new water and sewer lines and a pumping station. About $7.02 million is to come from fees that builders pay, and $235,119 from water rates over time. The County blames design problems, weak contract documents and poor budget tracking.',[['Read the County’s explanation',trunk]],'Most of it is to be paid back by fees on new building.'],
  ['Approved','Borrowing for the same project','Council approved borrowing up to $7,256,762.54 through Infrastructure Ontario, paid back over 30 years.',[['Read the County’s summary',high]],'Up to $7.26 million, paid back over 30 years.'],
  ['Started','A review of what went wrong in Wellington','Staff and councillors Lesslie, Bolik and Engelsdorfer will draft the rules for a team that would review the project. The draft is due at the January 12 meeting.',[['Read the County’s explanation',trunk]],'Three councillors will help draft the plan.'],
  ['Approved','County fees for 2027','Council approved the 2027 fees and charges as staff proposed them.',[['Read the County’s summary',high]],'The new fee list was approved as proposed.'],
  ['On hold','Six advisory committees','Committees on topics such as the environment, traffic, farming and water are on hold until council finishes its new strategic plan, expected around June 2027.',[['Read the news report','https://www.countylive.ca/council-approves-committee-board-appointments-for-new-term/']],'They wait for the new strategic plan.'],
  ['Approved','A plan for about 254 homes in Wellington','On December 9 the planning committee approved the draft plan for 380 Wellington Main Street, with conditions. The land still needs room in the sewer system before homes can go ahead.',[['Open the December 9 minutes, page 194 of the council papers',P+'3649']],'At 380 Wellington Main Street, with conditions.']]),
 budget=dict(year=2026,prev=2025,stage='Approved',stageNew='budget',intro='Council approved the 2026 budget on January 13, 2026. The tax rate for County services went up **3.56%**. County services cost **$66.3 million** after their own fees and grants. Property taxes pay $56.9 million of that, and provincial grants, penalties and other income pay the rest. Talks on the 2027 budget start in January.',
  areas=[['Anywhere in the County',base,base+v2,'']],
  spend=BUD['spend'],
  why={"Social and family services": "Mostly loan payments for the new long-term care home ($1.3 million), and $0.9 million more for the current one.", "Garbage and recycling": "Recycling costs the County $0.8 million less, because companies that make packaging now pay for it."},      # one plain reason for any line that moved more than 20%, from the 2026 budget details
  police=dict(text='Council budgeted **$4.8 million** for policing in 2026, up 5.1% from 2025. The full cost is $5.3 million, up about 14%. About $390,000 from savings, plus $93,000 in grants and other income, covers the rest.',rows=[['2025, after savings and grants',4.585704],['2026, after savings and grants',4.818397],['2025, full cost',4.665104],['2026, full cost',5.302276]]),
  projects=dict(text='The 2026 plan for building and repairs totals **$22.6 million**. Roads take $14.1 million of it. These six are the largest.',rows=[['Rural roads',4.5],['Barker Street rebuild, Picton',3.899453],['County Road 3 rebuild',3.1078],['Outlet bridge, County Road 18',2.1901],['Bowery Street rebuild, Picton',1.8336],['Wellington Beach and Beach Street',0.62]])),
 parts=BUD['parts'],otherText=['Smaller services grouped together so they are easier to see.','Drinking water and sewers are not here. You pay for those on your water bill.'],
 votesNote='These are votes by the **last council**, from March 2025 to September 2026. The new council has no recorded votes in its minutes yet. Names are written down only when a member asks. We left out votes on meeting rules and small wording changes.',votes=VOTES,
 dev=[dict(l='49 and 57 Folkard Lane, Picton',k='New subdivision',x='98 homes and a commercial building. Public meeting January 20.',r='',s=0),
  dict(l='Highway 62 and County Road 14, Sophiasburgh',k='Industrial development',x='Starts with self-storage units. Residents raised wetlands, water and traffic at the December 9 public meeting.',r='',s=0),
  dict(l='1763 County Road 19',k='New lot',x='Would create one new lot. Decision due January 20.',r='',s=0),
  dict(l='824 County Road 35, Sophiasburgh',k='Land division',x='A land division and rezoning. The public meeting was December 9.',r='',s=0),
  dict(l='21 Wesley Acres Road',k='Lot addition',x='Would move land to the lot at 11 Wesley Acres Road. Public meeting January 20.',r='',s=0),
  dict(l='88 Bridge Street',k='Rezoning',x='Would allow the home already there. Public meeting January 20.',r='',s=0),
  dict(l='380 Wellington Main Street, Wellington',k='New subdivision',x='About 254 homes. Draft plan approved December 9, with conditions.',r='',s=1)],
 sources='Sources: the County’s [council page]('+F['source']+'), [December 15 highlights]('+high+'), [2026 budget notice]('+b['source']+'), [2026 operating budget](https://www.thecounty.ca/wp-content/uploads/2026/01/PEC-2026-TAX-OPERATING-BUDGET-UPDATED-FOR-WEBSITE.pdf), [2026 capital budget](https://www.thecounty.ca/wp-content/uploads/2026/01/2026-Tax-Supported-Capital-Budget-FINAL.pdf), [January 20 planning notice]('+jan+') and [meeting papers](https://princeedwardcounty.civicweb.net/Portal/MeetingTypeList.aspx), and [countylive.ca](https://www.countylive.ca/council-approves-committee-board-appointments-for-new-term/) for committee news. We grouped the budget lines into boxes ourselves, and they add up to the County’s total. The short descriptions are our wording, so check the source before quoting them.')
json.dump(D,open('public/politics.json','w'),ensure_ascii=False,separators=(',',':')); print(len(VOTES),'votes; politics.json:',len(C),'members,',len(D['latest']['items']),'decisions, base',round(base),round(base+v2))

# where each planning notice is, for "What Could Get Built Near You" (addr.json is made by make_addresses.py)
def spot(d, A=json.loads((Path(__file__).resolve().parent.parent / 'public' / 'addr.json').read_text())['a']):
    def pts(s):
        a = A[s]; n = y = x = 0
        for i in range(0, len(a), 4): n += a[i]; y += a[i + 1]; x += a[i + 2]; yield n, y / 1e5, x / 1e5
    for k, (s, num) in {'49 and 57 Folkard': ('Folkard Ln', 49), '1763 County': ('County Road 19', 1763), '824 County': ('County Road 35', 824), '21 Wesley': ('Wesley Acres Rd', 21), '88 Bridge': ('Bridge St', 88), '380 Wellington': ('Wellington Main St', 380)}.items():
        if d['l'].startswith(k): n, y, x = min(pts(s), key=lambda q: abs(q[0] - num)); print('  ', d['l'], '-> nearest listed number', n); return [y, x]
    if 'Highway 62 and County Road 14' in d['l']: return list(min(((p[1] - q[1]) ** 2 + (p[2] - q[2]) ** 2, p[1:]) for p in pts('Highway 62') for q in pts('County Road 14'))[1])
_f = Path(__file__).resolve().parent.parent / 'public' / 'politics.json'; _P = json.loads(_f.read_text())
for _d in _P['dev']:
    _c = spot(_d)
    if _c: _d['c'] = _c
_f.write_text(json.dumps(_P, ensure_ascii=False, separators=(',', ':')))
import runpy; runpy.run_path(str(Path(__file__).resolve().parent / 'make_compare.py'))      # adds the comparison and the road work
