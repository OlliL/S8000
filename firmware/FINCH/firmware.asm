;##############################################################################
; CDC Finch 9410 disk drive - firmware of the drive processor
;
; CPU:    Intel 8749 (MCS-48), 10 MHz crystal, U30 on the main board
;         1 machine cycle = 15 clocks = 1.5 us; 1 timer tick = 48 us;
;         1 timer overflow = 12.3 ms
; Image:  2 KB, internal EPROM, part number 77667595
; Build:  make (asm48.py); the result must stay identical to firmware.bin
;
; This source was reconstructed from the EPROM image. All names and comments
; are ours, not CDC's. The drive schematic is known only in small parts, so the
; meaning of the port pins follows from the code alone. Points marked UNVERIFIED
; are guesses.
;
; How it works
;   Two free running 14-bit counters describe a seek. Both only count up, in
;   either direction:
;     r6:T    commanded: step pulses of the controller, counted by the
;             timer/counter at input T1
;     r4:r5   real: track crossings, counted by the external interrupt
;   Their difference is the number of tracks still to go. A seek starts when they
;   differ and ends when they are equal. Step pulses that arrive during a seek
;   just move the target.
;
;   reset -> self test -> spin-up -> find track 0 -> calibrate speed -> main_loop
;
; Conventions
;   F0 = 1   the routine failed. drive_error has switched the outputs off
;   F1 = 1   set by the interrupt at every track crossing
;   r2:r3    16-bit result (high:low)
;   The code never uses register bank 1.
;   Every page ends with a jump to restart and holds a byte that makes its
;   checksum right.
;##############################################################################

;------------------------------------------------------------------------------
; BUS, inputs. A normal idle drive shows ON_TRACK = 1, GUARD_BAND = 0, SERVO_OK = 1.
;------------------------------------------------------------------------------
BUS_SETTLED:        equ 01h     ; must become 1 within 23 ms after a seek; index or
                                ; on-cylinder signal (UNVERIFIED)
BUS_ON_TRACK:       equ 02h     ; head is near the middle of a track
BUS_GUARD_BAND:     equ 04h     ; head is over a guard band, outside the tracks
BUS_SERVO_OK:       equ 08h     ; servo signal is present
BUS_SPEED:          equ 10h     ; motor speed signal, 4 pulses per revolution
BUS_NO_TEST:        equ 20h     ; 0 = test mode, seek all the time
BUS_RETURN_TO_ZERO: equ 40h     ; command from the controller
BUS_INWARD:         equ 80h     ; step direction, 1 = towards higher tracks;
                                ; stored in U48 with every step pulse

;------------------------------------------------------------------------------
; P1, outputs. Seek and creep: speed value for the DAC. Track following: track / 8,
; probably to set the write current for the zone (UNVERIFIED).
;------------------------------------------------------------------------------
SPEED_STOP:         equ 80h     ; bit 7 probably selects a low range (UNVERIFIED)
SPEED_CREEP_FIND:   equ 0bch    ; creep while looking for track 0
SPEED_CREEP_RETURN: equ 13h     ; creep over the last tracks to the guard band

;------------------------------------------------------------------------------
; P2, outputs. P2_SEEK and P2_FOLLOW together select the servo mode:
;   FOLLOW SEEK = 0 0 creep, 0 1 seek, 1 1 follow the track, 1 0 off
;------------------------------------------------------------------------------
P2_BUSY:            equ 01h     ; 0 = idle on track; probably makes READY (UNVERIFIED)
P2_TRACK_0:         equ 02h     ; 1 = on track 0
P2_GAIN_RESET:      equ 04h     ; 1 = reset the external speed gain counter
P2_WATCHDOG:        equ 08h     ; must keep changing
P2_SEEK:            equ 10h
P2_FOLLOW:          equ 20h
P2_GAIN_STEP:       equ 40h     ; pulse = next step of the speed gain counter
P2_OUTWARD:         equ 80h     ; seek and creep: 1 = towards track 0
P2_EVEN_TRACK:      equ 80h     ; track following: phase of the servo signal
P2_OFF:             equ P2_OUTWARD | P2_GAIN_STEP | P2_FOLLOW | P2_BUSY
P2_TEST_FAILED:     equ P2_OUTWARD | P2_GAIN_STEP | P2_SEEK | P2_BUSY

;------------------------------------------------------------------------------
; Constants
;------------------------------------------------------------------------------
LAST_TRACK:         equ 604                 ; 605 tracks, 0 to 604
RETURN_CREEP_TRACKS: equ 11                 ; the last tracks to 0 are done slowly
ERROR_COUNT_START:  equ 0fah                ; 5 errors allowed, the 6th is fatal
STATUS_TOLERANCE:   equ 80h                 ; 128 bad samples of one kind
; Rounds of the speed check (57 us) for one revolution
SPEED_ROUNDS_MIN:   equ 285                 ; 16.2 ms, 3690 r/min
SPEED_ROUNDS_MAX:   equ 299                 ; 17.0 ms, 3520 r/min
SPIN_UP_ROUNDS_MAX: equ 322                 ; 18.4 ms, 3270 r/min

;------------------------------------------------------------------------------
; RAM. 16-bit values: high byte first.
;------------------------------------------------------------------------------
zero_search:        equ 18h     ; 1 = track 0 search has already been tried
direction:          equ 19h     ; bit 7 = inward (as BUS_INWARD), bit 6 = return to zero
DIR_RETURN:         equ 40h
count_save_hi:      equ 1ah     ; commanded count while the timer is needed; then the
count_save_lo:      equ 1bh     ; crossings at the end of the speed measurement
gain_steps:         equ 1ch     ; calibrated speed gain
stay_at_zero:       equ 1dh     ; not 0 = do not go back to error_track
error_track_hi:     equ 1eh     ; track at the last error
error_track_lo:     equ 1fh
error_count:        equ 20h     ; counts up, fatal when it overflows, see drive_error
unused_count:       equ 21h     ; only written
guard_count:        equ 22h     ; bad status samples while idle: guard band,
no_servo_count:     equ 23h     ; no servo signal,
off_track_count:    equ 24h     ; not on track
start_count_hi:     equ 25h     ; real count at the start of the seek
start_count_lo:     equ 26h
track_hi:           equ 27h     ; current track
track_lo:           equ 28h
limit_count_hi:     equ 29h     ; count at which track 0 or 604 is reached
limit_count_lo:     equ 2ah
unused_2b:          equ 2bh     ; only written
speed_min_lo:       equ 2ch     ; speed limits, negative round counts, LOW byte first
speed_min_hi:       equ 2dh
speed_max_lo:       equ 2eh
speed_max_hi:       equ 2fh
starting:           equ 31h     ; not 0 = speed check ignores step pulses and commands
last_bus:           equ 32h     ; BUS at the last edge of the speed signal
RAM_END:            equ 7fh

;==============================================================================
; Reset and interrupt vectors
;==============================================================================
reset:
        nop
        jmp     restart
external_int:
        jmp     track_crossing
unused_vector:
        jmp     track_crossing              ; not reachable

