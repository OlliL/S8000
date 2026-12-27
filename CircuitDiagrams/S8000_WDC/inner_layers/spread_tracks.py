"""Move pieces of the inner tracks a little away from foreign pins and vias. No way is changed: every piece only moves parallel to itself.
usage: spread_tracks.py [seconds]   (reads and writes inner_tracks.json, run check_tracks.py afterwards)"""
import json
import math
import sys
import time

import wdc_board as W

WANT, HARD_TRACK = 0.5, 0.2365          # u, centre to centre: wish to a pin (centred between two pins), least to a track
EDGE = (W.to_u(50.292, 0)[0] + 0.3, W.to_u(330.292, 0)[0] - 0.3, W.to_u(0, 271.653)[1] + 0.3, W.to_u(0, 38.303)[1] - 0.3)   # board edge
STEPS = [s * d for d in (0.16, 0.08, 0.04, 0.02, 0.01) for s in (1, -1)]


def turned(p, q, p0, q0):
    new, old = math.dist(p, q), math.dist(p0, q0)
    return (q[0] - p[0]) * (q0[0] - p0[0]) + (q[1] - p[1]) * (q0[1] - p0[1]) <= 0 or new < min(old, 0.2) - 1e-6


def cross(p, u, q, v):
    k = u[0] * v[1] - u[1] * v[0]
    if abs(k) < 1e-6:
        return None
    t = ((q[0] - p[0]) * v[1] - (q[1] - p[1]) * v[0]) / k
    return (p[0] + t * u[0], p[1] + t * u[1])


def main():
    limit = float(sys.argv[1]) if len(sys.argv) > 1 else 50
    board, tracks = W.Board(), W.load_tracks()
    pads = [p for p in board.pads.values()] + [v for v in board.vias]
    grid = {}
    for p in pads:
        grid.setdefault((int(p[0] // 2), int(p[1] // 2)), set()).add(tuple(p[:3]))
    legs = []                            # [layer, net, points, track, leg]
    for i, t in enumerate(tracks):
        for j, (layer, xy, net) in enumerate(W.legs(board, t)):
            legs.append([layer, net, [tuple(p) for p in xy], i, j])
    first = [list(l[2]) for l in legs]

    def near_pads(a, b, net):
        out = set()
        for i in range(int((min(a[0], b[0]) - 1) // 2), int((max(a[0], b[0]) + 1) // 2) + 1):
            for j in range(int((min(a[1], b[1]) - 1) // 2), int((max(a[1], b[1]) + 1) // 2) + 1):
                out |= {p for p in grid.get((i, j), ()) if p[2] != net}
        return out

    def near_legs(n, a, b):
        x0, x1, y0, y1 = min(a[0], b[0]) - 0.8, max(a[0], b[0]) + 0.8, min(a[1], b[1]) - 0.8, max(a[1], b[1]) + 0.8
        for m, o in enumerate(legs):
            if o[0] != legs[n][0] or o[1] == legs[n][1]:
                continue
            for k, (c, d) in enumerate(zip(o[2], o[2][1:])):
                if max(c[0], d[0]) > x0 and min(c[0], d[0]) < x1 and max(c[1], d[1]) > y0 and min(c[1], d[1]) < y1:
                    yield m, k, c, d

    def cost(pts, net, pp, tt):
        total, pin, track = 0.0, 9.0, 9.0
        for a, b in zip(pts, pts[1:]):
            for p in pp:
                d = W.point_segment(p[:2], a, b)
                pin = min(pin, d)
                if d < WANT:
                    total += 100 * (WANT - d) ** 2
            for c, e in tt:
                d = W.segment_distance(a, b, c, e)
                track = min(track, d)
                if d < 0.36:
                    total += (0.36 - d) ** 2
        return total, pin, track

    def tight():                         # pieces too near to a pin and the pieces next to them
        out = set()
        for n, l in enumerate(legs):
            for k, (a, b) in enumerate(zip(l[2], l[2][1:])):
                if any(W.point_segment(p[:2], a, b) < WANT - 0.02 for p in near_pads(a, b, l[1])):
                    out.add((n, k))
        for _ in range(3):
            more = set()
            for n, k in out:
                a, b = legs[n][2][k], legs[n][2][k + 1]
                more |= {(m, q) for m, q, c, d in near_legs(n, a, b) if W.segment_distance(a, b, c, d) < 0.3}
            out |= more
        return out

    start, moves, turn = time.time(), 0, 0
    while time.time() - start < limit:
        done = 0
        for n, k in sorted(tight()):
            if time.time() - start > limit:
                break
            layer, net, pts = legs[n][:3]
            if not 0 < k < len(pts) - 2:
                continue                 # the pieces at the pins stay
            a, b = pts[k], pts[k + 1]
            u = (b[0] - a[0], b[1] - a[1])
            size = max(abs(u[0]), abs(u[1]))
            before, after = pts[k - 1], pts[k + 2]
            box = [before, a, b, after]
            lo, hi = (min(p[0] for p in box), min(p[1] for p in box)), (max(p[0] for p in box), max(p[1] for p in box))
            pp = near_pads(lo, hi, net)
            tt = [(c, d) for _, _, c, d in near_legs(n, lo, hi)]
            best = cost(box, net, pp, tt)
            old = best
            chosen = None
            for s in STEPS:
                m = (a[0] - u[1] / size * s, a[1] + u[0] / size * s)      # whole steps in x or y also for 45 degrees
                p = cross(m, u, before, (a[0] - before[0], a[1] - before[1]))
                q = cross(m, u, after, (b[0] - after[0], b[1] - after[1]))
                if not p or not q:
                    continue
                if any(turned(x, y, x0, y0) for x, y, x0, y0 in ((before, p, before, a), (p, q, a, b), (q, after, b, after))):
                    continue             # a piece would vanish or get too short
                if any(not (EDGE[0] < x < EDGE[1] and EDGE[2] < y < EDGE[3]) for x, y in (p, q)):
                    continue
                c = cost([before, p, q, after], net, pp, tt)
                if c[0] < best[0] - 1e-5 and c[1] >= min(old[1], WANT - 0.01) - 1e-6 and c[2] >= min(old[2], HARD_TRACK) - 1e-6:
                    best, chosen = c, (p, q)
            if chosen:
                pts[k], pts[k + 1] = chosen
                done += 1
        moves += done
        turn += 1
        if not done:
            break
    changed = 0
    for l, f in zip(legs, first):
        if l[2] != f:
            changed += 1
            leg = tracks[l[3]]['legs'][l[4]]
            leg[2:-1] = [[round(x, 4), round(y, 4)] for x, y in l[2][1:-1]]
    open(W.TRACKS, 'w').write('{\n "tracks": [\n' + ',\n'.join('  ' + json.dumps(t) for t in tracks) + '\n ]\n}\n')
    print('%d rounds, %d moves, %d tracks changed, %d pieces still nearer than %.2f u to a pin'
          % (turn, moves, changed, len(tight()), WANT - 0.02))


main()
