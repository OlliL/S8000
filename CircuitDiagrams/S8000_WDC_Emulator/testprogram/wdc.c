/* Commands and transfers */
#include "test.h"
struct request rq;
static int polls = 20000;		/* about 1 s */

/* A request on unit 0 with the data at A in segment 0 */
setup(code, head, cylinder, sector, words) int code, head, cylinder, sector; unsigned words;
{
	rq.code = code; rq.unit = 0; rq.head = head; rq.cylinder = cylinder; rq.sector = sector;
	rq.words = words; rq.segment = 0; rq.offset = (unsigned) A;
}
at_block(code, block, words) int code; long block; unsigned words;
{
	register int track;
	track = block / SECTORS;
	setup(code, track % HEADS, track / HEADS, (int) (block % SECTORS), words);
}
/* All registers except the command */
send()
{
	char r[12];
	r[0] = rq.unit; r[1] = rq.head; r[2] = rq.cylinder; r[3] = rq.cylinder >> 8; r[4] = rq.sector;
	r[5] = r[6] = 0; r[7] = rq.words; r[8] = rq.words >> 8;
	r[9] = rq.offset; r[10] = rq.offset >> 8; r[11] = rq.segment;
	outregs(R_UNIT, r, 12);
}
/* Runs the request. Returns the final status, 0 if none came */
int run()
{
	register int s;
	send(); s = command(rq.code);
	if ((s & 0x88) == 0x88) failed("end of the command before", s, 0x71, 2);
	return wait_ready(polls);
}
/* Operation error and media error of a unit, from Read Detailed Status */
int detail(unit) int unit;
{
	struct request r; static unsigned d[4]; register int s;
	r = rq; setup(3, 0, 0, 0, 0); rq.unit = unit; rq.offset = (unsigned) d; d[3] = GUARD;
	s = run(); rq = r;
	if (s != DONE) failed("Read Detailed Status", s, DONE, 2);
	if (d[3] != GUARD) failed("Read Detailed Status wrote more than 6 bytes", d[3], GUARD, 4);
	return d[2];
}
static place() { item("block C", rq.cylinder, 3); item("H", rq.head, 1); item("S", rq.sector, 2); item("words", rq.words, 4); item("address", rq.segment, 2); hex(rq.offset, 4); }

/* Runs a request that must end well. Returns 1 if it did */
int transfer()
{
	register int s;
	s = run(); if (s == DONE) return 1;
	if (show()) { item("command", rq.code, 2); place(); item("status", s, 2); if (s) item("detail", detail(rq.unit), 4); }
	return 0;
}
/* The contents of a calculated block: block number, then each word is STEP more than the one before */
unsigned pattern(to, block, words) unsigned *to; long block; unsigned words;
{
	register unsigned n; unsigned high, low;
	while (words) {
		n = words < 256 ? words : 256; high = block >> 16; low = block;
		to[0] = high; if (n > 1) to[1] = low;
		if (n > 2) fill(to + 2, high + low + STEP, STEP, n - 2);
		to += n; words -= n; ++block;
	}
}
/* Reads calculated blocks to any address, 8 guard words on each side. The data must not cross a segment unless it is even. */
int read_ok(block, words, segment, offset) long block; unsigned words; int segment; unsigned offset;
{
	register unsigned n, size;
	size = words + 16; fill(A, GUARD, 0, size);
	if (segment) copy(segment, offset - 16, 0, (unsigned) A, size);
	at_block(1, block, words); rq.segment = segment; rq.offset = offset;
	if (!transfer()) return 0;
	if (segment) copy(0, (unsigned) A, segment, offset - 16, size);
	fill(B, GUARD, 0, size); pattern(B + 8, block, words);
	n = compare(A, B, size); if (n == size) return 1;
	if (show()) { place(); item("word", n - 8, 4); item("is", A[n], 4); item("expected", B[n], 4); }
	return 0;
}
/* farcopy for blocks that cross a segment */
copy(ts, to, fs, from, words) int ts, fs; unsigned to, from, words;
{
	register unsigned n, m;
	while (words) {
		n = words;
		m = (0 - to) >> 1; if (m && m < n) n = m;
		m = (0 - from) >> 1; if (m && m < n) n = m;
		farcopy(ts, to, fs, from, n);
		words -= n;
		to += n << 1; if (to == 0) ++ts;
		from += n << 1; if (from == 0) ++fs;
	}
}
