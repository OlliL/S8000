# Finch adapter board

The board sits between the Winchester disk controller (WDC) of the S8000 and a CDC Finch drive. It is marked ZILOG INC. 1982, 10-0265-01
REV A. The KiCad project in this directory was traced by hand from the original board; the layout was compared with photos of the two-layer
board. Mistakes are possible, so chapter 4 lists the cross-checks.

**Dimensions.** The board is 194.67 x 101.60 mm. Height, hole diameter (3.175 mm), the
spacing of the two left holes (50.80 mm) and the distances from the holes to the top,
bottom and right edges were checked with a caliper on a second original board; height,
diameter and spacing were rounded to inch values. The width comes from the photos and was
only checked with a ruler (195 mm), because paint covers the left edge of that board.

The chain is: WDC (P2) - cable - adapter board (J1) - command cable (J2, 50 pins) and data cable (J3, 20 pins) - drive.

- The other end of J1, connector P2 of the WDC: [THEORY_OF_OPERATION.md](../S8000_WDC/THEORY_OF_OPERATION.md), appendix C
- The drive: [FINCH_DRIVE.md](../FINCH_Harddisk/FINCH_DRIVE.md)

## 1. What the board does

The board has only TTL and line drivers, no processor and no PROM.

**Selection.** U4 (74LS138) decodes the unit bits. All four outputs go to the drive
cable through U1. The DIP switch SW1 connects one of them to `DRIVE_SELECT` of this
board. `DRIVE_SELECT` enables the index and sector outputs (U7) and the data drivers
(U14, U18), so several boards can share the cable to the WDC.

**Sector pulses.** The drive supplies an index pulse and 13,440 byte clocks per
revolution, but no sector pulses. The adapter makes them:

1. U10, U11, U12 (74LS163) are a 12-bit counter, clocked by the byte clock and loaded with
   `DD0h`. It overflows after 4096 - 3536 = **560 byte clocks**. 13,440 / 560 = 24.
2. Each overflow gives a sector pulse (U6B). U20 and U19 count them, starting at `E9h`,
   and end after 23 pulses.
3. The 23rd pulse clears U10-U12 instead of loading them, so no pulse is made at the
   place of the index. The index pulse itself starts sector 0 and loads all counters.

The WDC combines both lines (U7-8) and sees 24 equal intervals. The pulses are one half
of a byte clock wide, about 0.6 us; the handbook gives 2.5 us for its interface.

**Write protection until synchronized.** `WRITE ENABLE` reaches the drive only if
`DRIVE_SELECT` is active and flip-flop U5B is set. `MASTER_RESET-` clears U5B, and only a
complete count of 23 sector pulses sets it again. After each restore the drive is
therefore write-protected until the sector counter is synchronized, for up to about two
revolutions.

**Clock and data.** U13, U16, U17 (75107) and U14, U18 (75110) pass the differential
pairs on. `BI-DATA` is one bidirectional pair on the WDC side: U14 sends the read data
only while `READ ENABLE` is active. On the drive side there are two separate pairs. The
write clock is the servo clock, sent back by the WDC. RN3 (82 ohms to GND) terminates the
pairs from the WDC, RN2 (56 ohms) those from the drive.

**Other lines.** `STEP`, `DIRECTION`, `RETURN TO ZERO` and `FAULT RESET` pass through
non-inverting 7417 drivers; they are active low on both cables. Head and strobe bits pass
through inverting 7416 drivers; they are active high on CB2-CB6. Ready, fault and type
lines go directly from J2 to J1 without any gate.

**Wire.** The original has a hand wire from U14-10 to U15-10 (`DRIVE_SELECT` for the
write gate). In the redrawn board it is a track on the bottom layer: it branches off the
`DRIVE_SELECT` track that runs between U14-2 and U14-3 and goes to U15-10. The layout
differs from the original in three places because of this:

- The track to U15-10 is new.
- The via of `DRV_DATA_BYTE_CLOCK` below U14-3/U14-4 sits 1.27 mm lower, to make room for it.
- The via of `DRIVE_SELECT` below U14-9 is gone. It was connected on the top layer only and
  had no function.

**Power.** J5 is the supply input, J4 goes to the drive.

| Connector | Pins |
|---|---|
| J5 (10 pins) | 1 = +24 V, 2 = 24 V GND, 3, 6, 8 = GND, 7 = -5 V, 9, 10 = +5 V, 4, 5 open |
| J4 (7 pins) | 1 = -5 V, 2 = +5 V, 3, 7 = GND, 4 = +24 V, 5 = key, 6 = 24 V GND |

