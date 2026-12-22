"""Nach dem Uebernehmen einer Gruppe (erst netdb.py): Abfahrliste neu schreiben, erledigte Pins aus noch
leeren Gruppen streichen, Zahlen in TODO.md aktualisieren."""
import os,sys
from ana import *
if os.path.exists('.~lock.messliste_2_gruppen.csv#') or os.path.exists('.~lock.messliste_2_abfahren.csv#'): sys.exit('Messliste ist noch in LibreOffice offen, nichts geaendert')
a=defaultdict(list); [a[p.split('-')[0]].append(p) for p in off]
w=csv.writer(open('messliste_2_abfahren.csv','w',newline=''),lineterminator='\n'); w.writerow(['IC','Pins']); [w.writerow([u,' '.join(p.split('-')[1] for p in sorted(a[u],key=key))]) for u in sorted(a,key=key)]; w.writerow(['P1','alle belegten Kontakte'])
F='messliste_2_gruppen.csv'; R=list(csv.reader(open(F)))
for r in R[1:]:
    if any(x.strip() for x in r[3:]): continue
    for i in(1,2):
        weg=[p for p in r[i].split() if p not in off]
        if weg: print('Gruppe',r[0],['','Klemmen','Erwartet'][i],'erledigt:',weg); r[i]=' '.join(p for p in r[i].split() if p in off)
csv.writer(open(F,'w',newline=''),lineterminator='\n').writerows(R)
n=[sum(r['Status'].startswith(k) for r in P.values()) for k in('gemessen','Hinweis','offen')]; print('gemessen/Hinweis/offen',n,'abzufahren',len(off)); s=open('../TODO.md').read()
for l,v in zip(('Gemessen (eigene Zeile oder über ein gemessenes Netz, inkl. 44 freie Pins)','Hinweise aus Altplan und/oder Bild','Ohne jede Information'),n):
    s,c=re.subn(re.escape('| '+l+' | ')+r'\d+',f'| {l} | {v}',s); assert c==1
open('../TODO.md','w').write(s)
for r in R[1:]: print(r[0],len(r[1].split()),'Klemmen','(ausgefuellt)' if any(x.strip() for x in r[3:]) else r[1])
