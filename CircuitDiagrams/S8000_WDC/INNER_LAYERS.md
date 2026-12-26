# S8000 WDC: drawing the inner signal layers

Everything needed to continue this work, for a person or an AI that did not take part so far. The board itself is described in
`LAYOUT.md`, the circuit in `THEORY_OF_OPERATION.md`.

## Goal and state

The board is a replica. TOP and BOTTOM are taken from scans of the original. The inner layers of the original are unknown, so the two
inner signal layers are drawn by assumption: **the way a person would have drawn them at that time**, by the same habits that are
visible on the outside.

| | State |
|---|---|
| `F.Cu`, `B.Cu`, the 376 vias | finished, approved by Oliver on 2026-12-25, **must not be changed any more** |
| `GND`, `+5V` (`In1.Cu`, `In4.Cu`) | full planes, finished |
| `Signal.inner1` (`In2.Cu`), `Signal.inner2` (`In3.Cu`) | in work, see the table of rounds. The source is `inner_layers/inner_tracks.json`, `S8000_WDC.kicad_pcb` contains the last committed state |

Current state at any time: `python3 inner_layers/open_connections.py`. The finished rounds are listed at the end.

## Rules

They come from Oliver, unless marked as "tool" (threshold chosen for the checker) or "proposal" (not confirmed yet).

### Fixed

1. No change on TOP and BOTTOM, no new vias, six layers. The tools stop if anything outside differs from the approved state.
2. Layers can be changed only at pins and original vias of the own net.
3. Every track begins and ends at a pin or via. No branches in the middle, no loose ends, no copper without a net.
   (If one is ever wanted, the track has to name the place, `"branch": [x, y]`. At the moment there is none.)
4. `inner1` is mainly vertical, `inner2` mainly horizontal, also for very short tracks. If there is no room, the connection stays open.
5. No corners of 90 degrees or sharper: always two bends of 45 degrees with a short piece between them, also around a pin.
6. At most one track between two neighbouring pins, straight and exactly centred in the gap.
7. At least 1.1 mm from the centre of the track to the centre of a pin or via of another net.
8. Spacing between tracks as outside, 0.635 mm centre to centre. The checker reports less than 0.6 mm (tool). Width 0.25 mm.
9. The three blue wires of the original each get a track of their own: U54-8 to U44-18, U54-9 to U140-23, U24-10 to U33-15.
10. Keep clear of the seven mechanical holes, the tools know them. Example: the hole next to P2-C1 leaves room for only one track.
11. `GND` and `+5V` need no tracks, the planes connect them. `-5V` does need tracks.

### Drawing habits, exceptions have to be looked at together

- No long diagonals and no zigzag, they block both directions. The checker reports diagonals longer than 3 u (tool).
- No going back and forth, no detours, no U-turn under an IC around a pin. **Rather leave a connection open than force it.**
- Leave the pin of an IC perpendicular to the pin row for at least 0.5 u, then diagonal, then in the direction of the layer, the same
  at the other end. Exception (proposal): straight between directly neighbouring pins of one net. Where two pin rows are only 1 u
  apart (U22/RN4/U31) there is only room for less.
- A track may run straight through pins of its own net.
- Horizontal tracks keep at least 1.9 mm from the pin rows of ICs, so that the pins can still be reached.
- Do not lock in the neighbours: before drawing, look which pins next to it still need a way out.
- Exceptions to the direction are possible near the board edge, in self-contained areas and for short pieces.
- For now strictly by the rule: no vertical tracks on `inner2`, no horizontal ones on `inner1`. Exceptions are discussed later, probably
  first at U131/U132/U140 and U139/U140.
- The RAM column U73, U83, U92, U102, U112, U122, U132 is expensive on `inner2`: cross it only if there is no other way.
- A bus runs through a column of ICs as a whole: all tracks move by 0.5 u at the same height, between the pins of one row and back at the
  next. So 15 signals fit through the RAMs of the right column. Single tracks that move at different heights block each other.
- The surroundings of the large ICs U139-U142 are planned later as a whole. No tracks from the SRAMs to U140 before that,
  except A13 and A14.
- The strip between U72 and U62 counts as used up, tracks may swing sideways there. The order of the pins A1, A2, A3 is reversed between SRAM
  and EPROM: the outer track passes under the EPROM and reaches its pin from behind.
