#include "circuit.h"
#include <algorithm>
AvrPins *avr_pins = nullptr;

// ---- net list ---------------------------------------------------------------------------------
static std::string word(const std::string &s, size_t &i) {
  while (i < s.size() && isspace(s[i])) ++i;
  std::string w;
  if (s[i] == '"') { for (++i; s[i] != '"'; ++i) { if (s[i] == '\\') ++i; w += s[i]; } ++i; }
  else while (i < s.size() && !isspace(s[i]) && s[i] != ')' && s[i] != '(') w += s[i++];
  return w;
}
void Circuit::load(const std::string &file) {
  std::ifstream f(file); std::stringstream b; b << f.rdbuf(); std::string s = b.str();
  if (s.empty()) { fprintf(stderr, "cannot read %s\n", file.c_str()); exit(2); }
  std::string ref, name; bool nets_part = false;
  for (size_t i = 0; i < s.size(); ++i) {
    if (s[i] == '"') { word(s, i); --i; continue; }
    if (s[i] != '(') continue;
    size_t j = i + 1; std::string k = word(s, j);
    if (k == "nets") nets_part = true;
    else if (k == "libparts") { size_t e = s.find("(nets", i); if (e == std::string::npos) break; i = e - 1; }
    else if (k == "ref") { ref = word(s, j); i = j - 1; }
    else if (k == "value" && !nets_part && !value.count(ref)) { value[ref] = word(s, j); i = j - 1; }
    else if (k == "name" && nets_part) { name = word(s, j); i = j - 1; if (name[0] == '/') name.erase(0, 1); size_t p; while ((p = name.find("{slash}")) != std::string::npos) name.replace(p, 7, "/"); }
    else if (k == "pin" && nets_part) { pin_net[ref + "-" + word(s, j)] = name; i = j - 1; }
  }
}
void Circuit::resolve(Net *n) {
  if (n->name == "GND" || n->name == "+5V") {
    for (auto d : n->drivers) if (d->now.s == STRONG && d->now.v != (n->name == "+5V" ? H : L)) report("short", d->pin + " drives against " + n->name);
    return;
  }
  Level r = OFF; bool clash = false; std::string who;
  for (auto d : n->drivers) {
    if (d->now.s == NONE || d->now.s < r.s) continue;
    if (d->now.s > r.s) { r = d->now; clash = false; who = d->pin; }
    else if (d->now.v != r.v) { if (r.v != X && d->now.v != X) clash = true; r.v = r.s == PULL ? L : X; who += " " + d->pin; }
  }
  if (clash && r.s == STRONG) {
    if (n->conflict < 0) {
      n->conflict = now; Time t0 = now;
      call(conflict_limit, [=] { if (n->conflict == t0) report("bus conflict", n->name + ": " + who); });
    }
  } else n->conflict = -1;
  if (r == n->level) return;
  n->level = r; n->changed = now;
  for (size_t i = 0; i < n->readers.size(); ++i) n->readers[i].first->changed(n->readers[i].second);
}

// ---- parts ------------------------------------------------------------------------------------
typedef double Delay[3];                                   // min, typ, max in ns
#define D(a) Time((a)[c.speed] * NS)
static Val v_not(Val a) { return a == X ? X : Val(!a); }
static Val v_and(Val a, Val b) { return a == L || b == L ? L : a == X || b == X ? X : H; }
static Val v_or(Val a, Val b) { return a == H || b == H ? H : a == X || b == X ? X : L; }

