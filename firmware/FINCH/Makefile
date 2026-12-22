PYTHON ?= python3

.PHONY: all clean

all: firmware.rebuilt.bin
	cmp firmware.bin $<

firmware.rebuilt.bin: firmware.asm asm48.py
	$(PYTHON) asm48.py $< $@

clean:
	rm -f firmware.rebuilt.bin
