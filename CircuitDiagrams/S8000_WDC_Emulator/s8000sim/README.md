# s8000sim: an S8000 for the emulator board

Boots the **original CPU firmware 1.2** on an emulated Z8001 from the simulated emulator board, whose ATmega runs the firmware given as argument.
This is the last test before a firmware goes into the real machine.

```sh
make                                                  # g++ and libsimavr-dev; MAME is not needed
./s8000sim ../firmware/emulator/emulator.hex          # types "Z D" and "boot", runs the test program, about 20 s
./s8000sim -i ../firmware/emulator/emulator.hex       # the terminal is the console, end with Ctrl-]
```

The last line is `PASSED` (exit status 0) if the test program reports 0 errors and the model of the board has seen no bus conflict and no
timing violation.

| Option | Meaning |
|---|---|
| `--io` | show every port access at P1 |
| `--trace` | show every instruction of the Z8001 with all registers |
| `--log FILE` | serial output of the ATmega, `-` for the screen |
| `--min`, `--max` | all parts of the board at their fastest or slowest limits |
| `--wait NS` | memory answers later and uses `WAIT-` |
| `--needs hold 80` | the memory needs at least this time (`as`, `hold`, `data`, `ds`, `after`) and otherwise fails without a message |
| `--tape` | the tape controller is a second bus master, a transfer about every 20 us |
| `--open U5-15`, `--short AD3 AD4` | wiring faults |
| `--type`, `--until`, `--expect`, `--limit` | other programs: what is typed, when the run ends, what makes it good |

All options: `./s8000sim` without arguments.

## What is real and what is a model

| Part | Origin |
|---|---|
| Z8001 | core of MAME, see below |
| PROM of the CPU | [firmware/cpu-1.2.rom](firmware/cpu-1.2.rom), assembled from the sources in this repository, identical to the original PROMs (`make prom` builds it and compares the check sums) |
| board | net list of the schematic with the delays of the parts, from [../simulation](../simulation/README.md) |
| ATmega1284P | simavr, runs the unchanged firmware |
| RAM and SIO of the monitor, CTC as timer, arbiter, memory | written for this program: [machine.cpp](machine.cpp), [host.cpp](../simulation/host.cpp) |

**Z8001 core:** `z8000/` is `src/devices/cpu/z8000` of the MAME branch `p8k-clean` (revision `37c694c7abe`), BSD-3-Clause, authors in the files.
`emu.h`, `endianness.h` and `logmacro.h` are ours and replace the parts of MAME it needs. The only change in the core: word I/O to odd addresses is
passed on with the odd address and without swapping the bytes (`RDPORT_W`, `WRPORT_W` in `z8000.cpp`), because the boot code of firmware 1.2
writes registers such as `8005h` that way.

## Does the test program find errors?

`python3 mutants.py` puts one fault at a time into the firmware or the wiring and starts the test program; every line must say `found` (about 25 s on
8 processors).
`python3 mutants.py timing` does the same for the menu "bus timing", with memories that need more time than one of the values gives (about 1 minute).
The menu itself runs with

```sh
./s8000sim --type '~Z D\r~boot\rt' --until 'END OF TIMING' --expect '20 of 20' ../firmware/emulator/emulator.hex
```

## Limits

- No MMUs. The power-up test of the monitor and the automatic start (START button) are therefore not simulated; the boot goes over `Z D`.
- Memory cycles of the CPU are not put on the bus. `sim slave` tests that the board ignores them.
- The first status read after a command comes after about 2 us, as calculated for the real CPU without memory wait states.
- The timing of the ECC memory is not known; `--wait` tries other values.
- No interrupts from P1.
- Digital only: see the limits in [../simulation](../simulation/README.md#limits).
