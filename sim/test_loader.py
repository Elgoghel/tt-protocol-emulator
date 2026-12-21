"""Drive the MicroPython loader through mock pins and the native RTL bridge."""
from io import BytesIO
from compiler.host_image import image
from host.rp2040 import Host
from sim.fastpins import Chip
from sim.lane_bus import frame, pop


class Pin:
    def __init__(self):
        self.v=0
    def value(self,v):
        self.v=v


def verify(net=None):
    clk,rst,valid,cmd=Pin(),Pin(),Pin(),Pin()
    ui=[Pin() for _ in range(8)]
    cycles=[]
    def wait(delay):
        assert delay>=2
        if clk.v:
            cycles.append((rst.v,sum(x.v<<i for i,x in enumerate(ui)),128*valid.v+64*cmd.v))
    loader=Host(clk,rst,ui,valid,cmd,wait)
    loader.load(BytesIO(image('uart')))
    assert not clk.v and not valid.v and not cmd.v
    assert cycles[:6]==[(0,0,0)]*6 and all(r for r,a,b in cycles[6:])
    assert cycles[-2:]==[(1,0,0),(1,16,192)]
    c=Chip(net)  # constructor clocks the six reset edges
    try:
        c.run([(a,b|2,1) for _,a,b in cycles[6:]])
        c.run([(0,2,100),(65,194,1),(0xa6,130,1),(0,2,5)])
        out=c.run([(0,2*x,521) for x in frame(0x49)])
        assert [y>>8&1 for y in out]==frame(0xa6)
        assert pop(c,1,2)==0x49
        print("host stepped",len(cycles),"edges, UART A6/49 PASS")
    finally:
        c.close()


def test_loader(native_rtl):
    verify()


def test_host_images():
    for name in ("target", "spi0", "spi1", "spi2", "spi3", "read", "write", "uart"):
        Host(Pin(),Pin(),[Pin() for _ in range(8)],Pin(),Pin(),lambda _:None).load(BytesIO(image(name)))
