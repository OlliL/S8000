;##############################################################################
; Zilog S8000 Winchester Disk Controller (WDC) - controller firmware
;
; CPU:    Z80 with Z80 DMA, Z80 CTC and Z80 PIO, interrupt mode 2
; Image:  8 KB, two 2732A EPROMs (u27 = 0000h-0fffh, u28 = 1000h-1fffh)
; Build:  make (z80asm); the result must stay identical to firmware.bin
;
; This source was reconstructed from the EPROM image. All names and comments
; are ours, not Zilog's. Claims that are not proven by the code, the manuals or
; the measured nets are marked UNVERIFIED. HARDWARE_NOTES.md explains the
; hardware, the host interface and the evidence behind the names.
;
; Overview
;   reset -> RAM test -> hardware init -> restore all drives -> main_loop
;
;   main_loop polls for a host command and copies the 15 host registers into
;   the "drive record" of the addressed unit. A round robin scheduler then runs
;   one step for the next unit that has work. The state byte of the record
;   selects a normal start, a data retry or a retry after a drive restore.
;
;   Disk data always moves through track_buffer. The Z80 DMA first copies
;   disk <-> buffer and then buffer <-> host memory (or the reverse).
;
; Conventions used by most routines
;   CF = 0           timeout, the drive did not become ready
;   CF = 1, ZF = 1   success
;   CF = 1, ZF = 0   failure, A tells which one
;   IX               always points to the current drive record
;##############################################################################

EPROM_SIZE:             equ 2000h

;------------------------------------------------------------------------------
; I/O ports (decoded by U44 in steps of 10h)
;------------------------------------------------------------------------------
PORT_DMA:               equ 00h         ; Z80 DMA
PORT_CTC0:              equ 10h         ; counts sector pulses
PORT_CTC1:              equ 11h         ; index pulse
PORT_CTC2:              equ 12h         ; not used by the firmware
PORT_CTC3:              equ 13h         ; timeout timer
PORT_PIOA_DATA:         equ 20h         ; drive control, see PIOA_*
PORT_PIOB_DATA:         equ 21h         ; host handshake, see PIOB_*
PORT_PIOA_CTRL:         equ 22h
PORT_PIOB_CTRL:         equ 23h
PORT_HOST_ADDR_HI:      equ 30h         ; host memory address bits 23-16
PORT_INT_VECTOR:        equ 40h         ; interrupt identifier, low byte
PORT_INT_STATUS:        equ 41h         ; interrupt identifier, high byte;
                                        ; writing it requests the interrupt
PORT_DMA_PATH:          equ 50h         ; bus status and bus request of the
                                        ; DMA, see DMA_PATH_*
PORT_HOST_REGS:         equ 60h         ; 60h-6eh: host registers xx00-xx0e
PORT_HOST_REG_UNIT:     equ 61h         ; host register xx01
PORT_HOST_CS:           equ 70h         ; C/S register, host reads it at xx10
PORT_DRIVE_STATUS:      equ 80h         ; see DRIVE_*
PORT_DRIVE_SELECT:      equ 90h         ; unit, head and strobe/offset

; PORT_DMA_PATH values. Bits 0-3: bus status S0-S3, bit 4: S4, bit 5: B/W- (0 = word),
; bit 7: 1 = request the ZBI. 88h = data memory access (status 1000b) on the host bus.
DMA_PATH_DISK:          equ 00h         ; track buffer <-> disk
DMA_PATH_HOST:          equ 88h         ; track buffer <-> host memory

; PORT_PIOA_DATA (bits 0-5 outputs, bits 6-7 inputs)
PIOA_STEP_INWARD:       equ 01h         ; step direction, 1 = higher cylinder
PIOA_STEP:              equ 02h         ; step pulse
PIOA_DRIVE_ENABLE:      equ 04h         ; always set after startup;
                                        ; enables the drivers of the control bus
PIOA_RESTORE:           equ 08h         ; restore pulse, back to cylinder 0
PIOA_READ:              equ 10h         ; start reading at next sector pulse
PIOA_WRITE:             equ 20h         ; start writing at next sector pulse
PIOA_INPUTS:            equ 0c0h        ; direction mask: bits 6-7 are inputs
PIOA_READ_ERROR:        equ 80h         ; input: CRC error seen while reading

; PORT_PIOB_DATA (bit 0 output, all others inputs)
PIOB_DRIVE_RESET:       equ 01h         ; pulsed before a restore; resets
                                        ; the write fault of the drive
PIOB_HOST_IDLE:         equ 10h         ; 0 = host has written a command
PIOB_INT_PENDING:       equ 20h         ; 1 = host interrupt not yet taken
                                        ; bit 6: bit 6 of the last host write to
                                        ; xx10, bit 7: 1 = memory error (ME-) on
                                        ; the bus; both not used
PIOB_INPUTS:            equ 0feh        ; direction mask

; PORT_DRIVE_STATUS
DRIVE_NOT_READY:        equ 01h         ; 0 = selected drive is ready
DRIVE_NO_FAULT:         equ 02h         ; 0 = drive fault
DRIVE_TYPE_MASK:        equ 03h         ; after shifting right by two

; PORT_DRIVE_SELECT: bits 0-1 unit, 2-4 head, 5 early strobe, 6 late strobe
STROBE_MASK:            equ 60h         ; strobe/offset bits in host format

; Z80 DMA commands
DMA_ENABLE:             equ 87h
DMA_LOAD:               equ 0cfh
DMA_CONTINUE:           equ 0d3h
DMA_FORCE_READY:        equ 0b3h
DMA_RESET:              equ 0c3h
DMA_DISABLE:            equ 83h
DMA_B_TO_A:             equ 79h         ; WR0: port B -> A, address + length
DMA_A_TO_B:             equ 7dh         ; WR0: port A -> B, address + length
DMA_WR0_NO_ADDRESS:     equ 0e7h        ; clears the "port A address" bits
DMA_BUFFER_TO_HOST:     equ DMA_B_TO_A  ; port A = host, port B = buffer
DMA_HOST_TO_BUFFER:     equ DMA_A_TO_B

; Z80 CTC control words
CTC_RESET:              equ 03h
CTC_COUNT_PULSES:       equ 0c7h        ; counter mode, interrupt, count follows
CTC_TIMER_256:          equ 0a7h        ; timer, prescaler 256, interrupt

; Z80 PIO control words
PIO_MODE_CONTROL:       equ 0ffh        ; mode 3, direction mask follows
PIO_INT_ENABLE:         equ 0b7h        ; interrupt if a watched bit is high,
                                        ; mask follows
PIO_INT_MASK:           equ 7fh         ; watch bit 7 only (PIOA_READ_ERROR)

;------------------------------------------------------------------------------
; Host interface
;------------------------------------------------------------------------------
; C/S register. Bits 5 and 6 are not latched; the host reads them as 1.
; Bit 4 is not visible to the host either: it clears the "command pending"
; flip-flop that the firmware polls as PIOB_HOST_IDLE.
CS_READY:               equ 80h         ; cleared by a host command write
CS_HOST_IDLE:           equ 10h
CS_DONE:                equ 08h         ; operation ended
CS_ERROR:               equ 04h         ; ended with an error or a recovery
CS_REJECTED:            equ 02h
CS_ACCEPTED:            equ 01h
CS_COMMAND_ACCEPTED:    equ CS_READY | CS_HOST_IDLE | CS_ACCEPTED
CS_COMMAND_REJECTED:    equ CS_READY | CS_HOST_IDLE | CS_DONE | CS_REJECTED
CS_COMMAND_ENDED:       equ CS_READY | CS_HOST_IDLE | CS_DONE
CS_SELF_TEST_ERROR:     equ CS_DONE | CS_REJECTED | CS_ACCEPTED

; Command byte
CMD_CODE_MASK:          equ 1fh
CMD_INTERRUPT:          equ 20h         ; interrupt the host at the end
CMD_NO_RETRY:           equ 40h         ; inhibit retries
CMD_NO_SEEK:            equ 80h         ; inhibit the implicit seek
CMD_NULL:               equ 00h
CMD_RESTORE:            equ 04h
CMD_SET_INT_ADDRESS:    equ 0ch
CMD_SELF_TEST:          equ 0eh
CMD_READ_DEFECT_TABLE:  equ 12h
CMD_READ_FIRMWARE_ID:       equ 15h
CMD_READ_EXTENDED_ID:      equ 16h
CMD_COUNT:              equ 18h

; Operation ending status: low nibble of the interrupt status byte,
; the high nibble is the unit number
END_OK:                 equ 0
END_ERROR:              equ 1           ; unrecoverable error
END_RECOVERED:          equ 4           ; good after a retry
END_REJECTED:           equ 8
UNIT_INVALID:           equ 0fh         ; reported if the unit does not exist

; Operation error byte (detailed status, byte 4). Names from SADIE, bit positions
; from the disassembled SADIE program WDCMON.
ERR_DRIVE_FAULT:        equ 80h
ERR_NOT_ONLINE:         equ 40h         ; only set by unreachable code
ERR_DATA:               equ 20h         ; CRC error
ERR_TIMEOUT:            equ 10h
ERR_POSITION:           equ 08h         ; sector not found
ERR_WRITE_PROTECT:      equ 04h
; Internal results that finish_command converts to the media error byte
RESULT_BAD_DISK:        equ 03h
RESULT_MAP_ERROR:       equ 09h
RESULT_NO_DEFECT_TABLE: equ 21h

; Media error byte (detailed status, byte 5)
MEDIA_BAD_DISK:         equ 1           ; too many defects
MEDIA_NO_DEFECT_TABLE:  equ 2           ; cannot read the defect table
MEDIA_MAP_ERROR:        equ 4           ; defect mapping does not fit the disk

STATUS_WORDS:           equ 3           ; words returned by Read Detailed Status
FIRMWARE_ID_WORDS:          equ 2           ; words returned by Read Firmware ID
GEOMETRY_WORDS:         equ 12          ; words returned by Read Extended ID

;------------------------------------------------------------------------------
; Disk format and geometry
;------------------------------------------------------------------------------
UNIT_COUNT:             equ 4
SECTORS_PER_TRACK:      equ 24
LOGICAL_CYLINDERS:      equ 600         ; visible to the host
PHYSICAL_CYLINDERS:     equ 605         ; includes the table and the spares

; Raw sector as it is moved between disk and buffer: header, data, CRC word.
; The CRC words are placeholders; the hardware generates and checks them.
HDR_MARK:               equ 0           ; HEADER_MARK
HDR_SECTOR_HEAD:        equ 1           ; sector << 3 | head
HDR_CYL_HI:             equ 2
HDR_CYL_LO:             equ 3
HDR_DEFECT_1:           equ 4           ; both bytes 0ffh: sector is defective
HDR_DEFECT_2:           equ 5
HDR_CRC_1:              equ 6
HDR_CRC_2:              equ 7
HEADER_MARK:            equ 19h
HEADER_SIZE:            equ 8
HEADER_WORDS:           equ HEADER_SIZE / 2
SECTOR_DATA_SIZE:       equ 200h
SECTOR_WORDS:           equ SECTOR_DATA_SIZE / 2
SECTOR_CRC_SIZE:        equ 2
SECTOR_RAW_SIZE:        equ HEADER_SIZE + SECTOR_DATA_SIZE + SECTOR_CRC_SIZE
SECTOR_RAW_WORDS:       equ SECTOR_RAW_SIZE / 2
HEAD_MASK:              equ 07h         ; strips the strobe bits of cur_head
SECTOR_MASK:            equ 1fh
SECTOR_DEFECT_BIT:      equ 7           ; Format Write: bit 7 of the sector

; Defect table. An entry is cylinder high, cylinder low, head << 5 | sector.
DEFECT_ENTRY_SIZE:      equ 3
MAX_DEFECTS:            equ 51
DEFECT_LIST_SIZE:       equ MAX_DEFECTS * DEFECT_ENTRY_SIZE
; Sector 0 of every head on cylinder 0 holds a copy of the defect table and,
; in its last 8 bytes, the drive geometry.
TABLE_GEOMETRY:         equ SECTOR_DATA_SIZE - 8
PATTERN_SIZE:           equ 3
PATTERN_COUNT:          equ 8

; Results of the format routines and of read_defect_table (A, with CF = 1)
FMT_DRIVE_FAULT:        equ 1
FMT_SECTOR_NOT_FOUND:   equ 2
FMT_TABLE_UNREADABLE:   equ 3
FMT_BAD_DISK:           equ 5

; Retry limits
READ_RETRIES:           equ 6           ; per strobe/offset setting
VERIFY_PASSES:          equ 6
READY_PERIODS:          equ 4           ; timeout periods to wait for ready
RESTORE_PERIODS:        equ 4
SPIN_UP_PERIODS:        equ 60
TIMEOUT_TICKS:          equ 46          ; CTC3 interrupts per timeout period
SYNC_OFF:               equ 0ffh        ; sector counter not synchronized

;------------------------------------------------------------------------------
; Memory map: 0000h-1fffh EPROM, 4000h-77ffh RAM (14 KB)
; The DMA counts words, so DMA addresses are byte addresses divided by two.
;------------------------------------------------------------------------------
ram_start:              equ 04000h
RAM_TEST_SIZE:          equ 36b0h
STACK_TOP:              equ 041ffh
cur_unit:               equ 04200h
cur_head:               equ 04201h      ; head, strobe/offset in bits 3-4
cur_cylinder:           equ 04202h      ; physical address used by the drive
cur_sector:             equ 04204h
index_seen:             equ 04205h      ; SYNC_OFF, or waiting for the index
pulse_overflows:        equ 04206h      ; written by the interrupts, never read
header_reads:           equ 04207h      ; headers read by find_sector
next_sector:            equ 04208h      ; sector starting at next pulse or SYNC_OFF
verify_passes_left:     equ 04209h
scratch_count:          equ 0420ah      ; patterns left / Format Write sector
defects_skipped:        equ 0420bh
run_length:             equ 0420ch      ; sectors that are contiguous on disk
timeout_flag:           equ 0420dh
timeout_tick:           equ 0420eh
read_error_flag:        equ 0420fh
header_sector:          equ 04210h
unused_4211:            equ 04211h      ; written once, never read

; DMA program for disk transfers (copy of dma_disk_template)
dma_disk_program:       equ 04212h
dma_disk_source:        equ 0421ah
dma_disk_length:        equ 0421ch
dma_disk_target:        equ 04224h
DMA_DISK_PROGRAM_SIZE:  equ 17h
; DMA program for host transfers (copy of dma_host_template)
dma_host_program:       equ 04229h
dma_host_wr0:           equ 04230h
dma_host_address:       equ 04231h
dma_host_length:        equ 04233h
dma_buffer_address:     equ 0423bh
DMA_HOST_PROGRAM_SIZE:  equ 17h
DMA_BLOCK_WORDS:        equ 64          ; words per DMA burst to the host

track_buffer:           equ 04240h      ; 24 raw sectors
table_geometry:         equ 04440h      ; TABLE_GEOMETRY of the first sector
header_buffer:          equ 07330h      ; header read by find_sector
header_buf_sector_head: equ 07331h
header_buf_cyl_hi:      equ 07332h
header_buf_cyl_lo:      equ 07333h
host_dma_direction:     equ 0733ah      ; DMA_BUFFER_TO_HOST, DMA_HOST_TO_BUFFER
startup_active:         equ 0733bh      ; 1 = suppress status and interrupts
pending_units:          equ 0733dh      ; bit n: unit n has work
PENDING_RETRY:          equ 80h         ; bit 7: a retry is waiting
last_unit:              equ 0733eh      ; written only
dma_single_program:     equ 0733fh      ; copy of dma_single_template
DMA_SINGLE_PROGRAM_SIZE: equ 0eh
defect_lists:           equ 0734dh      ; one list per unit
logical_cylinder:       equ 075b1h      ; address without defect mapping
logical_head:           equ 075b3h
logical_sector:         equ 075b4h
header_defect_flag:     equ 075b5h      ; copied to HDR_DEFECT_1/2
packed_head_sector:     equ 075b8h      ; head << 5 | sector
defect_ptr:             equ 075b9h      ; next entry to write or read
pattern_ptr:            equ 075bbh      ; current format pattern
defect_list_start:      equ 075bdh
defect_count:           equ 075bfh
defect_mapping:         equ 075c0h      ; 0 = physical (CE mode)
current_record:         equ 075c2h      ; scheduler position
drive_records:          equ 075c4h      ; UNIT_COUNT records
drive_records_end:      equ 0766ch      ; end mark 0ffh

; Address seen by the DMA for the disk data path. It is outside the RAM; the
; disk serializer answers there.
DISK_DATA_WINDOW:       equ 0c000h

