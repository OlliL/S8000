import json,math,heapq,sys,numpy as np
from collections import defaultdict,Counter
sys.path.insert(0,'.'); from ana import *
S='planning/'
B=json.load(open(S+'joined.json')); T=json.load(open(S+'tjoined.json')); H=json.load(open('image/manual_corrections.json')); XY=json.load(open('image/connections.json'))['pads']
# --- fragments: everything visibly connected
g={}
def F(x):
    g.setdefault(x,x)
    while g[x]!=x: x=g[x]
    return x
for p,_ in B['nets']:
    for x in p: g[F(x)]=F(p[0])
topv=set()
for p,t in T['ramn']:
    n=p+['T'+k for k in t]
    for x in n: g[F(x)]=F(n[0])
    topv|={x for x in p if t}
for a,b in (('U54-9','U140-23'),('U44-18','U54-8')): g[F(a)]=F(b)
for x in XY: F(x)
# free tips on the front
tips=[('T'+k,q,d) for k,q,d,n in T['free_ends']]
for a,b,art,ic,p,q in T['gaps']:
    if art=='under IC': s=1 if q[1]>p[1] else -1; tips+= [('T'+a,p,[0,s]),('T'+b,q,[0,-s])]
box={}
for p,(x,y) in XY.items():
    if p[0]=='U': u=p.split('-')[0]; b=box.setdefault(u,[9e9,9e9,0,0]); b[0]=min(b[0],x);b[1]=min(b[1],y);b[2]=max(b[2],x);b[3]=max(b[3],y)
# --- candidates per IC
ent=defaultdict(list)     # IC -> (fragment, kind, x, y, side)
for k,q,d in tips:
    if abs(d[1])<.7: continue
    for u,(x0,y0,x1,y1) in box.items():
        if u in ram or not x0-60<q[0]<x1+60: continue
        if abs(q[1]-y0)<85 and d[1]>0: ent[u].append((k,'tip',q[0],y0,0))
        elif abs(q[1]-y1)<85 and d[1]<0: ent[u].append((k,'tip',q[0],y1,1))
for v,(x,y) in XY.items():
    if v[0]=='V' and v not in topv:
        for u,(x0,y0,x1,y1) in box.items():
            if x0-40<x<x1+40 and y0+20<y<y1-20 and u not in ram: ent[u].append((v,'via',x,y,2))
for p,(x,y) in XY.items():
    if p[0]=='U':
        u=p.split('-')[0]
        if u not in ram and p not in topv: ent[u].append((p,'pin',x,y,int(y>(box[u][1]+box[u][3])/2)))
# known nets
known_nets=defaultdict(set)
for n in complete:
    for p in nets[n]:
        if p in g: known_nets[F(p)].add(n)
for p in g:
    if p[0]=='U' and p in P and P[p]['Kind']=='pwr': known_nets[F(p)].add('PWR')
def typ(a,b):
    t='-'.join(sorted((a[1],b[1]))); dx=abs(a[2]-b[2]); 
    if t=='pin-pin': return None
    side='' if 2 in(a[4],b[4]) else ('G' if a[4]!=b[4] else 'S')
    if t=='pin-tip' and dx<28: return None
    b_=next((i for i,l in enumerate((14,30,50,90,130,200)) if dx<l),None)
    if b_ is None: return None
    sg=''
    if side=='G' and dx>=14:
        lo,hi=(a,b) if a[4]==0 else (b,a); sg='+' if hi[2]>lo[2] else '-'
        if t=='pin-tip': sg+=('p0' if (a if a[1]=='pin' else b)[4]==0 else 'p1')
    return f'{t}{side}{b_}{sg}'
E=[]; 
for u,L in ent.items():
    for i in range(len(L)):
        for j in range(i):
            t=typ(L[i],L[j]); a,b=F(L[i][0]),F(L[j][0])
            if t and a!=b: E.append((t,a,b,u,L[i][0],L[j][0]))
# calibration: both ends known
st=defaultdict(lambda:[0,0])
for t,a,b,*_ in E:
    if known_nets[a] and known_nets[b]: st[t][not(known_nets[a]&known_nets[b])]+=1
if __name__=='__main__':
    print('tips',len(tips),'candidate edges',len(E)); 
    for t in sorted(st,key=lambda t:-st[t][0]/sum(st[t])): 
        if sum(st[t])>4: print(t,st[t],round(st[t][0]/sum(st[t]),2),end=' | ')
    # how many open groups still have a straight partner?
    print(); print('unknown fragments with open pins',len({F(p) for p in off if p in g and not known_nets[F(p)]}),'anonymous',len({F(x) for x in g}-{F(p) for p in g if p[0]=='U'}))

    # per IC column: does the rule hold everywhere?
    by=defaultdict(lambda:[0,0])
    for t,a,b,u,*_ in E:
        if t.startswith('pin-tipG2') and known_nets[a] and known_nets[b]: by[(t[9:],P[u+'-1']['Type'])][not(known_nets[a]&known_nets[b])]+=1
    print({k:v for k,v in by.items() if sum(v)>2})