; Overflow of the step pulse counter: carry into the high byte.
timer_int:
        inc     r6
        retr

;==============================================================================
; Track crossing interrupt
;==============================================================================

; Count a track crossing in r4:r5 and set F1. Also gives a pulse at the PROG pin;
; its use is unknown (perhaps a test point).
track_crossing:
        mov     r7,a                        ; save A
        inc     r5
        mov     a,r5
        jnz     crossing_flag
        inc     r4
crossing_flag:
        clr     f1
        cpl     f1
        mov     a,#99h                      ; value has no known use
        orld    p5,a
        mov     a,r7
        retr

;==============================================================================
; Main program
;==============================================================================

; Full restart with self test. Also reached after errors that cannot be handled and
; from the end of every page if the program runs away.
restart:
        clr     a
        mov     psw,a
        jmp     self_test

; Idle on a track. Watch servo status and spindle speed, start a seek when step pulses
; arrive and obey Return To Zero.
main_loop:
        mov     r0,#error_count
        mov     @r0,#ERROR_COUNT_START      ; an idle round clears the error count
        en      tcnti
        ins     a,bus
        anl     a,#BUS_ON_TRACK | BUS_GUARD_BAND | BUS_SERVO_OK
        xrl     a,#BUS_ON_TRACK | BUS_SERVO_OK
        jz      main_ready
        call    count_bad_status
        jmp     main_check_error
main_ready:
        anl     p2,#~P2_BUSY                ; idle, on track
        call    check_speed                 ; returns early when a step pulse arrives
        jf0     restart                     ; wrong speed: start again
        mov     a,t
        xrl     a,r5                        ; step pulses waiting?
        jz      main_check_return
        call    host_seek
main_check_error:
        jf0     main_recover
main_check_return:
        ins     a,bus
        anl     a,#BUS_RETURN_TO_ZERO
        jz      main_loop
        mov     r0,#direction
        mov     @r0,#0
        call    return_to_zero
        jf0     main_recover
        jmp     main_loop

; After an error: set the speed gain again, look for track 0 and go back to the old track.
main_recover:
        orl     p2,#P2_GAIN_RESET
        mov     r0,#gain_steps
        mov     a,@r0
        nop
        anl     p2,#~P2_GAIN_RESET

; Repeat the calibrated number of gain steps. 0 would give 256 pulses.
restore_gain:
        anl     p2,#~P2_GAIN_STEP
        dec     a
        orl     p2,#P2_GAIN_STEP
        jnz     restore_gain
        call    start_drive
        jf0     restart                     ; recovery failed: self test and power-up again
        mov     r0,#stay_at_zero
        mov     a,@r0
        jnz     main_loop                   ; stay at track 0
        stop    tcnt                        ; add the old track to the commanded count
        mov     r0,#error_track_lo
        mov     a,t
        add     a,@r0
        mov     t,a
        dec     r0
        mov     a,r6
        addc    a,@r0
        mov     r6,a
        mov     a,#BUS_INWARD
        call    seek_in_direction
        jf0     restart
        jmp     main_loop

;==============================================================================
; Seek and error handling
;==============================================================================

; Seek to the commanded count and settle.
; In:   A = direction (BUS_INWARD or 0)
seek_in_direction:
        mov     r1,#direction
        mov     @r1,a
        call    prepare_seek
        en      i
        call    tracks_to_go
        call    seek
        call    finish_seek
        ret

; Switch the servo off and set F0. Remember the track, so that main_recover can go back
; to it, unless the drive was at track 0 or in a guard band. Callers load r0 and A with
; a number for the cause, but it is not used.
; error_count starts at 0 after the self test and at ERROR_COUNT_START when idle; its
; overflow is fatal. In practice this needs 256 errors in a row during power-up,
; because main_recover restarts the program, and so clears the count, as soon as the
; recovery fails.
drive_error:
        mov     r0,#stay_at_zero
        ins     a,bus
        jb2     error_in_guard_band         ; BUS_GUARD_BAND
        jmp     error_on_tracks
error_in_guard_band:
        mov     a,#0ffh
        jmp     error_save_track
error_on_tracks:
        mov     a,#0
error_save_track:
        mov     @r0,a
        mov     r0,#track_hi
        mov     r1,#error_track_hi
        mov     a,@r0
        mov     @r1,a
        inc     r0
        inc     r1
        jnz     error_copy_low
        mov     a,@r0
        jnz     error_copy_low
        mov     r0,#stay_at_zero
        mov     a,#0ffh                     ; track 0: nothing to go back to
        mov     @r0,a
        jmp     error_outputs_off
error_copy_low:
        mov     a,@r0
        mov     @r1,a
error_outputs_off:
        mov     a,#P2_OFF
        outl    p2,a
        dis     i
        dis     tcnti
        clr     f0                          ; F0 = 1
        cpl     f0
        mov     r0,#error_count
        mov     a,@r0
        inc     a
        jz      fatal_error
        mov     @r0,a
        mov     r0,#direction
        mov     @r0,#0
        mov     r0,#zero_search
        mov     @r0,#0
        ret

; Only the watchdog is served. Nothing but power-off or reset ends this loop.
fatal_error:
        call    watchdog_delay
        jmp     fatal_error

;==============================================================================
; Speed calibration
;==============================================================================

; Seek over all tracks inward, then outward, and measure the speed. While it is too
; low, step the external gain counter and repeat.
; Out:  F0 = 1  error
calibrate_speed:
        clr     f0
        stop    tcnt
        call    command_full_stroke         ; target: track 604
        mov     a,#BUS_INWARD
        mov     r1,#direction
        mov     @r1,a
        call    prepare_seek
        en      i
        call    tracks_to_go
        call    calibration_seek
        jf0     calibrate_in_result         ; measured too slow, or error
calibrate_outward:
        clr     f0
        stop    tcnt
        clr     a
        mov     r4,a
        mov     r5,a
        mov     a,#0
        mov     r1,#direction
        mov     @r1,a
        call    prepare_seek
        en      i
        call    tracks_to_go
        call    calibration_seek
        jf0     calibrate_out_result
        call    return_to_zero              ; all good, go to track 0
        ret

calibrate_in_result:
        jz      calibrate_speed             ; A = 0: one more gain step was made, repeat
        ret

calibrate_out_result:
        jz      calibrate_outward
        ret

;==============================================================================
; ROM checksum, page 0
;==============================================================================

; The checksum routine is repeated in every page, because movp reads only its own
; page. A = rl(A xor byte) over all 256 bytes, then xor page number; the result
; must be 0. The pages are chained.
checksum_page_0:
        mov     r1,a
        mov     a,r0
        movp    a,@a
        xrl     a,r1
        rl      a
        djnz    r0,checksum_page_0
        xrl     a,#0
        jmp     checksum_page_1
        db      0e1h                        ; makes the checksum of page 0 right
        org     00feh                       ; end of the page, zeros before it
        jmp     restart                     ; catch a runaway program

;==============================================================================
; Seek
;==============================================================================

