# Simulation of the board

Runs the real firmware in simavr, coupled clock by clock with a model of every part on the board. The wiring is the net list exported from
the schematic, so a wiring error in the schematic shows up here.

```sh
make                                                   # needs g++ and libsimavr-dev
make -C ../firmware/selftest selftest.hex quick.elf
make -C ../firmware/emulator
./sim emulator ../firmware/emulator/emulator.elf        # emulator firmware in a simulated S8000
./sim timing ../firmware/emulator/emulator.elf          # lengths of the memory cycles for each "bus timing", measured at P1
./sim slave                                            # bus cycles of the CPU, ATmega blank
./sim selftest ../firmware/selftest/selftest.elf       # self test with test plug
python3 coverage.py                                    # which wiring faults does the self test find? (about 45 s)
```

| Option | Meaning |
|---|---|
| `--min`, `--max` | all parts at their fastest or slowest limits (default: typical) |
| `--no-plug` | self test without the test plug |
| `--open U5-15` | this pin has no connection |
| `--short AD3 AD4` | these two nets are connected |
| `--low 56` | length of `DS-` in write cycles, in ns (`slave`) |
| `--pulse 45` | write pulse the RAM needs, in ns |

`make netlist` exports the net list again; it is needed after every change of the schematic.

| File | Contents |
|---|---|
| [circuit.cpp](circuit.cpp), [circuit.h](circuit.h) | event simulator and models of the parts, delays from the data sheets |
| [board.cpp](board.cpp), [bus.h](bus.h) | coupling with simavr, CPU side of the bus |
| [host.cpp](host.cpp), [host.h](host.h) | memory with `WAIT-`, bus arbiter, tape controller as second bus master |
| [main.cpp](main.cpp) | test plug, tests of the board |
| [s8000.cpp](s8000.cpp) | tests of the emulator firmware with the disk routines of the CPU firmware |
| [coverage.py](coverage.py) | injects every open pin and every short between neighbouring pins once |

## Results (2026-12-24, schematic 0.3)

- **`slave`:** passes at all three speeds. The cycles use the shortest times of the signal captures: `DS-` low for 56 ns in write cycles.
- **Self test, full version:** 0 errors at all three speeds. At `--max` the note of step 8 appears, because the slowest permitted RAM needs
  55 ns and the test delivers 50 ns.
- **`emulator`:** passes at all three speeds. The boot sequence of the CPU firmware 1.2 (command `16h`, inode, directory, file) loads the program from
  the emulator. Also tested: data with guard words, 64 KB and cylinder boundaries, slow memory, a second bus master, errors, the first status after a
  command.
- **Fault coverage:** 432 of 498 faults found. The other 66 are listed in the
  [self test manual](../firmware/selftest/README.md#5-what-the-self-test-cannot-see) or concern the crystal and the serial interface.

## Limits

- Digital only: no reflections, no crosstalk, no supply noise. A hand-wired board can fail where the simulation passes.
- The delays are data sheet limits, not measurements of the parts in stock.
- Undefined levels are read as random values by the ATmega; TTL inputs that are open count as high.
- The memory of the S8000 is a guess: 350 ns after `AS-`, optionally longer with `WAIT-`. The real timing of the ECC memory is not known.
- The CPU side is written in C++ after the source of the CPU firmware; no Z8000 code runs here. [s8000sim](../s8000sim/README.md) does that.
- "RAM write lost by arbitration" is normal with `emulator`: the CPU was reading the status, and the firmware repeats the write.
