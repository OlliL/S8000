# S8000 WDC: plan and status

Goals: understand the board completely (description from top to bottom), a multi-sheet
KiCad 10 schematic in the style of `S8000_CPU` with a clean ERC, and
completely commented firmware (`firmware/WDC`).

`[ ]` open · `[x]` done · **(O)** Oliver · **(C)** Claude

Current state of the netlist at any time: `python3 netlist/netdb.py`

| State 2026-12-24 (list 1, groups 1–10, 20–32, lists up to 52 included) | IC pins |
|---|---:|
| Total | 2450 |
| Measured (own row or through a measured net, incl. free pins) | 2240 |
| Supply/NC per data sheet, not measured | 210 |
| Hints from old schematic and/or image | 0 |
| Without any information | 0 |

## To be clarified

- [x] (O) **List 51**: supply of P1, P2 and the clock drivers measured. 51l to 51z are dropped: all known nets have already
      been swept, the pins count as free (derived, see `netlist/swept.csv`)
- [x] (O) **List 52**: RN1-2, RN3-4, RN3-5 and RN4-2 are free
- [x] (O) **P2-A9** (`CYACK-`): 5.6 ohm to GND, measured on 2026-12-24 on the removed board: at P2-A9, U24-1 and U7-13 5.6 ohm, at
      U142-8 5.8 ohm. P2-A15 on the same terminator U24 has 146 ohm, as calculated. So this is a fault of our board and no
      connection of the circuit: probably the input U7-13 (74S08), less likely U24. The schematic stays without GND.
      The fault has no effect, because the FINCH adapter ties the line to GND anyway
- [x] (C) Take the results of lists 51 and 52 over into schematic, board and documents (KiCad must be closed):
      replace OPEN by supply or "not connected", check the polarity of the small capacitors
- [x] (O) **RN1-1**: is on +5V, not on GND (list 51); `connections.csv` corrected
- [x] (O) **Small capacitors** all between +5V and GND (list 51). GND is the lower and the right side, except at the capacitor above U116 and next to TP4: GND left
- [x] (O) **C1, C24, C58, C60** (22 uF) and **C61** (the small one next to C60) clarified on 2026-12-24: C1, C24, C58 on +5V/GND, C60 and C61 on GND/-5V
- [x] (O) **CLKDRV1, CLKDRV2**: marked HPI-1014-782 (blue hybrid module, no data sheet found). Pin 1 = +5V, 3 = input,
      5 = GND, 6 = output measured; 2 and 4 free, as at U79 and U80 of the CPU board. Dot = pin 1, at the board edge.
      Inverting according to the original schematic of the CPU board ("Z80A DRVR")
- [x] (O) **RN1-2, RN3-4, RN3-5, RN4-2**: free (list 52)
- [x] **RN7-4, -5, -6** to U49-12, -9, -8 (tracks on the back). RN7-1 to GND, derived from the measurement U49-9 → GND
- [x] (O) **RN7-2** to U49-13 measured (2026-12-24)
- [x] (O) **RN7-3**: free (derived, list 51)
- [x] (O) **P1, supply** (A/B/C 28, 29, 32 and C4, 7, 11, 15, 19, 23): measured (list 51)
- [x] (O) **P1, signals**: A15–A17, A30, A31, B13, B16, B17, B30, B31, C1, C2, C5, C16–C18, C30, C31: free (list 51)
- [x] (O) **P2, supply and all pins without a name**: supply measured, rest free (list 51)
- [x] (O) **Board size**: 280 × 233.35 mm confirmed, thickness about 1.68 mm (2026-12-24)
- [x] (O) **Distance P1 to P2**, pin 1 each: 132.7 mm, confirmed with the ruler (photos of 2026-12-24)
- [x] (O) **Position of the screws and holes**: measured on 2026-12-24 and taken over into the layout
- [x] (O) **Number of layers**: six, assumed. Not visible at the edge (photo of 2026-12-24). Inner layers with signals are
      proven (`LAYOUT.md`), number and order are not
- [x] (O) **C5** (between U4 and U5): found late in the scan, decoupling capacitor between +5V and GND like the others
- [x] (O) **List 53** (`netlist/measuring_list_53_vias.csv`): all vias measured on 2026-12-24, results in `LAYOUT.md`
- [x] (O) **Numbers C1–C61**: not printed, assigned like the ICs row by row from the top left to the bottom right

## Rules