; Run a seek until the commanded count is reached. Step pulses may still arrive.
; The caller has set the direction and the limits.
; Out:  F0 = 1  error
seek:
        call    tracks_to_limit
        jb7     seek_return_to_zero         ; target is outside tracks 0 to 604
        mov     r1,#direction
        mov     a,@r1
        xrl     a,#BUS_INWARD
        orl     a,#P2_SEEK | P2_BUSY
        outl    p2,a

; Main loop of a seek: check the servo, look at the target again, set the speed.
seek_loop:
        ins     a,bus
        anl     a,#BUS_GUARD_BAND | BUS_SERVO_OK
        xrl     a,#BUS_SERVO_OK
        jz      seek_status_ok
        call    check_servo_status
        jf0     seek_exit
seek_status_ok:
        call    tracks_to_limit
        jb7     seek_past_limit             ; target has moved outside the tracks
        call    tracks_to_go
        jnz     seek_not_last               ; A = 0: one track left
        mov     a,r2
        jz      seek_last_track
seek_not_last:
        mov     a,r3
        jnz     seek_overshoot_check
        mov     a,r2
        jz      seek_failed                 ; 0 left, but the last crossing was missed
seek_overshoot_check:
        mov     a,r2
        jb7     seek_failed
        call    set_speed
        jmp     seek_loop

; One track to go: lowest speed and wait for the crossing.
seek_last_track:
        mov     a,#speed_table_1 - speed_table
        movp3   a,@a
        outl    p1,a
        mov     r0,#0
        mov     r1,#40h
        clr     f1
seek_wait_crossing:
        jf1     seek_arrived
        ins     a,bus
        anl     a,#BUS_GUARD_BAND | BUS_SERVO_OK
        xrl     a,#BUS_SERVO_OK
        jz      seek_wait_next
        call    check_servo_status
        jf0     seek_exit
seek_wait_next:
        djnz    r0,seek_wait_crossing
        djnz    r1,seek_wait_crossing
        jmp     seek_failed                 ; no crossing in time
seek_arrived:
        dis     i
        mov     a,#SPEED_STOP
        outl    p1,a
        call    update_track                ; new track number
        jf0     seek_return_to_zero
        mov     a,r3                        ; low byte of the track: even or odd
        rr      a
        cpl     a
        anl     a,#P2_EVEN_TRACK
        orl     a,#P2_FOLLOW | P2_SEEK | P2_BUSY
        outl    p2,a
        ret

; Step pulses beyond track 0 or 604: stop and return to track 0.
seek_past_limit:
        mov     a,#SPEED_STOP
        outl    p1,a
        mov     r0,#0
seek_brake_delay:
        nop
        djnz    r0,seek_brake_delay
        call    update_track
seek_return_to_zero:
        call    return_to_zero
        ret

seek_failed:
        call    drive_error
seek_exit:
        ret

; r2:r3 = limit_count - commanded count. Negative: the target is outside the tracks.
; Reads the counter again if it overflowed in between.
tracks_to_limit:
        jtf     limit_read_count
limit_read_count:
        mov     a,t
        cpl     a
        add     a,#1
        mov     r3,a
        mov     a,r6
        jtf     tracks_to_limit
        cpl     a
        addc    a,#0
        mov     r2,a
        mov     r0,#limit_count_lo
        mov     a,r3
        add     a,@r0
        mov     r3,a
        dec     r0
        mov     a,r2
        addc    a,@r0
        mov     r2,a
        ret

;==============================================================================
; Status checks
;==============================================================================

; Called when the status is bad during a seek. Reads it twice, to ignore glitches.
; Out:  F0 = 1  really bad
check_servo_status:
        clr     f0
        ins     a,bus
        jb2     status_guard_band           ; BUS_GUARD_BAND
        jb3     status_exit                 ; BUS_SERVO_OK
        ins     a,bus
        jb3     status_exit                 ; BUS_SERVO_OK
        call    drive_error
status_exit:
        ret

status_guard_band:
        ins     a,bus
        jb2     status_bad                  ; BUS_GUARD_BAND
        ret

status_bad:
        call    drive_error
        ret

; r2:r3 = commanded count - real count.
; Out:  A = 0  exactly one track left
tracks_to_go:
        clr     f1                          ; a crossing during the calculation repeats it
        mov     a,r5
        cpl     a
        add     a,#1
        mov     r3,a
        mov     a,r4
        jf1     tracks_to_go
        cpl     a
        addc    a,#0
        mov     r2,a
        jtf     to_go_read_count
to_go_read_count:
        mov     a,t
        add     a,r3
        mov     r0,a
        mov     a,r6
        jtf     to_go_read_count
        addc    a,r2
        mov     r2,a
        mov     a,r0
        mov     r3,a
        mov     a,r2
        orl     a,r3
        dec     a                           ; (r2 or r3) - 1
        ret

; Idle drive with bad status. Each kind has its own counter; the 128th bad sample
; is an error.
count_bad_status:
        ins     a,bus
        jb3     bad_not_servo               ; BUS_SERVO_OK
        mov     r0,#no_servo_count
        inc     @r0
        mov     a,@r0
        jz      bad_status_error
        ret

bad_not_servo:
        jb2     bad_guard_band              ; BUS_GUARD_BAND
        jmp     bad_off_track
bad_guard_band:
        mov     r0,#guard_count
        inc     @r0
        mov     a,@r0
        jz      bad_status_error
        ret

bad_off_track:
        jb1     bad_status_exit             ; BUS_ON_TRACK
        mov     r0,#off_track_count
        inc     @r0
        mov     a,@r0
        jz      bad_status_error
bad_status_exit:
        ret

bad_status_error:
        orl     p2,#P2_BUSY
        mov     r0,#0d4h                    ; number for the cause, not used
        mov     a,#0ch
        call    drive_error
        ret

; Put track / 8 on P1 while following a track.
set_track_zone:
        orl     p2,#P2_FOLLOW
        mov     r0,#track_hi
        mov     a,@r0
        rr      a
        rr      a
        rr      a
        anl     a,#60h                      ; bits 9-8 of the track
        mov     r1,a
        inc     r0
        mov     a,@r0
        rr      a
        rr      a
        rr      a
        anl     a,#1fh                      ; bits 7-3 of the track
        orl     a,r1
        outl    p1,a
        ret

;==============================================================================
; ROM checksum, page 1
;==============================================================================
checksum_page_1:
        mov     r1,a
        mov     a,r0
        movp    a,@a
        xrl     a,r1
        rl      a
        djnz    r0,checksum_page_1
        xrl     a,#1
        jmp     checksum_page_2
        db      12h                         ; makes the checksum of page 1 right
        org     01feh                       ; end of the page, zeros before it
        jmp     restart                     ; catch a runaway program

;==============================================================================
; Find track 0
;==============================================================================

; First positioning after spin-up. The heads start outside the outer guard band and
; creep inward: guard band, end of the guard band, first crossing = track 0. If no
; guard band comes, the heads were already over the tracks. They then go outward
; through the guard band, and the search starts again.
; Out:  F0 = 1  error; else track, counters and P2 are set for track 0
find_track_0:
        clr     f0
        mov     a,#P2_OFF
        outl    p2,a
        clr     a
        mov     t,a
        mov     r0,#50h                     ; 80 overflows = 1 s
        dis     tcnti
        strt    t
