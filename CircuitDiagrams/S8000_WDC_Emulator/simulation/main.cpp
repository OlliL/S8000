// Tests of the board: bus cycles of the CPU, self test, emulator firmware
#include "bus.h"
#include <algorithm>
#include <cstring>
extern double ram_pulse;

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
    avr_start(elf); build(c); avr_connect(); if (held) { c.run(1000 * NS); avr_pins->changed(32); }
    bool done = run_firmware(c.quiet ? 500 : 6000, "Press any key");
    bool ok = done && serial.find(" 0 errors") != std::string::npos && (!with_plug || serial.find("Part 1 and 2") != std::string::npos);
    if (!c.quiet) { printf("\nTime %.1f ms\n", c.now / 1e9); for (auto &m : c.messages) printf("Model: %s %d\n", m.first.c_str(), m.second); }
    else printf("%s\n", ok ? "OK" : "ERROR");
    return ok ? 0 : 1;
  }
  if ((mode == "emulator" || mode == "timing") && elf) {
    terminate(); avr_start(elf); build(c); bus_idle(); avr_connect();
    echo = false; if (mode == "timing") test_timing(); else test_emulator(serial); printf("%s\n", bad ? "ERROR" : "all ok"); return bad != 0;
  }
  fprintf(stderr, "usage: sim slave | emulator emulator.elf | timing emulator.elf | selftest firmware.elf [--no-plug] [--min|--max] [--pulse ns] [--low ns] [--open U1-3] [--short NET NET] [--quiet]\n"); return 2;
}
