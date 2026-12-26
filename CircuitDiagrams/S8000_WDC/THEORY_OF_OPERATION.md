# S8000 WDC: theory of operation

German translation: [THEORY_OF_OPERATION.de.md](THEORY_OF_OPERATION.de.md). This English version is authoritative.

This document explains **how the board works**: what each circuit does, why it is there, and how
the circuits play together in time. It goes
from the outside to the inside: first the host side, then the core and its buffer, then the disk side. Each
chapter names the task of a block, explains the circuit and shows it at work.

| Document | Question it answers |
|---|---|
| this file | How does the hardware work, and in which order do things happen? |
| [FIRMWARE_MANUAL.md](../../firmware/WDC/FIRMWARE_MANUAL.md) | What does the firmware do, and how do I talk to it? Registers, commands, ports, disk format |
| [ADAPTER_BOARD.md](../FINCH_Adapter_Board/ADAPTER_BOARD.md) | What does the board between WDC and drive do? |
| [FINCH_DRIVE.md](../FINCH_Harddisk/FINCH_DRIVE.md) | What does the drive need, and how does it behave? |
| [SCHEMATIC_PLAN.md](SCHEMATIC_PLAN.md) | On which schematic sheet is part X? |
| [firmware.asm](../../firmware/WDC/01/firmware.asm) | What does the Z80 program do? |

Every fact stands in one place only. The bits of registers and ports are in the firmware manual ("manual 8.6" means its section 8.6); the
tables of the hardware are in the appendices of this file.

