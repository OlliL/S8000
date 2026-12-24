import cv2,numpy as np,time
t0=time.time()
import os; S=os.environ['WDC_TMP'].rstrip('/')+'/'; HERE=os.path.dirname(os.path.abspath(__file__))
a=cv2.imread(HERE+'/scans/Bottom_0001.jpeg'); b=cv2.rotate(cv2.imread(HERE+'/scans/Bottom_0002.jpeg'),cv2.ROTATE_180)
def tr(i):   # green tracks: G clearly above R
    i=cv2.GaussianBlur(i,(0,0),1.5).astype(np.int16); return np.clip((i[:,:,1]-i[:,:,2]-8)*6,0,255).astype(np.uint8)
ta,tb=tr(a),tr(b)
f=.125; sa,sb=[cv2.resize(x,None,fx=f,fy=f,interpolation=cv2.INTER_AREA) for x in(ta,tb)]
# coarse: look for cutouts of b (right half) in the whole of a
best=[]
for y in range(150,sb.shape[0]-250,120):
    for x in range(int(sb.shape[1]*.5),sb.shape[1]-170,60):
        t=sb[y:y+120,x:x+160]
        if t.std()<8: continue
        r=cv2.matchTemplate(sa,t,cv2.TM_CCOEFF_NORMED); _,v,_,l=cv2.minMaxLoc(r); best.append((v,x,y,l[0]-x,l[1]-y))
best.sort(reverse=True); print('coarse',[(round(v,2),*k) for v,*k in best[:8]])
d=np.array([k[3:] for k in best if k[0]>.5],float); med=np.median(d,0)/f; print('offset',med,'n',len(d))
M=np.array([[1,0,med[0]],[0,1,med[1]]],float)
for rad,half in((70,220),(30,160),(14,120)):
    P=[];Q=[];V=[]
    for y in range(400,b.shape[0]-400,200):
        for x in range(half+5,b.shape[1]-half-5,200):
            c=M@[x,y,1]; cx,cy=c.round().astype(int); h=half+rad
            if cx-h<0 or cy-h<0 or cx+h>=a.shape[1] or cy+h>=a.shape[0]: continue
            t=tb[y-half:y+half,x-half:x+half] if y-half>=0 and y+half<=b.shape[0] else None
            if t is None or t.std()<12: continue
            r=cv2.matchTemplate(ta[cy-h:cy+h,cx-h:cx+h],t,cv2.TM_CCOEFF_NORMED); _,v,_,l=cv2.minMaxLoc(r)
            if v>.6: P.append((x,y));Q.append((cx-rad+l[0],cy-rad+l[1]));V.append(v)
    P=np.float32(P);Q=np.float32(Q); M,k=cv2.estimateAffine2D(P,Q,ransacReprojThreshold=6); k=k.ravel()>0
    e=np.linalg.norm(P@M[:,:2].T+M[:,2]-Q,axis=1)
    print('tiles',len(P),'inl',k.sum(),'median',np.median(e).round(2),'p95',np.percentile(e,95).round(2),'max',e.max().round(1),'korr',np.median(V).round(2))
A=M[:,:2]; print('scales',np.linalg.svd(A)[1].round(5),'rotation',np.degrees(np.arctan2(A[1,0],A[0,0])).round(3)); print('overlap x in a',Q[:,0].min(),Q[:,0].max())
ox=int(np.ceil(max(0,-M[0,2]+50))); oy=int(max(0,np.ceil(-min(M[1,2],(A@[b.shape[1],0]+M[:,2])[1])))); W=ox+a.shape[1]; H=oy+a.shape[0]
T=M.copy();T[:,2]+=(ox,oy); out=cv2.warpAffine(b,T,(W,H),flags=cv2.INTER_CUBIC)
cut=int((Q[:,0].min()+Q[:,0].max())/2); out[oy:,ox+cut:]=a[:,cut:]
np.save(S+'M.npy',M); cv2.imwrite(S+'bottom_stitched.png',out,[cv2.IMWRITE_PNG_COMPRESSION,1])
s=1500/W; cv2.imwrite(S+'st.jpg',cv2.resize(out,None,fx=s,fy=s,interpolation=cv2.INTER_AREA))
cv2.imwrite(S+'seam.jpg',np.vstack([out[oy+y:oy+y+300,ox+cut-600:ox+cut+600] for y in(1300,4100,6800)]))
print('seam',cut,W,H,round(time.time()-t0),'s')
