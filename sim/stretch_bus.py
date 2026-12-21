"""Open-drain external partner. No lookahead into lane state."""
import random
from compiler.protocols.edge_clock import controller_bus, half
from sim.lane_bus import start, msb, write_vcd


def exercise(c,dest,read=False,rate=400000,*,direct=False):
    rng=random.Random(188+rate)
    h=half(rate)
    trace=[]
    c.send(controller_bus(rate,read,direct=direct))
    start(c,6)
    drive=0
    level=(1,1)
    def tick(sda=1,scl=1,host=None):
        nonlocal drive,level
        pads=2*int(sda and not drive&1)+4*int(scl and not drive&4)
        u,v=host or (0,0)
        y=c.run([(u,pads|v,1)])[0]
        drive=y&5
        assert not (y>>8&drive)
        level=(int(scl and not drive&4),int(sda and not drive&1))
        trace.append((level,1))
        return y>>16&255

    def edge(clock,sda=1):
        for _ in range(h*3+50):
            tick(sda)
            if level[0]==clock:return
        raise AssertionError(('SCL stalled',len(trace),level,clock))

    def push(mask,byte):
        tick(host=(64+mask,192))
        tick(host=(byte,128))

    def bit(value=None,stretch=0):
        # Data changes only while SCL is low. Extend low beyond nominal release.
        assert level[0]==0
        b=1 if value is None else value
        for _ in range(3):tick()
        if stretch:
            for _ in range(h+stretch):
                tick(b,0)
                assert not level[0]
            assert not drive&4
        edge(1,b)
        got=level[1]
        t=len(trace)
        while True:
            tick(b)
            if not level[0]:break
            assert level[1]==got and len(trace)-t<=h+5
        assert len(trace)-t in (h,h+1),(len(trace)-t,h)
        return got

    def park():
        for _ in range(24+rng.randrange(11)):
            tick()
            assert not level[0]

    def stop():
        # SDA is released only after SCL actually rises, even with a stretched STOP.
        for _ in range(h*2):
            tick(1,0)
            assert level[0]==0
        assert not drive&4
        edge(1)
        assert level==(1,0)
        for _ in range(h):
            tick()
        assert level==(1,1)

    cases=[]
    for n,bad in [(1,None),(3,None),(8,None),(2,0)]+([] if read else [(5,2),(11,None)]):
        payload=[rng.randrange(256) for _ in range(n)]
        address=0xb6+int(read)
        for _ in range(h):tick()
        push(3,address)
        edge(0)
        assert level==(0,0)
        words=[]
        for j,byte in enumerate([address]+payload):
            receiving=read and j>0
            if j and not read:
                park()
                push(3,byte)
            value=0
            for k,x in enumerate(msb(byte)):
                value=2*value+bit(x if receiving else None,97 if k==3 else 0)
            assert value==byte,(j,value,byte)
            if receiving:
                park()
                assert tick(host=(81,192))==byte
                push(8 if j==n else 3,0)
            nack=j==bad or (receiving and j==n)
            ack=bit(None if receiving else int(nack),33)
            assert ack==int(nack),(ack,nack)
            words.append([byte,1-ack])
            if nack:break
        if not read and bad is None:
            park()
            push(8,0)
        stop()
        cases.append(words)
    write_vcd(dest,'master'+str(rate)+str(int(read)),'SCL SDA',trace)
    return cases