- A via of the original that has an outer track on one side only shows where an inner track must begin. Such vias go before assumed
  tracks. Example: the vias of A13 and A14 under U62 lie almost exactly above U140-3 and U140-4.
- Horizontal tracks on `inner2` pass above U43, the space inside and below it belongs to the bundle U43 - U50. The gap between the
  jumpers E4 to E9 and U43 is full (IAD9, IAD11, IAD13).
- Vertical pieces on `inner2` are allowed at the edge of the board and between U41/U42/U50/U51, nobody else has to get there.
- The vias of Z80_D4 to Z80_D7 left of U27 have no outer track: `inner2` comes from U26 and goes on to U27, `inner1` goes down to U139.
  The pins U139-27 to U139-32 lie exactly below the gaps between the pins of the U35 column. The short horizontal swing of the bus on
  `inner1` inside U34/U35 is an exception, Oliver proposed the way past C14 and U35.
- The loops of A1 and A3 under U27 shut in U27-6 and U27-7, so A0 to A3 of U18 go to U19 and U28; U27 and U28 are connected outside.
- At the upper edge (U1 to U3, U9, RN1) the direction of the layers does not matter any more, `inner1` runs horizontally there as well.
- `inner2` between U18/U19 and U2/U3 is full now (five tracks at y 56.5 to 57.5).
- The vias of IAD0 (45.25, 45.25) and IAD1 (44.25, 44.5) are passed on `inner2` for now, open item in `TODO.md`.
- A signal without a pin or via on the way cannot change the layer. If it has to go far down and far to the right, the horizontal part runs along the edge of the board on `inner1` (IAD4), not across the middle.
- Z80_D3, D2 and D0 from U28 and U20 down to U141 shut in the vias of IAD12 and IAD15 under U44 on `inner1`, IAD9 has only a long detour (IAD10, 11, 13, 14 not checked). Look at them again before IAD8 to IAD15 are drawn.
- Next to think about: the way of IAD0 to IAD3 from U20 to U108 and U138 at the lower right.
- Keep `inner2` above U18 and U19 free, the space is needed for U2 and U3. Only small bows directly at the pin row.
- Z80_D3 of U27-13 has to come from somewhere else.
- DMA_RDY still has to go from its via (23, 12) under U82 to U76-11 on `inner2`, keep a way free.
- Finish a block (the SRAMs) before working on other parts of the board.
- Plan the connectors P1 and P2 as a group, not pin by pin. Ideas for P2: A13 goes up centred between A12 and B12; then B12 to U33-11
  on `inner2`; A18 to U40-9 below B19.

### Order

Agreed on 2026-12-25. Of the 562 connections 210 run almost only vertically, 170 almost only horizontally and 182 need both directions.

1. `inner1`: the short vertical connections (round 1), then `inner2`: all horizontal ones that go easily (round 2). Review by Oliver.
2. `inner1` again: the vertical connections that are left, also the long ones. Review by Oliver.
3. Both layers together: the connections that need both directions. Only 7 of the 182 have a pin or via of their own near the corner
   where they could change the layer. A track of step 1 or 2 may move a little if it is in the way,
   every such change is named.
4. At the end look at the connections that are still open one by one and decide on exceptions together.

**Reserve for step 3:** in steps 1 and 2 leave gaps between the pins free where the connections of step 3 have to pass later. The need is
estimated per pin row from the connections that are still open. Prefer a lane that leaves free gaps next to each other.

## Way of working

- Decisions of Oliver are fixed. Change only the place that is being discussed and direct neighbours if unavoidable. No global new
  calculation that also moves tracks that are already right.
- Say openly what is a conclusion of your own and what comes from Oliver. Report only what has changed.
- Judge by the look and not by the number of open connections: would a person have drawn it like this?
- The nets come from measurements and are correct (`connections.csv`, checked with `check_schematic.py`). If something does not fit, ask, do not
  change the net. Measurements are possible only on the removed board without power, never on the running system.
- Write into the project only while KiCad is closed, otherwise KiCad overwrites it. For a review write the board into a new folder
  outside the project. Do not overwrite a folder that may still be open.
- Commit only when Oliver asks for it. Everything in git is written in English.

