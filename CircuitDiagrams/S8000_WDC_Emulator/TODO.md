# S8000 WDC Emulator: plan and status

`[ ]` open · `[x]` done · **(O)** Oliver · **(C)** Claude

## To be clarified

- [x] (O) **Dual-port RAM:** IDT7130SA100P, one piece available
- [x] (O) **Stock checked** (photos of 2026-12-24): all ICs except the ATmega (not on the photos), sockets, connector and C945 are at hand
- [x] (O) **Other parts:** connector, 20 MHz crystal, 3 resistor networks 4x 4.7 kohms (5 pins), 8 single 4.7 kohms resistors and 2 DIP-24 sockets for the RAM are available
- [x] (O) **Transistor and decoupling capacitors:** C945 (18 pieces), about 30x 100 nF and 100 µF electrolytic capacitors (9x 10 V, 1x 16 V) are available
- [x] (O) **Small parts:** 2x 22 pF available; the resistor networks have a common pin, as in the schematic; 3 ATmega1284P available
- [x] (O) **Support in the cage:** no problem, a rail on one side holds the board and the connector is very tight
- [x] (O) **Documents about the ECC memory board?** None; there is only a schematic of the RAM board behind it. Refresh, `WAIT-` and the longest permitted
  time between `AS-` and `DS-` stay open; the bus timing test on the real machine has to show it

## Step 0: preparation

- [x] (C) Documents, firmware, CPU boot code and CPU schematic studied
- [x] (C) Directory and working documents created
- [x] (O) Review the documents

## Step 1: ATmega1284P

