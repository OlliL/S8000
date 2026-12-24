/* Output on the console of the monitor (SIO 0 channel B, polled) */
#include "test.h"
#define DATA	0xFF83
#define CONTROL	0xFF87

unsigned errors;			/* of the whole run */
int quiet;
static unsigned here;			/* of the current test */
static int number;

static putch(c) int c; { while ((inb(CONTROL) & 4) == 0) ; outb(DATA, c); }
puts_(s) char *s; { while (*s) { if (*s == '\n') putch('\r'); putch(*s++); } }
hex(v, digits) unsigned v; int digits; { while (digits--) putch("0123456789ABCDEF"[(v >> (digits << 2)) & 15]); }
dec(v) unsigned v; { if (v >= 10) dec(v / 10); putch('0' + v % 10); }
item(name, v, digits) char *name; unsigned v; int digits; { putch(' '); puts_(name); putch(' '); hex(v, digits); }

int key() { return inb(CONTROL) & 1 ? inb(DATA) & 0x7F : 0; }

/* The end of the test before, the head of the next one */
static close() { if (!number) return; if (here) { puts_("\n   "); dec(here); puts_(" ERRORS\n"); } else puts_("ok\n"); }
test(name) char *name;
{
	register int n;
	close(); here = 0; ++number;
	putch(number < 10 ? ' ' : '0' + number / 10); putch('0' + number % 10); puts_("  "); puts_(name);
	for (n = 0; name[n]; n++) ;
	while (n++ < 56) putch('.');
	putch(' ');
}
/* Returns 1 if the details shall be printed: only the first 3 errors of a test */
int show() { ++errors; if (quiet || ++here > 3) return 0; puts_("\n    "); return 1; }
failed(what, is, expected, digits) char *what; unsigned is, expected; int digits;
{
	if (!show()) return;
	puts_(what); item("is", is, digits); item("expected", expected, digits);
}
/* The function prints more results before the last line */
finish(more) int (*more)();
{
	close(); number = 0; (*more)();
	puts_("\nEND OF TEST: "); dec(errors); puts_(" errors\n");
}
trapped(id, pc) unsigned id, pc; { puts_("\nUNEXPECTED TRAP"); item("id", id, 4); item("pc", pc, 4); puts_("\n"); }