- `connections.csv` is the authoritative source. It contains only measured facts.
- A pin with its own row counts as completely measured: what is missing there is
  not connected. Exceptions, because not measured (properly) at that time: the 28 RAMs
  2114, P1 and the two Z80 clock drivers.
- Signal names of the connectors: P2 from `connections.csv` (compared with the manual by
  Oliver), P1 from the symbol `Connector_P1_ZBI` in `../S8000.kicad_sym`, because P1
  has no rows in `connections.csv`. Both take priority over names of the old schematic.
- Old schematic and image evaluation only give hints. In case of a contradiction the measurement counts.
- Specific additional measurements go into `netlist/measurements.csv` as `yes`/`no`.
  A "no" is valuable, too.
- Oliver's board is authoritative (scans `wdc_front/back.jpg`). The photos
  `Zilog_…JPG` show a different board with different EPROMs and wires.
- Everything in git is written in English. The only exception is `THEORY_OF_OPERATION.de.md` with its pictures in `theory/de`, a translation
  that has to follow every change of `THEORY_OF_OPERATION.md`.

## Step 0: basis

- [x] (C) Import the old schematic `S8000_WDC_neu` as a source of hints (`netlist/old_schematic.csv`)
- [x] (C) Record the pinout of all IC types (`netlist/pinout.csv`)
- [x] (C) Tool `netlist/netdb.py`: merges the sources, checks for contradictions
- [x] (O) Origin of the CSV clarified: everything freshly measured, independent of the old schematic
- [x] (O) Jumper wires: present, unchanged
- [x] (C) Labels corrected: `BOM.csv` U65 (SN74S138N) and E17,E25;
      `connections.csv` U3-7 (`O7`), U18-6 and U19-6 (`B2`)
- [x] State so far committed (save point)

## Step 1: complete the netlist

- [x] (O) Scans of the back: `netlist/image/scans/Bottom_0001.jpeg`, `Bottom_0002.jpeg` (800 dpi).
      Checked: sharp, complete, about 10 cm overlap. Rotate 0002 by 180°.
      Residual distortion up to about 0.7 mm, has to be corrected locally when stitching
- [x] (O) Scans of the front: `netlist/image/scans/Top_0001` to `Top_0006.jpeg` (800 dpi, four
      directions of light), quality checked: very good
- [x] (C) Back: scans stitched, pads and vias assigned, tracks
      traced → `netlist/image.csv`, method in `netlist/image/`
- [x] (C) Back: open tracks clarified in the scan (`netlist/image/manual_corrections.json`)
- [x] (C) Assign the non-IC pads of the back (P1, P2, RN, E, C, TP)
- [x] (C) Front: aligned to the back, visible tracks traced,
      connected to the back through vias
- [x] (C) Front: tracks that disappear under ICs. Only assumed, see
      `netlist/image_uncertain.csv` (16 pairs, all measured)
- [x] **Checkpoint passed:** all 371 checkable pin pairs from `image.csv` agree with
      the measurements. 214 of them only result from the RAM rule (see
      Findings) and mainly check this rule
- [x] (O) Additional measurements, result in `netlist/measurements.csv` or `connections.csv`:
  - [x] U93-1 ↔ U93-4: connected (was missing at RN3-3)
  - [x] U43-9 ↔ U53-9: connected (was missing at U40-5)
  - [x] 16 pairs "assumed under the IC": 10 connected, 6 separate
- [x] (C) Hints compared, measuring list round 1 created (method: `netlist/planning/`)
- [x] (O) Measuring list 1 (supply): 72 pins, 34 of them hard-wired to GND or +5 V
- [x] (O) U83-1 to U83-7 connected to U82-1 to U82-7 (were missing in the CSV)
- [x] (O) Measuring list 2 as collective measurement (without resistor networks RN, check these separately).
      Completely swept nets are in `netlist/swept.csv`.
  - [x] Group 1, all questions clarified
  - [x] Group 2, all questions clarified
  - [x] Group 3, all questions clarified
  - [x] Group 4, all questions clarified
  - [x] Group 5, all questions clarified
  - [x] Group 6, all questions clarified
  - [x] Group 7, all questions clarified
  - [x] Group 8, no questions
  - [x] Group 9, all questions clarified
  - [x] Group 10, no questions
- [x] (C) Rows of the resistor networks (RN) no longer count as complete: at RN3-3
      U93-1 and 16 more pins were missing
      `measuring_list_2_groups.csv` (pins to sweep: `measuring_list_2_sweep.csv`).
      `measuring_list_2_nets.csv` is the variant with single start pins
