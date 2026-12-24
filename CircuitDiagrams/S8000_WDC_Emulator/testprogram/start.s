/*	Start of the test program, ports and memory above 64 KB.
	The loader of the CPU firmware 1.2 puts the file to address 0 and jumps to its entry; it does not clear the bss.
	Arguments come in r7, r6, r5, ..., the result goes to r2, r8 to r14 are kept. */

	.extern	_main, _end, _edata, _trapped
	.code
start::
	di	vi,nvi
	ld	r15,#%EFFE
	ld	r2,#_edata
CLEAR:
	clr	@r2
	inc	r2,#2
	cp	r2,#_end
	jr	ult,CLEAR
	subl	rr2,rr2
	ldctl	psapseg,r2
	ld	r2,#TABLE
	add	r2,#%FF
	and	r2,#%FF00
	ldctl	psapoff,r2		/* own table, the one of the monitor is switched off */
	ldk	r3,#7
FILL:
	ld	@r2,#0
	ld	%2(r2),#%4000
	ld	%4(r2),#%8000
	ld	%6(r2),#UNEXPECTED
	inc	r2,#8
	djnz	r3,FILL
	ld	@r2,#0
	ld	%2(r2),#%4000
	ld	r3,#128
VECTOR:
	inc	r2,#4
	ld	@r2,#%8000
	ld	%2(r2),#UNEXPECTED
	djnz	r3,VECTOR
	call	_main
STOP:
	jr	STOP
UNEXPECTED:
	ld	r7,@r15
	ld	r6,%6(r15)
	call	_trapped
	jr	STOP

/* inb(port), outb(port, value), in(port), out(port, value) */
_inb::
	ldk	r2,#0
	inb	rl2,@r7
	ret
_outb::
	outb	@r7,rl6
	ret
_in::
	in	r2,@r7
	ret
_out::
	out	@r7,r6
	ret

/* outregs(port, bytes, count): rising ports, as fast as the CPU can */
_outregs::
	dec	r7,#1
NEXTREG:
	inc	r7,#1			/* first, because it changes the V flag */
	outib	@r7,@r6,r5
	jr	nov,NEXTREG
	ret

/* command(code): writes the command and reads the status with the next instruction */
_command::
	ld	r3,#%8010
	ld	r6,#%8000
	ldk	r2,#0
	outb	@r6,rl7
	inb	rl2,@r3
	ret

/* wait_ready(polls): polls the status until bit 7 is set and bit 1 or 3; returns the status, 0 after too many polls */
_wait_ready::
	ld	r3,#%8010
	ldk	r2,#0
POLL:
	inb	rl2,@r3
	bitb	rl2,#7
	jr	z,AGAIN
	bitb	rl2,#1
	ret	nz
	bitb	rl2,#3
	ret	nz
AGAIN:
	ld	r4,#20
PAUSE:
	djnz	r4,PAUSE
	djnz	r7,POLL
	ldk	r2,#0
	ret

/* farcopy(to_segment, to, from_segment, from, words): a block must not cross a segment */
_farcopy::
	push	@r15,r8
	ld	r0,r3			/* words */
	ld	r1,r4			/* from */
	ldb	rh2,rl5
	clrb	rl2
	ld	r3,r1			/* rr2 from */
	ldb	rh4,rl7
	clrb	rl4
	ld	r5,r6			/* rr4 to */
	ldctl	r1,fcw
	ld	r8,r1
	set	r8,#15
	ldctl	fcw,r8
	.seg
	ldir	@rr4,@rr2,r0
	.nonseg
	ldctl	fcw,r1
	pop	r8,@r15
	ret

/* compare(a, b, words): number of equal words at the start */
_compare::
	ld	r2,r5
	cpsir	@r7,@r6,r5,ne
	jr	z,DIFFERENT
	ret
DIFFERENT:
	sub	r2,r5
	dec	r2,#1
	ret

/* fill(to, start, step, words): each word is the one before plus step */
_fill::
	ld	@r7,r6
	inc	r7,#2
	add	r6,r5
	djnz	r4,_fill
	ret

	.bss
TABLE:
	.=.+%400
