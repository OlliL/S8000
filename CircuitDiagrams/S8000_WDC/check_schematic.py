#!/usr/bin/env python3
"""Compare a netlist exported from the KiCad schematic with the measured nets.

    kicad-cli sch export netlist -o S8000_WDC.net S8000_WDC.kicad_sch
    python3 check_schematic.py S8000_WDC.net [more.net ...] [-v]

The comparison is done pin by pin; the net names of the schematic do not matter
(only the names of the supply rails are checked). The netlist may come from the
complete schematic or from single sheets (export the .kicad_sch of the sheet).
Several files are merged through their global net names. Measured partners that
are not drawn yet are counted, they are not errors.

Reference: netlist/netze.csv (measured nets) and netlist/pins.csv (pin status).
Both are only read. Jumpers that are set on the board ("E26+E28 jumpered" in
connections.csv) are treated as connections, although the measurements list both
sides as separate nets. Pins with the status "Hinweis" or "offen", and pins that do
not occur in either file, are not measured: they never cause an error and are
listed on their own.

Exit code: 0 = no contradiction, 1 = contradictions, 2 = unusable input.
"""
import argparse
import csv
import os
import re
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
RAILS = {'GND': 'GND', '+5V': '5V+', '-5V': '5V-', '+12V': '12V+', '-12V': '12V-'}


def natural(text):
    return [int(t) if t.isdigit() else t for t in re.split(r'(\d+)', text)]


def pin_id(ref, pin):
    """Name of a schematic pin as it is used in netze.csv."""
    ref = ref.replace(' ', '')
    if re.fullmatch(r'(E|TP)\d+', ref):         # single terminals have no pin number
        return ref
    return f'{ref}-{pin.upper()}'


# --- measured data -----------------------------------------------------------

def read_measured(folder):
    """Return (net of pin, rail of net, state of pin, traced nets)."""
    net_of, rail_of, state, traced = {}, {}, {}, set()
    with open(os.path.join(folder, 'netze.csv'), newline='') as f:
        for r in csv.DictReader(f):
            rail = r['Versorgung'].strip()
            net = 'rail ' + rail if rail else r['Netz']
            if rail:
                rail_of[net] = rail
            for p in r['Pins'].split():
                net_of[p] = net
                state[p] = 'measured'
    with open(os.path.join(folder, 'pins.csv'), newline='') as f:
        for r in csv.DictReader(f):
            p, s = r['Pin'], r['Status']
            if s == 'gemessen, frei':
                state[p] = 'free'
                net_of[p] = 'free ' + p
            elif s.startswith('gemessen'):
                if p not in net_of:
                    sys.exit(f'{p}: "{s}" in pins.csv, but not in netze.csv')
                if s == 'gemessen':
                    traced.add(net_of[p])
            elif p in net_of:
                sys.exit(f'{p}: "{s}" in pins.csv, but it has a net in netze.csv')
            elif s.startswith('Versorgung'):
                name = r['Name'].upper()
                rail = 'GND' if 'GND' in name else '5V-' if '-' in name else '5V+'
                state[p] = 'supply'
                net_of[p] = 'rail ' + rail
                rail_of['rail ' + rail] = rail
            elif s.startswith('NC'):
                state[p] = 'nc'
            elif s.startswith('Hinweis'):
                state[p] = 'hint'
            elif s == 'offen':
                state[p] = 'open'
            else:
                sys.exit(f'{p}: unknown status "{s}" in pins.csv')
    return net_of, rail_of, state, traced


def close_jumpers(filename, net_of, rail_of, traced):
    """Join the measured nets on both sides of each jumper that is set."""
    pairs = set()
    with open(filename, newline='') as f:
        for r in csv.reader(f):
            m = re.fullmatch(r'(E\d+)\+(E\d+) jumpered', r[1].strip()) if len(r) > 1 else None
            if m:
                pairs.add(m.groups())
    for a, b in sorted(pairs):
        keep, drop = net_of.get(a), net_of.get(b)
        if not keep or not drop or keep == drop:
            continue
        if drop in rail_of:
            keep, drop = drop, keep
        if drop in rail_of:
            sys.exit(f'jumper {a}+{b} joins two supply rails')
        for p, n in net_of.items():
            if n == drop:
                net_of[p] = keep
        if drop in traced:
            traced.add(keep)


