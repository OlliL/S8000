import json,numpy as np,csv,itertools
from scipy.spatial import cKDTree
from collections import defaultdict,Counter
import os; S=os.environ['WDC_TMP'].rstrip('/')+'/'; W=os.path.abspath(os.path.dirname(os.path.abspath(__file__))+'/../..')+'/'
D=json.load(open(S+'nets_b.json')); HC=json.load(open(W+'netlist/image/manual_corrections.json'))
for v_ in HC['not_vias']: D['xy'].pop(v_,None)
D['xy'].update(HC['new_vias'])
names=list(D['xy']); xy=np.array([D['xy'][k] for k in names]); TP=cKDTree(xy); ix={n:i for i,n in enumerate(names)}
pre={k:v for k,v in json.load(open(S+'ends.json')).items()}; tips=json.load(open(S+'tips.json')); br=json.load(open(S+'br.json'))
import cv2
o=cv2.imread(S+'bottom.png'); gg=cv2.GaussianBlur(o[:,:,1],(0,0),1.5).astype(float); amb=[]
def run(q,p):          # darkest spot between track tip and edge of the solder joint: low = no track
    d=np.hypot(*(p-q)); n=(p-q)/max(d,1e-9); w=np.array([-n[1],n[0]]); L=np.arange(0,max(d-24,1),1.5); best=0
    for b in (-6,-3,0,3,6):       # allow slightly bent paths
        z=[max(gg[int(round(y)),int(round(x))] for x,y in ((q+n*a+w*(b*np.sin(np.pi*a/max(L[-1],1))+k)) for k in(-2,0,2))) for a in L]; best=max(best,min(z))
    return best
u=lambda v:v/max(1e-9,np.hypot(*v))
ends=defaultdict(dict); free=[]; short=[]
# a straight continuation (wire/scratch across the track) takes priority over a pad at the side
E_=[(k,s_,np.array(r[:2]),u(np.array(r[:2])-np.array(r[2:]))) for k,(a,a2,b,b2,n,ra,rb) in tips.items() if n>=60 and k[0]!='-' for s_,r in((0,ra),(1,rb))]
TE=cKDTree(np.array([e[2] for e in E_])); straight=set()
for i,j in TE.query_pairs(62):
    A,B=E_[i],E_[j]; e=B[2]-A[2]; g=np.hypot(*e)
    if A[0]==B[0] or g<4 or A[3]@B[3]>-.985 or min(A[3]@e,-(B[3]@e))<.97*g: continue
    if max(abs(A[3][0]*e[1]-A[3][1]*e[0]),abs(B[3][0]*e[1]-B[3][1]*e[0]))>6: continue
    if TP.query((A[2]+B[2])/2)[0]<26: continue          # pad parse on the track: real connection
    straight|={(A[0],A[1]),(B[0],B[1])}