- [x] Bus logic decided: TTL
- [x] (C) Timing estimated with the available parts
- [x] (C) Timing checked against the data sheets; the only weak point is the write pulse at the RAM
- [x] (C) Schematic, version 0.3 with drawn wires and buses
- [x] (C) Bill of materials [BOM.md](BOM.md)
- [x] (O) Review the schematic
- [x] (C) Placement plan [ASSEMBLY.pdf](ASSEMBLY.pdf) and wiring list [WIRING.md](WIRING.md)
- [x] (C) Simulation of board, ATmega and firmware ([simulation](simulation/README.md))
- [x] (C) Self test firmware for the finished board, runs in the simulation ([firmware/selftest](firmware/selftest/README.md))
- [x] (C) Emulator firmware: portable core and hardware of stage 1, boots in the simulation ([firmware](firmware/README.md))
- [x] (C) Z8000 test program, 40 tests, passes in the simulation ([testprogram](testprogram/README.md))
- [x] (C) S8000 simulator: the original CPU firmware 1.2 boots the test program from the ATmega firmware ([s8000sim](s8000sim/README.md))
- [x] (C) Test mode with changed bus timing, checked in the simulation ([testprogram](testprogram/README.md#bus-timing))

### Before assembly (O)

- [x] Review the schematic [S8000_WDC_Emulator.pdf](S8000_WDC_Emulator.pdf) and compare samples with [WIRING.md](WIRING.md)
- [ ] Enough wiring wire? About 18 m including waste, plus about 3 m of 0.4 mm wire for the supply (pages 3 and 4 of [ASSEMBLY.pdf](ASSEMBLY.pdf))
- [ ] **C945:** measure the pin order. The plan expects E-C-B; if yours differs, turn or bend the legs
- [ ] **Resistor networks:** pin 1 is the common pin (often marked with a dot): 4.7 kohms from there to each other pin
- [ ] **Connector P1:** drill the mounting holes, check the position of a1 and c32 (first section of [WIRING.md](WIRING.md))

### During assembly (O)

- [ ] Work through [WIRING.md](WIRING.md) with [ASSEMBLY.pdf](ASSEMBLY.pdf). The solder side is mirrored, page 2 shows it that way
- [ ] All ICs in sockets, above all the **RAM**: its write time has no reserve, perhaps the 55 ns version is needed later
- [ ] Mind the polarity of C4 (100 uF) and the notches of the ICs
- [ ] **Before any IC is inserted:** no short between +5V and GND, then apply 5 V and measure at every socket

### On the bench, not in the S8000 (O)

- [ ] Program the fuses and `selftest.hex`, run the [self test](firmware/selftest/README.md) without and with the test plug: 0 errors
- [ ] Check with a continuity tester what the self test [cannot see](firmware/selftest/README.md#5-what-the-self-test-cannot-see)
- [ ] Remove the test plug, program [emulator.hex](firmware/README.md)

### In the S8000 (O)

- [ ] Switch off, take the original WDC out of slot 3
- [ ] **Remove jumper E13B** (`BAI-`/`BAO-`) before the board goes in: its output would work against the jumper. **E13D stays fitted**
- [ ] Test levels 2 and 3: registers with the monitor command `I`, power-up test ([STAGE1_CONCEPT.md](STAGE1_CONCEPT.md#4-test-steps))
- [ ] Test level 4: bus master with commands `15h` and `16h`
- [ ] Test levels 5 and 6: `Z D`, name `boot`; the [test program](testprogram/README.md) must report 0 errors
- [ ] Bus timing: menu `T`, then `L`
- [ ] Whenever slot 3 is empty: **fit E13B again**, otherwise the TCC in slot 4 gets no bus
- [ ] **Checkpoint:** all tests passed, only then step 2

## Step 2: board with SD card

- [x] (C) First considerations and feature list: [STAGE2_CONCEPT.md](STAGE2_CONCEPT.md)
- [x] (O) Review the feature list
- [x] (C) Who accesses the controllers, and how: [HOST_ACCESS.md](HOST_ACCESS.md); firmware of the mini-WDC: [manual](../../firmware/MWDC/FIRMWARE_MANUAL.md)
- [x] (O) Choose the processor: STM32H743, latches, no dual-port RAM
- [x] Parts for register path, address selection and interrupt logic: 17 standard ICs on a Eurocard ([6.2](STAGE2_CONCEPT.md#62-bus-logic))
- [x] (C) Schematic, version 0.2: [S8000_WDC_Emulator_Stage2.pdf](stage2/S8000_WDC_Emulator_Stage2.pdf), logic checked from the net list
- [x] (C) Bus drivers with enough reserve, 5 V kept away from the processor, behaviour at power on
- [ ] (O) Review the schematic, the task list of the firmware ([6.4](STAGE2_CONCEPT.md#64-what-the-processor-does-instead-of-ttl-logic)) and the interrupt priorities (6.5)
- [ ] (C) Length of the interrupt acknowledge cycle from the Z8001 data sheet and the schematic of the CPU board
- [ ] (C) Test firmware for the reaction time, (O) run it on the processor board alone. Before anything is soldered
- [ ] (C) Load of the 3.3 V regulator on the processor board
- [ ] (C) Simulation of the bus logic with time
- [ ] Test program: read back of the registers only for `8001h`
- [ ] Test of the interrupt logic on the real machine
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
- 2026-12-26: Stage 2: the board is either a WDC or an SMD controller, never both at once (Oliver)
- 2026-12-26: Stage 2: disk images are files on the SD card, FAT or similar (Oliver)
- 2026-12-26: Stage 2: configuration in a file on the SD card instead of jumpers (Oliver)
- 2026-12-26: Stage 2: more space for the WDC (4 units, up to 32 MB each); hardware prepared for the mini-WDC (Oliver)
- 2026-12-26: Stage 2: the firmware selects the address of the board, according to the configuration file; it loads a compare register (Oliver)
- 2026-12-26: Stage 2: STM32H743 (WeAct board), SD card with SDMMC and 4 bits, latches instead of a dual-port RAM (Oliver)
- 2026-12-26: Stage 2: 16 standard ICs, no CPLD or GAL (Oliver). Three pins of the processor select the address; this replaces the compare register
- 2026-12-30: Stage 2: robust instead of at the limit, rather one IC more (Oliver). Five bus drivers LVTH in SOIC-20 on adapters, 17 ICs
- 2026-12-30: Stage 2: no FPGA, too complicated (Oliver)

## Findings

- **The status decoder of the original (U79)** also evaluates `S4`; this was adopted. `ME-` only goes to the Z80 PIO there, not to the decoder.
- **IDT7130SA100P:** fits, only the length of the write pulse has no reserve (55 ns needed, 56 to 64 ns available). Use a socket; the
  55 ns version needs only 30 ns and is pin compatible.
- **Write cycles of the CPU** have a `DS-` of only 56 to 64 ns, and the data disappears 8 ns later. Take the data over with the falling
  edge. The CPU model of the WDC simulation (`bench.py`, `host_io`) uses the same times.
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
