MCU = atmega1284p
CFLAGS = -mmcu=$(MCU) -O2 -std=gnu11 -Wall -Wextra -ffunction-sections -Wl,--gc-sections
SRC = main.c host_registers.c bus_master.c disk_image.c trace.c image.S ../common/uart.c ../core/controller.c ../core/address.c
HDR = $(wildcard *.h ../common/*.h ../core/*.h)
# File system with the program that the CPU loads. boot.img is in git; "make image" needs the ZEUS tools.
ZEUS ?= $(HOME)/git/ZEUS-WEGA/host
BOOT ?= ../../testprogram/boot
BLOCKS = 64

all: emulator.hex
emulator.elf: $(SRC) $(HDR) boot.img
	avr-gcc $(CFLAGS) -o $@ $(SRC)
emulator.hex: emulator.elf
	avr-objcopy -O ihex -R .eeprom $< $@
	avr-size $<
image:
	python3 $(ZEUS)/tools/wegafs.py format boot.img $(BLOCKS) 500000000
	python3 $(ZEUS)/tools/wegafs.py put boot.img /boot $(BOOT) 755 0 0 500000000
	truncate -s $$(( $(BLOCKS) * 512 )) boot.img
clean:
	rm -f *.elf *.hex
.PHONY: all image clean
