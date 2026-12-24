"""Reads filled-in groups (read only) and assigns the finds to the clips: python planning/evaluate.py 1 [2 ...]"""
import csv,json,re,sys
from paths import *
V=json.load(open('planning/guesses.json')); R={r['Group']:r for r in csv.DictReader(open('measuring_list_2_groups.csv'))}
def parse(t):
    out=[]; u=None
    for w in re.split(r'[\s,;]+',t.upper().strip()):
        m=re.fullmatch(r'((?:U|P|RN|E|R|TP|C)\d*)-(\w+)',w)
        if m: u=m[1]; out.append(w)
        elif re.fullmatch(r'\d+',w) and u: out.append(f'{u}-{w}')
        elif w: out.append('?'+w)
    return out
fn=lambda p:f"{p}[{P[p]['Type']} {P[p]['Name']}/{P[p]['Kind']}]" if p in P else p
for n in sys.argv[1:]:
    r=R[n]; clips=r['Clips'].split(); expected=set(r['Expected'].split()); finds=parse(r['Also found']); s=set(finds)
    print(f'== group {n}: found {len(finds)}, expected {len(expected)}, of these found {len(expected&s)}')
    print('twice',{x for x in finds if finds.count(x)>1},'unreadable/unknown',[x for x in finds if x[0]=='?' or (x[0]=='U' and x not in P)],'already measured',[(x,P[x]['Status'],P[x]['Net']) for x in s if x in P and x not in off])
    print('expected, not found:',[fn(x) for x in sorted(expected-s,key=key)])
    for k in clips:
        g=set(cl[f(k)])-{k}; v=sorted(((q,[x for x in (Z if k in A else A)]) for q,A,Z in V if k in A or k in Z),key=lambda t:-t[0])
        print(' ',fn(k),'| hint found:',[fn(x)+'/'+''.join(sorted(hints.get(frozenset((k,x)),''))) for x in sorted(g&s,key=key)],'missing:',sorted(g-s,key=key),'| guess found:',[(round(q,2),[x for x in z if x in s]) for q,z in v if set(z)&s])
    extra_finds={x for x in s if x not in expected and x in P}; print('additional finds:'); [print('  ',fn(x),'group according to hint:',[y for y in cl[f(x)] if y!=x] if x in off else '') for x in sorted(extra_finds,key=key)]; print('not U:',[x for x in finds if x[0]!='U'])
