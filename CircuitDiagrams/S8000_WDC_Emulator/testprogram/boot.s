!First program loaded from the emulator: prints a line on the console and stops.
 The CPU firmware 1.2 loads it to address 0 and has switched its PROM and RAM off.!

boot module

constant
  SIO_DATA    := %FF83		!console, SIO0 channel B!
  SIO_CONTROL := %FF87

global
start procedure
  entry
	ld	r8, #MESSAGE
NEXT:
	ldb	rl0, @r8
	inc	r8, #1
	testb	rl0
	jr	z, STOP
WAIT:
	inb	rh0, SIO_CONTROL
	bitb	rh0, #2		!transmitter empty?!
	jr	z, WAIT
	outb	SIO_DATA, rl0
	jr	NEXT
STOP:
	jr	STOP
  end start

internal
  MESSAGE array [* byte] := '%R%LS8000 WDC Emulator: boot successful%R%L%00'

end boot
