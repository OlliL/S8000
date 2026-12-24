#pragma once
#include <stdint.h>
void host_registers_init(void);
uint16_t host_dropped_commands(void);              // commands written while another one was running
