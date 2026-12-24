"""Reads every recorded vote out of the text of council papers.  python scripts/read_votes.py FOLDER OUT.json
A vote is kept only if the names counted in each column equal the totals printed in the minutes."""
import glob,json,re,sys
from datetime import datetime
ROW=re.compile(r"^\s*([A-Z][A-Z'’\- ]+),\s+(?:Mayor\s+)?([A-Z][a-z]+)\b(.*)$")
HEAD=re.compile(r'Minutes of the ((?:January|February|March|April|May|June|July|August|September|October|November|December) \d+)[^\n]*?(20\d\d),?\s*([A-Za-z &]*?)\s*(?:Meeting|$)')
HEAD2=re.compile(r'Minutes\s+((?:January|February|March|April|May|June|July|August|September|October|November|December) \d+)(?:-\d+)?, (20\d\d)')
FURN=re.compile(r'^\s*(Page \d+ of \d+|AGENDA ITEM #.*|Minutes of the .*|Adopted as .*|\f.*Page.*)\s*$')
def read(path):
    L=open(path,errors='replace').read().replace('\f','\n').split('\n'); out=[]
    for q in range(len(L)-1):                                   # a long name printed over two lines: put it back on one
        if re.match(r'^\s*ENGELSDORFER,\s*$',L[q]) and re.match(r'^\s*Corey\b',L[q+1]): L[q]=''; L[q+1]='ENGELSDORFER, Corey'+L[q+1][len('ENGELSDORFER, Corey'):]
        if re.match(r'^\s*FERGUSON, Mayor\s*$',L[q]) and re.match(r'^\s*Steve\b',L[q+1]): L[q]=''; L[q+1]='FERGUSON, Mayor Steve'+L[q+1][len('FERGUSON, Mayor Steve'):]
    date=kind=''; i=0
    while i<len(L):
        h=HEAD.search(L[i]); h2=None if h else HEAD2.search(L[i])
        if h2: date=datetime.strptime(f'{h2[1]} {h2[2]}','%B %d %Y').date().isoformat(); kind=re.sub(r'^\W*\d*\s*','',L[i][:h2.start()]).strip()
        if h:
            try: date=datetime.strptime(f'{h[1]} {h[2]}','%B %d %Y').date().isoformat(); kind=h[3].strip()
            except ValueError: pass                             # a misprinted date in the minutes
        m=re.search(r'In Favour\s+Opposed',L[i])
        if m:
            a=L[i].index('In Favour')+4; b=L[i].index('Opposed')+3; f,o,n=[],[],[]; tot=None; j=i+1; res=''; page=None
            while j<min(len(L),i+60):
                t=re.match(r'^\s*Total\s+(\d+)\s+(\d+)',L[j]); r=ROW.match(L[j]); 
                if t: tot=(int(t[1]),int(t[2])); break
                if r and not FURN.match(L[j]):
                    x=[k.start() for k in re.finditer(r'(?<![A-Za-z])[xX](?![A-Za-z])',L[j])]; nm=r[1].strip().title()
                    if not x: n.append(nm)
                    else: (f if abs(x[-1]-a)<abs(x[-1]-b) else o).append(nm)
                j+=1
            for k in range(j,min(len(L),j+9)):
                q=re.search(r'\b(CARRIED AS AMENDED|CARRIED|LOST|DEFEATED|TIED?)\b',L[k])
                if q: res=q[1]; break
            for k in range(i,min(len(L),i+80)):
                q=re.search(r'Page (\d+) of (\d{3})',L[k])
                if q: page=int(q[1]); break
            c=[l for l in L[max(0,i-90):i] if l.strip() and not FURN.match(l)]
            at=max([k for k,l in enumerate(c) if re.match(r'\s*(Amending |Main )?Motion (CW-|PD-)?[\w-]*\d+',l)] or [max(0,len(c)-25)])
            mo=re.search(r'Motion ((?:[A-Z]+-)?[\d-]+)',c[at]) if c else None
            asked=re.findall(r'[Vv]ote on (?:the )?(?:Amending |Main )?Motion ((?:[A-Z]+-)?[\d-]+)',' '.join(c[-8:]))
            out.append(dict(d=date,kind=kind,motion=mo[1] if mo else '',f=f,a=o,b=n,tot=tot,res=res,page=page,file=path.split('/')[-1],ok=tot==(len(f),len(o)) and len(f)+len(o)+len(n)==14,asked=asked[-1] if asked else '',text=re.sub(r'\s+',' ',' '.join(c[at:])),before=re.sub(r'\s+',' ',' '.join(c[max(0,at-14):at]))))
            i=j
        i+=1
    return out
if __name__=='__main__':
    V={}
    for p in sorted(glob.glob(sys.argv[1]+'/20*.txt')):
        for v in read(p): V.setdefault((v['d'],v['motion'],len(v['f'])),v)
    V=sorted(V.values(),key=lambda v:(v['d'],v['motion']),reverse=True); json.dump(V,open(sys.argv[2],'w'),ensure_ascii=False,indent=1)
    print(len(V),'votes,',sum(v['ok'] for v in V),'check out'); [print('CHECK',v['d'],v['motion'],v['tot'],len(v['f']),len(v['a']),len(v['b']),v['file']) for v in V if not v['ok']]
