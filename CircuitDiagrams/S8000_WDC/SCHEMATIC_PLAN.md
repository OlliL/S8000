# S8000 WDC schematic plan

Status: sheet division approved 2026-12-23; sheets 2 to 7 and 12 finished 2026-12-24, sheet 8 is next. The sheet assignment was made from the measured
nets (`netlist/nets.csv`, all measuring lists up to 48), the blocks in `TODO.md` and
`THEORY_OF_OPERATION.md`. It may change where nets are still open.

## 1. Style, taken from `../S8000_CPU`

| Item | Rule |
|---|---|
| Files | `S8000_WDC.kicad_sch` (root) and `S8000_WDC_01.kicad_sch` ... `_13.kicad_sch`; sheet names `S8000 WDC 01` ... |
| Root sheet | A3 (A4 in the CPU project). Sheet symbols 15.24 x 29.21 mm in one row, without sheet pins. Below them the spare gates with no-connects and the power units of all multi-gate ICs between +5V and GND. |
| Paper | A3 where the logic fits (root and sheets 1, 2, 3, 5, 6, 9 and 13), otherwise A2 |
| Grid | 1.27 mm; symbols and wires mostly on 2.54 mm. All text 1.27 mm. |
| Connections on a sheet | always drawn, no loose labels in the middle of a sheet. Local connections are wires. Many parallel lines to one connector or data path are drawn as a bus; every line has its name at each bus entry (sheet 12: bus `{P2_DRIVE}` with all P2 signals, defined as bus alias in the project). |
| Gates | A gate is mirrored (pin 10 above pin 9, for example) if this saves a crossing of its input wires. Reference and value stay above the gate. |
| Links between sheets | global labels only, always at the left or right edge, never in the middle of a sheet. Inputs in one column at the left edge (x = 59.69 mm), outputs at the right edge (x = 533.4 mm on A2, 359.41 mm on A3). |
| Sheet references | text `(Sh. n)` or `(Sh. 10,11)` outside each global label (x = 34.29 mm left; right 558.8 mm on A2, 384.81 mm on A3). The margin outside the label columns is reserved for these references; nothing else is placed there, and no reference is placed anywhere else. |
| Net names | capitals, active low as `~{NAME}`, prefixes `BUS_` for P1 and `P2_` for P2. Names say what the signal is for, not its number: `~{SEL_HOST_CS}`, not `~{PORT70}`. `SEL_` = select signal of a decoder, `Z80_` = bus and control lines of the Z80. `MEM_` = the 16-bit memory bus between RAM, word latch, converter and host transceivers; `MEM_D0-7` is the lower byte (odd addresses). `HIGH_1` to `HIGH_3` = inputs that are always 1, tied to +5V through one resistor of RN3 each. A pull-up on a real signal gets the name of the signal. Names follow the constants in `firmware.asm` where possible. The port numbers stand as text at U44. P2 lines keep the names of the handbook; their real meaning stands as text at the connector. |
| Frames of global labels | `label_size_ratio` 0.6 in the project (KiCad default 0.375, as in the CPU project), so that the negation bar does not lie on the frame |
| Comments | short notes in blue (`0 0 194`, 1.27 mm). `0 = ...`, `1 = ...` or `rising edge ...` describes the **output** and stands right of the gate, directly at the output wire. A note without a level describes the **whole gate** and stands centred above or below it, at flip-flops directly above the body on the left. No wire runs between a note and its symbol. Group titles in bold, 2 mm |
| Buses | drawn as bus with a global bus label such as `IAD[0..15]`, local labels at the entries |
| Connectors | on the last sheet as units A, B, C with global labels at the pins, without `(Sh. n)`. On logic sheets a text such as `P1 - 12C` above the wire. |
| Supply | symbols +5V and GND directly at ICs with one unit. PWR_FLAGs stand where the supply has real pins on the same sheet, otherwise ERC calls the flag unconnected: +5V and GND on the root sheet, -5V on sheet 12. |
| Decoupling | all capacitors on sheet 01 |
| Jumpers | terminals in a dashed blue box, a blue line shows the setting. The line is only graphic; an invisible label (size 0.01) on both sides makes the connection for ERC and netlist. |
| Values | short type, for example `7432`, `74374` |
| Title block | title `Zilog S8000 WDC`, date, revision, company line as in the CPU project; comment 1 names the purpose of the sheet in a few words, without IC numbers |