find_wait_tick:
        jtf     find_wait_overflow
        jmp     find_wait_tick
find_wait_overflow:
        djnz    r0,find_wait_tick
        stop    tcnt
        ins     a,bus
        anl     a,#BUS_GUARD_BAND
        jz      find_check_first
        call    leave_guard_band
        jf0     find_exit
find_check_first:
        mov     r0,#zero_search
        mov     a,@r0
        jz      find_go_inward
        ins     a,bus
        jb1     find_from_tracks            ; BUS_ON_TRACK: over the tracks
find_go_inward:
        mov     @r0,#1
        mov     a,#SPEED_CREEP_FIND
        outl    p1,a
        mov     a,#P2_BUSY                  ; creep inward
        outl    p2,a
        en      i
        mov     r0,#0
        mov     r1,#80h
find_wait_guard_band:
        ins     a,bus
        jb2     find_in_guard_band          ; BUS_GUARD_BAND
        anl     a,#BUS_SERVO_OK
        xrl     a,#BUS_SERVO_OK
        jnz     find_error
        djnz    r0,find_wait_guard_band
        djnz    r1,find_wait_guard_band
find_from_tracks:
        call    cross_guard_band
        jf0     find_exit
        jmp     find_track_0
find_in_guard_band:
        mov     r0,#80h
        mov     r1,#0
find_wait_guard_end:
        ins     a,bus
        jb2     find_guard_next             ; BUS_GUARD_BAND
        jmp     find_wait_track
find_guard_next:
        djnz    r1,find_wait_guard_end
        djnz    r0,find_wait_guard_end
find_error:
        call    drive_error
        ret

find_wait_track:
        clr     f1
        mov     r0,#0
        mov     r1,#80h
find_wait_crossing:
        jf1     find_at_track_0
        djnz    r0,find_wait_crossing
        djnz    r1,find_wait_crossing
        call    drive_error
        ret

find_at_track_0:
        mov     a,#P2_EVEN_TRACK | P2_FOLLOW | P2_SEEK | P2_BUSY
        outl    p2,a
        clr     a                           ; counters and track = 0
        mov     r4,a
        mov     r5,a
        mov     r6,a
        mov     t,a
        mov     r0,#track_hi
        mov     @r0,a
        inc     r0
        mov     @r0,a
        call    set_track_zone
        call    settle
        jf0     find_exit
        mov     r1,#14h                     ; delay 11 ms
        mov     r0,#0
find_final_delay:
        djnz    r0,find_final_delay
        djnz    r1,find_final_delay
        en      tcnti
        strt    cnt                         ; now count step pulses
find_exit:
        ret

; Creep outward until the guard band ends.
leave_guard_band:
        call    creep_outward
        jmp     cross_wait_end

; Creep outward to the guard band and through it.
cross_guard_band:
        call    creep_outward
cross_wait_start:
        ins     a,bus
        jb2     cross_in_band               ; BUS_GUARD_BAND
        djnz    r0,cross_wait_start
        djnz    r1,cross_wait_start
        jmp     cross_error
cross_in_band:
        mov     r0,#0
        mov     r1,#80h
cross_wait_end:
        ins     a,bus
        jb2     cross_end_next              ; BUS_GUARD_BAND
        ret

cross_end_next:
        djnz    r0,cross_wait_end
        djnz    r1,cross_wait_end
cross_error:
        call    drive_error
        ret

creep_outward:
        mov     a,#P2_OUTWARD | P2_BUSY
        outl    p2,a
        mov     a,#SPEED_CREEP_FIND
        outl    p1,a
        mov     r0,#0
        mov     r1,#0
        ret

;==============================================================================
; Settling
;==============================================================================

; Follow the track for 25 rounds, about 3.5 ms, with good status. Ends early when a
; step pulse or Return To Zero arrives. Then clear the counters for bad status
; and set the track 0 output.
settle:
        mov     r2,#3                       ; the third sample in a guard band is an error
        mov     r0,#25
settle_loop:
        call    watchdog_delay
        ins     a,bus
        jb3     settle_check_guard          ; BUS_SERVO_OK
settle_error:
        call    drive_error
        ret

settle_check_guard:
        jb2     settle_guard_seen           ; BUS_GUARD_BAND
settle_check_command:
        mov     a,t
        xrl     a,r5
        jnz     settle_exit
        ins     a,bus
        anl     a,#BUS_RETURN_TO_ZERO
        jz      settle_next
        ret

settle_next:
        djnz    r0,settle_loop
clear_status_counts:
        mov     a,#STATUS_TOLERANCE
        mov     r0,#unused_count
        mov     @r0,a
        inc     r0
        mov     @r0,a
        inc     r0
        mov     @r0,a
        inc     r0
        mov     @r0,a
        mov     r0,#track_hi
        mov     a,@r0
        inc     r0
        orl     a,@r0
        jnz     not_track_0
        orl     p2,#P2_TRACK_0
        jmp     settle_exit
not_track_0:
        anl     p2,#~P2_TRACK_0
settle_exit:
        ret

settle_guard_seen:
        dec     r2
        mov     a,r2
        jnz     settle_check_command
        jmp     settle_error

; Pulse the watchdog output and wait, about 0.11 ms in all.
watchdog_delay:
        anl     p2,#~P2_WATCHDOG
        mov     a,#0dh
watchdog_wait:
        dec     a
        jz      watchdog_end
        jmp     watchdog_wait
watchdog_end:
        orl     p2,#P2_WATCHDOG
        ret

;==============================================================================
; ROM checksum, page 2
;==============================================================================
checksum_page_2:
        mov     r1,a
        mov     a,r0
        movp    a,@a
        xrl     a,r1
        rl      a
        djnz    r0,checksum_page_2
        xrl     a,#2
        jmp     checksum_page_3
        db      51h                         ; makes the checksum of page 2 right
        org     02feh                       ; end of the page, zeros before it
        jmp     restart                     ; catch a runaway program

;==============================================================================
; Speed table
;==============================================================================

; Speed value for the number of tracks to go: roughly the square root of the
; distance. Up to 2 tracks bit 7 is set (low range); from 97 tracks on the speed is
; constant. Entry 0 = stop.
speed_table:
        db      80h
speed_table_1:
        db      0adh,0e0h,0eh,12h,15h,17h,1ah
        db      1ch,1eh,20h,22h,24h,25h,27h,28h
        db      2ah,2bh,2dh,2eh,30h,31h,32h,33h
        db      35h,36h,37h,38h,39h,3ah,3bh,3ch
        db      3dh,3eh,3fh,40h,41h,42h,43h,44h
        db      45h,46h,47h,48h,48h,49h,4ah,4bh
        db      4ch,4ch,4dh,4eh,4fh,4fh,50h,51h
        db      52h,52h,53h,54h,54h,55h,56h,57h
        db      57h,58h,58h,59h,5ah,5ah,5bh,5ch
        db      5ch,5dh,5dh,5eh,5fh,5fh,60h,60h
        db      61h,61h,62h,63h,63h,64h,64h,65h
        db      65h,66h,66h,67h,67h,68h,68h,69h
        db      69h,6ah,6ah,6ah,6ah,6ah,6ah,6ah
        db      6ah,6ah,6ah,6ah,6ah,6ah,6ah,6ah
        db      6ah,6ah,6ah,6ah,6ah,6ah,6ah,6ah
        db      6ah,6ah,6ah,6ah,6ah,6ah,6ah,6ah
