#!/usr/bin/env python3
"""Runs the measured net list through the typical sequences, checks them and draws
the timing diagrams of ../THEORY_OF_OPERATION.md.

    python3 scenarios.py            all scenarios
    python3 scenarios.py host_dma   only this one
    python3 scenarios.py --de       German pictures in ../theory/de, texts from ../theory/lang.py
"""
import multiprocessing
import os
import random
import sys

from bench import BCLK, DRIVE_CLOCK, Bench
from timing import Diagram
from lang import OUT  # found through timing

BUFFER = 0x4240                             # track_buffer
SECTOR_WORDS = 261
AD, D = Bench.AD, Bench.D


def check(name, ok, info=''):
    print(f"  {'ok  ' if ok else 'FAIL'} {name}{': ' if info else ''}{info}")
    return ok


def first(sim, ref, value, after):
    return next((t for t in sim.edges(ref, value, after)), None)


def bus_signals(d, irq=False):
    d.sig('P1.BCLK', 'BCLK', 'P1-C27').bus([f'P1.S{k}' for k in range(4)], 'S0-S3', 'P1')
    d.sig('P1.AS-', 'AS-', 'P1-B12').sig('P1.DS-', 'DS-', 'P1-C12').sig('P1.R/W-', 'R/W-', 'P1-A9')
    return d.bus(AD, 'AD0-AD15', 'P1')


# ---------------------------------------------------------------------------------------------
def clocks():
    b = Bench()
    s = b.s
    s.run(7000)
    t = first(s, 'P1.BCLK', 1, 5000)
    t = next(x for x in s.edges('U139.CLK', 1, t))
    t = max(x for x in s.edges('P1.BCLK', 1, 0, t))
    Diagram(s, 'Clocks', t, -100, 1000).sig('P1.MCLK', 'MCLK', 'P1-B27').sig('P1.BCLK', 'BCLK', 'P1-C27') \
        .sig('U59./2Y2', 'BCLK inverted', 'U59-7').sig('U140.CLK', 'Z80 clock', 'TP1') \
        .sig('U103./Q2', 'DMA clock flip-flop', 'U103-8').sig('U139.CLK', 'DMA clock', 'TP2').save(f'{OUT}/clocks.svg')
    p = [b - a for a, b in zip(s.edges('U140.CLK', 1, 3000), s.edges('U140.CLK', 1, 3000)[1:])]
    q = [b - a for a, b in zip(s.edges('U139.CLK', 1, 3000), s.edges('U139.CLK', 1, 3000)[1:])]
    return [check('Z80 clock 180 ns', set(map(round, p)) == {180}), check('DMA clock 360 ns', set(map(round, q)) == {360})]


def z80_wait():
    b = Bench()
    s, got = b.s, []
    s.run(2500)
    b.ops += [('write', 0x4242, 0x5A), ('read', 0x4242, got), ('out', 0x00, 0x87), ('out', 0x70, 0x91)]
    s.run(7500)
    log = {(x[1], x[2]): x for x in b.log}
    t = max(s.edges('U140./MREQ', 0, 0, log['read', 0x4242][0]))
    t = max(s.edges('U140.CLK', 1, 0, t))
    Diagram(s, 'Z80: read from RAM (one wait state), then write to the DMA (port 00h, three wait states)', t, -60, 2300) \
        .sig('U140.CLK', 'Z80 clock', 'TP1').bus(b.A, 'A0-A15', 'U140').sig('U140./MREQ', 'MREQ-', 'U140-19') \
        .sig('U140./IORQ', 'IORQ-', 'U140-20').sig('U140./RD', 'RD-', 'U140-21').sig('U140./WR', 'WR-', 'U140-22') \
        .sig('U55.Q0', 'U55 Q0', 'U55-2').sig('U55.Q1', 'U55 Q1', 'U55-7').sig('U55.Q3', 'U55 Q3', 'U55-15') \
        .sig('U140./WAIT', 'WAIT-', 'U64-8').bus(D, 'D0-D7', 'U140').save(f'{OUT}/z80_wait.svg')
    return [check('RAM data', got == [0x5A]), check('one wait state for memory', log['read', 0x4242][4] == 1),
            check('three wait states for the DMA port', log['out', 0][4] == 3),
            check('no wait state for other ports', log['out', 0x70][4] == 0)]


