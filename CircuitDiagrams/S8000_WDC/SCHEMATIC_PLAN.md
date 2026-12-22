# S8000 WDC schematic plan

Status: sheet division approved 2026-12-23; sheet 12 reviewed 2026-12-23, sheet 2 drawn and waiting for
review. The sheet assignment was made from the measured
nets of 2026-12-23 (`netlist/netze.csv`), the blocks in `TODO.md` and
`firmware/WDC/HARDWARE_NOTES.md`. It may change where nets are still open.

## 1. Style, taken from `../S8000_CPU`

| Item | Rule |
|---|---|
| Files | `S8000_WDC.kicad_sch` (root) and `S8000_WDC_01.kicad_sch` ... `_13.kicad_sch`; sheet names `S8000 WDC 01` ... |
| Root sheet | A4 in the CPU project. Sheet symbols 15.24 x 29.21 mm in one row, without sheet pins. Below them the spare gates with no-connects and the power units of all multi-gate ICs between +5V and GND. |
| Paper | A2 for logic sheets, A3 for small sheets, decoupling and connectors |
| Grid | 1.27 mm; symbols and wires mostly on 2.54 mm. All text 1.27 mm. |
| Connections on a sheet | always drawn, no loose labels in the middle of a sheet. Local connections are wires. Many parallel lines to one connector or data path are drawn as a bus; every line has its name at each bus entry (sheet 12: bus `{P2_DRIVE}` with all P2 signals, defined as bus alias in the project). |
| Links between sheets | global labels only, always at the left or right edge, never in the middle of a sheet. Inputs in one column at the left edge (x = 59.69 mm), outputs at the right edge (x = 533.4 mm on A2, 359.41 mm on A3). |
| Sheet references | text `(Sh. n)` or `(Sh. 10,11)` outside each global label (x = 39.37 mm left; 553.72 mm right on A2). The margin outside the label columns is reserved for these references; nothing else is placed there, and no reference is placed anywhere else. |
| Net names | capitals, active low as `~{NAME}`, prefixes `BUS_` for P1 and `P2_` for P2 |
| Buses | drawn as bus with a global bus label such as `IAD[0..15]`, local labels at the entries |
| Connectors | on the last sheet as units A, B, C with global labels at the pins, without `(Sh. n)`. On logic sheets a text such as `P1 - 12C` above the wire. |
| Supply | symbols +5V and GND directly at ICs with one unit. PWR_FLAGs and supply test points on the last sheet. |
| Decoupling | all capacitors on sheet 01 |
| Jumpers | terminals in a dashed blue box, a blue line shows the setting. The line is only graphic; an invisible label (size 0.01) on both sides makes the connection for ERC and netlist. |
| Values | short type, for example `7432`, `74374` |
| Title block | title `Zilog S8000 WDC`, date, revision, company line as in the CPU project; comments 1-4 name the functions of the sheet with their IC numbers |

Differences for the WDC:

- P2 is on the drive interface sheet (12), not on the last sheet.
- The root sheet probably needs A3, because 52 power units and 13 sheet symbols have to fit.
- **Open pins** get a visible red text `OPEN` directly at the pin end, no wire, no no-connect
  flag and no assumed net. A no-connect flag is used only for pins confirmed as unconnected and for NC pins
  of the data sheet. ERC therefore reports the open
  pins (except connector pins with the electrical type "no connect").
- Pins known only from a hint (old plan, photo) are open pins too; the text is `OPEN (hint)`.

## 2. Sheets

"Units" counts symbols without power units. "Global nets" counts the measured nets that also
have pins on another sheet, without the supply. It will grow with the measurements.

| Sheet | Content | Paper | Units | Global nets |
|---|---|---|---|---|
| root | sheet symbols, spare gates, power units | A3 | 14 + 52 power units | - |
| 01 | Supply, clock drivers, decoupling | A3 | 65 | - |
| 02 | Z80 CPU, EPROMs, I/O decoder | A2 | 14 | 54 |
| 03 | Z80 DMA, CTC, PIO | A2 | 5 | 51 |
| 04 | Buffer RAM array | A2 | 28 | 37 |
| 05 | RAM control and data path | A2 | 39 | 55 |
| 06 | ZBI address and data path | A2 | 15 | 75 |
| 07 | ZBI control and bus master logic | A2 | 55 | 45 |
| 08 | Host registers and address selection | A2 | 31 | 43 |
| 09 | Interrupt logic | A3 | 22 | 35 |
| 10 | Disk sequencer | A2 | 33 | 27 |
| 11 | Disk data path | A2 | 25 | 37 |
| 12 | Drive interface | A2 | 38 | 27 |
| 13 | ZBI connector P1 | A3 | 2 | 20 |