## Tools

In `inner_layers/`, plain Python 3 without further packages. The board file is the only input besides the list of tracks.

| File | Purpose |
|---|---|
| `inner_tracks.json` | **the source of all inner tracks**, edited by hand or by a program |
| `open_connections.py [length] [filter]` | open connections, shortest first; agrees with KiCad |
| `suggest_tracks.py LAYER LENGTH` | adds simple tracks on one layer for open connections, leaves existing tracks alone; does not cross the RAM column |
| `check_tracks.py` | checks the list against the rules: `ERROR` must go, `LOOK` needs a decision |
| `picture.py OUT.svg X0 X1 Y0 Y1 [both/1/2/all]` | picture of a part with pins, nets, tracks and open connections |
| `write_board.py TARGET.kicad_pcb` | board with these tracks; replaces only the two inner signal layers |
| `kicad_open_count.py` | number of open connections counted by KiCad, whose DRC stops listing at 499 |
| `wdc_board.py` | common part: reads the board, coordinates, fingerprint of the outside |

Tracks drawn directly in KiCad on the inner layers are lost with the next `write_board.py`. Enter them in the list instead.

### Coordinates

Unit u = 2.54 mm, x to the right, y **up**. U31-15 is at (74.5, 46). Pins of a DIP are 1 u apart, so the middle of a gap is at half a unit.
KiCad: x = (x + 2.75) * 2.54 + 50.165 mm, y = (63 - y) * 2.54 + 38.1 mm. Points of tracks are best on a grid of 1/8 u.

### Format of a track

```json
{"name": "WORD2", "legs": [[1, "U22-7", [79.5, 47.625], [80, 47.125], [80, 43.75], [79.5, 43.25], "U31-7"]],
 "ok": "rows only 1 u apart", "note": "optional: why it runs like this"}
```

One leg is `[layer, start, point, ..., end]`, layer 1 or 2. Start and end are pins (`"U22-7"`) or original vias by their coordinates
(`"@51,37.25"`). A track that changes the layer has several legs which meet at a pin or via of the net. `ok` names the reason of an accepted
exception and silences the `LOOK` messages of this track, never the errors.

### One round

1. `open_connections.py 6` and choose an area, look at it with `picture.py ... all`.
2. Enter tracks in `inner_tracks.json`, then `check_tracks.py` until there are no errors, and look at the picture again.
3. `write_board.py` into a new folder outside the project, there run the DRC of KiCad: no errors allowed.
   `kicad_open_count.py` must give the same number as `open_connections.py`.
4. Review by Oliver, corrections, then the next round. Add the round to the table below.

## Already tried

- An automatic router with search and displacement connected everything, but with zigzag, long detours and tracks in the wrong direction. Oliver
  rejected it: nobody would have drawn it like this. Its programs are not kept.
- With all rules as fixed conditions between a third and a half of the connections stayed open. So the rules fit only with planning by hand.
- The programs that found the hidden tracks outside are not kept either. The outside is finished, its only source is the board file.

## Rounds

