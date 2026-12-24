# Z8000 tools from the ZEUS-WEGA project
ZEUS ?= $(HOME)/git/ZEUS-WEGA/host
boot: boot.s
	$(ZEUS)/PLZ/z8000/plzasm/plzasmz8000 -o boot.o boot.s
	$(ZEUS)/PLZ/ld/plzld -s -o $@ boot.o
	rm -f boot.o
