# S8000 Winchester Disk Controller: firmware manual

This manual describes the controller **as a program sees it**: how the host talks to it, what the commands do, how the firmware works
inside, and what it finds at its own ports. It goes with the commented source [01/firmware.asm](01/firmware.asm).

| Document | Question |
|---|---|
| this file | What does the firmware do, and how do I talk to it? |
| [THEORY_OF_OPERATION.md](../../CircuitDiagrams/S8000_WDC/THEORY_OF_OPERATION.md) | How does the board work, which circuit does what? |
| [ADAPTER_BOARD.md](../../CircuitDiagrams/FINCH_Adapter_Board/ADAPTER_BOARD.md) | What does the board between controller and drive do? |
| [FINCH_DRIVE.md](../../CircuitDiagrams/FINCH_Harddisk/FINCH_DRIVE.md) | What does the drive need, and how does it behave? |
| [EMULATOR_NOTES.md](EMULATOR_NOTES.md) | How could the controller or the drive be replaced? |

Every fact stands in one place only. Circuits and part numbers belong to the theory of operation; here a port or a bit is described
only by its effect.

How sure is a statement?

- **proven**: follows from the executed code, from measured nets, or both
- **documented**: stated in a manual or specification
- **assumed**: fits everything known so far, but is not proven

## Contents

