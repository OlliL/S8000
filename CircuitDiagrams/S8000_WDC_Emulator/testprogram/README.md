# Test program

A Z8000 program that the CPU firmware 1.2 loads from the emulator board. It tests the board from the side of the S8000: 40 tests, about 7 s.

**Start on the S8000:** connect the console, press RESET, type `Z D`, then `boot` (or only RETURN) at the prompt `>`. At the end:

```
    8 KB read: 12.2 ms
    8 KB write: 15.1 ms

END OF TEST: 0 errors
```

`R` runs it again. `E` repeats it until a key is pressed; use this for a run over some hours. RESET leads back to the monitor.

**Start without the S8000:** [s8000sim](../s8000sim/README.md).

| Tests | What they cover |
|---|---|
| 1-4 | registers with all patterns, at full speed (`OUTIB`), as words; other addresses do not reach the board |
| 5-9 | first status directly behind a command (1000 times), detailed status, identification, geometry |
| 10-16 | reading: 1 to 4096 words with guard words, all sectors and heads, last block, odd address, 150 random requests |
| 17-18 | every 64 KB segment and address line, transfers over the 64 KB boundary |
| 19-27 | writing and reading back, bit patterns, cylinder boundary, part of a sector, compare error, write protection, format |
| 28-32 | unused commands, wrong addresses, request past the end, missing drives |
| 33-37 | position of the heads, engineering mode, defect table, Format Read and Format Write |
| 38-39 | bus: registers are read, and memory is used by the CPU, while the board moves data |
| 40 | Self Test |

**In case of errors** the first 3 of each test are shown. "is" is the value found, "words" the length of the request, "address" the destination.
`detail` is the operation error and media error from Read Detailed Status, see the
[firmware manual](../../../firmware/WDC/FIRMWARE_MANUAL.md). The trace on the serial interface of the board shows the same request from the other side.

**Do not run it on an original WDC with a drive:** it writes to blocks 2, 4312 to 4327 and 9000 to 9020, and it **formats** unit 0.

## Building

`make` builds `boot` with the C compiler, assembler and loader of ZEUS-WEGA (`ZEUS=` sets the path). After that `make image` and `make` in
[../firmware/emulator](../firmware/emulator) put it into the flash of the ATmega.

| File | Contents |
|---|---|
| [start.s](start.s) | start, ports, copying between segments, traps |
| [main.c](main.c) | the tests |
| [wdc.c](wdc.c) | requests, calculated blocks |
| [report.c](report.c) | output |

Two things of the compiler to know: `4312L + 3` has the type int, not long, and `((unsigned *) 0x8000)[1] ^= 1` crashes `codgen` (state of
2026-12-24). Both are avoided here.
