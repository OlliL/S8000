#include "address.h"
#include <string.h>

bool address_cylinder_valid(const disk_address *a, const drive_geometry *g, bool ce_mode) {
  return a->cylinder < (ce_mode ? g->physical_cylinders : g->logical_cylinders);
}
bool address_valid(const disk_address *a, const drive_geometry *g, bool ce_mode) {
  return a->sector < g->sectors && a->head < g->heads && address_cylinder_valid(a, g, ce_mode);
}
void address_next(disk_address *a, const drive_geometry *g) {
  if (++a->sector < g->sectors) return;
  a->sector = 0;
  if (++a->head < g->heads) return;
  a->head = 0;
  ++a->cylinder;
}
uint16_t address_physical_cylinder(const disk_address *a, bool ce_mode) { return a->cylinder + (ce_mode ? 0 : 1); }

uint32_t address_block(const disk_address *a, const drive_geometry *g, bool ce_mode) {
  uint16_t track_in_cylinder = (uint16_t)g->heads * g->sectors;
  return (uint32_t)address_physical_cylinder(a, ce_mode) * track_in_cylinder + (uint16_t)a->head * g->sectors + a->sector;
}

void defect_table_empty(uint8_t *data, const drive_geometry *g) {
  memset(data, 0, WDC_SECTOR_SIZE);
  data[0] = g->physical_cylinders >> 8;            // end mark: an entry behind the last cylinder
  data[1] = (uint8_t)g->physical_cylinders;
  uint8_t *p = data + 0x1F8;
  p[0] = g->logical_cylinders >> 8; p[1] = (uint8_t)g->logical_cylinders;
  p[2] = g->heads; p[3] = g->sectors;
  p[4] = g->physical_cylinders >> 8; p[5] = (uint8_t)g->physical_cylinders;
  p[6] = g->heads * g->sectors;
}