;------------------------------------------------------------------------------
; Drive record, one per unit, addressed by IX
;------------------------------------------------------------------------------
DRV_STATE:              equ 00h         ; see STATE_*
DRV_COMMAND:            equ 01h         ; 01h-0fh: host registers xx00-xx0e
DRV_UNIT:               equ 02h
DRV_HEAD:               equ 03h
DRV_CYL_LO:             equ 04h
DRV_CYL_HI:             equ 05h
DRV_SECTOR:             equ 06h
DRV_COUNT_LO:           equ 09h         ; words left to transfer
DRV_COUNT_HI:           equ 0ah
DRV_ADDR_LO:            equ 0bh         ; host memory address (bytes)
DRV_ADDR_MID:           equ 0ch
DRV_ADDR_HI:            equ 0dh
DRV_WRITE_PROTECT:      equ 11h         ; 3 = protected; nothing ever sets it
DRV_SET_STROBE:         equ 12h         ; strobe/offset requested by the host
DRV_CUR_STROBE:         equ 13h         ; strobe/offset used by this attempt
DRV_RETRIES:            equ 14h
DRV_CUR_CYL_HI:         equ 15h         ; where the heads are
DRV_CUR_CYL_LO:         equ 16h
DRV_ERROR:              equ 17h         ; error of the last failed attempt
DRV_CHUNK_LO:           equ 18h         ; words moved by the current step
DRV_CHUNK_HI:           equ 19h
DRV_SAVED_STATE:        equ 1ah
DRV_STATUS:             equ 1ch         ; 1ch-21h: detailed status, 6 bytes
DRV_STATUS_1:           equ 1dh
DRV_STATUS_CYL_HI:      equ 1eh
DRV_STATUS_CYL_LO:      equ 1fh
DRV_OP_ERROR:           equ 20h         ; ERR_*
DRV_MEDIA_ERROR:        equ 21h         ; MEDIA_*
DRV_GEOMETRY:           equ 22h         ; 22h-29h: also saved on cylinder 0
DRV_LOG_CYLS_HI:        equ 22h
DRV_LOG_CYLS_LO:        equ 23h
DRV_HEADS:              equ 24h
DRV_SECTORS:            equ 25h
DRV_PHYS_CYLS_HI:       equ 26h
DRV_PHYS_CYLS_LO:       equ 27h
DRV_SECTORS_PER_CYL:    equ 28h
DRV_GEOMETRY_PAD:       equ 29h
GEOMETRY_SIZE:          equ 8
DRIVE_RECORD_SIZE:      equ 2ah

STATE_IDLE:             equ 0
STATE_NEW:              equ 1           ; command received, not started
STATE_DATA_RETRY:       equ 2           ; read again after a CRC error
STATE_RESTORE_RETRY:    equ 3           ; drive restored, try once more
STATE_COUNT:            equ 5           ; one more than there are states
RECORDS_END:            equ 0ffh


;##############################################################################
; Reset, vectors and constants
;##############################################################################
reset:
        jp      cold_start

; Returned to the host by Read Firmware ID (command 15h), one digit per nibble:
; firmware revision 6.1, board revision 1.1 (format taken from SADIE WDCMON).
firmware_id:
        db      061h, 011h

copyright_text:
        db      "Copyright Zilog, Inc. 1981", 0FFh

; Interrupt vectors. I = 00h; the CTC delivers 20h-26h, PIO port A 28h.
; The addresses are fixed by the vector words loaded into the chips.
ctc_vectors:
        dw      isr_sector_pulse        ; CTC0
        dw      isr_index_pulse         ; CTC1
        dw      isr_ctc2_unused         ; CTC2
        dw      isr_timeout_tick        ; CTC3
pio_vector:
        dw      isr_read_error          ; PIO port A, bit 7

;##############################################################################
; Cold start and main loop
;##############################################################################

;==============================================================================
; cold_start
; Entry after reset and for the Self Test command. Neither the stack nor the RAM
; is used until the RAM test has passed, so the next routine to run is passed in
; a register: DE for init_pio, HL for ram_test.
;==============================================================================
cold_start:
        ld      hl,pio_vector                   ; PIO interrupt vector
        ld      de,pio_ready                    ; where init_pio continues
        jp      init_pio
pio_ready:
        ld      a,PIOA_DRIVE_ENABLE
        out     (PORT_PIOA_DATA),a
        ld      hl,ram_ok                       ; where ram_test continues
        jp      ram_test
        ; RAM is good, start normal operation
ram_ok:
        ld      sp,STACK_TOP
        call    initialize

;==============================================================================
; main_loop
; Wait for a host command or for a unit that has work, forever.
; Handlers may leave the stack unbalanced; it is reset on every pass.
;==============================================================================
main_loop:
        ld      sp,STACK_TOP
poll_host:
        in      a,(PORT_PIOB_DATA)              ; bit 4 is low if a command is pending
        cpl
        and     PIOB_HOST_IDLE
        jr      nz,host_command
        ld      a,(pending_units)
        or      a
        jr      nz,run_unit
        jr      poll_host
host_command:
        call    fetch_command
        call    nz,reject_command               ; not acceptable: unit is busy
run_unit:
        call    run_next_unit
        jp      main_loop

;==============================================================================
; fetch_command
; Read a new host command and store it in the drive record of its unit.
; Commands that do not belong to a unit use the record of unit 0.
; Self Test restarts the firmware at once.
; Out:  ZF = 1  command stored, or rejected here because of a bad unit number
;      ZF = 0  unit is still busy, the caller must reject the command
;==============================================================================
fetch_command:
        ld      hl,drive_records
        in      a,(PORT_HOST_REGS)
        and     CMD_CODE_MASK
        cp      CMD_NULL
        jr      z,use_record_0
        cp      CMD_SET_INT_ADDRESS
        jr      z,use_record_0
        cp      CMD_READ_FIRMWARE_ID
        jr      z,use_record_0
        cp      CMD_READ_EXTENDED_ID
        jr      z,use_record_0
        cp      CMD_SELF_TEST
        jp      z,cold_start
        in      a,(PORT_HOST_REG_UNIT)
        cp      UNIT_COUNT
        ; Firmware bug: JP M tests the sign only, so units 84h-0ffh pass as well
        jp      m,find_record                   ; unit 0-3
        ; The unit does not exist: reject, and interrupt the host if requested
        in      a,(PORT_HOST_REGS)
        and     CMD_INTERRUPT                   ; ZF survives the next three instructions
        call    reject_command
        ld      e,UNIT_INVALID
        ld      b,END_REJECTED
        call    nz,interrupt_host
        xor     a                               ; done, the caller must not reject again
        ret
find_record:
        ld      de,DRIVE_RECORD_SIZE
        ld      b,a
        ld      a,1                             ; pending bit of unit 0
        inc     b
find_record_loop:
        dec     b
        jr      z,record_found
        add     a,a
        add     hl,de                           ; next unit: shift the bit, advance the record
        jr      find_record_loop
record_found:
        ld      b,a
        jr      store_command
use_record_0:
        ld      b,1                             ; pending bit of unit 0
store_command:
        ld      a,(hl)
        cp      STATE_IDLE
        ret     nz                              ; busy, return with ZF = 0
        ld      a,(pending_units)
        or      b
        ld      (pending_units),a               ; mark the unit as pending
        ld      a,STATE_NEW
        ld      (hl),a
        inc     hl
        ld      c,PORT_HOST_REGS - 1
        ld      b,DRV_COMMAND + 0eh             ; registers xx00-xx0e, xx0f is not read
copy_registers:
        inc     c
        ini                                     ; (HL) = port C, HL + 1, B - 1
        jr      nz,copy_registers
        ld      a,CS_COMMAND_ACCEPTED
        out     (PORT_HOST_CS),a
        ret

;==============================================================================
; reject_command
; Tell the host that the command was not accepted. Flags are preserved.
;==============================================================================
reject_command:
        ld      a,CS_COMMAND_REJECTED
        out     (PORT_HOST_CS),a
        ret

;==============================================================================
; initialize
; Set up all peripherals and tables, wait for the drives to spin up, then restore
; every drive and read its defect table. Drives that cannot be restored get a
; geometry of zero, so every later access is rejected as out of range.
; Status and interrupts to the host are suppressed meanwhile (startup_active).
;==============================================================================
initialize:
        ld      a,1
        ld      (startup_active),a
        ld      hl,ctc_vectors                  ; high byte = I, low byte = CTC vector
        ld      a,h
        ld      i,a
        call    init_ctc
        call    init_ram
        call    init_dma
        ld      a,CS_COMMAND_ACCEPTED           ; host reads F1h
        out     (PORT_HOST_CS),a
        im      2
        ei
        ld      hl,SPIN_UP_PERIODS
spin_up_period:
        call    start_timeout
spin_up_wait:
        ld      a,(timeout_flag)
        or      a
        jp      z,spin_up_wait
        xor     a
        ld      (timeout_flag),a
        dec     hl
        ld      a,h
        or      l
        jp      nz,spin_up_period
        call    stop_timeout
        ld      a,UNIT_COUNT
        push    af
        ld      ix,drive_records_end            ; work downwards from unit 3
startup_next_unit:
        pop     af
        dec     a
        jp      m,startup_done
        push    af
        ld      de,DRIVE_RECORD_SIZE
        push    ix
        pop     hl
        xor     a
        sbc     hl,de
        push    hl
        pop     ix
        pop     af
        push    af
        ld      (ix+DRV_UNIT),a                 ; unit number
        ld      a,CMD_RESTORE | CMD_NO_RETRY
        ld      (ix+DRV_COMMAND),a
        call    cmd_restore                     ; returns the error in C
        ld      a,c
        cp      0
        jr      nz,startup_no_drive             ; drive not usable
        ld      a,CMD_READ_DEFECT_TABLE | CMD_NO_RETRY
        ld      (ix+DRV_COMMAND),a
        call    cmd_read_defect_table
        ld      a,c
        cp      0
        jr      z,startup_next_unit
        call    set_default_geometry            ; table unreadable: use defaults
        jr      startup_next_unit
startup_no_drive:
        xor     a
        ld      (ix+DRV_LOG_CYLS_HI),a
        ld      (ix+DRV_LOG_CYLS_LO),a
        ld      (ix+DRV_HEADS),a
        ld      (ix+DRV_SECTORS),a
        ld      (ix+DRV_PHYS_CYLS_HI),a
        ld      (ix+DRV_PHYS_CYLS_LO),a
        ld      (ix+DRV_SECTORS_PER_CYL),a
        ld      (ix+DRV_GEOMETRY_PAD),a
        jr      startup_next_unit
startup_done:
        ld      a,1
        ld      (defect_mapping),a
        xor     a
        ld      (startup_active),a
        ret

;##############################################################################
; Scheduler
;##############################################################################

;==============================================================================
; run_next_unit
; Step to the next drive record (round robin) and run its state handler.
; The handler returns to main_loop.
;==============================================================================
run_next_unit:
        ld      ix,(current_record)
        ld      de,DRIVE_RECORD_SIZE
        add     ix,de
        ld      (current_record),ix
        ld      a,(ix+DRV_STATE)                ; 0ffh marks the end of the records
        xor     RECORDS_END
        jr      nz,record_selected
        ld      ix,drive_records                ; back to unit 0
        ld      (current_record),ix
record_selected:
        ld      a,(ix+DRV_STATE)
        cp      STATE_IDLE
        ret     z
        ld      a,0ffh
        ld      (last_unit),a
        ld      a,(ix+DRV_STATE)
        cp      STATE_COUNT
        jp      nc,reject_request
        ld      hl,state_table
        rlca
        ld      c,a
        ld      b,0
        add     hl,bc
        ld      a,(hl)
        inc     hl
        ld      h,(hl)
        ld      l,a
        jp      (hl)

;==============================================================================
; reject_request
; End the current command with "rejected": bad code, state or disk address.
;==============================================================================
reject_request:
        ld      b,END_REJECTED
        ld      c,0
        jp      finish_command
state_idle:
        ret

;==============================================================================
; state_new_command
; First attempt: use the strobe/offset selected by the host.
;==============================================================================
state_new_command:
        ld      a,(ix+DRV_SET_STROBE)
        ld      (ix+DRV_CUR_STROBE),a
dispatch_command:
        ld      hl,command_table
        ld      a,(ix+DRV_COMMAND)
        and     CMD_CODE_MASK
        cp      CMD_COUNT
        jp      nc,reject_request
        rlca
        ld      c,a
        ld      b,0
        add     hl,bc
        ld      a,(hl)
        inc     hl
        ld      h,(hl)
        ld      l,a
        jp      (hl)

;==============================================================================
; state_data_retry
; Repeat a read after a CRC error. After READ_RETRIES attempts switch to the next
; strobe/offset. When all settings have been tried, give up.
;==============================================================================
state_data_retry:
        ld      a,(ix+DRV_RETRIES)
        dec     a
        ld      (ix+DRV_RETRIES),a
        jp      nz,dispatch_command
        ld      (ix+DRV_RETRIES),READ_RETRIES
        ld      a,(ix+DRV_CUR_STROBE)
        call    next_strobe
        ld      (ix+DRV_CUR_STROBE),a
        cp      (ix+DRV_SET_STROBE)             ; all settings tried?
        jp      z,fail_data_final
        jp      dispatch_command
state_restore_retry:
        jp      dispatch_command

;##############################################################################
; Command handlers
; Entered from dispatch_command with IX = drive record.
; They end in finish_command or in one of the fail_* routines.
;##############################################################################

;==============================================================================
; cmd_format
; 05h Format: write and verify all patterns on the whole drive, build the defect
; table and write it to cylinder 0. All data on the drive is lost.
;==============================================================================
cmd_format:
        ld      a,(ix+DRV_UNIT)
        call    format_drive
        jp      nc,fail_timeout
        jr      z,format_done                   ; no drive fault, no timeout
        cp      FMT_DRIVE_FAULT
        jp      z,fail_drive_fault
        jp      fail_not_found
format_done:
        call    bump_request_cylinder
        xor     a
        or      b
        jp      z,cmd_rebuild_table             ; B = 0: good, otherwise too many defects
        ld      c,RESULT_BAD_DISK
        ld      b,END_ERROR
        jp      finish_command
cmd_11_invalid:
        jp      reject_request
cmd_10_invalid:
        jp      reject_request

;==============================================================================
; cmd_read_sector
; 01h Read Sector. Each pass reads one run of sectors that are contiguous on the
; disk (at most the rest of the track) into track_buffer and sends it to the
; host. Repeats until the word count is used up.
;==============================================================================
cmd_read_sector:
        ld      a,(ix+DRV_COUNT_LO)
        or      (ix+DRV_COUNT_HI)
        jp      z,cmd_null                      ; all words done
        call    check_disk_address
        jp      nc,reject_request
        ld      a,0
        ld      (read_error_flag),a             ; clear old CRC errors
        ld      a,(ix+DRV_ADDR_HI)
        out     (PORT_HOST_ADDR_HI),a
        call    plan_transfer
        call    select_and_seek                 ; seek, unless inhibited
        jp      nc,fail_timeout
        ld      e,(ix+DRV_ADDR_LO)              ; host address and word count for later,
        ld      d,(ix+DRV_ADDR_MID)
        ld      c,(ix+DRV_CHUNK_LO)
        ld      b,(ix+DRV_CHUNK_HI)
        xor     a
        rr      d                               ; DE / 2 = word address
        rr      e
        exx                                     ; kept in the alternate registers
        call    select_head_strobe              ; also applies the strobe/offset
        ld      a,(cur_sector)
        call    find_sector                     ; find the sector before the first one
        jp      nc,fail_timeout
        jr      z,read_sectors
        or      a
        jp      z,fail_drive_fault              ; A = 0: drive fault
        inc     a
        jp      z,fail_not_found                ; A = 0ffh: sector not found
        jp      fail_map_error
read_sectors:
        ld      hl,track_buffer / 2
        ld      c,(ix+DRV_CHUNK_LO)
        ld      b,(ix+DRV_CHUNK_HI)
        call    raw_word_count                  ; BC = words including headers and CRC
        push    bc
        call    read_disk
        pop     bc
        jp      nc,fail_timeout
        jp      nz,fail_drive_fault
        ld      a,(read_error_flag)
        or      a                               ; CRC error during the read?
        jp      nz,fail_data
        ld      a,b                             ; B = number of sectors
        ld      iy,track_buffer
        call    check_headers                   ; check the headers in the buffer
        jp      nc,fail_map_error               ; a header has the defect flag. Other header
                                                ; mismatches (CF = 1) are not acted on!
        exx                                     ; back to host address and word count
        ld      hl,(track_buffer + HEADER_SIZE) / 2 ; skip the first header
        call    send_to_host
        jp      nc,fail_timeout
        call    advance_request
        jp      nc,reject_request
        jp      nz,cmd_read_sector              ; more to transfer
        ld      a,(ix+DRV_UNIT)
        ld      (last_unit),a
        jp      cmd_null

;==============================================================================
; fail_data
; CRC error. Unless retries are inhibited, schedule the command again in state
; STATE_DATA_RETRY. Also used if the sector was not found during such a retry.
;==============================================================================
fail_data:
        ld      a,(ix+DRV_COMMAND)
        and     CMD_NO_RETRY
        jp      nz,fail_data_final
        ld      a,(ix+DRV_STATE)
        cp      STATE_DATA_RETRY
        jr      nz,schedule_data_retry
        ld      a,ERR_DATA
        ld      (ix+DRV_ERROR),a
        ret                                     ; keep the state, retry count is running
schedule_data_retry:
        ld      a,(pending_units)
        or      PENDING_RETRY
        ld      (pending_units),a
        ld      a,STATE_DATA_RETRY
        ld      (ix+DRV_STATE),a
        ld      a,READ_RETRIES
        ld      (ix+DRV_RETRIES),a
        ret
