import csv,re,json
from collections import defaultdict,Counter
key=lambda p:[int(q) if q.isdigit() else q for q in re.split(r'(\d+)',p) if q]
P={r['Pin']:r for r in csv.DictReader(open('pins.csv'))}
ram={f'U{i}' for a in(70,80,89,99,109,119,129) for i in range(a,a+4)}
rows={r[0].strip():{c.strip() for c in r[2:] if c.strip()} for r in list(csv.reader(open('../connections.csv')))[1:] if r and r[0].strip()}
complete_pins={p for p in rows if not p.startswith('RN')}|{r[0].strip() for r in list(csv.reader(open('swept.csv')))[1:] if r}
nets={r['Net']:r['Pins'].split() for r in csv.DictReader(open('nets.csv'))}
complete={r['Net'] for r in csv.DictReader(open('nets.csv')) if r['Supply'] or any(x in complete_pins for x in r['Pins'].split())}
settled=lambda p:p in complete_pins or (P[p]['Net'] in complete) if p in P else True
neg={frozenset((r[0].upper(),r[1].upper())) for r in list(csv.reader(open('measurements.csv')))[1:] if r and r[2].lower() in('no','separate')}
par={}
def f(x):
    par.setdefault(x,x)
    while par[x]!=x: x=par[x]
    return x
isu=lambda p:re.fullmatch(r'U\d+-\d+',p)
off=[p for p,r in P.items() if not settled(p) and r['Kind'] not in('pwr','nc')]
for p in off: f(p)
for n,p in nets.items():
    if n not in complete:
        q=[x for x in p if x in par]; [par.__setitem__(f(x),f(q[0])) for x in q[1:]]
measured_as={x:f(x) for x in list(par)}
hints=defaultdict(set)
for fn,s in(('old_schematic.csv','A'),('image.csv','B')):
    for r in list(csv.reader(open(fn)))[1:]:
        if r[0] in('5V+','5V-','12V+','12V-','GND'): 
            for x in r[1].split(): hints[x].add('PWR:'+r[0])
            continue
        q=[x for x in r[1].split() if x in par]
        for a in q[1:]:
            par[f(a)]=f(q[0])
        for a in q:
            for b in q:
                if a!=b: hints[frozenset((a,b))].add(s)
cl=defaultdict(list)
for p in off: cl[f(p)].append(p)
if __name__=='__main__':
    nr=[p for p in off if p.split('-')[0] not in ram]; print('unresolved signal pins',len(off),'without RAM',len(nr),Counter(P[p]['Kind'] for p in nr))
    C=[c for c in cl.values() if any(p in nr for p in c)]; print('groups',len(C),'single pins',sum(len(c)==1 for c in C))
    d=lambda c:sum(P[p]['Kind']=='out' for p in c); act=lambda c:any(P[p]['Kind'] in('out','tri','oc','io') for p in c)
    print('groups with out',Counter(d(c) for c in C),'without active pin',sum(not act(c) for c in C)); print('several out:',[(c,[p for p in c if P[p]['Kind']=='out']) for c in C if d(c)>1])
    print('PWR hints of open pins',[ (p,[h for h in hints[p]]) for p in nr if any(str(h).startswith('PWR') for h in hints[p])][:60])
    print('single pins by kind',Counter(P[c[0]]['Kind'] for c in C if len(c)==1))
    for n in('U142','U59','U44','U62','U63','U52','U141'): print(n,P[n+'-1']['Type'],[f"{p.split('-')[1]}:{P[p]['Name']}/{P[p]['Kind']}{'' if len(cl[f(p)])==1 else '*'}" for p in nr if p.startswith(n+'-')])
