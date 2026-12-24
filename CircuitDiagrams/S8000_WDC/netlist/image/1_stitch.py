import cv2,numpy as np
import os; S=os.environ['WDC_TMP'].rstrip('/')+'/'; HERE=os.path.dirname(os.path.abspath(__file__))
a=cv2.imread(HERE+'/scans/Bottom_0001.jpeg'); b=cv2.rotate(cv2.imread(HERE+'/scans/Bottom_0002.jpeg'),cv2.ROTATE_180)
src=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'1a_basics.py')).read(); exec(src[src.index('def tr'):src.index('f=.125')])
M=np.float64([[1,0,-3072],[0,1,-664]])
def match(M,D,rad,half,step):
    P=[];Q=[]
    for y in range(300,b.shape[0]-300,step):
        for x in range(3150,b.shape[1]-half-5,step):
            t=tb[y-half:y+half,x-half:x+half]
            if t.std()<12: continue
            c=M@[x,y,1]+(D(x,y) if D else 0); cx,cy=c.round().astype(int); h=half+rad
            if min(cx,cy)<h or cx+h>=a.shape[1] or cy+h>=a.shape[0]: continue
            r=cv2.matchTemplate(ta[cy-h:cy+h,cx-h:cx+h],t,cv2.TM_CCOEFF_NORMED);_,v,_,l=cv2.minMaxLoc(r)
            if v>.6: P.append((x,y));Q.append((cx-rad+l[0],cy-rad+l[1]))
    return np.float64(P),np.float64(Q)
P,Q=match(M,None,70,220,200); M,_=cv2.estimateAffine2D(P,Q,ransacReprojThreshold=8)
def basis(P,n=5):
    u=(P[:,0]-5000)/1800; v=(P[:,1]-4200)/3900
    return np.stack([u**i*v**j for i in range(n+1) for j in range(n+1-i)],1)
def fit(P,R):
    k=np.ones(len(P),bool)
    for _ in range(12):
        c=np.linalg.lstsq(basis(P[k]),R[k],rcond=None)[0]; e=np.linalg.norm(basis(P)@c-R,axis=1); k=e<max(3,2.5*np.median(e))
    return c,k,e
D=None
for rad,half,step in((30,160,150),(12,120,120)):
    P,Q=match(M,D,rad,half,step); c,k,e=fit(P,Q-(P@M[:,:2].T+M[:,2]))
    D=lambda x,y,c=c:(basis(np.float64([[x,y]]))@c)[0]
    print(len(P),'inl',k.sum(),'median',np.median(e).round(2),'p90',np.percentile(e,90).round(2))
# cross-check: half of the matching points for the fit, the others for checking
g=np.random.default_rng(0).permutation(len(P)); h=g[:len(g)//2]; t=g[len(g)//2:]; R=Q-(P@M[:,:2].T+M[:,2]); c2,_,_=fit(P[h],R[h]); e=np.linalg.norm(basis(P[t])@c2-R[t],axis=1); print('cross-check median',np.median(e).round(2),'p90',np.percentile(e,90).round(2))
# output in the coordinates of a, origin shifted; b left of the overlap with frozen correction
ox=int(-M[0,2])+60; oy=int(max(0,-(M@[b.shape[1],0,1])[1]))+20; W=ox+a.shape[1]; H=oy+a.shape[0]
Ai=np.linalg.inv(M[:,:2])
gy,gx=np.mgrid[0:H:16,0:W:16]; T=np.stack([gx.ravel()-ox,gy.ravel()-oy],1).astype(float)
X=(T-M[:,2])@Ai.T
for _ in range(5):
    Xc=np.stack([np.clip(X[:,0],P[k,0].min(),P[k,0].max()),np.clip(X[:,1],P[k,1].min(),P[k,1].max())],1)
    X=(T-M[:,2]-basis(Xc)@c)@Ai.T
mp=[cv2.resize(X[:,i].reshape(gx.shape).astype(np.float32),None,fx=16,fy=16,interpolation=cv2.INTER_LINEAR)[:H,:W] for i in(0,1)]
# resize works with cell centres: correct the offset of half a cell
mp=[mp[0]+7.5*np.float32(Ai[0,0]),mp[1]+7.5*np.float32(Ai[1,1])]
wb=cv2.remap(b,mp[0],mp[1],cv2.INTER_CUBIC); wa=np.zeros_like(wb); wa[oy:oy+a.shape[0],ox:]=a[:H-oy]
cv2.imwrite(S+'wa.png',wa,[1,1]) if 0 else None
cut=ox+int(np.median(Q[:,0])); out=wb.copy(); out[:,cut:]=wa[:,cut:]
# measure the residual error in the finished image after rectification
A,B=tr(wa),tr(wb); d=[]
for y in range(500,H-400,220):
    for x in range(ox+350,int(ox+Q[:,0].max())-150,220):
        t=B[y-110:y+110,x-110:x+110]
        if t.std()<12: continue
        r=cv2.matchTemplate(A[y-130:y+130,x-130:x+130],t,cv2.TM_CCOEFF_NORMED);_,v,_,l=cv2.minMaxLoc(r)
        if v>.6: d.append((l[0]-20,l[1]-20))
d=np.float64(d); print('final image',len(d),'mean',d.mean(0).round(2),'median |d|',np.median(np.hypot(*d.T)).round(2),'p90',np.percentile(np.hypot(*d.T),90).round(2))
cv2.imwrite(S+'bottom.png',out,[cv2.IMWRITE_PNG_COMPRESSION,1]); np.save(S+'cut.npy',[cut,ox,oy])
cv2.imwrite(S+'wa.jpg',wa,[1,97]); cv2.imwrite(S+'wb.jpg',wb,[1,97])
cv2.imwrite(S+'seam.jpg',np.vstack([out[y:y+300,cut-600:cut+600] for y in(1500,4500,7200)]))
cv2.imwrite(S+'st.jpg',cv2.resize(out,None,fx=1500/W,fy=1500/W,interpolation=cv2.INTER_AREA)); print(W,H,cut)
