import cv2,numpy as np
from multiprocessing import Pool
from v0_load import load,S,XY
W,H=9276,8899
def B(P,n):
    u=(P[:,0]-5000)/4000; v=(P[:,1]-4500)/3500; return np.stack([u**i*v**j for d in range(n+1) for i in range(d,-1,-1) for j in [d-i]],1)
def fit(k):
    z=np.load(S+f'top_reg{k}.npz'); V,D=z['V'],z['D']; ok=np.ones(len(V),bool); pen=lambda n:np.diag([0]*3+[.3]*(len(B(V[:1],n)[0])-3))
    f=lambda s,n:np.linalg.solve(B(V[s],n).T@B(V[s],n)+pen(n),B(V[s],n).T@D[s])
    for _ in range(6): c=f(ok,3); e=np.hypot(*(B(V,3)@c-D).T); ok=e<max(4,3*np.median(e[ok]))
    g=np.random.default_rng(0).permutation(np.where(ok)[0]); h=np.isin(np.arange(len(V)),g[::3]); c2=f(ok&~h,3); cv=np.hypot(*(B(V[h],3)@c2-D[h]).T)
    return z,c,f'Top{k}: vias {ok.sum()}/{len(V)} residual median {np.median(e[ok]):.1f} max {e[ok].max():.1f}; cross-check median {np.median(cv):.1f} max {cv.max():.1f}'
def run(a):
    k,pts=a; cv2.setNumThreads(2); z,c,msg=fit(k); gy,gx=np.mgrid[0:H+16:16,0:W+16:16]; X=np.stack([gx.ravel(),gy.ravel()],1).astype(float); Y=(X-4500)@z['R'].T+z['t']+B(X,3)@c
    m=[cv2.warpAffine(Y[:,a].reshape(gx.shape).astype(np.float32),np.float32([[1/16,0,0],[0,1/16,0]]),(W,H),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP) for a in(0,1)]
    o=cv2.remap(load(k),m[0],m[1],cv2.INTER_LINEAR); np.save(S+f'top{k}.npy',o); T=[]
    for cx,cy in pts:
        t=o[cy-170:cy+170,cx-290:cx+290].copy()
        for n,(x,y) in XY.items():
            if abs(x-cx)<290 and abs(y-cy)<170: cv2.circle(t,(int(x-cx+290),int(y-cy+170)),24,(0,0,255) if n[0]=='V' else (0,255,255),2)
        cv2.putText(t,f'Top{k} {cx},{cy}',(5,22),0,.7,(255,255,255),2); T.append(t)
    return np.hstack(T),msg
if __name__=='__main__':
    L=[(900,2050),(900,6350),(3200,5300)]; Rr=[(4800,3500),(6300,5300),(8000,7000)]; A=[(900,4200),(4800,3500),(8000,5500)]
    with Pool(3) as p: R=p.map(run,[(1,L),(4,L),(2,Rr),(3,Rr),(5,A),(6,A)],chunksize=1)
    print('\n'.join(r[1] for r in R)); cv2.imwrite(S+'wv.jpg',np.vstack([r[0] for r in R]),[1,85])
