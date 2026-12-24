# s8000sim needs g++ and libsimavr-dev. "make check" boots the emulator firmware and runs the test program.
CXXFLAGS = -std=c++17 -O2 -Wall -Wextra
CORE = z8000.o 8000dasm.o
BOARD = board.o host.o circuit.o
FIRMWARE ?= ../firmware/emulator/emulator.hex

s8000sim: main.o machine.o $(CORE) $(BOARD:%=../simulation/%)
	g++ -o $@ $^ -lsimavr
%.o: %.cpp machine.h ../simulation/host.h ../simulation/bus.h ../simulation/circuit.h z8000/emu.h z8000/z8000.h
	g++ $(CXXFLAGS) -isystem z8000 -c $<
$(CORE): %.o: z8000/%.cpp z8000/emu.h z8000/z8000.h z8000/z8000cpu.h z8000/z8000ops.hxx z8000/z8000tbl.hxx z8000/8000dasm.h
	g++ $(CXXFLAGS) -w -Iz8000 -c $< -o $@
../simulation/%.o: ../simulation/%.cpp ../simulation/circuit.h ../simulation/bus.h ../simulation/host.h
	$(MAKE) -C ../simulation $*.o

check: s8000sim
	./s8000sim $(FIRMWARE)

# PROM of the CPU, firmware 1.2, from the sources in this repository. The file is in git; this rule needs the PLZ tools.
# checkrom.py compares the result with the original PROMs.
PLZ ?= $(HOME)/git/PLZ
SOURCES = ../../../firmware/CPU/1.2
MODULES = init comm serial ldsd boot testram testothr disk floppy tape dummy ram
prom:
	rm -rf prom.tmp && mkdir prom.tmp
	cp $(SOURCES)/p.*.s prom.tmp
	cd prom.tmp && for m in $(MODULES); do $(PLZ)/z8000/plzasm/plzasmz8000 p.$$m.s -u -o p.$$m.o || exit 1; done
	cd prom.tmp && $(PLZ)/ld/plzld -F bin -W 0:0x3fff -o cpu-1.2.rom $(MODULES:%=p.%.o)
	python3 checkrom.py prom.tmp/cpu-1.2.rom && mv prom.tmp/cpu-1.2.rom firmware/ && rm -rf prom.tmp
clean:
	rm -f s8000sim *.o
.PHONY: check prom clean