fail_data_final:
        ld      b,END_ERROR
        ld      c,ERR_DATA
        jp      finish_command
        ; Not referenced: fetches the host data only after selecting the head
        ld      a,(cur_head)
        call    select_head
        exx
        ld      hl,(track_buffer + HEADER_SIZE) / 2
        call    fetch_from_host
        jr      write_buffer

;==============================================================================
; cmd_write_sector
; 02h Write Sector. Fetches one run of sectors from the host, adds the headers
; and writes headers and data. Repeats until the word count is used up.
;==============================================================================
cmd_write_sector:
        ld      a,(ix+DRV_COUNT_LO)
        or      (ix+DRV_COUNT_HI)
        jp      z,cmd_null
        call    check_disk_address
        jp      nc,reject_request
        ld      a,(ix+DRV_WRITE_PROTECT)
        cp      3                               ; value for "protected"
        jp      nz,write_next_run
        ld      b,END_ERROR
        ld      c,ERR_WRITE_PROTECT
        jp      finish_command
write_next_run:
        call    plan_transfer
        call    select_and_seek
        jp      nc,fail_timeout
        ld      a,(ix+DRV_ADDR_HI)
        out     (PORT_HOST_ADDR_HI),a
        ld      hl,(track_buffer + HEADER_SIZE) / 2 ; leave room for the first header
        ld      e,(ix+DRV_ADDR_LO)
        ld      d,(ix+DRV_ADDR_MID)
        xor     a
        rr      d                               ; word address
        rr      e
        ld      c,(ix+DRV_CHUNK_LO)
        ld      b,(ix+DRV_CHUNK_HI)
        call    fetch_from_host                 ; host -> buffer
        ld      a,(cur_head)
        call    select_head
write_buffer:
        ld      iy,track_buffer
        ld      b,(ix+DRV_CHUNK_HI)
        ld      c,(ix+DRV_CHUNK_LO)
        xor     a
        or      c
        jr      z,write_sector_count
        inc     b                               ; round up to whole sectors
write_sector_count:
        ld      a,b
        call    build_headers
        ld      a,(cur_sector)
        call    find_sector                     ; find the sector before the first one
        jp      nc,fail_timeout
        jr      z,write_sectors
        or      a
        jp      z,fail_drive_fault
        inc     a
        jp      z,fail_not_found
        jp      fail_map_error
write_sectors:
        ld      hl,track_buffer / 2
        ld      c,(ix+DRV_CHUNK_LO)
        ld      b,(ix+DRV_CHUNK_HI)
        call    raw_word_count
        call    write_disk
        jp      nc,fail_timeout
        jp      nz,fail_drive_fault
        call    advance_request
        jp      nc,reject_request
        jp      nz,cmd_write_sector
        ld      a,(ix+DRV_UNIT)
        ld      (last_unit),a
        jp      cmd_null

;==============================================================================
; cmd_read_status
; 03h Read Detailed Status: send STATUS_WORDS words to the host.
;  bytes 0-3  drive status words 0-3 of the handbook; only the current cylinder
;             (words 2 and 3) is filled in
;  byte 4     operation error (ERR_*)
;  byte 5     media error (MEDIA_*)
; The error bytes are cleared afterwards, by finish_command with result 0.
;==============================================================================
cmd_read_status:
        ld      a,(ix+DRV_ADDR_HI)
        out     (PORT_HOST_ADDR_HI),a
        ld      a,0
        ld      (ix+DRV_STATUS),a
        ld      (ix+DRV_STATUS_1),a
        ld      (ix+DRV_STATUS_CYL_HI),a
        ld      (ix+DRV_STATUS_CYL_LO),a
        ld      a,(ix+DRV_UNIT)
        call    select_unit
        jr      nc,status_timeout
        call    collect_drive_status
        jr      c,status_ok
status_timeout:
        ld      b,ERR_TIMEOUT
        jr      send_status
        ; Not referenced
        ld      b,ERR_NOT_ONLINE
        jr      send_status
status_ok:
        ld      b,0
send_status:
        ld      a,b
        or      (ix+DRV_OP_ERROR)
        ld      (ix+DRV_OP_ERROR),a
        push    ix
        pop     hl
        ld      de,DRV_STATUS
        add     hl,de
        rr      h                               ; word address
        rr      l
        ld      e,(ix+DRV_ADDR_LO)
        ld      d,(ix+DRV_ADDR_MID)
        xor     a
        rr      d
        rr      e
        ld      bc,STATUS_WORDS
        call    send_to_host
        jp      cmd_null

;==============================================================================
; cmd_restore
; 04h Restore: move the heads to cylinder 0 and clear a drive fault.
;==============================================================================
cmd_restore:
        call    bump_request_cylinder
        xor     a
        ld      (ix+DRV_CUR_CYL_HI),a
        ld      (ix+DRV_CUR_CYL_LO),a
        ld      a,(ix+DRV_UNIT)
        call    select_unit
        jp      nc,fail_timeout
        call    restore_drive
        call    wait_restore
        jp      cmd_null

;##############################################################################
; End of a command
;##############################################################################

;==============================================================================
; cmd_null
; 00h Null. Also the common successful end of all commands: reports "recovered" if
; the command needed a retry.
;==============================================================================
cmd_null:
        ld      a,(ix+DRV_STATE)
        cp      STATE_RESTORE_RETRY
        jr      z,recovered
        cp      STATE_DATA_RETRY
        jr      nz,completed
recovered:
        ld      b,END_RECOVERED
        ld      c,(ix+DRV_ERROR)
        jp      finish_command
completed:
        ld      b,0
        ld      c,0

;==============================================================================
; finish_command
; Free the drive record, save the error bytes, interrupt the host if requested and
; set the C/S register.
; In:   B = ending status (END_*), C = error (ERR_* or RESULT_*)
;==============================================================================
finish_command:
        ld      a,STATE_IDLE
        ld      (ix+DRV_STATE),a
        ld      d,(ix+DRV_UNIT)
        ld      e,d
        inc     d
        ld      a,1                             ; build the pending bit of the unit
shift_pending_bit:
        dec     d
        jr      z,clear_pending_bit
        add     a,a
        jr      shift_pending_bit
clear_pending_bit:
        cpl
        ld      d,a
        ld      a,(pending_units)
        and     d
        and     0fh                             ; drops PENDING_RETRY as well
        ld      (pending_units),a
        ld      a,(startup_active)
        or      a
        ret     nz                              ; during startup: no status, no interrupt
        call    store_media_error
        jr      z,check_interrupt               ; media error, already stored
        ld      (ix+DRV_OP_ERROR),c
        xor     a
        ld      (ix+DRV_MEDIA_ERROR),a
check_interrupt:
        ld      a,(ix+DRV_COMMAND)
        and     CMD_INTERRUPT
        jr      z,set_status

;==============================================================================
; interrupt_host
; Send the interrupt identifier (unit << 4 | ending status) to the host.
; In:   E = unit, B = ending status, C = error, IX = drive record
;==============================================================================
interrupt_host:
        in      a,(PORT_PIOB_DATA)
        and     PIOB_INT_PENDING
        jr      nz,interrupt_host               ; wait until the last interrupt is taken
        ld      a,e
        add     a,a                             ; unit << 4
        add     a,a
        add     a,a
        add     a,a
        or      b
        ld      b,a
        out     (PORT_INT_STATUS),a             ; writing the status requests the interrupt
        in      a,(PORT_PIOB_DATA)
        and     PIOB_INT_PENDING
        jr      nz,set_status                   ; request is visible
        call    start_timeout
        ; Not visible yet: repeat until it is, or until the timeout expires
repeat_request:
        ld      a,b
        out     (PORT_INT_STATUS),a
        in      a,(PORT_PIOB_DATA)
        and     PIOB_INT_PENDING
        jr      nz,request_done
        ld      a,(timeout_flag)
        or      a
        jr      z,repeat_request
        ld      a,ERR_TIMEOUT
        or      (ix+DRV_OP_ERROR)
        ld      c,a
        ld      (ix+DRV_OP_ERROR),a
request_done:
        call    stop_timeout
set_status:
        xor     a
        or      c
        jr      z,set_status_done               ; no error: CS_ERROR stays 0
        ld      a,CS_ERROR
set_status_done:
        or      CS_COMMAND_ENDED
        ld      c,a
        ld      a,b
        and     0fh
        cp      END_REJECTED
        ld      a,c
        jr      z,set_status_rejected
        or      CS_ACCEPTED
        out     (PORT_HOST_CS),a
        ret
set_status_rejected:
        or      CS_REJECTED
        out     (PORT_HOST_CS),a
        ret

;==============================================================================
; store_media_error
; Convert an internal result code to the media error byte.
; In:   C = result
; Out:  ZF = 1  it was one of the RESULT_* codes, both error bytes are set
;      ZF = 0  ordinary ERR_* value, nothing stored
;==============================================================================
store_media_error:
        ld      a,c
        cp      RESULT_MAP_ERROR
        jr      z,store_map_error
        cp      RESULT_NO_DEFECT_TABLE
        jr      z,store_no_table
        cp      RESULT_BAD_DISK
        ret     nz
        ld      a,MEDIA_BAD_DISK
        ld      (ix+DRV_MEDIA_ERROR),a
        jr      media_error_stored
store_map_error:
        ld      a,MEDIA_MAP_ERROR
        ld      (ix+DRV_MEDIA_ERROR),a
        jr      media_error_stored
store_no_table:
        ld      a,MEDIA_NO_DEFECT_TABLE
        ld      (ix+DRV_MEDIA_ERROR),a
media_error_stored:
        xor     a
        ld      (ix+DRV_OP_ERROR),a
        ret

;##############################################################################
; Error exits of the command handlers
;##############################################################################
fail_timeout:
        ld      c,ERR_TIMEOUT
        jp      fail_with_restore
fail_drive_fault:
        ld      c,ERR_DRIVE_FAULT
        jp      fail_with_restore
        ; Not referenced
        ld      c,ERR_NOT_ONLINE
        jp      fail_with_restore

;==============================================================================
; fail_not_found
; Sector not found. During a data retry this counts as another failed attempt.
;==============================================================================
fail_not_found:
        ld      a,(ix+DRV_STATE)
        cp      STATE_DATA_RETRY
        jp      z,fail_data
        ld      c,ERR_POSITION
        jp      fail_with_restore

;==============================================================================
; fail_map_error
; A defective sector was found where a good one was expected, so the defect table in
; RAM does not match the disk. Read the table again. The command fails anyway.
;==============================================================================
fail_map_error:
        ld      a,(ix+DRV_UNIT)
        call    select_unit
        jp      nc,fail_timeout
        call    load_defect_table
        jp      nc,fail_timeout
        jr      nz,map_table_unreadable
        call    use_defect_table                ; table read
        ld      c,RESULT_MAP_ERROR
        jp      fail_with_restore
map_table_unreadable:
        cp      FMT_DRIVE_FAULT
        jp      z,fail_drive_fault
        cp      FMT_SECTOR_NOT_FOUND
        jp      z,fail_not_found
        ld      b,END_ERROR
        ld      c,RESULT_MAP_ERROR
        jp      finish_command

;==============================================================================
; fail_with_restore
; Common error exit. Restores the drive and schedules the command once more in
; state STATE_RESTORE_RETRY. Fails for good if retries are inhibited or if this
; already was the second try.
; In:   C = error
;==============================================================================
fail_with_restore:
        ld      b,END_ERROR
        ld      (ix+DRV_ERROR),c
        ld      a,(ix+DRV_COMMAND)
        and     CMD_NO_RETRY
        jp      nz,finish_command
        ld      a,(ix+DRV_STATE)
        cp      STATE_RESTORE_RETRY
        jp      z,finish_command
        ld      (ix+DRV_SAVED_STATE),a
        ld      a,STATE_RESTORE_RETRY
        ld      (ix+DRV_STATE),a
        ld      a,(ix+DRV_UNIT)
        call    select_unit
        jp      nc,fail_timeout
        call    restore_drive
        call    wait_restore
        xor     a
        ld      (ix+DRV_CUR_CYL_HI),a           ; heads are at cylinder 0
        ld      (ix+DRV_CUR_CYL_LO),a
        ld      a,(pending_units)
        or      PENDING_RETRY
        ld      (pending_units),a
        ld      a,(ix+DRV_SAVED_STATE)
        cp      STATE_DATA_RETRY
        ret     nz
        ld      (ix+DRV_STATE),a                ; a data retry sequence continues
        ret

;##############################################################################
; Seek, setup and diagnostic commands
;##############################################################################

;==============================================================================
; cmd_seek
; 06h Seek: position the heads on the requested cylinder.
;==============================================================================
cmd_seek:
        call    check_cylinder
        jp      nc,reject_request
        ld      a,(ix+DRV_UNIT)
        call    select_unit
        jp      nc,fail_timeout
        call    seek_to_request
        jp      nc,fail_timeout
        jp      cmd_null

;==============================================================================
; select_and_seek
; Select the unit of the request and seek, unless the host inhibits the seek.
; Out:  CF = 0  timeout
;==============================================================================
select_and_seek:
        ld      a,(ix+DRV_UNIT)
        call    select_unit
        ret     nc
        ld      a,(ix+DRV_COMMAND)
        and     CMD_NO_SEEK
        xor     CMD_NO_SEEK
        scf
        ret     z                               ; no seek wanted

;==============================================================================
; seek_to_request
; Load the disk address of the request, apply the defect mapping and seek.
; Out:  CF = 0  timeout
;==============================================================================
seek_to_request:
        ld      l,(ix+DRV_CYL_LO)
        ld      h,(ix+DRV_CYL_HI)
        ld      (logical_cylinder),hl           ; without defect mapping
        ld      (cur_cylinder),hl               ; becomes the physical address
        ld      a,(ix+DRV_HEAD)
        ld      (logical_head),a
        ld      (cur_head),a
        ld      a,(ix+DRV_SECTOR)
        ld      (logical_sector),a
        ld      (cur_sector),a
        call    map_defects                     ; logical -> physical
        ld      hl,(cur_cylinder)

;==============================================================================
; seek_to_cylinder
; Move the heads to cylinder HL.
; In:   HL = physical cylinder
; Out:  CF = 0  timeout
;==============================================================================
seek_to_cylinder:
        ex      de,hl                           ; DE = target, HL = current
        ld      h,(ix+DRV_CUR_CYL_HI)
        ld      l,(ix+DRV_CUR_CYL_LO)
        xor     a
        sbc     hl,de                           ; HL = steps to go outward
        jr      nc,seek_distance
        push    de                              ; target is higher:
        ex      de,hl
        ld      d,(ix+DRV_CUR_CYL_HI)
        ld      e,(ix+DRV_CUR_CYL_LO)
        xor     a
        inc     a                               ; A = 1, direction inward
        sbc     hl,de                           ; HL = target - current
        pop     de
seek_distance:
        ld      b,a
        ld      a,h
        or      l
        ld      a,b
        jr      z,seek_done                     ; already there
        ld      (ix+DRV_CUR_CYL_HI),d           ; the new position is stored in advance
        ld      (ix+DRV_CUR_CYL_LO),e
        call    step_heads
        ret     nc
seek_done:
        xor     a
        scf
        ret

;==============================================================================
; cmd_set_strobe
; 07h Set Strobe/Offset: value for the first read attempt, taken from the head
; register. 20h and 40h are the settings that the firmware itself uses.
;==============================================================================
cmd_set_strobe:
        ld      a,(ix+DRV_HEAD)
        ld      (ix+DRV_SET_STROBE),a
        jp      cmd_null
cmd_08_invalid:
        jp      reject_request
cmd_09_invalid:
        jp      reject_request
cmd_0a_invalid:
        jp      reject_request

;==============================================================================
; cmd_format_read
; 0bh Format Read: read one raw sector (SECTOR_RAW_WORDS words) including header and
; CRC words. Reads by sector position, not by searching the header.
;==============================================================================
cmd_format_read:
        call    check_disk_address
        jp      nc,reject_request
        ld      a,0
        ld      (read_error_flag),a
        call    select_and_seek
        jp      nc,fail_timeout
        ld      a,(ix+DRV_ADDR_HI)
        out     (PORT_HOST_ADDR_HI),a
        call    wait_ready
        jp      nc,fail_timeout
        call    select_head_strobe
        ld      a,(cur_sector)                  ; wait for the sector position
        call    wait_for_sector
        jp      nz,fail_not_found
        ld      hl,track_buffer / 2
        ld      bc,SECTOR_RAW_WORDS
        call    read_disk
        jp      nc,fail_timeout
        jp      nz,fail_drive_fault
        ld      hl,track_buffer + HEADER_SIZE + SECTOR_DATA_SIZE - 8
        ld      de,track_buffer + SECTOR_RAW_SIZE
        ld      bc,10
        ldir                                    ; copies the last 10 bytes behind the sector;
                                                ; purpose unknown, the host never gets them
        ld      hl,track_buffer / 2
        ld      e,(ix+DRV_ADDR_LO)
        ld      d,(ix+DRV_ADDR_MID)
        ld      bc,SECTOR_RAW_WORDS
        xor     a
        rr      d
        rr      e
        call    send_to_host
        jp      nc,fail_timeout
        jp      cmd_null

