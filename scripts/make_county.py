"""Builds the Your County page from the live Your Belleville page, so the two always share one design.

  python scripts/make_county.py [BELLEVILLE.html] [OUT.html]

With no file given it reads https://www.yourbelleville.ca/ as it is right now. Every change that turns the Belleville
page into the County page is one named step below. If Belleville's page changes so that a step no longer fits, the
step is reported by name and nothing is written, so a mismatch is never published by accident.

SECTIONS says which Belleville sections the County site shows. A section is switched on here once its County data exists.
"""
import json, re, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import county_more
LIVE = 'https://www.yourbelleville.ca/'
SECTIONS = {'home', 'buses', 'events', 'politics', 'safety', 'help', 'contact', 'beaches', 'farms', 'new'}
START = 'home'                                                  # the section shown first
PAGES = {"help": ["/help/", "#help", "Community Support in Prince Edward County: Food, Housing, Doctors, Crisis Lines | Your County", "Where to get help in Prince Edward County: food, a place to stay, a doctor, money, someone to talk to, or safety at home. Local phone numbers and hours.", "Community Support in the County"],
         "contact": ["/contact/", "#contact", "Contact Us and Report a Bug | Your County", "Report a bug, fix something that is wrong, or suggest an idea for Your County, a resident-run guide to Prince Edward County.", "Contact us"],
         "buses": ["/transit/", "#transit", "Prince Edward County Transit: Bus and Ferry Map and Next Times | Your County", "See when the next County Transit bus or Glenora ferry leaves, and where each should be on the map. Run by a resident, not County Transit or the Province.", "Where’s my bus or ferry?"],
         "home": ["/", "#home", "Prince Edward County, Ontario Today: Events, Roads and Garbage Day | Your County", "What’s happening in Prince Edward County today. Type your address for your garbage day, nearest bus stop, waste site and councillors. Free, and independent of the municipality.", "What’s happening on your street?"],
         "events": ["/events/", "#all-events", "Events in Prince Edward County, Ontario: This Weekend and Beyond | Your County", "Things to do in Picton, Wellington, Bloomfield and across Prince Edward County: music, markets, skating, kids’ activities, classes and free events, gathered from local calendars.", "Events in Prince Edward County"],
         "politics": ["/politics/", "#politics", "Prince Edward County Council: Votes, Budget and Decisions | Your County", "What County council decided, how each councillor voted, and what the budget means for your tax bill. In plain words.", "What County council is deciding"],
         "safety": ["/safety/", "#safety", "Police Reports for Prince Edward County | Your County", "Recent OPP reports for Prince Edward County, sorted by type. Run independently. This is not a police website.", "Police reports in the County"]}
PAGES |= {k: list(v) for k, v in county_more.GUIDES.items()}
SEARCH = 'A community guide for Prince Edward County, Ontario. Type your address to see your garbage day, bus stop, road notices and councillors. Pick a day or a range on the calendar, choose a kind of event, search by name or place, and open any event for its time, place, cost and source link. Dark teal header with coloured category tiles and a day-by-day list. Also called a what’s on page or local events calendar.'

# The PEC mark: the same bold letters, house and wave as the Belleville "B".
_P = 'M16 12A4 4 0 0 1 20 8H51A20 20 0 0 1 51 48H38V84A4 4 0 0 1 34 88H20A4 4 0 0 1 16 84ZM30 42H54V28L42 17L30 28Z'
_E = 'M88 12A4 4 0 0 1 92 8H136A4 4 0 0 1 140 12V22A4 4 0 0 1 136 26H110V35H132A4 4 0 0 1 136 39V46A4 4 0 0 1 132 50H110V68H136A4 4 0 0 1 140 72V84A4 4 0 0 1 136 88H92A4 4 0 0 1 88 84Z'
_C = 'M220.6 22.3A40 40 0 1 0 220.6 73.7L203.8 59.6A18 18 0 1 1 203.8 36.4Z'
_TOP = 'M0 64L16 64C37 42 52 82 78 64S114 82 140 64S176 82 202 64S238 82 264 64V0H0Z'; _BOT = 'M0 72L16 72C37 50 52 90 78 72S114 90 140 72S176 90 202 72S238 90 264 72V96H0Z'
LOGO = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="8 0 540 96" aria-hidden="true"><defs><clipPath id="pma"><path d="{_TOP}"/></clipPath><clipPath id="pmb"><path d="{_BOT}"/></clipPath></defs>'
        f'<path fill="#fff" fill-rule="evenodd" clip-path="url(#pma)" d="{_P}{_E}{_C}"/><path fill="#a9d3e2" fill-rule="evenodd" clip-path="url(#pmb)" d="{_P}{_E}{_C}"/>'
        '<text x="244" y="66.9" fill="#fff" font-family="Familjen Grotesk,system-ui,sans-serif" font-weight="600" font-size="53.5" textLength="279" lengthAdjust="spacingAndGlyphs">Your County</text></svg>')
FOOT_EVENTS = ('<div id="fe"><p>Plans change, especially over the holidays, so check the original listing before you go.</p><details><summary>Where these listings come from</summary><p>Listings were gathered on <span id="fu"></span> from '
               '<a href="https://events.thecounty.ca/">the County’s community calendar</a>, the <a href="https://princeedwardcounty.librarycalendar.com/events/month">County of Prince Edward Public Library</a>, <a href="https://visitthecounty.com/events">Visit The County</a>, '
               '<a href="https://www.993countyfm.ca/events/">99.3 County FM</a>, <a href="https://pictongazette.ca/around-the-island/events">The Picton Gazette</a>, <a href="https://www.eventbrite.ca/d/canada--prince-edward-county/events/">Eventbrite</a>, <a href="https://theregenttheatre.org/">The Regent Theatre</a>, <a href="https://www.base31.ca/district/events">Base31</a>, the <a href="https://countyarts.ca/whats-on/">Arts Council</a>, <a href="https://theandrew.ca/events">The Andrew</a>, <a href="https://www.theroyalhotel.ca/whats-on/">The Royal Hotel</a>, <a href="https://theeddie.ca/events">The Eddie</a> and the <a href="https://www.wellingtondukes.com/stats/schedule/31">Wellington Dukes</a>. '
               'When the same event is listed in more than one place, it is shown once. Each event links back to where it was found.</p></details></div>')
FORM_TOWNS = ['Picton', 'Wellington', 'Bloomfield', 'Ameliasburgh', 'Allisonville', 'Black River', 'Carrying Place', 'Cherry Valley', 'Consecon', 'Demorestville', 'Glenora', 'Hillier', 'Lake on the Mountain', 'Milford', 'Northport', 'Rednersville', 'Rossmore', 'South Bay', 'Waupoos', 'West Lake', 'Somewhere else in the County']     # the same list is in worker/events.js
NAV = {'nh': 'home', 'nb': 'buses', 'ne': 'events', 'np': 'politics', 'ny': 'safety', 'nz': 'help'}
NAV_NAMES = {}

# Checked December 26, 2026 against thecounty.ca, belleville.ca, riderexpress.ca and flixbus.ca. No times are given for the long-distance buses, because they change often.
def way(h, body, tags, links):
    ul = '<ul>' + ''.join(f'<li>{x}</li>' for x in tags) + '</ul>' if tags else ''
    return f'<div class="gc"><div><h3>{h}</h3>{body}{ul}</div><div class="bt">' + ''.join(f'<a class="{"cl" if u.startswith("tel:") else "wb"}" href="{u}"' + ('' if u.startswith('tel:') else ' target="_blank" rel="noopener"') + (f' aria-label="{a}"' if a else '') + f'>{x}</a>' for x, u, a in links) + '</div></div>'
WAYS = '<section id="bwy"><h2 id="bwh" tabindex="-1">Other Ways to Get Around</h2>' + ''.join([
    way('Rides on Demand', '<p>A $5 ride to anywhere in the County, however far you go. It helps if no bus stop is near you. Rides use spare seats, so you may need to be flexible about time, and they may not go door to door.</p>',
        ['App: Mon to Fri, 6:15 am – 6 pm', 'By phone: call the day before', 'Anyone can use it'],
        [('Call 613-392-9640', 'tel:6133929640', 'Call 613-392-9640, Rides on Demand'), ('App for iPhone', 'https://apps.apple.com/ca/app/rides-on-demand/id1538663146', ''), ('App for Android', 'https://play.google.com/store/apps/details?id=com.tripspark.passengerapp', '')]),
    way('Specialized Transit', '<p>Door-to-door rides for people 55 and over, people with disabilities, and people without stable housing who are referred by a local agency. You need to register before your first ride.</p>',
        ['From $5, more for longer trips', 'Book at least a day ahead', 'Medical trips come first'],
        [('Call 613-392-9640', 'tel:6133929640', 'Call 613-392-9640, Specialized Transit'), ('Register online', 'https://www.thecounty.ca/specialized-transit-application/', 'Register online for Specialized Transit')]),
    way('Trains and Long-Distance Buses', '<p>These leave from Belleville. None of them stop at the downtown terminal where the County bus arrives, and the County bus runs only on weekdays, except in summer.</p>'
        '<p><b>VIA Rail, 250 Station Street.</b> From the terminal, take Belleville Transit Route 3A. Route 3C also goes there, but the long way around. You pay a separate fare. If the times don’t line up, call County Transit, as the bus may be able to drop you there.</p>'
        '<p><b>Rider Express, Millennium Parkway.</b> Buses to Toronto, Kingston and Ottawa. Belleville Transit Route 7 goes there from the terminal. Check your ticket for the exact stop.</p>'
        '<p><b>FlixBus, 298 North Front Street.</b> Buses to Toronto, Kingston and Ottawa. They stop in the Burger King parking lot. Belleville Transit Route 1 runs along North Front Street. Ask the driver for the closest stop.</p>', [],
        [('VIA Rail', 'https://www.viarail.ca/en', 'VIA Rail trains'), ('Rider Express', 'https://www.riderexpress.ca/', 'Rider Express buses'), ('FlixBus', 'https://www.flixbus.ca/bus-routes/belleville-on-toronto-on', 'FlixBus buses'), ('Belleville Transit', 'https://www.belleville.ca/en/walk-ride-and-drive/transit.aspx', '')])]) + '</section>'
