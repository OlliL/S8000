// Event driven simulation of the emulator board. All connections come from the KiCad net list.
// Times are picoseconds. Values: 0, 1, X (unknown); a net without driver floats.
#pragma once
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <functional>
#include <map>
#include <memory>
#include <queue>
#include <set>
#include <sstream>
#include <string>
#include <vector>
typedef int64_t Time;
static const Time NS = 1000;
enum Val : uint8_t { L = 0, H = 1, X = 2 };
enum Strength : uint8_t { NONE = 0, PULL = 1, SERIES = 2, STRONG = 3 };
enum Speed { MIN = 0, TYP = 1, MAX = 2 };
struct Level { Val v; Strength s; bool operator==(const Level &o) const { return s == o.s && (s == NONE || v == o.v); } };
static const Level OFF{X, NONE};
static inline Level drive(int v) { return {Val(v), STRONG}; }

struct Part;
struct Net;
struct Driver { Net *net = nullptr; Level now = OFF, target = OFF; uint32_t seq = 0; std::string pin; };
struct Net {
  std::string name;
  std::vector<Driver *> drivers;
  std::vector<std::pair<Part *, int>> readers;
  Level level = OFF;
  Time changed = -1000000000, conflict = -1;
};
struct Event { Time t; uint64_t order; Driver *d; Level l; uint32_t seq; std::function<void()> *f; };
struct Later { bool operator()(const Event &a, const Event &b) const { return a.t != b.t ? a.t > b.t : a.order > b.order; } };

struct Circuit {
  Time now = 0;
  Speed speed = TYP;
  uint64_t order = 0;
  std::priority_queue<Event, std::vector<Event>, Later> queue;
  std::map<std::string, std::unique_ptr<Net>> nets;
  std::map<std::string, std::string> pin_net;            // "U1-3" -> net name
  std::map<std::string, std::string> value;              // "U1" -> "74LS374"
  std::map<std::string, std::string> alias;              // joined nets
  std::vector<std::unique_ptr<Part>> parts;
  std::map<std::string, int> messages;
  bool quiet = false;
  std::string silent;                                    // this kind of message is counted only
  Time conflict_limit = 25 * NS;

  void report(const std::string &kind, const std::string &text) {
    int n = ++messages[kind];
    if (!quiet && n <= 5 && kind != silent) printf("  [%10.3f us] %s: %s\n", now / 1e6, kind.c_str(), text.c_str());
  }
  std::string root(std::string n) { while (alias.count(n)) n = alias[n]; return n; }
  void join(const std::string &a, const std::string &b) { auto x = root(a), y = root(b); if (x != y) alias[(x == "GND" || x == "+5V") ? y : x] = (x == "GND" || x == "+5V") ? x : y; }
  Net *net(const std::string &n) {
    auto r = root(n); auto &p = nets[r];
    if (!p) { p.reset(new Net); p->name = r; if (r == "GND") p->level = {L, STRONG}; if (r == "+5V") p->level = {H, STRONG}; }
    return p.get();
  }
  Net *at(const std::string &pin) { auto i = pin_net.find(pin); return net(i == pin_net.end() ? "nc:" + pin : i->second); }
  void load(const std::string &file);
  void connect(Driver &d, const std::string &pin) { d.pin = pin; d.net = at(pin); d.net->drivers.push_back(&d); }
  void schedule(Driver &d, Level l, Time delay) {
    if (d.target == l) return;
    d.target = l; ++d.seq;
    queue.push({now + delay, order++, &d, l, d.seq, nullptr});
  }
  void set(Driver &d, Level l) { ++d.seq; d.target = l; apply(d, l); }
  void apply(Driver &d, Level l) { if (d.now == l) return; d.now = l; resolve(d.net); }
  void resolve(Net *n);
  void call(Time delay, std::function<void()> f) { queue.push({now + delay, order++, nullptr, OFF, 0, new std::function<void()>(f)}); }
  Time next() const { return queue.empty() ? INT64_MAX : queue.top().t; }
  void run(Time until) {
    while (!queue.empty() && queue.top().t <= until) {
      Event e = queue.top(); queue.pop(); now = e.t;
      if (e.f) { (*e.f)(); delete e.f; } else if (e.seq == e.d->seq) apply(*e.d, e.l);
    }
    if (until > now) now = until;
  }
};

struct Part {
  Circuit &c; std::string ref; Val floating;             // how an open input is seen
  std::vector<Net *> in;
  Part(Circuit &c, const std::string &r, Val f) : c(c), ref(r), floating(f) {}
  virtual ~Part() {}
  virtual void changed(int) = 0;
  int input(int pin) { Net *n = c.at(ref + "-" + std::to_string(pin)); in.push_back(n); int i = in.size() - 1; n->readers.push_back({this, i}); return i; }
  Val get(int i) const { return in[i]->level.s == NONE ? floating : in[i]->level.v; }
};
void build(Circuit &c);

// Pins of the ATmega as seen from the board
struct AvrPins : Part {
  Driver d[32]; uint8_t seen[4] = {0, 0, 0, 0};
  std::function<void(bool)> reset;
  AvrPins(Circuit &c, const std::string &r);
  void changed(int i) override;
  void output(int port, uint8_t ddr, uint8_t value, uint8_t mask, Time delay);
};
extern AvrPins *avr_pins;
