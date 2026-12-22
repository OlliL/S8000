from pred import *
W0={'tip-tipG0':.55,'tip-tipG1+':.15,'tip-tipG1-':.15,'tip-via0':.5,'pin-tipG2+p0':.35,'pin-tipG2-p1':.42,'pin-tipG2+p1':.32,'pin-tipG2-p0':.25,'pin-via0':.12,'tip-tipG2+':.08,'tip-tipG2-':.08,'tip-tipG3-':.1,'tip-via1':.1,'via-via0':.1,'pin-via1':.05,'tip-via2':.06,'tip-tipS2':.05}
offg=defaultdict(set)
for p in off: 
    if p in g: offg[F(p)].add(p)
G=defaultdict(dict); 
for t,a,b,u,x,y in E:
    w=W0.get(t,0)
    if w and not(bek[a] and bek[b] and not bek[a]&bek[b]): G[a][b]=G[b][a]=max(w,G[a].get(b,0))
# je Bruchstueck: konkurrierende Kandidaten teilen sich die Wahrscheinlichkeit
nrm={a:max(1,sum(d.values())) for a,d in G.items()}
def reach(s,test=False,mn=.04):
    best={s:1.}; h=[(-1.,s,0)]; out={}
    while h:
        p,a,n=heapq.heappop(h); p=-p
        if p<best.get(a,0): continue
        if a!=s and (bek[a] or offg[a]): out[a]=p; continue       # Netz mit Pins erreicht: Kette endet
        if n>=6: continue
        for b,w in G[a].items():
            q=p*w/max(nrm[a],nrm[b])**.5
            if q>mn and q>best.get(b,0): best[b]=q; heapq.heappush(h,(-q,b,n+1))
    return out
if __name__=='__main__':
    # Pruefung: bekannte -> bekannte Bruchstuecke; dabei bekannte Widersprueche NICHT vorab entfernen
    G2=G; GG=defaultdict(dict)
    for t,a,b,u,x,y in E:
        w=W0.get(t,0)
        if w: GG[a][b]=GG[b][a]=max(w,GG[a].get(b,0))
    G=GG; nrm={a:max(1,sum(d.values())) for a,d in G.items()}; bn=defaultdict(lambda:[0,0])
    for a in list(G):
        if bek[a] and 'PWR' not in bek[a]:
            for b,p in reach(a,mn=.03).items():
                if bek[b]: bn[min(5,int(p*10))][not(bek[a]&bek[b])]+=1
    print('Eichung (geschaetzt -> tatsaechlich):',{f'{k/10:.1f}':(v,round(v[0]/sum(v),2)) for k,v in sorted(bn.items())})
    G=G2; nrm={a:max(1,sum(d.values())) for a,d in G.items()}
    C=defaultdict(float); art=lambda p:P[p]['Art']
    for a in [k for k in offg if offg[k]]:
        if bek[a]: continue
        for b,p in reach(a).items():
            if bek[b] or not offg[b]: continue
            ga,gb=f(min(offg[a])),f(min(offg[b]))
            if ga!=gb: C[tuple(sorted((ga,gb)))]=max(C[tuple(sorted((ga,gb)))],p)
    R=[]
    for (a,b),p in C.items():
        A,Z=cl[a],cl[b]
        if any(frozenset((x,y)) in neg for x in A for y in Z): continue
        oa,ob=[any(art(x)=='out' for x in c) for c in(A,Z)]
        if oa and ob: continue
        if oa!=ob: p*=1.4
        R.append((min(p,.95),A,Z))
    R.sort(key=lambda r:-r[0]); print('Vermutungen',len(R),'erwartete Treffer',round(sum(r[0] for r in R),1),[sum(r[0]>t for r in R) for t in(.4,.3,.2,.1)])
    lbl=lambda c:' '.join(f"{p}({P[p]['Typ']} {P[p]['Name']})" for p in c[:4])
    for p,A,Z in R[:60]: print(round(p,2),lbl(A),' <-> ',lbl(Z))
    json.dump([(p,A,Z) for p,A,Z in R],open(S+'verm.json','w'))
