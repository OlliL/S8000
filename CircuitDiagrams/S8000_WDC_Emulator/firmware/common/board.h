// Pins and basic bus access of the emulator board, stage 1 (schematic 0.3)
#pragma once
#ifndef F_CPU
#define F_CPU 20000000UL
#endif
#include <avr/io.h>
#include <avr/pgmspace.h>
#include <util/delay.h>
#include <stdint.h>

// Port A: MAD0-7, port C: MAD8-15 (also the data side of the RAM)
// Port B
#define MEN     0   // low: drive AS-, DS-, R/W-, status and AD16-23 on the bus
#define AD_EN    1   // low: connect MAD0-15 with AD0-15
#define ADDIR   2   // 1: ATmega to bus, 0: bus to ATmega
#define BAOHOLD 3   // 1: keep the bus grant, 0: pass BAI- on to BAO-
#define RAMCE   4   // low: select the right side of the dual-port RAM
#define MAS     5   // AS- as bus master
#define MDS     6   // DS- as bus master
#define RAMWR   7   // low: write to the RAM
// Port D
#define RXD     0
#define TXD     1
#define RAMINT  2   // low: the CPU has written the command register
#define BREQ_IN 3
#define BAI_IN  4
#define WAIT_IN 5
#define BREQ    6   // 1: pull BUSREQ- low
#define MRW     7   // R/W- as bus master; its rising edge stores AD16-23 from port A

#define HIGH(port, bit) ((port) |= _BV(bit))
#define LOW(port, bit)  ((port) &= ~_BV(bit))
#define NOP() __asm__ __volatile__("nop")

#define PORTB_IDLE (_BV(MEN) | _BV(AD_EN) | _BV(ADDIR) | _BV(RAMCE) | _BV(MAS) | _BV(MDS) | _BV(RAMWR))

// Host register n (0-16) lies at the inverted address in the RAM. Register 0 is at 3FFh, the interrupt address.
#define REG(n) ((uint8_t)~(n) & 0x1F)

static inline void mad_input(void)  { DDRA = 0; DDRC = 0; PORTA = 0; PORTC = 0; }

static inline void board_init(void) {
  MCUCR = _BV(JTD); MCUCR = _BV(JTD);   // JTAG off, its pins are data lines (two writes within four clocks)
  PORTB = PORTB_IDLE; DDRB = 0xFF;
  PORTD = _BV(TXD) | _BV(MRW);
  DDRD = _BV(TXD) | _BV(BREQ) | _BV(MRW);
  mad_input();
}

static inline void ram_write(uint8_t reg, uint8_t value) {
  PORTA = REG(reg); PORTC = value; DDRA = 0xFF; DDRC = 0xFF;
  LOW(PORTB, RAMWR); LOW(PORTB, RAMCE); NOP(); NOP();
  HIGH(PORTB, RAMCE); HIGH(PORTB, RAMWR);
}
static inline uint8_t ram_read(uint8_t reg) {
  DDRC = 0; PORTC = 0; PORTA = REG(reg); DDRA = 0xFF;
  LOW(PORTB, RAMCE); NOP(); NOP(); NOP(); NOP(); NOP();
  uint8_t v = PINC;
  HIGH(PORTB, RAMCE);
  return v;
}

// 38400 baud, 8N1
static inline void serial_init(void) { UBRR0 = 64; UCSR0A = _BV(U2X0); UCSR0C = _BV(UCSZ01) | _BV(UCSZ00); UCSR0B = _BV(RXEN0) | _BV(TXEN0); }
static __attribute__((noinline,unused)) void serial_char(char c) { if (c == '\n') serial_char('\r'); while (!(UCSR0A & _BV(UDRE0))); UDR0 = c; }
static __attribute__((noinline,unused)) void serial_text(const char *p) { char c; while ((c = pgm_read_byte(p++))) serial_char(c); }
#define TEXT(s) serial_text(PSTR(s))
static __attribute__((noinline,unused)) void serial_hex(uint8_t v) { for (int8_t s = 4; s >= 0; s -= 4) { uint8_t d = (v >> s) & 15; serial_char(d < 10 ? '0' + d : 'A' - 10 + d); } }
static __attribute__((noinline,unused)) void serial_dec(uint32_t v) { char b[11]; uint8_t i = 0; do b[i++] = '0' + v % 10; while (v /= 10); while (i) serial_char(b[--i]); }
