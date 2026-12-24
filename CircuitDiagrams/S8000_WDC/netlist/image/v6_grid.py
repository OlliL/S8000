import numpy as np,json
from collections import defaultdict
import os; S=os.environ['WDC_TMP'].rstrip('/')+'/'; e=np.load(S+'evmax_r.npy',mmap_mode='r'); XY=json.load(open(S+'nets_b.json'))['xy']
R=defaultdict(list)
for k,(x,y) in XY.items():
    if k[0]=='U': u=k.split('-')[0]; R[(u,round(y/40))].append((x,y))
B=defaultdict(list)
for u in {k[0] for k in R}:
    ys=sorted(np.mean([p[1] for p in v]) for q,v in R.items() if q[0]==u)
    p=sum((v for q,v in R.items() if q[0]==u),[]); x0=min(a[0] for a in p); x1=max(a[0] for a in p); g0=np.median([(a[0]-x0+20)%40-20 for a in p])+x0
    xs=np.arange(int(x0)-45,int(x1)+46)
    for y,s in((ys[0],-1),(ys[-1],1)):
        a,b=sorted((int(y+s*38),int(y+s*62))); z=np.asarray(e[a:b,xs[0]:xs[-1]+1]).astype(float); pr=np.clip(z.min(0)-60,0,None)   # only tracks that are vertical all the way
        if pr.sum()<1500: continue
        c=(pr*np.exp(2j*np.pi*(xs-g0)/40)).sum(); B[(int((x0+x1)/2),int(y))]=(np.angle(c)*40/2/np.pi,abs(c)/pr.sum(),pr.sum())
if __name__=='__main__':
    for lo,hi in((0,1300),(1300,2300),(2300,3300),(3300,4300),(4300,5300),(5300,6300),(6300,7300),(7300,9300)):
        v=sorted((y,round(p),round(q,2)) for (x,y),(p,q,_) in B.items() if lo<x<hi and q>.5); print(lo,hi,'n',len(v),'Median',np.median([a[1] for a in v]),v)
    np.save(S+'phase.npy',np.array([(x,y,p,q) for (x,y),(p,q,_) in B.items()]))
