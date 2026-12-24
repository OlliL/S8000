// Memory cycles on the ZBI bus, made by program. Interrupts are not active here, see host_registers.c. One clock is 50 ns.
#include "../common/board.h"
#include "../core/platform.h"

#define BURST_WORDS   32                           // per bus grant; holds the bus no longer than the 64 faster words of the original (92 us)
#define AS_LOW        3                            // clocks; original 114 ns
#define DS_LOW        2                            // clocks before WAIT- is looked at; original 212 ns in total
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
static inline __attribute__((always_inline)) bool wait_ready(void) {
  DELAY(DS_LOW);
  uint8_t n = WAIT_LIMIT;
  while (!(PIND & _BV(WAIT_IN))) if (!--n) return false;
  NOP();
  return true;
}

static bool write_burst(uint16_t address, const uint8_t *data, uint8_t words) {
  LOW(PORTD, MRW);
  do {
    PORTA = (uint8_t)address; PORTC = address >> 8; DDRA = 0xFF; DDRC = 0xFF;
    PORTB = B_OUT & ~_BV(MAS); DELAY(AS_LOW);
    PORTB = B_OUT; NOP();
    uint8_t even = *data++, odd = *data++;
    PORTC = even; PORTA = odd; NOP();
    PORTB = B_OUT & ~_BV(MDS);
    bool ready = wait_ready();
    PORTB = B_OUT; NOP(); NOP();
    if (!ready) return false;
    address += 2;
  } while (--words);
  return true;
}

static bool read_burst(uint16_t address, uint8_t *data, uint8_t words) {
  do {
    PORTA = (uint8_t)address; PORTC = address >> 8; DDRA = 0xFF; DDRC = 0xFF;
    PORTB = B_OUT & ~_BV(MAS); DELAY(AS_LOW);
    PORTB = B_OUT; NOP(); NOP();
    PORTB = B_FLOAT | _BV(ADDIR);
    DDRA = 0; DDRC = 0;
    PORTB = B_FLOAT;
    PORTB = B_IN;
    PORTB = B_IN & ~_BV(MDS);
    bool ready = wait_ready();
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

// Splits a transfer into bursts that stay within 64 KB, because AD16-23 are set once per burst
static bool move(uint32_t address, uint8_t *data, uint16_t words, bool write) {
  while (words) {
    uint8_t n = words < BURST_WORDS ? words : BURST_WORDS;
    uint16_t low = (uint16_t)address, to_boundary = (uint16_t)(0 - low) / 2;   // 0: a full 64 KB
    if (to_boundary && to_boundary < n) n = to_boundary;
    mad_input();
    set_high_address(address >> 16);
    if (!acquire()) { mad_input(); return false; }
    // The address goes to the ports before the drivers open
    PORTA = (uint8_t)low; PORTC = low >> 8; DDRA = 0xFF; DDRC = 0xFF;
    if (write) LOW(PORTD, MRW);
    PORTB = B_OUT; NOP();
    bool ok = write ? write_burst(low, data, n) : read_burst(low, data, n);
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
