"""Sammelmessung: mehrere Startpins werden zusammengeklemmt, dann einmal abgefahren.
Schreibt messliste_2_gruppen.csv und messliste_2_abfahren.csv, fasst Liste 1 nicht an."""
import sys
K=int(sys.argv[1]) if len(sys.argv)>1 else 8; ANZ=int(sys.argv[2]) if len(sys.argv)>2 else 10; RAD=3500; MIN=300     # Pixel, 800 dpi: Klemmen hoechstens 11 cm auseinander, ICs mit Klemmen mindestens 1 cm Luecke
q_=open('planung/liste.py').read(); q_=q_[:q_.index('def lohnt(p)')].replace('N=60;',f'N={K*ANZ+60};'); exec(q_)
pos=lambda i:np.array(XY[start(cl[i])],float); val=dict(wahl); frei=[i for i,_ in wahl]
nah=defaultdict(dict)
for i in part:
    for q,j in part[i]: nah[i][j]=max(nah[i].get(j,0),q)
_c=defaultdict(list)
for _p in XY: _c[U(_p)].append(XY[_p])
_b={u:(np.array(v).min(0),np.array(v).max(0)) for u,v in _c.items()}
def luecke(a,b):
    (l,h),(m,n)=_b[a],_b[b]; return np.hypot(*np.maximum(0,np.maximum(m-h,l-n)))
def passt(i,g):
    for j in g:
        if U(start(cl[i]))==U(start(cl[j])): return False
        if luecke(U(start(cl[i])),U(start(cl[j])))<MIN: return False   # Nachbar-ICs sonst schwer messbar                      # hoechstens 1 Klemme je IC
        if nah[i].get(j,0)>.03: return False                                         # vermutlich selbes Netz
        if any(min(nah[i][k],nah[j].get(k,0))>.1 for k in nah[i]): return False      # gleicher vermuteter Partner
        if {U(p) for p in cl[i] if U(p) in ram}&{U(p) for p in cl[j]}: return False
    return True
gr=[]
while len(gr)<ANZ and frei:
    s=max(frei,key=lambda i:val[i]); g=[s]
    while len(g)<K:
        m=np.mean([pos(i) for i in g],0); c=[i for i in frei if i not in g and passt(i,g) and max(np.hypot(*(pos(i)-pos(j))) for j in g)<RAD]
        if not c: break
        g.append(max(c,key=lambda i:val[i]-np.hypot(*(pos(i)-m))/1500))
    if len(g)<K-2: frei.remove(s); continue          # zu klein: Startpin kommt in eine spaetere Runde
    gr.append(g); frei=[i for i in frei if i not in g]
rows=[]; mehr=0; tot=0
for n,g in enumerate(gr,1):
    g.sort(key=lambda i:key(start(cl[i]))); st_=[start(cl[i]) for i in g]; erw=sorted({p for i in g for p in cl[i]}-set(st_),key=key); rows.append([n,' '.join(st_),' '.join(erw),'','',''])
    k=defaultdict(int)
    for i in g:
        for j,q in nah[i].items(): k[j]+=q>.1
    d=max(np.hypot(*(pos(i)-pos(j))) for i in g for j in g); tot+=len(st_)+len(erw); print(n,len(g),'Klemmen, groesster Abstand',round(d/800*2.54,1),'cm, mehrdeutige Vermutungen',sum(v>1 for v in k.values()),'von',sum(v>0 for v in k.values()))
w=csv.writer(open('messliste_2_gruppen.csv','w',newline=''),lineterminator='\n'); w.writerow(['Gruppe','Klemmen','Erwartet','Klemmen untereinander verbunden','Zusaetzlich gefunden','Erwartet aber nicht gefunden']); w.writerows(rows)
a=defaultdict(list); [a[U(p)].append(p) for p in off]
w=csv.writer(open('messliste_2_abfahren.csv','w',newline=''),lineterminator='\n'); w.writerow(['IC','Pins']); [w.writerow([u,' '.join(p.split('-')[1] for p in sorted(a[u],key=key))]) for u in sorted(a,key=key)]; w.writerow(['P1','alle belegten Kontakte'])
print('Gruppen',len(gr),'Klemmen',sum(map(len,gr)),'gedeckte offene Pins',tot,'| abzufahren',len(off),'Pins an',len(a),'ICs, davon RAM',sum(U(p) in ram for p in off),Counter(p.split('-')[1] for p in off if U(p) in ram))