Differences for the WDC:

- P2 is on the drive interface sheet (12), not on the last sheet.
- The root sheet is A3, because 53 power units and 13 sheet symbols have to fit.
- **Unconnected pins** get a no-connect flag (blue X) if the measurements found no partner for them, or if they are NC in the data sheet.
- **Pins that were never measured** get a visible red text `OPEN` at the pin end and no flag, so ERC reports them. Section 6 lists
  them.
- **Active low labels:** no wire may run 2.54 mm above the text, it would hide the bar of the name.
- Pins known only from a hint (old plan, photo) are open pins too; the text is `OPEN (hint)`.

## 2. Sheets

"Units" counts symbols without power units. "Global nets" counts the measured nets that also
have pins on another sheet, without the supply.

| Sheet | Content | Paper | Units | Global nets |
|---|---|---|---|---|
| root | sheet symbols, spare gates, power units | A3 | 16 + 53 power units | - |
| 01 | Supply, clock drivers, decoupling | A3 | 64 | - |
| 02 | Z80 CPU, EPROMs, I/O decoder | A3 | 22 | 59 |
| 03 | Z80 DMA, CTC, PIO | A3 | 5 | 58 |
| 04 | Buffer RAM array, bank decoders | A2 | 30 | 33 |
| 05 | RAM control and data path | A3 | 31 | 44 |
| 06 | ZBI address and data path | A3 | 14 | 92 |
| 07 | ZBI control and bus master logic | A2 | 53 | 57 |
| 08 | Host registers and address selection | A2 | 31 | 43 |
| 09 | Interrupt logic | A3 | 22 | 36 |
| 10 | Disk sequencer | A2 | 44 | 31 |
| 11 | Disk data path | A2 | 20 | 39 |
| 12 | Drive interface | A2 | 41 | 30 |
| 13 | ZBI connector P1 | A3 | 2 | 45 |

## 3. Assignment

Every part of `BOM.csv` and every unit is on exactly one sheet; P1 and P2, which are not in
`BOM.csv`, are added. Units are named by letter as in KiCad (U59 as `74LS240_Split`, U69 as
`74LS241_Split`, see section 5). A `?` marks an uncertain assignment, see section 4. E10-E25 are the DIP shunt U2.

### Root sheet

- Spare, confirmed unconnected: U6 C, U30 C, U38 E
- Spare too, measured free with list 49: U46 B/D, U67 D, U94 B, U97 E, U104 C, U115 B, U116 A, U117 D, U127 B, U134 C
- Spare buffers of U69: D (8/12) and H (17/3), inputs measured free
- Power units: U4, U5, U6, U7, U11, U12, U21, U29, U30, U36, U37, U38, U45, U46, U54, U57, U59, U64, U66, U67, U68, U69, U75, U76, U77, U78, U85, U86, U87, U93, U94, U95, U96, U97, U103, U104, U105, U107, U113, U114, U115, U116, U117, U123, U124, U125, U126, U127, U133, U134, U135, U136, U137

None of these units has a partner on any input. All used inputs of the board have a source.

### 01 Supply, clock drivers, decoupling

All capacitors between the rails, the two Z80 clock drivers and the test points of the CPU and
DMA clock.

- Other: C1-C61, CLKDRV1, CLKDRV2, TP1, TP2

### 02 Z80 CPU, EPROMs, I/O decoder

U140 with U27/U28, memory decoder U65, port decoder U44, strobe gates, reset synchronizer
U106 with U116.

- ICs: U27, U28, U44, U65, U106, U140
- Gates: U54 D/E, U116 C/D, U133 A/B/D, U134 A/B
- Other: E4-E9, RN2

