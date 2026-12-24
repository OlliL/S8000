/*-
 * Copyright (c) 2013, 2016 Oliver Lehmann
 * All rights reserved.
 *
 * Redistribution and use in source and binary forms, with or without
 * modification, are permitted provided that the following conditions
 * are met:
 * 1. Redistributions of source code must retain the above copyright
 *    notice, this list of conditions and the following disclaimer
 *    in this position and unchanged.
 * 2. Redistributions in binary form must reproduce the above copyright
 *    notice, this list of conditions and the following disclaimer in the
 *    documentation and/or other materials provided with the distribution.
 *
 * THIS SOFTWARE IS PROVIDED BY THE AUTHORS ``AS IS'' AND ANY EXPRESS OR
 * IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES
 * OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED.
 * IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR ANY DIRECT, INDIRECT,
 * INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT
 * NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE,
 * DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY
 * THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT
 * (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF
 * THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
 *
 */

// Derived from uart.c of the P8000 WDC Emulator, https://github.com/OlliL/P8000_WDC_Emulator
// Changes: 38400 baud with double speed (error 0.2 %), reception, no interrupt.
#include "board.h"
#include "uart.h"

#define UBRR_VALUE ((F_CPU + BAUD * 4) / (BAUD * 8) - 1)

void uart_init(void) {
  UBRR0 = UBRR_VALUE;
  UCSR0A = _BV(U2X0);
  UCSR0C = _BV(UCSZ01) | _BV(UCSZ00);              // 8 data bits, no parity, 1 stop bit
  UCSR0B = _BV(RXEN0) | _BV(TXEN0);
}
bool uart_ready(void) { return UCSR0A & _BV(UDRE0); }
void uart_putc(uint8_t c) { while (!uart_ready()); UDR0 = c; }

static void put_nibble(uint8_t n) { uart_putc(n < 10 ? '0' + n : 'A' - 10 + n); }
void uart_putc_hex(uint8_t b) { put_nibble(b >> 4); put_nibble(b & 15); }

void uart_putdw_dec(uint32_t dw) {
  char digits[10]; uint8_t n = 0;
  do digits[n++] = '0' + dw % 10; while (dw /= 10);
  while (n) uart_putc(digits[--n]);
}
void uart_put_nl(void) { uart_putc('\r'); uart_putc('\n'); }
void uart_putstring(PGM_P str) {
  char c;
  while ((c = pgm_read_byte(str++))) { if (c == '\n') uart_put_nl(); else uart_putc(c); }
}
bool uart_received(void) { return UCSR0A & _BV(RXC0); }
uint8_t uart_getc(void) { while (!uart_received()); return UDR0; }