;==============================================================================
; cmd_format_write
; 17h Format Write (name from SADIE, not in the handbook): rewrite one sector,
; addressed physically, with the defect flag set or cleared. Bit 7 of the sector
; register selects the flag. The data is read first and written back.
;==============================================================================
cmd_format_write:
        ld      a,(ix+DRV_SECTOR)
        ld      (scratch_count),a
        and     SECTOR_MASK
        ld      (ix+DRV_SECTOR),a
        ld      (cur_sector),a
        call    check_disk_address
        jp      nc,reject_request
        xor     a
        ld      (header_defect_flag),a
        ld      h,(ix+DRV_CYL_HI)
        ld      l,(ix+DRV_CYL_LO)               ; header is built from cur_cylinder
        ld      (cur_cylinder),hl
        call    seek_to_cylinder                ; physical: no defect mapping
        jp      nc,fail_timeout
        call    wait_ready
        jp      nc,fail_timeout
        ld      a,(ix+DRV_HEAD)
        ld      (cur_head),a
        call    select_head
        ld      a,(cur_sector)
        call    wait_for_sector                 ; wait for the sector position
        jp      nz,fail_not_found
        ld      hl,track_buffer / 2
        ld      bc,SECTOR_RAW_WORDS             ; CRC errors are ignored on purpose
        call    read_disk
        jp      nc,fail_timeout
        jp      nz,fail_drive_fault
        ld      a,(scratch_count)
        bit     SECTOR_DEFECT_BIT,a
        jr      z,rewrite_sector
        ld      a,0ffh                          ; mark as defective
        ld      (header_defect_flag),a
rewrite_sector:
        ld      iy,track_buffer
        ld      a,1
        call    build_headers
        xor     a
        ld      (header_defect_flag),a
        ld      a,(cur_sector)
        call    wait_for_sector
        jp      nz,fail_not_found
        ld      hl,track_buffer / 2
        ld      bc,SECTOR_RAW_WORDS
        call    write_disk
        jp      nc,fail_timeout
        jp      nz,fail_drive_fault
        jp      cmd_null

;==============================================================================
; cmd_set_int_address
; 0ch Set Interrupt Address: low byte of the interrupt identifier, taken from the
; sector register.
;==============================================================================
cmd_set_int_address:
        ld      a,(ix+DRV_SECTOR)
        out     (PORT_INT_VECTOR),a
        jp      cmd_null
cmd_0d_invalid:
        jp      reject_request

;==============================================================================
; ram_test
; Test the RAM with AAh and then with 55h. Uses no RAM itself.
; If it fails, report a self test error to the host forever.
; In:   HL = address to continue at
;==============================================================================
ram_test:
        exx                                     ; save the return address
        di
        ld      a,1                             ; one more pass after the first
        ex      af,af'
        ld      a,(pattern_aa)
ram_test_pass:
        ld      hl,ram_start
        ld      (hl),a
        ld      de,ram_start + 1
        ld      bc,RAM_TEST_SIZE - 1
        ldir
        ld      hl,ram_start
        ld      bc,RAM_TEST_SIZE
ram_test_compare:
        cp      (hl)
        jr      nz,ram_test_failed
        inc     hl
        dec     bc
        ld      e,a
        ld      a,b
        or      c
        ld      a,e
        jr      nz,ram_test_compare
        ex      af,af'
        dec     a
        jr      nz,ram_test_passed
        ex      af,af'
        ld      a,(pattern_55)                  ; second pass
        jr      ram_test_pass
ram_test_failed:
        ld      a,CS_SELF_TEST_ERROR
        out     (PORT_HOST_CS),a
        jr      ram_test_failed
ram_test_passed:
        ei
        exx
        jp      (hl)

;==============================================================================
; cmd_ce_mode
; 0fh Enter CE (customer engineer) mode: switch defect mapping off, addresses are
; physical from now on. Applies to all units.
;==============================================================================
cmd_ce_mode:
        xor     a
        ld      (defect_mapping),a              ; off
        ld      h,(ix+DRV_CUR_CYL_HI)
        ld      l,(ix+DRV_CUR_CYL_LO)
        ld      (ix+DRV_CYL_HI),h
        ld      (ix+DRV_CYL_LO),l               ; result is not used
        jp      cmd_null

;==============================================================================
; cmd_exit_ce_mode
; 14h Leave CE mode: switch defect mapping on again.
;==============================================================================
cmd_exit_ce_mode:
        ld      a,1
        ld      (defect_mapping),a
        call    bump_request_cylinder
        jp      cmd_null

;==============================================================================
; next_strobe
; Find the strobe/offset that follows the given one.
; In:   A = current value
; Out:  A = next value, back to the first one at the end of the table
;==============================================================================
next_strobe:
        ld      hl,strobe_table
        ld      b,a
next_strobe_search:
        ld      a,(hl)
        inc     hl
        cp      b
        jp      z,next_strobe_found
        xor     0ffh                            ; end of table?
        jp      nz,next_strobe_search
        scf                                     ; unknown value: CF = 0
        ccf
        ret
next_strobe_found:
        ld      a,(hl)
        cp      0ffh
        scf
        ret     nz
        ld      a,(strobe_table)                ; wrap around
        ret

;==============================================================================
; cmd_read_defect_table
; 12h Read Defect Table: load defect table and geometry from cylinder 0.
;==============================================================================
cmd_read_defect_table:
        ld      a,(ix+DRV_UNIT)
        call    select_unit
        jp      nc,fail_timeout
        call    load_defect_table
        jp      nc,fail_timeout
        jr      nz,read_table_failed
        ld      a,(ix+DRV_UNIT)
        call    use_defect_table
        call    bump_request_cylinder
        ld      c,0                             ; no errors
        ld      b,0
        jp      finish_command
read_table_failed:
        cp      FMT_DRIVE_FAULT
        jp      z,fail_drive_fault
        cp      FMT_SECTOR_NOT_FOUND
        jp      z,fail_not_found
        ld      c,RESULT_NO_DEFECT_TABLE
        jp      fail_with_restore

;==============================================================================
; cmd_rebuild_table
; 13h Rebuild Defect Table: read every track from cylinder 1 on, collect the sectors
; with the defect flag and write a new table to cylinder 0. Format ends here too.
;
; The table does not hold the physical addresses of the defects. An entry is the
; logical address (counted from cylinder 1) from which on one more sector has to
; be skipped; map_defects relies on that.
;==============================================================================
cmd_rebuild_table:
        ld      a,(ix+DRV_UNIT)
        call    select_unit
        jp      nc,fail_timeout
        call    set_default_geometry
        call    clear_defect_list
        xor     a
        ld      (defect_count),a
        ld      hl,0
        ld      (logical_cylinder),hl
        inc     hl
        ld      (cur_cylinder),hl               ; physical: start at cylinder 1
        ld      a,(ix+DRV_HEADS)                ; logical address = one sector before the start
                                                ; of cylinder 1
        dec     a
        ld      (logical_head),a
        ld      a,(ix+DRV_SECTORS)
        dec     a
        ld      (logical_sector),a
        ld      hl,(cur_cylinder)
rebuild_cylinder:
        ld      d,(ix+DRV_PHYS_CYLS_HI)
        ld      e,(ix+DRV_PHYS_CYLS_LO)
        xor     a
        sbc     hl,de
        jp      z,rebuild_done                  ; all physical cylinders done
        xor     a
        ld      (cur_sector),a
        ld      (cur_head),a
        ld      hl,(cur_cylinder)
        call    seek_to_cylinder
        jp      nc,fail_timeout
        call    wait_ready
        jp      nc,fail_timeout
        ld      a,(cur_head)                    ; start with head 0
rebuild_track:
        call    select_head
        ld      a,(ix+DRV_SECTORS)
        ld      hl,0
        ld      bc,SECTOR_RAW_WORDS             ; words of the whole track
rebuild_track_size:
        add     hl,bc
        dec     a
        jr      nz,rebuild_track_size
        push    hl
        xor     a
        ld      (read_error_flag),a             ; the CRC error flag is never checked here
        ld      a,(cur_sector)
        call    wait_for_sector
        pop     bc
        jp      nz,fail_not_found
        ld      hl,track_buffer / 2
        call    read_disk                       ; read the track from sector 0 on
        jp      nc,fail_timeout
        jp      nz,fail_drive_fault
        call    collect_defects                 ; collect the flagged sectors
        ld      c,RESULT_BAD_DISK               ; table is full
        jp      nc,fail_with_restore
        ld      a,(cur_head)
        inc     a
        ld      (cur_head),a
        cp      (ix+DRV_HEADS)
        jr      nz,rebuild_track
        ld      hl,(cur_cylinder)
        inc     hl
        ld      (cur_cylinder),hl
        jr      rebuild_cylinder
        ; End mark: an entry behind the last cylinder
rebuild_done:
        ld      h,(ix+DRV_PHYS_CYLS_HI)
        ld      l,(ix+DRV_PHYS_CYLS_LO)
        ld      (logical_cylinder),hl
        xor     a
        ld      (logical_head),a
        dec     a                               ; 0ffh: head 0, sector 0 after the increment
        ld      (logical_sector),a
        call    append_skip_entry
        ld      a,(ix+DRV_UNIT)
        call    write_defect_table              ; write it to cylinder 0
        jp      nc,fail_timeout
        jp      z,cmd_null
        cp      FMT_DRIVE_FAULT
        jp      z,fail_drive_fault
        jp      fail_not_found

;==============================================================================
; cmd_read_firmware_id
; 15h Read Firmware ID (name from SADIE, not in the handbook): returns
; FIRMWARE_ID_WORDS words: firmware_id and the length of the Read Extended ID
; reply in words.
;==============================================================================
cmd_read_firmware_id:
        ld      a,(ix+DRV_ADDR_HI)
        out     (PORT_HOST_ADDR_HI),a
        ld      hl,track_buffer
        ld      a,(firmware_id)
        ld      (hl),a
        inc     hl
        ld      a,(firmware_id + 1)
        ld      (hl),a
        inc     hl
        ld      de,GEOMETRY_WORDS * 2
        xor     a
        rr      d
        rr      e
        ld      (hl),d
        inc     hl
        ld      (hl),e
        ld      hl,track_buffer / 2
        ld      e,(ix+DRV_ADDR_LO)
        ld      d,(ix+DRV_ADDR_MID)
        xor     a
        rr      d
        rr      e
        ld      bc,FIRMWARE_ID_WORDS
        call    send_to_host
        jp      cmd_null

;==============================================================================
; cmd_read_extended_id
; 16h Read Extended ID (name from SADIE, not in the handbook): the drive
; geometry. Returns 6 bytes for each unit: logical cylinders
; (2 bytes), heads, sectors per track, physical cylinders (2 bytes). A missing
; drive returns zeros. The CPU boot firmware and the ZEUS driver use this command.
;==============================================================================
cmd_read_extended_id:
        ld      a,(ix+DRV_ADDR_HI)
        out     (PORT_HOST_ADDR_HI),a
        push    ix
        ld      ix,drive_records
        ld      bc,DRIVE_RECORD_SIZE
        ld      hl,track_buffer
        ld      a,UNIT_COUNT
geometry_unit:
        ld      e,(ix+DRV_LOG_CYLS_HI)
        ld      (hl),e
        inc     hl
        ld      e,(ix+DRV_LOG_CYLS_LO)
        ld      (hl),e
        inc     hl
        ld      e,(ix+DRV_HEADS)
        ld      (hl),e
        inc     hl
        ld      e,(ix+DRV_SECTORS)
        ld      (hl),e
        inc     hl
        ld      e,(ix+DRV_PHYS_CYLS_HI)
        ld      (hl),e
        inc     hl
        ld      e,(ix+DRV_PHYS_CYLS_LO)
        ld      (hl),e
        inc     hl
        add     ix,bc
        dec     a
        jr      nz,geometry_unit
        pop     ix
        ld      hl,track_buffer / 2
        ld      e,(ix+DRV_ADDR_LO)
        ld      d,(ix+DRV_ADDR_MID)
        xor     a
        rr      d
        rr      e
        ld      bc,GEOMETRY_WORDS * 2           ; bytes
        xor     a
        rr      b
        rr      c
        call    send_to_host
        jp      cmd_null

;##############################################################################
; Tables
;##############################################################################

;------------------------------------------------------------------------------
; Strobe/offset values tried one after another on read errors, 0ffh = end
;------------------------------------------------------------------------------
strobe_table:
        db      00h, 20h, 40h, 0FFh

; Handlers for the state byte of a drive record. STATE_COUNT allows a fifth
; state, which would run into command_table; it is never set.
state_table:
        dw      state_idle              ; STATE_IDLE
        dw      state_new_command       ; STATE_NEW
        dw      state_data_retry        ; STATE_DATA_RETRY
        dw      state_restore_retry     ; STATE_RESTORE_RETRY

; Handlers for the host commands, bits 0-4 of the command byte
command_table:
        dw      cmd_null                ; 00h Null
        dw      cmd_read_sector         ; 01h Read Sector
        dw      cmd_write_sector        ; 02h Write Sector
        dw      cmd_read_status         ; 03h Read Detailed Status
        dw      cmd_restore             ; 04h Restore
        dw      cmd_format              ; 05h Format
        dw      cmd_seek                ; 06h Seek
        dw      cmd_set_strobe          ; 07h Set Strobe/Offset
        dw      cmd_08_invalid          ; 08h Set Write Protect in SADIE
        dw      cmd_09_invalid          ; 09h Remove Write Protect in SADIE
        dw      cmd_0a_invalid
        dw      cmd_format_read         ; 0bh Format Read
        dw      cmd_set_int_address     ; 0ch Set Interrupt Address
        dw      cmd_0d_invalid
        dw      ram_test                ; 0eh Self Test (caught in fetch_command)
        dw      cmd_ce_mode             ; 0fh Enter CE mode
        dw      cmd_10_invalid          ; 10h Format Verify in SADIE
        dw      cmd_11_invalid          ; 11h Unit Format Verify in SADIE
        dw      cmd_read_defect_table   ; 12h Read Defect Table
        dw      cmd_rebuild_table       ; 13h Rebuild Defect Table
        dw      cmd_exit_ce_mode        ; 14h Exit CE mode
        dw      cmd_read_firmware_id    ; 15h Read Firmware ID
        dw      cmd_read_extended_id    ; 16h Read Extended ID
        dw      cmd_format_write        ; 17h Format Write

; Test patterns written by the Format command, PATTERN_SIZE bytes each
format_patterns:
        db      000h, 000h, 000h
pattern_ones:
        db      0FFh, 0FFh, 0FFh
pattern_aa:
        db      0AAh, 0AAh, 0AAh
pattern_55:
        db      055h, 055h, 055h
        db      06Dh, 0B6h, 0DBh        ; "worst case" pattern B6DB6D
        db      0B6h, 0DBh, 06Dh
        db      0DBh, 06Dh, 0B6h
        db      06Dh, 0B6h, 0DBh

;##############################################################################
; Format
; Routines from here on return CF = 0 on a timeout and CF = 1, ZF = 0, A = FMT_*
; on other errors, unless their header says otherwise.
;##############################################################################

;==============================================================================
; format_drive
; Format all physical cylinders. On each cylinder every pattern is written to all
; tracks and verified. Bad sectors are collected in the defect list and finally
; get headers with the defect flag.
; Out:  ZF = 1  B = 0 good, B = 1 too many defects or cylinder 0 is bad
;==============================================================================
format_drive:
        call    select_unit
        ret     nc
        call    restore_drive
        call    wait_restore
        xor     a
        ld      (ix+DRV_CUR_CYL_HI),a
        ld      (ix+DRV_CUR_CYL_LO),a
        call    set_default_geometry
        call    clear_defect_list
        xor     a
        ld      (cur_sector),a
        ld      (cur_head),a
        ld      (defect_count),a
        ld      (header_defect_flag),a
        ld      hl,0
        ld      (cur_cylinder),hl               ; start with cylinder 0
format_cylinder:
        ld      d,(ix+DRV_PHYS_CYLS_HI)
        ld      e,(ix+DRV_PHYS_CYLS_LO)
        xor     a
        sbc     hl,de
        jr      z,format_mark_defects           ; all physical cylinders done
        ld      hl,(cur_cylinder)
        call    seek_to_cylinder
        ret     nc
        call    wait_ready
        ret     nc
        ld      iy,format_patterns
        ld      a,PATTERN_COUNT
        ld      (scratch_count),a
format_pattern:
        ld      (pattern_ptr),iy
        call    write_pattern_cylinder
        ret     nc
        ret     nz
        call    verify_pattern_cylinder
        ret     nc
        jr      nz,format_failed
        ld      iy,(pattern_ptr)
        ld      bc,PATTERN_SIZE
        add     iy,bc
        ld      a,(scratch_count)
        dec     a
        ld      (scratch_count),a
        jr      nz,format_pattern
        ld      hl,(cur_cylinder)
        inc     hl
        ld      (cur_cylinder),hl
        jp      format_cylinder
format_failed:
        cp      FMT_BAD_DISK
        jr      z,format_bad_disk
        scf
        ret
format_bad_disk:
        call    write_defect_table              ; save the list as far as it goes
        ld      b,1
        xor     a
        scf
        ret
