/* Test program for the WDC emulator, stage 1: all commands, data, addresses, errors, bus. See README.md */
#include "test.h"

static unsigned seed = 1;
static unsigned rnd() { seed = seed * 25173 + 13849; return seed >> 8 ^ seed << 8; }
int segments;

/* ---- registers ---- */
static check_registers(value, first) char *value; int first;
{
	register int i, v;
	for (i = 0; i < 15; i++) if ((v = inb(R_UNIT + i)) != (value[i] & 0xFF)) { failed("register", v, value[i] & 0xFF, 2); item("address", R_UNIT + i, 4); }
}
static registers()
{
	char r[16]; register int i, k; static int data[] = { 0x00, 0xFF, 0x55, 0xAA, 0x0F, 0xF0 };
	test("Registers, byte by byte");
	for (k = 0; k < 6; k++) { for (i = 0; i < 15; i++) outb(R_UNIT + i, r[i] = data[k] ^ i * 0x11); check_registers(r); }
	test("Registers, one after the other at full speed");
	for (k = 0; k < 200; k++) { for (i = 0; i < 15; i++) r[i] = rnd(); outregs(R_UNIT, r, 15); check_registers(r); }
	test("Registers, word access as in ZEUS");
	for (i = 0; i < 15; i++) out(R_UNIT + i, (r[i] = 0x31 + i) & 0xFF | 0xC300);
	check_registers(r);
	for (i = 0; i < 15; i++) if ((k = in(R_UNIT + i) & 0xFF) != r[i]) failed("word", k, r[i], 2);
	test("Other addresses do not reach the board");
	for (i = 1; i < 16; i++) { outb(WDC + 0x20 + i, 0xEE); outb(WDC + 0x40 + i, 0xEE); outb(WDC + 0x80 + i, 0xEE); outb(WDC + 0x100 + i, 0xEE); outb(0x9000 + i, 0xEE); outb(0xC000 + i, 0xEE); outb(0x0800 + i, 0xEE); }
	check_registers(r);
	if ((k = inb(R_STATUS)) != DONE) failed("status", k, DONE, 2);
}

/* ---- commands without data ---- */
static expect(what, status, error) char *what; int status, error;
{
	register int s, e;
	if ((s = run()) != status) { failed(what, s, status, 2); item("command", rq.code, 2); }
	if (error >= 0 && (e = detail(rq.unit)) != error) { failed("detailed status", e, error, 4); item("command", rq.code, 2); }
}
static int cylinder()			/* where the heads are, without changing it */
{
	struct request r; static unsigned d[3];
	r = rq; setup(3, 0, 0, 0, 0); rq.offset = (unsigned) d; run(); rq = r; return d[1];
}
static simple()
{
	register int i, s;
	test("Null command 1000 times, first status at once");
	setup(0, 0, 0, 0, 0);
	for (i = 0; i < 1000; i++) if ((s = run()) != DONE) { failed("status", s, DONE, 2); break; }
	test("Detailed status after a good command");
	expect("status", DONE, 0);
	test("Firmware identification");
	fill(A, GUARD, 0, 16); setup(0x15, 0, 0, 0, 0); transfer();
	if (A[0] != 0x6111 || A[1] != 12 || A[2] != GUARD) { failed("words", A[0], 0x6111, 4); item("count", A[1], 4); }
	test("Extended identification: the geometry");
	fill(A, GUARD, 0, 16); setup(0x16, 0, 0, 0, 0); transfer();
	if (A[0] != CYLINDERS || A[1] != 0x0318 || A[2] != PHYSICAL) { failed("cylinders", A[0], CYLINDERS, 4); item("heads and sectors", A[1], 4); item("physical", A[2], 4); }
	for (i = 3; i < 12; i++) if (A[i]) failed("units 1 to 3", A[i], 0, 4);
	if (A[12] != GUARD) failed("behind the data", A[12], GUARD, 4);
	test("Commands without effect here (07 0C 13 27)");
	setup(7, 0, 0, 0, 0); expect("Set Strobe", DONE, 0);
	setup(0x0C, 0, 0, 0x40, 0); expect("Set Interrupt Address", DONE, 0);
	setup(0x13, 0, 0, 0, 0); expect("Rebuild Defect Table", DONE, 0);
	setup(0x27, 0, 0, 0, 0); expect("with interrupt request", DONE, 0);
}

