# Bill of materials Finch adapter board

56 parts, all through hole. The list describes the original board (Zilog 09-0265 REV A). It was checked against
the KiCad board and the photos of the original. U9 and C9 do not exist on the board. What the parts do is described in
[ADAPTER_BOARD.md](ADAPTER_BOARD.md).

## ICs

| Qty | Part | Package | Position | Function |
|---|---|---|---|---|
| 1 | **74LS00** | DIP-14 | U6 | 4x NAND, 2 inputs |
| 1 | **74LS04** | DIP-14 | U8 | 6x inverter |
| 1 | **74LS08** | DIP-14 | U15 | 4x AND, 2 inputs |
| 1 | **7416** | DIP-14 | U3 | 6x inverting driver, open collector |
| 2 | **7417** | DIP-14 | U1, U2 | 6x non-inverting driver, open collector |
| 1 | **74LS109** | DIP-16 | U5 | 2x J-K flip-flop |
| 1 | **74LS125** | DIP-14 | U7 | 4x bus buffer, tri-state |
| 1 | **74LS138** | DIP-16 | U4 | 3-to-8 decoder |
| 5 | **74LS163** | DIP-16 | U10, U11, U12, U19, U20 | 4-bit counter, synchronous reset |
| 3 | **75107** | DIP-14 | U13, U16, U17 | 2x differential line receiver |
| 2 | **75110** | DIP-14 | U14, U18 | 2x differential line driver |

## Resistors

| Qty | Part | Package | Position | Marking on the original | Note |
|---|---|---|---|---|---|
| 2 | Resistor **150 Ω**, 5 % | axial, pitch 10.16 mm | R1, R2 | brown, green, brown, gold | pull-ups to +5 V (`INDEX`, `BYTE CLOCK`); measured 153 Ω on an original board |
| 1 | Resistor network **5x 1 kΩ** | SIP-6 | RN1 | 6-1-102 | pin 1 common (+5 V) |
| 1 | Resistor network **5x 56 Ω** | SIP-6 | RN2 | MSP06C01-560G | pin 1 common (GND) |
| 1 | Resistor network **15x 82 Ω** | DIP-16 | RN3 | Allen-Bradley 316A820 | pin 16 common (GND); in a socket on the original |

## Capacitors

| Qty | Part | Package | Position | Marking on the original | Note |
|---|---|---|---|---|---|
| 24 | Ceramic **100 nF** | pitch 7.62 mm | C1-C8, C10-C24, C27 | I5M104 | |
| 2 | Tantalum **22 µF**, 15 V | axial, pitch 15.24 mm | C25, C26 | 150D ±10% 22UF 15DC | mind the polarity: square pad = plus |

## Connectors and switch

| Qty | Part | Position | Type on the original | Goes to |
|---|---|---|---|---|
| 1 | Box header 2x20, right angle, with key notch, pitch 2.54 mm | J1 | not known, any marking is hidden on the side facing the board | WDC (P2) |
| 1 | Card edge socket 2x25 | J2 | AMP 2-530843-9 | drive, command cable |
| 1 | Receptacle 2x10 | J3 | AMP 1-87456-6 | drive, data cable |
| 1 | Connector 7 pins, pitch 3.96 mm | J4 | AMP 1-87270-5 | drive, power; position 5 is the key and has no pin |
| 1 | Pin header 10 pins, right angle, pitch 3.96 mm | J5 | Molex 26-60-5100 | power supply |
| 1 | DIP switch, 4 positions | SW1 | CTS 206-4 | selects the drive address |
