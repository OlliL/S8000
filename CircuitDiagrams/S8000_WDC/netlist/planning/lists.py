from bare import *
V=json.load(open(S+'guesses.json')); art=lambda p:P[p]['Kind']; U=lambda p:p.split('-')[0]
fn=lambda p:f"{P[p]['Type']} {P[p]['Name']}"
gid={p:f(p) for p in off}; part=defaultdict(list)
for q,A,Z in V: part[gid[A[0]]].append((q,gid[Z[0]])); part[gid[Z[0]]].append((q,gid[A[0]]))
rank={'out':0,'tri':1,'oc':1,'io':2,'in':3}
def start(c):
    c=[p for p in c if U(p) not in ram] or c; return min(c,key=lambda p:(rank.get(art(p),4),p not in seen,key(p)))
def value(i,gone):
    c=[p for p in cl[i]]
    if all(U(p) in ram for p in c): return 0
    has_out=any(art(p) in('out','tri','oc') for p in c); has_in=any(art(p) in('in','io') for p in c); visible=any(p in seen for p in c)
    w=len(c) if len(c)>1 else 0
    w+=sum(q*min(len(cl[j]),4) for q,j in part[i] if j not in gone)
    if visible and not(has_out and has_in): w+=1.2          # track exists, other end is certainly missing
    if not visible and len(c)==1: w*=.5
    return w
N=60; gone=set(); choice=[]
while len(choice)<N:
    i=max((i for i in cl if i not in gone),key=lambda i:(value(i,gone),key(cl[i][0]))); v=value(i,gone); choice.append((i,v)); gone.add(i)
    gone|={j for q,j in part[i] if q>=.4}
rows2=[]
for i,v in choice:
    s=start(cl[i]); rest=sorted((p for p in cl[i] if p!=s),key=key); g=[]
    for q,j in sorted(part[i],reverse=True):
        if q>=.12 and len(g)<4: g.append(f"{start(cl[j])} ({q*100:.0f}%)")
    qual={p:''.join(sorted({x for r in cl[i] if r!=p for x in hints.get(frozenset((p,r)),())})) for p in rest}
    rows2.append([s,fn(s),' '.join(rest),' '.join(g),'','',v,i])
rows2.sort(key=lambda r:key(r[0]))
nk=[p for p in off if p not in seen and U(p) not in ram and art(p)=='in' and len(cl[f(p)])==1 and not any(p in r[2].split() or p==r[0] for r in rows2)]
def worthwhile(p):      # only kinds of pins that are (or may be) hard-wired on this board
    n,t=P[p]['Name'],P[p]['Type']
    if any(isinstance(h,str) and h.startswith('PWR') for h in hints[p]): return True
    if t in('74166','2521','9401'): return not n.startswith('CLK') or n=='CLK_INH'
    if t=='7474': return not n.startswith('CLK')
    if t=='74164': return n in('A','B','/CLR')
    return bool(re.match(r'/(PR|CLR|MR|OE|E|\dG|G|BUSRQ|NMI|WAIT|INT)|E\d?$|IEI|DIR|SER|\dG',n))
nk=[p for p in nk if worthwhile(p)]
rows1=[]; by=defaultdict(list); [by[U(p)].append(p) for p in nk]
for u in sorted(by,key=key):
    alt=[f"{p}={h[4:]}" for p in by[u] for h in hints[p] if isinstance(h,str) and h.startswith('PWR')]
    rows1.append([u,P[by[u][0]]['Type'],' '.join(p.split('-')[1] for p in sorted(by[u],key=key)),' '.join(alt)])
hd=lambda n:csv.writer(open(n,'w',newline=''),lineterminator='\n')
w=hd('measuring_list_1_supply.csv'); w.writerow(['IC','Type','Pins','Old schematic says','To GND (pins)','To +5V (pins)','Note']); [w.writerow(r+['','','']) for r in rows1]
w=hd('measuring_list_2_nets.csv'); w.writerow(['Nr','Start pin','Function','Expected','Check first','Result','Note']); [w.writerow([n,*r[:6]]) for n,r in enumerate(rows2,1)]
n2={p for r in rows2 for p in [r[0]]+r[2].split()}
print('part 1:',len(nk),'pins in',len(rows1),'ICs; part 2:',len(rows2),'starts, cover',len(n2),'open pins, expected in addition',round(sum(q*len(cl[j]) for i,_ in choice for q,j in part[i] if j not in{x for x,_ in choice}),0),'| rest unresolved without RAM',len([p for p in off if U(p) not in ram and p not in n2 and p not in nk]))