**Where the timing diagrams come from.** They are not measurements. A small simulator
([simulation/](simulation)) builds all TTL parts, PROMs and RAMs from the measured net list and runs
the typical sequences on them. The Z80, its DMA, the host and the drive are models made from
data sheets. Every sequence is also checked: a sector written by the simulated board has the right
mark, data and CRC words, and it can be read back. The limits are listed in [appendix B](#appendix-b-how-far-the-simulation-can-be-trusted).
[Appendix A](#appendix-a-what-we-expect-to-see-in-the-signal-captures) compares predictions
from this document with signal captures of the real machine; after that only the cycles of the host CPU were adapted to the captures.

## Contents

- [1. Overview](#1-overview)
- [2. Host interface](#2-host-interface)
- [3. Controller core](#3-controller-core)
- [4. Track buffer and DMA](#4-track-buffer-and-dma)
- [5. Host transfer](#5-host-transfer)
- [6. Disk transfer](#6-disk-transfer)
- [7. Drive interface](#7-drive-interface)
- [8. Clocks, reset and power failure](#8-clocks-reset-and-power-failure)
- [Appendix A: What we expect to see in the signal captures](#appendix-a-what-we-expect-to-see-in-the-signal-captures)
- [Appendix B: How far the simulation can be trusted](#appendix-b-how-far-the-simulation-can-be-trusted)
- [Appendix C: Connector P2 and what its pins really do](#appendix-c-connector-p2-and-what-its-pins-really-do)
- [Appendix D: Contents of the sequencer PROMs](#appendix-d-contents-of-the-sequencer-proms)
- [Appendix E: The backplane](#appendix-e-the-backplane)

## 1. Overview

### 1.1 Purpose and key data

The WDC connects up to four Winchester drives to the ZBI bus of the S8000. It takes complete commands
such as "read 5 sectors from here to there" and carries them out alone, including seeks, retries and the
replacement of defective sectors.

![The WDC in the S8000 system](theory/system.svg)

1. The CPU writes the command into the registers of the WDC: which sectors, and which place in the memory.
2. The WDC moves the data between the disk and the memory. The CPU does not touch it and can run other programs meanwhile; it only
   has to leave the bus to the WDC for short moments (chapter 5).
3. An interrupt tells the CPU that the command has ended.

Between the WDC and the drive sits an adapter board from Zilog. It fits the Finch to the cable of the WDC and makes the
sector pulses that the drive does not have. Up to four drives share the cable, each with its own adapter board. The
power supply is not shown.

| Connector | On | Goes to |
|---|---|---|
| P1 | WDC | ZBI bus, slot 3 of the backplane (J13) |
| P2 | WDC | drive cable; it is plugged in at the backplane (J23) |
| J1 | adapter board | the other end of the drive cable |
| J2 | adapter board | command cable of the drive, 50 pins |
| J3 | adapter board | data cable of the drive, 20 pins |

| Item | Value |
|---|---|
| Host side | ZBI bus, 16 bit; 16 command registers and one status register at `8000h`; vectored interrupt |
| Host transfer | the board is bus master, 24-bit addresses, 1.44 µs per word (1.39 MB/s) within a burst of 64 words |
| Processor | Z80 at 5.56 MHz, Z80 DMA, CTC and PIO, 8 KB EPROM |
| Buffer | 14 KB static RAM, holds one complete track |
| Drives | CDC Finch 9410-24 with Zilog adapter board, 24 MB, 3600 r/min; also ready for the 32 MB model; jumpers for a second type (IMI) |
| Disk data | 6.45 Mbit/s serial with clock, one 16-bit word every 2.48 µs |
| Sector | 24 per track, 512 data bytes, separate CRC-16 for header and data |

Speed and data rate of the drive are taken from the CDC documents ([FINCH_DRIVE.md](../FINCH_Harddisk/FINCH_DRIVE.md)), not measured.

### 1.2 Block diagram and data flow

![Block diagram](theory/board.svg)

The diagram follows the internal block diagram of SysML, with wide arrows for data and addresses. To keep it
readable, some paths are left out:

- The Z80 also addresses the track buffer itself, and it sets up the bus master control through port `50h`.
- The sector pulse also goes to the CTC, which counts the sectors.
- The transceivers also point to the bus when the host reads a register or acknowledges an interrupt.

The controller is a complete small computer. A Z80 with 8 KB of EPROM accepts commands, positions
the heads and handles errors. It is far too slow to touch the data itself: the disk delivers a
16-bit word every 2.48 µs, about 14 Z80 clocks. Data is therefore moved by a **Z80 DMA**, and always
in two separate steps with the **track buffer** between them:

    disk  <-- step 1: disk transfer -->  track buffer  <-- step 2: host transfer -->  host memory

The disk cannot wait, the host bus can. The buffer separates the two, so a busy ZBI bus never
causes lost data.

Three ideas explain most of the logic:

- **An 8-bit DMA moves 16-bit words.** Only the addresses and strobes of the DMA are used. The
  data goes past it, through a 16-bit latch (chapter 4).
- **One DMA channel, two worlds.** Port `50h` decides whether the DMA works for the disk or as
  master of the ZBI bus. This changes who grants it the bus and where its cycles go (section 4.3).
- **A PROM sequencer knows the sector format.** The Z80 only starts it. From the sector pulse to the
  last CRC bit the hardware works alone (chapter 6).

### 1.3 The clocks in short

| Clock | Frequency | From | Used by |
|---|---|---|---|
| `MCLK` | 22.22 MHz | bus | U137 only: fine steps inside a bus transaction |
| `BCLK` | 5.56 MHz | bus | bus master logic, Z80, CTC, PIO (TP1) |
| DMA clock | 2.78 MHz, can be stopped | `BCLK` halved by U103B | Z80 DMA (TP2) |
| `DRIVE CLOCK` | 6.45 MHz | servo clock of the drive | everything on sheets 10 and 11 (TP3) |

`BCLK` and `DRIVE CLOCK` are independent of each other. Chapter 8 has the details.

### 1.4 One read command from start to end

The host reads one sector and wants an interrupt at the end. "Unit" is Zilog's word for the drive number, 0 to 3.

![Sequence diagram of a read command](theory/read_command.svg)

The diagram uses the rules of SysML and UML: time runs from top to bottom, but not to scale. A `loop` frame is
repeated, an `opt` frame is only carried out if its condition is true. A bar on a lane shows
when this part is working; where the bar of the Z80 has a gap, the DMA has its bus. The lane "Drive" includes the adapter
board. The diagram shows the case without errors.

**Command** (sections 2.1, 2.2). The host fills the registers and writes the command code `21h` last. This write
sets bit 7 of the status to 0. The Z80 is not interrupted: it polls PB4 in its main loop, then reads the
registers and answers `91h`.

**Find sector** (sections 6.5, 7.1). The Z80 selects the unit. It remembers the cylinder of every drive and
sends step pulses only if the heads have to move. Then it selects the head and waits for "ready".

The drive does not know sectors. It delivers the bits of the track, a clock and one index pulse per
revolution, from which the adapter board makes 24 equal sections. Which sector passes under the head can only be
read from its header. The Z80 therefore reads 4 words after each sector pulse and compares them.

It looks for the **preceding** sector, not for the wanted one. When the header of the wanted sector has been read, its
data is already passing by, and it is too late to set up the DMA for it. After the header of the
preceding sector there are 0.66 ms left, and the next sector pulse belongs to the wanted sector.

**Disk to buffer** (chapter 6). The Z80 sets up the DMA, which means it tells it the address and the number of
words. Then it starts the sequencer and loses its bus until the sector is complete. The sector is read as it
stands on the disk: 4 words header, 256 words data and 1 word CRC, together 261 words. The disk cannot wait, so this
is one transfer without a break.

**Buffer to host** (chapter 5). The host gets only the 256 data words; header and CRC are needed for checking
and stay in the buffer. The host bus can wait, and other modules need it too. The data is therefore sent in 4 bursts of 64
words, and between them the bus is free.

**Report** (section 2.3). The Z80 writes unit and ending status to the interrupt logic, which requests the
interrupt, and then `99h` to the status register. The host acknowledges and reads the identifier. Its lower
half is the board number that the host itself has set before with command `0Ch`. At the end the handler
writes 0 to `8010h`.

The rotation of the disk dominates the time: 16.7 ms per revolution against 0.67 ms for the sector and about
0.4 ms for the way to the host.

## 2. Host interface

Sheets 6, 8 and 9. **Task:** take commands from the host, show the status and report the end. In this chapter the
board only answers; as bus master it appears in chapter 5.

### 2.1 Addressing

The ZBI multiplexes addresses and data. The rising edge of `AS-` stores the address in
U9 and U10. U1 compares the upper byte with the switch U2 (`80h`). U3 needs this match and
the bus status "I/O" from U79; it then selects either the 16 command registers (`8000h`-`800Fh`) or
the C/S register (`8010h`).

**Command registers.** U18 and U19 are dual-port register files. The host writes and reads through
one port, the Z80 reads through the other, so no arbitration is needed. Only the lower byte of the
data bus is connected.

![Host register access](theory/host_register.svg)

### 2.2 Status and command handshake

The C/S register consists of single flip-flops with different owners, and this makes the
handshake work:

| Bits | Part | Set by | Cleared by |
|---|---|---|---|
| 0-3 | U20 | Z80, port `70h` | Z80 |
| 7 | U12B | Z80, port `70h` | Z80 **or a host write to the command register** |
| "no command" (PB4) | U12A | Z80, port `70h` | the same |

![Command handshake](theory/command.svg)

1. The host fills registers 1 to 12 in any order. Nothing happens.
2. The host writes register 0. In the same write pulse U30D clears both halves of U12. The host now
   reads bit 7 = 0, and the Z80 sees PB4 = 0.
3. The Z80 polls PB4 in its main loop, reads registers 0 to 14 and writes `91h` to port `70h`. Bit 7
   returns to 1.
4. At the end it writes `99h`, `9Dh` or `9Ah`.

![States of the C/S register](theory/cs_register.svg)

- **Bit 7 answers "has the Z80 taken my command?", bit 3 answers "is it finished?".** The host must look at them in this order. As
  long as bit 7 is 0, the other bits still belong to the previous command.
- `F1h` alone does not say that the board works on something: it reads the same after the start. During the first 32 s, while
  the drives spin up, a command simply stays in the state "waiting".
- **One command at a time, for all four drives together.** A command that the host writes in the state "working" can get lost: the
  value that the Z80 writes at the end of the first command also sets bit 7 and "no command" again. The host then reads "good", but the
  second command was never read (simulated). ZEUS keeps all requests in one queue and sends the next one only after the
  interrupt of the last one.
- The command Self Test leads back to the state "self test", like a reset.

Because the *hardware* clears bit 7, the host can never read an old "done" status after it has
written a command. There is no lock: a host that writes the registers while bit 7 is 0 changes a
command that the Z80 may just be reading.

**Why the host reads `FDh` when the Z80 has written `9Dh`.** During a status read U20 drives bits 0 to 3 of the internal bus, and
U12B drives bit 7 through the three-state driver U6. No part drives bits 4 to 6. Bits 5 and 6 are not stored in the register at all, and
bit 4 only sets U12A ("no command"), whose output does not lead back to the host. These three lines are therefore open, there is no pull-up
on them, and an open TTL input reads as 1 (concluded from the nets; the captures confirm the result, appendix A). The host always sees
the written value with bits 4 to 6 set:

| Z80 writes | Host reads | Meaning |
|---|---|---|
| `91h` | `F1h` | idle, or command accepted and running |
| `99h` | `F9h` | ended, no error |
| `9Dh` | `FDh` | ended with an error or after a retry |
| `9Ah` | `FAh` | rejected |

A host write to `8010h` does not change these bits. It clocks bit 6 into U21B and is the interrupt
acknowledge (next section).

### 2.3 Interrupt

The logic follows the usual Zilog scheme. The three states show the idea:

![States of the interrupt logic](theory/interrupt_states.svg)

Nothing can get lost, because the Z80 sends the next interrupt only in the state "free". In the state "requested" `INT2-` goes low only
while `IEI2` is high, that is when no board before the WDC has an interrupt pending.

The states consist of two flip-flops, both in U125:

| Flip-flop | Meaning | Set | Cleared |
|---|---|---|---|
| U125B | request | Z80 writes port `41h` | when "under service" is set, or by reset |
| U125A | under service | end of the acknowledge transaction | host writes `8010h` with bit 5 = 0, or reset |

The timing of one interrupt:

![Interrupt](theory/interrupt.svg)

1. The low byte of the identifier is already in U16: the host has set it once with the command Set Interrupt
   Address (`0Ch`), and the Z80 has copied it to port `40h`. For each interrupt the Z80 only writes the
   high byte, unit and ending status, to `41h` (U17). This write also sets the request. U127C pulls `INT2-`, the vectored interrupt line.
2. The CPU answers with status 7. U79 decodes it. If `IEI2` is high and the request is set, U16 and
   U17 drive the 16-bit identifier onto the bus.
3. The end of `DS-` sets "under service", which removes the request. `INT2-` goes high.
4. The interrupt handler writes 0 to `8010h`. This clears "under service". Reading and writing at this address have nothing to
   do with each other: reading gives the status (2.2), writing goes to the interrupt logic. The gate U85B looks only at
   the write pulse and bit 5; with bit 5 = 0 it clears U125A at once, without the Z80.

`IEO2` stays low from step 1 to step 4, so modules further down the chain have to wait. The Z80 sees
the same time as PB5 and does not send a new request before it has ended. **A handler that forgets step
4 blocks the controller and every module behind it:** at its next interrupt the firmware waits for PB5 without a time limit, and
in this time it takes no commands either. U126D ignores
a new request while an acknowledge is running, so the identifier cannot change under the CPU.

## 3. Controller core

Sheets 2 and 3, wait states on sheet 5. **Task:** run the firmware and give it access to all parts of the board.

### 3.1 Address decoding

U65 divides the memory space into 8 KB blocks: EPROM at `0000h`, RAM at `4000h` and
`6000h`, and the *disk window* from `C000h` to `FFFFh`. U44 decodes the upper half of the port address. While the
Z80 has given up its bus, U44 is disabled (hand wire from `BUSACK-` through U54D): the I/O cycles of
the DMA go to the host and must not hit a port of the board. Maps: manual 7 and 8.

### 3.2 Wait states

U55 is a shift chain that starts with a memory access or with an access to the
DMA (port `00h`).

![Z80 wait states](theory/z80_wait.svg)

- Memory: U45B holds `WAIT-` low until U55 Q1 is set: **one wait state** for every opcode fetch, read
  and write. Jumpers E2-E3 and E42-E43 switch this on.
- DMA port: U45A waits for Q3: **three wait states**, because the DMA runs with half the clock and
  needs longer strobes.
- All other ports: only the automatic wait state of the Z80.

### 3.3 What the firmware does

![Main loop of the firmware](theory/main_loop.svg)

After a reset the firmware sets up the PIO, tests the RAM, waits about 32 s for the drives to spin up, moves the
heads of every drive to cylinder 0 and loads its defect table. Then it stays in one main loop:

1. If PB4 shows a new command, copy the registers into the RAM area of the drive. The RAM holds one such area of 42 bytes for
   each of the four drives (the "drive record" in the source, `75C4h` to `766Bh`): the command, how far it has got, the number of
   attempts left, the position of the heads, the last error and the size of the drive.
2. Go to the next drive. If its area contains work, run the command: one attempt from start to end.
3. After an error that is worth another attempt, leave the command in the area. The loop comes back to it in a later round.
4. Otherwise finish it: store the error, interrupt the host if requested and update the C/S register.

**How often does it try?** After a CRC error it reads up to 6 times with each of the 3 strobe/offset settings, 18
times in all. After most other errors it moves the heads to cylinder 0 and tries once more. The host can forbid both with a bit in the command.

**The Z80 does one thing at a time.** During an attempt it also waits for the drive to move its heads, so two drives never work
at the same time. The main loop could work on several drives in turn, but only between two attempts, and the
host cannot see these moments (2.2).

Interrupts of the Z80 have small tasks only: counting sector and index pulses, the timeout, and noting a CRC error.
The firmware knows sectors and retries; it never sees single words or bits, which are the job of chapters 4 to 6.
Structure and states: manual 5.

### 3.4 What is in the RAM

![What is in the RAM](theory/ram_map.svg)

The picture zooms in from left to right: the memory of the Z80, the RAM in it, and three parts of the RAM. Almost the whole RAM
is the **track buffer**. It holds one complete track, including the headers and the CRC words. The firmware uses
another 1.4 KB for itself, and 0.4 KB stay free:

- **Areas of the drives:** 42 bytes for each drive, see 3.3. The first 16 bytes are the state and a copy of the command registers. The
  firmware changes the copy during the work: after each part it holds what is still to be done. "Words left" is the
  number of words that still have to be moved until the command is finished, "words now" the number in the current part (at most the
  rest of a track). After each part the firmware subtracts "words now" from "words left"; at 0 the command is done. A command that is repeated
  after an error therefore goes on where it stopped and does not start again from the beginning.
- **Defect lists:** the firmware reads them from cylinder 0 of each drive after the start. With them it finds out where a sector really is,
  because bad sectors are replaced (manual 6).
- **DMA programs:** the command bytes for the DMA. The firmware fills in address and length and sends them to the DMA before each transfer.
- **Last header read:** used while the firmware looks for a sector on the track (6.5).

## 4. Track buffer and DMA

Sheets 3, 4 and 5. **Task:** store one track, and move 16-bit words with an 8-bit DMA.

### 4.1 Buffer

28 RAMs 2114 form 7 banks of 1 K x 16 bit. Even addresses are the upper byte, odd ones the
lower byte, as in the Z8000.

| Who | Width | How |
|---|---|---|
| Z80 | 8 bit | A0 selects one half: U84 and transceiver U26 for even, U74 and U25 for odd addresses |
| DMA | 16 bit | both halves at once; U116B switches off the selection by A0. The transceivers U25, U26 stay off |

The address outputs of the DMA are wired one position higher (its A0 to line A1). It counts words
and never sees bytes. There is no separate
address counter for the buffer: the DMA does this job.

### 4.2 The word latch

U41 and U42 are the reason why this works. A DMA transfer is a read cycle followed by
a write cycle. The DMA stores 8 bits internally, but here nobody uses them:

1. In the read cycle the source puts 16 bits on the memory bus. The end of the read strobe
   clocks them into U41 and U42 (U30A).
2. In the write cycle the latch drives the memory bus (U46A) and the target takes them.

![One DMA transfer](theory/word_latch.svg)

The picture follows one word on its way from the disk into the buffer. The converter does not write it anywhere by itself: it only
collects the bits and holds the finished word ready. The DMA fetches it in the first half and stores it in the second. Between
the two halves the word needs a place to stay, because converter and RAM share the same memory bus and only one of them can use it at a
time. This place is the word latch.

**The disk window.** The converter has only one word to offer, so one address would be enough. But the DMA counts both addresses up, one word
after each transfer. Therefore the converter answers in the whole range from `C000h` to `FFFFh`, and it is always the same latch that
answers. A complete track needs 12,528 bytes and goes up to `F0EFh`. This is why the gate U64B combines two outputs of
the decoder U65, the one for `C000h` and the one for `E000h`.

**Writing to the disk** is the same picture read from right to left: in the read cycle the track buffer gives the word to the latch, in the
write cycle the converter takes it from there (into U60 and U61) and then sends it to the disk bit by bit. The addresses stay the
same, only their roles change: `4240h` is now used first and `C000h` second.

All four ways work like this, only source and target change:

| Transfer | Source, read cycle | Target, write cycle |
|---|---|---|
| read, step 1 | converter | track buffer |
| read, step 2 | track buffer | host memory |
| write, step 1 | host memory | track buffer |
| write, step 2 | track buffer | converter |

**Where do the addresses come from?** The DMA chip has two independent address counters, one for each side of the transfer. The
firmware loads the start values and the number of words before each transfer. After that the DMA uses the two in turn, one in the read
cycle and one in the write cycle, and counts both up:

| Side | Start value from the firmware | Kind of cycle |
|---|---|---|
| converter | always `C000h` | memory (`MREQ-`) |
| track buffer, disk transfer | `4240h`, the start of the buffer | memory (`MREQ-`) |
| track buffer, host transfer | `4248h`, behind the first header; for each further sector 522 bytes more | memory (`MREQ-`) |
| host memory | the address that the host has written into the command registers | I/O (`IORQ-`) |

The kind of cycle and the address decide who answers. In a memory cycle U65 looks at the upper address bits: `4000h` to `7FFFh` is the RAM,
from `C000h` on the converter. An I/O cycle of the DMA goes to the ZBI, whatever its address is. So the host may use any
address without a conflict with the RAM of the WDC.

### 4.3 Two kinds of transfer

The DMA needs one or two permissions, depending on port `50h`:

| Port `50h` | Transfer | Permission |
|---|---|---|
| `00h` | disk and buffer | Z80 releases its own bus |
| `88h` | host memory and buffer | Z80 releases its own bus **and** the CPU grants the ZBI |

The first permission is always the same: the DMA pulls its `BUSREQ-`, U68C passes it on to the Z80, and the Z80 stops
after the current machine cycle and answers with `BUSACK-`. Chapter 5 explains the host transfer, chapter 6 the
disk transfer.

**Everything goes through the track buffer.** There is no direct way between disk and host. A read or write command consists of
two steps that never overlap, because there is only one DMA:

| Command | First step | Second step |
|---|---|---|
| read | disk to buffer, without the ZBI | buffer to host, with the ZBI |
| write | host to buffer, with the ZBI | buffer to disk, without the ZBI |

One pass covers at most the rest of a track; for longer commands the firmware repeats both steps.

The reason for the buffer: the disk cannot wait, it brings or takes a word every 2.48 µs. The ZBI is not always free, and
how long the board waits for it depends on the CPU and the other boards. The buffer separates the two. In addition, the S8000 can
use its bus without limits during the seek and the disk transfer, which take most of the time of a command.

This is about the board as bus *master*. As a *slave* it can always be reached, even while the Z80 stands still: the host
reads the status and accesses the command registers through their own port (chapter 2). It must not write a new command,
however, before the last one is finished.

## 5. Host transfer

Sheets 5 to 7. **Task:** become master of the ZBI bus and turn DMA cycles into bus transactions.

![Host transfer](theory/host_transfer.svg)

The picture shows a read command: the data goes from the track buffer to the memory of the S8000. Three things are important:

- **The DMA needs two buses**, the one of the Z80 and the ZBI. It asks only the Z80. The bus master control sees this request,
  asks for the ZBI in parallel, and says "go" to the DMA only when both are granted.
- **The host address has two sources.** The DMA has 16 address lines. It supplies the word address A1-A15 and counts it up by
  itself. A16-A23 come from port `30h` and stay the same during a transfer: they select the 64 KB block. If the data crosses
  the end of a block, the firmware splits the transfer and increases port `30h`.
- **The ZBI belongs to everybody.** That is why the transfer is cut into bursts of 64 words. After each burst the bus is
  free, and the CPU or another board can use it before the WDC asks again. During a disk transfer this is not needed,
  because it uses only the bus of the Z80.

For a write command the word takes the opposite way: the half on the ZBI comes first, and the word goes from the latch into
the track buffer. Sections 5.1 and 5.2 show the details.

### 5.1 Getting the ZBI bus

![Bus request](theory/bus_request.svg)

1. The enabled DMA requests the bus of the Z80 (section 4.3).
2. In parallel U96A requests the ZBI. U105B may only be set while `BAI-` and `BUSREQ-` are both
   high, that is when no other module uses or wants the bus. Then U127A pulls `BUSREQ-`.
3. The CPU grants the bus with `BAI-`. As U105B is set, the board keeps `BAO-` high; the modules
   behind it see nothing.
4. U107B combines both permissions into `BAI-` of the DMA. U135B, "board is bus master", switches on
   the bus drivers U69, U88 and U98.
5. After the last word everything is taken back. `BAO-` now goes low for a moment, because `BAI-` is
   still low. U127D holds `BUSREQ-` low until this pulse has travelled on.

**Why U127D?** It repeats an active `BUSREQ-` as long as `BAO-` is still high. So `BUSREQ-` only goes
away when the grant has passed through the whole chain, and every module sees the end of the
bus use before anybody can ask again. This makes the sharing fair.

### 5.2 Moving words

The firmware programs the DMA for two-clock cycles, "memory" for the buffer and "I/O"
for the host. `IORQ-` is thus the sign for "this half goes to the ZBI", and the logic of sheet 7
translates it into a bus transaction.

![Host DMA write](theory/host_dma_write.svg)

Four DMA clocks per word = 1.44 µs, about 1.39 MB/s:

1. **Buffer read** (2 clocks). The word goes into the latch U41, U42.
2. **Address phase.** `IORQ-` starts a chain of flip-flops: U113A with `BCLK`, U137 with `MCLK`, then
   U103A and U113B. They open U108 and U118, which put the address on `AD0-AD15`, and form the `AS-`
   pulse of 114 ns. U98 supplies `AD16-AD23`, U88 the status.
3. **Data phase.** U103A ends the address phase and opens U34 and U35 for the data. U123 makes `DS-`.
4. `R/W-` is the write strobe of the DMA (U94A). It becomes valid between the edges of `AS-`.

In the other direction the host half comes first:

![Host DMA read with WAIT-](theory/host_dma_read.svg)

**Slow memory.** U93B samples `WAIT-` with `BCLK` while `DS-` is active. A low level stops the DMA
clock (U114D, U103B) and holds `DS-` (U94C). Each wait adds one bus clock of 180 ns. In the simulation
`WAIT-` has to be low about 0.3 µs after `AS-` has gone high to be seen. If the memory is ready before
that, the transfer runs at full speed.

**There is no "ready".** The memory only speaks up if it needs more time. If it says nothing, the board assumes that the word has
been taken. An address without memory behind it is not noticed.

**What if the DMA hangs?** The DMA counts its 64 words without asking anybody, so this can only happen if its clock stops:
because a defective board holds `WAIT-` low, or because of a defect on the WDC. Then the board keeps both buses. The Z80 stands
still and the host CPU cannot use the ZBI. The WDC has no watchdog for this case, only a reset frees the ZBI (simulated with a permanent
`WAIT-`). A drive that stops in the middle of a disk transfer is less serious: the WDC does not answer any more, but
the ZBI stays free for the others.

**Address bit 0.** The DMA counts words, and in this mode nobody drives line A0. The level of `AD0`
in the address phase is therefore undefined (the diagrams show `FA01` for word address `FA00`). It does no harm,
because `B/W-` says "word".

**Bursts.** The DMA moves 64 words per bus grant, then the bus is free until the Z80 has
restarted it with three output instructions. One sector takes four bursts of 92 µs each.

## 6. Disk transfer

Sheets 10 and 11. **Task:** find the sector, convert between 16-bit words and serial bits, and protect them with a
CRC. All of this must keep pace with the disk.

**What is on the disk.** The track has 24 equal sections, and each contains one sector:

![Track and sector format](theory/sector.svg)

Header and data have a CRC of their own. The drive needs 88 clocks of zeros to synchronize its read circuits; 98 pass
before the header, and the mark `19h` shows where the first word begins. The unwritten rest is a reserve, so
that a sector written a little late does not run into the next one.

### 6.1 Start: the DMA before the sequencer

![Start of a disk transfer](theory/disk_start.svg)

Here the order in the firmware looks strange: it enables the DMA first and sets the start bit of the
sequencer afterwards. How can it still execute the second instruction? The answer is U58:

- Without a start bit (PA4, PA5) and without a host transfer, U76C keeps U58 cleared, and U68C
  blocks the request of the DMA.
- The start bit releases U58. It counts five clocks; only then does the Z80 see the bus request. The
  output instruction is complete, and the Z80 stops during the next instruction.
- During the first three clocks U68D holds `RDY` active. The DMA needs an active `RDY` to
  request the bus at all.

From now on the **Z80 stands still until the last word has been moved**, and the start bit stays
set. The instruction that clears it is the first one after the transfer. This is why the firmware
has no loop that waits for the end of a transfer. It also means that no timeout can run: if the drive
stops sending its clock or the sector pulses, only a reset helps.

### 6.2 Serial/parallel converter

![Serial/parallel converter](theory/converter.svg)

The converter has a write path and a read path, and a CRC part that serves both. Wide arrows are
16-bit words, thin blue arrows single bits, one per `DRIVE CLOCK`. The disk sequencer tells every
block when to work; to keep the picture simple, only its input "mark found" is drawn.

- **Reading:** U43 and U53 are a 16-bit window over the bit stream. When a word is complete, U50 and
  U51 store it, and the DMA has a full word time to fetch it from the disk window (`C000h` and up, 4.2).
- **In time?** The shift registers never stop, but the latches change only once per word, every 16 clocks = 2.48 µs.
  The DMA needs 1.44 µs to move a word to the track buffer. It also starts without delay, because it already
  has the bus before the sector begins (6.1) and only waits for the word request (6.3).
- **Mark:** the drive sends a stream of bits without word boundaries. U52 compares the last 8 bits with
  `19h` on every clock. Only zeros come before the mark, so the first match is the right one. The disk sequencer
  then sets its counters to the start of a word and knows from there when a word is complete.
- **Writing:** the DMA puts a word into U60 and U61. At the next word boundary U62 and U63 take it over
  and shift it out, bit 7 of the even byte first.
- **CRC:** U56 calculates CRC-16 over the bits passing by. When writing, `CWE` low turns it into a shift
  register that sends the check word instead of data. When reading, the check word itself runs
  through the generator. The result must then be zero. After each correct check word the register is zero
  again and thus ready for the next field, with no extra reset.
- **Which bits does U56 see?** U94D lets the read data through, U86D the write data, and U57D combines both. U67A puts the check word in
  the place of the write data.
- **Jumper E38-E40** delays the write data by one clock with respect to the write clock (flip-flop in U47); E39-E40 bypasses it.

### 6.3 Disk sequencer

![Disk sequencer](theory/sequencer.svg)

The sequencer moves no data, it only gives orders. The idea: **count the words of the sector and look up in a
table what to do in each of them.** The tables are the two PROMs, one for reading and one for writing. The converter
(6.2) carries out the orders, and the DMA brings or takes the words.

U39 counts the 16 bits of a word, U32, U23 and U14 count the words of the sector. The word number is the
address of the PROMs: U22 while reading, U31 while writing. Each output bit answers one question
for the current word (contents: appendix D). The same output has a different meaning in the two PROMs; the picture
shows the outputs at the arrows.

| | U31, writing | U22, reading |
|---|---|---|
| O0 | request the next word from the DMA? | still inside the sector? |
| O1 | shift data, or send zeros? | look at the CRC result? |
| O2 | send the CRC? | have all words been passed on? Then no more requests |
| O3 | keep writing? | not used |

**The start.** PA4 or PA5 only *prepares* a transfer. The leading edge of the next sector or index
pulse copies the bit into U78 (through U7C and U68A, which also takes `PWRBAD-`, see 8.3). `READ_ENABLE` or `WRITE_ENABLE` and the LED go on
at that moment. While neither flip-flop is set, U76B holds all counters at zero.

**The states.** Together, the start flip-flops, the mark search and the word counter run through this sequence for every sector:

![States of the disk sequencer](theory/sequencer_states.svg)

Each of the 24 sectors begins with a pulse: sector 0 with the index pulse of the drive, sectors 1 to 23 with the sector pulses
that the adapter board makes. For the sequencer both are the same, U7C combines them. Only the firmware needs the difference: the
index pulse tells it where the count of the sectors begins.

There is no state register on the board. The state is simply the word number, and the PROMs give each range of numbers its
meaning. The search is the exception: U77A holds it. After each sector the sequencer waits again. If the
start bit is still set, the next pulse starts the next sector; so the sequencer never needs to know how many sectors were
requested. Four details:

- Reading can end early, because the Z80 may clear the start bit after the header (6.5). The write sequence always runs up
  to the end of the sector. Not even a reset stops it; then the adapter board blocks `WRITE_ENABLE` (8.3).
- After power-on the start flip-flops have random states, so the sequencer can begin in the middle of the picture. It runs
  to the end of the sector and then waits. Why this writes nothing: see 8.3.
- The CRC check comes one word after the CRC word: header CRC in word 3, check at the start of word 4; data CRC in word 260,
  check at the start of word 261. The reason is that the generator gets the bits later than the latch: it takes them from
  the end of the shift register. While the DMA fetches the CRC word, its bits are still running through the generator. Word 261
  itself carries nothing, only zeros from the disk.
- If no mark was found, the words begin at number 8 and not at 0, so the numbers in the picture do not fit in this case.

**"Move word?"** means: shall the DMA move a word between the converter and the track buffer now? The answer is yes for
header, data and both CRC words, and no for the zeros around them. The buffer thus gets the complete sector;
the firmware later sends only the data to the host.

**Why this is not the same signal as "end of the sector".** The DMA must get exactly 261 requests per sector, but the
sequencer has to run longer than that:

| | words requested | end of the sector | in between |
|---|---|---|---|
| reading (word 0 = header) | the last one at the start of word 260 | word 262 | the check of the data CRC |
| writing (word 0 = sector pulse) | in words 5 to 265 | word 268 | the last word and the CRC go out, then a word of zeros |

One request too many would do harm when several sectors are transferred: the DMA would take the wrong word, and all following
sectors would be shifted in the buffer.

**The word request** is a short handshake between the clock worlds. It needs two things: the moment ("word complete"
from the counters) and the permission ("move word?" from the table). Then U87 notes "word needed". U77B passes this on to `RDY` in step with the DMA clock, and U68B clears
U87 again. `RDY` is therefore active for exactly one DMA clock per word. The DMA answers with one
transfer, which takes 1.44 µs of the 2.48 µs available.

### 6.4 Writing a sector

![Disk write, start](theory/disk_write_start.svg)

| Words after the pulse | On the disk |
|---|---|
| 0-5 | zeros. The first bit of the mark leaves the board 98 clocks after the pulse: 6 words and two clocks of delay in the output path |
| 6-8 | header: mark `19h`, sector and head, cylinder, defect flag |
| 9 | header CRC, replaces word 4 of the buffer |
| 10-265 | 256 data words |
| 266 | data CRC, replaces the last word of the buffer |
| 267 | zeros |
| 268 | `WRITE_ENABLE` off, 664.8 µs after the pulse |

O0 comes one word ahead of the data, because the word has to travel from the RAM to the latch first.
The words that are replaced by the CRC are still fetched from the buffer. That is why a sector
in the buffer has 261 words and the firmware leaves two of them empty.

![Disk write, end](theory/disk_write_end.svg)

O3 clears the write flip-flop. Clearing it also switches off the PROM, so the signal is only a
needle in the diagram. In a longer transfer PA5 is still set: the next sector pulse, 694.6 µs after the
first one, starts the sequence again. The rest of the track between the sectors is not written.

### 6.5 Reading a sector

![Disk read, start](theory/disk_read_start.svg)

1. The sector pulse switches on `READ_ENABLE`. The counters run, but U22 is not "in the sector"
   yet: U77A says *searching*. During the search `CWE` is low, so noise cannot get into the CRC.
2. U52 finds `19h` in U53. U77A flips, U47 makes a clear pulse for the counters, and the first
   word goes into the latch. From here word 0 is the header.
3. Every 16 bits one word goes to the buffer.
4. In word 4 and word 261 PROM output O1 clocks the zero check of the CRC generator into U66B. An error sets PIO input
   PA7 and later interrupts the Z80. The flip-flop does not hold back the data: the sector is in the
   buffer anyway, and the firmware decides what to do.

![Disk read, end](theory/disk_read_end.svg)

5. After the last word the DMA gives the bus back. The Z80 clears PA4, and this ends `READ_ENABLE`
   and also clears U66B. The PIO has stored the interrupt by then.

A wrong header CRC leaves a wrong value in the generator. The data CRC then fails as well, even if the
data is good.

**If there is no mark** (sector unformatted or damaged). The Z80 stands still during the transfer and cannot run a
timeout. If the sequencer waited forever, the DMA would never get its words, the Z80 would never get the bus back, and the
controller would hang until a reset. So the sequencer has its own timeout:

1. The word counter runs during the search, too. If it reaches 8 (19.8 µs after the pulse; the mark normally comes
   after about 15 µs), U66A starts the word transfer without a mark.
2. The DMA gets its words, although their content is wrong, and the Z80 runs again.
3. The firmware checks the header. After a CRC error it tries the next sector, at most 96 headers = 4 revolutions. If the
   CRC is good but head or cylinder are wrong, it ends the search at once.

The principle: better wrong data than no data, because the firmware can detect wrong data. Jumper E36-E37 (BASF)
selects 8 words, E35-E37 (IMI) 16 words.

**Reading only headers.** To find a sector the firmware requests 4 words. The DMA is finished after the
header, and clearing PA4 stops the disk side in the middle of the sector. The next
sector pulse is still 0.66 ms away: enough time to compare the header and to start again.

## 7. Drive interface

Sheet 12. **Task:** control the drive and carry the serial data to and from it. Pins: appendix C. Ports: manual 8.

### 7.1 Control and status

| Direction | Signals | Path |
|---|---|---|
| to the drive | unit, head, strobe | latch U15 (port `90h`); U59 and U46C enable its outputs |
| to the drive | step, direction, restore | PIO port A and the drivers U59 |
| to the drive | reset | PIO PB0 or the board reset, U96B |
| from the drive | ready, fault, type | U33 (port `80h`) |
| from the drive | index and sector pulses | CTC, and through U7C the sequencer |

There is no logic in these paths. The Z80 makes the step pulses by program, and the CTC counts the sector
pulses, so the firmware knows which sector comes next.

### 7.2 Data and clock

These signals are too fast for single lines. They run as differential pairs, with 75110 current drivers, 75107
receivers and 56 ohm terminators:

- `SYSTEMCLK` from the drive is the servo clock. U48 receives it as `DRIVE CLOCK`.
- `WRITE-CLK` is the same clock, sent back by U49 together with the write data. The drive thus gets data and clock
  with the same delay.
- `BI-DATA` is **one pair for both directions**. U49 drives it only while the write flip-flop is set; otherwise its
  outputs are off and U48 listens.
- `READ_ENABLE` and `WRITE_ENABLE` come from the two flip-flops U78 through U40. The same flip-flops switch the LEDs: DS1 lights while
  reading, DS2 while writing.

### 7.3 Why there is no data separator

Many controllers of this time have a phase-locked loop that separates clock and data, an MFM encoder and a
write precompensation. Here these circuits are missing, and that is correct: the interface of the Finch carries plain
bits (NRZ) with their own clock. MFM exists only inside the drive. The one bit of this analogue world that the
controller sees are the strobe lines CB5 and CB6: in a retry they move the sampling point of the drive a little
earlier or later.

The controller only detects errors, it cannot correct them: a CRC, not an ECC. Its answers are retries and, for bad
places on the disk, the defect table.

## 8. Clocks, reset and power failure

Sheets 1, 2, 7 and 12. The table of clocks is in section 1.3.

### 8.1 Clocks

![Clocks](theory/clocks.svg)

- `BCLK` is inverted by U59 and goes to the clock driver of the Z80. The simulation needs an
  **inverting** clock driver to get the one wait state that the handbook describes; with a
  non-inverting driver it would be two. The original Zilog schematic of the CPU board confirms it: the same drivers (U79, U80,
  "Z80A DRVR") are drawn there with an inverting input. So the Z80 clock is in phase with `BCLK`, apart from the delay.
- **The DMA clock is a tool, not only a clock.** U103B toggles only while U93B says "go". When a
  slow memory board pulls `WAIT-`, the clock of the DMA simply stops, and the DMA does not
  notice (section 5.2).
- The two worlds meet at one place: the word request to the DMA (U87, U77B). All other crossings are
  slow start signals.

### 8.2 Reset

`RESET-` of the bus clears the shift chain U106. The board reset ends four clocks after
`RESET-` goes away (U116D). It resets the Z80, the CTC, C/S bits 7 and 4 and the interrupt
flip-flops. It also reaches the drive as `MASTER_RESET-` (U96B). The PIO has no reset pin; as usual
in Z80 systems it is reset by `M1-` alone, which U134A pulls low during reset.

### 8.3 What prevents unwanted writing?

After power-on the flip-flops on the board have random states, and the pins of the PIO are inputs until the firmware
has set them up. An open TTL input reads as 1, so both start bits look active. The write flip-flop U78B has no
connection to the reset. Even so nothing is written, because the protection is in the line `MASTER_RESET-`:

1. During the board reset U96B holds `MASTER_RESET-` low. On the adapter board this blocks `WRITE_ENABLE`.
2. After the reset the open pin PB0 keeps the line low until the firmware has set up the PIO. It sets up port A first, so
   the start bits are 0 before port B releases the line.
3. The adapter then waits until it has counted 23 sector pulses in one revolution before it lets `WRITE_ENABLE`
   through ([ADAPTER_BOARD.md](../FINCH_Adapter_Board/ADAPTER_BOARD.md)). A write flip-flop that was set by chance has long been cleared by its sequencer.

The same applies to a reset during a write: `MASTER_RESET-` goes low within 1 µs, and the adapter closes the
gate. The sector being written is lost. The protection therefore needs the adapter board; the WDC alone keeps
`WRITE_ENABLE` active until the end of the sector.

**Power failure.** The power supply announces it with `PWRBAD-`. U68A combines this line with the sector pulse:

- A sector that is being written is completed.
- No later sector pulse gets through, so no further sector starts.
- The falling edge itself acts like one last sector pulse. If a transfer is prepared and still waiting for its pulse,
  it starts at once, at the wrong place. This looks like an unwanted side effect; the time window is less than one
  sector (0.7 ms).

The Z80 cannot see `PWRBAD-`. If the DMA is waiting for the next sector, the board stands still until the reset.

## Appendix A: What we expect to see in the signal captures

Predictions from net list, firmware and simulation. They are written down **before** the captures are
evaluated. Two results of the captures were already known, and are marked `known`.

| # | Expectation | Based on |
|---|---|---|
| 1 | after writing `A5h` to `8001h`, reading gives `A5h` on `AD0-AD7`; `AD8-AD15` carry no useful data | nets, simulation |
| 2 | idle status is `F1h` (`known`), bits 4 to 6 always read 1 | nets |
| 3 | the first status read after a write to `8000h` shows bit 7 = 0 with the other bits unchanged, e.g. `71h`, `79h` or `7Dh`, unless the Z80 has already answered | nets, simulation |
| 4 | the status then goes to `F1h` and at the end to `F9h` or `FDh` (`FDh` `known`), never directly from `7xh` to `F9h` | firmware |
| 5 | the controller as bus master: `S0-S3` = 8, `S4` = 0, `B/W-` = 0; `N/S-` high | nets |
| 6 | words of a burst follow each other every 1.44 µs, or a multiple of 0.18 µs more if the memory uses `WAIT-` | simulation |
| 7 | `AS-` about 114 ns, `DS-` about 212 ns without `WAIT-` | simulation |
| 8 | `R/W-` goes low only after `AS-` has gone low | simulation |
| 9 | `AD0` in the address phase of the controller has no meaning | nets |
| 10 | one sector: 4 bus grants of 64 words, with pauses of about 12-15 µs (estimated from the instruction times) | firmware |
| 11 | Read Detailed Status (`03h`): one grant with 3 words | firmware |
| 12 | Read Extended ID (`16h`) at boot: one grant with 12 words from `00FEB4h` | firmware |
| 13 | a single word is written twice to the same address, first with a wrong value | firmware |
| 14 | `BAO-` high during the grant, then a short low pulse at its end; `BUSREQ-` goes high only after `BAO-` went low | nets, simulation |
| 15 | the controller starts a request only while `BAI-` and `BUSREQ-` are high. It also repeats requests of other modules on `BUSREQ-` (U127D), so a low level alone does not show who asks | nets, simulation |
| 16 | `INT2-` low until the end of the acknowledge transaction (status 7), identifier on all 16 lines, `IEO2` low until the write to `8010h` | nets, simulation |
| 17 | the interrupt request comes before the status changes to "done" | firmware |

If a prediction fails, the suspects are, in this order: the models of Z80 and DMA, the clock phase,
a measuring error in the net list, a mistake in this text.

### Result of the comparison

Done in December 2026; the predictions above were not changed. The captures were recorded in January 2016 during the power-up
test of the CPU (firmware 1.2): three parts of about 37 ms, 8 ns resolution, with `S0-S4`, `AD0-AD15`, `R/W-`, `B/W-`, `AS-`,
`DS-`, `BAI-`, `IEI2`, `ME-` and `BUSREQ-`. The time between the parts is unknown.

| # | Result |
|---|---|
| 1 | **confirmed**: reads `FFA5h`, the upper byte stays high |
| 2 | **confirmed**: `F1h`; bits 4 to 6 are 1 in all 17 status reads |
| 3 | **confirmed**: `F1h` turns into `71h` after command `04h`, `FDh` into `7Dh` after command `03h`, both read 10 µs after the write |
| 4 | **confirmed as far as visible**: `7Dh`, then `F1h`. The changes from `71h` to `F1h` and from `F1h` to `FDh` lie between the parts |
| 5-15 | **not in the captures**: `BUSREQ-` and `BAI-` are high all the time, the controller never was bus master |
| 16, 17 | **not in the captures**: the test uses no interrupts, `INT2-` was not recorded |

What else the captures show:

- **Bus clock.** The delay loop of the CPU firmware takes 3600.3 ns for 20 clocks (18 of the instructions and 2 wait states
  of the EPROM, one per fetch). That is 180.0 ns or 5.56 MHz, as derived from the schematics.
- **A command during the start-up waits.** After command `04h` the status was still `71h` 22 ms later. A controller in its main loop
  takes a command within about 0.2 ms, so the drives were still in their spin-up time (section 2.2).
- **The drive was not ready.** The restore ended with `FDh`. The firmware reports an error here only if `READY` of unit 0 stays away for
  two times 2.2 s. Command `03h` was still running after 33 ms without a bus request; with a ready drive it would send its
  3 words at once. This fits a missing drive as well as a connected drive that does not get ready. The captures cannot separate the
  two cases, and the detailed status could not either: the firmware reports the same error `10h` for both.

Two deviations, both on the side of the CPU or of the recording, not of the WDC:

- **Write cycles.** The model of the CPU held `DS-` low for 360 ns. The real CPU board pulls it only 464 ns after `AS-`, for 56 to
  64 ns, and the data disappears 8 ns later; it is valid long before. The model now uses these times with the shortest values, and the
  figures show them. All checks still pass. The registers U18 and U19 write only while both of their write inputs are low; the
  second one (`WE1-`) ends with `DS-`, before the data is gone.
- **Read data.** The simulation has the data on the bus 55 ns after `DS-`, the captures show it after 256 to 264 ns. This is probably the
  recorder: after two changes in a row it practically never shows another one within the next 14 samples, and it shows
  half-finished values standing still for 128 or 256 ns. The 264 ns are therefore only an upper limit.

## Appendix B: How far the simulation can be trusted

    cd simulation
    python3 scenarios.py                  # all checks and timing diagrams, about a minute
    python3 ../theory/figures.py        # block, sequence and format diagrams

With the option `--de` both programs draw the pictures of the German version into `theory/de`. Their texts are in `theory/lang.py`; after a change
of a text in a picture the translation there has to follow.

| Part | Source | Trust |
|---|---|---|
| connections, jumpers | `netlist/nets.csv`, `pins.csv`; fitted jumpers | measured |
| PROMs | `firmware/WDC/u22.bin`, `u31.bin` | read from the chips |
| logic functions | data sheets | high |
| gate delays | typical values for LS and S types, no variation | order of effects reliable, single nanoseconds not |
| Z80, DMA | bus cycles from the data sheets; the DMA cycle length is the one programmed by the firmware | good; the exact start of the DMA after `RDY` can differ by a clock |
| Z80 clock phase | inverting clock drivers, see section 8.1 | confirmed by the Zilog schematic of the CPU board |
| host CPU, host memory | register accesses with the times of the signal captures, the rest generic Z8000 transactions | only the reaction of the board counts |
| drive | ideal clock and data, no noise, no start-up time of the read amplifier | the logic is tested, not the margins |

Not simulated: the firmware itself, CTC and PIO inside, seeks, power-up, and analogue effects.

## Appendix C: Connector P2 and what its pins really do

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
| A7 | 14 | `CWD0-` | PIO PA0, driver U59-18 | `DIRECTION` (measured) |
| B8 | 15 | `CWD1-` | PIO PA1, driver U59-16 | `STEP` (measured) |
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

Two details of the wiring (measured):

- `BI-DATA`: the output pair of the driver U49 (pins 8, 9) and the input pair of the receiver U48 are connected, and go to P2-B17
  (`BI-DATA`, U49-8) and P2-A16 (`BI-DATA-`, U49-9). `WRITE-CLK` is U49-13 to P2-B13.
- The control bus CB0-CB7 is driven while PA2 = 1 and `CYACK-` or `ATTN-` is low. The adapter ties `CYACK-` to GND for this. Path of PA2: E32,
  U59, U46, output enables of U15 and U6. U59-14 also drives `DIRECTION-`, low while the controller drives the bus.

## Appendix D: Contents of the sequencer PROMs

Both are 512 x 4 bit PROMs. Counters U32, U23 and U14 supply the address, which is
the word number within the current sector. The chip select of U22 is the inverted
output of the read flip-flop U78-1, the one of U31 that of the write flip-flop U78-2.
**U22 is therefore the read sequencer and U31 the write sequencer** (proven). A third PROM socket (U13) is empty.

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

## Appendix E: The backplane

From the backplane schematic in `CircuitDiagrams/S8000_Backplane`; all 96 signal names of P1 agree with it. The WDC sits in slot 3 (J13, drive cable at
J23 according to the hardware manual). The daisy chains run from slot to slot, and a jumper field per slot (E13 for J13)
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