speed_table_max:
        db      6ah

;==============================================================================
; Speed and track number
;==============================================================================

; Set the seek speed for r2:r3 tracks to go.
set_speed:
        mov     a,r2
        jnz     set_full_speed
        mov     a,r3
        jb7     set_full_speed              ; more than 127
        movp    a,@a                        ; r3 = index; the table is in this page
        outl    p1,a
        ret

set_full_speed:
        mov     a,#speed_table_max - speed_table
        movp    a,@a
        outl    p1,a
        ret

; Add the crossings since the start of the seek to the track, or subtract them.
; Out:  r2:r3 = track_hi:track_lo = new track; F0 = 1  outside 0 to 604
update_track:
        clr     f0
        mov     r0,#start_count_lo          ; r2:r3 = -start_count
        mov     a,@r0
        cpl     a
        add     a,#1
        mov     r3,a
        dec     r0
        mov     a,@r0
        cpl     a
        addc    a,#0
        mov     r2,a
        mov     a,r5                        ; r2:r3 = crossings
        add     a,r3
        mov     r3,a
        mov     a,r4
        addc    a,r2
        mov     r2,a
        mov     r1,#direction
        mov     a,@r1
        jb7     update_inward               ; BUS_INWARD
        mov     a,r3
        cpl     a
        add     a,#1
        mov     r3,a
        mov     a,r2
        cpl     a
        addc    a,#0
        mov     r2,a
        mov     r0,#track_lo
        mov     a,@r0
        add     a,r3
        mov     r3,a
        mov     @r0,a
        dec     r0
        mov     a,@r0
        addc    a,r2
        jb7     update_outside              ; below track 0
        mov     @r0,a
        ret

update_inward:
        mov     r0,#track_lo
        mov     a,@r0
        add     a,r3
        mov     r3,a
        mov     @r0,a
        dec     r0
        mov     a,@r0
        addc    a,r2
        mov     @r0,a
        inc     r0
        mov     a,@r0
        add     a,#-(LAST_TRACK + 1) & 0ffh
        dec     r0
        mov     a,@r0
        addc    a,#-(LAST_TRACK + 1) >> 8 & 0ffh
        jc      update_outside
        ret

update_outside:
        cpl     f0
        ret

;==============================================================================
; ROM checksum, page 3
;==============================================================================
checksum_page_3:
        mov     r1,a
        mov     a,r0
        movp    a,@a
        xrl     a,r1
        rl      a
        djnz    r0,checksum_page_3
        xrl     a,#3
        jmp     checksum_page_4
        db      0a1h                        ; makes the checksum of page 3 right
        org     03feh                       ; end of the page, zeros before it
        jmp     restart                     ; catch a runaway program

;==============================================================================
; Speed measurement
;==============================================================================

; Part of the calibration seek: control the speed until r5 + r1 overflows.
; In:   r1 = 256 - number of crossings
run_to_crossing:
        ins     a,bus
        anl     a,#BUS_GUARD_BAND | BUS_SERVO_OK
        xrl     a,#BUS_SERVO_OK
        jz      run_status_ok
        call    check_servo_status
        jf0     run_exit
        jmp     run_status_ok
run_exit:
        ret

run_status_ok:
        call    tracks_to_limit
        jb7     run_error
        mov     a,r4
        jnz     run_error
        mov     a,r5
        add     a,r1
        jnc     run_continue
        ret

run_continue:
        call    tracks_to_go
        jnz     run_set_speed
        mov     a,r2
        jz      run_error
run_set_speed:
        mov     a,r2
        jb7     run_error
        call    set_speed
        jmp     run_to_crossing
run_error:
        mov     r0,#28h                     ; number for the cause, not used
        mov     a,#4
        call    drive_error
        ret

; Let the seek run for 22 ms (461 timer ticks) and save the real count at the end in
; count_save. The counter is needed as a timer meanwhile, so the commanded count
; is saved and restored.
measure_crossings:
        mov     a,r6
        mov     r0,#count_save_hi
        mov     @r0,a
        inc     r0
        mov     a,t
        mov     @r0,a
        mov     a,#-205 & 0ffh
        mov     t,a
        mov     r1,#2
        dis     tcnti
        strt    t
measure_loop:
        ins     a,bus
        anl     a,#BUS_GUARD_BAND | BUS_SERVO_OK
        xrl     a,#BUS_SERVO_OK
        jz      measure_check_time
        call    check_servo_status
        jf0     measure_error
        jmp     measure_check_time
measure_error:
        stop    tcnt
        en      tcnti
        ret

measure_check_time:
        jtf     measure_overflow
        jmp     measure_loop
measure_overflow:
        djnz    r1,measure_loop
        stop    tcnt
        en      tcnti
        mov     r0,#count_save_lo
        mov     a,@r0
        mov     t,a
        mov     a,r5                        ; save the result and restore r6:T
        mov     @r0,a
        dec     r0
        mov     a,@r0
        mov     r6,a
        mov     a,r4
        mov     @r0,a
        ret

; Return to zero, then seek to track 604.
zero_and_inward:
        call    return_to_zero
        jf0     zero_inward_exit
        call    command_full_stroke
        mov     a,#BUS_INWARD
        call    seek_in_direction
zero_inward_exit:
        ret

;==============================================================================
; Seek preparation
;==============================================================================

; limit_count = real count + number of tracks up to track 0 or 604.
; Out:  F0 = 1  the head is already at this limit
set_limit:
        mov     r1,#direction
        mov     a,@r1
        jb7     limit_inward                ; BUS_INWARD
        mov     r0,#track_hi
        mov     a,@r0
        mov     r2,a
        inc     r0
        mov     a,@r0
        mov     r3,a
        orl     a,r2
        jmp     limit_store
limit_inward:
        mov     r0,#track_lo
        mov     a,@r0
        cpl     a
        add     a,#1
        mov     r3,a
        dec     r0
        mov     a,@r0
        cpl     a
        addc    a,#0
        mov     r2,a
        mov     a,#LAST_TRACK & 0ffh
        add     a,r3
        mov     r3,a
        mov     a,#LAST_TRACK >> 8
        addc    a,r2
        mov     r2,a
        orl     a,r3
limit_store:
        jz      limit_reached
        mov     r1,#limit_count_lo
        mov     r0,#start_count_lo
        mov     a,@r0
        add     a,r3
        mov     @r1,a
        dec     r1
        dec     r0
        mov     a,@r0
        addc    a,r2
        mov     @r1,a
        ret

limit_reached:
        clr     f0
        cpl     f0
        ret

