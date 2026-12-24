// The board with its ATmega (simavr) and the CPU side of the ZBI bus at P1. Used by "sim" and by ../s8000sim.
#include "bus.h"
#include <cstring>
#include <algorithm>
extern "C" {
#include <simavr/sim_avr.h>
#include <simavr/sim_elf.h>
#include <simavr/sim_hex.h>
#include <simavr/avr_uart.h>
#include <simavr/avr_ioport.h>
}
Circuit c;
static avr_t *avr; static Time avr_base;
bool held = true, echo = true; std::string serial;
static const Time CLOCK = 50 * NS;

// Firmware as .elf or .hex
void avr_start(const char *file) {
  avr = avr_make_mcu_by_name("atmega1284p"); avr_init(avr); avr->log = LOG_NONE;
  const char *dot = strrchr(file, '.');
  if (dot && !strcmp(dot, ".hex")) {
    uint32_t size = 0, start = 0; uint8_t *code = read_ihex_file(file, &size, &start);
    if (!code || start + size > avr->flashend + 1) { fprintf(stderr, "cannot load %s\n", file); exit(2); }
    memcpy(avr->flash + start, code, size); avr->codeend = avr->flashend; free(code);
  } else {
    elf_firmware_t fw; memset(&fw, 0, sizeof fw);
    if (elf_read_firmware(file, &fw)) { fprintf(stderr, "cannot load %s\n", file); exit(2); }
    avr_load_firmware(avr, &fw);
  }
  avr->frequency = 20000000; avr->run_cycle_limit = 1;
  uint32_t f = 0; avr_ioctl(avr, AVR_IOCTL_UART_GET_FLAGS('0'), &f); f &= ~(AVR_UART_FLAG_STDIO | AVR_UART_FLAG_POOL_SLEEP); avr_ioctl(avr, AVR_IOCTL_UART_SET_FLAGS('0'), &f);
  avr_irq_register_notify(avr_io_getirq(avr, AVR_IOCTL_UART_GETIRQ('0'), UART_IRQ_OUTPUT), [](avr_irq_t *, uint32_t v, void *) { serial += char(v); if (echo && v != '\r') putchar(v); }, nullptr);
}
static uint8_t last_ddr[4], last_port[4];
static void pins_out() {
  for (int p = 0; p < 4; ++p) {
    uint8_t d = avr->data[0x21 + 3 * p], v = avr->data[0x22 + 3 * p];
    if (p == 3) { if (avr->data[0xC1] & 8) { d |= 2; v |= 2; } if (avr->data[0xC1] & 16) d &= ~1; }   // UART pins
    uint8_t m = (d ^ last_ddr[p]) | (v ^ last_port[p]);
    if (m) { last_ddr[p] = d; last_port[p] = v; avr_pins->output(p, d, v, m, 8 * NS); }
  }
}
static void avr_reset_line(bool run) {
  if (!avr || run != held) return;
  held = !run;
  if (run) { avr_reset(avr); avr_base = c.now + 4 * CLOCK - Time(avr->cycle) * CLOCK; memset(last_ddr, 0, 4); memset(last_port, 0, 4); }
  else for (int p = 0; p < 4; ++p) avr_pins->output(p, 0, 0, 0xFF, 20 * NS);
}
// Runs board and ATmega up to a time
static void advance(Time until) {
  while (avr && !held) {
    Time t = avr_base + Time(avr->cycle) * CLOCK;
    if (t >= until) break;
    c.run(t); if (held) break;
    for (int p = 0; p < 4; ++p) avr->data[0x20 + 3 * p] = avr_pins->seen[p];
    static int int0 = -1; if (int l = avr_pins->seen[3] >> 2 & 1; l != int0) { int0 = l; avr_raise_irq(avr_io_getirq(avr, AVR_IOCTL_IOPORT_GETIRQ('D'), 2), l); }
    if (int s = avr_run(avr); s == cpu_Done || s == cpu_Crashed) { c.report("firmware", "ATmega stopped"); held = true; break; }
    c.run(avr_base + Time(avr->cycle) * CLOCK); pins_out();
  }
  c.run(until);
}
void wait(double ns) { advance(c.now + Time(ns * NS)); }

// ---- bus of the S8000 -------------------------------------------------------------------------
static std::map<std::string, Driver> bus; static std::map<std::string, Driver> term;
std::map<std::string, std::string> p1;              // signal -> pin of P1
void bus_pins() {
  for (auto &i : c.pin_net) if (i.first.rfind("P1-", 0) == 0 && i.second.rfind("unconnected", 0) && i.second != "GND" && i.second != "+5V") if (!p1.count(i.second)) p1[i.second] = i.first;
}
void put(const std::string &s, int v) { auto &d = bus[s]; if (!d.net) c.connect(d, p1.at(s)); c.set(d, v < 0 ? OFF : drive(v)); }
Val sense(const std::string &s) { return c.at(p1.at(s))->level.v; }
void put_ad(int v) { for (int i = 0; i < 16; ++i) put("AD" + std::to_string(i), v < 0 ? -1 : v >> i & 1); }
int get_ad(int bits) { int r = 0; for (int i = 0; i < bits; ++i) { Val v = sense("AD" + std::to_string(i)); if (v == X) return -1; r |= v << i; } return r; }
void status(int s) { for (int i = 0; i < 4; ++i) put("S" + std::to_string(i), s >> i & 1); }
void terminate() { for (auto &i : p1) if (i.first.rfind("_THRU") == std::string::npos && i.first != "BAO-") { auto &d = term[i.first]; c.connect(d, i.second); c.set(d, {H, PULL}); } }
void bus_idle() { put("AS-", 1); put("DS-", 1); put("R/W-", 1); put("B/W-", 1); put("S4", 0); put("BAI-", 1); put("RESET-", 1); status(0); put_ad(-1); }
Cycle T;  // worst cases of the captures
static void address(int a, int st, bool read) {
  status(st); put("R/W-", read); wait(10); put("AS-", 0); wait(T.as - T.before); put_ad(a); wait(T.before); put("AS-", 1); wait(T.after);
}
void host_write(int a, int data, int st) {      // data on all 16 lines as OUT does it
  address(a, st, false); put_ad(-1); wait(T.write_ds - 328 - T.after); put_ad(data); wait(328);
  put("DS-", 0); wait(T.write_low); put("DS-", 1); wait(T.hold); put_ad(-1); wait(100); status(0); wait(200);
}
int host_read(int a, int st, double *valid) {
  address(a, st, true); put_ad(-1); wait(T.read_ds - T.after); put("DS-", 0); Time t = c.now; wait(T.sample);
  int v = get_ad(8); if (valid) { *valid = 0; for (int i = 0; i < 8; ++i) *valid = std::max(*valid, (c.at(p1.at("AD" + std::to_string(i)))->changed - t) / 1000.0); }
  wait(T.read_low - T.sample); put("DS-", 1); wait(60); status(0); wait(200); return v;
}
void avr_connect() { avr_pins->reset = avr_reset_line; avr_pins->changed(32); }

int bad = 0;
void check(const std::string &name, bool ok) { printf("%-66s %s\n", name.c_str(), ok ? "ok" : "ERROR"); bad += !ok; }
int problems() { int n = 0; for (auto &m : c.messages) n += m.second; return n; }