## 3. Assignment

Every part of `BOM.csv` and every unit is on exactly one sheet; P1 and P2, which are not in
`BOM.csv`, are added. Units are named by letter as in KiCad (U59 as `74LS240_Split`, see section
5). A `?` marks an uncertain assignment, see section 4. E10-E25 are the DIP shunt U2.

### Root sheet

- Spare, confirmed unconnected: U6 C, U30 C, U38 E
- Parked until measured: U46 B/D, U67 D, U94 B, U97 E, U104 C, U115 B, U116 A, U117 D, U127 B, U134 C
- Power units: U4, U5, U6, U7, U11, U12, U21, U29, U30, U36, U37, U38, U45, U46, U54, U57, U59, U64, U66, U67, U68, U75, U76, U77, U78, U85, U86, U87, U93, U94, U95, U96, U97, U103, U104, U105, U107, U113, U114, U115, U116, U117, U123, U124, U125, U126, U127, U133, U134, U135, U136, U137

The parked units have no measured partner on any pin. They are spare gates or belong to a sheet
that the measurements will show.

### 01 Supply, clock drivers, decoupling

All capacitors between the rails, the two Z80 clock drivers and the clock test points.

- Other: C1-C60, CLKDRV1, CLKDRV2, TP1, TP2, TP3

### 02 Z80 CPU, EPROMs, I/O decoder

U140 with U27/U28, memory decoder U65, port decoder U44, reset and strobe gates.

- ICs: U27, U28, U44, U65, U140
- Gates: U54 D/E, U116 D?, U133 A/B/D?, U134 A/B
- Other: RN2

### 03 Z80 DMA, CTC, PIO

The three peripheral chips and their bus request gates.

- ICs: U139, U141, U142
- Gates: U38 F, U68 C

### 04 Buffer RAM array

28 x 2114.

- ICs: U70, U71, U72, U73, U80, U81, U82, U83, U89, U90, U91, U92, U99, U100, U101, U102, U109, U110, U111, U112, U119, U120, U121, U122, U129, U130, U131, U132

### 05 RAM control and data path

Bank decoders U74/U84, bus transceivers U25/U26, word latches U41/U42, access control, memory jumpers.

- ICs: U25, U26, U41, U42, U55?, U74, U84
- Gates: U29 A/B/C/D, U30 A, U37 A?/D, U45 A?/B?, U46 A, U54 B/C?, U64 A/B/C/D, U75 B/C/D, U97 F?
- Other: E1-E9, E41-E43

### 06 ZBI address and data path

Address latches and drivers, data transceivers between the bus, the internal word bus and the Z80 bus, and the gates of their enables.

- ICs: U34, U35, U88, U98, U108, U118, U128, U138
- Gates: U30 B, U95 A, U114 A/B, U135 A/B/D

### 07 ZBI control and bus master logic

Status decoder U79, control drivers U69, clock receiver U59, bus request, synchronizers and transfer timing. Largest sheet, but nearly all symbols are gates and flip-flops.

- ICs: U58?, U69, U79, U106
- Gates: U59 E/F/G?/H, U68 D?, U75 A?, U76 C?/D?, U93 A/B, U94 A/C, U95 B, U96 A/B?/D, U97 A/B/C, U103 A/B, U104 A/B/D, U105 A/B, U107 B/C/D, U113 A/B, U114 C/D, U116 B/C, U117 C, U123 A/B, U124 A/B/D, U127 A/D, U134 D, U135 C, U136 A/B/E?, U137 A/B
- Other: RN3?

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

Sequencer PROMs U22/U31, word and bit counters, read, write and error flip-flops.

- ICs: U13?, U14, U22, U23, U31, U32, U39
- Gates: U21 A, U38 B, U66 A?/B, U68 A/B?, U76 A/B, U77 B?, U78 A/B, U85 A?/C/D, U86 A/B/C, U87 A/B, U94 D?, U95 C, U96 C
- Other: E35-E37, RN4