| Date | Content | Open connections |
|---|---|---:|
| 2026-12-25 | start, inner signal layers empty | 562 |
| 2026-12-25 | round 1: 125 short vertical connections on `inner1` (`suggest_tracks.py 1 12.5`), approved by Oliver | 437 |
| 2026-12-25 | round 2: 134 horizontal connections on `inner2` (`suggest_tracks.py 2 12.5`, then `2 100`), approved by Oliver | 303 |
| 2026-12-25 | round 3: SRAM block U70-U132 finished, all inner tracks between its RAMs drawn again: vertical bus through the right column on `inner1`, columns connected on `inner2`; approved by Oliver | 282 |
| 2026-12-26 | round 4: all ten addresses A1 to A10 from U72 up to the EPROM U27 and A13, A14 from their vias under U62 straight down to U140, all on `inner1`; the long A1 track U139-6 to U142-5 removed; approved by Oliver | 271 |
| 2026-12-26 | round 5: `inner2`: IAD8 to IAD15 from U35 to the vias under U44, RD_BIT0 to RD_BIT7 from U43 to U50, Z80_A8 U139-39 to U129-17; `inner1`: MEM_D from U25/U26 to U34/U35, DMA_RDY from U139-25 to its via under U82; approved by Oliver | 249 |
| 2026-12-26 | round 6: Z80_D0 to Z80_D7 between U16, U17, U25, U26 and the vias left of U27 complete on both layers; Z80_D3 U17-8 to U27-13 removed; approved by Oliver | 239 |
| 2026-12-26 | round 7: Z80_D4 to Z80_D7 from the vias left of U27 to U27-14 to U27-17 on `inner2`; approved by Oliver | 235 |
| 2026-12-26 | round 8: Z80_D0 to Z80_D7 straight down to the DMA U139 on `inner1`, D4 to D7 from the vias left of U27, D0 to D3 from U25; approved by Oliver | 227 |
| 2026-12-26 | round 9: Z80_D2 U27-11 to U28-11 on `inner2` (A0, D1 and five IAD tracks moved down by 0.25 u for it), Z80_D0 and D2 from U28 down to U141, Z80_D0 U27 to U18 on `inner1`; approved by Oliver | 222 |
| 2026-12-26 | round 10: Z80_A0 to Z80_A3 from U18 to U19 below the ICs on `inner2` and from U19 down to U28 on `inner1`; approved by Oliver | 215 |
| 2026-12-26 | round 11: U139 and U140 connected: Z80_D0 to D3 below the pins on `inner1`, D4 to D7 on `inner2`, A1 to A6, A11, A12; A1 U131-5 to U132-5 now runs over U140-31 | 199 |
| 2026-12-26 | round 12: Z80_D0 to D7 of U18, U19, U27, U28 complete and connected with U139 and U140; D3, D2, D0 from U28 straight down to U141 and on to U140, all on `inner1` | 192 |
| 2026-12-26 | round 13: HOST_A4 to A7 from U9 to U3 on `inner1`, RN1 to U2 on `inner2`; Z80_D0 from U139 now goes to U141-25, no loop at U140-14 any more | 185 |
| 2026-12-26 | round 14: OE_A from U18 to U19; U20 connected with U18 and U28 (IAD0 to IAD3, Z80_D0 to D2); Z80_D0 now goes down to U141 from U20 | 177 |
| 2026-12-26 | round 15: IAD4 from U19 along the upper edge and down at the right to U108; IAD5 from its via under U19 over U85 to U108 | 174 |
| 2026-12-26 | round 16: IAD0 to IAD7 as a bus on inner1: up from U19/U20, four tracks above and four inside the row U3 to U8, down beside U8 to U108 (replaces IAD4 of round 15 and the upper part of IAD5). IAD7 starts at U19-17, not at U6-11, this gives the order without crossings. Moved for it: Z80_D0 (link of U28 now U18-11 to U17-3), U11-9 to its via (62.5, 53), DISK_ACTIVE U14-9 to U23-9 | 168 |
| 2026-12-26 | round 17: Z80_D0 to D7 on inner1 from U15 over U33 to U88. For it IAD0 to IAD3 and IAD5 now stay in the gap between the U7 and U8 columns down to U98 and swing to the right under U98, not under U49; two short links moved to inner2 (HIGH_1 in U40, U137A-C in U59). Conclusion: the links U98 to U142 of D0, D1 and D5 are not needed when U142 gets D0 to D7 from U141 on inner2, as D3 already does | 155 |
| 2026-12-26 | round 18: IAD8 and IAD10 to IAD15 on inner1 from the vias under U44, sorted between these vias, straight down, along the lower edge and in the order 8, 10 to 15 straight up to U128. A first version without sorting (horizontals at U118/U128) was rejected by the user. IAD9 open: no way found to sort all eight between the vias (search by program, no proof), lane x 46.5 at its via is free. Z80_D0, D2 and D3 moved to the left of the vias | 148 |
| 2026-12-26 | round 19: P1 complete. Status ST0 to ST4 start at U79 (not U88), AD16 to AD23 at U98, AD8 to AD15 at U128, all on inner2 to the right and down beside P1, five tracks between the drivers and P1, the others between and right of the P1 pin rows. BUS_IEI2, BUS_INT2 and -5V on inner1 (-5V right of P1 to A29). Lower edge: IAD12 and IAD13 moved below the via (72.75, -27.5), IAD8 no longer runs around U142-6/7 | 131 |