- [x] (O) Gaps in the CSV checked against the old schematic (list 17): U124-9 and U47-9 were missing
- [x] (C) Round 1 taken over, round 2 calculated (appended in `measuring_list_2_groups.csv`)
- [x] (O) Round 2, collective measurement like round 1:
  - [x] Group 22, all questions clarified
  - [x] Group 21, all questions clarified
  - [x] Group 20 and 20b, all questions clarified
  - [x] Group 32, all questions clarified; U104-9 and U115-5 free (list 25, measured without RN)
  - [x] Group 31, all questions clarified
  - [x] Group 30, no questions; U116-3 free
  - [x] Group 29, all questions clarified (U49-8 and U49-9 one by one, because of RN7 to GND)
  - [x] Group 28, all questions clarified
  - [x] Group 27, all questions clarified
  - [x] Group 26, all questions clarified
  - [x] Group 25, all questions clarified
  - [x] Group 24, no questions
  - [x] Group 23 (these replace 11–19, regrouped: clips not on neighbouring ICs)
- [x] (O) Work through the measuring lists:
  - [x] Logic U41–U138 (without RAMs)
  - [x] List 33: specific measurements for the questions from the firmware analysis that were open at that time
  - [x] List 34: hints from old schematic and image confirmed
  - [x] List 36: P2-A19 (`MASTER_RESET-`) and clock drivers
  - [x] List 37: clock input of the DMA driver (CLKDRV1-3)
  - [x] List 35: open inputs against GND and +5 V, only U125-11, U142-16 and U142-17 on GND
  - [x] List 38: data path of the shift registers (U43, U53, U60–U63)
  - [x] List 39: 12 gate outputs with wired inputs against the open inputs
  - [x] List 41: assignment of the eight finds from list 39
  - [x] List 42: sources for U50-1/U51-1 and U60-11/U61-11, address driver U118
  - [x] List 43: the last 16 inputs against the open outputs, U141-20 (CTC CLK/TRG3) is free.
        For 43a mostly only the pins of the listed ICs were swept, the clips do not count as swept
  - [x] List 44: assignment of the finds from 43a
  - [x] List 45: U59-9 is the inverted clock from P1-B27 and goes to U59-15, U137-3, U137-11
  - [x] List 46: U104-6 feeds U104-2
  - [x] List 47: test points TP1–TP4 and LEDs DS1, DS2
  - [x] List 48: SRAM pins 10, 15, 16, 17 on all 28 RAMs
  - [x] List 49: the 21 open inputs are free; P1-A4/B4, A5/B5, A7/B7 only passed through;
        P1-A8, C8, C9, C13 free
  - [x] List 50: P2-A16 to U49-9, P2-B17 to U49-8, P2-B13 to U49-13, WAIT- of the CPU: U64-8 to U140-24
  - [x] Z80 parts U139–U142
  - [x] P1 (ZBI): measured along in groups 3–10, 20–32, rest with lists 49 and 51
  - [x] RAMs U70–U73, U80–U83, U89–U92, U99–U102, U109–U112, U119–U122,
        U129–U132, all together at the end (list 48)
  - [x] List 40: E33, E34 and E38 with the jumpers removed; net U59-14/U46-9 was only connected
        through the jumper E33–E34 and is separate. All other jumpers checked
  - [x] RN7-3
  - [x] Test points: TP1 (CPU CLOCK) to U140-6, TP2 (DMA CLOCK) to U139-7,
        TP3 (DRIVE CLOCK) to U48-4, TP4 to GND
  - [x] LEDs Dialco 555-2003 (red, 5 V, built-in series resistor), anodes on +5 V.
        DS1 (READ, at U9): cathode to E30, U22-13, U78-6. DS2 (at U25): cathode to
        E27, U31-13, U57-4, U78-8. The name DS2 is missing on our board, but it is on
        another revision (DSCF0467.JPG). Both are on sheet 10
  - [x] Jumper wires confirmed: U140-23 ↔ U54-9, U54-8 ↔ U44-18, U33-15 ↔ U24-10
- [x] (C) BOM: enter the clock drivers HPI-1014-782
      (RN5 and RN7 done: Dale MSP06C01-560G, RN7 measured in circuit 56.6 ohms)