struct Gate : Part {
  struct G { int a, b; Driver y; }; std::vector<std::unique_ptr<G>> g; int kind;
  Gate(Circuit &c, const std::string &r, int k) : Part(c, r, H), kind(k) {
    static const int two[4][3] = {{1, 2, 3}, {4, 5, 6}, {9, 10, 8}, {12, 13, 11}}, one[6][2] = {{1, 2}, {3, 4}, {5, 6}, {9, 8}, {11, 10}, {13, 12}};
    for (int i = 0; i < (k == 4 ? 6 : 4); ++i) {
      g.emplace_back(new G); auto &x = *g.back();
      if (k == 4) { x.a = x.b = input(one[i][0]); c.connect(x.y, r + "-" + std::to_string(one[i][1])); }
      else { x.a = input(two[i][0]); x.b = input(two[i][1]); c.connect(x.y, r + "-" + std::to_string(two[i][2])); }
    }
  }
  void changed(int i) override {
    static const Delay lh[3] = {{1.6, 3.3, 6}, {2.2, 3.8, 6.6}, {2.2, 3.8, 6.6}}, hl[3] = {{1, 2.8, 5.3}, {1.7, 3.6, 6.3}, {2.2, 3.6, 6.3}};
    int k = kind == 4 ? 0 : kind == 8 ? 1 : 2;
    for (auto &p : g) if (i < 0 || p->a == i || p->b == i) {
      Val v = kind == 4 ? v_not(get(p->a)) : kind == 8 ? v_and(get(p->a), get(p->b)) : v_or(get(p->a), get(p->b));
      c.schedule(p->y, drive(v), v == L ? D(hl[k]) : D(lh[k]));
    }
  }
};
struct Ls374 : Part {
  int d[8], clk, oe; Driver q[8]; Val r[8], last = X;
  Ls374(Circuit &c, const std::string &n) : Part(c, n, H) {
    static const int dp[8] = {3, 4, 7, 8, 13, 14, 17, 18}, qp[8] = {2, 5, 6, 9, 12, 15, 16, 19};
    for (int i = 0; i < 8; ++i) { d[i] = input(dp[i]); c.connect(q[i], n + "-" + std::to_string(qp[i])); r[i] = X; }
    clk = input(11); oe = input(1);
  }
  void changed(int i) override {
    static const Delay ck{8, 17, 28}, en{8, 20, 28}, dis{5, 13, 28};
    if (i == clk) {
      Val v = get(clk);
      if (v == H && last == L) for (int k = 0; k < 8; ++k) {
        r[k] = get(d[k]);
        if (c.now - in[d[k]]->changed < 20 * NS) { c.report("setup", ref + " D" + std::to_string(k)); r[k] = X; }
      }
      last = v;
    } else if (i >= 0 && i != oe) return;
    for (int k = 0; k < 8; ++k) {
      Val e = get(oe);
      c.schedule(q[k], e == H ? OFF : drive(e == X ? X : r[k]), i == oe ? (e == H ? D(dis) : D(en)) : D(ck));
    }
  }
};
struct Hct138 : Part {
  int a[3], e1, e2, e3; Driver y[8];
  Hct138(Circuit &c, const std::string &n) : Part(c, n, X) {
    static const int yp[8] = {15, 14, 13, 12, 11, 10, 9, 7};
    for (int i = 0; i < 3; ++i) a[i] = input(1 + i);
    e1 = input(4); e2 = input(5); e3 = input(6);
    for (int i = 0; i < 8; ++i) c.connect(y[i], n + "-" + std::to_string(yp[i]));
  }
  void changed(int i) override {
    static const Delay sel{8, 20, 45}, en{8, 19, 42};
    Val e = v_and(v_and(v_not(get(e1)), v_not(get(e2))), get(e3));
    for (int k = 0; k < 8; ++k) {
      Val m = e; for (int b = 0; b < 3; ++b) m = v_and(m, (k >> b & 1) ? get(a[b]) : v_not(get(a[b])));
      c.schedule(y[k], drive(v_not(m)), i < 3 ? D(sel) : D(en));
    }
  }
};
struct Hct688 : Part {
  int p[8], r[8], g; Driver y;
  Hct688(Circuit &c, const std::string &n) : Part(c, n, X) {
    static const int pp[8] = {2, 4, 6, 8, 11, 13, 15, 17}, rp[8] = {3, 5, 7, 9, 12, 14, 16, 18};
    for (int i = 0; i < 8; ++i) p[i] = input(pp[i]), r[i] = input(rp[i]);
    g = input(1); c.connect(y, n + "-19");
  }
  void changed(int i) override {
    static const Delay cmp{7, 17, 42}, en{5, 11, 30};
    Val ne = get(g);
    for (int k = 0; k < 8; ++k) { Val a = get(p[k]), b = get(r[k]); ne = v_or(ne, a == X || b == X ? X : Val(a != b)); }
    c.schedule(y, drive(ne), i == g ? D(en) : D(cmp));
  }
};
struct F245 : Part {
  int a[8], b[8], dir, ce; Driver da[8], db[8];
  F245(Circuit &c, const std::string &n) : Part(c, n, H) {
    for (int i = 0; i < 8; ++i) {
      a[i] = input(2 + i); b[i] = input(18 - i);
      c.connect(da[i], n + "-" + std::to_string(2 + i)); c.connect(db[i], n + "-" + std::to_string(18 - i));
    }
    dir = input(1); ce = input(19);
  }
  void changed(int i) override {
    static const Delay dt{1.7, 4, 7}, en{2.2, 5.5, 9}, dis{1.2, 4.6, 7.5};
    Val e = get(ce), d = get(dir);
    for (int k = 0; k < 8; ++k) {
      if (i >= 0 && i != dir && i != ce && i != a[k] && i != b[k]) continue;
      bool ab = e != H && d == H, ba = e != H && d == L;
      Time t = i == dir || i == ce ? D(en) : D(dt);
      c.schedule(db[k], ab ? drive(e == X ? X : get(a[k])) : OFF, ab ? t : D(dis));
      c.schedule(da[k], ba ? drive(e == X ? X : get(b[k])) : OFF, ba ? t : D(dis));
    }
  }
};
struct F244 : Part {
  int a[8], oe[2]; Driver y[8];
  F244(Circuit &c, const std::string &n) : Part(c, n, H) {
    static const int ip[8] = {2, 4, 6, 8, 11, 13, 15, 17}, op[8] = {18, 16, 14, 12, 9, 7, 5, 3};
    for (int i = 0; i < 8; ++i) { a[i] = input(ip[i]); c.connect(y[i], n + "-" + std::to_string(op[i])); }
    oe[0] = input(1); oe[1] = input(19);
  }
  void changed(int i) override {
    static const Delay dt{1.7, 3.6, 6.5}, en{1.2, 5, 8}, dis{1.2, 4.1, 7};
    for (int k = 0; k < 8; ++k) {
      int o = oe[k / 4]; if (i >= 0 && i != a[k] && i != o) continue;
      Val e = get(o); c.schedule(y[k], e == H ? OFF : drive(e == X ? X : get(a[k])), e == H ? D(dis) : i == o ? D(en) : D(dt));
    }
  }
};
// 1K x 8 dual-port RAM with interrupt flags and arbitration
double ram_pulse = 0;                                      // needed write pulse in ns, 0 = by speed
struct Idt7130 : Part {
  struct Side { int ce, rw, oe, a[10], io[8]; Driver d[8], intr; int addr = -1; bool active = false, write = false, busy = false; Time start = 0, ta = 0, tce = 0; } s[2];
  uint8_t mem[1024];
  Idt7130(Circuit &c, const std::string &n) : Part(c, n, X) {
    for (auto &m : mem) m = rand();
    for (int k = 0; k < 2; ++k) {
      Side &p = s[k];
      p.ce = input(k ? 47 : 1); p.rw = input(k ? 46 : 2); p.oe = input(k ? 43 : 5);
      for (int i = 0; i < 10; ++i) p.a[i] = input(k ? 42 - i : 6 + i);
      for (int i = 0; i < 8; ++i) { int q = (k ? 25 : 16) + i; p.io[i] = input(q); c.connect(p.d[i], n + "-" + std::to_string(q)); }
      c.connect(p.intr, n + "-" + std::to_string(k ? 44 : 4));
    }
  }
  void finish(int k) {                                     // end of a write
    static const Delay tint{10, 25, 60}; const double need[3] = {30, 40, 55};
    Side &p = s[k]; double w = (c.now - p.start) / 1000.0, limit = ram_pulse ? ram_pulse : need[c.speed];
    if (p.addr < 0) { c.report("RAM write to unknown address", k ? "right" : "left"); return; }
    if (p.busy) { c.report("RAM write lost by arbitration", k ? "right" : "left"); return; }
    if (w < 5) return;
    uint8_t v = 0; bool bad = w < limit;
    for (int i = 0; i < 8; ++i) {
      Val b = get(p.io[i]); if (b == X || c.now - in[p.io[i]]->changed < 20 * NS) { if (b == X) bad = true; else if (c.now != in[p.io[i]]->changed) bad = true; }
      v |= (b == H) << i;
    }
    if (bad) { char t[80]; snprintf(t, 80, "%s, address %03X, pulse %.1f ns", k ? "right" : "left", p.addr, w); c.report("RAM write not valid", t); v ^= 1 + rand() % 255; }
    mem[p.addr] = v; show(1 - k);
    if (p.addr == (k ? 0x3FE : 0x3FF)) c.schedule(s[1 - k].intr, drive(L), D(tint));
  }
  void show(int k) {
    static const Delay acc{25, 60, 100}, toe{8, 20, 40}, dis{3, 15, 40}, tint{10, 25, 60};
    Side &p = s[k]; bool on = p.active && get(p.rw) != L && get(p.oe) != H;
    if (!on) { for (auto &d : p.d) c.schedule(d, OFF, D(dis)); return; }
    Time t = std::max({D(toe), p.ta + D(acc) - c.now, p.tce + D(acc) - c.now});
    for (int i = 0; i < 8; ++i) {
      Level l = drive(p.addr < 0 ? X : (mem[p.addr] >> i & 1));
      if (p.d[i].target == l && p.d[i].now == l) continue;
      if (p.d[i].target == l) continue;
      c.set(p.d[i], drive(X)); c.schedule(p.d[i], l, t);
    }
    if (p.addr == (k ? 0x3FF : 0x3FE)) c.schedule(p.intr, OFF, D(tint));
  }
  void side(int k, bool addr_changed) {
    Side &p = s[k], &o = s[1 - k];
    bool active = get(p.ce) != H; bool write = active && get(p.rw) == L;
    if (p.write && (!write || addr_changed)) { finish(k); p.write = false; }
    if (active && !p.active) p.tce = c.now;
    if (addr_changed) {
      p.addr = 0; for (int i = 0; i < 10; ++i) { Val v = get(p.a[i]); if (v == X) { p.addr = -1; break; } p.addr |= v << i; }
      p.ta = c.now;
      if (p.active && active) for (auto &d : p.d) if (d.target.s != NONE) c.set(d, drive(X));
    }
    bool was = p.active; p.active = active;
    bool same = p.active && o.active && p.addr >= 0 && p.addr == o.addr;
    if (!same) { if (o.busy) { o.busy = false; o.start = c.now; } p.busy = false; }
    else if (!p.busy && !o.busy && (!was || addr_changed)) p.busy = true;
    if (write && !p.write) { p.write = true; p.start = c.now; }
    show(k);
  }
  void changed(int i) override {
    for (int k = 0; k < 2; ++k) {
      Side &p = s[k];
      if (i < 0) { side(k, true); continue; }
      if (i == p.ce || i == p.rw || i == p.oe) side(k, false);
      else if (i >= p.a[0] && i <= p.a[9]) side(k, true);
    }
  }
};
struct Resistor : Part {                                   // to a supply: pull, else series from pin 1 to pin 2
  std::vector<std::unique_ptr<Driver>> d; bool series = false;
  Resistor(Circuit &c, const std::string &n, int pins) : Part(c, n, X) {
    Net *a = c.at(n + "-1");
    for (int i = 2; i <= pins; ++i) {
      Net *b = c.at(n + "-" + std::to_string(i));
      bool as = a->name == "GND" || a->name == "+5V", bs = b->name == "GND" || b->name == "+5V";
      if (as && bs) continue;
      d.emplace_back(new Driver);
      if (as || bs) { c.connect(*d.back(), n + "-" + (as ? std::to_string(i) : "1")); c.set(*d.back(), {(as ? a : b)->name == "+5V" ? H : L, PULL}); }
      else { series = true; input(1); c.connect(*d.back(), n + "-2"); }
    }
  }
  void changed(int) override { if (series) { Level l = in[0]->level; c.schedule(*d[0], l.s == NONE ? OFF : Level{l.v, l.s == STRONG ? SERIES : PULL}, NS); } }
};
struct Npn : Part {                                        // pins 1 E, 2 C, 3 B, emitter at GND
  Driver col; Npn(Circuit &c, const std::string &n) : Part(c, n, L) { input(3); if (c.at(n + "-1")->name == "GND") c.connect(col, n + "-2"); else c.connect(col, n + "-9"); }
  void changed(int) override { Val b = get(0); c.schedule(col, b == L ? OFF : drive(b == H ? L : X), b == H ? 20 * NS : 250 * NS); }
};