format_mark_defects:
        call    mark_defective_sectors
        ld      bc,0                            ; flags of the call are kept
        ret

;==============================================================================
; write_defect_table
; Write defect list and geometry of the current unit to sector 0 of every track on
; cylinder 0.
; Out:  A = 0, ZF = 1 if all copies were written
;==============================================================================
write_defect_table:
        xor     a
        ld      (cur_sector),a
        ld      (cur_head),a
        ld      hl,0
        ld      (cur_cylinder),hl
        ld      (logical_cylinder),hl
        call    seek_to_cylinder
        ret     nc
        call    wait_ready
        ret     nc
        ld      iy,format_patterns              ; zeros
        ld      hl,track_buffer                 ; build one empty sector
        ld      a,1
        call    build_sectors
        ; Find the defect list of this unit
        ld      hl,defect_lists
        ld      bc,DEFECT_LIST_SIZE
        ld      a,(ix+DRV_UNIT)
        inc     a
write_table_find_list:
        dec     a
        jr      z,write_table_fill
        add     hl,bc
        jr      write_table_find_list
write_table_fill:
        ld      de,track_buffer + HEADER_SIZE   ; the list goes to the start of the data field
        ldir
        ld      bc,DRV_GEOMETRY                 ; the geometry to its end
        push    ix
        pop     hl
        add     hl,bc
        ld      bc,GEOMETRY_SIZE
        ld      de,table_geometry
        ldir
        xor     a                               ; head 0, header is already built
        jr      write_table_copy
write_table_next_head:
        ld      a,(cur_head)
        inc     a
        ld      (cur_head),a
        cp      (ix+DRV_HEADS)
        jr      nc,write_table_done             ; all heads done
        ld      iy,track_buffer
        ld      a,1
        call    build_headers                   ; new header for this head
        ld      a,(cur_head)
write_table_copy:
        call    select_head
        ld      a,(cur_sector)
        call    wait_for_sector
        ld      a,FMT_SECTOR_NOT_FOUND          ; ld does not change the flags
        scf
        ret     nz
        ld      hl,track_buffer / 2
        ld      bc,SECTOR_RAW_WORDS
        call    write_disk
        ret     nc
        ld      a,FMT_DRIVE_FAULT
        ret     nz
        jr      write_table_next_head
write_table_done:
        xor     a
        scf
        ret

;==============================================================================
; load_defect_table
; Read the defect table sector from cylinder 0 into track_buffer. Tries the copy of
; each head until one has no CRC error.
; Out:  A = 0, ZF = 1 if a good copy is in the buffer
;==============================================================================
load_defect_table:
        xor     a
        ld      (cur_head),a
        ld      (cur_sector),a
        ld      hl,0
        ld      (cur_cylinder),hl
        ld      (logical_cylinder),hl
        call    seek_to_cylinder
        ret     nc
        call    wait_ready
        ret     nc
        xor     a
        jr      load_table_copy
load_table_next_head:
        ld      a,(cur_head)
        inc     a
        ld      (cur_head),a
        cp      (ix+DRV_HEADS)
        jr      c,load_table_copy
        ld      a,FMT_TABLE_UNREADABLE          ; no good copy
        or      a
        scf
        ret
load_table_copy:
        call    select_head
        xor     a
        ld      (read_error_flag),a
        ld      a,(cur_sector)
        call    wait_for_sector
        ld      a,FMT_SECTOR_NOT_FOUND
        scf
        ret     nz
        ld      hl,track_buffer / 2
        ld      bc,SECTOR_RAW_WORDS
        call    read_disk
        ret     nc
        ld      a,FMT_DRIVE_FAULT
        ret     nz
        ld      a,(read_error_flag)
        or      a
        jr      nz,load_table_next_head         ; CRC error, try the next copy
        xor     a
        scf
        ret

;==============================================================================
; use_defect_table
; Take defect list and geometry from track_buffer and enable the defect mapping.
; The geometry comes unchecked from the disk.
; In:   A = unit
;==============================================================================
use_defect_table:
        ld      hl,defect_lists
        ld      bc,DEFECT_LIST_SIZE
        inc     a
use_table_find_list:
        dec     a
        jr      z,use_table_copy
        add     hl,bc
        jr      use_table_find_list
use_table_copy:
        ld      a,1
        ld      (defect_mapping),a
        ld      de,track_buffer + HEADER_SIZE
        ex      de,hl
        ldir
        ld      bc,DRV_GEOMETRY
        push    ix
        pop     hl
        add     hl,bc
        ld      bc,GEOMETRY_SIZE
        ex      de,hl
        ld      hl,table_geometry
        ldir
        ret

;##############################################################################
; Defect list
;##############################################################################

;==============================================================================
; clear_defect_list
; Fill the defect list of the current unit with zeros and set defect_ptr and
; defect_list_start to its start.
;==============================================================================
clear_defect_list:
        ld      hl,defect_lists
        ld      bc,DEFECT_LIST_SIZE
        ld      a,(ix+DRV_UNIT)
        inc     a
clear_find_list:
        dec     a
        jr      z,clear_list_found
        add     hl,bc
        jr      clear_find_list
clear_list_found:
        ld      (defect_ptr),hl
        ld      (defect_list_start),hl
        ex      de,hl
        ld      hl,format_patterns + 1          ; a zero byte, repeated for every entry
        ld      bc,DEFECT_LIST_SIZE
clear_list_loop:
        dec     hl                              ; keep the source where it is
        ldi
        jp      pe,clear_list_loop              ; PE = 1 while BC is not 0
        ret

;==============================================================================
; append_skip_entry
; Append the logical address that follows logical_cylinder/head/sector to the
; defect list. The logical address itself is not changed.
;==============================================================================
append_skip_entry:
        ld      de,(defect_ptr)
        ld      hl,(logical_cylinder)
        ld      a,(logical_head)
        ld      c,a
        ld      a,(logical_sector)
        inc     a
        cp      (ix+DRV_SECTORS)
        jr      nz,append_entry_pack            ; next sector is on the same track
        ld      a,c
        inc     a
        cp      (ix+DRV_HEADS)
        ld      c,a
        ld      a,0
        jr      nz,append_entry_pack
        ld      c,0                             ; head 0 of the next cylinder
        inc     hl
append_entry_pack:
        sla     c                               ; head << 5 | sector
        sla     c
        sla     c
        sla     c
        sla     c
        or      c
        ld      c,a
        ld      a,h
        ld      (de),a
        inc     de
        ld      a,l
        ld      (de),a
        inc     de
        ld      a,c
        ld      (de),a
        inc     de
        ld      (defect_ptr),de
        ret

;==============================================================================
; append_defect
; Append the current physical address to the defect list unless it is already
; there. Used while formatting; the list is in physical addresses then.
; Out:  CF = 0  the list is full (bad disk)
;==============================================================================
append_defect:
        ld      de,(defect_list_start)
        ld      a,(cur_head)
        sla     a                               ; head << 5
        sla     a
        sla     a
        sla     a
        sla     a
        ld      b,a
        ld      a,(cur_sector)
        or      b
        ld      (packed_head_sector),a
append_search:
        ld      a,(de)
        ld      h,a
        inc     de
        ld      a,(de)
        ld      l,a
        inc     de
        or      h                               ; cylinder 0 can only be the end mark
        jr      nz,append_compare
        ld      a,(de)
        or      h
        jr      z,append_at_end
append_compare:
        ld      bc,(cur_cylinder)
        xor     a
        sbc     hl,bc
        jr      nz,append_search_next
        ld      a,(de)
        ld      c,a
        ld      a,(packed_head_sector)
        cp      c
        scf
        ret     z                               ; already in the list
append_search_next:
        inc     de
        jr      append_search
append_at_end:
        ld      de,(defect_ptr)
        ld      hl,(cur_cylinder)
        ld      a,h
        ld      (de),a
        inc     de
        ld      a,l
        ld      (de),a
        inc     de
        ld      a,(packed_head_sector)
        ld      (de),a
        inc     de
        ld      (defect_ptr),de
        ld      a,(defect_count)
        inc     a
        ld      (defect_count),a
        cp      MAX_DEFECTS
        scf
        ret     nz
        ccf
        ret

;##############################################################################
; Format: write, verify and mark
;##############################################################################

;==============================================================================
; write_pattern_cylinder
; Write the pattern IY to all tracks of the current cylinder.
;==============================================================================
write_pattern_cylinder:
        xor     a
        ld      (cur_sector),a
        ld      (cur_head),a
        ld      hl,track_buffer
        ld      a,(ix+DRV_SECTORS)
        call    build_sectors
        ld      a,(cur_head)
write_pattern_track:
        call    select_head
        ld      iy,track_buffer
        ld      a,(ix+DRV_SECTORS)
        call    build_headers                   ; headers for this head
        ld      a,(ix+DRV_SECTORS)
        ld      bc,SECTOR_RAW_WORDS             ; words of the whole track
        ld      hl,0
write_pattern_size:
        add     hl,bc
        dec     a
        jr      nz,write_pattern_size
        push    hl
        ld      a,(cur_sector)
        call    wait_for_sector
        pop     bc
        ld      a,FMT_SECTOR_NOT_FOUND
        scf
        ret     nz
        ld      hl,track_buffer / 2
        call    write_disk
        ret     nc
        ld      a,FMT_DRIVE_FAULT
        ret     nz
        ld      a,(cur_head)
        inc     a
        ld      (cur_head),a
        cp      (ix+DRV_HEADS)
        jr      nz,write_pattern_track
        xor     a
        ld      (cur_head),a
        scf
        ret

;==============================================================================
; mark_defective_sectors
; Rewrite every sector in the defect list with the defect flag in its header, so
; that cmd_rebuild_table can find it.
;==============================================================================
mark_defective_sectors:
        ld      iy,pattern_ones                 ; data field all ones
        ld      hl,track_buffer
        ld      a,1
        call    build_sectors
        ld      de,(defect_list_start)
        ld      (defect_ptr),de                 ; back to the start of the list
mark_next_defect:
        call    next_defect
        jr      z,mark_done
        ld      hl,(cur_cylinder)
        call    seek_to_cylinder
        ret     nc
        call    wait_ready
        ret     nc
        ld      a,0ffh
        ld      (header_defect_flag),a
        ld      iy,track_buffer
        ld      a,1
        call    build_headers
        xor     a
        ld      (header_defect_flag),a
        ld      a,(cur_head)
        call    select_head
        ld      a,(cur_sector)
        call    wait_for_sector
        ld      a,FMT_SECTOR_NOT_FOUND
        scf
        ret     nz
        ld      hl,track_buffer / 2
        ld      bc,SECTOR_RAW_WORDS
        call    write_disk
        ret     nc
        ld      a,FMT_DRIVE_FAULT
        ret     nz
        jr      mark_next_defect
mark_done:
        xor     a
        scf
        ret

;==============================================================================
; verify_pattern_cylinder
; Read all tracks of the current cylinder VERIFY_PASSES times and add the bad
; sectors to the defect list.
; Out:  A = FMT_BAD_DISK if cylinder 0 has an error or the list is full
;==============================================================================
verify_pattern_cylinder:
        xor     a
        ld      (cur_sector),a
        ld      (cur_head),a
verify_track:
        ld      a,(cur_head)
        call    select_head
        ld      a,VERIFY_PASSES
        ld      (verify_passes_left),a
verify_pass:
        ld      a,(ix+DRV_SECTORS)
        ld      hl,0
        ld      bc,SECTOR_RAW_WORDS
verify_track_size:
        add     hl,bc
        dec     a
        jr      nz,verify_track_size
        push    hl
        xor     a
        ld      (read_error_flag),a
        ld      a,(cur_sector)
        call    wait_for_sector
        pop     bc
        ld      a,FMT_SECTOR_NOT_FOUND
        scf
        ret     nz
        ld      hl,track_buffer / 2
        call    read_disk
        ret     nc
        ld      a,FMT_DRIVE_FAULT
        ret     nz
        ld      a,(read_error_flag)
        or      a
        jr      z,verify_pass_done              ; no CRC error: the data is not compared
        ld      hl,(cur_cylinder)
        ld      a,h
        or      l
        ld      a,FMT_BAD_DISK                  ; cylinder 0 must be free of errors
        jr      z,verify_return
        call    find_bad_sectors
        ld      a,FMT_BAD_DISK                  ; list is full
        jr      nc,verify_return
verify_pass_done:
        ld      a,(verify_passes_left)
        dec     a
        ld      (verify_passes_left),a
        jr      nz,verify_pass
        ld      a,(cur_head)
        inc     a
        ld      (cur_head),a
        cp      (ix+DRV_HEADS)
        jr      nz,verify_track
        xor     a
        ld      (cur_head),a
verify_return:
        or      a
        scf
        ret

;==============================================================================
; find_bad_sectors
; Compare headers and data of a whole track in track_buffer with what was written
; and add each sector that differs to the defect list.
; Out:  CF = 0  the list is full
;==============================================================================
find_bad_sectors:
        ld      iy,track_buffer
        push    iy                              ; the sector pointer is kept on the stack
        xor     a
        ld      (cur_sector),a
check_sector:
        ld      a,1                             ; one sector
        pop     iy
        push    iy
        call    check_headers
        call    nz,append_defect
        pop     hl
        ret     nc
        jr      nz,check_next_sector
        push    hl
        ld      a,1                             ; one sector
        call    check_pattern
        call    nz,append_defect
        pop     hl
        ret     nc
check_next_sector:
        ld      a,(cur_sector)
        inc     a
        cp      (ix+DRV_SECTORS)
        jr      z,check_done
        ld      (cur_sector),a
        ld      bc,SECTOR_RAW_SIZE
        add     hl,bc
        push    hl
        jr      check_sector
check_done:
        xor     a
        ld      (cur_sector),a
        scf
        ret

;##############################################################################
; Address arithmetic
;##############################################################################

;==============================================================================
; advance_logical
; Advance the logical address by C sectors, with carry into head and cylinder.
;==============================================================================
advance_logical:
        push    bc
        push    hl
        inc     c
advance_logical_loop:
        dec     c
        jr      z,advance_logical_done
        ld      a,(logical_sector)
        inc     a
        ld      (logical_sector),a
        cp      (ix+DRV_SECTORS)
        jr      nz,advance_logical_loop
        xor     a
        ld      (logical_sector),a
        ld      a,(logical_head)
        inc     a
        ld      (logical_head),a
        cp      (ix+DRV_HEADS)
        jr      nz,advance_logical_loop
        xor     a
        ld      (logical_head),a
        ld      hl,(logical_cylinder)
        inc     hl
        ld      (logical_cylinder),hl
        jr      advance_logical_loop
advance_logical_done:
        pop     hl
        pop     bc
        ret

;==============================================================================
; advance_physical
; Advance the physical address by C sectors, with carry into head and cylinder.
;==============================================================================
advance_physical:
        push    bc
        push    hl
        inc     c
advance_physical_loop:
        dec     c
        jr      z,advance_physical_done
        ld      a,(cur_sector)
        inc     a
        ld      (cur_sector),a
        cp      (ix+DRV_SECTORS)
        jr      nz,advance_physical_loop
        xor     a
        ld      (cur_sector),a
        ld      a,(cur_head)
        inc     a
        ld      (cur_head),a
        and     HEAD_MASK
        cp      (ix+DRV_HEADS)
        jr      nz,advance_physical_loop
        xor     a
        ld      (cur_head),a
        ld      hl,(cur_cylinder)
        inc     hl
        ld      (cur_cylinder),hl
        jr      advance_physical_loop
advance_physical_done:
        pop     hl
        pop     bc
        ret

;==============================================================================
; next_defect
; Load the next defect list entry into the physical address.
; Out:  ZF = 1  end of the list
;==============================================================================
next_defect:
        ld      de,(defect_ptr)
        ld      a,(de)
        ld      h,a
        inc     de
        ld      a,(de)
        ld      l,a
        inc     de
        or      h
        ret     z
        ld      (cur_cylinder),hl
        ld      a,(de)
        inc     de
        ld      (defect_ptr),de
        ld      c,a
        and     SECTOR_MASK
        ld      (cur_sector),a
        ld      a,c
        sra     a
        sra     a
        sra     a
        sra     a
        sra     a
        and     HEAD_MASK
        ld      (cur_head),a
        or      1                               ; ZF = 0
        ret

;##############################################################################
; Initialization of the RAM
;##############################################################################

;==============================================================================
; init_ram
; Clear the drive records, copy the DMA programs to RAM and set all variables to
; their start values.
;==============================================================================
init_ram:
        ld      hl,drive_records
        ld      bc,UNIT_COUNT * DRIVE_RECORD_SIZE
