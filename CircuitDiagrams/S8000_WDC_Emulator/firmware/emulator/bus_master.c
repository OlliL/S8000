// Memory cycles on the ZBI bus, made by program. Interrupts are not active here, see host_registers.c. One clock is 50 ns.
#include "../common/board.h"
#include "../core/platform.h"

#define BURST_WORDS   32                           // per bus grant; holds the bus no longer than the 64 faster words of the original (92 us)
#define WAIT_LIMIT    250                          // loops of about 6 clocks
#define GRANT_LIMIT   60000U                       // loops of about 9 clocks, 8 times: about 0.2 s

#define DELAY(clocks) __builtin_avr_delay_cycles(clocks)

// Port B in the phases of a cycle. The bus is requested, BAO- is held.
#define B_COMMON (_BV(BAOHOLD) | _BV(RAMCE) | _BV(RAMWR))
#define B_OUT    (B_COMMON | _BV(ADDIR) | _BV(MAS) | _BV(MDS))             // address or data to the bus
#define B_FLOAT  (B_COMMON | _BV(AD_EN) | _BV(MAS) | _BV(MDS))             // AD0-15 released, direction still to be changed
#define B_IN     (B_COMMON | _BV(MAS) | _BV(MDS))                          // AD0-15 to the ATmega
#define B_OFF    (PORTB_IDLE | _BV(BAOHOLD))                               // all drivers off

static bool acquire(void) {
  for (uint8_t outer = 8; outer; --outer)
    for (uint16_t n = GRANT_LIMIT; n; --n)
      if ((PIND & (_BV(BAI_IN) | _BV(BREQ_IN))) == (_BV(BAI_IN) | _BV(BREQ_IN))) {   // nobody has or wants the bus
        HIGH(PORTB, BAOHOLD); HIGH(PORTD, BREQ);
        for (uint8_t o = 8; o; --o)
          for (uint16_t m = GRANT_LIMIT; m; --m) if (!(PIND & _BV(BAI_IN))) return true;
        LOW(PORTD, BREQ); LOW(PORTB, BAOHOLD);
        return false;
      }
  return false;
}

// BUSREQ- must stay low until BAO- is low, otherwise a controller behind us could miss its grant
static void release(void) {
  PORTB = B_OFF;
  HIGH(PORTD, MRW);
  LOW(PORTB, BAOHOLD); NOP(); NOP();
  LOW(PORTD, BREQ);
  mad_input();
}

// AD16-23 for the whole burst
static void set_high_address(uint8_t high) {
  LOW(PORTD, MRW); PORTA = high; DDRA = 0xFF; NOP(); NOP(); HIGH(PORTD, MRW); NOP();
}

// Memory may lengthen the cycle with WAIT-
static inline __attribute__((always_inline)) bool wait_ready(uint16_t ds) {
  DELAY(ds);
  uint8_t n = WAIT_LIMIT;
  while (!(PIND & _BV(WAIT_IN))) if (!--n) return false;
  NOP();
  return true;
}

// The two cycles. All times are constants of the caller, in clocks that are added to the instructions:
//   as      AS- low                       hold    address stays after AS-
//   setup   data before DS- (write)       ds      DS- low before WAIT- is looked at
//   after   data stays after DS- (write); with "drop" it is replaced by its complement then, to make the hold time visible
#define CYCLE static inline __attribute__((always_inline)) bool
CYCLE write_cycles(uint16_t address, uint8_t *data, uint8_t words, uint16_t as, uint16_t hold, uint16_t setup, uint16_t ds, uint16_t after, bool drop) {
  LOW(PORTD, MRW);
  do {
    uint8_t even = *data++, odd = *data++;
    PORTA = (uint8_t)address; PORTC = address >> 8; DDRA = 0xFF; DDRC = 0xFF;
    PORTB = B_OUT & ~_BV(MAS); DELAY(as);
    PORTB = B_OUT; DELAY(hold);
    PORTC = even; PORTA = odd; DELAY(setup);
    PORTB = B_OUT & ~_BV(MDS);
    bool ready = wait_ready(ds);
    if (drop) {
      even = ~even; odd = ~odd;
      PORTB = B_OUT; DELAY(after);
      PORTC = even; PORTA = odd;
    } else { PORTB = B_OUT; DELAY(after); }
    if (!ready) return false;
    address += 2;
  } while (--words);
  return true;
}
CYCLE read_cycles(uint16_t address, uint8_t *data, uint8_t words, uint16_t as, uint16_t hold, uint16_t ds) {
  do {
    PORTA = (uint8_t)address; PORTC = address >> 8; DDRA = 0xFF; DDRC = 0xFF;
    PORTB = B_OUT & ~_BV(MAS); DELAY(as);
    PORTB = B_OUT; DELAY(hold > 3 ? hold - 3 : 0);
    PORTB = B_FLOAT | _BV(ADDIR);
    DDRA = 0; DDRC = 0;
    PORTB = B_FLOAT;
    PORTB = B_IN;
    PORTB = B_IN & ~_BV(MDS);
    bool ready = wait_ready(ds);
    uint8_t even = PINC, odd = PINA;
    PORTB = B_IN; NOP();
    PORTB = B_FLOAT;
    PORTB = B_FLOAT | _BV(ADDIR);
    *data++ = even; *data++ = odd;
    if (!ready) return false;
    address += 2;
  } while (--words);
  return true;
}

