# Self test of the finished board

Tests the board on the bench, without the S8000. Part 1 needs only the board and 5 V. Part 2 also needs the test plug: the ATmega then
generates the bus cycles of the CPU itself.

Status: runs without errors in the [simulation](../../simulation/README.md); not yet run on real hardware.

## 1 Program the ATmega

`make` builds `selftest.hex` (needs `gcc-avr` and `avr-libc`). The programmer goes to J3. Remove the test plug first, because it uses the same pins.

```sh
avrdude -c <programmer> -p m1284p -B 10 -U lfuse:w:0xF7:m -U hfuse:w:0xD9:m -U efuse:w:0xFC:m
avrdude -c <programmer> -p m1284p -U flash:w:selftest.hex:i
```

| Fuse | Value | Meaning |
|---|---|---|
| low | `F7` | full swing crystal, long start-up time, no clock divider |
| high | `D9` | JTAG off (its pins are data lines), ISP on, no boot loader |
| extended | `FC` | brown-out reset at 4.3 V |

A new ATmega runs at 1 MHz, therefore `-B 10` (slow ISP clock) for the first command. With these fuses the chip needs the crystal; without
it, it no longer answers the programmer.

## 2 Serial interface

J2 with 5 V levels, 38400 baud, 8N1: 1 = GND, 2 = RXD (input of the board), 3 = TXD (output of the board).

## 3 Test plug

A 96-pin DIN 41612 mating connector or thin wires at P1, plus three wires to J3. **Only on the bench, never in the S8000.**

| From | To | Purpose |
|---|---|---|
| P1-a11, a10, b10, c10 (S0, S2, S3, S4) | GND | status 2 = I/O |
| P1-b11 (S1) | +5V through 1 kohm | status 2 = I/O |
| P1-a1 (RESET-) | +5V through 4.7 kohms | no reset |
| P1-b12 (AS-) | J3-4 | address strobe from the ATmega |
| P1-c12 (DS-) | J3-1 | data strobe from the ATmega |
| P1-a9 (R/W-) | J3-3 | read/write from the ATmega |
| P1-c3 (BUSREQ-) | P1-a3 (BAI-) | the request is granted at once |
| P1-b3 (BAO-) | P1-b1 (WAIT-) | reads the grant output back |
| P1-c24, a23, b23, a22, b22, c22, a21, b21 (AD8-AD15) | P1-c21, a20, b20, c20, a19, b19, a18, b18 (AD16-AD23), in this order | reads the upper address back |

Supply: +5V at P1-a28/b28/c28 or J3-2, GND at P1-a32/b32/c32 or J3-6.

## 4 Steps

| Step | Checks | If it fails, look at |
|---|---|---|
| 1 Data lines | shorts between MAD0-15, pull-ups | wiring of U15 port A and C, U9-U11, U14 |
| 2 RAM from the ATmega side | 32 registers, patterns, address lines | U14 right side, `RAMCE-`, `RAMWR-` |
| 3 Bus request | Q1 and the way back through U7 | Q1 pin order, R1, U7 |
| 4 Bus grant | BAI- to BAO-, holding the grant | U6, U7 |
| 5 Registers from the bus side | the way a CPU access takes | U1-U5, U8-U10, U13, U14 left side |
| 6 Command notification | RAMINT- after a write to register 0 only | U14 pin 44, U3 |
| 7 Address decoder | all 65536 I/O addresses, only 8000h-801Fh may react | U4, U5, U13 |
| 8 Short write pulse | 250 rounds with `DS-` low for 50 ns | see below |
| 9 Bus master drivers | AD16-23, R/W-, no reaction to own cycles | U11, U12 |

The result is in the last line, for example `Part 1 and 2 done: 0 errors`. Only the first errors of each step are printed. Any key repeats
the test. Without the plug the program runs steps 1 to 3 only and says so.

**Step 8 is a measurement, not a pass/fail test.** The CPU of the S8000 delivers 56 to 64 ns, the data sheet of the RAM demands 55 ns. The test
uses 50 ns, which is harder than the real machine: if it passes, this RAM has a reserve at room temperature. If it fails, the board may still
work in the S8000.

## 5 What the self test cannot see

Check these with a continuity tester against [WIRING.md](../../WIRING.md). The list comes from the fault simulation:

- **P1 contacts AD0-7 and B/W-** (the test uses AD0-7 on the board side only)
- **U12:** drivers of AS-, DS-, B/W-, S0, S1, S2, S4 (pins 2-5, 7, 9, 12, 16, 18, 19)
- **Neighbouring status lines** at U12-8/9, U12-11/12 and U13-1 to 5: the plug ties them together, so shorts stay invisible
- **BREQ_IN- to BAI_IN-** (U15-17/18): the plug connects their sources
- **Reset path:** U6-11 to 13, R7, R8, U15-9, P1-a1
- **ROEL-:** U3-12, U3-13, U14-5
- **R/W- at U7-2**
- **Double inputs of U7:** pins 4/5, 9/10, 12/13; one open pin of a pair does no harm at first, but should be found
- **Pull-ups** R2, R3, R4, R5, R6, R13, R14, R15
- **AREF** (U15-32)

Faults at the crystal or the serial interface show up as missing or garbled output.