## 2. Drive connectors

All odd pins of J2 are GND.

| J2 pin | Signal | J2 pin | Signal |
|---|---|---|---|
| 2 | reserved 1 (CB4) | 24 | `BYTE CLOCK`, not used |
| 4 | `READ ENABLE` | 26, 28, 30, 32 | `DRIVE SELECT 1-4` |
| 6 | `FAULT RESET` | 34 | `DIRECTION` (chapter 3) |
| 8 | `HEAD SELECT 2^1` | 36 | `STEP` (chapter 3) |
| 10 | `TWO DISKS` | 40 | `WRITE ENABLE` |
| 12 | `DRIVE CAPACITY 2^1` (reserved 2) | 48 | `WRITE FAULT` |
| 14 | `HEAD SELECT 2^0` | 16, 38, 42, 44, 46, 50 | open |
| 18 | `RETURN TO ZERO` | 20 | `INDEX`, not used |
| 22 | `READY` | | |

| J3 pin | Signal | J3 pin | Signal |
|---|---|---|---|
| 1 | `INDEX` | 9, 10 | `WRITE DATA` +, - |
| 3 | `BYTE CLOCK` | 12, 13 | `WRITE CLOCK` +, - |
| 5 | `EARLY DATA STROBE` | 15, 16 | `SERVO/READ CLOCK` +, - |
| 6 | `LATE DATA STROBE` | 18, 19 | `READ DATA` +, - |
| 7 | `UNIT SELECTED`, not used | 2, 4, 8, 11, 14, 17, 20 | GND |

## 3. `STEP` and `DIRECTION`

**`STEP` and `DIRECTION` were swapped in the adapter schematic.** Only the two names were
wrong and are corrected now. The wiring was right, so the board needs no change. Continuity measured on
2026-12-22, on the adapter with a P2 breakout and on the solder side of the drive board:

| P2 | Adapter | Drive | Function |
|---|---|---|---|
| A7 | J1-14, U2-1, U2-2, J2-34 | terminator U60-10, U56-2 and U56-3, U56-1, U48-12 (D) | `DIRECTION` |
| B8 | J1-15, U2-3, U2-4, J2-36 | terminator U60-9, U56-12, U56-13, U48-11 (clock) | `STEP` |

U56 is a 74LS02, U48 a 74LS74 (type hard to read on the photo). Its output U48-9 goes to
U30-19, bit 7 of the data bus, and the drive firmware uses this bit as the step direction.
The drive therefore stores the direction with every step pulse. The other input of the
step gate, U56-11, can block the step pulses ([FINCH_DRIVE.md](../FINCH_Harddisk/FINCH_DRIVE.md)). The polarity fits
too: low on J2-34 gives 1 on bit 7 = towards higher tracks.

## 4. Cross-checks of adapter, firmware and drive

| Check | Result |
|---|---|
| sector length | counter strapping gives 560 bytes, 24 per revolution without a remainder; the firmware uses 24 sectors with 522 bytes |
| number of pulses | 23 sector pulses + 1 index = 24 counts at the CTC |
| cylinders | 605 in the specification, the drive firmware and the WDC firmware |
| drive type | the capacity lines give 3 heads for the 24 MB and 4 heads for the 32 MB drive, both correct ([FINCH_DRIVE.md](../FINCH_Harddisk/FINCH_DRIVE.md)) |
| `CYACK-` at GND | needed by the WDC: together with PA2 it enables the bus drivers U15 and U6 |
| step rate | the loop in `step_heads` takes 78 clocks plus 17 wait states = 95 clocks = 17.1 us at 5.56 MHz (58 kHz), inside 16-25 us. Without the wait states it would be 14.0 us, too fast |
| step pulse, direction | 18 clocks = 3.2 us wide; direction set 41 clocks = 7.4 us before the pulse; both allowed |
| restore pulse | 22 clocks = 4.0 us, inside 0.5-25 us |
| reset pulse | 18 clocks = 3.2 us; covers at least two byte clocks (2.5 us), as the synchronous clear of U19 and U20 needs |
| polarity of the commands | drivers U59 (inverting) and U2, U1 (not inverting) turn a 1 of the PIO into an active low signal. PA0, PA1 and PA3 use U59, PB0 the NOR gate U96B (proven by nets) |
| polarity of the pairs | the A/B inputs and Y/Z outputs of all 75107 and 75110 fit the drive specification |

KiCad 10 finds no ERC error in the adapter schematic and no unconnected pad on the board.
The netlist and the layout agree except for J4-5, the missing key pin.
