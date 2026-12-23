"""Event-driven simulation of the measured WDC net list.

Every TTL part of the board is created from netlist/pins.csv and netlist/netze.csv; the
connections are never written down here. The Z80, its DMA, PIO and CTC, the host and
the drive are replaced by processes in scenarios.py that drive the measured nets of
their pins. Times are in nanoseconds. Gate delays are typical data sheet values.
"""
import collections
import csv
import heapq
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
BOARD = os.path.dirname(HERE)
FIRMWARE = os.path.join(BOARD, '..', '..', 'firmware', 'WDC')

# Fitted jumpers (BASF setting)
JUMPERS = ['E2 E3', 'E42 E43', 'E5 E6', 'E8 E9', 'E26 E28', 'E29 E31', 'E33 E34',
           'E36 E37', 'E38 E40']

BUS_PARTS = {'Z80CPU', 'Z80DMA', 'Z80PIO', 'Z80CTC', 'SHUNT16', 'SOCKET16', 'MDP1405'}


def rows(path):
    with open(path, newline='') as f:
        return list(csv.DictReader(f))


class Sim:
    def __init__(self, jumpers=JUMPERS):
        self.t = 0.0
        self.queue = []
        self.seq = 0
        self.pin2net = {}
        self.const = {}
        for r in rows(os.path.join(BOARD, 'netlist', 'netze.csv')):
            for p in r['Pins'].split():
                self.pin2net[p] = r['Netz']
            if r['Versorgung']:
                self.const[r['Netz']] = 0 if r['Versorgung'] == 'GND' else 1
        self.names = collections.defaultdict(dict)      # part -> pin name -> pin number
        self.types = {}
        for r in rows(os.path.join(BOARD, 'netlist', 'pins.csv')):
            part, pin = r['Pin'].rsplit('-', 1)
            self.names[part][r['Name']] = pin
            self.types[part] = r['Typ']
        for pair in jumpers:
            a, b = pair.split()
            self.join(a, b)
        self.sym = {'P1': self.connector('Connector_P1_ZBI'), 'P2': self.connector('Connector_P2_WDC')}
        self.drivers = collections.defaultdict(dict)    # net -> source -> value
        self.val = {}
        self.listen = collections.defaultdict(list)     # net -> chips
        self.waiters = collections.defaultdict(list)    # net -> (value, process)
        self.trace = collections.defaultdict(list)      # net -> [(t, value)]
        self.floating = collections.defaultdict(list)   # net -> [(t, nobody drives)]
        self.dirty = set()
        self.conflicts = collections.Counter()
        self.events = 0
        speed = {}
        with open(os.path.join(BOARD, 'BOM.csv'), newline='') as f:
            for r in csv.reader(f):
                if r:
                    speed[r[0]] = 'S' if re.search(r'74S\d', r[1] if len(r) > 1 else '') else 'LS'
        self.chips = {}
        for part, typ in self.types.items():
            if typ not in BUS_PARTS:
                self.chips[part] = Chip(self, part, typ, speed.get(part, 'LS'))
        for net in set(self.pin2net.values()):
            self.val[net] = self.resolve(net)
        for c in self.chips.values():
            c.start()

    def connector(self, name):
        with open(os.path.join(BOARD, '..', 'S8000.kicad_sym')) as f:
            text = f.read()
        i = text.index(f'(symbol "{name}"')
        j = text.find('\n\t(symbol "', i + 10)
        return {a: b.upper() for a, b in
                re.findall(r'\(name "([^"]*)".*?\(number "([^"]*)"', text[i:j], re.S)}

    def join(self, a, b):
        """Connect the nets of two pins (jumper)."""
        na, nb = (self.pin2net.setdefault(p, 'pin ' + p) for p in (a, b))
        for p, n in self.pin2net.items():
            if n == nb:
                self.pin2net[p] = na
        if nb in self.const:
            self.const[na] = self.const.pop(nb)

    def net(self, ref):
        """Net of 'U1-19', 'U78.Q1' (pin name) or 'P1.AS-' (signal name)."""
        if '.' in ref:
            part, name = ref.split('.', 1)
            table = self.sym.get(part) or self.names[part]
            ref = f'{part}-{table[name]}'
        return self.pin2net.setdefault(ref, 'pin ' + ref)

    # --- signals ---
    def resolve(self, net):
        if net in self.const:
            return self.const[net]
        v = [x for x in self.drivers[net].values() if x is not None]
        if not v:
            return 1                                    # pull-up or open TTL input
        if 0 in v and 1 in v and not any(s.startswith('oc:') for s in self.drivers[net]):
            self.conflicts[net] += 1
        return 0 if 0 in v else 1

    def set(self, net, source, value):
        if self.drivers[net].get(source, 'x') == value:
            return
        self.drivers[net][source] = value
        z = all(x is None for x in self.drivers[net].values())
        if z != (self.floating[net][-1][1] if self.floating[net] else True):
            self.floating[net].append((self.t, z))
        new = self.resolve(net)
        if new == self.val.get(net):
            return
        self.val[net] = new
        self.trace[net].append((self.t, new))
        for chip in self.listen[net]:
            if chip not in self.dirty:
                self.dirty.add(chip)
                self.at(self.t, chip.update)
        if self.waiters[net]:
            keep, run = [], []
            for w in self.waiters[net]:
                (run if w[0] == new else keep).append(w)
            self.waiters[net] = keep
            for _, p in run:
                self.at(self.t, lambda p=p: self.step(p))

    def drive(self, ref, value, delay=0, source='ext'):
        net = self.net(ref)
        self.at(self.t + delay, lambda: self.set(net, source, value))

    def get(self, ref):
        net = self.net(ref)
        return self.val.setdefault(net, self.resolve(net))

    # --- scheduler ---
    def at(self, t, fn):
        self.seq += 1
        heapq.heappush(self.queue, (t, self.seq, fn))

    def spawn(self, process):
        """Process: a generator that yields a delay in ns or (ref, value) to wait for an edge."""
        self.at(self.t, lambda: self.step(process))
        return process

    def step(self, p):
        try:
            w = next(p)
        except StopIteration:
            return
        if isinstance(w, tuple):
            self.waiters[self.net(w[0])].append((w[1], p))
        else:
            self.at(self.t + w, lambda: self.step(p))

    def run(self, until):
        while self.queue and self.queue[0][0] <= until:
            t, _, fn = heapq.heappop(self.queue)
            self.t = t
            self.events += 1
            fn()
        self.t = until

    def edges(self, ref, value, start=0, end=1e18):
        return [t for t, v in self.trace[self.net(ref)] if v == value and start <= t <= end]


