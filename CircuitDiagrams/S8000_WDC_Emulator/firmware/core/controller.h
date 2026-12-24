// The controller as the host sees it: commands, status, errors
#pragma once
#include "wdc.h"

void controller_init(void);
// Runs a command if there is one. Call it as often as possible.
void controller_poll(void);
