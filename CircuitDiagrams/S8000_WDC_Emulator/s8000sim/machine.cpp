#include "machine.h"
#include "emu.h"
#include "z8000.h"
#include <cstring>
#include <sstream>

Options options; Console console;
uint64_t instructions = 0; unsigned long wdc_accesses = 0;
static const Time CLOCK = 180 * NS;                        // 5.5555 MHz
static const int IO_CYCLE = 4;                             // clocks from the start of the I/O cycle to the end of the instruction
static Time cpu_time;                                      // end of the last instruction
static uint8_t prom[0x4000], monitor_ram[0x800];
static uint8_t scr = 0xE0;                                 // system configuration: boot device WDC, 9600 baud, monitor PROM on
static bool stopped = false;

// ---- console and timers ---------------------------------------------------------------------------
static struct Sio { int pointer[2] = {0, 0}; uint8_t wr[2][8] = {}; std::deque<uint8_t> received; bool in_service = false; Time next = 0; } sio;
static bool sio_interrupt() { return !sio.in_service && !sio.received.empty() && (sio.wr[1][1] & 0x18); }
static uint8_t sio_read(int port) {                        // 0 data A, 1 data B, 2 control A, 3 control B
  if (port == 1) { uint8_t v = sio.received.empty() ? 0 : sio.received.front(); if (!sio.received.empty()) sio.received.pop_front(); return v; }
  if (port == 0) return 0;
  int ch = port - 2, reg = sio.pointer[ch]; sio.pointer[ch] = 0;
  if (reg == 0) return 0x2C | (ch && !sio.received.empty());
  return reg == 1 ? 1 : reg == 2 && ch ? sio.wr[1][2] : 0;
}
static void sio_write(int port, uint8_t v) {
  if (port == 0) return;
  if (port == 1) { console.output += char(v & 0x7F); if (console.show) { putchar(v & 0x7F); fflush(stdout); } return; }
  int ch = port - 2, reg = sio.pointer[ch];
  if (reg) { sio.wr[ch][reg] = v; sio.pointer[ch] = 0; return; }
  sio.pointer[ch] = v & 7;
  if ((v & 0x38) == 0x18) { memset(sio.wr[ch], 0, 8); sio.pointer[ch] = 0; if (ch) sio.received.clear(); }
  if ((v & 0x38) == 0x38 && !ch) sio.in_service = false;
}
static struct Ctc { uint8_t control = 3; bool constant_next = false; int constant = 256; Time start = 0; } ctc[12];
static uint8_t ctc_read(int n) {                           // timer mode only
  Ctc &t = ctc[n]; if (t.control & 0x42) return t.constant;
  int64_t ticks = (c.now - t.start) / (CLOCK * (t.control & 0x20 ? 256 : 16));
  return t.constant - ticks % t.constant;
}
static void ctc_write(int n, uint8_t v) {
  Ctc &t = ctc[n];
  if (t.constant_next) { t.constant = v ? v : 256; t.constant_next = false; t.control &= ~2; t.start = c.now; }
  else if (v & 1) { t.control = v; t.constant_next = v & 4; }
}

