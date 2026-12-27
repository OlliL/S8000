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
| `Signal.inner1` (`In2.Cu`), `Signal.inner2` (`In3.Cu`) | complete since round 59 (no open connection), see the table of rounds. The source is `inner_layers/inner_tracks.json`, `S8000_WDC.kicad_pcb` may be some rounds behind (its round is named in `LAYOUT.md`, "Check"), write it with `write_board.py` |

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
9. The three blue wires of the original each get a track of their own: U54-8 to U44-18, U54-9 to U140-23, U24-10 to U33-15. All three are done (U54-8 in round 36, U54-9 in round 45).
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
- Net-(U125A-Q): the track from U107-1 to the via (78,-3.5) stays on inner2 (Oliver decided this on purpose, do not move it to inner1).
  Tracks which have to pass there go through U107, or below the via (78,-3.5) through U116/U117 or further down.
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
- DMA_RDY from its via (23, 12) under U82 to U76-11 on `inner2`: done in round 36.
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
| `spread_tracks.py [seconds]` | moves pieces of the tracks parallel to themselves away from foreign pins and vias, never changes a way; run `check_tracks.py` and the KiCad check afterwards |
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
| 2026-12-26 | round 20: Z80_A0 to Z80_A15 to U108 and U118 on inner2 without crossings. To U108 from top to bottom: A7, A5, A1 from U73, A3 from U83, IAD5 from U85, A6 from U83, A4, A2 from U102, A0 from the via (34.25, -8.75). To U118: A9, A10, A8 from U122; A11 to A15 from U139/U140 along the lower edge and up in the gap U137/U138 (vertical on inner2, exception to be confirmed). IAD5 between U85 and U108 redrawn. INDEX_SECTOR- was locked in, solved in round 21 | 115 |
| 2026-12-26 | round 21: INDEX_SECTOR- as Oliver read it from the original vias: U68-1, via above U67-7, inner1 down to the via (74.5, 3.75) above U106-15, inner2 to U141-21. For this all bus tracks that run over the whole width on inner2 pass north of the via (74.5, 3.75); A8, A9, A10 go down again right of it, A0 stays inside U106/U107. The inner1 track between U67-6/7 (U77B-Q) moved to U67-5/6, Z80_D3 U141-28 to U142-40 below the pin row, HOST_PATH- and DRIVE_RESET at U96 closer to the pins | 113 |
| 2026-12-26 | round 22: U139 to U142 connected to each other completely (Z80_D0 to D7, HIGH_2). U140 to U141: D4, D5, D6 below the pin row, D7 and HIGH_2 above it on inner2, D0 and D1 on inner1 inside U140/U141. U141 to U142 all on inner2: D4 to D7 along the lower pin row, D0 to D3 along the upper one, so that inner1 stays free as lanes upwards from every pin of U142. INDEX_SECTOR- 0.3 u higher under RN2. To solve: Net-(U137A-C) @99.5,26 to U137-11 has no free way left on one layer (before only on a detour around the RAMs on inner2) | 104 |
| 2026-12-26 | round 23: IAD9 connected as Oliver planned it. IAD12 leaves its via under U44 to the left and runs between Z80_D2 and IAD15; so IAD9 can leave between the vias of IAD14/IAD15 and IAD10 upwards, runs along the upper edge between IAD3 and IAD0 and comes down straight to U118-3. Order at the lower edge from outside: 12 15 14 13 11 10 8; IAD12, 13, 14, 15 now end at U118 (not U128), IAD12 passes above the end of IAD14. The long track of Z80_D0 on inner1 (U20-12 to U141-25) is gone, U20-12 is connected to U18-11 on inner2 (as Z80_D1). Z80_D3 and D2 one gap to the left at U44. Moved to inner2: Net-(U12A-C) U11-9 to via, Net-(U14-CEP) U14-7 to U23-7 | 103 |
| 2026-12-26 | round 24, as Oliver planned it: room at the left of U79 and U88 on inner1 for ~{STATUS_VI_ACK}. Order of the data lines at the right is now D5 D2 D4 D3 (from left), sorted between U15 and U33, which is the order needed at U88. From U59 to U79 all of D7 D0 D6 D1 D5 D2 D4 D3 run one pin gap further to the right, D3 at the right of U59, U69 and C23. IAD6, IAD4, IAD7 and -5V run close to C24 (x 103.25 to 104) between y 26 and 13. The gap between pins 93.5 and 94.5 is free on inner1 from U59 down to U88 (the via (94,15) of STEP_DIR lies in it) | 103 |
| 2026-12-26 | round 25, as Oliver planned it: the data lines at U69 and U79 one more pin gap to the right (D7 between U79-3 and U79-4, D2 D4 D3 at the right of U79). IAD5 now runs between U79-2/U79-3, IAD2 between U79-1/U79-2, and IAD1, IAD0, IAD9, IAD3 between the via (91.75,18.25) of ~{STATUS_VI_ACK} and U79-1, so inner1 is free at the left of this via. IAD0, 9, 3, 2, 5 go down diagonally through U88 and U98 to U108; the horizontals under U98 are gone. U79-12 is connected to the via on BOTTOM, no inner2 track needed | 103 |
| 2026-12-26 | round 26 (rejected): Net-(U125A-Q) had been moved to inner1 to make room between U107 and U117 | 102 |
| 2026-12-26 | round 27: ~{STATUS_VI_ACK} connected on inner2 from the via (91.75,18.25) to the via (84.5,3.75), vertical piece at x 83.5 beside the address lines. Net-(U125A-Q) as before on inner2. Through U107 from above: A7 (close below the via (84.5,3.75)), A5, A1, A3, IAD5, A6; A4 leaves U107 downwards directly behind pin 1 and comes back into U108 before U108-1. Z80_A2, A0, A9 go through U116 below the via (78,-3.5) (A2 and A0 up again between U117-14/13 and U117-13/12, A9 on through U117), Z80_A10, A8 pass at the left of U116 and below U116/U117 | 102 |
| 2026-12-26 | round 28, as Oliver planned it: Z80_A1 stays inside U107/U108 and reaches U108-17 from below, A1, A3, IAD5 moved down to A6 and A4 (0.24 u apart), the channel above U108 has one track less. ~{STATUS_VI_ACK} complete: on inner1 from the via (84.5,3.75) below U116-8 to U116-11 and down between the vias (76.5,-3.5) and (78,-3.5) to U126-2. Still closed: STEP_DIR at the via (94,15) (Oliver looks at it next) and Net-(U137A-C) @99.5,26 to U137-11 | 101 |
| 2026-12-26 | round 29, as Oliver planned it: no address line passes above the via (87.5,3.75) of STEP_DIR on inner2 any more. Z80_A5 stays inside U107 and U108 at the upper pin row and leaves between U108-18 and U108-17, Z80_A7 dives through U107 between pin 13/12 and pin 10/9 and runs straight above the pin row to U108-11. Z80_A0, A2, A4 reach U108 from below. For this the order of the lines had to change at the RAMs: A0 A2 A4 A9 A8 A10 (from above) instead of A4 A2 A0 A9 A10 A8; A2 and A4 now start at U122-6 and U122-4 (before U102), A9, A8, A10 at U132-16, U132-17, U132-15 (before U122) | 101 |
| 2026-12-26 | round 30: Z80_A6 reaches U108-8 from below too, as Oliver wanted. It starts at U122-2 (before U83). Order at the RAMs from above: A0 A2 A4 A6 A9 A8 A10. A0 and A2 come down beside U107 and leave it downwards behind pin 2 and pin 1, A4 and A6 come through U116. Through U107 and U108 only A7, A5, A1, A3 and IAD5 remain | 101 |
| 2026-12-26 | round 31: STEP_DIR on inner2 from the via (87.5,3.75) to the via (94,15), vertical piece between U97/U87 and U98/U88. Next: Z80_D0 to D7 at the right (U8, U15, U33, U88, U98 are connected among themselves) have no connection to the rest yet, one track each is missing | 100 |
| 2026-12-26 | round 32: data bus of the right group on inner2 to the rest: D6 (U8-16 to U11-10), D4 (U8-12 to U12-2), D7 (U15-18 to U12-12) through U8 to U5; D0 (U15-3 to U28-9), D2 (U33-14 to U28-11), D1 (U33-16 to U28-10) through U32 to U29. U20 cannot be reached from the right, IAD2 and IAD3 run around it. Still open: D3 and D5. Their pins U20-13, U28-13 and U28-15, U19-13 lie in the area enclosed by IAD2/IAD3 (right) and IAD0/IAD1 (below) | 94 |
| 2026-12-26 | round 33, as Oliver planned it: Z80_D3 on inner1 from U8-9 between U8-13 and U8-12 to the upper edge, between IAD6 and IAD5 to the left, down between U3/U19 and C4, around the via (50,53.5) of IAD5 and from the left to U20-13. IAD5 0.25 u lower and closer to C4, IAD2, IAD3, IAD9, IAD0, IAD1 one gap further to the right at the upper row of U20, Z80_D4 from U8-12 to U15-13 now at the right of D3. Still open: D5 | 93 |
| 2026-12-26 | round 34, as Oliver planned it: the tracks around the via (50,53.5) of IAD5 closer together and further to the left; Z80_D3 from U8-9 now ends at U28-13 and goes on inner2 from there to U20-13; IAD5, IAD2, IAD3, IAD9, IAD0, IAD1 lower at the upper edge; in the free lane Z80_D5 on inner1 from U8-15 around the same via to U19-13. Z80_D1 from U18-13 to U20-11 (inner2) taken out for this, Oliver looks for a new way to U20-11 | 93 |
| 2026-12-26 | round 35, as Oliver planned it, all on inner2: Z80_D1 from U17-4 to U18-13 taken out, instead from U27-10 around U27-8 (gaps 8/9 and 7/8), to the left through U35 and U34, up at the left of U25 and from above to U25-5. Z80_D5 from U19-13 now above the lower pin row of U19 and through U18-11/12 to U27-15. In its old place Z80_D1 from U20-11 (through U20-12/13) to U18-13. The data bus is complete | 92 |
| 2026-12-26 | round 36, as Oliver planned it: BCLK on inner1 from the via (54.5,29.5) to U93-3. For it the nine tracks beside U93, U103 and U113 moved to the left: D3, D2, IAD12 at the left of C39, IAD15, IAD14, IAD13, IAD11 at the right of it, IAD10 and IAD8 through U93-1/2 and 2/3; from U103 on they go back step by step to the old places at U133. Blue wire U44-18 to U54-8 on inner2, down between U44 and C16. DMA_RDY on inner2 from the via (23,12) between U82-16/15, around U72-3 and through U73, U74, U75 to U76-11 | 89 |
| 2026-12-26 | round 37, as Oliver planned it: BCLK on inner1 from U113-3 to U124-1, the net is complete. For it IAD11 at the left of U113-1, IAD10 and IAD8 through U113-1/2 and 2/3; IAD13, IAD11, IAD10, IAD8 straight down through U123 and U133 (x 47.5 to 50.5) and to the right only below U133. Z80_A0 on inner1 from the via (34.25,-8.75) down to U140-30 | 87 |
| 2026-12-26 | round 38, as Oliver planned it: address bus A0 to A15 complete. Z80_A0 on inner1 from the via (34.25,-8.75) straight up at x 34 to U27-8. IAD13, IAD11, IAD10, IAD8 pass U54 at the right of U54-11, IAD13 below the via (46,34.25) of IAD9; in the free place Z80_A12 on inner1 from U54-11 to U74-2 | 85 |
| 2026-12-26 | round 39, as Oliver planned it: HIGH_2 and MREQ complete. INDEX_SECTOR on inner2 from the via (74.5,3.75) beside the address lines to the left and down, through U123-11/10 to U141-23 (its old track at x 64 is gone). For it A9, A8, A10 one lane further out, A6 beside A4 through U95 and U94, A0 through U113. HIGH_2 on inner1 from U141-13 to U123-10, at the left of U133-8 so that this pin stays free, and on inner2 from U123-10 to U137-13. MREQ on inner1 from U29-1 through U36 to U45-4 | 82 |
| 2026-12-26 | round 40, as Oliver planned it: HIGH_2 from U137-13 now below the upper pin row of U137 to U133, between U133-10/9 up to U123-10. In the free place Net-(U33-OEa) on inner2 from U133-8 to the via (63.25,2.25), from there on inner1 as a long diagonal to the via (90,46.75), above the via (89,49.25) so that P2_INDEX still reaches it. No net is cut off completely, but on inner1 these now have to go around the lower end of the diagonal: U14-MR U95-8 to U39-1, RN4-R4, CRC_ERROR, DMA_BUSREQ to U38-13, IN_DS | 80 |
| 2026-12-26 | round 41, as Oliver planned it: DMA_BUSREQ complete. Net-(U33-OEa) on inner1 from the via (63.25,2.25) through U105 to the right and only at U106 upwards, so the vias above U105 are free to the top again. DMA_BUSREQ on inner1 from the via (68,3.75) to U38-13 and on inner2 down to the via (66.5,-18.25); HIGH_2 on inner2 for this below that via, then between U133 and RN2 to U133-10/9. D0 to D3 did not have to move. Longer ways on inner1 now: CRC_ERROR and P2_INDEX from their vias above U105 down to U141/U142, P2_INDEX up to (89,49.25), RN4-R4, IN_DS | 78 |
| 2026-12-26 | round 42, as Oliver planned it: HOST_A15 U1-2 to U10-12 on inner2 through U1. HOST_A4 to A7 on inner1 now inside U1, U2 and U3, to U3-1 to U3-4 from above; for this order A4, A5, A6 leave U9 downwards and come up beside C1. Z80_D0 at the left of the via (32.75,51), HIGH_3 from this via between U18-19/18 up, to the right and between U19-22/21 down to U19-8. RD_BIT12 to 15 (U51, U52, U53) and WR_BIT0 to 15 (U60 to U63) complete on inner2; for it RD_BIT0 to RD_BIT7 between U43 and U50 moved to the left (RD_BIT0 and 1 both between C20 and U51, 0.24 u apart, more than 0.5 u to the pins) and Z80_A8 U72-17 to U73-17 leaves through U72-16/15. RD_SERIAL on inner2 from U43-2 through U54 to the via (74.25,37). It passes below U54-9, so Z80_BUSACK (which had only a detour on inner2 before) has a longer one now | 58 |
| 2026-12-26 | round 43, as Oliver planned it: IAD7 from U19-26 to its via (37.5,53.5) on inner1 instead of inner2. Z80_A0 to A3 and OE_A between U18 and U19 now above this via. In the free place IN_DS, HOST_A0, A2, A3 from U18-3, 4, 6, 7 to U19-3, 4, 6, 7 on inner2: below the pin row of U18, up between U18-14 and U19-1, above the pin row of U19. For it Z80_D5 and IAD5 now below the lower pin row, Z80_D1 above it (they changed places), Z80_D0 and HOST_A1 a little higher | 54 |
| 2026-12-26 | round 44, as Oliver planned it, all on inner2: IAD2 and IAD3 up between U2 and U3, through U3 and down between C4 and U4. RD_HOST_REGS from U18-19 downwards, below the upper pin rows and between U19-25/24 up to the via (54,56.5). WE2 from U18-25 above IAD3 to the via (43.5,61) (U19-25 is connected to it outside). RD_SERIAL now leaves U54 upwards between C16 and U45 and runs inside U45 and U46; beside it WR_DATA_ON from U63-9 through U54 to the via (73.5,30.5) and DMA_CYCLE from U46-2 to the via (53,24.25). In the left part only Z80_BUSACK is open now | 51 |
| 2026-12-26 | round 45, as Oliver planned it: Z80_BUSACK (blue wire) complete on inner1 from U54-9 to the via (44,1.25), at the left of C39. For it IAD15, 14, 13, 11, 10, 8 run to the right between U44 and U54, pass U54-9 at the right (x 51.5 to 53.45, beside C16) and come back to the left row by row through U54, U64, U74 and U84; from U93 down they are as before. They stay at the left of BCLK, so BCLK U113-3 to U124-1 and HIGH_2 did not have to move. BCLK from its via (54.5,29.5) runs further to the right down to U84. Z80_D3, D2 and IAD12 only a little at U84 to U93. The horizontals of IAD14 and IAD15 on inner1 below U44 (about 7 u) are accepted by Oliver as long as nothing else has to pass there. The left part of the board is complete | 50 |
| 2026-12-26 | round 46, Oliver asked for about ten simple vertical connections on inner1 between U142 and U30/U31, taken from left to right: RD_WORDS_DONE (61.25,35) to (61.5,13.5), IORQ U65-5 to U95-2, CRC_ERROR (64,22) to (65.5,3.75), MEM_WR U46-1 to (65,20.25), RD_START U85-13 to (66,12.25), WR_DATA_ON U31-11 to (73.5,30.5), WR_START (75.5,3.75) to U142-9, RD_START (76.5,3.75) to U142-10, STEP_DIR (87.5,3.75) to U142-15, Net-(U107-Pad2) U107-2 to U117-6. No existing track moved. WR_START and RD_START shut off what comes from the right: IN_DS to U126-1 has no way any more (22 u on inner1 before), Net-(U125A-D) U107-3 to (74.5,-12.75) only a detour (19 u before), Net-(U78A-R) (69,-0.75) 40 u instead of 21 u | 40 |
| 2026-12-26 | round 47, as Oliver planned it, inner1: WR_START and RD_START pass U136 and U126 at the left and come back to their old way between U126 and U116. STEP_DIR runs along the lower pin row of U127, up between U127-6/7 and through U117 to its via (87.5,3.75). In the free place Net-(U125A-D) from U107-3 over U107-2, down between U107-1/2 to the via (74.5,-12.75). IN_DS (86,3.75) to U126-1 has a way on inner1 again (22.5 u). U137-2 is already connected to the other BCLK pins on BOTTOM, so the track from the via (62,-13) planned first is not needed. Open for BCLK is the way to (98.5,26), for Net-(U137A-C) the one to (99.5,26) next to it | 39 |
| 2026-12-26 | round 48, as Oliver planned it: Net-(U137A-C) on inner1 from U137-11 below STEP_DIR to the right, through U128, U118, U108, U98 and U88 to the via (99.5,26). For it the tracks at the left moved in U59, U69 and U79: IAD5, Z80_D7, D0, D6 and D1 one or two gaps to the left (now nearly straight), IAD2, 3, 9, 0, 1 at the left of U59, U69 and U79 (IAD1 at the left of the via (91,19.5), IAD0 between it and (91.75,18.25)). The gap x 98 in U69 and U79 is kept free for BCLK to (98.5,26). BCLK is still open: in the upper pin row of U108 (y 3) only the gaps x 97 and 98 lie between the pins of IAD2 (96.5) and IAD4 (98.5), IAD5 and Net-(U137A-C) use them | 38 |
| 2026-12-27 | round 49, as Oliver planned it: BCLK complete on inner1 from U137-2 beside Net-(U137A-C) to the via (98.5,26). For it a new order of the IAD tracks along the upper and right edge, from the inside: IAD9, 1, 0, 3, 5, 2. IAD9 runs inside U29 and up at the right of U29 and U20, comes down between U107 and U108 and reaches U118-3 from the left. IAD3 leaves U108-5 through U108-17/18. IAD5 runs beside IAD2, leaves U20 between U20-3/4, goes around U20-3 and through U20-13/14 to the via (50,53.5). In U98 IAD2 uses the gap U98-16/17 and IAD5 the one at its left (U98-17/18). Net-(U137A-C) now passes U108 one gap further to the right. The short horizontals of both tracks at U118/U128 are an exception to the rule for inner1 | 37 |
| 2026-12-27 | round 50, as Oliver planned it. inner1: STATUS_VI_ACK leaves U126-2 downwards and goes through U126-4/5 and U126-9/10; in the free place IN_DS from U126-1 through U126-12/13, above the via (78,-3.5) and between U97 and U107 to the via (86,3.75). inner2: IN_DS from this via beside STEP_DIR (moved down a little) to the right and up, above the upper pin row of U79's bus tracks to the via (99.5,21.25). HIGH_2 no longer U137-13 to U123-10, but U137-4 around U142 on the outside, in at U142-18/19, out at 22/23, to the left below D0 and D1, in at U141-18/19, out at 26/27, to U123-1; D0 to D3 moved for it, D2 and D3 pass below the via (51.5,-21.75). INDEX_SECTOR U141-21 to 23 now below the pin row. P2_INDEX U141-22 on inner2 through U133, U123, U124 and up at x 62 (at the left of U33-OEa) to the via (69.75,3.75), from there on inner1 to the via (89,49.25). There was no room for it between U103 and U104 (C40). For it A9 now also runs inside U94 and U95, A4 and A2 above the vias (58,6.75) and (64.25,6.75). Net-(U33-OEa) goes straight from the via (90,46.75) through U32-9/10. Net-(U14-MR) U95-8 to U39-1 now has only a detour on inner1 (63 u, 35 u before) | 33 |
| 2026-12-27 | round 51, as Oliver planned it, all on inner2: CRC_ERROR complete. From U142-7 downwards, to the right around U142 outside HIGH_2, up through U137-4/5, to the left through U137, U136 and U135, up at x 66.5 through U135, U125 and U115, through U105 and out between U105-10/11, above the vias to the left to the via (65.5,3.75). For it P2_INDEX, INDEX_SECTOR and A10 one step up at U95, A8 and A9 now inside U94 and U95, A6, A4 and A2 above the vias (58,6.75) and (64.25,6.75) | 32 |
| 2026-12-27 | round 52, as Oliver planned it, all on inner1: Net-(U14-MR) complete, U95-8 to U39-1 between DMA_BUSREQ and P2_INDEX; for it DMA_BUSREQ goes straight up from U95-8/9 through U85 and only then to the right. WORD3 complete, from U76-1 up at x 64, to the right between U37 and U46 and to the via (74,42). For it CRC_ERROR (64,22) to (65.5,3.75) passes at the left of C30 and U85. WR_DATA_ON now between U47-2/3 | 30 |
| 2026-12-27 | round 53, Oliver asked for the simple near connections of P2, the tracks are planned by Claude, all on inner2: P2_CB0, CB2, CB3, CB4, CB5, UNITACK0, UNITACK1, UNITACK2, READ_ENABLE- complete. Moved for it: CB1 (a little lower), CB6 and CB7 one gap down at P2, ATTACK one gap up, Z80_D7 at the left of RN6-2. In the rows of P2 there is one track per gap (the gaps are at whole y). Used between rows C and B: y 58 to 53 and 48 to 40; free: 52 to 49 and everything from 39 down. Plan for the rest: WRITE_ENABLE+/- (B20, A20) through the gaps 39 and 38; WRITE_CLK+/- and BI-DATA+/- come from below, pass at the right of row A (x 106 and more) and reach A12 and A16 from the right, B13 through gap 46 and B17 through gap 42 between the pins of row A. In the way of WRITE_ENABLE+/-: HIGH_1 U40-10 to U40-4 (x 96). Longer now: HIGH_1 E28-1 to U40 (39 u, 25 u before) | 20 |
| 2026-12-27 | round 54, as Oliver planned it, all on inner2: all connections of P2 complete. HIGH_1 U40-10 to U40-4 now between U40-13/14 instead of U40-11/12. In the free place WRITE_ENABLE- U40-12 to B20 (gap y 39) and WRITE_ENABLE U40-13 to A20 (gap y 38, up between rows A and B). At the right of row A, from the inside out: BI-DATA RN7-6 to B17 (gap y 37, in at 42), BI-DATA- U49-9 to A16 (gap 36), WRITE_CLK U49-13 to B13 (gap 35, in at 46), WRITE_CLK- U49-12 to A12 (gap 34). For it the -5V supply of U48-13 comes no longer from U49-11 but from the via (101.75,34.5), y 33.75; U49-11 has its supply on inner1 from U40-11. HIGH_1 E28-1 to the rest of its net has only a very long way left on one layer (97 u, 39 u before), RD_ACTIVE 102 u (66 u before), RN4-R4 125 u (85 u before) | 14 |
| 2026-12-27 | round 55, as Oliver planned it: HIGH_1 complete, all its parts are joined now, E28-1 to U40 is not needed any more. inner1: from E31-1 to the left at y 57.25, down between U13-13/14 and U13-3/4, through U22, RN4, U31 (3/4), U38 (13/14 and 2/3) and between U47-14/15 to U47-1. inner2: from U47-1 down at the right of the via (73.5,30.5) and to the left to U56-2. Moved for it: DMA_BUSREQ between U47-15/16, close (1.1 mm) between the via (74.25,37) and U47-15; WORD4 U22-3 to U31-3 now at the left of the pins | 12 |
| 2026-12-27 | round 56, planned by Claude, Oliver agreed to the way: U96-8, 9 and 10 complete, each on inner1 up to a via that had no use so far. U96-10 Net-(U66B-C) to (87,23); U96-9 Net-(RN4-R3) to (88,24.25) and from there on inner2 at y 24.5 to the via (73.25,25.5); U96-8 LAST_BIT_DLY2 below U96-9 and 10, up between U96-10/11 to (85.5,31.75). The way of RD_START (76.5,3.75) to (79.5,11.75) stays free (10.8 u). Moved: HIGH_1 (88,32) to U78-10 now at the right (x 88.5), Z80_BUSREQ below U96-11. Longer: Net-(U78A-R) (62 u, 40 u before) | 8 |
| 2026-12-27 | round 57, as Oliver planned it, all on inner2: Net-(RN4-R4) complete (39 u). From U31-12 down at x 77 between the pins (vertical on inner2 is Oliver's decision here), above U57's lower part to the left at y 26.75, down between U66-5/6 at x 69.5 and to the via (74,17.25). It goes at the left of U66-6 and not through U67-4/5, because the tracks of U96-9 and 10 (y 24.25 and 24.5) and U66A-Q- (y 22.75) are in the way there. For it Z80_D0, D1 and D2 go up beside U31 and pass through U22 and U21 instead of between them and U31/U30; not through U23, there the track U14-7 to U23-7 is in the way. RD_SERIAL (74.25,37) to (89,37.25) now has to go around U31-12 (27 u, 15 u before) | 7 |
| 2026-12-27 | round 58, idea by Oliver, all on inner1: Net-(U78A-R) complete, U86-8 through U86 to the left, out between U86-1/2 and at the right of Net-(U33-OEa) down to the via (69,-0.75). For it LAST_BIT_DLY2 now passes at the right of U86 (x 81.75) and INDEX_SECTOR passes around U86-8 on the right, then back to the left inside U86 and between U96-14 and U33-OEa to the via (74.5,3.75). Different from Oliver's words: INDEX_SECTOR goes back inside U86 and not below it, because otherwise RD_START and WR_START are cut off. Planned by Claude: WR_START (75.5,3.75) through U86, up at x 81.4 to the via (80.5,18.75), and RD_START (76.5,3.75) to (79.5,11.75), both complete. Net-(U33-OEa) moved a little (x 72.7 to 73.2, y 1.5 to 11.8) | 4 |
| 2026-12-27 | round 59, **no connection open any more**. RD_ACTIVE- as Oliver planned it, inner1: from U78-6 up at x 89.5, between the via (88,32) and E32, at the right of U48-8, U39-9 and U32-9 (x 90.45), between U32-9's via and U23-8 into U23, up through U14 and to the left to E30-1 (E30-1, U22-13 and the via (81,52) are joined on the outside, so the way down to the via is not needed). Moved for it: IAD9, IAD1, IAD0 to the right beside U23 to U48, IAD3 now at the right of C15 next to IAD5 and IAD2; P2_INDEX between U32-12/13, Net-(U33-OEa) between U32-10/11, HIGH_1 between U58-10/11. Planned by Claude: DISK_ACTIVE U14-9, U23-9, U32-9, U39-9 now all on inner2; for it Z80_D0, D1, D2 pass through U39 instead of U32; INDEX_SECTOR U68-1 to the via (90,44) on inner1; RD_SERIAL from the via (74.25,37) on inner2 around U31-12 to the via (89,37.25) | 0 |
| 2026-12-27 | round 60, Oliver asked for more distance to the pins: `spread_tracks.py` moved pieces of 103 tracks parallel to themselves, no way changed, tracks still at least 0.6 mm apart (centre to centre). Copper gap between track and foreign pin or via: places below 0.3 mm on both inner layers 239 before, 67 now; places with 0.19 mm or less 41 before, 6 now (U133-6/7, C55-2, U134-1, U67-13, C54-1, all inner1) | 0 |
| 2026-12-27 | round 61, as Oliver planned it, inner1: at U133 the IAD bundle pulled down, IAD13 and IAD14 pass below the via Z80_A0 (52.25,-18.25), IAD8, IAD10 and IAD11 have normal distances now. Z80_D3 and Z80_D2 straight down at the left of C54, IAD12 and IAD15 straight between C54 and the via (45.5,-14.5). P2_INDEX goes horizontally between U67-13 and the via above it. By Claude, inner2: the four tracks at the right of P2 nearer to the pins, distance to the board edge 1.9 mm (0.47 mm before). Smallest copper gap to a foreign pin or via on the inner layers now 0.20 mm. Smallest distance to the board edge 0.61 mm: IAD12 and Z80_A15 below U142 | 0 |