/* ---- reading ---- */
static reading()
{
	static int sizes[] = { 1, 2, 3, 31, 32, 33, 63, 64, 65, 255, 256, 257, 511, 512, 700, 1024 };
	register int i; long block;
	test("Read one sector, 40 times");
	for (i = 0; i < 40; i++) read_ok(1000L, 256, 0, (unsigned) (A + 8));
	test("Read 1 to 1024 words, neighbours unchanged");
	for (i = 0; i < 16; i++) read_ok(20000L + i, sizes[i], 1, 0x1000 + 2 * i);
	test("Read all sectors and heads of a cylinder");
	for (block = 7200; block < 7272; block++) read_ok(block, 8, 0, (unsigned) (A + 8));
	test("Read over the end of tracks and cylinders");
	for (block = 14390; block < 14480; block += 13) read_ok(block, 2560, 1, 0x4000);
	test("Read the last block, 8 KB up to the end");
	read_ok(LAST_BLOCK, 256, 1, 0x100); read_ok(LAST_BLOCK - 15, 4096, 1, 0x2000);
	test("Read with an odd address: bit 0 is ignored");
	pattern(B, 5000L, 256); at_block(1, 5000L, 256); rq.offset |= 1; transfer();
	if ((i = compare(A, B, 256)) != 256) failed("word", A[i], B[i], 4);
	test("Read 150 random requests");
	for (i = 0; i < 150; i++) { block = 5000 + (long) (rnd() % 38000); read_ok(block, 1 + rnd() % 600, 1 + rnd() % (segments - 1), 0x20 + (rnd() & 0xEFFE)); }
}
static addresses()
{
	register int s, bit;
	test("Every segment and every address line");
	for (s = 1; s < segments; s++) {
		read_ok(6000L + s, 256, s, 0x8000);
		for (bit = 5; bit < 16; bit++) read_ok(6100L + s * 16 + bit, 4, s, 1 << bit);
	}
	/* no write may have gone to another segment: look again at what the first loop has left */
	for (s = 1; s < segments; s++) { copy(0, (unsigned) A, s, 0x8020, 200); pattern(B, 6000L + s, 256); if (compare(A, B + 16, 200) != 200) { failed("data changed later", A[0], B[16], 4); item("segment", s, 2); } }
	test("Transfers over the 64 KB boundary");
	for (s = 1; s < segments - 1; s++) { read_ok(8000L + s, 512, s, 0 - (2 << s % 9)); }
}

