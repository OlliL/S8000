#!/usr/bin/env python3
"""Draws a part of the board.   picture.py OUT.svg X0 X1 Y0 Y1 [both|1|2|all]

inner1 red, inner2 blue, open connections thin dashed orange, with 'all' also the outer tracks in grey. Lists pins with nets.
Any browser opens the file; to PNG for example with: rsvg-convert OUT.svg -o OUT.png"""
import sys
import wdc_board as W
from open_connections import open_list

if len(sys.argv) < 6:
    raise SystemExit(__doc__)
out, (x0, x1, y0, y1), what = sys.argv[1], map(float, sys.argv[2:6]), (sys.argv[6:] or ['both'])[0]
S = 40
board, tracks = W.Board(), W.load_tracks()
P = lambda p: ((p[0] - x0) * S, (y1 - p[1]) * S)
inside = lambda p: x0 <= p[0] <= x1 and y0 <= p[1] <= y1
svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" font-family="sans-serif">' % ((x1 - x0) * S, (y1 - y0) * S),
       '<rect width="100%" height="100%" fill="white"/>']


def line(a, b, colour, width, extra=''):
    svg.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="%g" stroke-linecap="round" %s/>' % (*P(a), *P(b), colour, width, extra))


if what == 'all':
    for l, a, b, _ in board.segments:
        if l in ('F.Cu', 'B.Cu'):
            line(a, b, '#bbb' if l == 'B.Cu' else '#ddd', 4)
for n, (x, y, net) in board.pads.items():
    if inside((x, y)):
        svg.append('<circle cx="%.1f" cy="%.1f" r="9" fill="%s"/>' % (*P((x, y)), '#9c9' if n[0] == '@' else '#ccc'))
        svg.append('<text x="%.1f" y="%.1f" font-size="8" text-anchor="middle">%s</text>' % (P((x, y))[0], P((x, y))[1] + 3, n if n[0] != '@' else ''))
        svg.append('<text x="%.1f" y="%.1f" font-size="6" text-anchor="middle" fill="#666">%s</text>' % (P((x, y))[0], P((x, y))[1] + 16, net.split('/')[-1][:12].replace('&', '&amp;').replace('<', '&lt;')))
for d, a, b, net in open_list(board, tracks):
    line(board.pads[a][:2], board.pads[b][:2], '#f90', 1, 'stroke-dasharray="4 4"')
for t in tracks:
    for layer, xy, _ in W.legs(board, t):
        if what in ('both', 'all', str(layer)):
            for a, b in zip(xy, xy[1:]):
                line(a, b, '#d00' if layer == 1 else '#05d', 4, 'stroke-opacity="0.75"')
open(out, 'w', encoding='utf-8').write('\n'.join(svg + ['</svg>']))
print('written:', out)
