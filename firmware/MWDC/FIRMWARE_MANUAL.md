# S8000 Mini-Winchester Disk Controller: firmware manual

What the firmware **2.03** of the mini-WDC ("MWDCII") does, as far as it matters for an emulator. **Read from the code, nothing was run or measured.**
There is no schematic; the meaning of port bits follows from their use in the code and is marked where it is uncertain.

| Source | |
|---|---|
| EPROMs U163 (34-0727-00A, high byte, CRC32 `ca6d28a9`) and U162 (34-0726-00A, low byte, `ce73c522`), photos of both sides | [bitsavers mirror](https://bitsavers.trailing-edge.com/pdf/zilog/s8000/s8000_sys_w_fpu/Zilog_System_8000_Mini-Winchester_Disk_Controller/) |
| Error names | SADIE 3.5, `MDCMON` |
| Host side | [HOST_ACCESS.md](../../CircuitDiagrams/S8000_WDC_Emulator/HOST_ACCESS.md) |

The EPROM checksum the firmware calculates itself is correct, so the images are good.

## 1. The board

Zilog 09-0241, copyright 1982, chips from 1983/84. From the photo:

| Part | Purpose |
|---|---|
| Z8001A | processor. Starts segmented, then runs non-segmented; segmented only while it accesses the host memory |
| 2 x 2732 | firmware, 8 KB at `0000h`, about 5.4 KB used |
| 2 x HM6264 | RAM, 16 KB at `4000h-7FFFh` |
| Z8036A (Z-CIO) | port inputs, timer, interrupts |
| AMD Am9520 / AmZ8065 | burst error processor: error correction |
| WD1100V-02, two delay lines, three trimmers | MFM encoding and data separation |
| 2 PROMs 82S181 (U157, U158), 3 small PROMs | not analysed; probably the sequencer of the disk data |
| AM26LS31 / AM26LS32 | differential data lines of the drives, ST506 style |
| 3 DIP switches, 8 poles each | drive types (12 bits, port `7Ch`) and probably the host address; which is which is not known |
| P1 / P2 | host bus / drives |

It is a complete computer that reads the packets itself. Hardware does only the byte stream of the disk, the error correction and the host bus.

## 2. Start

1. After reset the firmware waits for a word in the mailbox (`80F0h`). `F1F1h` is skipped. The next word gives address bits 16 and up, the one
   after it bits 0-15.
2. It writes `5555h` to that address and tests RAM and EPROM.
3. Error: `AAAAh` = EPROM checksum, `4000h-7FFEh` = address of the bad RAM word. Then it waits for a new start.
4. It looks for the four drives: select, move to cylinder 0, read the defect map. The status of each drive goes into its packet.
5. It writes 0 to the first word. **From now on the host may start.**

A drive that is missing does not disturb the start; it only has an error in its packet.

## 3. Mailbox `80F0h`

One 16-bit register with a "full" flag. The firmware polls it only when no command is left.

| Value | Effect |
|---|---|
| `F1F1h` | start again (chapter 2); the next two words are the address |
| `1D1Dh` | writes the version **`0203h`** to the first word of the table |
| `F7F7h` | moves the heads of all drives to the last cylinder. No answer |
| **anything else** | reads the whole table, 33 words, and works on it |

There is no check for `0000h`. The register holds one word; a second write before the first is read replaces it.

## 4. Working on the table

1. Read 33 words: first word and four packets of 8 words. **Only long packets**, and no fifth packet.
2. Take the units with `01`, change the bits to `10` (busy) and write the first word back.
3. Start the seeks of all these units at the same time, then transfer in the order in which they arrive.
4. For each finished unit: write its packet back, all 8 words, **then** clear its two bits in the first word, **then** interrupt.
5. When all bits are 0, wait for the mailbox again.

Consequences:

- The first word is written back from the firmware's own copy. A start bit that the host sets while the controller works is overwritten.
- Block number, number of blocks and address in the packet are changed when it comes back.
- Interrupt only if command bit `0100h` is set. The identifier is the status word of the packet.
- After requesting the interrupt the firmware **stands still until the host has taken it** (port `9Bh` bit 7). So it never has two requests, and the
  problem of the early next command cannot occur. Whether the acknowledge cycle or the write to `80F2h` sets this bit needs the schematic.

## 5. Commands

| Code | Name in SADIE | What it does |
|---|---|---|
| `00h` | DRDY | select the drive and wait until it is ready |
| `01h` | RDDRV | write 9 words of drive parameters to the host, chapter 6 |
| `02h` | - | take 8 words of drive parameters from the host; kept in RAM only |
| `05h` | RDMAP | write the defect map to the host, 256 words |
| `10h` | READ | read |
| `11h` | WRITE | write |
| `13h` | HOME | move to cylinder 0 |
| `14h` | - | **format one track**: takes 872 words from the host and writes the track of the given block |
| `15h` | SEEK | move to the cylinder of the block |
| others, also `12h` | | error `09h` |

| Flag | Meaning |
|---|---|
| `0100h` | interrupt at the end |
| `0200h` | raw: block number counts from cylinder 0, no defect map |
| `8000h` | set **by the controller**: the command succeeded after a retry |

Reading less than a block: the high byte of the status word, as the host writes it, is the number of words of the **last** block; 0 = 256 words.

How 872 words become a whole track (17 sectors) depends on the hardware and is open.

## 6. Drives

17 sectors of 512 bytes in every track. The type comes from three switch bits per unit.

| Type | Cylinders | Heads | Precompensation from | Blocks | Usable blocks | Usable |
|---|---|---|---|---|---|---|
| 0 | 216 | 8 | 128 | 29,376 | 28,968 | 14.1 MB |
| 1 | 306 | 6 | 128 | 31,212 | 30,906 | 15.1 MB |
| 2 | 645 | 5 | 320 | 54,825 | 54,570 | 26.6 MB |
| 3 | 830 | 6 | 410 | 84,660 | 84,354 | 41.2 MB |
| 4-7 | read from the disk: cylinder 0, sector 1 | | | | | |

Reply to `01h`:

| Word | Contents |
|---|---|
| 0 | first cylinder with precompensation |
| 1 | cylinders |
| 2 | heads |
| 3-4 | all blocks |
| 5-6 | **usable blocks**; ZEUS takes the size of the disk from here |
| 7 | blocks of a cylinder |
| 8 | type |

`02h` accepts words 0-7 if heads is 1 to 8, or cylinders is larger than word 0.

**All disk addresses are 32-bit block numbers.** For types 4-7 the parameters come from the disk, so other sizes are possible; the cylinder number
of a sector header has 16 bits.

### Defects

- Three cylinders are missing in the usable size: cylinder 0 for the map, two as replacement.
- Physical block = logical block + one cylinder + number of map entries that are not above it. So all blocks behind a defect move by one.
- The map is on cylinder 0, sector 0: up to 128 block numbers of 32 bits, ascending; the number of all blocks marks the end. Two heads must carry the
  same map, otherwise the drive gets error `0Dh` and can only be used raw.

## 7. Errors

Bits 8-12 of the status word. Codes and names agree between firmware and SADIE.

| Code | Name | Meaning |
|---|---|---|
| `01h` | Read Abort | data could not be read, after 9 retries |
| `02h` | Wait Abort | signal from the drive side (port `9Bh` bit 6) |
| `03h` | Parity | access to the host memory was aborted (NMI) |
| `04h` | Write Fault | |
| `05h` | Seek Not Complete | timeout |
| `06h` | Cylinder Not Found | wrong cylinder in the header after 9 retries |
| `07h` | Drive Not Selected | **the answer for a missing drive** |
| `08h` | Block Not Found | |
| `09h` | Invalid Command | also bad parameters, or nothing to do |
| `0Ah` | No Track 0 Signal | |
| `0Bh` | Drive Not Ready | timeout |
| `0Ch` | Bad Interrupt | unexpected trap or interrupt |
| `0Dh` | Bad Defect Map | |
| `0Eh` | Illegal Cylinder | block number too large |
| `0Fh` | Burst Error | not correctable |
| `10h`-`13h` | | with bit `8000h` in the command: good after a retry (data, header, seek, read abort) |

## 8. Host memory access

- Bus requested with the multi-micro lines (`MSET`, `MBIT`), then a block move by the processor, **at most 64 words** in one go.
- The firmware splits a transfer at the end of a 64 KB segment and goes on in the next one.
- Data goes through the RAM of the board. One pass takes up to 23 blocks.

## 9. Own I/O ports

| Port | Direction | Use |
|---|---|---|
| `70h` | out | drive control: 15 step, 14 direction, 13 precompensation, 11-12 unit, 8-10 head, 7 gate, 6 data instead of header, 5 write, 4 format, 3 reset, 0-1 error correction |
| `72h` | out | 0 = host bus in use, 1 = interrupt request, 2-7 error correction |
| `74h` | out | interrupt identifier |
| `76h` | in | mailbox |
| `78h` | in | error pattern for the correction |
| `7Ah` / `7Eh` | in / out | disk data |
| `7Ch` | in | drive types, 3 bits per unit |
| `80h-DFh` | | Z8036, odd addresses |
| `9Bh` | in | port A: 0-1 unit 0-1 selected, 2 ready, 3 seek complete, 4 write fault, 5 track 0, 6 abort, 7 interrupt taken |
| `9Dh` | in | port B: 0 / 3 unit 2 / 3 selected, 1 mailbox full, 4 and 7 correction, 6 data error |

## 10. What this means for the emulator

- Packets, 32-bit block numbers and errors are simple. Needed for ZEUS: `00h`, `01h`, `10h`, `11h`, and the words `F1F1h`, `1D1Dh`.
- **Large disks:** ZEUS believes words 5-6 of `01h`. Nothing in the protocol limits a disk to the four types.
- Defect map, format and types need not be copied.
- **This firmware does not work with CPU firmware 1.2 and 2.2.** They send short packets of 6 words, this version reads 8. By the code it finds a block
  number far beyond the disk and reports `0Eh`, but in a word where the CPU firmware does not look: it takes the read for good and gets no data.
  An emulator for these versions has to behave like a firmware `01xxh`. No image of one is known here.

  An emulator can tell them apart: only 1.2 and 2.2 never send `1D1Dh`, and the ZEUS boot program sends it before its first packet. So: short packets
  until `1D1Dh` arrives, long packets from then on, short ones again after `F1F1h`. A proposal, not tried.

## 11. Open

- The disk side: sector format, format command, PROMs. Not needed for an emulator.
- The way of the interrupt acknowledge (chapter 4), and what `80F4h` does; this firmware is older than version `0204h`.
- Check by running: MAME executes this firmware (`s8k_mwdc.cpp`).
