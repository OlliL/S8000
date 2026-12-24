// Host interface of the S8000 Winchester Disk Controller. Portable: no hardware access in this directory.
// Reference: ../../../../firmware/WDC/FIRMWARE_MANUAL.md
#pragma once
#include <stdbool.h>
#include <stdint.h>

#define WDC_SECTOR_SIZE   512
#define WDC_UNITS         4
#define WDC_REGISTERS     16

// Host registers 8000h-800Fh
enum {
  REG_COMMAND = 0, REG_UNIT, REG_HEAD, REG_CYL_LO, REG_CYL_HI, REG_SECTOR,
  REG_COUNT_LO = 8, REG_COUNT_HI, REG_ADDR_LO, REG_ADDR_MID, REG_ADDR_HI,
  REG_STATUS = 16
};

// C/S register as the host reads it: bits 6 to 4 are always 1
#define CS_READY          0x80   // cleared when the host writes a command
#define CS_FIXED          0x70
#define CS_DONE           0x08
#define CS_ERROR          0x04
#define CS_REJECTED       0x02
#define CS_ACCEPTED       0x01
#define CS_IDLE           (CS_READY | CS_FIXED | CS_ACCEPTED)   // also: command accepted and running

// Command byte
#define CMD_CODE_MASK     0x1F
#define CMD_INTERRUPT     0x20
#define CMD_NO_RETRY      0x40
#define CMD_NO_SEEK       0x80
enum {
  CMD_NULL = 0x00, CMD_READ, CMD_WRITE, CMD_READ_STATUS, CMD_RESTORE, CMD_FORMAT, CMD_SEEK, CMD_SET_STROBE,
  CMD_BUS_TIMING = 0x0A,                           // ours, unused on the original
  CMD_FORMAT_READ = 0x0B, CMD_SET_INT_ADDRESS, CMD_SELF_TEST = 0x0E, CMD_ENTER_CE,
  CMD_READ_DEFECT_TABLE = 0x12, CMD_REBUILD_DEFECT_TABLE, CMD_EXIT_CE, CMD_FIRMWARE_ID, CMD_EXTENDED_ID, CMD_FORMAT_WRITE
};

// Bus Timing is rejected like on the original unless the word count is this key. Head: number of the timing, 0 is the normal
// one. Sends 5 words: parameter, its value in ns, its normal value in ns, 0 normal 1 shorter 2 longer, number of timings.
// The new timing is used after that, until the next Bus Timing or a restart.
#define BUS_TIMING_KEY    0xA55A
#define BUS_TIMING_WORDS  5

// Ending status, high byte of the interrupt identifier
#define END_OK            0
#define END_ERROR         1
#define END_RECOVERED     4
#define END_REJECTED      8

// Operation error, byte 4 of the detailed status
#define ERR_NONE          0x00
#define ERR_DRIVE_FAULT   0x80
#define ERR_DATA          0x20
#define ERR_TIMEOUT       0x10
#define ERR_POSITION      0x08
#define ERR_WRITE_PROTECT 0x04
#define ERR_VERIFY        0x02
