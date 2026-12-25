# S8000 WDC: printed circuit board

File: `S8000_WDC.kicad_pcb` (KiCad 10). Replica of the board 10-0211-00 REV A, made from the 800 dpi scans of the front and
the back (`netlist/image/scans/`). **Draft, not ready for ordering yet:** first the items under "To be clarified" in `TODO.md`.

## What was seen and what is assumed

| Part | Origin |
|---|---|
| Back (`B.Cu`) | all tracks from the scan; connected straight under adhesive tape and blue wires |
| Front between the ICs (`F.Cu`) | from the scan |
| Front under the ICs | estimated: every visible track is continued to a matching partner. Group "added (not visible in the scan)" |
| `Signal.inner1`, `Signal.inner2` | assumed. Group "inner (assumed)", without vias of their own |
| Inner layers `GND`, `+5V` | assumed as full planes; which one is on top is unknown |

Every visible track and every via has a net and leads somewhere: there are no loose ends and no copper without a net.
At every signal via the tracks change the layer.

**From the outside the board has only the holes of the original.** All 376 vias are visible in the scan, none was added. The
assumed inner tracks can therefore change the layer only at pins and at these vias. All connections can be routed this way with two
signal layers inside, so more than six layers are not needed. This does not prove that the original has six.

The groups can be clicked in KiCad and are then selected as a whole.

### Why there must be signals on inner layers

Between the left ICs (U9, U10 … U139) and the ICs to their right (U18, U27, U43 … U140) a narrow lane runs from top to
bottom (grid line x = 22.9, 24.0 at the bottom). It is visible on the front and the back. Every net with pins on both
sides has to cross it, no matter under which ICs it runs.

- 133 signal nets have pins on both sides.
- For 70 of them a crossing track is visible, almost all on the back.
- For 63 there is none, among them Z80_D0–D7, IAD0–IAD3, IAD8–IAD15, RD_BIT0–7 and WR_BIT0–15.

These nets can only run inside. In the second RAM column (U71, U81 … U130) there are also many connections without a
visible path outside. The scans do not show how many inner layers there are and where the tracks run on them. No copper
can be seen at the edge of the board either. The replica has six layers.

Track lengths in the draft: back 21.3 m seen and 0.3 m estimated. Front 15.0 m seen and 8.1 m estimated. Inner layers
29.0 m assumed. The tracks on the front were moved to the pin grid and therefore deviate from the scan by up to about 0.2 mm.

### Measured vias

Some tracks between two vias are visible, but both ends disappear under ICs or into inner layers. Other vias have no visible
track at all. Their nets cannot be read from the scan, so they were measured: `netlist/measuring_list_53_vias.csv` (picture with
the same name). All 75 vias of the 62 rows have the measured net in the layout.

- Three visible tracks belonged to other nets than concluded before: A8 goes to U125-2, A12 is `SEL_PIO` and A13 is `SEL_CTC`.
- The vias B1–B48 have no visible track. Their net is measured, the tracks to them on the hidden layers are assumed.
- B21 (+5V) and B28 (GND) are used only by the supply layer. Nothing else is visible at them.

## Check

- All nets of the schematic are connected, no tracks cross each other, comparison with the schematic without difference.
- No loose track ends, no signal vias with fewer than two connections, no copper without a net.
- Rules: clearance at least 0.1 mm. On the back and on `Signal.inner2` it is at least 0.127 mm, on
  `Signal.inner1` 0.117 mm. On the front about 40 places are between 0.1 and 0.12 mm.
- Every signal via connects tracks on at least two layers. A via in the original has a purpose: where only one layer is
  visible, the connection continues on a hidden layer.
- DRC: no errors. 24 warnings: 12 parts overlap closely as on the original, 10 texts are smaller than 0.8 mm (jumpers and
  clock drivers), 2 vias only reach the supply layer (B21 and B28, see above).
- Loops consist only of visible tracks, none contains an assumed one.
- -5V from P1 (A29, B29, C29) runs inside to C61. The path is assumed, only the vias B13 and B24 on it are
  measured.

## Size

| | Width | Height |
|---|---:|---:|
| From the scan, relative to the pin grid of 2.54 mm | 280.2 mm | 232.9 mm |
| In the draft | 280.0 mm | 233.35 mm |

- The draft uses the nearest Eurocard size (6 U, 280 mm deep). Confirmed by Oliver, thickness about 1.68 mm.
- The scan is not exactly 800 dpi: 798 dpi in feed direction, 783 dpi across, because the parts kept the board
  from lying flat. This is why the pin grid is the scale and not the image size.
- Distance P1 to P2 (pin 1 each): 52.25 × 2.54 mm = 132.7 mm, confirmed with the ruler. 133.35 mm is usual.
- The holes for the handle and connector screws and the hole next to P2 are measured by Oliver. The chamfers are estimated
  from the scan.

## Deviations from the original

- The three blue wires are tracks: U54-8 to U44-18, U24-10 to U33-15 and U54-9 to U140-23, each from pin to pin on an inner
  layer.
- The old connection to U44-18 is left out. On the original it runs from U97-12 under U87, U78, U68, U58 and U48 to a via
  under U39 (between pins 1 and 2) and is cut on the back. U97-12 is free since then.
- Pads on the inner layers have 1.2 mm instead of 1.6 mm outside, so that the clearances are larger.
- Between two neighbouring pins runs at most one track, on the inner layers as well as outside.
- Track width 0.25 mm (original about 0.3 mm), so that the clearances are sufficient for manufacturing.
- The numbers C1–C61 are not on the original. They follow the order of the ICs here: row by row from the top
  left to the bottom right. The large ones C1, C24, C58 and C60 are printed, the others are only on the layer `F.Fab`.
- C5 (between U4 and U5) was found late in the scan. It is a decoupling capacitor between +5V and GND like the others.

## Lettering

The names of U1–U142 and RN1–RN7 are where they are in the scan. Deviations:

- U31 is not visible in the scan and is placed to the right of the IC here.
- E3, E26, E28, E29, E31, E34, E37, E38, E40 and E42 are hidden by the jumpers in the scan. Position chosen by space.
- Names of U parts that were on the solder pads on the original are moved up by up to 0.6 mm.
- DS1, DS2, C1, C24, C58, C60, CLKDRV1 and CLKDRV2 are not on the original. The clock drivers are only marked "Z80 CLK DRV" there.