# --- KiCad netlist -----------------------------------------------------------

def parse(text):
    stack = [[]]
    for quoted, bracket, word in re.findall(
            r'"((?:[^"\\]|\\.)*)"|([()])|([^\s()"]+)', text):
        if bracket == '(':
            stack.append([])
        elif bracket == ')':
            done = stack.pop()
            stack[-1].append(done)
        else:
            stack[-1].append(word or quoted)
    return stack[0][0]


def child(node, key):
    return next((x for x in node if isinstance(x, list) and x and x[0] == key), [key])


def value(node, key):
    found = child(node, key)
    return found[1] if len(found) > 1 else ''


def read_schematic(files):
    """Return ({net key: set of pins}, {pin: net key}, refs, pins drawn twice)."""
    nets, net_of, refs, twice = defaultdict(set), {}, set(), []
    for number, name in enumerate(files):
        with open(name, encoding='utf-8') as f:
            tree = parse(f.read())
        if tree[0] != 'export':
            sys.exit(f'{name}: not a KiCad netlist')
        refs |= {value(c, 'ref').replace(' ', '') for c in child(tree, 'components')[1:]}
        for net in child(tree, 'nets')[1:]:
            title = value(net, 'name')
            # local nets of different files must not be merged
            local = title.startswith(('/', 'Net-(', 'unconnected-('))
            key = (title, number if local else -1)
            for node in net:
                if isinstance(node, list) and node[0] == 'node':
                    p = pin_id(value(node, 'ref'), value(node, 'pin'))
                    if net_of.get(p, key) != key:
                        twice.append(p)
                    net_of[p] = key
                    nets[key].add(p)
    return nets, net_of, refs, sorted(set(twice), key=natural)


# --- comparison --------------------------------------------------------------

def show(pins, limit=12):
    pins = sorted(pins, key=natural)
    more = f' +{len(pins) - limit}' if len(pins) > limit else ''
    return ' '.join(pins[:limit]) + more


