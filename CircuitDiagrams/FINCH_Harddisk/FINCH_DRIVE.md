# CDC Finch drive

The drive behind the Winchester disk controller (WDC) of the S8000. This document collects what a controller has to know about it, and what is
known of its inside. "WDC" remarks say how the controller deals with it.

- The Zilog board in front of the drive: [ADAPTER_BOARD.md](../FINCH_Adapter_Board/ADAPTER_BOARD.md)
- The firmware of the WDC: [FIRMWARE_MANUAL.md](../../firmware/WDC/FIRMWARE_MANUAL.md)

## Contents

- [1. Data and requirements](#1-data-and-requirements)
- [2. Interface version Dash 3](#2-interface-version-dash-3)
- [3. Electronics](#3-electronics)
- [4. Firmware](#4-firmware)
- [5. How the drive makes `READY`](#5-how-the-drive-makes-ready)
- [References](#references)

## 1. Data and requirements

From the product specification of the model 9410-3F of March 1982 [S25], the version with the interface used here. Its
predecessor for the 9410-1F [S19] and the brochure [S24] have the same values:

| Item | Value |
|---|---|
| models | 8 MB (1 disk, 1 head), 24 MB (2 disks, 3 heads; 9410-24) and, only in [S25], 32 MB (3 disks, 4 heads), unformatted |
| tracks per surface | 605: 596 primary, 2 good spares, up to 7 with defects |
| track | 13,440 bytes, 13,440 byte clocks per revolution |
| speed | 3600 r/min +-1.5 %, 16.67 ms per revolution |
| data rate | 6.45 Mbit/s, 806 KB/s; NRZ data and clock at the interface, MFM on the disk |
| actuator | rotary voice coil, not a stepper motor |
| seek | 10 ms for one track, 50 ms average, 100 ms maximum |
| step pulse | at least 0.5 us; 16 us minimum distance, at most 25 us for full speed (nominal 50 kHz +-20 %) |
| direction | stable from 1 us before the first to 1 us after the last step pulse |
| `RETURN TO ZERO` | pulse of 0.5-25 us |
| `FAULT RESET` | pulse of at least 1 us |
| ready after power-on | less than 60 s |
| supply | +5 V 1.5 A, -5.2 V 2.4 A, +24 V 3.3 A (4.5 A peak), worst case |

- **Step mode** is "semibuffered": the heads start with the first pulse, further pulses
  may come faster than the heads move. `READY` goes away within 100 us after the first
  pulse and returns at the end of the seek. No step pulse may be sent while `READY` is
  inactive.
- **Seek check** is the task of the controller. The drive only guarantees that the heads
  are on some track.
- **`READY`** means: up to speed, on cylinder, no seek, no write fault.
- **`WRITE FAULT`** is stored until `FAULT RESET` or power-off. Causes: `WRITE ENABLE`
  without write current or data, while not ready, together with `READ ENABLE`, or with an
  invalid head (head 3 exists only in the 32 MB drive).
- **Timing** in servo clocks (155 ns): `READ ENABLE` 80 +-4 after the sector pulse; read
  data valid within 88 after a field of 11 zero bytes; at least 5 between `READ ENABLE` off
  and `WRITE ENABLE` on; write clock 2.5 before `WRITE ENABLE`. In time: 10 us between
  `WRITE ENABLE` off and `READ ENABLE` on; after a head change 15 us before reading and
  5 us before writing.
- **Read recovery** as recommended: 10 retries, return to zero, seek, 10 more retries.
  The strobe lines shift the sampling point for marginal data.
- **Levels**: single lines are active low (true below 0.4 V), 220/330 ohm terminators.
  Differential pairs use 75110A drivers and 75107A receivers. Cables up to 6.1 m.
- **Factory defect list**: head 0, sector 0 of **track 604** according to [S25]; the older [S19] says track 0. So the
  place depends on the age of the drive. Data: month, day, year, category of
  the disk, then for each defect head (1 byte), track (2), position (1: byte count divided by 64) and type (1: `00`
  correctable, `01` not correctable); filled with `FFh`. The layout is that of [S25]. **The format command of the WDC
  overwrites the list in both places**, because it writes all 605 cylinders.
- **Sector format**: the specification suggests separate address and data areas, each after 11 zero bytes, and
  `READ ENABLE` 80 clocks after the sector pulse. The WDC does it in its own way: one area for both, 12 zero bytes after the
  pulse, and `READ_ENABLE` directly at the pulse. The 98 clocks from the pulse to the mark are 10 more than the 88
  that the drive needs to synchronize; with the suggested delay it would not work. The 2 zero bytes at the end of the sector are the
  "pad" that the drive demands (at least 1 byte).

## 2. Interface version Dash 3

The Finch exists with two pin assignments of the command connector. All 19 signal pins
of J2 on the adapter agree with **Dash 3**, described in [S25] and [S24]: for example `READ ENABLE` on 4,
`RETURN TO ZERO` on 18, `DRIVE SELECT` on 26-32, `DIRECTION` on 34 and `STEP` on 36. The older specification [S19]
describes Dash 1, with the same signals on other pins. The data connector is the same in both, except for the name
of pin 7: `UNIT SELECTED` in Dash 1, `UNIT READY` in Dash 3; the adapter does not use it.

The specification of 1982 names two more lines:

- **Drive capacity**, J2-12 and J2-10. The brochure of 1981 still calls them "reserved" and `TWO DISKS`. (Section 14.3 of
  the specification still lists pin 12 as reserved, apparently an oversight.) The lines are active low, so a
  1 in the table of the specification is a 0 at port `80h`:

| Drive | J2-12, J2-10 (1 = low) | Type at port `80h` | Heads assumed by the WDC | |
|---|---|---|---|---|
| 8 MB | 0, 0 | 3 | 5 | wrong, the drive has 1 |
| 24 MB | 0, 1 | 1 | 3 | correct |
| 32 MB | 1, 0 | 2 | 4 | correct |

- **`CYLINDER 000`**, J2-42: the heads are on cylinder 0; "first quarter 82 production availability". This explains the hand wire
  at J2-42 (below) and the track 0 output of the drive firmware. The adapter does not use the line.

## 3. Electronics

Source: [S20]. The schematic is only a beginning, made
in 2016 in an old KiCad format; the photos show the component sides only.

| Item | Finding |
|---|---|
| main board | marked about `77733951 F` by hand, chip date codes up to 1983 |
| motor board | marked `77652301 E`, date codes up to 1983 |
| command connector | gold-plated card edge with 50 contacts, marked `02` and `50` at the ends of the component side: this side has the even pins, the signals |
| data connector | 20-pin header |
| processor | U30, 8749 microcontroller with internal EPROM, 10 MHz crystal; receives the motor speed signal |
| unit selection | 2 x 5 pin jumper block for `DRIVE SELECT 1-4` |
| index | from a hybrid module (77666001) through an MC10125 (ECL to TTL). `INDEX` in the data cable is always active, `INDEX` in the command cable only while the drive is selected, as in the specification |
| motor speed signal | light barrier on the motor board, 4 pulses per revolution |
| hand wires | several white wires on both boards, one of them at the 21st card edge contact, J2-42 = `CYLINDER 000`, which is open on the adapter |

## 4. Firmware

Source: [S21]. 2 KB, MCS-48 code of the 8749 at U30. The commented source
is [firmware.asm](../../firmware/FINCH/firmware.asm). The image is good:
the checksum that the program itself forms over each of its 8 pages is right for all of
them. Read from the code; the names of the port pins follow from their use.

| Function | Finding |
|---|---|
| step pulses | counted in hardware by the timer/counter (input T1), so 50 kHz is no problem. This is the commanded position |
| track crossings | counted by the external interrupt. This is the real position |
| seek | starts when both counters differ; speed from a table at `300h`-`380h` by the remaining distance, output on P1 (to the DAC U35) |
| limits | tracks 0 to 604 (`25Ch`). A step beyond a limit does not just stop there: **the drive returns to track 0** |
| inputs on the data bus | bit 7 direction (1 = higher), bit 6 return to zero, bit 5 test mode, bit 4 motor speed signal, bits 1-3 servo status |
| P2 bit 0 | 0 = idle on track, 1 = seek or error; one of the conditions for `READY` (measured, see below) |
| P2 bit 1 | 1 = on track 0 |
| spindle speed | measured over one revolution, 8 edges; good from about 3520 to 3690 r/min. Before the heads move it waits without a time limit |
| power-up | self test, spindle speed, search for track 0, then a calibration of the seek speed over the whole disk in both directions |
| errors | the drive looks for track 0, calibrates again and returns to the old track. If that fails, the program restarts with the self test |
| fatal error | after 256 errors in a row during power-up the program stays in an endless loop with the outputs off, until power-off |
| test mode | bus bit 5 is read at the end of each power-up or error recovery. While it is low, the drive seeks between tracks 0 and 604 all the time |

## 5. How the drive makes `READY`

Continuity measured on 2026-12-22; the gate functions follow
from the IC types read on the photo (U24 74LS04, U44 74LS00, U43 74LS08, U59 7438):

```
idle  = U30-21 (P2 bit 0) low, inverted by U24-11/10 -> U44-12
A     = U44-12 AND U44-13 (from U32-11)              -> U44-11, U44-9+10, U44-8
B     = A AND U43-9 (from U46-8)                     -> U43-10, U43-8
READY = B (U59-4) AND U59-5                          -> U59-6 -> J2-22, active low
```

- `READY` needs the idle processor **and** high levels at U44-13 and U43-9.
- U44-13 comes from U32-11 (74LS03): low when U32-12 and U32-13 are both high. Their
  sources are not known.
- U43-9 comes from U46-8, the inverted output of a flip-flop (74LS74). Its clock U46-11
  comes from U49-13 (type of U49 not readable). On the photo the data input seems to be tied
  to +5 V and the clear input U46-13 to come from U43-3. It is probably the memory for the
  write fault (assumed). U43-1 and U43-2 have no direct connection to J2.
- U59-5 is probably the drive selection. It is connected to U59-10 (seen on the photo) and
  U53-2.
- U43-8 also goes to U59-1 and U59-2, a second driver without the selection. The
  destination of its output U59-3 is unknown.
- Step gate: U56-11 = U53-1 (74LS02), also connected to U56-6. A high level at U53-2 or U53-3
  releases the step pulses. If U53-2 is the selection, a selected drive accepts step
  pulses even while it is not ready.

- Outside a seek the program polls the step counter about every 57 us, with short gaps
  between two rounds. P2 bit 0 therefore changes only up to nearly 100 us after a step pulse,
  which agrees with the specification.
- If a drive never becomes ready, the program is usually still in its self test, waits for
  the right spindle speed or repeats the power-up sequence. A restore or a new start of the
  WDC does not help then, because the drive reads commands only when idle.
- Step pulses that arrive during a return to zero are lost.

## References

The numbers are the same in all documents about the WDC.

| ID | Source |
|---|---|
| S19 | Control Data (Magnetic Peripherals), Product Specification Finch Disk Drive Model 9410-1F, 77653331 rev. A, October 1980, [PDF at bitsavers](https://bitsavers.org/pdf/cdc/discs/finch/7765331A_9410-1F_Finch_Product_Specification_Oct80.pdf). Describes the Dash 1 interface |
| S20 | `CircuitDiagrams/FINCH_Harddisk`, partial schematic and photos of the main board and the motor board of the drive |
| S21 | `firmware/FINCH/firmware.bin` and `firmware.asm`, firmware of the drive; original file `FINCH_9410_77667595.rom` from `http://www.pofo.de/S8000/misc/EPROM/CDC_FINCH/`, SHA-1 `8e1d0a07434d1c03658188bd7fea5bc02d332c2d` |
| S24 | Control Data, brochure "9410 Finch Eight-Inch Fixed Disk Drive", 202,531, March 1981, [PDF at bitsavers](https://bitsavers.org/pdf/cdc/discs/brochures/CDC_9410_Finch_Brochure_Mar81.pdf): data of the 9410-8 and 9410-24, pins of the Dash 1 and Dash 3 interface |
| S25 | Control Data (Magnetic Peripherals), Product Specification Finch Disk Drive Model 9410-3F, 77653332 rev. C, March 1982, [PDF at bitsavers](https://bitsavers.org/pdf/cdc/discs/finch/77653332C_Finch_9410-3F_Product_Specification_Mar1982.pdf). **The main source for the drive**: Dash 3 interface; more documents in the [same directory](https://bitsavers.org/pdf/cdc/discs/finch/) |
