#include "controller.h"
#include <string.h>
#include "address.h"
#include "platform.h"

typedef struct {
  drive_geometry geometry;
  uint16_t cylinder;                               // physical position of the heads
  uint8_t error, media_error;                      // sent and cleared by Read Detailed Status
} drive;

static drive drives[WDC_UNITS];
static bool ce_mode;                               // for all units, as on the original
static uint8_t interrupt_vector;
static uint8_t buffer[WDC_SECTOR_SIZE];

// Result of a command
typedef struct { uint8_t end, error; } result;
static const result OK = {END_OK, ERR_NONE}, REJECTED = {END_REJECTED, ERR_NONE};
static result failed(uint8_t error) { result r = {END_ERROR, error}; return r; }

// One request, taken from the registers
typedef struct {
  uint8_t command, unit;
  drive *d;
  disk_address at;
  uint16_t words;
  uint32_t memory;
} request;

static bool drive_present(const request *q) { return q->d->geometry.heads != 0; }

// The heads go to the cylinder of the request. Without the implicit seek they stay where they are, and the sector is
// only found if they are there already.
static uint8_t position(const request *q) {
  uint16_t cylinder = address_physical_cylinder(&q->at, ce_mode);
  if (!(q->command & CMD_NO_SEEK)) q->d->cylinder = cylinder;
  return q->d->cylinder == cylinder ? ERR_NONE : ERR_POSITION;
}

// Read and Write. The original moves whole runs of sectors, here it is one sector at a time; the host sees no difference:
// a request that leaves the drive is rejected after the valid sectors have been moved.
static result transfer(request *q, bool write) {
  while (q->words) {
    if (!address_valid(&q->at, &q->d->geometry, ce_mode)) return REJECTED;
    uint16_t words = q->words < WDC_SECTOR_SIZE / 2 ? q->words : WDC_SECTOR_SIZE / 2;
    uint32_t block = address_block(&q->at, &q->d->geometry, ce_mode);
    uint8_t error = position(q);
    if (error) return failed(error);
    if (write) {
      memset(buffer + 2 * words, 0, WDC_SECTOR_SIZE - 2 * words);   // the original leaves old buffer contents there
      if (!host_read_memory(q->memory, buffer, words)) return failed(ERR_TIMEOUT);
      error = disk_write(q->unit, block, buffer);
    } else {
      error = disk_read(q->unit, block, buffer);
      if (!error && !host_write_memory(q->memory, buffer, words)) error = ERR_TIMEOUT;
    }
    if (error) return failed(error);
    q->memory = (q->memory + 2 * (uint32_t)words) & 0xFFFFFF;
    q->words -= words;
    address_next(&q->at, &q->d->geometry);
  }
  return OK;
}

static result reply(const request *q, uint8_t bytes) { return host_write_memory(q->memory, buffer, bytes / 2) ? OK : failed(ERR_TIMEOUT); }

static result read_status(const request *q) {
  memset(buffer, 0, 6);
  buffer[4] = q->d->error; buffer[5] = q->d->media_error;
  if (drive_present(q)) { buffer[2] = q->d->cylinder >> 8; buffer[3] = (uint8_t)q->d->cylinder; }
  else buffer[4] |= ERR_TIMEOUT;
  return reply(q, 6);
}

static result firmware_id(const request *q) {
  buffer[0] = 0x61; buffer[1] = 0x11;              // firmware 6.1, board 1.1
  buffer[2] = 0; buffer[3] = WDC_UNITS * 3;        // words of the Extended ID
  return reply(q, 4);
}

static result extended_id(const request *q) {
  uint8_t *p = buffer;
  for (uint8_t unit = 0; unit < WDC_UNITS; ++unit) {
    const drive_geometry *g = &drives[unit].geometry;
    *p++ = g->logical_cylinders >> 8; *p++ = (uint8_t)g->logical_cylinders;
    *p++ = g->heads; *p++ = g->sectors;
    *p++ = g->physical_cylinders >> 8; *p++ = (uint8_t)g->physical_cylinders;
  }
  return reply(q, WDC_UNITS * 6);
}

// One raw sector: header, data and CRC words. The CRC words are sent as 0, the real ones are not available.
static result format_read(request *q) {
  if (!address_valid(&q->at, &q->d->geometry, ce_mode)) return REJECTED;
  uint8_t error = position(q);
  if (error) return failed(error);
  uint16_t cylinder = address_physical_cylinder(&q->at, ce_mode);
  uint8_t header[8] = {0x19, (uint8_t)(q->at.sector << 3 | q->at.head), (uint8_t)(cylinder >> 8), (uint8_t)cylinder, 0, 0, 0, 0};
  error = disk_read(q->unit, address_block(&q->at, &q->d->geometry, ce_mode), buffer);
  if (error) return failed(error);
  bool ok = host_write_memory(q->memory, header, 4) && host_write_memory(q->memory + 8, buffer, WDC_SECTOR_SIZE / 2)
         && host_write_memory(q->memory + 8 + WDC_SECTOR_SIZE, header + 6, 1);
  return ok ? OK : failed(ERR_TIMEOUT);
}

