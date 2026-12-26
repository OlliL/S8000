# S8000 WDC: Funktionsbeschreibung

Deutsche Übersetzung von [THEORY_OF_OPERATION.md](THEORY_OF_OPERATION.md). Maßgeblich ist die englische Fassung.

Dieses Dokument erklärt, **wie die Platine arbeitet**: was jede Schaltung tut, warum es sie gibt und wie
die Schaltungen zeitlich zusammenspielen. Es geht
von außen nach innen: zuerst die Host-Seite, dann der Kern mit seinem Puffer, dann die Plattenseite. Jedes
Kapitel nennt die Aufgabe eines Blocks, erklärt die Schaltung und zeigt sie bei der Arbeit.

| Dokument | Welche Frage es beantwortet |
|---|---|
| diese Datei | Wie arbeitet die Hardware, und in welcher Reihenfolge passiert was? |
| [FIRMWARE_MANUAL.md](../../firmware/WDC/FIRMWARE_MANUAL.md) | Was tut die Firmware, und wie spreche ich mit ihr? Register, Kommandos, Ports, Plattenformat |
| [ADAPTER_BOARD.md](../FINCH_Adapter_Board/ADAPTER_BOARD.md) | Was tut die Platine zwischen WDC und Laufwerk? |
| [FINCH_DRIVE.md](../FINCH_Harddisk/FINCH_DRIVE.md) | Was braucht das Laufwerk, und wie verhält es sich? |
| [SCHEMATIC_PLAN.md](SCHEMATIC_PLAN.md) | Auf welchem Blatt des Schaltplans ist Bauteil X? |
| [firmware.asm](../../firmware/WDC/01/firmware.asm) | Was tut das Z80-Programm? |

Jede Tatsache steht nur an einer Stelle. Die Bits der Register und Ports stehen im Firmware-Handbuch („Handbuch 8.6“ meint dessen Abschnitt 8.6),
die Tabellen zur Hardware in den Anhängen dieser Datei. Die verlinkten Dokumente sind auf Englisch.

