# S8000 WDC: printed circuit board

File: `S8000_WDC.kicad_pcb` (KiCad 10). Replica of the board 10-0211-00 REV A, made from the 800 dpi scans of the front and
the back (`netlist/image/scans/`). **Draft, not ready for ordering yet:** first the items under "To be clarified" in `TODO.md`.

## What was seen and what is assumed

| Part | Origin |
|---|---|
| Back (`B.Cu`) | all tracks from the scan; connected straight under adhesive tape and blue wires |
| Front between the ICs (`F.Cu`) | from the scan |
| Front under the ICs | guessed: shortest matching connection. Group "added (not visible in the scan)" |
| `Signal.inner1`, `Signal.inner2` | assumed. Group "inner (assumed)", with their own small vias (0.6 mm) |
| Inner layers `GND`, `+5V` | assumed as full planes; which one is on top is unknown |
| `Loose.front`, `Loose.back` | pieces that are visible in the scan but not assigned to a net, only drawn, no copper |

The groups can be clicked in KiCad and are then selected as a whole.

### Why there must be signals on inner layers

Between the left ICs (U9, U10 … U139) and the ICs to their right (U18, U27, U43 … U140) a narrow lane runs from top to
bottom (grid line x = 22.9, 24.0 at the bottom). It is visible on the front and the back. Every net with pins on both
sides has to cross it, no matter under which ICs it runs.

- 133 signal nets have pins on both sides.
- For 65 of them a crossing track is visible, almost all on the back.
- For 68 there is none, among them Z80_D0–D7, IAD0–IAD3, IAD8–IAD15, RD_BIT0–7 and WR_BIT0–15.

These nets can only run inside. In the second RAM column (U71, U81 … U130) there are also many connections without a
visible path outside. The scans do not show how many inner layers there are and where the tracks run on them. No copper
can be seen at the edge of the board either. The replica has six layers.

Track lengths in the draft: back 21.4 m seen. Front 9.3 m seen and 8.9 m guessed. Inner layers 32.8 m assumed.
Another 1.6 m are visible on the front, but could not be assigned to a net (`Loose.front`). The tracks on the front were
moved to the pin grid and therefore deviate from the scan by up to about 0.2 mm.

## Check

- All nets of the schematic are connected, no tracks cross each other, comparison with the schematic without difference.
- Rules: clearance at least 0.1 mm. With 0.127 mm there are 3 violations, with 0.15 mm 339.
- DRC: no errors. 254 warnings: 232 tracks and vias end in the scan without a visible partner, 12 parts overlap closely
  as on the original, 10 texts are smaller than 0.8 mm (jumpers and clock drivers).
- -5V from P1 (A29, B29, C29) runs inside to C60. The path is assumed.

## Size

| | Width | Height |
|---|---:|---:|
| From the scan, relative to the pin grid of 2.54 mm | 280.2 mm | 232.9 mm |
| In the draft | 280.0 mm | 233.35 mm |

- The draft uses the nearest Eurocard size (6 U, 280 mm deep). Confirmed by Oliver, thickness about 1.68 mm.
- The scan is not exactly 800 dpi: 798 dpi in feed direction, 783 dpi across, because the parts kept the board
  from lying flat. This is why the pin grid is the scale and not the image size.
- Distance P1 to P2 (pin 1 each): 52.25 × 2.54 mm = 132.7 mm, confirmed with the ruler. 133.35 mm is usual.
- The holes for handle and connector screws and the chamfers are estimated from the scan.

## Deviations from the original

- The blue wires are tracks of their own. The cut track at U44-18 remains as a piece without a net.
- Pads on the inner layers have 1.2 mm instead of 1.6 mm outside, so that two tracks fit between two pins.
- Track width 0.25 mm (original about 0.3 mm), so that the clearances are sufficient for manufacturing.
- The numbers C1–C60 are not on the original. They are assigned in reading order here. C1–C4 are printed,
  C5–C60 are only on the layer `F.Fab`.

## Lettering

The names of U1–U142 and RN1–RN7 are where they are in the scan. Deviations:

- U31 is not visible in the scan and is placed to the right of the IC here.
- E3, E26, E28, E29, E31, E34, E37, E38, E40 and E42 are hidden by the jumpers in the scan. Position chosen by space.
- Names of U parts that were on the solder pads on the original are moved up by up to 0.6 mm.
- DS1, DS2, C1–C4, CLKDRV1 and CLKDRV2 are not on the original. The clock drivers are only marked "Z80 CLK DRV" there.