clear_records:
        xor     a
        ld      (header_defect_flag),a
        ld      (hl),a
        inc     hl
        dec     bc
        ld      a,b
        or      c
        jp      nz,clear_records
        ld      a,1
        ld      (unused_4211),a
        ld      (defect_mapping),a
        ld      a,RECORDS_END
        ld      (cur_unit),a
        ld      (drive_records_end),a
        ld      hl,dma_disk_template
        ld      de,dma_disk_program
        ld      bc,DMA_DISK_PROGRAM_SIZE + DMA_HOST_PROGRAM_SIZE ; both programs are adjacent
        ldir
        ld      hl,dma_single_template
        ld      de,dma_single_program
        ld      bc,DMA_SINGLE_PROGRAM_SIZE
        ldir
        ld      a,STATE_IDLE
        ld      (drive_records),a
        ld      (drive_records + 1 * DRIVE_RECORD_SIZE + DRV_STATE),a
        ld      (drive_records + 2 * DRIVE_RECORD_SIZE + DRV_STATE),a
        ld      (drive_records + 3 * DRIVE_RECORD_SIZE + DRV_STATE),a
        ld      hl,drive_records
        ld      (current_record),hl
        ld      a,0
        ld      (drive_records + 0 * DRIVE_RECORD_SIZE + DRV_SET_STROBE),a
        ld      (drive_records + 1 * DRIVE_RECORD_SIZE + DRV_SET_STROBE),a
        ld      (drive_records + 2 * DRIVE_RECORD_SIZE + DRV_SET_STROBE),a
        ld      (drive_records + 3 * DRIVE_RECORD_SIZE + DRV_SET_STROBE),a
        ld      (drive_records + 0 * DRIVE_RECORD_SIZE + DRV_WRITE_PROTECT),a
        ld      (drive_records + 1 * DRIVE_RECORD_SIZE + DRV_WRITE_PROTECT),a
        ld      (drive_records + 2 * DRIVE_RECORD_SIZE + DRV_WRITE_PROTECT),a
        ld      (drive_records + 3 * DRIVE_RECORD_SIZE + DRV_WRITE_PROTECT),a
        ld      (pending_units),a
        ; 0ffh: position of the heads is unknown
        dec     a
        ld      (drive_records + 0 * DRIVE_RECORD_SIZE + DRV_CUR_CYL_HI),a
        ld      (drive_records + 1 * DRIVE_RECORD_SIZE + DRV_CUR_CYL_HI),a
        ld      (drive_records + 2 * DRIVE_RECORD_SIZE + DRV_CUR_CYL_HI),a
        ld      (drive_records + 3 * DRIVE_RECORD_SIZE + DRV_CUR_CYL_HI),a
        ld      (last_unit),a
        ld      iy,defect_lists
        ld      hl,0ffffh                       ; cylinder 0ffffh: end of an empty list
        ld      bc,DEFECT_LIST_SIZE
        ld      a,UNIT_COUNT
clear_lists:
        ld      (iy+0),h
        ld      (iy+1),l
        add     iy,bc
        dec     a
        ret     z
        jr      clear_lists

;------------------------------------------------------------------------------
; Z80 DMA programs. init_ram copies them to RAM, where the address and length
; fields (written as 0 here) are filled in before each transfer.
; Six resets bring the DMA into a known state whatever it was doing before.
;------------------------------------------------------------------------------
dma_disk_template:                      ; -> dma_disk_program
        db      DMA_DISABLE
        db      DMA_RESET, DMA_RESET, DMA_RESET
        db      DMA_RESET, DMA_RESET, DMA_RESET
        db      DMA_B_TO_A              ; WR0: port B -> port A
        dw      0                       ;   port A = dma_disk_source
        dw      0                       ;   length - 1 = dma_disk_length
        db      054h, 002h              ; WR1: port A memory, increment
        db      050h, 002h              ; WR2: port B memory, increment
        db      080h                    ; WR3
        db      0ADh                    ; WR4: continuous mode
        dw      0                       ;   port B = dma_disk_target
        db      08Ah                    ; WR5: ready is active high
        db      DMA_LOAD, DMA_LOAD
dma_host_template:                      ; -> dma_host_program
        db      DMA_DISABLE
        db      DMA_RESET, DMA_RESET, DMA_RESET
        db      DMA_RESET, DMA_RESET, DMA_RESET
        db      DMA_B_TO_A              ; WR0 = dma_host_wr0
        dw      0                       ;   port A = dma_host_address
        dw      0                       ;   length - 1 = dma_host_length
        db      05Ch, 0CEh              ; WR1: port A I/O cycles, increment
        db      050h, 002h              ; WR2: port B memory, increment
        db      080h                    ; WR3
        db      0ADh                    ; WR4: continuous mode
        dw      0                       ;   port B = dma_buffer_address
        db      082h                    ; WR5: ready is active low
        db      DMA_LOAD, DMA_FORCE_READY
; Sends one word to the host. The DMA always moves at least two words, so both
; go to the same (fixed) host address: first the word before the wanted one,
; then the wanted one, which stays. A fixed target address is only loaded while
; the port is the source, hence the change of direction.
dma_single_template:                    ; -> dma_single_program
        db      07Ch, 000h              ; WR1: port A I/O cycles, fixed address
        db      DMA_A_TO_B              ; WR0: port A is the source for now
        dw      0                       ;   port A = host address
        db      000h, 000h              ;   length - 1
        db      005h                    ; WR0: still port A -> B
        db      DMA_LOAD
        db      0ADh                    ; WR4: continuous mode
        dw      0                       ;   port B = buffer address - 1
        db      001h                    ; WR0: now port B -> A
        db      DMA_LOAD

;##############################################################################
; Building sectors in the track buffer
;##############################################################################

;==============================================================================
; compare_bytes
; Not referenced. Compare BC bytes at DE and HL, ZF = 1 if they are equal.
;==============================================================================
compare_bytes:
        ld      a,(de)
        cp      (hl)
        jr      nz,compare_bytes_end
        inc     hl
        inc     de
        dec     bc
        ld      a,b
        or      c
        jr      nz,compare_bytes
compare_bytes_end:
        scf
        ret

;==============================================================================
; build_sectors
; Build complete raw sectors in memory: data field filled with a 3-byte pattern,
; headers from cur_cylinder, cur_head and cur_sector.
; In:   HL = buffer, IY = pattern, A = number of sectors
;==============================================================================
build_sectors:
        push    de
        push    hl
        push    af                              ; for build_headers
        push    af                              ; loop counter
        ld      d,h
        ld      e,l
        dec     de                              ; DE = data field of the previous sector - 10
        dec     de
        call    fill_pattern                    ; fill the first sector
        ex      de,hl
build_next_sector:
        pop     af
        dec     a
        jr      z,build_sectors_done
        push    af
        ex      de,hl
        ld      bc,HEADER_SIZE + SECTOR_CRC_SIZE
        add     hl,bc
        ex      de,hl                           ; DE = next data field
        add     hl,bc                           ; HL = this data field
        ld      bc,SECTOR_DATA_SIZE
        ldir
        jr      build_next_sector

;==============================================================================
; fill_pattern
; Fill the data field of the raw sector HL with the pattern IY.
;==============================================================================
fill_pattern:
        ld      bc,HEADER_SIZE
        add     hl,bc
        ld      bc,SECTOR_DATA_SIZE
fill_pattern_loop:
        ld      a,(iy+0)
        call    store_byte
        ret     z
        ld      a,(iy+1)
        call    store_byte
        ret     z
        ld      a,(iy+2)
        call    store_byte
        ret     z
        jr      fill_pattern_loop
build_sectors_done:
        pop     af                              ; number of sectors
        pop     iy                              ; start of the buffer
        pop     de
        call    build_headers
        ret

;==============================================================================
; store_byte
; Store A at (HL). ZF = 1 if this was the last of BC bytes.
;==============================================================================
store_byte:
        ld      (hl),a
        inc     hl
        dec     bc
        ld      a,b
        or      c
        ret

;==============================================================================
; build_headers
; Write the headers of consecutive sectors of one track, starting with cur_sector.
; In:   IY = raw sector, A = number of sectors
;==============================================================================
build_headers:
        inc     a
        push    af
        ld      a,(cur_sector)
        ld      (header_sector),a
build_next_header:
        pop     af
        dec     a
        ret     z
        push    af
        ld      a,HEADER_MARK
        ld      (iy+HDR_MARK),a
        ld      a,(header_sector)
        sla     a
        sla     a
        sla     a
        ld      c,a
        ld      a,(cur_head)
        and     HEAD_MASK
        or      c
        ld      (iy+HDR_SECTOR_HEAD),a
        ld      hl,(cur_cylinder)
        ld      a,h
        ld      (iy+HDR_CYL_HI),a
        ld      a,l
        ld      (iy+HDR_CYL_LO),a
        ld      a,(header_defect_flag)
        ld      (iy+HDR_DEFECT_1),a
        ld      (iy+HDR_DEFECT_2),a
        xor     a
        ld      (iy+HDR_CRC_1),a                ; placeholder for the header CRC
        ld      (iy+HDR_CRC_2),a
        ld      bc,HEADER_SIZE + SECTOR_DATA_SIZE
        add     iy,bc
        ld      (iy+0),a                        ; placeholder for the data CRC
        ld      (iy+1),a
        inc     iy
        inc     iy
        ld      a,(header_sector)
        inc     a
        ld      (header_sector),a
        cp      (ix+DRV_SECTORS)
        jr      nz,build_next_header
        ld      a,0                             ; after the last sector continue with sector 0
        ld      (header_sector),a
        jr      build_next_header

;==============================================================================
; raw_word_count
; Convert a word count into the size of the raw sectors on the disk.
; In:   BC = words
; Out:  B = number of sectors, rounded up; BC = number of raw words
;==============================================================================
raw_word_count:
        xor     a
        or      c
        jr      z,raw_word_count_full
        inc     b                               ; started sectors count as a whole
raw_word_count_full:
        ld      a,b
        sla     a                               ; sectors * 5, low byte of sectors * 105h
        sla     a
        add     a,b
        ld      c,a
        ret

;##############################################################################
; Address checks and splitting of transfers
;##############################################################################
        ; Not referenced: advance the physical address by one sector and move the heads.
        ; Out: ZF = 1 past the last cylinder, CF = 0 timeout
        ld      a,(cur_sector)
        inc     a
        ld      (cur_sector),a
        cp      (ix+DRV_SECTORS)
        jr      c,next_sector_ok
        xor     a
        ld      (cur_sector),a
        ld      a,(cur_head)
        inc     a
        ld      (cur_head),a
        and     HEAD_MASK
        cp      (ix+DRV_HEADS)
        jr      c,next_sector_head
        xor     a
        ld      (cur_head),a
        ld      hl,(cur_cylinder)
        inc     hl
        ld      (cur_cylinder),hl
        ld      a,(defect_mapping)
        or      a
        jr      nz,next_sector_logical
        ld      d,(ix+DRV_PHYS_CYLS_HI)
        ld      e,(ix+DRV_PHYS_CYLS_LO)
        jr      next_sector_check
next_sector_logical:
        ld      d,(ix+DRV_LOG_CYLS_HI)
        ld      e,(ix+DRV_LOG_CYLS_LO)
next_sector_check:
        scf
        ccf
        ex      de,hl
        sbc     hl,de
        jr      z,next_sector_end
        ex      de,hl
        call    seek_to_cylinder
        ret     nc
        call    wait_ready
        ret     nc
next_sector_head:
        ld      a,(cur_head)
        call    select_head
next_sector_ok:
        or      1
        scf
        ret
next_sector_end:
        xor     a
        scf
        ret

;==============================================================================
; check_disk_address
; Check sector, head, cylinder and unit of the request.
; Out:  CF = 1  all valid
;==============================================================================
check_disk_address:
        ld      a,(ix+DRV_SECTOR)
        cp      (ix+DRV_SECTORS)
        ret     nc
        ld      a,(ix+DRV_HEAD)
        cp      (ix+DRV_HEADS)
        ret     nc

;==============================================================================
; check_cylinder
; Check cylinder and unit of the request.
; Out:  CF = 1  both valid
;==============================================================================
check_cylinder:
        ld      l,(ix+DRV_CYL_LO)
        ld      h,(ix+DRV_CYL_HI)
        ld      a,(defect_mapping)
        or      a
        jr      nz,check_cylinder_logical
        ld      d,(ix+DRV_PHYS_CYLS_HI)
        ld      e,(ix+DRV_PHYS_CYLS_LO)
        jr      check_cylinder_limit
check_cylinder_logical:
        ld      d,(ix+DRV_LOG_CYLS_HI)
        ld      e,(ix+DRV_LOG_CYLS_LO)
check_cylinder_limit:
        scf
        ccf
        sbc     hl,de
        ret     nc
        ld      a,(ix+DRV_UNIT)
        cp      UNIT_COUNT
        ret

;==============================================================================
; plan_transfer
; Find out how many words can be moved in one step. The step ends at the end of the
; track, at the next defective sector or when the word count is used up.
; Out:  DRV_CHUNK = number of words
;==============================================================================
plan_transfer:
        ld      a,(defect_mapping)
        or      a
        ld      (run_length),a
        ld      a,(ix+DRV_SECTOR)               ; mapping off: run_length = 0, no limit
        jr      z,plan_track_limit
        ld      h,(ix+DRV_COUNT_HI)
        ld      l,(ix+DRV_COUNT_LO)
        xor     a
        ld      (run_length),a
        or      l
        jr      z,plan_sectors
        inc     h                               ; started sectors count
plan_sectors:
        ld      c,h                             ; C = sectors wanted by the host
        ld      h,(ix+DRV_CYL_HI)
        ld      l,(ix+DRV_CYL_LO)
        ld      (logical_cylinder),hl
        ld      (cur_cylinder),hl
        ld      a,(ix+DRV_HEAD)
        ld      (logical_head),a
        ld      (cur_head),a
        ld      a,(ix+DRV_SECTOR)
        ld      (logical_sector),a
        ld      (cur_sector),a
        call    map_defects
        ld      a,(defects_skipped)
        ld      b,a                             ; B = defects skipped before the first sector
        ld      a,(cur_sector)
        push    af                              ; first physical sector
        ; Extend the run as long as no further defect has to be skipped
plan_extend_run:
        ld      a,(run_length)
        inc     a
        cp      c
        jr      z,plan_no_limit                 ; whole request is contiguous
        ld      (run_length),a
        push    bc
        ld      c,1
        call    advance_logical
        ld      hl,(logical_cylinder)
        ld      (cur_cylinder),hl
        ld      a,(logical_head)
        ld      (cur_head),a
        ld      a,(logical_sector)
        ld      (cur_sector),a
        call    map_defects
        pop     bc
        ld      a,(defects_skipped)
        cp      b
        jr      z,plan_extend_run
        jr      plan_run_known
plan_no_limit:
        xor     a
        ld      (run_length),a
plan_run_known:
        pop     af
plan_track_limit:
        ld      b,a
        ld      a,(ix+DRV_SECTORS)
        sub     b                               ; sectors left on the track
        ld      b,a
        ld      a,(run_length)
        ld      c,a
        or      a
        ld      a,b
        jr      z,plan_word_limit               ; no limit
        cp      c
        jr      c,plan_word_limit
        ld      a,c
plan_word_limit:
        ld      h,a                             ; sectors * 100h words
        ld      l,0
        ld      d,(ix+DRV_COUNT_HI)
        ld      e,(ix+DRV_COUNT_LO)
        push    hl
        xor     a
        sbc     hl,de
        pop     hl
        jr      c,plan_store                    ; less than the host wants
        ex      de,hl
plan_store:
        ld      (ix+DRV_CHUNK_LO),l
        ld      (ix+DRV_CHUNK_HI),h
        ret

;==============================================================================
; advance_request
; Account for the words of the last step: reduce the word count, advance host
; address and disk address.
; Out:  CF = 1, ZF = 1  request complete
;      CF = 1, ZF = 0  more to do
;      CF = 0          the next sector is past the last cylinder
;==============================================================================
advance_request:
        ld      l,(ix+DRV_COUNT_LO)
        ld      h,(ix+DRV_COUNT_HI)
        ld      e,(ix+DRV_CHUNK_LO)
        ld      d,(ix+DRV_CHUNK_HI)
        xor     a
        sbc     hl,de
        ld      (ix+DRV_COUNT_LO),l
        ld      (ix+DRV_COUNT_HI),h
        scf
        ret     z
        ld      a,(ix+DRV_ADDR_HI)
        ld      h,(ix+DRV_ADDR_MID)
        ld      l,(ix+DRV_ADDR_LO)
        add     hl,de                           ; add twice, the address counts bytes
        jr      nc,advance_address_2
        inc     a
advance_address_2:
        add     hl,de
        jr      nc,advance_address_done
        inc     a
advance_address_done:
        ld      (ix+DRV_ADDR_LO),l
        ld      (ix+DRV_ADDR_MID),h
        ld      (ix+DRV_ADDR_HI),a
        ld      l,(ix+DRV_CHUNK_LO)
        ld      h,(ix+DRV_CHUNK_HI)
        xor     a
        or      l
        jr      z,advance_disk_address
        inc     h
advance_disk_address:
        ld      c,h
        ld      a,(ix+DRV_SECTOR)
        ld      (logical_sector),a
        ld      a,(ix+DRV_HEAD)
        ld      (logical_head),a
        ld      l,(ix+DRV_CYL_LO)
        ld      h,(ix+DRV_CYL_HI)
        ld      (logical_cylinder),hl
        call    advance_logical
        ld      a,(logical_sector)
        ld      (ix+DRV_SECTOR),a
        ld      a,(logical_head)
        ld      (ix+DRV_HEAD),a
        ld      hl,(logical_cylinder)
        ld      (ix+DRV_CYL_LO),l
        ld      (ix+DRV_CYL_HI),h
        ld      d,(ix+DRV_LOG_CYLS_HI)
        ld      e,(ix+DRV_LOG_CYLS_LO)
        ld      a,(defect_mapping)
        or      a
        jr      nz,advance_check_end
        ld      d,(ix+DRV_PHYS_CYLS_HI)
        ld      e,(ix+DRV_PHYS_CYLS_LO)
