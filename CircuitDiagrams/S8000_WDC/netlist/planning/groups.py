"""Collective measurement: several start pins are clipped together, then the board is swept once.
Writes measuring_list_2_groups.csv and measuring_list_2_sweep.csv, does not touch list 1."""
import sys
K=int(sys.argv[1]) if len(sys.argv)>1 else 8; COUNT=int(sys.argv[2]) if len(sys.argv)>2 else 10; RAD=3500; MIN=300     # pixels, 800 dpi: clips at most 11 cm apart, ICs with clips at least 1 cm apart
q_=open('planning/lists.py').read(); q_=q_[:q_.index('def worthwhile(p)')].replace('N=60;',f'N={K*COUNT+60};'); exec(q_)
pos=lambda i:np.array(XY[start(cl[i])],float); val=dict(choice); free=[i for i,_ in choice]
near=defaultdict(dict)
for i in part:
    for q,j in part[i]: near[i][j]=max(near[i].get(j,0),q)
_c=defaultdict(list)
for _p in XY: _c[U(_p)].append(XY[_p])
_b={u:(np.array(v).min(0),np.array(v).max(0)) for u,v in _c.items()}
def distance(a,b):
    (l,h),(m,n)=_b[a],_b[b]; return np.hypot(*np.maximum(0,np.maximum(m-h,l-n)))
def fits(i,g):
    for j in g:
        if U(start(cl[i]))==U(start(cl[j])): return False
        if distance(U(start(cl[i])),U(start(cl[j])))<MIN: return False   # neighbouring ICs are hard to measure otherwise; at most 1 clip per IC
        if near[i].get(j,0)>.03: return False                                         # probably the same net
        if any(min(near[i][k],near[j].get(k,0))>.1 for k in near[i]): return False      # same assumed partner
        if {U(p) for p in cl[i] if U(p) in ram}&{U(p) for p in cl[j]}: return False
    return True
gr=[]
while len(gr)<COUNT and free:
    s=max(free,key=lambda i:val[i]); g=[s]
    while len(g)<K:
        m=np.mean([pos(i) for i in g],0); c=[i for i in free if i not in g and fits(i,g) and max(np.hypot(*(pos(i)-pos(j))) for j in g)<RAD]
        if not c: break
        g.append(max(c,key=lambda i:val[i]-np.hypot(*(pos(i)-m))/1500))
    if len(g)<K-2: free.remove(s); continue          # too small: the start pin moves to a later round
    gr.append(g); free=[i for i in free if i not in g]
rows=[]; more=0; tot=0
for n,g in enumerate(gr,1):
    g.sort(key=lambda i:key(start(cl[i]))); st_=[start(cl[i]) for i in g]; expected=sorted({p for i in g for p in cl[i]}-set(st_),key=key); rows.append([n,' '.join(st_),' '.join(expected),'','',''])
    k=defaultdict(int)
    for i in g:
        for j,q in near[i].items(): k[j]+=q>.1
    d=max(np.hypot(*(pos(i)-pos(j))) for i in g for j in g); tot+=len(st_)+len(expected); print(n,len(g),'clips, largest distance',round(d/800*2.54,1),'cm, ambiguous guesses',sum(v>1 for v in k.values()),'of',sum(v>0 for v in k.values()))
w=csv.writer(open('measuring_list_2_groups.csv','w',newline=''),lineterminator='\n'); w.writerow(['Group','Clips','Expected','Clips connected to each other','Also found','Expected but not found']); w.writerows(rows)
a=defaultdict(list); [a[U(p)].append(p) for p in off]
w=csv.writer(open('measuring_list_2_sweep.csv','w',newline=''),lineterminator='\n'); w.writerow(['IC','Pins']); [w.writerow([u,' '.join(p.split('-')[1] for p in sorted(a[u],key=key))]) for u in sorted(a,key=key)]; w.writerow(['P1','all contacts in use'])
print('groups',len(gr),'Clips',sum(map(len,gr)),'covered open pins',tot,'| to sweep',len(off),'pins on',len(a),'ICs, of these RAM',sum(U(p) in ram for p in off),Counter(p.split('-')[1] for p in off if U(p) in ram))
