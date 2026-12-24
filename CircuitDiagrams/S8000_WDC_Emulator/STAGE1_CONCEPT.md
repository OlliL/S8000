# Stage 1: test setup with an ATmega1284P

Proposal, nothing is built yet.

Fixed: bus logic in TTL, everything through hole, perforated Eurocard (100 x 160 mm) wired by hand, only connector P1, ATmega1284P in DIP-40, CPU firmware 1.2
unchanged, complete address decoding.

## 1. Division of work

Rule: **the ATmega does everything by program; TTL only where it is too slow or where the bus needs strong drivers.** The first count of
25 parts copied the original block by block and is obsolete.

| Task | Who | Why |
|---|---|---|
| decide "this is my address" and open the drivers | TTL | time, see [BUS_REQUIREMENTS.md](BUS_REQUIREMENTS.md), section 1 |
| hold the registers and the status for the CPU | dual-port RAM | the CPU writes and reads one side at any time, the ATmega uses the other side when it has time |
| clear bit 7 after a command | program, interrupt INT0 | the next status read can follow after 1.6 µs, 32 clocks |
| bus master: `AS-`, `DS-`, addresses, data | program | the ATmega sets the pace |
| bus request, order of release | program, one gate for `BAO-` | see below |

### Parts

"Stock" is Oliver's list, about 10 years old, still to be checked.

| No. | Part | Stock | Task |
|---|---|---|---|
| 1 | 74LS374 | 4 | store `AD0-AD7` with the rising edge of `AS-` |
| 2 | 74LS374 | as 1 | store `AD8-AD15` with the rising edge of `AS-` |
| 3 | 74F04 | 2 | invert the stored `A0-A4` for the RAM (reason: interrupt output, see below); `R/W-` inverted |
| 4 | 74HCT688 | 2 | `A8-A15` = `80h`, enabled by number 13 |
| 5 | 74HCT138 | 3 | `A5-A7` = 0 (output 0), enabled by the 688 |
| 6 | 74F32 | **1** | buffer for `RESET-`; write pulse; enable of the slave 245; `BAO-` |
| 7 | 74F08 | 2 | enable of the slave 245; 3 gates as buffers for `BUSREQ-`, `WAIT-`, `BAI-` to the ATmega |
| 8 | 74F245 | 7 | bus `AD0-AD7` to the dual-port RAM |
| 9, 10 | 74F245 | as 8 | bus `AD0-AD15` to the ATmega, bus master only |
| 11 | 74LS374 | as 1 | `AD16-AD23`, bus master only |
| 12 | 74F244 | 7 | `AS-`, `DS-`, `R/W-`, `B/W-`, `S0-S2`, `S4`, bus master only. `S3` = 1 comes from the termination |
| 13 | 74HCT138 | as 5 | bus status 2 with `S4` = 0, the same circuit as U79 of the original board |
| - | IDT7130SA100P | 1 | registers `8000h-8010h` |
| - | NPN transistor C945 | 18 | `BUSREQ-`, open collector, 20 mA; base: 2.2 kohms from the ATmega, 10 kohms to ground, so it is off during reset. Check the pins of the type before soldering |
| - | 3 resistor networks 4 x 4.7 kohms, 8 single resistors 4.7 kohms | 3 + 8 | pull-ups at the two data ports of the ATmega, behind the three F08 buffers and at the interrupt output of the RAM |
| - | crystal 20 MHz, 2 capacitors 22 pF | yes | clock of the ATmega |
| - | 2 sockets DIP-24, 15.24 mm wide, end to end | yes | socket for the RAM (DIP-48) |

A 74x534 would replace numbers 1 and 3, but there is none.

**Pull-ups:** F, LS and the RAM guarantee only 2.4 to 2.7 V for a high level, the ATmega needs 3.0 V. The pull-ups raise the level.
With 4.7 kohms and 50 to 100 pF this takes about 60 to 120 ns, so the program waits 3 clocks before it reads the port. The bus lines `BUSREQ-` and
`WAIT-` rest at only 3.0 V, therefore they go through an F08 gate and do not load the bus with a pull-up.

