import cv2,numpy as np,json,csv,itertools,sys
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import breadth_first_order
from scipy.spatial import cKDTree
from collections import defaultdict,Counter
from multiprocessing import Pool
import os; S=os.environ['WDC_TMP'].rstrip('/')+'/'; W=os.path.abspath(os.path.dirname(os.path.abspath(__file__))+'/../..')+'/'
TH=int(sys.argv[1]) if len(sys.argv)>1 else 95
D=json.load(open(S+'nets_b.json'))['xy']; names=list(D); xy=np.array([D[k] for k in names]); TP=cKDTree(xy)
def way(m,x,y):
    h,w=m.shape; idx=-np.ones((h+1,w+2),int); idx[:h,1:w+1][m]=np.arange(m.sum()); I=[];J=[]
    for dy,dx in((0,1),(1,-1),(1,0),(1,1)):
        A=idx[:h,1:w+1]; B=idx[dy:h+dy,1+dx:w+1+dx]; q=(A>=0)&(B>=0); I.append(A[q]);J.append(B[q])
    I=np.concatenate(I);J=np.concatenate(J); g=coo_matrix((np.ones(len(I)),(I,J)),(m.sum(),)*2).tocsr(); yx=np.argwhere(m)
    a0=breadth_first_order(g,0,False,False)[-1]; o1,p1=breadth_first_order(g,a0,False,True); path=[o1[-1]]
    while path[-1]!=a0 and p1[path[-1]]>=0: path.append(p1[path[-1]])
    return yx[path][:,::-1]+(x,y)
def off(m,P,x,y):
    z=np.ones(m.shape,np.uint8); z[P[:,1]-y,P[:,0]-x]=0; return (cv2.distanceTransform(z,cv2.DIST_L2,3)*m>15).sum()
def desc(P):
    n=len(P); c=lambda a,b:P[a:b].mean(0).tolist()
    return [c(0,8),c(min(24,n-1),min(34,n)),c(max(0,n-8),n),c(max(0,n-34),max(1,n-24)),n]
def comp(a):
    k,m,x,y=a; P=way(m,x,y)
    if off(m,P,x,y)<200: return [(str(k),desc(P))]
    for e in(3,5,7):
        mm=cv2.morphologyEx(np.pad(m.astype(np.uint8),9),cv2.MORPH_OPEN,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(e,e)))[9:-9,9:-9]
        nn,ll,ss,_=cv2.connectedComponentsWithStats(mm,connectivity=4); Q=[ll==q for q in range(1,nn) if ss[q,4]>200]; R=[way(z,x,y) for z in Q]
        if all(off(z,p,x,y)<200 for z,p in zip(Q,R)): return [(f'{k}.{i}',desc(p)) for i,p in enumerate(R)]
    return [(f'-{k}.{i}',desc(p)) for i,p in enumerate(R)]
if __name__=='__main__':
    e=np.load(S+'evmax_r.npy'); t=cv2.morphologyEx((e>TH).astype(np.uint8),cv2.MORPH_CLOSE,np.ones((3,3),np.uint8)); t[:720]=0;t[8120:]=0;t[:,:330]=0;t[:,8980:]=0
    n,l,st,_=cv2.connectedComponentsWithStats(t,connectivity=8); J=[]
    for k in range(1,n):
        x,y,w,h,a=st[k]
        if a<260 or max(w,h)<38: continue
        m=l[y:y+h,x:x+w]==k
        if np.percentile(e[y:y+h,x:x+w][m],75)<150: continue
        J.append((k,m,x,y))
    with Pool(4) as p: R=[r for q in p.imap(comp,J,chunksize=20) for r in q]
    np.save(S+'tlab.npy',l.astype(np.int32)); json.dump(dict(R),open(S+'ttips.json','w'))
    print('track pieces',len(J),'after separation',len(R),'merged, unresolved',len({k.split('.')[0] for k,_ in R if k[0]=='-'}),'total length',sum(r[4] for _,r in R))
