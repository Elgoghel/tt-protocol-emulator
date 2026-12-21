from compiler.slice6 import protected_field
"""External-pin FIFO tests with independent CRC and destuff checks."""
from random import Random
from pathlib import Path
from tempfile import TemporaryDirectory
from compiler.runtime import packet, configure
from compiler.slice6 import csr
from model.live import Live
from sim.test_4lane_concurrent import Pins
from sim.test_slice6_upgrades import independent
from sim.bench import bench


def recover(wire, usb):
    prev = 1
    run = 0
    out = []
    last = 1
    for pad in wire:
        bit = int(pad == prev) if usb else pad
        prev = pad
        if run == (6 if usb else 5):
            assert bit != last
        else:
            out.append(bit)
        run = 0 if usb and not bit else run+1 if bit == last else 1
        last = bit
    assert run != (6 if usb else 5)
    return out


def vectors(path, trials=72):
    rng = Random(834)
    with open(path, 'w') as f:
        p = Pins(f)
        for j in range(trials):
            usb = j%3 != 0
            size = [rng.choice([19,27,51,83]),11,8*rng.randint(1,8)][j%3]
            div = [0,1,3,39,59][j//3%5]
            m = Live(size, usb, div)
            x = [0,255,rng.randrange(256)][j//15%3]
            data = [x if j<30 else rng.randrange(256) for _ in range((size+7)//8)]
            bits = [(data[k//8]>>(k%8))&1 for k in range(size)]
            p.send(packet(0)+configure(1)+protected_field(size,usb)+csr(0,48,div)+packet(1))
            wire = []
            def cycle(value=0, uio=1, byte=None, reply=False):
                level = m.step(byte)
                p.tick(value,uio,0x101 | (0xff0000 if reply else 0),
                       (level<<8)|1|((m.status()<<16) if reply else 0))
                if m.sent:
                    wire.append(level)
            k = 0
            while not m.done and not m.fault:
                if k<len(data) and len(m.q)<2:
                    for i,(c,b) in enumerate(csr(0,50,data[k])):
                        cycle(b,129+c*64,data[k] if i==2 else None)
                    k+=1
                else:
                    cycle()
            cycle(220,193)
            cycle(49,129,reply=True)
            assert m.done and not m.fault
            check=independent(bits,m.poly,(1<<m.width)-1 if usb else 0,m.width,usb)
            tail=[((check>>i)&1)^int(usb) for i in
                  (range(m.width) if usb else reversed(range(m.width)))]
            assert recover(wire,usb)==bits+tail
            assert m.rx == sum(x<<i for i,x in enumerate((bits+tail)[-8:]))
            p.tick(220,193)
            p.tick(51,129,0xff0000,m.rx<<16)
        for overflow in [False,True]:
            p.send(packet(0)+configure(1)+protected_field(32,False)+csr(0,48,5)+packet(1))
            p.send(csr(0,50,85))
            if overflow:
                p.send(csr(0,50,86)+csr(0,50,87))
            for _ in range(64):
                p.tick()
            p.tick(220,193)
            p.tick(49,129,0x400000,0x400000)
    print('protected fields',trials,'underflow and overflow checked')


def replay(netlist=None):
    with TemporaryDirectory() as path:
        vectors(Path(path)/'pins.hex')
        bench(path,'tb_pins',netlist)


def test_live():
    replay()


if __name__=='__main__':
    import sys
    replay(*sys.argv[1:])
