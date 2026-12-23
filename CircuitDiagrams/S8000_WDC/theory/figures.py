#!/usr/bin/env python3
"""Draws the block and sequence diagrams of ../THEORY_OF_OPERATION.md (based on SysML).

    python3 figures.py
"""
import os
import re
from html import escape

HERE = os.path.dirname(os.path.abspath(__file__))
INK, SOFT, DATA, ADDR, CTRL = '#1f2933', '#5f6b78', '#1f6fb2', '#c0392b', '#1f2933'
HOST, CORE, DISK, OUT = '#e3eefa', '#fdf1d8', '#e2f3e6', '#f1f3f5'


def bold_part(m):
    """**word** in a text is printed bold and dark."""
    return f'<tspan font-weight="bold" fill="{INK}">{m[1]}</tspan>'


class Svg:
    def __init__(self, w, h, title):
        self.w, self.h = w, h
        self.behind = None                              # where the text backgrounds go, if not in place
        self.o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
                  'font-family="Arial, Helvetica, Liberation Sans, sans-serif">', f'<rect width="{w}" height="{h}" fill="#ffffff"/>']
        self.text(20, 28, title, 16, bold=True)

    def text(self, x, y, s, size=12, color=INK, anchor='start', bold=False, back=False, italic=False):
        if back:                                        # white background, so that lines do not cross the text
            w = len(s) * size * 0.62
            x0 = {'start': x, 'middle': x - w / 2, 'end': x - w}[anchor]
            (self.o if self.behind is None else self.behind).append(f'<rect x="{x0 - 2:.1f}" y="{y - size + 1:.1f}" width="{w + 4:.1f}" height="{size + 1}" fill="#ffffff"/>')
        self.o.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}"'
                      f'{" font-weight=\"bold\"" if bold else ""}{" font-style=\"italic\"" if italic else ""}>{re.sub(r"[*]{2}(.+?)[*]{2}", bold_part, escape(s))}</text>')

    def rect(self, x, y, w, h, fill, stroke=INK, sw=1.3, r=0, dash=''):
        d = f' stroke-dasharray="{dash}"' if dash else ''
        self.o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')

    def head(self, x, y, d, color, s):
        a = {'r': ((-2 * s, -s), (-2 * s, s)), 'l': ((2 * s, -s), (2 * s, s)),
             'd': ((-s, -2 * s), (s, -2 * s)), 'u': ((-s, 2 * s), (s, 2 * s))}[d]
        self.o.append(f'<path d="M{x} {y}L{x + a[0][0]} {y + a[0][1]}L{x + a[1][0]} {y + a[1][1]}Z" fill="{color}"/>')

    def line(self, pts, data=False, start=False, end=True, dash='', color=None, halo=False):
        """Orthogonal connection; data = wide line, halo = passes over another line."""
        c, w, s = (DATA, 5, 7) if data else (CTRL, 1.5, 4)
        color = color or c

        def dirn(a, b):
            return ('r' if b[0] > a[0] else 'l') if a[1] == b[1] else ('d' if b[1] > a[1] else 'u')
        p = [list(q) for q in pts]
        step = {'r': (1, 0), 'l': (-1, 0), 'd': (0, 1), 'u': (0, -1)}
        d1, d2 = dirn(pts[1], pts[0]), dirn(pts[-2], pts[-1])
        if start:
            p[0] = [p[0][k] - step[d1][k] * 2 * s for k in (0, 1)]
        if end:
            p[-1] = [p[-1][k] - step[d2][k] * 2 * s for k in (0, 1)]
        d = f' stroke-dasharray="{dash}"' if dash else ''
        if halo:
            self.o.append(f'<path d="M{"L".join(f"{a} {b}" for a, b in p)}" fill="none" stroke="#ffffff" stroke-width="{w + 8}"/>')
        self.o.append(f'<path d="M{"L".join(f"{a} {b}" for a, b in p)}" fill="none" stroke="{color}" stroke-width="{w}"{d}/>')
        if start:
            self.head(*pts[0], d1, color, s)
        if end:
            self.head(*pts[-1], d2, color, s)

    def save(self, name):
        if self.behind is not None:
            k = self.o.index('<!-- behind -->')
            self.o[k:k + 1] = self.behind
        with open(os.path.join(HERE, name), 'w') as f:
            f.write('\n'.join(self.o + ['</svg>']) + '\n')


