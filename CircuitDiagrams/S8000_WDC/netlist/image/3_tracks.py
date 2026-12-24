import cv2,numpy as np,json,csv,sys
from scipy.spatial import cKDTree
from collections import defaultdict,Counter
import os; S=os.environ['WDC_TMP'].rstrip('/')+'/'; W=os.path.abspath(os.path.dirname(os.path.abspath(__file__))+'/../..')+'/'
o=cv2.imread(S+'bottom.png'); pins={k:np.array(v) for k,v in json.load(open(S+'pins_xy.json')).items()}; P=np.load(S+'pads2.npy')
T=cKDTree(P[:,:2])
def ic(u): return sorted((k for k in pins if k.startswith(u+'-')),key=lambda k:int(k.split('-')[1]))
def score(q): return (T.query(q,distance_upper_bound=20)[0]<20).mean()
# check for a grid shift of +-1 pin
for u in sorted({k.split('-')[0] for k in pins},key=lambda s:int(s[1:])):
    K=ic(u); q=np.array([pins[k] for k in K]); s=[score(q+(d,0)) for d in(-80,0,80)]
    j=int(np.argmax(s))
    if j!=1 and s[j]>s[1]:
        print('shifted',u,np.round(s,2),(-80,0,80)[j])
        for k in K: pins[k]=pins[k]+((-80,0,80)[j],0)
json.dump({k:list(map(float,v)) for k,v in pins.items()},open(S+'pins_xy2.json','w'))
names=list(pins); xy=[pins[k] for k in names]; TP=cKDTree(np.array(xy)); v=0
for p in P:
    if TP.query(p[:2])[0]>32: names.append(f'V{v}'); xy.append(p[:2]); v+=1
xy=np.array(xy); cut=np.load(S+'cut.npy')[0]; xy=xy+np.c_[np.full(len(xy),-1.5),np.where(xy[:,0]<cut,-6.5,6.5)]
print('IC pins',len(pins),'other solder joints',v)
g=cv2.GaussianBlur(o,(0,0),1.2).astype(np.int16); B,G,R=g[:,:,0],g[:,:,1],g[:,:,2]
t=((G-R>14)&(G-B>-6)&(G>62)).astype(np.uint8)
gd=(G*2-R-B).clip(0,255).astype(np.uint8)+0
gg=cv2.GaussianBlur(o[:,:,1],(0,0),1.5); th=cv2.morphologyEx(gg,cv2.MORPH_TOPHAT,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(17,17)))
t&=(th>16).astype(np.uint8)
t=cv2.morphologyEx(t,cv2.MORPH_CLOSE,np.ones((5,5),np.uint8))
RAD=int(sys.argv[2])
n,l,st,_=cv2.connectedComponentsWithStats(t,connectivity=8)
ok=(st[:,4]>110)&(np.maximum(st[:,2],st[:,3])>16); ok[0]=False
par=list(range(len(names)))
def f(x):
    while par[x]!=x: x=par[x]
    return x
touch=defaultdict(set); H,Wd=t.shape
Q=int(sys.argv[3]); yy,xx=np.mgrid[-Q-1:Q+2,-Q-1:Q+2]; rr=np.hypot(xx,yy); disc=rr<=Q; rim=(rr<=Q)&(rr>Q-2.5); ends=defaultdict(list)
for i,(x,y) in enumerate(xy):
    x,y=int(round(x)),int(round(y))
    if not(80<x<Wd-80 and 80<y<H-80): continue
    L=l[y-Q-1:y+Q+2,x-Q-1:x+Q+2]*disc; L=L*ok[L]
    for k in np.unique(L):
        if not k: continue
        nn,ll=cv2.connectedComponents((L==k).astype(np.uint8),connectivity=8)
        for p in range(1,nn):
            q=ll==p; d=rr[q].min(); a=cv2.connectedComponents((q&rim).astype(np.uint8),connectivity=8)[0]-1
            if not(d<=RAD and a==1 and q.sum()>40): continue
            m=q&(rr<d+4); n1=np.array([xx[m].mean(),yy[m].mean()]); m=q&rim; n2=np.array([xx[m].mean(),yy[m].mean()])
            if n1@n2/np.hypot(*n1)/np.hypot(*n2)>.64: touch[k].add(i); ends[k].append((i,round(float(d))))
