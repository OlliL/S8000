#!/usr/bin/env python3
"""Writes the board with the tracks of inner_tracks.json.   write_board.py TARGET.kicad_pcb

Replaces only the tracks on the two inner signal layers. Outer layers, vias and everything else stay as they are,
this is checked with a fingerprint before and after. Close KiCad before writing into the project."""
import re, sys, uuid
import wdc_board as W

if len(sys.argv) != 2:
    raise SystemExit(__doc__)
board = W.Board()
board.check_outside()
text = re.sub(r'\n\t\(segment\n(?:\t\t[^\n]*\n)*?\t\t\(layer "(?:%s)"\)\n(?:\t\t[^\n]*\n)*?\t\)' % '|'.join(map(re.escape, W.LAYER.values())), '', board.text)
rows = []
for t in W.load_tracks():
    for layer, xy, net in W.legs(board, t):
        for a, b in zip(xy, xy[1:]):
            data = '(start %g %g) (end %g %g)' % (*W.to_mm(*a), *W.to_mm(*b))
            start, end = data.split(') (end')[0] + ')', '(end' + data.split(') (end')[1]
            rows.append('\t(segment\n\t\t%s\n\t\t%s\n\t\t(width %g)\n\t\t(layer "%s")\n\t\t(net "%s")\n\t\t(uuid "%s")\n\t)\n'
                        % (start, end, W.WIDTH, W.LAYER[layer], net, uuid.uuid5(uuid.NAMESPACE_OID, data + str(layer) + net)))
end = text.rstrip().rfind(')')
open(sys.argv[1], 'w', encoding='utf-8').write(text[:end] + ''.join(rows) + text[end:])
new = W.Board(sys.argv[1])
new.check_outside()
assert sum(s[0] in W.LAYER.values() for s in new.segments) == len(rows) and new.pads == board.pads
print('written:', sys.argv[1], '-', len(rows), 'inner segments, outside unchanged')
