"""Build V2 captures directly from native compiled RTL, decode with upstream sigrok."""
import random
from pathlib import Path
from sim.fastpins import Chip
from sim.test_stride import Driver, spi, bus
from sim.lane_bus import frame, write_vcd
from sim.stretch_bus import exercise
from compiler.protocols.stride import uart_pair
from verification import decode_lanes as sig, decode_edge
import json

ROOT = Path("build/sigrok/v2")


def capture(d, name, is_spi):
    c = Chip()
    try:
        rows = [(ui,p,1) for ui,p,n,_,_ in d.rows for _ in range(n)]
        out = c.run(rows)
    finally:
        c.close()
    trace = []
    for (_,p,_),v in zip(rows,out):
        if p & 128:
            continue
        ck, data = p>>2&1, p>>1&1
        if is_spi:
            trace.append(((ck,data,v>>8&1,p>>3&1),1))
        else:
            assert not (v & 1 and v & 256)
            trace.append(((ck,data & int(not v&1)),1))
    write_vcd(ROOT,name,"CLK MOSI MISO CS" if is_spi else "SCL SDA",trace)


def main():
    rng = random.Random(1888)
    ROOT.mkdir(parents=True,exist_ok=True)
    cases = {}
    for rate in (250000,400000,1250000):
        for read in (False,True):
            c = Chip()
            try:
                cases[f"master{rate}{int(read)}"] = exercise(c,ROOT,read,rate,direct=True)
            finally:
                c.close()
    for rate in (4800,9600,19200,38400,57600,115200,1000000):
        period = round(60_000_000/rate)
        c = Chip()
        try:
            c.send(uart_pair(rate))
            c.run([(0,2,6),(16,194,1),(0,2,period)])
            trace = [((1,1),period)]
            name = "uart"+str(rate)
            cases[name] = []
            for tx,rx in [(0xa5,0x49),(0xf0,0x1e)]:
                rows = [(65,194,1),(tx,130,1),(0,2,5)]
                rows += [(0,x*2,period) for x in frame(rx)]+[(0,2,period)]
                rows = [(u,p,1) for u,p,n in rows for _ in range(n)]
                trace.extend(((v>>8&1,p>>1&1),1) for (_,p,_),v in zip(rows,c.run(rows)))
                cases[name].append([tx,rx])
            write_vcd(ROOT,name,"TX RX",trace)
        finally:
            c.close()
    (ROOT/"cases.json").write_text(json.dumps(cases))
    decode_edge.main(ROOT)
    sig.D = sig.out = ROOT
    for mode in range(4):
        d = Driver()
        name = "spi"+str(mode)
        data = spi(d,mode,rng,None)
        capture(d,name,True)
        for i,line in enumerate(("mosi","miso")):
            spec = f"spi:mosi={i+1}:clk=0:cs=3:cpol={mode//2}:cpha={mode%2}"
            got = sig.fields(sig.decode(name,line,spec))
            assert got==list(data[i]), (name,line,got,data[i])
        print("Full duplex PASS",name)
    for a in range(128):
        d = Driver()
        name = f"i2c{a}"
        rx,tx = bus(d,rng,a,[0.5,1,1.25][a%3],1+a%4,bad=True)
        capture(d,name,False)
        values = sig.decode(name,"bus","i2c:scl=0:sda=1")
        got = [v for v in values if v in ("Start","Start repeat","Stop","ACK","NACK")
               or v.startswith(("Address ","Data "))]
        want = ["Start",f"Address write: {a^1:02X}","NACK","Stop",
                "Start",f"Address write: {a:02X}","ACK"]
        for b in rx:
            want += [f"Data write: {b:02X}","ACK"]
        want += ["Data write: FF","NACK","Start repeat",f"Address read: {a:02X}","ACK"]
        for j,b in enumerate(tx):
            want += [f"Data read: {b:02X}", "ACK" if j+1<len(tx) else "NACK"]
        assert got==want+["Stop"], (a,got,want,values)
    print("128 target addresses, ACK/NACK and repeated START PASS")


if __name__ == "__main__":
    main()
