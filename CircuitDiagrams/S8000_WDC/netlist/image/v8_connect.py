import json,numpy as np,csv,itertools,sys
from scipy.spatial import cKDTree
from collections import defaultdict,Counter
import os; S=os.environ['WDC_TMP'].rstrip('/')+'/'; W=os.path.abspath(os.path.dirname(os.path.abspath(__file__))+'/../..')+'/'
HC=json.load(open(W+'netlist/image/manual_corrections.json')); D={k:v for k,v in json.load(open(S+'nets_b.json'))['xy'].items() if k not in HC['not_vias']}; D.update(HC['new_vias']); names=list(D); xy=np.array([D[k] for k in names]); TP=cKDTree(xy); tips=json.load(open(S+'ttips.json'))
PH=np.load(S+'phase.npy'); PH=PH[PH[:,3]>.5]; TPH=cKDTree(PH[:,:2])
def fx(q):
    d,j=TPH.query(q,k=8); w=np.exp(-(d/170)**2)+1e-3; return [q[0]-(np.clip(PH[j,2],-8,8)*w).sum()/w.sum(),q[1]]
tips={k:[fx(v[0]),fx(v[1]),fx(v[2]),fx(v[3]),v[4]] for k,v in tips.items()}
u=lambda v:v/max(1e-9,np.hypot(*v)); cr=lambda a,b:a[0]*b[1]-a[1]*b[0]
ends=defaultdict(dict); free=[]; amb=[]
for k,(a,a2,b,b2,n) in tips.items():
    if k[0]=='-' or n<38: continue
    for q,q2 in((a,a2),(b,b2)):
        q=np.array(q,float); d0=u(q-np.array(q2)); c=[]
        for i in TP.query_ball_point(q,80):
            v=xy[i]-q; d=np.hypot(*v); lat=abs(cr(d0,v)); fw=v@d0
            ic=names[i][0]=='U'; vert=abs(d0[1])>.9; dx=abs(v[0]) if vert and ic else lat
            if 17<=dx<=23 and vert and ic and d<60: amb.append((k,names[i],round(dx)))
            if (d<30 and dx<17) or (fw>0 and dx<17 and (d<48 or (vert and dx<10))): c.append((lat+.4*d,names[i],round(d),round(lat)))
        c.sort()
        if len(c)>1 and c[1][0]-c[0][0]<8: amb.append((k,c[0][1],c[1][1]))
        if c: ends[k][c[0][1]]=c[0][2:]
        else: free.append((k,q,d0,n))
F=np.array([f[1] for f in free]); T=cKDTree(F); cand=[]
pins=defaultdict(list)
for nme,p in D.items():
    if nme[0]=='U': pins[nme.split('-')[0]].append(p)
box=[(uu,*np.min(p,0),*np.max(p,0)) for uu,p in pins.items()]
def under(p,q):      # does the line p-q lie under an IC?
    m=(p+q)/2; return next((b[0] for b in box if b[1]-45<m[0]<b[3]+45 and b[2]-10<m[1]<b[4]+10),None)
RAMS={f'U{i}' for a in(70,80,89,99,109,119,129) for i in range(a,a+3)}      # column 4 is wired differently (straight)
VI=[(n,D[n]) for n in names if n[0]=='V']; VX=np.array([p for _,p in VI])
def vias_on(p,q):     # vias on the straight line under the IC
    y0,y1=sorted((p[1],q[1])); x=(p[0]+q[0])/2; m=(abs(VX[:,0]-x)<14)&(VX[:,1]>y0)&(VX[:,1]<y1); return [VI[i][0] for i in np.where(m)[0]]
for i,j in T.query_pairs(640):
    if free[i][0]==free[j][0]: continue
    e=F[j]-F[i]; g=np.hypot(*e); v=u(e); di,dj=free[i][2],free[j][2]; lat=max(abs(cr(di,e)),abs(cr(dj,e))); s=min(di@v,-(dj@v))
    if g<=30 and di@dj<-.3 and lat<14: cand.append((g+2*lat,i,j,'short'))
    elif g<=90 and s>.93 and di@dj<-.8 and lat<16: cand.append((g+2*lat,i,j,'gap'))
    elif s>.94 and abs(e[0])<13 and abs(e[1])>60 and under(F[i],F[j]) and under(F[i],F[j]) not in RAMS: cand.append((g+6*abs(e[0]),i,j,'under IC'))