def host_register():
    b = Bench()
    s, r = b.s, []
    t = []

    def host():
        yield 4000
        t.append(s.t)
        yield from b.host_io(0x8001, 0xA5)
        yield from b.host_io(0x8001, out=r)
        yield from b.host_io(0x9001, out=r)
    s.spawn(host())
    s.run(9000)
    a = first(s, 'P1.BCLK', 1, first(s, 'P1.AS-', 0, t[0]))
    d = Diagram(s, 'Host writes A5h to register 8001h and reads it back', a, -120, 1850)
    bus_signals(d).sig('U3./O0', 'register select', 'U3-15').sig('U5-3', 'C/S write strobe', 'U5-3') \
        .sig('U4-8', 'WE2- of U18, U19', 'U4-8').sig('U4-5', 'WE1- of U18, U19', 'U4-5').sig('U4-6', 'OE- of U18, U19', 'U4-6') \
        .sig('U114-6', 'transceiver direction', 'U114-6').save(f'{OUT}/host_register.svg')
    return [check('A5h read back', r[0] & 0xff == 0xA5, hex(r[0])), check('other base address: no answer', r[1] == 0xffff)]


def command():
    b = Bench()
    s, r, z = b.s, [], []
    t = []
    s.run(2500)
    b.ops.append(('out', 0x70, 0x91))

    def host():
        yield 2000
        yield from b.host_io(0x8010, out=r)
        t.append(s.t)
        yield from b.host_io(0x8000, 0x21)
        yield from b.host_io(0x8010, out=r)
        b.ops += [('in', 0x21, z), ('in', 0x60, z), ('out', 0x70, 0x91)]
        yield 3600
        yield from b.host_io(0x8010, out=r)
        b.ops += [('out', 0x70, 0x99)]
        yield 1800
        yield from b.host_io(0x8010, out=r)
    s.spawn(host())
    s.run(18000)
    a = first(s, 'P1.BCLK', 1, first(s, 'P1.AS-', 0, t[0]))
    Diagram(s, 'Command handshake: 8000h written, seen by the Z80, answered with 91h', a, -200, 7000) \
        .gap('Host').sig('P1.AS-', 'AS-', 'P1-B12').sig('P1.DS-', 'DS-', 'P1-C12').sig('P1.R/W-', 'R/W-', 'P1-A9') \
        .bus(AD[:8], 'AD0-AD7', 'P1').gap('Flip-flops') \
        .sig('U12-13', 'clear U12', 'U30-11').sig('U12.Q1', 'no command (PB4)', 'U12-5').sig('U12.Q2', 'C/S bit 7', 'U12-9') \
        .gap('Z80').sig('U140./IORQ', 'IORQ-', 'U140-20').sig('U140./RD', 'RD-', 'U140-21') \
        .sig('U140./WR', 'WR-', 'U140-22').bus(b.A[:8], 'A0-A7', 'U140').save(f'{OUT}/command.svg')
    v = [x & 0xff for x in r]
    return [check('C/S register F1 71 F1 F9', v == [0xF1, 0x71, 0xF1, 0xF9], ' '.join(f'{x:02X}' for x in v)),
            check('PB4 low while the command waits', not z[0] & 0x10), check('Z80 reads 21h at port 60h', z[1] == 0x21)]