advance_check_end:
        xor     a
        sbc     hl,de
        ret     nc
        or      1
        scf
        ret

;==============================================================================
; map_defects
; Convert the address in cur_cylinder/head/sector from logical to physical. Does
; nothing in CE mode.
; First skip cylinder 0 (the defect table). Then skip one more sector for each
; entry of the defect list that is not above the logical address; see
; cmd_rebuild_table for the meaning of the entries.
; Out:  defects_skipped = number of skipped sectors
;==============================================================================
map_defects:
        ld      a,(defect_mapping)
        or      a
        ret     z
        push    bc
        push    de
        push    hl
        ld      a,(ix+DRV_UNIT)
        ld      hl,defect_lists
        ld      bc,DEFECT_LIST_SIZE
        inc     a
map_find_list:
        dec     a
        jr      z,map_list_found
        add     hl,bc
        jr      map_find_list
map_list_found:
        ld      c,(ix+DRV_SECTORS_PER_CYL)
        call    advance_physical
        ld      a,0ffh                          ; becomes 0 for the first entry
        ld      (defects_skipped),a
        ld      a,(cur_head)
        sla     a                               ; pack head << 5 | sector
        sla     a
        sla     a
        sla     a
        sla     a
        ld      c,a
        ld      a,(cur_sector)
        or      c
        push    af
        ld      bc,(cur_cylinder)
map_next_entry:
        ld      a,(defects_skipped)
        inc     a
        ld      (defects_skipped),a
        ld      d,(hl)
        inc     hl
        ld      e,(hl)
        inc     hl
        inc     hl
        xor     a
        ex      de,hl
        sbc     hl,bc
        ex      de,hl
        jr      c,map_next_entry                ; entry is on a lower cylinder: count it
        jr      nz,map_drop_address             ; entry is on a higher cylinder: done
        dec     hl
        ld      e,(hl)
        inc     hl
        pop     af
        cp      e
        jr      c,map_skip                      ; entry is behind the address
        push    af
        jr      map_next_entry
map_drop_address:
        pop     af
map_skip:
        ld      a,(defects_skipped)
        ld      c,a
        call    advance_physical
        pop     hl
        pop     de
        pop     bc
        ret

;==============================================================================
; bump_request_cylinder
; Increment the cylinder of the request. If it leaves the valid range, set it to the
; last logical cylinder - 1. The record is overwritten by the next command, so this
; seems to have no effect (UNVERIFIED).
;==============================================================================
bump_request_cylinder:
        ld      h,(ix+DRV_CYL_HI)
        ld      l,(ix+DRV_CYL_LO)
        inc     hl
        ld      (ix+DRV_CYL_HI),h
        ld      (ix+DRV_CYL_LO),l
        call    check_cylinder
        ret     c
        ld      h,(ix+DRV_LOG_CYLS_HI)
        ld      l,(ix+DRV_LOG_CYLS_LO)
        dec     hl
        dec     hl
        ld      (ix+DRV_CYL_HI),h
        ld      (ix+DRV_CYL_LO),l
        ret

;##############################################################################
; Checking sectors in the track buffer
;##############################################################################

;==============================================================================
; check_headers
; Compare the headers of consecutive raw sectors with the expected address.
; In:   IY = first raw sector, A = number of sectors
; Out:  CF = 1, ZF = 1  all headers are as expected
;      CF = 1, ZF = 0  a header differs
;      CF = 0          a header has the defect flag
;==============================================================================
check_headers:
        inc     a
        push    af
        ld      hl,(cur_cylinder)
        ld      a,(cur_head)
        and     HEAD_MASK
        ld      d,a
        ld      a,(cur_sector)
        ld      e,a
check_next_header:
        pop     af
        dec     a
        scf
        ret     z
        push    af
        ld      a,HEADER_MARK
        cp      (iy+HDR_MARK)
        jr      nz,header_differs
        ld      a,e
        sla     a
        sla     a
        sla     a
        or      d
        cp      (iy+HDR_SECTOR_HEAD)
        jr      nz,header_differs
        ld      a,h
        cp      (iy+HDR_CYL_HI)
        jr      nz,header_differs
        ld      a,l
        cp      (iy+HDR_CYL_LO)
        jr      nz,header_differs
        ld      h,(iy+HDR_DEFECT_1)
        ld      a,(iy+HDR_DEFECT_2)
        or      h
        jr      nz,header_defective
        ld      bc,SECTOR_RAW_SIZE
        add     iy,bc
        inc     e
        ld      a,e
        cp      (ix+DRV_SECTORS)
        jr      nz,check_next_header
        ld      e,0
        inc     d
        ld      a,d
        cp      (ix+DRV_HEADS)
        jr      nz,check_next_header
        ld      d,0
        inc     hl
        jr      check_next_header
header_differs:
        pop     af
        or      1
        scf
        ret
header_defective:
        pop     af
        xor     a
        inc     a
        ret

;==============================================================================
; check_pattern
; Compare the data fields of raw sectors with the current format pattern.
; In:   HL = first raw sector, A = number of sectors
; Out:  ZF = 1  equal
;==============================================================================
check_pattern:
        ld      iy,(pattern_ptr)
        push    af
        ld      de,HEADER_SIZE
        add     hl,de
        inc     de                              ; DE = distance to the next data field
        inc     de
check_pattern_sector:
        ld      bc,SECTOR_DATA_SIZE
        call    compare_pattern
        jr      nz,check_pattern_differs
        pop     af
        dec     a
        scf
        ret     z
        push    af
        add     hl,de
        jr      check_pattern_sector

;==============================================================================
; compare_pattern
; Compare BC bytes at HL with the 3-byte pattern IY. ZF = 1 if equal.
;==============================================================================
compare_pattern:
        ld      a,(hl)
        cp      (iy+0)
        ret     nz
        call    next_byte
        ret     z
        ld      a,(hl)
        cp      (iy+1)
        ret     nz
        call    next_byte
        ret     z
        ld      a,(hl)
        cp      (iy+2)
        ret     nz
        call    next_byte
        ret     z
        jr      compare_pattern

;==============================================================================
; next_byte
; Advance HL, count down BC. ZF = 1 at the end.
;==============================================================================
next_byte:
        inc     hl
        dec     bc
        ld      a,b
        or      c
        ret
check_pattern_differs:
        pop     de
        scf
        ret

;==============================================================================
; collect_defects
; Scan the headers of a whole track in track_buffer. Each defective sector adds a
; skip entry to the defect list, each good one advances the logical address.
; Out:  CF = 0  the list is full
;==============================================================================
collect_defects:
        ld      iy,track_buffer
        xor     a
        push    af
collect_next:
        ld      h,(iy+HDR_DEFECT_1)
        ld      a,(iy+HDR_DEFECT_2)
        or      h
        jr      z,collect_good_sector
        call    append_skip_entry
        ld      a,(defect_count)
        inc     a
        ld      (defect_count),a
        cp      MAX_DEFECTS
        jr      z,collect_list_full
        jr      collect_continue
collect_good_sector:
        ld      c,1
        call    advance_logical
collect_continue:
        pop     af
        inc     a
        cp      (ix+DRV_SECTORS)
        scf
        ret     z
        push    af
        ld      bc,SECTOR_RAW_SIZE
        add     iy,bc
        jr      collect_next
collect_list_full:
        pop     af
        xor     a
        ret

;##############################################################################
; Drive control
;##############################################################################

;==============================================================================
; select_unit
; Select unit A with head 0 and wait until it is ready.
; Out:  CF = 0  timeout
;==============================================================================
select_unit:
        ld      (cur_unit),a
        out     (PORT_DRIVE_SELECT),a
        call    wait_ready
        ret

;==============================================================================
; wait_ready
; Wait until the selected drive is ready, for example after a seek.
; Out:  CF = 0  timeout after READY_PERIODS
;==============================================================================
wait_ready:
        push    bc
        ld      b,READY_PERIODS
wait_ready_period:
        call    start_timeout
wait_ready_poll:
        in      a,(PORT_DRIVE_STATUS)
        and     DRIVE_NOT_READY
        jr      z,drive_ready
        ld      a,(timeout_flag)
        or      a
        jr      z,wait_ready_poll
        dec     b
        jr      nz,wait_ready_period
        call    stop_timeout
        scf
        ccf
        pop     bc
        ret
drive_ready:
        call    stop_timeout
        scf
        pop     bc
        ret

;==============================================================================
; restore_drive
; Pulse the drive reset line and then the restore line. The caller has to wait
; (wait_restore) and to clear the current cylinder.
;==============================================================================
restore_drive:
        ld      a,PIOB_DRIVE_RESET
        out     (PORT_PIOB_DATA),a
        xor     a
        out     (PORT_PIOB_DATA),a
        ld      a,PIOA_RESTORE | PIOA_DRIVE_ENABLE
        out     (PORT_PIOA_DATA),a
        and     PIOA_DRIVE_ENABLE
        out     (PORT_PIOA_DATA),a
        ret

;==============================================================================
; set_default_geometry
; Set the geometry from the drive type lines. Type 3, 2, 1, 0 = 5, 4, 3, 1 heads.
;==============================================================================
set_default_geometry:
        in      a,(PORT_DRIVE_STATUS)
        srl     a
        srl     a
        and     DRIVE_TYPE_MASK
        ld      c,5
        cp      3
        jr      z,store_geometry
        dec     c
        cp      2
        jr      z,store_geometry
        dec     c
        cp      1
        jr      z,store_geometry
        ld      c,1
store_geometry:
        ld      (ix+DRV_HEADS),c
        xor     a
sectors_per_cylinder:
        add     a,SECTORS_PER_TRACK
        dec     c
        jr      nz,sectors_per_cylinder
        ld      (ix+DRV_SECTORS_PER_CYL),a
        ld      hl,LOGICAL_CYLINDERS
        ld      (ix+DRV_LOG_CYLS_HI),h
        ld      (ix+DRV_LOG_CYLS_LO),l
        ld      hl,PHYSICAL_CYLINDERS
        ld      (ix+DRV_PHYS_CYLS_HI),h
        ld      (ix+DRV_PHYS_CYLS_LO),l
        ld      a,SECTORS_PER_TRACK
        ld      (ix+DRV_SECTORS),a
        xor     a
        ld      (ix+DRV_GEOMETRY_PAD),a
        ret

;==============================================================================
; wait_restore
; Wait RESTORE_PERIODS timeout periods, whether the drive is ready or not.
;==============================================================================
wait_restore:
        ld      b,RESTORE_PERIODS
wait_restore_period:
        call    start_timeout
wait_restore_poll:
        ld      a,(timeout_flag)
        or      a
        jr      z,wait_restore_poll
        dec     b
        jr      nz,wait_restore_period
        ret

;==============================================================================
; check_drive_fault
; Out:  ZF = 1  no fault; CF is always 1
;==============================================================================
check_drive_fault:
        in      a,(PORT_DRIVE_STATUS)
        and     DRIVE_NO_FAULT
        xor     DRIVE_NO_FAULT
        scf
        ret     z
        call    stop_timeout
        ret

;==============================================================================
; step_heads
; Send one step pulse per cylinder. One pass takes 95 clocks including one wait state
; per memory access (17.1 us at 5.56 MHz, the bus clock BCLK); the drive wants 16 to
; 25 us. The drive buffers the pulses, and the next wait_ready waits for the end of
; the seek.
; In:   HL = number of steps (not 0), A = direction (PIOA_STEP_INWARD or 0)
; Out:  CF = 0  timeout
;==============================================================================
step_heads:
        or      PIOA_DRIVE_ENABLE
        push    af
        call    wait_ready
        pop     bc                              ; B = A
        ret     nc
        ld      a,PIOA_STEP | PIOA_DRIVE_ENABLE
        or      b
        ld      c,a
        ld      a,b
        out     (PORT_PIOA_DATA),a              ; set the direction first
step_next:
        ld      d,1
step_delay:
        dec     d
        jr      nz,step_delay
        ld      a,c                             ; step pulse
        out     (PORT_PIOA_DATA),a
        ld      a,b
        out     (PORT_PIOA_DATA),a
        dec     hl
        ld      a,h
        ld      a,h
        or      l
        jr      nz,step_next
        ld      a,PIOA_DRIVE_ENABLE
        out     (PORT_PIOA_DATA),a
        scf
        ret
        ; Not referenced: delay loop
        ld      hl,0ffffh
unused_delay:
        scf
        ret     z
        dec     hl
        ld      a,h
        or      l
        ret     z
        jr      unused_delay

;==============================================================================
; find_sector
; Read headers until the sector before the wanted one has passed. The wanted sector
; then starts at the next sector pulse. The header must show the right cylinder
; and head.
; In:   A = wanted sector
; Out:  CF = 0          timeout
;      CF = 1, ZF = 1  found
;      CF = 1, ZF = 0  A = 0: drive fault, A = 0ffh: not found
;==============================================================================
find_sector:
        dec     a
        cp      0ffh
        jr      nz,find_sector_start
        ld      a,(ix+DRV_SECTORS)              ; sector 0: the last one comes before it
        dec     a
find_sector_start:
        push    af
        ld      a,0
        ld      (header_reads),a
find_sector_read:
        ld      hl,header_buffer / 2
        ld      bc,HEADER_WORDS
        ld      a,0
        ld      (read_error_flag),a
        call    read_disk                       ; the header read stops the disk again
        pop     bc
        ret     nc
        ld      a,0
        ret     nz
        push    bc
        ld      a,(ix+DRV_SECTORS)
        sla     a                               ; give up after four headers per sector
        sla     a
        ld      c,a
        ld      a,(header_reads)
        inc     a
        ld      (header_reads),a
        cp      c
        scf
        jr      z,find_sector_failed
        ld      a,(read_error_flag)
        or      a
        jr      nz,find_sector_read             ; CRC error, try the next header
        ld      a,(header_buf_sector_head)
        and     HEAD_MASK
        ld      b,a
        ld      a,(cur_head)
        and     HEAD_MASK
        cp      b
        scf
        jr      nz,find_sector_failed           ; wrong head
        ld      a,(header_buf_cyl_hi)
        ld      d,a
        ld      a,(header_buf_cyl_lo)
        ld      e,a
        ld      hl,(cur_cylinder)
        xor     a
        sbc     hl,de
        scf
        jr      nz,find_sector_failed           ; wrong cylinder
        ld      a,(header_buf_sector_head)
        srl     a
        srl     a
        srl     a
        pop     bc
        cp      b
        scf
        ret     z
        push    bc
        jr      find_sector_read
find_sector_failed:
        pop     bc
        jr      nc,find_sector_unused           ; never taken, CF is always 1 here
        xor     a
        dec     a
        scf
        ret
find_sector_unused:
        xor     a
        inc     a
        scf
        ret

;==============================================================================
; select_head_strobe
; Select the head in cur_head together with the current strobe/offset.
;==============================================================================
select_head_strobe:
        push    bc
        ld      a,(ix+DRV_CUR_STROBE)
        and     STROBE_MASK
        sra     a                               ; to bits 3-4, select_head shifts them back
        sra     a
        ld      b,a
        ld      a,(cur_head)
        or      b
        pop     bc

;==============================================================================
; select_head
; Select unit cur_unit and head A.
;==============================================================================
select_head:
        push    bc
        ld      (cur_head),a                    ; kept for later use
        sla     a
        sla     a
        ld      b,a
        ld      a,(cur_unit)
        or      b
        out     (PORT_DRIVE_SELECT),a
        pop     bc
        ret

;##############################################################################
; Disk transfers
; The Z80 starts the DMA and then the sequencer. The DMA takes the bus until all
; words are moved, so the instructions after the start pulse run when the
; transfer is complete.
;##############################################################################

;==============================================================================
; write_disk
; Write raw sectors, beginning at the next sector pulse.
; In:   HL = buffer (word address), BC = number of words
; Out:  CF = 0          timeout
;      CF = 1, ZF = 1  done
;      CF = 1, ZF = 0  drive fault
;==============================================================================
write_disk:
        call    wait_ready
        ret     nc
        call    check_drive_fault
        ret     nz
        di
        call    start_dma_to_disk
        ld      a,PIOA_WRITE | PIOA_DRIVE_ENABLE
        out     (PORT_PIOA_DATA),a
        ld      a,PIOA_DRIVE_ENABLE
        out     (PORT_PIOA_DATA),a
        ei
        call    check_drive_fault
        ret

;==============================================================================
; read_disk
; Read raw sectors, beginning at the next sector pulse. CRC errors are reported by
; isr_read_error in read_error_flag. The drive fault line is not checked, so
; ZF is always 1.
; In:   HL = buffer (word address), BC = number of words
; Out:  CF = 0  timeout
;==============================================================================
read_disk:
        call    wait_ready
        ret     nc
        call    start_dma_from_disk
        ld      a,PIOA_READ | PIOA_DRIVE_ENABLE
        out     (PORT_PIOA_DATA),a
        ld      a,PIOA_DRIVE_ENABLE
        out     (PORT_PIOA_DATA),a
        xor     a
        scf
        ret

