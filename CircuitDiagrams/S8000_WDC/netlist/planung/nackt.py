from pred import *
seen={x for e in B['ends'].values() for x in e}|{x for p,_ in B['nets'] for x in p}|{x for e in T['ends'].values() for x in e}|topv
rail={r[0].strip() for r in csv.reader(open('../connections.csv')) if r and any(c.strip() in('GND','5V+') for c in r[2:])}
def rl(p): return p in rail or any(x in rail for x in nets.get(P[p]['Netz'],[]))
if __name__=='__main__':
    t=defaultdict(Counter)
    for p,r in P.items():
        if p not in rows or r['Art'] in('pwr','nc') or p.split('-')[0] in ram: continue
        k='GND/5V' if rl(p) else 'frei' if r['Status']=='gemessen, frei' else 'Signal'
        t[(r['Art'],'nackt' if p not in seen else 'mit Bahn')][k]+=1
    for k,v in sorted(t.items()): print(k,dict(v))
    n=[p for p in off if p not in seen and p.split('-')[0] not in ram]; print('offen nackt',len(n),Counter(P[p]['Art'] for p in n)); 
    e=[p for p in n if len(cl[f(p)])==1]; print('davon ohne jeden Hinweis',len(e),Counter(P[p]['Art'] for p in e))
    print('mit Partner-Vermutung', sum(1 for p in e if any(p in A+Z and q>.2 for q,A,Z in json.load(open(S+'verm.json')))))
