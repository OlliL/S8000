# Stückliste S8000 WDC Emulator, Schritt 1

Stand 24.12.2026, Schaltplan 0.3. ☑ = vorhanden (Fotos und Angaben vom 24.12.2026). „Liste“ = Anzahl laut Bestandsliste (etwa 10 Jahre alt). Alles bedrahtet (DIP), kein SMD.

## ICs

| ☐ | Menge | Baustein | Gehäuse | Liste | Position | Ersatz, falls nicht da |
|---|---|---|---|---|---|---|
| ☑ | 1 | **74F04** | DIP-14 | 2 | U3 | 74S04 |
| ☑ | 1 | **74F08** | DIP-14 | 2 | U7 | erst fragen |
| ☑ | 1 | **74F32** | DIP-14 | **1** | U6 | **keiner**, LS ist zu langsam |
| ☑ | 2 | **74HCT138** | DIP-16 | 3 | U5, U13 | 74F138 (1 Stück) |
| ☑ | 1 | **74F244** | DIP-20 | 7 | U12 | 74LS244 |
| ☑ | 3 | **74F245** | DIP-20 | 7 | U8, U9, U10 | 74LS245 |
| ☑ | 3 | **74LS374** | DIP-20 | 4 | U1, U2, U11 | erst fragen, **nicht** 74LS373 |
| ☑ | 1 | **74HCT688** | DIP-20 | 2 | U4 | AM26LS2521 (1 Stück, gleiche Pins) |
| ☑ | 1 | **IDT7130SA100P** | DIP-48 breit | 1 | U14 | keiner |
| ☐ | 1 | **ATmega1284P-PU** | DIP-40 breit | da | U15 | keiner |

## Transistor, Quarz, Widerstände

| ☐ | Menge | Bauteil | Liste | Position | Hinweis |
|---|---|---|---|---|---|
| ☑ | 1 | Transistor **C945** (NPN) | 18 | Q1 | Pinfolge nachmessen, im Plan E-C-B |
| ☐ | 1 | Quarz **20 MHz** | da | Y1 | mit 2 Pins, kein Oszillator-Block |
| ☑ | 3 | Widerstandsnetzwerk **4x 4,7 kΩ**, 5 Pins | 3 | RN1-RN3 | Pin 1 gemeinsam, nachmessen |
| ☑ | 2 | Widerstand **470 Ω** | da | R3, R8 | SMD 0805, auf der Lötseite zwischen zwei Nachbarpunkte |
| ☑ | 2 | Widerstand **2,2 kΩ** | da | R1, R7 | |
| ☑ | 8 | Widerstand **4,7 kΩ** | 8 | R9-R16 | ersetzen zwei Netzwerke |
| ☑ | 4 | Widerstand **10 kΩ** | da | R2, R4, R5, R6 | |

## Kondensatoren

| ☐ | Menge | Bauteil | Liste | Position | Hinweis |
|---|---|---|---|---|---|
| ☐ | 2 | Keramik **22 pF** | ? | C1, C2 | am Quarz, 18 bis 27 pF gehen auch |
| ☐ | 16 | Keramik **100 nF** | ca. 30 | C3, C5-C19 | einer je IC, einer an AREF |
| ☐ | 1 | Elko **100 µF**, 10 V oder 16 V | 9 + 1 | C4 | Polung beachten |

## Fassungen, Stecker, Platine

| ☐ | Menge | Teil | Liste | Für | Hinweis |
|---|---|---|---|---|---|
| ☑ | 3 | Fassung DIP-14 | da | U3, U6, U7 | |
| ☑ | 2 | Fassung DIP-16 | da | U5, U13 | |
| ☑ | 8 | Fassung DIP-20 | da | U1, U2, U4, U8-U12 | |
| ☑ | 2 | Fassung DIP-24, **breit** (15,24 mm) | da | U14 | hintereinander ergibt 48 Pins |
| ☑ | 1 | Fassung DIP-40, breit (15,24 mm) | da | U15 | |
| ☑ | 1 | Stecker DIN 41612, Bauform C, 96-polig, abgewinkelt | da | P1 | |
| ☑ | 1 | Stiftleiste 2x3 | da | J3 | Programmieranschluss (ISP) |
| ☑ | 1 | Stiftleiste 1x4 | da | J2 | serielle Schnittstelle, 5 V |
| ☐ | 1 | Lochrasterplatine 100 x 160 mm, einzelne Lötpunkte | da | | |
| ☐ | 1 | Fädeldraht | ? | | |

J4 (Stiftleiste 2x10 für den Logikanalysator) wird vorerst nicht bestückt.

## Notizen

| Fehlt | Ersatz gefunden |
|---|---|
| | |
| | |
| | |
| | |
