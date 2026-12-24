# S8000 WDC Emulator: plan and status

`[ ]` open · `[x]` done · **(O)** Oliver · **(C)** Claude

## To be clarified

- [x] (O) **Dual-port RAM:** IDT7130SA100P, one piece available
- [x] (O) **Stock checked** (photos of 2026-12-24): all ICs except the ATmega (not on the photos), sockets, connector and C945 are at hand
- [x] (O) **Other parts:** connector, 20 MHz crystal, 3 resistor networks 4x 4.7 kohms (5 pins), 8 single 4.7 kohms resistors and 2 DIP-24 sockets for the RAM are available
- [x] (O) **Transistor and decoupling capacitors:** C945 (18 pieces), about 30x 100 nF and 100 µF electrolytic capacitors (9x 10 V, 1x 16 V) are available
- [ ] (O) **Still to check:** 2x 22 pF; do the networks have a common pin?
- [ ] (O) **Support in the cage:** the board does not reach the card guides and is held by the connector only. How can it be supported?
- [ ] (O) **Documents about the ECC memory board?** Open points are refresh, `WAIT-` and the longest permitted time between `AS-` and `DS-`

## Step 0: preparation

- [x] (C) Documents, firmware, CPU boot code and CPU schematic studied
- [x] (C) Directory and working documents created
- [ ] (O) Review the documents

## Step 1: ATmega1284P

- [x] Bus logic decided: TTL
- [x] (C) Timing estimated with the available parts
- [x] (C) Timing checked against the data sheets; the only weak point is the write pulse at the RAM
- [x] (C) Schematic, version 0.3 with drawn wires and buses
- [x] (C) Bill of materials [BOM.md](BOM.md)
- [ ] (O) Review the schematic
- [x] (C) Placement plan [ASSEMBLY.pdf](ASSEMBLY.pdf) and wiring list [WIRING.md](WIRING.md)
- [x] (C) Simulation of board, ATmega and firmware ([simulation](simulation/README.md))
- [x] (C) Self test firmware for the finished board, runs in the simulation ([firmware/selftest](firmware/selftest/README.md))
- [x] (C) Emulator firmware: portable core and hardware of stage 1, boots in the simulation ([firmware](firmware/README.md))
- [x] (C) Z8000 test program, 40 tests, passes in the simulation ([testprogram](testprogram/README.md))
- [x] (C) S8000 simulator: the original CPU firmware 1.2 boots the test program from the ATmega firmware ([s8000sim](s8000sim/README.md))
- [ ] (O) Run the self test on the finished board
- [ ] Build the slave part, test levels 1 to 3
- [ ] Bus master, test level 4
- [ ] Boot and test program on the real machine, test levels 5 and 6
- [x] (C) Test mode with changed bus timing, checked in the simulation ([testprogram](testprogram/README.md#bus-timing))
- [ ] Check the timing with the test program on the real machine: menu `T`, then `L`
- [ ] **Checkpoint:** all tests passed, only then step 2

## Step 2: board with SD card

- [ ] Choose the processor (probably an STM32 with SDIO)
- [ ] Interrupt logic, from the start of the design (notes in [STAGE1_CONCEPT.md](STAGE1_CONCEPT.md#not-in-stage-1)), and its test on the real machine
- [ ] Plan the rest after step 1

## Decisions

- 2026-12-24: Two steps, first ATmega1284P, then SD card (Oliver)
- 2026-12-24: Z8000 tools from `~/git/ZEUS-WEGA/host` (Oliver)
- 2026-12-24: Bus logic made of TTL parts (Oliver)
- 2026-12-24: Perforated board 100 x 160 mm (full Eurocard, according to the photo), P1 only, P2 is not used (Oliver)
- 2026-12-24: The CPU firmware is 1.2 and stays unchanged (Oliver)
- 2026-12-24: The bus cannot be probed. The test program checks the timing through edge cases (Oliver)
- 2026-12-24: `SignalCaptures` may be used. Here they were only used for the cycles of the CPU. The comparison with the diagrams of the
  theory of operation comes at the end (Oliver)
- 2026-12-24: Everything through hole, wired by hand, no SMD (Oliver); later exception: the two 470 ohms resistors
- 2026-12-24: Full address decoder that only reacts to the address of the board (Oliver)
- 2026-12-24: Header for measurements only prepared, fitted when needed (Oliver)
- 2026-12-24: Everything in git is English (Oliver)
- 2026-12-24: Code that stage 2 can use again is kept free of hardware access, in `firmware/core` (Oliver)
- 2026-12-24: File system image with `wegafs.py` from ZEUS-WEGA (Oliver)
- Installed in the machine: TCC, ECC memory controller, 1 MB RAM (Oliver)

- 2026-12-24: The test runs as a tool of its own in this tree; the ATmega firmware is its argument. Z8001 core from the MAME branch of Oliver
- 2026-12-24: No interrupts in stage 1, the board has no logic for them. They come with stage 2 (Oliver)

## Findings

- **The status decoder of the original (U79)** also evaluates `S4`; this was adopted. `ME-` only goes to the Z80 PIO there, not to the decoder.
- **IDT7130SA100P:** fits, only the length of the write pulse has no reserve (55 ns needed, 56 to 64 ns available). Use a socket; the
  55 ns version needs only 30 ns and is pin compatible.
- **Write cycles of the CPU** have a `DS-` of only 56 to 64 ns, and the data disappears 8 ns later. Take the data over with the falling
  edge. The CPU model of the WDC simulation (`bench.py`, `host_io`) assumes about 360 ns: keep this in mind for the later comparison.
- **`WAIT-` has no effect on I/O** (net list of the CPU board): register accesses cannot be slowed down, so the ATmega alone is not enough.
- **First status after a command:** the CPU can read it 1.6 us after the end of the write (calculated from the cycles; 5.2 us in the captures). Polling in the
  main loop was too slow, the CPU saw the old "done". Bit 7 is now cleared by the interrupt INT0 at `RAMINT-`, in time down to 0.7 us.
- **Levels:** the bus side stays at 5 V in both steps. The STM32 (3.3 V) needs level shifters between bus logic and processor.
  The ATmega is not entirely uncritical either: LS outputs guarantee 2.7 V, it needs 3.0 V for a high level.
- **Monitor command `I`** reads and writes ports. Registers and status can be tested without booting.
- **The boot code reads a file system**, not block 0. The test program is called `boot` and lies in it as an s.out file.
- **MAME branch with a WDC** ([MattisLind/mame, `s8000-development`](https://github.com/MattisLind/mame/tree/s8000-development)): emulates the host
  interface only, no Z80, no DMA chips. Useful for ZEUS; our test program runs in [s8000sim](s8000sim/README.md). Its status values clear bits 5
  and 6 (`99h`), the original reads them as 1 (`F9h`).
