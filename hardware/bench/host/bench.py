"""What the bench can do, one method per physical experiment."""
import random
import subprocess
from dataclasses import dataclass

from compiler.lstar_learner import Learner
from compiler.runtime import packet, write_word
from compiler.slice6 import csr
from compiler.wmethod import suite
from tables import clone_table, program, shadow_table, testbench, verilog, walk

GO, STOP = packet(1), packet(0)


@dataclass(frozen=True)
class Trip:
    """A mismatch found by V2 on the wire. Shaped for compiler.lstar_learner."""
    word: str
    witness: int

    def prefix(self, m):
        return self.word


class BusLearner(Learner):
    """Same algorithm, but fills the whole observation table in one USB line."""
    def __init__(self, many, equivalence):
        super().__init__(lambda w: many([w])[0], equivalence)
        self.many = many

    def row(self, prefix):
        if any(prefix + e not in self.cache for e in self.e):
            words = [p + a + e for p in [prefix, *self.s] for a in ("", "0", "1") for e in self.e]
            words = [w for w in dict.fromkeys(words) if w not in self.cache]
            # A longer word answers its own prefixes.
            longest = sorted(words, key=len, reverse=True)
            ask, covered = [], set()
            for w in longest:
                if w not in covered:
                    ask.append(w)
                    covered.update(w[:n] for n in range(1, len(w) + 1))
            for w, out in zip(ask, self.many(ask)):
                self.queries += 1
                for n in range(1, len(w) + 1):
                    if self.cache.setdefault(w[:n], out[:n]) != out[:n]:
                        raise ValueError(f"device is not deterministic from reset: {w[:n]}")
        return super().row(prefix)


