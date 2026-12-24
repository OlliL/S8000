#!/usr/bin/env python3
"""Merges all sources of the WDC netlist and shows the state.

Sources (maintained by hand or imported once):
  ../connections.csv  own measurements, authoritative
  measurements.csv    specific additional measurements (Result: yes/connected or no/separate)
  swept.csv           pins whose net was searched completely by a collective measurement
                      (note ends with 'no partner found': the pin counts as free)
  old_schematic.csv   import from the schematic S8000_WDC_neu (2016), hints only
  image.csv           tracks from the scans, hints only (if present)
  pinout.csv          pinout per IC type, ../BOM.csv assigns the types
Generated (do not change by hand):
  nets.csv            confirmed nets (measured only)
  pins.csv            every pin with its status
  hints.csv           hints from old schematic/image, classified against the measurements

Rule: a pin with its own row in connections.csv counts as completely measured.
What is missing there is NOT connected. Exceptions are the RAMs (not measured
systematically yet) as well as P1 and the clock drivers (not measured at all yet).
The same holds for pins in swept.csv. Rows of the resistor networks (RN) do not
make a net complete: a pin was provably missing at RN3-3.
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


# --- parts and pinout
pinout = defaultdict(dict)
for typ, pin, name, kind in read('pinout.csv')[1:]:
    pinout[typ][pin] = (name, kind)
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

# --- measurements
rows, neg, bad = {}, [], []
for r in read('../connections.csv')[1:]:
    if r and r[0].strip():
        rows[r[0].strip()] = {c.strip() for c in r[2:] if c.strip()} - {r[0].strip()}
free = {r[0].strip() for r in read('swept.csv')[1:] if r and r[2].endswith('no partner found')}
complete = {p for p in rows if not p.startswith('RN')} | {r[0].strip() for r in read('swept.csv')[1:] if r}
parent = {}


def find(x):
    parent.setdefault(x, x)
    while parent[x] != x:
        x = parent[x]
    return x


# the supply is kept as a property, so that GND/5V+ in the lists do not glue everything together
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
for r in read('measurements.csv')[1:]:
    if not r or not r[0].strip():
        continue
    a, b, e = (c.strip().upper() for c in (r + ['', ''])[:3])
    if e in ('YES', 'CONNECTED'):
        join(a, b)
    elif e in ('NO', 'SEPARATE'):
        neg.append((a, b))
    else:
        bad.append(f'measurements.csv: unknown result {r}')
groups = defaultdict(set)
for x in parent:
    groups[find(x)].add(x)
nid = {}
netrows, netpins, netrail = [['Net', 'Supply', 'Count', 'Pins']], {}, {}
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
        bad.append(f'{a} and {b}: measured as separate, but they are in the same net {nid[a]}')
for x in parent:
    m = re.fullmatch(r'U\d+-\d+', x)
    if m and x not in info:
        bad.append(f'{x}: pin does not exist according to BOM/pinout')
for x, (nm, kind) in info.items():
    if kind == 'pwr' and x in rows and not rows[x] & PWR:
        bad.append(f'{x} ({nm}): supply pin without supply in connections.csv')
    if kind == 'pwr' and x in nid and rail[x]:
        target = {'GND': 'GND', 'VCC-': '5V-'}.get(nm, '5V+')
        if target not in rail[x]:
            bad.append(f'{x} ({nm}): expected {target}, measured {sorted(rail[x])}')

# --- classify the hints
hints, hinted = [['Source', 'Net name', 'Class', 'Pins', 'Nets touched', 'Note']], defaultdict(set)
negs = {frozenset(p) for p in neg}
for src, file in (('old schematic', 'old_schematic.csv'), ('image', 'image.csv')):
    for r in read(file)[1:]:
        name, pins = r[0], r[1].split()
        note = r[2] if len(r) > 2 else ''
        for p in pins:
            hinted[p].add(src)
        if name in PWR:
            wrong = [p for p in pins if p in rows and name not in rows[p]]
            if wrong:
                hints.append([src, name, 'contradiction', ' '.join(wrong), '', 'not on ' + name])
            continue
        nets = sorted({nid[p] for p in pins if p in nid})
        full = [n for n in nets if any(p in complete for p in netpins[n])]
        loose = [p for p in pins if p not in nid]
        # new partners of a completely measured net can only be RAM/P1/clock drivers
        clash = len(full) > 1 or (full and any(not exempt(p) for p in loose)) or \
            any(frozenset((a, b)) in negs for i, a in enumerate(pins) for b in pins[i + 1:])
        cls = 'contradiction' if clash else 'confirmed' if len(nets) == 1 and not loose else \
              'addition' if full else 'new'
        hints.append([src, name, cls, ' '.join(pins), ' '.join(nets), note])

# --- status per pin
pinrows, stat = [['Pin', 'Type', 'Name', 'Kind', 'Status', 'Net']], Counter()
for x in sorted(info, key=key):
    nm, kind = info[x]
    if x in rows:
        s = 'measured' if rows[x] else 'measured, free'
    elif x in nid:
        s = 'measured via net'
    elif x in free:
        s = 'measured, free'
    elif kind == 'pwr':
        s = 'supply per data sheet'
    elif kind == 'nc':
        s = 'NC per data sheet'
    elif hinted[x]:
        s = 'hint: ' + '+'.join(sorted(hinted[x]))
    else:
        s = 'open'
    stat[s] += 1
    pinrows.append([x, ctype[comp(x)], nm, kind, s, nid.get(x, '')])
# --- plausibility of the measured nets
for n, g in netpins.items():
    out = sorted((p for p in g if info.get(p, ('', ''))[1] == 'out'), key=key)
    act = [p for p in g if info.get(p, ('', ''))[1] in ('out', 'tri', 'oc', 'io')]
    if len(out) > 1:
        bad.append(f'{n}: several totem-pole outputs {out}')
    if out and netrail[n]:
        bad.append(f'{n}: output {out} on {sorted(netrail[n])}')
    ext = any(re.match(r'(P\d|RN|E)', p) for p in g)
    whole = any(p in complete for p in g)      # nets measured only pair by pair are still incomplete
    if whole and len(g) > 1 and not act and not netrail[n] and not ext:
        bad.append(f'{n}: no driver: {sorted(g, key=key)}')

write('nets.csv', netrows)
write('hints.csv', hints)
write('pins.csv', pinrows)
print(f'Confirmed nets (measured): {len(netrows) - 1}')
print(f'IC pins in total: {len(info)}')
for s, c in stat.most_common():
    print(f'  {c:5d}  {s}')
print('Hints:', dict(Counter((h[0], h[2]) for h in hints[1:])))
for h in hints[1:]:
    if h[2] == 'contradiction':
        print('  contradiction', h[0], h[1], '|', h[3][:150], '|', h[4])
print(f'Anomalies: {len(bad)}')
for b in bad:
    print('  ', b)
sys.exit(1 if bad else 0)