; Seek requested by step pulses. If new pulses have arrived at the end, start again
; with the direction that is valid then.
host_seek:
        call    prepare_host_seek
        jf0     host_step_outside
        en      i
        call    seek
        call    finish_seek
        jf0     host_seek_exit
        mov     a,t
        xrl     a,r5
        jnz     host_seek
        ret

; Step pulse outward at track 0 or inward at track 604: return to track 0.
host_step_outside:
        mov     r1,#unused_2b               ; written, never read
        mov     @r1,#6
        clr     f0
        mov     r0,#0
host_outside_delay:
        nop
        djnz    r0,host_outside_delay
        call    update_track
        call    return_to_zero
host_seek_exit:
        ret

;==============================================================================
; Self test: ports
;==============================================================================

; Write and read back patterns on P1 and P2.
; Out:  F0 = 1  error
test_ports:
        mov     a,#55h
        mov     r0,a                        ; pattern 55h on both ports
        outl    p1,a
        outl    p2,a
        cpl     a
        mov     r1,a
        in      a,p1
        xrl     a,r0
        jnz     test_ports_failed
        mov     a,r1
        in      a,p2
        xrl     a,r0
        jnz     test_ports_failed
        mov     a,r1                        ; pattern AAh on P1
        outl    p1,a
        mov     a,r0
        in      a,p1
        xrl     a,r1
        jnz     test_ports_failed
        mov     a,#0afh
        mov     r0,a
        outl    p2,a
        cpl     a
        in      a,p2
        xrl     a,r0
        jz      test_ports_exit
test_ports_failed:
        clr     f0
        cpl     f0
test_ports_exit:
        mov     a,#SPEED_STOP
        outl    p1,a
        mov     a,#P2_OUTWARD | P2_GAIN_STEP | P2_SEEK | P2_GAIN_RESET | P2_BUSY
        outl    p2,a
        ret

;==============================================================================
; ROM checksum, page 4
;==============================================================================
checksum_page_4:
        mov     r1,a
        mov     a,r0
        movp    a,@a
        xrl     a,r1
        rl      a
        djnz    r0,checksum_page_4
        xrl     a,#4
        jmp     checksum_page_5
        db      0a4h                        ; makes the checksum of page 4 right
        org     04feh                       ; end of the page, zeros before it
        jmp     restart                     ; catch a runaway program

;==============================================================================
; Calibration seek
;==============================================================================

; Seek over the whole disk, measure the crossings in 22 ms after the first 200
; tracks and compare. The count includes these 200.
; Inward 404 to 414, outward 394 to 414 crossings are good. Less: one more
; gain step. More: error.
; Out:  F0 = 0  good;  F0 = 1, A = 0  gain step made, repeat;
;       F0 = 1, A not 0  error
calibration_seek:
        call    tracks_to_limit
        jb7     calibration_outside
        mov     r1,#direction
        mov     a,@r1
        xrl     a,#BUS_INWARD
        orl     a,#P2_SEEK | P2_BUSY
        outl    p2,a
        mov     r1,#256 - 200
        call    run_to_crossing
        jf0     calibration_exit
        call    measure_crossings
        jf0     calibration_exit
        call    seek_loop                   ; finish the seek
        call    finish_seek                 ; settle
        jf0     calibration_exit
        mov     r1,#count_save_hi
        mov     a,@r1
        mov     r0,a
        inc     r1
        mov     a,@r1
        mov     r1,a
        mov     a,r0
        jz      speed_too_low               ; less than 256: too slow
        dec     a
        jnz     calibration_failed          ; 512 or more: too fast
        mov     a,#415 - 256 - 1
        cpl     a
        add     a,r1
        jc      calibration_failed          ; 415 or more: too fast
        mov     r0,#direction
        mov     a,@r0
        jb7     check_inward_speed          ; BUS_INWARD
        mov     a,r1
        cpl     a
        mov     r1,#394 - 256
        add     a,r1
        jc      speed_too_low
        jmp     calibration_exit
check_inward_speed:
        mov     a,r1
        cpl     a
        mov     r1,#404 - 256
        add     a,r1
        jnc     calibration_exit
speed_too_low:
        mov     r0,#gain_steps
        mov     a,@r0
        inc     a
        jb6     calibration_failed          ; no gain left after 63 steps
        mov     @r0,a
        mov     r1,#direction
        mov     a,@r1
        xrl     a,#BUS_INWARD
        orl     a,#P2_GAIN_STEP | P2_SEEK | P2_BUSY
        outl    p2,a
        anl     a,#~P2_GAIN_STEP
        outl    p2,a
        mov     r0,#direction
        mov     a,@r0
        jb7     repeat_from_zero            ; BUS_INWARD
        call    zero_and_inward
        jf0     calibration_exit
        clr     f0                          ; F0 = 1, A = 0: repeat
        cpl     f0
        clr     a
        ret

repeat_from_zero:
        call    return_to_zero
        jf0     calibration_exit
        clr     f0
        cpl     f0
        clr     a
calibration_exit:
        ret

calibration_failed:
        mov     r0,#6bh
        mov     a,#4
        call    drive_error
        ret

calibration_outside:
        mov     a,#SPEED_STOP
        outl    p1,a
        call    return_to_zero
        ret

;==============================================================================
; Self test: processor
;==============================================================================

; Test accumulator, carry and flags. Repeats until it succeeds.
test_processor:
        dis     i
        dis     tcnti
        stop    tcnt
        sel     rb0
        clr     c
        jc      test_processor_failed
        clr     a
        jnz     test_processor_failed
        dec     a
        jz      test_processor_failed
        mov     a,#0
        jnz     test_processor_failed
        mov     a,#0ffh
        jz      test_processor_failed
        add     a,#1
        jnz     test_processor_failed
        jnc     test_processor_failed
        clr     f0
        jf0     test_processor_failed
        cpl     f0
        jf0     test_flag_1
        jmp     test_processor_failed
test_flag_1:
        clr     f1
        jf1     test_processor_failed
        cpl     f1
        jf1     test_processor_ok
        jmp     test_processor_failed
test_processor_ok:
        clr     f0
        clr     f1
        ret

test_processor_failed:
        mov     a,#P2_TEST_FAILED
        outl    p2,a
        anl     a,#P2_TEST_FAILED
        mov     a,#SPEED_STOP
        outl    p1,a
        anl     p1,#SPEED_STOP
        jmp     test_processor

;==============================================================================
; End of a seek
;==============================================================================

; Wait for BUS_SETTLED and settle on the track. Not used during Return To Zero.
; Out:  F0 = 1  error
finish_seek:
        mov     r1,#direction
        mov     a,@r1
        jb6     finish_exit                 ; DIR_RETURN
        call    set_track_zone
        mov     r0,#0                       ; up to 23 ms
        mov     r1,#0ah
wait_settled:
        ins     a,bus
        jb0     seek_settled                ; BUS_SETTLED
        djnz    r0,wait_settled
        djnz    r1,wait_settled
        call    drive_error
        ret

