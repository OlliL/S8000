import json,csv,itertools
import os; S=os.environ['WDC_TMP'].rstrip('/')+'/'; W=os.path.abspath(os.path.dirname(os.path.abspath(__file__))+'/../..')+'/'
d=json.load(open(S+'joined.json')); M={r['Pin']:r for r in csv.DictReader(open(W+'netlist/pins.csv'))}
own=lambda p:M[p]['Status'] in('measured','measured, free')
ram={f'U{i}' for a in(70,80,89,99,109,119,129) for i in range(a,a+4)}
alt={}
for i,r in enumerate(list(csv.reader(open(W+'netlist/old_schematic.csv')))[1:]):
    for p in r[1].split(): alt[p]=i
A=B=0;X=[];AA=0;AX=[];N=0;new=0
for p,t in d['nets']:
    q=[x for x in p if x[0]=='U']
    for a,b in itertools.combinations(q,2):
        N+=1
        if not own(a) and not own(b):
            if M[a]['Net'] and M[b]['Net']:
                if M[a]['Net']==M[b]['Net']: A+=1
                else: X.append((a,b))
            if a in alt and b in alt:
                if alt[a]==alt[b]: AA+=1
                else: AX.append((a,b))
print('IC pairs',N,'| cross-check measurement (U41+): right',A,'wrong',len(X),X[:20]); print('old schematic: same',AA,'different',len(AX),AX[:40])
print('pins with a track on the back',len({x for p,t in d['nets'] for x in p if x[0]=='U'}),'Vias',len({x for p,t in d['nets'] for x in p if x[0]=='V'}))

for p,t in d['nets']:          # completely measured net + foreign pin = CONFLICT
    u=[x for x in p if x[0]=='U']; n={M[x]['Net'] for x in u if M[x]['Net']}; l=[x for x in u if not M[x]['Net'] and x.split('-')[0] not in ram]
    if len(n)>1 or (n and l): print('CONFLICT',u,n)