// Rewrites the header of a sector. Defect flags are not supported: setting one is rejected instead of being ignored silently.
static result format_write(request *q) {
  bool defect = q->at.sector & 0x80;
  q->at.sector &= 0x1F;
  if (defect || !address_valid(&q->at, &q->d->geometry, ce_mode)) return REJECTED;
  q->d->cylinder = q->at.cylinder;                 // always a physical address
  return OK;
}

// Always answers with the normal timing
static result bus_timing(const request *q) {
  host_select_timing(0);
  if (q->words != BUS_TIMING_KEY || !host_timing_info(q->at.head, buffer)) return REJECTED;
  result r = reply(q, 2 * BUS_TIMING_WORDS);
  host_select_timing(q->at.head);
  return r;
}

static result execute(request *q) {
  switch (q->command & CMD_CODE_MASK) {
    case CMD_NULL:            return OK;
    case CMD_READ:            return transfer(q, false);
    case CMD_WRITE:           return transfer(q, true);
    case CMD_READ_STATUS:     return read_status(q);
    case CMD_SET_STROBE:      return OK;           // no analog part, nothing to adjust
    case CMD_FORMAT_READ:     return format_read(q);
    case CMD_FORMAT_WRITE:    return format_write(q);
    case CMD_SET_INT_ADDRESS: interrupt_vector = q->at.sector; return OK;
    case CMD_ENTER_CE:        ce_mode = true; return OK;
    case CMD_EXIT_CE:         ce_mode = false; return OK;
    case CMD_FIRMWARE_ID:     return firmware_id(q);
    case CMD_EXTENDED_ID:     return extended_id(q);
    case CMD_BUS_TIMING:      return bus_timing(q);

    case CMD_SEEK:
      if (!address_cylinder_valid(&q->at, &q->d->geometry, ce_mode)) return REJECTED;
      q->d->cylinder = address_physical_cylinder(&q->at, ce_mode);
      return OK;

    case CMD_RESTORE:
    case CMD_FORMAT:
    case CMD_READ_DEFECT_TABLE:
    case CMD_REBUILD_DEFECT_TABLE:                 // all end at cylinder 0
      if (!drive_present(q)) return failed(ERR_TIMEOUT);
      q->d->cylinder = 0;
      if ((q->command & CMD_CODE_MASK) == CMD_FORMAT) {
        uint8_t error = disk_format(q->unit);
        if (error) return failed(error);
      }
      return OK;

    default:                  return REJECTED;     // 08h, 09h, 0Dh, 10h, 11h, 18h-1Fh as on the original
  }
}

// These commands do not belong to a unit; they use the record of unit 0
static bool without_unit(uint8_t code) {
  return code == CMD_NULL || code == CMD_SET_INT_ADDRESS || code == CMD_FIRMWARE_ID || code == CMD_EXTENDED_ID;
}

static void finish(const request *q, const uint8_t *registers, uint8_t unit, result r) {
  uint8_t status = CS_READY | CS_FIXED | CS_DONE | (r.end == END_REJECTED ? CS_REJECTED : CS_ACCEPTED) | (r.error ? CS_ERROR : 0);
  if (q->command & CMD_INTERRUPT) host_interrupt((uint16_t)(unit << 4 | r.end) << 8 | interrupt_vector);
  trace_command(registers, status, r.error);       // first, because the next command may follow the status very soon
  host_end_command(status);
}

void controller_init(void) {
  memset(drives, 0, sizeof drives);
  for (uint8_t unit = 0; unit < WDC_UNITS; ++unit) disk_geometry(unit, &drives[unit].geometry);
  ce_mode = false;
  host_select_timing(0);
  host_end_command(CS_IDLE);
}

static void __attribute__((noinline)) run_command(void) {
  uint8_t registers[WDC_REGISTERS];
  host_get_registers(registers);
  request q;
  uint8_t code = registers[REG_COMMAND] & CMD_CODE_MASK;
  q.command = registers[REG_COMMAND];
  if (code == CMD_SELF_TEST) { trace_command(registers, CS_IDLE, ERR_NONE); controller_init(); return; }   // a restart, it reports no end
  q.unit = without_unit(code) ? 0 : registers[REG_UNIT];
  if (q.unit >= WDC_UNITS) { finish(&q, registers, 0x0F, REJECTED); return; }

  q.d = &drives[q.unit];
  q.at.cylinder = (uint16_t)registers[REG_CYL_HI] << 8 | registers[REG_CYL_LO];
  q.at.head = registers[REG_HEAD];
  q.at.sector = registers[REG_SECTOR];
  q.words = (uint16_t)registers[REG_COUNT_HI] << 8 | registers[REG_COUNT_LO];
  q.memory = (uint32_t)registers[REG_ADDR_HI] << 16 | (uint16_t)((uint16_t)registers[REG_ADDR_MID] << 8 | (registers[REG_ADDR_LO] & 0xFE));

  host_set_status(CS_IDLE);                        // accepted
  result r = execute(&q);
  // After an error the original restores the drive and tries again, unless retries are inhibited
  if (r.end == END_ERROR && r.error != ERR_WRITE_PROTECT && !(q.command & CMD_NO_RETRY)) q.d->cylinder = 0;
  q.d->error = r.error;
  q.d->media_error = 0;
  finish(&q, registers, q.unit, r);
}

// Kept small: this is the idle loop, and its length decides how fast bit 7 is cleared.
void controller_poll(void) { if (host_command_waiting()) run_command(); }
