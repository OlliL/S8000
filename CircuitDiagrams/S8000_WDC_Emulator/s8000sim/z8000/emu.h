// The small part of MAME's framework that the Z8000 core needs, so that the core compiles outside of MAME.
#pragma once
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <functional>
#include <memory>
#include <ostream>
#include <string>
#include <utility>
#include <vector>

typedef uint8_t u8; typedef uint16_t u16; typedef uint32_t u32; typedef uint32_t offs_t;
#define ATTR_COLD
#define NAME(x) x
#define save_item(x)
#define debugger_instruction_hook(pc)
#define debugger_wait_hook()
#define DECLARE_DEVICE_TYPE(type, cls) extern const char *const type;
#define DEFINE_DEVICE_TYPE(type, cls, name, full) const char *const type = name;
enum { CLEAR_LINE, ASSERT_LINE };
enum { INPUT_LINE_NMI = 32 };
enum { AS_PROGRAM, AS_DATA, AS_IO, AS_OPCODES };
enum { STATE_GENPC = -1, STATE_GENPCBASE = -2, STATE_GENFLAGS = -3 };
enum endianness_t { ENDIANNESS_LITTLE, ENDIANNESS_BIG };
template <typename T> constexpr T BIT(T x, int n) { return (x >> n) & 1; }
template <typename... A> std::string string_format(const char *f, A... a) { char b[200]; snprintf(b, sizeof b, f, a...); return b; }
template <typename... A> void logerror(const char *f, A... a) { fprintf(stderr, f, a...); }

// The machine behind the CPU. The mask tells which half of the word is written.
struct z8000_bus {
  virtual ~z8000_bus() {}
  virtual uint16_t read(int space, uint32_t address) = 0;
  virtual uint8_t read_byte(int space, uint32_t address) = 0;
  virtual void write(int space, uint32_t address, uint16_t data, uint16_t mask) = 0;
};
struct address_space {
  z8000_bus *bus = nullptr; int number = 0;
  uint32_t addrmask() const { return 0x7FFFFF; }
  uint8_t read_byte(uint32_t a) { return bus->read_byte(number, a); }
  uint16_t read_word(uint32_t a) { return bus->read(number, a); }
  void write_word(uint32_t a, uint16_t d, uint16_t mask = 0xFFFF) { bus->write(number, a, d, mask); }
  template <typename T> void cache(T &t) { t.s = this; }
  template <typename T> void specific(T &t) { t.s = this; }
};
template <int, int, int, endianness_t> struct memory_access {
  struct specific {
    address_space *s = nullptr;
    address_space &space() { return *s; }
    uint8_t read_byte(uint32_t a) { return s->read_byte(a); }
    uint16_t read_word(uint32_t a) { return s->read_word(a); }
    void write_word(uint32_t a, uint16_t d, uint16_t mask = 0xFFFF) { s->write_word(a, d, mask); }
  };
  typedef specific cache;
};
struct address_space_config { address_space_config(const char *, endianness_t, int, int, int) {} };
struct device_memory_interface { typedef std::vector<std::pair<int, const address_space_config *>> space_config_vector; };

struct machine_config {};
typedef const char *device_type;
struct device_t {};
struct device_state_entry {
  device_state_entry &mask(uint32_t) { return *this; }
  device_state_entry &formatstr(const char *) { return *this; }
  device_state_entry &noshow() { return *this; }
  int index() const { return 0; }
};
struct devcb_write_line {
  std::function<void(int)> f;
  template <typename T> devcb_write_line(T &) {}
  devcb_write_line &bind() { return *this; }
  void operator()(int state) { if (f) f(state); }
};
struct devcb_read16 {
  std::function<uint16_t()> f;
  devcb_read16 &bind() { return *this; }
  uint16_t operator()(uint32_t) { return f ? f() : 0xFFFF; }
  template <int N> struct array { devcb_read16 e[N]; template <typename T> array(T &, int) {} devcb_read16 &operator[](int i) { return e[i]; } };
};
namespace util {
struct disasm_interface {
  static constexpr uint32_t SUPPORTED = 0x80000000, STEP_OUT = 0x40000000, STEP_OVER = 0x20000000, STEP_COND = 0x10000000;
  struct data_buffer { std::function<uint16_t(uint32_t)> f; uint16_t r16(uint32_t a) const { return f(a); } };
  virtual ~disasm_interface() = default;
  virtual uint32_t opcode_alignment() const = 0;
  virtual offs_t disassemble(std::ostream &stream, offs_t pc, const data_buffer &opcodes, const data_buffer &params) = 0;
};
inline void stream_format(std::ostream &o, const char *f) { o << f; }
template <typename... A> void stream_format(std::ostream &o, const char *f, A... a) { o << string_format(f, a...); }
}
class cpu_device : public device_t, public device_memory_interface {
public:
  cpu_device(const machine_config &, device_type, const char *, device_t *, uint32_t) { for (int i = 0; i < 6; ++i) spaces[i].number = i; }
  virtual ~cpu_device() {}
  address_space &space(int n) const { return spaces[n]; }
  bool has_space(int) const { return true; }
  bool has_configured_map(int) const { return true; }
  mutable address_space spaces[6];                           // indexed by AS_...
protected:
  virtual void device_start() {}
  virtual void device_reset() {}
  virtual bool cpu_is_interruptible() const { return false; }
  virtual uint32_t execute_min_cycles() const noexcept { return 1; }
  virtual uint32_t execute_max_cycles() const noexcept { return 1; }
  virtual uint32_t execute_default_irq_vector(int) const noexcept { return 0; }
  virtual bool execute_input_edge_triggered(int) const noexcept { return false; }
  virtual void execute_run() {}
  virtual void execute_set_input(int, int) {}
  virtual space_config_vector memory_space_config() const { return {}; }
  virtual void state_string_export(const device_state_entry &, std::string &) const {}
  virtual std::unique_ptr<util::disasm_interface> create_disassembler() { return nullptr; }
  template <typename T> device_state_entry &state_add(int, const char *, T &) { static device_state_entry e; return e; }
  void set_icountptr(int &) {}
  void standard_irq_callback(int, uint32_t) {}
};
