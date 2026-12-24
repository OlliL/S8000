#!/usr/bin/env python3
"""Draws the block and sequence diagrams of ../THEORY_OF_OPERATION.md (based on SysML).

    python3 figures.py
    python3 figures.py --de     German pictures in de/, texts from lang.py
"""
import os
import re
from html import escape

from lang import OUT as DIRECTORY, tr

INK, SOFT, DATA, ADDR, CTRL = '#1f2933', '#5f6b78', '#1f6fb2', '#c0392b', '#1f2933'
HOST, CORE, DISK, OUT = '#e3eefa', '#fdf1d8', '#e2f3e6', '#f1f3f5'


def bold_part(m):
    """**word** in a text is printed bold and dark."""
    return f'<tspan font-weight="bold" fill="{INK}">{m[1]}</tspan>'


class Svg:
    def __init__(self, w, h, title):
        self.w, self.h, self.title = w, h, title
        self.behind = None                              # where the text backgrounds go, if not in place
        self.o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
                  'font-family="Arial, Helvetica, Liberation Sans, sans-serif">', f'<rect width="{w}" height="{h}" fill="#ffffff"/>']
        self.text(20, 28, title, 16, bold=True)

    def text(self, x, y, s, size=12, color=INK, anchor='start', bold=False, back=False, italic=False):
        s = tr(s, self.title)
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

    def line(self, pts, data=False, start=False, end=True, dash='', color=None, halo=False, serial=False):
        """Orthogonal connection; data = wide line, halo = passes over another line."""
        c, w, s = (DATA, 5, 7) if data else (CTRL, 1.5, 4)
        if serial:                                      # one bit at a time: thinner than a word
            c, w, s = DATA, 2.5, 5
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

    def block(self, x, y, w, h, fill, name, lines, parts):
        self.rect(x, y, w, h, fill, r=4)
        ty = y + h / 2 - (len(lines) + 1) * 8.5 + 4
        self.text(x + w / 2, ty, name, 14 if len(tr(name)) * 8 < w + 10 else 12.5, anchor='middle', bold=True)
        for k, s in enumerate(lines):
            self.text(x + w / 2, ty + 18 + 16 * k, s, 11.5, anchor='middle')
        self.text(x + w / 2, ty + 20 + 16 * len(lines), parts, 10, SOFT, 'middle')

    def save(self, name):
        if self.behind is not None:
            k = self.o.index('<!-- behind -->')
            self.o[k:k + 1] = self.behind
        with open(os.path.join(DIRECTORY, name), 'w') as f:
            f.write('\n'.join(self.o + ['</svg>']) + '\n')


def board():
    g = Svg(1520, 950, 'WDC board: internal block diagram')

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
    g.block(20, 85, 100, 780, OUT, 'S8000', ['ZBI bus'], 'connector P1')
    g.block(1400, 150, 100, 555, OUT, 'Drive', ['with adapter', 'board'], 'connector P2')
    g.block(260, 150, 140, 390, HOST, 'Bus transceivers', ['address and data', 'AD0-AD15'], 'sheet 6')
    g.block(260, 610, 140, 95, HOST, 'Address drivers', ['and latch A16-A23'], 'sheet 6')
    g.block(510, 150, 170, 95, HOST, 'Host registers', ['commands, status'], 'sheet 8')
    g.block(510, 280, 170, 95, HOST, 'Interrupt logic', ['request, identifier'], 'sheet 9')
    g.block(510, 765, 170, 100, HOST, 'Bus master control', ['bus request, timing', 'stops the DMA clock'], 'sheet 7')
    g.block(760, 150, 180, 225, CORE, 'Z80 computer', ['CPU, EPROM', 'CTC, PIO', 'runs the firmware'], 'sheets 2, 3')
    g.block(760, 445, 140, 95, CORE, 'Track buffer', ['14 KB RAM', 'and word latch'], 'sheets 4, 5')
    g.block(760, 610, 180, 95, CORE, 'Z80 DMA', ['counts words,', 'makes addresses'], 'sheet 3')
    g.block(1080, 150, 180, 95, DISK, 'Drive control', ['select, step, status'], 'sheet 12')
    g.block(1080, 445, 180, 95, DISK, 'Serial/parallel converter', ['shift registers,', 'word latches, CRC'], 'sheet 11')
    g.block(1080, 610, 180, 95, DISK, 'Disk sequencer', ['PROMs, word counter', 'knows the sector format'], 'sheet 10')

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


def sequence(g, right):
    """Drawing functions for sequence diagrams."""
    def active(x, a, b, fill):
        g.rect(x - 5, a, 10, b - a, fill, sw=1)

    def msg(a, b, y, t, data=False, reply=False, dx=0):
        s = 5 if a < b else -5
        g.line([(a + s, y), (b - s, y)], data, dash='6 4' if reply else '')
        g.text((a + b) / 2 + dx, y - (9 if data else 6), t, 11, DATA if data else INK, 'middle', back=True)

    def note(x, y, *t):
        w = max(len(tr(s)) for s in t) * 6.3 + 14
        g.rect(x, y, w, 15 * len(t) + 8, '#fffbe6', SOFT, 1)
        for k, s in enumerate(t):
            g.text(x + 7, y + 16 + 15 * k, s, 10.5)

    def frame(x1, x2, y1, y2, t, tx=54, kind='loop'):
        g.rect(x1, y1, x2 - x1, y2 - y1, 'none', SOFT, 1.2)
        g.o.append(f'<path d="M{x1} {y1}h46v12l-8 8h-38Z" fill="#ffffff" stroke="{SOFT}"/>')
        g.text(x1 + 8, y1 + 14, kind, 11, bold=True)
        g.text(x1 + tx, y1 + 14, t, 11, SOFT, back=True)

    def phase(y1, y2, n, *t):
        g.o.append(f'<path d="M20 {y1}H{right}" stroke="#d9dee4"/>')
        g.text(20, y1 + 22, n, 13, bold=True)
        for k, s in enumerate(t):
            g.text(20, y1 + 38 + 14 * k, s, 10.5, SOFT)
    return active, msg, note, frame, phase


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

    active, msg, note, frame, phase = sequence(g, 1350)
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
    for k, c in enumerate((OUT, HOST, CORE, DISK)):
        g.rect(693 + 14 * k, y - 8, 10, 16, c, sw=1)
    g.text(757, y + 4, 'bar on a line: this part is active. No bar: it has nothing to do, or the DMA has its bus (Z80)', 11)
    g.save('read_command.svg')


