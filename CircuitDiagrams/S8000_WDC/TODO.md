# S8000 WDC: Plan und Stand

Ziele: das Board vollständig verstehen (Beschreibung von oben nach unten), ein
mehrseitiger KiCad-10-Schaltplan im Stil von `S8000_CPU` mit sauberem ERC und
eine vollständig kommentierte Firmware (`firmware/WDC`).

`[ ]` offen · `[x]` erledigt · **(O)** Oliver · **(C)** Claude

Stand der Netzliste jederzeit abrufen: `python3 netlist/netdb.py`

| Stand 23.12.2026 (Liste 1, Gruppen 1–10, 20–32, Listen bis 50 eingearbeitet) | IC-Pins |
|---|---:|
| Gesamt | 2450 |
| Gemessen (eigene Zeile oder über ein gemessenes Netz, inkl. freie Pins) | 2240 |
| Versorgung/NC laut Datenblatt, nicht gemessen | 210 |
| Hinweise aus Altplan und/oder Bild | 0 |
| Ohne jede Information | 0 |

## Zu klären

- [x] (O) **Liste 51**: Versorgung von P1, P2 und Taktreibern gemessen. 51l bis 51z entfallen: Alle bekannten Netze sind schon
      abgesucht, die Pins gelten als frei (abgeleitet, siehe `netlist/abgefahren.csv`)
- [x] (O) **Liste 52**: RN1-2, RN3-4, RN3-5 und RN4-2 sind frei
- [ ] (O) **P2-A9** (`CYACK-`): Der Diodentest zeigt "6" gegen GND, auch an U24-1 gegen U24-7. Das sind wohl nur wenige Ohm. Im Plan
      nicht mit GND verbunden. Auf dem FINCH-Adapter liegt die Leitung ohnehin an GND
- [x] (C) Ergebnisse der Listen 51 und 52 in Schaltplan, Leiterplatte und Dokumente übernehmen (KiCad muss geschlossen sein):
      OPEN durch Versorgung oder "nicht verbunden" ersetzen, Polung der kleinen Kondensatoren prüfen
- [x] (O) **RN1-1**: liegt an +5V, nicht an GND (Liste 51); `connections.csv` berichtigt
- [x] (O) **C5–C59** alle zwischen +5V und GND (Liste 51). GND ist unten und rechts, außer am Kondensator über U116 und neben TP4: GND links
- [x] (O) **C1–C4** und **C60** (der kleine neben C3) geklärt am 24.12.2026: C1, C2, C4 an +5V/GND, C3 und C60 an GND/-5V
- [x] (O) **CLKDRV1, CLKDRV2**: Aufdruck HPI-1014-782 (blaues Hybridmodul, kein Datenblatt gefunden). Pin 1 = +5V, 3 = Eingang,
      5 = GND, 6 = Ausgang gemessen; 2 und 4 frei, wie bei U79 und U80 der CPU-Karte. Punkt = Pin 1, an der Platinenkante.
      Invertierend laut Original-Schaltplan der CPU-Karte ("Z80A DRVR")
- [x] (O) **RN1-2, RN3-4, RN3-5, RN4-2**: frei (Liste 52)
- [x] **RN7-4, -5, -6** an U49-12, -9, -8 (Bahnen auf der Rückseite). RN7-1 an GND, abgeleitet aus der Messung U49-9 → GND
- [x] (O) **RN7-2** an U49-13 gemessen (24.12.2026)
- [x] (O) **RN7-3**: frei (abgeleitet, Liste 51)
- [x] (O) **P1, Versorgung** (A/B/C 28, 29, 32 und C4, 7, 11, 15, 19, 23): gemessen (Liste 51)
- [x] (O) **P1, Signale**: A15–A17, A30, A31, B13, B16, B17, B30, B31, C1, C2, C5, C16–C18, C30, C31: frei (Liste 51)
- [x] (O) **P2, Versorgung und alle Pins ohne Namen**: Versorgung gemessen, Rest frei (Liste 51)
- [x] (O) **Größe der Platine**: 280 × 233,35 mm bestätigt, Dicke etwa 1,68 mm (24.12.2026)
- [x] (O) **Abstand P1 zu P2**, jeweils Pin 1: 132,7 mm, mit dem Lineal bestätigt (Fotos vom 24.12.2026)
- [ ] (O) **Lage der Schrauben und Bohrungen**: nur aus dem Scan
- [ ] (O) **Lagenzahl**: an der Kante nicht erkennbar (Foto vom 24.12.2026). Innenlagen mit Signalen sind nachgewiesen
      (`LAYOUT.md`), Zahl und Reihenfolge nicht. Der Entwurf nimmt sechs Lagen an