### 11 Disk data path

Shift registers, sync comparator U52, read latches U50/U51, write latches U60/U61, CRC generator U56.

- ICs: U43, U47, U50, U51, U52, U53, U56, U60, U61, U62, U63
- Gates: U38 C/D, U54 A, U57 A/B/C/D, U67 A/B/C, U77 A, U86 D?, U115 C, U124 C

### 12 Drive interface

P2 with line drivers, line receivers, terminators, control bus latches and drive jumpers. **Trial sheet.**

- ICs: U8, U15, U24, U33, U40, U48, U49
- Gates: U6 A/B, U7 A/B/C/D, U45 C/D, U46 C, U59 A/B/C/D, U133 C
- Other: E26-E34, E38-E40, P2, R1, RN5, RN6, RN7

### 13 ZBI connector P1

P1 (units A, B, C), PWR_FLAGs, GND test point.

- Other: P1, TP4

## 4. Uncertain assignments

| Unit | Reason |
|---|---|
| U58, U68D, U76C, U76D | delay chain on the bus clock with links to the sequencer (U77B, U85D); sheet 7 or 10 |
| U68B, U77B | word request to the DMA, between sheets 7 and 10 |
| RN3 | pull-ups for sheets 2, 3, 7, 8 and 10-12; drawn once, connected by labels |
| U96B, U136E | output of U96B open; U136E only inverts the reset for it |
| U75A | output clocks U93B, input 2 open (old plan: P1-B1 `WAIT-`) |
| U59G | input or output not measured |
| U55, U45A, U45B, U54C, U37A | RAM access timing, some outputs not measured |
| U97F | output confirmed unconnected; spare gate with its input tied to a signal |
| U116D, U133D | drives the reset net, input 12 open / write strobe of port 30h |
| U13 | empty 16-pin socket; only the supply is connected. Probably the third PROM position (`u23.bin` in the firmware notes) |
| U66A, U85A | partners partly not measured |
| U86D, U94D | gated by the write and read flip-flops; outputs not measured; could belong to sheet 12 |

## 5. Decisions

1. Sheet order: computer core first (2-5), then the host side (6-9), then the disk side
   (10-12). Approved 2026-12-23.
2. **U59 (74S240) is split** into its gates (`74xx:74LS240_Split`), because they belong to
   different sheets: A-D (pins 2/18, 4/16, 6/14, 8/12) to the drive interface on sheet 12, the
   others to the bus clocks on sheet 7. `BOM.csv` has the symbol. Approved 2026-12-23.
3. The parked units stay on the root sheet until they are measured.
4. Open pins are marked as described in section 1.

## 6. Drawn sheets: what is still open

Sheet 2 (Z80):

- U140-3/4/5 (A13-A15) and U65-1/2/3: known only from the old plan, marked `OPEN (hint)`.
- U44-11 and U44-13 to U44-17, U65-10/11/14, U116-12 and U140-18 (`HALT-`): open.
- U27/U28 pins 20 and 21 have the net names `CA12` and `CA11`, because the jumpers E8-E9 and
  E5-E6 (sheet 5) are set.

Sheet 12 (drive interface):

- P2-A16, A19, B13, B17: named in the handbook, no measured partner.
- P2 supply pins (A28-A32, B28-B32, C28-C32, C4, C7, C11, C15, C19, C23) and all pins without
  a name: not measured.
- RN7: no pin measured. E33, E34, E38: no net known.
- U49-13: open.

The root sheet holds only the symbols of the drawn sheets so far. ERC therefore still reports missing
power units (planned on the root sheet), undriven supplies (PWR_FLAGs on sheet 13) and global
labels and inputs whose partners are on sheets that are not drawn.
`P2_~{CYACK}` and `P2_~{INDEX}` have the same name as bus line and as global label; they are
one net, the ERC warning about it is harmless.

## 7. Check against the measurements

    kicad-cli sch export netlist -o S8000_WDC.net S8000_WDC.kicad_sch
    python3 check_schematic.py S8000_WDC.net

For a single sheet export its own `.kicad_sch`. The script compares pin by pin and ignores net
names. It reports contradictions, drawn connections that are not measured, and open pins as
separate lists. See the comment at the top of `check_schematic.py`.
