#!/usr/bin/env python3
"""Suggests simple tracks for open connections.   suggest_tracks.py LAYER MAX_LENGTH [SECONDS [PLACES]]

PLACES is a regular expression for the parts at both ends, for example 'U7[0-3]'.

LAYER 1 (vertical): straight, or once sideways into a lane between pins and at the end to the target pin.
LAYER 2 (horizontal): out of the pin, once diagonal into a horizontal lane, and the same way to the target pin.
Tracks that are already in inner_tracks.json stay as they are. The best set found is added to inner_tracks.json; what does not fit
stays open."""
import collections, json, math, random, re, sys, time
import wdc_board as W
from open_connections import groups

LAY, LIMIT, SECONDS = int(sys.argv[1]), float(sys.argv[2]), float(sys.argv[3]) if len(sys.argv) > 3 else 40
ONLY = re.compile(sys.argv[4] if len(sys.argv) > 4 else '')
AX = LAY - 1        # sorted across the direction of the layer
ROW = 1.9 / 2.54 - 1e-3
MM = 2.54
PAD, TRACK = 1.1 / MM - 1e-3, 0.6 / MM - 1e-3
board, tracks = W.Board(), W.load_tracks()
cells = collections.defaultdict(list)
for n, (x, y, net) in board.pads.items():
    cells[int(x // 2), int(y // 2)].append((n, x, y, net))
PINS = {(round(x, 3), round(y, 3)) for n, (x, y, _) in board.pads.items() if n[0] != '@'}
# RAM column U73 ... U132: expensive on inner2, tracks may end there but not cross it (Oliver, 2026-12-25)
RAM = [p[:2] for n, p in board.pads.items() if n.split('-')[0] in ('U73', 'U83', 'U92', 'U102', 'U112', 'U122', 'U132')]
RX, RY = [sorted(v) for v in zip(*RAM)]
NET = {(round(x, 3), round(y, 3)): net for x, y, net in board.pads.values()}


def near(a, b):
    for i in range(int((min(a[0], b[0]) - 1) // 2), int((max(a[0], b[0]) + 1) // 2) + 1):
        for j in range(int((min(a[1], b[1]) - 1) // 2), int((max(a[1], b[1]) + 1) // 2) + 1):
            yield from cells.get((i, j), ())


def free(xy, net):
    """keeps the distance to all foreign pins and vias, centred in gaps"""
    for a, b in zip(xy, xy[1:]):
        if any(W.point_segment(h[:2], a, b) < h[2] for h in board.holes):
            return False
        for n, x, y, pn in near(a, b):
            if pn != net and W.point_segment((x, y), a, b) < PAD:
                return False
            if n[0] != '@':
                for g, ax in (((x + 1, y), 0), ((x, y + 1), 1)):
                    k = (round(g[0], 3), round(g[1], 3))
                    if k in PINS and net not in (pn, NET[k]):
                        c, e = ((x + .1, y), (x + .9, y)) if ax == 0 else ((x, y + .1), (x, y + .9))
                        mid = (x + .5, y)[ax] if ax == 0 else y + .5
                        if W.segment_distance(a, b, c, e) < 1e-6 and (abs(b[ax] - a[ax]) > 1e-6 or abs(a[ax] - mid) > 1e-3):
                            return False
    return True


def shapes(a, b):
    """a above b; -> (cost, points between the two)"""
    (xa, ya), (xb, yb) = a, b
    if ya - yb < 0.4:
        return
    if abs(xa - xb) < 1e-6:
        yield 0, []
    base = math.floor(min(xa, xb) * 2) / 2
    lanes = {base + k / 4 for k in range(-6, 2 * 4 + 7)} | {xa, xb}
    for x in sorted(lanes):
        da, db = abs(x - xa), abs(x - xb)
        if max(da, db) > 2.01 or da + db < 1e-6:
            continue
        for p in (0.5, 0.375, 0.25):
            y1, y2 = ya - p - da, yb + p + db
            if y1 - y2 < 0.24:
                continue
            pts = ([[xa, ya - p], [x, y1]] if da > 1e-6 else []) + ([[x, y2], [xb, yb + p]] if db > 1e-6 else [])
            yield round(1 + da + db + abs(da + db - abs(xa - xb)) + 4 * (0.5 - p), 3), pts


def shapes2(a, b, na, nb):
    """a left of b"""
    (xa, ya), (xb, yb) = a, b
    if abs(ya - yb) < 1e-6:
        yield 0, []

    def ends(y0, lane, pin, last):
        h = abs(lane - y0)
        if h < 1e-6:
            if pin[0] != 'U':
                yield 0, 0, 0
            return
        for d in (0.5, 0.75, 0.25, 1.0, 0.375, 0.125):
            if h - d >= (0.5 if pin[0] == 'U' else 0) - 1e-6:
                yield h - d, d, h + abs(d - 0.5) / 4
    low = math.floor((min(ya, yb) - 2.5) * 8) / 8
    for k in range(int((abs(ya - yb) + 5) * 8) + 2):
        lane = low + k / 8
        if RY[0] - 1 < lane < RY[-1] + 1 and xa < RX[0] - 0.6 and xb > RX[-1] + 0.6:
            continue
        inside = 3 if RY[0] - 1 < lane < RY[-1] + 1 and max(xa, RX[0]) < min(xb, RX[-1]) else 0
        up = abs(lane - ya) + abs(lane - yb)
        if up > min(5, xb - xa):
            continue
        for pa, da, ca in list(ends(ya, lane, na, 0))[:3]:
            for pb, db, cb in list(ends(yb, lane, nb, 1))[:3]:
                if xb - xa - da - db < 0.25:
                    continue
                sa, sb = (1 if lane > y else -1 for y in (ya, yb))
                pts = ([[xa, ya + sa * pa]] if pa > 1e-6 else []) + ([[xa + da, lane]] if da else [])
                pts += ([[xb - db, lane]] if db else []) + ([[xb, yb + sb * pb]] if pb > 1e-6 else [])
                yield round(1 + ca + cb + inside + (up - abs(ya - yb)) / 2, 3), pts


def rows_free(xy, net):
    """horizontal pieces keep 1.9 mm from the pin rows of ICs"""
    return not any(n[0] == 'U' and pn != net and W.point_segment((x, y), a, b) < ROW
                   for a, b in zip(xy, xy[1:]) if abs(a[1] - b[1]) < 1e-6 for n, x, y, pn in near(a, b))


def pairs(gs, where):
    for a in where:
        for b in where:
            pa, pb = board.pads[a][:2], board.pads[b][:2]
            if where[a] == where[b] or not (ONLY.match(a) and ONLY.match(b)) or math.dist(pa, pb) > LIMIT:
                continue
            if LAY == 1 and pa[1] > pb[1] and abs(pa[0] - pb[0]) <= 2 or LAY == 2 and pa[0] < pb[0] and abs(pa[1] - pb[1]) <= 3.5:
                yield a, b, pa, pb, shapes(pa, pb) if LAY == 1 else shapes2(pa, pb, a, b)


def candidates():
    out = []
    for net, gs in groups(board, tracks).items():
        if len(gs) < 2:
            continue
        where = {n: i for i, g in enumerate(gs) for n in g}
        for a, b, pa, pb, options in pairs(gs, where):
                best = []
                for cost, pts in sorted(options):
                    if len(best) >= (6 if LAY == 1 else 14):
                        break
                    xy = [pa, *map(tuple, pts), pb]
                    if (LAY == 1 or rows_free(xy, net)) and free(xy, net):
                        best.append((cost, pts, xy))
                out += [dict(net=net, a=a, b=b, ga=(net, where[a]), gb=(net, where[b]), cost=c + math.dist(pa, pb) / (4 if LAY == 1 else 12), pts=p, xy=xy) for c, p, xy in best]
    return out


def clash(p, q, same):
    for a, b in zip(p, p[1:]):
        for c, d in zip(q, q[1:]):
            if min(a[0], b[0]) - max(c[0], d[0]) > .3 or min(c[0], d[0]) - max(a[0], b[0]) > .3 or min(a[1], b[1]) - max(c[1], d[1]) > .3 or min(c[1], d[1]) - max(a[1], b[1]) > .3:
                continue
            dist = W.segment_distance(a, b, c, d)
            if not same and dist < TRACK:
                return True
            if same and dist < 0.2 and not any(W.point_segment(e, a, b) < .02 and W.point_segment(e, c, d) < .02 for e in (p[0], p[-1], q[0], q[-1])):
                return True
    return False


if __name__ == '__main__':
    C = candidates()
    old = [(xy, net) for t in tracks for layer, xy, net in W.legs(board, t) if layer == LAY]
    C = [c for c in C if not any(clash(c['xy'], xy, c['net'] == net) for xy, net in old)]
    bad = [set() for _ in C]
    order = sorted(range(len(C)), key=lambda i: min(p[AX] for p in C[i]['xy']))
    for k, i in enumerate(order):
        for j in order[k + 1:]:
            if min(p[AX] for p in C[j]['xy']) - max(p[AX] for p in C[i]['xy']) > 0.3:
                break
            if clash(C[i]['xy'], C[j]['xy'], C[i]['net'] == C[j]['net']):
                bad[i].add(j)
                bad[j].add(i)

    def build(start, seq):
        taken, parent = [], {}

        def find(g):
            while parent.get(g, g) != g:
                g = parent[g]
            return g
        for i in [*start, *seq]:
            if not bad[i].isdisjoint(taken):
                continue
            ga, gb = find(C[i]['ga']), find(C[i]['gb'])
            if ga != gb:
                parent[ga] = gb
                taken.append(i)
        return taken
    value = lambda s: 6 * len(s) - sum(C[i]['cost'] for i in s)
    rnd, seq = random.Random(1), sorted(range(len(C)), key=lambda i: C[i]['cost'])
    best = build([], seq)
    t0 = time.time()
    while C and time.time() - t0 < SECONDS:
        x = rnd.choice(C)['xy'][0]
        keep = [i for i in best if math.dist(C[i]['xy'][0], x) > 9 or rnd.random() < .3]
        new = build(keep, sorted(seq, key=lambda i: C[i]['cost'] + rnd.random() * 4))
        if value(new) >= value(best):
            best = new
    data = json.load(open(W.TRACKS))
    for i in sorted(best, key=lambda i: C[i]['xy'][0]):
        c = C[i]
        data['tracks'].append({'name': c['net'].split('/')[-1] if c['net'].startswith('/') else c['net'], 'legs': [[LAY, c['a'], *c['pts'], c['b']]]})
    open(W.TRACKS, 'w').write('{\n "tracks": [\n' + ',\n'.join('  ' + json.dumps(t) for t in data['tracks']) + '\n ]\n}\n')
    print('candidates', len(C), '- added', len(best), '- straight', sum(not C[i]['pts'] for i in best))
