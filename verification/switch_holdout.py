"""Directed switch holdouts on independent hardware and HDL simulators."""
from collections import Counter
from pathlib import Path
import json, random, subprocess, sys, tempfile
from sim.threshold_switch import Switch
from sim.lane_bus import Wasm, Chip
from verification.switch_demo import Harness
from verification.switch_equivalence import HDL, extract

D = HDL.parent


def workload(report):
    rng = random.Random(80719)
    seen = set(report["holdouts"]) | set(report["probes"])
    valid = []
    # Exact balance of first written gain. Read it, convert twice, then mix operations.
    gains = [0, 1]*5000
    rng.shuffle(gains)
    for g in gains:
        while True:
            word = "0"*rng.randrange(4) + "101101" + str(g) + "00101101"
            for _ in range(8):
                word += rng.choice(("00", "101", "01000", "01100"))
            if word not in seen:
                break
        assert len(word) <= 64
        seen.add(word)
        valid.append(word)
    bad = []
    for i in range(350):
        prefix = rng.choice(("11", "100", "1010", "101111", "1011100",
                             "101101111", "1011011100"))
        bad.append("0"*rng.randrange(7) + prefix + "01")
    rng.shuffle(valid)
    return valid, bad


def icarus(data):
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp)
        (p/"pins.hex").write_bytes(data)
        n = len(data)//2
        (p/"tb.v").write_text("""module tb;
reg clk=0, rst_n=0, symbol=0;
wire reply;
localparam N=%d;
reg [2:0] pins[0:N-1];
integer i;
recovered_switch dut(clk,rst_n,symbol,reply);
initial begin
  $readmemh("pins.hex",pins);
  for(i=0;i<N;i=i+1) begin
    if(pins[i][2]) begin rst_n=0; #1 clk=1; #1 clk=0; rst_n=1; end
    symbol=pins[i][1]; #1 clk=1; #1 clk=0;
    if(reply!==pins[i][0]) $fatal(1,"reply mismatch at %%d",i);
  end
  $display("Recovered HDL PASS %%d symbols",N);
end
endmodule
""" % n)
        subprocess.run(["iverilog","-g2012","-o","tb.vvp",HDL.resolve(),"tb.v"],cwd=p,check=True)
        subprocess.run(["vvp","-N","tb.vvp"],cwd=p,check=True)


class Mutant(Switch):
    def transfer(self, bit):
        key = self._phase, self._gain, bit
        dt, y = super().transfer(bit)
        return dt, y ^ int(key == self.flip)


def defects(a, m, out):
    a.program(m, True)
    a.learned = m
    results = []
    for name, condition, tail in [
            ("conversion", ("armed",1,1), "1011011101"),
            ("read", ("control",1,0), "101101100"),
            ("write", ("write",0,0), "1011010")]:
        word = "0"*31 + tail
        a.peer = Switch()
        assert a.compare(word, True) is None
        a.peer = Mutant()
        a.peer.flip = condition
        fault = a.compare(word, True, record=True)
        assert fault.prefix(m) == word
        trigger = (len(word)-1)*a.t+3
        assert fault.witness >> 16 == trigger
        trace = Path("build/trace-switch.csv").read_text().splitlines()[1:]
        # dump() verifies every recorder word, including 447 preceding clocks.
        assert len(trace)==512
        flags = [line for line in trace if int(line.split(",")[1],16) & (1<<13)]
        assert len(flags)==1 and int(flags[0].split(",")[0])==trigger
        results.append(dict(defect=name, input=word, clock=trigger,
                            witness=f"{fault.witness:08x}", trace=flags[0]))
        (out/(name+".csv")).write_bytes(("\n".join(["clock,word"]+trace)+"\n").encode())
    assert results[0]["witness"]=="02836f80"
    return results


def run(c, out):
    from verification import switch_demo
    out.mkdir(exist_ok=True,parents=True)
    report = json.loads((D/"switch.json").read_bytes())
    m = report["models"][-1]
    rules = extract(HDL.read_text())
    valid, bad = workload(report)
    peer = Switch()
    old = 0
    for word in report["holdouts"]:
        peer.reset()
        for bit in word:
            old += peer._phase=="error"
            peer.transfer(int(bit))
    assert old == 52800
    a = Harness(c)
    a.program(m, False)
    pins = bytearray()
    counts = [Counter(), Counter()]
    # Force a fresh valid unlock after each malformed transaction.
    for i, good in enumerate(valid):
        for malformed, word in ([(1,bad[i])] if i < len(bad) else []) + [(0,good)]:
            peer.reset()
            state = 0
            for j, x in enumerate(word):
                b = int(x)
                idx = 2*state+b
                counts[malformed][idx] += 1
                state, y = rules[idx]
                assert y == peer.transfer(b)[1]
                pins.extend((48+4*(j==0)+2*b+y,10))
            assert peer._phase == ("error" if malformed else "ready")
            assert a.compare(word, False) is None
    assert all(sum(h[k] for h in counts)>0 for k in rules)
    icarus(pins)
    save = switch_demo.D
    switch_demo.D = out
    try:
        faults = defects(a,m,out)
    finally:
        switch_demo.D = save
    result = dict(seed=80719, valid=len(valid), malformed=len(bad), legacy_error=old,
                  valid_bits=counts[0].total(), malformed_bits=counts[1].total(),
                  hits=[[k,counts[0][k],counts[1][k]] for k in range(28)],
                  faults=faults, mismatches=0)
    (out/"balanced.json").write_bytes((json.dumps(result,indent=2)+"\n").encode())
    print("PASS 10000 valid + 350 malformed, 28 rules, 3 first divergences, 0 reply mismatches")
    return result


def check(net=None, capture=False):
    c = Chip(net) if net else Wasm()
    try:
        out = Path("build/structured")
        run(c,out)
        for f in ["balanced.json","conversion.csv","read.csv","write.csv"]:
            target = D/f
            if capture:
                target.write_bytes((out/f).read_bytes())
            assert (out/f).read_bytes()==target.read_bytes().replace(b"\r\n",b"\n")
    finally:
        c.close()


if __name__=="__main__":
    check("build/routed.v" if "--routed" in sys.argv else None, "--capture" in sys.argv)
