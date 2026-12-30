# What the emulator must do at P1

Sources: net list of the CPU board (`S8000_CPU/S8000_CPU.net`), backplane schematic, simulation of the original WDC, and for the CPU
cycles the signal captures of the real machine (`tools/capture_timing.py`, 8 ns resolution). Bus master cycles are not in the captures.

## 1. The register access cannot be slowed down

**`WAIT-` has no effect during I/O transactions.** The CPU board does not pass `WAIT-` to the Z8001. It stops the CPU clock with
U97A (output through U96C to the clock driver U80). With bus status 2 (I/O) the decoder U25 pulls `I/O_REF-` low, this sets U97B
through U78B, and U97B holds U97A in the state "run". So the slave has only the normal cycle: T1, T2, one automatic
wait state, T3.

Measured in 17 reads and 7 writes to `80xxh`:

| | Read | Write |
|---|---|---|
| address valid before `AS-` high | 32-40 ns | 32-40 ns |
| address valid after `AS-` high | 8 ns or more | 8 ns |
| `AS-` high to `DS-` low | 200-208 ns | 464 ns |
| `DS-` low | 320-328 ns | **56-64 ns** |
| data | the original WDC delivers it 256-264 ns after `DS-` low | valid 328 ns before `DS-` low, only 8-16 ns after `DS-` high |

What follows for the logic:

- **Read:** data on the bus at most 264 ns after `DS-` low, because this is proven to work. Goal: below 200 ns. An ATmega at 20 MHz has 50 ns
  per instruction and cannot do this. **Address decoding, status and register read-back must be hardware.**
- **Address:** store it with the rising edge of `AS-` in an edge-triggered 74x374, without gates in the clock line. The original does this
  (U9, U10). A 74LS373 is not suitable, it needs a longer hold time (check in the data sheet).
- **Write data:** it is gone 8 ns after the rising edge of `DS-`, less than the delay of one LS gate. A register has to take it with the **falling**
  edge. A RAM that writes until the rising edge needs a fast gate (74F) in the write line.

## 2. Writes come quickly

The shortest distance between two writes in the captures is 2.5 µs. The CPU boot code has consecutive `OUT` instructions of 12 clocks, that
is **2.2 µs** or 43 ATmega clocks (calculated), without looking at the status. The access is byte or word wide, word accesses also to odd
addresses such as `800Bh`. In both cases the wanted byte is on `AD0-AD7`.

If a write is lost, the command goes to a wrong disk or memory address.

## 3. What must be hardware

| Function | Reason |
|---|---|
| address latch and complete decoder: `A5-A15`, bus status 2 | read time, section 1. No shortened decoding (decision) |
| a store that answers register and status reads by itself | read time, section 1 |
| capture of the write data | `DS-` is only 56 ns low |
| `BAI-` to `BAO-` | the TCC behind slot 3 gets its grant this way |
| all bus drivers off during reset and while the controller is not programmed | the machine must keep running |

Can be done by program: clearing C/S bit 7 (1.6 µs until the next status read), the condition for a bus request, the complete bus master
timing. Interrupts add the 16-bit identifier and the chain `IEI2`/`IEO2`; whether `WAIT-` helps in the acknowledge cycle is open.

## 4. Bus master

The emulator makes this timing itself, so a microcontroller may be slow here.

- Per word: status `S0-S3` = 8, `S4` = 0, `B/W-` = 0, address on `AD0-AD23`, `AS-` pulse, then data and `DS-`. The original values are
  114 ns for `AS-`, 212 ns for `DS-` and 1.44 µs per word.
- `WAIT-` of the memory has to be sampled before the end of `DS-`.
- At most 92 µs per bus grant, the time of the original for 64 words. Then the bus is given back.
- The byte address has 24 bits and carries over the 64 KB boundary.
- After the last word `BUSREQ-` stays low until `BAO-` has gone low (theory of operation, 5.1).
- The CPU does no memory refresh: its firmware writes 0 to the refresh register (`p.init.s`). A long bus grant does not stop the
  refresh from this side. What the memory board needs is open, also the longest `AS-` to `DS-` time it accepts.

## 5. Electrical

The backplane terminates the lines with resistor pairs. For a low level of 0.4 V a driver has to sink:

| Lines | Termination | Current |
|---|---|---|
| `AD0-AD31`, `AS-`, `DS-`, `R/W-`, `B/W-`, `S0-S4`, clocks | 330/470 ohms | 13 mA |
| `BUSREQ-`, `WAIT-`, `INT1-` to `INT3-`, `STOP-` | 220/330 ohms | 20 mA |

- 74HC and 74HCT outputs (about 6 mA) are too weak. 74LS245, 74LS244 or 74LS374 (24 mA) are sufficient; the original uses them.
- **Also check the sum of all outputs.** Eight lines at low are more than 100 mA through one GND pin. LVC parts have 24 mA per output, but allow only 100 mA
  in total. At 3.3 V use LVT or LVTH parts (64 mA per output).
- `BUSREQ-` and `INT2-` are open collector. Suitable is a 74x38 (the original has a 74S38). The SN74LV07A named in the emulator notes
  has only 16 mA.
- No pin of a microcontroller goes to the bus directly.

## 6. Logic levels between bus logic and controller

The bus side is 5 V TTL in both stages. Only the side towards the controller changes. Limits from general data sheet
knowledge; check them for the parts that are chosen.

| Direction | Stage 1, ATmega at 5 V | Stage 2, STM32 at 3.3 V |
|---|---|---|
| controller to bus logic | no problem | 3.3 V is a valid high for inputs with TTL threshold (2.0 V: LS, ABT, HCT, AHCT), **not** for 74HC or 74AC at 5 V (3.5 V) |
| bus logic to controller | the ATmega needs 3.0 V for a high (0.6 x supply). LS outputs guarantee only 2.7 V, so use HCT, AHCT or ACT here | 5 V must not reach the STM32 unprotected: 74LVC245 at 3.3 V (inputs accept 5 V) as receiver, 74LVTH245 where the part also drives the bus (chapter 5) |

Many STM32 pins accept 5 V directly, but not all of them, not in analog mode and not with internal pull resistors, and the limit is
lower while the 3.3 V supply is missing. The machine always supplies 5 V first. Level shifters are therefore the safe choice.

Consequence for the design: all lines between bus logic and controller cross at **one connector**, in groups of 8 with one common direction.
Stage 2 then only adds the level shifters there.

## 7. Backplane jumpers

E13B (`BAI-`/`BAO-`) and E13D (`IEI2`/`IEO2`) bridge slot 3 while the WDC is out. They are fitted at the moment. They must be
**open** as soon as the emulator drives `BAO-` or `IEO2`, and closed while it does not. See appendix E of the theory of operation.