- [ ] (O) **Nummern C1–C60**: nicht aufgedruckt, im Layout in Leserichtung vergeben

## Spielregeln

- `connections.csv` ist die maßgebliche Quelle. Dort steht nur Gemessenes.
- Ein Pin mit eigener Zeile gilt als vollständig gemessen: Was dort fehlt, ist
  nicht verbunden. Ausnahmen, weil noch nicht (sauber) gemessen: die 28 RAMs
  2114, P1 und die beiden Z80-Taktreiber.
- Signalnamen der Stecker: P2 aus `connections.csv` (von Oliver mit dem Handbuch
  abgeglichen), P1 aus dem Symbol `Connector_P1_ZBI` in `../S8000.kicad_sym`, weil P1
  in `connections.csv` keine Zeilen hat. Beide gehen vor Altplan-Namen.
- Altplan und Bildauswertung liefern nur Hinweise. Bei Widerspruch gilt die Messung.
- Gezielte Nachmessungen kommen als `ja`/`nein` in `netlist/messungen.csv`.
  Auch „nein“ ist wertvoll.
- Maßgeblich ist Olivers Platine (Scans `wdc_front/back.jpg`). Die Fotos
  `Zilog_…JPG` zeigen ein anderes Exemplar mit anderen EPROMs und Drähten.

## Schritt 0: Basis

- [x] (C) Altplan `S8000_WDC_neu` als Hinweisquelle importieren (`netlist/altplan.csv`)
- [x] (C) Pinbelegung aller IC-Typen erfassen (`netlist/pinout.csv`)
- [x] (C) Werkzeug `netlist/netdb.py`: führt Quellen zusammen, prüft auf Widersprüche
- [x] (O) Herkunft der CSV geklärt: alles frisch gemessen, unabhängig vom Altplan
- [x] (O) Fädeldrähte: unverändert vorhanden
- [x] (C) Beschriftungen korrigiert: `BOM.csv` U65 (SN74S138N) und E17,E25;
      `connections.csv` U3-7 (`O7`), U18-6 und U19-6 (`B2`)
- [x] Bisherigen Stand committet (Sicherungspunkt)

## Schritt 1: Netzliste vervollständigen

- [x] (O) Scans der Rückseite: `~/Bilder/Bottom_0001.jpeg`, `Bottom_0002.jpeg` (800 dpi).
      Geprüft: scharf, vollständig, rund 10 cm Überlappung. 0002 um 180° drehen.
      Restverzug bis etwa 0,7 mm, muss beim Zusammensetzen lokal korrigiert werden
- [x] (O) Scans der Vorderseite: `~/Bilder/Top_0001` bis `Top_0006.jpeg` (800 dpi, vier
      Lichtrichtungen), Qualität geprüft: sehr gut
- [x] (C) Rückseite: Scans zusammengesetzt, Pads und Vias zugeordnet, Leiterbahnen
      verfolgt → `netlist/bild.csv`, Verfahren in `netlist/bild/`
- [x] (C) Rückseite: offene Bahnen am Scan geklärt (`netlist/bild/handkorrekturen.json`)
- [ ] (C) Nicht-IC-Pads der Rückseite zuordnen (P1, P2, RN, E, C, TP)
- [x] (C) Vorderseite: auf die Rückseite ausgerichtet, sichtbare Leiterbahnen verfolgt,
      über Vias mit der Rückseite verbunden
- [ ] (C) Vorderseite: Bahnen, die unter ICs verschwinden. Nur vermutet, siehe
      `netlist/bild_unsicher.csv` (16 Paare, alle nachgemessen)
- [x] **Kontrollpunkt bestanden:** Alle 371 prüfbaren Pin-Paare aus `bild.csv` stimmen mit
      den Messungen überein. 214 davon entstehen erst durch die RAM-Regel (siehe
      Erkenntnisse) und prüfen vor allem diese Regel
