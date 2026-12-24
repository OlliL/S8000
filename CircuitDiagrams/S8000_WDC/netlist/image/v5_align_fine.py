import cv2,numpy as np,json
from scipy.spatial import cKDTree
import os; S=os.environ['WDC_TMP'].rstrip('/')+'/'
XY=json.load(open(S+'nets_b.json'))['xy']; V=np.array([p for k,p in XY.items() if k[0]=='V' and 330<p[0]<8980 and 740<p[1]<8100]); e=np.load(S+'viascore.npy').astype(float)
def peak(p,r):
    x,y=np.round(p).astype(int); z=e[y-r:y+r+1,x-r:x+r+1]; j=np.unravel_index(z.argmax(),z.shape); return z[j],np.array([x-r+j[1],y-r+j[0]],float)
acc={}
for i,p in enumerate(V):
    if p[0]>3300:
        v,q=peak(p,12)
        if v>150: acc[i]=q-p
def pred(X,k=22):
    A=np.array(list(acc)); DA=np.array([acc[i] for i in A]); T=cKDTree(V[A]); out=[]; rad=[]
    for x in np.atleast_2d(X):
        d,j=T.query(x,k=min(k,len(A))); m=np.median(DA[j],0); ok=np.hypot(*(DA[j]-m).T)<14; d,j=d[ok],j[ok]
        w=np.exp(-(d/(d[len(d)//2]+200))**2)+.03; B=np.c_[np.ones(len(j)),(V[A[j]]-x)/1000]; c=np.linalg.solve((B*w[:,None]).T@B+np.diag([0,.25,.25]),(B*w[:,None]).T@DA[j]); out.append(c[0]); rad.append(d[0])
    return np.array(out),np.array(rad)
for it in range(25):
    P,R=pred(V); new={}
    for i in range(len(V)):
        if R[i]>900: continue
        v,q=peak(V[i]+P[i],10 if R[i]<350 else 16)
        if v>140 : new[i]=q-V[i]
    same=set(new)==set(acc); acc=new
    if same: break
# outliers compared with their neighbours
P,_=pred(V[list(acc)]); L=[i for (i,d),p in zip(list(acc.items()),P) if np.hypot(*(d-p))<7]; acc={i:acc[i] for i in L}
A=np.array(L); DA=np.array([acc[i] for i in A]); P,_=pred(V[A],22); r=np.hypot(*(DA-P).T)
print('rounds',it,'vias certain',len(A),'of',len(V),'residual median',np.median(r).round(1),'| left x<2500:',(V[A][:,0]<2500).sum(),'of',(V[:,0]<2500).sum())
gx,gy=np.meshgrid(np.arange(0,9276+128,128),np.arange(0,8899+128,128)); g,rad=pred(np.c_[gx.ravel(),gy.ravel()].astype(float),30); np.savez(S+'warp3.npz',gx=gx,gy=gy,d=g.reshape(*gx.shape,2))
gd=g.reshape(*gx.shape,2); print('field left (x=640):',[(int(gy[j,5]),gd[j,5].round().tolist()) for j in range(8,64,7)])
m=[cv2.warpAffine((np.stack([gx,gy],2)+gd)[:,:,a].astype(np.float32),np.float32([[1/128,0,0],[0,1/128,0]]),(9276,8899),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP) for a in(0,1)]
for n in('evmax','ev2nd','topa1','topa3','topa4'): np.save(S+n+'_r.npy',cv2.remap(np.load(S+n+'.npy'),m[0],m[1],cv2.INTER_LINEAR))
T=[]
for cx,cy in((760,2300),(760,3400),(760,4600),(760,5700),(760,6800),(1700,3400)):
    row=[]
    for n in('topa1_r','topa4_r'):
        c=np.array(np.load(S+n+'.npy',mmap_mode='r')[cy-190:cy+190,cx-430:cx+430])
        for k,(x,y) in XY.items():
            if abs(x-cx)<430 and abs(y-cy)<190: cv2.circle(c,(int(x-cx+430),int(y-cy+190)),24,(0,0,255) if k[0]=='V' else (0,255,255),2)
        cv2.putText(c,f'{n} {cx},{cy}',(5,22),0,.7,(255,255,255),2); row.append(c)
    T.append(np.hstack(row))
cv2.imwrite(S+'rv.jpg',np.vstack(T))