def buses(swap, sub):
    """The Buses page: one County Transit loop, by the timetable. The bus has no public live feed."""
    CALL = '<a href="tel:6133929640">613-392-9640</a>'
    sub('transit links', r'<a href="https://transitapp\.com/en/region/belleville/belleville-transit"(.*?)>Plan a trip in the Transit app</a><a href="tel:6139621925">Call Belleville Transit</a>', lambda m: '<a href="https://transitapp.com/en/region/prince-edward-county/county-transit"' + m[1] + '>Plan a trip in the Transit app</a><a href="tel:6133929640">Call County Transit</a>')
    swap('map label', 'aria-label="Map of city buses"', 'aria-label="Map of County Transit"', 1); swap('address example', 'id="baa" placeholder="24 Dunbar St"', 'id="baa" placeholder="332 Picton Main St"', must=False)
    # the time shown for an untimed stop is when to be there, not a guess at when the bus passes
    swap('time to be there', "d.at[S[k]].push([i,S[k+1],k/3])", "d.at[S[k]].push([i,p[5][k/3],k/3])", 1)
    swap('about times', '<p><b style="color:var(--ink)">${bw(N.day,N.t)}${bt(v[0])}</b>', '<p><b style="color:var(--ink)">${bw(N.day,N.t)}${BD.stops[i]?.[3]===2?\'About \':BD.stops[i]?.[3]===1?\'Be there by \':\'\'}${bt(v[0])}</b>', 1)
    swap('stop rules', "||'<p>No buses are listed for this stop in the next week.</p>'};", "+(BD.stops[i]?.[3]===2&&N.g.length?`<p class=\"ld\">The bus stops here only if you ask. Call ' + CALL + ' at least an hour ahead. To get off here, tell the driver.</p>`:BD.stops[i]?.[3]===1&&N.g.length?'<p class=\"ld\">This stop has no set time, so the bus may come several minutes later. It stops only if someone is waiting.</p>':'')||'<p>No buses are listed for this stop in the next week.</p>'};".replace("' + CALL + '", CALL), 1)
    swap('box, no data', 'Where city buses are, and the next times at any stop.', 'Where the bus should be, and the next times at any stop.', 1); swap('button name', "'Route '+BD.routes[+brt_][0]+' Buses'", "'Buses '+BD.routes[+brt_][2]", 1)
    swap('no address heading', "' From Downtown'", "brt_===''?' From Picton and Belleville':''", 1); swap('late rule', "'<b>Timetable times, not live.</b> A bus can run early or late.'", "'<b>Timetable times, not live.</b> The bus can be up to 10 minutes late, but it won’t leave a timed stop early.'", 1)
    swap('app link', "on?'Plan a trip in the Transit app':'See live times in the Transit app'", "'Plan a trip in the Transit app'", 1)
    swap('notices', "</details>`:'';$('bml')", "</details>`:`<details${o_?' open':''}><summary>Fares, and what to do if no stop is near you</summary><p><b>Adults pay $10, $5 or $3.50.</b> It depends on how far you go: over 20 km, 5 to 19 km, or under 5 km. People 55 and over and post-secondary students pay $7, $4 or $2.50.</p><p><b>Free</b> for children 13 and under, and high school students with a student card.</p><p><b>Bring exact cash.</b> Drivers can’t give change.</p><p><b>Within 2 km of the route?</b> The bus may be able to pick you up. Call ' + CALL_ + '.</p><p><b>Anywhere in the County:</b> an on-demand ride is $5 on weekdays, when there’s room. <a href=\"' + TRANSIT_ + '\" target=\"_blank\" rel=\"noopener\">See how to book</a></p></details>`;$('bml')".replace("' + CALL_ + '", CALL).replace("' + TRANSIT_ + '", TRANSIT), 1); swap('notice name', "from Belleville Transit</summary>", "from County Transit</summary>", 1)
    swap('no service', 'No city buses today.', 'No County Transit buses today.', 1); swap('no service on map', 'There is no city bus service today.', 'There is no County Transit service today.', 1)
    swap('two main stops', "brows(BD.stops.flatMap((s,i)=>s[2]==='Downtown terminal'&&BD.at[i].length?[i]:[]),brt_)", "BD.stops.flatMap((s,i)=>/^(Metro in Picton|Belleville Transit Terminal)$/.test(s[2])&&(brt_===''||BD.at[i].some(a=>bon(a[0],brt_)))?[`<section class=\"bs_\"><h3>${esc(s[2])}</h3>${brows(i,brt_)}</section>`]:[]).reverse().join('')", 1)
    sub('bus credit', r"\$\('fb'\)\.textContent='This is not Belleville Transit’s website\..*?for anything important\.';", lambda m: "$('fb').textContent='This is not County Transit’s website. Times come from the timetable published by Quinte Transit, which runs the bus for the County, and from the County’s printed schedule. Copied '+long(BD.made)+'. Check with Quinte Transit at 613-392-9640 for anything important. Ferry times and status come from the Province of Ontario.';")
    swap('out of date', 'Use the Transit app for now.', 'Call 613-392-9640 for now.', 1)
    swap('map range', "base('bmap',11,[44.175,-77.385],12.5);", "base('bmap',9,[44.08,-77.26],10.5);BM.setMaxBounds([[43.7,-77.85],[44.4,-76.7]]);", 1); swap('map edges', "{animate:false,padding:[6,6]})};", "{animate:false,padding:[24,24]})};", 1)
    # place the bus between the timed stops only. The other stops' times are estimates and made it lurch
    swap('bus position', "if(!c.length||S[k+1]>c.at(-1)[0]/60)c.push(", "if(!c.length||k===n-3||!d.stops[S[k]][3]&&S[k+1]>c.at(-1)[0]/60)c.push(", 1)
    # on a holiday, still say when the next bus is
    swap('holiday list', "${brows(x.i,brt_)}</section>`).join(''))||(HA?", "${brows(x.i,brt_)}</section>`).join(''))+(N.length||bold()?'':HA?", 1)
    # the page is called Transit, because the Glenora ferry is on it too
    swap('menu name', '<a href="/buses/" id="nb">Buses</a>', '<a href="/transit/" id="nb">Transit</a>', 1); swap('page address', "h==='buses'?'buses'", "/^(contact|beaches|farms|new)$/.test(h)?h:h==='transit'||h==='buses'?'buses'", 1); swap('first page address', "h==='#buses'?'buses'", "/^#(contact|beaches|farms|new)$/.test(h)?h.slice(1):h==='#transit'||h==='#buses'?'buses'", 1)
    swap('page heading', "$('h').textContent='Where’s my bus?'", "$('h').textContent='Where’s my bus or ferry?'", 1); swap('map heading', '<h2 class="bh_">Bus Map</h2>', '<h2 class="bh_">Transit Map</h2>', 1)
    swap('list heading', "const brn=()=>brt_===''?'Buses':", "const brn=()=>brt_==='F'?'Ferries':brt_===''?'Buses and Ferries':", 1); swap('list heading end', "(BD?brn():'Buses')+(HA?", "(BD?brn():'Buses and Ferries')+(brt_==='F'?'':HA?", 1); swap('no address heading 2', "brt_===''?' From Picton and Belleville':''", "''", 1)
    swap('ferry button', "</button>`}).join('')}\n$('brt').onclick", "</button>`}).join('')+`<button type=\"button\" data-r=\"F\" class=\"${on&&!fpos().some(f=>f.go)?'off':''}\" aria-pressed=\"${brt_==='F'}\"><span class=\"rb\" style=\"--rc:#12242c;--rt:#fff\">${FI_}</span>Ferry</button>`}\n$('brt').onclick", 1); swap('all button', "</span>All buses`", "</span>All`", 1)
    swap('count', "const c=k=>on?.filter(b=>k===''||b.P[0]===k).length", "const c=k=>on&&on.filter(b=>k===''||b.P[0]===k).length+(k===''?fpos().filter(f=>f.go).length:0)", 1)
    swap('whole map', "const S=BD.stops.filter((x,i)=>BD.at[i].length);", "const S=BD.stops.filter((x,i)=>BD.at[i].length).concat(FD_.map(x=>x.map(v=>v*1e5)));", 1)
    swap('map notes', "This is where buses should be.'", "This is where the bus and ferry should be.'", 1)
    swap('ferry in the tick', "for(const k in bmkr)if(!on.has(k))", "fdraw();for(const k in bmkr)if(!on.has(k))", 1); swap('ferry count', ".sort().join()+brt_;", ".sort().join()+brt_+fpos().filter(f=>f.go).length;", 1)
    swap('panel for the ferry', "function binfo(B){const on=lok();", "function binfo(B){if(bsel?.ferry||brt_==='F'&&!bsel){$('bmi').innerHTML=finfo();return}const on=lok();", 1); swap('refresh the ferry panel', "if(re||k!==btick.k||bsel?.bus)", "if(re||k!==btick.k||bsel?.bus||bsel?.ferry)", 1)
    swap('panel key', "JSON.stringify([bsel,k,B.length,on_])", "JSON.stringify([bsel,k,B.length,on_,brt_,fst(),fpos().map(f=>[f.id,f.at])])", 1); swap('panel, bus and ferry', "next times.</p>`})();return}", "next times.</p>`})();if(brt_==='')$('bmi').insertAdjacentHTML('beforeend',finfo().replace('style=\"margin:0\"',''));return}", 1)
    swap('panel, buses out', "should be out now.</b> Tap the bus, or zoom in and tap a stop.</p>`", "should be out now.</b> Tap the bus or the ferry, or zoom in and tap a stop.</p>`", must=False)
    swap('tap a dock', "bsel=h==null?null:{stop:h};bdraw();btick(1)", "bsel=h==null?(brt_===''||brt_==='F')&&FD_.some(d=>BM.latLngToContainerPoint(d).distanceTo(q)<n)?{ferry:1}:null:{stop:h};bdraw();btick(1)", 1)
    swap('ferry times in the list', "$('bml').insertAdjacentHTML('beforeend',`<div class=\"bk_\">", "if(brt_==='F')$('bml').innerHTML='';if(brt_===''||brt_==='F')$('bml').insertAdjacentHTML('beforeend',flist());$('bnn').hidden=$('bmn').hidden=brt_==='F';$('baf').hidden=brt_==='F'||!!HA&&!bed;$('bml').insertAdjacentHTML('beforeend',`<div class=\"bk_\">", 1)
    swap('ferry details button', "$('bml').addEventListener('click',e=>{", "$('bml').addEventListener('click',e=>{if(e.target.closest('[data-ferry]'))return TPOP['Glenora Ferry']();", 1)
    swap('all routes', '>Show all routes</button>', '>Show everything</button>', 1)
    swap('load the ferry', "btick.r='';broutes();blist();lfetch();bmap()}", "btick.r='';broutes();blist();lfetch();bmap();tload().then(()=>{if(view_==='buses'){btick.r='';blist();btick(1)}})}", 1)
    swap('ferry code', "function broutes(on){", """/* The Glenora ferry on the map. Ontario 511 says if it is running, not where it is, so the boat is placed by the timetable.
   We draw a 10-minute crossing, then 5 minutes at the dock. */
const FD_=[[44.0411,-77.0577],[44.0479,-77.0507]],FN_=['Glenora','Adolphustown'],FI_='<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 15h18l-2.500 5h-13zM6 15V9h9l3 6M9 9V5h3v4"/></svg>',fmkr={};
const tload=async()=>{if(!TD||!(ago(TD.got)<.25))try{const d=await js_(turl);d.got=new Date().toISOString();TD=d}catch{}};
function fpos(){const k=fst(),still=[{id:'dock',go:0,ll:FD_[0]}];if(k==='off'||k==='late'||!fdep(0).length)return still;const x=bnow()[1]/60,m=x<120?x+1440:x,O=[];for(const s of[0,1])for(const d of fdep(s)){const e=m-d;if(e<0||e>=15)continue;const f=Math.min(1,e/10),a=FD_[s],b=FD_[1-s];O.push({id:s+'|'+d,go:1,s,d,at:f===1,ll:[a[0]+(b[0]-a[0])*f,a[1]+(b[1]-a[1])*f]})}return O.length?O:still}
const fsay=()=>{const k=fst();return k==='off'?'Not running':k==='late'?'Running, but off schedule':k==='on'?(fdep(0).length&&!fpos().some(f=>f.go)?'Closed overnight. The first boat leaves Glenora at 6 am':'Running'):'Check 511 to see if it is running'},
 frow=(s,n)=>{const L=fst()==='off'||fst()==='late'?[]:fnext(s,n);return L.length?`<div class="br_"><span class="rb" style="--rc:#12242c;--rt:#fff">${FI_}</span><div><p>From ${FN_[s]}</p><p><b style="color:var(--ink)">${fmin(L[0]).replace(' ','\u00a0')}</b>${L.length>1?', then '+L.slice(1).map(x=>fmin(x).replace(' ','\u00a0')).join(' and '):''}</p></div></div>`:''},
 fstat=()=>`<p class="${fst()==='on'&&/^Run/.test(fsay())?'lv_':''}">${esc(fsay())}.${fst()?' From Ontario 511 at '+clk(TD.ferry.at)+'.':''}</p>`,
 fnote=()=>fst()==='off'?'<p>Use County Road 49 or Highway 62 instead.</p>':fst()!=='late'&&fdep(0).length&&fnow()>=360&&!fnext(0,1).length&&!fnext(1,1).length&&fpos().some(f=>f.go)?'<p>No more boats tonight.</p>':'',
 flist=()=>`<section class="bs_"><h3>Glenora Ferry</h3>${fstat()}${fnote()}${frow(0,3)}${frow(1,3)}<button type="button" class="lk" data-ferry aria-haspopup="dialog">Hours, size limit and other roads</button></section>`,
 finfo=()=>{const G=fpos().filter(f=>f.go);return`<div class="br_" style="margin:0"><span class="rb" style="--rc:#12242c;--rt:#fff">${FI_}</span><div><p><b>Glenora Ferry</b></p>${fstat()}${G.map(f=>`<p>${f.at?'Should be at the '+FN_[1-f.s]+' dock':'Should be crossing to '+FN_[1-f.s]}, by the timetable.</p>`).join('')||fnote()||(fst()==='late'?'<p>We can’t show where it is while it is off schedule.</p>':fst()==='on'||!fdep(0).length?'':'<p>The first boat leaves Glenora at 6 am.</p>')}</div></div>`};
function fdraw(){const show=(brt_===''||brt_==='F')&&!bsel?.bus,F=show?fpos():[],on=new Set(F.map(f=>f.id));for(const k in fmkr)if(!on.has(k)){fmkr[k].remove();delete fmkr[k]}
 for(const f of F){let m=fmkr[f.id];if(!m)m=fmkr[f.id]=L.marker(f.ll,{alt:'Glenora Ferry, '+(f.go?'scheduled position':fsay().toLowerCase()),zIndexOffset:450,icon:L.divIcon({className:'',html:`<span class="rb bp" style="--rc:#12242c;--rt:#fff">${FI_}</span>`,iconSize:[40,28]})}).on('click',()=>{bsel={ferry:1};bdraw();btick(1);bsee()}).addTo(BM);else m.setLatLng(f.ll);const e=m.getElement()?.firstElementChild;if(e){e.classList.toggle('on',!!bsel?.ferry);e.style.opacity=f.go?1:.6}}}
function broutes(on){""", 1)
    swap('bus link from My Street', "bhm=true;location.hash='buses'", "bhm=true;brt_='';location.hash='transit'", 1)
    # one long loop: draw it all the time, with every stop, and the way back as a thinner line on top
    swap('route line', "if((rt!==''||sel)&&!seen.has(P[3]))", "if(!seen.has(P[3]))", 1); swap('line width', "color:BD.routes[P[0]][1],weight:5,opacity:.8", "color:BD.routes[P[0]][1],weight:rt===''&&!sel&&!P[0]?8:4,opacity:.85", 1)
    swap('stops shown', "if(z>=14||sel||rt!=='')for(const i of ST)", "for(const i of ST)", 1); swap('stops to tap', "BM.getZoom()>=13.5?bdraw.S:[]", "bdraw.S", 1); swap('tap help', "Tap a bus, or zoom in and tap a stop.", "Tap the bus, or zoom in and tap a stop.")
    swap('draw the crossing', "for(const i of ST){const s=BD.stops[i];", "if(!sel&&(rt===''||rt==='F')){bln.addLayer(L.polyline(FD_,{renderer:rn,interactive:false,color:'#0d5470',weight:4,opacity:.9,dashArray:'7 7'}));for(const d of FD_)bln.addLayer(L.circleMarker(d,{renderer:rn,interactive:false,radius:z>=15?6:4,color:css('ink'),weight:2,fillColor:css('bg'),fillOpacity:1}))}for(const i of ST){const s=BD.stops[i];", 1)
    swap('far from a stop', "const x=bnear()[0];if(!x)return;", "const x=bnear()[0];if(!x||x.d>2500)return;", 1)

MAIL = 'yourcommunitydashboard@gmail.com'
def contact(swap, sub):
    """The Contact Us page, with the same parts and words as Your Belleville's. The report opens as an email in the person's own email app, so nothing is stored."""
    html_ = '''<div class="w" id="ctv" hidden><section><h2>Report a Bug</h2><p>Something broken or wrong? Tell us and we’ll fix it.</p>
<form id="ctf" novalidate><label for="ct_m">What went wrong?</label><textarea id="ct_m" maxlength="1000" aria-describedby="cter ctn" placeholder="Example: the bus map is blank"></textarea><p id="cter" role="alert"></p>
<label for="ct_p">Where on the site?</label><select id="ct_p"><option>Not sure</option><option>My Street</option><option>Transit</option><option>Events</option><option>Politics</option><option>Safety</option><option>Community Support</option></select>
<button class="go_">Write the email</button><p class="ctn_" id="ctn">This opens your email app with your report filled in, plus your device type to help us find the problem. Please leave out your home address.</p></form>
<div id="cto_" role="status" hidden><p><b>Now press Send in your email app.</b></p><p>Did nothing open? Copy your report and email it to <a href="mailto:MAIL_">MAIL_</a></p><button id="ctc" type="button">Copy report</button></div></section>
<div><section><h2>Questions and Ideas</h2><p>Email <a href="mailto:MAIL_?subject=Your%20County">MAIL_</a></p></section>
<section><h2>County Services</h2><p>Missed garbage or a pothole? We’re not the County. Call them at <a href="tel:6134762148">613-476-2148</a></p></section></div></div>
'''.replace('MAIL_', MAIL)
    swap('contact page', '<div class="w" id="gpv" hidden>', html_ + '<div class="w" id="gpv" hidden>', 1)
    swap('contact styles', '</head>', '''<style>#ctv{padding-bottom:48px}#ctv section{max-width:640px;padding-top:36px}#ctv h2{font-size:clamp(25px,3vw,32px);line-height:1.15;letter-spacing:-.01em;padding:0 0 6px}#ctv p a{overflow-wrap:anywhere;display:inline-block;padding:9px 0}#ctv a[href^="tel"]{white-space:nowrap}#ctf label{display:block;font-weight:600;margin-top:18px}#ctv :is(textarea,select){width:100%;min-height:48px;border:1px solid var(--mute);border-radius:8px;background:var(--bg);color:var(--ink);padding:11px 12px;margin-top:6px;font:inherit;font-size:17px}#ctv textarea{min-height:120px;resize:vertical;display:block}#cter{color:light-dark(#b0341a,#ff9d86);font-weight:600;margin-top:8px}#cter:empty{display:none}#ctf .go_{width:auto;height:auto;flex:none;min-height:48px;padding:0 22px;border:0;border-radius:8px;background:var(--brick);color:var(--on);font-weight:600;margin-top:18px;cursor:pointer;font-size:17px}.ctn_{color:var(--mute);font-size:15px;margin-top:12px}#cto_{background:light-dark(#e3f0e4,#1d3a2a);border-radius:8px;padding:16px;margin-top:18px}#cto_[hidden]{display:none}#cto_ button{min-height:48px;padding:0 22px;border-radius:8px;border:1px solid var(--mute);background:none;color:inherit;font-weight:600;cursor:pointer;margin-top:6px}@media(min-width:901px){#ctv:not([hidden]){display:grid;grid-template-columns:minmax(0,1.35fr) minmax(0,1fr);gap:0 64px}}</style></head>''', 1)
    swap('contact shows', "$('bhd').hidden=$('bpv').hidden=$('fb').hidden=!x_;", "$('ctv').hidden=view_!=='contact';if(view_!=='contact')ctl_=view_;$('bhd').hidden=$('bpv').hidden=$('fb').hidden=!x_;", 1)
    swap('contact opens', "else if(x_)buses();else if(l_)lend();", "else if(x_)buses();else if(view_==='contact')contact();else if(l_)lend();", 1); swap('contact header', "z_||l_||view_==='buses'", "z_||l_||view_==='buses'||view_==='contact'", 1)
    link = '<a href="/contact/">Contact us or report a bug</a>'; swap('contact links', link, link, 1)      # Your Belleville's footer has the same link, so this only checks it is still there
    swap('contact code', "function swap(){const e_=", """/* Contact us: the report opens in the person's own email app */
var ctl_='';
const CTM='""" + MAIL + """',ctrep=()=>`What went wrong:\\n${$('ct_m').value.trim()}\\n\\nWhere: ${$('ct_p').value}\\n\\nDevice: ${navigator.userAgent}\\nScreen: ${innerWidth} by ${innerHeight}`;
/* start on the page they came from */
function contact(){$('h').textContent='Contact Us';const n={home:'My Street',buses:'Transit',events:'Events',politics:'Politics',safety:'Safety',help:'Community Support'}[ctl_];if(n&&!$('ct_m').value)$('ct_p').value=n}
$('ct_m').oninput=()=>{if($('ct_m').value.trim()){$('cter').textContent='';$('ct_m').removeAttribute('aria-invalid')}};
$('ctf').onsubmit=e=>{e.preventDefault();if(!$('ct_m').value.trim()){$('cter').textContent='Please tell us what went wrong.';$('ct_m').setAttribute('aria-invalid','true');$('ct_m').focus();return}
 $('cto_').hidden=false;$('ctc').textContent='Copy report';$('cto_').scrollIntoView({block:'nearest'});const a=document.createElement('a');a.href='mailto:'+CTM+'?subject='+encodeURIComponent('Your County bug report: '+$('ct_p').value)+'&body='+encodeURIComponent(ctrep());document.body.append(a);a.click();a.remove()};
$('ctc').onclick=async()=>{const t='To: '+CTM+'\\n\\n'+ctrep();try{await navigator.clipboard.writeText(t);$('ctc').textContent='Copied'}catch{const x=document.createElement('textarea');x.value=t;x.setAttribute('aria-label','Your report');$('cto_').append(x);x.select();$('ctc').hidden=true}};
function swap(){const e_=""", 1)

