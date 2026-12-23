import cv2,numpy as np,json
from multiprocessing import Pool
from scipy.spatial import cKDTree
from v0_laden import load,S,XY
V=np.array([p for k,p in XY.items() if k[0]=='V' and 380<p[0]<8950 and 760<p[1]<8080]); N=2560
yy,xx=np.mgrid[-34:35,-34:35]; rr=np.hypot(xx,yy); TPL=np.where(rr<=20,1,np.where(rr<=25,.6,0)).astype(np.float32); TPL[rr>34]=0
def resp(k):
    i=load(k); mn=cv2.GaussianBlur(i.min(2),(0,0),1.5)
    n=cv2.matchTemplate(mn,(TPL*200).astype(np.uint8),cv2.TM_CCOEFF_NORMED); n=cv2.copyMakeBorder(n,34,34,34,34,cv2.BORDER_CONSTANT)
    return np.clip(n,0,1)
def one(k):
    import os; from scipy.fft import rfft2,irfft2
    cv2.setNumThreads(1); fn=S+f'ncc{k}.npy'
    if os.path.exists(fn): n=np.load(fn).astype(np.float32)/255
    else: n=resp(k); np.save(fn,(n*255).astype(np.uint8))
    M=2400; q=np.clip(cv2.resize(cv2.dilate(n,np.ones((7,7))),None,fx=.125,fy=.125,interpolation=cv2.INTER_AREA)-.45,0,1).astype(np.float32); F=rfft2(q,(M,M)); best=(0,)
    for sc in np.arange(.95,1.006,.005):
        for a in np.arange(-.75,.76,.25):
            r=np.radians(a); R=np.diag((sc,1) if k<5 else (1,sc))@np.array([[np.cos(r),-np.sin(r)],[np.sin(r),np.cos(r)]]); p=((V-4500)@R.T/8+600).round().astype(int)
            g=np.zeros((M,M),np.float32); g[p[:,1],p[:,0]]=1; c=irfft2(F*np.conj(rfft2(cv2.GaussianBlur(g,(0,0),1.3))),(M,M)); j=np.unravel_index(c.argmax(),c.shape); v=c[j]
            if v>best[0]:
                z=c; z[max(0,j[0]-12):j[0]+13,max(0,j[1]-12):j[1]+13]=0; dy,dx=[(t if t<M//2 else t-M) for t in j]; best=(v,a,dx,dy,z.max(),z.std(),sc,R)
    v,a,dx,dy,z2,sd,sc,R=best; t=np.array([dx+600,dy+600])*8.
    f0=lambda X:(X-4500)@R.T+t
    # Verfeinern: lokale Suche, dann nach aussen wachsen
    h,w=n.shape
    def peak(p,rad):
        x,y=p.round().astype(int)
        if not(rad+2<x<w-rad-2 and rad+2<y<h-rad-2): return None
        z=n[y-rad:y+rad+1,x-rad:x+rad+1]; j=np.unravel_index(z.argmax(),z.shape); return z[j],np.array([x-rad+j[1],y-rad+j[0]],float)
    P0=f0(V); cand=[peak(p,42) for p in P0]; good=np.array([c is not None and c[0]>.62 for c in cand]); D=np.array([c[1]-p if c else (0,0) for c,p in zip(cand,P0)])
    T=cKDTree(V); sup=np.zeros(len(V))
    for i in np.where(good)[0]:
        nb=[j for j in T.query_ball_point(V[i],1100) if good[j]]; sup[i]=(np.hypot(*(D[nb]-D[i]).T)<5).sum()/max(6,len(nb))**.5
    acc={int(i):D[i] for i in np.where(good)[0] if sup[i]>=.72*sup.max()}
    for _ in range(40):
        A=np.array(list(acc)); DA=np.array([acc[i] for i in A]); TA=cKDTree(V[A]); new={}
        for i in range(len(V)):
            d,j=TA.query(V[i],k=min(14,len(A)));
            q=(d>0)&(d<1500)
            if q.sum()<4 or d[q][2]>800: continue
            j=j[q]; med=np.median(DA[j],0); B=np.c_[np.ones(len(j)),(V[A[j]]-V[i])/1000]; lam=np.diag([0,1.,1.]); W=np.exp(-(d[q]/500)**2)+.05
            c=np.linalg.solve((B*W[:,None]).T@B+lam*.3,(B*W[:,None]).T@DA[j])[0]; k2=peak(P0[i]+c,9)
            if k2 and k2[0]>.55: new[i]=k2[1]-P0[i]
        if set(new)==set(acc) and _>3: break
        acc=new
        if len(acc)<4: break
    A=np.array(sorted(acc),int);
    if len(A)<5: return f'Top{k}: gescheitert {sc:.3f} {a:.2f} {v:.1f} {z2:.1f}'
    DA=np.array([acc[i] for i in A])
    np.savez(S+f'top_reg{k}.npz',R=R,t=t,V=V[A],D=DA,shape=n.shape)
    X=V[A]; return f'Top{k}: Massstab {sc:.3f} Dreh {a:.2f} Spitze {v:.0f} zweitbeste {z2:.0f} (Streuung {sd:.1f}) | sichere Vias {len(A)} x {X[:,0].min():.0f}-{X[:,0].max():.0f} y {X[:,1].min():.0f}-{X[:,1].max():.0f} Verzug {DA.min(0).round()}..{DA.max(0).round()}'
if __name__=='__main__':
    with Pool(3) as p:
        for r in p.imap(one,range(1,7)): print(r,flush=True)
