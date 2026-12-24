// Self test of the emulator board without the S8000. Output: 38400 baud, 8N1 on J2.
//
// Part 1 needs only the board and 5 V. Part 2 needs the test plug (see README.md): with it the ATmega
// makes the bus cycles of the CPU itself, over U9/U10 and three wires from J3 to P1.
#include "../common/board.h"
#include "../common/uart.h"

static uint16_t errors, step_errors;

static void step(const char *name) { step_errors = 0; uart_putstring(name); }
static void step_end(void) {
  if (step_errors) { uart_text("  -> "); uart_putdw_dec(step_errors); uart_text(" errors\n"); } else uart_text(" ok\n");
}
// prints the first errors of a step only
static uint8_t fail(void) { ++errors; if (++step_errors > 4) return 0; uart_text("\n  ERROR "); return 1; }
static void compare(const char *what, uint8_t where, uint8_t want, uint8_t got) {
  if (want == got) return;
  if (fail()) { uart_putstring(what); uart_putc(' '); uart_putc_hex(where); uart_text(": expected "); uart_putc_hex(want); uart_text(" got "); uart_putc_hex(got); uart_text(" bits "); uart_putc_hex(want ^ got); }
}
static void line(const char *name, uint8_t bit, uint8_t want) {
  _delay_us(3);
  uint8_t got = !!(PIND & _BV(bit));
  if (got != want && fail()) { uart_putstring(name); uart_putstring(want ? PSTR(" expected 1") : PSTR(" expected 0")); }
}

// ---- bus cycles over the test plug ----------------------------------------------------------------
static void bus_address(uint16_t a) {
  PORTA = a; PORTC = a >> 8; DDRA = 0xFF; DDRC = 0xFF;
  HIGH(PORTB, ADDIR); LOW(PORTB, AD_EN);
  LOW(PORTB, MAS); NOP(); NOP(); HIGH(PORTB, MAS); NOP();
}
static void bus_write(uint16_t a, uint8_t v) {
  bus_address(a);
  PORTA = v; LOW(PORTB, RAMWR); NOP(); NOP(); NOP(); NOP();
  LOW(PORTB, MDS); NOP(); HIGH(PORTB, MDS); NOP();
  HIGH(PORTB, RAMWR); HIGH(PORTB, AD_EN);
}
// DS- low for exactly one clock (50 ns), shorter than the CPU of the S8000 (56 to 64 ns)
static void bus_write_short(uint16_t a, uint8_t v) {
  bus_address(a);
  PORTA = v; LOW(PORTB, RAMWR); NOP(); NOP(); NOP(); NOP();
  uint8_t low = PORTB & ~_BV(MDS), high = low | _BV(MDS);
  __asm__ __volatile__("out %0,%1\n\tout %0,%2\n\tnop" :: "I"(_SFR_IO_ADDR(PORTB)), "r"(low), "r"(high));
  HIGH(PORTB, RAMWR); HIGH(PORTB, AD_EN);
}
static uint8_t bus_read(uint16_t a) {
  bus_address(a);
  HIGH(PORTB, AD_EN); mad_input(); LOW(PORTB, ADDIR); LOW(PORTB, AD_EN);
  LOW(PORTB, MDS); NOP(); NOP(); NOP(); NOP();
  uint8_t v = PINA;
  HIGH(PORTB, MDS); HIGH(PORTB, AD_EN); HIGH(PORTB, ADDIR);
  return v;
}
// The status lines of the plug stay on "I/O". Another address releases the left side of the RAM, or
// its arbitration would block accesses of the ATmega to the same register.
static void bus_release(void) { bus_address(0); HIGH(PORTB, AD_EN); }