def ideas(swap, sub):
    """Improvements the owner chose from the review. Your Belleville does not have these."""
    # the question sits above its own answer, and there is a way back to the others
    swap('question with answer', "$('aa').innerHTML=`<h3>${esc(x.a)}</h3>", "$('aa').innerHTML=`<p class=\"aqh_\">${esc(x.q)}</p><h3>${esc(x.a)}</h3>", 1)
    swap('another question', "$('aq').onclick=e=>", "$('aa').addEventListener('click',e=>{if(e.target.closest('.aqb_')){$('ask').scrollIntoView();$('aq').querySelector(`[data-q=\"${aqk}\"]`)?.focus({preventScroll:true})}});$('aq').onclick=e=>", 1)
    sub('another question link', r"(rel=\"noopener\">\$\{esc\(l\)\}</a>`\)\.join\(''\)\}</p></details>)`;(\s*if\(scroll\)\{const b=\$\('aa'\))", lambda m: m[1] + '<button type="button" class="lk aqb_">Choose another question</button>`;' + m[2])
    # Community Support: help choices first, the newsletter after them
    sub('newsletter last', r'(<p class="sg">Get County news.*?</p>)(<h2 class="gt_">.*?</h2><div id="gpt"[^>]*></div>)', lambda m: m[2] + m[1])
    # Safety on a computer: the list is close by, so the page stays still
    swap('tile stays put', "if(sfk)$('sfh2').scrollIntoView({block:'start'})", "if(sfk&&innerWidth<=1000)$('sfh2').scrollIntoView({block:'start'})", 1)
    # why a budget line moved a lot: written by hand from the budget book, in politics.json
    swap('budget reasons', "return`<tr><th scope=\"row\">${esc(n)}</th>${bars(a,b,mx)}", "return`<tr><th scope=\"row\">${esc(n)}${B.why?.[n]?`<small class=\"why_\">${esc(B.why[n])}</small>`:''}</th>${bars(a,b,mx)}", 1)
    # Transit: every stop in a list
    swap('stop list', '<div id="bmi" aria-live="polite"></div>', '<div id="bstw"><label for="bst">Choose a stop</label><select id="bst"><option value="">Or tap one on the map</option></select></div><div id="bmi" aria-live="polite"></div>', 1)
    swap('stop list filled', "function bdraw(){bln.clearLayers();", """function bstf(){const s=$('bst');if(s.length<2){const N=BD.stops.map((x,i)=>({i,n:x[2]})).filter(x=>BD.at[x.i].length).sort((a,b)=>a.n.localeCompare(b.n));s.innerHTML='<option value="">Or tap one on the map</option>'+N.map(x=>`<option value="${x.i}">${esc(x.n)}</option>`).join('')+'<option value="F">Glenora Ferry</option>'}s.value=bsel?.ferry?'F':bsel?.stop!=null?String(bsel.stop):''}
$('bst').onchange=()=>{const v=$('bst').value;if(!BM)return;brt_='';btick.r='';if(v===''){bsel=null;bcity()}else if(v==='F'){bsel={ferry:1};BM.setView(FD_[0],13,{animate:false})}else{bsel={stop:+v};BM.setView([BD.stops[+v][0]/1e5,BD.stops[+v][1]/1e5],15,{animate:false})}bdraw();btick(1)};
function bdraw(){bstf();bln.clearLayers();""", 1)
    # maps on phones and tablets: one finger scrolls the page, two fingers move the map
    swap('two fingers', "zoomSnap:.5,scrollWheelZoom:false})", "zoomSnap:.5,scrollWheelZoom:false,dragging:!TWO_})", 1)
    swap('two fingers hint', "function base(id,minZ,ctr,z0){", """const TWO_=matchMedia('(hover:none) and (pointer:coarse)').matches;
function two(M){const c=M.getContainer(),d=document.createElement('div');d.className='two_';d.textContent='Use two fingers to move the map';d.setAttribute('aria-hidden','true');c.append(d);let y=0,x=0,t;const off=()=>d.classList.remove('on');
 c.addEventListener('touchstart',e=>{y=e.touches[0].clientY;x=e.touches[0].clientX;if(e.touches.length>1)off()},{passive:true});c.addEventListener('touchmove',e=>{if(e.touches.length>1)return off();if(Math.hypot(e.touches[0].clientX-x,e.touches[0].clientY-y)>12){d.classList.add('on');clearTimeout(t);t=setTimeout(off,1100)}},{passive:true})}
function base(id,minZ,ctr,z0){""", 1)
    swap('two fingers on', "M.attributionControl.setPrefix('')", "if(TWO_)two(M);M.attributionControl.setPrefix('')", 1)
    swap('idea styles', '</head>', """<style>#aa .aqh_{color:var(--mute);font-weight:600;margin:0 0 4px}.aqb_{display:block}.why_{display:block;font-weight:400;font-size:14px;line-height:1.35;color:var(--mute);margin-top:2px;max-width:44ch}#gph .sg{margin-top:16px}
#bstw{margin-bottom:12px}#bstw label{display:block;font-weight:600}#bst{width:100%;min-height:48px;margin-top:6px;border:1px solid var(--mute);border-radius:8px;background:var(--bg);color:var(--ink);padding:9px 12px;font:inherit}@media(max-width:900px){#bstw{margin:12px 0 0}}
.two_{position:absolute;inset:0;z-index:1000;display:grid;place-items:center;text-align:center;padding:20px;background:#0f2430a6;color:#fff;font-size:18px;font-weight:600;opacity:0;pointer-events:none;transition:opacity .2s}.two_.on{opacity:1}@media(prefers-reduced-motion:reduce){.two_{transition:none}}
@media(min-width:1001px){#sfv>#sph:has(+#snt:not([hidden])){grid-column:1;grid-row:1}#sph:has(+#snt:not([hidden])) #spl{grid-template-columns:minmax(0,1fr)}#sfv>#sph:not([hidden])+#snt:not([hidden]){grid-column:2!important;grid-row:1}#sfv>#sph:not([hidden])+#snt:not([hidden])+section{grid-row:2}#sfv>#sph:not([hidden])+#snt:not([hidden])+section+section{grid-row:3/5!important}}</style></head>""", 1)

def polish(swap, sub):
    """Faults found when the whole site was reviewed on phones, tablets and computers. Nothing here changes the look at normal text sizes."""
    # Transit opened by its own address: ask the right place for today's facts, and ask again once the settings arrive
    swap('today address', "turl='today.json'", "turl=BASE_+'today.json'", 1)
    swap('today on transit', "if(view_==='home')today()}if(/^https", "if(view_==='home')today();else if(view_==='buses')tload().then(()=>{if(view_==='buses'&&BD){btick.r='';blist();btick(1)}})}if(/^https", 1)
    # chart key: colours, because "dark" and "light" swap places in the dark theme
    swap('chart key', "$('cbn').textContent='Dark: impaired driving. Light: everything else. Tap a month.'", """$('cbn').innerHTML='<span class="ky_"><i style="background:var(--hi)"></i>Impaired driving</span><span class="ky_"><i style="background:#7fb3c8"></i>Everything else</span><span class="ky_">Tap a month.</span>'""", 1)
    # addresses: use the village that was typed, and only choose for the person when the street is the one they typed
    swap('village', "lookup=q=>{q=ac(q);", """VIL=/\\b(picton|wellington|bloomfield|consecon)\\b(?!\\s+main\\b)[\\s,]*(?:on(?:tario)?)?[\\s,]*(?:[a-z]\\d[a-z]\\s*\\d[a-z]\\d)?\\s*$/i,lookup=q=>{const V=(q.match(VIL)||[])[1];q=ac(q);""", 1)
    # any house number on a known street gets an answer, worked out from the houses on the same side
    swap('unlisted number', "s&&nums(s).find(a=>a.n===+m[1])};", "s&&(nums(s).find(a=>a.n===+m[1])||guess(s,+m[1]))};", 1)
    swap('guess', "const VIL=/", """const guess=(s,n)=>{const A=nums(s),S=A.filter(a=>a.n%2===n%2),L=S.some(a=>Math.abs(a.n-n)<=300)?S:A,lo=L.filter(a=>a.n<n).pop(),hi=L.find(a=>a.n>n),k=!lo?hi:!hi?lo:n-lo.n<=hi.n-n?lo:hi;if(!n||Math.abs(k.n-n)>500)return;const f=lo&&hi&&dist(lo.p,hi.p)<1500?(n-lo.n)/(hi.n-lo.n):-1;return{s,n,e:1,c:k.c,p:f<0?k.p:[0,1].map(i=>lo.p[i]+f*(hi.p[i]-lo.p[i]))}};
const VIL=/""", 1)
    swap('unlisted number choices', "say(`We don’t have ${n} ${s}. These are the closest.`);$(D).innerHTML=nums(s)", "const G=guess(s,n);say(G?`${n} ${s} isn’t on our list. Tap it and we’ll go by the houses beside it, or pick one close by.`:`We don’t have ${n} ${s}. These are the closest.`);$(D).innerHTML=(G?btn(n+' '+s,n+' '+s):'')+nums(s)", 1)
    swap('same name elsewhere', "if(hit.length){say('Tap your address.');$(D).innerHTML=hit.slice(0,5).map(s=>btn(n+' '+s,n+' '+s)).join('');return}", "if(hit.length){const x=st.find(k=>cn(k)===q);say('Tap your address.');$(D).innerHTML=(x&&!hit.includes(x)&&guess(x,n)?[x,...hit]:hit).slice(0,5).map(s=>btn(n+' '+s,n+' '+s)).join('');return}", 1)
    swap('message spacing', '#hm{grid-row:3;margin-top:0;align-self:center}', '#hm{grid-row:3;margin-top:8px;align-self:center}', 1)
    swap('unlisted street', "if(!st.length)return say('We could not find that street. Check the spelling.');", "if(!st.length){say('We could not find that street. Check the spelling'+(D==='hd'&&navigator.geolocation?', or use your location.':'.'));if(D==='hd'&&navigator.geolocation)$(D).innerHTML='<button type=\"button\" data-loc>Use my location</button>';return}", 1)
    swap('enter on a location button', "b.length===1&&b[0].dataset.a[0]!=='|'", "b.length===1&&(b[0].dataset.a||'|')[0]!=='|'", 2)
    # Back closes an open window or help topic before it leaves the page. The history entry says nothing about the topic
    swap('back closes', "addEventListener('popstate',()=>{if(!location.hash)route()});", """let BKf_=null,BKs_=0;const lay=f=>{try{BKf_||history.pushState({lay:1},'');BKf_=f}catch{}},unlay=f=>{if(BKf_!==f)return;BKf_=null;if(history.state?.lay){BKs_=1;history.back()}};
addEventListener('popstate',()=>{if(BKs_){BKs_=0;return}if(BKf_){const f=BKf_;BKf_=null;f();if(!location.hash)return}if(!location.hash)route()});""", 1)
    swap('back closes a window', "const sm=d.showModal.bind(d);d.showModal=()=>{sm();", "const sm=d.showModal.bind(d),cl_=()=>d.open&&d.close();d.addEventListener('close',()=>unlay(cl_));d.showModal=()=>{sm();if(!location.hash.startsWith('#event-'))lay(cl_);", 1)
    swap('back closes a help topic', "if(b){gk=b.dataset.g;helps(1)}};", "if(b){gk=b.dataset.g;helps(1);lay(hshut)}};const hshut=()=>{gk='';if(view_!=='help')return;helps();$('gpt').scrollIntoView({block:'center'})};", 1)
    swap('help tab closes a topic', "if(view_==='help'){gk='';helps();scrollTo(0,0)}", "if(view_==='help'){gk='';helps();unlay(hshut);scrollTo(0,0)}", 1)
    swap('other ways to get around', '<a href="tel:6133929640">Call County Transit</a></div></div></div></div>', '<a href="tel:6133929640">Call County Transit</a></div></div></div>' + WAYS + '</div>', 1)
    swap('on-demand pointer', """an on-demand ride is $5 on weekdays, when there’s room. <a href="https://www.thecounty.ca/public-and-specialized-transit/" target="_blank" rel="noopener">See how to book</a></p>""", '<a href="/transit/" id="bwl">see Rides on Demand</a></p>', 1)
    swap('ways jump', "$('bma').textContent='Plan a trip in the Transit app';const nt", "$('bma').textContent='Plan a trip in the Transit app';$('bmn').onclick=e=>{if(e.target.id==='bwl'){e.preventDefault();$('bwy').scrollIntoView();$('bwh').focus({preventScroll:true})}};const nt", 1)
    swap('ways spacing', '.gc h3{font-size:20px', '#bwy{margin-top:36px}#bwy h2{font-size:25px;line-height:1.2;letter-spacing:-.01em;padding-bottom:4px}#bwy .gc p+p{margin-top:10px}#bwy h2+.gc{border-top:0}.gc h3{font-size:20px', 1)
    swap('use my location', "const b=e.target.closest('button');if(!b)return;const a=b.dataset.a;if(a[0]==='|'){$('ha').value=' '", """const b=e.target.closest('button');if(!b)return;if('loc'in b.dataset){const say=x=>$('hm').textContent=x;say('Finding the nearest address…');navigator.geolocation.getCurrentPosition(g=>{const p=[g.coords.latitude,g.coords.longitude],N=Object.keys(AD.a).flatMap(nums).map(x=>[dist(p,x.p),x]).sort((x,y)=>x[0]-y[0]).slice(0,3);if(N[0][0]>3000){$('hd').innerHTML='';say('You look to be outside the County. Type an address in Prince Edward County.');return $('ha').focus()}say('Tap the address closest to yours. Your location stays on this device.');$('hd').innerHTML=N.map(([,x])=>`<button type="button" data-a="${esc(x.n+' '+x.s)}">${esc(x.n+' '+x.s)}</button>`).join('');$('hd').querySelector('button').focus()},()=>{say('We could not get your location. Check the spelling of your street.');$('ha').focus()},{timeout:15000,maximumAge:6e5});return}const a=b.dataset.a;if(a[0]==='|'){$('ha').value=' '""", 1)
    swap('village street', "const s=Object.keys(AD.a).find(k=>cn(k)===cn(m[2]));return", "const K=Object.keys(AD.a),s=(V&&K.find(k=>cn(k)===cn(V+' '+m[2])))||K.find(k=>cn(k)===cn(m[2]));return", 1)
    swap('village list', " const st=Object.keys(AD.a).filter(k=>(' '+cn(k)).includes(' '+q))", " const V=($(I).value.match(VIL)||[])[1],VS=V&&Object.keys(AD.a).filter(k=>cn(k)===cn(V+' '+q)),st=VS?.length?VS:Object.keys(AD.a).filter(k=>(' '+cn(k)).includes(' '+q))", 1)
    swap('no guessing', "/tap your/i.test($('hm').textContent))", "/tap your/i.test($('hm').textContent)&&sure(b[0].dataset.a,$('ha').value))", 1)
    swap('no guessing, transit', "/tap your/i.test($('bam').textContent))", "/tap your/i.test($('bam').textContent)&&sure(b[0].dataset.a,$('baa').value))", 1)
    swap('sure', "$('hf').onsubmit=async", "const sure=(a,q)=>cn(a.replace(/^\\d+\\s+/,'')).startsWith(cn(ac(q).replace(/^\\s*\\d+[a-z]?\\s+/i,'')));\n$('hf').onsubmit=async", 1)
    # votes: everyone against is unanimous too
    sub('unanimous', r"(&&\(!s\|\|)v\.a\.length", lambda m: m[1] + "v.a.length&&v.f.length")
    # the Transit map stops where its drawing stops, and the zoom buttons keep clear of the first stop
    swap('transit edges', "BM.setMaxBounds([[43.7,-77.85],[44.4,-76.7]]);", "BM.setMaxBounds(BMB);BM.setMinZoom(BM.getBoundsZoom(BMB,true));L.rectangle([[43.2,-78.2],[43.822,-76.3]],{interactive:false,stroke:false,fillOpacity:1,fillColor:css('water')}).addTo(BM).bringToBack();", 1)
    swap('transit edges value', "async function bmap(){", "const BMB=[[43.4,-77.76],[44.19,-76.8]];async function bmap(){", 1)
    swap('transit fit', "{animate:false,padding:[24,24]})};", "{animate:false,paddingTopLeft:[62,24],paddingBottomRight:[24,24]});const y_=BM.latLngToContainerPoint([44.19,-77.2]).y;if(y_>0)BM.panBy([0,y_],{animate:false});BM.setMaxBounds(BMB)};", 1)
    swap('transit fit, one move', "BM.invalidateSize();BM.fitBounds([[Math.min(...S", "BM.setMaxBounds(null);BM.invalidateSize();BM.fitBounds([[Math.min(...S", 1)
    # planning list: there is no map beside it, so a building picture instead of a map number
    swap('planning pins', '<button class="dr" data-i="${i}" aria-expanded="false"><span class="pin">${i+1}</span>', '<button class="dr" data-i="${i}" aria-expanded="false"><span class="ti" style="--c:#cfe0bd">${hic(\'build\')}</span>', 1)
    # keyboard and screen reader users keep their place
    swap('focus, new address', "home();$('ha').focus()}", "$('hf').hidden=false;home();$('ha').focus()}", 1)
    swap('focus, address set', "$('ha').blur();$('hd').innerHTML='';pst();home();scrollTo(0,0);return true", "$('ha').blur();$('hd').innerHTML='';pst();home();scrollTo(0,0);$('h').tabIndex=-1;$('h').focus({preventScroll:true});return true", 1)
    swap('focus, calendar', "cm+=+b.dataset.m*(nW()-1);cal();return", "cm+=+b.dataset.m*(nW()-1);cal();($('cal').querySelector(`[data-m=\"${b.dataset.m}\"]:not([disabled])`)||$('cal').querySelector('[data-m]:not([disabled])'))?.focus({preventScroll:true});return", 1)
    swap('focus, police tiles', "sfx=false;safe();if(sfk)$('sfh2').scrollIntoView({block:'start'})", "sfx=false;const k_=b.dataset.k;safe().then(()=>[...$('sft').querySelectorAll('button')].find(x=>x.dataset.k===k_)?.focus({preventScroll:true}));if(sfk)$('sfh2').scrollIntoView({block:'start'})", 1)
    swap('focus, votes', "$('mp').onclick=()=>{vi_--;seats()};$('mn').onclick=()=>{vi_++;seats()};", "$('mp').onclick=()=>{vi_--;seats();if($('mp').disabled)$('mn').focus()};$('mn').onclick=()=>{vi_++;seats();if($('mn').disabled)$('mp').focus()};", 1)
    # large text: when the menu no longer fits, let the header and the tight rows wrap
    swap('large text', "function swap(){const e_=", "const bigt=()=>{const n=document.querySelector('.top nav'),c=document.body.classList;c.remove('bigt');if(n.scrollWidth>n.clientWidth+2||[...n.children].some(a=>a.getBoundingClientRect().right>innerWidth+1))c.add('bigt')};bigt();document.fonts?.ready.then(bigt);addEventListener('load',bigt);addEventListener('resize',bigt);\nfunction swap(){const e_=", 1)
    swap('polish styles', '</head>', """<style>.ky_{display:inline-flex;align-items:center;gap:7px;margin-right:16px}.ky_ i{width:14px;height:14px;border-radius:3px;flex:none}#h:focus{outline:0}
.gq b{width:auto!important;min-width:52px}.dr .ti{width:32px;height:32px;border-radius:6px}.dr .ti svg{width:20px;height:20px}
#ctf textarea[aria-invalid=true][id]{border:2px solid var(--brick)}
@media(min-width:701px) and (max-width:1000px){#spl li,#spl li.tap:not(.hp){grid-template-columns:minmax(0,1fr) 22px;gap:0 12px}#spl li:not(.hp) .sx,#spl li:not(.hp)>div:nth-child(2){grid-column:1}#spl li:not(.hp) .go2{grid-column:2;grid-row:1/3}}
@media(max-width:700px){.od_>.lk.lk+.lk{margin-left:0}#sfw.chips{display:flex;flex-wrap:wrap}#sfw.chips button{flex:1 1 0;min-width:max-content}}
.bigt .top,.bigt .top nav{flex-wrap:wrap!important;gap:4px 14px!important;justify-content:flex-start!important}.bigt #nz{position:static!important}.bigt .top nav a{white-space:normal}.bigt #tm button,.bigt #tm b{overflow-wrap:anywhere;hyphens:auto}</style></head>""", 1)