class Bench:
    def __init__(self, fpga, target, host, rate=None, log=print):
        self.v2, self.target, self.host, self.log = fpga, target, host, log
        # 108 V2 clocks per symbol: 250 kHz at 27 MHz, 125 kHz at 13.5 MHz.
        self.rate = rate = rate or fpga.hz // 108
        self.host.cmd(f"rate {rate}")
        self.target.cmd("mode off")
        self.phases = int(self.target.cmd(f"clock {fpga.hz // 1000}"))
        self.v2.reset()
        # Every SRAM word, so nothing depends on what powered up in there.
        self.v2.load([p for k in range(512) for p in write_word(15, k, 0)])
        # The master polls TRIG a third of a symbol after SCLK falls. Leave the
        # synchronizers, lookup, trigger wire and one clock of phase each way.
        self.window = self.v2.hz // (3 * rate) - 14
        self.seen = {}      # word -> reply, straight from the live device

    # ---- wires -------------------------------------------------------------
    def ask(self, words):
        out = []
        for i in range(0, len(words), 60):
            out += self.host.cmd("q " + " ".join(words[i:i + 60])).split()
        for w, r in zip(words, out, strict=True):
            if len(r) != len(w):
                raise RuntimeError(f"fault pin rose during a query: {w} -> {r}")
        return out

    def watch(self, words):
        """Run words until V2 raises the fault pin. None, or (word, done, reply)."""
        for i in range(0, len(words), 60):
            r = self.host.cmd("e " + " ".join(words[i:i + 60])).split()
            if r[0] == "trip":
                return words[i + int(r[1])], int(r[2]), r[3]
            assert r[0] == "clean" and int(r[1]) == len(words[i:i + 60])

    def device(self, on):
        self.target.cmd("mode mystery")
        self.target.cmd(f"drive {int(on)}")

    # ---- learn -------------------------------------------------------------
    def query(self, words):
        out = self.ask(words)
        self.seen.update(zip(words, out))
        return out

    def shadow(self, m, record=None):
        table = shadow_table(m, self.window)
        self.shadow_words = len(table.used)
        self.v2.load(program(table, True) + csr(3, 34, 0))
        if record is not None:
            self.v2.load(csr(0, 16, record & 255) + csr(0, 17, record >> 8) + csr(3, 34, 1))
        self.v2.xfer(GO)

    def witness(self):
        w = int.from_bytes(self.v2.xfer([(1, 0x81 + 16 * i) for i in range(4)]), "little")
        return dict(raw=w, cycle=w >> 16, base=w >> 11 & 31, event=w >> 8 & 7,
                    expected=w >> 7 & 1, observed=w >> 6 & 1)

    def equivalence(self, m, rng, count=300):
        self.shadow(m)
        words = [format(rng.getrandbits(64), "064b")[:rng.randint(8, 64)] for _ in range(count)]
        # Shortest first: the learner keeps every prefix of a counterexample.
        words.sort(key=len)
        words += [w for w in suite(m) if len(w) <= 64]
        hit = self.watch(words)
        if hit is None:
            assert not self.v2.pins()["fault"]
            self.v2.xfer(STOP)
            self.log(f"  {len(m)} states: V2 agreed with the device on {len(words)} words")
            return None
        word, done, reply = hit
        w = self.witness()
        self.v2.xfer(STOP)
        prefix = word[:done]
        predicted = walk(m, prefix)[1]
        # Two independent observers of one wire: V2's comparator and the Pico.
        if (int(predicted[-1]), int(reply[-1])) != (w["expected"], w["observed"]) or predicted[:-1] != reply[:-1]:
            raise RuntimeError(f"V2 witness {w} disagrees with the bus master: {prefix} {reply} {predicted}")
        self.log(f"  {len(m)} states: mismatch at symbol {done}, V2 clock {w['cycle']}")
        return Trip(prefix, w["raw"])

    def learn(self, seed=1):
        self.device(True)
        rng = random.Random(seed)
        learner = BusLearner(self.query, lambda m: self.equivalence(m, rng))
        m = learner.learn()
        self.log(f"learned {len(m)} states, {learner.queries} words asked, {learner.rounds} hypotheses")
        return m, learner

    # ---- replace -----------------------------------------------------------
    def swap(self, m, count=2000, seed=2):
        """Same fresh words to the device, then to V2 with the device off the wire."""
        rng = random.Random(seed)
        words = []
        while len(words) < count:
            w = format(rng.getrandbits(64), "064b")[:rng.randint(24, 64)]
            if w not in self.seen:
                words.append(w)
                self.seen[w] = None
        self.device(True)
        live = self.query(words)
        self.device(False)
        # Nobody drives MISO now. The host pulls it down, so all replies read 0.
        silent = self.ask(words[:20])
        assert all("1" not in r for r in silent), "something still drives MISO"
        table = clone_table(m)
        self.v2.load(program(table, False) + GO)
        ours = self.ask(words)
        self.v2.xfer(STOP)
        bad = [(w, a, b) for w, a, b in zip(words, live, ours) if a != b]
        symbols = sum(map(len, words))
        self.log(f"swap: {len(words)} fresh words, {symbols} symbols, {len(bad)} differ, "
                 f"{len(table.used)}/512 SRAM words")
        if bad:
            raise RuntimeError(f"V2 is not equivalent: {bad[0]}")
        return dict(words=len(words), symbols=symbols, mismatches=0, sram_words=len(table.used))

    # ---- one-clock fault ----------------------------------------------------
    def recorder(self, span=range(512)):
        """Recorded words, oldest first. Only valid while running and frozen."""
        lo, flags = [self.v2.xfer(csr_read(3, i))[-1] for i in (10, 11)]
        assert flags & 6 == 6, "recorder is not frozen"
        ptr = lo | (flags & 1) << 8
        words = []
        for i in range(0, len(span), 9):
            pairs = []
            keys = span[i:i + 9]
            for k in keys:
                a = (ptr + k) % 512
                pairs += csr(3, 18, a & 255) + csr(3, 19, a >> 8)
                for b in range(4):
                    pairs += csr_read(3, 20 + b)
            raw = self.v2.xfer(pairs)
            words += [int.from_bytes(raw[14 * j + 7:14 * j + 14:2], "little") for j in range(len(keys))]
        return words

    def fault(self, m, word, symbol, wait=8, post=200, full=True):
        """Flip the reply for one V2 clock. Needs shadow(m, record=post) loaded.
        Returns None if V2 missed it, which it does outside the compare window."""
        self.v2.xfer(csr(3, 34, 1) + GO)
        before = int(self.target.cmd("stat").split()[-1])
        self.target.cmd(f"fault {symbol} {wait}")
        hit = self.watch([word])
        fired = int(self.target.cmd("stat").split()[-1]) - before
        assert fired == 1, "the injector did not fire"
        if hit is None:
            self.v2.xfer(STOP)
            return None
        _, done, reply = hit
        w = self.witness()
        at = 511 - post     # the trigger word, give or take the freeze latency
        trace = self.recorder(range(512) if full else range(at - 12, at + 12))
        self.v2.xfer(STOP)
        good = walk(m, word)[1]
        assert done == symbol + 1, f"caught at symbol {done}, injected at {symbol + 1}"
        assert reply == good[:done], "the bus master should have seen only correct bits"
        assert w["expected"] == int(good[symbol]) != w["observed"]
        return dict(witness=w, trace=trace, reply=reply, **measure(trace, w["observed"]))

    def calibrate(self, m, word, symbol, repeats=6):
        """Widths seen by V2 for each injector phase. Picks the middle good one."""
        self.device(True)
        self.shadow(m, record=200)
        self.v2.xfer(STOP)
        table = {}
        for phase in range(self.phases):
            self.target.cmd(f"phase {phase}")
            table[phase] = [(r := self.fault(m, word, symbol, wait=5 + k % 4, full=False)) and r["width"]
                            for k in range(repeats)]
            self.log(f"  phase {phase:2}: {table[phase]}")
        good = [p for p in table if set(table[p]) == {1}]
        if not good:
            raise RuntimeError("no phase gives a clean one-clock fault, check BENCH_CLK wiring")
        runs = [[good[0]]]
        for p in good[1:]:
            runs[-1].append(p) if p == runs[-1][-1] + 1 else runs.append([p])
        best = max(runs, key=len)
        best = best[len(best) // 2]
        self.target.cmd(f"phase {best}")
        self.log(f"injector phase {best}")
        return best, table

    # ---- export --------------------------------------------------------------
    def export(self, m, folder):
        """Verilog, checked against what the physical device answered."""
        (folder / "learned_device.v").write_text(verilog(m))
        pairs = [(w, r) for w, r in self.seen.items() if r is not None]
        (folder / "tb.v").write_text(testbench(pairs))
        subprocess.run(["iverilog", "-g2012", "-o", "tb.vvp", "learned_device.v", "tb.v"], cwd=folder, check=True)
        out = subprocess.run(["vvp", "-N", "tb.vvp"], cwd=folder, check=True, capture_output=True, text=True).stdout
        (folder / "tb.vvp").unlink()
        self.log("export:", out.strip())
        return out.strip()


def csr_read(bank, index):
    return [(1, 0xDC + bank), (0, index)]


def measure(trace, wrong):
    """Clocks the observed pad spent at the wrong level around the trigger."""
    fields = [(w & 255, w >> 12 & 15, w >> 24) for w in trace]
    assert all((b[0] - a[0]) & 255 == 1 for a, b in zip(fields, fields[1:])), "gap in the recording"
    at = next(i for i, f in enumerate(fields) if f[1] & 1)
    lo = hi = at
    while fields[lo - 1][2] >> 5 & 1 == wrong:
        lo -= 1
    while hi + 1 < len(fields) and fields[hi + 1][2] >> 5 & 1 == wrong:
        hi += 1
    return dict(index=at, width=hi - lo + 1)


def trace_vcd(trace, hz, trigger):
    """The flight recording on V2's own clock."""
    names = {"SCLK": 2, "MOSI": 1, "CS_N": 3, "MISO": 5, "FAULT": 4}
    lines = ["$timescale 1 ps $end", "$scope module flight_recorder $end"]
    ids = {n: chr(65 + i) for i, n in enumerate([*names, "MISMATCH"])}
    lines += [f"$var wire 1 {ids[n]} {n} $end" for n in ids]
    lines += ["$upscope $end", "$enddefinitions $end"]
    last = {}
    for i, w in enumerate(trace):
        now = {n: w >> 24 + b & 1 for n, b in names.items()} | {"MISMATCH": w >> 12 & 1}
        now["FAULT"] = int(i > trigger)     # UIO4 is an output, not in the recording
        change = [f"{v}{ids[n]}" for n, v in now.items() if last.get(n) != v]
        if change:
            lines += [f"#{round(i * 1e12 / hz)}", *change]
        last = now
    return "\n".join(lines + [f"#{round(512 * 1e12 / hz)}"]) + "\n"
