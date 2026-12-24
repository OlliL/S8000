# Test program for the Z8000. Needs the C compiler, assembler and loader of the ZEUS-WEGA project; the result "boot" is in git.
ZEUS ?= $(HOME)/git/ZEUS-WEGA/host
OBJ = start.o main.o report.o wdc.o timing.o
boot: $(OBJ)
	$(ZEUS)/ld/ld -s -e start -o $@ $(OBJ)
%.o: %.c test.h
	$(ZEUS)/cc/cc -O -c $<
start.o: start.s
	$(ZEUS)/cas/cas -o $@ $<
clean:
	rm -f *.o
.PHONY: clean
