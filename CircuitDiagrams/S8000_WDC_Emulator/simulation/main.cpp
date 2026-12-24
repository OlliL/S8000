// Board simulation with the real firmware (simavr) and models of the S8000 bus.
#include "bus.h"
#include <cstring>
#include <algorithm>
extern "C" {
#include <simavr/sim_avr.h>
#include <simavr/sim_elf.h>
#include <simavr/avr_uart.h>
#include <simavr/avr_ioport.h>
}
extern double ram_pulse;
Circuit c;
static avr_t *avr; static bool held = true; static Time avr_base; static std::string serial; static bool echo = true;
static const Time CLOCK = 50 * NS;

static void avr_start(const char *elf) {
  elf_firmware_t fw; memset(&fw, 0, sizeof fw);
  if (elf_read_firmware(elf, &fw)) exit(2);
  avr = avr_make_mcu_by_name("atmega1284p"); avr_init(avr); avr->log = LOG_NONE; avr->frequency = 20000000;
  avr_load_firmware(avr, &fw); avr->frequency = 20000000; avr->run_cycle_limit = 1;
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
static void bus_pins() {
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

// ---- tests ------------------------------------------------------------------------------------
int bad = 0;
void check(const std::string &name, bool ok) { printf("%-66s %s\n", name.c_str(), ok ? "ok" : "ERROR"); bad += !ok; }
int problems() { int n = 0; for (auto &m : c.messages) n += m.second; return n; }

// The slave side needs no program: ATmega empty (all pins open)
static void test_slave() {
  terminate(); build(c); bus_idle(); wait(2000); c.messages.clear();
  auto z = [](const char *s) { for (auto d : c.at(p1.at(s))->drivers) if (d->pin[0] == 'U' && d->now.s == STRONG) return false; return true; };
  bool quiet = true; for (auto &i : p1) if (i.first != "BAO-") quiet &= z(i.first.c_str());
  check("ATmega blank: the board drives no bus line", quiet && sense("BUSREQ-") == H);
  put("BAI-", 0); wait(50); bool g = sense("BAO-") == L; put("BAI-", 1); wait(50); check("ATmega blank: BAI- is passed on to BAO-", g && sense("BAO-") == H);
  int wrong = 0; double worst = 0, v;
  for (int d : {0x00, 0xFF, 0x55, 0xAA, 0x5A, 0xA5}) for (int a = 0; a <= 16; ++a) { host_write(0x8000 + a, (d ^ a) * 0x101); wrong += host_read(0x8000 + a, 2, &v) != (d ^ a); worst = std::max(worst, v); }
  check("Write and read registers 8000h-8010h (OUTB)", !wrong);
  printf("  data valid %.0f ns after DS-, original 256-264 ns\n", worst);
  wrong = 0; for (int a = 0; a <= 16; ++a) host_write(0x8000 + a, 0x1100 + a);
  for (int a = 0; a <= 16; ++a) wrong += host_read(0x8000 + a) != a;
  check("Word access (OUT, as in ZEUS) changes only one register", !wrong);
  int before = problems();
  wrong = 0; for (int st = 0; st < 16; ++st) if (st != 2) for (int a = 0; a <= 16; ++a) { host_write(0x8000 + a, 0xEE, st); }
  for (int a : {0x0040, 0x007F, 0x7F00, 0x80F0, 0x8020, 0x8080, 0x8100, 0x9000, 0xFF00, 0xFFC1, 0x0000}) host_write(a, 0xEE);
  put("S4", 1); host_write(0x8003, 0xEE); put("S4", 0);
  for (int a = 0; a <= 16; ++a) wrong += host_read(0x8000 + a) != a;
  check("Other addresses (TCC, SMC, MDC, CPU), status and S4: no reaction", !wrong);
  check("No setup or pulse width violation, no bus conflict", !problems() && !before);
}
static bool run_firmware(double limit_ms, const char *end) {
  Time stop = c.now + Time(limit_ms * 1e6 * NS);
  while (c.now < stop && serial.find(end) == std::string::npos && !(c.quiet && serial.find("ERROR") != std::string::npos)) wait(100000);
  return serial.find(end) != std::string::npos;
}
static void plug() {                                       // test plug, as described in firmware/selftest/README.md
  auto pin = [](const std::string &s) { return c.pin_net.at(p1.at(s)); };   // the plug touches pins, which may be open
  for (auto s : {"S0", "S2", "S3", "S4"}) c.join(pin(s), "GND");
  c.join("MAS-", pin("AS-")); c.join("MDS-", pin("DS-")); c.join("RAMWR-", pin("R/W-")); c.join(pin("BUSREQ-"), pin("BAI-")); c.join(pin("BAO-"), pin("WAIT-"));
  for (int i = 0; i < 8; ++i) c.join(pin("AD" + std::to_string(8 + i)), pin("AD" + std::to_string(16 + i)));
}
int main(int n, char **v) {
  std::string mode = n > 1 ? v[1] : "", net = "S8000_WDC_Emulator.net"; const char *elf = nullptr; bool with_plug = true;
  std::vector<std::pair<std::string, std::string>> shorts; std::vector<std::string> opens; unsigned seed = 1;
  for (int i = 2; i < n; ++i) {
    std::string a = v[i];
    if (a == "--min") c.speed = MIN; else if (a == "--max") c.speed = MAX; else if (a == "--no-plug") with_plug = false;
    else if (a == "--quiet") c.quiet = true, echo = false; else if (a == "--open") opens.push_back(v[++i]);
    else if (a == "--short") { shorts.push_back({v[i + 1], v[i + 2]}); i += 2; } else if (a == "--pulse") ram_pulse = atof(v[++i]);
    else if (a == "--low") T.write_low = atof(v[++i]); else if (a == "--seed") seed = atoi(v[++i]); else elf = v[i];
  }
  srand(seed); setvbuf(stdout, nullptr, _IOLBF, 0); c.load(net);
  bus_pins();
  for (auto &s : shorts) c.join(s.first, s.second);
  for (auto &o : opens) { if (!c.pin_net.count(o)) { fprintf(stderr, "no pin %s\n", o.c_str()); return 2; } c.pin_net[o] = "open:" + o; }
  if (mode == "slave") { test_slave(); printf("%s\n", bad ? "ERROR" : "all ok"); return bad != 0; }
  if (mode == "selftest" && elf) {
    if (with_plug) plug();
    static Driver s1, rst; if (with_plug) { s1.pin = "plug"; s1.net = c.net(c.pin_net.at(p1.at("S1"))); s1.net->drivers.push_back(&s1); c.set(s1, {H, PULL}); rst.pin = "plug"; rst.net = c.net(c.pin_net.at(p1.at("RESET-"))); rst.net->drivers.push_back(&rst); c.set(rst, {H, PULL}); }
    avr_start(elf); build(c); avr_pins->reset = avr_reset_line; avr_pins->changed(32); if (held) { c.run(1000 * NS); avr_pins->changed(32); }
    bool done = run_firmware(c.quiet ? 500 : 6000, "Press any key");
    bool ok = done && serial.find(" 0 errors") != std::string::npos && (!with_plug || serial.find("Part 1 and 2") != std::string::npos);
    if (!c.quiet) { printf("\nTime %.1f ms\n", c.now / 1e9); for (auto &m : c.messages) printf("Model: %s %d\n", m.first.c_str(), m.second); }
    else printf("%s\n", ok ? "OK" : "ERROR");
    return ok ? 0 : 1;
  }
  if (mode == "emulator" && elf) {
    terminate(); avr_start(elf); build(c); bus_idle(); avr_pins->reset = avr_reset_line; avr_pins->changed(32);
    echo = false; test_emulator(serial); printf("%s\n", bad ? "ERROR" : "all ok"); return bad != 0;
  }
  fprintf(stderr, "usage: sim slave | emulator emulator.elf | selftest firmware.elf [--no-plug] [--min|--max] [--pulse ns] [--low ns] [--open U1-3] [--short NET NET] [--quiet]\n"); return 2;
}