def support(swap, sub):
    """Community Support, and the Add an Event form."""
    swap('support heading', "$('h').textContent='Community Support in Belleville'", "$('h').textContent='Community Support in the County'", 1)
    swap('alerts sign-up', 'Get emergency alerts on your phone. <a href="https://www.belleville.ca/home-and-property/fire-and-emergency-services/belleville-alerts/" target="_blank" rel="noopener">Sign up for Belleville Alerts</a>', 'Get County news and notices by email. <a href="https://www.thecounty.ca/newsletter-signup/" target="_blank" rel="noopener">Sign up with the County</a>', 1)
    swap('logo beside the support button', '@media(max-width:374px){.brand svg{height:28px', '@media(max-width:389px){.brand svg{height:31px!important}}\n@media(max-width:374px){.brand svg{height:28px', 1)
    swap('form place', 'For events open to the public, in Belleville and nearby.', 'For events open to the public in Prince Edward County.', 1); swap('form privacy choice', 'Only Your Belleville', 'Only Your County', 2)
    sub('form towns', r'<select id="ae_w">.*?</select>', lambda m: '<select id="ae_w">' + ''.join(f'<option>{t}</option>' for t in FORM_TOWNS) + '</select>')
    # the form has its own address in config.json. In the private draft the form opens, but nothing is sent
    swap('no council poll until it has a server', 'async function polls(){if(!aeurl||!isP)return;', 'async function polls(){if(!PX||!aeurl||!isP)return;')
    swap('location button 1', "$('ha').onfocus=()=>{hdata()", "let hush=0;const back=()=>{hush=1;$('ha').focus();hush=0};$('ha').onfocus=()=>{if(hush)return;hdata()")
    swap('location button 2', "if(N[0][0]>3000){$('hd').innerHTML='';say('You look to be outside the County. Type an address in Prince Edward County.');return $('ha').focus()}", "if(N[0][0]>1500+Math.min(g.coords.accuracy||0,1500)){$('hd').innerHTML='';say('You look to be outside the County. Type an address in Prince Edward County.');return back()}")
    swap('location button 3', "say('Tap the address closest to yours. Your location stays on this device.')", "say((g.coords.accuracy>250?'Your device gave only a rough location, so yours may not be here. ':'')+'Tap the address closest to yours. Your location stays on this device.')")
    swap('location button 4', "()=>{say('We could not get your location. Check the spelling of your street.');$('ha').focus()},{timeout:15000,maximumAge:6e5}", "()=>{say('We could not get your location. Check the spelling of your street.');back()},{enableHighAccuracy:true,timeout:15000,maximumAge:6e4}")
    swap('form address', "if(/^https:\\/\\//.test(c.bus||'')){lurl", "if(/^https:\\/\\//.test(c.add||'')){aeurl=new URL(c.add).origin;aeck()}else if(PV_)$('aeb').hidden=false;if(/^https:\\/\\//.test(c.bus||'')){lurl", 1)
    swap('form in the draft', "$('aes').disabled=true;$('aes').textContent='Sending…';say('');", "if(!aeurl)return say('This is a private draft, so nothing was sent. On the live site, you would now get an email to confirm.');$('aes').disabled=true;$('aes').textContent='Sending…';say('');", 1)

def safety(swap, sub):
    """The Safety page: OPP numbers, Belleville's own time spans, and a count by month."""
    swap('no time listed', "!w[1]?'All day'", "!w[1]?'Check times'", 1)      # the source gave no time: never claim it is on all day
    # Belleville waits for the daily brief before it shows 48 hours. The OPP has no daily brief, so an empty span just says so
    swap('no brief to wait for', "cov=!one||PB.briefs.some(b=>b.b>a)", "cov=true", 1); swap('empty span', "' It has no incidents we can list for this time.'", "' None to list for this time.'", 1)
    swap('police phone', 'Not an emergency? Call <a href="tel:6139660882">613-966-0882</a>', 'Not an emergency? Call <a href="tel:18883101122">1-888-310-1122</a>', 1)
    swap('no briefs', 'n0=PB.briefs[0],', 'n0=null,', 1); swap('reports note', "(n0?`Up to 5 am on ${long(n0.b)}.`:'')", "'The OPP writes about a few cases a month, not every call.'", 1)
    swap('report pop-up', "f=PB.briefs.find(k=>k.u===x.u),C={}", "C={},f=PB.items.filter(k=>k.u===x.u).length>1", 1); swap('busy line', "f?['How busy it was',`Police answered ${f.n} calls from ${shrt(f.a)} to ${shrt(f.b)}.`]:['','']", "['','']", 1)
    swap('report link', "links:[['Read the police report',x.u]],note:'We leave out names and personal details, but the police report may include them.", "links:[['Read the news report',x.u]],note:'We leave out names and personal details, but the news report may include them.", 1)
    swap('time in pop-up', "long(x.e)+(x.t?', '+x.t:'')", "long(x.e)+(x.t?', '+x.t.toLowerCase():'')", 1)
    sub('police sources', r'<p id="fy" hidden>.*?</p>', lambda m: '<p id="fy" hidden>Last updated <span id="fyd"></span>, from OPP reports printed by <a href="https://www.countylive.ca/prince-edward-opp-reports-2026/">countylive.ca</a>, <a href="https://quinteist.com/">the Quinteist</a> and <a href="https://www.inquinte.ca/">InQuinte</a>. This is not a police website. Yearly numbers are from Statistics Canada, for <a href="https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3510018801">the County</a> and <a href="https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3510002601">Canada</a>.</p>')
    swap('month heading', '<h2>Is It Busier Than Usual?</h2>', '<h2>Reports by Month</h2>', 1)
    sub('month chart', r"/\* calls per day:.*?(?=async function yearly)", lambda m: MONTHS)
    swap('score heading', '<h2>Is Belleville Getting Safer?</h2>', '<h2>Is the County Getting Safer?</h2>', 1); swap('score legend', '</i>Belleville</span><span><i class="ca">', '</i>The County</span><span><i class="ca">', 1)
    swap('score words', 'Belleville scored ${B[n]', 'The County scored ${B[n]', 1); swap('score label', '${q}: Belleville ${B[i]}', '${q}: the County ${B[i]}', 1)
    swap('score link', '<p><a href="#ask-crime">See this year so far, by type of crime</a></p>', '<p><a href="https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3510018801" target="_blank" rel="noopener">See the numbers at Statistics Canada</a></p>', 1)
    swap('call police', '<p>613-966-0882, then press 1.</p></div><div class="go2"><a href="tel:6139660882">', '<p>1-888-310-1122, any time of day. This is the OPP line.</p></div><div class="go2"><a href="tel:18883101122">', 1)
    swap('appeals', "(PB?.help||[]).filter(x=>/^https:\\/\\/www\\.bellevilleps\\.ca\\//.test(x.u));", "(PB?.help||[]).filter(x=>/^https:\\/\\/(www\\.countylive\\.ca|quinteist\\.com|www\\.inquinte\\.ca)\\//.test(x.u)&&x.e>=add(now()[0],-30)).map(x=>({...x,t0:x.t,d:x.e,t:x.k,n:'Police want '+(x.a.length>2?x.a.slice(0,2).join(', ')+' and more':x.a.join(' and '))}));", 1)
    sub('appeal details', r"const x=H\[\+b\.dataset\.ph\],\[n,q\]=x\.c;pop\(\{.*?call 911\.'\}\);\s*const m=phi\(x,'phi'\);if\(m\)dlg\.querySelector\('\.db'\)\.prepend\(m\)\};", lambda m: "const x=H[+b.dataset.ph];pop({tag:'OPP',t:x.t,rows:[['When and where',[fmt(x.e,{weekday:'long',month:'long',day:'numeric'}),(x.t0||'').replace('About','about')].filter(Boolean).join(', ')+(x.w?'. '+x.w:'')+'.'],['What police want',x.n.replace('Police want ','').replace(/^./,c=>c.toUpperCase())+'.'],['How you can help','Call the Prince Edward County OPP at 1-888-310-1122. To stay anonymous, call Crime Stoppers at 1-800-222-8477.']],links:[['Call the OPP','tel:18883101122'],['Call Crime Stoppers','tel:18002228477'],['Read the news report',x.u]],note:'This is our short summary, not police’s own words. If something is happening now, call 911.'})};")
    swap('report online', '<p>It already happened, and you don’t know who did it.</p></div><div class="go2"><a href="https://www.bellevilleps.ca/e-reporting/"', '<p>Small thefts, damage, lost property and driving complaints.</p></div><div class="go2"><a href="https://opp.ca/reporting"', 1)
    swap('support line', '<span class="sx">Support</span><div><p>Shelter, counselling, food and more.</p></div><div class="go2"><a href="#help">Get help</a></div></li>', '<span class="sx">Unsigned tip</span><div><p>Crime Stoppers, 1-800-222-8477. You don’t give your name.</p></div><div class="go2"><a href="tel:18002228477">Call with a tip</a></div></li><li><span class="sx">Support</span><div><p>Shelter, counselling, food and more.</p></div><div class="go2"><a href="#help">Get help</a></div></li>', 1)
    sub('how it works', r'<li>We read the police’s daily reports.*?</ul>', lambda m: '<li>Prince Edward County is policed by the Ontario Provincial Police (OPP). It has no public list of County reports, so we read the ones printed by countylive.ca, the Quinteist and InQuinte, once a day.</li><li>We keep only the kind of incident, the day, the time and the general place. Names are left out. Times are close, not exact.</li><li>The day shown is when it happened. If police gave no day, it is the day it was reported, or the report is left out.</li><li>More reports in a month can mean police wrote about more cases, not that more happened. In July and August 2026 the OPP listed its impaired driving charges one by one.</li><li>The yearly score counts crimes reported to police and gives serious ones more weight. In a small place, a few very serious crimes can move one year a lot.</li><li>Family violence is not in the Violence number. Family and partner violence, sexual offences, and anything about children or someone’s health are counted, but we show no details. The same goes for reports our computer can’t sort.</li><li>A computer sorts the reports, so it can make mistakes. Open the report for the exact wording.</li></ul>')
    swap('notice link', "['See the police notice',x.u]", "['Read the news report',x.u]", 1)

MONTHS = r"""/* reports per month: impaired driving is the darker part of each bar */
function calls(){const t=PB.checked,N=[...Array(12)].map((_,i)=>{const q=new Date(Date.UTC(+t.slice(0,4),+t.slice(5,7)-12+i,1));return q.toISOString().slice(0,7)}),B=N.map(m=>{const X=PB.items.filter(x=>x.e.startsWith(m));return{m,n:X.length,d:X.filter(x=>x.k==='Impaired driving').length}}),e=$('cbc'),T=B.reduce((n,b)=>n+b.n,0),R=B.reduce((n,b)=>n+b.d,0),nm=(m,o)=>fmt(m+'-01',{month:o});
 $('cbs').innerHTML=`<b>${R} of the last ${T}</b> reports are about impaired driving.`;
 const W=Math.max(260,e.clientWidth),H=Math.max(170,Math.min(290,innerWidth>1000?e.clientHeight:180)),b0=H-24,mx=Math.max(1,...B.map(b=>b.n)),w=W/12,y=v=>b0-v/mx*(b0-24);
 e.setAttribute('aria-label',`Police reports by month. ${B.map(b=>`${nm(b.m,'long')}: ${b.n}, ${b.d} for impaired driving`).join('. ')}.`);
 e.innerHTML=`<svg viewBox="0 0 ${W} ${H}" aria-hidden="true">${B.map((b,i)=>`<rect data-i="${i}" x="${i*w+2}" y="${y(b.n)}" width="${w-4}" height="${b0-y(b.n)}" rx="2" fill="#7fb3c8"/><rect data-i="${i}" x="${i*w+2}" y="${y(b.d)}" width="${w-4}" height="${b0-y(b.d)}" rx="2" fill="${css('hi')}"/><text x="${(i+.5)*w}" y="${y(b.n)-6}" font-size="14" text-anchor="middle">${b.n||''}</text><text x="${(i+.5)*w}" y="${H-5}" font-size="14" text-anchor="middle">${W<430?nm(b.m,'narrow'):nm(b.m,'short')}</text>`).join('')}<line x1="0" x2="${W}" y1="${b0}" y2="${b0}" stroke="${css('line')}"/></svg>`;
 $('cbn').textContent='Dark: impaired driving. Light: everything else. Tap a month.';
 e.onclick=v=>{const i=Math.max(0,Math.min(11,Math.floor((v.clientX-e.getBoundingClientRect().left)/e.clientWidth*12))),b=B[i];e.querySelectorAll('rect').forEach(r_=>r_.classList.toggle('on',+r_.dataset.i===i));$('cbn').innerHTML=`<b>${nm(b.m,'long')} ${b.m.slice(0,4)}:</b> ${b.n} ${b.n===1?'report':'reports'}, ${b.d} for impaired driving.`};
 if(!calls.o){calls.o=new ResizeObserver(()=>{const w=e.clientWidth;if(w&&w!==cbw&&view_==='safety'){cbw=w;calls();yearly()}});calls.o.observe(e)}}
"""