def board():
    g = Svg(1520, 950, 'WDC board: internal block diagram')

    def block(x, y, w, h, fill, name, lines, parts):
        g.rect(x, y, w, h, fill, r=4)
        ty = y + h / 2 - (len(lines) + 1) * 8.5 + 4
        g.text(x + w / 2, ty, name, 14 if len(name) * 8 < w + 10 else 12.5, anchor='middle', bold=True)
        for k, s in enumerate(lines):
            g.text(x + w / 2, ty + 18 + 16 * k, s, 11.5, anchor='middle')
        g.text(x + w / 2, ty + 20 + 16 * len(lines), parts, 10, SOFT, 'middle')

    def label(x, y, s, color=INK, anchor='middle'):
        g.text(x, y, s, 11, color, anchor, bold=color != INK)

    def data(pts, x, y, s, both=True, **k):
        g.line(pts, True, both, **k)
        label(x, y, s, k.get('color', DATA))

    g.rect(190, 50, 1140, 835, 'none', SOFT, 1.5, dash='7 4')
    g.text(202, 70, 'WDC board', 13, SOFT, bold=True)
    for x, t in ((465, 'Host side'), (850, 'Core'), (1170, 'Disk side')):
        g.text(x, 78, t, 13, SOFT, 'middle', italic=True)
    # data
    data([(120, 315), (260, 315)], 156, 304, '16 bit', color=ADDR)
    data([(120, 355), (260, 355)], 156, 344, '16 bit')
    data([(400, 180), (510, 180)], 440, 169, '8 bit')
    data([(400, 220), (510, 220)], 440, 209, '16 bit', False, color=ADDR)
    data([(510, 327), (400, 327)], 455, 316, '16 bit', False)
    data([(680, 197), (760, 197)], 720, 186, '8 bit')
    data([(760, 317), (680, 317)], 720, 306, '8 bit', False)
    data([(400, 492), (760, 492)], 560, 481, '16 bit data')
    data([(900, 492), (1080, 492)], 1022, 481, '16 bit')
    data([(1260, 492), (1400, 492)], 1294, 481, 'serial')
    data([(940, 197), (1080, 197)], 1010, 186, '8 bit')
    data([(800, 375), (800, 445)], 772, 414, '8 bit')
    # addresses
    data([(760, 680), (400, 680)], 560, 669, '16 bit address A0-A15', False, color=ADDR)
    data([(760, 350), (720, 350), (720, 632), (400, 632)], 560, 621, '8 bit address A16-A23', False, color=ADDR, halo=True)
    data([(330, 610), (330, 540)], 342, 580, '', False, color=ADDR)
    label(344, 579, 'A0-A15', ADDR, 'start')
    data([(260, 657), (120, 657)], 156, 646, '8 bit', False, color=ADDR)
    data([(830, 610), (830, 540)], 0, 0, '', False, color=ADDR)
    label(818, 579, 'address', ADDR, 'end')
    # control
    g.line([(120, 100), (595, 100), (595, 150)], start=True)
    label(204, 94, 'AS-, DS-, R/W-, status', anchor='start')
    g.line([(510, 295), (482, 295), (482, 125), (120, 125)], halo=True)
    label(204, 119, 'INT2-, interrupt chain', anchor='start')
    g.line([(120, 835), (510, 835)], start=True)
    label(204, 829, 'BUSREQ-, BAI-, BAO-, AS-, DS-, R/W-, WAIT-', anchor='start')
    g.line([(510, 785), (330, 785), (330, 705)])
    label(344, 779, 'drivers on', anchor='start')
    g.line([(660, 765), (660, 520), (400, 520)], halo=True)
    label(420, 514, 'direction', anchor='start')
    g.line([(680, 795), (800, 795), (800, 705)])
    label(690, 789, 'clock, BAI-', anchor='start')
    g.line([(900, 705), (900, 840), (680, 840)])
    label(690, 834, 'BUSREQ-, IORQ-, WR-', anchor='start')
    g.line([(922, 375), (922, 610)], start=True, halo=True)
    label(914, 399, 'program,', anchor='end')
    label(914, 413, 'BUSREQ-,', anchor='end')
    label(914, 427, 'BUSACK-', anchor='end')
    g.line([(940, 345), (980, 345), (980, 635), (1080, 635)], halo=True)
    label(990, 349, 'start read, start write', anchor='start')
    g.line([(1080, 680), (940, 680)])
    label(1010, 674, 'RDY: next word')
    g.line([(1170, 540), (1170, 610)], start=True)
    label(1180, 572, 'shift, CRC,', anchor='start')
    label(1180, 586, 'mark found', anchor='start')
    g.line([(1260, 197), (1400, 197)], start=True)
    g.line([(1260, 657), (1400, 657)], start=True)
    # blocks last: they cover the ends of the lines
    block(20, 85, 100, 780, OUT, 'S8000', ['ZBI bus'], 'connector P1')
    block(1400, 150, 100, 555, OUT, 'Drive', ['with adapter', 'board'], 'connector P2')
    block(260, 150, 140, 390, HOST, 'Bus transceivers', ['address and data', 'AD0-AD15'], 'sheet 6')
    block(260, 610, 140, 95, HOST, 'Address drivers', ['and latch A16-A23'], 'sheet 6')
    block(510, 150, 170, 95, HOST, 'Host registers', ['commands, status'], 'sheet 8')
    block(510, 280, 170, 95, HOST, 'Interrupt logic', ['request, identifier'], 'sheet 9')
    block(510, 765, 170, 100, HOST, 'Bus master control', ['bus request, timing', 'stops the DMA clock'], 'sheet 7')
    block(760, 150, 180, 225, CORE, 'Z80 computer', ['CPU, EPROM', 'CTC, PIO', 'runs the firmware'], 'sheets 2, 3')
    block(760, 445, 140, 95, CORE, 'Track buffer', ['14 KB RAM', 'and word latch'], 'sheets 4, 5')
    block(760, 610, 180, 95, CORE, 'Z80 DMA', ['counts words,', 'makes addresses'], 'sheet 3')
    block(1080, 150, 180, 95, DISK, 'Drive control', ['select, step, status'], 'sheet 12')
    block(1080, 445, 180, 95, DISK, 'Serial/parallel converter', ['shift registers,', 'word latches, CRC'], 'sheet 11')
    block(1080, 610, 180, 95, DISK, 'Disk sequencer', ['PROMs, word counter', 'knows the sector format'], 'sheet 10')

    # ports with the names of the signals
    for x, y in ((190, 100), (190, 125), (190, 315), (190, 355), (190, 657), (190, 835), (1330, 197), (1330, 492), (1330, 657)):
        g.rect(x - 6, y - 6, 12, 12, '#ffffff')
    for x, y, a in ((190, 355, ('AD0-AD15,', 'same lines')), (190, 657, ('AD16-AD23',)),
                    (1330, 197, ('select, step,', 'ready, fault')), (1330, 492, ('BI-DATA,', 'clocks')),
                    (1330, 657, ('sector pulse,', 'READ_ENABLE,', 'WRITE_ENABLE'))):
        for k, s in enumerate(a):
            g.text(x, y + 24 + 13 * k, s, 10, SOFT, 'middle', back=True)
    # legend
    y = 920
    g.line([(190, y), (250, y)], True, True)
    g.text(260, y + 4, 'data', 11)
    g.line([(330, y), (390, y)], True, color=ADDR)
    g.text(400, y + 4, 'address', 11)
    g.line([(490, y), (550, y)])
    g.text(560, y + 4, 'control', 11)
    g.rect(644, y - 6, 12, 12, '#ffffff')
    g.text(664, y + 4, 'port of the board', 11)
    for x, c, t in ((810, HOST, 'host side'), (920, CORE, 'core'), (1000, DISK, 'disk side'), (1100, OUT, 'outside the board')):
        g.rect(x, y - 8, 20, 15, c)
        g.text(x + 27, y + 4, t, 11)
    g.save('board.svg')