- [ ] (O) Nachmessen, Ergebnis in `netlist/messungen.csv` oder `connections.csv`:
  - [x] U93-1 ↔ U93-4: verbunden (fehlte bei RN3-3)
  - [x] U43-9 ↔ U53-9: verbunden (fehlte bei U40-5)
  - [x] 16 Paare „unter IC vermutet“: 10 verbunden, 6 getrennt
- [x] (C) Hinweise abgeglichen, Messliste Runde 1 erstellt (Verfahren: `netlist/planung/`)
- [x] (O) Messliste 1 (Versorgung): 72 Pins, davon 34 fest auf GND oder +5 V
- [x] (O) U83-1 bis U83-7 mit U82-1 bis U82-7 verbunden (fehlten in der CSV)
- [ ] (O) Messliste 2 als Sammelmessung (ohne Widerstandsnetze RN, diese separat prüfen).
      Vollständig abgesuchte Netze stehen in `netlist/abgefahren.csv`.
  - [x] Gruppe 1, alle Rückfragen geklärt
  - [x] Gruppe 2, alle Rückfragen geklärt
  - [x] Gruppe 3, alle Rückfragen geklärt
  - [x] Gruppe 4, alle Rückfragen geklärt
  - [x] Gruppe 5, alle Rückfragen geklärt
  - [x] Gruppe 6, alle Rückfragen geklärt
  - [x] Gruppe 7, alle Rückfragen geklärt
  - [x] Gruppe 8, keine Rückfragen nötig
  - [x] Gruppe 9, alle Rückfragen geklärt
  - [x] Gruppe 10, keine Rückfragen nötig
- [x] (C) Zeilen der Widerstandsnetze (RN) gelten nicht mehr als vollständig: Bei RN3-3
      fehlten U93-1 und 16 weitere Pins
      `messliste_2_gruppen.csv` (abzufahrende Pins: `messliste_2_abfahren.csv`).
      `messliste_2_netze.csv` ist die Variante mit einzelnen Startpins
- [x] (O) Lücken in der CSV gegen den Altplan geprüft (Liste 17): U124-9 und U47-9 fehlten
- [x] (C) Runde 1 übernommen, Runde 2 berechnet (in `messliste_2_gruppen.csv` angehängt)
- [ ] (O) Runde 2, Sammelmessung wie Runde 1:
  - [x] Gruppe 22, alle Rückfragen geklärt
  - [x] Gruppe 21, alle Rückfragen geklärt
  - [x] Gruppe 20 und 20b, alle Rückfragen geklärt
  - [x] Gruppe 32, alle Rückfragen geklärt; U104-9 und U115-5 frei (Liste 25, ohne RN gemessen)
  - [x] Gruppe 31, alle Rückfragen geklärt
  - [x] Gruppe 30, keine Rückfragen nötig; U116-3 frei
  - [x] Gruppe 29, alle Rückfragen geklärt (U49-8 und U49-9 einzeln, wegen RN7 an GND)
  - [x] Gruppe 28, alle Rückfragen geklärt
  - [x] Gruppe 27, alle Rückfragen geklärt
  - [x] Gruppe 26, alle Rückfragen geklärt
  - [x] Gruppe 25, alle Rückfragen geklärt
  - [x] Gruppe 24, ohne Rückfragen
  - [x] Gruppe 23 (ersetzen 11–19, neu gebündelt: Klemmen nicht auf Nachbar-ICs)
