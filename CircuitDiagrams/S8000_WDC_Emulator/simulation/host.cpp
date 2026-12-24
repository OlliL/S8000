#include "host.h"

static std::vector<uint8_t> memory(1 << 24);
uint32_t memory_size = 1 << 24;
uint8_t *at(uint32_t a) { return &memory[a & 0xFFFFFF]; }

Memory *ram;

// ---- bus arbitration ------------------------------------------------------------------------------
bool cpu_active = false;                            // the CPU is inside a bus cycle
static bool granted = false, returning = false;          // returning: the CPU does not drive its lines again yet
static Driver tcc_request, tcc_bus[3]; int tcc_cycles = 0, tcc_pause = 100; bool tcc_on = false; static bool tcc_owner = false; static Time grant_start; double longest_grant = 0; int grants = 0;
static void release_cpu() { for (auto s : {"AS-", "DS-", "R/W-", "B/W-", "S0", "S1", "S2", "S3", "S4"}) put(s, -1); put_ad(-1); }
// One step of the arbiter, 40 ns
static void arbiter() {
  static Net *request = c.at(p1.at("BUSREQ-")), *grant_out = c.at(p1.at("BAO-"));
  static Time low_since = 0; bool low = request->level.v == L;
  if (!low) low_since = 0; else if (!low_since) low_since = c.now;
  if (!granted && !returning && low && !cpu_active && c.now - low_since > 300 * NS) { release_cpu(); granted = true; grant_start = c.now; ++grants; c.call(100 * NS, [] { put("BAI-", 0); }); }
  if (granted && !low) { granted = false; returning = true; longest_grant = std::max(longest_grant, (c.now - grant_start) / 1e3); c.call(150 * NS, [] { put("BAI-", 1); }); c.call(200 * NS, [] { returning = false; if (!granted) { put("AS-", 1); put("DS-", 1); put("R/W-", 1); put("B/W-", 1); put("S4", 0); status(0); } }); }
  // tape controller behind the board: BAO- of the board is its BAI-
  static Time tcc_until = 0;
  if (tcc_on && !tcc_owner && tcc_request.now.s == NONE && !low && grant_out->level.v == H && rand() % tcc_pause == 0) c.set(tcc_request, drive(L));
  if (!tcc_owner && tcc_request.now.s == STRONG && grant_out->level.v == L) { tcc_owner = true; tcc_until = c.now + 3000 * NS; for (auto &d : tcc_bus) c.set(d, drive(1)); c.set(tcc_bus[0], drive(0)); ++tcc_cycles; }
  if (tcc_owner && c.now > tcc_until) { for (auto &d : tcc_bus) c.set(d, OFF); c.set(tcc_request, OFF); tcc_owner = false; }
}
// Steps of 40 ns while somebody wants the bus, longer ones otherwise: a request is then seen up to 160 ns later
void idle(double ns) {
  static Net *request = c.at(p1.at("BUSREQ-"));
  for (Time end = c.now + Time(ns * NS); c.now < end;) {
    arbiter(); bool quiet = !granted && !tcc_on && !tcc_owner && request->level.v == H;
    wait(quiet ? std::min(200.0, std::max(40.0, (end - c.now) / 1e3)) : 40);
  }
}
void own_bus() { while (granted || sense("BAI-") != H || sense("BUSREQ-") != H) idle(40); idle(250); while (granted) idle(40); cpu_active = true; }
void next_cycle() {
  static Net *grant = c.at(p1.at("BAI-"));
  bool waited = false; while (granted || returning || grant->level.v != H) { idle(40); waited = true; }
  cpu_active = true;                                       // from here on no new grant
  if (waited) wait(100);
}
void host_connect() {
  c.connect(tcc_request, p1.at("BUSREQ-")); c.connect(tcc_bus[0], p1.at("AS-")); c.connect(tcc_bus[1], p1.at("DS-")); c.connect(tcc_bus[2], p1.at("R/W-"));
  c.parts.emplace_back(ram = new Memory);
}