// ---- ATmega pins ------------------------------------------------------------------------------
static int avr_pin(int port, int bit) { return port == 0 ? 40 - bit : port == 1 ? 1 + bit : port == 2 ? 22 + bit : 14 + bit; }
AvrPins::AvrPins(Circuit &c, const std::string &r) : Part(c, r, X) {
  for (int i = 0; i < 32; ++i) { input(avr_pin(i / 8, i % 8)); c.connect(d[i], r + "-" + std::to_string(avr_pin(i / 8, i % 8))); }
  input(9); avr_pins = this;
}
void AvrPins::changed(int i) {
  if (i < 0) { for (int k = 0; k <= 32; ++k) changed(k); return; }
  if (i == 32) { if (reset) reset(in[32]->level.s == NONE || get(32) != L); return; }
  Val v = get(i);
  c.call(35 * NS, [=] { bool b = v == X ? rand() & 1 : v; seen[i / 8] = (seen[i / 8] & ~(1 << i % 8)) | b << i % 8; });   // input synchroniser
}
void AvrPins::output(int port, uint8_t ddr, uint8_t value, uint8_t mask, Time delay) {
  for (int b = 0; b < 8; ++b) if (mask >> b & 1) {
    bool o = ddr >> b & 1, v = value >> b & 1;
    c.schedule(d[port * 8 + b], o ? drive(v) : v ? Level{H, PULL} : OFF, delay);
  }
}

void build(Circuit &c) {
  for (auto &i : c.value) {
    const std::string &r = i.first, &v = i.second; Part *p = nullptr;
    if (v == "74F04") p = new Gate(c, r, 4); else if (v == "74F08") p = new Gate(c, r, 8); else if (v == "74F32") p = new Gate(c, r, 32);
    else if (v == "74LS374") p = new Ls374(c, r); else if (v == "74HCT138") p = new Hct138(c, r); else if (v == "74HCT688") p = new Hct688(c, r);
    else if (v == "74F245") p = new F245(c, r); else if (v == "74F244") p = new F244(c, r); else if (v == "IDT7130SA100P") p = new Idt7130(c, r);
    else if (v == "C945") p = new Npn(c, r); else if (v == "ATmega1284P-PU") p = new AvrPins(c, r);
    else if (r[0] == 'R') p = new Resistor(c, r, r[1] == 'N' ? 5 : 2);
    else if (r[0] == 'U' || r[0] == 'Q') { fprintf(stderr, "no model for %s %s\n", r.c_str(), v.c_str()); exit(2); }
    if (p) c.parts.emplace_back(p);
  }
  for (auto &p : c.parts) p->changed(-1);
}
