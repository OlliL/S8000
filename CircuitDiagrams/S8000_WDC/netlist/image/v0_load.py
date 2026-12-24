import cv2,numpy as np,json,sys
from multiprocessing import Pool
from scipy.spatial import cKDTree
import os; S=os.environ['WDC_TMP'].rstrip('/')+'/'; HERE=os.path.dirname(os.path.abspath(__file__))
XY=json.load(open(S+'nets_b.json'))['xy']; V=np.array([p for k,p in XY.items() if k[0]=='V'])
def load(k):
    i=cv2.imread(f'{HERE}/scans/Top_000{k}.jpeg')
    if k in(1,2): return cv2.flip(i,1)
    if k in(3,4): return cv2.flip(i,0)
    return cv2.flip(cv2.rotate(i,cv2.ROTATE_90_COUNTERCLOCKWISE if k==5 else cv2.ROTATE_90_CLOCKWISE),0)
def basis(P,n=3):
    u=(P[:,0]-4600)/4600; v=(P[:,1]-4400)/4400; return np.stack([u**i*v**j for i in range(n+1) for j in range(n+1-i)],1)
def one(k):
    cv2.setNumThreads(1); i=load(k); g=cv2.GaussianBlur(i,(0,0),2).astype(np.int16); mx,mn=g.max(2),g.min(2)
    bgd=cv2.resize(cv2.medianBlur(cv2.resize(mn.astype(np.uint8),None,fx=.125,fy=.125,interpolation=cv2.INTER_AREA),21),(i.shape[1],i.shape[0])).astype(np.int16)
    m=((mn>70)&(mn-bgd>32)&(mx-mn<34)).astype(np.uint8); e=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(17,17)); m=cv2.morphologyEx(m,cv2.MORPH_OPEN,e)
    n,l,st,c=cv2.connectedComponentsWithStats(m)
    q=(st[:,4]>600)&(st[:,4]<2900)&(st[:,2]<66)&(st[:,3]<66)&(st[:,2]>24)&(st[:,3]>24)&(st[:,4]>.62*st[:,2]*st[:,3]); C=c[q]
    best=(0,)
    for r in np.radians(np.arange(-1.2,1.21,.15)):         # rotation + shift by voting
        R=np.array([[np.cos(r),-np.sin(r)],[np.sin(r),np.cos(r)]]); D=(V[:,None]-(C@R.T)[None]).reshape(-1,2)
        h,a,b=np.histogram2d(D[:,0],D[:,1],bins=[np.arange(-6000,6000,30),np.arange(-6000,6000,30)]); h=h[:-1,:-1]+h[1:,:-1]+h[:-1,1:]+h[1:,1:]
        j=np.unravel_index(h.argmax(),h.shape)
        if h[j]>best[0]: best=(h[j],r,a[j[0]+1],b[j[1]+1],np.sort(h.ravel())[-40])
    _,r,tx,ty,sec=best; R=np.array([[np.cos(r),-np.sin(r)],[np.sin(r),np.cos(r)]]); T=cKDTree(V); P=C@R.T+(tx,ty)
    rng=np.random.default_rng(1); pr=[(a,b) for a,bs in enumerate(T.query_ball_point(P,130)) for b in bs]; pr=np.array(pr); top=(0,)
    for _ in range(9000):                                # similarity from two pairs far apart
        (a,b),(c1,e1)=pr[rng.integers(len(pr),size=2)]; u=P[c1]-P[a]; v=V[e1]-V[b]; L=np.hypot(*u)
        if L<1500: continue
        z=complex(*v)/complex(*u)
        if abs(abs(z)-1)>.009 or abs(np.angle(z))>.025: continue
        w=(P[:,0]+1j*P[:,1]-complex(*P[a]))*z+complex(*V[b]); d,j=T.query(np.c_[w.real,w.imag],distance_upper_bound=14); f=d<14
        if len(set(j[f]))>top[0]: top=(len(set(j[f])),z,complex(*V[b])-complex(*P[a])*z)
    z,t0=top[1:]; R=np.array([[z.real,-z.imag],[z.imag,z.real]])@R; tv=np.array([[z.real,-z.imag],[z.imag,z.real]])@np.array([tx,ty])+[t0.real,t0.imag]; tx,ty=tv; P=C@R.T+tv
    al=[(a,b) for a in range(4) for b in range(4-a)]; coef=np.zeros((10,2)); B=basis(P,3)
    for rad,deg in((16,1),(16,1),(18,2),(14,2),(12,3),(10,3),(9,3)):
        Q=P+B@coef; d,j=T.query(Q); s=d<rad; sel=[q for q,(a,b) in enumerate(al) if a+b<=deg]; A=B[s][:,sel]
        lam=np.diag([0 if sum(al[q])<2 else .4 for q in sel]); w=np.linalg.solve(A.T@A+lam,A.T@(V[j[s]]-P[s])); coef=np.zeros((10,2)); coef[sel]=w
    best=(top[0],0); r=np.angle(z)+r
    Q=P+B@coef; d,j=T.query(Q); s=d<12; inb=(V[:,0]>Q[s][:,0].min())&(V[:,0]<Q[s][:,0].max())&(V[:,1]>Q[s][:,1].min())&(V[:,1]<Q[s][:,1].max())
    TT=cKDTree(Q); np.save(S+f'viaok{k}.npy',np.array([v for v in V if TT.query(v)[0]<12])); np.savez(S+f'reg{k}.npz',R=np.linalg.inv(R).T,t=[tx,ty],coef=coef,shape=i.shape[:2])
    return f'Top{k}: blobs {len(C)} votes {best[0]:.0f} (background {sec:.0f}) rotation {np.degrees(r):.2f} hits {s.sum()} of {inb.sum()} vias, residual error median {np.median(d[s]):.1f} p95 {np.percentile(d[s],95):.1f}, x {Q[s][:,0].min():.0f}-{Q[s][:,0].max():.0f} y {Q[s][:,1].min():.0f}-{Q[s][:,1].max():.0f}'
if __name__=='__main__':
    with Pool(3) as p:
        for r in p.imap(one,range(1,7)): print(r,flush=True)
