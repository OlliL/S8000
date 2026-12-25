"""Counts the open connections with KiCad itself, because its DRC stops listing at 499. Run with the Python of KiCad:
flatpak run --command=python3 --filesystem=home org.kicad.KiCad kicad_open_count.py BOARD.kicad_pcb"""
import sys
import pcbnew

connectivity = pcbnew.LoadBoard(sys.argv[1]).GetConnectivity()
connectivity.RecalculateRatsnest()
print('open according to KiCad:', connectivity.GetUnconnectedCount(False))