### 03 Z80 DMA, CTC, PIO

The three peripheral chips and their bus request gates.

- ICs: U139, U141, U142
- Gates: U38 F, U68 C

### 04 Buffer RAM array, bank decoders

28 x 2114, one column per bank, and the bank decoders U74/U84. `LO` = odd addresses, lower byte; `HI` = even addresses, upper byte.

- ICs: U70, U71, U72, U73, U74, U80, U81, U82, U83, U84, U89, U90, U91, U92, U99, U100, U101, U102, U109, U110, U111, U112, U119, U120, U121, U122, U129, U130, U131, U132

### 05 RAM control and data path

Bus transceivers U25/U26, word latches U41/U42, access control, wait state jumpers.

- ICs: U25, U26, U41, U42, U55
- Gates: U29 A/B/C/D, U30 A, U37 A/D, U45 A/B, U46 A, U54 B/C, U64 A/B/C/D, U75 B/C/D, U97 F
- Other: E1-E3, E41-E43 (wait states)

### 06 ZBI address and data path

Address latches and drivers, data transceivers between the bus, the internal word bus and the Z80 bus, and the gates of their enables.

- ICs: U34, U35, U98, U108, U118, U128, U138
- Gates: U30 B, U95 A, U114 A/B, U135 A/B/D

### 07 ZBI control and bus master logic

Status decoder U79, status register U88 (port 50h), control drivers U69, clock receiver U59, bus request, synchronizers and transfer timing. Largest sheet, but nearly all symbols are gates and flip-flops.

- ICs: U79, U88
- Gates: U59 E/F/G/H, U69 A/B/C/E/F/G, U75 A, U93 A/B, U94 A/C, U95 B, U96 A/D, U97 A/B/C, U103 A/B, U104 A/B/D, U105 A/B, U107 B/C/D, U113 A/B, U114 C/D, U116 B, U117 C, U123 A/B, U124 A/B/D, U127 A/D, U134 D, U135 C, U136 A/B, U137 A/B
- Other: RN3

### 08 Host registers and address selection

Board address comparator with DIP shunt U2, register decoder U3, write latches U9/U10, register file U18/U19, C/S register U20.

- ICs: U1, U2, U3, U9, U10, U18, U19, U20
- Gates: U4 A/B/C/D, U5 A/B/C/D, U6 D, U11 A/B/C/D, U12 A/B, U21 B, U30 D, U36 C/D, U37 C, U38 A, U97 D
- Other: RN1

### 09 Interrupt logic

Identifier latches U16/U17, request and in-service flip-flops, daisy chain.

- ICs: U16, U17
- Gates: U36 A/B, U37 B, U54 F, U85 B, U107 A, U115 A/D, U117 A/B, U125 A/B, U126 A/B/C/D, U127 C, U136 C/D/F

### 10 Disk sequencer

Sequencer PROMs U22/U31, word and bit counters, read, write and error flip-flops with the two
LEDs, word request to the DMA (U58, U77, U87).

- ICs: U13, U14, U22, U23, U31, U32, U39, U58
- Gates: U21 A, U38 B, U57 B/C, U66 A/B, U67 B/C, U68 A/B/D, U76 A/B/C/D, U77 A/B, U78 A/B, U85 A/C/D, U86 A/B/C, U87 A/B, U95 C, U96 C, U115 C
- Other: DS1, DS2, E35-E37, RN4

### 11 Disk data path

Shift registers, sync comparator U52, read latches U50/U51, write latches U60/U61, CRC generator U56.

- ICs: U43, U47, U50, U51, U52, U53, U56, U60, U61, U62, U63
- Gates: U38 C/D, U54 A, U57 A/D, U67 A, U86 D, U94 D, U124 C

### 12 Drive interface

P2 with line drivers, line receivers, terminators, control bus latches and drive jumpers. **Trial sheet.**