// ---- timings --------------------------------------------------------------------------------------
// One value at a time differs from the normal timing in line 0. The nanoseconds are what "sim timing" measures at P1.
//    number, parameter, ns, normal ns, kind, words per grant, as, hold, setup, ds, after, drop
enum { P_AS, P_HOLD, P_SETUP, P_DS, P_AFTER };
enum { NORMAL, SHORTER, LONGER };
#define TIMINGS(X) \
  X( 0, P_AS,      200,  200, NORMAL,  BURST_WORDS, 3,   5, 1,   2, 2, false) \
  X( 1, P_AS,      150,  200, SHORTER, BURST_WORDS, 2,   5, 1,   2, 2, false) \
  X( 2, P_AS,      100,  200, SHORTER, BURST_WORDS, 1,   5, 1,   2, 2, false) \
  X( 3, P_AS,       50,  200, SHORTER, BURST_WORDS, 0,   5, 1,   2, 2, false) \
  X( 4, P_AS,     1000,  200, LONGER,  8,          19,   5, 1,   2, 2, false) \
  X( 5, P_HOLD,    200,  300, SHORTER, BURST_WORDS, 3,   3, 1,   2, 2, false) \
  X( 6, P_HOLD,    100,  300, SHORTER, BURST_WORDS, 3,   1, 1,   2, 2, false) \
  X( 7, P_HOLD,     50,  300, SHORTER, BURST_WORDS, 3,   0, 1,   2, 2, false) \
  X( 8, P_HOLD,   2000,  300, LONGER,  8,           3,  39, 1,   2, 2, false) \
  X( 9, P_HOLD,   5000,  300, LONGER,  4,           3,  99, 1,   2, 2, false) \
  X(10, P_HOLD,  10000,  300, LONGER,  4,           3, 199, 1,   2, 2, false) \
  X(11, P_SETUP,    50,  100, SHORTER, BURST_WORDS, 3,   5, 0,   2, 2, false) \
  X(12, P_DS,      400,  450, SHORTER, BURST_WORDS, 3,   5, 1,   1, 2, false) \
  X(13, P_DS,      350,  450, SHORTER, BURST_WORDS, 3,   5, 1,   0, 2, false) \
  X(14, P_DS,     2000,  450, LONGER,  8,           3,   5, 1,  33, 2, false) \
  X(15, P_DS,     5000,  450, LONGER,  4,           3,   5, 1,  93, 2, false) \
  X(16, P_DS,    10000,  450, LONGER,  4,           3,   5, 1, 193, 2, false) \
  X(17, P_AFTER,   150,  500, SHORTER, BURST_WORDS, 3,   5, 1,   2, 2, true) \
  X(18, P_AFTER,   100,  500, SHORTER, BURST_WORDS, 3,   5, 1,   2, 1, true) \
  X(19, P_AFTER,    50,  500, SHORTER, BURST_WORDS, 3,   5, 1,   2, 0, true)
typedef bool (*burst)(uint16_t address, uint8_t *data, uint8_t words);
typedef struct { uint8_t parameter, kind, words; uint16_t ns, normal; burst write, read; } timing;
#define FUNCTIONS(n, p, ns, normal, kind, words, as, hold, setup, ds, after, drop) \
  static bool write_##n(uint16_t a, uint8_t *d, uint8_t w) { return write_cycles(a, d, w, as, hold, setup, ds, after, drop); } \
  static bool read_##n(uint16_t a, uint8_t *d, uint8_t w) { return read_cycles(a, d, w, as, hold, ds); }
#define ENTRY(n, p, ns, normal, kind, words, as, hold, setup, ds, after, drop) {p, kind, words, ns, normal, write_##n, read_##n},
TIMINGS(FUNCTIONS)
static const timing timings[] = {TIMINGS(ENTRY)};
#define TIMING_COUNT (sizeof timings / sizeof *timings)
static const timing *current = timings;

bool host_timing_info(uint8_t number, uint8_t *info) {
  if (number >= TIMING_COUNT) return false;
  const timing *t = &timings[number];
  uint16_t words[BUS_TIMING_WORDS] = {t->parameter, t->ns, t->normal, t->kind, TIMING_COUNT};
  for (uint8_t i = 0; i < BUS_TIMING_WORDS; ++i) { *info++ = words[i] >> 8; *info++ = (uint8_t)words[i]; }
  return true;
}
void host_select_timing(uint8_t number) { current = &timings[number]; }

// Splits a transfer into bursts that stay within 64 KB, because AD16-23 are set once per burst
static bool move(uint32_t address, uint8_t *data, uint16_t words, bool write) {
  while (words) {
    uint8_t n = words < current->words ? words : current->words;
    uint16_t low = (uint16_t)address, to_boundary = (uint16_t)(0 - low) / 2;   // 0: a full 64 KB
    if (to_boundary && to_boundary < n) n = to_boundary;
    mad_input();
    set_high_address(address >> 16);
    if (!acquire()) { mad_input(); return false; }
    // The address goes to the ports before the drivers open
    PORTA = (uint8_t)low; PORTC = low >> 8; DDRA = 0xFF; DDRC = 0xFF;
    if (write) LOW(PORTD, MRW);
    PORTB = B_OUT; NOP();
    bool ok = (write ? current->write : current->read)(low, data, n);
    release();
    if (!ok) return false;
    address = (address + 2 * (uint16_t)n) & 0xFFFFFF;
    data += 2 * (uint16_t)n;
    words -= n;
  }
  return true;
}

bool host_write_memory(uint32_t address, const uint8_t *data, uint16_t words) { return move(address, (uint8_t *)data, words, true); }
bool host_read_memory(uint32_t address, uint8_t *data, uint16_t words) { return move(address, data, words, false); }
