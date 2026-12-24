// CPU side of the ZBI bus at P1
#pragma once
#include "circuit.h"
struct Cycle { double as = 168, before = 32, after = 8, write_ds = 464, write_low = 56, hold = 8, read_ds = 200, read_low = 320, sample = 300; };
extern Circuit c;
extern Cycle T;                                            // worst cases of the captures
extern std::map<std::string, std::string> p1;              // signal -> pin of P1
extern int bad;
void wait(double ns);
void put(const std::string &signal, int value);            // -1: release
void put_ad(int value);
int get_ad(int bits);
Val sense(const std::string &signal);
void status(int s);
void bus_idle();
void host_write(int address, int data, int status = 2);
int host_read(int address, int status = 2, double *valid = nullptr);
void check(const std::string &name, bool ok);
int problems();
extern std::string serial; extern bool held, echo;          // serial output and reset state of the ATmega
void avr_start(const char *file);                          // .elf or .hex
void avr_connect();                                        // after build()
void bus_pins();
void terminate();
void test_emulator(const std::string &serial);
void test_timing();                                        // lengths of the cycles for each Bus Timing