- [x] (C) Pinout 75107: pin 11 = 2B, 12 = 2A corrected (hint from the symbol session, fits U49)
- [x] (C) Pinout 9401 checked against the Fairchild data sheet of 1975 (symbol session), correct
- [x] (O) Shunt U2: on the board E18 is opposite E10, so E18 = pin 16 … E25 = pin 9 (corrected)
- [x] **Finished when** every pin is assigned to a net or confirmed as free
      and `netdb.py` reports no anomalies

## Step 2: understand the board → `THEORY_OF_OPERATION.md`

- [x] Overall picture and block diagram
- [x] Blocks defined: assignment of every part in `SCHEMATIC_PLAN.md`, section 3. The first idea was:
  - ZBI interface (P1, U59, U69, U79, U88, U98, U128, U138)
  - Host registers and status (U1, U2, U18, U19, U20)
  - Z80 core (U140, U27, U28, U141, U142, U44, wait logic)
  - Buffer memory (28× 2114, U74, U84, U25, U26, U34, U35)
  - DMA and bus arbitration (U139)
  - Disk data path (shift registers, U52, CRC U56)
  - Disk sequencer (PROMs U22/U31, counters U14, U23, U32, U39)
  - Drive interface (P2, U8, U15, U24, U33, U40, U48, U49)
  - Clock, reset, supply
- [x] Sequences: accepting a command, reading a sector, writing a sector, host DMA, status/interrupt
      (timing diagrams from the simulation of the measured netlist, `simulation/scenarios.py`)
- [x] Figures in SysML style (`theory/figures.py`): board (1.2) and read command (1.4), reviewed with Oliver;
      sector format (6), serial/parallel converter (6.2), disk sequencer (6.3, block diagram and states), host transfer (5), C/S registers (2.2), interrupt (2.3), main loop of the firmware (3.3), reviewed with Oliver
- [x] all planned figures finished, last the system overview (1.1)
- [x] additional figures RAM map (3.4) and path of a word (4.2), reviewed with Oliver
- [x] Timing diagrams changed to the narrower font of the new figures
- [x] (O) Review `THEORY_OF_OPERATION.md`
- [x] Expectations of appendix A checked against `SignalCaptures/` (released by Oliver on 2026-12-24); result in appendix A.
      The captures contain no DMA and no interrupt, so 5 to 17 stay unchecked
- [x] Simulation: the CPU model (`bench.py`, `host_io`) has the real cycles, `DS-` low for only 56 ns in writes; figures redrawn
- [x] Evaluate the contents of the PROMs U22/U31
- [x] Memory and I/O port table, compared with the firmware (`FIRMWARE_MANUAL.md`, 7 and 8)
- [x] Nets named in a meaningful way

## Step 3: schematic in KiCad 10

- [x] (O) FINCH session finished, `S8000.kicad_sym` is committed (new WDC symbols see next item)
- [x] Check and commit missing symbols: AM29705, 6306, 9401, MDP1405, Z80 DMA and
      Connector_P2_WDC are drawn; assignment of all parts in `BOM.csv`, column 11
- [x] Sheet division defined (`SCHEMATIC_PLAN.md`)
- [x] Sheets 1–13 and root sheet drawn
- [x] ERC without errors and warnings
- [x] Exported netlist does not contradict `netlist/nets.csv` (`check_schematic.py`: 0 contradictions)
- [x] (O) Clarify OPEN connections, see "To be clarified"
- [x] (O) Review of sheets 1–13 and root sheet
- [x] Board from the photos, see step 5

## Step 5: printed circuit board in KiCad 10

Task from Oliver, 2026-12-24: tracks as on the original, replace the blue wires by tracks of their own, complete hidden spots
under the ICs to the best of our knowledge, size from the scan (800 dpi).

- [x] (C) Determine dimensions and grid from the scan
- [x] (C) Place the parts
- [x] (C) Take over visible tracks, complete hidden ones
- [x] (C) DRC, comparison with the schematic
- [x] (C) No stubs and no copper without a net: every visible track gets its connection, guessed under the ICs
- [x] (C) Take the results of list 53 over into the layout, remove the last loop with an assumed track (A8)
- [x] (C) Remove the 240 small vias that the original does not have
- [x] (O) (C) Hidden tracks on the front clarified place by place; `F.Cu` and `B.Cu` approved on 2026-12-25, no more changes there
- [x] (O) (C) Draw `Signal.inner1` (vertical) and `Signal.inner2` (horizontal) again, tracks only between pins and original vias,
      at most one track between two pins; step by step with review by Oliver. The first automatic version was dropped.
      Finished on 2026-12-27 after 61 rounds, no connection open. Rules, tools and state: `INNER_LAYERS.md`
