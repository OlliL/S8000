// Disk addresses: check, step to the next sector, convert to a block number
#pragma once
#include "platform.h"

typedef struct { uint16_t cylinder; uint8_t head, sector; } disk_address;

// ce_mode: addresses are physical. Otherwise logical cylinder 0 is physical cylinder 1.
bool address_cylinder_valid(const disk_address *a, const drive_geometry *g, bool ce_mode);
bool address_valid(const disk_address *a, const drive_geometry *g, bool ce_mode);
void address_next(disk_address *a, const drive_geometry *g);
uint16_t address_physical_cylinder(const disk_address *a, bool ce_mode);
uint32_t address_block(const disk_address *a, const drive_geometry *g, bool ce_mode);
// Sector 0 of every track on physical cylinder 0: a defect table without defects, and the geometry
void defect_table_empty(uint8_t *data, const drive_geometry *g);
