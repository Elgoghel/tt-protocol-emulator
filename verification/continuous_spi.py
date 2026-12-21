"""One GO. SCLK edges drive a streaming mode-1, MSB-first target."""
from pathlib import Path
import random, json, sys
from compiler.runtime import packet, configure, link
from sim.test_slice5_ltimed import load
from sim.lane_bus import Wasm, Chip
from verification import reactive


def program():
    # 16 half-cycles x running parity. MOSI changes on leading edges.
    # Capture after leading-edge synchronization. Hold through the trailing sample.
    t = {}
    for half in range(16):
        for parity in (0,1):
            for bit in (0,1):
                p = parity ^ (bit if half in (0,2,4,6) else 0)
                nxt = 2*(half+1)+p if half<15 else 0
                reactive.rule(t,2*half+parity,7,nxt,1+(p if half>=8 else 0),mask=4,x=bit)
    return t


def run(c):
    _,edges,_ = reactive.serial()
    cfg = packet(0)+load(2,edges,False)+load(4,program(),False)
    cfg += configure(1,drive=False)+configure(8,drive=False)
    cfg += link(2,emit=True)+link(4,sources=2)
    cfg += configure(2,mask=2,idle=0,drive=False,source=2)+configure(4,mask=4,idle=0,source=0)
    c.send(cfg)
    c.run([(0,0,8)])
    c.run([(16,192,1)])  # only GO
    rng = random.Random(8031)
    rows, tests = [], []
    for i in range(128):
        gap = 32 if not i else rng.choice([0,0,1,3,9,17,41,97,255])
        word = rng.randrange(256)
        half = rng.choice([16,20,24])
        rows.extend([(0,0)]*gap)
        start = len(rows)
        for j in range(8):
            b = word>>(7-j)&1
            rows.extend([(1,b)]*half+[(0,b)]*half)
        tests.append([start,gap,half,word,15*((word>>4).bit_count()%2)])
    rows.extend([(0,0)]*20)
    # One uninterrupted pin stream. No chip select wire, CS annotations or host commands.
    values = c.run([(0,b+4*clk,1) for clk,b in rows])
    samples = [(clk,b,v>>12&1) for (clk,b),v in zip(rows,values)]
    for start,_,half,word,reply in tests:
        for j in range(8):
            edge = start+(2*j+1)*half
            for k in range(edge-2,edge+3):
                assert values[k]&16 and samples[k][2]==(reply>>(7-j)&1), (word,j,k,samples[k])
    assert any(g==0 for _,g,*_ in tests) and len({t[-1] for t in tests})==2
    out = Path("build/continuous")
    out.mkdir(parents=True,exist_ok=True)
    prev = reactive.D
    reactive.D = out
    try:
        reactive.vcd("continuous",["SCLK","MOSI","MISO"],samples)
    finally:
        reactive.D = prev
    (out/"continuous.json").write_bytes((json.dumps(tests)+"\n").encode())
    print("Continuous SPI PASS",len(tests),"bytes",len(rows),"clocks",
          sum(t[1]==0 for t in tests),"zero-gap boundaries")
    return out


def check(net=None,capture=False):
    c = Chip(net) if net else Wasm()
    try:
        out = run(c)
        for name in ("continuous.vcd","continuous.json"):
            dst = Path('docs/judge')/name
            if capture:
                dst.write_bytes((out/name).read_bytes())
            assert dst.read_bytes().replace(b"\r\n",b"\n")== (out/name).read_bytes()
    finally:
        c.close()


if __name__=="__main__":
    check("build/routed.v" if "--routed" in sys.argv else None, "--capture" in sys.argv)