def mystreet(swap, sub):
    """The home page: the same address box, tiles and Today section, with County data."""
    C1023 = '<a href="tel:6134762148,1023">613-476-2148, extension 1023</a>'
    # address box
    swap('sample address', 'id="ha" placeholder="24 Dunbar St"', 'id="ha" placeholder="332 Picton Main St"', 1); swap('address hint', 'like 24 Dunbar St.', 'like 332 Picton Main St.', 2)
    swap('box intro', 'See your garbage day, plowing and road work.', 'See your garbage day, bus stop and road work.', 1)
    swap('box help', 'Garbage day, plowing, road work and more. It stays on your device.', 'Garbage day, plowing, bus stop, road work and more. It stays on your device.', 1)
    # people write County roads many ways, and leave the village off "Main St"
    swap('road names', "cn=s=>s.toLowerCase().replace(/[.,’']/g,'').trim()", "cn=s=>s.toLowerCase().replace(/[.,’']/g,'').trim().replace(/^(?:prince edward )?(?:county|cty|co)\\s*(?:road|rd)?\\s*(?=\\d)|^(?:cr|pec)\\s*(?=\\d)/,'county road ').replace(/^county road 49$/,'highway 49').replace(/^(?:highway|hwy)\\s*33$/,'loyalist pkwy').replace(/^big island (?:road|rd) (north|south|n|s)$/,(m,d)=>(d[0]==='n'?'north':'south')+' big island rd')", 1)
    swap('street search', "const st=Object.keys(AD.a).filter(k=>cn(k).startsWith(q)),", "const st=Object.keys(AD.a).filter(k=>(' '+cn(k)).includes(' '+q)).sort((a,b)=>cn(b).startsWith(q)-cn(a).startsWith(q)),", 1)
    swap('village in address', r"\s+belleville\b.*$/i", r"\s+(?:picton|wellington|bloomfield|consecon|milford|cherry valley|hillier|ameliasburgh?|carrying place|demorestville|rossmore|belleville)(?!\s+main\b)\s*(?:,?\s*on(?:tario)?)?\s*$/i", 1)
    # tiles
    swap('ward line', "`Ward ${ward} · ${long(t)}`", "`Ward ${ward}, ${PD.wards[ward]} · ${long(t)}`", 1)
    # every address has a pickup day and a ward; nobody is sent to the County's PDF map
    swap('no garbage day', """tile('#cfe0bd','bin','Garbage day','Not listed','Call the City at 613-967-3275.<button class="cbt binb\"""", """tile('#cfe0bd','bin','Garbage day','Call to Check','Call the County at 613-476-2148, ext. 1023.<button class="cbt binb\"""", 1)
    swap('close to a line', "`Every ${DW[wd]}.`}${dl", "`Every ${DW[wd]}.`}${zone||est_?(zone===1?' Your address is close to where the pickup day changes':' Worked out from the houses beside yours')+', so confirm it at <a href=\"tel:6134762148,1023\">613-476-2148, ext. 1023</a>':''}${dl", 1)
    swap('estimated flag', "const{p,c,s,n}=HA,[wd,zone", "const{p,c,s,n,e:est_}=HA,[wd,zone", 1)
    swap('bin help', 'call the City at <a href="tel:613-967-3275">613-967-3275</a>', 'call the County at ' + C1023, 1); swap('bin list error', 'Call the City at <a href="tel:613-967-3275">613-967-3275</a>', 'Call the County at ' + C1023, 1)
    sub('plowing tile', r"const m=\+t\.slice\(5,7\),win=.*?home\.pc=pc;", lambda m: "const m=+t.slice(5,7),win=m===12||m<4;if(win&&/^Highway 62/.test(HA.s))tile('#d3d7ee','plow','Snow plowing','Ontario Plows It','Highway 62 is a provincial road. Call <a href=\"tel:511\">511</a> for road conditions.');else tile('#d3d7ee','plow','Snow plowing','Busy Roads First',win?(/^Loyalist Pkwy/.test(HA.s)?'Ontario looks after part of this road. ':'')+'The County goes by traffic and speed limit. No parking on any road 12 to 6 am until March 31.':'No parking on any road 12 to 6 am from December to March.');")
    sub('bus tile', r"N\.d<2500\?tile\('#a9d3e2','bus','Nearest bus stop'.*?away\.`\);", lambda m: "tile('#a9d3e2','bus','Nearest bus stop','<bdi id=\"btb\">'+far(N.d)+'</bdi>',`<bdi id=\"btp\">${esc(N.x[2])}. ${N.d>2500?'On-demand rides are $5 from any County address, weekdays.':'Weekdays, Picton to Belleville.'}</bdi><button type=\"button\" id=\"busb\" aria-haspopup=\"dialog\">Next buses and map</button>`);")
    sub('waste tile', r"const tr=NB\.season\.tree\[zone\];.*?Check pickup dates</a>'\);", lambda m: "const wn=dd(t).getDay(),W1=NB.waste.map(x=>[dist(p,[x[0]/1e5,x[1]/1e5]),x]).sort((a,b)=>a[0]-b[0])[0];tile('#f2bda9','tree','Nearest waste site',far(W1[0]),`${esc(W1[1][2])}, ${esc(W1[1][3])}. ${W1[1][4]?'Wednesday and Saturday':'Saturday'}, 8 am to 4 pm.${W1[1][5]?' Takes leaves and yard waste free.':''}`);")
    # near you
    swap('development spots', "...PD.dev.map(v=>", "...PD.dev.filter(v=>v.c).map(v=>", 1); swap('development reach', ".filter(v=>v.d<1500)]", ".filter(v=>v.d<5000)]", 1)
    swap('County projects', "for(const[k,y,ti,ls]of NB.work){if(y<yr)continue;", "for(const[k,y,ti,ls,tx]of NB.work){if(y<yr)continue;if(tx){let b=[1e9];for(const l of ls){const q=toLine(p,l);if(q[0]<b[0])b=q}if(b[0]<5000)G[k+ti]={k,ti,tx,d:b[0],p:b[1],own:k==='Road'&&b[0]<45};continue}", 1)
    swap('County project card', "Object.values(G).map(o=>({", "Object.values(G).map(o=>o.tx?{d:o.d,p:o.p,own:o.own,i:o.k==='Road'?'work':'build',c:'#f3cf96',h:o.ti,x:o.tx}:({", 1)
    swap('nothing near', 'No planned road work or new buildings close to you in the City’s records.', 'Nothing within 5 km of you on the County’s project list or in its planning notices.', 1)
    swap('near note', "'Planned road work and new buildings. Years can change.'", "'From the County’s project list and planning notices. Dates can change.'", 1)
    swap('map edges', '[[43.95,-77.75],[44.4,-77]]', '[[43.82,-77.76],[44.19,-76.80]]', 1); swap('map credit', '© King’s Printer for Ontario · City of Belleville', '© King’s Printer for Ontario · County of Prince Edward · Statistics Canada', 1)
    swap('map zoom', "base('hmap',11,p,15.5)", "base('hmap',10,p,14.5)", 1); swap('map zoom, no pins', "HM.setView(p,NB.stops.some(x=>dist(p,[x[0]/1e5,x[1]/1e5])<900)?15:13.5,{animate:false})", "HM.setView(p,14.5,{animate:false})", 1)
    # today
    swap('today heading', '<h2>Today in Belleville</h2>', '<h2>Today in the County</h2>', 1); swap('weekend empty', 'Nothing listed in Belleville this weekend.', 'Nothing listed in the County this weekend.', 1)
    swap('weather record', "items/on-3?f=json').then(d=>{if(d.properties.name.en==='Belleville')", "items/on-27?f=json').then(d=>{if(d.properties.name.en==='Prince Edward')", 1)
    swap('weather page', 'coords=44.163,-77.384', 'coords=44.02,-77.26', 1); swap('warning page', 'https://weather.gc.ca/warnings/report_e.html?onrm32', 'https://weather.gc.ca/en/location/index.html?coords=44.02,-77.26', 1)
    swap('warning area', 'bbox=-77.40,44.15,-77.37,44.18&limit=50', 'bbox=-77.6,43.88,-77.0,44.1&limit=50', 1); swap('warning names', "/Belleville/.test(p.feature_name_en||'')", "/Picton|Consecon/.test(p.feature_name_en||'')", 1)
    # two forecast areas cover the County: show a warning once, and name the area when only one has it
    swap('one of each warning', "Date.parse(a.expiration_datetime)>n):[],", "Date.parse(a.expiration_datetime)>n).sort((a,b)=>/Picton/.test(b.feature_name_en)-/Picton/.test(a.feature_name_en)).filter((a,i,A)=>A.findIndex(b=>b.alert_name_en===a.alert_name_en)===i).map((a,i,A)=>({...a,only:TD.wx.list.filter(b=>b.alert_name_en===a.alert_name_en).length<2?(/Picton/.test(a.feature_name_en)?'Picton and Sandbanks area':'Consecon area'):''})):[],", 1)
    swap('warning source', "<span>From Environment Canada, ${clk(a.publication_datetime)}</span>", "<span>${a.only?a.only+'. ':''}From Environment Canada, ${clk(a.publication_datetime)}</span>", 1)
    sub('live closures', r",js_\('https://gis\.belleville\.ca/arcgis/rest/services/BV_GIS/Road_Closures.*?\}\)\)\}\}\)", lambda m: "")
    swap('bus areas', r"/belleville|quinte west|centre hastings|all (school )?(buses|bus|transportation|areas|zones)|tri-?board/i.test(k.text)||!/hastings|frontenac|kingston|addington|prince edward/i.test(k.text)", r"/prince edward|picton|all (school )?(buses|bus|transportation|areas|zones)|tri-?board/i.test(k.text)||!/hastings|frontenac|kingston|addington|belleville|quinte west/i.test(k.text)", 1)
    swap('bus note', 'None we found mention Belleville. Tap to check.', 'None we found mention the County. Tap to check.', 1); swap('snow day', 'Look for Belleville and Quinte West.', 'Look for Prince Edward County.', 1)
    swap('no bus claims once the timetable has ended', "L=bnone()?", "L=bold()?'<b>Bus times are not shown.</b> The timetable we have has ended. The ferry is still below.':bnone()?")
    swap('closure page', 'https://experience.arcgis.com/experience/5b53b925d48c48738ce37013146b5560', 'https://www.thecounty.ca/news-notices/', 1)
    swap('closure text', "'No Closures Posted':'Check the Map','See the City’s closure map.'", "'No Closures Posted':'Check the Notices','See the County’s notices.'", 1); swap('closure reach', "more across the city'", "more across the County'", 1)
    swap('closure pop-up', "tag:'From the City’s closure map',t:'Road Closures'", "tag:'From the County’s notices',t:'Roads Right Now'", 1); swap('closure link', "links:[['Open the City’s closure map',CU]],note:'The City can change these at any time.'", "links:[...RL.slice(0,3).map(k=>['Read the '+k.Street_Name+' notice',k.u]),['See all County notices',CU]],note:'The County can change these at any time. Crashes and weather can close roads with no notice here.'", 1)
    swap('street count', "' Street'+(S.length>1?'s':'')+' Affected'", "' Road'+(S.length>1?'s':'')+' Affected'", 1)
    # water problems and burning rules: two more boxes, and a banner like the weather one when tap water is not safe
    swap('icons', "tpow:'M13 2L5 14h6l-1 8 8-12h-6z',", "tpow:'M13 2L5 14h6l-1 8 8-12h-6z',tdrop:'M12 3c4 5 6 8 6 11a6 6 0 01-12 0c0-3 2-6 6-11zM9 14a3 3 0 003 3',tfire:'M12 3c1 4 6 6 6 11a6 6 0 01-12 0c0-2 1-4 2-5 0 2 1 3 2 3 1-3 0-6 2-9zM12 20c-1.500 0-2.500-1-2.500-2.500S12 14 12 14s2.500 2 2.500 3.500S13.500 20 12 20',", 1)
    swap('water and burning boxes', "if(ME.kids)G.unshift(...G.splice(1,1));", "{const w=wtile(),b=btile_();G.push(tile('#bfe0dc','tdrop','Water',w[0],w[1],''),tile('#e6cfb8','tfire','Burning',b[0],b[1],''));if(w[2])up.push('water '+clk(TD.water.at));if(b[2])up.push('burning '+clk(TD.burn.at))}if(ME.kids)G.unshift(...G.splice(1,1));", 1)
    swap('seven boxes', "$('tdg').classList.toggle('n6',G.length===6);", "$('tdg').classList.toggle('n6',G.length===6);$('tdg').classList.toggle('n7',G.length===7);", 1)
    swap('water banner', "$('tdw').innerHTML=X.map((a,i)=>{", "$('tdw').innerHTML=wboil().map(b=>`<button type=\"button\" class=\"wn\" data-boil aria-haspopup=\"dialog\">${AI}<span><b>${b.k==='drink'?'Do Not Drink the Tap Water':'Boil Your Tap Water'}</b><span>${esc(b.w||'Check which areas')}. From the County, ${shrt(b.d)}</span></span><u>Read</u></button>`).join('')+X.map((a,i)=>{", 1)
    swap('water banner press', "$('tdw').onclick=e=>{", "$('tdw').onclick=e=>{if(e.target.closest('[data-boil]'))return TPOP.Water();", 1)
    swap('water and burning pop-ups', "TPOP['City Buses']=()=>{location.hash='buses'};", """TPOP['City Buses']=()=>{brt_='';location.hash='transit'};
const WN='https://www.thecounty.ca/news-notices/',cu_=u=>/^https:\\/\\/www\\.thecounty\\.ca\\//.test(u)?u:WN,wfr=()=>TD.water&&ago(TD.water.at)<24,wboil=()=>TD.water&&ago(TD.water.at)<72?TD.water.boil:[],wwork=()=>wfr()?TD.water.work.filter(k=>(k.b||add(k.a,6))>=now()[0]):[],wday=k=>!k.b?'Started '.replace('Started',k.a>now()[0]?'Starts':'Started')+shrt(k.a):k.a===k.b?shrt(k.a):shrt(k.a)+' to '+shrt(k.b);
function wtile(){const B=wboil(),W=wwork();if(B.length)return[B.some(b=>b.k==='drink')?'Do Not Drink It':'Boil Your Water',(B.map(b=>b.w).filter(Boolean).join(', ')||'Check which areas')+'. Tap to read.',wfr()];if(!wfr())return['Check the Notices','See the County’s notices.',0];if(W.length)return[W.length>1?W.length+' Notices Posted':W[0].k==='Flushing'?'Pipe Flushing':W[0].k==='Bulk water station'?'Water Station Notice':'Repair Work',(W[0].w?W[0].w+', '+wday(W[0]).replace(/^S(?=tart)/,'s'):wday(W[0]))+'. Tap to see.',1];return['No Problems Posted','For town water. Tap to learn more.',1]}
/* highways: 511 updates each stretch a few times a day, so an old report is left out */
const hwys=()=>TD.hwy&&ago(TD.hwy.at)<4?TD.hwy.c.filter(k=>ago(k.at)<16):[],hsay=k=>{const s=k.c.join(' and ');return s[0].toUpperCase()+s.slice(1)+(k.v&&k.v!=='good'?', '+k.v+' visibility':'')+(k.d?', drifting snow':'')},hwhen=k=>'Reported '+(iso(new Date(k.at))===now()[0]?'at '+clk(k.at):shrt(iso(new Date(k.at)))+' at '+clk(k.at)),hrows=L=>!L.length?[]:new Set(L.map(hsay)).size===1&&L.length>1?[['Highways 33, 49 and 62',hsay(L[0])+' in the County. '+hwhen(L.reduce((a,b)=>a.at<b.at?a:b))+'.']]:L.map(k=>[k.w,hsay(k)+'. '+hwhen(k)+'.']);
/* the Glenora ferry. Times are minutes after midnight, and run past 1440 because the last boats leave after midnight */
const fok=()=>TD?.ferry&&ago(TD.ferry.at)<4,fst=()=>fok()?TD.ferry.k:'',fnow=()=>{const[h,m]=now()[1].split(':').map(Number),x=h*60+m;return x<120?x+1440:x},fmin=m=>{m%=1440;const h=m/60|0,q=m%60;return(h%12||12)+(q?':'+String(q).padStart(2,'0'):'')+(h<12?' am':' pm')},
fdep=side=>{const s=TD?.ferry&&ago(TD.ferry.at)<72?TD.ferry.s:'';if(!s)return[];const L=[];for(let m=side?375:360;m<=(side?1515:1500);m+=30)L.push(m);if(s==='quarter')for(let m=615;m<=1185;m+=15)if(!L.includes(m))L.push(m);return L.sort((a,b)=>a-b)},fnext=(side,n)=>fdep(side).filter(m=>m>=fnow()).slice(0,n);
function ftile(){const k=fst(),g=fnext(0,1)[0],a=fnext(1,1)[0],T=[g!=null&&'Glenora '+fmin(g),a!=null&&'Adolphustown '+fmin(a)].filter(Boolean).join(', '),ok=fok()&&k,night=fdep(0).length&&(fnow()<360||(g==null&&a==null));if(k==='off')return['Not Running','Use County Road 49 or Highway 62. Tap to read.',ok];if(night)return['Closed Overnight','The first boat leaves Glenora at 6 am.',ok];if(k==='late')return['Off Schedule','Running, but not at its usual times.',ok];if(k==='on')return['Running',T?'Next: '+T+'.':'Tap to learn more.',ok];return['Check 511',T?'Timetable: '+T+'.':'See if it is running.',0]}
const fpaint=()=>{const b=$('tdg')?.querySelector('[data-p="Glenora Ferry"]');if(!b||!TD)return;const f=ftile();b.querySelector('b').textContent=f[0];b.querySelector('span').textContent=f[1]};setInterval(()=>{if(view_==='home')fpaint()},3e4);
TPOP['Glenora Ferry']=()=>{const k=fst(),F=TD.ferry||{},t=ftile(),off=k==='off',say=side=>{const L=fnext(side,4);return L.length?L.map(fmin).join(', ')+'.':'No more tonight. The first is at '+fmin(side?375:360)+'.'},has=fdep(0).length;pop({tag:'From Ontario 511',t:off?'The Ferry Is Not Running':k==='on'?(t[0]==='Closed Overnight'?'Closed Overnight':'The Ferry Is Running'):k==='late'?'The Ferry Is Off Schedule':'Check Before You Go',rows:[['Right now',({on:t[0]==='Closed Overnight'?'The ferry is in service, and starts again in the morning.':'In service.',late:'It is running, but not at its usual times.',off:'It is out of service.'}[k]||'We could not read its status. Check 511 or call the ferry office.')+(F.x&&fok()?' 511 says: '+F.x.replace(/\\.?$/,'.'):'')+(k?' Checked at '+clk(F.at)+'.':'')],...(off||k==='late'||!has?[]:[['Next from Glenora',say(0)],['Next from Adolphustown',say(1)]]),...(F.n||[]).filter(n=>n.b>=now()[0]).map(n=>['Change '+(n.a<=now()[0]?'today':'coming up'),'The County posted a ferry notice for '+shrt(n.a)+(n.b!==n.a?' to '+shrt(n.b):'')+'.']),[off?'Use this road instead':'If it stops','Take County Road 49 over the Skyway Bridge, or Highway 62 through Belleville.'],['Hours','Every day, 6 am to 1:15 am.'+(F.s==='quarter'?' Every 15 minutes from 10:15 am to 7:45 pm, and every 30 minutes the rest of the day.':F.s==='half'?' Every 30 minutes.':'')],['Size limit','Up to 21 vehicles. Nothing taller than 4.1 metres (13 feet 5 inches).'],['Questions?','Call the ferry office at 613-476-2641.']],links:[...(F.n||[]).slice(0,1).map(n=>['Read the ferry notice',cu_(n.u)]),['See the ferry on 511','https://511on.ca/list/ferryterminals'],['Call the ferry office','tel:6134762641'],['See the official times','https://www.ontario.ca/page/ferry-services']],note:'Times are from the timetable, not the boat’s live position. In busy times you may wait for more than one boat.'});if(view_!=='buses'&&has){const b=document.createElement('button');b.type='button';b.textContent='See it on the map';b.onclick=()=>{dlg.close();brt_='F';location.hash='transit'};dlg.querySelector('.act').prepend(b)}};
const bk_=()=>TD.burn&&ago(TD.burn.at)<6?TD.burn.k:'',BKT={ok:['Fires Allowed','With a permit you turn on each day.'],partial:['Partial Burn Ban','Only small or screened fires. Tap to read.'],no:['Burn Ban','No outdoor fires. Tap to read.']};
function btile_(){const k=bk_(),x=BKT[k];return x?[...x,1]:['Check First','See if fires are allowed today.',0]}
TPOP.Water=()=>{const B=wboil(),W=wwork(),D_=B.some(b=>b.k==='drink');pop({tag:'From the County’s notices',t:B.length?(D_?'Do Not Drink the Tap Water':'Boil Your Tap Water'):'Water Right Now',rows:[...B.map(b=>[b.w||'Read which areas','Posted '+shrt(b.d)+'. It stays in place until the County says it is lifted.']),...(B.length?(D_?[['What to do','Use bottled water for drinking, cooking and brushing teeth. Boiling may not help. Read the notice for what is safe.']]:[['What to do','Bring water to a rapid boil for at least one minute before drinking it, making ice or baby formula, brushing teeth or washing raw food.']]):[]),...W.map(k=>[k.k+(k.w?', '+k.w:''),wday(k)+'. '+k.x]),...(B.length||W.length?[]:[['Town water',wfr()?'We found no boil-water notices, repairs or flushing in the County’s notices for the next week.':'We could not read the notices just now. Use the link below.']]),['If your water is coloured','Run the cold tap until it is clear. Do not do laundry until then, because it can stain.'],['On a well?','These notices are only for town water. Public Health can tell you how to get your well tested.'],['Report a problem','Call the County at 613-476-2148.']],links:[...[...B,...W].slice(0,3).map(k=>['Read the '+(k.k==='boil'||k.k==='drink'?'water safety':k.w||k.k.toLowerCase())+' notice',cu_(k.u)]),['See all County notices',WN],['Call the County','tel:6134762148']],note:'A burst pipe can shut water off before a notice is posted. Some private water systems send their own notices.'})};
TPOP.Burning=()=>{const k=bk_(),y=now()[0];pop({tag:'From Prince Edward County Fire and Rescue',t:{ok:'Fires Are Allowed',partial:'Partial Burn Ban',no:'Burn Ban: No Outdoor Fires'}[k]||'Check Before You Burn',rows:[['Right now',{ok:'All fires are allowed, with a permit. Checked at '+clk(TD.burn?.at||0)+'. This can change fast on a windy day.',partial:'Only a small campfire, or a fire in a container with a screened top. No fireworks. Checked at '+clk(TD.burn?.at||0)+'.',no:'No campfires, brush piles, burn barrels or yard waste. Checked at '+clk(TD.burn?.at||0)+'.'}[k]||'We could not tell. Call 1-833-376-1011 or open the permit website to check.'],['Get a permit','Every outdoor fire needs one, even a campfire. It lasts until December 31 and cost $25 in 2026. Buy it online, at the Picton fire station or at any County library.'+(k!=='no'&&y>='2026-12-15'&&y<='2026-12-31'?' A 2027 permit works right away and lasts all of 2027.':'')],['Turn it on each day','Call 1-833-376-1011 or go online every day you have a fire.'],['What you can burn','Firewood, brush, leaves, paper, cardboard, and wood with no paint or treatment. Never garbage.'],['No permit needed','Propane fire pits, and outdoor furnaces that heat a building.'],['If you rent','Only owners, or tenants with the owner’s written permission, can get a permit. Cottage guests use the owner’s permit and turn it on before each fire.'],['Report illegal burning','Call 613-476-2345 right away. In an emergency, call 911.']],links:[['Get or turn on a permit','https://pec.burnpermits.com/'],['Call 1-833-376-1011','tel:18333761011'],['Read the County’s burning rules','https://www.thecounty.ca/residents/services/emergency-services/fire-and-rescue/burn-permits/']],note:'The fire department decides. If its website or phone line says something different, follow that.'})};""", 1)
    # the Glenora ferry and the provincial highways, from Ontario 511
    swap('ferry icon', "tdrop:'M12 3c4 5", "tboat:'M3 15h18l-2.500 5h-13zM6 15V9h9l3 6M9 9V5h3v4M9.500 12h3',tdrop:'M12 3c4 5", 1)
    swap('roads box', "G.push(rf&&S.length?`<button", "const HR=hwys(),HB=HR.filter(k=>k.bad||k.v==='poor'||k.d),HX=TD.hwy&&ago(TD.hwy.at)<4?TD.hwy.w||[]:[],HC=HX.find(k=>k.k==='Closed');if(HR.length)up.push('highways '+clk(TD.hwy.at));if(HC||(!(rf&&S.length)&&(HR.length||HX.length)))G.push(`<button type=\"button\" id=\"tdb\" aria-haspopup=\"dialog\" style=\"--c:#f2bda9\">${hic('tcone')}<small>Roads</small><b>${HC?HC.w+' Closed':HX.length?HX[0].w+' Notice':HB.length?(HB.some(k=>/ice/.test(k.c.join()))?'Icy Highways':HB.some(k=>/snow/.test(k.c.join()))?'Snow on Highways':'Take Care on Highways'):rf?'No Closures Posted':'Check the Notices'}</b><span>${HC||HX.length?'Tap to see where.':HB.length?esc(HB[0].w.split(',')[0]+': '+HB[0].c.join(' and '))+'. Tap to see more.':HR.every(k=>k.c.join()==='dry')?'Highways are dry. Tap to see more.':'Highways are clear of snow and ice. Tap to see more.'}</span></button>`);else G.push(rf&&S.length?`<button", 1)
    swap('roads pop-up source', "pop({tag:'From the County’s notices',t:'Roads Right Now'", "pop({tag:HR.length?'From the County and Ontario 511':'From the County’s notices',t:'Roads Right Now'", 1)
    swap('roads pop-up', "t:'Roads Right Now',rows:RL.filter(k=>k.Street_Name)", "t:'Roads Right Now',rows:[...HX.map(k=>[k.w+': '+k.k.toLowerCase(),k.x]),...hrows(HR)].concat(RL.filter(k=>k.Street_Name)", 1)
    swap('roads pop-up end', "D_(k.End_Date)?'Until '+D_(k.End_Date)+'.':'')]),links:[...RL", "D_(k.End_Date)?'Until '+D_(k.End_Date)+'.':'')])),links:[...RL", 1)
    swap('roads pop-up links', "['See all County notices',CU]],note:'The County can change these at any time.", "...(HR.length?[['See the Bloomfield highway camera','https://511on.ca/map/Cctv/337'],['See Ontario 511','https://511on.ca/']]:[]),['See all County notices',CU]],note:(HR.length?'Highway conditions are from Ontario 511 and do not cover County roads. ':'')+'The County can change its notices at any time.", 1)
    swap('ferry box', "tile('#bfe0dc','tdrop','Water'", "tile('#c3cfe6','tboat','Glenora Ferry',f[0],f[1],''),tile('#bfe0dc','tdrop','Water'", 1); swap('ferry words', "{const w=wtile(),b=btile_();", "{const w=wtile(),b=btile_(),f=ftile();if(f[2])up.push('ferry '+clk(TD.ferry.at));", 1)
    swap('nine boxes', "$('tdg').classList.toggle('n7',G.length===7);", "$('tdg').classList.toggle('n7',G.length===7);$('tdg').classList.toggle('n9',G.length===9);", 1)
    # everyone in the County is on Hydro One's lines
    sub('power tile', r"G\.push\(ME\.pow==='h'\?tile\((.*?)\):tile\(.*?\)\);", lambda m: "G.push(tile(" + m[1] + "));"); swap('power pop-up', "const h=ME.pow==='h',", "const h=true,", 1)
    sub('power question', r"\s*<h3>Who sends your power bill\?</h3><div class=\"op_\">.*?</div>", lambda m: "")
    # County Transit in place of the city bus box
    swap('city bus box', "tile('#d3d7ee','bus','City Buses'", "tile('#d3d7ee','bus','County Transit'", 1); swap('city bus link', "TPOP['City Buses']", "TPOP['County Transit']", 1); swap('city bus box text', """[data-p="City Buses"]""", """[data-p="County Transit"]""", 1)
    swap('holiday button', '>City holiday hours</button>', '>County holiday hours</button>', 1); swap('holiday pop-up', "t:'City Holiday Hours',rows:SM.hol,links:[['See the City’s notice',DY.src]]", "t:'County Holiday Hours',rows:SM.hol,note:'Copied from the County’s notice on December 24, 2026.',links:[['See the County’s notice',DY.src]]", 1)
    swap('questions', '<h2>Big Questions About Belleville</h2>', '<h2>Big Questions About the County</h2>', 1)
    swap('calendar name', 'PRODID:-//Your Belleville//EN', 'PRODID:-//Your County//EN'); swap('calendar id', '@your-belleville', '@your-county')
    # the map program loads beside the page in the private preview, and from the top of the real site
    swap('map program', '<script src="/leaflet.js"></script>', '', 1)
    swap('map styles', '<link rel="stylesheet" href="/leaflet.css">', '''<script>{const b=/^\\/((transit|help|events|politics|safety|contact|beaches|farm-stands|new)\\/)?(index\\.html)?$/.test(location.pathname)?'/':'';document.write('<link rel="stylesheet" href="'+b+'leaflet.css"><script src="'+b+'leaflet.js"><\\/script>')}</script>''', 1)
    sub('sources', r'<p id="fh"(.*?)>Last checked .*?</p>', lambda m: '<p id="fh"' + m[1] + '>Last checked December 24, 2026. Addresses are from Statistics Canada’s <a href="https://www150.statcan.gc.ca/n1/pub/46-26-0002/462600022022001-eng.htm">National Address Register</a>, checked against the house numbers in the <a href="https://data.ontario.ca/dataset/ontario-road-network-orn-composite">Ontario Road Network</a> and the County’s own maps. Wards are from the <a href="https://open-data-pec.hub.arcgis.com/">County’s open data</a>. Garbage days were read from the County’s <a href="' + GARBAGE + '">collection map</a>. All of these can be out of date, so confirm anything important with the County at 613-476-2148, extension 1023. Weather is from <a href="https://weather.gc.ca/">Environment and Climate Change Canada</a>. Road notices are from the <a href="https://www.thecounty.ca/news-notices/">County’s website</a>. School days are from the <a href="https://www.hpedsb.on.ca/community/resources_available/school_calendar">public school board</a>. Headlines are chosen by a computer from local news outlets. Stories about crime, courts and deaths are left out. Contains information licensed under the Open Government Licence – The Corporation of the County of Prince Edward, the Open Government Licence – Ontario and the Statistics Canada Open Licence.</p>')