- [ ] (O) Messlisten abarbeiten:
  - [ ] Logik U41–U138 (ohne RAMs)
  - [x] Liste 33: gezielte Messungen zu den damals offenen Fragen aus der Firmware-Analyse
  - [x] Liste 34: Hinweise aus Altplan und Bild bestätigt
  - [x] Liste 36: P2-A19 (`MASTER_RESET-`) und Taktreiber
  - [x] Liste 37: Takteingang des DMA-Treibers (CLKDRV1-3)
  - [x] Liste 35: offene Eingänge gegen GND und +5 V, nur U125-11, U142-16 und U142-17 an GND
  - [x] Liste 38: Datenweg der Schieberegister (U43, U53, U60–U63)
  - [x] Liste 39: 12 Gatterausgänge mit beschalteten Eingängen gegen die offenen Eingänge
  - [x] Liste 41: Zuordnung der acht Funde aus Liste 39
  - [x] Liste 42: Quellen für U50-1/U51-1 und U60-11/U61-11, Adresstreiber U118
  - [x] Liste 43: die letzten 16 Eingänge gegen die offenen Ausgänge, U141-20 (CTC CLK/TRG3) ist frei.
        Bei 43a meist nur die Pins der genannten ICs abgesucht, die Klemmen gelten nicht als abgefahren
  - [x] Liste 44: Zuordnung der Funde aus 43a
  - [x] Liste 45: U59-9 ist der invertierte Takt von P1-B27 und geht an U59-15, U137-3, U137-11
  - [x] Liste 46: U104-6 speist U104-2
  - [x] Liste 47: Testpunkte TP1–TP4 und LEDs DS1, DS2
  - [x] Liste 48: SRAM-Pins 10, 15, 16, 17 an allen 28 RAMs
  - [x] Liste 49: die 21 offenen Eingänge sind frei; P1-A4/B4, A5/B5, A7/B7 nur durchgereicht;
        P1-A8, C8, C9, C13 frei
  - [x] Liste 50: P2-A16 an U49-9, P2-B17 an U49-8, P2-B13 an U49-13, WAIT- der CPU: U64-8 an U140-24
  - [ ] Z80-Bausteine U139–U142
  - [ ] P1 (ZBI). In den Gruppen 3–10, 20–32 mitgemessen, für die Gruppen 1 und 2 nachholen
  - [x] RAMs U70–U73, U80–U83, U89–U92, U99–U102, U109–U112, U119–U122,
        U129–U132, gesammelt am Ende (Liste 48)
  - [x] Liste 40: E33, E34 und E38 bei gezogenen Brücken; Netz U59-14/U46-9 war nur über
        die Brücke E33–E34 verbunden und ist getrennt. Alle anderen Brücken geprüft
  - [x] RN7-3
  - [x] Testpunkte: TP1 (CPU CLOCK) an U140-6, TP2 (DMA CLOCK) an U139-7,
        TP3 (DRIVE CLOCK) an U48-4, TP4 an GND
  - [x] LEDs Dialco 555-2003 (rot, 5 V, Vorwiderstand eingebaut), Anoden an +5 V.
        DS1 (READ, bei U9): Kathode an E30, U22-13, U78-6. DS2 (bei U25): Kathode an
        E27, U31-13, U57-4, U78-8. Der Name DS2 fehlt auf unserem Board, steht aber auf
        einer anderen Revision (DSCF0467.JPG). Beide sind auf Blatt 10
  - [x] Fädeldrähte bestätigt: U140-23 ↔ U54-9, U54-8 ↔ U44-18, U33-15 ↔ U24-10
- [x] (C) BOM: Taktreiber HPI-1014-782 eintragen
      (RN5 und RN7 erledigt: Dale MSP06C01-560G, RN7 eingebaut 56,6 Ohm gemessen)
- [x] (C) Pinbelegung 75107: Pin 11 = 2B, 12 = 2A korrigiert (Hinweis aus der Symbol-Sitzung, passt zu U49)
- [x] (C) Pinbelegung 9401 am Fairchild-Datenblatt von 1975 geprüft (Symbol-Sitzung), stimmt
- [x] (O) Shunt U2: E18 liegt am Board gegenüber E10, also E18 = Pin 16 … E25 = Pin 9 (korrigiert)
- [ ] **Fertig, wenn** jeder Pin einem Netz zugeordnet oder als frei bestätigt ist
      und `netdb.py` keine Auffälligkeiten meldet

## Schritt 2: Board verstehen → `THEORY_OF_OPERATION.md`

- [x] Gesamtbild und Blockschaltbild
- [x] Blöcke festgelegt: Zuordnung jedes Bauteils in `SCHEMATIC_PLAN.md`, Abschnitt 3. Erste Idee war:
  - ZBI-Interface (P1, U59, U69, U79, U88, U98, U128, U138)
  - Host-Register und Status (U1, U2, U18, U19, U20)
  - Z80-Kern (U140, U27, U28, U141, U142, U44, Wait-Logik)
  - Pufferspeicher (28× 2114, U74, U84, U25, U26, U34, U35)
  - DMA und Busarbitrierung (U139)
  - Disk-Datenpfad (Schieberegister, U52, CRC U56)
  - Disk-Sequencer (PROMs U22/U31, Zähler U14, U23, U32, U39)
  - Laufwerksinterface (P2, U8, U15, U24, U33, U40, U48, U49)
  - Takt, Reset, Versorgung