def compare(measured, schematic):
    net_of, rail_of, state, traced = measured
    nets, drawn, refs, twice = schematic
    errors, assumed = [], []
    members = defaultdict(set)
    for p, n in net_of.items():
        members[n].add(p)

    for p in twice:
        errors.append(('DRAWN TWICE', f'{p} is in more than one netlist file'))
    unnumbered = sorted(r for r in refs if '?' in r)
    if unnumbered:
        errors.append(('NO REFERENCE', ' '.join(unnumbered)))

    for key, pins in sorted(nets.items()):
        title = key[0]
        groups = defaultdict(set)
        for p in pins:
            if p in net_of:
                groups[net_of[p]].add(p)
        if len(groups) > 1:
            text = ' | '.join(f'{n}: {show(ps, 6)}' for n, ps in sorted(groups.items()))
            if sum(n in traced or n in rail_of or n.startswith('free ') for n in groups) == 0:
                text += '  (no pin of these nets is traced itself: measurement missing?)'
            errors.append(('SHORT', f'"{title}" joins different measured nets: {text}'))
        for p in sorted(pins, key=natural):
            if state.get(p) in ('free', 'nc') and len(pins) > 1:
                errors.append(('NOT FREE', f'{p} has no connection on the board, '
                               f'but is in "{title}" with {show(pins - {p}, 6)}'))
        rail = RAILS.get(title.rsplit('/', 1)[-1])
        for n in groups:
            if rail and not n.startswith('free ') and rail_of.get(n) != rail:
                errors.append(('RAIL', f'{show(groups[n], 6)}: "{title}" in the schematic, '
                               f'measured {rail_of.get(n, "signal net " + n)}'))
        unmeasured = {p for p in pins if state.get(p) in (None, 'open', 'hint')}
        if unmeasured and len(pins) > 1 and not all(re.match(r'C\d', p) for p in unmeasured):
            assumed.append(f'"{title}": {show(unmeasured)}'
                           + (f'  with  {show(pins - unmeasured, 6)}' if pins - unmeasured else ''))

    missing = 0
    for n, pins in sorted(members.items(), key=lambda x: natural(x[0])):
        here = pins & drawn.keys()
        if not here:
            continue
        parts = defaultdict(set)
        for p in here:
            parts[drawn[p]].add(p)
        if len(parts) > 1:
            text = ' | '.join(f'"{k[0]}": {show(ps, 6)}' for k, ps in sorted(parts.items()))
            errors.append(('SPLIT', f'measured net {n} is drawn as {len(parts)} nets: {text}'))
        if len(pins) > 1:
            for key, ps in parts.items():
                if key[0].startswith('unconnected-(') and len(parts) == 1:
                    errors.append(('NOT CONNECTED', f'{show(ps)} has no wire or label, '
                                   f'measured net {n}: {show(pins - ps, 6)}'))
        if n not in rail_of:
            missing += len(pins - here)
    return errors, assumed, missing


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('netlist', nargs='+', help='netlist exported by kicad-cli (KiCad format)')
    ap.add_argument('-m', '--measured', default=os.path.join(HERE, 'netlist'),
                    help='folder with netze.csv and pins.csv')
    ap.add_argument('-v', '--verbose', action='store_true',
                    help='also list pins of drawn parts whose unit is not drawn')
    args = ap.parse_args()
    try:
        measured = read_measured(args.measured)
        close_jumpers(os.path.join(args.measured, '..', 'connections.csv'),
                      measured[0], measured[1], measured[3])
        schematic = read_schematic(args.netlist)
    except (OSError, IndexError) as e:
        print(f'cannot read the input: {e}', file=sys.stderr)
        return 2
    net_of, _, state, _ = measured
    nets, drawn, refs, _ = schematic
    if not drawn:
        print('the netlist has no pins', file=sys.stderr)
        return 2

    errors, assumed, missing = compare(measured, schematic)
    count = Counter(state.get(p, 'no data') for p in drawn)
    print(f'{len(refs)} parts, {len(drawn)} pins, {len(nets)} nets drawn')
    print('  measured {measured}, confirmed unconnected {free}, supply by data sheet {supply}, '
          'NC by data sheet {nc}'.format(**{k: count[k] for k in
                                            ('measured', 'free', 'supply', 'nc')}))
    print(f'  not measured: hint only {count["hint"]}, open {count["open"]}, '
          f'no data {count["no data"]}')
    print(f'  measured partner pins that are not drawn yet: {missing}')

    print(f'\nContradictions: {len(errors)}')
    for kind, text in errors:
        print(f'  {kind}: {text}')

    print(f'\nDrawn connections with pins that are not measured: {len(assumed)}')
    for text in assumed:
        print(f'  {text}')

    print('\nPins that are not measured:')
    for kind, title in (('hint', 'hint only'), ('open', 'open'),
                        (None, 'no data (not in netze.csv or pins.csv)')):
        by_ref = defaultdict(list)
        for p in drawn:
            if state.get(p) == kind:
                ref, _, pin = p.partition('-')
                by_ref[ref].append(pin)
        print(f'  {title}:' + ('' if by_ref else ' none'))
        for ref in sorted(by_ref, key=natural):
            print(f'    {ref}: {" ".join(sorted(by_ref[ref], key=natural))}'.rstrip(': '))

    known = defaultdict(set)
    for p in state:
        known[p.partition('-')[0]].add(p)
    absent = {r: known[r] - drawn.keys() for r in refs if known[r] - drawn.keys()}
    print(f'\nPins of drawn parts that are not drawn yet (other units): '
          f'{sum(map(len, absent.values()))}')
    if args.verbose:
        for ref in sorted(absent, key=natural):
            print(f'  {show(absent[ref], 40)}')
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