def interrupt():
    b = Bench()
    s, r, z = b.s, [], []
    t = []
    s.run(2500)
    b.ops += [('out', 0x40, 0x34), ('out', 0x41, 0x10)]

    def host():
        yield ('P1.INT2-', 0)
        t.append(s.t)
        yield 1500
        yield from b.host_io(0, status=7, out=r)
        yield 300
        r.append((s.get('P1.INT2-'), s.get('U142.PB5')))
        yield 1000
        yield from b.host_io(0x8010, 0)
        yield 300
        r.append((s.get('P1.INT2-'), s.get('U142.PB5')))
    s.spawn(host())
    s.run(9000)
    Diagram(s, 'Interrupt: request, vector interrupt acknowledge, clearing by a write to 8010h', t[0], -700, 4200) \
        .gap('Z80').sig('U140./WR', 'WR- (port 41h)', 'U140-22').gap('Interrupt logic') \
        .sig('U125.Q2', 'request', 'U125-9').sig('U125.Q1', 'under service', 'U125-5') \
        .sig('U142.PB5', 'pending (PB5)', 'U126-6').gap('Bus') \
        .sig('P1.INT2-', 'INT2- (VI)', 'P1-B8').sig('P1.IEO2', 'IEO2', 'P1-B6') \
        .bus([f'P1.S{k}' for k in range(4)], 'S0-S3', 'P1').sig('P1.AS-', 'AS-', 'P1-B12') \
        .sig('P1.DS-', 'DS-', 'P1-C12').bus(AD, 'AD0-AD15', 'P1').save(f'{OUT}/interrupt.svg')
    return [check('identifier 1034h', r[0] == 0x1034, hex(r[0])),
            check('after the acknowledge: line released, still pending', r[1] == (1, 1)),
            check('after writing 0 to 8010h: not pending', r[2] == (1, 0))]