/* ---- writing ---- */
/* Reads one block of the window to A. The number must not be a constant: the compiler makes an int of "4312L + 3" */
static cell(n) int n; { at_block(1, WINDOW + n, 256); transfer(); }
static window(first, words, segment, offset) int first, segment; unsigned words, offset;	/* writes B, reads it back to A */
{
	register unsigned n;
	copy(segment, offset, 0, (unsigned) B, words);
	at_block(2, WINDOW + first, words); rq.segment = segment; rq.offset = offset; if (!transfer()) return;
	fill(A, GUARD, 0, words + 1);
	at_block(1, WINDOW + first, words); if (!transfer()) return;
	n = compare(A, B, words); if (n != words) { failed("read back", A[n], B[n], 4); item("word", n, 4); }
	if (A[words] != GUARD) failed("behind the data", A[words], GUARD, 4);
}
static writing()
{
	static unsigned data[] = { 0x0000, 0xFFFF, 0x5555, 0xAAAA, 0x00FF, 0xFF00 };
	register int i, k; unsigned *p;
	test("Write and read back: fixed patterns");
	for (i = 0; i < 6; i++) { fill(B, data[i], 0, 256); window(i, 256, 0, (unsigned) B); }
	test("Write and read back: all bits change in every word");
	for (i = 0; i < 256; i++) B[i] = i & 1 ? 0x5AA5 ^ i : 0xA55A ^ i;
	window(6, 256, 1, 0x1000);
	test("Write and read back: walking bits");
	for (i = 0; i < 256; i++) B[i] = i & 16 ? ~(1 << (i & 15)) : 1 << (i & 15);
	window(7, 256, 1, 0x1000);
	test("Write and read back: random, every segment");
	for (k = 1; k < segments; k++) { for (i = 0; i < 700; i++) B[i] = rnd(); window(rnd() % 13, 700, k, rnd() & 0xEFFE); }
	test("Write 8 KB over a cylinder and a 64 KB boundary");
	for (i = 0; i < 4096; i++) B[i] = rnd();
	window(0, 4096, 1, 0xF234);
	test("Write a part of a sector: the rest is 0");
	fill(B, 0xFFFF, 0, 256); window(3, 256, 0, (unsigned) B); window(3, 5, 0, (unsigned) B);
	cell(3); fill(B + 5, 0, 0, 251);
	if ((i = compare(A, B, 256)) != 256) { failed("word", A[i], B[i], 4); item("number", i, 3); }
	test("Write calculated blocks: compared by the board");
	for (i = 0; i < 20; i++) { pattern(A, 9000L + i, 512); at_block(2, 9000L + i, 512); transfer(); }
	p = A + 300; *p ^= 0x0100;		/* codgen crashes on a constant address here */
	 at_block(2, 9019L, 512); expect("one wrong bit", FAULT, 0x0200);
	test("Write to the file system: protected");
	at_block(2, 2L, 256); expect("write", FAULT, 0x0400);
	test("Format clears the RAM blocks");
	fill(B, 0xFFFF, 0, 256); window(15, 256, 0, (unsigned) B);
	setup(5, 0, 0, 0, 0); expect("format", DONE, 0);
	cell(15); fill(B, 0, 0, 256);
	if ((i = compare(A, B, 256)) != 256) failed("word", A[i], 0, 4);
}

/* ---- errors ---- */
static refused(what, code, head, cyl, sector) char *what; int code, head, cyl, sector;
{
	fill(A, GUARD, 0, 4); setup(code, head, cyl, sector, 4); expect(what, REJECTED, 0);
	if (A[0] != GUARD) failed("data in spite of the error", A[0], GUARD, 4);
}
static mistakes()
{
	static int codes[] = { 0x08, 0x09, 0x0A, 0x0D, 0x10, 0x11, 0x18, 0x19, 0x1A, 0x1B, 0x1C, 0x1D, 0x1E, 0x1F };
	register int i;
	test("Unused commands are rejected");
	for (i = 0; i < 14; i++) refused("status", codes[i], 0, 0, 0);
	test("Wrong sector, head and cylinder are rejected");
	refused("sector 24", 1, 0, 0, 24); refused("sector 255", 1, 0, 0, 255); refused("head 3", 1, 3, 0, 0); refused("cylinder 600", 1, 0, 600, 0);
	refused("cylinder FFFF", 1, 0, -1, 0); refused("write", 2, 0, 600, 0); refused("seek", 6, 0, 600, 0);
	test("Request past the end: rejected behind the last block");
	fill(A, GUARD, 0, 520); at_block(1, LAST_BLOCK, 512); expect("status", REJECTED, 0);
	pattern(B, LAST_BLOCK, 256); fill(B + 256, GUARD, 0, 200);
	if ((i = compare(A, B, 456)) != 456) { failed("word", A[i], B[i], 4); item("number", i, 4); }
	test("Units that do not exist");
	for (i = 1; i < 4; i++) { setup(1, 0, 0, 0, 4); rq.unit = i; expect("read", REJECTED, 0x1000); setup(4, 0, 0, 0, 0); rq.unit = i; expect("restore", FAULT, 0x1000); }
	setup(1, 0, 0, 0, 4); rq.unit = 4; expect("unit 4", REJECTED, -1); rq.unit = 0x7F; expect("unit 7F", REJECTED, -1);
	test("A good request after the errors");
	read_ok(30000L, 256, 0, (unsigned) (A + 8));
}

