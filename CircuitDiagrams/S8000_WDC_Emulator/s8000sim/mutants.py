"""Does the test program find errors? Runs it on boards with one wiring fault and on emulator firmware with one bug each.
   Every line must say "found". Needs avr-gcc. Takes about 1 minute on 8 processors."""
import os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); FIRMWARE = os.path.join(HERE, '..', 'firmware')
SIM = [os.path.join(HERE, 's8000sim'), '--limit', '12', '--until', 'END OF TEST:', '--until', ' ERRORS', '--until', '?']
BUGS = [  # file, original, changed
    ('emulator/bus_master.c', 'to_boundary && to_boundary < n', 'to_boundary > 0x7FFF', 'bursts run over the 64 KB boundary'),
    ('emulator/bus_master.c', 'set_high_address(address >> 16);', 'set_high_address(address >> 16 & 7);', 'A19 missing'),
    ('emulator/disk_image.c', 'w += 0x9E37; *data++ = w >> 8; *data++ = (uint8_t)w;', 'w += 0x9E37; *data++ = (uint8_t)w; *data++ = w >> 8;', 'bytes swapped'),
    ('core/controller.c', 'memset(buffer + 2 * words, 0, WDC_SECTOR_SIZE - 2 * words);', '', 'rest of a sector not cleared'),
    ('core/controller.c', '(registers[REG_ADDR_LO] & 0xFE)', '(registers[REG_ADDR_LO] | 0)', 'odd address not made even'),
    ('core/controller.c', 'if (r.end == END_ERROR && r.error', 'if (0 && r.error', 'no restore after an error'),
    ('core/controller.c', 'q->words -= words;', 'q->words -= words; if (q->words == 1) q->words = 0;', 'last word missing'),
    ('core/address.c', '  a->head = 0;\n  ++a->cylinder;', '  a->head = 0;', 'no change of the cylinder'),
    ('core/address.c', 'return a->sector < g->sectors &&', 'return a->sector <= g->sectors &&', 'sector limit one too high'),
    ('emulator/host_registers.c', 'ISR(INT0_vect, ISR_NAKED) {', 'ISR(INT0_vect, ISR_NAKED) {\n  __asm__ volatile(".rept 60\\n nop\\n .endr");', 'bit 7 cleared 3 us late'),
]
OPENS = ['U14-%d' % n for n in (6, 7, 8, 9, 10)]            # address lines and others of the RAM, host side
SHORTS = [('AD3', 'AD4'), ('AD12', 'AD13'), ('AD17', 'AD18')]

def simulate(arguments):
    r = subprocess.run(SIM + arguments, capture_output=True, text=True, errors='replace').stdout.replace('\r', '')
    if 'PASSED' in r: return 'NOT FOUND', ''
    m = re.search(r'^ *(\d+)  (.*?)\.*(?: |\.) *\n+ .*\n', r, re.M)
    return 'found', 'test %s: %s' % m.groups() if m else 'no boot' if 'test program' not in r else 'stopped'
def bug(entry):
    file, old, new, name = entry
    with tempfile.TemporaryDirectory() as d:
        shutil.copytree(FIRMWARE, d + '/firmware', ignore=shutil.ignore_patterns('*.elf'))
        path = d + '/firmware/' + file; s = open(path).read()
        n = s.count(old); s = s.replace(old, new)
        if n != 1: return 'firmware: ' + name, 'NOT INJECTED', ''
        open(path, 'w').write(s)
        subprocess.run(['make', '-s', '-C', d + '/firmware/emulator', 'emulator.elf'], check=True, capture_output=True)
        return ('firmware: ' + name, *simulate([d + '/firmware/emulator/emulator.elf']))
HEX = FIRMWARE + '/emulator/emulator.hex'
jobs = [lambda e=e: bug(e) for e in BUGS] + [lambda p=p: ('open pin ' + p, *simulate(['--open', p, HEX])) for p in OPENS] \
     + [lambda s=s: ('short %s %s' % s, *simulate(['--short', *s, HEX])) for s in SHORTS]
with ThreadPoolExecutor(os.cpu_count()) as pool: results = list(pool.map(lambda j: j(), jobs))
for name, state, where in results: print('%-52s %-10s %s' % (name, state, where))
sys.exit(any(s != 'found' for _, s, _ in results))