used=set(); gaps=[]
for g,i,j,art in sorted(cand):
    if i in used or j in used: continue
    used|={i,j}; gaps.append((free[i][0],free[j][0],art,under(F[i],F[j]),F[i].tolist(),F[j].tolist()))
# RAM array: under each RAM the track jumps by +40 px (half a pin pitch)
ramg=[]; ft={i:F[i] for i in range(len(F)) if i not in used}
for uu in sorted(RAMS):
    b=next(q for q in box if q[0]==uu); yo,yu=b[2],b[4]
    slot={}      # grid slot -> track/pad;  top = pin row 1..9 (yu? depends on the orientation), bottom = 10..18
    p1=np.array(D[uu+'-1']); p18=np.array(D[uu+'-18'])
    def at(row,h):   # h in half pin pitches from pin 1
        y=(p1 if row=='a' else p18)[1]; x=p1[0]+40*h
        if h%2==0: return ('P',f"{uu}-{h//2+1 if row=='a' else 18-h//2}")
        side=1 if ((p1[1]>p18[1])==(row=='a')) else -1
        c=[(abs(F[i][0]-x),i) for i in ft if i not in used and abs(F[i][0]-x)<13 and -40<side*(F[i][1]-y)<75 and free[i][2][1]*side<-.8]
        return ('T',min(c)[1]) if c else None
    for h in range(0,16):
        A,B_=at('a',h),at('b',h+1)
        if A and B_:
            ramg.append((uu,h,[A[1] if A[0]=='P' else 'T'+free[A[1]][0],B_[1] if B_[0]=='P' else 'T'+free[B_[1]][0]]))
            for z in(A,B_):
                if z[0]=='T': used.add(z[1])
uvia=[]             # vias under the IC on the track or at its end
for a,b,art,ic,p,q in gaps:
    if art=='under IC':
        for v in vias_on(np.array(p),np.array(q)): uvia.append(('T'+a,v,ic))
def build(G,extra=()):
    par={}
    def f(x):
        par.setdefault(x,x)
        while par[x]!=x: x=par[x]
        return x
    for k in ends:
        for nm in ends[k]: par[f('T'+k)]=f(nm)
    for a,b,*_ in G: par[f('T'+a)]=f('T'+b)
    for a,b in extra: par[f(a)]=f(b)
    g=defaultdict(list)
    for x in list(par): g[f(x)].append(x)
    return [(sorted(x for x in s if x[0] in'UV'),[x[1:] for x in s if x[0]=='T']) for s in g.values()]
M={r['Pin']:r for r in csv.DictReader(open(W+'netlist/pins.csv'))}; ram={f'U{i}' for a in(70,80,89,99,109,119,129) for i in range(a,a+4)}
def rate(N):
    good=0;bad=[]
    for p,t in N:
        q=[x for x in p if x[0]=='U']
        for a,b in itertools.combinations(q,2):
            A,B=M[a],M[b]
            if a.split('-')[0] in ram or b.split('-')[0] in ram: continue
            if A['Net'] and A['Net']==B['Net']: good+=1
            elif A['Net'] or B['Net'] or 'free' in A['Status']+B['Status']: bad.append((a,b))
    return good,bad
sure=build([g for g in gaps if g[2]!='under IC']); all_nets=build(gaps,[(a,b) for a,b,_ in uvia]); ramn=build([g for g in gaps if g[2]!='under IC'],[tuple(g[2]) for g in ramg]); print('RAM jumps',len(ramg),'of',28*16,'vias under IC on a track',len(uvia))
for nme,N in(('without passing under ICs',sure),('with passing under ICs',all_nets)):
    g,b=rate(N); print(nme,'nets',sum(len(p)>1 for p,_ in N),'IC pairs right',g,'wrong',len(b),b[:40])
print('free tips',len(free),'bridges',Counter(g[2] for g in gaps),'still free',len(free)-len(used),'ambiguous',len(amb))
json.dump(dict(ramn=ramn,ramg=ramg,uvia=uvia,sure=sure,all_nets=all_nets,gaps=gaps,ends=ends,free_ends=[(free[i][0],free[i][1].tolist(),free[i][2].tolist(),free[i][3]) for i in range(len(free)) if i not in used]),open(S+'tjoined.json','w'))
