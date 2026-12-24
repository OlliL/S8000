# Messliste berechnen

Im Ordner `netlist` aufrufen (Python mit dem Paket numpy), vorher `netdb.py` laufen lassen:

    python planung/paths.py    # Vermutungen fuer Bahnen unter ICs, geeicht an den Messungen
    python planung/liste.py    # schreibt messliste_1_versorgung.csv und messliste_2_netze.csv

`joined.json` und `tjoined.json` sind die verfolgten Leiterbahnen beider Seiten.
`liste.py` ueberschreibt die Messlisten: ausgefuellte Listen vorher uebernehmen.
