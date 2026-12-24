"""Test bench: clocks, Z80, Z80 DMA, host, host memory and drive around the simulated board.

These models follow the data sheets of the parts, not measurements on the board:
Z80B CPU (5.56 MHz), Z80A DMA (variable cycle timing, figure 14 and 15 of the product
specification), Z8000 bus transactions, CDC Finch interface.
"""
from netsim import Sim

MCLK = 45.0                 # 22.22 MHz
BCLK = 4 * MCLK             # 5.56 MHz
DRIVE_CLOCK = 1000 / 6.45   # 155 ns
HALF = DRIVE_CLOCK / 2


class Bench:
    def __init__(self, invert=1, **kw):
        self.invert = invert                    # polarity of the clock drivers
        self.s = Sim(**kw)
        s = self.s
        self.ops = []                           # pending Z80 bus cycles
        self.log = []
        self.memory = {}                        # host memory, by byte address
        self.host_log = []
        self.mem_wait = 0
        self.mem_access = 180
        for n in ('AS-', 'DS-', 'BUSREQ-', 'WAIT-', 'BAI-', 'PWRBAD-', 'IEI2', 'ME-'):
            s.drive('P1.' + n, None)            # released: pulled high by the backplane
        for n in ('/M1', '/MREQ', '/IORQ', '/RD', '/WR', '/BUSACK', '/RFSH'):
            s.drive('U140.' + n, 1)
        s.drive('U139./BUSREQ', 1)
        s.drive('U139./BAO', 1)
        for k in range(8):
            s.drive(f'U142.PA{k}', None if k in (6, 7) else 0)
        s.drive('U142.PB0', 0)
        s.drive('P1.RESET-', 0)
        s.drive('P1.RESET-', 1, 1500)
        # address switch U2: only E10-E18 open, base address 8000h
        for k in range(2, 9):
            s.drive(f'U2-{k}', 0)
        s.drive('U2-1', 1)
        s.drive('P2.CYACK-', 0)                 # adapter board
        s.spawn(self.clock('P1.MCLK', MCLK, 0))
        s.spawn(self.clock('P1.BCLK', BCLK, 0))
        s.spawn(self.buffer('CLKDRV1-3', 'CLKDRV1-6'))
        s.spawn(self.buffer('CLKDRV2-3', 'CLKDRV2-6'))
        s.spawn(self.cpu())
        s.spawn(self.bus_priority())
        s.spawn(self.host_memory())

    # --- clocks ---
    def clock(self, ref, period, start):
        yield start
        while True:
            self.s.drive(ref, 1)
            yield period / 2
            self.s.drive(ref, 0)
            yield period / 2

    def buffer(self, a, b):                     # clock driver
        while True:
            self.s.drive(b, self.s.get(a) ^ self.invert, 10)
            yield (a, 1 - self.s.get(a))

    # --- helpers ---
    def put(self, refs, value, delay=0, source='ext'):
        """refs: list, bit 0 first; value None = release."""
        for k, r in enumerate(refs):
            self.s.drive(r, None if value is None else value >> k & 1, delay, source)

    def read(self, refs):
        return sum(self.s.get(r) << k for k, r in enumerate(refs))

    A = [f'U140.A{k}' for k in range(16)]
    D = [f'U140.D{k}' for k in range(8)]
    AD = [f'P1.AD{k}' for k in range(16)]
    AD_HI = [f'P1.AD{k}' for k in range(16, 24)]
    ST = [f'P1.S{k}' for k in range(5)]

    # --- Z80 CPU ---
    def cpu(self):
        c = 'U140.CLK'
        yield 200
        while self.s.get('U140./RESET') == 0:
            yield (c, 1)
        while True:
            if self.ops:
                op = self.ops.pop(0)
                if op[0] == 'call':
                    op[1]()
                    continue
                yield from getattr(self, 'z_' + op[0])(*op[1:])
            else:
                yield from self.z_fetch(0x1000)
            if self.s.get('U140./BUSREQ') == 0:
                yield from self.z_release()

    def z_release(self):
        s, c = self.s, 'U140.CLK'
        self.put(self.A, None, 40)
        self.put(self.D, None, 40)
        for n in ('/MREQ', '/IORQ', '/RD', '/WR'):
            s.drive('U140.' + n, None, 40)
        s.drive('U140./BUSACK', 0, 50)
        while s.get('U140./BUSREQ') == 0:
            yield (c, 1)
        yield (c, 0)
        s.drive('U140./BUSACK', 1, 50)
        yield (c, 1)
        for n in ('/MREQ', '/IORQ', '/RD', '/WR'):
            s.drive('U140.' + n, 1)

    def wait(self):
        """Falling edge of T2 (or of the automatic TW), then the WAIT cycles."""
        c, n = 'U140.CLK', 0
        yield (c, 0)
        while self.s.get('U140./WAIT') == 0:
            yield (c, 1)
            yield (c, 0)
            n += 1
        self.waits = n

    def z_fetch(self, addr):
        s, c = self.s, 'U140.CLK'
        self.put(self.A, addr, 50)
        s.drive('U140./M1', 0, 50)
        yield (c, 0)
        s.drive('U140./MREQ', 0, 40)
        s.drive('U140./RD', 0, 40)
        yield (c, 1)
        yield from self.wait()
        yield (c, 1)
        data = self.read(self.D)
        self.log.append((s.t, 'fetch', addr, data, self.waits))
        for n in ('/MREQ', '/RD', '/M1'):
            s.drive('U140.' + n, 1, 45)
        s.drive('U140./RFSH', 0, 50)
        self.put(self.A, 0, 60)
        yield (c, 0)
        s.drive('U140./MREQ', 0, 40)
        yield (c, 1)
        yield (c, 0)
        s.drive('U140./MREQ', 1, 40)
        yield (c, 1)
        s.drive('U140./RFSH', 1, 50)

    def z_read(self, addr, out=None):
        s, c = self.s, 'U140.CLK'
        self.put(self.A, addr, 50)
        yield (c, 0)
        s.drive('U140./MREQ', 0, 40)
        s.drive('U140./RD', 0, 40)
        yield (c, 1)
        yield from self.wait()
        yield (c, 1)
        yield (c, 0)
        data = self.read(self.D)
        self.log.append((s.t, 'read', addr, data, self.waits))
        if out is not None:
            out.append(data)
        s.drive('U140./MREQ', 1, 40)
        s.drive('U140./RD', 1, 40)
        yield (c, 1)

    def z_write(self, addr, data):
        s, c = self.s, 'U140.CLK'
        self.put(self.A, addr, 50)
        yield (c, 0)
        s.drive('U140./MREQ', 0, 40)
        self.put(self.D, data, 60)
        yield (c, 1)
        w = self.wait()
        first = next(w)
        yield first
        s.drive('U140./WR', 0, 40)
        while s.get('U140./WAIT') == 0:
            yield (c, 1)
            yield (c, 0)
        yield (c, 1)
        yield (c, 0)
        s.drive('U140./MREQ', 1, 40)
        s.drive('U140./WR', 1, 40)
        self.log.append((s.t, 'write', addr, data, 0))
        yield (c, 1)
        self.put(self.D, None, 30)

    def z_out(self, port, data):
        s, c = self.s, 'U140.CLK'
        self.put(self.A, port, 50)
        yield (c, 0)
        self.put(self.D, data, 60)
        yield (c, 1)
        s.drive('U140./IORQ', 0, 40)
        s.drive('U140./WR', 0, 40)
        yield (c, 1)
        yield from self.wait()
        yield (c, 1)
        yield (c, 0)
        s.drive('U140./IORQ', 1, 40)
        s.drive('U140./WR', 1, 40)
        if port & 0xf3 == 0x20:                 # PIO port A output
            for k in (0, 1, 2, 3, 4, 5):
                s.drive(f'U142.PA{k}', data >> k & 1, 200)
        self.log.append((s.t, 'out', port, data, self.waits))
        yield (c, 1)
        self.put(self.D, None, 30)

    def z_in(self, port, out=None):
        s, c = self.s, 'U140.CLK'
        self.put(self.A, port, 50)
        yield (c, 1)
        s.drive('U140./IORQ', 0, 40)
        s.drive('U140./RD', 0, 40)
        yield (c, 1)
        yield from self.wait()
        yield (c, 1)
        yield (c, 0)
        data = self.read(self.D)
        if port & 0xf3 == 0x21:                 # PIO port B, input lines
            data = self.read([f'U142.PB{k}' for k in range(8)])
        self.log.append((s.t, 'in', port, data, self.waits))
        if out is not None:
            out.append(data)
        s.drive('U140./IORQ', 1, 40)
        s.drive('U140./RD', 1, 40)
        yield (c, 1)

    def z_nop(self, clocks):
        for _ in range(clocks):
            yield ('U140.CLK', 1)

    # --- Z80 DMA ---
    A_DMA = [f'U139.A{k}' for k in range(15)]

    def dma_cycle(self, addr, io, write, early):
        """One 2-clock cycle. Called right after a rising edge of the DMA clock (start of T1)."""
        s, c = self.s, 'U139.CLK'
        self.put(self.A_DMA, addr, 70, 'dma')
        if io:
            s.drive('U139./IORQ', 0, 50, 'dma')
        yield (c, 0)
        if not io:
            s.drive('U139./MREQ', 0, 50, 'dma')
        s.drive('U139./WR' if write else 'U139./RD', 0, 50, 'dma')
        if write:
            self.put(self.D_DMA, self.dma_data, 60, 'dma')
        yield (c, 1)
        if early:
            yield (c, 0)
        else:
            yield (c, 1)
        if not write:
            self.dma_data = self.read(self.D_DMA)
        for n in ('/IORQ', '/MREQ', '/RD', '/WR'):
            s.drive('U139.' + n, 1, 40, 'dma')
        if write:
            self.put(self.D_DMA, None, 60, 'dma')
        if early:
            yield (c, 1)

    D_DMA = [f'U139.D{k}' for k in range(8)]

    def dma(self, src, dst, words, src_io=False, dst_io=False, ready=lambda s: True):
        """One programmed transfer in continuous mode, all cycles 2 clocks long."""
        s, c = self.s, 'U139.CLK'
        yield (c, 1)
        while not ready(s):
            yield (c, 1)
        yield (c, 1)
        s.drive('U139./BUSREQ', 0, 60)
        low = 0
        while low < 2:
            yield (c, 1)
            low = low + 1 if s.get('U139./BAI') == 0 else 0
        yield (c, 1)
        for n in ('/IORQ', '/MREQ', '/RD', '/WR'):
            s.drive('U139.' + n, 1, 30, 'dma')
        self.dma_words = []
        for k in range(words):
            while not ready(s):
                yield (c, 1)
            yield from self.dma_cycle(src + k, src_io, False, not src_io)
            if k == words - 1:
                last = s.t
            yield from self.dma_cycle(dst + k, dst_io, True, not dst_io)
            self.dma_words.append(s.t)
        s.drive('U139./BUSREQ', 1, 60)
        for n in ('/IORQ', '/MREQ', '/RD', '/WR'):
            s.drive('U139.' + n, None, 60, 'dma')
        self.put(self.A_DMA, None, 60, 'dma')

    # --- ZBI: CPU as arbiter, memory as slave ---
    def bus_priority(self):
        while True:
            yield ('P1.BUSREQ-', 0)
            yield 3 * BCLK                      # end of the current CPU transaction
            self.s.drive('P1.BAI-', 0)
            self.cpu_off = True
            while self.s.get('P1.BUSREQ-') == 0:
                yield ('P1.BUSREQ-', 1)
            yield BCLK
            self.s.drive('P1.BAI-', 1)

    def host_memory(self):
        s = self.s
        while True:
            yield ('P1.AS-', 1)
            if s.get('P1.S3') == 0 or s.t < 1500 or s.get('P1.BAI-'):
                continue
            addr = (self.read(self.AD) & 0xfffe) | self.read(self.AD_HI) << 16  # word access
            t0 = s.t
            read = s.get('P1.R/W-')
            if self.mem_wait:
                s.drive('P1.WAIT-', 0, 30, 'mem')
                s.drive('P1.WAIT-', None, self.mem_wait, 'mem')
            if s.get('P1.DS-') == 1:
                yield ('P1.DS-', 0)
            if read:
                self.put(self.AD, self.memory.get(addr, 0xffff), max(self.mem_access - (s.t - t0), 30), 'mem')
            yield ('P1.DS-', 1)
            if read:
                self.put(self.AD, None, 20, 'mem')
                self.host_log.append((t0, 'read', addr, self.memory.get(addr)))
            else:
                self.memory[addr] = self.read(self.AD)
                self.host_log.append((t0, 'write', addr, self.memory[addr]))

    # --- ZBI: transactions of the Z8000 CPU ---
    def host_io(self, addr, data=None, status=2, out=None):
        """I/O or interrupt acknowledge transaction: T1, T2, TWA, T3.

        Delays from the signal captures of the real CPU board (8 ns resolution, shortest values): AS- low for 176 ns,
        address valid 36 ns before and 8 ns after AS- high, DS- low for 328 ns in reads but only 56 ns in writes, write
        data gone 8 ns after DS-. Times in the comments count from AS- high. Interrupt acknowledge is not in the
        captures, it gets the timing of a read.
        """
        s, b = self.s, 'P1.BCLK'
        yield (b, 0)
        s.drive('P1.AS-', 0, 24, 'cpu')         # -176
        s.drive('P1.R/W-', 1 if data is None else 0, 24, 'cpu')
        s.drive('P1.B/W-', 1, 24, 'cpu')
        self.put(self.ST, status, 32, 'cpu')
        yield (b, 1)
        self.put(self.AD, addr, 74, 'cpu')      # -36
        yield (b, 0)
        s.drive('P1.AS-', 1, 20, 'cpu')         # 0
        self.put(self.AD, None, 28, 'cpu')      # 8
        yield (b, 1)
        if data is not None:
            self.put(self.AD, data << 8 | data, 25, 'cpu')
        yield (b, 0)
        if data is None:
            s.drive('P1.DS-', 0, 40, 'cpu')     # 200
        yield (b, 1)
        yield (b, 1)
        if data is not None:
            s.drive('P1.DS-', 0, 34, 'cpu')     # 464
        yield (b, 0)
        if data is None:
            v = self.read(self.AD)
            self.host_log.append((s.t, 'in' if status == 2 else 'ack', addr, v))
            if out is not None:
                out.append(v)
        else:
            self.host_log.append((s.t, 'out', addr, data))
        s.drive('P1.DS-', 1, 8 if data is None else 0, 'cpu')
        self.put(self.AD, None, 8, 'cpu')
        s.drive('P1.R/W-', None, 16, 'cpu')
        s.drive('P1.B/W-', None, 16, 'cpu')
        self.put(self.ST, None, 24, 'cpu')
        yield (b, 1)

    # --- drive with adapter ---
    BITS = 560 * 8                              # one sector on the track

    def drive_clock(self):
        s = self.s
        self.bit = -1
        self.stream = None                      # bits to read, by position in the sector
        self.written = {}
        while True:
            s.drive('P2.SYSTEMCLK', 0)
            s.drive('P2.SYSTEMCLK-', 1)
            self.bit += 1                       # read data change with the falling edge
            if self.stream is not None and s.get('P2.READ_ENABLE'):
                v = self.stream[self.bit % self.BITS] if self.bit >= 0 else 0
                s.drive('P2.BI-DATA', None if v else 0, 5, 'drive')
                s.drive('P2.BI-DATA-', 0 if v else None, 5, 'drive')
            else:
                s.drive('P2.BI-DATA', None, 5, 'drive')
                s.drive('P2.BI-DATA-', None, 5, 'drive')
            yield HALF
            s.drive('P2.SYSTEMCLK', 1)
            s.drive('P2.SYSTEMCLK-', 0)
            if s.get('P2.WRITE_ENABLE'):
                # the drive samples with the write clock, half a clock later
                yield HALF - 10
                self.written[self.bit] = 1 if s.get('P2.BI-DATA') > s.get('P2.BI-DATA-') else 0
                yield 10
            else:
                yield HALF

    def sector_pulse(self, line='P2.SECTOR-'):
        self.s.drive(line, 0)
        self.s.drive(line, 1, 620)
        self.pulse = self.s.t
        self.bit = 0

    def crc(self, data):
        c = 0
        for byte in data:
            for k in range(7, -1, -1):
                fb = (c >> 15 ^ byte >> k) & 1
                c = (c << 1 & 0xffff) ^ (0x8005 if fb else 0)
        return c

    # --- shortcuts ---
    def out_instruction(self, port, data):
        """LD A,data and OUT (port),A with their opcode fetches from EPROM."""
        self.ops += [('fetch', 0x1000), ('read', 0x1001), ('fetch', 0x1002), ('read', 0x1003),
                     ('out', port, data)]

    def poke(self, addr, data):
        """Put a byte straight into the 2114 models; chips and data bits come from the nets."""
        s = self.s
        decoder, buf = ('U74', 'U25') if addr & 1 else ('U84', 'U26')
        bank = addr >> 11 & 3 | (4 if addr & 0x2000 else 0)
        cs = s.net(f'{decoder}./O{bank}')
        for part, typ in s.types.items():
            if typ != '2114' or s.net(f'{part}./CS') != cs:
                continue
            m = s.chips[part].s.setdefault('m', {})
            v = 0
            for k in range(1, 5):
                for j in range(1, 9):
                    if s.net(f'{buf}.B{j}') == s.net(f'{part}.IO{k}'):
                        bit = [s.net(d) for d in self.D].index(s.net(f'{buf}.A{j}'))
                        v |= (data >> bit & 1) << (k - 1)
            m[addr >> 1 & 0x3ff] = v

    def peek(self, addr):
        s = self.s
        decoder, buf = ('U74', 'U25') if addr & 1 else ('U84', 'U26')
        bank = addr >> 11 & 3 | (4 if addr & 0x2000 else 0)
        cs = s.net(f'{decoder}./O{bank}')
        data = 0
        for part, typ in s.types.items():
            if typ != '2114' or s.net(f'{part}./CS') != cs:
                continue
            v = s.chips[part].s.get('m', {}).get(addr >> 1 & 0x3ff, 0)
            for k in range(1, 5):
                for j in range(1, 9):
                    if s.net(f'{buf}.B{j}') == s.net(f'{part}.IO{k}'):
                        bit = [s.net(d) for d in self.D].index(s.net(f'{buf}.A{j}'))
                        data |= (v >> (k - 1) & 1) << bit
        return data