def host_transfer():
    names = [('Host', 'memory', OUT), ('Host CPU', '', OUT), ('Bus master', 'control', HOST), ('Z80', '', CORE), ('Z80 DMA', '', CORE), ('Track buffer,', 'word latch', CORE)]
    X = [215, 430, 660, 880, 1090, 1290]
    MEM, CPU, BMC, Z80, DMA, BUF = X
    H = 1030
    g = Svg(1390, H, 'Host transfer: from the track buffer to the memory of the S8000')
    for x, (a, b, c) in zip(X, names):
        g.rect(x - 52, 48, 104, 42, c, r=4)
        g.text(x, 74 if not b else 66, a, 12.5, anchor='middle', bold=True)
        if b:
            g.text(x, 82, b, 12.5, anchor='middle', bold=True)
        g.o.append(f'<path d="M{x} 90V{H - 50}" stroke="#9aa5b1" stroke-dasharray="5 4"/>')
    g.o.append('<!-- behind -->')
    g.behind = []
    active, msg, note, frame, phase = sequence(g, 1370)
    phase(105, 0, 'Prepare', 'once')
    phase(235, 0, 'Get both buses', 'about 2.6 µs')
    phase(520, 0, 'Move words', '1.44 µs per word')
    phase(820, 0, 'Give them back')
    for x, c, spans in ((Z80, CORE, ((112, 424), (885, 975))), (DMA, CORE, ((196, 214), (279, 875))), (BMC, HOST, ((128, 146), (158, 176), (331, 908))),
                        (CPU, OUT, ((112, 445), (901, 975))), (MEM, OUT, ((633, 761),)), (BUF, CORE, ((574, 625), (690, 761)))):
        for a, b in spans:
            active(x, a, b, c)
    msg(Z80, BMC, 137, 'host address A16-A23 (port 30h)')
    msg(Z80, BMC, 167, 'use the ZBI bus (88h to port 50h)')
    msg(Z80, DMA, 205, 'set up: host address A1-A15,')
    g.text((Z80 + DMA) / 2, 221, 'buffer address, 64 words', 11, INK, 'middle', back=True)
    frame(122, BUF + 75, 248, 942, '4 bursts of 64 words for one sector', 54)
    msg(Z80, DMA, 288, 'start the burst')
    msg(DMA, Z80, 312, 'BUSREQ-: I need your bus')
    msg(DMA, BMC, 338, 'same signal: get the ZBI, too', dx=-105)
    msg(Z80, BMC, 424, 'BUSACK-: Z80 stands still', reply=True)
    frame(CPU + 14, BMC + 45, 352, 396, '[bus used or requested]', 50, 'opt')
    g.text(BMC - 14, 388, 'wait', 11, INK, 'end')
    msg(BMC, CPU, 424, 'BUSREQ-: I need the ZBI bus')
    msg(CPU, BMC, 446, 'BAI-: granted, CPU stays off the bus', reply=True)
    msg(BMC, DMA, 475, 'BAI-: both buses are yours', dx=40)
    note(BMC + 14, 486, 'bus drivers are on')
    frame(142, BUF + 60, 528, 810, '64 words', 88)
    msg(DMA, BUF, 583, 'read, address')
    g.line([(BUF - 5, 602), (BUF - 32, 602), (BUF - 32, 618), (BUF - 5, 618)])
    g.text(BUF - 40, 614, 'word into the latch', 11, INK, 'end')
    msg(DMA, BMC, 640, 'IORQ-: now the half on the ZBI', dx=-10)
    msg(BMC, MEM, 640, 'AS-: address, A1-A15 from the DMA, A16-A23 from port 30h')
    msg(BMC, MEM, 666, 'DS-, R/W-: take the word')
    msg(BUF, MEM, 698, 'word', True, dx=22)
    frame(160, DMA + 45, 712, 768, '[memory is not ready: it needs the word for longer]', 68, 'opt')
    msg(MEM, BMC, 752, 'WAIT-')
    msg(BMC, DMA, 752, 'stops the clock of the DMA', dx=-10)
    g.line([(DMA + 5, 781), (DMA + 32, 781), (DMA + 32, 797), (DMA + 5, 797)])
    g.text(DMA + 40, 787, 'track buffer address and host', 11)
    g.text(DMA + 40, 801, 'address: go to the next word', 11)
    msg(DMA, BMC, 850, 'finished', dx=-10)
    msg(DMA, Z80, 880, 'bus back', reply=True)
    msg(BMC, CPU, 900, 'ZBI bus free', reply=True)
    note(CPU - 190, 890, 'CPU and other boards', 'can use the bus now')
    y = H - 22
    g.line([(175, y), (235, y)])
    g.text(243, y + 4, 'command or signal', 11)
    g.line([(390, y), (450, y)], dash='6 4')
    g.text(458, y + 4, 'answer', 11)
    g.line([(540, y), (600, y)], True)
    g.text(610, y + 4, 'data', 11)
    for k, c in enumerate((OUT, HOST, CORE)):
        g.rect(693 + 14 * k, y - 8, 10, 16, c, sw=1)
    g.text(743, y + 4, 'bar on a line: this part is active. No bar: it has nothing to do, or it had to give its bus away (Z80, host CPU)', 11)
    g.save('host_transfer.svg')