def dma_run(to_host, words, wait=0, other_master=False):
    b = Bench()
    s, got = b.s, []
    b.mem_wait = wait
    s.run(2500)
    for k in range(words):
        b.poke(0x4248 + 2 * k, 0x11 * (2 * k + 1))
        b.poke(0x4249 + 2 * k, 0x11 * (2 * k + 2))
        b.memory[0x12FA00 + 2 * k] = 0xA001 + k
    b.ops += [('out', 0x30, 0x12), ('out', 0x50, 0x88)]
    a = (0x4248 // 2, 0xFA00 // 2, words, False, True) if to_host else (0xFA00 // 2, 0x4248 // 2, words, True, False)
    b.ops += [('call', lambda: s.spawn(b.dma(*a))), ('out', 0x00, 0x87)]
    if other_master:
        s.drive('P1.BUSREQ-', 0, 1500, 'oc:other')
        s.drive('P1.BUSREQ-', None, 7000, 'oc:other')
    s.run(12000 + 2200 * words + (6000 if other_master else 0))
    return b


def host_dma():
    ok = []
    b = dma_run(True, 3)
    s = b.s
    t = s.edges('P1.AS-', 0, 2500)
    a = max(s.edges('U139.CLK', 1, 0, s.edges('U139./RD', 0, 2500)[0]))
    d = Diagram(s, 'Host DMA, buffer to host memory: one word (no WAIT-)', a, -60, 1560)
    d.sig('P1.BCLK', 'BCLK', 'P1-C27').sig('U139.CLK', 'DMA clock', 'TP2').gap('DMA cycles') \
        .sig('U139./MREQ', 'MREQ-', 'U139-12').sig('U139./IORQ', 'IORQ-', 'U139-10').sig('U139./RD', 'RD-', 'U139-9') \
        .sig('U139./WR', 'WR-', 'U139-8').gap('ZBI').sig('P1.AS-', 'AS-', 'P1-B12').sig('P1.DS-', 'DS-', 'P1-C12') \
        .sig('P1.R/W-', 'R/W-', 'P1-A9').bus(AD, 'AD0-AD15', 'P1').sig('U103./Q1', 'address phase', 'U103-6')
    e = s.edges('P1.DS-', 0, t[0])[0]
    d.span(t[0], s.edges('P1.AS-', 1, t[0])[0], 'AS-', f"{s.edges('P1.AS-', 1, t[0])[0] - t[0]:.0f} ns")
    d.span(e, s.edges('P1.DS-', 1, e)[0], 'DS-', f"{s.edges('P1.DS-', 1, e)[0] - e:.0f} ns")
    d.save(f'{OUT}/host_dma_write.svg')
    ok += [check('words in host memory', [b.memory[0x12FA00 + 2 * k] for k in range(3)] == [0x1122, 0x3344, 0x5566]),
           check('word period 1440 ns', round(t[1] - t[0]) == 1440, f'{t[1] - t[0]:.0f}')]
    # bus request
    q = first(s, 'P1.BUSREQ-', 0, 2500)
    Diagram(s, 'Bus request: from the enabled DMA to the first bus transaction and back', q, -1400, 7800) \
        .sig('U139./BUSREQ', 'DMA BUSREQ-', 'U139-15').sig('U140./BUSREQ', 'Z80 BUSREQ-', 'U140-25') \
        .sig('U140./BUSACK', 'Z80 BUSACK-', 'U140-23').gap('ZBI').sig('P1.BUSREQ-', 'BUSREQ-', 'P1-C3') \
        .sig('P1.BAI-', 'BAI-', 'P1-A3').sig('P1.BAO-', 'BAO-', 'P1-B3').gap('Back to the DMA') \
        .sig('U139./BAI', 'DMA BAI-', 'U139-14').sig('U135-6', 'board is bus master', 'U135-6') \
        .sig('P1.AS-', 'AS-', 'P1-B12').sig('P1.DS-', 'DS-', 'P1-C12').save(f'{OUT}/bus_request.svg')
    ok.append(check('BAO- is passed on after the transfer', bool(s.edges('P1.BAO-', 0, t[2]))))
    b = dma_run(False, 3, 600)
    s = b.s
    t = s.edges('P1.AS-', 0, 2500)
    a = max(s.edges('U139.CLK', 1, 0, max(s.edges('U139./IORQ', 0, 2500, t[0]))))
    d = Diagram(s, 'Host DMA, host memory to buffer: one word, WAIT- held for 600 ns', a, -60, 1900)
    d.sig('P1.BCLK', 'BCLK', 'P1-C27').sig('U139.CLK', 'DMA clock', 'TP2').gap('DMA cycles') \
        .sig('U139./IORQ', 'IORQ-', 'U139-10').sig('U139./RD', 'RD-', 'U139-9').sig('U139./MREQ', 'MREQ-', 'U139-12') \
        .sig('U139./WR', 'WR-', 'U139-8').gap('ZBI').sig('P1.AS-', 'AS-', 'P1-B12').sig('P1.DS-', 'DS-', 'P1-C12') \
        .sig('P1.WAIT-', 'WAIT-', 'P1-B1').bus(AD, 'AD0-AD15', 'P1').sig('U93.Q2', 'clock enable', 'U93-9')
    e = s.edges('P1.DS-', 0, t[0])[0]
    d.span(e, s.edges('P1.DS-', 1, e)[0], 'DS-', f"{s.edges('P1.DS-', 1, e)[0] - e:.0f} ns")
    d.save(f'{OUT}/host_dma_read.svg')
    ok += [check('words in the buffer', [b.peek(0x4248 + k) for k in range(6)] == [0xA0, 1, 0xA0, 2, 0xA0, 3]),
           check('WAIT- adds whole bus clocks', round(t[1] - t[0]) == 1800, f'{t[1] - t[0]:.0f}')]
    b = dma_run(True, 2, other_master=True)
    s = b.s
    own = first(s, 'U105.Q2', 1, 2500)
    ok.append(check('waits while another module requests the bus', own > 9500 and len(b.host_log) == 2, f'{own:.0f}'))
    return ok


# ---------------------------------------------------------------------------------------------
def sector():
    random.seed(1)
    return [0x19, 0x2B, 0x01, 0x57, 0, 0, 0, 0] + [random.randrange(256) for _ in range(512)] + [0, 0]


def start_disk(write, words):
    b = Bench()
    s = b.s
    s.run(2500)
    s.spawn(b.drive_clock())
    a, w = BUFFER // 2, 0xC000 // 2
    b.out_instruction(0x50, 0)
    b.out_instruction(0x00, 0x87)
    b.ops.append(('call', lambda: s.spawn(b.dma(*((a, w) if write else (w, a)), words,
                                                ready=lambda s: s.get('U139.RDY')))))
    b.out_instruction(0x20, 0x24 if write else 0x14)
    b.out_instruction(0x20, 0x04)
    return b


def pulse(b, line='P2.SECTOR-'):
    b.sector_pulse(line)
    b.p0 = b.s.t


def decode(written):
    """Bits on the write data pair -> (position of the mark, bytes)."""
    bits = [written.get(k, 0) for k in range(max(written) + 1)]
    st = bits.index(1) - 3
    return st, [int(''.join(map(str, bits[k:k + 8])), 2) for k in range(st, len(bits) - 7, 8)]


def track_image(data):
    """Bits of one sector as the controller writes it (checked by disk_write)."""
    b = Bench.crc
    h, d = b(None, data[:6]), b(None, data[8:520])
    raw = data[:6] + [h >> 8, h & 255] + data[8:520] + [d >> 8, d & 255]
    bits = [0] * 98 + [x >> k & 1 for x in raw for k in range(7, -1, -1)]
    return bits + [0] * (Bench.BITS - len(bits))


def disk_write():
    b = start_disk(True, 2 * SECTOR_WORDS)
    s, data = b.s, sector()
    for j in range(2):
        for k, v in enumerate(data):
            b.poke(BUFFER + 522 * j + k, v)
    s.run(18000)
    ok = [check('CPU has released its bus before the sector pulse', s.get('U140./BUSACK') == 0)]
    pulse(b)
    p = b.p0
    s.run(p + 45000)
    r = s.edges('U139.RDY', 1, p)[0]
    Diagram(s, 'Disk write: from the sector pulse to the header mark', p, -1000, 21000) \
        .sig('P2.SECTOR-', 'SECTOR-', 'P2-B11').sig('P2.WRITE_ENABLE', 'WRITE_ENABLE', 'P2-A20') \
        .bus([f'U32.Q{k}' for k in range(4)], 'word counter', 'U32').sig('U39.TC', 'last bit of word', 'U39-15') \
        .gap('Sequencer PROM U31').sig('U31.O0', 'O0 request words', 'U31-12').sig('U31.O1', 'O1 shift enable', 'U31-11') \
        .sig('U31.O2', 'O2 send CRC', 'U31-10').gap('Word transfer').sig('U139.RDY', 'RDY', 'U139-25') \
        .sig('U139./RD', 'DMA RD-', 'U139-9').sig('U139./WR', 'DMA WR-', 'U139-8') \
        .sig('P2.BI-DATA', 'BI-DATA', 'P2-B17').save(f'{OUT}/disk_write_start.svg')
    s.run(p + Bench.BITS * DRIVE_CLOCK)
    one = dict(b.written)
    b.written.clear()
    pulse(b)
    s.run(b.p0 + 4350 * DRIVE_CLOCK)
    for n, w in (('first', one), ('second', b.written)):
        st, raw = decode(w)
        ok += [check(f'{n} sector: mark at bit 98, header and data', st == 98 and raw[:6] == data[:6] and raw[8:520] == data[8:520], st),
               check(f'{n} sector: both CRC words', raw[6] << 8 | raw[7] == b.crc(data[:6]) and raw[520] << 8 | raw[521] == b.crc(data[8:520]))]
    ok.append(check('write image as used by disk_read', track_image(data) == [one.get(k, 0) for k in range(Bench.BITS)]))
    we = s.edges('P2.WRITE_ENABLE', 0, p)[0] - p
    ok.append(check('WRITE_ENABLE ends after 268 words', abs(we - 268 * 16 * DRIVE_CLOCK) < 300, f'{we / 1000:.1f} us'))
    e = p + we
    Diagram(s, 'Disk write: end of the first of two sectors', p, we - 14000, Bench.BITS * DRIVE_CLOCK + 3000) \
        .sig('P2.SECTOR-', 'SECTOR-', 'P2-B11').sig('P2.WRITE_ENABLE', 'WRITE_ENABLE', 'P2-A20') \
        .sig('U31.O0', 'O0 request words', 'U31-12').sig('U31.O1', 'O1 shift enable', 'U31-11') \
        .sig('U31.O2', 'O2 send CRC', 'U31-10').sig('U31.O3', 'O3 keep writing', 'U31-9') \
        .sig('U56.CWE', 'CRC generator CWE', 'U56-10').sig('U139.RDY', 'RDY', 'U139-25') \
        .sig('P2.BI-DATA', 'BI-DATA', 'P2-B17').save(f'{OUT}/disk_write_end.svg')
    return ok


def disk_read():
    b = start_disk(False, SECTOR_WORDS)
    s, data = b.s, sector()
    s.run(18000)
    a = s.edges('U142.PA4', 1)[0]
    Diagram(s, 'Start of a disk transfer: the DMA takes the bus before the sector pulse', a, -6000, 4000) \
        .sig('U140./WR', 'WR-', 'U140-22').bus(b.A[:8], 'A0-A7', 'U140').sig('U142.PA4', 'read start (PA4)', 'U142-10') \
        .sig('U139./BUSREQ', 'DMA BUSREQ-', 'U139-15').sig('U58.Q4', 'delay chain Q4', 'U58-10') \
        .sig('U140./BUSREQ', 'Z80 BUSREQ-', 'U140-25').sig('U140./BUSACK', 'Z80 BUSACK-', 'U140-23') \
        .sig('U139.RDY', 'RDY', 'U139-25').save(f'{OUT}/disk_start.svg')
    b.stream = track_image(data)
    pulse(b)
    p = b.p0
    s.run(p + 40000)
    Diagram(s, 'Disk read: from the sector pulse to the first words', p, -1000, 33000) \
        .sig('P2.SECTOR-', 'SECTOR-', 'P2-B11').sig('P2.READ_ENABLE', 'READ_ENABLE', 'P2-B19') \
        .sig('P2.BI-DATA', 'BI-DATA', 'P2-B17').sig('U52./E_OUT', 'mark found', 'U52-19') \
        .sig('U77.Q1', 'searching', 'U77-5').bus([f'U32.Q{k}' for k in range(4)], 'word counter', 'U32') \
        .sig('U50.CLK', 'word latch clock', 'U67-8').sig('U139.RDY', 'RDY', 'U139-25').sig('U139./RD', 'DMA RD-', 'U139-9') \
        .sig('U139./WR', 'DMA WR-', 'U139-8').sig('U22.O1', 'O1 check CRC', 'U22-11').save(f'{OUT}/disk_read_start.svg')
    s.run(p + 4400 * DRIVE_CLOCK)
    got = [b.peek(BUFFER + k) for k in range(522)]
    end = s.edges('U140./BUSACK', 1, p)[0] - p
    stop = s.edges('P2.READ_ENABLE', 0, p)[0] - p
    Diagram(s, 'Disk read: end of a transfer of one sector', p, end - 8000, end + 4000) \
        .sig('P2.BI-DATA', 'BI-DATA', 'P2-B17').sig('U50.CLK', 'word latch clock', 'U67-8').sig('U139.RDY', 'RDY', 'U139-25') \
        .sig('U139./WR', 'WR- (DMA, Z80)', 'U139-8').sig('U22.O1', 'O1 check CRC', 'U22-11') \
        .sig('U139./BUSREQ', 'DMA BUSREQ-', 'U139-15').sig('U140./BUSACK', 'Z80 BUSACK-', 'U140-23') \
        .sig('U142.PA4', 'read start (PA4)', 'U142-10').sig('P2.READ_ENABLE', 'READ_ENABLE', 'P2-B19').save(f'{OUT}/disk_read_end.svg')
    return [check('sector in the buffer', got[:6] == data[:6] and got[8:520] == data[8:520]),
            check('no CRC error', not s.edges('U142.PA7', 1, p)),
            check('261 words', len(b.dma_words) == SECTOR_WORDS),
            check('bus back at the Z80, then READ_ENABLE off', end < stop, f'{end / 1000:.1f} us, {stop / 1000:.1f} us')]


def crc_error(bit, name):
    b = start_disk(False, SECTOR_WORDS)
    s = b.s
    s.run(18000)
    b.stream = track_image(sector())
    b.stream[bit] ^= 1
    pulse(b)
    s.run(b.p0 + 4400 * DRIVE_CLOCK)
    e = s.edges('U142.PA7', 1, b.p0)
    return [check(f'one wrong bit in the {name}: PA7 is set', len(e) == 1, f'{(e[0] - b.p0) / 1000:.1f} us' if e else '')]


def crc_header():
    return crc_error(130, 'header')


def crc_data():
    return crc_error(1000, 'data')


def no_mark():
    b = start_disk(False, 4)
    s = b.s
    s.run(18000)
    b.stream = [0] * Bench.BITS
    pulse(b)
    p = b.p0
    s.run(p + 45000)
    f = s.edges('U66.Q1', 1, p)
    return [check('blank sector: reading starts without a mark after 8 words', len(f) == 1 and len(b.dma_words) == 4,
                  f'{(f[0] - p) / 1000:.1f} us' if f else '')]


def reset_while_writing():
    b = start_disk(True, SECTOR_WORDS)
    s = b.s
    s.run(18000)
    pulse(b)
    p = b.p0
    s.run(p + 100000)
    s.drive('P1.RESET-', 0)
    s.drive('U142.PB0', None, 300)              # PIO back to inputs
    s.run(p + 4400 * DRIVE_CLOCK)
    m = first(s, 'P2.MASTER_RESET-', 0, p)
    return [check('reset pulls MASTER_RESET- at once and holds it', m - p < 101000 and not s.edges('P2.MASTER_RESET-', 1, m)),
            check('the write flip-flop itself only ends with the sector', s.edges('P2.WRITE_ENABLE', 0, p)[0] - p > 600000)]


def power_bad():
    b = start_disk(True, 2 * SECTOR_WORDS)
    s = b.s
    s.run(18000)
    pulse(b)
    p = b.p0
    s.run(p + 100000)
    s.drive('P1.PWRBAD-', 0)
    s.run(p + Bench.BITS * DRIVE_CLOCK)
    b.sector_pulse()
    s.run(s.t + 20000)
    ok = [check('PWRBAD-: the sector is completed', abs(s.edges('P2.WRITE_ENABLE', 0, p)[0] - p - 664800) < 300),
          check('PWRBAD-: the next sector pulse starts nothing', not s.edges('P2.WRITE_ENABLE', 1, p + 1000))]
    b = start_disk(True, SECTOR_WORDS)
    s = b.s
    s.run(18000)
    s.drive('P1.PWRBAD-', 0)
    s.run(19000)
    return ok + [check('PWRBAD- acts like a pulse on a prepared transfer', s.get('P2.WRITE_ENABLE') == 1)]


ALL = [clocks, z80_wait, host_register, command, interrupt, host_dma, disk_write, disk_read, crc_header, crc_data, no_mark,
       reset_while_writing, power_bad]


def job(name):
    import contextlib
    import io
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        ok = all(globals()[name]())
    return name, ok, out.getvalue()


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    names = [a for a in sys.argv[1:] if a != '--de'] or [f.__name__ for f in ALL]
    with multiprocessing.Pool(min(4, os.cpu_count() or 1)) as pool:
        results = pool.map(job, names, chunksize=1)
    for name, ok, text in results:
        print(name)
        print(text, end='')
    sys.exit(not all(ok for _, ok, _ in results))
