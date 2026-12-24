// What the hardware has to provide for the portable controller. Every board implements these functions:
// stage 1 in ../emulator (ATmega1284P), stage 2 later for the STM32 with the SD card.
#pragma once
#include "wdc.h"

// ---- registers ------------------------------------------------------------------------------------
// True once for every write to the command register. Must clear bit 7 of the C/S register at once: the host
// reads it again after 2 us.
bool host_command_waiting(void);
// Copies registers 0 to 15.
void host_get_registers(uint8_t *registers);
// Writes the C/S register while a command is running.
void host_set_status(uint8_t status);
// Writes the final status; from now on a new command is accepted. One that arrived earlier is lost, as on the original.
void host_end_command(uint8_t status);
// Interrupt with the 16-bit identifier; a board without interrupts does nothing.
void host_interrupt(uint16_t identifier);

// ---- memory of the host ---------------------------------------------------------------------------
// address: byte address, 24 bits, even. The first byte goes to the even address (bits 15 to 8 of the bus).
// The functions release the bus regularly and return false if the host does not grant it.
bool host_write_memory(uint32_t address, const uint8_t *data, uint16_t words);
bool host_read_memory(uint32_t address, uint8_t *data, uint16_t words);

// Timings of the bus master for the test of its margins. Info fills BUS_TIMING_WORDS words, high byte first, and returns
// false if there is no timing with this number; a board without this test always returns false.
bool host_timing_info(uint8_t number, uint8_t *info);
void host_select_timing(uint8_t number);           // 0: normal

// ---- drives ---------------------------------------------------------------------------------------
typedef struct {
  uint16_t logical_cylinders, physical_cylinders;
  uint8_t heads, sectors;                          // heads = 0: no drive
} drive_geometry;
void disk_geometry(uint8_t unit, drive_geometry *geometry);
// block: physical block, cylinder 0 included. The result is an ERR_* value.
uint8_t disk_read(uint8_t unit, uint32_t block, uint8_t *data);
uint8_t disk_write(uint8_t unit, uint32_t block, const uint8_t *data);
uint8_t disk_format(uint8_t unit);

// ---- report ---------------------------------------------------------------------------------------
// Called at the end of every command, just before the host sees the final status. Must not wait for a slow device.
void trace_command(const uint8_t *registers, uint8_t status, uint8_t error);