def converter():
    g = Svg(1510, 902, 'Serial/parallel converter: internal block diagram')

    def label(x, y, s, color=INK, anchor='middle'):
        g.text(x, y, s, 11, color, anchor, bold=color != INK)

    lane = '#f6f9fb'
    g.rect(190, 50, 1140, 664, 'none', SOFT, 1.5, dash='7 4')
    g.text(202, 70, 'Serial/parallel converter', 13, SOFT, bold=True)
    for y, h, s in ((82, 140, 'Writing'), (252, 140, 'CRC'), (422, 276, 'Reading')):
        g.rect(204, y, 1092, h, lane, SOFT, 1, r=6)
        g.text(214, y + 19, s, 13, bold=True)
    # writing, left to right
    g.line([(130, 160), (270, 160)], True)
    g.line([(410, 160), (490, 160)], True)
    g.line([(630, 160), (840, 160)], serial=True)
    g.line([(990, 160), (1050, 160)], serial=True)
    g.line([(1150, 160), (1190, 160)], serial=True)
    g.line([(1290, 160), (1400, 160)], serial=True)
    label(156, 149, '16 bit', DATA)
    label(450, 149, '16 bit', DATA)
    label(735, 149, 'data bits', DATA)
    label(1346, 149, '')
    # reading, right to left
    g.line([(1400, 500), (1290, 500)], serial=True)
    g.line([(1190, 500), (770, 500)], serial=True)
    g.line([(610, 500), (410, 500)], True)
    g.line([(270, 500), (130, 500)], True)
    label(980, 489, 'data and CRC bits', DATA)
    label(510, 489, '16 bit', DATA)
    label(156, 489, '16 bit', DATA)
    # CRC
    g.line([(690, 160), (690, 280)], serial=True)
    g.line([(690, 450), (690, 380)], serial=True)
    g.line([(770, 330), (840, 330)], serial=True)
    g.line([(915, 280), (915, 210)], serial=True)
    label(925, 241, 'CRC word', DATA, 'start')
    g.line([(990, 330), (1050, 330)])
    label(1020, 324, 'not 0')
    g.rect(1114, 494, 12, 12, lane, 'none')
    g.line([(1120, 380), (1120, 777)])
    label(1130, 747, 'CRC error', anchor='start')
    # mark
    g.line([(690, 550), (690, 590)])
    label(700, 574, '8 bit', anchor='start')
    g.line([(690, 682), (690, 777)])
    label(700, 747, 'mark found: start counting words', anchor='start')
    # blocks
    g.block(20, 85, 110, 612, CORE, 'Track buffer', ['written and read', 'by the DMA'], 'sheets 4, 5')
    g.block(1400, 85, 90, 612, OUT, 'Drive', ['with adapter', 'board'], 'connector P2')
    g.block(270, 110, 140, 100, DISK, 'Write latches', ['hold the next word'], 'U60, U61')
    g.block(490, 110, 140, 100, DISK, 'Shift registers', ['16 bits out'], 'U62, U63')
    g.block(840, 110, 150, 100, DISK, 'Data or CRC', ['sends the CRC at', 'the end of a field'], 'U67A, U57A')
    g.block(1050, 110, 100, 100, DISK, 'Delay', ['1 clock', '(jumper)'], 'U47')
    g.block(1190, 110, 100, 100, DISK, 'Driver', ['on only', 'when writing'], 'U49')
    g.block(610, 280, 160, 100, DISK, 'CRC input', ['written or read bits'], 'U94D, U86D, U57D')
    g.block(840, 280, 150, 100, DISK, 'CRC generator', ['CRC-16'], 'U56')
    g.block(1050, 280, 140, 100, DISK, 'Error flip-flop', ['looks at the result', 'after a CRC word'], 'U66B')
    g.block(1190, 450, 100, 100, DISK, 'Receiver', [], 'U48')
    g.block(610, 450, 160, 100, DISK, 'Shift registers', ['the last 16 bits'], 'U43, U53')
    g.block(270, 450, 140, 100, DISK, 'Read latches', ['hold a full word'], 'U50, U51')
    g.block(610, 590, 160, 92, DISK, 'Mark detector', ['finds the start of the', 'first word (19h)'], 'U52')
    g.block(590, 777, 200, 60, DISK, 'Disk sequencer', [], 'sheet 10')
    g.block(1040, 777, 160, 60, CORE, 'Z80 computer', [], 'PIO input PA7')
    for y in (160, 500):
        for x in (190, 1330):
            g.rect(x - 6, y - 6, 12, 12, '#ffffff')
    for x, y, a in ((1330, 160, ('BI-DATA,', 'WRITE-CLK')), (1330, 500, ('BI-DATA,', 'same pair'))):
        for k, s in enumerate(a):
            g.text(x, y + 24 + 13 * k, s, 10, SOFT, 'middle', back=True)
    y = 872
    g.line([(190, y), (250, y)], True)
    g.text(260, y + 4, '16-bit words', 11)
    g.line([(370, y), (430, y)], serial=True)
    g.text(440, y + 4, 'serial, one bit per clock', 11)
    g.line([(610, y), (670, y)])
    g.text(680, y + 4, 'control', 11)
    g.rect(764, y - 6, 12, 12, '#ffffff')
    g.text(784, y + 4, 'port of the converter', 11)
    g.save('converter.svg')


def sequencer():
    g = Svg(1540, 860, 'Disk sequencer: internal block diagram')
    lane = '#f6f9fb'

    def label(x, y, s, anchor='start'):
        g.text(x, y, s, 11, INK, anchor)

    g.rect(320, 50, 1025, 600, 'none', SOFT, 1.5, dash='7 4')
    g.text(332, 70, 'Disk sequencer', 13, SOFT, bold=True)
    for x, y, w, h, s in ((326, 290, 444, 140, 'Counters'), (860, 255, 260, 255, 'Tables: what to do in this word?')):
        g.rect(x, y, w, h, lane, SOFT, 1, r=6)
        g.text(x + 10, y + 20, s, 13, bold=True)
    # start and stop
    g.line([(150, 120), (340, 120)])
    label(235, 112, 'start read, start write', 'middle')
    g.line([(150, 165), (340, 165)])
    label(235, 157, 'sector or index pulse', 'middle')
    g.line([(340, 210), (150, 210)])
    label(235, 202, 'read enable, write enable', 'middle')
    g.line([(520, 130), (1060, 130), (1060, 255)])
    label(540, 122, 'read or write: selects one of the two tables')
    g.line([(920, 255), (920, 170), (520, 170)])
    label(540, 162, 'end of the sector')
    g.text(640, 162, 'read O0, write O3', 10, SOFT)
    g.line([(430, 230), (430, 290)])
    label(440, 264, 'run')
    # counters
    g.line([(150, 370), (340, 370)])
    label(235, 362, 'DRIVE CLOCK', 'middle')
    g.line([(500, 370), (600, 370)])
    label(550, 362, 'every 16 bits', 'middle')
    g.line([(770, 370), (860, 370)])
    label(815, 362, 'word number', 'middle')
    # mark
    g.line([(430, 720), (430, 590)])
    label(440, 690, 'mark found')
    g.line([(430, 500), (430, 430)])
    label(440, 470, 'start again at 0')
    g.line([(640, 430), (640, 545), (520, 545)])
    label(530, 537, '8 words, no mark:')
    label(530, 561, 'begin anyway')
    # to the converter
    for x, a in ((700, ('word complete:', 'latch or load it')), (900, ('zeros', 'or data')), (990, ('send', 'the CRC')), (1080, ('check', 'the CRC'))):
        g.line([(x, 430 if x == 700 else 510), (x, 720)])
        for k, s in enumerate(a):
            label(x + 10, 674 + 14 * k, s)
    for x, s in ((900, 'write O1'), (990, 'write O2'), (1080, 'read O1')):
        g.text(x + 10, 702, s, 10, SOFT)
    # word request
    for x in (920, 1060):
        g.rect(x - 6, 208, 12, 12, '#ffffff', 'none')
    g.line([(700, 290), (700, 214), (1262, 214), (1262, 320)])
    label(710, 206, 'word complete')
    g.line([(1120, 370), (1200, 370)])
    label(1159, 362, 'move word?', 'middle')
    g.text(1159, 385, 'read O2,', 10, SOFT, 'middle')
    g.text(1159, 398, 'write O0', 10, SOFT, 'middle')
    g.line([(1324, 370), (1420, 370)])
    label(1384, 362, 'RDY', 'middle')
    # blocks
    g.block(20, 90, 130, 60, CORE, 'Z80 computer', [], 'PIO PA4, PA5')
    g.block(20, 158, 130, 260, OUT, 'Drive', ['with adapter', 'board'], 'connector P2')
    g.block(1420, 320, 100, 100, CORE, 'DMA', ['moves', 'one word'], 'U139')
    g.block(340, 100, 180, 130, DISK, 'Start and stop', ['prepared by the Z80,', 'started by the pulse,', 'stopped by the table'], 'U78')
    g.block(340, 325, 160, 92, DISK, 'Bit counter', ['16 bits = 1 word'], 'U39')
    g.block(600, 325, 156, 92, DISK, 'Word counter', ['where in the sector?'], 'U32, U23, U14')
    g.block(340, 500, 180, 90, DISK, 'Mark search', ['waits for the mark,', 'but not forever'], 'U77A, U66A')
    g.block(885, 290, 210, 92, DISK, 'Table for reading', ['header, CRC, data, CRC'], 'PROM U22')
    g.block(885, 400, 210, 92, DISK, 'Table for writing', ['zeros, header, CRC, data, CRC'], 'PROM U31')
    g.block(1200, 320, 124, 100, DISK, 'Word request', ['once per word'], 'U87, U77B')
    g.block(340, 720, 780, 60, DISK, 'Serial/parallel converter', [], 'sheet 11')
    for x, y in [(320, y) for y in (120, 165, 210, 370)] + [(1345, 370)] + [(x, 650) for x in (430, 700, 900, 990, 1080)]:
        g.rect(x - 6, y - 6, 12, 12, '#ffffff')
    y = 825
    g.line([(340, y), (400, y)])
    label(410, y + 4, 'control')
    g.rect(494, y - 6, 12, 12, '#ffffff')
    label(514, y + 4, 'port of the sequencer')
    g.text(690, y + 4, 'O0-O3', 10, SOFT)
    label(730, y + 4, 'output of the table for reading or writing')
    g.save('sequencer.svg')


