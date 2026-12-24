"""After taking over a group (run netdb.py first): rewrite the sweep list, remove finished pins from
groups that are still empty, update the numbers in TODO.md."""
import os,sys
from ana import *
if os.path.exists('.~lock.measuring_list_2_groups.csv#') or os.path.exists('.~lock.measuring_list_2_sweep.csv#'): sys.exit('measuring list is still open in LibreOffice, nothing changed')
a=defaultdict(list); [a[p.split('-')[0]].append(p) for p in off]
w=csv.writer(open('measuring_list_2_sweep.csv','w',newline=''),lineterminator='\n'); w.writerow(['IC','Pins']); [w.writerow([u,' '.join(p.split('-')[1] for p in sorted(a[u],key=key))]) for u in sorted(a,key=key)]; w.writerow(['P1','all contacts in use'])
F='measuring_list_2_groups.csv'; R=list(csv.reader(open(F)))
for r in R[1:]:
    if any(x.strip() for x in r[3:]): continue
    for i in(1,2):
        gone=[p for p in r[i].split() if p not in off]
        if gone: print('Group',r[0],['','Clips','Expected'][i],'done:',gone); r[i]=' '.join(p for p in r[i].split() if p in off)
csv.writer(open(F,'w',newline=''),lineterminator='\n').writerows(R)
n=[sum(r['Status'].startswith(k) for r in P.values()) for k in('measured','hint','open')]; print('measured/hint/open',n,'to sweep',len(off)); s=open('../TODO.md').read()
for l,v in zip(('Measured (own row or through a measured net, incl. free pins)','Hints from old schematic and/or image','Without any information'),n):
    s,c=re.subn(re.escape('| '+l+' | ')+r'\d+',f'| {l} | {v}',s); assert c==1
open('../TODO.md','w').write(s)
for r in R[1:]: print(r[0],len(r[1].split()),'Clips','(filled in)' if any(x.strip() for x in r[3:]) else r[1])
