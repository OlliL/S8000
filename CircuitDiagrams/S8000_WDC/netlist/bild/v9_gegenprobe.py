import json,csv,itertools,sys,numpy as np
from collections import defaultdict,Counter
import os; S=os.environ['WDC_TMP'].rstrip('/')+'/'; W='/home/olivleh1/git/S8000/CircuitDiagrams/S8000_WDC/'
M={r['Pin']:r for r in csv.DictReader(open(W+'netlist/pins.csv'))}; ram={f'U{i}' for a in(70,80,89,99,109,119,129) for i in range(a,a+4)}
B=json.load(open(S+'joined.json')); T=json.load(open(S+'tjoined.json')); alt={}
for i,r in enumerate(list(csv.reader(open(W+'netlist/altplan.csv')))[1:]):
    for p in r[1].split(): alt[p]=i
isram=lambda p:p.split('-')[0] in ram
def merge(lists):
    par={}
    def f(x):
        par.setdefault(x,x)
        while par[x]!=x: x=par[x]
        return x
    for l in lists:
        for x in l[1:]: par[f(x)]=f(l[0])
    g=defaultdict(list)
    for x in list(par): g[f(x)].append(x)
    return list(g.values())
def test(nets,show=0):
    ok=0;bad=[];ao=0;ab=[];new=0
    for p in nets:
        q=sorted(x for x in p if x[0]=='U')
        for a,b in itertools.combinations(q,2):
            A,Z=M[a],M[b]
            if A['Netz'] and A['Netz']==Z['Netz']: ok+=1
            elif A['Netz'] and Z['Netz']: bad.append((a,b))
            elif (A['Netz'] or Z['Netz'] or 'frei' in A['Status']+Z['Status']): 
                if not(isram(a) or isram(b)): bad.append((a,b))
                else: new+=1
            else: new+=1
            if a in alt and b in alt and not (A['Netz'] or Z['Netz']):
                if alt[a]==alt[b]: ao+=1
                else: ab.append((a,b))
    return ok,bad,ao,ab,new
if __name__=='__main__':
    back=[p for p,_ in B['nets']]
    for nme,t in(('nur hinten',[]),('+ vorn sichtbar',T['sure']),('+ RAM-Regel',T['ramn']),('+ unter IC',T['alle']),('alles',T['ramn']+T['alle'])):
        N=merge(back+[p for p,_ in t if len(p)>1]); ok,bad,ao,ab,new=test(N); print(f'{nme}: Messung richtig {ok} falsch {len(bad)} | Altplan gleich {ao} anders {len(ab)} | neu {new} | Netze {len(N)} Pins {sum(x[0]=="U" for n in N for x in n)}')
    base=set(map(tuple,test(merge(back+[p for p,_ in T['sure'] if len(p)>1]))[1])); print('falsch sichtbar',sorted(base)[:40]); print('falsch RAM',test(merge(back+[p for p,_ in T['ramn'] if len(p)>1]))[1][:30]); print('falsch alles',[x for x in test(merge(back+[p for p,_ in T['ramn']+T['alle'] if len(p)>1]))[1]][:60])
    # jede einzelne vordere Verbindung gegen hinten+Messung pruefen
    back_id={}
    for i,n in enumerate(merge(back)):
        for x in n: back_id[x]=i
    nb=merge(back); g=defaultdict(lambda:[0,0,[]])
    kind={}
    for a,b,art,u,*_ in T['gaps']: kind.setdefault(a,set()).add(art); kind.setdefault(b,set()).add(art)
    for p,t in T['alle']:
        if len(p)<2: continue
        k='unter IC x'+str(sum(1 for a,b,art,*_ in T['gaps'] if art=='unter IC' and a in t)) if any('unter IC' in kind.get(x,()) for x in t) else 'sichtbar'
        for a,b in itertools.combinations(p,2):
            sa,sb=[{M[x]['Netz'] for x in (nb[back_id[q]] if q in back_id else [q]) if x[0]=='U' and M[x]['Netz']} for q in(a,b)]
            if sa and sb:
                if sa&sb: g[k][0]+=1
                else: g[k][1]+=1; g[k][2].append((a,b))
    for k in sorted(g): print(k,'richtig',g[k][0],'falsch',g[k][1],g[k][2][:14])
    print('Verbindungen vorn je Klasse',Counter(('unter' if any('unter IC' in kind.get(x,()) for x in t) else 'sichtbar',len(p)) for p,t in T['alle']))