def state(g, x, y, w, h, name, lines, fill=DISK):
    g.rect(x, y, w, h, fill, r=16)
    y += (h - 18 * len(lines)) / 2 + 2
    g.text(x + w / 2, y, name, 14, INK, 'middle', bold=True)
    for k, a in enumerate(lines):
        g.text(x + w / 2, y + 20 + 16 * k, a, 11.5, INK, 'middle')


def sequencer_states():
    g = Svg(1520, 660, 'Disk sequencer: state diagram for one sector')
    lane = '#f6f9fb'

    def label(x, y, *s, color=INK, size=11):
        for k, a in enumerate(s):
            g.text(x, y + 14 * k, a, size, color, 'middle')

    for y, s, n in ((50, 'Reading', 'word 0 = first word of the header, it begins with the mark'), (330, 'Writing', 'word 0 begins with the sector pulse')):
        g.rect(370, y, 1130, 250, lane, SOFT, 1, r=6)
        g.text(382, y + 21, s, 13, bold=True)
        g.text(450, y + 21, n, 11, SOFT)
    # reading
    g.line([(210, 185), (390, 185)])
    label(290, 163, 'sector or index pulse', 'while "start read" is set')
    g.line([(370, 245), (210, 245)])
    label(290, 237, '"start read" cleared')
    g.line([(560, 185), (690, 185)])
    label(625, 163, 'mark found:', 'counter to 0')
    label(625, 201, 'or 8 words, no mark')
    g.line([(860, 185), (980, 185)])
    label(920, 177, 'word 4')
    g.line([(1170, 185), (1290, 185)])
    label(1230, 177, 'word 260')
    g.line([(1385, 130), (1385, 95), (135, 95), (135, 130)])
    label(920, 87, 'word 262: end of the sector')
    # writing
    g.line([(210, 465), (390, 465)])
    label(290, 443, 'sector or index pulse', 'while "start write" is set')
    for a, b, s in ((545, 630, 'word 6'), (780, 860, 'word 9'), (990, 1075, 'word 10'), (1225, 1310, 'word 266')):
        g.line([(a, 465), (b, 465)])
        label((a + b) / 2 - 3, 457, s)
    g.line([(1395, 520), (1395, 555), (135, 555), (135, 520)])
    label(920, 547, 'word 268: end of the sector')
    # states
    state(g, 60, 130, 150, 390, 'Wait', ['for the next pulse', '', 'nothing enabled,', 'counters held at 0'])
    state(g, 390, 130, 170, 110, 'Search the mark', ['read enable on', 'compare after every bit'])
    state(g, 690, 130, 170, 110, 'Header', ['words 0 to 3', 'DMA takes 4 words,', 'the last one is the CRC'])
    state(g, 980, 130, 190, 110, 'Data', ['words 4 to 259', 'DMA takes 256 words', 'word 4: header CRC good?'])
    state(g, 1290, 130, 190, 110, 'Data CRC', ['word 260: DMA takes', 'the CRC word', 'word 261: is the CRC good?'])
    state(g, 390, 410, 155, 110, 'Zeros', ['words 0 to 5', 'write enable on', 'word 5: DMA begins'])
    state(g, 630, 410, 150, 110, 'Header', ['words 6 to 8', 'send 3 words,', 'the first has the mark'])
    state(g, 860, 410, 130, 110, 'Header CRC', ['word 9', 'send the CRC'])
    state(g, 1075, 410, 150, 110, 'Data', ['words 10 to 265', 'send 256 words'])
    state(g, 1310, 410, 170, 110, 'Data CRC', ['words 266 and 267', 'send the CRC,', 'then zeros'])
    y = 625
    g.rect(60, y - 11, 40, 22, DISK, r=8)
    g.text(110, y + 4, 'state', 11)
    g.line([(180, y), (230, y)])
    g.text(240, y + 4, 'change of state, with its cause', 11)
    g.text(450, y + 4, '1 word = 16 bits = 2.48 µs', 11)
    g.text(650, y + 4, 'pulses per revolution: 1 index pulse (starts sector 0) and 23 sector pulses (sectors 1 to 23)', 11)
    g.save('sequencer_states.svg')


