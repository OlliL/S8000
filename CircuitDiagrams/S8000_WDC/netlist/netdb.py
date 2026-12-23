#!/usr/bin/env python3
"""Führt alle Quellen zur WDC-Netzliste zusammen und zeigt den Stand.

Quellen (von Hand gepflegt bzw. einmalig importiert):
  ../connections.csv  eigene Messungen, maßgeblich
  messungen.csv       gezielte Nachmessungen (Ergebnis: ja/verbunden oder nein/getrennt)
  abgefahren.csv      Pins, deren Netz per Sammelmessung vollständig gesucht wurde
                      (Notiz endet auf 'kein Partner gefunden': Pin gilt als frei)
  altplan.csv         Import aus dem Schaltplan S8000_WDC_neu (2016), nur Hinweise
  bild.csv            Leiterbahnen aus den Scans, nur Hinweise (falls vorhanden)
  pinout.csv          Pinbelegung je IC-Typ, ../BOM.csv ordnet Typen zu
Erzeugt (nicht von Hand ändern):
  netze.csv           bestätigte Netze (nur gemessen)
  pins.csv            jeder Pin mit Status
  hinweise.csv        Hinweise aus Altplan/Bild, eingeordnet gegen die Messungen

Regel: Ein Pin mit eigener Zeile in connections.csv gilt als vollständig gemessen.
Was dort fehlt, ist NICHT verbunden. Ausnahmen sind die RAMs (noch nicht
systematisch gemessen) sowie P1 und die Taktreiber (noch gar nicht gemessen).
Dasselbe gilt für Pins in abgefahren.csv. Zeilen der Widerstandsnetze (RN) machen
ein Netz nicht vollständig: Bei RN3-3 fehlte nachweislich ein Pin.
"""
import csv, os, re, sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
PWR = {'5V+', '5V-', '12V+', '12V-', 'GND'}
RAMS = {f'U{i}' for a in (70, 80, 89, 99, 109, 119, 129) for i in range(a, a + 4)}
TYPES = [('2521', '2521'), ('29705', '29705'), ('shunt', 'SHUNT16'), ('Socket', 'SOCKET16'),
         ('6306', '6306'), ('2732', '2732'), ('2114', '2114'), ('MDP1405', 'MDP1405'),
         ('9401', '9401'), ('75107', '75107'), ('75110', '75110'), ('Z80A DMA', 'Z80DMA'),
         ('Z80B CPU', 'Z80CPU'), ('Z80B CTC', 'Z80CTC'), ('Z80B PIO', 'Z80PIO')]


def read(name):
    p = os.path.join(HERE, name)
    if not os.path.exists(p):
        return []
    with open(p, newline='') as f:
        return list(csv.reader(f))


def write(name, rows):
    with open(os.path.join(HERE, name), 'w', newline='') as f:
        csv.writer(f, lineterminator='\n').writerows(rows)


def key(p):
    return [(0, int(t)) if t.isdigit() else (1, t) for t in re.split(r'(\d+)', p) if t]


def comp(p):
    return p.rsplit('-', 1)[0]


def exempt(p):
    return comp(p) in RAMS or comp(p) == 'P1' or comp(p).startswith(('CLKDRV', 'RN'))


# --- Bauteile und Pinbelegung
pinout = defaultdict(dict)
for typ, pin, name, art in read('pinout.csv')[1:]:
    pinout[typ][pin] = (name, art)
info, ctype = {}, {}
for r in read('../BOM.csv'):
    if r and re.fullmatch(r'U\d+', r[0]):
        typ = next((t for k, t in TYPES if k in r[1]), None)
        if not typ:
            m = re.search(r'74(?:LS|S)?(\d+)', r[1])
            typ = '74' + m[1]
        ctype[r[0]] = typ
        for pin, v in pinout[typ].items():
            info[f'{r[0]}-{pin}'] = v

# --- Messungen
rows, neg, bad = {}, [], []
for r in read('../connections.csv')[1:]:
    if r and r[0].strip():
        rows[r[0].strip()] = {c.strip() for c in r[2:] if c.strip()} - {r[0].strip()}
frei = {r[0].strip() for r in read('abgefahren.csv')[1:] if r and r[2].endswith('kein Partner gefunden')}
komplett = {p for p in rows if not p.startswith('RN')} | {r[0].strip() for r in read('abgefahren.csv')[1:] if r}
parent = {}


def find(x):
    parent.setdefault(x, x)
    while parent[x] != x:
        x = parent[x]
    return x


# Versorgung wird als Eigenschaft geführt, damit GND/5V+ in den Listen nicht alles verklebt
rail = defaultdict(set)


def join(a, b):
    for x, y in ((a, b), (b, a)):
        if x in PWR:
            if y not in PWR:
                find(y); rail[y].add(x)
            return
    parent[find(a)] = find(b)


for a, cs in rows.items():
    find(a)
    for b in cs:
        join(a, b)
for r in read('messungen.csv')[1:]:
    if not r or not r[0].strip():
        continue
    a, b, e = (c.strip().upper() for c in (r + ['', ''])[:3])
    if e in ('JA', 'VERBUNDEN'):
        join(a, b)
    elif e in ('NEIN', 'GETRENNT'):
        neg.append((a, b))
    else:
        bad.append(f'messungen.csv: unbekanntes Ergebnis {r}')
groups = defaultdict(set)
for x in parent:
    groups[find(x)].add(x)