DELAY = {'LS': {'gate': 10, 'ff': 20, 'msi': 22, 'buf': 12}, 'S': {'gate': 4, 'ff': 7, 'msi': 8, 'buf': 6}}
GATES = {
    '7400': (lambda *a: 1 - min(a), 'NAND'), '7438': (lambda *a: 0 if min(a) else None, 'OC'),
    '7402': (lambda *a: 1 - max(a), 'NOR'), '7408': (lambda *a: min(a), 'AND'),
    '7432': (lambda *a: max(a), 'OR'), '7404': (lambda a: 1 - a, 'NOT'), '7410': (lambda *a: 1 - min(a), 'NAND')}
QUAD = [((1, 2), 3), ((4, 5), 6), ((9, 10), 8), ((12, 13), 11)]
PINS = {'7400': QUAD, '7438': QUAD, '7408': QUAD, '7432': QUAD,
        '7402': [((2, 3), 1), ((5, 6), 4), ((8, 9), 10), ((11, 12), 13)],
        '7404': [((1,), 2), ((3,), 4), ((5,), 6), ((9,), 8), ((11,), 10), ((13,), 12)],
        '7410': [((1, 2, 13), 12), ((3, 4, 5), 6), ((9, 10, 11), 8)]}


class Chip:
    def __init__(self, sim, part, typ, speed):
        self.sim, self.part, self.typ = sim, part, typ
        self.pin = sim.names[part]
        self.last = {}
        self.sched = {}
        self.old = {}
        self.s = {}                                     # internal state
        d = DELAY[speed]
        self.func = getattr(self, 'f_' + typ, self.gates)
        self.delay = (d['gate'] if typ in GATES else
                      {'2114': 150, '2732': 250, '6306': 40, '29705': 25, '9401': 30, '75107': 17, '75110': 10}.get(
                          typ, d['ff'] if typ in ('7474', '74175', '74374', '74161', '74164', '74166', '74173')
                          else d['buf'] if typ in ('74240', '74241', '74244', '74245', '74125') else d['msi']))

    def start(self):
        nets = {self.sim.pin2net[f'{self.part}-{n}'] for n in self.pin.values() if f'{self.part}-{n}' in self.sim.pin2net}
        for n in nets:
            self.sim.listen[n].append(self)
        self.sim.dirty.add(self)
        self.sim.at(0, self.update)

    def i(self, name):
        n = self.sim.pin2net.get(f'{self.part}-{self.pin.get(name, name)}')
        return 1 if n is None else self.sim.val[n]

    def rise(self, name):
        return name in self.old and self.old[name] == 0 and self.now(name) == 1

    def fall(self, name):
        return name in self.old and self.old[name] == 1 and self.now(name) == 0

    def now(self, name):
        self.watch[name] = v = self.i(name)
        return v

    def o(self, name, value, extra=0):
        num = self.pin.get(name, name)
        net = self.sim.pin2net.get(f'{self.part}-{num}')
        if net is None or self.sched.get(num, 'x') == value:
            return
        self.sched[num] = value
        src = ('oc:' if self.typ == '7438' else '') + f'{self.part}-{num}'
        self.sim.at(self.sim.t + self.delay + extra, lambda: self.sim.set(net, src, value))

    def update(self):
        self.sim.dirty.discard(self)
        self.watch = {}
        self.func()
        self.old.update(self.watch)

    # --- parts ---
    def gates(self):
        fn = GATES[self.typ][0]
        for ins, out in PINS[self.typ]:
            self.o(str(out), fn(*(self.i(str(p)) for p in ins)))

    def f_7474(self):
        for n in '12':
            q = self.s.get(n, 0)
            r = self.rise('CLK' + n)
            self.now('CLK' + n)
            clr, pre = self.i('/CLR' + n), self.i('/PR' + n)
            if not clr or not pre:
                q = 1 if not pre else 0
            elif r:
                q = self.i('D' + n)
            self.s[n] = q
            self.o('Q' + n, q)
            self.o('/Q' + n, 1 if not clr else 1 - q)

    def f_74175(self):
        r = self.rise('CLK')
        self.now('CLK')
        for n in '0123':
            if not self.i('/CLR'):
                self.s[n] = 0
            elif r:
                self.s[n] = self.i('D' + n)
            q = self.s.get(n, 0)
            self.o('Q' + n, q)
            self.o('/Q' + n, 1 - q)

    def f_74374(self):
        r = self.rise('CLK')
        self.now('CLK')
        for n in '12345678':
            if r:
                self.s[n] = self.i('D' + n)
            self.o('Q' + n, None if self.i('/OE') else self.s.get(n, 0))

    def f_74173(self):
        r = self.rise('CLK')
        self.now('CLK')
        en = self.i('/M') or self.i('/N')
        for n in '0123':
            if self.i('CLR'):
                self.s[n] = 0
            elif r and not self.i('/G1') and not self.i('/G2'):
                self.s[n] = self.i('D' + n)
            self.o('Q' + n, None if en else self.s.get(n, 0))

    def f_74161(self):
        c = self.s.get('c', 0)
        r = self.rise('CP')
        self.now('CP')
        if not self.i('/MR'):
            c = 0
        elif r:
            if not self.i('/PE'):
                c = sum(self.i(f'P{k}') << k for k in range(4))
            elif self.i('CEP') and self.i('CET'):
                c = (c + 1) & 15
        self.s['c'] = c
        for k in range(4):
            self.o(f'Q{k}', c >> k & 1)
        self.o('TC', int(c == 15 and self.i('CET')))

    def f_74164(self):
        v = self.s.get('v', 0)
        r = self.rise('CLK')
        self.now('CLK')
        if not self.i('/CLR'):
            v = 0
        elif r:
            v = (v << 1 | self.i('A') & self.i('B')) & 255
        self.s['v'] = v
        for k in range(8):
            self.o(f'Q{k}', v >> k & 1)

    def f_74166(self):
        v = self.s.get('v', 0)                          # bit 7 = stage H
        r = self.rise('CLK')
        self.now('CLK')
        if not self.i('/CLR'):
            v = 0
        elif r and not self.i('CLK_INH'):
            if not self.i('SH//LD'):
                v = sum(self.i(c) << k for k, c in enumerate('ABCDEFGH'))
            else:
                v = (v << 1 | self.i('SER')) & 255
        self.s['v'] = v
        self.o('QH', v >> 7)

    def f_74138(self):
        en = not self.i('/E1') and not self.i('/E2') and self.i('E3')
        a = self.i('A0') | self.i('A1') << 1 | self.i('A2') << 2
        for k in range(8):
            self.o(f'/O{k}', int(not (en and a == k)))

    def f_74154(self):
        en = not self.i('/G1') and not self.i('/G2')
        a = sum(self.i(f'A{k}') << k for k in range(4))
        for k in range(16):
            self.o(f'/O{k}', int(not (en and a == k)))

    def f_2521(self):
        self.o('/E_OUT', int(not (not self.i('/E_IN') and all(self.i(f'A{k}') == self.i(f'B{k}') for k in range(8)))))

    def buffers(self, inv, g1, g2):
        for g, on in (('1', g1), ('2', g2)):
            for k in '1234':
                a = self.i(f'{g}A{k}')
                self.o(('/' if inv else '') + f'{g}Y{k}', (1 - a if inv else a) if on else None)

    def f_74240(self):
        self.buffers(True, not self.i('/1G'), not self.i('/2G'))

    def f_74241(self):
        self.buffers(False, not self.i('/1G'), self.i('2G'))

    def f_74244(self):
        self.buffers(False, not self.i('/1G'), not self.i('/2G'))

    def f_74125(self):
        for k in '1234':
            self.o('Y' + k, None if self.i('/OE' + k) else self.i('A' + k))

    def f_74245(self):
        on, ab = not self.i('/OE'), self.i('DIR')
        for k in range(1, 9):
            # external value of the source side: ignore our own driver
            for src, dst, act in (('A', 'B', on and ab), ('B', 'A', on and not ab)):
                self.o(f'{dst}{k}', self.i(f'{src}{k}') if act else None)

    def f_75107(self):
        for n in '12':
            a, b = self.i(n + 'A'), self.i(n + 'B')
            self.o(n + 'Y', 0 if (a < b and self.i(n + 'G') and self.i('S')) else 1)

    def f_75110(self):
        for n in '12':
            if self.i(n + 'C') and self.i('D'):
                y = self.i(n + 'A') & self.i(n + 'B')
                self.o(n + 'Y', None if y else 0)       # current sink against the terminator
                self.o(n + 'Z', 0 if y else None)
            else:
                self.o(n + 'Y', None)
                self.o(n + 'Z', None)

    def f_6306(self):
        if 'rom' not in self.s:
            with open(os.path.join(FIRMWARE, self.part.lower() + '.bin'), 'rb') as f:
                self.s['rom'] = f.read()
        a = sum(self.i(f'A{k}') << k for k in range(9))
        v = self.s['rom'][a]
        for k in range(4):
            self.o(f'O{k}', None if self.i('/CS') else v >> k & 1)

    def f_9401(self):
        c = self.s.get('c', 0)
        f = self.fall('/CP')
        self.now('/CP')
        if self.i('MR'):
            c = 0
        elif not self.i('/P'):
            c = 0xffff
        elif f:                                         # CRC-16: x16 + x15 + x2 + 1
            fb = (c >> 15 ^ self.i('D')) & 1 if self.i('CWE') else 0
            c = (c << 1 & 0xffff) ^ (0x8005 if fb else 0)
        self.s['c'] = c
        self.o('Q', c >> 15)
        self.o('ER', int(c != 0))

    def f_29705(self):
        m = self.s.setdefault('m', [0] * 16)
        b = sum(self.i(f'B{k}') << k for k in range(4))
        a = sum(self.i(f'A{k}') << k for k in range(4))
        if not self.i('/WE1') and not self.i('/WE2'):
            m[b] = sum(self.i(f'D{k}') << k for k in range(4))
        if self.i('LE'):
            self.s['ya'], self.s['yb'] = m[a], m[b]
        for k in range(4):
            ya = self.s.get('ya', 0) >> k & 1 if self.i('/A_LO') else 0
            self.o(f'YA{k}', None if self.i('/OE_A') else ya)
            self.o(f'YB{k}', None if self.i('/OE_B') else self.s.get('yb', 0) >> k & 1)

    def f_2114(self):
        m = self.s.setdefault('m', {})
        a = sum(self.i(f'A{k}') << k for k in range(10))
        cs, we = not self.i('/CS'), not self.i('/WE')
        # the write ends with /CS or /WE: use the values from before the edge
        if 'wr' in self.s and not (cs and we):
            if self.sim.t - self.s['t0'] >= 50:         # shorter pulses do not write
                m[self.s['wr'][0]] = self.s['wr'][1]
            del self.s['wr']
        if cs and we:
            if 'wr' not in self.s:
                self.s['t0'] = self.sim.t
            self.s['wr'] = (a, sum(self.i(f'IO{k}') << (k - 1) for k in range(1, 5)))
        for k in range(1, 5):
            self.o(f'IO{k}', m.get(a, 0) >> (k - 1) & 1 if cs and not we else None)

    def f_2732(self):
        if 'rom' not in self.s:
            with open(os.path.join(FIRMWARE, '01', 'firmware.bin'), 'rb') as f:
                rom = f.read()
            self.s['rom'] = rom
        a = sum(self.i(f'A{k}') << k for k in range(12))
        base = 0 if self.part == 'U27' else 4096
        en = not self.i('/CE') and not self.i('/OE')
        v = self.s['rom'][(base + a) % len(self.s['rom'])]
        for k in range(8):
            self.o(f'O{k}', v >> k & 1 if en else None)