def cs_register():
    g = Svg(1420, 700, 'C/S register (8010h): state diagram as the host sees it')

    def label(x, y, *s, anchor='middle'):
        for k, a in enumerate(s):
            g.text(x, y + 14 * k, a, 11, INK, anchor)

    g.rect(1150, 60, 250, 480, '#f6f9fb', SOFT, 1, r=6)
    g.text(1162, 81, 'Finished', 13, bold=True)
    g.text(1228, 81, 'bit 3 = 1', 11, SOFT)
    # start
    g.o.append(f'<circle cx="26" cy="150" r="7" fill="{INK}"/>')
    g.line([(33, 150), (60, 150)])
    g.line([(250, 150), (460, 150)])
    label(355, 142, '**Z80:** test failed (0Bh)')
    g.line([(155, 200), (155, 270)])
    label(165, 232, '**Z80:** test', 'passed (91h)', anchor='start')
    # command
    g.line([(250, 325), (460, 325)])
    label(355, 317, '**Host:** writes a command')
    g.line([(660, 325), (830, 325)])
    label(745, 317, '**Z80:** accepted (91h)')
    # end
    for y in (150, 290, 430):
        g.line([(1030, 325), (1090, 325), (1090, y), (1170, y)])
    label(1100, 142, '**Z80:** 99h', anchor='start')
    label(1100, 282, '**Z80:** 9Dh', anchor='start')
    label(1100, 422, '**Z80:** 9Ah', anchor='start')
    g.line([(610, 380), (610, 480), (1170, 480)])
    label(850, 472, '**Z80:** not accepted: drive busy or does not exist (9Ah)')
    g.line([(1275, 540), (1275, 590), (510, 590), (510, 380)])
    label(850, 582, '**Host:** writes the next command')
    # states
    state(g, 60, 100, 190, 100, 'Self test', ['bit 7 = 0', 'after a reset'], HOST)
    state(g, 460, 100, 200, 100, 'Self test error', ['host reads 7Bh', 'only a reset helps'], HOST)
    state(g, 60, 270, 190, 110, 'After the start', ['host reads F1h', 'bit 7 = 1', 'drives may still start'], HOST)
    state(g, 460, 270, 200, 110, 'Command waiting', ['bit 7 = 0', 'rest: still the old value', '(71h, 79h, 7Dh, 7Ah)'], HOST)
    state(g, 830, 270, 200, 110, 'Working', ['host reads F1h', 'bit 7 = 1, bit 3 = 0', 'host must not send a command'], HOST)
    state(g, 1170, 100, 210, 100, 'Good', ['host reads F9h'], HOST)
    state(g, 1170, 240, 210, 100, 'Error or retry', ['host reads FDh, bit 2 = 1', 'ask for the details'], HOST)
    state(g, 1170, 380, 210, 130, 'Rejected', ['host reads FAh, bit 1 = 1', 'nothing was done'], HOST)
    y = 655
    g.o.append(f'<circle cx="67" cy="{y}" r="7" fill="{INK}"/>')
    g.text(84, y + 4, 'after a reset', 11)
    g.rect(190, y - 11, 40, 22, HOST, r=8)
    g.text(240, y + 4, 'state', 11)
    g.line([(300, y), (350, y)])
    g.text(360, y + 4, 'change of state: who causes it, and in brackets the value that the Z80 writes to port 70h', 11)
    g.save('cs_register.svg')


def interrupt_states():
    g = Svg(1240, 390, 'Interrupt logic: state diagram')

    def label(x, y, *s):
        for k, a in enumerate(s):
            g.text(x, y + 14 * k, a, 11, INK, 'middle')

    g.rect(460, 60, 730, 190, '#f6f9fb', SOFT, 1, r=6)
    g.text(472, 81, 'Pending', 13, bold=True)
    g.text(536, 81, 'PIO input PB5 = 1: the next interrupt of the Z80 and the boards behind the WDC in the chain must wait', 11, SOFT)
    g.o.append(f'<circle cx="26" cy="175" r="7" fill="{INK}"/>')
    g.line([(33, 175), (60, 175)])
    g.line([(260, 175), (490, 175)])
    label(355, 139, '**Z80:** command finished,', 'writes unit and ending', 'status to port 41h')
    g.line([(710, 175), (940, 175)])
    label(825, 139, '**Host CPU:** interrupt', 'acknowledge, reads', 'the identifier')
    g.line([(1050, 220), (1050, 290), (160, 290), (160, 220)])
    label(620, 282, '**Host:** interrupt handler is finished, writes 0 to the C/S register 8010h (bit 5 = 0 means "done")')
    state(g, 60, 130, 200, 90, 'Free', ['INT2- high: nothing to report'], HOST)
    state(g, 490, 130, 220, 90, 'Requested', ['INT2- low: WDC calls the host CPU', 'no answer yet'], HOST)
    state(g, 940, 130, 220, 90, 'Under service', ['INT2- high: call was answered', 'the interrupt handler is running'], HOST)
    y = 355
    g.o.append(f'<circle cx="67" cy="{y}" r="7" fill="{INK}"/>')
    g.text(84, y + 4, 'after a reset', 11)
    g.rect(190, y - 11, 40, 22, HOST, r=8)
    g.text(240, y + 4, 'state', 11)
    g.line([(300, y), (350, y)])
    g.text(360, y + 4, 'change of state, with the one who causes it', 11)
    g.text(660, y + 4, 'INT2-: line of the ZBI bus, from the WDC to the host CPU (Z8001)', 11)
    g.save('interrupt_states.svg')


def main_loop():
    g = Svg(1400, 790, 'Firmware: main loop')

    def label(x, y, *s, anchor='start'):
        for k, a in enumerate(s):
            g.text(x, y + 14 * k, a, 11, INK, anchor)

    def step(x, y, w, h, name, lines, fill=CORE):
        g.rect(x, y, w, h, fill, r=4)
        ty = y + h / 2 - len(lines) * 8 + 4
        g.text(x + w / 2, ty, name, 13, anchor='middle', bold=True)
        for k, s in enumerate(lines):
            g.text(x + w / 2, ty + 17 + 15 * k, s, 11, anchor='middle')

    def question(x, y, *s):
        g.o.append(f'<path d="M{x - 115} {y}L{x} {y - 45}L{x + 115} {y}L{x} {y + 45}Z" fill="#ffffff" stroke="{INK}" stroke-width="1.3"/>')
        for k, a in enumerate(s):
            g.text(x, y + 4 - 7 * (len(s) - 1) + 14 * k, a, 11.5, INK, 'middle')

    g.rect(300, 55, 1080, 670, '#f6f9fb', SOFT, 1, r=6)
    g.text(312, 76, 'Main loop, forever', 13, bold=True)
    # start
    g.o.append(f'<circle cx="150" cy="70" r="7" fill="{INK}"/>')
    g.line([(150, 77), (150, 105)])
    step(40, 105, 220, 60, 'Self test', ['set up the PIO, test the RAM'])
    g.line([(150, 165), (150, 200)])
    step(40, 200, 220, 60, 'Wait for the drives', ['about 32 s to spin up'])
    g.line([(150, 260), (150, 295)])
    step(40, 295, 220, 76, 'Prepare every drive', ['heads to cylinder 0,', 'load its defect table'])
    g.line([(150, 371), (150, 400), (280, 400), (280, 110), (480, 110), (480, 145)])
    # loop, left column
    question(480, 190, 'Does a host', 'command wait?')
    g.line([(595, 190), (760, 190)])
    label(605, 182, 'yes (PB4 = 0)')
    step(760, 150, 270, 80, 'Take the command', ['copy it into the RAM area of its drive', 'and report "accepted" (91h)', 'or report "rejected" (9Ah)'])
    g.line([(895, 230), (895, 262), (650, 262), (650, 430), (610, 430)])
    g.line([(480, 235), (480, 285)])
    label(490, 262, 'no')
    question(480, 330, 'Does any drive', 'have work?')
    g.line([(365, 330), (330, 330), (330, 190), (365, 190)])
    label(340, 322, 'no')
    g.line([(480, 375), (480, 400)])
    label(490, 392, 'yes')
    step(350, 400, 260, 60, 'Go to the next drive', ['0, 1, 2, 3, 0, 1, ...'])
    g.line([(480, 460), (480, 500)])
    question(480, 545, 'Does this drive', 'have work?')
    g.line([(365, 545), (330, 545), (330, 330)], end=False)
    label(340, 537, 'no')
    g.line([(595, 545), (700, 545)])
    label(605, 537, 'yes')
    # attempt
    step(700, 495, 250, 100, 'Run its command', ['one attempt from start to end;', 'the Z80 waits for the drive', 'and does nothing else'])
    g.line([(950, 545), (1005, 545)])
    question(1120, 545, 'Error, and more', 'attempts allowed?')
    g.line([(1120, 500), (1120, 410)])
    label(1130, 480, 'yes')
    step(1000, 330, 240, 80, 'Keep the command', ['it stays in the RAM area of the drive:', 'next attempt in a later round'])
    g.line([(1120, 590), (1120, 630)])
    label(1130, 610, 'no: good, or given up')
    step(1000, 630, 240, 76, 'Finish', ['interrupt to the host, if wanted;', 'C/S register: 99h, 9Dh or 9Ah'])
    # back
    g.line([(1240, 668), (1340, 668), (1340, 110), (480, 110)], end=False)
    g.line([(1240, 370), (1340, 370)], end=False)
    g.o.append(f'<circle cx="1340" cy="370" r="3.5" fill="{INK}"/><circle cx="480" cy="110" r="3.5" fill="{INK}"/><circle cx="330" cy="330" r="3.5" fill="{INK}"/>')
    label(1330, 102, 'back to the start of the loop', anchor='end')
    y = 757
    g.o.append(f'<circle cx="67" cy="{y}" r="7" fill="{INK}"/>')
    g.text(84, y + 4, 'after a reset', 11)
    g.rect(200, y - 9, 36, 18, CORE, r=3)
    g.text(246, y + 4, 'the Z80 does something', 11)
    g.o.append(f'<path d="M420 {y}L440 {y - 10}L460 {y}L440 {y + 10}Z" fill="#ffffff" stroke="{INK}" stroke-width="1.3"/>')
    g.text(470, y + 4, 'the Z80 decides', 11)
    g.save('main_loop.svg')


