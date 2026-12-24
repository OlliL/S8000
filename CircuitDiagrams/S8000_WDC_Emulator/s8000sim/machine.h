// CPU board of the S8000 as far as a boot from the WDC needs it: Z8001 (MAME), PROM and RAM of the monitor, console, timers.
// Main memory and everything at P1 are in ../simulation.
#pragma once
#include "../simulation/host.h"
#include <deque>

struct Options { bool trace = false, io = false; };
extern Options options;

struct Console {                                           // SIO 0 channel B, the console; transmits without delay
  std::string output;                                      // everything the S8000 has printed
  std::deque<char> input;                                  // characters still to be typed
  bool show = true;
};
extern Console console;

void machine_start(const std::string &rom);                // power on
void machine_step();                                       // one instruction, with everything that happens on the bus meanwhile
bool machine_stopped();                                    // HALT or a jump to itself
std::string machine_state();                               // registers, for messages
extern uint64_t instructions; extern unsigned long wdc_accesses;