- [x] Abläufe: Kommandoannahme, Sektor lesen, Sektor schreiben, Host-DMA, Status/Interrupt
      (Timing-Diagramme aus der Simulation der gemessenen Netzliste, `simulation/scenarios.py`)
- [x] Bilder nach SysML-Art (`theory/figures.py`): Platine (1.2) und Lesebefehl (1.4), mit Oliver durchgesehen;
      Sektorformat (6), Serial/parallel converter (6.2), Disk sequencer (6.3, Blockbild und Zustände), Host-Transfer (5), C/S-Register (2.2), Interrupt (2.3), Hauptschleife der Firmware (3.3), mit Oliver durchgesehen
- [x] alle geplanten Bilder fertig, zuletzt die System-Übersicht (1.1)
- [x] zusätzliche Bilder RAM-Karte (3.4) und Weg eines Wortes (4.2), mit Oliver durchgesehen
- [x] Timing-Diagramme auf die schmalere Schrift der neuen Bilder umgestellt
- [ ] (O) `THEORY_OF_OPERATION.md` durchsehen
- [ ] Ganz am Ende, erst nach Freigabe durch Oliver: Erwartungen aus Anhang A gegen
      `SignalCaptures/` prüfen. Bis dahin die Aufzeichnungen nicht lesen
- [x] Inhalt der PROMs U22/U31 auswerten
- [x] Speicher- und I/O-Port-Tabelle, abgeglichen mit der Firmware (`FIRMWARE_MANUAL.md`, 7 und 8)
- [x] Netze sinnvoll benannt

## Schritt 3: Schaltplan in KiCad 10

- [x] (O) FINCH-Sitzung fertig, `S8000.kicad_sym` ist committet (neue WDC-Symbole siehe nächster Punkt)
- [ ] Fehlende Symbole prüfen und committen: gezeichnet sind AM29705, 6306, 9401, MDP1405, Z80 DMA und
      Connector_P2_WDC; Zuordnung aller Bauteile in `BOM.csv`, Spalte 11
- [x] Blattaufteilung festgelegt (`SCHEMATIC_PLAN.md`)
- [x] Blätter 1–13 und Hauptblatt gezeichnet
- [x] ERC ohne Fehler und Warnungen
- [x] Exportierte Netzliste widerspricht `netlist/netze.csv` nicht (`check_schematic.py`: 0 Widersprüche)
- [x] (O) OPEN-Verbindungen klären, siehe „Zu klären“
- [ ] (O) Review der Blätter 8–11, 13, 1 und Hauptblatt
- [ ] Leiterplatte nach den Fotos, siehe Schritt 5

## Schritt 5: Leiterplatte in KiCad 10

Auftrag Oliver, 24.12.2026: Bahnen wie im Original, blaue Drähte durch eigene Bahnen ersetzen, verdeckte Stellen unter
den ICs nach bestem Wissen ergänzen, Größe aus dem Scan (800 dpi).

- [x] (C) Maße und Raster aus dem Scan bestimmen
- [x] (C) Bauteile platzieren
- [x] (C) sichtbare Bahnen übernehmen, verdeckte ergänzen
- [x] (C) DRC, Abgleich mit dem Schaltplan
- [ ] (O) Review, Beschreibung in `LAYOUT.md`
- [x] (C) nach dem Klären der offenen Punkte: OPEN-Pins anschließen, DRC wiederholen

## Schritt 4: Firmware kommentieren

- [x] I/O-Ports benennen (Konstanten statt Zahlen)
- [x] Interruptvektoren und Handler
- [x] RAM-Strukturen (Event- und Laufwerksdatensätze, Puffer)
- [x] Routinen einzeln kommentieren, geratene Labels prüfen
- [x] Rebuild bleibt bitidentisch (`make` in `firmware/WDC/01`)

## Dokumente

Jedes Dokument liegt neben dem, was es beschreibt, und jede Tatsache steht nur an einer Stelle:

