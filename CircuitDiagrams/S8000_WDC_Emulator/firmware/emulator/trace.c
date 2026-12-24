// One line per command on the serial interface. The text goes into a buffer and leaves it while the controller is idle.
#include "../common/uart.h"
#include "../core/platform.h"
#include "trace.h"

#define SIZE 1024                                  // power of two
#define LINE 48
static char ring[SIZE];
static uint16_t head, tail;
static bool lost;

static void put(char c) { ring[head++ & (SIZE - 1)] = c; }
static void nibble(uint8_t n) { put(n < 10 ? '0' + n : 'A' - 10 + n); }
static void hex(uint8_t v) { nibble(v >> 4); nibble(v & 15); }
static void field(char name, uint8_t v) { put(' '); put(name); hex(v); }

void trace_command(const uint8_t *r, uint8_t status, uint8_t error) {
  if ((uint16_t)(head - tail) > SIZE - LINE) { lost = true; return; }
  if (lost) { lost = false; put('.'); put('.'); put('.'); put('\r'); put('\n'); }
  hex(r[REG_COMMAND]);
  field('U', r[REG_UNIT]); field('H', r[REG_HEAD]);
  field('C', r[REG_CYL_HI]); hex(r[REG_CYL_LO]);
  field('S', r[REG_SECTOR]);
  field('N', r[REG_COUNT_HI]); hex(r[REG_COUNT_LO]);
  field('A', r[REG_ADDR_HI]); hex(r[REG_ADDR_MID]); hex(r[REG_ADDR_LO]);
  field('=', status);
  if (error) field('E', error);
  put('\r'); put('\n');
}

void trace_poll(void) { if (head != tail && uart_ready()) uart_putc(ring[tail++ & (SIZE - 1)]); }
