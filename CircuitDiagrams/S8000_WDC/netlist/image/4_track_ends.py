import cv2,numpy as np,json,csv,itertools,sys
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import breadth_first_order,dijkstra
from scipy.spatial import cKDTree
from collections import defaultdict,Counter
import os; S=os.environ['WDC_TMP'].rstrip('/')+'/'; W=os.path.abspath(os.path.dirname(os.path.abspath(__file__))+'/../..')+'/'
l=np.load(S+'lab.npy'); D=json.load(open(S+'nets_b.json')); names=list(D['xy']); xy=np.array([D['xy'][k] for k in names]); TP=cKDTree(xy)
st=json.load(open(S+'st.json')); pre={int(k):v for k,v in json.load(open(S+'ends.json')).items()}; H,Wd=l.shape

def way(m,x,y):
    h,w=m.shape; idx=-np.ones((h+1,w+2),int); idx[:h,1:w+1][m]=np.arange(m.sum()); I=[];J=[]
    for dy,dx in((0,1),(1,-1),(1,0),(1,1)):
        A=idx[:h,1:w+1]; B=idx[dy:h+dy,1+dx:w+1+dx]; q=(A>=0)&(B>=0); I.append(A[q]);J.append(B[q])
    I=np.concatenate(I);J=np.concatenate(J); g=coo_matrix((np.ones(len(I)),(I,J)),(m.sum(),)*2).tocsr(); yx=np.argwhere(m)
    a0=breadth_first_order(g,0,False,False)[-1]; o1,p1=breadth_first_order(g,a0,False,True); path=[o1[-1]]
    while path[-1]!=a0 and p1[path[-1]]>=0: path.append(p1[path[-1]])
    return yx[path][:,::-1]+(x,y)
def off(m,P,x,y):
    z=np.ones(m.shape,np.uint8); z[P[:,1]-y,P[:,0]-x]=0; return cv2.distanceTransform(z,cv2.DIST_L2,3)*m
tips={}; fused=[]; nid=1000000
def ri(P):          # centre and direction of the track just before the tip, without the frayed end
    n=len(P); A=P[min(4,n-1):min(14,n)].mean(0) if n>4 else P[0]; B=P[min(26,n-1):min(38,n)].mean(0) if n>26 else P[-1]; return [float(v) for v in (*A,*B)]
def put(k,P): tips[k]=(P[0],P[min(30,len(P)-1)],P[-1],P[max(0,len(P)-31)],len(P),ri(P),ri(P[::-1]))
for k,(x,y,w,h,a) in ((int(k),v) for k,v in st.items()):
    if x<400 or x+w>8930 or y<760 or y+h>8080 or a>200000: continue
    m=l[y:y+h,x:x+w]==k; P=way(m,x,y); d=off(m,P,x,y)
    if (d>16).sum()<250: put(k,P); continue
    done=False
    for e in (3,5,7):                      # remove thin connecting webs
        mm=cv2.morphologyEx(np.pad(m.astype(np.uint8),9),cv2.MORPH_OPEN,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(e,e)))[9:-9,9:-9]
        nn,ll,ss,_=cv2.connectedComponentsWithStats(mm,connectivity=4); big=[q for q in range(1,nn) if ss[q,4]>200]
        Q=[(way(ll==q,x,y),ll==q) for q in big]
        if all((off(z,p,x,y)>16).sum()<250 for p,z in Q): done=True; break
    fused.append((k,done,e,len(Q)))
    for p,_ in Q: nid+=1; put(nid if done else -nid,p)
json.dump({k:[(q if isinstance(q,list) else list(map(int,q))) if hasattr(q,'__len__') else int(q) for q in v] for k,v in tips.items()},open(S+'tips.json','w'))
print('tracks',len(tips),'merged/branched:',fused)