**Clock:** a crystal is enough, no other part needs the clock. At 20 MHz the fuses must select the full swing oscillator.

### Schematic

[S8000_WDC_Emulator.kicad_sch](S8000_WDC_Emulator.kicad_sch), also as [PDF](S8000_WDC_Emulator.pdf); parts list: [BOM.md](BOM.md). The numbers in the table are the
part numbers U1 to U13; U14 is the RAM, U15 the ATmega. Resistors keep the board passive while the ATmega is in reset or empty:
all bus drivers off, no bus request, `BAI-` passed on to `BAO-`. `CAI/CAO`, `MMAI/MMAO`, `IEI3/IEO3` and `IEI1/IEO1` are passed through as on the original.

### Gates

| Signal | Equation (active low signals end with `-`) |
|---|---|
| `SEL-` | output of the 138; also chip enable of the RAM |
| RAM write input | `R/W-` or `DS-` |
| RAM output enable | not `R/W-` |
| enable of the slave 245 | `SEL-` or (`DS-` and `R/W-`); direction: `R/W-` |
| `BAO-` | `BAI-` or own request |

### Timing with these parts

Worst case from the data sheets (TI: SN74F04/F08/F32/F245, SN74LS374, SN74HCT138, CD74HCT688; IDT7130), CPU values from the captures.
The HCT688 on hand is from Philips, its values were not looked up.

| Path | Worst case | Available | Result |
|---|---|---|---|
| address before `AS-` high (LS374) | 20 ns | 32-40 ns | good |
| address after `AS-` high (LS374) | 0 ns | 8 ns or more | good |
| `AS-` high to `SEL-`: 28 + 42 + 42 | 112 ns | - | - |
| plus RAM access 100 and F245 7: data ready | 219 ns after `AS-` high | 460 ns | good |
| `DS-` low to data on the bus: F08 6.6, F32 6.6, F245 9 | 22 ns | 264 ns | good |
| write: select to end of write | 90 ns | more than 400 ns | good |
| write: data before end of write | 40 ns + 7 ns F245 | more than 300 ns | good |
| write: end of the pulse at the RAM (F32) against the end of the data (hold of the bus + F245) | 6.6 ns | 8 + 1.7 ns | 3 ns left |
| **write: pulse at the RAM** | **55 ns** | 56-64 ns, F32 may change it by up to 4 ns | **no reserve** |

The last line stays the only weak point. The test program checks it; the way out is the 55 ns version of the RAM.

### Space

Perforated board of Oliver, about 62 x 39 holes in the 2.54 mm grid (counted in a photo), that is a Eurocard of 100 x 160 mm. P1 sits on
the short side. Its three rows of pins fit the grid; the two mounting holes have to be drilled.

Placement: [ASSEMBLY.pdf](ASSEMBLY.pdf), component side and mirrored solder side. Wires from hole to hole: [WIRING.md](WIRING.md), generated from the
net list of the schematic. All parts fit, with a capacitor at every IC. Free for the interrupt logic: about 11 x 5 holes below the ATmega and
the corner around `R3`/`R8`, enough for one or two small ICs.

The original board is 280 x 233 mm. A Eurocard only reaches the guide rail on one side; this rail and the tight connector hold it.

**The decoder reacts only to `8000h-801Fh` with bus status 2 and `S4` = 0** and uses all address bits from `A5` to `A15`. The original decodes `A4-A15` and
answers in the same 32 addresses, because its C/S register repeats up to `801Fh`. The other I/O addresses in the machine are not touched: `FFxxh` (CPU
board), `0040h-007Fh` (TCC), `7F00h` (SMC) and `80F0h` (MDC, written by the power-up test of the CPU firmware).

**Without a dual-port RAM** one 74x541 replaces the RAM and its 245, the ATmega shows the status on a port and catches each write by
polling. That is possible, but reading back a register works only for a few microseconds after the write, and every poll has a deadline.

### The dual-port RAM IDT7130SA100P

