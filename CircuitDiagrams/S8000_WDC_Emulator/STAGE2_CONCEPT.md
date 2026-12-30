# Stage 2: first considerations

A collection, not a design. It answers one question: **what shall stage 2 be able to do that stage 1 cannot?** Stage 2 starts only when stage 1
has passed all its tests ([TODO.md](TODO.md)), so everything here can still change.

Which program uses which port, command and order is listed in [HOST_ACCESS.md](HOST_ACCESS.md).

## 1. Feature list

Status: **decided** = agreed with Oliver, **open** = still to be chosen. Proposals in the chapters are marked as such.

| No. | Feature | Stage 1 | Stage 2 | Status |
|---|---|---|---|---|
| [2](#2-disk-contents-on-an-sd-card) | Disk contents on an SD card | file system in the flash, 16 blocks RAM | the whole disk, readable and writable, images as files | decided |
| [3](#3-interrupts) | Interrupts | none, polling only | as the original; ZEUS needs them | decided |
| [4](#4-smd-controller-large-disks) | SMD controller, for large disks | none | the board is a WDC **or** an SMD controller (or a mini-WDC, 8) | decided |
| [5](#5-wdc-with-more-space) | WDC with more space | unit 0 with 24 MB geometry | up to 4 units, up to 32 MB each | decided |
| [6](#6-processor-and-bus-logic) | Faster processor, 16-bit bus logic | ATmega1284P, 8-bit registers | STM32H743, 17 standard ICs, no dual-port RAM; needed for 2 to 5 | decided |
| [7](#7-configuration) | Configuration | fixed in the firmware | a file on the SD card, no jumpers | decided |
| [8](#8-mini-wdc) | Mini-WDC | none | hardware prepared, firmware after WDC and SMD | decided |

Unchanged from stage 1: complete address decoding, bus master, no pin of the processor directly at the bus, 5 V bus side, and the hardware-free
[firmware/core](firmware/README.md#what-stage-2-has-to-write). The CPU firmware stays 1.2.

## 2. Disk contents on an SD card

- **Images are files in a FAT file system** (decided), so they can be exchanged with a PC.
- One image per drive: a plain sequence of blocks of 512 bytes, block number = (cylinder x heads + head) x sectors + sector. This is what
  `chdman extracthd` writes, so a disk can be prepared and tested in MAME and then copied to the card.
- WDC, unit 0: 600 x 3 x 24 = 43,200 blocks.
- The CPU firmware and the `zd` driver have no timeout. A card may be busy for a long time during a write; that only costs time, but a
  command must always end, with an error if necessary.
- "Done" is reported only when the data is on the card. A buffer that is written later would be faster, but is lost when the power goes off.

- **An image has its full size from the start.** Then the host's writes only change data inside the file, never the FAT or the directory, and a power
  failure cannot damage the file system of the card.
- The place of the file on the card is looked up once at the start and kept as a list of its contiguous pieces. Otherwise every access far
  back in a large file would have to follow the FAT chain.
- **FAT32 limits a file to 4 GB less 1 byte**, that is 8,388,607 blocks. The tested SMD disk of 4,194,304,000 bytes fits; with 8 heads and 32 sectors
  the limit is 32,767 cylinders. Larger images would need exFAT.

Open: which FAT library, and whether exFAT is wanted.

## 3. Interrupts

Stage 1 has no logic for them ([notes there](STAGE1_CONCEPT.md#not-in-stage-1)). Requirements:

- 16-bit identifier in the acknowledge cycle, chain `IEI2`/`IEO2`. E13D has to be opened as soon as the board drives `IEO2`.
- "Requested" and "under service" are two states. **All** ZEUS drivers start the next command before they acknowledge the last interrupt:
  `zd` with a write of 0 to `8010h`, `smd` with a write of `40h` to `7F00h`, `md` with a write of 0 to `80F2h` or `80F4h`.
  The end of the next command must therefore be held back until the acknowledge ([HOST_ACCESS.md](HOST_ACCESS.md#6-the-next-command-comes-before-the-acknowledge)).
- Status and, for SMD, all results in the memory must be complete before the interrupt is requested.
- WDC and SMD never run together, so one interrupt source is enough. Only the identifier and the way of the acknowledge differ (chapter 4).

Logic: [6.2](#62-bus-logic), tasks of the firmware: [6.4](#64-what-the-processor-does-instead-of-ttl-logic). Open: how long the CPU waits for the identifier, and
whether `WAIT-` works in this cycle.

## 4. SMD controller, large disks

### 4.1 Why

A WDC drive has 24 MB, and the `zd` driver ends at 65,536 blocks (32 MB) per unit because of its 16-bit block number. ZEUS has two other drivers:

| | WDC (`zd`) | Mini-WDC (`md`) | SMD (`smd`) |
|---|---|---|---|
| Block number | 16 bits | 32 bits, but 16 bits in the boot code of CPU firmware 1.2 | 32 bits, sent as cylinder, head, sector |
| Limit | 32 MB per unit | large; the boot program in the first 32 MB with firmware 1.2 | about 2 GB per virtual disk, 16 virtual disks per drive, 4 drives |
| CPU firmware 1.2 | boots | boots, old short packet | boots |
| Host interface | 8-bit registers `8000h-8010h` | `80F0h`, `80F2h`, `80F4h`, only written | one 16-bit port `7F00h` |

**Decided: the same board can be a WDC or an SMD controller, one at a time.** SMD comes first for large disks. Both drivers are in the ZEUS kernel and need no change.
No SMD controller is available for comparison: what follows comes from CPU firmware 1.2, the ZEUS driver and the MAME model.

### 4.2 Host interface

One 16-bit port, `7F00h`. Writes:

| Bits | Meaning |
|---|---|
| 8-15 | data for the codes 4 to 7 |
| 7 (`80h`) | initialize the controller |
| 6 (`40h`) | reset "interrupt pending" and "under service" |
| 5 (`20h`) / 4 (`10h`) | disable / enable interrupts |
| 3 (`08h`) | wake up: look for work in the dispatch table |
| 0-2 | 1 = take over the table address, 4/5/6 = its address byte 0/1/2, 7 = interrupt vector |

Reads:

| Bits | Meaning |
|---|---|
| 14-15 | drive |
| 8-13 | ending status |
| 7 | not initialized: table address or vector missing |
| 2 / 1 | interrupt pending / under service |
| 0 | busy |

**Dispatch table**, in the host memory: 4 status words (0 idle, 1 go, 2 busy, 4 done), then 4 packet addresses of 32 bits.

**Packet**, 16 words: command, ending status, soft error bits, drive status, byte count, memory address (high, low), unit, cylinder, head, one word
not used here, sector, offset, 3 spare words.

Flow of a command: the host sets its table entry to 1 and writes "wake up". The controller reads the table and the packet, sets the entry to 2,
moves the data, writes the packet back, sets the entry to 4 and **then** requests the interrupt. Firmware 1.2 does not use the interrupt, it polls bit 2.

The identifier is made of the vector (low byte), the ending status (bits 8-13) and the drive (bits 14-15). ZEUS sets the vector `EAh`, firmware 1.2 `C2h`.

### 4.3 What CPU firmware and ZEUS use

| Command | Used by | Note |
|---|---|---|
| `0Fh` size | both | returns the number of cylinders, heads and sectors; the ZEUS driver asks all 4 units |
| `0Eh` read | both | firmware 512 bytes, ZEUS more, over the end of a track and cylinder |
| `0Ah` write | ZEUS | as read |
| `03h` select | ZEUS boot program | returns the drive status; bit `0100h` << unit must be set |
| `07h` seek, cylinder `FFFFh` = back to 0 | power-up test, if SMD is the boot device | drive status must be: selected (`0100h`), ready (1), on cylinder (2); no seek error (4), fault (8), read only (`10h`) |

These five are enough for the start. Other commands end with status 12 (undefined command). A unit without an image must be reported so that the ZEUS
driver takes it as absent; status 4 (select error) looks right in the driver, not yet tested.

### 4.4 What this means for the board

- Decode `7F00h` instead of `8000h-801Fh`, selected by the processor (chapter 7). The board must not answer at the address that is not selected:
  the CPU firmware takes a read value of `FFFFh` at `7F00h` as "not installed".
- **16 bits in both directions.** Stage 1 stores and drives only `AD0-AD7`.
- Writes need a latch: `DS-` is only 56 to 64 ns low, and `WAIT-` has no effect on I/O ([BUS_REQUIREMENTS.md](BUS_REQUIREMENTS.md)).
- **"Busy" must be set at the very next read**, about 1.6 us after the write. Otherwise the host takes the old "ready" and sends its next byte too early.
- The same holds for `40h`: it must clear "pending" before the next command is polled, or the old end is taken for the new one.
- `40h` and a new command can follow each other directly, without a status read. The latch must not lose the first write: either a small queue, or a
  processor that is certain to be faster than 2.2 us.
- Bus master as for the WDC. `wake up` additionally costs 12 words for the table and 32 for the packet in and out, small against a block.

### 4.5 Drive geometry and size

The size comes from the controller, so any geometry is possible, but not every program accepts it:

| Program | Behaviour |
|---|---|
| `smd` driver | checks every access against the reported size |
| `model` | knows only 64 and 128 MB, otherwise "cannot determine this type of 'smd' drive" |
| `makenewfs` | calls `model` |
| `sarestor` (installation) | stops for other sizes |

**The way around it:** install with 1024 cylinders, 8 heads, 32 sectors (128 MB). Then raise **only the number of cylinders**. With the same heads and
sectors every block keeps its place, so the installed system stays valid. Then:

1. Create the device nodes, for example `/etc/mknod /dev/smd5 b 8 5` and `/etc/mknod /dev/rsmd5 c 2 5`.
2. Add virtual disks with `/etc/wbz`. Root stays at offset 15200, minor 2; swap at minor 1, 3200 blocks.
3. `/etc/mkfs` for each new virtual disk.

All of this can be done once in MAME; the finished image goes to the card.

### 4.6 Test in MAME (2026-12-26)

ZEUS 3.21 unchanged, segment jumper fitted, 32000 x 8 x 32 = 8,192,000 blocks (4 GB). The large disk was tested **with monitor 2.2**.

| Test | Result |
|---|---|
| 128 MB installed, then grown to 4 GB | boots, all file systems without errors |
| `wbz` with two more virtual disks: 4,194,304 blocks (2 GB) and 3,735,552 blocks | good |
| `mkfs` with 2 GB | good, about 10 minutes |
| copy files, unmount, mount again, compare | identical |
| `fsck` with 2 GB | no errors, about 21 minutes |
| raw write near the end of the drive | at the right place in the image |
| raw write beyond the end | rejected with an I/O error |

The times are from a loaded PC and say nothing about the real machine.

- **Smaller file systems are more practical:** `fsck` takes long, and one file system holds at most about 65,500 files.
- `seek=` and `skip=` of `dd` are 16-bit numbers. Larger values go to a wrong place without a message.

**Monitor 1.2** was tested with the 128 MB disk, up to the single-user mode:

- With the segment jumpers its power-up test reports the MMU errors 0305, 0306 and 0308, therefore it does not boot automatically.
  According to schematic and source the test does not know this jumper setting and the real machine should show the same; this is not confirmed yet.
- By hand it boots the segmented ZEUS: `Z S`, then `boot`, then `smd(0,15200)zeus`.

**Not covered:** MAME models the controller at command level. Bus timing, "busy" and the order of quick writes (4.4) are not tested by it.

### 4.7 Open

- Grown disk together with monitor 1.2, and multi-user mode with it.
- Drives above 4 GB. The cylinder number has 16 bits, so 8 x 32 would end near 8 GB; FAT32 ends earlier (chapter 2).
- Extend [s8000sim](s8000sim/README.md) and the [test program](testprogram/README.md) by the SMD port, with `40h` directly followed by a command.

## 5. WDC with more space

**Decided.** Firmware only, no additional hardware, and useful if SMD causes trouble:

- **Units 1 to 3:** the driver handles 4 units. Units that do not exist report a geometry of 0, as in stage 1.
- **Up to 32 MB per unit:** the driver takes heads and sectors from the reply to `16h`. CPU firmware 1.2 always uses 24 sectors per track, so these
  stay. Example: 910 x 3 x 24 = 65,520 blocks. Not tested; whether the installation accepts the size is open.

Together at most 128 MB, but in pieces of 32 MB.

## 6. Processor and bus logic

### 6.1 Processor

**Decided: STM32H743, on the ready-made board WeAct MiniSTM32H743VIT6.** 480 MHz, 5 V supply, 3.3 V signals, SD card socket on the board.

- The card is connected with **SDMMC1, 4 data bits**, not SPI. Planned clock 50 MHz at 3.3 V, without the UHS modes: at most 25 MB/s, less in practice.
  The bus of the S8000 moves about 1.4 MB/s, so the interface is not the limit; the pauses of a card while it writes remain.
- The processor has enough reserve for a FAT file system besides the bus.
- The LVC and LVTH parts of the bus logic do the change between 5 V and 3.3 V ([requirement](BUS_REQUIREMENTS.md#6-logic-levels-between-bus-logic-and-controller), 6.2).

### 6.2 Bus logic

**Decided: 17 standard ICs, no CPLD, no GAL, no FPGA.** All through hole except the five bus drivers, which exist only as SMD: SOIC-20 wide,
1.27 mm pitch, each on an adapter to DIP. Schematic, version 0.2: [S8000_WDC_Emulator_Stage2.pdf](stage2/S8000_WDC_Emulator_Stage2.pdf);
[placement study](stage2/PLACEMENT.pdf) for the Eurocard of stage 1. A variant with two CPLDs was examined and rejected.

| Part | Type | Task |
|---|---|---|
| U1, U2 | **SN74LVTH245ADW** | `AD0-AD15` to and from the internal bus `MAD0-MAD15` |
| U3 | **SN74LVTH244ADW** | control lines as bus master |
| U4, U5 | SN74F521N | compare `A5-A15`, bus status 2 and `S4` = 0 with the selected address |
| U6 | **SN74LVTH374DW** | `AD16-AD23` as bus master |
| U7, U8 | SN74LVC374AN | data of a host write, taken with the falling edge of `DS-` |
| U9 | SN74LVC374AN | taken with the rising edge of `AS-`: `A0-A4`, the two compare results, `CHAIN-` |
| U10 | SN74LVC374AN | `A0-A4` of a host write |
| U11 | **SN74LVTH374DW** | read back of `8001h` |
| U12, U13 | SN74F138N | host read and write; interrupt acknowledge |
| U14, U15, U16 | SN74F08N, SN74F32N, SN74F38N | gates; the F38 drives `BUSREQ-` and `INT2-` with open collector |
| U17 | WeAct MiniSTM32H743VIT6 | processor, SD card |
| U18 | SN74LVC244AN | `ACK-`, `BAI-` and `WAIT-` to the processor, 5 V to 3.3 V |
| Q1 | C945 | `RESET-` to the processor |
| RN1, RN2, RN3, R2 | 8 x 4.7 kohms, 2 times 4 x 470 ohms, 10 kohms | keep the board passive while the processor is in reset or empty; pull-ups of the two inner outputs of U16 |

- **Drivers:** a terminated line needs 13 mA for a low level, about 15 mA with all tolerances, so eight lines need up to 120 mA through one GND pin.
  An LVC part allows 24 mA per output, but **only 100 mA for all together** (absolute maximum). Version 0.1 had LVC parts there. The LVTH parts are
  specified for 64 mA per output, and their data sheet gives no lower limit for the sum. Only they and the F38 (`BUSREQ-`, `INT2-`) drive terminated lines.
- **Levels:** LVC and LVTH parts run at 3.3 V from the processor board and accept 5 V at their inputs, so no level shifters are needed.
- **No 5 V output drives a pin of the processor.** PE7, PE8 and PE9 (`MAD7-MAD9`) do not tolerate 5 V at all, the others only up to 4.0 V while the 3.3 V
  are missing. Therefore U18; the lines from the F38 and Q1 have open collectors with pull-ups to 3.3 V.
- **Power on:** below 1.5 V the outputs of the LVTH parts are off by themselves, above that the pull-ups of the enable lines hold U3 and U6. The enable
  of U1 and U2 comes from a 5 V gate, which is not certain about its input until 3.3 V are nearly there. R2 therefore holds `ADDIR` low: even if they are
  enabled for a moment, they drive towards the processor and not the bus.
- **No register for the status:** the processor holds it on `MAD0-MAD15` all the time, U1 and U2 only pass it on.
- **No register for the identifier:** the processor puts it on `MAD0-MAD15` when the acknowledge begins.
- **No compare register:** the three addresses differ only in `A5-A7`, `A8-A14` and `A15`, and each of these groups is all 0 or all 1. Three pins are enough:

  | Controller | `CMP_A15` | `CMP_A8` | `CMP_A5` | Answers to |
  |---|---|---|---|---|
  | WDC | 1 | 0 | 0 | `8000h-801Fh` |
  | SMD | 0 | 1 | 0 | `7F00h-7F1Fh` |
  | Mini-WDC | 1 | 0 | 1 | `80E0h-80FFh` |

  **Price:** other addresses than these combinations are not possible. SMD and mini-WDC answer in a block of 32 addresses instead of the exact port. The firmware
  drops writes to other ports of the block. Reads cannot be dropped: for the mini-WDC the board drives the bus where the original does not, so the firmware
  shows `FFFFh` there, the value of an empty bus.
- `A0` selects the source of a host read: 0 = status, 1 = read back of `8001h`.

**Checked** (from the net list exported by KiCad): electrical rules without message. For version 0.1, whose logic is unchanged: all 65,536 addresses for all three settings; every bus status with `S4`, read and
write; the interrupt acknowledge with and without `IEI2`. The net lists of 0.1 and 0.2 differ only in U18, R2, C19 and the two gates that became
free (U14D, U15D). This is the static logic only. **Not done:** a simulation with time.

Worst case delays from the data sheets, 3.3 V parts at 85 °C:

| Path | Needed | Available |
|---|---|---|
| address to U9: F521 11 ns, set-up 2 ns | 13 ns | 32 ns |
| hold of the address at U9 | 1.5 ns | 8 ns |
| write: `DS-` low to clock of U7, U8, U10: F138 7.5, F38 13, set-up 2 ns | 23 ns | 64 ns |
| read: `DS-` low to data: F138 9, two F08 13, LVTH245 5.5 ns | 28 ns | 264 ns |

The clock of the write latches comes from an open collector gate with 470 ohms; the data sheet value holds for its test load, the real rise is still to be checked.
An HCT138 as U12 would leave only 7 ns in the write path, therefore the F138.

**Rejected: an FPGA** between bus drivers and processor. It would take over the time critical tasks of 6.4 and save most of the ICs, but the bus drivers stay,
and it adds a second board, a second tool chain and a further language (Oliver: too complicated).

**Possible savings, not used:** without U10 and U11 it would be 15 ICs, but then two more answers depend on the speed of the firmware. 74x652 (driver and register in
one) would save three more ICs, but is discontinued in DIP.

**Limit:** our own [test program](testprogram/README.md) reads back all WDC registers, which no other program does. It sees only `8001h` correctly; this test has to be
changed for stage 2.

### 6.3 Pins of the processor

| Purpose | Signals | Pins |
|---|---|---|
| Internal bus | `MAD0-MAD15` | PE0-PE15 |
| Address of a host write | `WA0-WA4` | PB10-PB14 |
| Inputs | `WRCLK`, `ACK_IN-`, `RST`, `WAIT_IN-`, `BAI_IN-`, `BREQ_IN` | PD0, PD1, PD3, PD5, PD8, PD9 |
| Internal bus control | `MDRV-`, `ADDIR`, `CAPOE-`, `MEN-`, `AD16CK`, `RBCK` | PA0-PA3, PA6, PA15 |
| Bus master | `MAS-`, `MDS-`, `MRW` | PA8, PA9, PA10 |
| Decoder | `DECEN-`, `CMP_A8`, `CMP_A15`, `CMP_A5` | PC0-PC3 |
| Request and interrupt | `REQ`, `OWN`, `INTREQ`, `CHAIN-` | PB5, PB7, PD14, PD15 |
| Trace, LED | `TXD`, `RXD`, `LED` | PC6, PC7, PB8 |

47 pins, plus SD card and USB on the board itself. Signals that belong together are on one port, so one access reads or changes them at the same moment.
`WRCLK`, `ACK-` and `RST` have interrupt lines of their own (EXTI0, 1, 3).

What the processor board itself does with these pins (from its schematic):

- PE2 also goes to a flash chip. **Its select PB6 must be high**, otherwise the chip drives `MAD2`.
- PE3 also drives the blue LED of the board; it will flicker.
- No display and no camera may be plugged in: they use `MAD` pins.
- USB may be connected in the machine: a diode keeps the 5 V of the machine away from the PC. The solder bridge SB6 must stay open.

### 6.4 What the processor does instead of TTL logic

**This is the list the firmware has to fulfil.** In stage 1 or in the original most of it is hardware.

| No. | Task | Trigger | Time limit | If it is too late |
|---|---|---|---|---|
| 1 | Hold the status on `MAD0-MAD15` whenever nothing else is on it | always | see 2 | the host reads a wrong status |
| 2 | Fetch a host write from U7, U8, U10: `MAD` to input, `CAPOE-` low, read, `CAPOE-` high, `MAD` to output again | `WRCLK` rises | 2.2 us until the next write | a register is lost: wrong disk or memory address |
| 3 | New status after a write: "busy" set, or the old end cleared | same | **1.6 us** until the next read, together with 2 | the host takes the old end for the new one |
| 4 | Load a value written to `8001h` into U11 | same | 1.6 us, together with 2 and 3 | "WDC not present" in the power-up test |
| 5 | Put the identifier on `MAD0-MAD15`, and the status back when `ACK-` ends | `ACK-` falls, rises | about 1 us, see below | the CPU jumps to a wrong interrupt routine |
| 6 | "Requested" and "under service": `CHAIN-` low from the request to the acknowledge write, `INTREQ` only until the CPU has taken the interrupt | 5 and 2 | short | chain blocked, or interrupt taken twice |
| 7 | Hold back the end of the next command until the acknowledge write | 2 | - | ZEUS hangs ([HOST_ACCESS.md](HOST_ACCESS.md#6-the-next-command-comes-before-the-acknowledge)) |
| 8 | Drop writes to ports of the block that do not exist | 2 | - | a wrong command is started |
| 9 | Bus request: only while `BUSREQ-` and `BAI-` are high; `OWN` closes the chain before the request | command | none | two masters |
| 10 | Bus master cycle: address, `AD16-23`, `AS-`, `DS-`, `R/W-`, data, with all set-up and hold times | `BAI-` low | at most 92 us per grant | TCC waits too long |
| 11 | Sample `WAIT-` before the end of `DS-` | in every cycle | in the cycle | wrong memory data |
| 12 | Machine reset: release the bus, no request, no interrupt, chain open | `RST` rises | as short as possible | the machine does not start |
| 13 | Select the address and enable the decoder, after everything else is ready | start | before START is pressed | "not installed" |

**Order rules**, because a mistake here lets two outputs work against each other:

- `MAD` is an input **before** `CAPOE-` goes low or `ADDIR` turns the drivers towards the processor, and an output again only after both are back.
- `MEN-` and `MDRV-` go low only with a grant, and are high again before `BUSREQ-` is released.
- The status is back on `MAD` **before** the bus is given back. The CPU can read it with its first cycle.
- After reset `ADDIR` is low (R2). It goes high **before** `MAD` becomes an output for the first time and before the decoder is enabled.
- `CHAIN-` and `INTREQ` change together. U9 takes `CHAIN-` over only at the next `AS-`, so the chain never changes during an acknowledge.

**Identifier:** the Z8001 adds wait states of its own to the acknowledge cycle, from which about 1 us follows at 5.56 MHz. This is calculated from general knowledge of the
processor and **not yet checked** with its data sheet and the CPU board. If the time is too short, two more registers are needed, that is 19 ICs.

### 6.5 Interrupts instead of an operating system

**Yes, interrupt routines are necessary**, for the reason in the table above: while the processor reads the card or the FAT, a host write still has to be fetched
within 1.6 us. **Proposal: interrupts with fixed priorities, but no real-time operating system.**

The interrupt controller of the STM32 does in hardware what is needed here: a more important interrupt breaks into a less important one at once. The task switch of an
operating system would be slower and would not help, because the hard limits are below it anyway. There is also only one slow job, the current command.

| Priority | Routine | Tasks | Duration (goal) |
|---|---|---|---|
| 0, highest | host access: `WRCLK`, `ACK-` | 1 to 8 | below 0.5 us |
| 1 | machine reset: `RST` | 12 | below 1 us, then the main program cleans up |
| 2 | bus master: `BAI-` | 10, 11 | up to 92 us, one block of words per grant |
| 3 | SD card, DMA finished, clock | hand over data | some us |
| none, main program | execute commands, FAT, configuration, trace | 7, 9, 13 | any |

- Priority 0 may break into all others. Host access and bus master do not meet: during a grant the CPU cannot access the board.
- `WRCLK` and `ACK-` have the same priority and cannot break into each other. The CPU does only one of them at a time.
- **Interrupts are never switched off completely.** Where the main program needs protection it blocks only priorities 1 and lower (`BASEPRI`).
- **Only priority 0 changes status, `CHAIN-` and `INTREQ`.** The main program writes the new state into a variable and triggers a software interrupt of the same
  priority. So the end of a command and a host write in the same moment cannot get mixed up.
- The routines of priority 0 and 2 and the interrupt table lie in the ITCM, their data in the DTCM. These memories need no wait states and no cache, so the time is always
  the same. The routines do not use the flash, no library functions and no floating point.
- Libraries for SD card, FAT and USB must not switch interrupts off themselves; this has to be checked for each of them, and changed if necessary.
- A watchdog counter in priority 0 records the longest time between `WRCLK` and the new status. The trace shows it, so a limit that is nearly reached is
  noticed before it fails.

**First test, before anything is soldered:** the processor board alone on the bench. One pin produces the pulses of `WRCLK` and `ACK-`, the routine of priority 0
answers, and a timer measures the longest time while the SD card and FAT run at full load. Goal: below 0.5 us. This decides whether the hardware stays as drawn.

### 6.6 As bus master

- Stage 1 needs about 2.5 us per word, the original 1.44 us. Goal: not slower than the original.
- The limit of 92 us per bus grant stays, also for SMD; otherwise the TCC waits too long.
- The original values of 114 ns for `AS-` and 212 ns for `DS-` are made with a timer or the cycle counter, never with counted instructions.

### 6.7 Open

- Length of the acknowledge cycle (6.4) and measurement of the reaction time (6.5).
- Simulation of the bus logic with time, as in stage 1.
- Load of the 3.3 V regulator on the processor board: a line driven high pulls up to 2 mA through the termination, so 32 lines up to about 60 mA in addition
  to the ICs.
- Height of the plugged adapters and of the processor board in the slot; the SD card and USB face the free side of the board.

## 7. Configuration

**Decided:** a text file on the SD card, no jumpers. New settings can be added later without changing the board. Only a sketch, names are not fixed:

```
controller = smd            # wdc, smd or mdc
unit0 = zeus.img 1024 8 32  # file, cylinders, heads, sectors
unit1 = none
```

Further candidates: write protection per unit, trace on or off, a choice between several sets of images.

What follows from it:

- **The firmware selects the address.** `controller` in the file decides it; the address itself is not a setting, because CPU firmware and ZEUS
  expect fixed ones:

  | `controller` | Address | Access |
  |---|---|---|
  | `wdc` | `8000h-801Fh` | 8 bits, read and write |
  | `smd` | `7F00h` | 16 bits, read and write |
  | `mdc` | `80F0h`, `80F2h`, `80F4h` | 16 bits, write only |

  The comparison itself stays hardware, because a register access cannot be slowed down. The processor selects one of the three addresses with three pins
  ([6.2](#62-bus-logic)). This replaces the compare register that was planned first; it saves two ICs, but allows only these addresses.
  A separate enable line keeps the board silent until the selection is made.
- Until the file has been read the decoder is disabled, held by a resistor as the bus drivers of stage 1, and the
  board is silent.
- **The board must be ready before START is pressed.** The CPU firmware looks for the controllers in its power-up test; one that is not ready then is
  "not installed". Reading the card has to be finished within a few seconds after power on.
- Reset of the machine: whether the file is read again (then a changed file works without power off) or the old setting is kept is open.
- **File missing or wrong:** proposal: the board stays silent and shows the reason by a LED and on the serial interface. A guessed setting could
  write to the wrong image.
- Unknown lines are reported but ignored, so that an older firmware can read a newer file. The size of an image is compared with its geometry.
- The boot device is selected by the DIP switch of the **CPU board**. The file cannot change it; both must fit together.
- Kept from stage 1: trace over a serial interface. New: a LED for card access.

## 8. Mini-WDC

**Decided:** the hardware is prepared for it, the firmware follows after WDC and SMD. It is not limited to 32 MB: ZEUS
takes the size from the controller and uses 32-bit block numbers. Only the boot code of CPU firmware 1.2 and 2.2 has 16 bits, so the boot program must be
in the first 32 MB.

- Its ports `80F0h`, `80F2h` and `80F4h` are 16 bits wide and are only written; the board must not drive the bus when they are read.
- Hardware: the register path of the SMD controller is enough, plus this address in the decoder. The three ports must be distinguishable, so the low
  address bits are stored together with the data.
- Interrupt with an identifier of its own (ZEUS: `E2h`), bus master as for the others.
- CPU firmware 1.2 and 2.2 use an old short packet, 3.0 and 10.1 ask the controller for its version first. The packets
  are described in [HOST_ACCESS.md](HOST_ACCESS.md#4-mdc), the original controller in its [firmware manual](../../firmware/MWDC/FIRMWARE_MANUAL.md).
- The available original firmware 2.03 does not work with CPU firmware 1.2. **Proposal:** the emulator starts with short packets and changes to long ones
  when `1D1Dh` arrives. Not tried yet.

## 9. Next decisions

1. Reaction time of the processor board, measured on the bench ([6.5](#65-interrupts-instead-of-an-operating-system)), and the length of the acknowledge cycle.
2. The remaining open points of the chapters, above all the reset of the machine and a faulty file (chapter 7).

Decided on 2026-12-26 (Oliver): images as files, one controller at a time, configuration in a file on the SD card, more space for the WDC,
hardware prepared for the mini-WDC, address selected by the firmware, STM32H743 with SDMMC, latches instead of a dual-port RAM,
standard ICs instead of CPLDs or GALs. On 2026-12-30: 17 ICs with stronger bus drivers on adapters, no FPGA.
