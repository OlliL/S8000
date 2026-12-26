# Stage 2: first considerations

A collection, not a design. It answers one question: **what shall stage 2 be able to do that stage 1 cannot?** Stage 2 starts only when stage 1
has passed all its tests ([TODO.md](TODO.md)), so everything here can still change.

## 1. Feature list

Status: **decided** = agreed with Oliver, **open** = still to be chosen. Proposals in the chapters are marked as such.

| No. | Feature | Stage 1 | Stage 2 | Status |
|---|---|---|---|---|
| [2](#2-disk-contents-on-an-sd-card) | Disk contents on an SD card | file system in the flash, 16 blocks RAM | the whole disk, readable and writable, images as files | decided |
| [3](#3-interrupts) | Interrupts | none, polling only | as the original; ZEUS needs them | decided |
| [4](#4-smd-controller-large-disks) | SMD controller, for large disks | none | the board is a WDC **or** an SMD controller (or a mini-WDC, 8) | decided |
| [5](#5-wdc-with-more-space) | WDC with more space | unit 0 with 24 MB geometry | up to 4 units, up to 32 MB each | decided |
| [6](#6-processor-and-bus-logic) | Faster processor, 16-bit bus logic | ATmega1284P, 8-bit registers | needed for 2 to 5 | open |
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
- "Requested" and "under service" are two states. **Both** ZEUS drivers start the next command before they acknowledge the last interrupt:
  `zd` with a write of 0 to `8010h`, `smd` with a write of `40h` to `7F00h`.
- Status and, for SMD, all results in the memory must be complete before the interrupt is requested.
- WDC and SMD never run together, so one interrupt source is enough. Only the identifier and the way of the acknowledge differ (chapter 4).

Open: how long the CPU waits for the identifier, and whether `WAIT-` works in this cycle.

## 4. SMD controller, large disks

### 4.1 Why

A WDC drive has 24 MB, and the `zd` driver ends at 65,536 blocks (32 MB) per unit because of its 16-bit block number. ZEUS has two other drivers:

| | WDC (`zd`) | Mini-WDC (`md`) | SMD (`smd`) |
|---|---|---|---|
| Block number | 16 bits | 32 bits, but 16 bits with CPU firmware 1.xx | 32 bits, sent as cylinder, head, sector |
| Limit | 32 MB per unit | 32 MB with firmware 1.2 | about 2 GB per virtual disk, 16 virtual disks per drive, 4 drives |
| CPU firmware 1.2 | boots | boots, old short packet | boots |
| Host interface | 8-bit registers `8000h-8010h` | `80F0h`, `80F2h`, `80F4h`, only written | one 16-bit port `7F00h` |

**Decided: the same board can be a WDC or an SMD controller, one at a time.** With CPU firmware 1.2 only SMD gives large disks. Both drivers are in the ZEUS kernel and need no change.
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
| `07h` seek, cylinder `FFFFh` = back to 0 | power-up test, if SMD is the boot device | drive status must be: selected (`0100h`), ready (1), on cylinder (2); no seek error (4), fault (8), read only (`10h`) |

These four are enough for the start. Other commands end with status 12 (undefined command). A unit without an image must be reported so that the ZEUS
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

- Processor: probably an STM32 with SDIO, to be decided. It has 3.3 V, so level shifters are needed ([BUS_REQUIREMENTS.md](BUS_REQUIREMENTS.md#6-logic-levels-between-bus-logic-and-controller)).
- It must handle a FAT file system besides the bus without trouble (decided: images and configuration are files).
- New against stage 1: second address, selectable, 16-bit register path (4.4), interrupt logic (3).
- Speed as bus master: stage 1 needs about 2.5 us per word, the original 1.44 us. Goal: not slower than the original.
- The limit of 92 us per bus grant stays, also for SMD; otherwise the TCC waits too long.

Open: how the registers are held. The dual-port RAM of stage 1 has 8 bits; two of them, a CPLD, or latches with a fast processor are possible.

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

  The comparison itself stays hardware, because a register access cannot be slowed down. **Decided: a compare register.** The processor loads it
  with the address the board shall answer to, so later firmware can also use addresses nobody has thought of yet. The three address ranges have
  different sizes, therefore the low address bits must be maskable, or the range is compared coarsely and the rest is decoded behind it.
  A separate enable line keeps the board silent until the register is loaded.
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

**Decided:** the hardware is prepared for it, the firmware follows after WDC and SMD. With CPU firmware 1.2 it has the same 16-bit limit as the WDC, so
it brings no larger disks at first.

- Its ports `80F0h`, `80F2h` and `80F4h` are 16 bits wide and are only written; the board must not drive the bus when they are read.
- Hardware: the register path of the SMD controller is enough, plus this address in the decoder. The three ports must be distinguishable, so the low
  address bits are stored together with the data.
- Interrupt with an identifier of its own (ZEUS: `E2h`), bus master as for the others.
- CPU firmware 1.2 and 2.2 use an old short packet, 3.0 and 10.1 ask the controller for its version first. The packets still have to be described.

If the CPU firmware is ever replaced by 3.0 or later, the 16-bit limit is gone, and this controller offers large disks, too.

## 9. Next decisions

1. Processor, register path, parts for the compare register, and interrupt logic. They belong together.
2. The remaining open points of the chapters, above all the reset of the machine and a faulty file (chapter 7).

Decided on 2026-12-26 (Oliver): images as files, one controller at a time, configuration in a file on the SD card, more space for the WDC,
hardware prepared for the mini-WDC, address selected by the firmware through a compare register.
