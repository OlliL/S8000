// Registers and C/S register in the dual-port RAM. The CPU uses the other side of it at any time.
#include <avr/interrupt.h>
#include "../common/board.h"
#include "../core/platform.h"
#include "host_registers.h"

static uint8_t current;                            // C/S register as last written
static uint16_t dropped;

// The CPU reads the status again about 1.6 us after it has written a command, and must not see the old "done". So bit 7 is
// cleared by an interrupt, the only one of the program. It is enabled only while the controller is idle, because a running
// command uses the same ports. Ports A and C then
// already hold the address and the new value, and the interrupt only makes the write pulse. It changes no register and no flag.
static void wait_for_command(void) {
  PORTA = REG(REG_STATUS); PORTC = current & (uint8_t)~CS_READY; DDRA = 0xFF; DDRC = 0xFF;
  HIGH(EIMSK, INT0);
}
ISR(INT0_vect, ISR_NAKED) {
  __asm__ __volatile__(
    "cbi %[port], %[wr]\n\t" "cbi %[port], %[ce]\n\t" "nop\n\t"
    "sbi %[port], %[ce]\n\t" "sbi %[port], %[wr]\n\t"
    "cbi %[mask], %[int0]\n\t" "reti"                 // RAMINT- stays low until register 0 is read
    :: [port] "I"(_SFR_IO_ADDR(PORTB)), [wr] "I"(RAMWR), [ce] "I"(RAMCE), [mask] "I"(_SFR_IO_ADDR(EIMSK)), [int0] "I"(INT0));
}
// If the CPU is reading the register at this moment, the RAM ignores our write. So read back and repeat.
static void write_status(void) { do ram_write(REG_STATUS, current); while (ram_read(REG_STATUS) != current); }

void host_registers_init(void) {
  for (uint8_t n = 0; n <= REG_STATUS; ++n) ram_write(n, 0);
  ram_read(REG_COMMAND);                           // clears RAMINT-
  EICRA = _BV(ISC01);                              // INT0 reacts to the falling edge of RAMINT-
  sei();
}

bool host_command_waiting(void) {
  if (EIMSK & _BV(INT0)) return false;             // the interrupt has not come yet
  current &= ~CS_READY;
  write_status();
  return true;
}

void host_get_registers(uint8_t *registers) {
  for (uint8_t n = 0; n < WDC_REGISTERS; ++n) registers[n] = ram_read(n);   // reading register 0 clears RAMINT-
}

void host_set_status(uint8_t status) { current = status; write_status(); }

void host_end_command(uint8_t status) {
  if (!(PIND & _BV(RAMINT))) { ram_read(REG_COMMAND); ++dropped; }
  EIFR = _BV(INTF0);                               // forget its edge as well
  host_set_status(status);
  wait_for_command();
}

uint16_t host_dropped_commands(void) { return dropped; }

void host_interrupt(uint16_t identifier) { (void)identifier; }   // no interrupt logic on this board