def system():
    g = Svg(1420, 690, 'The WDC in the S8000 system')

    def label(x, y, *s, color=INK, anchor='middle'):
        for k, a in enumerate(s):
            g.text(x, y + 14 * k, a, 11, color, anchor, bold=color != INK)

    def number(x, y, n):
        g.o.append(f'<circle cx="{x}" cy="{y}" r="9" fill="{INK}"/>')
        g.text(x, y + 4, str(n), 11, '#ffffff', 'middle', bold=True)

    g.rect(30, 50, 730, 510, 'none', SOFT, 1.5, dash='7 4')
    g.text(42, 70, 'S8000 card cage', 13, SOFT, bold=True)
    g.rect(880, 340, 510, 220, 'none', SOFT, 1.5, dash='7 4')
    g.text(892, 360, 'Drive 0', 13, SOFT, bold=True)
    # bus
    g.rect(60, 265, 670, 34, '#ffffff', INK, 1.5)
    g.text(395, 287, 'ZBI bus on the backplane: all boards share it', 13, anchor='middle', bold=True)
    # upper boards
    g.block(60, 90, 200, 110, OUT, 'CPU board', ['slot 1, Z8001', 'runs ZEUS with the', 'disk driver zd'], '')
    g.block(295, 90, 200, 110, OUT, 'Memory', ['slots 6-10', 'here the programs want', 'to have their data'], '')
    g.block(530, 90, 200, 110, OUT, 'Other boards', ['slots 2, 4, 5', 'serial lines, tape', 'controller'], '')
    g.line([(110, 200), (110, 265)])
    label(120, 226, 'command', anchor='start')
    g.line([(210, 265), (210, 200)])
    label(200, 246, 'interrupt', anchor='end')
    g.line([(395, 200), (395, 265)], True, True)
    label(408, 236, 'data', color=DATA, anchor='start')
    g.line([(630, 200), (630, 265)], start=True)
    # WDC
    g.block(210, 390, 370, 130, HOST, 'WDC', ['Winchester Disk Controller, slot 3', 'carries out a complete command alone:', 'moves the heads, finds the sector,', 'moves the data, repeats after errors'], '')
    def plug(x, y, w, h, name):
        g.rect(x, y, w, h, '#ffffff', INK, 1.3)
        g.text(x + w / 2, y + h / 2 + 4, name, 11, anchor='middle', bold=True)

    plug(240, 374, 330, 16, 'P1')
    plug(580, 400, 24, 110, 'P2')
    plug(886, 400, 24, 110, 'J1')
    plug(1080, 402, 24, 66, 'J2')
    plug(1080, 480, 24, 30, 'J3')
    g.line([(270, 299), (270, 374)])
    number(270, 332, 1)
    label(286, 329, 'command:', 'which sectors, where to', anchor='start')
    g.line([(450, 374), (450, 299)], True, True)
    number(450, 336, 2)
    label(466, 340, 'data', color=DATA, anchor='start')
    g.line([(540, 374), (540, 299)])
    number(540, 332, 3)
    label(556, 329, 'interrupt:', 'finished', anchor='start')
    # drive
    g.block(910, 390, 170, 130, DISK, 'Adapter board', ['made by Zilog', 'fits the Finch to the', 'WDC, makes the', 'sector pulses'], '')
    g.block(1220, 390, 150, 130, OUT, 'CDC Finch', ['the drive itself', '24 MB, 3 heads'], '')
    label(820, 384, 'one cable')
    g.line([(604, 415), (886, 415)])
    label(682, 408, 'select, head, step')
    g.line([(886, 455), (604, 455)])
    label(682, 448, 'ready, fault, index, sector')
    g.line([(604, 495), (886, 495)], start=True, serial=True)
    label(682, 485, 'serial data, clock', color=DATA)
    g.line([(1104, 415), (1220, 415)])
    label(1162, 408, 'commands')
    g.line([(1220, 455), (1104, 455)])
    label(1162, 448, 'ready, fault')
    g.line([(1104, 495), (1220, 495)], start=True, serial=True)
    label(1162, 472, 'serial data,', 'clock, index', color=DATA)
    # more drives
    g.rect(910, 590, 460, 40, OUT, SOFT, 1.3, r=4, dash='5 4')
    g.text(1140, 614, 'room for drives 1 to 3, each with its own adapter board', 12, anchor='middle')
    g.o.append(f'<ellipse cx="820" cy="455" rx="12" ry="62" fill="none" stroke="{SOFT}" stroke-width="1.5"/>')
    g.line([(820, 517), (820, 610), (910, 610)], end=False, dash='5 4')
    label(810, 590, 'the same cable goes on', anchor='end')
    y = 665
    plug(1130, y - 9, 24, 18, 'P1')
    g.text(1162, y + 4, 'connector, as marked on the board', 11)
    g.line([(60, y), (110, y)])
    g.text(120, y + 4, 'command or signal', 11)
    g.line([(260, y), (320, y)], True, True)
    g.text(332, y + 4, 'data, 16 bit at a time', 11)
    g.line([(490, y), (550, y)], start=True, serial=True)
    g.text(562, y + 4, 'data, bit by bit', 11)
    for k in (1, 2, 3):
        number(690 + 22 * k, y, k)
    g.text(772, y + 4, 'the three steps of a read or write command, in this order', 11)
    g.save('system.svg')


