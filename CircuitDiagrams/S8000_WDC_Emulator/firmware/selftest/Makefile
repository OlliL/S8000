MCU = atmega1284p
CFLAGS = -mmcu=$(MCU) -Os -std=gnu11 -Wall -Wextra
all: selftest.hex
selftest.elf: selftest.c ../common/board.h
	avr-gcc $(CFLAGS) -o $@ $<
quick.elf: selftest.c ../common/board.h
	avr-gcc $(CFLAGS) -DQUICK -o $@ $<
selftest.hex: selftest.elf
	avr-objcopy -O ihex -R .eeprom $< $@
	avr-size $<
clean:
	rm -f *.elf *.hex
.PHONY: all clean
