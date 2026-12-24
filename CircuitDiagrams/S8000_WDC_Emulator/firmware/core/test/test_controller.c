// Test of the portable controller on the PC, with a simple platform. Expected values: FIRMWARE_MANUAL.md, chapters 2 to 4.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../address.h"
#include "../controller.h"

#define BLOCKS (605UL * 72)
static uint8_t disk[BLOCKS][512], memory[1 << 24], regs[16], status;
static bool waiting, bus_ok = true;
static uint8_t disk_error;
static uint16_t identifier; static int interrupts, seen_running, errors, checks;

bool host_command_waiting(void) { bool w = waiting; waiting = false; if (w) status &= 0x7F; return w; }
void host_get_registers(uint8_t *r) { memcpy(r, regs, 16); }
void host_set_status(uint8_t s) { status = s; if (s == 0xF1) ++seen_running; }
void host_end_command(uint8_t s) { status = s; }
void host_interrupt(uint16_t id) { identifier = id; ++interrupts; }
bool host_write_memory(uint32_t a, const uint8_t *d, uint16_t w) { if (!bus_ok || (a & 1)) return false; while (w--) { memory[a++ & 0xFFFFFF] = *d++; memory[a++ & 0xFFFFFF] = *d++; } return true; }
bool host_read_memory(uint32_t a, uint8_t *d, uint16_t w) { if (!bus_ok || (a & 1)) return false; while (w--) { *d++ = memory[a++ & 0xFFFFFF]; *d++ = memory[a++ & 0xFFFFFF]; } return true; }
static uint8_t timing;
bool host_timing_info(uint8_t n, uint8_t *info) { if (n >= 5) return false; for (int i = 0; i < 2 * BUS_TIMING_WORDS; ++i) info[i] = n * 16 + i; return true; }
void host_select_timing(uint8_t n) { timing = n; }
void disk_geometry(uint8_t u, drive_geometry *g) { drive_geometry f = {600, 605, 3, 24}; if (u) memset(g, 0, sizeof *g); else *g = f; }
uint8_t disk_read(uint8_t u, uint32_t b, uint8_t *d) { if (u || b >= BLOCKS) abort(); if (disk_error) return disk_error; memcpy(d, disk[b], 512); return 0; }
uint8_t disk_write(uint8_t u, uint32_t b, const uint8_t *d) { if (u || b >= BLOCKS) abort(); if (disk_error) return disk_error; memcpy(disk[b], d, 512); return 0; }
uint8_t disk_format(uint8_t u) { (void)u; return 0; }
void trace_command(const uint8_t *r, uint8_t s, uint8_t e) { (void)r; (void)s; (void)e; }