GARBAGE = 'https://www.thecounty.ca/wp-content/uploads/2025/07/V1_DRAFT_PEC_CurbsideCollectionMap_2025.pdf'
TRANSIT = 'https://www.thecounty.ca/public-and-specialized-transit/'

NEAR_CSS = '.nb_{grid-column:1/-1;padding-bottom:20px;margin-bottom:18px;border-bottom:1px solid #ffffff2e}.nb_ h2{font-size:18px;font-weight:600;margin:0 0 10px}#nbs{display:flex;flex-wrap:wrap;gap:8px}#nbs a{display:flex;align-items:center;gap:12px;min-height:64px;padding:8px 18px 8px 8px;border:1px solid #ffffff70;border-radius:12px;color:inherit;text-decoration:none;font-size:15px;line-height:1.25}#nbs a:hover b{text-decoration:underline}#nbs b{display:block;font-size:17px;font-weight:600}#nbs img{border-radius:10px;flex:none;box-shadow:0 0 0 1px #ffffff40}@media(max-width:700px){#nbs a{width:100%}}'
def nearby(swap, sub):
    """Nearby Sites: our other sites, from data/sites.json. Add a site there with one line; "on": false keeps it hidden until it is live."""
    L = [[x['name'], x['place'], x['url'], x['icon'], x['pages']] for x in json.loads((Path(__file__).resolve().parent.parent / 'data/sites.json').read_text()) if x['on']]
    swap('nearby sites place', '<footer class="w">', '<footer class="w"><nav class="nb_" aria-label="Nearby Sites"><h2>Nearby Sites</h2><div id="nbs"></div></nav>', 1)
    swap('nearby sites list', "function swap(){const e_=", "/* our other sites. Each opens on the page you are on, or its home page if it has no such page. Nothing about you is in the link */\nconst NBS=" + json.dumps(L, ensure_ascii=False) + ",nbs=()=>{$('nbs').innerHTML=NBS.map(([n,w,u,i,p])=>`<a href=\"${u}${p[view_]||'/'}\"><img src=\"${BASE_}${i}\" alt=\"\" width=\"48\" height=\"48\"><span><b>${n}</b>${w}</span></a>`).join('')};nbs();\nfunction swap(){nbs();const e_=", 1)
    sub('street not here', r"say\('We could not find that street\. Check the spelling'\+\(D==='hd'&&navigator\.geolocation\?', or use your location\.':'\.'\)\);", lambda m: "say('We could not find that street in Prince Edward County. Check the spelling, or try a nearby site: ');NBS.forEach(([n,,u],i)=>{const a=document.createElement('a');a.href=u+'/';a.textContent=n;$(M).append(i?' or ':'',a)});$(M).append('.');")
    swap('nearby sites styles', '</head>', '<style>' + NEAR_CSS + '#hm a{color:inherit;display:inline-block;padding:8px 0;margin:-8px 0}</style></head>', 1)
