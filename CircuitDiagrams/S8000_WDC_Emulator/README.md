# S8000 WDC emulator

A board for the WDC slot (P1, slot 3) that behaves like the Winchester Disk Controller towards the host. Neither the original
WDC nor a drive is needed.

| Stage | Hardware | Storage | Goal |
|---|---|---|---|
| 1 | ATmega1284P plus bus logic | flash and RAM of the ATmega | the CPU firmware boots a test program from the emulator; the program tests all commands, data and timing |
| 2 | STM32H743 board plus 17 standard ICs | SD card, 4 bits (SDMMC) | a usable disk for ZEUS |

Stage 2 starts only when stage 1 has passed all its tests.

| Document | Question |
|---|---|
| [BUS_REQUIREMENTS.md](BUS_REQUIREMENTS.md) | What must the hardware do at P1, and how fast? |
| [STAGE1_CONCEPT.md](STAGE1_CONCEPT.md) | How is stage 1 built, and how is it tested? |
| [STAGE2_CONCEPT.md](STAGE2_CONCEPT.md) | What shall stage 2 do more than stage 1? Feature list and first considerations |
| [S8000_WDC_Emulator_Stage2.pdf](stage2/S8000_WDC_Emulator_Stage2.pdf) | Schematic of stage 2, version 0.2 |
| [stage2/PLACEMENT.pdf](stage2/PLACEMENT.pdf) | Do the parts of stage 2 fit on a Eurocard? |
| [HOST_ACCESS.md](HOST_ACCESS.md) | Which program accesses WDC, SMD and mini-WDC, and how? |
| [S8000_WDC_Emulator.pdf](S8000_WDC_Emulator.pdf) | Schematic of stage 1 |
| [BOM.md](BOM.md) | Parts list |
| [ASSEMBLY.pdf](ASSEMBLY.pdf) | Where does each part sit? Component side, solder side, +5V and GND wires |
| [BUILD_STEPS.pdf](BUILD_STEPS.pdf) | In which order do I build it? Ten steps, each with picture, wires and the expected output of the self test; also the test plug |
| [WIRING.md](WIRING.md) | Which wire goes where? List to tick off |
| [firmware](firmware/README.md) | How is the firmware divided, what does the emulator do, what does stage 2 take over? |
| [firmware/selftest](firmware/selftest/README.md) | Does the finished board work? Test on the bench, without the S8000 |
| [simulation](simulation/README.md) | Do schematic and firmware work together, and which wiring faults are found? |
| [s8000sim](s8000sim/README.md) | Does the CPU firmware 1.2 boot from this ATmega firmware, and does the test program pass? Without any hardware |
| [testprogram](testprogram/README.md) | What does the test program test, how is it started and read? |
| [tools/capture_timing.py](tools/capture_timing.py) | How long are the CPU cycles in the signal captures? |
| [TODO.md](TODO.md) | Plan, open questions, decisions |

Facts about the original stay where they are and are only linked here:

- [FIRMWARE_MANUAL.md](../../firmware/WDC/FIRMWARE_MANUAL.md): registers, commands, status, what the CPU firmware and ZEUS use
- [THEORY_OF_OPERATION.md](../S8000_WDC/THEORY_OF_OPERATION.md): host interface (chapter 2), bus master (chapter 5), backplane (appendix E)
- [EMULATOR_NOTES.md](../../firmware/WDC/EMULATOR_NOTES.md): first ideas, written before this project
