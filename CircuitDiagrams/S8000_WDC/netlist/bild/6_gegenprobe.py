import json,csv,itertools
import os; S=os.environ['WDC_TMP'].rstrip('/')+'/'; W='/home/olivleh1/git/S8000/CircuitDiagrams/S8000_WDC/'
d=json.load(open(S+'joined.json')); M={r['Pin']:r for r in csv.DictReader(open(W+'netlist/pins.csv'))}
own=lambda p:M[p]['Status'] in('gemessen','gemessen, frei')
ram={f'U{i}' for a in(70,80,89,99,109,119,129) for i in range(a,a+4)}
alt={}
for i,r in enumerate(list(csv.reader(open(W+'netlist/altplan.csv')))[1:]):
    for p in r[1].split(): alt[p]=i
A=B=0;X=[];AA=0;AX=[];N=0;new=0
for p,t in d['nets']:
    q=[x for x in p if x[0]=='U']
    for a,b in itertools.combinations(q,2):
        N+=1
        if not own(a) and not own(b):
            if M[a]['Netz'] and M[b]['Netz']:
                if M[a]['Netz']==M[b]['Netz']: A+=1
                else: X.append((a,b))
            if a in alt and b in alt:
                if alt[a]==alt[b]: AA+=1
                else: AX.append((a,b))
print('IC-Paare',N,'| Gegenprobe Messung (U41+): richtig',A,'falsch',len(X),X[:20]); print('Altplan: gleich',AA,'anders',len(AX),AX[:40])
print('Pins mit Rueckseitenbahn',len({x for p,t in d['nets'] for x in p if x[0]=='U'}),'Vias',len({x for p,t in d['nets'] for x in p if x[0]=='V'}))

for p,t in d['nets']:          # vollstaendig gemessenes Netz + fremder Pin = KONFLIKT
    u=[x for x in p if x[0]=='U']; n={M[x]['Netz'] for x in u if M[x]['Netz']}; l=[x for x in u if not M[x]['Netz'] and x.split('-')[0] not in ram]
    if len(n)>1 or (n and l): print('KONFLIKT',u,n)