seek_settled:
        call    settle
        jf0     finish_exit
        mov     a,r4                        ; keep both counters at 14 bits
        anl     a,#3fh
        mov     r4,a
        jtf     trim_commanded
trim_commanded:
        mov     a,r6
        anl     a,#3fh
        jtf     trim_commanded
        mov     r6,a
finish_exit:
        ret

; Take the direction from the controller, then continue with prepare_seek.
prepare_host_seek:
        orl     p2,#P2_BUSY
        ins     a,bus
        anl     a,#BUS_INWARD
        mov     r1,#direction
        mov     @r1,a

; Set the lowest speed, the start count and the limit.
; Out:  F0 = 1  no track left in this direction
prepare_seek:
        mov     a,#speed_table_1 - speed_table
        movp3   a,@a
        outl    p1,a
        mov     r0,#start_count_hi
        mov     a,r4
        mov     @r0,a
        inc     r0
        mov     a,r5
        mov     @r0,a
        call    set_limit
        ret

;==============================================================================
; ROM checksum, page 5
;==============================================================================
checksum_page_5:
        mov     r1,a
        mov     a,r0
        movp    a,@a
        xrl     a,r1
        rl      a
        djnz    r0,checksum_page_5
        xrl     a,#5
        jmp     checksum_page_6
        db      0a1h                        ; makes the checksum of page 5 right
        org     05feh                       ; end of the page, zeros before it
        jmp     restart                     ; catch a runaway program

;==============================================================================
; Start
;==============================================================================

; Processor, RAM, ROM, ports, timer. A failure repeats the whole test forever. Oddity:
; test_timer inverts F0 on a failure, so a port failure before it would be cancelled.
self_test:
        call    test_processor
        jmp     test_ram
self_test_rom:
        call    checksum_page_0             ; A = r0 = 0 from the RAM test
        jnz     self_test
        call    test_ports
        call    test_timer
        jf0     self_test
power_up:
        mov     r0,#gain_steps
        mov     @r0,#0
        mov     r0,#11h                     ; delay 1 s
        mov     r1,#0
power_up_delay:
        call    watchdog_delay
        call    watchdog_delay
        djnz    r1,power_up_delay
        djnz    r0,power_up_delay

; Repeat until the disk turns, the heads are at track 0 and the speed is calibrated.
power_up_spin:
        call    start_drive
        jf0     power_up_spin
        jmp     main_loop

; Wait for the spindle, find track 0, calibrate the speed. Runs after power-up and after
; errors.
; Out:  F0 = 1  error
start_drive:
        mov     r0,#starting
        mov     @r0,#0ffh
        mov     r0,#speed_min_lo            ; first limits: anything above 3270 r/min
        mov     @r0,#0ffh
        inc     r0
        mov     @r0,#0ffh
        inc     r0
        mov     @r0,#-SPIN_UP_ROUNDS_MAX & 0ffh
        inc     r0
        mov     @r0,#-SPIN_UP_ROUNDS_MAX >> 8 & 0ffh
        call    check_speed
        jf0     start_drive
        anl     p2,#~P2_GAIN_RESET

; Then the exact limits.
start_check_speed:
        mov     r0,#speed_min_lo
        mov     @r0,#-SPEED_ROUNDS_MIN & 0ffh
        inc     r0
        mov     @r0,#-SPEED_ROUNDS_MIN >> 8 & 0ffh
        inc     r0
        mov     @r0,#-SPEED_ROUNDS_MAX & 0ffh
        inc     r0
        mov     @r0,#-SPEED_ROUNDS_MAX >> 8 & 0ffh
        call    check_speed
        jf0     start_check_speed
        ins     a,bus
        anl     a,#BUS_SERVO_OK
        jz      start_drive
        call    find_track_0
        jf0     start_exit
        call    calibrate_speed
        jf0     start_exit
        call    test_mode
start_exit:
        mov     r0,#starting
        mov     @r0,#0
        ret

; Write the address into every cell and check it. Leaves the RAM at 0.
test_ram:
        mov     r0,#7fh
test_ram_write:
        mov     a,r0
        mov     @r0,a
        djnz    r0,test_ram_write
        mov     r0,#7fh
test_ram_read:
        mov     a,@r0
        xrl     a,r0
        jnz     self_test
        mov     @r0,a
        djnz    r0,test_ram_read
        jmp     self_test_rom

;==============================================================================
; Spindle speed
;==============================================================================

; Measure one revolution (8 edges of the speed signal) with rounds of 38 cycles
; = 57 us. The path through speed_edge takes the same time as speed_delay.
; Ends at once when a step pulse or Return To Zero arrives, unless "starting" is set.
; Out:  F0 = 1  speed outside the limits, or no edges
check_speed:
        clr     f0
        in      a,p2
        xrl     a,#P2_WATCHDOG
        outl    p2,a
        ins     a,bus
        mov     r0,#last_bus
        mov     @r0,a
        mov     r1,#0                       ; 0 = waiting for the first edge
speed_restart:
        clr     a
        mov     r2,a
        mov     r3,a
speed_round:
        mov     r0,#starting
        mov     a,@r0
        jnz     speed_ignore_steps
        mov     a,t
        xrl     a,r5
        jnz     speed_interrupted
        ins     a,bus
        jb6     speed_interrupted
speed_look_at_signal:
        mov     r0,#last_bus
        xrl     a,@r0
        jb4     speed_edge                  ; BUS_SPEED changed
        mov     r0,#7
speed_delay:
        djnz    r0,speed_delay
speed_count_round:
        inc     r2
        mov     a,r2
        jnz     speed_round
        inc     r3
        mov     a,r3
        jnz     speed_round
speed_bad:
        cpl     f0
        ret

speed_edge:
        ins     a,bus
        mov     @r0,a
        in      a,p2
        xrl     a,#P2_WATCHDOG
        outl    p2,a
        djnz    r1,speed_next_edge
        mov     r0,#speed_min_lo            ; 8 edges: compare the time
        mov     a,@r0
        add     a,r2
        inc     r0
        mov     a,@r0
        addc    a,r3
        jnc     speed_bad                   ; too fast
        inc     r0
        mov     a,@r0
        add     a,r2
        inc     r0
        mov     a,@r0
        addc    a,r3
        jc      speed_bad                   ; too slow
        ret

speed_interrupted:
        orl     p2,#P2_BUSY                 ; the drive is no longer ready
        ret

speed_ignore_steps:
        ins     a,bus                       ; same time as the other path
        ins     a,bus
        ins     a,bus
        jmp     speed_look_at_signal
speed_next_edge:
        mov     a,r1
        jb7     speed_first_edge            ; first edge: r1 was 0, start counting now
        jmp     speed_count_round
speed_first_edge:
        mov     r1,#8
        jmp     speed_restart

;==============================================================================
; Self test: timer
;==============================================================================

; Load and read the timer, then let it overflow and count the time.
; Out:  F0 = 1  error
test_timer:
        jtf     test_timer_load
