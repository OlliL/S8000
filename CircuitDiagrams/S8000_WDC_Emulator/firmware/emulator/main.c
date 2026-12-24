// S8000 WDC Emulator, stage 1: ATmega1284P. Everything the host can see is in ../core, this directory is the hardware.
#include "../common/board.h"
#include "../common/uart.h"
#include "../core/controller.h"
#include "host_registers.h"
#include "trace.h"

int main(void) {
  board_init();
  host_registers_init();
  controller_init();                               // first: the CPU may look for the controller at any time
  uart_init();
  uart_text("\nS8000 WDC Emulator 1.0\n");
  for (;;) { controller_poll(); trace_poll(); }
}
