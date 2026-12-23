"""Liest ausgefuellte Gruppen (nur lesend) und ordnet Funde den Klemmen zu: python planung/auswerten.py 1 [2 ...]"""
import csv,json,re,sys
from paths import *
V=json.load(open('planung/verm.json')); R={r['Gruppe']:r for r in csv.DictReader(open('messliste_2_gruppen.csv'))}
def lies(t):
    out=[]; u=None
    for w in re.split(r'[\s,;]+',t.upper().strip()):
        m=re.fullmatch(r'((?:U|P|RN|E|R|TP|C)\d*)-(\w+)',w)
        if m: u=m[1]; out.append(w)
        elif re.fullmatch(r'\d+',w) and u: out.append(f'{u}-{w}')
        elif w: out.append('?'+w)
    return out
fn=lambda p:f"{p}[{P[p]['Typ']} {P[p]['Name']}/{P[p]['Art']}]" if p in P else p
for n in sys.argv[1:]:
    r=R[n]; kl=r['Klemmen'].split(); erw=set(r['Erwartet'].split()); fu=lies(r['Zusaetzlich gefunden']); s=set(fu)
    print(f'== Gruppe {n}: gefunden {len(fu)}, erwartet {len(erw)}, davon gefunden {len(erw&s)}')
    print('doppelt',{x for x in fu if fu.count(x)>1},'unlesbar/unbekannt',[x for x in fu if x[0]=='?' or (x[0]=='U' and x not in P)],'schon fertig gemessen',[(x,P[x]['Status'],P[x]['Netz']) for x in s if x in P and x not in off])
    print('Erwartet, nicht gefunden:',[fn(x) for x in sorted(erw-s,key=key)])
    for k in kl:
        g=set(cl[f(k)])-{k}; v=sorted(((q,[x for x in (Z if k in A else A)]) for q,A,Z in V if k in A or k in Z),key=lambda t:-t[0])
        print(' ',fn(k),'| Hinweis gefunden:',[fn(x)+'/'+''.join(sorted(hin.get(frozenset((k,x)),''))) for x in sorted(g&s,key=key)],'fehlt:',sorted(g-s,key=key),'| Vermutung gefunden:',[(round(q,2),[x for x in z if x in s]) for q,z in v if set(z)&s])
    ohne={x for x in s if x not in erw and x in P}; print('Zusaetzliche Funde:'); [print('  ',fn(x),'Gruppe laut Hinweis:',[y for y in cl[f(x)] if y!=x] if x in off else '') for x in sorted(ohne,key=key)]; print('Nicht-U:',[x for x in fu if x[0]!='U'])
