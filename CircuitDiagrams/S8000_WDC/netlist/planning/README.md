# Calculating the measuring lists

Run in the folder `netlist` (Python with the package numpy), run `netdb.py` first:

    python planning/paths.py    # guesses for tracks under ICs, calibrated with the measurements
    python planning/lists.py    # writes measuring_list_1_supply.csv and measuring_list_2_nets.csv

`joined.json` and `tjoined.json` are the traced tracks of both sides.
`lists.py` overwrites the measuring lists: take over filled-in lists first.
