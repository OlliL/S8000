CXXFLAGS = -std=c++17 -O2 -Wall -Wextra
sim: main.o s8000.o circuit.o
	g++ -o $@ $^ -lsimavr
%.o: %.cpp circuit.h bus.h
	g++ $(CXXFLAGS) -c $<
netlist:                       # after every change of the schematic
	flatpak run --filesystem=$(abspath ..) --command=kicad-cli org.kicad.KiCad sch export netlist -o $(abspath S8000_WDC_Emulator.net) $(abspath ../S8000_WDC_Emulator.kicad_sch)
	sed -i 's#(source "[^"]*/#(source "#' S8000_WDC_Emulator.net
clean:
	rm -f sim *.o
.PHONY: netlist clean