// ---- memory and I/O as the Z8001 sees them --------------------------------------------------------
struct Board : z8000_bus {
  static bool monitor(uint32_t a) { return !(scr & 1) && a < 0x8000; }
  static uint8_t get(uint32_t a) {
    if (monitor(a)) return a < 0x4000 ? prom[a] : a < 0x4800 ? monitor_ram[a & 0x7FF] : 0xFF;
    return a < memory_size ? *at(a) : 0xFF;
  }
  static void set(uint32_t a, uint8_t v) {
    if (monitor(a)) { if (a >= 0x4000 && a < 0x4800) monitor_ram[a & 0x7FF] = v; }
    else if (a < memory_size) *at(a) = v;
  }
  static uint8_t local_read(int a) {
    if (a >= 0xFF81 && a <= 0xFF87) return sio_read((a - 0xFF81) / 2);
    if (a >= 0xFFA1 && a <= 0xFFB7) return ctc_read((a - 0xFFA1) / 8 * 4 + (a - 0xFFA1) % 8 / 2);
    return a == 0xFFC1 ? scr : 0xFF;
  }
  static void local_write(int a, uint8_t v) {
    if (a >= 0xFF81 && a <= 0xFF87) sio_write((a - 0xFF81) / 2, v);
    if (a >= 0xFFA1 && a <= 0xFFB7) ctc_write((a - 0xFFA1) / 8 * 4 + (a - 0xFFA1) % 8 / 2, v);
    if (a == 0xFFC1) scr = (scr & 0xF0) | (v & 0x0F);
    if (a == 0xFFE1) sio.in_service = false;               // RETI
  }
  uint16_t port_read(int space, uint32_t a);
  void port_write(int space, uint32_t a, uint16_t v);
  uint16_t read(int space, uint32_t a) override { return space == AS_IO || space == z8002_device::AS_SIO ? port_read(space, a) : get(a) << 8 | get(a + 1); }
  uint8_t read_byte(int space, uint32_t a) override { return space == AS_IO || space == z8002_device::AS_SIO ? port_read(space, a) : get(a); }
  void write(int space, uint32_t a, uint16_t v, uint16_t mask) override {
    if (space == AS_IO || space == z8002_device::AS_SIO) { port_write(space, mask == 0x00FF ? a | 1 : a, v); return; }
    if (mask & 0xFF00) set(a, v >> 8);
    if (mask & 0x00FF) set(a + 1, v);
  }
};
static Board board;
static const machine_config machine_setup;
struct Cpu : z8001_device {
  Cpu() : z8001_device(machine_setup, "cpu", nullptr, 0) {
    for (auto &s : spaces) s.bus = &board;
    m_iack_in[3].f = [] { sio.in_service = true; return uint16_t(0xFF00 | (sio.wr[1][1] & 4 ? (sio.wr[1][2] & 0xF1) | 4 : sio.wr[1][2])); };
    device_start(); device_reset();
  }
  int elapsed() const { return 1 - m_icount; }             // clocks of the instruction that is running
  int step() { m_icount = 1; execute_run(); return elapsed(); }
  void interrupt(bool on) { execute_set_input(VI_LINE, on ? ASSERT_LINE : CLEAR_LINE); }
  uint32_t pc() const { return m_pc; }
  bool halted() const { return m_halt; }
  std::string registers() const {
    std::string s; char b[24]; snprintf(b, sizeof b, "PC %06X FCW %04X", m_pc, m_fcw); s = b;
    for (int i = 0; i < 16; ++i) { snprintf(b, sizeof b, " R%d %04X", i, m_regs.W[i ^ 3]); s += b; }
    return s;
  }
  std::string text(uint32_t pc) {
    static auto d = create_disassembler(); util::disasm_interface::data_buffer data{[](uint32_t a) { return uint16_t(Board::get(a) << 8 | Board::get(a + 1)); }};
    std::ostringstream o; d->disassemble(o, pc, data, data); return o.str();
  }
};
static Cpu *cpu;

// An I/O cycle comes at the end of its instruction. The board gets the time up to there first.
static void until(Time t) { if (t > c.now) idle((t - c.now) / double(NS)); }
static void before_io() { until(cpu_time + (cpu->elapsed() - IO_CYCLE) * CLOCK); }
uint16_t Board::port_read(int space, uint32_t a) {
  before_io();
  int v; if (a >= 0xFF00) v = local_read(a); else if (space != AS_IO) v = 0xFFFF;
  else { next_cycle(); v = host_read(a); cpu_active = false; if (v < 0) v = 0xFF; if ((a & 0xFFE0) == 0x8000) ++wdc_accesses; }
  if (options.io && a < 0xFF00) printf("[%12.3f us] %06X in  %04X = %02X\n", c.now / 1e6, cpu->pc(), a, v);
  return v | 0xFF00;                                       // nobody at P1 drives AD8-15 in these cycles
}
void Board::port_write(int space, uint32_t a, uint16_t v) {
  before_io();
  if (options.io && a < 0xFF00 && space == AS_IO) printf("[%12.3f us] %06X out %04X = %04X\n", c.now / 1e6, cpu->pc(), a, v);
  if (a >= 0xFF00) local_write(a, v); else if (space == AS_IO) { next_cycle(); host_write(a, v); cpu_active = false; if ((a & 0xFFE0) == 0x8000) ++wdc_accesses; }
}

// ---- machine --------------------------------------------------------------------------------------
void machine_start(const std::string &rom) {
  FILE *f = fopen(rom.c_str(), "rb"); size_t n = f ? fread(prom, 1, sizeof prom, f) : 0; if (f) fclose(f);
  if (n != sizeof prom) { fprintf(stderr, "cannot load the PROM %s\n", rom.c_str()); exit(2); }
  for (uint32_t a = 0; a < memory_size; ++a) *at(a) = rand() >> 4;   // memory is undefined after power on
  for (auto &b : monitor_ram) b = rand() >> 4;
  cpu = new Cpu; cpu_time = c.now;
}
void machine_step() {
  if (!console.input.empty() && sio.received.empty() && !sio.in_service && c.now > sio.next) { sio.received.push_back(console.input.front()); console.input.pop_front(); sio.next = c.now + 300000 * NS; }
  cpu->interrupt(sio_interrupt());
  uint32_t pc = cpu->pc(); if (options.trace) printf("%06X  %-32s %s\n", pc, cpu->text(pc).c_str(), cpu->registers().c_str());
  int clocks = cpu->step(); ++instructions;
  until(cpu_time + clocks * CLOCK); cpu_time = c.now;
  stopped = cpu->halted() || (cpu->pc() == pc && Board::get(pc) == 0xE8 && Board::get(pc + 1) == 0xFF);
}
bool machine_stopped() { return stopped; }
std::string machine_state() { return cpu->registers(); }