/* ---- position of the heads, engineering mode ---- */
static is_at(what, c) char *what; int c; { register int v; if ((v = cylinder()) != c) failed(what, v, c, 4); }
static heads()
{
	register int i;
	test("Seek and Restore");
	setup(6, 0, 599, 0, 0); transfer(); is_at("last cylinder", 600);
	setup(6, 0, 300, 0, 0); transfer(); is_at("cylinder 300", 301);
	setup(4, 0, 0, 0, 0); transfer(); is_at("restore", 0);
	test("Read without implicit seek (bit 7)");
	setup(6, 0, 50, 0, 0); transfer(); at_block(0x81, 5000L, 8); expect("wrong cylinder", FAULT, 0x0800); is_at("restored", 0);
	setup(6, 0, 69, 0, 0); transfer(); at_block(0xC1, 6000L, 8); expect("no retries", FAULT, -1); is_at("stays", 70);
	at_block(0x81, 5000L, 8); transfer(); pattern(B, 5000L, 8); if (compare(A, B, 8) != 8) failed("data", A[1], B[1], 4);
	test("Engineering mode: physical cylinders");
	setup(0x0F, 0, 0, 0, 0); transfer();
	setup(1, 0, 101, 4, 8); transfer(); pattern(B, 7204L, 8); if (compare(A, B, 8) != 8) failed("data", A[1], B[1], 4);
	setup(1, 0, 0, 0, 256); transfer(); if (A[0] != PHYSICAL || A[1] != 0 || A[252] != CYLINDERS || A[253] != 0x0318 || A[254] != PHYSICAL) { failed("defect table", A[0], PHYSICAL, 4); item("geometry", A[252], 4); }
	setup(1, 0, 604, 23, 4); transfer(); refused("cylinder 605", 1, 0, 605, 0);
	setup(2, 0, 0, 0, 4); expect("write to the defect table", FAULT, 0x0400);
	setup(0x14, 0, 0, 0, 0); transfer(); refused("mode off again", 1, 0, 600, 0);
	test("Format Read: header and data of a sector");
	fill(A, GUARD, 0, 300); setup(0x0B, 2, 100, 5, 0); transfer(); pattern(B, 7253L, 256);
	if (A[0] != 0x192A || A[1] != 101) { failed("header", A[0], 0x192A, 4); item("cylinder", A[1], 4); }
	if ((i = compare(A + 4, B, 256)) != 256) failed("data", A[4 + i], B[i], 4);
	if (A[261] != GUARD) failed("behind the data", A[261], GUARD, 4);
	test("Format Write");
	setup(0x17, 1, 50, 5, 0); expect("header", DONE, 0); setup(0x17, 1, 50, 0x85, 0); expect("defect flag", REJECTED, 0);
}

