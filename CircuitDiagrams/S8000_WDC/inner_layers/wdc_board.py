"""Common part of the inner layer tools: reads the KiCad board, needs only the Python standard library.

Coordinates: grid units u = 2.54 mm (0.1 inch), x to the right, y UP. U31-15 is at (74.5, 46).
A place is a pin ("U31-15") or an original via, written with its coordinates ("@51,37.25").
"""
import hashlib, json, math, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
BOARD = os.path.join(HERE, '..', 'S8000_WDC.kicad_pcb')
TRACKS = os.path.join(HERE, 'inner_tracks.json')
LAYER = {1: 'In2.Cu', 2: 'In3.Cu'}      # 1 = Signal.inner1 (vertical), 2 = Signal.inner2 (horizontal)
WIDTH = 0.25                            # mm, like the outer tracks
PLANES = ('GND', '+5V')                 # connected by the supply layers
# Fingerprint of the approved outer layers (F.Cu, B.Cu and the 376 vias, commit 5b604e5)
OUTSIDE = '9045d794c8dab02d'


def to_u(x, y):
    return round((x - 50.165) / 2.54 - 2.75, 4), round(63 - (y - 38.1) / 2.54, 4)


def to_mm(x, y):
    return round((x + 2.75) * 2.54 + 50.165, 4), round((63 - y) * 2.54 + 38.1, 4)


def parse(text):
    """S-expression -> nested lists"""
    stack = [[]]
    for m in re.finditer(r'"((?:[^"\\]|\\.)*)"|([()])|([^\s()"]+)', text):
        if m[2] == '(':
            stack.append([])
        elif m[2] == ')':
            done = stack.pop()
            stack[-1].append(done)
        else:
            stack[-1].append(m[3] if m[3] is not None else m[1])
    return stack[0][0]


def sub(node, key):
    return next((c for c in node if isinstance(c, list) and c and c[0] == key), None)


class Board:
    def __init__(self, path=BOARD):
        self.path = path
        self.text = open(path, encoding='utf-8').read()
        tree = parse(self.text)
        # name -> (x, y, net); (layer, a, b, net); (x, y, net); mechanical holes (x, y, smallest distance of a track, all in u)
        self.pads, self.segments, self.vias, self.holes = {}, [], [], []
        for n in tree:
            if not isinstance(n, list):
                continue
            if n[0] == 'footprint':
                self._footprint(n)
            elif n[0] == 'segment':
                a, b = (to_u(*map(float, sub(n, k)[1:3])) for k in ('start', 'end'))
                self.segments.append((sub(n, 'layer')[1], a, b, sub(n, 'net')[-1]))
            elif n[0] == 'via':
                x, y = to_u(*map(float, sub(n, 'at')[1:3]))
                self.vias.append((x, y, sub(n, 'net')[-1]))
        for x, y, net in self.vias:
            self.pads['@%g,%g' % (round(x, 3), round(y, 3))] = (x, y, net)

    def _footprint(self, n):
        ref = next(p[2] for p in n if isinstance(p, list) and p[0] == 'property' and p[1] == 'Reference')
        at = [float(v) for v in sub(n, 'at')[1:]] + [0]
        w = math.radians(at[2])
        for p in n:
            if isinstance(p, list) and p[0] == 'pad':
                px, py = (float(v) for v in sub(p, 'at')[1:3])
                x = at[0] + px * math.cos(w) + py * math.sin(w)
                y = at[1] - px * math.sin(w) + py * math.cos(w)
                if p[2] == 'np_thru_hole':
                    self.holes.append((*to_u(x, y), (float(sub(p, 'drill')[1]) / 2 + 0.2 + WIDTH / 2 + 0.1) / 2.54))
                    continue
                net = sub(p, 'net')
                self.pads['%s-%s' % (ref, p[1].upper())] = (*to_u(x, y), net[-1] if net else '')

    def fingerprint(self):
        rows = [repr((l, *sorted((a, b)), n)) for l, a, b, n in self.segments if l in ('F.Cu', 'B.Cu')]
        rows += [repr(('via',) + v) for v in self.vias]
        return hashlib.sha256('\n'.join(sorted(rows)).encode()).hexdigest()[:16]

    def check_outside(self):
        if self.fingerprint() != OUTSIDE:
            raise SystemExit('STOP: the outer layers or vias differ from the approved state (%s)' % self.path)

    def place(self, name):
        """'U31-15', '@51,37.25' or the nearest via within 0.1 u"""
        if name in self.pads:
            return self.pads[name]
        if name[0] == '@':
            x, y = map(float, name[1:].split(','))
            best = min(self.vias, key=lambda v: math.dist(v[:2], (x, y)))
            if math.dist(best[:2], (x, y)) < 0.1:
                return best
        raise SystemExit('unknown place: ' + name)


def load_tracks():
    """inner_tracks.json -> list of tracks, see INNER_LAYERS.md"""
    return json.load(open(TRACKS, encoding='utf-8'))['tracks']


def legs(board, track):
    """[(layer, [(x, y), ...], net)]; places are replaced by their coordinates"""
    out = []
    for layer, *points in track['legs']:
        xy = [tuple(board.place(p)[:2]) if isinstance(p, str) else tuple(p) for p in points]
        first = next((p for p in points if isinstance(p, str)), None)
        out.append((layer, xy, board.place(first)[2] if first else '?'))
    return out


def point_segment(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = dx * dx + dy * dy
    t = max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / length)) if length else 0
    return math.dist(p, (a[0] + t * dx, a[1] + t * dy))


def segment_distance(a, b, c, d):
    side = lambda p, q, r: (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    if side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0:
        return 0.0
    return min(point_segment(a, c, d), point_segment(b, c, d), point_segment(c, a, b), point_segment(d, a, b))
