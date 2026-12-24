import cv2,numpy as np
from multiprocessing import Pool
import os; S=os.environ['WDC_TMP'].rstrip('/')+'/'; W,H=9276,8899; ST=128; BL=320; SR=28
def evid(k):
    """track feature 0..255: green and brighter than the surroundings"""
    cv2.setNumThreads(2); o=np.load(S+f'top{k}.npy',mmap_mode='r'); g=cv2.GaussianBlur(np.asarray(o),(0,0),1.2)
    G=g[:,:,1]; d=cv2.subtract(G,g[:,:,2]); th=cv2.morphologyEx(G,cv2.MORPH_TOPHAT,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(17,17)))
    e=np.minimum(cv2.multiply(d,7),cv2.multiply(th,6)); e[cv2.subtract(g[:,:,0],G)>4]=0
    np.save(S+f'ev{k}.npy',e); return k
def align(k):
    cv2.setNumThreads(2); r=np.load(S+'ev5.npy') if k!=5 else None; e=np.load(S+f'ev{k}.npy')
    if k==5: return k,e,'reference'
    h=lambda a:cv2.resize(a,None,fx=.5,fy=.5,interpolation=cv2.INTER_AREA); r2,e2=h(r),h(e); b,s=BL//2,SR//2; ys=range(s,r2.shape[0]-b-s,ST//2); xs=range(s,r2.shape[1]-b-s,ST//2); P=[];D=[]
    for y in ys:
        for x in xs:
            t=r2[y:y+b,x:x+b]
            if t.std()<18: continue
            z=e2[y-s:y+b+s,x-s:x+b+s]
            if z.std()<18: continue
            c=cv2.matchTemplate(z,t,cv2.TM_CCOEFF_NORMED); _,v,_,(i,j)=cv2.minMaxLoc(c)
            if v>.45 and 0<i<2*s and 0<j<2*s: P.append((x*2+BL/2,y*2+BL/2)); D.append(((i-s)*2,(j-s)*2))
    P=np.array(P,float);D=np.array(D,float)
    def B(p,n=6):
        u=(p[:,0]-4600)/4600; v=(p[:,1]-4400)/4400; return np.stack([u**i*v**j for i in range(n+1) for j in range(n+1-i)],1)
    A=B(P); ok=np.ones(len(P),bool)
    for _ in range(12):
        c=np.linalg.solve(A[ok].T@A[ok]+1e-2*np.eye(A.shape[1]),A[ok].T@D[ok]); q=np.hypot(*(A@c-D).T); ok=q<max(3.5,2.5*np.median(q[ok]))
    gy,gx=np.mgrid[0:H+16:16,0:W+16:16]; X=np.stack([gx.ravel(),gy.ravel()],1).astype(float)
    # do not extrapolate outside the measured range
    lo,hi=P[ok].min(0)-100,P[ok].max(0)+100; Y=X+B(np.clip(X,lo,hi))@c
    m=[cv2.warpAffine(Y[:,a].reshape(gx.shape).astype(np.float32),np.float32([[1/16,0,0],[0,1/16,0]]),(W,H),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP) for a in(0,1)]
    np.savez(S+f'field{k}.npz',c=c,lo=lo,hi=hi)
    np.save(S+f'topa{k}.npy',cv2.remap(np.load(S+f'top{k}.npy'),m[0],m[1],cv2.INTER_LINEAR))
    return k,cv2.remap(e,m[0],m[1],cv2.INTER_LINEAR),f'blocks {ok.sum()}/{len(P)} residual median {np.median(q[ok]):.1f} p95 {np.percentile(q[ok],95):.1f} field {np.abs(D[ok]).max(0)}'
if __name__=='__main__':
    with Pool(3) as p:
        p.map(evid,range(1,7),chunksize=1); E=[]
        for k,e,m in p.imap(align,range(1,7)): print('Top',k,m,flush=True); E.append(e)
    np.save(S+'topa5.npy',np.load(S+'top5.npy')); E=np.sort(np.stack(E),0); np.save(S+'evmax.npy',E[-1]); np.save(S+'ev2nd.npy',E[-2])
    T=[]
    for cx,cy in((900,4100),(3200,5300),(6300,5300),(8000,7000)):
        q=(slice(cy-200,cy+200),slice(cx-300,cx+300)); a=np.load(S+('topa4' if cx<4000 else 'topa3')+'.npy',mmap_mode='r')[q]
        T.append(np.hstack([a]+[cv2.cvtColor(np.asarray(z[q]),cv2.COLOR_GRAY2BGR) for z in(E[-1],E[-2])]))
    cv2.imwrite(S+'fv.jpg',np.vstack(T))
