# S8000 WDC: Leiterplatte

Datei: `S8000_WDC.kicad_pcb` (KiCad 10). Nachbau der Platine 10-0211-00 REV A nach den 800-dpi-Scans der Vorder- und
Rückseite. **Entwurf, noch nicht zum Bestellen:** erst die Punkte unter „Zu klären“ in `TODO.md`.

## Was gesehen ist und was angenommen

| Teil | Herkunft |
|---|---|
| Rückseite (`B.Cu`) | alle Bahnen aus dem Scan; unter Klebeband und blauen Drähten gerade verbunden |
| Vorderseite zwischen den ICs (`F.Cu`) | aus dem Scan |
| Vorderseite unter den ICs | geraten: kürzeste passende Verbindung. Gruppe „ergaenzt (im Scan nicht sichtbar)“ |
| `Signal.innen1`, `Signal.innen2` | angenommen. Gruppe „innen (angenommen)“, mit eigenen kleinen Vias (0,6 mm) |
| Innenlagen `GND`, `+5V` | angenommen als volle Flächen; welche oben liegt, ist unbekannt |
| `Lose.vorn`, `Lose.hinten` | im Scan gesehene Stücke ohne Zuordnung zu einem Netz, nur gezeichnet, kein Kupfer |

Die Gruppen lassen sich in KiCad anklicken und damit gemeinsam markieren.

**Das Original hat Signalbahnen auf Innenlagen.** Zwischen U16 und U17 sind beide Seiten frei einsehbar. Dort läuft keine
Bahn für Z80_D0–D7, gemessen ist die Verbindung aber. Beim ganzen Z80-Datenbus und einem Teil des Adressbusses ist es
ebenso. Wie viele Innenlagen es sind und wie die Bahnen dort laufen, zeigen die Scans nicht. Der Nachbau hat sechs Lagen.

Bahnlängen im Entwurf: Rückseite 21,4 m gesehen. Vorderseite 9,3 m gesehen und 8,9 m geraten. Innenlagen 32,6 m angenommen.
Weitere 1,5 m sind vorn zu sehen, ließen sich aber keinem Netz zuordnen (`Lose.vorn`). Die Bahnen vorn sind auf das
Pinraster gerückt und weichen dadurch bis etwa 0,2 mm vom Scan ab.

## Prüfung

- Alle Netze des Schaltplans sind verbunden, keine Bahnen kreuzen sich, Abgleich mit dem Schaltplan ohne Unterschied.
- Regeln: Abstand mindestens 0,1 mm. Bei 0,127 mm bleiben 3 Verstöße, bei 0,15 mm rund 340.
- DRC-Fehler: 6, alle an RN7-4, RN7-5 und RN7-6. Im Scan endet dort eine Bahn, im Schaltplan sind die Pins noch OPEN.
- DRC-Warnungen: 241. 229 sind Bahnen und Vias, die im Scan enden, ohne dass ein Partner zu sehen ist. 12 sind Bauteile,
  die sich wie im Original eng überlappen (RN über IC-Kanten, C1 an TP3, C4 an P2).
- C1–C4 sind nicht angeschlossen, weil ihre Pins im Schaltplan OPEN sind.

## Größe

| | Breite | Höhe |
|---|---:|---:|
| Aus dem Scan, bezogen auf das Pinraster 2,54 mm | 280,2 mm | 232,9 mm |
| Im Entwurf | 280,0 mm | 233,35 mm |

- Der Entwurf nimmt das nächste Europakartenmaß (6 HE, 280 mm tief).
- Der Scan hat nicht genau 800 dpi: 798 dpi in Vorschubrichtung, 783 dpi quer dazu, weil die Platine durch die Bauteile
  nicht flach auflag. Deshalb ist das Pinraster der Maßstab und nicht die Bildgröße.
- Abstand P1 zu P2 (jeweils Pin 1): 52,25 × 2,54 mm = 132,7 mm. Üblich sind 133,35 mm. Bitte nachmessen.
- Bohrungen für Griff und Steckerschrauben sowie die Fasen sind aus dem Scan geschätzt.

## Abweichungen vom Original

- Die blauen Drähte sind eigene Bahnen. Die an U44-18 durchgetrennte Bahn ist als Rest ohne Netz geblieben.
- Pads auf den Innenlagen haben 1,2 statt außen 1,6 mm, damit zwei Bahnen zwischen zwei Pins passen.
- Bahnbreite 0,25 mm (Original etwa 0,3 mm), damit die Abstände für die Fertigung reichen.
- Die Nummern C1–C60 stehen nicht auf dem Original. Sie sind hier in Leserichtung vergeben.

## Hinweise aus dem Scan zu offenen Pins

Nur Beobachtungen am Bild, nicht gemessen und deshalb nicht im Schaltplan:

| Pin | Im Scan |
|---|---|
| RN7-4 | Bahn auf der Rückseite zu U49-12 (`P2_~{WRITE_CLK}`) |
| RN7-5 | Bahn zu U48-11 und U49-9 (`P2_~{BI-DATA}`) |
| RN7-6 | Bahn zu U48-12 und U49-8 (`P2_BI-DATA`) |
| RN7-2, RN7-3 | keine Bahn auf der Rückseite |
| RN1-1, RN1-2, RN3-4, RN3-5, RN4-2 | keine Bahn auf der Rückseite |
| C1–C4 | Pluspol im Scan erkannt und im Layout so gezeichnet |
| P1-A28, B28, C28 | breite Bahn mit drei Vias auf eine Innenlage und zur Plusseite eines Tantals: Versorgung, vermutlich +5V |
