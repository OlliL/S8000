#!/usr/bin/env python3
"""Consistency check of connections.csv.
Usage: python3 check_connections.py [connections.csv]
"""
import csv, re, sys
from collections import defaultdict
PWR = {'5V+','5V-','12V+','12V-','GND'}
rows = {}; comments = {}; duplicates=[]; issues=defaultdict(list)
with open(sys.argv[1] if len(sys.argv) > 1 else __import__("os").path.join(__import__("os").path.dirname(__file__), "connections.csv"), newline='') as f:
    for ln, r in enumerate(csv.reader(f), 1):
        if ln == 1 or not r or not r[0].strip(): continue
        k = r[0].strip()
        conns = [c.strip() for c in r[2:] if c.strip()]
        if k in rows: duplicates.append((k, ln))
        if len(set(conns)) != len(conns):
            issues['dup_in_row'].append(f"{k} (line {ln}): {[c for c in set(conns) if conns.count(c)>1]}")
        if k in conns: issues['self'].append(f"{k} (line {ln})")
        rows[k] = set(conns) - {k}; comments[k] = r[1].strip() if len(r)>1 else ''
        for c in conns:
            if c not in PWR and not re.fullmatch(r'(U\d+-\d+|RN\d+-\d+|E\d+|P\d+-[A-C]\d+)', c):
                issues['bad_token'].append(f"{k} (line {ln}): '{c}'")
measured = set(rows)
# chips measured
chips = defaultdict(set)
for k in measured:
    m = re.fullmatch(r'((?:U|RN)\d+)-(\d+)', k)
    if m: chips[m[1]].add(int(m[2]))
for ch, pins in sorted(chips.items(), key=lambda x:(x[0][:1],int(re.sub(r'\D','',x[0])))):
    missing = set(range(1, max(pins)+1)) - pins
    if missing: issues['missing_rows'].append(f"{ch}: pins {sorted(missing)} are missing")
# 1. symmetry
for a, cs in rows.items():
    for b in cs:
        if b in PWR: continue
        if b in measured:
            if a not in rows[b]: issues['asym'].append(f"{a} lists {b}, but {b} does not list {a}")
        else:
            m = re.fullmatch(r'((?:U|RN)\d+)-(\d+)', b)
            if m and m[1] in chips: issues['unknown_pin'].append(f"{a} lists {b} - part {m[1]} is recorded, but not this pin (max pin {max(chips[m[1]])})")
# 2. nets
parent = {}
def find(x):
    parent.setdefault(x,x)
    while parent[x]!=x: parent[x]=parent[parent[x]]; x=parent[x]
    return x
for a, cs in rows.items():
    find(a)
    for b in cs:
        if b not in PWR: parent[find(a)] = find(b)
nets = defaultdict(set)
for x in list(parent): nets[find(x)].add(x)
for n in nets.values():
    pw = set()
    for x in n:
        if x in rows: pw |= rows[x] & PWR
    if len(pw) > 1: issues['power_conflict'].append(f"net {sorted(n)} has {sorted(pw)}")
    if len(n) < 2: continue
    for x in sorted(n):
        if x not in rows: continue
        miss = n - rows[x] - {x}
        # only report if not already pure asymmetry
        if miss: issues['net_incomplete'].append(f"{x}: missing {sorted(miss)}")
    if pw:
        for x in sorted(n):
            if x in rows and not (rows[x] & pw): issues['power_missing'].append(f"{x} is in a net with {sorted(pw)} but does not list it")
# 3. comment vs power
for k,c in comments.items():
    cu=c.upper()
    if cu in ('GND',) and 'GND' not in rows[k] and not k.startswith('P2'): issues['comment_pwr'].append(f"{k}: comment {c}, connections {sorted(rows[k])}")
    if cu in ('VCC','VDD') and '5V+' not in rows[k]: issues['comment_pwr'].append(f"{k}: comment {c}, connections {sorted(rows[k])}")
    if '5V+' in rows[k] and len(rows[k])>1: issues['pwr_plus'].append(f"{k}: {sorted(rows[k])}")
    if 'GND' in rows[k] and len(rows[k])>1: issues['pwr_plus'].append(f"{k}: {sorted(rows[k])}")
for k,ln in duplicates: issues['dup_row'].append(f"{k} line {ln}")
for cat, l in issues.items():
    print(f"=== {cat} ({len(l)})")
    for i in l: print("  ", i)
