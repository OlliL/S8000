import csv,re,json
from collections import defaultdict,Counter
key=lambda p:[int(q) if q.isdigit() else q for q in re.split(r'(\d+)',p) if q]
P={r['Pin']:r for r in csv.DictReader(open('pins.csv'))}
ram={f'U{i}' for a in(70,80,89,99,109,119,129) for i in range(a,a+4)}
rows={r[0].strip():{c.strip() for c in r[2:] if c.strip()} for r in list(csv.reader(open('../connections.csv')))[1:] if r and r[0].strip()}
komplett={p for p in rows if not p.startswith('RN')}|{r[0].strip() for r in list(csv.reader(open('abgefahren.csv')))[1:] if r}
nets={r['Netz']:r['Pins'].split() for r in csv.DictReader(open('netze.csv'))}
voll={r['Netz'] for r in csv.DictReader(open('netze.csv')) if r['Versorgung'] or any(x in komplett for x in r['Pins'].split())}
fest=lambda p:p in komplett or (P[p]['Netz'] in voll) if p in P else True
neg={frozenset((r[0].upper(),r[1].upper())) for r in list(csv.reader(open('messungen.csv')))[1:] if r and r[2].lower() in('nein','getrennt')}
par={}
def f(x):
    par.setdefault(x,x)
    while par[x]!=x: x=par[x]
    return x
isu=lambda p:re.fullmatch(r'U\d+-\d+',p)
off=[p for p,r in P.items() if not fest(p) and r['Art'] not in('pwr','nc')]
for p in off: f(p)
for n,p in nets.items():
    if n not in voll:
        q=[x for x in p if x in par]; [par.__setitem__(f(x),f(q[0])) for x in q[1:]]
gem={x:f(x) for x in list(par)}
hin=defaultdict(set)
for fn,s in(('altplan.csv','A'),('bild.csv','B')):
    for r in list(csv.reader(open(fn)))[1:]:
        if r[0] in('5V+','5V-','12V+','12V-','GND'): 
            for x in r[1].split(): hin[x].add('PWR:'+r[0])
            continue
        q=[x for x in r[1].split() if x in par]
        for a in q[1:]:
            par[f(a)]=f(q[0])
        for a in q:
            for b in q:
                if a!=b: hin[frozenset((a,b))].add(s)
cl=defaultdict(list)
for p in off: cl[f(p)].append(p)
if __name__=='__main__':
    nr=[p for p in off if p.split('-')[0] not in ram]; print('ungeklaerte Signalpins',len(off),'ohne RAM',len(nr),Counter(P[p]['Art'] for p in nr))
    C=[c for c in cl.values() if any(p in nr for p in c)]; print('Gruppen',len(C),'Einzelpins',sum(len(c)==1 for c in C))
    d=lambda c:sum(P[p]['Art']=='out' for p in c); act=lambda c:any(P[p]['Art'] in('out','tri','oc','io') for p in c)
    print('Gruppen mit out',Counter(d(c) for c in C),'ohne aktiven Pin',sum(not act(c) for c in C)); print('mehrfach out:',[(c,[p for p in c if P[p]['Art']=='out']) for c in C if d(c)>1])
    print('PWR-Hinweise offener Pins',[ (p,[h for h in hin[p]]) for p in nr if any(str(h).startswith('PWR') for h in hin[p])][:60])
    print('Einzel nach Art',Counter(P[c[0]]['Art'] for c in C if len(c)==1))
    for n in('U142','U59','U44','U62','U63','U52','U141'): print(n,P[n+'-1']['Typ'],[f"{p.split('-')[1]}:{P[p]['Name']}/{P[p]['Art']}{'' if len(cl[f(p)])==1 else '*'}" for p in nr if p.startswith(n+'-')])
