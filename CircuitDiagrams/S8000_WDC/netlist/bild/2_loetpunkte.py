import cv2,numpy as np,csv,json
import os; S=os.environ['WDC_TMP'].rstrip('/')+'/'
o=cv2.imread(S+'bottom.png'); g=cv2.GaussianBlur(o,(0,0),2).astype(np.int16)
B,G,R=g[:,:,0],g[:,:,1],g[:,:,2]
m=((R>62)&(G-R<17)).astype(np.uint8)
el=lambda d:cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(d,d))
m=cv2.morphologyEx(m,cv2.MORPH_OPEN,el(15)); m=cv2.morphologyEx(m,cv2.MORPH_CLOSE,el(13))
n,l,st,c=cv2.connectedComponentsWithStats(m)
P=[(c[k][0],c[k][1],*st[k][2:5]) for k in range(1,n) if 250<st[k][4]<4500 and st[k][2]<85 and st[k][3]<85]

dt=cv2.distanceTransform(m,cv2.DIST_L2,5)          # verschmolzene Loetpunkte einzeln trennen
for k in range(1,n):
    x,y,w,h,a=st[k]
    if not((w>=60 or h>=60) and a<60000 and w<900): continue
    z=dt[y:y+h,x:x+w]*(l[y:y+h,x:x+w]==k); pk=(z==cv2.dilate(z,np.ones((41,41))))&(z>13)
    q,_,_,cc=cv2.connectedComponentsWithStats(pk.astype(np.uint8))
    if q>2 or w>=85 or h>=85:
        P=[p for p in P if not(p[0]>=x and p[0]<x+w and p[1]>=y and p[1]<y+h and p[4]==a)]
        P+=[(c0+x,c1+y,46,46,1600) for c0,c1 in cc[1:]]
P=np.array(P); print('Flecken',len(P)); np.save(S+'pads2.npy',P)
# IC-Mitten aus dem Uebersichtsbild der Vorderseite (1400 px breit)
rows={}
def add(us,xs,y):
    for u,x in zip(us,xs): rows[u]=(x,y)
C=[88,231,373,515,642,761,877,993,1111,1236]
add([1,2,3,4,5,6,7,8],[231,500,632,760,873,988,1108,1236],41)
add([9,10,11,12,13,14,15],[88,231,758,875,988,1106,1236],103)
add([16,17,20,21,22,23,24],[88,231,760,877,988,1104,1226],162); add([18,19],[407,597],118)
add([25,26,27,28,29,30,31,32,33],[88,231,406,597,760,875,988,1104,1236],223)
add([34,35,36,37,38,39,40],[88,231,760,875,993,1104,1227],284)
add([41,42,43,45,46,47,48,49],[88,231,368,760,877,990,1110,1227],344); rows[44]=(600,322)
add(range(50,60),C,411); add(range(60,70),C,477); add(range(70,80),C,543)
add([80,81,82,83,84,85,86,87,88],[88,231,373,515,635,877,994,1112,1236],609)
for a,y in((89,676),(99,743),(109,809),(119,876),(129,943)): add(range(a,a+10),C,y)
add([139,140,141,142],[207,466,688,987],1040)
np_={}
for r in csv.DictReader(open('/home/olivleh1/git/S8000/CircuitDiagrams/S8000_WDC/netlist/pins.csv')):
    u,p=r['Pin'][1:].split('-'); np_[int(u)]=max(np_.get(int(u),0),int(p))
wide={18,19,27,28,44,139,140,141,142}
assert set(rows)==set(np_),set(rows)^set(np_)
def lat(u):   # Rueckseite: Pin 1 links oben, 1..n/2 nach rechts, Gegenreihe darunter
    n=np_[u];h=n//2;w=(6 if u in wide else 3)*80
    a=[((i-(h-1)/2)*80,-w/2) for i in range(h)]
    return np.array(a+[(x,w/2) for x,_ in a[::-1]])
from scipy.spatial import cKDTree
xy=P[:,:2]; T=cKDTree(xy); U=sorted(rows); F=np.array([rows[u] for u in U],float)
k=6.461; X=np.stack([F[:,0]*k,-F[:,1]*k],1)
# globaler Startversatz: Abstimmung ueber alle ICs
best=None
for dx in range(150,330,15):
    for dy in range(7880,8090,15):
        s=sum((T.query(lat(u)+X[i]+(dx,dy),distance_upper_bound=26)[0]<26).sum() for i,u in enumerate(U) if i%3==0)
        if best is None or s>best[0]: best=(s,dx,dy)
print('Start',best,'von',sum(len(lat(u)) for i,u in enumerate(U) if i%3==0))
A=np.array([[1,0],[0,1],best[1:]],float); res={}
for it,rad in enumerate((70,45,30)):
    H=np.c_[X,np.ones(len(X))]; pr=H@A; ctr=[];ok=[]
    for i,u in enumerate(U):
        L=lat(u); b=(-1,)
        for dx in range(-rad,rad+1,6):
            for dy in range(-rad,rad+1,6):
                d,j=T.query(L+pr[i]+(dx,dy),distance_upper_bound=20); q=d<20
                s=q.sum()-d[q].sum()/60
                if s>b[0]: b=(s,dx,dy,q,j)
        _,dx,dy,q,j=b; c=pr[i]+(dx,dy)
        if q.sum()>2: c=c+(xy[j[q]]-(L[q]+c)).mean(0)
        ctr.append(c); ok.append(q.mean()); res[u]=(c,q.mean())
    ctr=np.array(ctr); ok=np.array(ok); g2=ok>.8
    A=np.linalg.lstsq(H[g2],ctr[g2],rcond=None)[0]; print(it,'gute ICs',g2.sum(),'Restabw.',np.abs(H[g2]@A-ctr[g2]).max(0).round())
# Eckiger Pin 1: Fuellgrad der umschliessenden Box
def sq(p):
    d,j=T.query(p); return P[j,4]/(P[j,2]*P[j,3]) if d<25 else np.nan
bad=[(u,round(res[u][1],2)) for u in U if res[u][1]<.9]; print('unter 90%:',bad)
pins={}
for u in U:
    L=lat(u)+res[u][0]
    for i,p in enumerate(L): pins[f'U{u}-{i+1}']=[float(p[0]),float(p[1])]
json.dump(pins,open(S+'pins_xy.json','w'))
v=o.copy()
for p in P: cv2.circle(v,(int(p[0]),int(p[1])),10,(0,0,255),2)
for nme,(x,y) in pins.items():
    one=nme.endswith('-1'); cv2.circle(v,(int(x),int(y)),30,(0,255,255) if one else (255,160,0),3)
    if one: cv2.putText(v,nme[:-2],(int(x)-20,int(y)+130),0,1.8,(0,255,255),4)
s=.22; cv2.imwrite(S+'ov.jpg',cv2.resize(v,None,fx=s,fy=s,interpolation=cv2.INTER_AREA)); cv2.imwrite(S+'ovc.jpg',cv2.resize(v[3900:5100,5600:7200],None,fx=.8,fy=.8))
