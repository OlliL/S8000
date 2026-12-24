// The S8000 around the board: memory with WAIT-, bus arbiter of the CPU board, tape controller as second bus master
#pragma once
#include "bus.h"
#include <algorithm>
extern uint32_t memory_size;                               // bytes, nothing answers above
uint8_t *at(uint32_t address);                             // a byte of the memory

// ---- memory ---------------------------------------------------------------------------------------
struct Memory : Part {
  std::vector<std::string> names; std::vector<Val> last; Driver data[16], wait_line;
  int address = -1, cycles = 0; bool reading = false; Time as_low = 0, as_high = 0, ds_low = 0, ready = 0;
  double access = 350, slow = 0;                           // ns after AS-; additional time signalled with WAIT-
  double min_as = 1e9, min_ds = 1e9, min_setup = 1e9, longest = 0;
  int line(const std::string &s) { Net *n = c.at(p1.at(s)); in.push_back(n); names.push_back(s); n->readers.push_back({this, int(in.size()) - 1}); return in.size() - 1; }
  int as, ds, rw, bw, s[5], ad[24];
  Memory() : Part(::c, "memory", X) {
    as = line("AS-"); ds = line("DS-"); rw = line(p1.count("R/W-") ? "R/W-" : "R{slash}W-"); bw = line("B/W-");
    for (int i = 0; i < 5; ++i) s[i] = line("S" + std::to_string(i));
    for (int i = 0; i < 24; ++i) ad[i] = line("AD" + std::to_string(i));
    for (int i = 0; i < 16; ++i) c.connect(data[i], p1.at("AD" + std::to_string(i)));
    c.connect(wait_line, p1.at("WAIT-"));
  }
  int value(int first, int n, Time *changed) { int v = 0; for (int i = 0; i < n; ++i) { Val b = get(ad[first + i]); if (b == X) return -1; v |= b << i; if (changed) *changed = std::max(*changed, in[ad[first + i]]->changed); } return v; }
  bool memory_status() { return get(s[0]) == L && get(s[1]) == L && get(s[2]) == L && get(s[3]) == H && get(s[4]) == L; }
  void changed(int i) override {
    if (i < 0) return;
    if (int(last.size()) < int(in.size())) last.resize(in.size(), H);
    Val now = get(i); if (i <= ds && now == last[i]) return;   // a change of the driver is no edge
    last[i] = now;
    if (i == as && get(as) == L) as_low = c.now;
    if (i == as && get(as) == H) {
      address = -1; if (!memory_status()) return;
      Time t = 0; address = value(0, 24, &t);
      if (address < 0 || (address & 1)) { c.report("memory", "address not valid"); address = -1; return; }
      if (uint32_t(address) >= memory_size) { c.report("memory", "no memory at this address"); address = -1; return; }
      min_setup = std::min(min_setup, (c.now - t) / 1e3); min_as = std::min(min_as, (c.now - as_low) / 1e3);
      if (get(bw) != L) c.report("memory", "B/W- is not word");
      as_high = c.now; ready = as_high + Time((access + slow) * NS); ++cycles;
      if (slow > 0) { c.schedule(wait_line, drive(L), 50 * NS); c.call(Time((access + slow) * NS), [this] { c.schedule(wait_line, OFF, 0); }); }
    }
    if (i >= ad[0] && address >= 0 && as_high && c.now - as_high < 20 * NS) c.report("memory", "address changed " + std::to_string((c.now - as_high) / 1000) + " ns after AS-");
    if (i == ds && get(ds) == L && address >= 0) {
      ds_low = c.now; reading = get(rw) == H;
      if (reading) for (int k = 0; k < 16; ++k) { int v = at(address + (k < 8))[0] >> (k & 7) & 1; c.schedule(data[k], drive(X), 15 * NS); Time d = std::max<Time>(ready - c.now, 60 * NS); int a = address; c.call(d, [=] { if (reading && address == a && get(ds) == L) c.schedule(data[k], drive(v), 0); }); }
    }
    if (i == ds && get(ds) == H && address >= 0) {
      double low = (c.now - ds_low) / 1e3; min_ds = std::min(min_ds, low); longest = std::max(longest, (c.now - as_low) / 1e3);
      if (c.now < ready) c.report("memory", "DS- ends before the memory is ready");
      if (reading) for (auto &d : data) c.schedule(d, OFF, 15 * NS);
      else {
        Time t = 0; int v = value(0, 16, &t);
        if (v < 0 || t > ds_low) c.report("memory", "write data not stable during DS-");
        if (v >= 0) { *at(address) = v >> 8; *at(address + 1) = v; }
      }
      reading = false; address = -1;
    }
  }
};
extern Memory *ram;

// ---- bus arbitration ------------------------------------------------------------------------------
extern bool cpu_active;                                    // the CPU is inside a bus cycle
extern bool tcc_on; extern int tcc_cycles, tcc_pause;      // transfers of the tape controller, mean pause between them in 40 ns
extern int grants; extern double longest_grant;            // ns
void host_connect();                                       // memory and tape controller to the bus
void idle(double ns);                                      // the CPU makes no bus cycle at P1
void own_bus();                                            // wait until nobody else wants the bus, then start a cycle
void next_cycle();                                         // as the real CPU: a cycle can come before a request is granted
