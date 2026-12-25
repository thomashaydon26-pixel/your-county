"""Copies the County's public list of licensed short-term rentals to public/rentals.json: licence number, address and place. The County's list has no names, and neither does this.
If the County's service does not answer, nothing changes and the last good copy stays.   python scripts/update_rentals.py"""
import datetime as D, json, re, sys, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo
U = 'https://utility.arcgis.com/usrsvcs/servers/a146aeb2c1bb4e4eaf6eea516aede72d/rest/services/ActiveSTAs/FeatureServer/0/query?'      # the layer behind the County's own public map
def rows(J):
    """[licence, address, latitude, longitude], for places inside the County only."""
    o = {}
    for f in J['features']:
        a, g = f['attributes'], f.get('geometry') or {}; l, s = str(a.get('LicenceID') or '').strip(), re.sub(r'\s+', ' ', str(a.get('StreetAdd') or '')).strip(' ,')
        if not l or not re.match(r'\d', s) or not (43.8 < g.get('y', 0) < 44.25 and -77.8 < g.get('x', 0) < -76.8): continue
        if re.search(r'expired|refused|revoked|suspend|closed|inactive', str(a.get('Status') or ''), re.I): continue
        o[l] = [l[:20], s[:80], round(g['y'], 5), round(g['x'], 5)]
    return sorted(o.values(), key=lambda x: (x[1], x[0]))
def main(out='public/rentals.json'):
    L, n = [], 0
    while n < 6000:
        q = urllib.parse.urlencode(dict(where='1=1', outFields='LicenceID,Status,StreetAdd', outSR=4326, returnGeometry='true', orderByFields='OBJECTID', resultOffset=n, resultRecordCount=1000, f='json'))
        J = json.loads(urllib.request.urlopen(urllib.request.Request(U + q, headers={'User-Agent': 'YourCounty/1.0 (community site; yourcommunitydashboard@gmail.com)'}), timeout=60).read())
        if 'error' in J: sys.exit('NOTE: The County’s rental map is not answering: ' + str(J['error'].get('message'))[:80])
        L += J['features']; n += len(J['features'])
        if not J['features'] or not J.get('exceededTransferLimit'): break
    R = rows({'features': L}); assert len(R) >= 100, f'only {len(R)} rentals'
    Path(out).write_text(json.dumps(dict(at=D.datetime.now(ZoneInfo('America/Toronto')).date().isoformat(), list=R), ensure_ascii=False, separators=(',', ':'))); print(len(R), 'licensed rentals')
if __name__ == '__main__': main(*sys.argv[1:2])
