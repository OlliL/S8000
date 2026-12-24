"""Compares a 16 KB image of the CPU firmware 1.2 with the check sums of the four original PROMs (from MAME, s8k_cpu.cpp)."""
import sys, zlib
ORIGINAL = {'34-0715-01a (U76)': 0x81a4cac6, '34-0716-01a (U74)': 0xab2ca534, '34-0718-01a (U77)': 0x6b8b4536, '34-0717-01a (U75)': 0xc8d3be3b}
rom = open(sys.argv[1], 'rb').read()
bad = 0
for i, (name, crc) in enumerate(ORIGINAL.items()):
    part = rom[(i >> 1) * 0x2000 + (i & 1):((i >> 1) + 1) * 0x2000:2]
    ok = zlib.crc32(part) == crc; bad += not ok
    print(name, 'identical to the original' if ok else 'DIFFERENT')
sys.exit(bad != 0)