| Dokument | Inhalt |
|---|---|
| `CircuitDiagrams/S8000_WDC/THEORY_OF_OPERATION.md` | wie die Platine arbeitet; Anhänge: P2, Sequencer-PROMs, Backplane |
| `CircuitDiagrams/S8000_WDC/LAYOUT.md` | die Leiterplatte: was gesehen und was angenommen ist, Größe, Prüfung |
| `firmware/WDC/FIRMWARE_MANUAL.md` | Register, Befehle, Ports, Diskformat, Firmware-Versionen |
| `CircuitDiagrams/FINCH_Adapter_Board/ADAPTER_BOARD.md` | die Adapterplatine |
| `CircuitDiagrams/FINCH_Harddisk/FINCH_DRIVE.md` | das Laufwerk |
| `firmware/WDC/EMULATOR_NOTES.md` | Ideen zum Nachbau |

- [x] `HARDWARE_NOTES.md` auf diese Dokumente aufgeteilt (23.12.2026)
- [x] Firmware-Versionen: zwei sind bekannt, beide im Git (`firmware/WDC/00` und `01`)

**Nicht geplant** (Entscheidung Oliver, 23.12.2026): Messungen am laufenden System. Im Cage sind die Signale nicht zugänglich,
und es gibt keine funktionierende Festplatte. Was darauf beruht (Taktfrequenz, Phase der Taktreiber, `READY` beim Seek),
bleibt in den Dokumenten als nicht gemessen gekennzeichnet.

## Erkenntnisse

- **DMA adressiert Wörter:** Die 12 bisher bekannten Adresspins des Z80 DMA (U139)
  liegen um eins versetzt am Bus (DMA A0 an Bus A1 usw.). Das passt zum 16 Bit
  breiten Pufferspeicher.
- **Fädeldraht-Umbau:** /BUSACK der CPU (U140-23) geht über den Inverter U54 (9→8)
  an den Freigabeeingang des I/O-Decoders U44 (Pin 18). Deutung: Der Decoder wird
  gesperrt, solange die DMA den Bus hat. Die Originalbahn an U44-18 ist auf der
  Rückseite sichtbar durchtrennt. Sie kam vom Inverter U97 (13→12), dessen Eingang am
  Netz von U116-6 hängt. U97-12 ist seit dem Umbau ohne Verbraucher.
- **RAM-Feld:** In den Spalten 1–3 laufen die Bahnen der Vorderseite von RAM zu RAM
  und springen unter jedem RAM um einen halben Pinabstand. Dadurch sind je Spalte
  alle Signale außer /CS (Pin 8) durchverbunden. Spalte 4 (U73 … U132) ist auf der
  Vorderseite anders verdrahtet.
- **Interrupt-Kette:** U142-22 (PIO IEO) geht an U139-38 (DMA IEI), laut Bild.
- **Pins ohne sichtbare Bahn:** Von 169 gemessenen Eingängen mit Bahn liegt keiner auf
  GND/+5 V, von 163 ohne Bahn sind es 29. Ausgänge ohne Bahn sind zu gut der Hälfte
  unbenutzt (20 von 36), mit Bahn nie (0 von 39).
- **Sync-Byte 19h:** U52 (2521) vergleicht mit fest verdrahtetem 19h: B0, B3, B4 über
  RN3 auf High, die übrigen B-Eingänge auf GND (gemessen). Die Firmware schreibt 19h
  als erstes Byte des Sektorkopfs und prüft es beim Lesen (`firmware.asm`, `ld a,19h`).
- **CRC:** Die Wahleingänge S0–S2 des 9401 (U56) liegen alle auf GND. Das wählt laut
  Fairchild-Datenblatt CRC-16 (X¹⁶+X¹⁵+X²+1).
- **CPU-/BUSREQ:** U140-25 wird von U68-8 (74LS00) getrieben, nicht direkt vom DMA
  (U139-15). Die Anforderung läuft also über Logik (gemessen).
- **I/O- und Speicherdecoder:** /IORQ der CPU (U140-20) gibt den I/O-Decoder U44 (Pin 19)
  frei. Das invertierte Signal (U136-4) sperrt bei I/O-Zugriffen den Decoder U65 (Pin 5).
  Es gibt außerdem die Flipflops U103A und U113A nur während I/O-Zugriffen frei
  (/CLR), vermutlich Wait-Logik (Netze gemessen, Funktion abgeleitet).