def council(swap, sub):
    """The Politics page: same sections and look, County wards, and only the parts the County has facts for."""
    swap('council heading', "'What Belleville council is deciding'", "'What County council is deciding'", 1)
    swap('empty dates', 'when the City posts them', 'when the County posts them')
    swap('budget heading', '<h2>City Budget</h2>', '<h2>County Budget</h2>', 1); swap('budget link', '>City Budget</a>', '>County Budget</a>', 1)
    # opening graphic: who sits on council, and the budget in four boxes
    swap('hero left', '<h2 id="sh">The Latest Split Vote</h2>', '<h2 id="sh">Your New Council</h2>', 1); swap('budget words', 'Where each $100 of city spending goes, ', 'Where each $100 of County spending goes, ', 1)
    sub('seats', r"v=Q\[vi_\];if\(!v\)return;", lambda m: "v=Q[vi_]||{d:'9',h:'',f:[],a:[],b:[],none:1};document.body.classList.toggle('nov',!!v.none);")
    swap('seat state', "s=v.f.includes(n)?'f':v.a.includes(n)?'a':'b',L_=", "s=v.none?'b':v.f.includes(n)?'f':v.a.includes(n)?'a':'b',L_=", 1)
    swap('seat label', "s==='f'?'for':s==='a'?'against':'absent or not listed'}. See all votes.", "v.none?(m[2]?'Ward '+m[2]+', '+PD.wards[m[2]]:'Mayor'):s==='f'?'for':s==='a'?'against':'absent or not listed'}. ${v.none?'See contact details':'See all votes'}.", 1)
    swap('seat title', "$('mt').textContent=v.h;$('mm').textContent=`${day(v.d)} · ${vi_+1} of ${Q.length}`;", "if(v.none){$('mt').textContent='A mayor and 13 councillors';$('mm').textContent='Sworn in December 1, 2026. Tap a name to reach them.';return}$('mt').textContent=v.h;$('mm').textContent=`${day(v.d)} · ${vi_+1} of ${Q.length}`;", 1)
    reach = "if(!PD.votes.length){$('gw').value=b.dataset.w;$('gw').onchange();$('gw').scrollIntoView({block:'center'});return}"
    swap('seat tap', "const b=e.target.closest('.seat');if(b){", "const b=e.target.closest('.seat');if(b){" + reach, 1)
    swap('name tap', "const b=e.target.closest('button');if(b&&PD){$('vw').value", "const b=e.target.closest('button');if(b&&PD){" + reach + "$('vw').value", 1)
    swap('vote columns', "K=w?[...CO,...OLD].filter(x=>x[0]===w):[...CO,...OLD];", "K=[...CO,...OLD].filter(x=>w?x[0]===w:!PD.votes.length||PD.votes.some(v=>v.f.includes(x[0])||v.a.includes(x[0])||v.b.includes(x[0])));", 1)
    swap('vote year', "<th scope=\"row\"><p>${fmt(v.d,{month:'short',day:'numeric'})", "<th scope=\"row\"><p>${fmt(v.d,{month:'short',day:'numeric',year:'numeric'})", 1)
    swap('hyphen names', "${esc(n).replace('-','-<br>')}", "<span style=\"white-space:nowrap\">${esc(n)}</span>", 1)
    swap('left note', "${OLD.includes(k)?' (left)':''}", "", 1)
    swap('vote graphic title', "vi_?'How Council Split':'The Latest Split Vote'", "'How the Last Council Split'", 1)
    # latest decisions
    sub('decisions intro', r"\$\('ll'\)\.innerHTML=`.*?`;", lambda m: "$('ll').innerHTML=`From the ${day(PD.latest.date)} council meeting and the planning meeting before it. ${md(PD.latest.note)}`;")
    sub('decision details', r"pop\(\{t,rows:\[\['Result',a\],\['What it means',c\],\['On record'.*?\}\)\};", lambda m: "pop({t,rows:[['Result',a],['What it means',c]],links:d})};")
    swap('decision tick', '<b class="dn">${esc(a)}</b>', '<b class="dn${a==="Approved"?"":" w_"}">${esc(a)}</b>', 1)
    # budget: the County's own per-$100,000 figure, with no street lookup
    sub('street box', r'<label for="st">Your street</label>.*?</details><label for="tv">', '<div hidden><input id="st"><div id="dy"></div><div id="hn"><input id="hv"></div><p id="sm"></p><select id="ta" aria-hidden="true"></select></div><label for="tv">')
    sub('street lookup', r"street\(\);get\('streets\.json'\).*?\}\);\n", lambda m: "$('ta').value=0;tax();\n")
    swap('tax note', 'Estimate only. Water and sewer are extra.', 'Estimate for the County part of your tax bill. School taxes, water and sewer are extra.', 1)
    sub('tax method', r'It scales the City’s own \$250,000 example and assumes your assessment does not change\.', 'The County says the 3.56% increase adds $37.38 a year for each $100,000 of assessed value. We worked out the rest from those two numbers. It assumes your assessment does not change.')
    swap('small boxes', 'R=S.filter(x=>x[2]/T>=.04)', 'R=S.filter(x=>x[2]/T>=.05)', 1); swap('small boxes, rest', 'S.filter(x=>x[2]/T<.04)', 'S.filter(x=>x[2]/T<.05)', 1)
    swap('projects summary', 'Biggest projects over 10 years', 'Biggest projects in 2026', 1); swap('police summary', 'Police costs and this year’s request', 'Police costs, 2025 and 2026', 1); swap('police column', '<th scope="col">Net operating cost</th>', '<th scope="col">Policing budget</th>', 1); swap('garbage picture', "Object.assign(HI,{tnet:", "IC.bin=HI.bin;Object.assign(HI,{tnet:", 1); swap('projects column', 'Over 10 years', '2026', 1)
    # what could get built: a list, until there is County map data
    sub('development intro', r'From the City’s map of applications, without small requests such as sheds\.', 'From County planning notices and minutes since December 2026. This is not every application.')
    swap('development map', '<div id="pmap" role="region" aria-label="Map of development applications"></div>', '<div id="pmap" hidden></div>', 1)
    swap('development list', "dcut(true);pmap()}", "dcut(true)}", 1); swap('development redraw', "PLd?pmap():pload()", "PLd||pload()", 1); swap('development tap', "if(!b||!PM)return;", "if(!b)return;", 1); swap('development move', "PM.setView(DL()[i].c,14);if(PQ.matches)return;", "return;", 1)
    # council by ward
    swap('ward list', "['Mayor','Ward 1, Belleville','Ward 2, Thurlow'].map((w,i)=>", "['Mayor',...Object.entries(PD.wards).map(([n,w])=>'Ward '+n+', '+w)].map((w,i)=>", 1)
    swap('ward names', "'Ward '+c[2]+(c[2]===1?' (Belleville)':' (Thurlow)')", "'Ward '+c[2]+', '+PD.wards[c[2]]", 1)
    # get involved
    sub('speaking deadline', r"const due=m=>.*?'Ask by 4:30 pm on the Tuesday before the meeting\.';", lambda m: "const m=PD.meet.find(m=>m>=t);$('gd').textContent=m?`The next council meeting is ${long(m)}.`:'';")
    sub('how to speak', r'<p>Anyone can ask to speak, for up to 10 minutes\..*?</p>', '<p>Email the Clerk to ask how to speak or send comments. The Clerk will tell you the deadline.</p>')
    sub('speak link', r'<a href="https://forms\.belleville\.ca/Corporate-Services/Request-to-Appear[^>]*>Ask to speak</a>', '<a href="mailto:clerks@pecounty.on.ca">clerks@pecounty.on.ca</a>')
    sub('development comment', r'<p>Email <a href="mailto:planning@belleville\.ca">.*?</p>', '<p>Each public notice names the planner to write to. Send your view before the meeting, or email <a href="mailto:clerks@pecounty.on.ca">clerks@pecounty.on.ca</a> to speak.</p>')
    sub('report a problem', r'<p>Potholes, streetlights, garbage and more\..*?</p><p>.*?</p>', '<p>Potholes, garbage and more. Tell the County online or call <a href="tel:6134762148">613-476-2148</a>.</p><p><a href="https://www.thecounty.ca/government/customer-service/" target="_blank" rel="noopener">Report a problem</a></p>')
    sub('watch or attend', r'<p>Council meets at City Hall.*?</p><p>.*?</p>', '<p>Council meets at Shire Hall, 332 Picton Main Street, Picton. Meetings are open to the public and streamed online.</p><p><a href="https://www.youtube.com/user/CountyofPrinceEdward/" target="_blank" rel="noopener">Watch on YouTube</a></p>')
    sub('updates', r'<p>Sign up for City news.*?</p><p>.*?</p>', '<p>Get the County’s monthly newsletter and notices by email.</p><p><a href="https://www.thecounty.ca/newsletter-signup/" target="_blank" rel="noopener">Subscribe to County news</a></p>')
    # the arc: 14 seats at fixed places, the left seven listed bottom to top, the right seven the same mirrored. Phones first, then wider screens
    swap('arc places', 'let vi_=0;\nfunction seats(){', """let vi_=0;const ARp_=[[9.5,91],[9.5,76],[9.5,61],[10.5,46],[14,32],[20,20],[37.5,9]],ARw_=[[7,92],[7,77.5],[8.5,63],[12.5,49],[19.5,36],[29.5,24.5],[42.5,16]],arAt=(A,i)=>i<7?A[i]:[100-A[13-i][0],A[13-i][1]];
/* if larger text makes two names touch or run off the side, show the names in rows instead */
const arFit=()=>{const s=$('sts');s.classList.remove('sg_');if(!s.clientWidth||!s.children.length)return;const g=document.createRange(),R=[...s.querySelectorAll('.seat')].flatMap((b,i)=>[...b.children].map(c=>{g.selectNodeContents(c);const q=(c.tagName==='SPAN'?g:c).getBoundingClientRect(),k=c.tagName==='SPAN'?0:q.width/5;return[i,{left:q.left+k,right:q.right-k,top:q.top,bottom:q.bottom}]})),z=s.querySelector('.res').getBoundingClientRect();z.width&&R.push([-1,z]);const u=7;/* blank space above and below a name and a figure */if(R.some(([i,a])=>a.left<2||a.right>innerWidth-2||R.some(([j,b])=>j>i&&a.left<b.right&&b.left<a.right&&a.top<b.bottom-u&&b.top<a.bottom-u)))s.classList.add('sg_')};new ResizeObserver(()=>arFit()).observe($('hero'));document.fonts?.ready.then(()=>arFit());addEventListener('resize',()=>arFit());
function seats(){""", 1)
    swap('arc seats', "const t=Math.PI*(1-i/(O.length-1)),n=m[0],", "const p_=arAt(ARp_,i),w_=arAt(ARw_,i),n=m[0],", 1)
    sub('arc curve', r",L_=50\+42\*Math\.cos\(t\),T=85-69\*Math\.pow\(.*?:1\);return", lambda m: ";return")
    swap('arc style', 'style="left:${L_}%;top:${T}%"', 'style="--x:${p_[0]}%;--y:${p_[1]}%;--X:${w_[0]}%;--Y:${w_[1]}%"', 1)
    swap('arc check', "'Defeated'}</span></div>`;", "'Defeated'}</span></div>`;arFit();", 1)
    # compare with another city: one button each, from politics.json. Tap again to bring the boxes back
    swap('compare place', '<ul id="tm"></ul>', '<ul id="tm"></ul><ul id="tcl" hidden></ul><div class="tcp" id="tcp" role="group" aria-label="Compare with another city"></div>', 1)
    swap('compare heading spoken', '<h2 id="th">', '<h2 id="th" aria-live="polite">', 1)
    swap('compare first draw', 'tmap();involved(t)', 'tcmp();involved(t)', 1)
    swap('compare list', "$('tm').onclick=e=>{", """let tci_=-1;function tcmp(){const Q=PD.compare,c=Q.cities[tci_];$('tcp').innerHTML='<span>Compare with</span>'+Q.cities.map((x,i)=>`<button type="button" data-i="${i}" aria-pressed="${i===tci_}">${esc(x.name)}${i===tci_?'<b aria-hidden="true">×</b>':''}</button>`).join('');$('tm').hidden=!!c;$('tcl').hidden=!c;if(!c)return tmap();
 $('th').textContent=`Each $100 of local taxes, ${PD.budget.year}. Tap a line to see why they differ.`;
 const W=L=>{const R=L.map(Math.floor);[...L.keys()].sort((a,b)=>L[b]%1-L[a]%1).slice(0,100-R.reduce((s,x)=>s+x,0)).forEach(i=>R[i]++);return R},A=W(Q.v),B=W(c.v),mx=Math.max(...Q.v,...c.v),bar=(v,d)=>`<i style="width:calc((100% - 3.2em)*${(v/mx).toFixed(4)})"></i><em>$${d}</em>`;
 $('tcl').innerHTML=`<li class="tck"><i></i>${esc(Q.me)}<i class="o"></i>${esc(c.name)}</li>`+Q.rows.map((n,i)=>`<li><button type="button" data-r="${i}" aria-haspopup="dialog" aria-label="${esc(n)}: ${esc(Q.me)} $${A[i]}, ${esc(c.name)} $${B[i]}. See why."><b>${esc(n)}</b><span>${bar(Q.v[i],A[i])}</span><span class="o">${bar(c.v[i],B[i])}</span></button></li>`).join('')+`<li class="tcn">${esc(TCN)}</li>`}
const TCN='These are shares of each place’s own 2026 budget, not the size of your bill. Places group some services in different ways.';
$('tcp').onclick=e=>{const b=e.target.closest('button');if(!b)return;const i=+b.dataset.i;tci_=tci_===i?-1:i;tcmp();$('tcp').querySelector(`[data-i="${i}"]`).focus({preventScroll:true});if($('th').getBoundingClientRect().top<0)$('th').scrollIntoView()};
$('tcl').onclick=e=>{const b=e.target.closest('button');if(!b)return;const i=+b.dataset.r,Q=PD.compare,c=Q.cities[tci_],d=Math.round((Q.v[i]-c.v[i])*100)/100,y=Q.why[i].filter(x=>!x[0]||x[0]===c.name).map(x=>x[1]).join(' ');pop({tag:'Out of every $100',t:Q.rows[i],rows:[[Q.me,'$'+Q.v[i].toFixed(2)],[c.name,'$'+c.v[i].toFixed(2)],['Difference',d?`$${Math.abs(d).toFixed(2)} more in ${d>0?'the County':c.name}`:'None'],[/^Both /.test(y)?'Good to know':'Why',y]],links:[['See '+c.name+'’s budget',c.site]],note:TCN})};
$('tm').onclick=e=>{""", 1)
    swap('road work list', "after other revenue.</p></div>`;dlg.open||dlg.showModal()", "after other revenue.</p>${one&&g[0]==='Roads and transit'&&B.fix?`<h3 class=\"ph3\">What the County planned to fix in 2026</h3><p>${esc(B.fix.text)}</p><ul class=\"pl\" style=\"--c:${b.dataset.c}\">${B.fix.rows.map(([n,v])=>`<li><span>${esc(n)}</span><b>${v>=1e6?'$'+(v/1e6).toFixed(1)+' million':'$'+v.toLocaleString('en-CA')}</b><i style=\"width:${Math.max(1.5,v/B.fix.rows[0][1]*100)}%\"></i></li>`).join('')}</ul>`:''}</div>`;dlg.open||dlg.showModal()", 1)
    ARC_CSS = """<style>#hero #sts .seat{left:var(--X);top:var(--Y);width:84px;font-size:14px}#hero #sts .seat span{display:block;margin-inline:-14px}#hero .tbl{height:450px;max-width:640px}#hero .tbl::before{left:17%;right:17%;top:128px;bottom:24px}#tm[hidden],#tcl[hidden]{display:none}
@media(max-width:700px){#hero #sts .seat{left:var(--x);top:var(--y);width:66px;font-size:12px}#hero #sts .seat span{margin-inline:-8px}#hero .seat svg{width:34px;height:34px}#hero .tbl{height:430px}#hero .tbl::before{left:19%;right:19%;top:96px}}@media(max-width:349px){#hero #sts .seat{font-size:11px}}
#hero #sts.sg_{height:auto;max-width:none}#hero #sts.sg_ .seat{width:auto}#hero #sts.sg_ .seat span{margin-inline:0}
.tcp{display:flex;flex-wrap:wrap;gap:8px 10px;align-items:center;margin-top:12px;font-size:16px}.tcp button{min-height:44px;border:1px solid #ffffff90;border-radius:22px;background:none;color:#fff;font:inherit;font-weight:600;padding:0 18px;cursor:pointer}.tcp button:hover{border-color:#fff}.tcp button[aria-pressed=true]{background:#fff;color:#12242c;border-color:#fff}.tcp button b{margin-left:8px;font-size:19px;line-height:1}
#tcl{list-style:none;margin:0;padding:0}#tcl li+li{border-top:1px solid #ffffff2e}#tcl .tck{display:flex;flex-wrap:wrap;align-items:center;font-size:15px;padding-bottom:8px}.tck i{width:14px;height:14px;border-radius:4px;background:#f3cf96;margin-right:7px}.tck i.o{background:#a9d3e2;margin-left:18px}#tcl .tcn{font-size:15px;line-height:1.4;padding-top:10px}
#tcl button{display:grid;grid-template-columns:minmax(0,1fr);gap:4px;width:100%;min-height:44px;border:0;background:none;color:#fff;font:inherit;text-align:left;padding:8px 0;cursor:pointer}#tcl button:hover b{text-decoration:underline}#tcl b{font-weight:600;font-size:16px;line-height:1.2}#tcl button span{font-size:15px;display:flex;align-items:center;gap:8px;min-height:16px}#tcl button i{height:12px;border-radius:3px;background:#f3cf96;min-width:3px;flex:none}#tcl .o i{background:#a9d3e2}#tcl em{font-style:normal;font-weight:600;line-height:1.1}
@media(max-width:420px){.tcp{gap:8px 7px}.tcp button{padding:0 14px}}.dh:has(+.db .pl){position:sticky;top:0;z-index:1}
@media(min-width:1100px){#tcl button{grid-template-columns:190px minmax(0,1fr);gap:2px 14px;padding:6px 0}#tcl button b{grid-row:1/3;align-self:center}}</style>"""
    sub('council styles', r'</head>|<header class="w">', lambda m: ARC_CSS + '<style>@media(min-width:901px){.tg_.n7{grid-template-columns:repeat(4,minmax(0,1fr))}.tg_.n7>:first-child{grid-column:span 2}.tg_.n9{grid-template-columns:repeat(3,minmax(0,1fr))}}@media(max-width:900px){.tg_.n7>:first-child,.tg_.n9>:first-child{grid-column:1/-1;min-height:112px}}.bar select{min-height:44px;border:1px solid var(--line);border-radius:22px;background:var(--bg);color:var(--ink);padding:0 12px;font:inherit;font-size:16px;cursor:pointer}.bar select:hover{border-color:var(--ink)}.bar select.on{background:var(--ink);color:var(--bg);border-color:var(--ink)}#hero .tl_{position:absolute;inset:2px;border-radius:8px;padding:12px 14px;color:#12242c;font-size:16px;line-height:1.25}#hero .tl_ b{display:block;font-size:clamp(26px,3.4vw,40px);line-height:1.1}.nov #hero .lg,.nov #mp,.nov #mn,.nov #sts .res,.nov #vf,.nov #vfd,.nov #vn,.nov .vm,.nov #vt,.nov #vm{display:none!important}.dv{grid-template-columns:minmax(0,1fr)!important}#hero #sts.sg_{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(130px,46%),1fr));gap:18px 6px;height:auto;padding:14px 0 6px;margin:0;max-width:none}#sts.sg_::before{display:none}#sts.sg_ .seat{position:static;transform:none;width:auto;min-height:64px}#sts.sg_ .seat span{margin-inline:0;overflow-wrap:anywhere}.nov #sts .seat .bd{stroke-dasharray:none;fill:#a9d3e2;stroke:none}#sts.sg_ .seat[aria-label^=Mayor]{order:-1}.nov #sts .seat[aria-label^=Mayor] .bd{fill:#fff}.nov #hero .mo{display:block;text-align:center}#hero #sts.sg_ .res{position:static;transform:none;grid-column:1/-1;order:20;margin:0}#pol .cc{grid-template-columns:repeat(auto-fill,minmax(250px,1fr))!important}#pol .cc>div{display:block;grid-column:auto!important}#pol .cc>div button{width:100%}#pol .bcard{grid-column:1/-1}.cutb[hidden]{display:none!important}#la .dn.w_::before,#la .dn.w_::after{content:none!important}</style>' + m[0])

