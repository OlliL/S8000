# Who accesses the disk controllers, and how

What the software of the S8000 really does with the three disk controllers. The emulator has to serve these accesses, so this list is the measure
for the hardware and the firmware of [stage 2](STAGE2_CONCEPT.md).

**Read from programs, not measured** (2026-12-26). No program was run for it.

| Source | Read as |
|---|---|
| CPU firmware 1.0 (WDC only), 1.2, 2.2, 3.0, 10.1 | assembler source (1.2, 2.2), disassembly (1.0, 3.0, 10.1) |
| ZEUS 3.21: kernel drivers `zd`, `smd`, `md` and the drivers of the boot program | C source |
| SADIE 3.5: `FMT`, `MEDIA`, `TEST`, `MON`, `CRC` for each of WDC, SMD and MDC, 15 programs | disassembly |

All numbers are hexadecimal if marked with `h`. MDC is the mini-WDC.

## 1. Result

| | WDC | SMD | MDC |
|---|---|---|---|
| Ports | `8000h`-`8010h` | `7F00h` | `80F0h`, `80F2h`, `80F4h` |
| Data width | low byte only, accesses byte **and** word wide | 16 bits | 16 bits |
| Ports that are read | `8010h`, and `8001h` as presence test | `7F00h` | **none** |
| Parameters of a command | in the registers | in the host memory | in the host memory |
| End of a command | status bit or interrupt | status bit or interrupt | cleared bits in the host memory, or interrupt |
| Interrupt acknowledge | `8010h` = 0 | `7F00h` with bit 6 | `80F2h` = 0, `80F4h` = 0 |

What follows for the board:

1. **Read back is needed for `8001h` only.** No program reads another command register. Exception: our own [test program](testprogram/README.md) reads
   back all of them.
2. **All three controllers fit into one register path:** store 16 data bits and the low address bits of a write; answer a read with one 16-bit status
   word, or with `8001h`.
3. A processor that fetches every write **within 2.2 us** and has the answer ready **within 1.6 us** needs no dual-port RAM. The times are in
   chapter 5.
4. **The next command comes before the acknowledge of the last one**, in all three ZEUS drivers. See chapter 6, it is the most dangerous point.

## 2. WDC

### 2.1 Accesses

| Program | Presence test | Command registers | End |
|---|---|---|---|
| CPU firmware 1.0 | none, waits for bit 7 of `8010h` | word | polls bits 0, 3, 2 |
| CPU firmware 1.2, 2.2, 3.0 | writes `A5h` to `8001h` and reads it back **at once**, bytes | word | polls bit 7, then 1 and 3 |
| CPU firmware 10.1 | the same, and again with words (drive number) before each boot | word | as 1.2 |
| ZEUS boot program | none | word; for `16h` byte | polls 7, 0 (or 1), 3, 2 |
| ZEUS `zd` | none | word for data transfers, byte for the others | interrupt; the others polled |
| SADIE | reads `8010h`: `FFh` = no controller. Then waits for bit 7, at most 50 times | byte | interrupt; `15h`, `16h` polled |

- **Order:** the command is always the last register. The order of the others differs from program to program, so nothing may depend on it.
- Registers that a command does not need are often not written.
- `8010h` is written with 0 only. The CPU firmware does this without an interrupt, as part of the setup.
- ZEUS checks bit 7 **once** before a transfer and only prints "cntrlr may be busy" if it is 0; it sends the command anyway.

### 2.2 Commands

| Code | Command | CPU firmware | ZEUS | SADIE `FMT` `MEDIA` `TEST` `CRC` | SADIE `MON` |
|---|---|---|---|---|---|
| `00h` | null | | | all | yes |
| `01h` | read | yes | `01h` boot, `21h` kernel | all | yes |
| `02h` | write | | `02h` boot, `22h` kernel | all | yes |
| `03h` | detailed status | | after an error | all, as `23h` | yes |
| `04h` | restore | power-up test, if boot device | after an error | all | yes |
| `05h` | format | | | all | yes |
| `06h` | seek | | | `MEDIA` | yes |
| `0Ch` | set interrupt address | | first open: S = `E0h` | all, as `2Ch` | yes |
| `0Fh` | enter CE mode | | | all | yes |
| `12h` | read defect table | | | all, also as `32h` | yes |
| `13h` | rebuild defect table | | after a map error | | yes |
| `15h` | firmware ID | | | all, polled | yes |
| `16h` | extended ID | 1.2 and later | first open; boot: every call | all, polled | yes |
| `07h`-`0Bh`, `10h`, `11h`, `14h`, `17h` | see the [firmware manual](../../firmware/WDC/FIRMWARE_MANUAL.md) | | | | by operator |

Flags: `20h` interrupt; `40h` no retry and `80h` no implicit seek only by the operator of `MON`.
"All" means that the code is in all four programs; which of them depend on the operator's choice was not followed. `MON` can send any value (`INV`).

