MCU = atmega1284p
CFLAGS = -mmcu=$(MCU) -Os -std=gnu11 -Wall -Wextra
SRC = selftest.c ../common/uart.c
all: selftest.hex
selftest.elf: $(SRC) ../common/board.h ../common/uart.h
	avr-gcc $(CFLAGS) -o $@ $(SRC)
quick.elf: $(SRC) ../common/board.h ../common/uart.h
	avr-gcc $(CFLAGS) -DQUICK -o $@ $(SRC)
selftest.hex: selftest.elf
	avr-objcopy -O ihex -R .eeprom $< $@
	avr-size $<
clean:
	rm -f *.elf *.hex
.PHONY: all clean