def ram_map():
    g = Svg(1420, 790, 'What is in the RAM: three steps closer')
    FREE, ANSWER = '#e9ecef', '#ece6f6'

    def cell(x, y, w, h, fill, a, b='', size=11.5):
        g.rect(x, y, w, h, fill, sw=1.1)
        g.text(x + w / 2, y + h / 2 + (-3 if b else 4), a, size, INK, 'middle', bold=bool(b))
        if b:
            g.text(x + w / 2, y + h / 2 + 12, b, 10.5, SOFT, 'middle')

    def zoom(*p):
        g.o.append(f'<path d="M{"L".join(f"{x} {y}" for x, y in p)}Z" fill="#f4f7fa" stroke="{SOFT}" stroke-width="0.8" stroke-dasharray="4 3"/>')

    # 1: memory of the Z80
    g.text(90, 66, 'Memory of the Z80', 13, bold=True)
    y = 80
    left = {}
    for a, h, c, n, s in (('0000h', 90, OUT, 'EPROM', '8 KB, the firmware'), ('2000h', 50, FREE, 'nothing', ''), ('4000h', 150, CORE, 'RAM', '14 KB'),
                          ('7800h', 70, FREE, 'nothing', ''), ('C000h', 90, DISK, 'Converter', '16 KB window to the disk')):
        cell(90, y, 160, h, c, n, s)
        g.text(82, y + 12, a, 10.5, SOFT, 'end')
        left[n] = (y, y + h)
        y += h
    # 2: the RAM
    rows = (('4000h', 48, CORE, 'Stack', '512 bytes'), ('4200h', 48, CORE, 'Variables, DMA programs', '64 bytes'),
            ('4240h', 200, HOST, 'Track buffer', '12,528 bytes = one track'), ('7330h', 48, CORE, 'Last header read, variables', '29 bytes'),
            ('734Dh', 70, DISK, 'Defect lists', '612 bytes'), ('75B1h', 48, CORE, 'Variables', '19 bytes'),
            ('75C4h', 90, CORE, 'Areas of the drives', '168 bytes'), ('766Ch', 48, FREE, 'End mark, then free', '404 bytes'))
    a, b = left['RAM']
    zoom((250, a), (338, 80), (338, 80 + sum(r[1] for r in rows)), (250, b))
    g.text(390, 66, 'The RAM', 13, bold=True)
    y = 80
    ram = {}
    for a, h, c, n, s in rows:
        cell(390, y, 230, h, c, n, s)
        g.text(382, y + 12, a, 10.5, SOFT, 'end')
        ram[n] = (y, y + h)
        y += h
    # 3: details
    X, W = 780, 608
    a, b = ram['Track buffer']
    zoom((620, a), (X, 98), (X, 132), (620, b))
    g.text(X, 88, '**Track buffer:** 24 sectors of 522 bytes', 12)
    w = W / 24
    zoom((X, 132), (X, 180), (X + W, 180), (X + w, 132))
    for k in range(24):
        cell(X + k * w, 98, w, 34, HOST, str(k), size=10.5)
    cell(X, 180, 110, 44, HOST, 'header', '8 bytes')
    cell(X + 110, 180, 408, 44, HOST, 'data', '512 bytes, only these go to the host')
    cell(X + 518, 180, 90, 44, HOST, 'CRC', '2 bytes')
    a, b = ram['Defect lists']
    zoom((620, a), (X, 292), (X, 336), (620, b))
    g.text(X, 282, '**Defect lists:** which sectors are bad and replaced', 12)
    for k in range(4):
        cell(X + k * W / 4, 292, W / 4, 44, DISK, f'drive {k}', 'up to 51 entries, 3 bytes')
    a, b = ram['Areas of the drives']
    zoom((620, a), (X, 404), (X, 438), (620, b))
    g.text(X, 394, '**Areas of the drives:** what the firmware knows about each drive, 42 bytes each', 12)
    zoom((X, 438), (X, 510), (X + W, 510), (X + W / 4, 438))
    for k in range(4):
        cell(X + k * W / 4, 404, W / 4, 34, CORE, f'drive {k}')
    g.text(X, 500, '**One area, byte by byte**', 12)
    c = W / 16
    grid = (((1, CORE, 'state'), (1, HOST, 'code'), (1, HOST, 'unit'), (1, HOST, 'head'), (2, HOST, 'cylinder'), (1, HOST, 'sect.'), (2, FREE, ''),
             (2, HOST, 'words left'), (3, HOST, 'host address'), (2, FREE, '')),
            ((1, FREE, ''), (1, FREE, ''), (2, CORE, 'strobe/offset'), (1, CORE, 'tries'), (2, DISK, 'heads are at'), (1, CORE, 'error'),
             (2, CORE, 'words now'), (1, CORE, 'saved'), (1, FREE, ''), (4, ANSWER, 'status for the host')),
            ((2, ANSWER, 'last errors'), (8, DISK, 'size of the drive')))
    for r, line in enumerate(grid):
        x = X
        g.text(X - 8, 510 + 46 * r + 27, f'+{r}0h', 10.5, SOFT, 'end')
        for n, f, s in line:
            cell(x, 510 + 46 * r, n * c, 40, f, s, size=10.5)
            x += n * c
    for k, (f, s) in enumerate(((HOST, 'the command: copy of the registers written by the host; it moves on with the work'),
                                (CORE, 'how far it is: state, attempts left ("tries"), settings and size of this attempt'), (DISK, 'the drive itself: cylinder of its heads, number of cylinders, heads, sectors'),
                                (ANSWER, 'ready for the host: answer to the command Read Detailed Status'))):
        g.rect(X, 657 + 20 * k, 16, 12, f, sw=1)
        g.text(X + 24, 667 + 20 * k, s, 11)
    g.text(90, 767, 'Heights are not to scale: the track buffer takes 87 % of the RAM.  Grey: not used.', 11, SOFT, italic=True)
    g.save('ram_map.svg')


