"""The County-only parts: ice times, beaches, farm stands, rentals, big projects, the guide for new residents and the weekly email.
The page parts are in web/more*.html, web/more.css and web/more.js. make_county.py calls this last."""
from pathlib import Path
W = Path(__file__).resolve().parent.parent / 'web'; R = lambda f: (W / f).read_text().strip()
GUIDES = {'beaches': ('/beaches/', '#beaches', 'Beaches in Prince Edward County: Parking, Permits and Water Tests | Your County', 'Which County beaches need a permit, where parking is free, and how to see if the water is safe: Wellington, Sandbanks, North Beach and Northport.', 'Beaches in the County'),
          'farms': ('/farm-stands/', '#farms', 'Farm Stands and Farmers’ Markets in Prince Edward County | Your County', 'A map of farm stands and farmers’ markets in Prince Edward County, with what they sell and when the markets run.', 'Farm stands and markets'),
          'new': ('/new/', '#new', 'New to Prince Edward County: Garbage, Wells, Doctors and Who to Call | Your County', 'Just moved to Prince Edward County? Garbage tags, well water tests, septic tanks, finding a doctor, winter parking and who to call.', 'New to the County')}
def more(swap, sub):
    swap('guide pages', '<div class="w" id="ctv" hidden>', R('more.html') + '\n<div class="w" id="ctv" hidden>', 1)
    swap('guide pages show', "$('ctv').hidden=view_!=='contact';", "$('ctv').hidden=view_!=='contact';for(const[i,v]of[['bev','beaches'],['fav','farms'],['nev','new']])$(i).hidden=view_!==v;", 1)
    swap('guide pages open', "else if(view_==='contact')contact();", "else if(view_==='contact')contact();else if(view_==='beaches')beaches();else if(view_==='farms')farms();else if(view_==='new')newc();", 1)
    swap('guide pages header', "view_==='buses'||view_==='contact'", "view_==='buses'||/^(contact|beaches|farms|new)$/.test(view_)", 1)
    swap('home parts', '<section id="ask">', R('more_home.html') + '\n<section id="ask">', 1); swap('home order', "all=['swe','nr','yc','ask','shv']", "all=['swe','ice','cgd','nr','sta','yc','ask','shv','wkl']", 1)
    swap('home parts fill', "if(E)hev();if(HA)dash()}", "if(E)hev();if(HA)dash();moreh()}", 1)
    swap('styles', '</head>', '<style>' + R('more.css') + '</style></head>', 1); swap('code', 'function aeck(n=0){', R('more.js') + '\nfunction aeck(n=0){', 1)
    # the tile, only while a notice is in effect
    swap('creeks tile', "$('tdd').hidden=!!HA;$('tdg').classList.toggle('n4'", "{const q=qtile();if(q){G.splice(1,0,tile('#bfe0dc','gwave','Wells and Creeks',q[0],q[1],''));up.push('creeks '+clk(TD.qc.at))}}$('tdg').classList.toggle('n8',G.length===8);$('tdg').classList.toggle('n10',G.length===10);$('tdd').hidden=!!HA;$('tdg').classList.toggle('n4'", 1)
    swap('guides in the footer', 'Contact us or report a bug</a></p>', 'Contact us or report a bug</a></p><p class="fg_"><a href="/beaches/">Beaches</a><a href="/farm-stands/">Farm stands</a><a href="/new/">New to the County</a></p>', 1)
    # big projects, after the budget
    swap('projects part', '<section id="politics-development"', '<section id="politics-projects" class="pg"><h2>What Council Promised</h2><p class="ld">The County’s big projects: what they were meant to cost, what they cost now, and when they are due. <span id="pjc"></span></p><div id="pjl"></div></section>\n<section id="politics-development"', 1)
    swap('projects link', '<a href="#politics-development">What Could Get Built</a>', '<a href="#politics-projects">What Council Promised</a><a href="#politics-development">What Could Get Built</a>', 1); swap('projects fill', 'tcmp();involved(t);', 'tcmp();involved(t);projs();', 1)
    # the weekly email shows only when the server says it is ready, or in the private draft
    swap('weekly email ready', "$('aeb').hidden=!o.open;", "$('aeb').hidden=!o.open;$('wkl').hidden=!o.letter;", 1); swap('weekly email draft', "else if(PV_)$('aeb').hidden=false;", "else if(PV_)$('aeb').hidden=$('wkl').hidden=false;", 1)
