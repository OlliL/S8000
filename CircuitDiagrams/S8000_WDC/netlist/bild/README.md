# Bildauswertung

Eingabe in `~/Bilder` (800 dpi): `Bottom_0001/0002.jpeg`, `Top_0001` bis `Top_0006.jpeg`.

Ergebnis:
- `../bild.csv`: am Bild sichtbare Verbindungen zwischen IC-Pins (Hinweise, keine Messung)
- `../bild_unsicher.csv`: Bahnen, die unter einem IC verschwinden und vermutlich
  geradeaus weiterlaufen. Beim Test an den Messungen gab es hier Widersprüche.
- `verbindungen.json`: Koordinaten aller Pads und Vias, Netze beider Seiten
- `handkorrekturen.json`: von Hand am Scan entschiedene Stellen

Python mit den Paketen numpy, scipy und opencv-python, Zwischendateien in `WDC_TMP`:

    export WDC_TMP=/pfad/zum/arbeitsordner

Rückseite: 1_zusammensetzen, 2_loetpunkte, `3_leiterbahnen.py 60 38 66`, 4_bahnenden,
5_verbinden, 6_gegenprobe.
Vorderseite: v1 bis v6 (Ausrichtung), `v7_leiterbahnen.py 95`, v8_verbinden, v9_gegenprobe.
Zum Schluss 7_speichern. `1a_grundfunktionen.py` und `v0_laden.py` werden nur eingelesen.