for k,s in touch.items():
    s=list(s)
    for b in s[1:]: par[f(b)]=f(s[0])
# silver bridges between neighbouring pads
gr=cv2.GaussianBlur(cv2.cvtColor(o,cv2.COLOR_BGR2GRAY),(0,0),1.5).astype(int); br=[]; stat=[]
M={r['Pin']:r for r in csv.DictReader(open(W+'netlist/pins.csv'))}
for i in range(len(pins)):
    for j in TP.query_ball_point(xy[i],84):
        if j>i and abs(xy[i][1]-xy[j][1])<8:
            a,b=sorted((xy[i],xy[j]),key=lambda p:p[0]); x0,x1=int(a[0]+30),int(b[0]-29); y=int(round((a[1]+b[1])/2))
            w=gr[y-24:y+25,x0:x1]; best=max(np.min(w[r:r+5].mean(0)) for r in range(0,44)); bg=np.median(np.r_[w[:4].ravel(),w[-4:].ravel()])
            v=best-bg; na,nb=names[i],names[j]
            same=M[na]['Net']==M[nb]['Net']!='' ; full=all('measured' in M[q]['Status'] for q in(na,nb))
            stat.append((v,same,full,na+'='+nb))
            if v>float(sys.argv[1]) : br.append((i,j))
stat.sort(reverse=True)
print('bridges close to the threshold:',' '.join(f"{v:.0f}{'+' if a else '-' if c else '?'}{n}" for v,a,c,n in stat if 25<v<90))
for i,j in br: par[f(i)]=f(j)
G_=defaultdict(list)
for i in range(len(names)): G_[f(i)].append(names[i])
nets=[s for s in G_.values() if len(s)>1]; print('tracks in total',int(ok.sum()),'with pad',len(touch),'of these with 1 end',sum(len(s)==1 for s in touch.values()),'nets',len(nets),'largest',sorted(map(len,nets))[-8:])
# comparison
M={}
for r in csv.DictReader(open(W+'netlist/pins.csv')): M[r['Pin']]=r
ram={f'U{i}' for a in(70,80,89,99,109,119,129) for i in range(a,a+4)}
good=[];bad=[]
import itertools
for s in nets:
    u=[k for k in s if k[0]=='U']
    for a,b in itertools.combinations(u,2):
        ma,mb=M[a],M[b]; ra=ma['Status'].startswith('measured') and not 'ueber' in ma['Status']; rb=mb['Status'].startswith('measured') and not 'ueber' in mb['Status']
        if not(ra or rb): continue
        if ma['Net'] and ma['Net']==mb['Net']: good.append((a,b))
        elif a.split('-')[0] in ram or b.split('-')[0] in ram: pass
        elif ma['Kind']==mb['Kind']=='pwr': pass
        else: bad.append((a,b))
print('pairs: right',len(good),'wrong',len(bad)); 
cn=Counter(); 
for s_ in nets:
    q=[p for p in s_ if p[0]=='U']; e=sum((a,b) in set(bad) for a,b in itertools.combinations(q,2))
    if e: cn[' '.join(q)]=e
print(len(cn),'wrong nets'); [print('  ',k[:230]) for k in cn]
json.dump(dict(nets=nets,xy={n:list(map(float,p)) for n,p in zip(names,xy)}),open(S+'nets_b.json','w')); one=[k for k in range(1,n) if ok[k] and len(touch.get(k,()))<2 and max(st[k,2],st[k,3])>45]; print('track pieces with <2 ends (longer than 45 px):',len(one)); json.dump([[int(v) for v in st[k]]+[int(k),[names[i] for i in touch.get(k,())]] for k in one],open(S+'one.json','w'))
np.save(S+'lab.npy',l.astype(np.int32))

json.dump({int(k):[[names[i],d] for i,d in v] for k,v in ends.items()},open(S+'ends.json','w')); json.dump({int(k):[int(v) for v in st[k]] for k in range(1,n) if ok[k]},open(S+'st.json','w')); json.dump([[names[i],names[j]] for i,j in br],open(S+'br.json','w'))