static uint8_t run(uint8_t code, uint8_t unit, uint8_t head, uint16_t cyl, uint8_t sector, uint16_t count, uint32_t address) {
  uint8_t r[16] = {code, unit, head, (uint8_t)cyl, cyl >> 8, sector, 0, 0, (uint8_t)count, count >> 8, (uint8_t)address, address >> 8, address >> 16};
  memcpy(regs, r, 16); waiting = true; seen_running = 0; controller_poll(); return status;
}
static void expect(const char *what, long got, long want) { ++checks; if (got != want) { ++errors; printf("ERROR %s: got %lX, expected %lX\n", what, got, want); } }
static void detail(const char *what, uint8_t unit, uint16_t cyl, uint8_t op) {
  expect(what, run(3, unit, 0, 0, 0, 0, 0x8000), 0xF9);
  expect(what, memory[0x8000] | memory[0x8001] | memory[0x8005], 0);
  expect(what, memory[0x8002] << 8 | memory[0x8003], cyl); expect(what, memory[0x8004], op);
}
int main(void) {
  for (uint32_t b = 0; b < BLOCKS; ++b) for (int i = 0; i < 512; ++i) disk[b][i] = b * 7 + i * 13 + (b >> 8);
  controller_init(); expect("idle", status, 0xF1);
  controller_poll(); expect("no command", status, 0xF1);

  static const uint8_t good[] = {0x00, 0x04, 0x05, 0x06, 0x07, 0x0C, 0x0F, 0x12, 0x13, 0x14, 0x15, 0x16, 0x17, 0x0B, 0x01, 0x02, 0x03};
  for (int code = 0; code < 32; ++code) {
    bool ok = memchr(good, code, sizeof good); if (code == 0x0E) continue;
    for (int flags = 0; flags < 0x80; flags += 0x20) { expect("code", run(code | flags, 0, 0, 5, 0, 1, 0x10000), ok ? 0xF9 : 0xFA); expect("accepted first", seen_running, 1); }
  }
  run(0x14, 0, 0, 0, 0, 0, 0);
  expect("self test", run(0x0E, 0, 0, 0, 0, 0, 0), 0xF1);
  for (int unit = 4; unit < 256; unit += 9) { expect("unit 4+", run(4, unit, 0, 0, 0, 0, 0), 0xFA); expect("not accepted", seen_running, 0); expect("ignores unit", run(0, unit, 0, 0, 0, 0, 0), 0xF9); }

  // Bus Timing: only with the key, an error leaves the normal timing
  for (int n = 0; n < 8; ++n) {
    timing = 9; memset(memory + 0x8000, 0xEE, 16); expect("timing", run(0x0A, 0, n, 0, 0, BUS_TIMING_KEY, 0x8000), n < 5 ? 0xF9 : 0xFA);
    expect("timing selected", timing, n < 5 ? n : 0); expect("timing info", memory[0x8009], n < 5 ? n * 16 + 9 : 0xEE); expect("timing guard", memory[0x800A], 0xEE);
  }
  run(0x0A, 0, 3, 0, 0, BUS_TIMING_KEY, 0x8000); expect("without key", run(0x0A, 0, 2, 0, 0, 1, 0x8000), 0xFA); expect("normal again", timing, 0);
  run(0x0A, 0, 3, 0, 0, BUS_TIMING_KEY, 0x8000); controller_init(); expect("normal after start", timing, 0);

  expect("15h", run(0x15, 0, 0, 0, 0, 0, 0xFEB4), 0xF9); expect("id", !memcmp(memory + 0xFEB4, "\x61\x11\x00\x0C", 4), 1);
  memset(memory + 0xFE00, 0xEE, 512); expect("16h", run(0x16, 0, 0, 0, 0, 0, 0xFEB4), 0xF9);
  static const uint8_t geometry[24] = {0x02, 0x58, 3, 24, 0x02, 0x5D}; expect("geometry", !memcmp(memory + 0xFEB4, geometry, 24), 1); expect("guard", memory[0xFEB3] << 8 | memory[0xFECC], 0xEEEE);

  // every block once, addressed as the CPU firmware does it
  int wrong = 0;
  for (uint32_t b = 0; b < 43200; ++b) { if (run(1, 0, b / 24 % 3, b / 72, b % 24, 256, 0xFA00) != 0xF9 || memcmp(memory + 0xFA00, disk[b + 72], 512)) ++wrong; }
  expect("all blocks", wrong, 0);
  // long, short, over 64 KB and over cylinders
  static const uint16_t counts[] = {1, 2, 255, 256, 257, 1000, 6144, 18432, 65535};
  for (unsigned i = 0; i < sizeof counts / 2; ++i) {
    uint32_t n = 2UL * counts[i], a = 0x2FF00; memset(memory + 0x20000, 0xAA, 0x40000);
    expect("read", run(1, 0, 2, 59, 23, counts[i], a), 0xF9); expect("data", !memcmp(memory + a, disk[60 * 72 + 71], n), 1);
    expect("guard", memory[a - 1] == 0xAA && memory[a + n] == 0xAA, 1);
    for (uint32_t k = 0; k < n; ++k) memory[a + k] = rand();
    expect("write", run(2, 0, 1, 100, 5, counts[i], a), 0xF9); expect("written", !memcmp(memory + a, disk[101 * 72 + 29], n), 1);
  }
  expect("no words", run(1, 0, 99, 9999, 99, 0, 0), 0xF9);
  expect("last block", run(1, 0, 2, 599, 23, 256, 0), 0xF9); expect("past the end", run(1, 0, 2, 599, 23, 257, 0), 0xFA);
  expect("cylinder", run(1, 0, 0, 600, 0, 1, 0), 0xFA); expect("head", run(1, 0, 3, 0, 0, 1, 0), 0xFA); expect("sector", run(1, 0, 0, 0, 24, 1, 0), 0xFA);
  expect("seek", run(6, 0, 0, 599, 0, 0, 0), 0xF9); detail("after seek", 0, 600, 0); expect("seek too far", run(6, 0, 0, 600, 0, 0, 0), 0xFA);

  expect("CE", run(0x0F, 0, 0, 0, 0, 0, 0), 0xF9); expect("last physical", run(1, 0, 2, 604, 23, 256, 0x100), 0xF9); expect("data", !memcmp(memory + 0x100, disk[BLOCKS - 1], 512), 1);
  expect("raw", run(0x0B, 0, 1, 300, 7, 0, 0x200), 0xF9); expect("header", !memcmp(memory + 0x200, "\x19\x39\x01\x2C\0\0\0\0", 8), 1); expect("raw data", !memcmp(memory + 0x208, disk[300 * 72 + 31], 512), 1);
  expect("exit CE", run(0x14, 0, 0, 0, 0, 0, 0), 0xF9); expect("logical again", run(1, 0, 0, 604, 0, 1, 0), 0xFA);

  // units without a drive
  for (int u = 1; u < 4; ++u) { expect("no drive", run(1, u, 0, 0, 0, 1, 0), 0xFA); expect("restore", run(4, u, 0, 0, 0, 0, 0), 0xFD); detail("no drive", u, 0, 0x10); }
  // errors, and that they are cleared after they have been read
  disk_error = 0x20; expect("data error", run(1, 0, 0, 7, 0, 1, 0), 0xFD); disk_error = 0; detail("data error", 0, 0, 0x20); detail("cleared", 0, 0, 0);
  expect("no seek", run(0x81, 0, 0, 7, 0, 1, 0), 0xFD); detail("no seek", 0, 0, 8); run(6, 0, 0, 7, 0, 0, 0); expect("no seek, right place", run(0x81, 0, 0, 7, 0, 1, 0), 0xF9);
  bus_ok = false; expect("no bus", run(1, 0, 0, 7, 0, 1, 0), 0xFD); bus_ok = true; detail("no bus", 0, 0, 0x10);
  // interrupt identifier
  interrupts = 0; run(0x0C, 0, 0, 0, 0x5C, 0, 0); expect("no interrupt", interrupts, 0);
  run(0x20, 0, 0, 0, 0, 0, 0); expect("id good", identifier, 0x005C); run(0x24, 2, 0, 0, 0, 0, 0); expect("id error", identifier, 0x215C); run(0x24, 7, 0, 0, 0, 0, 0); expect("id bad unit", identifier, 0xF85C); expect("count", interrupts, 3);
  printf("%d checks, %d errors\n", checks, errors);
  return errors != 0;
}