def word_latch():
    g = Svg(1300, 520, 'How one word gets from the disk into the track buffer')

    def label(x, y, *s, color=INK, anchor='middle'):
        for k, a in enumerate(s):
            g.text(x, y + 14 * k, a, 11, color, anchor, bold=color != INK)

    def number(x, y, n):
        g.o.append(f'<circle cx="{x}" cy="{y}" r="10" fill="{INK}"/>')
        g.text(x, y + 4, str(n), 12, '#ffffff', 'middle', bold=True)

    def bracket(a, b, n, head, *s):
        g.o.append(f'<path d="M{a} 372V384H{b}V372" fill="none" stroke="{INK}" stroke-width="1.3"/>')
        number((a + b) / 2, 384, n)
        g.text((a + b) / 2, 412, head, 13, anchor='middle', bold=True)
        for k, q in enumerate(s):
            g.text((a + b) / 2, 430 + 15 * k, q, 11, anchor='middle')

    # who gives the orders
    g.block(500, 60, 370, 90, CORE, 'Z80 DMA', ['calls first the converter, then the track buffer;', 'the word itself does not go through the DMA'], '')
    g.line([(500, 105), (355, 105), (355, 250)], True, color=ADDR)
    g.line([(870, 105), (1080, 105), (1080, 250)], True, color=ADDR)
    label(343, 180, '"give your word"', 'address C000h', '(address counter 1)', color=ADDR, anchor='end')
    label(1092, 180, '"store the word"', 'address 4240h', '(address counter 2)', color=ADDR, anchor='start')
    # the way of the word
    g.line([(160, 300), (260, 300)], serial=True)
    label(210, 288, 'bits', color=DATA)
    g.line([(450, 300), (600, 300)], True)
    label(525, 284, 'word', color=DATA)
    g.line([(770, 300), (980, 300)], True)
    label(875, 284, 'the same word', color=DATA)
    g.block(40, 250, 120, 100, OUT, 'Disk', ['never stops'], '')
    g.block(260, 250, 190, 100, DISK, 'Converter', ['collects 16 bits and', 'holds the finished word', 'for 2.48 µs'], '')
    g.block(600, 250, 170, 100, CORE, 'Word latch', ['keeps the word', 'between the two halves', 'U41, U42'], '')
    g.block(980, 250, 200, 100, HOST, 'Track buffer', ['RAM: keeps the word until', 'the whole part is read'], '')
    bracket(270, 680, 1, 'First half: read cycle of the DMA', 'the converter puts its word on the memory bus,', 'at the end the latch stores it')
    bracket(690, 1170, 2, 'Second half: write cycle of the DMA', 'the latch puts the word on the memory bus,', 'the RAM stores it')
    g.text(650, 482, 'Then the same again with the next word and the next addresses: C002h and 4242h, C004h and 4244h ...', 11.5, anchor='middle')
    y = 507
    g.line([(330, y), (380, y)], True)
    g.text(390, y + 4, 'data, 16 bit', 11)
    g.line([(500, y), (550, y)], serial=True)
    g.text(560, y + 4, 'data, bit by bit', 11)
    g.line([(690, y), (740, y)], True, color=ADDR)
    g.text(750, y + 4, 'address and strobes', 11)
    g.save('word_latch.svg')


def sector():
    g = Svg(1240, 575, 'Track and sector format')
    GAP, MARK = '#e9ecef', '#f7d9a8'

    def cell(x, y, w, h, fill, *t):
        g.rect(x, y, w, h, fill, sw=1.1)
        for k, s in enumerate(t):
            g.text(x + w / 2, y + h / 2 + 4 + (k - (len(t) - 1) / 2) * 15, s, 11.5 if k else 12, INK if not k else SOFT, 'middle', bold=not k)

    def zoom(x1, x2, y1, x3, x4, y2):
        g.o.append(f'<path d="M{x1} {y1}L{x3} {y2}H{x4}L{x2} {y1}Z" fill="#f4f7fa" stroke="{SOFT}" stroke-width="0.8" stroke-dasharray="4 3"/>')

    X, W = 170, 1040
    # track
    g.text(20, 88, 'One track', 13, bold=True)
    g.text(20, 104, '1 turn, 16.7 ms', 10.5, SOFT)
    w = W / 24
    zoom(X + 6 * w, X + 7 * w, 110, X, X + W, 285)
    for k in range(24):
        cell(X + k * w, 74, w, 36, DISK if k != 6 else CORE, str(k))
    g.text(X, 64, 'index pulse', 10.5)
    g.text(X + w * 6.5, 64, 'a sector pulse starts each of the others', 10.5, anchor='start')
    # section
    g.text(20, 306, 'One section', 13, bold=True)
    g.text(20, 322, '560 bytes, 0.69 ms', 10.5, SOFT)
    parts = ((120, GAP, 'zeros', '12 bytes'), (150, MARK, 'header', '8 bytes'), (470, CORE, 'data', '512 bytes'),
             (90, MARK, 'CRC', '2 bytes'), (70, GAP, 'zeros', '2 bytes'), (140, '#ffffff', 'not written', '24 bytes'))
    x = X
    pos = []
    for pw, c, a, b in parts:
        pos.append((x, pw))
        x += pw
    zoom(pos[1][0], pos[1][0] + 150, 335, X, X + 760, 410)
    x = X
    for pw, c, a, b in parts:
        cell(x, 285, pw, 50, c, a, b)
        x += pw

    def span(a, b, y, s, back):
        g.o.append(f'<path d="M{a} {y - 6}V{y + 6}M{b} {y - 6}V{y + 6}M{a} {y}H{b}" stroke="{INK}" stroke-width="1.2" fill="none"/>')
        n = len(tr(s))
        g.rect((a + b) / 2 - n * 2.9, y - 8, n * 5.8, 16, back, 'none')
        g.text((a + b) / 2, y + 4, s, 11, anchor='middle')
    g.line([(X, 262), (X, 283)])
    g.text(X - 8, 272, 'sector pulse', 10.5, anchor='end')
    h0, d0, c0 = pos[1][0], pos[2][0], pos[3][0]
    span(d0, c0, 218, 'the host gets: 512 bytes = 256 words', '#f4f7fa')
    span(h0, c0 + 90, 250, 'the buffer holds: 522 bytes = 261 words', '#f4f7fa')
    # header
    g.text(20, 436, 'The header', 13, bold=True)
    g.text(20, 452, '8 bytes = 4 words', 10.5, SOFT)
    w = 95
    for k, n, c, a, b in ((0, 1, MARK, '19h', 'mark'), (1, 1, CORE, 'sector, head', 'bits 7-3, 2-0'), (2, 2, CORE, 'cylinder', 'high byte first'),
                          (4, 2, CORE, 'defect flag', '0000h good, FFFFh bad'), (6, 2, MARK, 'header CRC', 'made by the hardware')):
        cell(X + k * w, 410, n * w, 50, c, a, b)
    for k in range(4):
        g.text(X + (2 * k + 1) * w, 474, f'word {k + 1}', 10.5, SOFT, 'middle')
    span(X, X + 6 * w, 496, 'checked by the header CRC', '#ffffff')
    y = 540
    for x, c, t in ((170, MARK, 'mark and CRC: used by the hardware'), (430, CORE, 'written and read by the firmware or the host'), (740, GAP, 'gap')):
        g.rect(x, y - 8, 20, 15, c)
        g.text(x + 27, y + 4, t, 11)
    g.text(1210, y + 4, 'Widths are not to scale', 11, SOFT, 'end', italic=True)
    g.save('sector.svg')


if __name__ == '__main__':
    converter()
    sector()
    sequencer()
    sequencer_states()
    board()
    read_command()
    host_transfer()
    cs_register()
    interrupt_states()
    main_loop()
    system()
    ram_map()
    word_latch()