- ICs: U8, U15, U24, U33, U40, U48, U49
- Gates: U6 A/B, U7 A/B/C/D, U45 C/D, U46 C, U59 A/B/C/D, U96 B, U133 C, U136 E
- Other: E26-E34, E38-E40, P2, R1, RN5, RN6, RN7, TP3

### 13 ZBI connector P1

P1 (units A, B, C), GND test point.

- Other: P1, TP4

## 4. Uncertain assignments

| Unit | Reason |
|---|---|
| U59G | input on the inverted `MCLK` (U59-9), output confirmed unconnected; spare |
| U97F | output confirmed unconnected; spare gate with its input tied to a signal |
| U13 | empty 16-pin socket; only the supply is connected. Probably the third PROM position (`u23.bin` in the firmware notes) |

Moved on 2026-12-23, after the remaining inputs were measured:

| Unit | From | To | Reason |
|---|---|---|---|
| U88 | 6 | 7 | register of port `50h`; drives the bus status `S0-S4` and `B/W-`, not an address |
| U106, U116C | 7 | 2 | generate the board reset together with U116D |
| U58, U68D, U76C, U76D | 7 | 10 | delay chain and gate of the DMA `RDY` input |
| U94D | 10 | 11 | serial read data to the CRC generator, partner of U86D |
| U96B, U136E | 7 | 12 | `MASTER_RESET-` on P2-A19 |
| TP3 | 1 | 12 | `DRIVE CLOCK`, output of U48 |
| DS1, DS2 | - | 10 | LEDs, driven by the read and write flip-flops U78 |
| U77A, U115C, U67B | 11 | 10 | mark found, or timeout: part of the sequencer (theory 6.3) |
| U57B/C, U67C | 11 | 10 | "word complete" for reading and writing: orders of the sequencer |

The rule for sheets 10 and 11: sheet 10 decides, sheet 11 moves the bits.

## 5. Decisions

1. Sheet order: computer core first (2-5), then the host side (6-9), then the disk side
   (10-12). Approved 2026-12-23.
2. **U59 (74S240) is split** into its gates (`74xx:74LS240_Split`), because they belong to
   different sheets: A-D (pins 2/18, 4/16, 6/14, 8/12) to the drive interface on sheet 12, the
   others to the bus clocks on sheet 7. `BOM.csv` has the symbol. Approved 2026-12-23.
   U69 (74S241) is split in the same way (`74xx:74LS241_Split`): driver and receiver of each bus line stand next to each other.
3. The spare gates stay on the root sheet.
4. Open pins are marked as described in section 1.

## 6. Drawn sheets: what is still open

Sheet 2 (Z80):

- U44-11 and U44-13 to U44-17, U65-10/11/14, U106-3/6/11 and U140-18 (`HALT-`): open.
- U140-24 (`WAIT-`) goes to the global label `~{Z80_WAIT}`; its driver U64-8 is on sheet 5.
- The jumpers E4-E9 (2716 or 2732) are on this sheet, because they only belong to the EPROMs. For the 2716 set
  E4-E6 (+5V at pin 21) and E7-E9. Never E4-E5: this connects +5V to `Z80_A11`.
- RN2-6 is the pull-up of `RD_WORDS_DONE`, the output O2 of the read sequencer U22 (sheet 10).

Sheet 3 (DMA, CTC, PIO):

- The DMA counts words: its A0-A14 are on `Z80_A1`-`Z80_A15`; U139-17 (A15) is open.
- Interrupt priority: CTC, PIO, DMA (IEI of the CTC is `HIGH_2`).
- Open: U139-17/36, U141-7/8/9/20, U142-18/21/28/29/30.

Sheet 5 (RAM control and data path):

- Jumpers as fitted: E2-E3 (wait state for all memory) and E42-E43 (wait state on). E1 would select the EPROMs only, E41 none.
- U97F is a spare inverter, its input is tied to `~{DMA_CYCLE}`; U97-12 and U55-6/11/14 are unconnected.

Sheet 6 (ZBI address and data path):