- **R1 = 56 Ω (grün, blau, schwarz):** Abschluss von `SYSTEMCLK` (P2-A14, U48-1) nach GND.
  Die Gegenleitung `SYSTEMCLK-` (P2-B15, U48-2) hat ihren Abschluss in RN5-4. (GND und
  P2-A14–U48-1 gemessen, Anschluss von R1 an P2-A14 auf der Rückseite sichtbar.)
- **PIO-Ausgänge zum Laufwerk (gemessen, alle über U59 invertiert):** PA0 → P2-A7 (`CWD0-`,
  Richtung), PA1 → P2-B8 (`CWD1-`, Step), PA2 → P2-A6 (`DIRECTION-`), PA3 → P2-B9 (`ATTN-`).
- **`DIRECTION-` (P2-A6) ist die Richtung des Bus CB0–CB7:** PA2 geht direkt an E32 und
  invertiert (U59-14) an E33 und P2-A6. E34 führt über U46-9 zur Freigabe der eigenen
  Bustreiber U6 und U15. Der Jumper wählt also die Polarität: E33–E34 (BASF) invertiert,
  E32–E34 (IMI) direkt. Mit der Kopfbewegung hat das Signal nichts zu tun (Netze gemessen,
  Bedeutung abgeleitet). Vorsicht: Bei gesteckter Brücke waren die Netze fälschlich eins.
- **PB0 (Fault Reset)** geht an das NOR U96-6, der andere Eingang U96-5 hängt am Reset
  (über U136). Der Ausgang U96-4 geht
  direkt an P2-A19 (`MASTER_RESET-`, gemessen). Reset und PB0 = 1 ziehen die Leitung auf Low.
- **Ports (gemessen):** 10h → CTC, 20h → PIO, 30h → Takt U98-11 (Hostadresse 23–16),
  50h → U135 → Takt U105-3 (DMA-Weg).
- **Zwei Funde aus der Simulation:** Der eine Wartezyklus des Handbuchs ergibt sich nur mit
  invertierenden Taktreibern. Und E35–E37 legen fest, nach wie vielen Wörtern ohne Sync-Byte
  das Lesen trotzdem startet (BASF 8, IMI 16), daher hängt ein unformatierter Sektor nicht.
- **Taktreiber:** CLKDRV1 sitzt neben U141 und treibt den DMA-Takt (U139-7). Sein
  Eingang (Pin 3) kommt vom Flipflop U103-8, dessen D-Eingang U103-12 von U114-11
  (UND aus U103-8 und U93-9, gemessen),
  CLKDRV2 sitzt neben U142 und treibt den Takt von CPU, CTC und PIO; sein Eingang
  (Pin 3) hängt an U59-7 und U137-2 (gemessen). Im Altplan waren die Nummern vertauscht, in
  `netlist/altplan.csv` angepasst.
- **PIO PB7** liest über U97 das Bussignal P1-A12 (`ME-`).
- **Jumper E38–E40 (Schreibdaten zu U49-5/6):** E38 kommt von U47-10 (Q2), E39 vom Eingang
  desselben Flipflops (U47-12, U57-3). BASF (E38–E40) nimmt die Daten einen Takt später als
  IMI (E39–E40) (Netze gemessen, Bedeutung abgeleitet).
- **PIO PA2 ist ein Ausgang:** U142-13 schaltet über U59, E33–E34 und U46 die Bustreiber für
  CB0–CB7 frei (Firmware), er liest also nicht die Laufwerksauswahl.
- **PIO PA5:** U142-9 geht an U78-12 (D des Flipflops) und U85-12 (gemessen).
- **Gemeinsamer Pull-up RN3-3:** Preset- und Clear-Eingänge an U93, U103, U113, U123 und
  U137, dazu /NMI der CPU und IEI des CTC. /NMI ist damit unbenutzt (gemessen).
- **RAM-Größe:** 28× 2114 ergeben 14 KB, 4000h–77FFh. Der Bereich 7800h–7FFFh ist unbestückt.
- **Host-Register:** U18/U19 bilden 16×8 Bit Dual-Port-RAM, die 16 Kommandoregister
  xx00–xx0F (durch Netze belegt).
- **Altplan:** 168 Netze durch Messung bestätigt, 26 widersprechen ihr, 146 neu,
  8 ergänzen gemessene Netze. Im Altplan ist U86 als 74S38 eingetragen, laut BOM
  ist es ein 74S08. Details in `netlist/hinweise.csv`.
