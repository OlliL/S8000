# S8000 Winchester Disk Controller - hardware and firmware notes

This document collects what is known about the S8000 Winchester Disk
Controller (WDC): the host interface, the Z80 firmware, the board logic, the
disk format and the way the CPU firmware and ZEUS use the controller. It goes
with the commented source in [firmware.asm](firmware.asm) and replaces
`S8000_WDC_INTERFACE.md`.

It is a reference: tables, evidence and open questions. How the circuits work together, with block and
timing diagrams, is explained in
[THEORY_OF_OPERATION.md](../../CircuitDiagrams/S8000_WDC/THEORY_OF_OPERATION.md).

Evidence levels used in the tables:

- **proven**: follows from the executed code, from measured nets, or both
- **documented**: stated in a Zilog manual, see [References](#17-references)
- **adapter**: taken from the schematic of the Finch adapter board [S18]. The owner
  traced it by hand from the original Zilog board; the layout was compared with photos of
  the two-layer board. Mistakes are possible, so section 9.4 lists the cross-checks
- **assumed**: fits everything known so far, but is not proven

The net list is almost complete (2026-12-23): every used input has a known source. What is still
open is listed in section 16.

## Contents

1. [Overview](#1-overview)
2. [Host interface](#2-host-interface)
3. [Commands](#3-commands)
4. [Status and error reporting](#4-status-and-error-reporting)
5. [Firmware structure](#5-firmware-structure)
6. [Disk format and defect handling](#6-disk-format-and-defect-handling)
7. [Memory map](#7-memory-map)
8. [Z80 I/O ports](#8-z80-io-ports)
9. [Drive interface](#9-drive-interface)
10. [Sequencer PROMs U22 and U31](#10-sequencer-proms-u22-and-u31)
11. [Host DMA](#11-host-dma)
12. [CPU firmware](#12-cpu-firmware)
13. [ZEUS driver](#13-zeus-driver)
14. [Building an emulator](#14-building-an-emulator)
15. [Firmware oddities](#15-firmware-oddities)
16. [Open questions and useful measurements](#16-open-questions-and-useful-measurements)
17. [References](#17-references)
18. [Old and new label names](#18-old-and-new-label-names)

## 1. Overview

The WDC is a ZBI bus master with its own Z80, Z80 DMA, CTC and PIO, 8 KB of
EPROM (U27, U28) and 14 KB of RAM. It controls up to four drives of one type. The
drives here are CDC Finch drives, each with a Zilog adapter board, see
[section 9](#9-drive-interface).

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

The registers are the dual-port RAMs U18 and U19 (Am29705); their second port is
addressed by the Z80 address lines A0-A3 (proven by nets). That is why the host
can read back what it wrote. The CPU test uses this to detect the board. The host
address counts bytes and must be even, because the controller transfers words.

### 2.2 C/S register

The host reads at `8010h` what the firmware writes to Z80 port `70h`. Bits 0-3
are held in U20 (74173), bits 4 and 7 in U12 (7474).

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
S14]. Proof of the clearing: a host write to register 0 drives the clear inputs of
both halves of U12 (U5, U37, U30).

A program should wait for bit 7, check bit 1, then wait for bit 3 and check bit 2.
This is what the CPU firmware and ZEUS do. The bits are only valid in this order.

`F1h` alone does not mean that the controller is ready to work: it shows this
value during the whole startup, which waits 60 timeout periods (about 32 s with a
5.56 MHz clock) for the drives to spin up. A command written in that time stays
pending with bit 7 cleared until the startup is over.

Writing to `8010h`: the CPU firmware writes 0 there before a command. The write
clocks flip-flop U21, which latches bit 6 and feeds PIO input PB6 (proven). The
firmware never reads PB6, so bit 6 has no effect.

Writing a value with bit 5 = 0 to `8010h` is the **interrupt acknowledge** (proven by nets):
the write strobe (U5-3) and data bit 5 go to the OR gate U85B, whose output U85-6 clears the
interrupt flip-flop U125A through U115-1. A reset clears it too. Software agrees: the
interrupt handlers of ZEUS and of all five SADIE programs write 0 there as their last access
to the controller, and the SADIE programs also do it when they set up interrupts. The write
in the CPU boot code only clears an old request.

### 2.3 Interrupt

If command bit 5 is set, the controller interrupts the host at the end of the
command. It then delivers a 16-bit identifier:

| Bits | Contents | Source |
|---|---|---|
| 15-12 | unit number, `Fh` if the unit does not exist | port `41h` |
| 11-8 | ending status, see below | port `41h` |
| 7-0 | value of the last Set Interrupt Address command | port `40h` |

Writing port `41h` also sets the request flip-flop U125 (proven). PIO input PB5
shows the request until the host has taken it.

| Ending status | Name | Meaning |
|---|---|---|
| 0 | `END_OK` | good |
| 1 | `END_ERROR` | unrecoverable error |
| 4 | `END_RECOVERED` | good after a retry |
| 8 | `END_REJECTED` | rejected |

The firmware requests the interrupt before it updates the C/S register. A very
fast interrupt handler could still see the old value.

### 2.4 Backplane

From the backplane schematic [S23]; all 96 signal names of P1 agree with it. The WDC sits in slot 3 (J13, drive cable at
J23 [S5]). The daisy chains run from slot to slot, and a jumper field per slot (E13 for J13)
can bridge them:

| Jumper | Chain | WDC | Setting with the WDC in slot 3 |
|---|---|---|---|
| E13B | `BAI-`/`BAO-` (bus acknowledge) | uses it (U95, U107) | open, as required |
| E13D | `IEI2`/`IEO2` (VI acknowledge) | uses it (U117) | open, as required |
| E13A, E13C, E13E | `MMAI-`/`MMAO-`, `IEI3`/`IEO3` (NVI), `IEI1`/`IEO1` (NMI) | only passes them through: P1-A4 to B4, A5 to B5, A7 to B7 (measured) | open; the CPU board does not drive these chains. E13E cannot be fitted, its second pin is missing |
| none | `CAI-`/`CAO-` | connected on the board (P1-A2 to P1-B2) | - |

Source of the setting: photo `DSCF0639.JPG` of the machine. Only E12B and E12D are fitted there. They bridge the
empty slot 2; the hardware manual 03-3237-04 (page 3-36) says to remove exactly these two when the Secondary Serial
Board is installed there. **When the WDC is taken out**, E13B and E13D have to be fitted in the same way, or the chains end at
slot 3 and the boards behind it get no bus and no VI interrupt acknowledge. A photo of December 2026 shows both fitted (white
jumpers). They **must be removed before the WDC goes back in**, because they connect its chain inputs with its chain outputs.
The backplane terminates the bus lines with 330/470 ohms (some with 220/330 ohms). Lines that the
WDC does not drive as bus master, such as `N/S-`, `W/LW-` and `AD24-AD31`, are therefore high.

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
nothing ever sets, so other firmware versions probably had these commands.

Codes `00h`, `0ch`, `15h` and `16h` ignore the unit register and use the record of
unit 0. They are rejected while unit 0 is busy. Each unit takes one command at a
time. While a unit waits for a retry, commands for other units are accepted.

The host cannot use this safely. Every write to port `70h` has bit 4 = 1 and so sets the "no
command pending" flip-flop U12A, also the write at the end of a command. A host command that arrives
while the firmware works on another one is therefore lost, unless a retry gives the main loop a
chance to read it first (proven by code and nets, simulated). The host reads `F9h` and cannot
notice it. ZEUS has only one command under way for all units (13).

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

**Clock.** The Z80 clock comes from the bus clock: P1-C27 `BCLK`, U59-13 to U59-7, clock driver
2, U140-6 (proven by nets). In the schematic of the CPU board `BCLK` is 44.44 MHz / 8 = **5.56
MHz** (U85, U98, U96, U109). This fits the 6 MHz type Z80B. The DMA, a 4 MHz type Z80A, gets a clock
of its own: U103B halves `BCLK` to 2.78 MHz and can stop it, among others with `WAIT-`
from P1-B1. The frequency has not been measured; test points are TP1 (CPU), TP2 (DMA).

The CPU firmware supports the value: its delay loop `TEST_DELAY` takes 3087 x 18 = 55,566 clocks
[S2], which is 10.0 ms at 5.56 MHz. The power-up test therefore waits at most 40 s for the WDC,
enough for its start-up delay of 32 s, but not for the 45 s of a 4 MHz clock.

**Wait states.** The jumpers E2-E3 and E42-E43 are set. According to the hardware manual [S5] every
access to EPROM or RAM then gets one wait state. The logic for it is measured (U29, U55, U45,
output U64-8 to `WAIT-` of the Z80, U140-24). All times below include this wait state. A simulation of the net
list gives one wait state only if the clock driver CLKDRV2 inverts, with a non-inverting driver it gives two;
so the driver probably inverts, and the Z80 clock is then in phase with `BCLK` (assumed). Accesses to the DMA (port `00h`) get
three wait states.

One timeout period is 46 x 256 x 255 CPU clocks: 0.54 s at 5.56 MHz.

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

The two CRC words are generated and checked by U56 (9401). Its select inputs are
all low, which selects CRC-16.

24 sectors need 12,528 bytes of the 13,440 bytes per track given for the drive.
The remaining 912 bytes (38 per sector) are gaps and synchronization. The drive has no
sector pulse: the adapter board divides the track into 24 sectors of exactly 560 bytes
(section 9.2).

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
0 and 604 have no defects. On older drives the factory defect list is there, see 9.3.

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
| `C000h`-`FFFFh` | disk serializer, the same word at every address (U65 outputs 6 and 7, U64B). The DMA starts at `C000h` and counts up, to `F0EFh` for a complete track |

The RAM test covers `4000h`-`76AFh`, slightly less than the RAM.

The DMA addresses words: DMA address line A0 drives bus line A1. DMA addresses in
the source are therefore byte addresses divided by two.

## 8. Z80 I/O ports

U44 (74154) decodes A4-A7. "Net" shows what the measured nets prove.

| Port | R/W | Function | Net |
|---|---|---|---|
| `00h` | W | Z80 DMA | U44 /O0 to U139 /CE |
| `10h`-`13h` | W | Z80 CTC channels 0-3 | /O1 to U141 /CE |
| `20h`-`23h` | R/W | Z80 PIO: A data, B data, A control, B control | /O2 to U142 /CE; A0 = B//A, A1 = C//D |
| `30h` | W | host address bits 23-16 | /O3, U133-11, clock of U98; U98 drives P1 `AD16-AD23` |
| `40h` | W | interrupt identifier low byte | U16 |
| `41h` | W | interrupt identifier high byte, requests the interrupt | U17, U126, U125 |
| `50h` | W | bus status and host request, see 8.6: `00h` disk, `88h` host | /O5, U135-8, clocks of U88 and U105A |
| `60h`-`6Fh` | R | host registers | U18, U19 |
| `70h` | W | C/S register | U20, U12 |
| `80h` | R | drive status | U33 |
| `90h` | W | unit, head, strobe/offset | U15 to P2 CB0-CB7 |
| `90h` | R | reads the control bus back; not used by the firmware | U8 |

### 8.1 PIO port A

| Bit | Dir | Function | Evidence |
|---|---|---|---|
| 0 | out | step direction, 1 = towards higher cylinders | proven by code and nets; inverted by U59 to `CWD0-` on P2-A7 |
| 1 | out | step pulse, one per cylinder | proven by code and nets; inverted by U59 to `CWD1-` on P2-B8 |
| 2 | out | 1 = drive the control bus CB0-CB7. Always 1 after the start, 0 only during reset and RAM test. Path: E32, U59, U46, output enables of U15 and U6. U59-14 also drives P2-A6 `DIRECTION-`, low while the controller drives the bus | proven by nets; needs `CYACK-` or `ATTN-` low, and the adapter ties `CYACK-` to GND |
| 3 | out | restore pulse | proven by code and nets; inverted by U59 to `ATTN-` on P2-B9; adapter: `RETURN TO ZERO` |
| 4 | out | start reading; stays high until the DMA has finished | proven: data input of U78-1, clear input of the error flip-flop U66 |
| 5 | out | start writing | proven: data input of U78-2 |
| 6 | in | signal at P2-A9 (`CYACK-`); not used by the firmware; always 0 with the adapter | net |
| 7 | in | CRC error, from U66-9; causes an interrupt | proven |

### 8.2 PIO port B

| Bit | Dir | Function | Evidence |
|---|---|---|---|
| 0 | out | pulse before each restore: resets the write fault of the drive and the sector counter of the adapter | proven by nets: NOR gate U96B to `MASTER_RESET-` on P2-A19; a board reset activates the line too |
| 1-3 | in | not used by the firmware | no connection found |
| 4 | in | 0 = the host has written a command (U12-5) | proven |
| 5 | in | 1 = interrupt request pending (U126-6) | proven |
| 6 | in | bit 6 of the last host write to `8010h` (U21-9); cleared by a C/S write; not used by the firmware | proven |
| 7 | in | 1 = `ME-` active on the bus (P1-A12, inverted by U97), the memory error line; not used by the firmware | proven by nets |

### 8.3 CTC

| Channel | Input | Use |
|---|---|---|
| 0 | U7-8: `INDEX-` AND `SECTOR-` | counts sector starts. The adapter sends 23 sector pulses and 1 index pulse per revolution, together 24 |
| 1 | P2-A10 `INDEX-` | index pulse |
| 2 | same as channel 0 | not started |
| 3 | none (measured as unconnected) | timer for timeouts |

### 8.4 Port 80h, drive status

| Bit | P2 pin and handbook name | Meaning in the firmware |
|---|---|---|
| 0 | A15 `UNITACK0-` | 0 = drive ready (Finch `READY`) |
| 1 | B16 `UNITACK1-` | 0 = drive fault (Finch `WRITE FAULT`) |
| 2 | A17 `UNITACK2-` | drive type, low bit (Finch `DRIVE CAPACITY 2^1`, low = 32 MB; pulled up by U24) |
| 3 | B18 `UNITACK3-` | drive type, high bit (Finch `DRIVE CAPACITY 2^0`, also called `TWO DISKS`, low = 24 MB) |
| 4 | B12 `SEEKEND-` | not used; open on the adapter |
| 5 | A13 `DRIVEFAULT-` | not used; open on the adapter |
| 6 | B14 `ATTACK` | not used; open on the adapter |
| 7 | input of U33 measured as unconnected | not used |

### 8.5 Port 90h, drive selection

| Bits | P2 signals | Meaning |
|---|---|---|
| 0-1 | CB0, CB1 | unit. Gated by U7 with jumpers E28 and E31 |
| 2-4 | CB2-CB4 | head |
| 5-6 | CB5, CB6 | bit 5 = early data strobe, bit 6 = late data strobe (adapter) |
| 7 | CB7 | always 0; open on the adapter |

### 8.6 Port 50h, bus status and host request

Proven by nets. U88 (74LS374) holds the value and drives the bus while the controller is
bus master; the lines agree with the schematic of the CPU board.

| Bit | Goes to | Meaning |
|---|---|---|
| 0-3 | P1 `S0-S3` (A11, B11, A10, B10) | bus status of the transfer |
| 4 | P1 `S4` (C10) | not used, 0 |
| 5 | P1 `B/W-` (B9) | 0 = word |
| 6 | - | output of U88 unconnected |
| 7 | U105A | 1 = request the ZBI for the DMA; output of U88 unconnected |

`88h` is therefore status `1000b`, which the Z8000 defines as a data memory access, plus the bus request.
`00h` removes the request; the DMA then works with the disk registers.

## 9. Drive interface

The chain is: WDC (P2) - cable - Finch adapter board (J1) - drive command cable (J2, 50
pins) and drive data cable (J3, 20 pins) - CDC Finch.

The handbook gives the P2 pins the names of a different interface: commands and status
words travel over the control bus with the handshake `ATTN-`, `ATTACK`, `CYACK-`. **This
firmware and the adapter do not use that protocol.** The pins carry plain step, direction
and status lines instead. The handbook says that the controller handles "CDC or Finch"
drives, so the protocol probably belongs to the other CDC drives (assumed).

The WDC board supports BASF and IMI drives by jumpers (E26-E40) and is set to BASF. In
this setting the unit bits are always passed on; in the IMI setting they are masked
while reading or writing (nets E27, E30).

### 9.1 P2 pins and what they really do

J1 on the adapter has the same signals as P2: J1 pin 2n is P2-An, J1 pin 2n-1 is P2-Bn.
All pins with a known net on both boards agree. "Drive" names the signal at the Finch.

| P2 | J1 | Handbook name | Firmware | Drive (adapter) |
|---|---|---|---|---|
| A1, B2 | 2, 3 | `CB0`, `CB1` | port `90h` bits 0-1 | `DRIVE SELECT 1-4`, decoded by U4 |
| A2, A3 | 4, 6 | `CB2`, `CB3` | port `90h` bits 2-3 | `HEAD SELECT 2^0`, `2^1` |
| B4 | 7 | `CB4` | port `90h` bit 4 | reserved line 1 (J2-2) |
| A4 | 8 | `CB5` | port `90h` bit 5 | `EARLY DATA STROBE` |
| A5 | 10 | `CB6` | port `90h` bit 6 | `LATE DATA STROBE` |
| B6 | 11 | `CB7` | port `90h` bit 7 | open |
| A6 | 12 | `DIRECTION-` | PIO PA2, driver U59-14 | open |
| A7 | 14 | `CWD0-` | PIO PA0, driver U59-18 | `DIRECTION` (measured, 9.4) |
| B8 | 15 | `CWD1-` | PIO PA1, driver U59-16 | `STEP` (measured, 9.4) |
| B9 | 17 | `ATTN-` | PIO PA3, driver U59-12 | `RETURN TO ZERO` |
| A9 | 18 | `CYACK-` | PIO PA6 | tied to GND |
| A10 | 20 | `INDEX-` | CTC channel 1 | index pulse from U7 |
| B11 | 21 | `SECTOR-` | CTC channel 0 | sector pulse from U7 |
| B12 | 23 | `SEEKEND-` | port `80h` bit 4 | open |
| A12, B13 | 24, 25 | `WRITE-CLK-`, `WRITE-CLK` | - | `WRITE CLOCK` pair |
| A13 | 26 | `DRIVEFAULT-` | port `80h` bit 5 | open |
| B14 | 27 | `ATTACK` | port `80h` bit 6 | open |
| A14, B15 | 28, 29 | `SYSTEMCLK`, `SYSTEMCLK-` | - | `SERVO/READ CLOCK` pair |
| A15 | 30 | `UNITACK0-` | port `80h` bit 0 | `READY` |
| B16 | 31 | `UNITACK1-` | port `80h` bit 1 | `WRITE FAULT` |
| A16, B17 | 32, 33 | `BI-DATA-`, `BI-DATA` | - | `WRITE DATA` or `READ DATA` pair |
| A17 | 34 | `UNITACK2-` | port `80h` bit 2 | `DRIVE CAPACITY 2^1` (J2-12) |
| B18 | 35 | `UNITACK3-` | port `80h` bit 3 | `DRIVE CAPACITY 2^0`, `TWO DISKS` (J2-10) |
| A18, B19 | 36, 37 | `READ-ENABLE-`, `READ-ENABLE` | - | `READ ENABLE` |
| A19 | 38 | `MASTER_RESET-` | PIO PB0, driver U96-4 | `FAULT RESET`, sector counter reset |
| B20, A20 | 39, 40 | `WRITE_ENABLE-`, `WRITE_ENABLE` | - | `WRITE ENABLE`, gated |

GND: J1 pins 1, 5, 9, 13, 16, 19, 22, that is P2-B1, B3, B5, B7, A8, B10, A11.

### 9.2 The adapter board

`CircuitDiagrams/FINCH_Adapter_Board`, marked ZILOG INC. 1982, 10-0265-01 REV A. The
board has only TTL and line drivers, no processor and no PROM.

**Selection.** U4 (74LS138) decodes the unit bits. All four outputs go to the drive
cable through U1. The DIP switch SW1 connects one of them to `DRIVE_SELECT` of this
board. `DRIVE_SELECT` enables the index and sector outputs (U7) and the data drivers
(U14, U18), so several boards can share the cable to the WDC.

**Sector pulses.** The drive supplies an index pulse and 13,440 byte clocks per
revolution, but no sector pulses. The adapter makes them:

1. U10, U11, U12 (74LS163) are a 12-bit counter, clocked by the byte clock and loaded with
   `DD0h`. It overflows after 4096 - 3536 = **560 byte clocks**. 13,440 / 560 = 24.
2. Each overflow gives a sector pulse (U6B). U20 and U19 count them, starting at `E9h`,
   and end after 23 pulses.
3. The 23rd pulse clears U10-U12 instead of loading them, so no pulse is made at the
   place of the index. The index pulse itself starts sector 0 and loads all counters.

The WDC combines both lines (U7-8) and sees 24 equal intervals. The pulses are one half
of a byte clock wide, about 0.6 us; the handbook gives 2.5 us for its interface.

**Write protection until synchronized.** `WRITE ENABLE` reaches the drive only if
`DRIVE_SELECT` is active and flip-flop U5B is set. `MASTER_RESET-` clears U5B, and only a
complete count of 23 sector pulses sets it again. After each restore the drive is
therefore write-protected until the sector counter is synchronized, for up to about two
revolutions.

**Clock and data.** U13, U16, U17 (75107) and U14, U18 (75110) pass the differential
pairs on. `BI-DATA` is one bidirectional pair on the WDC side: U14 sends the read data
only while `READ ENABLE` is active. On the drive side there are two separate pairs. The
write clock is the servo clock, sent back by the WDC. RN3 (82 ohms to GND) terminates the
pairs from the WDC, RN2 (56 ohms) those from the drive.

**Other lines.** `STEP`, `DIRECTION`, `RETURN TO ZERO` and `FAULT RESET` pass through
non-inverting 7417 drivers; they are active low on both cables. Head and strobe bits pass
through inverting 7416 drivers; they are active high on CB2-CB6. Ready, fault and type
lines go directly from J2 to J1 without any gate.

**Wire.** The original has a hand wire from U14-10 to U15-10 (`DRIVE_SELECT` for the
write gate). In the redrawn board it is a track.

**Power.** J5 is the supply input, J4 goes to the drive.

| Connector | Pins |
|---|---|
| J5 (10 pins) | 1 = +24 V, 2 = 24 V GND, 3, 6, 8 = GND, 7 = -5 V, 9, 10 = +5 V, 4, 5 open |
| J4 (7 pins) | 1 = -5 V, 2 = +5 V, 3, 7 = GND, 4 = +24 V, 5 = key, 6 = 24 V GND |

**Drive connectors.** All odd pins of J2 are GND.

| J2 pin | Signal | J2 pin | Signal |
|---|---|---|---|
| 2 | reserved 1 (CB4) | 24 | `BYTE CLOCK`, not used |
| 4 | `READ ENABLE` | 26, 28, 30, 32 | `DRIVE SELECT 1-4` |
| 6 | `FAULT RESET` | 34 | `DIRECTION` (9.4) |
| 8 | `HEAD SELECT 2^1` | 36 | `STEP` (9.4) |
| 10 | `TWO DISKS` | 40 | `WRITE ENABLE` |
| 12 | `DRIVE CAPACITY 2^1` (reserved 2) | 48 | `WRITE FAULT` |
| 14 | `HEAD SELECT 2^0` | 16, 38, 42, 44, 46, 50 | open |
| 18 | `RETURN TO ZERO` | 20 | `INDEX`, not used |
| 22 | `READY` | | |

| J3 pin | Signal | J3 pin | Signal |
|---|---|---|---|
| 1 | `INDEX` | 9, 10 | `WRITE DATA` +, - |
| 3 | `BYTE CLOCK` | 12, 13 | `WRITE CLOCK` +, - |
| 5 | `EARLY DATA STROBE` | 15, 16 | `SERVO/READ CLOCK` +, - |
| 6 | `LATE DATA STROBE` | 18, 19 | `READ DATA` +, - |
| 7 | `UNIT SELECTED`, not used | 2, 4, 8, 11, 14, 17, 20 | GND |

### 9.3 The CDC Finch drive

From the product specification of the model 9410-3F of March 1982 [S25], the version with the interface used here. Its
predecessor for the 9410-1F [S19] and the brochure [S24] have the same values:

| Item | Value |
|---|---|
| models | 8 MB (1 disk, 1 head), 24 MB (2 disks, 3 heads; 9410-24) and, only in [S25], 32 MB (3 disks, 4 heads), unformatted |
| tracks per surface | 605: 596 primary, 2 good spares, up to 7 with defects |
| track | 13,440 bytes, 13,440 byte clocks per revolution |
| speed | 3600 r/min +-1.5 %, 16.67 ms per revolution |
| data rate | 6.45 Mbit/s, 806 KB/s; NRZ data and clock at the interface, MFM on the disk |
| actuator | rotary voice coil, not a stepper motor |
| seek | 10 ms for one track, 50 ms average, 100 ms maximum |
| step pulse | at least 0.5 us; 16 us minimum distance, at most 25 us for full speed (nominal 50 kHz +-20 %) |
| direction | stable from 1 us before the first to 1 us after the last step pulse |
| `RETURN TO ZERO` | pulse of 0.5-25 us |
| `FAULT RESET` | pulse of at least 1 us |
| ready after power-on | less than 60 s |
| supply | +5 V 1.5 A, -5.2 V 2.4 A, +24 V 3.3 A (4.5 A peak), worst case |

- **Step mode** is "semibuffered": the heads start with the first pulse, further pulses
  may come faster than the heads move. `READY` goes away within 100 us after the first
  pulse and returns at the end of the seek. No step pulse may be sent while `READY` is
  inactive.
- **Seek check** is the task of the controller. The drive only guarantees that the heads
  are on some track.
- **`READY`** means: up to speed, on cylinder, no seek, no write fault.
- **`WRITE FAULT`** is stored until `FAULT RESET` or power-off. Causes: `WRITE ENABLE`
  without write current or data, while not ready, together with `READ ENABLE`, or with an
  invalid head (head 3 exists only in the 32 MB drive).
- **Timing** in servo clocks (155 ns): `READ ENABLE` 80 +-4 after the sector pulse; read
  data valid within 88 after a field of 11 zero bytes; at least 5 between `READ ENABLE` off
  and `WRITE ENABLE` on; write clock 2.5 before `WRITE ENABLE`. In time: 10 us between
  `WRITE ENABLE` off and `READ ENABLE` on; after a head change 15 us before reading and
  5 us before writing.
- **Read recovery** as recommended: 10 retries, return to zero, seek, 10 more retries.
  The strobe lines shift the sampling point for marginal data.
- **Levels**: single lines are active low (true below 0.4 V), 220/330 ohm terminators.
  Differential pairs use 75110A drivers and 75107A receivers. Cables up to 6.1 m.
- **Factory defect list**: head 0, sector 0 of **track 604** according to [S25]; the older [S19] says track 0. So the
  place depends on the age of the drive. Data: month, day, year, category of
  the disk, then for each defect head (1 byte), track (2), position (1: byte count divided by 64) and type (1: `00`
  correctable, `01` not correctable); filled with `FFh`. The layout is that of [S25]. **The format command of the WDC
  overwrites the list in both places**, because it writes all 605 cylinders.
- **Sector format**: the specification suggests separate address and data areas, each after 11 zero bytes, and
  `READ ENABLE` 80 clocks after the sector pulse. The WDC does it in its own way: one area for both, 12 zero bytes after the
  pulse, and `READ_ENABLE` directly at the pulse. The 98 clocks from the pulse to the mark are 10 more than the 88
  that the drive needs to synchronize; with the suggested delay it would not work. The 2 zero bytes at the end of the sector are the
  "pad" that the drive demands (at least 1 byte).

**Interface version: Dash 3.** The Finch exists with two pin assignments of the command connector. All 19 signal pins
of J2 on the adapter agree with **Dash 3**, described in [S25] and [S24]: for example `READ ENABLE` on 4,
`RETURN TO ZERO` on 18, `DRIVE SELECT` on 26-32, `DIRECTION` on 34 and `STEP` on 36. The older specification [S19]
describes Dash 1, with the same signals on other pins. The data connector is the same in both, except for the name
of pin 7: `UNIT SELECTED` in Dash 1, `UNIT READY` in Dash 3; the adapter does not use it.

The specification of 1982 names two more lines:

- **Drive capacity**, J2-12 and J2-10. The brochure of 1981 still calls them "reserved" and `TWO DISKS`. (Section 14.3 of
  the specification still lists pin 12 as reserved, apparently an oversight.) The lines are active low, so a
  1 in the table of the specification is a 0 at port `80h`:

| Drive | J2-12, J2-10 (1 = low) | Type at port `80h` | Heads assumed by the WDC | |
|---|---|---|---|---|
| 8 MB | 0, 0 | 3 | 5 | wrong, the drive has 1 |
| 24 MB | 0, 1 | 1 | 3 | correct |
| 32 MB | 1, 0 | 2 | 4 | correct |

- **`CYLINDER 000`**, J2-42: the heads are on cylinder 0; "first quarter 82 production availability". This explains the hand wire
  at J2-42 (below) and the track 0 output of the drive firmware. The adapter does not use the line.

**What is known of the drive electronics** [S20]. The schematic is only a beginning, made
in 2016 in an old KiCad format; the photos show the component sides only.

| Item | Finding |
|---|---|
| main board | marked about `77733951 F` by hand, chip date codes up to 1983 |
| motor board | marked `77652301 E`, date codes up to 1983 |
| command connector | gold-plated card edge with 50 contacts, marked `02` and `50` at the ends of the component side: this side has the even pins, the signals |
| data connector | 20-pin header |
| processor | U30, 8749 microcontroller with internal EPROM, 10 MHz crystal; receives the motor speed signal |
| unit selection | 2 x 5 pin jumper block for `DRIVE SELECT 1-4` |
| index | from a hybrid module (77666001) through an MC10125 (ECL to TTL). `INDEX` in the data cable is always active, `INDEX` in the command cable only while the drive is selected, as in the specification |
| motor speed signal | light barrier on the motor board, 4 pulses per revolution |
| hand wires | several white wires on both boards, one of them at the 21st card edge contact, J2-42 = `CYLINDER 000`, which is open on the adapter |

**Firmware of the drive** [S21]. 2 KB, MCS-48 code of the 8749 at U30. The commented source
is [../FINCH/firmware.asm](../FINCH/firmware.asm). The image is good:
the checksum that the program itself forms over each of its 8 pages is right for all of
them. Read from the code; the names of the port pins follow from their use.

| Function | Finding |
|---|---|
| step pulses | counted in hardware by the timer/counter (input T1), so 50 kHz is no problem. This is the commanded position |
| track crossings | counted by the external interrupt. This is the real position |
| seek | starts when both counters differ; speed from a table at `300h`-`380h` by the remaining distance, output on P1 (to the DAC U35) |
| limits | tracks 0 to 604 (`25Ch`). A step beyond a limit does not just stop there: **the drive returns to track 0** |
| inputs on the data bus | bit 7 direction (1 = higher), bit 6 return to zero, bit 5 test mode, bit 4 motor speed signal, bits 1-3 servo status |
| P2 bit 0 | 0 = idle on track, 1 = seek or error; one of the conditions for `READY` (measured, see below) |
| P2 bit 1 | 1 = on track 0 |
| spindle speed | measured over one revolution, 8 edges; good from about 3520 to 3690 r/min. Before the heads move it waits without a time limit |
| power-up | self test, spindle speed, search for track 0, then a calibration of the seek speed over the whole disk in both directions |
| errors | the drive looks for track 0, calibrates again and returns to the old track. If that fails, the program restarts with the self test |
| fatal error | after 256 errors in a row during power-up the program stays in an endless loop with the outputs off, until power-off |
| test mode | bus bit 5 is read at the end of each power-up or error recovery. While it is low, the drive seeks between tracks 0 and 604 all the time |

**How the drive makes `READY`.** Continuity measured on 2026-12-22; the gate functions follow
from the IC types read on the photo (U24 74LS04, U44 74LS00, U43 74LS08, U59 7438):

```
idle  = U30-21 (P2 bit 0) low, inverted by U24-11/10 -> U44-12
A     = U44-12 AND U44-13 (from U32-11)              -> U44-11, U44-9+10, U44-8
B     = A AND U43-9 (from U46-8)                     -> U43-10, U43-8
READY = B (U59-4) AND U59-5                          -> U59-6 -> J2-22, active low
```

- `READY` needs the idle processor **and** high levels at U44-13 and U43-9.
- U44-13 comes from U32-11 (74LS03): low when U32-12 and U32-13 are both high. Their
  sources are not known.
- U43-9 comes from U46-8, the inverted output of a flip-flop (74LS74). Its clock U46-11
  comes from U49-13 (type of U49 not readable). On the photo the data input seems to be tied
  to +5 V and the clear input U46-13 to come from U43-3. It is probably the memory for the
  write fault (assumed). U43-1 and U43-2 have no direct connection to J2.
- U59-5 is probably the drive selection. It is connected to U59-10 (seen on the photo) and
  U53-2.
- U43-8 also goes to U59-1 and U59-2, a second driver without the selection. The
  destination of its output U59-3 is unknown.
- Step gate: U56-11 = U53-1 (74LS02), also connected to U56-6. A high level at U53-2 or U53-3
  releases the step pulses. If U53-2 is the selection, a selected drive accepts step
  pulses even while it is not ready.

- Outside a seek the program polls the step counter about every 57 us, with short gaps
  between two rounds. P2 bit 0 therefore changes only up to nearly 100 us after a step pulse,
  which agrees with the specification.
- If a drive never becomes ready, the program is usually still in its self test, waits for
  the right spindle speed or repeats the power-up sequence. A restore or a new start of the
  WDC does not help then, because the drive reads commands only when idle.
- Step pulses that arrive during a return to zero are lost.

### 9.4 Cross-checks of adapter, firmware and drive

| Check | Result |
|---|---|
| sector length | counter strapping gives 560 bytes, 24 per revolution without a remainder; the firmware uses 24 sectors with 522 bytes |
| number of pulses | 23 sector pulses + 1 index = 24 counts at the CTC |
| cylinders | 605 in the specification, the drive firmware and the WDC firmware |
| drive type | the capacity lines give 3 heads for the 24 MB and 4 heads for the 32 MB drive, both correct (9.3) |
| `CYACK-` at GND | needed by the WDC: together with PA2 it enables the bus drivers U15 and U6 |
| step rate | the loop in `step_heads` takes 78 clocks plus 17 wait states = 95 clocks = 17.1 us at 5.56 MHz (58 kHz), inside 16-25 us. Without the wait states it would be 14.0 us, too fast |
| step pulse, direction | 18 clocks = 3.2 us wide; direction set 41 clocks = 7.4 us before the pulse; both allowed |
| restore pulse | 22 clocks = 4.0 us, inside 0.5-25 us |
| reset pulse | 18 clocks = 3.2 us; covers at least two byte clocks (2.5 us), as the synchronous clear of U19 and U20 needs |
| polarity of the commands | drivers U59 (inverting) and U2, U1 (not inverting) turn a 1 of the PIO into an active low signal. PA0, PA1 and PA3 use U59, PB0 the NOR gate U96B (proven by nets) |
| polarity of the pairs | the A/B inputs and Y/Z outputs of all 75107 and 75110 fit the drive specification |

KiCad 10 finds no ERC error in the adapter schematic and no unconnected pad on the board.
The netlist and the layout agree except for J4-5, the missing key pin.

**`STEP` and `DIRECTION` were swapped in the adapter schematic.** Only the two names were
wrong and are corrected now. The wiring was right, so the board needs no change. Continuity measured on
2026-12-22, on the adapter with a P2 breakout and on the solder side of the drive board:

| P2 | Adapter | Drive | Function |
|---|---|---|---|
| A7 | J1-14, U2-1, U2-2, J2-34 | terminator U60-10, U56-2 and U56-3, U56-1, U48-12 (D) | `DIRECTION` |
| B8 | J1-15, U2-3, U2-4, J2-36 | terminator U60-9, U56-12, U56-13, U48-11 (clock) | `STEP` |

U56 is a 74LS02, U48 a 74LS74 (type hard to read on the photo). Its output U48-9 goes to
U30-19, bit 7 of the data bus, and the drive firmware uses this bit as the step direction.
The drive therefore stores the direction with every step pulse. The other input of the
step gate, U56-11, can block the step pulses (9.3). The polarity fits
too: low on J2-34 gives 1 on bit 7 = towards higher tracks.

### 9.5 WDC side of the data path

Proven by nets unless stated otherwise.

- **Clock:** `SYSTEMCLK` pair, receiver U48, `DRIVE CLOCK` (U48-4, TP3). It clocks the counters
  and shift registers and goes back to the drive through U49 as `WRITE-CLK`.
- **Read:** receiver U48-9, shift registers U43 and U53 (16 bits), latches U50 and U51, DMA. U52
  compares the bits in U53 with the header mark.
- **Write:** latches U60 and U61, shift registers U62 and U63, U57A, driver U49. Between
  U57A and U49 one flip-flop of U47 can be inserted: jumper E38-E40 with, E39-E40 without
  this delay of one clock.
- **CRC:** U56 gets the read data through U94D while reading and the write data through U86D
  while writing; U57D combines both. Its output replaces the write data at the CRC word (U67A).
  Its error output goes to flip-flop U66B, which is PIO PA7.
- **`BI-DATA`:** the output pair of driver U49 (pins 8, 9) and the input pair of receiver U48 are
  connected, and go to P2-B17 (`BI-DATA`, U49-8) and P2-A16 (`BI-DATA-`, U49-9). `WRITE-CLK` is U49-13 to
  P2-B13 (measured).
- **Missing mark:** if the mark is not found within 8 words (E36-E37, BASF) or 16 words (E35-E37, IMI), U66A
  starts the word transfer anyway. The transfer ends, and the firmware finds a wrong header.
- U40 drives `READ_ENABLE` and `WRITE_ENABLE` from the flip-flops U78A and U78B. The same
  flip-flops switch the LEDs: DS1 (`READ`) lights while reading, DS2 while writing.

## 10. Sequencer PROMs U22 and U31

Both are 512 x 4 bit PROMs. Counters U32, U23 and U14 supply the address, which is
the word number within the current sector. The chip select of U22 is the inverted
output of the read flip-flop U78-1, the one of U31 that of the write flip-flop U78-2.
**U22 is therefore the read sequencer and U31 the write sequencer** (proven). `notes.txt` lists a
third socket (`u23.bin`) that is empty.

U22, read:

| Words | O3 O2 O1 O0 | Phase |
|---|---|---|
| `000`-`003` | 1 0 1 1 | 4 header words |
| `004` | 1 0 0 1 | check the header CRC; first data word |
| `005`-`103` | 1 0 1 1 | data words |
| `104` | 1 1 1 1 | data CRC word |
| `105` | 1 1 0 1 | check the data CRC |
| `106`-`1FF` | 1 1 1 0 | end of the sector |

| Output | Function | Evidence |
|---|---|---|
| O0 | 1 = sector is being read; 0 clears the read flip-flop through U86-8 | proven |
| O1 | 0 = clock the CRC result into the error flip-flop U66-9 (through U96-10) | net and data |
| O2 | 1 = all 261 words, including the data CRC, have been passed on: no more word requests to the DMA, through U85-10 and U87 | net; simulation: last request at the start of word `104` |
| O3 | not connected | proven |

U31, write:

| Words | O3 O2 O1 O0 | Phase |
|---|---|---|
| `000`-`004` | 1 1 0 0 | gap, zeros |
| `005` | 1 1 0 1 | last gap word |
| `006`-`008` | 1 0 1 1 | header words 1-3 |
| `009` | 1 1 1 1 | header word 4: CRC |
| `00A`-`109` | 1 0 1 1 | 256 data words |
| `10A` | 1 1 1 0 | word 261: data CRC |
| `10B` | 1 1 0 0 | zeros |
| `10C`-`1F9` | 0 1 0 0 | end |
| `1FA`-`1FF` | 0 0 0 0 | - |

| Output | Function | Evidence |
|---|---|---|
| O0 | request the next word from the DMA, one word ahead, through U86-1, U85A and U77B to the DMA `RDY` input | proven |
| O1 | 0 = clear the shift registers U62 and U63, zeros are written | proven |
| O2 | 1 = send the CRC instead of data, through U21-5 and U124 to CWE of U56 | net and data |
| O3 | 0 = clear the write flip-flop U78-2, end of writing | proven |

The active phase covers 261 words in both PROMs, exactly the raw sector of the
firmware. In a transfer of several sectors the start line (PA4 or PA5) stays high
because the DMA holds the bus; each sector pulse starts the sequencer again.

## 11. Host DMA

- Two steps per transfer: port `50h` sets the bus status and requests the bus (8.6), `30h`
  holds host address bits 23-16.
- `R/W-` on the bus follows the write strobe of the DMA (U94A, then U69-14).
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

## 12. CPU firmware

`READ_DISK` selects the controller by `DEVICE_CODE`: 1 = SMC, 2 = MDC, 3 = WDC [S1].
Accesses to `80F0h` belong to the MDC, not to the WDC.

### 12.1 Boot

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

### 12.2 Power-up test

`WDC_TEST_ENTRY` [S2]:

| Step | Error |
|---|---|
| write `A5h` to `8001h` and read it back | `1000h`: no WDC, only if it is the boot device |
| bits 0 and 1 of the C/S register both set | `1001h`: self test error |
| command `04h` for unit 0, wait for bit 7 and bit 3 | `1002h`: timeout, rejected or error |

It polls the status up to 4000 times, 10 ms apart (40 s). If the restore fails, it sends command `03h`
with host address `008000h`, reads the reply from *memory* at `8000h`, `8001h`, `8004h`
and `8005h` and prints it. These are status bytes 0, 1, 4 and 5, so the third and
fourth error parameter are the operation error and the media error. (The source
comments there call these addresses WDC registers, which is misleading: the
instructions are memory loads.)

### 12.3 Signal captures

The captures [S12-S14] were taken without a drive. They show byte accesses with bus
status 2 (I/O), the `A5h` probe, then `F1h` and later `FDh` followed by `F1h`. This is
the expected sequence: accepted, restore times out, "ended with error", next command
accepted. They contain no address lines and no DMA cycles.

## 13. ZEUS driver

`zd` [S8-S11] uses the same base `8000h`, stored in `_zdioaddr`.

- `zdopen` sends command `16h`; the 6-byte records are the Read Extended ID reply.
- `zdstart` computes cylinder, head and sector like the CPU firmware and sends `21h`
  (read) or `22h` (write).
- `zdint` receives the interrupt identifier and tests bit 8, the "unrecoverable
  error" bit of the ending status.
- On an error it reads the detailed status. If the map error bit is set in byte 5, it
  sends command `13h` (rebuild defect table) by itself, reads the status again and
  prints a message if the bad disk bit is set. It then sends a restore (`04h`) and
  repeats the request, up to 4 times.
- `zdint` ends with a write of 0 to `8010h`, see 2.2.
- `polled_command` waits for bits 7, 1 and 3 like the CPU firmware.

This confirms the meaning of the ending status and of the media error bits. SADIE uses
the same tests: bit 0 = hard error, bit 2 = soft error, bit 3 = invalid command.

## 14. Building an emulator

- Registers must be readable and writable. The CPU test writes `A5h` to the unit
  register.
- A write to register 0 clears bit 7. Then show `F1h`, and `F9h` or `FDh` at the end, or
  `FAh` for a rejected command.
- The minimum for booting is `16h`, `01h`, `04h` and `03h`; ZEUS also needs `21h`, `22h`
  and interrupts, which it acknowledges with a write of 0 to `8010h`. `12h` and `13h` can simply succeed.
- Answer `16h` with 600 cylinders, 3 heads, 24 sectors, 605 cylinders for unit 0 and
  zeros for the units that do not exist.
- The image needs 43,200 blocks. Headers, defect table and spare cylinders stay
  invisible unless `0bh`, `0fh` or `17h` are to be supported.
- Host memory is accessed by DMA with a 24-bit byte address, one word per cycle. The
  address must carry over the 64 KB boundary.
- The CPU firmware has no timeout: a missing status bit hangs the machine.

### 14.1 Alternative: emulate the drive

Instead of the WDC only the drive can be replaced, at the adapter (J1) or at the drive
connectors (J2, J3). The host side stays original. The emulator then has to supply:

- a continuous 6.45 MHz clock pair, index and either 24 sector pulses (at J1) or the byte
  clock (at J3);
- the raw track of 24 x 560 bytes in step with the clock, NRZ, 806 KB/s;
- `READY`, `WRITE FAULT` and the two type lines (type 1 for 3 heads);
- a step counter for pulses at 50 kHz, with `READY` dropping quickly after the first pulse.

A complete image has 605 x 3 x 13,440 = 24,393,600 bytes.

### 14.2 First hardware idea

Draft, not a finished design. No bus signal goes directly to the microcontroller.

| Qty. | Part | Purpose |
|---|---|---|
| 1 | STM32F407ZG board with microSD socket | controller, SDIO, sector buffer. Check that the socket is wired to the SDIO pins PC8-PC12 and PD2 |
| 1 | connector for the WDC slot | check orientation and pin numbers first |
| 3 or more | SN74LVC8T245 or similar 8-bit transceivers | `BUS_AD[23:0]`, plus channels for the control signals. Signals with different directions must not share a direction pin |
| 1 channel per line | open-drain stage such as SN74LV07A with pull-up | open-collector lines such as the interrupt and bus request. BSS138 modules are too slow for the bus |
| 2 per transceiver | 100 nF X7R | one per supply pin |
| 1 per `/OE` | 10 kOhm pull-up | drivers stay off during reset and power-up |
| optional | 10-47 uF per rail, 22-47 Ohm series resistors | only if measurements show the need |

Start with register access and status polling, then command `16h`, then `01h`. Capture
`/BUSREQ`, `/BUSACK`, address/data, `/AS`, `/DS`, `R//W`, `B//W` and `/WAIT`. The original
board without a drive already shows real DMA cycles: `03h`, `15h` and `16h` send data
to host memory without touching the disk contents. If the microcontroller misses the
bus timing, add an address latch or a small CPLD. Do not feed the board from USB and
from the bus at the same time.

## 15. Firmware oddities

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
  firmware really needs up to nearly 100 us (section 9.3), unless hardware in the drive
  drops `READY` earlier.
- The start-up delay is fixed: 60 periods, about 32 s at 5.56 MHz. The drive may need up to 60 s.
- The 8 MB Finch with 1 head reports type 3, for which the firmware assumes 5 heads (9.3). It expects 1 head as type 0,
  which no Finch reports.
- Several pieces of code are never reached, among them a second write path, a compare
  loop and a delay loop. They are marked in the source.

## 16. Open questions and useful measurements

The nets that the firmware predicted here have all been measured and agree; the results are in
sections 2.2, 8 and 9. Still useful:

| Measure | Expected | Settles |
|---|---|---|
| frequency at TP1 (CPU) and TP2 (DMA), board in the running system | 5.56 MHz and 2.78 MHz | timeouts, step rate |
| pulse distance at P2-B8 during a long seek | 17.1 us | clock and wait states together |
| phase of TP1 against U59-7 (scope) | inverted | whether the clock drivers invert (section 5) |

Other open points:

- What do U46 and U32 in the drive add to `READY` (9.3)? If one of them reacts to the step
  pulse, `READY` drops at once and not only when the drive processor sees the step. This only
  matters if seeks fail; a scope on J2-36 and J2-22 answers it faster than more tracing.
- Does the line J2-2 (CB4) do anything in the drive? The specification says "reserved" and asks to leave it open or
  inactive.
- Purpose of the 10-byte copy in `cmd_format_read` and of `bump_request_cylinder`.
- Do other firmware revisions exist? SADIE also supports a controller that keeps a map
  of defective *cylinders* instead of sectors, and four commands that are missing here.

## 17. References

| ID | Source |
|---|---|
| S1 | `firmware/CPU/1.2/p.disk.s`, CPU disk firmware |
| S2 | `firmware/CPU/1.2/p.testothr.s`, CPU controller tests |
| S3 | `firmware/CPU/1.2/p.testram.s`, test sequence and boot device |
| S4 | `firmware/WDC/firmware.asm`, `firmware.bin`, `u22.bin`, `u31.bin` |
| S5 | `AI/ocr/03_3237_04__4_5_2_Winchester_Disk_Controller.txt`, hardware reference manual, section 4.5.2 |
| S6 | `AI/ocr/03_3237_04__Appendix_B.txt`, WDC commands |
| S7 | `AI/ocr/03-3198-01__Appendix_E_SADIE_WDC_TEST_DESCRIPTIONS.txt`, SADIE tests |
| S8 | `ZEUS/usr/sys/dev/zd.4` |
| S9 | `ZEUS/usr/sys/dev/zd.asm` |
| S10 | `ZEUS/usr/sys/dev/zd.nm` |
| S11 | `ZEUS/usr/sys/conf/conf2.icp.o`, `conf2.nicp.o`; `_zdioaddr` = `8000h` |
| S12-S14 | `SignalCaptures/CPU_1.2_WDC_TEST_ENTRY_Part01.csv` to `Part03.csv` |
| S15 | `AI/ocr/03_3246_04__page_3_13.txt`, ZEUS administration manual, disk table |
| S16 | Z8000 CPU technical manual, `https://bitsavers.org/components/zilog/z8000/Z8000_CPU_Technical_Manual_Jan83.pdf` |
| S17 | SADIE 3.5 tape, standalone programs WDCFMT, WDCMEDIA, WDCTEST, WDCMON, WDCCRC (tests 12-16); disassembled with load address `9000h` |
| S18 | `CircuitDiagrams/FINCH_Adapter_Board`, KiCad schematic and layout, traced from the original Zilog board |
| S19 | Control Data (Magnetic Peripherals), Product Specification Finch Disk Drive Model 9410-1F, 77653331 rev. A, October 1980, [PDF at bitsavers](https://bitsavers.org/pdf/cdc/discs/finch/7765331A_9410-1F_Finch_Product_Specification_Oct80.pdf). Describes the Dash 1 interface |
| S20 | `CircuitDiagrams/FINCH_Harddisk`, partial schematic and photos of the main board and the motor board of the drive |
| S21 | `firmware/FINCH/firmware.bin` and `firmware.asm`, firmware of the drive; original file `FINCH_9410_77667595.rom` from `http://www.pofo.de/S8000/misc/EPROM/CDC_FINCH/`, SHA-1 `8e1d0a07434d1c03658188bd7fea5bc02d332c2d` |
| S22 | `CircuitDiagrams/S8000_CPU`, schematic and net list `S8000_CPU.net` of the CPU board |
| S23 | `CircuitDiagrams/S8000_Backplane`, schematic of the backplane |
| S24 | Control Data, brochure "9410 Finch Eight-Inch Fixed Disk Drive", 202,531, March 1981, [PDF at bitsavers](https://bitsavers.org/pdf/cdc/discs/brochures/CDC_9410_Finch_Brochure_Mar81.pdf): data of the 9410-8 and 9410-24, pins of the Dash 1 and Dash 3 interface |
| S25 | Control Data (Magnetic Peripherals), Product Specification Finch Disk Drive Model 9410-3F, 77653332 rev. C, March 1982, [PDF at bitsavers](https://bitsavers.org/pdf/cdc/discs/finch/77653332C_Finch_9410-3F_Product_Specification_Mar1982.pdf). **The main source for the drive**: Dash 3 interface; more documents in the [same directory](https://bitsavers.org/pdf/cdc/discs/finch/) |
| nets | `CircuitDiagrams/S8000_WDC/netlist/netze.csv`, `pins.csv`, `pinout.csv` |

## 18. Old and new label names

`S8000_WDC_INTERFACE.md` and older notes use the names of the first disassembly.

| Address | Old name | New name |
|---|---|---|
| `0000h` | `reset_vector` | `reset` |
| `0003h` | `unclassified_boot_bytes` | `firmware_id` |
| `0020h` | `interrupt_vector_table` | `ctc_vectors` |
| `002Ah` | `rom_entry` | `cold_start` |
| `0033h` | `startup_stage_2` | `pio_ready` |
| `003Dh` | `application_entry` | `ram_ok` |
| `0043h` | `main_loop_entry` | `main_loop` |
| `0046h` | `input_wait_loop` | `poll_host` |
| `0055h` | `process_input_event` | `host_command` |
| `0061h` | `scan_input_event` | `fetch_command` |
| `0094h` | `build_input_mask` | `find_record` |
| `00ABh` | `record_input_event` | (removed) |
| `00C4h` | `write_control_9a` | `reject_command` |
| `00C9h` | `initialize_runtime` | `initialize` |
| `00E7h` | `startup_timer_countdown_loop` | `spin_up_period` |
| `00EAh` | `startup_wait_for_timer_tick` | `spin_up_wait` |
| `0156h` | `complete_startup_device_scan` | `startup_done` |
| `0160h` | `service_pending_event` | `run_next_unit` |
| `019Ch` | `invalid_state_fallback` | `reject_request` |
| `01A4h` | `dispatch_device_state` | `state_new_command` |
| `01AAh` | `device_state_dispatch_loop` | `dispatch_command` |
| `01E4h` | `command_05_format_handler` | `cmd_format` |
| `0206h` | `command_11_invalid_handler` | `cmd_11_invalid` |
| `0209h` | `command_10_invalid_handler` | `cmd_10_invalid` |
| `020Ch` | `command_01_readsector_handler` | `cmd_read_sector` |
| `029Eh` | `handle_sector_transfer_progress` | `fail_data` |
| `02C6h` | `complete_device_state` | `fail_data_final` |
| `02DCh` | `command_02_writesector_handler` | `cmd_write_sector` |
| `02FAh` | `setup_write_sector_transfer` | `write_next_run` |
| `0375h` | `command_03_readdetailedstatus_handler` | `cmd_read_status` |
| `03C5h` | `command_04_restore_handler` | `cmd_restore` |
| `03E1h` | `command_00_null_handler` | `cmd_null` |
| `03F8h` | `clear_device_event` | `finish_command` |
| `042Dh` | `transfer_port_data` | `interrupt_host` |
| `047Bh` | `query_channel_state` | `store_media_error` |
| `049Fh` | `status_error_nc` | `fail_timeout` |
| `04A4h` | `status_error_z` | `fail_drive_fault` |
| `04AEh` | `status_error_minus` | `fail_not_found` |
| `04BBh` | `status_error_overflow` | `fail_map_error` |
| `04E5h` | `record_device_operation_status` | `fail_with_restore` |
| `052Ah` | `command_06_seek_handler` | `cmd_seek` |
| `0542h` | `transfer_controller_data` | `select_and_seek` |
| `0552h` | `wdc_load_event_disk_address` | `seek_to_request` |
| `0576h` | `wdc_check_cylinder_limit` | `seek_to_cylinder` |
| `05A2h` | `command_07_setstrobeoffset_handler` | `cmd_set_strobe` |
| `05ABh` | `command_08_invalid_handler` | `cmd_08_invalid` |
| `05AEh` | `command_09_invalid_handler` | `cmd_09_invalid` |
| `05B1h` | `command_0A_invalid_handler` | `cmd_0a_invalid` |
| `05B4h` | `command_0B_formatread_handler` | `cmd_format_read` |
| `0610h` | `command_17_formatverify_handler` | `cmd_format_write` |
| `0692h` | `command_0C_setinterruptaddress_handler` | `cmd_set_int_address` |
| `069Ah` | `command_0D_invalid_handler` | `cmd_0d_invalid` |
| `069Dh` | `command_0E_startup_handler` | `ram_test` |
| `06D5h` | `command_0F_updatecylinder_handler` | `cmd_ce_mode` |
| `06E8h` | `command_14_unknown_handler` | `cmd_exit_ce_mode` |
| `06F3h` | `update_channel_value` | `next_strobe` |
| `06F7h` | `channel_mapping_search_loop` | `next_strobe_search` |
| `0705h` | `channel_mapping_match` | `next_strobe_found` |
| `070Eh` | `command_12_readcontrollerstate_handler` | `cmd_read_defect_table` |
| `073Eh` | `command_13_unitformatverify_handler` | `cmd_rebuild_table` |
| `07D9h` | `finish_unit_format_verify` | `rebuild_done` |
| `0801h` | `command_15_unknown_handler` | `cmd_read_firmware_id` |
| `0835h` | `command_16_readdeviceinfo_handler` | `cmd_read_extended_id` |
| `088Dh` | `state_dispatch_table` | `state_table` |
| `0895h` | `opcode_dispatch_table` | `command_table` |
| `08C5h` | `unclassified_table_data_08c5` | `format_patterns` |
| `08DDh` | `device_action_handler` | `format_drive` |
| `0907h` | `format_track_verification_loop` | `format_cylinder` |
| `0966h` | `wdc_initialize_drive_operation` | `write_defect_table` |
| `09E8h` | `wdc_initialize_device_position` | `load_defect_table` |
| `0A3Bh` | `wdc_get_unit_configuration` | `use_defect_table` |
| `0A64h` | `wdc_select_unit_record` | `clear_defect_list` |
| `0A81h` | `copy_block_from_decrementing_source` | `clear_list_loop` |
| `0A88h` | `wdc_append_sector_address` | `append_skip_entry` |
| `0B20h` | `wdc_verify_format_track` | `write_pattern_cylinder` |
| `0B75h` | `wdc_verify_format_unit` | `mark_defective_sectors` |
| `0BCDh` | `wdc_compare_format_track` | `verify_pattern_cylinder` |
| `0C38h` | `wdc_check_sector_data` | `find_bad_sectors` |
| `0C76h` | `wdc_advance_event_disk_address` | `advance_logical` |
| `0CA8h` | `wdc_advance_scan_disk_address` | `advance_physical` |
| `0CDCh` | `wdc_read_sector_address` | `next_defect` |
| `0D0Ah` | `initialize_io_controller` | `init_ram` |
| `0D10h` | `clear_event_queue_loop` | `clear_records` |
| `0D9Bh` | `io_controller_config_block_1` | `dma_disk_template` |
| `0DC9h` | `io_controller_config_block_2` | `dma_single_template` |
| `0DE4h` | `wdc_build_sector_record` | `build_sectors` |
| `0E03h` | `wdc_copy_sector_data` | `fill_pattern` |
| `0E29h` | `wdc_advance_data_pointer` | `store_byte` |
| `0E2Fh` | `wdc_set_sector_context` | `build_headers` |
| `0E90h` | `wdc_calculate_transfer_size` | `raw_word_count` |
| `0EF7h` | `wdc_validate_request_address` | `check_disk_address` |
| `0F05h` | `wdc_validate_cylinder_range` | `check_cylinder` |
| `0F2Ah` | `wdc_prepare_sector_transfer` | `plan_transfer` |
| `0FCBh` | `wdc_advance_host_transfer` | `advance_request` |
| `104Fh` | `wdc_update_current_sector` | `map_defects` |
| `10B4h` | `wdc_advance_cylinder` | `bump_request_cylinder` |
| `10D4h` | `wdc_build_track_record` | `check_headers` |
| `1134h` | `wdc_find_sector_header` | `check_pattern` |
| `114Fh` | `wdc_compare_sector_header` | `compare_pattern` |
| `116Ch` | `wdc_advance_header_pointer` | `next_byte` |
| `1174h` | `wdc_verify_sector_record` | `collect_defects` |
| `11AAh` | `wdc_select_controller_unit` | `select_unit` |
| `11B3h` | `wdc_wait_for_controller_ready` | `wait_ready` |
| `11D5h` | `wdc_reset_controller_interface` | `restore_drive` |
| `11E5h` | `wdc_load_drive_geometry` | `set_default_geometry` |
| `1227h` | `wdc_wait_controller_event` | `wait_restore` |
| `1236h` | `wdc_check_controller_status` | `check_drive_fault` |
| `1242h` | `wdc_check_device_ready` | `step_heads` |
| `1273h` | `wdc_check_drive_configuration` | `find_sector` |
| `12EAh` | `wdc_apply_head_select_bits` | `select_head_strobe` |
| `12FAh` | `wdc_set_selected_head` | `select_head` |
| `130Bh` | `wdc_configure_controller_write` | `write_disk` |
| `1324h` | `wdc_configure_controller_input` | `read_disk` |
| `1336h` | `wdc_save_device_state` | `collect_drive_status` |
| `134Bh` | `program_io_controller` | `init_dma` |
| `1355h` | `io_controller_otir_payload` | `dma_reset_program` |
| `136Bh` | `configure_io_channel` | `start_dma_to_disk` |
| `137Bh` | `wdc_configure_channel_read` | `start_dma_from_disk` |
| `1388h` | `write_io_channel_configuration` | `load_disk_dma` |
| `139Bh` | `wdc_configure_controller_output` | `send_to_host` |
| `13E3h` | `adjust_dma_transfer_range` | `send_sector_crossing` |
| `13F5h` | `wdc_configure_controller_read` | `fetch_from_host` |
| `142Ah` | `wdc_transfer_dma_window` | `transfer_block` |
| `1437h` | `transfer_dma_to_window_boundary` | `split_block` |
| `1463h` | `wdc_transfer_dma_block` | `transfer_words` |
| `147Eh` | `calculate_dma_transfer_chunk` | `transfer_divide` |
| `14C1h` | `program_dma_transfer_ports` | `transfer_rest` |
| `14E1h` | `wdc_initialize_dma_channel` | `enable_dma` |
| `1535h` | `initialize_timer_counters` | `init_ctc` |
| `154Bh` | `interrupt_handler_1` | `isr_sector_pulse` |
| `156Bh` | `interrupt_handler_2` | `isr_index_pulse` |
| `158Ah` | `interrupt_handler_3` | `isr_ctc2_unused` |
| `1593h` | `interrupt_handler_4` | `isr_timeout_tick` |
| `15ACh` | `wdc_program_dma_count` | `wait_for_sector` |
| `15EBh` | `clear_timer_interrupts` | `start_timeout` |
| `15FCh` | `enable_timer_interrupts` | `stop_timeout` |
| `1603h` | `select_and_jump` | `init_pio` |
| `1623h` | `interrupt_handler_5` | `isr_read_error` |
| `162Dh` | `erased_eprom_fill` | (removed) |

The old record offsets `WDC_EVENT_*` are now `DRV_*`, the old `WDC_STAT_*` values `ERR_*`
and the old `WDC_CMD_FLAG_*` values `CMD_INTERRUPT`, `CMD_NO_RETRY` and `CMD_NO_SEEK`.
Labels of the form `loc_xxxx` were named after their address and are not listed.