def read_command():
    names = [('Host', 'memory', OUT), ('Host CPU', '', OUT), ('Host', 'registers', HOST), ('Interrupt', 'logic', HOST), ('Z80', '', CORE),
             ('Z80 DMA', '', CORE), ('Track', 'buffer', CORE), ('Sequencer,', 'converter', DISK), ('Drive', '', OUT)]
    X = [175 + 140 * k for k in range(9)]
    MEM, CPU, REG, INT, Z80, DMA, BUF, SEQ, DRV = X
    H = 1485
    g = Svg(1370, H, 'Read one sector with interrupt: sequence diagram')
    for x, (a, b, c) in zip(X, names):
        g.rect(x - 52, 48, 104, 42, c, r=4)
        g.text(x, 74 if not b else 66, a, 12.5, anchor='middle', bold=True)
        if b:
            g.text(x, 82, b, 12.5, anchor='middle', bold=True)
        g.o.append(f'<path d="M{x} 90V{H - 50}" stroke="#9aa5b1" stroke-dasharray="5 4"/>')

    g.o.append('<!-- behind -->')
    g.behind = []

    def active(x, a, b, fill):
        g.rect(x - 5, a, 10, b - a, fill, sw=1)

    def msg(a, b, y, t, data=False, reply=False, dx=0):
        s = 5 if a < b else -5
        g.line([(a + s, y), (b - s, y)], data, dash='6 4' if reply else '')
        g.text((a + b) / 2 + dx, y - (9 if data else 6), t, 11, DATA if data else INK, 'middle', back=True)

    def note(x, y, *t):
        w = max(len(s) for s in t) * 6.3 + 14
        g.rect(x, y, w, 15 * len(t) + 8, '#fffbe6', SOFT, 1)
        for k, s in enumerate(t):
            g.text(x + 7, y + 16 + 15 * k, s, 10.5)

    def frame(x1, x2, y1, y2, t, tx=54, kind='loop'):
        g.rect(x1, y1, x2 - x1, y2 - y1, 'none', SOFT, 1.2)
        g.o.append(f'<path d="M{x1} {y1}h46v12l-8 8h-38Z" fill="#ffffff" stroke="{SOFT}"/>')
        g.text(x1 + 8, y1 + 14, kind, 11, bold=True)
        g.text(x1 + tx, y1 + 14, t, 11, SOFT, back=True)

    def phase(y1, y2, n, *t):
        g.o.append(f'<path d="M20 {y1}H{1350}" stroke="#d9dee4"/>')
        g.text(20, y1 + 22, n, 13, bold=True)
        for k, s in enumerate(t):
            g.text(20, y1 + 38 + 14 * k, s, 10.5, SOFT)
    phase(105, 0, 'Command')
    phase(380, 0, 'Find sector', 'seek, then up to', 'one turn of the disk')
    phase(805, 0, 'Disk to buffer', 'whole sector, 261 words:', 'header 4, data 256,', 'CRC 1')
    phase(1125, 0, 'Buffer to host', 'only the data,', '256 words')
    phase(1295, 0, 'Report', 'the host has set the', 'board number before', 'with command 0Ch')
    for a, b in ((110, 643), (699, 865), (1020, 1193), (1271, 1355)):
        active(Z80, a, b, CORE)
    for x, c, spans in (
            (MEM, OUT, ((1254, 1268),)),
            (CPU, OUT, ((128, 172), (1201, 1238), (1313, 1432))),
            (REG, HOST, ((128, 172), (242, 281), (302, 341), (355, 369), (1341, 1355))),
            (INT, HOST, ((1313, 1432),)),
            (DMA, CORE, ((610, 721), (823, 1042), (1176, 1270))),
            (BUF, CORE, ((682, 696), (992, 1006), (1254, 1268))),
            (SEQ, DISK, ((630, 746), (851, 1117))),
            (DRV, OUT, ((408, 447), (485, 562), (657, 746), (898, 1067)))):
        for a, b in spans:
            active(x, a, b, c)
    # 1 command
    msg(CPU, REG, 135, 'unit, address, count')
    msg(CPU, REG, 165, '21h to 8000h')
    note(REG - 60, 176, 'status bit 7 = 0')
    frame(REG - 60, Z80 + 45, 210, 285, 'until yes')
    msg(Z80, REG, 249, 'command waiting? (PIO input PB4)')
    msg(REG, Z80, 274, 'yes or no', reply=True)
    msg(Z80, REG, 309, 'read registers')
    msg(REG, Z80, 334, 'command, parameters', reply=True)
    msg(Z80, REG, 362, '91h: accepted')
    # 2 header search
    msg(Z80, DRV, 415, 'select unit')
    msg(DRV, Z80, 440, 'ready', reply=True)
    frame(Z80 - 60, DRV + 45, 453, 505, '[heads are on another cylinder]', 74, 'opt')
    msg(Z80, DRV, 492, 'direction, one step pulse per cylinder (PIO outputs PA0, PA1)')
    msg(Z80, DRV, 530, 'select head')
    msg(DRV, Z80, 555, 'ready: heads have arrived', reply=True)
    frame(Z80 - 60, DRV + 45, 575, 789, 'until the header of the **preceding** sector is found', 74)
    msg(Z80, DMA, 617, 'set up: 4 words')
    msg(Z80, SEQ, 637, 'start read (PIO output PA4)', dx=12)
    msg(DRV, SEQ, 664, 'sector pulse, bits')
    msg(SEQ, BUF, 689, 'header', True)
    msg(DMA, Z80, 714, 'bus back', reply=True)
    msg(Z80, SEQ, 739, 'stop (PIO output PA4)')
    g.line([(Z80 + 5, 757), (Z80 + 35, 757), (Z80 + 35, 775), (Z80 + 5, 775)])
    g.text(Z80 + 43, 770, 'compare header', 11)
    # 3 sector
    msg(Z80, DMA, 830, 'set up: 261 words')
    msg(Z80, SEQ, 858, 'start read (PIO output PA4)', dx=12)
    msg(DMA, Z80, 885, 'takes the bus')
    note(Z80 - 127, 895, 'Z80 stands still', 'until the sector', 'is in the buffer')
    msg(DRV, SEQ, 905, 'sector pulse')
    frame(DMA - 60, DRV + 45, 917, 1010, '261 words, 0.67 ms', 74)
    msg(DRV, SEQ, 955, '16 bits', True)
    msg(SEQ, DMA, 970, 'RDY')
    msg(SEQ, BUF, 999, 'one word', True)
    msg(DMA, Z80, 1035, 'bus back', reply=True)
    msg(Z80, SEQ, 1060, 'stop (PIO output PA4)')
    msg(Z80, SEQ, 1085, 'CRC error? (PIO input PA7)')
    msg(SEQ, Z80, 1110, 'no', reply=True)
    # 4 host transfer
    frame(MEM - 43, BUF + 45, 1140, 1280, '4 bursts of 64 words, about 0.1 ms each; the ZBI bus is free in between')
    msg(Z80, DMA, 1183, 'set up: 64 words')
    msg(DMA, CPU, 1207, 'BUSREQ-, through the bus master control')
    msg(CPU, DMA, 1231, 'BAI-: bus granted', reply=True)
    msg(BUF, MEM, 1261, '64 words', True)
    # 5 report
    msg(Z80, INT, 1320, 'unit, ending status')
    msg(INT, CPU, 1320, 'INT2-: interrupt request')
    msg(Z80, REG, 1348, '99h: done', dx=70)
    msg(CPU, INT, 1376, 'interrupt acknowledge')
    msg(INT, CPU, 1400, 'identifier: board number, unit, ending status', reply=True)
    msg(CPU, INT, 1425, '0 to 8010h: handler finished')
    y = H - 22
    g.line([(175, y), (235, y)])
    g.text(243, y + 4, 'command or signal', 11)
    g.line([(390, y), (450, y)], dash='6 4')
    g.text(458, y + 4, 'answer', 11)
    g.line([(540, y), (600, y)], True)
    g.text(610, y + 4, 'data', 11)
    g.rect(793, y - 8, 10, 16, OUT, sw=1)
    g.text(811, y + 4, 'working; a gap in the Z80 bar: its bus is given to the DMA', 11)
    g.save('read_command.svg')


if __name__ == '__main__':
    board()
    read_command()