;==============================================================================
; collect_drive_status
; Fill the drive status words of the detailed status. Only the cylinder is known.
;==============================================================================
collect_drive_status:
        ld      a,(ix+DRV_CUR_CYL_HI)
        ld      (ix+DRV_STATUS_CYL_HI),a
        ld      a,(ix+DRV_CUR_CYL_LO)
        ld      (ix+DRV_STATUS_CYL_LO),a
        xor     a
        ld      (ix+DRV_STATUS_1),a
        ld      (ix+DRV_STATUS),a
        scf
        ret

;==============================================================================
; init_dma
; Load the start program into the DMA chip.
;==============================================================================
init_dma:
        ld      hl,dma_reset_program
        ld      b,dma_reset_program_end - dma_reset_program
        ld      c,0
        otir
        ret

; Start value for the DMA chip. Same layout as dma_disk_template, but with the
; default timing byte 0ceh.
dma_reset_program:
        db      DMA_DISABLE
        db      DMA_RESET, DMA_RESET, DMA_RESET
        db      DMA_RESET, DMA_RESET, DMA_RESET
        db      DMA_B_TO_A
        dw      0, 0
        db      054h, 0CEh, 050h, 0CEh, 080h, 0ADh
        dw      0
        db      08Ah, DMA_LOAD
dma_reset_program_end:

;==============================================================================
; start_dma_to_disk
; Program and enable the DMA for a disk write.
; In:   HL = buffer (word address), BC = number of words
;==============================================================================
start_dma_to_disk:
        ld      a,DMA_PATH_DISK
        out     (PORT_DMA_PATH),a
        ld      (dma_disk_target),hl
        ld      hl,DISK_DATA_WINDOW / 2
        ld      (dma_disk_source),hl
        jp      load_disk_dma

;==============================================================================
; start_dma_from_disk
; Program and enable the DMA for a disk read.
; In:   HL = buffer (word address), BC = number of words
;==============================================================================
start_dma_from_disk:
        ld      a,DMA_PATH_DISK
        out     (PORT_DMA_PATH),a
        ld      (dma_disk_source),hl
        ld      hl,DISK_DATA_WINDOW / 2
        ld      (dma_disk_target),hl
load_disk_dma:
        dec     bc                              ; the DMA wants the length - 1
        ld      (dma_disk_length),bc
        ld      hl,dma_disk_program
        ld      b,DMA_DISK_PROGRAM_SIZE
        ld      c,0
        otir
        ld      a,DMA_ENABLE
        out     (PORT_DMA),a
        ret

;##############################################################################
; Host transfers
; Host addresses are word addresses within a 64 KB block; bits 23-16 are in
; PORT_HOST_ADDR_HI. The data moves in bursts of DMA_BLOCK_WORDS words. The
; Z80 gets the bus back after each burst and releases the next one.
;##############################################################################

;==============================================================================
; send_to_host
; Copy data from the track buffer to host memory. Each sector contributes only its
; data field.
; In:   HL = data in the buffer (word address), DE = host word address,
;      BC = number of words
;==============================================================================
send_to_host:
        xor     a
        cp      c
        ; Shortcut for exactly one sector that does not cross a 64 KB boundary
        jr      nz,send_general
        inc     a
        cp      b
        jr      nz,send_general
        ld      a,DMA_PATH_HOST
        out     (PORT_DMA_PATH),a
        ld      a,DMA_BUFFER_TO_HOST
        ld      (host_dma_direction),a
        ld      (dma_host_wr0),a
        ld      (dma_buffer_address),hl
        ld      (dma_host_address),de
        xor     a
        ex      de,hl
        dec     bc
        adc     hl,bc                           ; last word address
        jp      m,send_sector_crossing          ; bit 15 set: crosses the boundary
        ld      hl,DMA_BLOCK_WORDS - 1
        ld      (dma_host_length),hl
        ld      hl,dma_host_program
        ld      b,DMA_HOST_PROGRAM_SIZE
        ld      c,0
        otir
        ld      b,SECTOR_WORDS / DMA_BLOCK_WORDS
        ld      c,PORT_DMA
        ld      a,DMA_ENABLE
        ld      d,DMA_FORCE_READY
        ld      e,DMA_CONTINUE
        jr      send_sector_enable
send_sector_continue:
        out     (c),d
        out     (c),e
send_sector_enable:
        out     (c),a
        djnz    send_sector_continue
        scf
        ret
send_sector_crossing:
        sbc     hl,bc                           ; restore the registers
        inc     bc
        ex      de,hl
        jp      split_block
send_general:
        ld      a,DMA_PATH_HOST
        out     (PORT_DMA_PATH),a
        ld      a,DMA_BUFFER_TO_HOST
        ld      (host_dma_direction),a
        jr      host_transfer

;==============================================================================
; fetch_from_host
; Copy data from host memory to the data fields in the track buffer.
; In:   as send_to_host
;==============================================================================
fetch_from_host:
        ld      a,DMA_PATH_HOST
        out     (PORT_DMA_PATH),a
        ld      a,DMA_HOST_TO_BUFFER
        ld      (host_dma_direction),a
        ; One pass per full sector, B = full sectors, C = words of the last one
host_transfer:
        inc     b
host_transfer_sector:
        dec     b
        jr      z,host_transfer_rest
        push    bc
        ld      bc,SECTOR_WORDS
        push    de
        push    hl
        call    transfer_block
        pop     hl
        ld      de,SECTOR_RAW_WORDS             ; buffer: skip header and CRC
        add     hl,de
        ex      (sp),hl                         ; HL = host address
        ld      de,SECTOR_WORDS
        add     hl,de
        bit     7,h
        jr      z,host_transfer_next            ; still in the same 64 KB block
        res     7,h
        ld      a,(ix+DRV_ADDR_HI)
        inc     a
        out     (PORT_HOST_ADDR_HI),a
host_transfer_next:
        ex      de,hl
        pop     hl
        pop     bc
        jr      host_transfer_sector
host_transfer_rest:
        xor     a
        or      c
        scf
        ret     z

;==============================================================================
; transfer_block
; Move BC words. Splits the block if it crosses a 64 KB boundary of the host.
; In:   HL = buffer (word address), DE = host word address, BC = number of words
;==============================================================================
transfer_block:
        ld      a,(host_dma_direction)
        ld      (dma_host_wr0),a
        ld      (dma_host_address),de
        ld      (dma_buffer_address),hl
split_block:
        ld      hl,8000h                        ; words to the boundary
        xor     a
        sbc     hl,de
        ex      de,hl
        ld      h,b
        ld      l,c
        xor     a
        sbc     hl,de
        jr      c,transfer_words                ; no crossing
        jr      z,transfer_words
        push    hl                              ; words after the boundary
        push    de
        ld      b,d
        ld      c,e
        call    transfer_words
        ld      a,(ix+DRV_ADDR_HI)              ; next 64 KB block
        inc     a
        out     (PORT_HOST_ADDR_HI),a
        ld      hl,0
        ld      (dma_host_address),hl
        ld      hl,(dma_buffer_address)
        pop     bc
        add     hl,bc
        ld      (dma_buffer_address),hl
        pop     bc

;==============================================================================
; transfer_words
; Move BC words within one 64 KB block. The addresses are in dma_host_program.
; D = 0 and E = length - 1 of the last burst, BC = number of full bursts before it.
;==============================================================================
transfer_words:
        xor     a
        ld      d,a
        ld      e,a
        or      c
        jr      nz,transfer_partial             ; low byte is 0: a multiple of 256 words
        ld      a,b                             ; BC = words / 64
        ld      b,c
        add     a,a
        rl      b
        add     a,a
        rl      b
        ld      c,a
        jr      transfer_start
transfer_partial:
        ld      a,c
        dec     a
        or      b
        jr      z,transfer_single_word          ; exactly one word
        ld      d,6                             ; divide by 64, remainder in E
        ld      e,0
        xor     a
transfer_divide:
        rr      b
        rr      c
        rr      e
        dec     d
        jp      nz,transfer_divide
        srl     e
        srl     e
        ld      a,e
        or      a
        jr      z,transfer_start
        dec     a
        jr      nz,transfer_rest_length
        ld      e,DMA_BLOCK_WORDS + 1           ; the DMA cannot move a single word:
        dec     bc                              ; one burst less and 65 words at the end
transfer_rest_length:
        dec     e
transfer_start:
        push    de
        push    bc
        ld      hl,DMA_BLOCK_WORDS - 1
        ld      (dma_host_length),hl
        ld      hl,dma_host_program
        ld      b,DMA_HOST_PROGRAM_SIZE
        ld      c,0
        otir
        pop     bc
        ld      a,c
        or      b
        jp      z,transfer_rest                 ; no full bursts
        ld      b,c
        ld      c,0
        ld      a,DMA_ENABLE
        ld      d,DMA_FORCE_READY
        ld      e,DMA_CONTINUE
        jr      transfer_enable
transfer_continue:
        out     (c),d
        out     (c),e
transfer_enable:
        out     (c),a
        djnz    transfer_continue
transfer_rest:
        pop     bc
        ld      a,b
        or      c
        scf
        ret     z                               ; nothing left
        ld      a,(host_dma_direction)
        and     DMA_WR0_NO_ADDRESS              ; only the length follows
        out     (PORT_DMA),a
        ld      a,c
        out     (PORT_DMA),a
        ld      a,b
        out     (PORT_DMA),a
        ld      a,DMA_FORCE_READY
        out     (PORT_DMA),a
        ld      a,DMA_CONTINUE
        out     (PORT_DMA),a
        ld      a,DMA_ENABLE
        out     (PORT_DMA),a
        scf
        ret
enable_dma:
        ld      a,DMA_ENABLE
        out     (PORT_DMA),a
        ret

;==============================================================================
; transfer_single_word
; Move one word. The DMA moves at least two words. When fetching, the extra word
; does no harm in the buffer. When sending, dma_single_template describes the trick.
;==============================================================================
transfer_single_word:
        ld      iy,dma_host_program
        ld      (iy+dma_host_length - dma_host_program),c ; length - 1 = 1
        ld      (iy+dma_host_length - dma_host_program + 1),b
        ld      hl,dma_host_program
        ld      b,DMA_HOST_PROGRAM_SIZE
        ld      c,0
        otir
        ld      a,(host_dma_direction)
        cp      DMA_BUFFER_TO_HOST
        jr      nz,single_word_start
        push    ix
        ld      ix,dma_single_program
        ld      a,(iy+dma_host_address - dma_host_program)
        ld      (ix+3),a
        ld      a,(iy+dma_host_address - dma_host_program + 1)
        ld      (ix+4),a
        ld      e,(iy+dma_buffer_address - dma_host_program)
        ld      d,(iy+dma_buffer_address - dma_host_program + 1)
        dec     de                              ; start one word before
        ld      (ix+0ah),e
        ld      (ix+0bh),d
        ld      de,1
        ld      (ix+5),e
        ld      (ix+6),d
        ld      hl,dma_single_program
        ld      b,DMA_SINGLE_PROGRAM_SIZE
        otir
        pop     ix
single_word_start:
        call    enable_dma
        ret

;##############################################################################
; CTC: sector position and timeouts
;##############################################################################

;==============================================================================
; init_ctc
; In:   L = interrupt vector of CTC0
;==============================================================================
init_ctc:
        ld      a,SYNC_OFF
        ld      (index_seen),a
        ld      (next_sector),a
        ld      a,l                             ; bit 0 = 0: vector
        out     (PORT_CTC0),a
        ld      a,CTC_RESET
        out     (PORT_CTC0),a
        out     (PORT_CTC1),a
        out     (PORT_CTC2),a
        out     (PORT_CTC3),a
        ret

;==============================================================================
; isr_sector_pulse
; CTC0 interrupt: a sector pulse has passed.
;==============================================================================
isr_sector_pulse:
        push    af
        ld      a,(next_sector)
        inc     a
        jr      z,sector_pulse_done             ; not synchronized
        cp      (ix+DRV_SECTORS)
        jr      c,sector_pulse_store
        ld      a,(pulse_overflows)
        inc     a
        ld      (pulse_overflows),a
        ld      a,0
sector_pulse_store:
        ld      (next_sector),a
sector_pulse_done:
        ld      a,CTC_RESET                     ; the index pulse is not needed any more
        out     (PORT_CTC1),a
        pop     af
        ei
        reti

;==============================================================================
; isr_index_pulse
; CTC1 interrupt: the index pulse has passed, sector 0 follows. Starts counting
; sector pulses.
;==============================================================================
isr_index_pulse:
        push    af
        ld      a,(index_seen)
        inc     a
        jr      z,index_pulse_done              ; nobody is waiting
        ld      a,0
        ld      (next_sector),a
        ld      a,(pulse_overflows)
        inc     a
        ld      (pulse_overflows),a
        ld      a,CTC_COUNT_PULSES
        out     (PORT_CTC0),a
        ld      a,1                             ; interrupt on every pulse
        out     (PORT_CTC0),a
index_pulse_done:
        pop     af
        ei
        reti

;==============================================================================
; isr_ctc2_unused
; CTC2 is never started. Stop it if it interrupts anyway.
;==============================================================================
isr_ctc2_unused:
        push    af
        ld      a,CTC_RESET
        out     (PORT_CTC2),a
        pop     af
        ei
        reti

;==============================================================================
; isr_timeout_tick
; CTC3 interrupt: one tick of the timeout timer. Sets timeout_flag at the end.
;==============================================================================
isr_timeout_tick:
        push    af
        ld      a,(timeout_tick)
        inc     a
        ld      (timeout_tick),a
        cp      TIMEOUT_TICKS
        jr      c,timeout_tick_done
        ld      a,CTC_RESET
        out     (PORT_CTC3),a
        ld      a,1
        ld      (timeout_flag),a
timeout_tick_done:
        pop     af
        ei
        reti

;==============================================================================
; wait_for_sector
; Wait until sector A is the next one to start.
; In:   A = sector
; Out:  ZF = 0  timeout, no index pulse or the sector was not reached
;==============================================================================
wait_for_sector:
        ld      b,a
        ld      a,CTC_COUNT_PULSES              ; synchronize to the index first
        out     (PORT_CTC1),a
        ld      a,1
        out     (PORT_CTC1),a
        xor     a
        ld      (index_seen),a
        ld      (pulse_overflows),a
        call    start_timeout
wait_sector_poll:
        ld      a,(next_sector)
        cp      b
        jr      z,wait_sector_found
        ld      a,(timeout_flag)
        or      a
        jr      z,wait_sector_poll
        call    stop_timeout
        ld      a,SYNC_OFF
        ld      (index_seen),a
        ld      (next_sector),a
        ld      a,CTC_RESET
        out     (PORT_CTC0),a
        ret
wait_sector_found:
        call    stop_timeout
        ld      a,SYNC_OFF
        ld      (index_seen),a
        ld      (next_sector),a
        ld      a,CTC_RESET
        out     (PORT_CTC0),a
        ret

;==============================================================================
; start_timeout
; Start a timeout period of TIMEOUT_TICKS * 256 * 255 CPU clocks (0.54 s at 5.56 MHz).
; timeout_flag becomes 1 at the end.
;==============================================================================
start_timeout:
        ld      a,0
        ld      (timeout_flag),a
        ld      (timeout_tick),a
        ld      a,CTC_TIMER_256
        out     (PORT_CTC3),a
        ld      a,255
        out     (PORT_CTC3),a
        ret

;==============================================================================
; stop_timeout
; Stop the timer. The flags are preserved.
;==============================================================================
stop_timeout:
        di
        ld      a,CTC_RESET
        out     (PORT_CTC3),a
        ei
        ret

;##############################################################################
; PIO
;##############################################################################

;==============================================================================
; init_pio
; Set up both PIO ports. Entered by a jump, because the RAM is not tested yet.
; In:   L = interrupt vector of port A, DE = address to continue at
;==============================================================================
init_pio:
        ld      a,PIO_MODE_CONTROL
        out     (PORT_PIOA_CTRL),a
        ld      a,PIOA_INPUTS
        out     (PORT_PIOA_CTRL),a
        ld      a,l                             ; bit 0 = 0: vector
        out     (PORT_PIOA_CTRL),a
        ld      a,PIO_INT_ENABLE
        out     (PORT_PIOA_CTRL),a
        ld      a,PIO_INT_MASK
        out     (PORT_PIOA_CTRL),a
        xor     a
        out     (PORT_PIOA_DATA),a
        ld      a,PIO_MODE_CONTROL
        out     (PORT_PIOB_CTRL),a
        ld      a,PIOB_INPUTS
        out     (PORT_PIOB_CTRL),a
        ex      de,hl
        jp      (hl)

;==============================================================================
; isr_read_error
; PIO port A interrupt: the hardware found a CRC error while reading.
;==============================================================================
isr_read_error:
        push    af
        ld      a,1
        ld      (read_error_flag),a
        pop     af
        ei
        reti

; Remainder of the 8 KB EPROM image is erased.
        ds      EPROM_SIZE - $, 0ffh