/* ---- the bus ---- */
static bus()
{
	register int i, k, s; char r[12];
	test("Registers read while the board moves data");
	for (k = 0; k < 20; k++) {
		at_block(1, 11000L + k, 4096); send(); for (i = 0; i < 12; i++) r[i] = inb(R_UNIT + i);
		outb(WDC, 1);
		do { for (i = 0; i < 12; i++) if ((s = inb(R_UNIT + i)) != (r[i] & 0xFF)) { failed("register", s, r[i] & 0xFF, 2); item("address", R_UNIT + i, 4); } s = inb(R_STATUS); } while (!(s & 0x80) || !(s & 0x0A));
		if (s != DONE) failed("status", s, DONE, 2);
		pattern(B, 11000L + k, 4096); if ((i = compare(A, B, 4096)) != 4096) { failed("data", A[i], B[i], 4); item("word", i, 4); }
	}
	test("Memory used by the CPU while the board moves data");
	for (k = 0; k < 20; k++) {
		for (i = 0; i < 256; i++) B[i + 4352] = rnd();
		at_block(1, 12000L + k, 4096); send(); outb(WDC, 1);
		do {
			farcopy(1, 0x3000, 0, (unsigned) (B + 4352), 256); fill(B + 4608, 0, 0, 256); farcopy(0, (unsigned) (B + 4608), 1, 0x3000, 256);
			if ((i = compare(B + 4352, B + 4608, 256)) != 256) { failed("memory of the CPU", B[4608 + i], B[4352 + i], 4); item("word", i, 4); }
			s = inb(R_STATUS);
		} while (!(s & 0x80) || !(s & 0x0A));
		if (s != DONE) failed("status", s, DONE, 2);
		pattern(B, 12000L + k, 4096); if ((i = compare(A, B, 4096)) != 4096) { failed("data", A[i], B[i], 4); item("word", i, 4); }
	}
}
static restart()
{
	register int s; unsigned n;
	test("Self Test restarts the controller");
	setup(0x0F, 0, 0, 0, 0); transfer(); setup(0x0E, 0, 0, 0, 0); send(); outb(WDC, 0x0E);
	for (n = 60000; n; n--) if ((s = inb(R_STATUS)) & 0x80) break;
	if (s != IDLE) failed("status", s, IDLE, 2);
	refused("engineering mode is off", 1, 0, 600, 0);
}

/* ---- speed: channel 3 of CTC 0 counts the CPU clock (5.5555 MHz) / 256, one step is 46.08 us ---- */
#define TIMER	0xFFA7
static unsigned timed(code, block) int code; long block;
{
	register unsigned total; int last, now, s;
	at_block(code, block, 4096); send(); outb(TIMER, 0x27); outb(TIMER, 0); total = 0; last = inb(TIMER); outb(WDC, code);
	do { now = inb(TIMER); total += (last - now) & 0xFF; last = now; s = inb(R_STATUS); } while (!(s & 0x80) || !(s & 0x0A));
	outb(TIMER, 3);
	return total;
}
static speed(what, code, block) char *what; int code; long block;
{
	register unsigned t;
	t = (long) timed(code, block) * 46 / 100;
	puts_("    8 KB "); puts_(what); puts_(": "); dec(t / 10); puts_("."); dec(t % 10); puts_(" ms\n");
}

static memory()				/* how many segments of 64 KB answer? */
{
	unsigned v[2];
	register int s;
	for (s = 1; s < 16; s++) {
		v[0] = 0x5AA5 ^ s; farcopy(s, 0x100, 0, (unsigned) v, 1); v[0] = 0; v[1] = 0xC33C; farcopy(s, 0x102, 0, (unsigned) (v + 1), 1);
		farcopy(0, (unsigned) v, s, 0x100, 1); if (v[0] != (0x5AA5 ^ s)) break;
	}
	segments = s;
}
static speeds() { puts_("\n"); speed("read", 1, 20000L); speed("write", 2, WINDOW); }
static round()
{
	registers(); simple(); reading(); addresses(); writing(); mistakes(); heads(); bus(); restart(); finish(speeds);
}
main()
{
	int k, endless;
	puts_("\n\nS8000 WDC Emulator, test program 1.0\n"); memory(); puts_("Memory: "); dec(segments * 64); puts_(" KB\n\n");
	if (segments < 3) { puts_("At least 192 KB are needed\n"); return; }
	for (endless = 0;;) {
		round();
		if (endless && !key()) { puts_("\n"); continue; }
		if (endless) puts_("\nstopped\n");
		for (endless = 0;;) {
			puts_("\nR: run again   E: endless, any key stops   T: bus timing   L: bus timing, long\n");
			while (!(k = key())) ;
			k |= 0x20; if (k == 't') timing(10); else if (k == 'l') timing(1000); else if (k == 'r' || k == 'e') break;
		}
		endless = k == 'e'; errors = 0; puts_("\n");
	}
}
