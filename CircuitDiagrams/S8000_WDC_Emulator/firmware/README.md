# Firmware

| Directory | Contents | Runs on |
|---|---|---|
| [core](core) | the controller as the host sees it: commands, addresses, status, errors. **No hardware access** | any processor: stage 1, stage 2 and the PC |
| [core/test](core/test) | test of the core with a simple platform | PC, `make -C core/test` |
| [emulator](emulator) | the hardware of stage 1: registers in the dual-port RAM, bus master, disk contents, trace | ATmega1284P |
| [selftest](selftest/README.md) | test of the finished board on the bench | ATmega1284P |
| [common](common) | pins of the board, serial interface; used by emulator and self test | ATmega1284P |

## What stage 2 has to write

[core/platform.h](core/platform.h) is the only connection between the core and the hardware. A new board implements these functions and takes
over `core` unchanged:

| Functions | Stage 1 | Stage 2 |
|---|---|---|
| `host_command_waiting`, `host_get_registers`, `host_set_status`, `host_end_command` | [host_registers.c](emulator/host_registers.c) | registers of the new board |
| `host_interrupt` | empty | interrupt logic; the identifier is already complete |
| `host_write_memory`, `host_read_memory` | [bus_master.c](emulator/bus_master.c) | bus master of the new board |
| `disk_geometry`, `disk_read`, `disk_write`, `disk_format` | [disk_image.c](emulator/disk_image.c) | SD card |
| `trace_command` | [trace.c](emulator/trace.c) | optional |

## Emulator of stage 1

Build: `make -C emulator` makes `emulator.hex`. Programming and fuses are the same as for the [self test](selftest/README.md#1-program-the-atmega).

`emulator/boot.img` is the file system in the flash. `make -C emulator image` builds it again from [testprogram/boot](../testprogram); this needs
`wegafs.py`, the assembler and the loader from the ZEUS-WEGA project (`ZEUS=` sets the path).

**Disk contents:** unit 0 is a drive with 600 x 3 x 24 blocks, units 1 to 3 do not exist.

| Logical blocks | Contents | Write |
|---|---|---|
| 0-63 | file system with `/boot` | error "write protected" |
| 4312-4327 | RAM, half on each side of the boundary between cylinders 59 and 60 | stored until the reset |
| all others | words 0 and 1 are the block number; word 2 is their sum plus `9E37h`, every further word is `9E37h` more | compared with this pattern, error `02h` (verify) if different |

**Serial interface** (J2, 38400 baud, 8N1): one line per command, all values in hex.

```
01 U00 H02 C0000 S10 N0100 A00FA00 =F9
```

Command, unit, head, cylinder, sector, word count, host address, final status; ` E..` follows if there was an error. `...` means that lines are missing
because the commands came faster than the interface can print.

## Differences from the original

Reference is the [firmware manual](../../../firmware/WDC/FIRMWARE_MANUAL.md).

- No interrupt to the host (command bit 5): the board of stage 1 has no logic for it, it comes with stage 2.
- No start-up delay of 32 s, and Self Test (`0Eh`) is only a restart without tests.
- Errors are reported at once, without retries; the ending status "recovered" does not occur.
- Format (`05h`) clears the RAM blocks only; Rebuild Defect Table (`13h`) does nothing. There are no defects, and Format Write (`17h`) with the defect
  flag is rejected.
- Format Read (`0Bh`) sends 0 for the two CRC words.
- A write that does not fill the last sector fills the rest with 0. The original leaves old buffer contents there.
- Unit numbers `84h` to `FFh` are rejected. The original accepts them by mistake.