nid = {}
netrows, netpins, netrail = [['Netz', 'Versorgung', 'Anzahl', 'Pins']], {}, {}
for i, g in enumerate(sorted(groups.values(), key=lambda g: key(min(g, key=key))), 1):
    n = f'N{i:03d}'
    pw = set().union(*(rail[x] for x in g))
    netpins[n], netrail[n] = g, pw
    for x in g:
        nid[x] = n
    if len(g) > 1 or pw:
        netrows.append([n, ' '.join(sorted(pw)), len(g), ' '.join(sorted(g, key=key))])
for a, b in neg:
    if nid.get(a) and nid.get(a) == nid.get(b):
        bad.append(f'{a} und {b}: als getrennt gemessen, liegen aber im selben Netz {nid[a]}')
for x in parent:
    m = re.fullmatch(r'U\d+-\d+', x)
    if m and x not in info:
        bad.append(f'{x}: Pin existiert laut BOM/Pinbelegung nicht')
for x, (nm, art) in info.items():
    if art == 'pwr' and x in rows and not rows[x] & PWR:
        bad.append(f'{x} ({nm}): Versorgungspin ohne Versorgung in connections.csv')
    if art == 'pwr' and x in nid and rail[x]:
        soll = {'GND': 'GND', 'VCC-': '5V-'}.get(nm, '5V+')
        if soll not in rail[x]:
            bad.append(f'{x} ({nm}): erwartet {soll}, gemessen {sorted(rail[x])}')

# --- Hinweise einordnen
hints, hinted = [['Quelle', 'Netzname', 'Einordnung', 'Pins', 'Beruehrte Netze', 'Notiz']], defaultdict(set)
negs = {frozenset(p) for p in neg}
for src, file in (('Altplan', 'altplan.csv'), ('Bild', 'bild.csv')):
    for r in read(file)[1:]:
        name, pins = r[0], r[1].split()
        note = r[2] if len(r) > 2 else ''
        for p in pins:
            hinted[p].add(src)
        if name in PWR:
            wrong = [p for p in pins if p in rows and name not in rows[p]]
            if wrong:
                hints.append([src, name, 'Widerspruch', ' '.join(wrong), '', 'laut Messung nicht an ' + name])
            continue
        nets = sorted({nid[p] for p in pins if p in nid})
        full = [n for n in nets if any(p in komplett for p in netpins[n])]
        loose = [p for p in pins if p not in nid]
        # neue Partner eines vollständig gemessenen Netzes dürfen nur RAM/P1/Taktreiber sein
        clash = len(full) > 1 or (full and any(not exempt(p) for p in loose)) or \
            any(frozenset((a, b)) in negs for i, a in enumerate(pins) for b in pins[i + 1:])
        cls = 'Widerspruch' if clash else 'bestaetigt' if len(nets) == 1 and not loose else \
              'Ergaenzung' if full else 'neu'
        hints.append([src, name, cls, ' '.join(pins), ' '.join(nets), note])

# --- Status je Pin
pinrows, stat = [['Pin', 'Typ', 'Name', 'Art', 'Status', 'Netz']], Counter()
for x in sorted(info, key=key):
    nm, art = info[x]
    if x in rows:
        s = 'gemessen' if rows[x] else 'gemessen, frei'
    elif x in nid:
        s = 'gemessen ueber Netz'
    elif x in frei:
        s = 'gemessen, frei'
    elif art == 'pwr':
        s = 'Versorgung laut Datenblatt'
    elif art == 'nc':
        s = 'NC laut Datenblatt'
    elif hinted[x]:
        s = 'Hinweis: ' + '+'.join(sorted(hinted[x]))
    else:
        s = 'offen'
    stat[s] += 1
    pinrows.append([x, ctype[comp(x)], nm, art, s, nid.get(x, '')])
# --- Plausibilität gemessener Netze
for n, g in netpins.items():
    out = sorted((p for p in g if info.get(p, ('', ''))[1] == 'out'), key=key)
    act = [p for p in g if info.get(p, ('', ''))[1] in ('out', 'tri', 'oc', 'io')]
    if len(out) > 1:
        bad.append(f'{n}: mehrere Totem-Pole-Ausgänge {out}')
    if out and netrail[n]:
        bad.append(f'{n}: Ausgang {out} an {sorted(netrail[n])}')
    ext = any(re.match(r'(P\d|RN|E)', p) for p in g)
    ganz = any(p in komplett for p in g)      # nur paarweise gemessene Netze sind noch unvollständig
    if ganz and len(g) > 1 and not act and not netrail[n] and not ext:
        bad.append(f'{n}: kein Treiber: {sorted(g, key=key)}')

write('netze.csv', netrows)
write('hinweise.csv', hints)
write('pins.csv', pinrows)
print(f'Bestätigte Netze (gemessen): {len(netrows) - 1}')
print(f'IC-Pins gesamt: {len(info)}')
for s, c in stat.most_common():
    print(f'  {c:5d}  {s}')
print('Hinweise:', dict(Counter((h[0], h[2]) for h in hints[1:])))
for h in hints[1:]:
    if h[2] == 'Widerspruch':
        print('  Widerspruch', h[0], h[1], '|', h[3][:150], '|', h[4])
print(f'Auffälligkeiten: {len(bad)}')
for b in bad:
    print('  ', b)
sys.exit(1 if bad else 0)
