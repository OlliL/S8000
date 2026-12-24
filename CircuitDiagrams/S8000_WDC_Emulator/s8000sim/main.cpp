// s8000sim: boots an S8000 from the emulator board. See README.md
#include "machine.h"
#include <cstring>
#include <poll.h>
#include <termios.h>
#include <unistd.h>


static const char *usage =
  "usage: s8000sim [options] FIRMWARE        firmware of the ATmega, .hex or .elf\n"
  "  -i, --interactive     use this terminal as the console of the S8000 (end: Ctrl-])\n"
  "  --type TEXT           type this instead of the boot command, \\r is the return key; ~ waits for the next prompt\n"
  "  --until TEXT          stop when the console shows this text in a line (default \"END OF TEST:\"), can be repeated\n"
  "  --expect TEXT         the run is good if the console shows this text (default \" 0 errors\")\n"
  "  --limit SECONDS       stop after this simulated time (default 60)\n"
  "  --log FILE            write the serial output of the ATmega to a file (- for the screen)\n"
  "  --io                  show all port accesses at P1\n"
  "  --trace               show every instruction of the Z8001\n"
  "  --min, --max          all parts of the board at their fastest or slowest limits\n"
  "  --needs PARAMETER NS  the memory needs at least this time and fails silently below it: as, hold, data, ds, after\n"
  "  --wait NS             the memory answers later, with WAIT-\n"
  "  --tape                the tape controller uses the bus too, about every 20 us\n"
  "  --ram KB              main memory (default 1024)\n"
  "  --open PIN            this pin of the board has no connection, for example U5-15\n"
  "  --short NET NET       these two nets of the board are connected\n"
  "  --seed N              other random values (memory contents, tape controller, undefined levels)\n"
  "  --rom FILE            PROM of the CPU (default firmware/cpu-1.2.rom)\n"
  "  --net FILE            net list of the board\n";
static termios saved; static void restore() { tcsetattr(0, TCSANOW, &saved); }
static std::string directory(const char *program) { std::string s = program; auto i = s.rfind('/'); return i == std::string::npos ? "./" : s.substr(0, i + 1); }

