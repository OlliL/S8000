# Test program

A Z8000 program that the CPU firmware 1.2 loads from the emulator board. It tests the board from the side of the S8000: 40 tests, about 7 s.

**Start on the S8000:** connect the console, press RESET, type `Z D`, then `boot` (or only RETURN) at the prompt `>`. At the end:

```
    8 KB read: 12.2 ms
    8 KB write: 15.1 ms

END OF TEST: 0 errors
```

`R` runs it again. `E` repeats it until a key is pressed; use this for a run over some hours. RESET leads back to the monitor.
`T` and `L` test the [bus timing](#bus-timing).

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

## Bus timing

Nobody can measure on the bus in the cage. So the board changes the length of its memory cycles, one value at a time, and the program checks whether
the data still arrive. `T` makes 10 passes per value (about 15 s), `L` 1000 passes (about 25 minutes, any key stops).

```
AS- low             100 ns (normal 200)   to memory ok   from memory ok
AS- low              50 ns (normal 200)   to memory 10 of 10 WRONG   from memory ok
...
END OF TIMING: 19 of 20 timings good
```

| Value | Normal | Tested |
|---|---|---|
| `AS-` low | 200 ns | 150, 100, 50 and 1000 ns |
| address stays after `AS-` | 300 ns | 200, 100, 50 and 2000, 5000, 10000 ns |
| write data before `DS-` | 100 ns | 50 ns |
| `DS-` low | 450 ns | 400, 350 and 2000, 5000, 10000 ns |
| write data after `DS-` | 500 ns | 150, 100, 50 ns; the board then sends the complement, so that a late memory stores wrong data |

- **"to memory"**: the board writes to the memory of the S8000. **"from memory"**: it reads it. In the second case the address leaves 150 ns earlier
  (but stays at least 50 ns) and `DS-` is 150 ns longer, because the drivers have to turn round.
- **What is good?** The normal values and all longer ones must be free of errors. Errors at the shortest values only show where the limit is.
  An error directly beside a normal value means too little margin: then the normal value has to be changed.
- After an error the shorter values of the same parameter are "not tested".
- Data errors do no harm, but with a wrong **address** the board writes anywhere in the memory and the program can stop. The last line on the
  screen then shows the timing that caused it. RESET brings the normal timing back.
- Memory that asks for more time with `WAIT-` gets it at every value. A short `DS-` then shows nothing.
- The program does this with command `0Ah` and the word count `A55Ah`. Without this key the emulator rejects `0Ah` like the original.

**Do not run it on an original WDC with a drive:** it writes to blocks 2, 4312 to 4327 and 9000 to 9020, and it **formats** unit 0.

## Building

`make` builds `boot` with the C compiler, assembler and loader of ZEUS-WEGA (`ZEUS=` sets the path). After that `make image` and `make` in
[../firmware/emulator](../firmware/emulator) put it into the flash of the ATmega.

| File | Contents |
|---|---|
| [start.s](start.s) | start, ports, copying between segments, traps |
| [main.c](main.c) | the tests |
| [wdc.c](wdc.c) | requests, calculated blocks |
| [timing.c](timing.c) | bus timing |
| [report.c](report.c) | output |

Two things of the compiler to know: `4312L + 3` has the type int, not long, and `((unsigned *) 0x8000)[1] ^= 1` crashes `codgen` (state of
2026-12-24). Both are avoided here.
