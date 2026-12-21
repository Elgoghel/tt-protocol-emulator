"""Run the same pin assertions on freshly compiled RTL and the frozen netlist."""
from pathlib import Path
import json, sys
from sim.fastpins import Chip
from sim import attack2, edge, stretch_bus
from sim.lane_bus import serial
from verification import lanes

D=Path('docs/edge')


def run(net=None,capture=False):
    name="routed" if net else "source"
    out=Path("build")/("edge_"+name)
    out.mkdir(exist_ok=True,parents=True)
    cases={}
    def trial(fn,*args,**kwargs):
        c=Chip(net)
        try:
            return fn(c,*args,**kwargs)
        finally:
            c.close()
    def boundary(fn,*args,reason,**kwargs):
        try:
            trial(fn,*args,**kwargs)
        except AssertionError as exc:
            assert reason in str(exc),exc
        else:
            raise AssertionError("expected setup failure at five clocks")
    for k in lanes.CASES:
        lanes.check(k,out,net)
    for rate in (4800,9600,19200,38400,57600,115200,1000000):
        cases["uart"+str(rate)]=trial(serial,rate,out,n=6)
    trial(edge.exercise)
    for mode in range(4):
        boundary(attack2.spi,mode,out,h=5,reason="MISO")
        cases["cs"+str(mode)]=trial(attack2.spi,mode,out)
    boundary(attack2.target,out,half=5,reason="SDA setup")
    trial(attack2.target,out,half=6)
    for rate in (100000,400000):
        for reject in (False,True):
            cases[f"target{rate}{int(reject)}"]=trial(attack2.target,out,rate,reject)
    for rate in (250000,400000,1250000):
        for read in (False,True):
            cases[f"master{rate}{int(read)}"]=trial(stretch_bus.exercise,out,read,rate)
    (out/"cases.json").write_bytes((json.dumps(cases,indent=2)+"\n").encode())
    if capture:
        assert net
        D.mkdir(exist_ok=True)
    for file in ["cases.json"]+[key+".vcd" for key in cases]:
        data=(out/file).read_bytes()
        if capture:
            (D/file).write_bytes(data)
        assert (D/file).read_bytes().replace(b"\r\n",b"\n")==data,file
    print(name,len(cases),"captures PASS. 5 clocks fail setup, 6 clocks pass.")


if __name__=="__main__":
    run("build/routed.v" if "--routed" in sys.argv else None,"--capture" in sys.argv)