int main(int n, char **v) {
  std::string here = directory(v[0]), rom = here + "firmware/cpu-1.2.rom", net = here + "../simulation/S8000_WDC_Emulator.net", type, expect = " 0 errors", log;
  std::vector<std::string> opens, ends; std::vector<std::pair<std::string, double>> needs; std::vector<std::pair<std::string, std::string>> shorts;
  const char *firmware = nullptr; bool interactive = false, typed = false; double limit = 60, slow = 0; unsigned seed = 1; memory_size = 1 << 20;
  for (int i = 1; i < n; ++i) {
    std::string a = v[i];
    auto value = [&]() -> const char * { if (++i >= n) { fputs(usage, stderr); exit(2); } return v[i]; };
    if (a == "-i" || a == "--interactive") interactive = true; else if (a == "--type") { type = value(); typed = true; } else if (a == "--until") ends.push_back(value()); else if (a == "--expect") expect = value();
    else if (a == "--limit") limit = atof(value()); else if (a == "--log") log = value(); else if (a == "--io") options.io = true; else if (a == "--trace") options.trace = true;
    else if (a == "--min") c.speed = MIN; else if (a == "--max") c.speed = MAX; else if (a == "--wait") slow = atof(value()); else if (a == "--needs") { needs.push_back({value(), 0}); needs.back().second = atof(value()); } else if (a == "--tape") tcc_on = true, tcc_pause = 500;
    else if (a == "--ram") memory_size = std::min(8192, std::max(64, atoi(value()))) * 1024; else if (a == "--seed") seed = atoi(value()); else if (a == "--open") opens.push_back(value()); else if (a == "--short") { std::string x = value(); shorts.push_back({x, value()}); } else if (a == "--rom") rom = value(); else if (a == "--net") net = value();
    else if (a[0] == '-' || firmware) { fputs(usage, stderr); return 2; } else firmware = v[i];
  }
  if (!firmware) { fputs(usage, stderr); return 2; }
  if (ends.empty()) ends.push_back("END OF TEST:");
  if (!typed) type = "~Z D\\r~boot\\r";                    // the boot command of the monitor, then the name of the file
  c.silent = "RAM write lost by arbitration"; srand(seed); echo = log == "-";
  c.load(net); bus_pins();
  for (auto &s : shorts) c.join(s.first, s.second);
  for (auto &o : opens) { if (!c.pin_net.count(o)) { fprintf(stderr, "no pin %s\n", o.c_str()); return 2; } c.pin_net[o] = "open:" + o; }
  terminate(); avr_start(firmware); build(c); bus_idle(); avr_connect(); host_connect(); ram->slow = slow;
  for (auto &q : needs) {
    std::map<std::string, double *> known = {{"as", &ram->need_as}, {"hold", &ram->need_hold}, {"data", &ram->need_data}, {"ds", &ram->need_ds}, {"after", &ram->need_after}};
    if (!known.count(q.first)) { fputs(usage, stderr); return 2; } *known[q.first] = q.second;
  }
  machine_start(rom);

  if (interactive && isatty(0)) { tcgetattr(0, &saved); atexit(restore); termios t = saved; cfmakeraw(&t); t.c_oflag |= OPOST; tcsetattr(0, TCSANOW, &t); }
  // Text to type: '~' waits until a prompt ("System" line of the monitor or "> " of the loader) has appeared since the last input
  size_t position = 0, seen = 0; const char *why = nullptr; bool quit = false;
  Time stop = c.now + Time(limit * 1e12);
  while (!why && !quit) {
    for (int k = 0; k < 500 && !why; ++k) {
      machine_step();
      if (machine_stopped()) why = "the program has stopped";
      if (options.io || options.trace) continue;
    }
    if (c.now > stop && !interactive) why = "time limit";
    if (!interactive) for (auto &e : ends) if (size_t p = console.output.find(e); p != std::string::npos && console.output.find('\n', p) != std::string::npos) why = "text found";
    if (interactive) { pollfd p = {0, POLLIN, 0}; char k; if (poll(&p, 1, 0) > 0) { if (read(0, &k, 1) != 1 || k == 0x1D) quit = true; else console.input.push_back(k); } }
    else if (console.input.empty()) while (position < type.size()) {
      if (type[position] == '~') {
        std::string news = console.output.substr(seen); size_t p = news.find("Load System\r"), q = news.rfind("> ");
        if (!(p != std::string::npos && news.size() > p + 13) && !(q != std::string::npos && q + 2 == news.size())) break;
        seen = console.output.size(); ++position; continue;
      }
      char k = type[position++]; if (k == '\\' && position < type.size()) { char e = type[position++]; k = e == 'r' ? '\r' : e; }
      console.input.push_back(k);
    }
  }
  if (!log.empty()) for (size_t k = ~size_t(0); k != serial.size();) { k = serial.size(); idle(30e6); }   // let the slow serial line finish
  bool good = console.output.find(expect) != std::string::npos; int faults = 0;
  printf("\n---- %s after %.3f s simulated, %lu million instructions, %lu accesses to the WDC, %d bus grants (longest %.0f us)\n", quit ? "end" : why, c.now / 1e12, (unsigned long)(instructions / 1000000), wdc_accesses, grants, longest_grant / 1000);
  for (auto &m : c.messages) { bool normal = m.first == c.silent; if (!normal) faults += m.second; printf("     %s: %d%s\n", m.first.c_str(), m.second, normal ? " (normal, repeated by the firmware)" : ""); }
  if (!good && !interactive) printf("     \"%s\" was not printed. %s\n", expect.c_str(), machine_state().c_str());
  if (!log.empty() && log != "-") if (FILE *f = fopen(log.c_str(), "w")) { fputs(serial.c_str(), f); fclose(f); }
  good = good && !faults; if (!interactive) printf("%s\n", good ? "PASSED" : "FAILED");
  return interactive || good ? 0 : 1;
}
