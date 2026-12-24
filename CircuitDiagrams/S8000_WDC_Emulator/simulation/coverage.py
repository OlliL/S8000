#!/usr/bin/env python3
"""Which wiring errors does the self test find? Every connection open once, every pair of neighbouring pins shorted once."""
import concurrent.futures as cf, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ELF = '../firmware/selftest/quick.elf'

def pins():
    t = open(os.path.join(HERE, 'S8000_WDC_Emulator.net')).read()
    t = t[t.index('(nets'):]
    r = {}
    for part in t.split('(net ')[1:] if '(net ' in t else t.split('(net\n')[1:]:
        name = re.search(r'\(name "([^"]*)"', part)[1].lstrip('/').replace('{slash}', '/')
        for ref, pin in re.findall(r'\(ref "([^"]+)"\)\s*\(pin "([^"]+)"', part):
            r[(ref, pin)] = name
    return r

def run(args):
    p = subprocess.run(['./sim', 'selftest', ELF, '--quiet'] + args, cwd=HERE, capture_output=True, text=True)
    return p.stdout.strip().endswith('OK') and 'ERROR' not in p.stdout

def main():
    net = pins(); signal = {k: n for k, n in net.items() if n not in ('GND', '+5V') and not n.startswith('unconnected')}
    if not run([]): sys.exit('the board without faults does not pass')
    jobs = []
    if 'open' in sys.argv or len(sys.argv) == 1:
        jobs += [(f'open {r}-{p} ({n})', ['--open', f'{r}-{p}']) for (r, p), n in sorted(signal.items()) if r[0] in 'URQ' and not r.startswith('J')]
        jobs += [(f'open P1-{p} ({n})', ['--open', f'P1-{p}']) for (r, p), n in sorted(signal.items()) if r == 'P1' and not n.endswith('_THRU')]
    if 'short' in sys.argv or len(sys.argv) == 1:
        seen = set()
        for (r, p), n in sorted(net.items()):
            if r[0] != 'U': continue
            m = net.get((r, str(int(p) + 1)))
            size = max(int(q) for x, q in net if x == r)
            if m is None or int(p) == size // 2 or n == m or n.startswith('unc') or m.startswith('unc') or {n, m} == {'GND', '+5V'}: continue
            k = tuple(sorted((n, m)))
            if k in seen: continue
            seen.add(k); jobs.append((f'short {n} / {m} ({r}-{p}/{int(p) + 1})', ['--short', n, m]))
    with cf.ThreadPoolExecutor(os.cpu_count()) as ex:
        res = list(ex.map(lambda j: run(j[1]), jobs))
        left = [j for j, ok in zip(jobs, res) if ok]          # undefined levels are random: give them more chances
        for seed in ('2', '3'):
            res2 = list(ex.map(lambda j: run(j[1] + ['--seed', seed]), left)); left = [j for j, ok in zip(left, res2) if ok]
    missed = [j[0] for j in left]
    print(f'{len(jobs)} faults injected, {len(jobs) - len(missed)} found, {len(missed)} not found:')
    for m in missed: print('  ' + m)
main()
