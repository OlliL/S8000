#!/usr/bin/env python3
"""Lists the connections that are still open, shortest first.   open_connections.py [max. length in u] [name filter]

Counts what the outer tracks, the supply layers and inner_tracks.json connect. Length = straight distance in u."""
import collections, math, sys
import wdc_board as W


def groups(board, tracks):
    """net -> list of groups of places that are already connected"""
    names = [n for n, p in board.pads.items() if p[2] and p[2] not in W.PLANES and not p[2].startswith('unconnected-')]
    items = [('pad', board.pads[n][:2], board.pads[n][:2], board.pads[n][2]) for n in names]
    items += [s for s in board.segments if s[0] in ('F.Cu', 'B.Cu')]
    for t in tracks:
        for layer, xy, net in W.legs(board, t):
            items += [(W.LAYER[layer], a, b, net) for a, b in zip(xy, xy[1:])]
    parent = list(range(len(items)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    by_net = collections.defaultdict(list)
    for i, it in enumerate(items):
        by_net[it[3]].append(i)
    for ids in by_net.values():
        for k, i in enumerate(ids):
            for j in ids[:k]:
                a, b = items[i], items[j]
                if find(i) != find(j) and (a[0] == b[0] or 'pad' in (a[0], b[0])) and W.segment_distance(a[1], a[2], b[1], b[2]) < 0.02:
                    parent[find(i)] = find(j)
    out = collections.defaultdict(lambda: collections.defaultdict(list))
    for i, n in enumerate(names):
        out[items[i][3]][find(i)].append(n)
    return {net: list(g.values()) for net, g in out.items()}


def open_list(board, tracks):
    out = []
    for net, gs in groups(board, tracks).items():
        while len(gs) > 1:
            d, a, b, i, j = min((math.dist(board.pads[a][:2], board.pads[b][:2]), a, b, i, j)
                                for i in range(len(gs)) for j in range(i) for a in gs[i] for b in gs[j])
            out.append((round(d, 2), a, b, net))
            gs[j] += gs.pop(i)
    return sorted(out)


if __name__ == '__main__':
    board = W.Board()
    rows = open_list(board, W.load_tracks())
    limit = float(sys.argv[1]) if len(sys.argv) > 1 else 1e9
    text = sys.argv[2] if len(sys.argv) > 2 else ''
    for d, a, b, net in rows:
        if d <= limit and text in ' '.join((a, b, net)):
            print('%6.2f  %-10s %-10s %-28s (%g, %g) - (%g, %g)' % (d, a, b, net, *board.pads[a][:2], *board.pads[b][:2]))
    print('open in total:', len(rows))