// ---- part 1 ---------------------------------------------------------------------------------------
static void test_data_lines(void) {
  step(PSTR("1 Data lines MAD0-15"));
  mad_input(); _delay_us(5);
  compare(PSTR("pull-ups PA"), 0, 0xFF, PINA); compare(PSTR("pull-ups PC"), 0, 0xFF, PINC);
  for (uint8_t i = 0; i < 16; ++i) {
    uint16_t m = 1U << i;
    DDRA = m; DDRC = m >> 8; _delay_us(3);              // one line low, the others only have their pull-ups
    compare(PSTR("PA with this line low:"), i, ~m, PINA); compare(PSTR("PC with this line low:"), i, ~(m >> 8), PINC);
    mad_input(); _delay_us(3);
  }
  compare(PSTR("pull-ups PC"), 1, 0xFF, PINC);           // the last line must have come back as well
  step_end();
}
static void test_ram_right(void) {
  static const uint8_t pattern[] PROGMEM = {0x00, 0xFF, 0x55, 0xAA, 0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80};
  step(PSTR("2 RAM from the ATmega side"));
  for (uint8_t p = 0; p < sizeof pattern; ++p) {
    uint8_t v = pgm_read_byte(&pattern[p]);
    for (uint8_t a = 0; a < 32; ++a) { ram_write(a, v); compare(PSTR("register"), a, v, ram_read(a)); }
  }
  for (uint8_t a = 0; a < 32; ++a) ram_write(a, a * 7 + 3);
  for (uint8_t a = 0; a < 32; ++a) compare(PSTR("address"), a, a * 7 + 3, ram_read(a));
  mad_input(); step_end();
}
static void test_bus_request(void) {
  step(PSTR("3 Bus request"));
  LOW(PORTD, BREQ); line(PSTR("BUSREQ- idle"), BREQ_IN, 1);
  HIGH(PORTD, BREQ); line(PSTR("BUSREQ- requested"), BREQ_IN, 0);
  LOW(PORTD, BREQ); line(PSTR("BUSREQ- released"), BREQ_IN, 1);
  step_end();
}
// The plug connects BUSREQ- with BAI-
static uint8_t plug_present(void) {
  HIGH(PORTD, BREQ); _delay_us(3); uint8_t a = PIND & _BV(BAI_IN);
  LOW(PORTD, BREQ); _delay_us(3); return !a && (PIND & _BV(BAI_IN));
}

