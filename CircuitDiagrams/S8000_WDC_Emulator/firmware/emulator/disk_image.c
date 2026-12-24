// The drive of stage 1: no storage, but it looks like a 24 MB Finch (600 x 3 x 24 blocks).
//   blocks 0 ..                  file system with the test program, in flash, write protected
//   WINDOW_START, 16 blocks      RAM, can be written; half of it on each side of a cylinder boundary
//   all others                   calculated from the block number; a write is only compared
#include <avr/pgmspace.h>
#include <string.h>
#include "../core/address.h"

#define HEADS          3
#define SECTORS        24
#define CYLINDER       (HEADS * SECTORS)
#define WINDOW_START   (60UL * CYLINDER - 8)       // blocks 4312 to 4327
#define WINDOW_BLOCKS  16

extern const uint8_t image_start[], image_end[];   // image.S
static uint8_t window[WINDOW_BLOCKS][WDC_SECTOR_SIZE];
static const drive_geometry finch = {600, 605, HEADS, SECTORS};

// Word 0 and 1: block number. Then each word is the one before plus 9E37h, starting with the sum of the first two.
// The Z8000 test program calculates the same.
static void pattern(uint32_t block, uint8_t *data) {
  uint16_t high = block >> 16, low = (uint16_t)block, w = high + low;
  *data++ = high >> 8; *data++ = (uint8_t)high; *data++ = low >> 8; *data++ = (uint8_t)low;
  for (uint8_t i = WDC_SECTOR_SIZE / 2 - 2; i; --i) { w += 0x9E37; *data++ = w >> 8; *data++ = (uint8_t)w; }
}

void disk_geometry(uint8_t unit, drive_geometry *g) { if (unit == 0) *g = finch; else memset(g, 0, sizeof *g); }

// Cylinder 0 holds the defect tables, the logical blocks follow
uint8_t disk_read(uint8_t unit, uint32_t block, uint8_t *data) {
  if (unit) return ERR_TIMEOUT;
  if (block < CYLINDER) {
    if (block % SECTORS == 0) defect_table_empty(data, &finch); else memset(data, 0, WDC_SECTOR_SIZE);
    return ERR_NONE;
  }
  block -= CYLINDER;
  if (block < (uint16_t)(image_end - image_start) / WDC_SECTOR_SIZE) memcpy_P(data, image_start + (uint16_t)block * WDC_SECTOR_SIZE, WDC_SECTOR_SIZE);
  else if (block - WINDOW_START < WINDOW_BLOCKS) memcpy(data, window[block - WINDOW_START], WDC_SECTOR_SIZE);
  else pattern(block, data);
  return ERR_NONE;
}

uint8_t disk_write(uint8_t unit, uint32_t block, const uint8_t *data) {
  static uint8_t expected[WDC_SECTOR_SIZE];
  if (unit) return ERR_TIMEOUT;
  if (block < CYLINDER) return ERR_WRITE_PROTECT;
  if (block - CYLINDER - WINDOW_START < WINDOW_BLOCKS) { memcpy(window[block - CYLINDER - WINDOW_START], data, WDC_SECTOR_SIZE); return ERR_NONE; }
  if (block - CYLINDER < (uint16_t)(image_end - image_start) / WDC_SECTOR_SIZE) return ERR_WRITE_PROTECT;
  disk_read(unit, block, expected);
  return memcmp(expected, data, WDC_SECTOR_SIZE) ? ERR_VERIFY : ERR_NONE;
}

uint8_t disk_format(uint8_t unit) { (void)unit; memset(window, 0, sizeof window); return ERR_NONE; }
