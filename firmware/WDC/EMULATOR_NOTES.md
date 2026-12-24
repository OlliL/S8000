# Notes for an emulator

Ideas for replacing the Winchester disk controller, or only its drive, by modern hardware. Nothing of this has been built.
The interface to copy is described in [FIRMWARE_MANUAL.md](FIRMWARE_MANUAL.md).

## 1. Emulate the controller

- Registers must be readable and writable. The CPU test writes `A5h` to the unit
  register.
- A write to register 0 clears bit 7. Then show `F1h`, and `F9h` or `FDh` at the end, or
  `FAh` for a rejected command.
- The minimum for booting is `16h`, `01h`, `04h` and `03h`; ZEUS also needs `0Ch`, `21h`, `22h`
  and interrupts, which it acknowledges with a write of 0 to `8010h`. `12h` and `13h` can simply succeed.
- ZEUS writes the next command **before** it acknowledges the interrupt of the last one. Keep "requested" and "under
  service" apart like the original: the acknowledge must not clear a new request, and a new interrupt has to wait for it.
- Update the C/S register before the interrupt, so that the handler never sees the old value.
- End a failed `21h` or `22h` with "error" (`1`), never with "rejected" (`8`): ZEUS takes "rejected" for success.
- Do not report a map error: ZEUS then sends `13h`, and stops with a panic if the bad disk bit is set after it.
- One command can move up to 126 blocks, across cylinders.
- Answer `16h` with 600 cylinders, 3 heads, 24 sectors, 605 cylinders for unit 0 and
  zeros for the units that do not exist.
- The image needs 43,200 blocks. The limit of the ZEUS driver is 65,536 blocks (32 MB) for each of the 4 units; it takes
  heads and sectors per track from the reply to `16h`. Headers, defect table and spare cylinders stay
  invisible unless `0bh`, `0fh` or `17h` are to be supported.
- Host memory is accessed by DMA with a 24-bit byte address, one word per cycle. The
  address must carry over the 64 KB boundary.
- The CPU firmware and the ZEUS driver have no timeout: a missing status bit hangs the machine.

## 2. Alternative: emulate the drive

Instead of the WDC only the drive can be replaced, at the adapter (J1) or at the drive
connectors (J2, J3). The host side stays original. The emulator then has to supply:

- a continuous 6.45 MHz clock pair, index and either 24 sector pulses (at J1) or the byte
  clock (at J3);
- the raw track of 24 x 560 bytes in step with the clock, NRZ, 806 KB/s;
- `READY`, `WRITE FAULT` and the two type lines (type 1 for 3 heads);
- a step counter for pulses at 50 kHz, with `READY` dropping quickly after the first pulse.

A complete image has 605 x 3 x 13,440 = 24,393,600 bytes.

## 3. First hardware idea

Draft, not a finished design. No bus signal goes directly to the microcontroller.

| Qty. | Part | Purpose |
|---|---|---|
| 1 | STM32F407ZG board with microSD socket | controller, SDIO, sector buffer. Check that the socket is wired to the SDIO pins PC8-PC12 and PD2 |
| 1 | connector for the WDC slot | check orientation and pin numbers first |
| 3 or more | SN74LVC8T245 or similar 8-bit transceivers | `BUS_AD[23:0]`, plus channels for the control signals. Signals with different directions must not share a direction pin |
| 1 channel per line | open-drain stage such as SN74LV07A with pull-up | open-collector lines such as the interrupt and bus request. BSS138 modules are too slow for the bus |
| 2 per transceiver | 100 nF X7R | one per supply pin |
| 1 per `/OE` | 10 kOhm pull-up | drivers stay off during reset and power-up |
| optional | 10-47 uF per rail, 22-47 Ohm series resistors | only if measurements show the need |

Start with register access and status polling, then command `16h`, then `01h`. Capture
`/BUSREQ`, `/BUSACK`, address/data, `/AS`, `/DS`, `R//W`, `B//W` and `/WAIT`. The original
board without a drive already shows real DMA cycles: `03h`, `15h` and `16h` send data
to host memory without touching the disk contents. If the microcontroller misses the
bus timing, add an address latch or a small CPLD. Do not feed the board from USB and
from the bus at the same time.
