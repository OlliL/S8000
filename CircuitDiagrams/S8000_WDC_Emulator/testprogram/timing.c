/* Margins of the bus master: the board moves data with changed timings, one value at a time. See README.md */
#include "test.h"
#define KEY	0xA55A			/* word count of Bus Timing */
#define SIZE	1024			/* words per transfer */
#define SHORTER	1

static unsigned info[6];		/* parameter, ns, normal ns, kind, number of timings, guard */
static char *names[] = { "AS- low          ", "address after AS-", "data before DS-  ", "DS- low          ", "data after DS-   " };
static unsigned next = 1;
static unsigned random() { next = next * 25173 + 13849; return next >> 8 ^ next << 8; }

/* The board uses this timing from now on. The command itself always runs with the normal one */
static int select(n) int n;
{
	setup(0x0A, n, 0, 0, KEY); rq.offset = (unsigned) info; info[5] = GUARD;
	return run() == DONE && info[5] == GUARD && info[0] < 5;
}
/* The board writes to the memory with timing n */
static int to_memory(n) int n;
{
	long block; int good;
	block = 5000 + (long) (random() % 38000);
	if (!select(n)) return 0;
	good = read_ok(block, SIZE, 1 + random() % (segments - 1), 0x20 + (random() & 0xEFFE));
	return select(0) && good;
}
/* The board reads the memory with timing n; the data comes back with the normal timing */
static int from_memory(n) int n;
{
	register int i, s; unsigned offset; int good;
	s = 1 + random() % (segments - 1); offset = random() & 0xEFFE;
	for (i = 0; i < SIZE; i++) B[i] = i & 1 ? ~B[i - 1] : random();
	copy(s, offset, 0, (unsigned) B, SIZE);
	if (!select(n)) return 0;
	at_block(2, WINDOW, SIZE); rq.segment = s; rq.offset = offset; good = transfer();
	if (!select(0) || !good) return 0;
	fill(A, GUARD, 0, SIZE);
	at_block(1, WINDOW, SIZE);
	return transfer() && compare(A, B, SIZE) == SIZE;
}
/* Tests one direction. After an error the shorter values of the same parameter are left out: they can write anywhere */
static int stopped;
static int direction(name, move, n, passes, shorter, parameter, failed_at) char *name; int (*move)(), n, shorter, parameter, *failed_at; unsigned passes;
{
	register unsigned pass, bad;
	puts_(name);
	if (shorter && *failed_at == parameter) { puts_("not tested"); return 0; }
	bad = 0;
	for (pass = 0; pass < passes && !stopped; ) { if (!(*move)(n)) ++bad; ++pass; if (key()) stopped = 1; }
	if (!bad) { puts_(pass ? "ok" : "not tested"); return pass != 0; }
	dec(bad); puts_(" of "); dec(pass); puts_(" WRONG"); if (shorter) *failed_at = parameter;
	return 0;
}
/* The name is printed before the test: if the machine stops, the last line shows the timing */
timing(passes) unsigned passes;
{
	register int n; unsigned i, before; int count, good, both, parameter, shorter, failed_to, failed_from;
	before = errors; quiet = 1; count = 1; good = stopped = 0; failed_to = failed_from = -1;
	puts_("\nBus timing, "); dec(passes); puts_(" passes each. Values for cycles in which the board writes to the memory\n\n");
	for (n = 0; n < count && !stopped; n++) {
		if (!select(n) || info[4] > 99) { puts_("The board does not know the command Bus Timing\n"); break; }
		count = info[4]; parameter = info[0]; shorter = info[3] == SHORTER;
		puts_(names[parameter]); for (i = 10000; i > info[1]; i /= 10) puts_(" ");
		puts_(" "); dec(info[1]); puts_(" ns (normal "); dec(info[2]); puts_(")");
		both = direction("   to memory ", to_memory, n, passes, shorter, parameter, &failed_to);
		if (direction("   from memory ", from_memory, n, passes, shorter, parameter, &failed_from) && both) ++good;
		puts_("\n");
	}
	select(0); quiet = 0; errors = before;
	if (stopped) puts_("\nstopped\n");
	puts_("\nEND OF TIMING: "); dec(good); puts_(" of "); dec(count); puts_(" timings good\n");
}