test_timer_load:
        mov     a,#0
        mov     t,a
        cpl     a
        mov     a,t
        jnz     test_timer_failed
        mov     a,#0ffh
        mov     t,a
        cpl     a
        mov     a,t
        xrl     a,#0ffh
        jnz     test_timer_failed
        mov     a,#0ffh
        mov     t,a
        mov     r1,#7
        strt    t
test_timer_wait:
        jtf     test_timer_stop
        dec     r1
        jmp     test_timer_wait
test_timer_stop:
        stop    tcnt
        mov     a,t
        jnz     test_timer_failed
        mov     a,r1
        jnz     test_timer_failed
        stop    tcnt
        ret

test_timer_failed:
        cpl     f0
        ret

;==============================================================================
; ROM checksum, page 6
;==============================================================================
checksum_page_6:
        mov     r1,a
        mov     a,r0
        movp    a,@a
        xrl     a,r1
        rl      a
        djnz    r0,checksum_page_6
        xrl     a,#6
        jmp     checksum_page_7
        db      0ah                         ; makes the checksum of page 6 right
        org     06feh                       ; end of the page, zeros before it
        jmp     restart                     ; catch a runaway program

;==============================================================================
; Return to zero
;==============================================================================

; Fast seek to track 10, then creep outward to the guard band, turn round and stop at
; the first crossing, which is track 0. All counters are cleared; step
; pulses that arrive until 8 ms of silence are lost.
; Out:  F0 = 1  error
return_to_zero:
        orl     p2,#P2_BUSY
        stop    tcnt
        ins     a,bus
        jb2     return_error_stop           ; BUS_GUARD_BAND
        mov     r0,#track_lo
        mov     a,@r0
        add     a,#-RETURN_CREEP_TRACKS & 0ffh
        mov     r1,a
        dec     r0
        mov     a,@r0
        addc    a,#-RETURN_CREEP_TRACKS >> 8 & 0ffh
        jnc     return_creep                ; less than 11 tracks: creep only
        mov     r0,a
        mov     a,r1
        add     a,#1                        ; r0:r1 = track - 10
        mov     r1,a
        mov     a,r0
        addc    a,#0
        mov     r0,a
        mov     a,r5                        ; commanded count = real count + r0:r1
        add     a,r1
        mov     t,a
        mov     a,r4
        addc    a,r0
        mov     r6,a
        mov     r1,#direction
        mov     a,#0
        mov     @r1,a
        call    prepare_seek
        en      i
        en      tcnti
        call    tracks_to_go
        call    seek
        call    finish_seek
        jf0     return_error
return_creep:
        anl     p2,#~P2_FOLLOW
        mov     a,#SPEED_CREEP_RETURN
        outl    p1,a
        mov     r1,#direction
        mov     a,@r1
        orl     a,#DIR_RETURN
        mov     @r1,a
        en      i
        mov     a,#P2_OUTWARD | P2_BUSY
        outl    p2,a
        clr     a
        mov     t,a
        mov     r0,#80h                     ; 128 overflows = 1.6 s
        dis     tcnti
        strt    t
return_new_try:
        mov     r1,#34                      ; samples in a row must show the guard band
return_wait_guard:
        ins     a,bus
        jb2     return_guard_seen           ; BUS_GUARD_BAND
        jtf     return_overflow
        jmp     return_new_try
return_overflow:
        djnz    r0,return_new_try
        orl     p2,#P2_FOLLOW
return_error_stop:
        stop    tcnt
        jmp     return_error
return_guard_seen:
        djnz    r1,return_wait_guard
        mov     a,#SPEED_CREEP_FIND
        outl    p1,a
        stop    tcnt
        mov     a,#P2_BUSY                  ; turn round: inward
        outl    p2,a
        mov     r0,#0
        mov     r1,#0
return_wait_guard_end:
        ins     a,bus
        jb2     return_guard_next           ; BUS_GUARD_BAND
        jmp     return_wait_track
return_guard_next:
        djnz    r0,return_wait_guard_end
        djnz    r1,return_wait_guard_end
        jmp     return_error
return_wait_track:
        clr     f1
        mov     r0,#50h
        mov     r1,#0
return_wait_crossing:
        jf1     return_at_track
        djnz    r1,return_wait_crossing
        djnz    r0,return_wait_crossing
        mov     r0,#7ah
        mov     a,#2
        call    drive_error
        ret

return_at_track:
        mov     a,#P2_EVEN_TRACK | P2_FOLLOW | P2_SEEK | P2_BUSY
        outl    p2,a
        mov     r0,#7                       ; 7 overflows = 86 ms
        clr     a
        mov     t,a
        strt    t
return_wait_on_track:
        ins     a,bus
        jb1     return_on_track             ; BUS_ON_TRACK
        jtf     return_track_overflow
        jmp     return_wait_on_track
return_track_overflow:
        djnz    r0,return_wait_on_track
        call    find_track_0                ; not on track: search from the beginning
        ret

return_on_track:
        stop    tcnt
return_clear_counts:
        clr     a
        mov     r0,#track_hi
        mov     @r0,a
        inc     r0
        mov     @r0,a
        mov     r4,a
        mov     r5,a
        mov     r6,a
        mov     t,a
        strt    cnt
        mov     r0,#35h                     ; wait for 8 ms without step pulses
        mov     r1,#5
return_wait_silence:
        mov     a,t
        jnz     return_clear_counts
        djnz    r0,return_wait_silence
        djnz    r1,return_wait_silence
        call    set_track_zone
        call    clear_status_counts
        en      i
        mov     r1,#direction
        mov     a,@r1
        anl     a,#~(DIR_RETURN | 1)
        mov     @r1,a
        ret

return_error:
        call    drive_error
        ret

;==============================================================================
; Test mode
;==============================================================================

; Called at the end of start_drive only. While BUS_NO_TEST is 0, seek between track 0
; and 604 all the time.
test_mode:
        ins     a,bus
        jb5     test_mode_exit              ; BUS_NO_TEST
test_mode_loop:
        ins     a,bus
        jb5     test_mode_end               ; BUS_NO_TEST
        stop    tcnt
        call    command_full_stroke
        mov     a,#BUS_INWARD
        call    seek_in_direction
        jf0     test_mode_exit
        call    command_full_stroke
        mov     a,#0                        ; outward
        call    seek_in_direction
        jf0     test_mode_exit
        jmp     test_mode_loop
test_mode_end:
        call    return_to_zero
test_mode_exit:
        ret

; Commanded count + 604.
command_full_stroke:
        mov     a,t
        add     a,#LAST_TRACK & 0ffh
        mov     t,a
        mov     a,r6
        addc    a,#LAST_TRACK >> 8
        mov     r6,a
        ret

;==============================================================================
; ROM checksum, page 7
;==============================================================================
checksum_page_7:
        mov     r1,a
        mov     a,r0
        movp    a,@a
        xrl     a,r1
        rl      a
        djnz    r0,checksum_page_7
        xrl     a,#7
        ret

        db      7ah                         ; makes the checksum of page 7 right
        org     07f9h                       ; end of the page, zeros before it
        jmp     restart                     ; catch a runaway program

; "wsh", 3, 0: probably initials and version (UNVERIFIED)
        db      'w','s','h',3,0