- [1. Overview](#1-overview)
- [2. Host interface](#2-host-interface)
- [3. Commands](#3-commands)
- [4. Status and error reporting](#4-status-and-error-reporting)
- [5. Firmware structure](#5-firmware-structure)
- [6. Disk format and defect handling](#6-disk-format-and-defect-handling)
- [7. Memory map](#7-memory-map)
- [8. Z80 I/O ports](#8-z80-io-ports)
- [9. Host DMA](#9-host-dma)
- [10. The CPU firmware as a user](#10-the-cpu-firmware-as-a-user)
- [11. The ZEUS driver as a user](#11-the-zeus-driver-as-a-user)
- [12. Firmware oddities](#12-firmware-oddities)
- [13. Firmware versions](#13-firmware-versions)
- [14. References](#14-references)

## 1. Overview

The WDC is a ZBI bus master with its own Z80, Z80 DMA, CTC and PIO, 8 KB of
EPROM (U27, U28) and 14 KB of RAM. It controls up to four drives of one type. The
drives here are CDC Finch drives, each with a Zilog adapter board, see [ADAPTER_BOARD.md](../../CircuitDiagrams/FINCH_Adapter_Board/ADAPTER_BOARD.md).

- The host writes a request into 16 byte-wide registers. Writing the command
  register starts the request.
- The Z80 copies the registers, positions the heads and moves whole sectors
  between disk and a track buffer. A second DMA pass moves the data between the
  buffer and host memory.
- The result is shown in the command/status (C/S) register. If requested, the
  controller also interrupts the host.

Data never goes directly from the disk to host memory.

## 2. Host interface

### 2.1 Registers

The register block sits on a 256-word boundary of the host I/O space. Jumpers
E10-E25 select address bits 15-8 [S5]. The S8000 uses base address `8000h`
[S1, S2]. "Z80 port" is where the firmware reads the register, "record" is the
offset in the drive record.

| Host | Contents | Handbook name | Z80 port | Record |
|---|---|---|---|---|
| `8000h` | command, write last | CP0 | `60h` | `+01h` |
| `8001h` | unit, 0-3 | CP1 | `61h` | `+02h` |
| `8002h` | head | CP2 | `62h` | `+03h` |
| `8003h` | cylinder bits 7-0 | CP3 | `63h` | `+04h` |
| `8004h` | cylinder bits 15-8 | CP4 | `64h` | `+05h` |
| `8005h` | sector, 0-23 | CP5 | `65h` | `+06h` |
| `8006h`-`8007h` | reserved | CP6-CP7 | `66h`-`67h` | copied, not used |
| `8008h` | word count bits 7-0 | CP8 | `68h` | `+09h` |
| `8009h` | word count bits 15-8 | CP9 | `69h` | `+0ah` |
| `800ah` | host address bits 7-0 | CP10 | `6ah` | `+0bh` |
| `800bh` | host address bits 15-8 | CP11 | `6bh` | `+0ch` |
| `800ch` | host address bits 23-16 | CP12 | `6ch` | `+0dh` |
| `800dh`-`800eh` | reserved | CP13-CP14 | `6dh`-`6eh` | copied, not used |
| `800fh` | reserved | CP15 | - | not read |
| `8010h` | C/S register | - | `70h` (write) | - |

The host can read back what it wrote; the CPU test uses this to detect the board. The host
address counts bytes and must be even, because the controller transfers words.

### 2.2 C/S register

The host reads at `8010h` what the firmware writes to Z80 port `70h`.

| Bit | Name in the source | Meaning | Evidence |
|---|---|---|---|
| 7 | `CS_READY` | command has been taken over by the firmware; cleared by hardware when the host writes the command register | proven |
| 6, 5 | - | not latched, the host reads 1 | proven by code, nets and captures |
| 4 | - | the host reads 1. Internally the bit sets the "no command pending" flip-flop | proven |
| 3 | `CS_DONE` | operation ended | proven |
| 2 | `CS_ERROR` | ended with an error, or good after a retry; ask for the detailed status | proven |
| 1 | `CS_REJECTED` | command rejected | proven |
| 0 | `CS_ACCEPTED` | command accepted | proven |

| Host reads | Firmware writes | Situation |
|---|---|---|
| `F1h` | `91h` | idle after startup, or command accepted and running |
| `71h`, `7Dh`, ... | - | previous value with bit 7 cleared: command written, not yet seen |
| `F9h` | `99h` | ended, no error |
| `FDh` | `9Dh` | ended with an error or a recovery |
| `FAh` | `9Ah` | rejected: unit busy, or bad code, unit or disk address |
| `7Bh` | `0Bh` | self test error (accepted and rejected both set, as in B.13 [S6]) |

`F1h` and `FDh` are exactly the values recorded in the signal captures [S13,
S14].

A program should wait for bit 7, check bit 1, then wait for bit 3 and check bit 2.
This is what the CPU firmware and ZEUS do. The bits are only valid in this order.

`F1h` alone does not mean that the controller is ready to work: it shows this
value during the whole startup, which waits 60 timeout periods (about 32 s with a
5.56 MHz clock) for the drives to spin up. A command written in that time stays
pending with bit 7 cleared until the startup is over.

Writing to `8010h` has nothing to do with the status. The write uses two bits:

- **Bit 5 = 0 is the interrupt acknowledge** (proven by nets). The interrupt handlers of ZEUS and of all five SADIE programs
  write 0 as their last access to the controller; without it the controller sends no further interrupt. The write in the CPU
  boot code only clears an old request.
- Bit 6 can be read by the firmware as PIO input PB6. The firmware never reads it, so it has no effect.

### 2.3 Interrupt

If command bit 5 is set, the controller interrupts the host at the end of the
command. It then delivers a 16-bit identifier:

| Bits | Contents | Source |
|---|---|---|
| 15-12 | unit number, `Fh` if the unit does not exist | port `41h` |
| 11-8 | ending status, see below | port `41h` |
| 7-0 | value of the last Set Interrupt Address command | port `40h` |

Writing port `41h` also requests the interrupt (proven). PIO input PB5
shows the request until the host has taken it.

| Ending status | Name | Meaning |
|---|---|---|
| 0 | `END_OK` | good |
| 1 | `END_ERROR` | unrecoverable error |
| 4 | `END_RECOVERED` | good after a retry |
| 8 | `END_REJECTED` | rejected |

The firmware requests the interrupt before it updates the C/S register. A very
fast interrupt handler could still see the old value.

## 3. Commands

### 3.1 Command byte

| Bits | Name | Meaning | Evidence |
|---|---|---|---|
| 0-4 | `CMD_CODE_MASK` | command code | documented [S6] |
| 5 | `CMD_INTERRUPT` | interrupt the host at the end | proven |
| 6 | `CMD_NO_RETRY` | inhibit retries | proven; SADIE "inhibit retry flag" |
| 7 | `CMD_NO_SEEK` | inhibit the implicit seek of read and write | proven; SADIE "inhibit implicit seek" |

So `21h` and `22h` of the ZEUS driver are Read and Write with interrupt.

### 3.2 Command codes

The handbook lists names and parameters but no codes. The codes are confirmed by the
SADIE program WDCMON [S17], whose command table maps names to codes. The parameters are U unit,
H head, C cylinder, S sector, W word count, A host address.

| Code | Name | Parameters | Behaviour | Evidence |
|---|---|---|---|---|
| `00h` | Null (B.7) | - | ends at once with "good" | proven |
| `01h` | Read Sector (B.3) | U H C S W A | reads W words, across tracks and cylinders | proven |
| `02h` | Write Sector (B.4) | U H C S W A | writes W words; the rest of the last sector gets old buffer contents | proven |
| `03h` | Read Detailed Status (B.5) | U A | sends 3 words, then clears the error bytes | proven |
| `04h` | Restore (B.6) | U | heads to cylinder 0, clears a drive fault | proven |
| `05h` | Format (B.2) | U | formats and tests the drive, writes the defect table | proven |
| `06h` | Seek (B.8) | U C | positions the heads | proven |
| `07h` | Set Strobe/Offset (B.9) | U, value in H | value for the first read attempt | proven |
| `08h` | Set Write Protect (B.10) | U | **rejected by this firmware** | code from SADIE `WP` |
| `09h` | Remove Write Protect | U | **rejected by this firmware** | code from SADIE `UNPROT` |
| `0ah` | - | - | rejected | proven |
| `0bh` | Format Read (B.11) | U H C S A | sends one raw sector, 261 words | proven |
| `0ch` | Set Interrupt Address (B.12) | value in S | low byte of the interrupt identifier | proven |
| `0dh` | - | - | rejected | proven |
| `0eh` | Self Test (B.13) | - | restarts the firmware including RAM test and spin-up wait | behaviour proven, name from the matching error report |
| `0fh` | Enter CE mode | U | switches defect mapping off, addresses become physical | proven, SADIE `CEMODE` |
| `10h` | Format Verify (B.14) | U H C | **rejected by this firmware** | code from SADIE `FMTVER` |
| `11h` | Unit Format Verify (B.15) | U | **rejected by this firmware** | code from SADIE `UFMTVER` |
| `12h` | Read Defect Table | U | reloads table and geometry from cylinder 0 | proven, SADIE `RDDT` |
| `13h` | Rebuild Defect Table | U | scans the drive and writes a new table | proven, SADIE `RBDT` |
| `14h` | Exit CE mode | U | switches defect mapping on | proven, SADIE `EXITCE` |
| `15h` | Read Firmware ID | A | sends `61h 11h 00h 0Ch`: **firmware revision 6.1, board revision 1.1**, then the length of the `16h` reply in words | proven, SADIE `FIRMID` |
| `16h` | Read Extended ID | A | sends the geometry, 6 bytes for each of the 4 units | proven, SADIE `EXTID` |
| `17h` | Format Write | U H C S | rewrites one physically addressed sector; bit 7 of S sets the defect flag, 0 clears it | proven, SADIE `FWR` |

Set Write Protect, Format Verify and Unit Format Verify are in the handbook and known
to SADIE, but not implemented here. The write path still checks a protection byte that
nothing ever sets. The older version has remains of them, see chapter 13.

Codes `00h`, `0ch`, `15h` and `16h` ignore the unit register and use the record of
unit 0. They are rejected while unit 0 is busy. Each unit takes one command at a
time. While a unit waits for a retry, commands for other units are accepted.

The host cannot use this safely. Every write to port `70h` has bit 4 = 1 and so also says "no
command pending", even the write at the end of a command. A host command that arrives
while the firmware works on another one is therefore lost, unless a retry gives the main loop a
chance to read it first (proven by code and nets, simulated). The host reads `F9h` and cannot
notice it. ZEUS has only one command under way for all units (chapter 11).

**Warning:** `05h`, `13h` and `17h` write to the disk.

Read Extended ID reply, once per unit:

| Byte | Contents | 24 MB drive |
|---|---|---|
| 0-1 | logical cylinders, high byte first | 600 |
| 2 | heads | 3 |
| 3 | sectors per track | 24 |
| 4-5 | physical cylinders, high byte first | 605 |

A drive that could not be restored at startup returns zeros.

## 4. Status and error reporting

Read Detailed Status sends 6 bytes:

| Byte | Contents |
|---|---|
| 0-1 | always 0. Drive status words 0 and 1 of the handbook; SADIE decodes them bit by bit as in table 4-17 [S5] |
| 2-3 | current cylinder, high byte first. Status words 2 and 3 of the handbook |
| 4 | operation error |
| 5 | media error |

Names and bit positions are proven by the SADIE program WDCMON, which counts every bit
under its name, and agree with the firmware. (WDCMON calls byte 5 the "new status
byte".)

| Operation error | SADIE | Meaning | Set by this firmware |
|---|---|---|---|
| `80h` | DF | drive fault | yes |
| `40h` | NOL | drive not on line | only in unreachable code |
| `20h` | DAT | CRC error | yes |
| `10h` | CTO | controller timeout: not ready, no index, no interrupt answer | yes |
| `08h` | POS | sector not found | yes |
| `04h` | CWP | write protected | never happens |
| `02h` | VF | verify failure | no |
| `01h` | - | not used by SADIE | no |

| Media error | SADIE | Meaning |
|---|---|---|
| `01h` | BD | bad disk: more than 50 defects, or cylinder 0 is bad |
| `02h` | CRDT | cannot read the defect table |
| `04h` | ME | map error: the defect table does not fit the disk. Rebuild it with `13h` |
| `80h` | FOR | format error in a sector header; never set by this firmware |

A media error clears the operation error byte.

Retries, unless inhibited:

1. A CRC error repeats the read, 6 attempts for each strobe/offset value (`00h`,
   `20h`, `40h`). After all three values the command fails with DAT.
2. Every other error restores the drive and repeats the command once.
3. If a retry succeeds, the ending status is "recovered".

## 5. Firmware structure

| Phase | Routine | What happens |
|---|---|---|
| reset | `cold_start`, `init_pio`, `ram_test` | PIO setup, RAM test with `AAh` and `55h` |
| startup | `initialize` | CTC, RAM and DMA setup, spin-up wait, restore, read defect tables |
| loop | `main_loop` | `fetch_command` stores a command, `run_next_unit` runs one step for the next unit |
| command | `cmd_*` | selected by `command_table` |
| end | `finish_command` | error bytes, interrupt, C/S register |
| errors | `fail_*` | decide between retry and failure |

There is one 42-byte record per drive, always addressed by IX. Its state byte
drives the scheduler:

| State | Name | Set by | Next step |
|---|---|---|---|
| 0 | `STATE_IDLE` | end of a command | - |
| 1 | `STATE_NEW` | new command | run the command |
| 2 | `STATE_DATA_RETRY` | CRC error | count the attempt, change the strobe/offset, run again |
| 3 | `STATE_RESTORE_RETRY` | other error | run again once |

Interrupts (mode 2, table at `0020h`):

| Vector | Source | Purpose |
|---|---|---|
| `20h` | CTC0 | sector pulse: advance `next_sector` |
| `22h` | CTC1 | index pulse: `next_sector` = 0, start counting |
| `24h` | CTC2 | not used |
| `26h` | CTC3 | timeout tick, 46 ticks set `timeout_flag` |
| `28h` | PIO PA7 | CRC error while reading |

### 5.1 Timing

The Z80 runs with the bus clock of 5.56 MHz, and every access to EPROM or RAM gets one wait state; an access to the DMA (port `00h`)
gets three. How the board makes this is described in [THEORY_OF_OPERATION.md](../../CircuitDiagrams/S8000_WDC/THEORY_OF_OPERATION.md), chapters 1.3, 3.2 and 8.1. All times in this document
include the wait states.

- One timeout period is 46 x 256 x 255 CPU clocks: 0.54 s.
- The start-up delay is 60 periods, about 32 s.
- The CPU firmware fits these values: its delay loop `TEST_DELAY` takes 3087 x 20 = 61,740 clocks [S2] with
  the wait states of the CPU EPROM, which is 11.1 ms at 5.56 MHz. The power-up test therefore waits at most 44.5 s for the WDC.
- After the start-up delay the firmware restores the four units, 4 periods each, ready or not. It takes the first command about 41 s after
  the reset. This fits into the 44.5 s; with a 4 MHz clock it would take 57 s.

The clock follows from the nets and the schematic of the CPU board, and the signal captures confirm it: 180.0 ns per clock.

## 6. Disk format and defect handling

### 6.1 Sector

A raw sector has 522 bytes (261 words):

| Offset | Size | Contents |
|---|---|---|
| `000h` | 1 | `19h`, header mark |
| `001h` | 1 | sector << 3, plus head |
| `002h` | 2 | cylinder, high byte first |
| `004h` | 2 | `0000h` good, `FFFFh` defective |
| `006h` | 2 | place of the header CRC; the firmware writes 0 |
| `008h` | 512 | data |
| `208h` | 2 | place of the data CRC; the firmware writes 0 |

The board generates and checks the two CRC words (CRC-16).

24 sectors need 12,528 bytes of the 13,440 bytes per track given for the drive.
The remaining 912 bytes (38 per sector) are gaps and synchronization. The drive has no
sector pulse: the adapter board divides the track into 24 sectors of exactly 560 bytes
([ADAPTER_BOARD.md](../../CircuitDiagrams/FINCH_Adapter_Board/ADAPTER_BOARD.md)).

Every sector write rewrites the header too. To find a sector the firmware reads
headers until the *preceding* sector has passed. This is why the SADIE manual says
that a controller seek error concerns the header of the sector before the
displayed one.

### 6.2 Geometry

| Item | Value | Source |
|---|---|---|
| sectors per track | 24 | constant in the firmware, SADIE |
| heads | 5, 4, 3 or 1 | drive type lines 3, 2, 1, 0 at port `80h` |
| logical cylinders | 600 | constant |
| physical cylinders | 605 | constant; the Finch has 605 tracks per surface [S25] |

With 3 heads this gives 600 x 3 x 24 = 43,200 blocks of 512 bytes, the size listed
for the 24 MB `zd` drive [S15]. Cylinder 0 is reserved for the defect table. The
remaining 4 cylinders are spare sectors.

Cylinder 0 is a good place for the table: the drive specification guarantees that tracks
0 and 604 have no defects. On older drives the factory defect list is there, see [FINCH_DRIVE.md](../../CircuitDiagrams/FINCH_Harddisk/FINCH_DRIVE.md).

If the defect table can be read, the geometry comes from there, not from the drive
type lines.

### 6.3 Defect table

Sector 0 of every track on cylinder 0 contains the same copy:

| Data offset | Size | Contents |
|---|---|---|
| `000h` | 153 | 51 entries of 3 bytes: cylinder high, cylinder low, head << 5 plus sector |
| `1f8h` | 8 | geometry: logical cylinders, heads, sectors per track, physical cylinders, sectors per cylinder, 0 |

The entries are not the addresses of the defects. An entry is the logical address
from which on one more sector has to be skipped, counted from cylinder 1. To
convert a logical address, add one cylinder, count the entries that are not above
the result, and advance by that many sectors (`map_defects`). SADIE does the reverse to
print the physical address: it adds the number of preceding entries to the sector. This
confirms the reading.

The physical information is the defect flag in the header of the bad sector.
Command `13h` reads all headers and rebuilds the table from these flags. The last
entry points behind the last cylinder and ends the list, so 50 defects fit.

The administration manual lists interleaving factors m=12, n=72 for this drive
[S15]. The controller does no interleaving; they concern the file system.

### 6.4 Format

Format writes 8 patterns to every physical cylinder (`00`, `FF`, `AA`, `55` and four
phases of `6DB6DB`). It reads each track 6 times per pattern, records sectors with
errors, writes the defect flags and then runs the code of command `13h`. SADIE
gives about 90 minutes for it.

## 7. Memory map

| Address | Contents |
|---|---|
| `0000h`-`1FFFh` | EPROM; code ends at `162Ch` |
| `4000h`-`77FFh` | RAM: 28 x 2114 = 14 KB, 7 banks of 2 KB |
| `4000h`-`41FFh` | stack |
| `4200h`-`423Fh` | variables, DMA programs |
| `4240h`-`732Fh` | track buffer, 24 x 522 bytes |
| `7330h`-`766Ch` | header buffer, defect lists, drive records |
| `C000h`-`FFFFh` | disk window: the word that has just arrived from the disk, the same at every address. The DMA starts at `C000h` and counts up, to `F0EFh` for a complete track |

The RAM test covers `4000h`-`76AFh`, slightly less than the RAM.

The DMA addresses words: DMA address line A0 drives bus line A1. DMA addresses in
the source are therefore byte addresses divided by two.

## 8. Z80 I/O ports

The upper half of the port address selects the device.

| Port | R/W | Function |
|---|---|---|
| `00h` | W | Z80 DMA |
| `10h`-`13h` | W | Z80 CTC channels 0-3 |
| `20h`-`23h` | R/W | Z80 PIO: A data, B data, A control, B control |
| `30h` | W | host address bits 23-16 |
| `40h` | W | interrupt identifier low byte |
| `41h` | W | interrupt identifier high byte, requests the interrupt |
| `50h` | W | bus status and host request, see 8.6: `00h` disk, `88h` host |
| `60h`-`6Fh` | R | host registers |
| `70h` | W | C/S register |
| `80h` | R | drive status |
| `90h` | W | unit, head, strobe/offset |
| `90h` | R | reads the control bus back; not used by the firmware |

### 8.1 PIO port A

| Bit | Dir | Function | Evidence |
|---|---|---|---|
| 0 | out | step direction, 1 = towards higher cylinders | proven by code and nets; inverted at P2-A7 (`CWD0-`) |
| 1 | out | step pulse, one per cylinder | proven by code and nets; inverted at P2-B8 (`CWD1-`) |
| 2 | out | 1 = drive the control bus CB0-CB7. Always 1 after the start, 0 only during reset and RAM test. The line `DIRECTION-` on P2-A6 shows it | proven by nets |
| 3 | out | restore pulse | proven by code and nets; inverted at P2-B9 (`ATTN-`); adapter: `RETURN TO ZERO` |
| 4 | out | start reading; stays high until the DMA has finished. 0 also clears the CRC error | proven |
| 5 | out | start writing | proven |
| 6 | in | signal at P2-A9 (`CYACK-`); not used by the firmware; always 0 with the adapter | net |
| 7 | in | CRC error; causes an interrupt | proven |

### 8.2 PIO port B

| Bit | Dir | Function | Evidence |
|---|---|---|---|
| 0 | out | pulse before each restore: resets the write fault of the drive and the sector counter of the adapter | proven by nets; `MASTER_RESET-` on P2-A19, active during a board reset too |
| 1-3 | in | not used by the firmware | no connection found |
| 4 | in | 0 = the host has written a command | proven |
| 5 | in | 1 = interrupt request pending | proven |
| 6 | in | bit 6 of the last host write to `8010h`; cleared by a C/S write; not used by the firmware | proven |
| 7 | in | 1 = `ME-` active on the bus (P1-A12), the memory error line; not used by the firmware | proven by nets |

### 8.3 CTC

| Channel | Input | Use |
|---|---|---|
| 0 | `INDEX-` or `SECTOR-` from the drive cable | counts sector starts. The adapter sends 23 sector pulses and 1 index pulse per revolution, together 24 |
| 1 | P2-A10 `INDEX-` | index pulse |
| 2 | same as channel 0 | not started |
| 3 | none (measured as unconnected) | timer for timeouts |

### 8.4 Port 80h, drive status

| Bit | P2 pin and handbook name | Meaning in the firmware |
|---|---|---|
| 0 | A15 `UNITACK0-` | 0 = drive ready (Finch `READY`) |
| 1 | B16 `UNITACK1-` | 0 = drive fault (Finch `WRITE FAULT`) |
| 2 | A17 `UNITACK2-` | drive type, low bit (Finch `DRIVE CAPACITY 2^1`, low = 32 MB) |
| 3 | B18 `UNITACK3-` | drive type, high bit (Finch `DRIVE CAPACITY 2^0`, also called `TWO DISKS`, low = 24 MB) |
| 4 | B12 `SEEKEND-` | not used; open on the adapter |
| 5 | A13 `DRIVEFAULT-` | not used; open on the adapter |
| 6 | B14 `ATTACK` | not used; open on the adapter |
| 7 | unconnected | not used |

### 8.5 Port 90h, drive selection

| Bits | P2 signals | Meaning |
|---|---|---|
| 0-1 | CB0, CB1 | unit |
| 2-4 | CB2-CB4 | head |
| 5-6 | CB5, CB6 | bit 5 = early data strobe, bit 6 = late data strobe (adapter) |
| 7 | CB7 | always 0; open on the adapter |

### 8.6 Port 50h, bus status and host request

Proven by nets. The value goes to the bus while the controller is bus master.

| Bit | Goes to | Meaning |
|---|---|---|
| 0-3 | P1 `S0-S3` (A11, B11, A10, B10) | bus status of the transfer |
| 4 | P1 `S4` (C10) | not used, 0 |
| 5 | P1 `B/W-` (B9) | 0 = word |
| 6 | - | not connected |
| 7 | bus request logic | 1 = request the ZBI for the DMA |

`88h` is therefore status `1000b`, which the Z8000 defines as a data memory access, plus the bus request.
`00h` removes the request; the DMA then works with the disk registers.

## 9. Host DMA

- Two steps per transfer: port `50h` sets the bus status and requests the bus (8.6), `30h`
  holds host address bits 23-16.
- The Z80 DMA works in continuous mode. For the disk it holds the bus for the whole
  transfer. For the host it moves bursts of 64 words; the Z80 releases each burst.
- Ready is active high for the disk path and active low for the host path.
- A transfer that crosses a 64 KB boundary is split, and port `30h` is incremented.
- One read or write step covers at most the rest of a track and ends at a defective
  sector. Longer requests take several steps, each with its own seek.
- A single word is a special case, because the Z80 DMA always moves at least two.
  When sending, both go to the same host address. **The bus therefore shows two write
  cycles to one address, the first one with wrong data.** When fetching, one word
  too many is read.

## 10. The CPU firmware as a user

`READ_DISK` selects the controller by `DEVICE_CODE`: 1 = SMC, 2 = MDC, 3 = WDC [S1].
Accesses to `80F0h` belong to the MDC, not to the WDC.

### 10.1 Boot

1. `WDC_BOOT` stores defaults at `FEB6h` (3 heads) and `FEB7h` (24 sectors).
2. It writes host address `00FEB4h` and 0 to `8010h`, then command `16h`. The reply
   overwrites the defaults with the values of unit 0: heads at offset 2, sectors at
   offset 3.
3. `WDC_READ_DISK` converts the block number: sector = block mod 24, track = block /
   24, head = track mod heads, cylinder = track / heads.
4. It writes a word count of `0100h` (one sector) and the address `00FA00h`
   (`DISK_BUFFER`), then command `01h`.

After each command it waits for bit 7, then for bit 1 (rejected) or bit 3 (ended). It
has no timeout and does not look at bit 2, so it does not notice a read error.

Address and count are written with 16-bit `OUT` instructions; the bytes are swapped
so that the wanted byte is in the low half.

### 10.2 Power-up test

`WDC_TEST_ENTRY` [S2]:

| Step | Error |
|---|---|
| write `A5h` to `8001h` and read it back | `1000h`: no WDC, only if it is the boot device |
| bits 0 and 1 of the C/S register both set | `1001h`: self test error |
| command `04h` for unit 0, wait for bit 7 and bit 3 | `1002h`: timeout, rejected or error |

It polls the status up to 4000 times, 11.1 ms apart (44.5 s). If the restore fails, it sends command `03h`
with host address `008000h`, reads the reply from *memory* at `8000h`, `8001h`, `8004h`
and `8005h` and prints it. These are status bytes 0, 1, 4 and 5, so the third and
fourth error parameter are the operation error and the media error. (The source
comments there call these addresses WDC registers, which is misleading: the
instructions are memory loads.)

### 10.3 Signal captures

The captures [S12-S14] show the test of 10.2 with a drive that was not ready or not connected; the two cases look the same. They contain the
`A5h` probe, command `04h` (`F1h`, `71h`, later `F1h`), its end with `FDh` and command `03h` (`7Dh`, `F1h`). This is the expected
sequence: the command waits for the end of the start-up, is accepted, the restore times out, "ended with error", next command
accepted. There are no DMA cycles and no interrupts. The full comparison is in
[THEORY_OF_OPERATION.md](../../CircuitDiagrams/S8000_WDC/THEORY_OF_OPERATION.md), appendix A.

## 11. The ZEUS driver as a user

`zd` [S8-S11] uses the same base `8000h`, stored in `_zdioaddr`. The details below come from the C source, which was
reconstructed and compiles to the identical bytes [S28]. They are read from the code, not tested on the machine.

- The first `zdopen` sends command `16h`; the 6-byte records are the Read Extended ID reply. Only heads and sectors per
  track are used. Then it sets the interrupt identifier with `0Ch`.
- `zdstart` computes cylinder, head and sector like the CPU firmware and sends `21h`
  (read) or `22h` (write). One command moves up to `FC00h` bytes (126 blocks), across tracks and cylinders.
- The block number on the drive has 16 bits, so a drive can have at most 65,536 blocks (32 MB).
- `zdint` receives the interrupt identifier and tests bit 8, the "unrecoverable
  error" bit of the ending status. It looks at no other bit: a **rejected** command (`8`, bit 11) counts as good and
  leaves the buffer unchanged, a **recovered** one (`4`, bit 10) is not reported.
- On an error it reads the detailed status. If the map error bit is set in byte 5, it
  sends command `13h` (rebuild defect table) by itself and reads the status again. If the bad disk bit is set then, the
  kernel stops with a panic. Otherwise it sends a restore (`04h`) and repeats the request, 4 attempts in all.
- The first failed attempt of a request gives no message, only the second and later ones do. Together with the
  unreported "recovered", a drive that is getting worse is noticed late.
- `zdint` starts the next request first and writes the 0 to `8010h` after that, see 2.2. On the original board this is
  harmless, because "requested" and "under service" are two flip-flops.
- `polled_command` waits for bits 7, 1 and 3 like the CPU firmware, also without a timeout.

This confirms the meaning of the ending status and of the media error bits. SADIE uses
the same tests: bit 0 = hard error, bit 2 = soft error, bit 3 = invalid command.

## 12. Firmware oddities

- `fetch_command` checks the unit with a signed comparison. Units `84h`-`FFh` pass and
  select a "record" outside the table.
- `cmd_read_sector` compares the headers in the buffer, but reacts only to a defect
  flag. A wrong cylinder, head or sector number is ignored at this point.
- `cmd_rebuild_table` does not check for CRC errors while it reads the headers.
- The geometry stored on cylinder 0 is used without any check.
- `schedule_data_retry` does not store the error code. If the first repetition is
  good, the command ends as "recovered", but the error byte can be 0 or an old value.
- `last_unit`, `pulse_overflows` and `unused_4211` are written but never read.
- `state_table` has 4 entries, the limit check allows 5.
- After a short seek `wait_ready` can sample the ready line about 60 us after the step
  pulse (counted at 4 MHz without wait states; roughly 50 us at 5.56 MHz with them). The drive may take up to 100 us to drop it. The firmware could
  then continue too early; the header check would find the wrong cylinder. The drive
  firmware really needs up to nearly 100 us ([FINCH_DRIVE.md](../../CircuitDiagrams/FINCH_Harddisk/FINCH_DRIVE.md)), unless hardware in the drive
  drops `READY` earlier.
- The start-up delay is fixed: 60 periods, about 32 s at 5.56 MHz. The drive may need up to 60 s.
- The 8 MB Finch with 1 head reports type 3, for which the firmware assumes 5 heads. It expects 1 head as type 0,
  which no Finch reports.
- `bump_request_cylinder` has no effect. Format, Restore, Exit CE mode and Read Defect Table increment the cylinder of the
  request with it, but none of them uses the value afterwards, and the next command overwrites it (proven by the code).
- `cmd_format_read` copies the last 10 bytes of the sector behind its end in the buffer. The host gets only the 261 words
  before them, so the copy has no use.
- Several pieces of code are never reached, among them a second write path, a compare
  loop and a delay loop. They are marked in the source.

## 13. Firmware versions

Two versions are known. Zilog labels the EPROMs with a part number; its last part is the version. Both run on the same board
with the same sequencer PROMs (34-0214-00 and 34-0215-00, `u22.bin` and `u31.bin`).

| | `00` | `01` |
|---|---|---|
| label of U27, U28 | 34-0611-00A, 34-0612-00A | 34-0611-01, 34-0612-01 [S27] |
| version in the code | none | "Copyright Zilog, Inc. 1981", firmware revision 6.1, board revision 1.1 (command `15h`) |
| end of the code | `129Ch` | `162Ch` |
| checksum of U27, U28 (sum of all bytes, 16 bit) | `45C2h`, `5709h` | `443Dh`, `4C42h` |
| source | [S26] | EPROMs of our board (without labels); [S27] is identical |
| source code | [00/firmware.asm](00/firmware.asm), plain disassembly | [01/firmware.asm](01/firmware.asm), commented |

`01` is the version described in this document. The label of `00` is written by hand on a board with ICs from 1981 (photo in [S26]).
Differences in the command table of `00`, read from the code:

| Code | `00` | `01` |
|---|---|---|
| `08h`, `09h` (write protect) | ends with "good" but does nothing | rejected |
| `0dh` | sends 9 words to the host, beginning at offset `22h` of the drive record | rejected |
| `10h`, `11h` (Format Verify, Unit Format Verify) | ends with "good" but does nothing. The code for them is still there, behind a jump that skips it | rejected |
| `15h` (Read Firmware ID) | **must not be used:** the check allows the code, but the table has no entry for it, and the program jumps to an address without memory | version |
| `16h` (Read Extended ID) | rejected | geometry |
| `17h` (Format Write) | rejected | rewrites one sector |

The CPU firmware 1.2 and the ZEUS driver ask for the geometry with `16h`, so they expect version `01`. Only the command table of `00` and its
handlers have been examined. The program contains no checksum, so it is not proven that the
image is free of read errors.

SADIE also supports a controller that keeps a map of defective *cylinders* instead of sectors. No firmware of this kind is known.

## 14. References

The numbers are the same in all documents about the WDC.

| ID | Source |
|---|---|
| S1 | `firmware/CPU/1.2/p.disk.s`, CPU disk firmware |
| S2 | `firmware/CPU/1.2/p.testothr.s`, CPU controller tests |
| S5 | [`03_3237_04__4_5_2_Winchester_Disk_Controller.txt`](handbook/03_3237_04__4_5_2_Winchester_Disk_Controller.txt), hardware reference manual, section 4.5.2 |
| S6 | [`03_3237_04__Appendix_B.txt`](handbook/03_3237_04__Appendix_B.txt), WDC commands |
| S8 | `ZEUS/usr/sys/dev/zd.4` |
| S9 | `ZEUS/usr/sys/dev/zd.asm` |
| S10 | `ZEUS/usr/sys/dev/zd.nm` |
| S11 | `ZEUS/usr/sys/conf/conf2.icp.o`, `conf2.nicp.o`; `_zdioaddr` = `8000h` |
| S12-S14 | `SignalCaptures/CPU_1.2_WDC_TEST_ENTRY_Part01.csv` to `Part03.csv` |
| S15 | [`03_3246_04__page_3_13.txt`](handbook/03_3246_04__page_3_13.txt), ZEUS administration manual, disk table |
| S17 | SADIE 3.5 tape, standalone programs WDCFMT, WDCMEDIA, WDCTEST, WDCMON, WDCCRC (tests 12-16); disassembled with load address `9000h` |
| S25 | Control Data (Magnetic Peripherals), Product Specification Finch Disk Drive Model 9410-3F, 77653332 rev. C, March 1982, [PDF at bitsavers](https://bitsavers.org/pdf/cdc/discs/finch/77653332C_Finch_9410-3F_Product_Specification_Mar1982.pdf). **The main source for the drive**: Dash 3 interface; more documents in the [same directory](https://bitsavers.org/pdf/cdc/discs/finch/) |
| S26 | EPROM images 34-0611-00A and 34-0612-00A and photos of the board, [bitsavers](https://bitsavers.org/pdf/zilog/s8000/s8000/boards/Disk/) |
| S27 | EPROM images 34-0611-01 and 34-0612-01 and photos of the board, [bitsavers](https://bitsavers.org/pdf/zilog/s8000/s8000_sys_w_fpu/Zilog_Winchester_Disk_Controller/) |
| S28 | `src/zeus/uts/dev/zd.c` of the ZEUS reconstruction (separate repository ZEUS-WEGA), driver revision 4.7 of 06/14/84 |