print('straight continuations',len(straight)//2)
for k,(a,a2,b,b2,n,*_) in tips.items():
    if n<60:
        short.append((k,a,n)); continue
    if k[0]=='-': continue
    for s_,q,q2 in((0,a,a2),(1,b,b2)):
        q=np.array(q,float); d0=u(q-np.array(q2,float)); c=[]
        if (k,s_) in straight: free.append((k,q,d0)); continue
        for i in TP.query_ball_point(q,68):
            v=xy[i]-q; d=np.hypot(*v); cs=u(v)@d0
            if d<34 or cs>0: c.append((d*(1.6-.6*cs),names[i],round(d),cs))
        if not any(x[2]<34 or (x[3]>.3 and x[2]<=56) for x in c): c=[]
        if len(c)>1:
            c.sort(); r=[(run(q,xy[ix[x[1]]]),x) for x in c]; r.sort(key=lambda t:-t[0]); w0=r[0][1]
            if w0[1]!=c[0][1] or r[0][0]-r[1][0]<12: amb.append((k,[(x[1],x[2],round(v)) for v,x in r],c[0][1]))
            c=[w0] if r[0][0]-r[1][0]>=12 else [x for x in c if x[2]<34 or (x[3]>.3 and x[2]<=56)]
        if c: c.sort(); ends[k][c[0][1]]=('tip',c[0][2])
        elif n>45: free.append((k,q,d0))
F=np.array([f[1] for f in free]); cand=[]
for i,j in cKDTree(F).query_pairs(95):
    if free[i][0]==free[j][0]: continue
    g=np.hypot(*(F[j]-F[i])); v=u(F[j]-F[i]); di,dj=free[i][2],free[j][2]
    if di@dj>(-.3 if g<=30 else -.8): continue
    e=F[j]-F[i]; lat=abs(di[0]*e[1]-di[1]*e[0]); s=min(di@v,-(dj@v))
    if (g<=30 and lat<14) or (s>.93 and g<=75): cand.append((g+2*lat,i,j))
used=set(); gaps=[]
for g,i,j in sorted(cand):
    if i in used or j in used: continue
    used|={i,j}; gaps.append((free[i][0],free[j][0],round(float(g)),F[i].tolist()))
par={}
print('large gaps',[g[2:] for g in gaps if g[2]>40])
# manual corrections: find the track tip at the coordinate, replace the old assignment of this tip
SP=[(k,np.array(q,float)) for k,v in tips.items() if v[4]>=60 for q in(v[0],v[2])]; hand=[]
def tip_at(q):
    d,k,p=min((np.hypot(*(p-q)),k,p) for k,p in SP); assert d<30,('no tip at',q,k,d); return k,p
for q,z,why in HC['connections']:
    k,p=tip_at(q)
    for nm in list(ends[k]):
        if np.hypot(*(np.array(D['xy'][nm])-p))<70 and nm!=z: print('manual: detach',k,nm); del ends[k][nm]
    if isinstance(z,str): hand.append(('T'+k,z))
    else:
        k2,p2=tip_at(z)
        for nm in list(ends[k2]):
            if np.hypot(*(np.array(D['xy'][nm])-p2))<70: print('manual: detach',k2,nm); del ends[k2][nm]
        hand.append(('T'+k,'T'+k2)) 
def f(x):
    par.setdefault(x,x)
    while par[x]!=x: x=par[x]
    return x
for k,e in ends.items():
    for nm in e: par[f('T'+k)]=f(nm)
for a,b,*_ in gaps: par[f('T'+a)]=f('T'+b)
for a,b in br: par[f(a)]=f(b)
for a,b in hand: par[f(a)]=f(b)
G=defaultdict(list)
for x in list(par): G[f(x)].append(x)
nets=[]; dang=[]
for s in G.values():
    p=sorted(x for x in s if x[0] in'UV'); t=[x[1:] for x in s if x[0]=='T']
    if len(p)>1: nets.append((p,t))
    elif t and sum(tips[q][4] for q in t if q in tips)>60: dang.append((p,t))
print('gaps bridged',len(gaps),'free tips',len(free)-len(used),'nets',len(nets),'dangling',len(dang))
M={r['Pin']:r for r in csv.DictReader(open(W+'netlist/pins.csv'))}; ram={f'U{i}' for a in(70,80,89,99,109,119,129) for i in range(a,a+4)}
own=lambda p:M[p]['Status'] in('measured','measured, free')
good=0;bad=[]
for p,t in nets:
    q=[x for x in p if x[0]=='U']; e=[]
    for a,b in itertools.combinations(q,2):
        if not(own(a) or own(b)): continue
        if M[a]['Net'] and M[a]['Net']==M[b]['Net']: good+=1
        elif a.split('-')[0] in ram or b.split('-')[0] in ram or M[a]['Kind']==M[b]['Kind']=='pwr': pass
        else: e.append((a,b))
    if e: bad.append((p,t,len(e)))
print('ambiguous',len(amb),amb); print('short ones left out',len(short)); print('right',good,'wrong',sum(b[2] for b in bad))
for p,t,_ in bad: print('  ',' '.join(p)[:150],'|',[(k,{n:v for n,v in ends[k].items()}) for k in t][:6])
print('dangling, longest:',[(p,t[:3],[tips[q][0] for q in t if q in tips][:1],[tips[q][2] for q in t if q in tips][:1],[tips[q][4] for q in t if q in tips][:1]) for p,t in sorted(dang,key=lambda d:-sum(tips[q][4] for q in d[1] if q in tips))[:14]])
json.dump(dict(nets=nets,dang=dang,gaps=gaps,ends=ends),open(S+'joined.json','w'),default=str)
