/* Test program for the WDC emulator, stage 1. K&R C, compiled with the ZEUS-WEGA compiler: int has 16 bits. */

/* start.s */
extern int inb(), in(), command(), wait_ready(), compare();
extern outb(), out(), outregs(), farcopy(), fill();

/* report.c */
extern puts_(), hex(), dec(), item(), show(), failed(), test(), finish();
extern int key();
extern unsigned errors;
extern int quiet;			/* count errors, print nothing */

/* wdc.c */
#define WDC		0x8000
#define R_UNIT		0x8001
#define R_STATUS	0x8010
#define DONE		0xF9
#define FAULT		0xFD
#define REJECTED	0xFA
#define IDLE		0xF1
#define SECTORS		24
#define HEADS		3
#define CYLINDERS	600
#define PHYSICAL	605
#define LAST_BLOCK	43199L
#define WINDOW		4312L		/* 16 blocks of RAM: 8 before and 8 behind the start of cylinder 60 */
#define STEP		0x9E37

struct request { int code, unit, head, cylinder, sector; unsigned words; int segment; unsigned offset; };
extern struct request rq;
extern setup(), at_block(), send();
extern int run(), transfer(), detail(), read_ok();
extern unsigned pattern();

/* main.c */
extern int segments;			/* of 64 KB that have memory */
/* timing.c */
extern timing();

/* memory: the program lies below 8000h, the loader below E000h is no longer needed */
#define A		((unsigned *) 0x8000)	/* 8 KB and 16 guard words on each side */
#define B		((unsigned *) 0xA800)
#define GUARD		0xA55A