- [x] (O) (C) Vias of **IAD0** at (45.25, 45.25) and **IAD1** at (44.25, 44.5) under U28: they have no track on the outside, so in
      the original the track must change between the inner layers there. In the replica both run straight on to U20 on `inner2` and the
      vias have no function. Decision by Oliver, 2026-12-27: it stays like this, there are more vias of this kind
- [x] (O) (C) Via of **IAD5** at (50, 53.5) under U19: its track along the upper edge to U108 starts there (round 16)
- [x] (O) (C) **IAD9**: way from the via (46, 34.25) under U44 to U118-3 or U128-17, the only one of IAD8 to IAD15 that could not be sorted in (round 18); solved in round 23
- [x] (O) (C) **STEP_DIR**: way from the via (94, 15) between U79 and U88 to the via (87.5, 3.75), on `inner2` since round 31. Complete up to U142-15
- [x] (O) (C) **Z80_D0 to D7**: data bus complete (rounds 32 to 35)
- [x] (C) Repeat DRC and comparison with the schematic with all layers (round 61: no errors, 34 known warnings, no difference to the schematic)
- [x] (O) Review of the board when everything else is finished (2026-12-27), description in `LAYOUT.md`
- [x] (C) after clarifying the open items: connect the OPEN pins, repeat the DRC

## Step 4: comment the firmware

- [x] Name the I/O ports (constants instead of numbers)
- [x] Interrupt vectors and handlers
- [x] RAM structures (event and drive records, buffers)
- [x] Comment the routines one by one, check guessed labels
- [x] Rebuild stays bit-identical (`make` in `firmware/WDC/01`)

## Documents

Every document is next to what it describes, and every fact is in one place only:

| Document | Content |
|---|---|
| `CircuitDiagrams/S8000_WDC/THEORY_OF_OPERATION.md` | how the board works; appendices: P2, sequencer PROMs, backplane |
| `CircuitDiagrams/S8000_WDC/LAYOUT.md` | the printed circuit board: what was seen and what is assumed, size, check |
| `CircuitDiagrams/S8000_WDC/INNER_LAYERS.md` | how the two inner signal layers are drawn: rules, tools, state of the work |
| `firmware/WDC/FIRMWARE_MANUAL.md` | registers, commands, ports, disk format, firmware versions |
| `CircuitDiagrams/FINCH_Adapter_Board/ADAPTER_BOARD.md` | the adapter board |
| `CircuitDiagrams/FINCH_Harddisk/FINCH_DRIVE.md` | the drive |
| `firmware/WDC/EMULATOR_NOTES.md` | ideas for a replica |

- [x] `HARDWARE_NOTES.md` split into these documents (2026-12-23)
- [x] Firmware versions: two are known, both in git (`firmware/WDC/00` and `01`)

**Not planned** (decision by Oliver, 2026-12-23): measurements on the running system. The signals are not accessible in the
cage, and there is no working hard disk. What depends on it (clock frequency, phase of the clock drivers, `READY` during seek)
stays marked as not measured in the documents.

## Findings

- **DMA addresses words:** the 12 address pins of the Z80 DMA (U139) known so far
  are connected to the bus shifted by one (DMA A0 to bus A1 and so on). This fits the 16 bit
  wide buffer memory.
- **Jumper wire modification:** /BUSACK of the CPU (U140-23) goes through the inverter U54 (9→8)
  to the enable input of the I/O decoder U44 (pin 18). Interpretation: the decoder is
  disabled while the DMA has the bus. The original track at U44-18 is visibly cut on the
  back. It came from the inverter U97 (13→12), whose input is on the
  net of U116-6. U97-12 has had no load since the modification.
- **RAM array:** in columns 1–3 the tracks of the front run from RAM to RAM
  and jump by half a pin pitch under each RAM. This connects all signals
  of a column except /CS (pin 8). Column 4 (U73 … U132) is wired differently
  on the front.
- **Interrupt chain:** U142-22 (PIO IEO) goes to U139-38 (DMA IEI), according to the image.
- **Pins without a visible track:** of 169 measured inputs with a track none is on
  GND/+5 V, of 163 without a track 29 are. A good half of the outputs without a track are
  unused (20 of 36), with a track never (0 of 39).
- **Sync byte 19h:** U52 (2521) compares with a hard-wired 19h: B0, B3, B4 high through
  RN3, the other B inputs on GND (measured). The firmware writes 19h
  as the first byte of the sector header and checks it when reading (`firmware.asm`, `ld a,19h`).
