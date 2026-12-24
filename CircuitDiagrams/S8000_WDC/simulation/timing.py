"""Draws timing diagrams of simulated signals as SVG."""
import os
import sys
from html import escape

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'theory'))
from lang import tr  # noqa: E402

LEFT, RIGHT, ROW, HEAD = 200, 20, 30, 46
INK, GRID, SOFT, MARK = '#1f2933', '#d9dee4', '#6b7785', '#b4441c'


class Diagram:
    def __init__(self, sim, title, t0, start, end, width=1040, tick=None):
        """start and end are relative to t0; times in the picture count from t0."""
        self.s, self.title, self.t0, self.a, self.b, self.w = sim, title, t0, t0 + start, t0 + end, width
        self.rows, self.marks, self.spans = [], [], []
        self.tick = tick

    def sig(self, ref, label=None, pin=''):
        self.rows.append(('sig', ref, label or ref, pin))
        return self

    def bus(self, refs, label, pin='', digits=None, fmt=None):
        self.rows.append(('bus', refs, label, pin, digits or (len(refs) + 3) // 4, fmt))
        return self

    def gap(self, text):
        self.rows.append(('gap', text))
        return self

    def mark(self, t, text):
        self.marks.append((t, text))
        return self

    def span(self, t1, t2, row, text):
        """Duration arrow below the signal with this label."""
        self.spans.append((t1, t2, row, text))
        return self

    def x(self, t):
        return LEFT + (t - self.a) / (self.b - self.a) * (self.w - LEFT - RIGHT)

    def level(self, net, t):
        v = None
        for tt, vv in self.s.trace[net]:
            if tt > t:
                return v if v is not None else 1 - vv
            v = vv
        return self.s.val[net] if v is None else v

    def is_z(self, net, t):
        z = True
        for tt, zz in self.s.floating[net]:
            if tt > t:
                break
            z = zz
        return z and net not in self.s.const

    def text(self, x, y, s, size=12, color=INK, anchor='start', extra=''):
        return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{color}" '
                f'text-anchor="{anchor}"{extra}>{escape(tr(s))}</text>')

    def save(self, path):
        h = HEAD + ROW * len(self.rows) + 34
        o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{h}" '
             f'viewBox="0 0 {self.w} {h}" font-family="Arial, Helvetica, Liberation Sans, sans-serif">',
             f'<rect width="{self.w}" height="{h}" fill="#ffffff"/>',
             self.text(12, 18, self.title, 14, extra=' font-weight="bold"')]
        span = self.b - self.a
        tick = self.tick or next(k for k in (50, 100, 200, 500, 1000, 2000, 5000, 1e4, 2e4, 5e4, 1e5) if span / k <= 14)
        bottom = HEAD + ROW * len(self.rows)
        k = int(-(-(self.a - self.t0) // tick))
        while self.t0 + k * tick <= self.b:
            x = self.x(self.t0 + k * tick)
            o.append(f'<path d="M{x:.1f} {HEAD - 4}V{bottom + 6}" stroke="{GRID}"/>')
            v = k * tick + 0.0
            o.append(self.text(x, bottom + 20, f'{v / 1000:g}' if tick >= 500 else f'{v:g}', 11, SOFT, 'middle'))
            k += 1
        o.append(self.text(12, bottom + 20, 'time in µs' if tick >= 500 else 'time in ns', 11, SOFT))
        at = {}
        for i, r in enumerate(self.rows):
            y = HEAD + ROW * i
            hi, lo, mid = y + 6, y + 23, y + 14.5
            if r[0] == 'gap':
                o.append(self.text(12, y + 20, r[1], 12, SOFT, extra=' font-style="italic"'))
                continue
            at[r[2]] = y
            o.append(self.text(12, y + 19, r[2], 12))
            if r[3]:
                o.append(self.text(LEFT - 10, y + 19, r[3], 10, SOFT, 'end'))
            if r[0] == 'sig':
                net = self.s.net(r[1])
                v = self.level(net, self.a)
                d = f'M{LEFT} {hi if v else lo}'
                for t, vv in self.s.trace[net]:
                    if self.a < t < self.b:
                        d += f'H{self.x(t):.1f}V{hi if vv else lo}'
                d += f'H{self.x(self.b):.1f}'
                o.append(f'<path d="{d}" fill="none" stroke="{INK}" stroke-width="1.5"/>')
            else:
                o += self.draw_bus(r, hi, lo, mid)
        for t, text in self.marks:
            x = self.x(t)
            o.append(f'<path d="M{x:.1f} {HEAD - 8}V{bottom + 4}" stroke="{MARK}" stroke-dasharray="4 3"/>')
            o.append(self.text(x, HEAD - 12, text, 11, MARK, 'middle'))
        for t1, t2, row, text in self.spans:
            y, x1, x2 = at[row] + 27, self.x(t1), self.x(t2)
            o.append(f'<path d="M{x1:.1f} {y - 3}v6M{x1:.1f} {y}H{x2:.1f}m0 -3v6" fill="none" stroke="{MARK}"/>')
            o.append(self.text(x2 + 4, y + 4, text, 10, MARK))
        o.append('</svg>')
        with open(path, 'w') as f:
            f.write('\n'.join(o) + '\n')

    def draw_bus(self, r, hi, lo, mid):
        nets = [self.s.net(n) for n in r[1]]
        cuts = sorted({self.a, self.b} | {t for n in nets for t, _ in self.s.trace[n] + self.s.floating[n]
                                          if self.a < t < self.b})
        merged = []                             # (t1, t2, text), text None = floating
        for t1, t2 in zip(cuts, cuts[1:]):
            m = (t1 + t2) / 2
            if all(self.is_z(n, m) for n in nets):
                v = None
            else:
                v = sum(self.level(n, m) << k for k, n in enumerate(nets))
                v = r[5](v) if r[5] else f'{v:0{r[4]}X}'
            if merged and merged[-1][2] == v:
                merged[-1][1] = t2
            else:
                merged.append([t1, t2, v])
        o, late = [], []
        for i, (t1, t2, v) in enumerate(merged):
            x1, x2 = self.x(t1), self.x(t2)
            if v is None:
                o.append(f'<path d="M{x1:.1f} {mid}H{x2:.1f}" stroke="{SOFT}" stroke-dasharray="2 2"/>')
                continue
            s = min(3, (x2 - x1) / 2)
            o.append(f'<path d="M{x1:.1f} {mid}L{x1 + s:.1f} {hi}H{x2 - s:.1f}L{x2:.1f} {mid}L{x2 - s:.1f} {lo}'
                     f'H{x1 + s:.1f}Z" fill="#eef3f8" stroke="{INK}"/>')
            if x2 - x1 > 7 * len(v) + 4:
                o.append(self.text((x1 + x2) / 2, mid + 4, v, 11, anchor='middle'))
            elif x2 - x1 >= 4:                  # too narrow: write the value beside it, where the bus is floating
                w = 7 * len(v) + 3

                def free(k):
                    return 0 <= k < len(merged) and merged[k][2] is None and self.x(merged[k][1]) - self.x(merged[k][0]) > w + 3
                if free(i + 1) or free(i - 1):
                    left = x2 + 1 if free(i + 1) else x1 - 1 - w
                    late.append(f'<rect x="{left:.1f}" y="{hi + 2}" width="{w}" height="13" fill="#ffffff"/>')
                    late.append(self.text(left + w / 2, mid + 4, v, 11, anchor='middle'))
        return o + late
