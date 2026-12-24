# S8000 Winchester Disk Controller: firmware

## Documents

| Document | Question |
|---|---|
| [FIRMWARE_MANUAL.md](FIRMWARE_MANUAL.md) | What does the firmware do, and how do I talk to it? |
| [THEORY_OF_OPERATION.md](../../CircuitDiagrams/S8000_WDC/THEORY_OF_OPERATION.md) | How does the board work, which circuit does what? |
| [ADAPTER_BOARD.md](../../CircuitDiagrams/FINCH_Adapter_Board/ADAPTER_BOARD.md) | What does the board between controller and drive do? |
| [FINCH_DRIVE.md](../../CircuitDiagrams/FINCH_Harddisk/FINCH_DRIVE.md) | What does the drive need, and how does it behave? |
| [EMULATOR_NOTES.md](EMULATOR_NOTES.md) | How could the controller or the drive be replaced? |

## EPROMs

Type 2732A. `firmware.bin` is `u27.bin` followed by `u28.bin`.

| Directory | Label `u27.bin` | Label `u28.bin` | Remark | Source code |
|---|---|---|---|---|
| [01](01) | 34-0611-01 | 34-0612-01 | firmware 6.1; labels from bitsavers.org | [firmware.asm](01/firmware.asm), commented |
| [00](00) | 34-0611-00A | 34-0612-00A | older, from bitsavers.org | [firmware.asm](00/firmware.asm), plain disassembly |

The EPROMs of our board have the contents of `01` and carry no labels.

`make` in one of the directories assembles the source and compares the result with `firmware.bin`.

## PROMs

Type MMI 6306-1 (AM27S13 compatible), 512 x 4 bit, the same for both versions.

| File | Label |
|---|---|
| `u22.bin` | 34-0214 / 00 |
| `u31.bin` | 34-0215 / 00 |
| `u23.bin` | empty socket, no file |

## Handbook texts

OCR texts of the pages about the WDC, in [handbook](handbook):

| File | Source |
|---|---|
| [Section 4.5.2](handbook/03_3237_04__4_5_2_Winchester_Disk_Controller.txt) | hardware reference manual 03-3237-04, Winchester disk controller |
| [Appendix B](handbook/03_3237_04__Appendix_B.txt) | hardware reference manual 03-3237-04, WDC commands |
| [Appendix E](handbook/03-3198-01__Appendix_E_SADIE_WDC_TEST_DESCRIPTIONS.txt) | hardware reference manual 03-3198-01, SADIE tests of the WDC |
| [Page 3-13](handbook/03_3246_04__page_3_13.txt) | ZEUS administration manual 03-3246-04, disk table |