def build(h):
    missed = []
    def swap(name, old, new, count=None, must=True):
        """Replace exact text. count=None means every copy."""
        nonlocal h
        n = h.count(old)
        if not n or count and n != count:
            if must: missed.append(f'{name} (found {n}, expected {count or "1 or more"})')
            return
        h = h.replace(old, new)
    def sub(name, pattern, new, must=True, flags=re.S):
        nonlocal h
        h2, n = re.subn(pattern, lambda m: new(m) if callable(new) else new, h, count=1, flags=flags)
        if not n and must: missed.append(name)
        h = h2

    # --- names and descriptions
    sub('page list', r'<script type="application/json" id="pages">.*?</script>', '<script type="application/json" id="pages">' + json.dumps(PAGES, ensure_ascii=False) + '</script>')
    sub('title', r'<title>.*?</title>', '<title>' + PAGES[START][2] + '</title>\n<meta name="claude:search" content="' + SEARCH + '">')
    sub('description', r'<meta name="description" content="[^"]*">', '<meta name="description" content="' + PAGES[START][3] + '">')
    sub('canonical link', r'<link rel="canonical"[^>]*>', '', must=False)
    h = re.sub(r'<meta property="og:(image|image:width|image:height|image:alt|url)" content="[^"]*">\n?', '', h)
    sub('share name', r'<meta property="og:site_name" content="[^"]*">', '<meta property="og:site_name" content="Your County">')
    sub('share title', r'<meta property="og:title" content="[^"]*">', '<meta property="og:title" content="Your County: what’s happening in Prince Edward County, all in one place">')
    sub('share description', r'<meta property="og:description" content="[^"]*">', '<meta property="og:description" content="Events from every local calendar in Prince Edward County, in one list. Free and independent.">')
    sub('https redirect', r'<script>/\* always use the private \(https\) address \*/.*?</script>\n?', '', must=False)
    sub('search-engine facts', r'<script type="application/ld\+json">.*?</script>', '', must=False)
    swap('visit counter', '<script src="/visits.js" defer></script>', '', must=False)   # make_pages.py puts it back once the counter's address is known

    # --- logo
    sub('logo', r'(<a class="brand" href="/" aria-label=")Your Belleville(, home page">)<svg.*?</svg>', lambda m: m[1] + 'Your County' + m[2] + LOGO)

    # --- which sections show
    def nav(m):
        out = m[0]
        for i, sec in NAV.items():
            a = re.search(r'<a href="[^"]*" id="' + i + r'"[^>]*>[^<]*</a>', out)
            if not a: missed.append('menu link ' + i); continue
            new = re.sub(r' aria-current="true"', '', a[0])
            if i in NAV_NAMES: new = re.sub(r'>[^<]*</a>', '>' + NAV_NAMES[i] + '</a>', new)
            if sec not in SECTIONS: new = new.replace(' id="', ' style="display:none" id="', 1)
            out = out.replace(a[0], new)
        return out
    sub('menu', r'<nav aria-label="Sections">.*?</nav>', nav)
    known = "|".join(sorted(SECTIONS))
    # any section that is not switched on opens the start section instead
    sub('first view', r"(isP=h\.startsWith\('#politics'\);view_=)(.*?);swap\(\)\}", lambda m: f"{m[1]}({m[2]});if(!/^({known})$/.test(view_)){{view_='{START}';isP=false}}swap()}}")
    sub('view on link', r"(const pl=h\.startsWith\('politics'\),vw_=)(.*?);", lambda m: "const pl0_=h.startsWith('politics'),vw0_=" + re.sub(r'\bpl\b', 'pl0_', m[2]) + f",vw_=/^({known})$/.test(vw0_)?vw0_:'{START}',pl=vw_==='politics';")

    # --- events: the County has no single home town, so the village is always named
    swap('all-day events', "span=w=>w[2]?t12(w[1])+' – '+t12(w[2]):'from '+t12(w[1]);", "span=w=>!w[1]?'All day':w[2]?t12(w[1])+' – '+t12(w[2]):'from '+t12(w[1]);", 1)
    swap('all-day end time', "(w[1]>'20'?'24':add_(w[1]))", "(!w[1]||w[1]>'20'?'24':add_(w[1]))")
    swap('town filter', "area&&v[2]!=='Belleville'||", "area&&v[2]!==area||", 1); swap('town summary', "area&&'In Belleville'", "area&&'In '+area", 1)
    swap('town choice', "$('area').onclick=()=>{area=area?'':'b';draw()};", "$('area').onchange=()=>{area=$('area').value;draw()};", 1)
    swap('town state', "for(const[i,v]of[['free',free],['area',!!area]])$(i).setAttribute('aria-pressed',v);", "$('free').setAttribute('aria-pressed',free);towns();$('area').value=area;$('area').classList.toggle('on',!!area);", 1)
    swap('town list', "const save=()=>{try{localStorage.setItem('ab-f'", "const towns=()=>{if($('area').length>1||!E.length)return;const C={},t=now()[0];for(const e of E)if(e.when.some(w=>w[0]>=t)){const v=V[e.v][2];if(v&&v!=='Prince Edward County')C[v]=(C[v]||0)+1}for(const v of Object.keys(C).sort((a,b)=>C[b]-C[a]))$('area').add(new Option(v,v));if(area&&!C[area])area=''};\nconst save=()=>{try{localStorage.setItem('ab-f'", 1)
    swap('town remembered', "area=JSON.parse(localStorage.getItem('ab-f')||'{}').area==='b'?'b':''", "area=JSON.parse(localStorage.getItem('ab-f')||'{}').area||''", 1)
    swap('place names', "const where=v=>esc(v[0])+(v[2]==='Belleville'?'':', '+esc(v[2]));", "const where=v=>esc(v[0])+(v[2]&&v[2]!=='Prince Edward County'&&!v[0].includes(v[2])?', '+esc(v[2]):'');", 1)
    swap('distance note', "v[3]!=null&&v[2]!=='Belleville'?", "false?", 1)
    swap('home-town test', "V[e.v][2]==='Belleville'", "true", must=False)
    swap('town button', '<button id="area" aria-pressed="false">Only in Belleville</button>', '<select id="area" aria-label="Village"><option value="">Anywhere</option></select>', 1)
    swap('event link', "u=e.link||'https://bayofquinte.ca/event/'+e.url+(e.dated?'/'+f[0]:'')+'/'", "u=e.link||''", 1)
    swap('events heading, phone', 'on in Belleville', 'on in the County')
    swap('events heading', "+pl+' Belleville'", "+'in '+(area||'the County')", 1)

    council(swap, sub); safety(swap, sub); buses(swap, sub); support(swap, sub); mystreet(swap, sub); contact(swap, sub); polish(swap, sub); ideas(swap, sub); county_more.more(swap, sub); nearby(swap, sub)

    # --- the private preview serves this page from a folder, not from the top of a website: load data beside the page, and leave the address alone
    swap('preview base', "<script>\n{const PG=JSON.parse(document.getElementById('pages').textContent),", "<script>\n{const PG=JSON.parse(document.getElementById('pages').textContent),PV_=!Object.values(PG).some(x=>x[0]===location.pathname.replace(/index\\.html$/,'').replace(/\\/?$/,'/')),BASE_=PV_?new URL('.',document.baseURI).href:'/',", 1)
    swap('data address', "fetch('/'+u,", "fetch(BASE_+u,", 1); swap('settings address', "fetch('/config.json')", "fetch(BASE_+'config.json')", 1)
    swap('page address', "if(u!==location.pathname+location.search+h)history.replaceState(history.state,'',u);", "if(!PV_&&u!==location.pathname+location.search+h)history.replaceState(history.state,'',u);", 1)
    # --- footer
    swap('who runs it', '<b>Run by a Belleville resident, not the City.</b>', '<b>An independent community project, not run by the County.</b>', 1)
    sub('events sources', r'<div id="fe">.*?</details></div>', FOOT_EVENTS)
    sub('not affiliated', r'Independent project, not affiliated with the City of Belleville or any of these sources\.[^<]*', 'Independent project, not affiliated with the County of Prince Edward or any of these sources.')
    sub('visit counting note', r'<p>(We count visits and taps to make the site better\..*?</p>)', lambda m: '<p id="vcn" hidden>' + m[1])   # make_pages.py shows it when the counter is on
    return h, missed

def visible_belleville(h):
    """Places the word Belleville would still be seen in a switched-on section's fixed text (a rough check; the browser test is the real one)."""
    body = re.sub(r'<script.*?</script>|<style.*?</style>', ' ', h, flags=re.S)
    return len(re.findall('Belleville', re.sub(r'<[^>]+>', ' ', body)))

def main(src=None, out='public/index.html'):
    if src: h = Path(src).read_text()
    else:
        r = subprocess.run(['curl', '-sS', '-L', '--fail', '-m', '45', '-A', 'YourCounty/1.0 (sister site; yourcommunitydashboard@gmail.com)', LIVE], capture_output=True)
        if r.returncode: sys.exit('STOPPED: yourbelleville.ca did not answer')
        h = r.stdout.decode('utf-8')
    new, missed = build(h)
    if missed:
        print('NOT WRITTEN. Belleville’s page changed where these County steps apply:'); [print('  -', m) for m in missed]; sys.exit(2)
    old = Path(out).read_text() if Path(out).exists() else ''
    Path(out).write_text(new); print(f'Built from {"file" if src else "the live site"}: {len(new):,} characters, {"no change" if new == old else "CHANGED since last build"}. Sections on: {", ".join(sorted(SECTIONS))}.')
if __name__ == '__main__': main(*sys.argv[1:3])
