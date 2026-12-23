import json,csv,re,itertools
from collections import defaultdict
import os; S=os.environ['WDC_TMP'].rstrip('/')+'/'; W='/home/olivleh1/git/S8000/CircuitDiagrams/S8000_WDC/netlist/'
B=json.load(open(S+'joined.json')); T=json.load(open(S+'tjoined.json')); H=json.load(open(W+'bild/handkorrekturen.json')); xy=json.load(open(S+'nets_b.json'))['xy']; xy={k:v for k,v in xy.items() if k not in H['keine_vias']}; xy.update(H['neue_vias'])
key=lambda p:[int(q) if q.isdigit() else q for q in re.split(r'(\d+)',p) if q]
M={r['Pin']:r for r in csv.DictReader(open(W+'pins.csv'))}
def merge(L):
    par={}
    def f(x):
        par.setdefault(x,x)
        while par[x]!=x: x=par[x]
        return x
    for l in L:
        for x in l: par[f(x)]=f(l[0])
    g=defaultdict(list)
    for x in list(par): g[f(x)].append(x)
    return list(g.values())
def src(n):
    s=set(n); a=[t for t,L in(('Rueckseite',B['nets']),('Vorderseite',T['sure']),) if any(len(p)>1 and set(p)<=s for p,_ in L)]
    if any(len(p)>1 and set(p)<=s and not any(set(p)<=set(q) for q,_ in T['sure']) for p,_ in T['ramn']): a.append('RAM-Regel')
    if any(isinstance(z,str) and z in s and 'unsicher' in w for _,z,w in H['verbindungen']): a.append('Handkorrektur unsicher')
    return '+'.join(a)
nets=merge([p for p,_ in B['nets']+T['ramn'] if len(p)>1]); rows=[]
for n in nets:
    u=sorted((x for x in n if x[0]=='U'),key=key)
    if len(u)>1: rows.append((u,src(n)))
rows.sort(key=lambda r:key(r[0][0])); w=csv.writer(open(W+'bild.csv','w',newline=''),lineterminator='\n'); w.writerow(['Netzname','Pins','Notiz'])
for i,(u,s) in enumerate(rows,1): w.writerow([f'B{i:03d}',' '.join(u),s])
for i,u in enumerate(('U54-9 U140-23','U44-18 U54-8','U24-10 U33-15'),1): w.writerow([f'D{i}',u,'Faedeldraht Rueckseite'])
# unter IC vermutet: welche Netzteile wuerden verbunden?
idn={x:i for i,n in enumerate(nets) for x in n}; full=lambda i:nets[i] if isinstance(i,int) else [i]
q=set()
for p,_ in T['alle']:
    g={idn.get(x,x) for x in p}
    if len(g)>1: q.add(tuple(sorted(g,key=str)))
voll={x for r in csv.DictReader(open(W+'pins.csv')) if r['Status']=='gemessen' for x in [r['Netz']]}; paar={r['Netz'] for r in M.values() if r['Netz']}-voll; nein=[{r[0].strip().upper(),r[1].strip().upper()} for r in csv.reader(open(W+'messungen.csv')) if len(r)>2 and r[2].strip().lower() in('nein','getrennt')]; out=[]; confl=known=0
for g in q:
    P=[sorted((x for x in full(i) if x[0]=='U'),key=key) for i in g]; P=[p for p in P if p]
    if len(P)<2: continue
    for a,b in itertools.combinations(P,2):
        na,nb=[{M[x]['Netz'] for x in p if M[x]['Netz']} for p in(a,b)]
        if na&nb: known+=1; continue
        if any({x,y} in nein for x in a for y in b): confl+=1; continue
        if na and nb or (na|nb)-paar: confl+=1; continue      # vollstaendig gemessene Netze haben keine fremden Pins
        out.append((' '.join(a),' '.join(b)))
w=csv.writer(open(W+'bild_unsicher.csv','w',newline=''),lineterminator='\n'); w.writerow(['NetzteilA','NetzteilB','Notiz']); [w.writerow([*o,'unter IC geradeaus vermutet']) for o in sorted(out,key=lambda o:key(o[0]))]
json.dump({'bild':'Koordinaten der Rueckseite, 800 dpi. V... = Via oder Nicht-IC-Pad','pads':{k:[round(v[0]),round(v[1])] for k,v in xy.items()},'netze_hinten':[p for p,_ in B['nets']],'netze_vorn':[p for p,_ in T['ramn'] if len(p)>1],'vorn_offene_enden':[[n,round(q[0]),round(q[1])] for n,q,_,_ in T['frei']]},open(W+'bild/verbindungen.json','w'),indent=0)
print('sicher',len(rows),'| unsicher',len(out),'bestaetigt durch Messung',known,'verworfen (Widerspruch)',confl)