**Woher die Timing-Diagramme kommen.** Sie sind keine Messungen. Ein kleiner Simulator
([simulation/](simulation)) baut alle TTL-Bausteine, PROMs und RAMs aus der gemessenen Netzliste auf und lässt
die typischen Abläufe darauf laufen. Der Z80, seine DMA, der Host und das Laufwerk sind Modelle nach
Datenblatt. Jeder Ablauf wird auch geprüft: Ein von der simulierten Platine geschriebener Sektor hat die richtige
Marke, die richtigen Daten und CRC-Wörter und lässt sich wieder lesen. Die Grenzen stehen in [Anhang B](#anhang-b-wie-weit-man-der-simulation-trauen-kann).
[Anhang A](#anhang-a-was-wir-in-den-signalaufzeichnungen-erwarten) vergleicht Vorhersagen
aus diesem Dokument mit Signalaufzeichnungen der echten Maschine; danach wurden nur die Zyklen der Host-CPU an die Aufzeichnungen angepasst.

## Inhalt

- [1. Überblick](#1-überblick)
- [2. Host-Schnittstelle](#2-host-schnittstelle)
- [3. Kern des Controllers](#3-kern-des-controllers)
- [4. Spurpuffer und DMA](#4-spurpuffer-und-dma)
- [5. Host-Transfer](#5-host-transfer)
- [6. Plattenübertragung](#6-plattenübertragung)
- [7. Laufwerksschnittstelle](#7-laufwerksschnittstelle)
- [8. Takte, Reset und Stromausfall](#8-takte-reset-und-stromausfall)
- [Anhang A: Was wir in den Signalaufzeichnungen erwarten](#anhang-a-was-wir-in-den-signalaufzeichnungen-erwarten)
- [Anhang B: Wie weit man der Simulation trauen kann](#anhang-b-wie-weit-man-der-simulation-trauen-kann)
- [Anhang C: Stecker P2 und was seine Pins wirklich tun](#anhang-c-stecker-p2-und-was-seine-pins-wirklich-tun)
- [Anhang D: Inhalt der Sequencer-PROMs](#anhang-d-inhalt-der-sequencer-proms)
- [Anhang E: Die Backplane](#anhang-e-die-backplane)

## 1. Überblick

### 1.1 Zweck und Eckdaten

Der WDC verbindet bis zu vier Winchester-Laufwerke mit dem ZBI-Bus der S8000. Er nimmt vollständige Kommandos
entgegen, etwa „lies 5 Sektoren von hier nach dort“, und führt sie allein aus, einschließlich Seeks, Wiederholungen und
Ersatz defekter Sektoren.

![Der WDC im S8000-System](theory/de/system.svg)

1. Die CPU schreibt das Kommando in die Register des WDC: welche Sektoren und welche Stelle im Speicher.
2. Der WDC überträgt die Daten zwischen Platte und Speicher. Die CPU fasst sie nicht an und kann währenddessen andere Programme ausführen. Sie
   muss dem WDC nur für kurze Momente den Bus überlassen (Kapitel 5).
3. Ein Interrupt sagt der CPU, dass das Kommando beendet ist.

Zwischen dem WDC und dem Laufwerk sitzt eine Adapterplatine von Zilog. Sie passt die Finch an das Kabel des WDC an und erzeugt die
Sektorimpulse, die das Laufwerk nicht liefert. Bis zu vier Laufwerke teilen sich das Kabel, jedes mit eigener Adapterplatine. Die
Stromversorgung ist nicht dargestellt.

| Stecker | Auf | Führt zu |
|---|---|---|
| P1 | WDC | ZBI-Bus, Slot 3 der Backplane (J13) |
| P2 | WDC | Laufwerkskabel; es wird an der Backplane gesteckt (J23) |
| J1 | Adapterplatine | anderes Ende des Laufwerkskabels |
| J2 | Adapterplatine | Kommandokabel des Laufwerks, 50 Pins |
| J3 | Adapterplatine | Datenkabel des Laufwerks, 20 Pins |

| Punkt | Wert |
|---|---|
| Host-Seite | ZBI-Bus, 16 Bit; 16 Kommandoregister und ein Statusregister ab `8000h`; vektorisierter Interrupt |
| Host-Transfer | die Platine ist Busmaster, 24-Bit-Adressen, 1,44 µs pro Wort (1,39 MB/s) innerhalb eines Bursts von 64 Wörtern |
| Prozessor | Z80 mit 5,56 MHz, Z80 DMA, CTC und PIO, 8 KB EPROM |
| Puffer | 14 KB statisches RAM, fasst eine vollständige Spur |
| Laufwerke | CDC Finch 9410-24 mit Zilog-Adapterplatine, 24 MB, 3600 U/min; auch für das 32-MB-Modell vorbereitet; Jumper für einen zweiten Typ (IMI) |
| Plattendaten | 6,45 Mbit/s seriell mit Takt, ein 16-Bit-Wort alle 2,48 µs |
| Sektor | 24 pro Spur, 512 Datenbytes, getrennte CRC-16 für Header und Daten |

Drehzahl und Datenrate des Laufwerks stammen aus den CDC-Dokumenten ([FINCH_DRIVE.md](../FINCH_Harddisk/FINCH_DRIVE.md)) und sind nicht gemessen.

### 1.2 Blockdiagramm und Datenfluss

![Blockdiagramm](theory/de/board.svg)

Das Diagramm folgt dem internen Blockdiagramm von SysML, mit breiten Pfeilen für Daten und Adressen. Damit es
lesbar bleibt, fehlen einige Wege:

- Der Z80 adressiert auch selbst den Spurpuffer, und er stellt über Port `50h` die Busmaster-Logik ein.
- Der Sektorimpuls geht auch an den CTC, der die Sektoren zählt.
- Die Transceiver treiben auch dann zum Bus hin, wenn der Host ein Register liest oder einen Interrupt bestätigt.

Der Controller ist ein vollständiger kleiner Rechner. Ein Z80 mit 8 KB EPROM nimmt Kommandos an, positioniert
die Köpfe und behandelt Fehler. Er ist viel zu langsam, um die Daten selbst anzufassen: Die Platte liefert alle 2,48 µs
ein 16-Bit-Wort, das sind etwa 14 Z80-Takte. Daten überträgt deshalb eine **Z80 DMA**, und zwar immer
in zwei getrennten Schritten mit dem **Spurpuffer** dazwischen:

    Platte  <-- Schritt 1: Plattenübertragung -->  Spurpuffer  <-- Schritt 2: Host-Transfer -->  Host-Speicher

Die Platte kann nicht warten, der Host-Bus schon. Der Puffer trennt die beiden, sodass durch einen belegten ZBI-Bus nie
Daten verloren gehen.

Drei Ideen erklären den größten Teil der Logik:

- **Eine 8-Bit-DMA überträgt 16-Bit-Wörter.** Von der DMA werden nur die Adressen und Strobes benutzt. Die
  Daten laufen an ihr vorbei, durch ein 16-Bit-Latch (Kapitel 4).
- **Ein DMA-Kanal, zwei Welten.** Port `50h` entscheidet, ob die DMA für die Platte arbeitet oder als
  Master des ZBI-Busses. Davon hängt ab, wer ihr den Bus zuteilt und wohin ihre Zyklen gehen (Abschnitt 4.3).
- **Ein PROM-Sequencer kennt das Sektorformat.** Der Z80 startet ihn nur. Vom Sektorimpuls bis zum
  letzten CRC-Bit arbeitet die Hardware allein (Kapitel 6).

### 1.3 Die Takte in Kürze

| Takt | Frequenz | Von | Benutzt von |
|---|---|---|---|
| `MCLK` | 22,22 MHz | Bus | nur U137: feine Schritte innerhalb einer Bustransaktion |
| `BCLK` | 5,56 MHz | Bus | Busmaster-Logik, Z80, CTC, PIO (TP1) |
| DMA-Takt | 2,78 MHz, anhaltbar | `BCLK`, von U103B halbiert | Z80 DMA (TP2) |
| `DRIVE CLOCK` | 6,45 MHz | Servotakt des Laufwerks | alles auf den Blättern 10 und 11 (TP3) |

`BCLK` und `DRIVE CLOCK` sind voneinander unabhängig. Einzelheiten stehen in Kapitel 8.

### 1.4 Ein Lesekommando von Anfang bis Ende

Der Host liest einen Sektor und möchte am Ende einen Interrupt. „Unit“ ist Zilogs Wort für die Laufwerksnummer, 0 bis 3.

![Sequenzdiagramm eines Lesekommandos](theory/de/read_command.svg)

Das Diagramm folgt den Regeln von SysML und UML: Die Zeit läuft von oben nach unten, aber nicht maßstäblich. Ein Rahmen `loop` wird
wiederholt, ein Rahmen `opt` nur ausgeführt, wenn seine Bedingung erfüllt ist. Ein Balken auf einer Linie zeigt,
wann dieser Teil arbeitet; wo der Balken des Z80 eine Lücke hat, hat die DMA seinen Bus. Die Linie „Laufwerk“ schließt die Adapterplatine
ein. Das Diagramm zeigt den Fall ohne Fehler.

**Kommando** (Abschnitte 2.1, 2.2). Der Host füllt die Register und schreibt den Kommandocode `21h` zuletzt. Dieser Schreibzugriff
setzt Bit 7 des Status auf 0. Der Z80 wird nicht unterbrochen: Er fragt PB4 in seiner Hauptschleife ab, liest dann die
Register und antwortet mit `91h`.

**Sektor suchen** (Abschnitte 6.5, 7.1). Der Z80 wählt die Unit aus. Er merkt sich den Zylinder jedes Laufwerks und
sendet nur dann Step-Impulse, wenn sich die Köpfe bewegen müssen. Dann wählt er den Kopf aus und wartet auf „bereit“.

Das Laufwerk kennt keine Sektoren. Es liefert die Bits der Spur, einen Takt und einen Indeximpuls pro
Umdrehung, woraus die Adapterplatine 24 gleiche Abschnitte macht. Welcher Sektor gerade unter dem Kopf vorbeiläuft, lässt sich nur
aus seinem Header lesen. Der Z80 liest deshalb nach jedem Sektorimpuls 4 Wörter und vergleicht sie.

Er sucht den **vorhergehenden** Sektor, nicht den gewünschten. Wenn der Header des gewünschten Sektors gelesen ist, laufen seine
Daten bereits vorbei, und es ist zu spät, die DMA dafür einzurichten. Nach dem Header des
vorhergehenden Sektors bleiben 0,66 ms, und der nächste Sektorimpuls gehört zum gewünschten Sektor.

**Platte zum Puffer** (Kapitel 6). Der Z80 richtet die DMA ein, das heißt, er nennt ihr die Adresse und die Anzahl der
Wörter. Dann startet er den Sequencer und verliert seinen Bus, bis der Sektor vollständig ist. Der Sektor wird so gelesen, wie er
auf der Platte steht: 4 Wörter Header, 256 Wörter Daten und 1 Wort CRC, zusammen 261 Wörter. Die Platte kann nicht warten, also ist das
eine einzige Übertragung ohne Pause.

**Puffer zum Host** (Kapitel 5). Der Host bekommt nur die 256 Datenwörter. Header und CRC werden zum Prüfen gebraucht
und bleiben im Puffer. Der Host-Bus kann warten, und andere Karten brauchen ihn auch. Die Daten werden deshalb in 4 Bursts zu 64
Wörtern gesendet, und dazwischen ist der Bus frei.

**Melden** (Abschnitt 2.3). Der Z80 schreibt Unit und Endstatus in die Interrupt-Logik, die den
Interrupt anfordert, und danach `99h` ins Statusregister. Der Host bestätigt und liest die Kennung. Deren untere
Hälfte ist die Kartennummer, die der Host selbst vorher mit Kommando `0Ch` gesetzt hat. Am Ende schreibt die Interrupt-Routine
0 an `8010h`.

Die Drehung der Platte bestimmt die Dauer: 16,7 ms pro Umdrehung gegenüber 0,67 ms für den Sektor und etwa
0,4 ms für den Weg zum Host.

## 2. Host-Schnittstelle

Blätter 6, 8 und 9. **Aufgabe:** Kommandos vom Host annehmen, den Status anzeigen und das Ende melden. In diesem Kapitel
antwortet die Platine nur; als Busmaster tritt sie in Kapitel 5 auf.

### 2.1 Adressierung

Der ZBI überträgt Adressen und Daten im Multiplex. Die steigende Flanke von `AS-` speichert die Adresse in
U9 und U10. U1 vergleicht das obere Byte mit dem Schalter U2 (`80h`). U3 braucht diese Übereinstimmung und
den Busstatus „I/O“ von U79; dann wählt er entweder die 16 Kommandoregister (`8000h`-`800Fh`) oder
das C/S-Register (`8010h`) aus.

**Kommandoregister.** U18 und U19 sind Dual-Port-Registerbänke. Der Host schreibt und liest über
den einen Port, der Z80 liest über den anderen, eine Arbitrierung ist also nicht nötig. Nur das untere Byte des
Datenbusses ist angeschlossen.

![Zugriff auf ein Host-Register](theory/de/host_register.svg)

### 2.2 Status und Kommando-Handshake

Das C/S-Register besteht aus einzelnen Flipflops mit verschiedenen Besitzern, und genau dadurch funktioniert der
Handshake:

| Bits | Bauteil | Gesetzt von | Gelöscht von |
|---|---|---|---|
| 0-3 | U20 | Z80, Port `70h` | Z80 |
| 7 | U12B | Z80, Port `70h` | Z80 **oder ein Schreibzugriff des Hosts auf das Kommandoregister** |
| „kein Kommando“ (PB4) | U12A | Z80, Port `70h` | ebenso |

![Kommando-Handshake](theory/de/command.svg)

1. Der Host füllt die Register 1 bis 12 in beliebiger Reihenfolge. Nichts passiert.
2. Der Host schreibt Register 0. Mit demselben Schreibimpuls löscht U30D beide Hälften von U12. Der Host liest
   jetzt Bit 7 = 0, und der Z80 sieht PB4 = 0.
3. Der Z80 fragt PB4 in seiner Hauptschleife ab, liest die Register 0 bis 14 und schreibt `91h` an Port `70h`. Bit 7
   geht wieder auf 1.
4. Am Ende schreibt er `99h`, `9Dh` oder `9Ah`.

![Zustände des C/S-Registers](theory/de/cs_register.svg)

- **Bit 7 beantwortet „hat der Z80 mein Kommando übernommen?“, Bit 3 beantwortet „ist es fertig?“.** Der Host muss sie in dieser Reihenfolge ansehen.
  Solange Bit 7 = 0 ist, gehören die übrigen Bits noch zum vorigen Kommando.
- `F1h` allein sagt nicht, dass die Platine an etwas arbeitet: Nach dem Start liest man denselben Wert. Während der ersten 32 s, in denen
  die Laufwerke hochlaufen, bleibt ein Kommando einfach im Zustand „Kommando wartet“.
- **Immer nur ein Kommando, für alle vier Laufwerke zusammen.** Ein Kommando, das der Host im Zustand „In Arbeit“ schreibt, kann verloren gehen: Der
  Wert, den der Z80 am Ende des ersten Kommandos schreibt, setzt auch Bit 7 und „kein Kommando“ wieder. Der Host liest dann „gut“, aber das
  zweite Kommando wurde nie gelesen (simuliert). ZEUS hält alle Anforderungen in einer Warteschlange und sendet die nächste erst nach dem
  Interrupt der letzten.
- Das Kommando Self Test führt wie ein Reset zurück in den Zustand „Selbsttest“.

Weil die *Hardware* Bit 7 löscht, kann der Host nach dem Schreiben eines Kommandos nie einen alten „fertig“-Status
lesen. Eine Sperre gibt es nicht: Ein Host, der die Register beschreibt, während Bit 7 = 0 ist, verändert ein
Kommando, das der Z80 vielleicht gerade liest.

**Warum der Host `FDh` liest, wenn der Z80 `9Dh` geschrieben hat.** Beim Lesen des Status treibt U20 die Bits 0 bis 3 des internen Busses,
und U12B treibt Bit 7 über den Tristate-Treiber U6. Die Bits 4 bis 6 treibt kein Baustein. Bits 5 und 6 werden im Register gar nicht
gespeichert, und Bit 4 setzt nur U12A („kein Kommando“), dessen Ausgang nicht zum Host zurückführt. Diese drei Leitungen sind also offen, einen
Pull-up haben sie nicht, und ein offener TTL-Eingang liest sich als 1 (aus den Netzen gefolgert; die Mitschnitte bestätigen das Ergebnis,
Anhang A). Der Host sieht immer den geschriebenen Wert mit gesetzten Bits 4 bis 6:

| Z80 schreibt | Host liest | Bedeutung |
|---|---|---|
| `91h` | `F1h` | bereit, oder Kommando übernommen und in Arbeit |
| `99h` | `F9h` | beendet, kein Fehler |
| `9Dh` | `FDh` | beendet mit Fehler oder nach einer Wiederholung |
| `9Ah` | `FAh` | abgelehnt |

Ein Schreibzugriff des Hosts auf `8010h` ändert diese Bits nicht. Er taktet Bit 6 in U21B und ist die
Interrupt-Quittung (nächster Abschnitt).

### 2.3 Interrupt

Die Logik folgt dem üblichen Zilog-Schema. Die drei Zustände zeigen die Idee:

![Zustände der Interrupt-Logik](theory/de/interrupt_states.svg)

Es kann nichts verloren gehen, weil der Z80 den nächsten Interrupt nur im Zustand „Frei“ sendet. Im Zustand „Angefordert“ geht `INT2-` nur dann auf Low,
wenn `IEI2` High ist, also wenn bei keiner Karte vor dem WDC ein Interrupt offen ist.

Die Zustände bestehen aus zwei Flipflops, beide in U125:

| Flipflop | Bedeutung | Gesetzt | Gelöscht |
|---|---|---|---|
| U125B | Anforderung | Z80 schreibt Port `41h` | wenn „in Bearbeitung“ gesetzt wird, oder durch Reset |
| U125A | in Bearbeitung | Ende der Bestätigungstransaktion | Host schreibt `8010h` mit Bit 5 = 0, oder Reset |

Der zeitliche Ablauf eines Interrupts:

![Interrupt](theory/de/interrupt.svg)

1. Das untere Byte der Kennung steht schon in U16: Der Host hat es einmal mit dem Kommando Set Interrupt
   Address (`0Ch`) gesetzt, und der Z80 hat es an Port `40h` kopiert. Für jeden Interrupt schreibt der Z80 nur noch das
   obere Byte, Unit und Endstatus, an `41h` (U17). Dieser Schreibzugriff setzt auch die Anforderung. U127C zieht `INT2-`, die Leitung des vektorisierten Interrupts.
2. Die CPU antwortet mit Status 7. U79 decodiert ihn. Wenn `IEI2` High ist und die Anforderung gesetzt ist, legen U16 und
   U17 die 16-Bit-Kennung auf den Bus.
3. Das Ende von `DS-` setzt „in Bearbeitung“, und das nimmt die Anforderung weg. `INT2-` geht auf High.
4. Die Interrupt-Routine schreibt 0 an `8010h`. Das löscht „in Bearbeitung“. Lesen und Schreiben an dieser Adresse haben nichts
   miteinander zu tun: Lesen liefert den Status (2.2), Schreiben geht an die Interrupt-Logik. Das Gatter U85B sieht nur
   den Schreibimpuls und Bit 5; mit Bit 5 = 0 löscht es U125A sofort, ohne den Z80.

`IEO2` bleibt von Schritt 1 bis Schritt 4 auf Low, Karten weiter hinten in der Kette müssen also warten. Der Z80 sieht
denselben Zeitraum als PB5 und sendet keine neue Anforderung, bevor er vorbei ist. **Eine Interrupt-Routine, die Schritt
4 vergisst, blockiert den Controller und jede Karte dahinter:** Bei ihrem nächsten Interrupt wartet die Firmware ohne Zeitlimit auf PB5, und
in dieser Zeit nimmt sie auch keine Kommandos an. U126D ignoriert
eine neue Anforderung, solange eine Bestätigung läuft, die Kennung kann sich der CPU also nicht unter den Händen ändern.

## 3. Kern des Controllers

Blätter 2 und 3, Wait-States auf Blatt 5. **Aufgabe:** die Firmware ausführen und ihr Zugriff auf alle Teile der Platine geben.

### 3.1 Adressdecodierung

U65 teilt den Speicherraum in Blöcke zu 8 KB: EPROM bei `0000h`, RAM bei `4000h` und
`6000h` und das *Plattenfenster* von `C000h` bis `FFFFh`. U44 decodiert die obere Hälfte der Portadresse. Solange der
Z80 seinen Bus abgegeben hat, ist U44 gesperrt (Fädeldraht von `BUSACK-` über U54D): Die I/O-Zyklen der
DMA gehen zum Host und dürfen keinen Port der Platine treffen. Adresspläne: Handbuch 7 und 8.

### 3.2 Wait-States

U55 ist eine Schiebekette, die mit einem Speicherzugriff oder mit einem Zugriff auf die
DMA (Port `00h`) startet.

![Wait-States des Z80](theory/de/z80_wait.svg)

- Speicher: U45B hält `WAIT-` auf Low, bis U55 Q1 gesetzt ist: **ein Wait-State** für jeden Opcode-Fetch, jedes Lesen
  und Schreiben. Die Jumper E2-E3 und E42-E43 schalten das ein.
- DMA-Port: U45A wartet auf Q3: **drei Wait-States**, weil die DMA mit halbem Takt läuft und
  längere Strobes braucht.
- Alle anderen Ports: nur der automatische Wait-State des Z80.

### 3.3 Was die Firmware tut

![Hauptschleife der Firmware](theory/de/main_loop.svg)

Nach einem Reset richtet die Firmware die PIO ein, testet das RAM, wartet etwa 32 s auf das Hochlaufen der Laufwerke, fährt die
Köpfe jedes Laufwerks auf Zylinder 0 und lädt dessen Defekttabelle. Dann bleibt sie in einer einzigen Hauptschleife:

1. Zeigt PB4 ein neues Kommando, kopiert sie die Register in den RAM-Bereich des Laufwerks. Das RAM enthält für jedes der vier Laufwerke
   einen solchen Bereich von 42 Bytes (im Quelltext „drive record“, `75C4h` bis `766Bh`): das Kommando, wie weit es ist, die Anzahl der
   übrigen Versuche, die Position der Köpfe, den letzten Fehler und die Größe des Laufwerks.
2. Sie geht zum nächsten Laufwerk. Enthält dessen Bereich Arbeit, führt sie das Kommando aus: ein Versuch von Anfang bis Ende.
3. Nach einem Fehler, bei dem sich ein weiterer Versuch lohnt, lässt sie das Kommando im Bereich stehen. Die Schleife kommt in einer späteren Runde darauf zurück.
4. Andernfalls schließt sie es ab: Fehler speichern, dem Host einen Interrupt schicken, falls gewünscht, und das C/S-Register aktualisieren.

**Wie oft versucht sie es?** Nach einem CRC-Fehler liest sie bis zu 6-mal mit jeder der 3 Strobe/Offset-Einstellungen, insgesamt
18-mal. Nach den meisten anderen Fehlern fährt sie die Köpfe auf Zylinder 0 und versucht es noch einmal. Der Host kann beides mit einem Bit im Kommando verbieten.

**Der Z80 tut immer nur eine Sache.** Während eines Versuchs wartet er auch darauf, dass das Laufwerk seine Köpfe bewegt; zwei Laufwerke arbeiten also nie
gleichzeitig. Die Hauptschleife könnte abwechselnd an mehreren Laufwerken arbeiten, aber nur zwischen zwei Versuchen, und der
Host kann diese Momente nicht erkennen (2.2).

Interrupts des Z80 haben nur kleine Aufgaben: Sektor- und Indeximpulse zählen, der Timeout und das Vermerken eines CRC-Fehlers.
Die Firmware kennt Sektoren und Wiederholungen. Einzelne Wörter oder Bits sieht sie nie, um die geht es in den Kapiteln 4 bis 6.
Aufbau und Zustände: Handbuch 5.

### 3.4 Was im RAM steht

![Was im RAM steht](theory/de/ram_map.svg)

Das Bild geht von links nach rechts immer näher heran: der Speicher des Z80, das RAM darin und drei Teile des RAM. Fast das ganze RAM
ist der **Spurpuffer**. Er enthält eine vollständige Spur, einschließlich der Header und CRC-Wörter. Weitere
1,4 KB benutzt die Firmware für sich selbst, und 0,4 KB bleiben frei:

- **Laufwerksbereiche:** 42 Bytes für jedes Laufwerk, siehe 3.3. Die ersten 16 Bytes sind der Zustand und eine Kopie der Kommandoregister. Die
  Firmware verändert die Kopie während der Arbeit: Nach jedem Teil steht darin, was noch zu tun ist. „Wörter übrig“ ist die
  Anzahl der Wörter, die bis zum Ende des Kommandos noch zu übertragen sind, „Wörter jetzt“ die Anzahl im aktuellen Teil (höchstens der
  Rest einer Spur). Nach jedem Teil zieht die Firmware „Wörter jetzt“ von „Wörter übrig“ ab; bei 0 ist das Kommando fertig. Ein Kommando, das nach
  einem Fehler wiederholt wird, macht deshalb dort weiter, wo es aufgehört hat, und beginnt nicht wieder von vorn.
- **Defektlisten:** Die Firmware liest sie nach dem Start von Zylinder 0 jedes Laufwerks. Mit ihnen findet sie heraus, wo ein Sektor wirklich liegt,
  denn defekte Sektoren sind ersetzt (Handbuch 6).
- **DMA-Programme:** die Kommandobytes für die DMA. Die Firmware trägt Adresse und Länge ein und schickt sie vor jeder Übertragung an die DMA.
- **Letzter Header:** der zuletzt gelesene Header, benutzt, während die Firmware einen Sektor auf der Spur sucht (6.5).

## 4. Spurpuffer und DMA

Blätter 3, 4 und 5. **Aufgabe:** eine Spur speichern und 16-Bit-Wörter mit einer 8-Bit-DMA übertragen.

### 4.1 Puffer

28 RAMs 2114 bilden 7 Bänke zu 1 K x 16 Bit. Gerade Adressen sind das obere Byte, ungerade das
untere, wie beim Z8000.

| Wer | Breite | Wie |
|---|---|---|
| Z80 | 8 Bit | A0 wählt eine Hälfte: U84 und Transceiver U26 für gerade, U74 und U25 für ungerade Adressen |
| DMA | 16 Bit | beide Hälften zugleich; U116B schaltet die Auswahl durch A0 ab. Die Transceiver U25, U26 bleiben aus |

Die Adressausgänge der DMA sind um eine Stelle nach oben versetzt verdrahtet (ihr A0 an Leitung A1). Sie zählt Wörter
und sieht nie Bytes. Einen eigenen
Adresszähler für den Puffer gibt es nicht: Diese Aufgabe übernimmt die DMA.

### 4.2 Das Wort-Latch

U41 und U42 sind der Grund, warum das funktioniert. Eine DMA-Übertragung ist ein Lesezyklus, gefolgt von
einem Schreibzyklus. Die DMA speichert intern 8 Bits, aber die benutzt hier niemand:

1. Im Lesezyklus legt die Quelle 16 Bits auf den Speicherbus. Das Ende des Lese-Strobes
   taktet sie in U41 und U42 (U30A).
2. Im Schreibzyklus treibt das Latch den Speicherbus (U46A), und das Ziel übernimmt sie.

![Eine DMA-Übertragung](theory/de/word_latch.svg)

Das Bild folgt einem Wort auf seinem Weg von der Platte in den Puffer. Der Wandler schreibt es nicht selbst irgendwohin: Er sammelt nur
die Bits und hält das fertige Wort bereit. Die DMA holt es in der ersten Hälfte und speichert es in der zweiten. Zwischen
den beiden Hälften braucht das Wort einen Aufenthaltsort, denn Wandler und RAM teilen sich denselben Speicherbus, und nur einer kann ihn
gerade benutzen. Dieser Ort ist das Wort-Latch.

**Das Plattenfenster.** Der Wandler hat nur ein Wort anzubieten, eine einzige Adresse würde also genügen. Aber die DMA zählt beide Adressen hoch, nach
jeder Übertragung um ein Wort. Deshalb antwortet der Wandler im ganzen Bereich von `C000h` bis `FFFFh`, und es ist immer dasselbe Latch, das
antwortet. Eine vollständige Spur braucht 12.528 Bytes und reicht bis `F0EFh`. Darum verknüpft das Gatter U64B zwei Ausgänge
des Decoders U65, den für `C000h` und den für `E000h`.

**Schreiben auf die Platte** ist dasselbe Bild von rechts nach links gelesen: Im Lesezyklus gibt der Spurpuffer das Wort an das Latch, im
Schreibzyklus holt der Wandler es dort ab (in U60 und U61) und sendet es dann Bit für Bit an die Platte. Die Adressen bleiben
gleich, nur ihre Rollen tauschen: Jetzt wird `4240h` zuerst benutzt und `C000h` danach.

Alle vier Wege funktionieren so, nur Quelle und Ziel wechseln:

| Übertragung | Quelle, Lesezyklus | Ziel, Schreibzyklus |
|---|---|---|
| Lesen, Schritt 1 | Wandler | Spurpuffer |
| Lesen, Schritt 2 | Spurpuffer | Host-Speicher |
| Schreiben, Schritt 1 | Host-Speicher | Spurpuffer |
| Schreiben, Schritt 2 | Spurpuffer | Wandler |

**Woher kommen die Adressen?** Der DMA-Baustein hat zwei unabhängige Adresszähler, einen für jede Seite der Übertragung. Die
Firmware lädt vor jeder Übertragung die Startwerte und die Anzahl der Wörter. Danach benutzt die DMA die beiden abwechselnd, einen im Lesezyklus
und einen im Schreibzyklus, und zählt beide hoch:

| Seite | Startwert von der Firmware | Art des Zyklus |
|---|---|---|
| Wandler | immer `C000h` | Speicher (`MREQ-`) |
| Spurpuffer, Plattenübertragung | `4240h`, der Anfang des Puffers | Speicher (`MREQ-`) |
| Spurpuffer, Host-Transfer | `4248h`, hinter dem ersten Header; für jeden weiteren Sektor 522 Bytes mehr | Speicher (`MREQ-`) |
| Host-Speicher | die Adresse, die der Host in die Kommandoregister geschrieben hat | I/O (`IORQ-`) |

Die Art des Zyklus und die Adresse entscheiden, wer antwortet. In einem Speicherzyklus sieht sich U65 die oberen Adressbits an: `4000h` bis `7FFFh` ist das RAM,
ab `C000h` der Wandler. Ein I/O-Zyklus der DMA geht an den ZBI, egal wie seine Adresse lautet. Der Host darf also jede
Adresse benutzen, ohne dass es einen Konflikt mit dem RAM des WDC gibt.

### 4.3 Zwei Arten der Übertragung

Die DMA braucht je nach Port `50h` eine oder zwei Erlaubnisse:

| Port `50h` | Übertragung | Erlaubnis |
|---|---|---|
| `00h` | Platte und Puffer | der Z80 gibt seinen eigenen Bus frei |
| `88h` | Host-Speicher und Puffer | der Z80 gibt seinen eigenen Bus frei **und** die CPU teilt den ZBI zu |

Die erste Erlaubnis ist immer gleich: Die DMA zieht ihr `BUSREQ-`, U68C gibt es an den Z80 weiter, und der Z80 hält
nach dem laufenden Maschinenzyklus an und antwortet mit `BUSACK-`. Kapitel 5 erklärt den Host-Transfer, Kapitel 6 die
Plattenübertragung.

**Alles geht durch den Spurpuffer.** Einen direkten Weg zwischen Platte und Host gibt es nicht. Ein Lese- oder Schreibkommando besteht aus
zwei Schritten, die sich nie überlappen, weil es nur eine DMA gibt:

| Kommando | Erster Schritt | Zweiter Schritt |
|---|---|---|
| Lesen | Platte zum Puffer, ohne den ZBI | Puffer zum Host, mit dem ZBI |
| Schreiben | Host zum Puffer, mit dem ZBI | Puffer zur Platte, ohne den ZBI |

Ein Durchgang umfasst höchstens den Rest einer Spur; bei längeren Kommandos wiederholt die Firmware beide Schritte.

Der Grund für den Puffer: Die Platte kann nicht warten, sie bringt oder nimmt alle 2,48 µs ein Wort. Der ZBI ist nicht immer frei, und
wie lange die Platine auf ihn wartet, hängt von der CPU und den anderen Karten ab. Der Puffer trennt die beiden. Außerdem kann die S8000
ihren Bus während des Seeks und der Plattenübertragung, also während des größten Teils eines Kommandos, uneingeschränkt benutzen.

Das betrifft die Platine als Bus-*Master*. Als *Slave* ist sie immer erreichbar, selbst wenn der Z80 stillsteht: Der Host
liest den Status und greift auf die Kommandoregister über deren eigenen Port zu (Kapitel 2). Ein neues Kommando darf er allerdings
erst schreiben, wenn das letzte beendet ist.

## 5. Host-Transfer

Blätter 5 bis 7. **Aufgabe:** Master des ZBI-Busses werden und DMA-Zyklen in Bustransaktionen umsetzen.

![Host-Transfer](theory/de/host_transfer.svg)

Das Bild zeigt ein Lesekommando: Die Daten gehen vom Spurpuffer in den Speicher der S8000. Drei Dinge sind wichtig:

- **Die DMA braucht zwei Busse**, den des Z80 und den ZBI. Sie fragt nur den Z80. Die Busmaster-Logik sieht diese Anforderung,
  fordert parallel den ZBI an und gibt der DMA erst dann das „Los“, wenn beide zugeteilt sind.
- **Die Host-Adresse hat zwei Quellen.** Die DMA hat 16 Adressleitungen. Sie liefert die Wortadresse A1-A15 und zählt sie
  selbst hoch. A16-A23 kommen von Port `30h` und bleiben während einer Übertragung gleich: Sie wählen den 64-KB-Block. Wenn die Daten
  das Ende eines Blocks überschreiten, teilt die Firmware die Übertragung auf und erhöht Port `30h`.
- **Der ZBI gehört allen.** Deshalb ist die Übertragung in Bursts zu 64 Wörtern zerlegt. Nach jedem Burst ist der Bus
  frei, und die CPU oder eine andere Karte kann ihn benutzen, bevor der WDC wieder anfragt. Bei einer Plattenübertragung ist das nicht nötig,
  weil sie nur den Bus des Z80 benutzt.

Bei einem Schreibkommando nimmt das Wort den umgekehrten Weg: Die Hälfte am ZBI kommt zuerst, und das Wort geht vom Latch in
den Spurpuffer. Die Abschnitte 5.1 und 5.2 zeigen die Einzelheiten.

### 5.1 Den ZBI-Bus bekommen

![Busanforderung](theory/de/bus_request.svg)

1. Die freigegebene DMA fordert den Bus des Z80 an (Abschnitt 4.3).
2. Parallel fordert U96A den ZBI an. U105B darf nur gesetzt werden, solange `BAI-` und `BUSREQ-` beide
   High sind, also wenn keine andere Karte den Bus benutzt oder haben will. Dann zieht U127A `BUSREQ-`.
3. Die CPU teilt den Bus mit `BAI-` zu. Weil U105B gesetzt ist, hält die Platine `BAO-` auf High; die Karten
   dahinter sehen nichts.
4. U107B fasst beide Erlaubnisse zum `BAI-` der DMA zusammen. U135B, „Platine ist Busmaster“, schaltet
   die Bustreiber U69, U88 und U98 ein.
5. Nach dem letzten Wort wird alles zurückgenommen. `BAO-` geht jetzt kurz auf Low, weil `BAI-`
   noch Low ist. U127D hält `BUSREQ-` auf Low, bis dieser Impuls weitergewandert ist.

**Wozu U127D?** Es wiederholt ein aktives `BUSREQ-`, solange `BAO-` noch High ist. So verschwindet `BUSREQ-` erst,
wenn die Zuteilung durch die ganze Kette gelaufen ist, und jede Karte sieht das Ende der
Busbenutzung, bevor irgendjemand wieder anfragen kann. Das macht die Verteilung fair.

### 5.2 Wörter übertragen

Die Firmware programmiert die DMA auf Zyklen von zwei Takten, „Speicher“ für den Puffer und „I/O“
für den Host. `IORQ-` ist damit das Zeichen für „diese Hälfte geht an den ZBI“, und die Logik von Blatt 7
übersetzt es in eine Bustransaktion.

![Host-DMA, Schreiben](theory/de/host_dma_write.svg)

Vier DMA-Takte pro Wort = 1,44 µs, etwa 1,39 MB/s:

1. **Lesen aus dem Puffer** (2 Takte). Das Wort geht in das Latch U41, U42.
2. **Adressphase.** `IORQ-` startet eine Kette von Flipflops: U113A mit `BCLK`, U137 mit `MCLK`, dann
   U103A und U113B. Sie öffnen U108 und U118, die die Adresse auf `AD0-AD15` legen, und bilden den `AS-`-Impuls
   von 114 ns. U98 liefert `AD16-AD23`, U88 den Status.
3. **Datenphase.** U103A beendet die Adressphase und öffnet U34 und U35 für die Daten. U123 erzeugt `DS-`.
4. `R/W-` ist der Schreib-Strobe der DMA (U94A). Es wird zwischen den Flanken von `AS-` gültig.

In der anderen Richtung kommt die Host-Hälfte zuerst:

![Host-DMA, Lesen mit WAIT-](theory/de/host_dma_read.svg)

**Langsamer Speicher.** U93B tastet `WAIT-` mit `BCLK` ab, solange `DS-` aktiv ist. Ein Low-Pegel hält den DMA-Takt
an (U114D, U103B) und hält `DS-` (U94C). Jedes Warten fügt einen Bustakt von 180 ns hinzu. In der Simulation
muss `WAIT-` etwa 0,3 µs, nachdem `AS-` auf High gegangen ist, Low sein, um gesehen zu werden. Ist der Speicher vorher
bereit, läuft die Übertragung mit voller Geschwindigkeit.

**Es gibt kein „bereit“.** Der Speicher meldet sich nur, wenn er mehr Zeit braucht. Sagt er nichts, nimmt die Platine an, dass das Wort
übernommen wurde. Eine Adresse ohne Speicher dahinter fällt nicht auf.

**Was, wenn die DMA hängt?** Die DMA zählt ihre 64 Wörter, ohne jemanden zu fragen. Hängen kann sie also nur, wenn ihr Takt stehen bleibt:
weil eine defekte Karte `WAIT-` auf Low hält oder wegen eines Defekts auf dem WDC. Dann behält die Platine beide Busse. Der Z80 steht
still, und die Host-CPU kann den ZBI nicht benutzen. Der WDC hat für diesen Fall keinen Watchdog, nur ein Reset gibt den ZBI frei (simuliert mit dauerhaftem
`WAIT-`). Ein Laufwerk, das mitten in einer Plattenübertragung aufhört, ist weniger schlimm: Der WDC antwortet nicht mehr, aber
der ZBI bleibt für die anderen frei.

**Adressbit 0.** Die DMA zählt Wörter, und in dieser Betriebsart treibt niemand die Leitung A0. Der Pegel von `AD0`
in der Adressphase ist deshalb undefiniert (die Diagramme zeigen `FA01` für die Wortadresse `FA00`). Das schadet nicht,
weil `B/W-` „Wort“ sagt.

**Bursts.** Die DMA überträgt 64 Wörter pro Buszuteilung, dann ist der Bus frei, bis der Z80 sie
mit drei Ausgabebefehlen wieder gestartet hat. Ein Sektor braucht vier Bursts zu je 92 µs.

## 6. Plattenübertragung

Blätter 10 und 11. **Aufgabe:** den Sektor finden, zwischen 16-Bit-Wörtern und seriellen Bits wandeln und sie mit einer
CRC schützen. Das alles muss mit der Platte Schritt halten.

**Was auf der Platte steht.** Die Spur hat 24 gleiche Abschnitte, und jeder enthält einen Sektor:

![Spur- und Sektorformat](theory/de/sector.svg)

Header und Daten haben je eine eigene CRC. Das Laufwerk braucht 88 Takte mit Nullen, um seine Leseschaltung zu synchronisieren; 98 vergehen
vor dem Header, und die Marke `19h` zeigt, wo das erste Wort beginnt. Der unbeschriebene Rest ist eine Reserve, damit
ein etwas zu spät geschriebener Sektor nicht in den nächsten hineinläuft.

### 6.1 Start: die DMA vor dem Sequencer

![Start einer Plattenübertragung](theory/de/disk_start.svg)

Hier sieht die Reihenfolge in der Firmware seltsam aus: Sie gibt zuerst die DMA frei und setzt erst danach das Startbit des
Sequencers. Wie kann sie den zweiten Befehl überhaupt noch ausführen? Die Antwort ist U58:

- Ohne Startbit (PA4, PA5) und ohne Host-Transfer hält U76C den Zähler U58 gelöscht, und U68C
  sperrt die Anforderung der DMA.
- Das Startbit gibt U58 frei. Er zählt fünf Takte; erst dann sieht der Z80 die Busanforderung. Der
  Ausgabebefehl ist abgeschlossen, und der Z80 hält während des nächsten Befehls an.
- Während der ersten drei Takte hält U68D `RDY` aktiv. Die DMA braucht ein aktives `RDY`, um
  den Bus überhaupt anzufordern.

Von jetzt an **steht der Z80 still, bis das letzte Wort übertragen ist**, und das Startbit bleibt
gesetzt. Der Befehl, der es löscht, ist der erste nach der Übertragung. Deshalb hat die Firmware
keine Schleife, die auf das Ende einer Übertragung wartet. Es bedeutet auch, dass kein Timeout laufen kann: Wenn das Laufwerk
seinen Takt oder die Sektorimpulse nicht mehr sendet, hilft nur ein Reset.

### 6.2 Seriell/Parallel-Wandler

![Seriell/Parallel-Wandler](theory/de/converter.svg)

Der Wandler hat einen Schreibweg, einen Leseweg und einen CRC-Teil, der beiden dient. Breite Pfeile sind
16-Bit-Wörter, dünne blaue Pfeile einzelne Bits, eines pro `DRIVE CLOCK`. Der Disk-Sequencer sagt jedem
Block, wann er arbeiten soll; damit das Bild einfach bleibt, ist nur sein Eingang „Marke erkannt“ gezeichnet.

- **Lesen:** U43 und U53 sind ein 16-Bit-Fenster über dem Bitstrom. Wenn ein Wort vollständig ist, speichern es U50 und
  U51, und die DMA hat eine volle Wortzeit, um es aus dem Plattenfenster zu holen (ab `C000h`, 4.2).
- **Rechtzeitig?** Die Schieberegister halten nie an, aber die Latches ändern sich nur einmal pro Wort, alle 16 Takte = 2,48 µs.
  Die DMA braucht 1,44 µs, um ein Wort in den Spurpuffer zu übertragen. Sie beginnt auch ohne Verzögerung, weil sie den Bus schon
  hat, bevor der Sektor beginnt (6.1), und nur noch auf die Wortanforderung wartet (6.3).
- **Marke:** Das Laufwerk sendet einen Bitstrom ohne Wortgrenzen. U52 vergleicht bei jedem Takt die letzten 8 Bits mit
  `19h`. Vor der Marke kommen nur Nullen, der erste Treffer ist also der richtige. Der Disk-Sequencer
  stellt dann seine Zähler auf den Anfang eines Wortes und weiß von da an, wann ein Wort vollständig ist.
- **Schreiben:** Die DMA legt ein Wort in U60 und U61 ab. An der nächsten Wortgrenze übernehmen es U62 und U63
  und schieben es hinaus, Bit 7 des geraden Bytes zuerst.
- **CRC:** U56 berechnet die CRC-16 über die vorbeilaufenden Bits. Beim Schreiben macht `CWE` = Low daraus ein Schieberegister,
  das statt der Daten das Prüfwort sendet. Beim Lesen läuft auch das Prüfwort selbst
  durch den Generator. Das Ergebnis muss dann null sein. Nach jedem korrekten Prüfwort ist das Register wieder null
  und damit ohne zusätzliches Rücksetzen bereit für das nächste Feld.
- **Welche Bits sieht U56?** U94D lässt die gelesenen Daten durch, U86D die geschriebenen, und U57D fasst beide zusammen. U67A setzt das Prüfwort an
  die Stelle der geschriebenen Daten.
- **Jumper E38-E40** verzögert die Schreibdaten gegenüber dem Schreibtakt um einen Takt (Flipflop in U47); E39-E40 umgeht das.

### 6.3 Disk-Sequencer

![Disk-Sequencer](theory/de/sequencer.svg)

Der Sequencer überträgt keine Daten, er gibt nur Anweisungen. Die Idee: **die Wörter des Sektors zählen und in einer
Tabelle nachschlagen, was in jedem davon zu tun ist.** Die Tabellen sind die beiden PROMs, eines zum Lesen und eines zum Schreiben. Der Wandler
(6.2) führt die Anweisungen aus, und die DMA bringt oder holt die Wörter.

U39 zählt die 16 Bits eines Wortes, U32, U23 und U14 zählen die Wörter des Sektors. Die Wortnummer ist die
Adresse der PROMs: U22 beim Lesen, U31 beim Schreiben. Jedes Ausgangsbit beantwortet eine Frage
für das aktuelle Wort (Inhalt: Anhang D). Derselbe Ausgang hat in den beiden PROMs verschiedene Bedeutungen; im Bild
stehen die Ausgänge an den Pfeilen.

| | U31, Schreiben | U22, Lesen |
|---|---|---|
| O0 | das nächste Wort bei der DMA anfordern? | noch im Sektor? |
| O1 | Daten schieben oder Nullen senden? | das CRC-Ergebnis ansehen? |
| O2 | die CRC senden? | sind alle Wörter weitergegeben? Dann keine Anforderungen mehr |
| O3 | weiterschreiben? | unbenutzt |

**Der Start.** PA4 oder PA5 *bereitet* eine Übertragung nur vor. Die vordere Flanke des nächsten Sektor- oder Indeximpulses
kopiert das Bit in U78 (über U7C und U68A, das auch `PWRBAD-` bekommt, siehe 8.3). In diesem Moment gehen `READ_ENABLE` oder `WRITE_ENABLE` und die LED
an. Solange keines der beiden Flipflops gesetzt ist, hält U76B alle Zähler auf null.

**Die Zustände.** Zusammen durchlaufen die Start-Flipflops, die Markensuche und der Wortzähler für jeden Sektor diese Folge:

![Zustände des Disk-Sequencers](theory/de/sequencer_states.svg)

Jeder der 24 Sektoren beginnt mit einem Impuls: Sektor 0 mit dem Indeximpuls des Laufwerks, die Sektoren 1 bis 23 mit den Sektorimpulsen,
die die Adapterplatine erzeugt. Für den Sequencer sind beide gleich, U7C fasst sie zusammen. Nur die Firmware braucht den Unterschied: Der
Indeximpuls sagt ihr, wo die Zählung der Sektoren beginnt.

Ein Zustandsregister gibt es auf der Platine nicht. Der Zustand ist einfach die Wortnummer, und die PROMs geben jedem Zahlenbereich seine
Bedeutung. Die Suche ist die Ausnahme: Sie steckt in U77A. Nach jedem Sektor wartet der Sequencer wieder. Ist das
Startbit noch gesetzt, startet der nächste Impuls den nächsten Sektor; der Sequencer muss also nie wissen, wie viele Sektoren
angefordert wurden. Vier Einzelheiten:

- Das Lesen kann vorzeitig enden, weil der Z80 das Startbit nach dem Header löschen darf (6.5). Der Schreibablauf läuft immer
  bis zum Ende des Sektors. Nicht einmal ein Reset hält ihn an; dann sperrt die Adapterplatine `WRITE_ENABLE` (8.3).
- Nach dem Einschalten haben die Start-Flipflops zufällige Zustände, der Sequencer kann also mitten im Bild beginnen. Er läuft
  bis zum Ende des Sektors und wartet dann. Warum dabei nichts geschrieben wird: siehe 8.3.
- Die CRC-Prüfung kommt ein Wort nach dem CRC-Wort: Header-CRC in Wort 3, Prüfung am Anfang von Wort 4; Daten-CRC in Wort 260,
  Prüfung am Anfang von Wort 261. Der Grund ist, dass der Generator die Bits später bekommt als das Latch: Er nimmt sie vom
  Ende des Schieberegisters. Während die DMA das CRC-Wort holt, laufen dessen Bits noch durch den Generator. Wort 261
  selbst enthält nichts, nur Nullen von der Platte.
- Wurde keine Marke gefunden, beginnen die Wörter bei Nummer 8 und nicht bei 0, die Zahlen im Bild passen in diesem Fall also nicht.

**„Übertragen?“** heißt: Soll die DMA jetzt ein Wort zwischen Wandler und Spurpuffer übertragen? Die Antwort ist ja für
Header, Daten und beide CRC-Wörter und nein für die Nullen drumherum. Der Puffer bekommt so den vollständigen Sektor;
an den Host sendet die Firmware später nur die Daten.

**Warum das nicht dasselbe Signal ist wie „Ende des Sektors“.** Die DMA muss pro Sektor genau 261 Anforderungen bekommen, aber der
Sequencer muss länger laufen:

| | angeforderte Wörter | Ende des Sektors | dazwischen |
|---|---|---|---|
| Lesen (Wort 0 = Header) | das letzte am Anfang von Wort 260 | Wort 262 | die Prüfung der Daten-CRC |
| Schreiben (Wort 0 = Sektorimpuls) | in den Wörtern 5 bis 265 | Wort 268 | das letzte Wort und die CRC gehen hinaus, dann ein Wort Nullen |

Eine Anforderung zu viel würde schaden, wenn mehrere Sektoren übertragen werden: Die DMA nähme das falsche Wort, und alle folgenden
Sektoren wären im Puffer verschoben.

**Die Wortanforderung** ist ein kurzer Handshake zwischen den Taktwelten. Sie braucht zwei Dinge: den Zeitpunkt („Wort vollständig“
von den Zählern) und die Erlaubnis („übertragen?“ aus der Tabelle). Dann merkt sich U87 „Wort gebraucht“. U77B gibt das im Schritt des DMA-Takts an `RDY` weiter, und U68B löscht
U87 wieder. `RDY` ist deshalb pro Wort für genau einen DMA-Takt aktiv. Die DMA antwortet mit einer
Übertragung, die 1,44 µs der verfügbaren 2,48 µs dauert.

### 6.4 Einen Sektor schreiben

![Platte schreiben, Anfang](theory/de/disk_write_start.svg)

| Wörter nach dem Impuls | Auf der Platte |
|---|---|
| 0-5 | Nullen. Das erste Bit der Marke verlässt die Platine 98 Takte nach dem Impuls: 6 Wörter und zwei Takte Verzögerung im Ausgabeweg |
| 6-8 | Header: Marke `19h`, Sektor und Kopf, Zylinder, Defektkennung |
| 9 | Header-CRC, ersetzt Wort 4 des Puffers |
| 10-265 | 256 Datenwörter |
| 266 | Daten-CRC, ersetzt das letzte Wort des Puffers |
| 267 | Nullen |
| 268 | `WRITE_ENABLE` aus, 664,8 µs nach dem Impuls |

O0 kommt ein Wort vor den Daten, weil das Wort erst vom RAM zum Latch wandern muss.
Die Wörter, die durch die CRC ersetzt werden, werden trotzdem aus dem Puffer geholt. Deshalb hat ein Sektor
im Puffer 261 Wörter, und die Firmware lässt zwei davon leer.

![Platte schreiben, Ende](theory/de/disk_write_end.svg)

O3 löscht das Schreib-Flipflop. Damit wird auch das PROM abgeschaltet, das Signal ist im Diagramm deshalb nur eine
Nadel. Bei einer längeren Übertragung ist PA5 noch gesetzt: Der nächste Sektorimpuls, 694,6 µs nach dem
ersten, startet den Ablauf erneut. Der Rest der Spur zwischen den Sektoren wird nicht beschrieben.

### 6.5 Einen Sektor lesen

![Platte lesen, Anfang](theory/de/disk_read_start.svg)

1. Der Sektorimpuls schaltet `READ_ENABLE` ein. Die Zähler laufen, aber U22 ist noch nicht „im Sektor“:
   U77A sagt *Suche läuft*. Während der Suche ist `CWE` Low, damit kein Rauschen in die CRC gelangt.
2. U52 findet `19h` in U53. U77A kippt, U47 erzeugt einen Löschimpuls für die Zähler, und das erste
   Wort geht ins Latch. Ab hier ist Wort 0 der Header.
3. Alle 16 Bits geht ein Wort in den Puffer.
4. In Wort 4 und Wort 261 taktet der PROM-Ausgang O1 die Nullprüfung des CRC-Generators in U66B. Ein Fehler setzt den PIO-Eingang
   PA7 und unterbricht später den Z80. Das Flipflop hält die Daten nicht zurück: Der Sektor steht ohnehin im
   Puffer, und die Firmware entscheidet, was zu tun ist.

![Platte lesen, Ende](theory/de/disk_read_end.svg)

5. Nach dem letzten Wort gibt die DMA den Bus zurück. Der Z80 löscht PA4, und das beendet `READ_ENABLE`
   und löscht auch U66B. Die PIO hat den Interrupt bis dahin gespeichert.

Eine falsche Header-CRC hinterlässt einen falschen Wert im Generator. Dann schlägt auch die Daten-CRC fehl, selbst wenn die
Daten in Ordnung sind.

**Wenn es keine Marke gibt** (Sektor unformatiert oder beschädigt). Der Z80 steht während der Übertragung still und kann keinen
Timeout laufen lassen. Würde der Sequencer ewig warten, bekäme die DMA nie ihre Wörter, der Z80 nie den Bus zurück, und der
Controller hinge bis zu einem Reset. Deshalb hat der Sequencer seinen eigenen Timeout:

1. Der Wortzähler läuft auch während der Suche. Erreicht er 8 (19,8 µs nach dem Impuls; die Marke kommt normalerweise
   nach etwa 15 µs), startet U66A die Wortübertragung ohne Marke.
2. Die DMA bekommt ihre Wörter, obwohl deren Inhalt falsch ist, und der Z80 läuft wieder.
3. Die Firmware prüft den Header. Nach einem CRC-Fehler versucht sie es mit dem nächsten Sektor, höchstens 96 Header = 4 Umdrehungen. Ist die
   CRC gut, aber Kopfnummer oder Zylinder falsch, beendet sie die Suche sofort.

Das Prinzip: lieber falsche Daten als keine, denn falsche Daten kann die Firmware erkennen. Jumper E36-E37 (BASF)
wählt 8 Wörter, E35-E37 (IMI) 16 Wörter.

**Nur Header lesen.** Um einen Sektor zu finden, fordert die Firmware 4 Wörter an. Die DMA ist nach dem
Header fertig, und das Löschen von PA4 stoppt die Plattenseite mitten im Sektor. Bis zum nächsten
Sektorimpuls sind es noch 0,66 ms: genug Zeit, um den Header zu vergleichen und neu zu starten.

## 7. Laufwerksschnittstelle

Blatt 12. **Aufgabe:** das Laufwerk steuern und die seriellen Daten hin- und hertransportieren. Pins: Anhang C. Ports: Handbuch 8.

### 7.1 Steuerung und Status

| Richtung | Signale | Weg |
|---|---|---|
| zum Laufwerk | Unit, Kopf, Strobe | Latch U15 (Port `90h`); U59 und U46C geben seine Ausgänge frei |
| zum Laufwerk | Step, Richtung, Restore | PIO-Port A und die Treiber U59 |
| zum Laufwerk | Reset | PIO PB0 oder der Reset der Platine, U96B |
| vom Laufwerk | Ready, Fault, Typ | U33 (Port `80h`) |
| vom Laufwerk | Index- und Sektorimpulse | CTC, und über U7C der Sequencer |

In diesen Wegen steckt keine Logik. Der Z80 erzeugt die Step-Impulse per Programm, und der CTC zählt die
Sektorimpulse, sodass die Firmware weiß, welcher Sektor als Nächstes kommt.

### 7.2 Daten und Takt

Diese Signale sind zu schnell für einfache Leitungen. Sie laufen als differenzielle Paare, mit Stromtreibern 75110, Empfängern
75107 und Abschlusswiderständen von 56 Ohm:

- `SYSTEMCLK` vom Laufwerk ist der Servotakt. U48 empfängt ihn als `DRIVE CLOCK`.
- `WRITE-CLK` ist derselbe Takt, von U49 zusammen mit den Schreibdaten zurückgesendet. Das Laufwerk bekommt Daten und Takt
  so mit derselben Verzögerung.
- `BI-DATA` ist **ein Paar für beide Richtungen**. U49 treibt es nur, solange das Schreib-Flipflop gesetzt ist; sonst sind seine
  Ausgänge abgeschaltet, und U48 hört zu.
- `READ_ENABLE` und `WRITE_ENABLE` kommen von den beiden Flipflops U78 über U40. Dieselben Flipflops schalten die LEDs: DS1 leuchtet beim
  Lesen, DS2 beim Schreiben.

### 7.3 Warum es keinen Datenseparator gibt

Viele Controller dieser Zeit haben eine PLL, die Takt und Daten trennt, einen MFM-Encoder und eine
Schreib-Vorkompensation. Hier fehlen diese Schaltungen, und das ist richtig so: Die Schnittstelle der Finch überträgt einfache
Bits (NRZ) mit eigenem Takt. MFM gibt es nur im Laufwerk. Das Einzige, was der Controller von dieser analogen Welt
sieht, sind die Strobe-Leitungen CB5 und CB6: Bei einer Wiederholung verschieben sie den Abtastzeitpunkt des Laufwerks ein wenig
nach vorn oder hinten.

Der Controller erkennt Fehler nur, er kann sie nicht korrigieren: eine CRC, kein ECC. Seine Mittel dagegen sind Wiederholungen und, für schlechte
Stellen auf der Platte, die Defekttabelle.

## 8. Takte, Reset und Stromausfall

Blätter 1, 2, 7 und 12. Die Tabelle der Takte steht in Abschnitt 1.3.

### 8.1 Takte

![Takte](theory/de/clocks.svg)

- `BCLK` wird von U59 invertiert und geht an den Taktreiber des Z80. Die Simulation braucht einen
  **invertierenden** Taktreiber, damit sich der eine Wait-State ergibt, den das Handbuch beschreibt; mit einem
  nicht invertierenden Treiber wären es zwei. Der originale Zilog-Schaltplan der CPU-Karte bestätigt das: Dieselben Treiber (U79, U80,
  „Z80A DRVR“) sind dort mit invertierendem Eingang gezeichnet. Der Z80-Takt ist also, abgesehen von der Verzögerung, in Phase mit `BCLK`.
- **Der DMA-Takt ist ein Werkzeug, nicht nur ein Takt.** U103B kippt nur, solange U93B „weiter“ sagt. Wenn eine
  langsame Speicherkarte `WAIT-` zieht, bleibt der Takt der DMA einfach stehen, und die DMA merkt nichts
  davon (Abschnitt 5.2).
- Die beiden Welten treffen sich an einer Stelle: bei der Wortanforderung an die DMA (U87, U77B). Alle anderen Übergänge sind
  langsame Startsignale.

### 8.2 Reset

`RESET-` vom Bus löscht die Schiebekette U106. Der Reset der Platine endet vier Takte, nachdem
`RESET-` verschwunden ist (U116D). Er setzt den Z80, den CTC, die C/S-Bits 7 und 4 und die Interrupt-Flipflops
zurück. Als `MASTER_RESET-` erreicht er auch das Laufwerk (U96B). Die PIO hat keinen Reset-Pin; wie in
Z80-Systemen üblich, wird sie durch `M1-` allein zurückgesetzt, das U134A während des Resets auf Low zieht.

### 8.3 Was verhindert ungewolltes Schreiben?

Nach dem Einschalten haben die Flipflops der Platine zufällige Zustände, und die Pins der PIO sind Eingänge, bis die Firmware
sie eingerichtet hat. Ein offener TTL-Eingang wird als 1 gelesen, beide Startbits sehen also aktiv aus. Das Schreib-Flipflop U78B hat keine
Verbindung zum Reset. Trotzdem wird nichts geschrieben, denn der Schutz steckt in der Leitung `MASTER_RESET-`:

1. Während des Resets der Platine hält U96B `MASTER_RESET-` auf Low. Auf der Adapterplatine sperrt das `WRITE_ENABLE`.
2. Nach dem Reset hält der offene Pin PB0 die Leitung auf Low, bis die Firmware die PIO eingerichtet hat. Sie richtet Port A zuerst ein, daher
   sind die Startbits 0, bevor Port B die Leitung freigibt.
3. Der Adapter wartet dann, bis er in einer Umdrehung 23 Sektorimpulse gezählt hat, bevor er `WRITE_ENABLE`
   durchlässt ([ADAPTER_BOARD.md](../FINCH_Adapter_Board/ADAPTER_BOARD.md)). Ein zufällig gesetztes Schreib-Flipflop ist bis dahin längst von seinem Sequencer gelöscht worden.

Dasselbe gilt für einen Reset während des Schreibens: `MASTER_RESET-` geht innerhalb von 1 µs auf Low, und der Adapter schließt das
Gatter. Der gerade geschriebene Sektor ist verloren. Der Schutz braucht also die Adapterplatine; der WDC allein hält
`WRITE_ENABLE` bis zum Ende des Sektors aktiv.

**Stromausfall.** Das Netzteil kündigt ihn mit `PWRBAD-` an. U68A verknüpft diese Leitung mit dem Sektorimpuls:

- Ein Sektor, der gerade geschrieben wird, wird fertig geschrieben.
- Kein späterer Sektorimpuls kommt durch, also beginnt kein weiterer Sektor.
- Die fallende Flanke selbst wirkt wie ein letzter Sektorimpuls. Ist eine Übertragung vorbereitet und wartet noch auf ihren Impuls,
  startet sie sofort, an der falschen Stelle. Das sieht nach einer ungewollten Nebenwirkung aus; das Zeitfenster ist kürzer als ein
  Sektor (0,7 ms).

Der Z80 kann `PWRBAD-` nicht sehen. Wartet die DMA auf den nächsten Sektor, steht die Platine bis zum Reset still.

## Anhang A: Was wir in den Signalaufzeichnungen erwarten

Vorhersagen aus Netzliste, Firmware und Simulation. Sie sind aufgeschrieben, **bevor** die Aufzeichnungen
ausgewertet werden. Zwei Ergebnisse der Aufzeichnungen waren schon bekannt und sind mit `bekannt` markiert.

| # | Erwartung | Grundlage |
|---|---|---|
| 1 | nach dem Schreiben von `A5h` an `8001h` liefert das Lesen `A5h` auf `AD0-AD7`; `AD8-AD15` tragen keine brauchbaren Daten | Netze, Simulation |
| 2 | der Ruhestatus ist `F1h` (`bekannt`), die Bits 4 bis 6 werden immer als 1 gelesen | Netze |
| 3 | das erste Lesen des Status nach einem Schreibzugriff auf `8000h` zeigt Bit 7 = 0 bei unveränderten übrigen Bits, z. B. `71h`, `79h` oder `7Dh`, außer der Z80 hat schon geantwortet | Netze, Simulation |
| 4 | der Status geht dann auf `F1h` und am Ende auf `F9h` oder `FDh` (`FDh` `bekannt`), nie direkt von `7xh` auf `F9h` | Firmware |
| 5 | der Controller als Busmaster: `S0-S3` = 8, `S4` = 0, `B/W-` = 0; `N/S-` High | Netze |
| 6 | die Wörter eines Bursts folgen einander alle 1,44 µs, oder ein Vielfaches von 0,18 µs später, wenn der Speicher `WAIT-` benutzt | Simulation |
| 7 | `AS-` etwa 114 ns, `DS-` etwa 212 ns ohne `WAIT-` | Simulation |
| 8 | `R/W-` geht erst auf Low, nachdem `AS-` auf Low gegangen ist | Simulation |
| 9 | `AD0` hat in der Adressphase des Controllers keine Bedeutung | Netze |
| 10 | ein Sektor: 4 Buszuteilungen zu 64 Wörtern, mit Pausen von etwa 12-15 µs (aus den Befehlszeiten geschätzt) | Firmware |
| 11 | Read Detailed Status (`03h`): eine Zuteilung mit 3 Wörtern | Firmware |
| 12 | Read Extended ID (`16h`) beim Booten: eine Zuteilung mit 12 Wörtern ab `00FEB4h` | Firmware |
| 13 | ein einzelnes Wort wird zweimal an dieselbe Adresse geschrieben, zuerst mit einem falschen Wert | Firmware |
| 14 | `BAO-` High während der Zuteilung, dann an ihrem Ende ein kurzer Low-Impuls; `BUSREQ-` geht erst auf High, nachdem `BAO-` auf Low gegangen ist | Netze, Simulation |
| 15 | der Controller beginnt eine Anforderung nur, solange `BAI-` und `BUSREQ-` High sind. Er wiederholt auch Anforderungen anderer Karten auf `BUSREQ-` (U127D), ein Low-Pegel allein zeigt also nicht, wer anfragt | Netze, Simulation |
| 16 | `INT2-` Low bis zum Ende der Bestätigungstransaktion (Status 7), Kennung auf allen 16 Leitungen, `IEO2` Low bis zum Schreibzugriff auf `8010h` | Netze, Simulation |
| 17 | die Interrupt-Anforderung kommt, bevor der Status auf „fertig“ wechselt | Firmware |

Trifft eine Vorhersage nicht zu, sind die Verdächtigen in dieser Reihenfolge: die Modelle von Z80 und DMA, die Taktphase,
ein Messfehler in der Netzliste, ein Fehler in diesem Text.

### Ergebnis des Vergleichs

Durchgeführt im Dezember 2026; die Vorhersagen oben wurden nicht verändert. Die Aufzeichnungen stammen vom Januar 2016 aus dem
Einschalttest der CPU (Firmware 1.2): drei Teile zu etwa 37 ms, Auflösung 8 ns, mit `S0-S4`, `AD0-AD15`, `R/W-`, `B/W-`, `AS-`,
`DS-`, `BAI-`, `IEI2`, `ME-` und `BUSREQ-`. Die Zeit zwischen den Teilen ist unbekannt.

| # | Ergebnis |
|---|---|
| 1 | **bestätigt**: gelesen wird `FFA5h`, das obere Byte bleibt High |
| 2 | **bestätigt**: `F1h`; die Bits 4 bis 6 sind bei allen 17 Statuszugriffen 1 |
| 3 | **bestätigt**: aus `F1h` wird nach Kommando `04h` `71h`, aus `FDh` nach Kommando `03h` `7Dh`, beides 10 µs nach dem Schreiben gelesen |
| 4 | **bestätigt, soweit sichtbar**: `7Dh`, dann `F1h`. Die Wechsel von `71h` auf `F1h` und von `F1h` auf `FDh` liegen zwischen den Teilen |
| 5-15 | **nicht enthalten**: `BUSREQ-` und `BAI-` sind immer High, der Controller war nie Busmaster |
| 16, 17 | **nicht enthalten**: der Test benutzt keine Interrupts, `INT2-` wurde nicht aufgezeichnet |

Was die Aufzeichnungen sonst zeigen:

- **Bustakt.** Die Warteschleife der CPU-Firmware braucht 3600,3 ns für 20 Takte (18 der Befehle und 2 Wartezyklen
  des EPROMs, einer je Lesezugriff). Das sind 180,0 ns oder 5,56 MHz, wie aus den Schaltplänen abgeleitet.
- **Ein Kommando während des Anlaufs wartet.** Nach Kommando `04h` stand der Status noch 22 ms später auf `71h`. In seiner Hauptschleife
  nimmt der Controller ein Kommando innerhalb von etwa 0,2 ms an, er war also noch in der Anlaufzeit der Laufwerke (Abschnitt 2.2).
- **Das Laufwerk war nicht bereit.** Das Restore endete mit `FDh`. Die Firmware meldet hier nur dann einen Fehler, wenn `READY` von
  Einheit 0 zweimal 2,2 s lang ausbleibt. Kommando `03h` lief nach 33 ms immer noch, ohne Busanforderung; bei einem bereiten Laufwerk
  würde es seine 3 Wörter sofort senden. Das passt zu einem fehlenden Laufwerk genauso wie zu einem angeschlossenen, das nicht bereit
  wird. Die Aufzeichnungen können beides nicht unterscheiden, und auch der Detailstatus könnte es nicht: Die Firmware meldet in beiden
  Fällen denselben Fehler `10h`.

Zwei Abweichungen, beide auf der Seite der CPU oder der Aufzeichnung, nicht des WDC:

- **Schreibzyklen.** Das Modell der CPU hielt `DS-` 360 ns lang auf Low. Die echte CPU-Karte zieht es erst 464 ns nach `AS-`, für 56 bis
  64 ns, und die Daten verschwinden 8 ns danach; gültig sind sie lange vorher. Das Modell benutzt jetzt diese Zeiten mit den kürzesten
  Werten, und die Bilder zeigen sie. Alle Prüfungen laufen weiterhin durch. Die Register U18 und U19 schreiben nur, solange ihre beiden
  Schreibeingänge Low sind; der zweite (`WE1-`) endet mit `DS-`, bevor die Daten verschwinden.
- **Lesedaten.** In der Simulation stehen die Daten 55 ns nach `DS-` auf dem Bus, die Aufzeichnungen zeigen sie nach 256 bis 264 ns. Das
  liegt wahrscheinlich am Aufzeichnungsgerät: Nach zwei Änderungen direkt hintereinander zeigt es praktisch nie eine weitere in den nächsten
  14 Abtastungen, und halb fertige Werte stehen darin 128 oder 256 ns lang still. Die 264 ns sind also nur eine Obergrenze.

## Anhang B: Wie weit man der Simulation trauen kann

    cd simulation
    python3 scenarios.py                  # alle Prüfungen und Timing-Diagramme, etwa eine Minute
    python3 ../theory/figures.py        # Block-, Sequenz- und Formatdiagramme

Mit der Option `--de` zeichnen beide Programme die deutschen Bilder dieser Fassung. Die Texte dafür stehen in `theory/lang.py`.

| Teil | Quelle | Vertrauen |
|---|---|---|
| Verbindungen, Jumper | `netlist/nets.csv`, `pins.csv`; gesteckte Jumper | gemessen |
| PROMs | `firmware/WDC/u22.bin`, `u31.bin` | aus den Bausteinen ausgelesen |
| Logikfunktionen | Datenblätter | hoch |
| Gatterlaufzeiten | typische Werte für LS- und S-Typen, ohne Streuung | Reihenfolge der Wirkungen verlässlich, einzelne Nanosekunden nicht |
| Z80, DMA | Buszyklen aus den Datenblättern; die Zykluslänge der DMA ist die von der Firmware programmierte | gut; der genaue Start der DMA nach `RDY` kann um einen Takt abweichen |
| Phase des Z80-Takts | invertierende Taktreiber, siehe Abschnitt 8.1 | durch den Zilog-Schaltplan der CPU-Karte bestätigt |
| Host-CPU, Host-Speicher | Registerzugriffe mit den Zeiten der Signalaufzeichnungen, sonst allgemeine Z8000-Transaktionen | nur die Reaktion der Platine zählt |
| Laufwerk | idealer Takt und ideale Daten, kein Rauschen, keine Anlaufzeit des Leseverstärkers | die Logik ist getestet, nicht die Reserven |

Nicht simuliert: die Firmware selbst, das Innere von CTC und PIO, Seeks, das Einschalten und analoge Effekte.

## Anhang C: Stecker P2 und was seine Pins wirklich tun

Die Kette ist: WDC (P2) - Kabel - Finch-Adapterplatine (J1) - Kommandokabel des Laufwerks (J2, 50
Pins) und Datenkabel des Laufwerks (J3, 20 Pins) - CDC Finch.

Das Handbuch gibt den P2-Pins die Namen einer anderen Schnittstelle: Kommandos und Statuswörter
laufen dort mit dem Handshake `ATTN-`, `ATTACK`, `CYACK-` über den Steuerbus. **Diese
Firmware und der Adapter benutzen dieses Protokoll nicht.** Die Pins führen stattdessen einfache Step-, Richtungs-
und Statusleitungen. Laut Handbuch bedient der Controller „CDC or Finch“-Laufwerke,
das Protokoll gehört also wahrscheinlich zu den anderen CDC-Laufwerken (Annahme).

Die WDC-Platine unterstützt über Jumper (E26-E40) BASF- und IMI-Laufwerke und ist auf BASF eingestellt. In
dieser Einstellung werden die Unit-Bits immer weitergegeben; in der IMI-Einstellung sind sie
beim Lesen oder Schreiben ausgeblendet (Netze E27, E30).

J1 auf dem Adapter hat dieselben Signale wie P2: J1-Pin 2n ist P2-An, J1-Pin 2n-1 ist P2-Bn.
Alle Pins, deren Netz auf beiden Platinen bekannt ist, stimmen überein. „Laufwerk“ nennt das Signal an der Finch.

| P2 | J1 | Name im Handbuch | Firmware | Laufwerk (Adapter) |
|---|---|---|---|---|
| A1, B2 | 2, 3 | `CB0`, `CB1` | Port `90h` Bits 0-1 | `DRIVE SELECT 1-4`, von U4 decodiert |
| A2, A3 | 4, 6 | `CB2`, `CB3` | Port `90h` Bits 2-3 | `HEAD SELECT 2^0`, `2^1` |
| B4 | 7 | `CB4` | Port `90h` Bit 4 | reservierte Leitung 1 (J2-2) |
| A4 | 8 | `CB5` | Port `90h` Bit 5 | `EARLY DATA STROBE` |
| A5 | 10 | `CB6` | Port `90h` Bit 6 | `LATE DATA STROBE` |
| B6 | 11 | `CB7` | Port `90h` Bit 7 | offen |
| A6 | 12 | `DIRECTION-` | PIO PA2, Treiber U59-14 | offen |
| A7 | 14 | `CWD0-` | PIO PA0, Treiber U59-18 | `DIRECTION` (gemessen) |
| B8 | 15 | `CWD1-` | PIO PA1, Treiber U59-16 | `STEP` (gemessen) |
| B9 | 17 | `ATTN-` | PIO PA3, Treiber U59-12 | `RETURN TO ZERO` |
| A9 | 18 | `CYACK-` | PIO PA6 | fest an GND |
| A10 | 20 | `INDEX-` | CTC-Kanal 1 | Indeximpuls von U7 |
| B11 | 21 | `SECTOR-` | CTC-Kanal 0 | Sektorimpuls von U7 |
| B12 | 23 | `SEEKEND-` | Port `80h` Bit 4 | offen |
| A12, B13 | 24, 25 | `WRITE-CLK-`, `WRITE-CLK` | - | Paar `WRITE CLOCK` |
| A13 | 26 | `DRIVEFAULT-` | Port `80h` Bit 5 | offen |
| B14 | 27 | `ATTACK` | Port `80h` Bit 6 | offen |
| A14, B15 | 28, 29 | `SYSTEMCLK`, `SYSTEMCLK-` | - | Paar `SERVO/READ CLOCK` |
| A15 | 30 | `UNITACK0-` | Port `80h` Bit 0 | `READY` |
| B16 | 31 | `UNITACK1-` | Port `80h` Bit 1 | `WRITE FAULT` |
| A16, B17 | 32, 33 | `BI-DATA-`, `BI-DATA` | - | Paar `WRITE DATA` oder `READ DATA` |
| A17 | 34 | `UNITACK2-` | Port `80h` Bit 2 | `DRIVE CAPACITY 2^1` (J2-12) |
| B18 | 35 | `UNITACK3-` | Port `80h` Bit 3 | `DRIVE CAPACITY 2^0`, `TWO DISKS` (J2-10) |
| A18, B19 | 36, 37 | `READ-ENABLE-`, `READ-ENABLE` | - | `READ ENABLE` |
| A19 | 38 | `MASTER_RESET-` | PIO PB0, Treiber U96-4 | `FAULT RESET`, Reset des Sektorzählers |
| B20, A20 | 39, 40 | `WRITE_ENABLE-`, `WRITE_ENABLE` | - | `WRITE ENABLE`, über ein Gatter |

GND: J1-Pins 1, 5, 9, 13, 16, 19, 22, das sind P2-B1, B3, B5, B7, A8, B10, A11.

Zwei Einzelheiten der Verdrahtung (gemessen):

- `BI-DATA`: Das Ausgangspaar des Treibers U49 (Pins 8, 9) und das Eingangspaar des Empfängers U48 sind verbunden und gehen an P2-B17
  (`BI-DATA`, U49-8) und P2-A16 (`BI-DATA-`, U49-9). `WRITE-CLK` ist U49-13 an P2-B13.
- Der Steuerbus CB0-CB7 wird getrieben, solange PA2 = 1 und `CYACK-` oder `ATTN-` Low ist. Der Adapter legt `CYACK-` dafür an GND. Weg von PA2: E32,
  U59, U46, Ausgangsfreigaben von U15 und U6. U59-14 treibt auch `DIRECTION-`, das Low ist, solange der Controller den Bus treibt.

## Anhang D: Inhalt der Sequencer-PROMs

Beide sind PROMs mit 512 x 4 Bit. Die Zähler U32, U23 und U14 liefern die Adresse, das ist
die Wortnummer im aktuellen Sektor. Der Chip-Select von U22 ist der invertierte
Ausgang U78-1 des Lese-Flipflops, der von U31 der des Schreib-Flipflops U78-2.
**U22 ist also der Lese-Sequencer und U31 der Schreib-Sequencer** (bewiesen). Ein dritter PROM-Sockel (U13) ist leer.

U22, Lesen:

| Wörter | O3 O2 O1 O0 | Phase |
|---|---|---|
| `000`-`003` | 1 0 1 1 | 4 Header-Wörter |
| `004` | 1 0 0 1 | Header-CRC prüfen; erstes Datenwort |
| `005`-`103` | 1 0 1 1 | Datenwörter |
| `104` | 1 1 1 1 | Daten-CRC-Wort |
| `105` | 1 1 0 1 | Daten-CRC prüfen |
| `106`-`1FF` | 1 1 1 0 | Ende des Sektors |

| Ausgang | Funktion | Beleg |
|---|---|---|
| O0 | 1 = Sektor wird gelesen; 0 löscht über U86-8 das Lese-Flipflop | bewiesen |
| O1 | 0 = das CRC-Ergebnis in das Fehler-Flipflop U66-9 takten (über U96-10) | Netz und Daten |
| O2 | 1 = alle 261 Wörter, einschließlich der Daten-CRC, sind weitergegeben: keine Wortanforderungen an die DMA mehr, über U85-10 und U87 | Netz; Simulation: letzte Anforderung am Anfang von Wort `104` |
| O3 | nicht angeschlossen | bewiesen |

U31, Schreiben:

| Wörter | O3 O2 O1 O0 | Phase |
|---|---|---|
| `000`-`004` | 1 1 0 0 | Lücke, Nullen |
| `005` | 1 1 0 1 | letztes Wort der Lücke |
| `006`-`008` | 1 0 1 1 | Header-Wörter 1-3 |
| `009` | 1 1 1 1 | Header-Wort 4: CRC |
| `00A`-`109` | 1 0 1 1 | 256 Datenwörter |
| `10A` | 1 1 1 0 | Wort 261: Daten-CRC |
| `10B` | 1 1 0 0 | Nullen |
| `10C`-`1F9` | 0 1 0 0 | Ende |
| `1FA`-`1FF` | 0 0 0 0 | - |

| Ausgang | Funktion | Beleg |
|---|---|---|
| O0 | das nächste Wort bei der DMA anfordern, ein Wort im Voraus, über U86-1, U85A und U77B an den DMA-Eingang `RDY` | bewiesen |
| O1 | 0 = die Schieberegister U62 und U63 löschen, es werden Nullen geschrieben | bewiesen |
| O2 | 1 = die CRC statt der Daten senden, über U21-5 und U124 an CWE von U56 | Netz und Daten |
| O3 | 0 = das Schreib-Flipflop U78-2 löschen, Ende des Schreibens | bewiesen |

Die aktive Phase umfasst in beiden PROMs 261 Wörter, genau den rohen Sektor der
Firmware. Bei einer Übertragung mehrerer Sektoren bleibt die Startleitung (PA4 oder PA5) High,
weil die DMA den Bus hält; jeder Sektorimpuls startet den Sequencer erneut.

## Anhang E: Die Backplane

Aus dem Schaltplan der Backplane in `CircuitDiagrams/S8000_Backplane`; alle 96 Signalnamen von P1 stimmen mit ihm überein. Der WDC sitzt in Slot 3 (J13, Laufwerkskabel laut
Hardware-Handbuch an J23). Die Daisy-Chains laufen von Slot zu Slot, und ein Jumperfeld pro Slot (E13 für J13)
kann sie überbrücken:

| Jumper | Kette | WDC | Einstellung mit dem WDC in Slot 3 |
|---|---|---|---|
| E13B | `BAI-`/`BAO-` (Buszuteilung) | benutzt sie (U95, U107) | offen, wie erforderlich |
| E13D | `IEI2`/`IEO2` (VI-Bestätigung) | benutzt sie (U117) | offen, wie erforderlich |
| E13A, E13C, E13E | `MMAI-`/`MMAO-`, `IEI3`/`IEO3` (NVI), `IEI1`/`IEO1` (NMI) | reicht sie nur durch: P1-A4 nach B4, A5 nach B5, A7 nach B7 (gemessen) | offen; die CPU-Karte treibt diese Ketten nicht. E13E lässt sich nicht stecken, der zweite Pin fehlt |
| keiner | `CAI-`/`CAO-` | auf der Platine verbunden (P1-A2 mit P1-B2) | - |

Quelle der Einstellung: Foto `DSCF0639.JPG` der Maschine. Nur E12B und E12D sind dort gesteckt. Sie überbrücken den
leeren Slot 2; das Hardware-Handbuch 03-3237-04 (Seite 3-36) sagt, dass genau diese beiden zu entfernen sind, wenn dort das Secondary Serial
Board eingebaut wird. **Wenn der WDC herausgenommen wird**, müssen E13B und E13D genauso gesteckt werden, sonst enden die Ketten an
Slot 3, und die Karten dahinter bekommen weder den Bus noch eine VI-Interrupt-Bestätigung. Ein Foto vom Dezember 2026 zeigt beide gesteckt (weiße
Jumper). Sie **müssen entfernt werden, bevor der WDC wieder hineinkommt**, weil sie seine Ketteneingänge mit seinen Kettenausgängen verbinden.
Die Backplane schließt die Busleitungen mit 330/470 Ohm ab (einige mit 220/330 Ohm). Leitungen, die der
WDC als Busmaster nicht treibt, etwa `N/S-`, `W/LW-` und `AD24-AD31`, sind deshalb High.