- **CRC:** the select inputs S0–S2 of the 9401 (U56) are all on GND. According to the
  Fairchild data sheet this selects CRC-16 (X¹⁶+X¹⁵+X²+1).
- **CPU /BUSREQ:** U140-25 is driven by U68-8 (74LS00), not directly by the DMA
  (U139-15). So the request goes through logic (measured).
- **I/O and memory decoder:** /IORQ of the CPU (U140-20) enables the I/O decoder U44 (pin 19).
  The inverted signal (U136-4) disables the decoder U65 (pin 5) during I/O accesses.
  It also enables the flip-flops U103A and U113A only during I/O accesses
  (/CLR), probably wait logic (nets measured, function derived).
- **R1 = 56 Ω (green, blue, black):** termination of `SYSTEMCLK` (P2-A14, U48-1) to GND.
  The opposite line `SYSTEMCLK-` (P2-B15, U48-2) has its termination in RN5-4. (GND and
  P2-A14–U48-1 measured, connection of R1 to P2-A14 visible on the back.)
- **PIO outputs to the drive (measured, all inverted by U59):** PA0 → P2-A7 (`CWD0-`,
  direction), PA1 → P2-B8 (`CWD1-`, step), PA2 → P2-A6 (`DIRECTION-`), PA3 → P2-B9 (`ATTN-`).
- **`DIRECTION-` (P2-A6) is the direction of the bus CB0–CB7:** PA2 goes directly to E32 and
  inverted (U59-14) to E33 and P2-A6. E34 leads through U46-9 to the enable of the board's own
  bus drivers U6 and U15. So the jumper selects the polarity: E33–E34 (BASF) inverted,
  E32–E34 (IMI) direct. The signal has nothing to do with the head movement (nets measured,
  meaning derived). Caution: with the jumper set the nets were wrongly one net.
- **PB0 (Fault Reset)** goes to the NOR U96-6, the other input U96-5 is on the reset
  (through U136). The output U96-4 goes
  directly to P2-A19 (`MASTER_RESET-`, measured). Reset and PB0 = 1 pull the line low.
- **Ports (measured):** 10h → CTC, 20h → PIO, 30h → clock U98-11 (host address 23–16),
  50h → U135 → clock U105-3 (DMA path).
- **Two finds from the simulation:** the one wait state of the manual only results with
  inverting clock drivers. And E35–E37 define after how many words without a sync byte
  reading starts anyway (BASF 8, IMI 16), so an unformatted sector does not hang.
- **Clock drivers:** CLKDRV1 is next to U141 and drives the DMA clock (U139-7). Its
  input (pin 3) comes from the flip-flop U103-8, whose D input U103-12 comes from U114-11
  (AND of U103-8 and U93-9, measured),
  CLKDRV2 is next to U142 and drives the clock of CPU, CTC and PIO; its input
  (pin 3) is on U59-7 and U137-2 (measured). The numbers were swapped in the old schematic,
  adapted in `netlist/old_schematic.csv`.
- **PIO PB7** reads the bus signal P1-A12 (`ME-`) through U97.
- **Jumper E38–E40 (write data to U49-5/6):** E38 comes from U47-10 (Q2), E39 from the input
  of the same flip-flop (U47-12, U57-3). BASF (E38–E40) takes the data one clock later than
  IMI (E39–E40) (nets measured, meaning derived).
- **PIO PA2 is an output:** U142-13 enables the bus drivers for CB0–CB7 through U59, E33–E34
  and U46 (firmware), so it does not read the drive select.
- **PIO PA5:** U142-9 goes to U78-12 (D of the flip-flop) and U85-12 (measured).
- **Common pull-up RN3-3:** preset and clear inputs of U93, U103, U113, U123 and
  U137, also /NMI of the CPU and IEI of the CTC. So /NMI is unused (measured).
- **RAM size:** 28× 2114 make 14 KB, 4000h–77FFh. The range 7800h–7FFFh is not populated.
- **Host registers:** U18/U19 are a 16×8 bit dual-port RAM, the 16 command registers
  xx00–xx0F (proven by nets).
- **Old schematic:** 168 nets confirmed by measurement, 26 contradict it, 146 new,
  8 add to measured nets. In the old schematic U86 is a 74S38, according to the BOM
  it is a 74S08. Details in `netlist/hints.csv`.