1K x 8, 5 V, DIP-48, 100 ns. One piece is available. Values from the [IDT data sheet](https://www.komponenten.es.aau.dk/fileadmin/komponenten/Data_Sheet/Memory/IDT7140.pdf):

| | 100 ns part needs | CPU gives | Result |
|---|---|---|---|
| read: access from chip enable | 100 ns | about 460 ns from `AS-` high to the latest time for data, less about 100 ns for the decoder | large reserve |
| write: chip enable and address to end of write | 90 ns | more than 400 ns | large reserve |
| write: data to end of write | 40 ns | more than 300 ns, if the 245 opens before `DS-` | large reserve |
| write: data after end of write | 0 ns | 8 ns, less the difference between gate and 245 | small |
| **write: pulse width** | **55 ns** | **56-64 ns** (measured, 8 ns resolution) | **no reserve** |

- The chip enable comes directly from the decoder, only the write input gets `DS-`. The slave 245 opens early for writes, and for
  reads only with `DS-`. The output enable of the RAM is `R/W-` inverted.
- The guaranteed pulse width is a worst case value (temperature, supply); a typical part should be faster. So the 100 ns part is good
  for the start. It goes into a **socket**. The test program writes and reads back all registers with all patterns, and this finds
  exactly this error. The faster versions have the same pins: 55 ns needs a pulse of 30 ns, 35 ns less.
- **Interrupt output:** a write of the left side to the highest address (`3FFh`) sets `INT` on the right side. With inverted address lines
  (F04) register 0 lies there. The ATmega sees the command without reading the RAM; it clears `INT` by reading this address.
- **Same address at the same time:** one side loses. So the ATmega reads the registers only after `INT`, and it repeats its writes to the status
  or looks at `BUSY`.
- The outputs carry only 4 mA. The 245 to the bus is necessary.

### Bus request

The TCC in slot 4 is a bus master too and gets its grant through our slot. The ATmega looks at `BAI-` and `BUSREQ-`, and if both are
high it requests with interrupts switched off. If the TCC requests at the same moment, we are in front of it in the chain and it waits.
E13B must be open as soon as the wired board is in the slot, also for the steps without bus master: U6 drives `BAO-` all the time.

### Not in stage 1

Interrupts. The CPU firmware and the test program work without them, ZEUS needs them. E13D stays fitted, `IEI2`/`IEO2` stay open on the board.

Notes for stage 2 (estimate, no schematic yet):

- In TTL like the original: about 5 to 6 ICs (two registers for the identifier, a dual flip-flop, 2 to 3 gate ICs) and a transistor for `INT2-`.
- With the identifier from the processor: about 2 to 3 ICs. The chain `IEI2`/`IEO2` must work during its reset too, and the write to `8010h` that ends
  the interrupt needs a latch, because `DS-` is only 56 to 64 ns low.
- "Requested" and "under service" must be two separate states: ZEUS writes the next command before it acknowledges the last
  interrupt. If the acknowledge cleared a new request, ZEUS would hang. More rules for ZEUS are in
  [EMULATOR_NOTES.md](../../firmware/WDC/EMULATOR_NOTES.md#1-emulate-the-controller).
- The ATmega of stage 1 has no free pin for it.
- Open: how long the CPU waits for the identifier in the acknowledge cycle, and whether `WAIT-` works there.

**Bus master speed** (simulated): about 2.5 µs per word, the original needs 1.44 µs. A bus grant therefore ends after 32 words instead of 64.

## 2. Disk contents without a disk

The drive must look like 600 x 3 x 24 = 43,200 blocks. The ATmega has 128 KB of flash and 16 KB of RAM:

| Blocks | Source | Use |
|---|---|---|
| file system with the file `boot` | flash, read only | boot |
| a small window, 16 blocks (8 KB) | RAM | write and read back |
| all others | calculated from the block number | proves that cylinder, head and sector arrive correctly, over the whole disk |

A write to a calculated block is compared with the expected pattern and otherwise reported as an error.

## 3. How the test program is loaded

The CPU firmware reads a file system itself. It does not start block 0:

1. Command `16h`: geometry to `00FEB4h`.
2. Block 2: inode 2, the root directory (block = (inode number + 15) / 8).
3. The directory block; search for the name `boot`.
4. The inode of `boot`, then its blocks. A file of more than 10 blocks (5 KB) has an indirect block; the test program needs it.
5. The file must have the magic number `E707h` (s.out, not segmented). The code is copied to address 0 and started at its entry point.

The stages before it also use the emulator: the power-up test writes `A5h` to `8001h` and sends `04h`.

The image therefore contains one inode block, one directory block and the file. `wegafs.py` from the ZEUS-WEGA project builds it, see [firmware](firmware/README.md).

**Tools:** C compiler, assembler and loader from `~/git/ZEUS-WEGA/host`, see [testprogram](testprogram/README.md). The original firmware loads and starts
the result in the [simulator](s8000sim/README.md); not yet tested on the machine.

At the start of the program the monitor PROM and RAM are switched off. It needs its own output routine for the serial port and its own
program status area as soon as it uses interrupts.

## 4. Test steps

Each step needs the one before.

| Step | Needs | Test | Passed if |
|---|---|---|---|
| 1 | nothing in the machine | board on the bench, supply and outputs | all bus drivers are off without a program and during reset |
| 2 | slave logic | monitor command `I`: write `8001h`, read it back, read `8010h` | `A5h`, `F1h` |
| 3 | slave logic | power-up test of the CPU firmware | `WDC` is printed, no error 1000 to 1002 |
| 4 | arbitration, bus master | command `15h`, then `16h` with the monitor, look at the memory with `D` | right data at the right address, neighbours unchanged |
| 5 | as 4 | boot | the test program reports on the terminal |
| 6 | as 4 | test program, polled | see below |
| 7 | interrupt logic, stage 2 | test program with interrupts | right identifier, no lost or additional interrupt |

What the test program shall cover ([testprogram](testprogram/README.md) lists what it does; "recovered" is still missing):

- every command code `00h` to `1Fh`, also those that must be rejected, and unit numbers that do not exist
- status sequence: bit 7 low directly after the write, then accepted, then done
- reading and writing with 1 word, less than a sector, 1 sector, many sectors, over the end of a track and of a cylinder
- host addresses in several segments and over a 64 KB boundary, with guard words before and behind the buffer
- forced errors: detailed status, "recovered", drive not ready. The emulator needs a way to switch them on
- endurance run with random requests and a count of the errors

### Timing without access to the bus

Nobody can put a probe on the bus while the board is in the cage. So the test program and the emulator measure together:

| Risk | How it is tested |
|---|---|
| lost writes | registers written with `OUTIB`, faster than any driver does it (about 1.8 µs per byte). All registers are read back and compared |
| wrong read data | very many reads of `8001h` with changing patterns, each compared; status polling during a transfer |
| bit 7 too late | status read directly after the write to `8000h`; it must never show the old "done" |
| margin as bus master | the ATmega makes this timing by program. A test mode changes the lengths of `AS-`, `DS-` and the setup times step by step until errors appear. The normal values must be far from the limit |
| bus arbitration | the CPU runs memory accesses and counts during the transfers; guard words show wrong addresses |
| transceiver conflicts, crosstalk | patterns with all bits changing (`0000h`/`FFFFh`, `5555h`/`AAAAh`, walking bit) |
| rare errors | endurance run |

The test mode uses command `0Ah`, which the original rejects, with a key in the word count: [testprogram](testprogram/README.md#bus-timing).

**Limits:** the program sees only wrong results, no wave forms. It cannot show how much reserve the *slave* side has, because that timing is
fixed by the hardware. This part is calculated from data sheets and the captured cycles. The layout leaves room for a pin header with
buffered signals; it is only fitted if the test program finds errors that cannot be explained otherwise.

## 5. Behaviour of the commands

The firmware manual (chapters 2 to 4) is the specification. Decided so far, as a proposal:

- `05h` and `13h` end at once with "good".
- `0Bh` and `17h` (raw sectors) come last. ZEUS does not need them.
- The start-up delay of 32 s is left out.
- Unit 0 exists, units 1 to 3 report a geometry of 0.
