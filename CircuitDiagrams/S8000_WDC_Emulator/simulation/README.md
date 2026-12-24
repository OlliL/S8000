# Simulation of the board

Runs the real firmware in simavr, coupled clock by clock with a model of every part on the board. The wiring is the net list exported from
the schematic, so a wiring error in the schematic shows up here.

```sh
make                                                   # needs g++ and libsimavr-dev
make -C ../firmware/selftest selftest.hex quick.elf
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
| [main.cpp](main.cpp) | coupling with simavr, bus of the S8000, test plug, tests |
| [coverage.py](coverage.py) | injects every open pin and every short between neighbouring pins once |

## Results (2026-12-24, schematic 0.3)

- **`slave`:** passes at all three speeds. The cycles use the shortest times of the signal captures: `DS-` low for 56 ns in write cycles.
- **Self test, full version:** 0 errors at all three speeds. At `--max` the note of step 8 appears, because the slowest permitted RAM needs
  55 ns and the test delivers 50 ns.
- **Fault coverage:** 432 of 498 faults found. The other 66 are listed in the
  [self test manual](../firmware/selftest/README.md#5-what-the-self-test-cannot-see) or concern the crystal and the serial interface.

## Limits

- Digital only: no reflections, no crosstalk, no supply noise. A hand-wired board can fail where the simulation passes.
- The delays are data sheet limits, not measurements of the parts in stock.
- Undefined levels are read as random values by the ATmega; TTL inputs that are open count as high.
- Bus master cycles with the S8000 memory are not simulated yet; that follows with the emulator firmware.
