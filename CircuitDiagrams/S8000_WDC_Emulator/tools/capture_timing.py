#!/usr/bin/env python3
"""Timing of the CPU at P1, measured in the signal captures (sampled every 8 ns, stored on change only).

    python3 capture_timing.py

"WDC" are the I/O accesses to 80xxh. A value of 2000 means "2000 ns or more".
"""
import collections
import csv
import multiprocessing
import os

LIM = 2000
CAPTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../SignalCaptures')


def run(part):
    with open(f'{CAPTURES}/CPU_1.2_WDC_TEST_ENTRY_Part0{part}.csv') as f:
        rows = [tuple(map(int, r)) for r in csv.reader(f) if r[0].isdigit()]
    t = [r[0] * 8 for r in rows]
    ad = [(r[2], r[3]) for r in rows]
    st, ll, rw, as_, ds = ([r[c] for r in rows] for c in (1, 2, 4, 7, 8))
    n, out = len(rows), collections.defaultdict(list)

    def before(e, x):                           # stable time before edge e
        v, k = x[e - 1], e - 1
        while k > 0 and x[k - 1] == v and t[e] - t[k] < LIM:
            k -= 1
        return min(LIM, t[e] - t[k])

    def after(e, x):                            # stable time after edge e
        v, k = x[e - 1], e
        while k < n - 1 and x[k] == v and t[k] - t[e] < LIM:
            k += 1
        return min(LIM, t[k] - t[e])

    last_write = None
    for i in range(41, n):
        if not (as_[i] and not as_[i - 1] and st[i - 1] == 2 and ad[i - 1][1] == 0x80):
            continue
        a = next(k for k in range(i - 1, 0, -1) if as_[k])
        d = next((k for k in range(i, n) if not ds[k]), None)
        e = d and next((k for k in range(d, n) if ds[k]), None)
        if not e:
            continue
        kind = 'read ' if rw[d] else 'write'
        out[kind, 'AS- width'].append(t[i] - t[a + 1])
        out[kind, 'address before AS- high'].append(before(i, ad))
        out[kind, 'address after AS- high'].append(after(i, ad))
        out[kind, 'AS- high to DS- low'].append(t[d] - t[i])
        out[kind, 'DS- width'].append(t[e] - t[d])
        if rw[d]:
            if last_write is not None:
                out[kind, 'end of a write to AS- high'].append(t[i] - last_end)
                last_write = None
            out[kind, 'DS- low to data of the WDC'].append(max(0, t[e] - t[d] - before(e, ll)))
        else:
            out[kind, 'data before DS- low'].append(before(d, ll))
            out[kind, 'data after DS- high'].append(after(e, ll))
            if last_write is not None:
                out[kind, 'write to write'].append(t[d] - last_write)
            last_write, last_end = t[d], t[e]
    return dict(out)


if __name__ == '__main__':
    total = collections.defaultdict(list)
    with multiprocessing.Pool(3) as pool:
        for d in pool.map(run, (1, 2, 3)):
            for k, v in d.items():
                total[k] += v
    for (kind, name), v in sorted(total.items()):
        print(f'WDC {kind} {name:28} n={len(v):3}  min {min(v):6}  max {max(v):8} ns')
