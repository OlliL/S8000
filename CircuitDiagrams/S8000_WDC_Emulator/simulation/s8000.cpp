// The S8000 around the emulator board: CPU with the disk routines of its firmware, memory with WAIT-, tape controller as
// second bus master. Used to test the emulator firmware.
#include "bus.h"
#include <algorithm>
#include <cstring>

static std::vector<uint8_t> memory(1 << 24), image;
static uint8_t *at(uint32_t a) { return &memory[a & 0xFFFFFF]; }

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
static Memory *ram;

// ---- bus arbitration ------------------------------------------------------------------------------
static bool cpu_active = false;                            // the CPU is inside a bus cycle
static bool granted = false;
static Driver tcc_request, tcc_bus[3]; static int tcc_cycles = 0; static bool tcc_on = false, tcc_owner = false; static Time grant_start; static double longest_grant = 0; static int grants = 0;
static void release_cpu() { for (auto s : {"AS-", "DS-", "R/W-", "B/W-", "S0", "S1", "S2", "S3", "S4"}) put(s, -1); put_ad(-1); }
// One step of the arbiter, 40 ns
static void arbiter() {
  static Time low_since = 0; bool low = sense("BUSREQ-") == L;
  if (!low) low_since = 0; else if (!low_since) low_since = c.now;
  if (!granted && low && !cpu_active && c.now - low_since > 300 * NS) { release_cpu(); granted = true; grant_start = c.now; ++grants; c.call(100 * NS, [] { put("BAI-", 0); }); }
  if (granted && !low) { granted = false; longest_grant = std::max(longest_grant, (c.now - grant_start) / 1e3); c.call(150 * NS, [] { put("BAI-", 1); }); c.call(200 * NS, [] { if (!granted) { put("AS-", 1); put("DS-", 1); put("R/W-", 1); put("B/W-", 1); put("S4", 0); status(0); } }); }
  // tape controller behind the board: BAO- of the board is its BAI-
  static Time tcc_until = 0;
  if (tcc_on && !tcc_owner && tcc_request.now.s == NONE && !low && sense("BAO-") == H && rand() % 100 == 0) c.set(tcc_request, drive(L));
  if (!tcc_owner && tcc_request.now.s == STRONG && sense("BAO-") == L) { tcc_owner = true; tcc_until = c.now + 3000 * NS; for (auto &d : tcc_bus) c.set(d, drive(1)); c.set(tcc_bus[0], drive(0)); ++tcc_cycles; }
  if (tcc_owner && c.now > tcc_until) { for (auto &d : tcc_bus) c.set(d, OFF); c.set(tcc_request, OFF); tcc_owner = false; }
}
static void idle(double ns) { for (Time end = c.now + Time(ns * NS); c.now < end;) { arbiter(); wait(40); } }
static void own_bus() { while (granted || sense("BAI-") != H || sense("BUSREQ-") != H) idle(40); idle(250); while (granted) idle(40); cpu_active = true; }
static void out(int a, int v) { own_bus(); host_write(a, v); cpu_active = false; idle(1400); }
static int in(int a) { own_bus(); int v = host_read(a); cpu_active = false; idle(1000); return v; }

// ---- CPU firmware 1.2, p.disk.s -------------------------------------------------------------------
static double busy_time;
static int command(int code) {                             // WDCBOOT_CMD, but with a limit
  out(0x8000, code); Time start = c.now; int s;
  auto late = [&] { return c.now - start > Time(100e6) * NS; };
  while (!((s = in(0x8010)) & 0x80)) if (late()) { printf("  command %02X is not accepted\n", code); return -1; }
  for (;;) { s = in(0x8010); if (s < 0 || (s & 2) || (s & 8)) break; if (late()) { printf("  command %02X does not end\n", code); return -2; } }
  busy_time = (c.now - start) / 1e6; return s;
}
static int request(int code, int unit, int head, int cylinder, int sector, int count, uint32_t address) {
  int v[] = {unit, head, cylinder & 255, cylinder >> 8, sector, 0, 0, count & 255, count >> 8, int(address & 255), int(address >> 8 & 255), int(address >> 16)};
  for (int i = 0; i < 12; ++i) if (i != 5 && i != 6) out(0x8001 + i, v[i]);
  return command(code);
}
static int heads = 3, sectors = 24;
static int read_block(int block, uint32_t to = 0xFA00, int words = 256, int code = 1) { int t = block / sectors; return request(code, 0, t % heads, t / heads, block % sectors, words, to); }
static unsigned word(uint32_t a) { return *at(a) << 8 | *at(a + 1); }