- `IAD[0..15]` is the internal address and data bus between the bus transceivers U128, U138 and all sources (sheets 6, 8 and 9).
- U128 and U138 are always enabled (pin 19 at GND); only their direction changes. 0 at pin 1 = the WDC drives the bus.

Sheet 7 (ZBI control and bus master logic):

- RN3 (1 k) makes `HIGH_1` (pin 6), `HIGH_2` (pin 3) and `HIGH_3` (pin 2) for all sheets.
- RN3-4 and RN3-5 are not connected. U79-7/9/10/11/13/14, U88-16/19 and the unused outputs of U93, U103, U113, U123 and U137 are not connected; U59G is spare.
- `BUS_~{BAI}` and `BUS_~{BAO}` are the bus acknowledge chain of the ZBI, `BUS_ST0`-`BUS_ST4` its status lines `S0`-`S4`.

Sheet 12 (drive interface):

- The names of the P2 lines have a smaller font (1.016 mm), so that the wire above does not hide the bar.
- P2 supply (measured): +5V at row 28, GND at row 32, C4, C7, C11, C15, C19, C23, A8, A11, B1, B3, B5, B7 and B10.
  There is no -5V and no +/-12V on P2. All other pins without a name are not connected.
- RN7-4, -5 and -6 follow the tracks on the back of the board (to U49-12, -9 and -8). RN7-1 is at GND: U49-9 was
  measured with 63 ohm to GND through RN7. RN7-2 to U49-13 is measured. RN7-3 is not connected.

Sheet 1 (clock drivers, capacitors):

- C1, C24 and C58 (22 uF) are at +5V and GND, C60 (22 uF) and C61 (100 nF, next to C60) at GND and -5V.
- All other capacitors (100 nF) are between +5V and GND (decoupling).
- The numbers C1-C61 are not printed on the board, see `LAYOUT.md`.
- CLKDRV1 and CLKDRV2 are hybrid modules HPI-1014-782: 1 = +5V, 3 = input, 5 = GND, 6 = output (measured), 2 and 4 not connected.
  They invert (Zilog schematic of the CPU board).

Sheet 8: RN1-2 is not connected. RN1-1 is at +5V (measured again; an older entry said GND).

Sheet 10 (disk sequencer):

- RN4-2 is not connected. U22-9 (O3 of the read table) is unconnected.
- U13 is the empty socket, only its supply is connected.
- Names shared with sheet 11: `SEARCHING` = the mark is not found yet, `MARK_SEARCH` = the same, but 0 after the timeout,
  `~{LAST_BIT}` = last bit of a word; `_DLY` = one bit later.

Sheet 11: `RD_BIT` and `WR_BIT` have the numbers of the memory bus (`RD_BIT5` goes to `MEM_D5`).

Sheet 13 (P1):

- Supply (measured): +5V at row 28, -5V at row 29, GND at row 32, C4, C7, C11, C15, C19 and C23.
- Not connected: A8, A13-A17, A30, A31, B13-B17, B30, B31, C1, C2, C5, C6, C8, C9, C13, C14, C16-C18, C30, C31.
- A2-B2, A4-B4, A5-B5 and A7-B7 are only passed through to the next board.

**ERC:** the complete project has no messages. Nothing is excluded or switched off. There are no OPEN pins any more. Part of the
unconnected pins is derived, not measured one by one: `netlist/swept.csv` says "derived" for them.

Two symbols were added to `../S8000.kicad_sym` for a clean ERC:

- `Connector_P1_WDC`: pin directions seen from this board. `Connector_P1_ZBI` has those of the CPU board.
- `Terminal_Pin_Passive`: jumper terminal with a passive pin. `Terminal_Pin` (bidirectional) conflicts with the supply.

## 7. Check against the measurements

    kicad-cli sch export netlist -o S8000_WDC.net S8000_WDC.kicad_sch
    python3 check_schematic.py S8000_WDC.net

For a single sheet export its own `.kicad_sch`. The script compares pin by pin and ignores net
names. It reports contradictions, drawn connections that are not measured, and open pins as
separate lists. See the comment at the top of `check_schematic.py`.
