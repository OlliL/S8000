# Bill of materials S8000 WDC Emulator, stage 1

As of 2026-12-24, schematic 0.3. ☑ = available (photos and information of 2026-12-24). "Stock" = quantity in the stock list (about 10 years
old). Everything is through hole (DIP), no SMD except R3 and R8.

## ICs

| ☐ | Qty | Part | Package | Stock | Position | Replacement if missing |
|---|---|---|---|---|---|---|
| ☑ | 1 | **74F04** | DIP-14 | 2 | U3 | 74S04 |
| ☑ | 1 | **74F08** | DIP-14 | 2 | U7 | ask first |
| ☑ | 1 | **74F32** | DIP-14 | **1** | U6 | **none**, LS is too slow |
| ☑ | 2 | **74HCT138** | DIP-16 | 3 | U5, U13 | 74F138 (1 piece) |
| ☑ | 1 | **74F244** | DIP-20 | 7 | U12 | 74LS244 |
| ☑ | 3 | **74F245** | DIP-20 | 7 | U8, U9, U10 | 74LS245 |
| ☑ | 3 | **74LS374** | DIP-20 | 4 | U1, U2, U11 | ask first, **not** 74LS373 |
| ☑ | 1 | **74HCT688** | DIP-20 | 2 | U4 | AM26LS2521 (1 piece, same pins) |
| ☑ | 1 | **IDT7130SA100P** | DIP-48 wide | 1 | U14 | none |
| ☐ | 1 | **ATmega1284P-PU** | DIP-40 wide | yes | U15 | none |

## Transistor, crystal, resistors

| ☐ | Qty | Part | Stock | Position | Note |
|---|---|---|---|---|---|
| ☑ | 1 | Transistor **C945** (NPN) | 18 | Q1 | check the pin order with a meter, E-C-B in the plan |
| ☐ | 1 | Crystal **20 MHz** | yes | Y1 | with 2 pins, not an oscillator module |
| ☑ | 3 | Resistor network **4x 4.7 kΩ**, 5 pins | 3 | RN1-RN3 | pin 1 common, check with a meter |
| ☑ | 2 | Resistor **470 Ω** | yes | R3, R8 | SMD 0805, on the solder side between two adjacent pads |
| ☑ | 2 | Resistor **2.2 kΩ** | yes | R1, R7 | |
| ☑ | 8 | Resistor **4.7 kΩ** | 8 | R9-R16 | replace two networks |
| ☑ | 4 | Resistor **10 kΩ** | yes | R2, R4, R5, R6 | |

## Capacitors

| ☐ | Qty | Part | Stock | Position | Note |
|---|---|---|---|---|---|
| ☐ | 2 | Ceramic **22 pF** | ? | C1, C2 | at the crystal, 18 to 27 pF work as well |
| ☐ | 16 | Ceramic **100 nF** | about 30 | C3, C5-C19 | one per IC, one at AREF |
| ☐ | 1 | Electrolytic **100 µF**, 10 V or 16 V | 9 + 1 | C4 | mind the polarity |

## Sockets, connectors, board

| ☐ | Qty | Part | Stock | For | Note |
|---|---|---|---|---|---|
| ☑ | 3 | Socket DIP-14 | yes | U3, U6, U7 | |
| ☑ | 2 | Socket DIP-16 | yes | U5, U13 | |
| ☑ | 8 | Socket DIP-20 | yes | U1, U2, U4, U8-U12 | |
| ☑ | 2 | Socket DIP-24, **wide** (15.24 mm) | yes | U14 | one behind the other gives 48 pins |
| ☑ | 1 | Socket DIP-40, wide (15.24 mm) | yes | U15 | |
| ☑ | 1 | Connector DIN 41612, type C, 96 pins, right angle | yes | P1 | |
| ☑ | 1 | Pin header 2x3 | yes | J3 | programming connector (ISP) |
| ☑ | 1 | Pin header 1x4 | yes | J2 | serial interface, 5 V |
| ☐ | 1 | Perforated board 100 x 160 mm, single solder pads | yes | | |
| ☐ | 1 | Wiring wire (enamelled) | ? | | |

J4 (pin header 2x10 for the logic analyzer) is not fitted for now.

## Notes

| Missing | Replacement found |
|---|---|
| | |
| | |
| | |
| | |