SADIE gives **every** command except `15h` and `16h` the interrupt flag, even `2Ch`, which sets the interrupt address itself. It takes the result
from the identifier (bits 8-11), not from `8010h`. No time limit was found in the wait loop.
If `16h` reports no heads for all four units, `WDCMON` assumes 605 / 600 cylinders, 3 heads, 24 sectors.

## 3. SMD controller

Port and packet are described in [STAGE2_CONCEPT.md](STAGE2_CONCEPT.md#42-host-interface).

### 3.1 Values written to `7F00h`

| Purpose | CPU firmware 1.2, 2.2 | 3.0 | 10.1 | ZEUS boot | ZEUS `smd` | SADIE |
|---|---|---|---|---|---|---|
| initialize | `0080h` | `0080h` | **`00A0h`** | `0080h` | `0080h` | `0080h` |
| table address, bytes 0, 1, 2 | `xx04h` `xx05h` `xx06h` | same | same | same | same | same |
| interrupt vector | `C207h` | `C207h` | `C207h` | `C207h` | `EA07h` | variable, operator (`SVEC`) |
| take over the packet addresses | `0001h` | same | same | same | same | same |
| start, polled | `0008h` | **`0068h`** | **`0048h`** | `0008h` | `0028h` (first open) | `0068h` (`MON`, operator) |
| start, with interrupt | - | - | - | - | `0018h` | **`0058h`** |
| acknowledge | `0040h` | same | same | same | same | same |

**One write can acknowledge, switch the interrupt and start** (`0058h`, `0068h`, `0048h`). The controller must do it in this order: acknowledge the
old end, then switch the interrupt, then start.

### 3.2 Status

- Presence: a read of `FFFFh` after `0080h` means "not installed" (CPU firmware, SADIE).
- After each of the six setup writes: wait until bit 0 (busy) is 0.
- After the setup bit 7 must be 0, otherwise the table address or the vector is missing.
- After a start: wait for bit 2, or for the interrupt. The status in bits 8-13 is compared with 3 (memory error); other errors are taken from the packet.
- ZEUS and SADIE take unit and status from the interrupt identifier. The SADIE handler additionally reads `7F00h` and then writes `0040h`.

### 3.3 Packet commands

| Code | Command | CPU firmware | ZEUS | SADIE `FMT` `MEDIA` `TEST` `CRC` | SADIE `MON` |
|---|---|---|---|---|---|
| `03h` | select, returns the drive status | 3.0, 10.1 | boot | all | yes |
| `06h` | reset fault | | boot, prepared but never sent | `FMT` | yes |
| `07h` | seek; cylinder `FFFFh` = back to 0 | power-up test | | all | yes |
| `08h` | write format | | | `FMT` | yes |
| `0Ah` | write | | yes | all | yes |
| `0Ch` | read format | | | `FMT` | yes |
| `0Eh` | read | yes | yes | all | yes |
| `0Fh` | size | yes | yes | all | yes |
| `00h` `01h` `02h` `04h` `05h` `09h` `0Dh` | null, write / read RAM, priority select / release, write / read long | | | | yes |

Flags in the high byte: `0100h` no offsets, `0200h` no correction, `0400h` no retry; only by the operator of `MON`.

**The ZEUS boot program needs `03h`:** it asks for the drive status and then wants bit `0100h << unit` set. The CPU firmware 1.2 does not use it.

## 4. MDC

The other side of this interface is described in the [firmware manual of the mini-WDC](../../firmware/MWDC/FIRMWARE_MANUAL.md), version `0203h`.

### 4.1 Accesses

All programs start the controller in the same way:

| Step | Write to `80F0h` | Then |
|---|---|---|
| 1 | - | the host fills table and packets in the memory with `FFFFh` |
| 2 | `F1F1h` reset | fixed delay |
| 3 | bits 16-23 of the table address | fixed delay |
| 4 | bits 0-15 of the table address | wait until the first word of the table is 0. `FFFFh` = no controller, `5555h` = self test running, `AAAAh` = EPROM, `4000h-7FFEh` = RAM error |
| 5 | `1D1Dh` version (not CPU firmware 1.2, 2.2) | fixed delay; the version is in the first word |
| 6 | `0000h` = start | wait until the two bits of the unit in the first word are 0, or for the interrupt |

- The controller must **count the writes after `F1F1h`**. The address can have any value, also `0000h` or `1D1Dh`.
- `F7F7h` moves the heads to the shipping zone (`MDCMON`, command `SHIP`). SADIE also sends it at the end of a program.
- Version: high byte `01h` = short packets, anything else = long packets. CPU firmware 3.0 and 10.1 look at bit 9 instead.
  From version `0204h` on there are two acknowledge ports.

### 4.2 Table and packets

Word 0: two bits per unit, `01` = start (unit 0 = bits 0-1). Four packets follow.
The power-up test of CPU firmware 1.2, 2.2 and 3.0 can also start a fifth, short packet (bits 8-9 = `01`) with command `12h`:

| Word | Short, 6 words | Long, 8 words |
|---|---|---|
| 0 | command | command |
| 1 | block | block, 32 bits |
| 2 | number of blocks | |
| 3 | address, bits 0-15 | number of blocks, 32 bits |
| 4 | address, bits 16-23 | |
| 5 | status | address, bits 0-15 |
| 6 | - | address, bits 16-23 |
| 7 | - | status |

Status, written by the host: interrupt vector in the low byte (ZEUS: `E2h`). For a read ZEUS adds (length modulo 512) x 128.
Status, written by the controller: error in bits 8-12, unit in bits 13-15. Bit 15 of the command is the "done" mark: ZEUS accepts a packet if the
error is 0 **or** this bit is set.

CPU firmware 1.2 and 2.2 can only build short packets. A controller for them must report a version `01xxh`, or recognize the missing `1D1Dh`.

### 4.3 Commands

| Code | Command | CPU firmware | ZEUS | SADIE |
|---|---|---|---|---|
| `00h` | drive ready | | boot | `MON` |
| `01h` | read drive parameters | | yes | all |
| `02h` | write drive parameters | | | all |
| `05h` | read defect map | | | `MON` |
| `10h` / `11h` | read / write | `10h` | yes | all |
| `12h` | unknown, in the fifth packet of the power-up test; firmware `0203h` rejects it | 1.2, 2.2, 3.0 | | |
| `13h` | home | | | all |
| `14h` | format a track | | | `FMT` |
| `15h` | seek | | | `MON` |

Flags: `0100h` interrupt (ZEUS kernel, SADIE), `0200h` no sector map (SADIE `FMT` and `MON`).

### 4.4 Acknowledge

| Program | `80F2h` = 0 | `80F4h` = 0 |
|---|---|---|
| ZEUS `md`, version below `0204h` | last access of the handler | - |
| ZEUS `md`, version `0204h` and later | **first** access of the handler | last access |
| SADIE | in the handler | directly behind it, 2.2 us later, for every version |

## 5. Shortest times

Calculated from the instructions, 5.56 MHz, not measured. They agree with [BUS_REQUIREMENTS.md](BUS_REQUIREMENTS.md).

| Sequence | Where | Time |
|---|---|---|
| write, write | WDC registers, all CPU firmware versions; `80F2h` and `80F4h` in SADIE | 2.2 us |
| write command `8000h`, read `8010h` | all CPU firmware versions | 1.6 us: bit 7 must already be 0 |
| write `8001h`, read `8001h` | power-up test, CPU firmware 1.2 and later | 1.6 us or a little less: the new value must be there |
| write `7F00h`, read `7F00h` | CPU firmware 1.2, 2.2, 10.1 | 1.6 us: busy must be set, or the old end cleared |
| read, read | all polling loops | not critical, the value stays |

CPU firmware 3.0 puts two `NOP` between write and read of `7F00h`, the others do not.

## 6. The next command comes before the acknowledge

The interrupt handlers of ZEUS start the next transfer first and acknowledge the finished one as their **last** action:

| Driver | Starts with | Acknowledges with |
|---|---|---|
| `zd` | registers, `21h` / `22h` to `8000h` | `8010h` = 0 |
| `smd` | `0018h` to `7F00h` | `0040h` to `7F00h` |
| `md` | `0000h` to `80F0h` | `80F4h` = 0, old versions `80F2h` = 0 |

A real drive needs milliseconds, so the acknowledge always came first. A processor with the block already in its RAM can be ready
**before** the acknowledge. If the acknowledge then clears the new request, ZEUS waits for this disk forever.

**Rule for the firmware:** after the interrupt has been taken by the CPU, the next one is only requested after the acknowledge. The next command may
already be worked on, but its end is held back, for `7F00h` also bit 2. The MAME model of the SMD controller does not even start the next command
before the acknowledge; that is the simplest way.

SADIE is the opposite case: it acknowledges in the handler and starts afterwards. Polling programs acknowledge before the next start.

## 7. What the firmware must be able to do

| | Needed for CPU firmware 1.2 and ZEUS | Additionally for SADIE without `MON` | Rest |
|---|---|---|---|
| WDC | `01h` `02h` `03h` `04h` `0Ch` `13h` `16h` | `00h` `05h` `06h` `0Fh` `12h` `15h` | reject |
| SMD | `03h` `07h` `0Ah` `0Eh` `0Fh` | `06h` `08h` `0Ch` | status 12 |
| MDC | `00h` `01h` `10h` `11h` `12h` | `02h` `13h` `14h` | error `09h` |

## 8. Open

- MDC: meaning of `12h`. Only an older controller firmware (`01xxh`) could tell, and none is available.
- SADIE as a test of the emulator: which program ends without error if format commands only pretend to work.
- Confirm this list with a recording: run the SADIE programs and ZEUS in MAME and log all accesses to the three controllers.
