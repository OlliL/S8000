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

### Warum es Signale auf Innenlagen geben muss

Zwischen den linken ICs (U9, U10 … U139) und den ICs rechts daneben (U18, U27, U43 … U140) verläuft von oben nach unten eine
schmale Gasse (Rasterlinie x = 22,9, unten 24,0). Sie ist vorn und hinten einsehbar. Jedes Netz mit Pins auf beiden
Seiten muss sie kreuzen, egal über welche ICs es läuft.

- 133 Signalnetze haben Pins auf beiden Seiten.
- Bei 65 davon ist eine kreuzende Bahn zu sehen, fast alle auf der Rückseite.
- Bei 68 ist keine zu sehen, darunter Z80_D0–D7, IAD0–IAD3, IAD8–IAD15, RD_BIT0–7 und WR_BIT0–15.

Diese Netze können nur innen laufen. Auch in der zweiten RAM-Spalte (U71, U81 … U130) gibt es viele Verbindungen ohne
sichtbaren Weg außen. Wie viele Innenlagen es sind und wo die Bahnen dort liegen, zeigen die Scans nicht. Auch
an der Platinenkante ist kein Kupfer zu erkennen. Der Nachbau hat sechs Lagen.

Bahnlängen im Entwurf: Rückseite 21,4 m gesehen. Vorderseite 9,3 m gesehen und 8,9 m geraten. Innenlagen 32,8 m angenommen.
Weitere 1,6 m sind vorn zu sehen, ließen sich aber keinem Netz zuordnen (`Lose.vorn`). Die Bahnen vorn sind auf das
Pinraster gerückt und weichen dadurch bis etwa 0,2 mm vom Scan ab.

## Prüfung

- Alle Netze des Schaltplans sind verbunden, keine Bahnen kreuzen sich, Abgleich mit dem Schaltplan ohne Unterschied.
- Regeln: Abstand mindestens 0,1 mm. Bei 0,127 mm bleiben 3 Verstöße, bei 0,15 mm 339.
- DRC: keine Fehler. 254 Warnungen: 232 Bahnen und Vias enden im Scan ohne sichtbaren Partner, 12 Bauteile überlappen sich wie
  im Original eng, 10 Beschriftungen sind kleiner als 0,8 mm (Brücken und Taktreiber).
- -5V von P1 (A29, B29, C29) geht innen zu C60. Der Weg ist angenommen.

## Größe

| | Breite | Höhe |
|---|---:|---:|
| Aus dem Scan, bezogen auf das Pinraster 2,54 mm | 280,2 mm | 232,9 mm |
| Im Entwurf | 280,0 mm | 233,35 mm |

- Der Entwurf nimmt das nächste Europakartenmaß (6 HE, 280 mm tief). Von Oliver bestätigt, Dicke etwa 1,68 mm.
- Der Scan hat nicht genau 800 dpi: 798 dpi in Vorschubrichtung, 783 dpi quer dazu, weil die Platine durch die Bauteile
  nicht flach auflag. Deshalb ist das Pinraster der Maßstab und nicht die Bildgröße.
- Abstand P1 zu P2 (jeweils Pin 1): 52,25 × 2,54 mm = 132,7 mm, mit dem Lineal bestätigt. Üblich sind 133,35 mm.
- Bohrungen für Griff und Steckerschrauben sowie die Fasen sind aus dem Scan geschätzt.

## Abweichungen vom Original

- Die blauen Drähte sind eigene Bahnen. Die an U44-18 durchgetrennte Bahn ist als Rest ohne Netz geblieben.
- Pads auf den Innenlagen haben 1,2 statt außen 1,6 mm, damit zwei Bahnen zwischen zwei Pins passen.
- Bahnbreite 0,25 mm (Original etwa 0,3 mm), damit die Abstände für die Fertigung reichen.
- Die Nummern C1–C60 stehen nicht auf dem Original. Sie sind hier in Leserichtung vergeben. C1–C4 sind aufgedruckt,
  C5–C60 stehen nur auf der Lage `F.Fab`.

## Beschriftung

Die Namen von U1–U142 und RN1–RN7 sitzen dort, wo sie im Scan stehen. Abweichungen:

- U31 ist im Scan nicht zu sehen und steht hier rechts neben dem IC.
- E3, E26, E28, E29, E31, E34, E37, E38, E40 und E42 sind im Scan von den Brücken verdeckt. Lage nach Platz gewählt.
- Namen von U-Bausteinen, die im Original auf den Lötaugen lagen, sind um bis zu 0,6 mm nach oben gerückt.
- DS1, DS2, C1–C4, CLKDRV1 und CLKDRV2 stehen nicht auf dem Original. Dort steht an den Taktreibern nur „Z80 CLK DRV“.
