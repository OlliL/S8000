#!/usr/bin/env python3
"""Checks inner_tracks.json against the drawing rules in INNER_LAYERS.md. Reports only, changes nothing.

ERROR = must not stay. LOOK = a rule with exceptions, a human has to agree ("ok" in the track names the reason)."""
import math, sys
import wdc_board as W

MM = 2.54
PAD, ROW, TRACK, DIAGONAL = 1.1 / MM, 1.9 / MM, 0.6 / MM, 3.0   # u


def near(a, b, c, d, r):
    """quick test: can a-b and c-d be closer than r? (boxes around both)"""
    return (max(a[0], b[0]) + r >= min(c[0], d[0]) and max(c[0], d[0]) + r >= min(a[0], b[0])
            and max(a[1], b[1]) + r >= min(c[1], d[1]) and max(c[1], d[1]) + r >= min(a[1], b[1]))


def check(board, tracks):
    out = []
    pads = [(n, *p) for n, p in board.pads.items()]
    pins = {(round(x, 3), round(y, 3)): net for n, x, y, net in pads if n[0] != '@'}
    done = []
    for k, t in enumerate(tracks):
        name = '%d %s' % (k + 1, t.get('name') or ' - '.join(str(p) for p in (t['legs'][0][1], t['legs'][-1][-1])))

        def report(kind, text, at):
            if kind == 'LOOK' and t.get('ok'):
                return
            out.append('%-5s %s: %s at (%g, %g)' % (kind, name, text, *at))
        joint = tuple(t['branch']) if t.get('branch') else None     # the one place where this track may join another one
        nets = set()
        for (layer, *raw), (_, xy, net) in zip(t['legs'], W.legs(board, t)):
            for p, q in ((raw[0], xy[0]), (raw[-1], xy[-1])):
                if not isinstance(p, str) and q != joint:
                    report('ERROR', 'leg does not end at a pin or via', q)
            nets |= {board.place(p)[2] for p in raw if isinstance(p, str)}
            main = 1 if layer == 1 else 0
            total = [xy[-1][0] - xy[0][0], xy[-1][1] - xy[0][1]]
            if abs(total[1 - main]) > abs(total[main]):
                report('LOOK', 'runs mainly across the direction of inner%d' % layer, xy[0])
            steps = [(b[0] - a[0], b[1] - a[1]) for a, b in zip(xy, xy[1:])]
            if len({d[main] > 0 for d in steps if abs(d[main]) > 1e-6}) > 1:
                report('LOOK', 'goes back and forth in ' + 'xy'[main], xy[0])
            for i, ((a, b), d) in enumerate(zip(zip(xy, xy[1:]), steps)):
                length = math.hypot(*d)
                diagonal = abs(abs(d[0]) - abs(d[1])) < 1e-6
                if min(abs(d[0]), abs(d[1])) > 1e-6 and not diagonal:
                    report('ERROR', 'not horizontal, vertical or 45 degrees', a)
                if diagonal and length > DIAGONAL:
                    report('LOOK', 'long diagonal (%.1f u)' % length, a)
                if i and (d[0] * steps[i - 1][0] + d[1] * steps[i - 1][1]) < 1e-6 and not isinstance(raw[i], str):
                    report('ERROR', 'corner of 90 degrees or sharper', a)
                own = [(x, y) for n, x, y, pn in pads if pn == net and min(math.dist((x, y), a), math.dist((x, y), b)) < 0.6]
                for x, y, r in board.holes:
                    if W.point_segment((x, y), a, b) < r:
                        report('ERROR', 'too close to the mechanical hole', (x, y))
                for n, x, y, pn in pads:
                    if pn == net or not near(a, b, (x, y), (x, y), 1.0):
                        continue
                    dist = W.point_segment((x, y), a, b)
                    if dist < PAD - 1e-3:
                        report('ERROR', 'only %.2f mm to %s' % (dist * MM, n), (x, y))
                    if abs(d[1]) < 1e-6 and length > 0.6 and dist < ROW - 1e-3 and n[0] == 'U' and not own:
                        report('LOOK', 'only %.2f mm along the pin row at %s' % (dist * MM, n), (x, y))
                for (x, y), pn in pins.items():          # gaps between two neighbouring pins
                    if not near(a, b, (x, y), (x + 1, y + 1), 0.1):
                        continue
                    for g, ax in (((x + 1, y), 0), ((x, y + 1), 1)):
                        if g not in pins or net in (pn, pins[g]):
                            continue
                        mid = (x + 0.5, y) if ax == 0 else (x, y + 0.5)
                        c, e = ((x + 0.1, y), (x + 0.9, y)) if ax == 0 else ((x, y + 0.1), (x, y + 0.9))
                        if W.segment_distance(a, b, c, e) < 1e-6 and (abs(d[ax]) > 1e-6 or abs(a[ax] - mid[ax]) > 1e-3):
                            report('ERROR', 'not straight and centred between two pins', mid)
            if len(xy) > 2 or not (isinstance(raw[0], str) and isinstance(raw[-1], str)):
                for p, q, d in ((raw[0], xy[0], steps[0]), (raw[-1], xy[-1], steps[-1])):
                    if isinstance(p, str) and p[0] == 'U' and (abs(d[0]) > 1e-6 or abs(d[1]) < 0.5 - 1e-6):
                        report('LOOK', 'does not leave %s perpendicular for 0.5 u' % p, q)
            for a, b in zip(xy, xy[1:]):
                for l2, c, e, n2, other in done:
                    if l2 != layer or n2 == net and other == k or not near(a, b, c, e, TRACK):
                        continue
                    dist = W.segment_distance(a, b, c, e)
                    if n2 != net and dist < TRACK - 1e-3:
                        report('ERROR', ('crosses' if dist < 0.1 else 'only %.2f mm to' % (dist * MM)) + ' track %d' % (other + 1), a)
                    elif n2 == net and dist < 1e-3 and not (joint and W.point_segment(joint, a, b) < 0.02 and W.point_segment(joint, c, e) < 0.02) and not any(pn == net and W.point_segment((x, y), a, b) < 0.02 and W.point_segment((x, y), c, e) < 0.02 for _, x, y, pn in pads):
                        report('ERROR', 'branch: touches track %d away from a pin or via' % (other + 1), a)
            done += [(layer, a, b, net, k) for a, b in zip(xy, xy[1:])]
        if len(nets) != 1:
            out.append('ERROR %s: connects different nets %s' % (name, sorted(nets)))
        for (_, a, _), (_, b, _) in zip(W.legs(board, t), W.legs(board, t)[1:]):
            if math.dist(a[-1], b[0]) > 0.02:
                report('ERROR', 'legs do not meet', b[0])
    return sorted(set(out))


if __name__ == '__main__':
    board = W.Board()
    board.check_outside()
    res = check(board, W.load_tracks())
    print('\n'.join(res))
    n = sum(r.startswith('ERROR') for r in res)
    print('%d errors, %d places to look at' % (n, len(res) - n))
    sys.exit(n > 0)
