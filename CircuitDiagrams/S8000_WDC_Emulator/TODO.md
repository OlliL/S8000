# S8000 WDC Emulator: Plan und Stand

`[ ]` offen · `[x]` erledigt · **(O)** Oliver · **(C)** Claude

## Zu klären

- [x] (O) **Dual-Port-RAM:** IDT7130SA100P, ein Stück vorhanden
- [x] (O) **Bestand geprüft** (Fotos 24.12.2026): alle ICs außer dem ATmega (nicht auf den Fotos), Fassungen, Stecker und C945 liegen bereit
- [x] (O) **Weitere Teile:** Stecker, Quarz 20 MHz, 3 Widerstandsnetzwerke 4x 4,7 kOhm (5 Pins) und 8 einzelne 4,7 kOhm, 2 Fassungen DIP-24 für das RAM vorhanden
- [x] (O) **Transistor und Abblockkondensatoren:** C945 (18 Stück) und etwa 30x 100 nF, Elkos 100 µF (9x 10 V, 1x 16 V) vorhanden
- [ ] (O) **Noch prüfen:** 2x 22 pF, Netzwerke mit gemeinsamem Pin?
- [ ] (O) **Halt im Cage:** Die Karte reicht nicht bis in die Führungsschienen und hängt nur am Stecker. Wie abstützen?
- [ ] (O) **Unterlagen zur ECC-Speicherkarte?** Offen sind Refresh, `WAIT-` und die längste erlaubte Zeit zwischen `AS-` und `DS-`

## Schritt 0: Einarbeiten

- [x] (C) Dokumente, Firmware, CPU-Bootcode und CPU-Schaltplan durchgesehen
- [x] (C) Verzeichnis und Arbeitsdokumente angelegt
- [ ] (O) Dokumente durchsehen

## Schritt 1: ATmega1284P

- [x] Buslogik entschieden: TTL
- [x] (C) Zeiten mit den vorhandenen Bausteinen überschlagen
- [x] (C) Zeiten mit den Datenblättern geprüft, einzige Schwachstelle: Schreibpuls am RAM
- [x] (C) Schaltplan, Fassung 0.3 mit gezeichneten Leitungen und Bussen
- [x] (C) Stückliste [BOM.md](BOM.md)
- [ ] (O) Schaltplan durchsehen
- [x] (C) Bestückungsplan [ASSEMBLY.pdf](ASSEMBLY.pdf) und Fädelliste [WIRING.md](WIRING.md)
- [ ] Slave-Teil aufbauen, Teststufen 1 bis 3
- [ ] Busmaster, Teststufe 4
- [ ] Image-Skript und Testprogramm, Teststufen 5 und 6
- [ ] Interrupt, Teststufe 7
- [ ] Timing mit dem Testprogramm prüfen (Randfälle, Testmodus mit veränderten Zeiten)
- [ ] **Kontrollpunkt:** alle Tests bestanden, dann erst Schritt 2

## Schritt 2: Board mit SD-Karte

- [ ] Prozessor wählen (vermutlich STM32 mit SDIO)
- [ ] Rest nach Schritt 1 planen

## Entscheidungen

- 24.12.2026: Zwei Schritte, zuerst ATmega1284P, dann SD-Karte (Oliver)
- 24.12.2026: Z8000-Werkzeuge aus `~/git/ZEUS-WEGA/host` (Oliver)
- 24.12.2026: Buslogik aus TTL-Bausteinen (Oliver)
- 24.12.2026: Lochrasterplatine 100 x 160 mm (ganze Europakarte, laut Foto), nur P1, P2 wird nicht benutzt (Oliver)
- 24.12.2026: CPU-Firmware ist 1.2 und bleibt unverändert (Oliver)
- 24.12.2026: Am Bus kann nicht gemessen werden. Das Testprogramm prüft das Timing über Randfälle (Oliver)
- 24.12.2026: `SignalCaptures` sind freigegeben. Benutzt wurden sie hier nur für die Zyklen der CPU. Der Vergleich mit den Diagrammen der
  Theory of Operation kommt am Ende (Oliver)
- 24.12.2026: Alles bedrahtet, von Hand gefädelt, kein SMD (Oliver)
- 24.12.2026: Adressdecoder vollständig, reagiert nur auf die Adresse des Boards (Oliver)
- 24.12.2026: Stiftleiste für Messungen nur vorsehen, erst bei Bedarf bestücken (Oliver)
- In der Maschine stecken: TCC, ECC-Speichercontroller, 1 MB RAM (Oliver)

## Erkenntnisse

- **Statusdecoder des Originals (U79)** wertet auch `S4` aus, das ist übernommen. `ME-` geht dort nur an den Z80-PIO, nicht in den Decoder.
- **IDT7130SA100P:** passt, nur die Länge des Schreibpulses hat keine Reserve (55 ns nötig, 56 bis 64 ns vorhanden). Sockel vorsehen; die
  Version mit 55 ns braucht nur 30 ns und ist pinkompatibel.
- **Schreibzugriffe der CPU** haben ein `DS-` von nur 56 bis 64 ns, die Daten verschwinden 8 ns danach. Daten mit der fallenden Flanke
  übernehmen. Das CPU-Modell der WDC-Simulation (`bench.py`, `host_io`) rechnet mit etwa 360 ns: beim späteren Vergleich beachten.

- **`WAIT-` wirkt bei I/O nicht** (Netzliste der CPU-Karte): Registerzugriffe lassen sich nicht bremsen, der ATmega allein reicht dafür nicht.
- **Pegel:** Die Busseite bleibt in beiden Schritten 5 V. Für den STM32 (3,3 V) kommen Pegelwandler zwischen Buslogik und Prozessor.
  Auch der ATmega ist nicht ganz unkritisch: LS-Ausgänge garantieren 2,7 V, er braucht 3,0 V für High.
- **Monitorbefehl `I`** liest und schreibt Ports. Register und Status lassen sich ohne Boot testen.
- **Der Bootcode liest ein Dateisystem**, nicht Block 0. Das Testprogramm heißt `boot` und liegt als s.out-Datei darin.