// DSK_BOOT: 16h, then look for a file in the root directory and load it to address 0
static bool boot(const char *name, std::string &problem) {
  for (int i = 0; i < 24; ++i) *at(0xFEB4 + i) = 0xEE;
  out(0x800A, 0xFEB4); out(0x800B, 0xB4FE); out(0x800C, 0); out(0x8010, 0);
  if (command(0x16) != 0xF9) { problem = "command 16h"; return false; }
  heads = *at(0xFEB6); sectors = *at(0xFEB7);
  if (heads != 3 || sectors != 24) { problem = "geometry"; return false; }
  int inode = 2; std::vector<int> blocks; unsigned size;
  auto read_inode = [&] {
    if (read_block((inode + 15) >> 3) != 0xF9) return false;
    uint32_t p = 0xFA00 + ((inode + 15) & 7) * 64 + 8; size = word(p) << 16 | word(p + 2); blocks.clear();
    for (int i = 0; i < 10; ++i) blocks.push_back(*at(p + 4 + 3 * i) << 16 | word(p + 5 + 3 * i));
    return true;
  };
  if (!read_inode()) { problem = "inode 2"; return false; }
  inode = 0;
  for (unsigned b = 0; b < (size + 511) / 512 && !inode; ++b) { read_block(blocks[b]); for (int e = 0; e < 512; e += 16) if (word(0xFA00 + e) && !strncmp((char *)at(0xFA02 + e), name, 14)) { inode = word(0xFA00 + e); break; } }
  if (!inode) { problem = "file not found"; return false; }
  if (!read_inode()) { problem = "inode"; return false; }
  uint32_t to = 0;
  for (unsigned b = 0; b < (size + 511) / 512; ++b) {
    if (read_block(blocks[b]) != 0xF9) { problem = "read"; return false; }
    int skip = 0; if (!b) { if (word(0xFA00) != 0xE707) { problem = "magic number"; return false; } skip = 0x18 + word(0xFA0A); }
    memcpy(at(to), at(0xFA00 + skip), 512 - skip); to += 512 - skip;
  }
  return true;
}

static void pattern(uint32_t block, uint8_t *d) { unsigned w = (block >> 16) + (block & 0xFFFF); d[0] = block >> 24; d[1] = block >> 16; d[2] = block >> 8; d[3] = block; for (int i = 4; i < 512; i += 2) { w += 0x9E37; d[i] = w >> 8; d[i + 1] = w; } }
static bool guarded(uint32_t a, uint32_t n) { for (int i = 1; i <= 8; ++i) if (*at(a - i) != 0xAA || *at(a + n - 1 + i) != 0xAA) return false; return true; }
static bool read_pattern(int block, uint32_t to, int words) {
  uint32_t n = 2 * words; memset(at(to - 8), 0xAA, n + 16); if (read_block(block, to, words) != 0xF9) return false;
  uint8_t e[512]; for (uint32_t i = 0; i < n; ++i) { if (i % 512 == 0) pattern(block + i / 512, e); if (*at(to + i) != e[i % 512]) return false; }
  return guarded(to, n);
}
static bool window(uint32_t a, int words) {                // 8 blocks on each side of the boundary between cylinder 59 and 60
  std::vector<uint8_t> v(2 * words); for (auto &b : v) b = rand(); memcpy(at(a), v.data(), v.size());
  if (read_block(4312, a, words, 2) != 0xF9) return false;
  uint32_t to = 0x450000; memset(at(to - 8), 0xAA, v.size() + 16); if (read_block(4312, to, words) != 0xF9) return false;
  return !memcmp(at(to), v.data(), v.size()) && guarded(to, v.size());
}

