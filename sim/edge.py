"""Pin-level UART torture tests, adapted from edge.py."""
import random
from compiler.protocols.lanes import uart
from sim.lane_bus import frame, load, start, pop


def exercise(c):
    rng=random.Random(1889)
    period=521
    load(c,(uart(115200),dict(mask=4)),(uart(115200,True),dict(mask=2,source=1,drive=False)))
    def reset():
        start(c,2)
        c.run([(0,2,2*period)])
    def status():
        return c.run([(96,194,1)])[0]>>16&255
    def drain():
        result=[]
        while status()&8:
            assert len(result)<8
            result.append(pop(c,1,2))
        return result
    def send(data,width):
        c.run([(0,2*x,width) for b in data for x in frame(b)]+[(0,2,2*period)])
    for _ in range(4):
        reset()
        data=rng.randbytes(12)
        send(data,period)
        assert status()&32 and bytes(drain())==data[:8]
    for width in (1,2,4,20,period//2-8,period//2+8):
        reset()
        c.run([(0,0,width),(0,2,12*period)])
        data=rng.randbytes(5)
        send(data,period)
        got=bytes(drain())
        if width<period//2:
            assert got==data and not status()&32
        else:
            assert got==b'\xff'+data
    # A longer false start followed by only three idle bits can eat frame one.
    reset()
    c.run([(0,0,period//2+8),(0,2,3*period)])
    send(bytes([0xcf,0xfb,0x50,0x81,0x93]),period)
    assert status()&32 and bytes(drain())==bytes([0xfb,0x50,0x81,0x93])
    # Exercise both sides of the stop-bit aperture using back-to-back frames.
    for width in (501,510,521,530,541):
        for _ in range(5):
            reset()
            data=rng.randbytes(8)
            send(data,width)
            assert bytes(drain())==data and not status()&32
    for width in (480,560):
        reset()
        data=bytes([0,255]*4)
        send(data,width)
        assert bytes(drain())!=data or status()&32
    reset()
    data=rng.randbytes(6)
    for b in data:c.run([(65,194,1),(b,130,1)])
    line=[v>>8&1 for v in c.run([(0,2,1)]*(period*70))]
    i=0
    for value in data:
        i=line.index(0,i)
        assert [line[i+period//2+period*j] for j in range(10)]==frame(value)
        i+=9*period+period//2
    print("UART RX/TX, overflow, pulse qualification and baud mismatch PASS")