// ---- part 2 ---------------------------------------------------------------------------------------
static void test_grant(void) {
  step(PSTR("4 Bus grant BAI-, BAO-, WAIT-"));          // plug: BUSREQ- to BAI-, BAO- to WAIT-
  HIGH(PORTD, BREQ);
  LOW(PORTB, BAOHOLD); line(PSTR("BAO- passed on"), WAIT_IN, 0);
  HIGH(PORTB, BAOHOLD); line(PSTR("BAO- held"), WAIT_IN, 1); line(PSTR("BAI- while BAO- is held"), BAI_IN, 0);
  LOW(PORTB, BAOHOLD); LOW(PORTD, BREQ); line(PSTR("BAO- idle"), WAIT_IN, 1);
  LOW(PORTB, RAMWR); line(PSTR("BUSREQ- while R/W- is low"), BREQ_IN, 1); HIGH(PORTB, RAMWR);
  step_end();
}
static void test_registers(void) {
  static const uint8_t pattern[] PROGMEM = {0x00, 0xFF, 0x55, 0xAA, 0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0xFE, 0xFD, 0xFB, 0xF7, 0xEF, 0xDF, 0xBF, 0x7F};
  step(PSTR("5 Registers from the bus side"));
  for (uint8_t p = 0; p < sizeof pattern; ++p) {
    uint8_t v = pgm_read_byte(&pattern[p]);
    for (uint8_t a = 0; a < 32; ++a) {
      bus_write(0x8000 | a, v); compare(PSTR("read from the bus"), a, v, bus_read(0x8000 | a));
      bus_release(); compare(PSTR("read from the ATmega"), a, v, ram_read(a));
    }
  }
  for (uint8_t a = 0; a < 32; ++a) bus_write(0x8000 | a, a * 5 + 1);
  for (uint8_t a = 0; a < 32; ++a) compare(PSTR("address"), a, a * 5 + 1, bus_read(0x8000 | a));
  bus_release();
  step_end();
}
static void test_interrupt(void) {
  step(PSTR("6 Command notification (RAMINT-)"));
  ram_read(0); line(PSTR("RAMINT- idle"), RAMINT, 1);
  for (uint8_t a = 1; a < 32; ++a) bus_write(0x8000 | a, a);
  bus_release(); line(PSTR("RAMINT- after registers 1-31"), RAMINT, 1);
  bus_write(0x8000, 0x04); bus_release(); line(PSTR("RAMINT- after register 0"), RAMINT, 0);
  compare(PSTR("command"), 0, 0x04, ram_read(0)); line(PSTR("RAMINT- after the read"), RAMINT, 1);
  step_end();
}
static void decode(uint16_t a) {
  uint8_t r = a & 31, want = (a & 0xFFE0) == 0x8000, token = (uint8_t)(a ^ (a >> 8)) | 1;
  ram_write(r, 0);
  bus_write(a, token); bus_release();
  uint8_t got = ram_read(r);
  if (got != (want ? token : 0) && fail()) { uart_text("address "); uart_putc_hex(a >> 8); uart_putc_hex(a); uart_putstring(want ? PSTR(" not decoded") : PSTR(" decoded by mistake")); }
}
static void test_decoder(void) {
#ifdef QUICK                                                // only the neighbours of the right addresses
  step(PSTR("7 Address decoder, short version"));
  for (uint8_t r = 0; r < 32; r += 31) { decode(0x8000 | r); for (uint8_t b = 5; b < 16; ++b) decode((0x8000 | r) ^ (1U << b)); }
#else
  step(PSTR("7 Address decoder, all 65536 addresses"));
  uint16_t a = 0; do decode(a); while (++a);
#endif
  step_end();
}
static void test_pulse(void) {
  uint16_t bad = 0, n = 0;
  uart_text("8 Short write pulse, 50 ns");
#ifdef QUICK
  for (uint8_t round = 0; round < 1; ++round)
#else
  for (uint8_t round = 0; round < 250; ++round)
#endif
    for (uint8_t a = 1; a < 32; ++a) {
      uint8_t v = round * 37 + a * 11;
      ram_write(a, ~v); bus_write_short(0x8000 | a, v); bus_release(); ++n;
      if (ram_read(a) != v) ++bad;
    }
  if (bad) { uart_text(": "); uart_putdw_dec(bad); uart_text(" of "); uart_putdw_dec(n); uart_text(" wrong. Note, not an error: the CPU delivers 56 to 64 ns\n"); }
  else uart_text(" ok\n");
}
static void test_master(void) {
  step(PSTR("9 Bus master drivers, AD16-23, R/W-"));         // plug: AD16-23 to AD8-15
  bus_release(); mad_input();
  LOW(DDRB, RAMWR); LOW(PORTB, RAMWR);                      // now U12 drives R/W-, the wire of the plug brings it back to PB7
  for (uint8_t i = 0; i < 18; ++i) {
    uint8_t v = i < 8 ? 1 << i : i < 16 ? ~(1 << (i - 8)) : i == 16 ? 0x00 : 0xFF;
    LOW(PORTD, MRW); PORTA = v; DDRA = 0xFF; NOP(); HIGH(PORTD, MRW); NOP();
    mad_input(); LOW(PORTB, ADDIR); LOW(PORTB, AD_EN); LOW(PORTB, MEN); _delay_us(1);
    compare(PSTR("AD16-23"), i, v, PINC);
    if (!(PINB & _BV(RAMWR)) && fail()) uart_text("R/W- expected 1");
    LOW(PORTD, MRW); NOP(); NOP(); NOP(); NOP();
    if ((PINB & _BV(RAMWR)) && fail()) uart_text("R/W- expected 0");
    HIGH(PORTD, MRW); HIGH(PORTB, MEN); HIGH(PORTB, AD_EN); HIGH(PORTB, ADDIR);
  }
  HIGH(PORTB, RAMWR); HIGH(DDRB, RAMWR);
  // As master the board puts status 8 on the bus: the decoder must not react to its own cycles.
  // U11 and U10 both reach AD8-15 through the plug, so U11 gets the same 80h.
  ram_write(5, 0x5A); mad_input();
  LOW(PORTD, MRW); PORTA = 0x80; DDRA = 0xFF; NOP(); HIGH(PORTD, MRW); NOP();
  LOW(PORTB, RAMWR); LOW(DDRB, RAMWR);
  PORTA = 0x05; PORTC = 0x80; DDRC = 0xFF; LOW(PORTB, AD_EN); LOW(PORTB, MEN);
  LOW(PORTB, MAS); NOP(); NOP(); HIGH(PORTB, MAS); NOP();
  PORTA = 0xA5; LOW(PORTD, MRW); NOP(); NOP(); NOP(); NOP();
  LOW(PORTB, MDS); NOP(); NOP(); HIGH(PORTB, MDS); NOP();
  HIGH(PORTB, MEN); HIGH(PORTB, AD_EN); HIGH(PORTD, MRW); HIGH(PORTB, RAMWR); HIGH(DDRB, RAMWR);
  bus_release(); compare(PSTR("register written despite status 8:"), 5, 0x5A, ram_read(5));
  step_end();
}

int main(void) {
  uint8_t reset = MCUSR; MCUSR = 0;
  board_init(); uart_init();
#ifndef QUICK
  _delay_ms(20);
#endif
  for (;;) {
    errors = 0;
    uart_text("\n\nS8000 WDC Emulator, self test 1.0, reset "); uart_putc_hex(reset); uart_text("\n");
    test_data_lines(); test_ram_right(); test_bus_request();
    if (plug_present()) {
      test_grant(); test_registers(); test_interrupt(); test_decoder(); test_pulse(); test_master();
      uart_text("Part 1 and 2");
    } else uart_text("No test plug found, part 1 only");
    uart_text(" done: "); uart_putdw_dec(errors); uart_text(" errors\nPress any key to repeat\n");
    uart_getc();
  }
}