void test_emulator(const std::string &serial) {
  if (FILE *f = fopen("../firmware/emulator/boot.img", "rb")) { image.resize(1 << 16); image.resize(fread(image.data(), 1, image.size(), f)); fclose(f); }
  c.connect(tcc_request, p1.at("BUSREQ-")); c.connect(tcc_bus[0], p1.at("AS-")); c.connect(tcc_bus[1], p1.at("DS-")); c.connect(tcc_bus[2], p1.at("R/W-"));
  c.parts.emplace_back(ram = new Memory);
  Time start = c.now; int s; while ((s = in(0x8010)) != 0xF1 && c.now - start < Time(200e6) * NS) {}
  printf("  ready %.2f ms after the release of the reset\n", (c.now - start) / 1e9); check("Idle status F1h", s == 0xF1);
  c.messages.clear();

  out(0x8001, 0xA5); bool ok = in(0x8001) == 0xA5; out(0x8001, 0); check("Power-up test: register 8001h, command 04h", ok && command(4) == 0xF9);
  std::string problem; ok = boot("boot", problem); check("Boot: command 16h, file system, program loaded " + problem, ok && !memcmp(at(0x1C), "\r\nS8000 WDC", 11));
  int wrong = 0; for (unsigned b = 0; b < image.size() / 512; b += b < 12 ? 1 : 7) { memset(at(0xFA00), 0, 512); wrong += read_block(b) != 0xF9 || memcmp(at(0xFA00), &image[b * 512], 512); } check("Blocks of the image", !wrong);

  // the first status after a command must never show the end of the command before
  double limit = 0; wrong = 0;
  for (double gap = 1900; gap >= 700; gap -= 100) { bool good = true; for (int i = 0; i < 40; ++i) { idle(500 + rand() % 3000); own_bus(); host_write(0x8000, 0); wait(gap - 300 - T.as - T.read_ds); int v = host_read(0x8010); cpu_active = false; good &= v >= 0 && !(v & 0x80 && v & 8); idle(150000); } if (good) limit = gap; else break; }
  printf("  bit 7 is cleared in time down to %.0f ns between the two DS- (CPU: about 1840 ns)\n", limit); check("Bit 7 cleared after a command", limit && limit <= 1500);

  ok = true; static const int counts[] = {1, 2, 63, 64, 65, 255, 256, 257, 700}; for (int n : counts) ok &= read_pattern(20000 + n, 0x300000 + 2 * n, n); check("Read 1 to 700 words, neighbours unchanged", ok);
  check("Read over a 64 KB boundary", read_pattern(71, 0x12FF80, 512) && read_pattern(43198, 0x13FFFE, 512));
  ok = true; for (int i = 0; i < 12; ++i) ok &= read_pattern(100 + rand() % 4000 + (i & 1) * 38000, rand() % 0xF00000 / 2 * 2 + 0x10000, 256); check("Random blocks and addresses", ok);
  check("Write and read back, also over 64 KB and a cylinder", window(0x500000, 1) && window(0x51FF00, 2100) && window(0x520000, 4096));
  for (int k : {0x0000, 0xFFFF, 0x5555, 0xAAAA}) { for (int i = 0; i < 512; i += 2) { int v = i & 2 ? k : ~k; *at(0x530000 + i) = v >> 8; *at(0x530001 + i) = v; } std::vector<uint8_t> v(at(0x530000), at(0x530200)); read_block(4319, 0x530000, 256, 2); read_block(4319, 0x540000); ok &= !memcmp(at(0x540000), v.data(), 512); } check("Patterns with all bits changing", ok);
  double read_time, write_time; longest_grant = 0; read_block(20000, 0x300000, 4096); read_time = busy_time; read_block(4312, 0x300000, 4096, 2); write_time = busy_time; printf("  8 KB: read %.1f ms, write %.1f ms, longest bus grant %.0f us\n", read_time / 1000, write_time / 1000, longest_grant / 1000);

  ok = read_block(2, 0x300000, 256, 2) == 0xFD && request(3, 0, 0, 0, 0, 0, 0x8000) == 0xF9 && word(0x8000) == 0 && *at(0x8004) == 0x04; check("Write to the image: error, detailed status write protected", ok);
  ok = read_block(43199, 0x300000, 257) == 0xFA && request(1, 0, 3, 0, 0, 1, 0) == 0xFA && request(4, 1, 0, 0, 0, 0, 0) == 0xFD && request(4, 4, 0, 0, 0, 0, 0) == 0xFA && request(0x0A, 0, 0, 0, 0, 0, 0) == 0xFA; check("Rejected requests, missing drive", ok);
  check("Command 15h", request(0x15, 0, 0, 0, 0, 0, 0x8000) == 0xF9 && word(0x8000) == 0x6111 && word(0x8002) == 0x000C);

  ram->slow = 900; check("Slow memory with WAIT-", read_pattern(30000, 0x200000, 300) && window(0x210000, 300)); ram->slow = 0;
  tcc_on = true; ok = true; for (int i = 0; i < 6; ++i) ok &= read_pattern(31000 + i, 0x220000, 256) && window(0x230000, 300); int with = tcc_cycles; tcc_on = false; idle(20000); check("Second bus master behind the board", ok && with > 20);
  printf("  %d transfers of the second master, %d grants, longest %.0f us\n", with, grants, longest_grant / 1000);
  idle(30e6);
  check("Trace on the serial interface", serial.find("S8000 WDC Emulator") != std::string::npos && serial.find("16 U00 H00 C0000 S00 N0000 A00FEB4 =F9") != std::string::npos);
  printf("  memory cycles: AS- low %.0f ns, address before the end of AS- %.0f ns, DS- low %.0f ns, longest cycle %.0f ns, %d cycles\n", ram->min_as, ram->min_setup, ram->min_ds, ram->longest, ram->cycles);
  int lost = c.messages["RAM write lost by arbitration"]; printf("  status writes repeated because the CPU was reading: %d\n", lost);
  check("No timing violation, no bus conflict", problems() == lost); for (auto &m : c.messages) if (m.second) printf("  Model: %s %d\n", m.first.c_str(), m.second);
}
