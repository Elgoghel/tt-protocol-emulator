"""Only external pins. Both compiled RTL and post-route Verilator use fastpins RPC."""
from pathlib import Path
import json, random, subprocess
from compiler.protocols.lanes import uart, spi, controller, target, half
from compiler.runtime import packet, write_word, configure
from sim.fastpins import Chip


class Wasm(Chip):
    def __init__(self):
        self.p=subprocess.Popen(['node','scripts/pins.cjs'],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        self.cycles=0

    def close(self):
        self.p.stdin.write(bytes(4))
        super().close()


def load(c,*programs):
    words=packet(0)
    for i,(rules,config) in enumerate(programs):
        for key,data in rules.items():
            words+=write_word(1<<i,key,data)
        words+=configure(1<<i,**config)
    c.send(words)


def start(c,pads=0):
    c.send(packet(0))
    c.run([(0,pads,6),(16,192|pads,1)])


def pop(c,i,pads=0):
    v=c.run([(80+(1<<i),192|pads,1)])[0]
    return v>>16&255


def frame(x):
    return [0]+[x>>i&1 for i in range(8)]+[1]


def msb(x):
    return [x>>i&1 for i in reversed(range(8))]


def write_vcd(dest,name,signals,runs):
    s=['$timescale 1 ps $end','$scope module pins $end']
    for i,label in enumerate(signals.split()):
        s.append(f'$var wire 1 {chr(65+i)} {label} $end')
    s+=['$upscope $end','$enddefinitions $end']
    t=0
    prev=None
    for levels,count in runs:
        if levels!=prev:
            s.append('#'+str(round(t*1e6/60)))
            s.extend(str(x)+chr(65+j) for j,x in enumerate(levels) if not prev or prev[j]!=x)
        t+=count
        prev=levels
    s.append('#'+str(round(t*1e6/60)))
    dest.mkdir(exist_ok=True,parents=True)
    (dest/(name+'.vcd')).write_bytes(('\n'.join(s)+'\n').encode())
    return t


def serial(c,rate,dest,n=4):
    rng=random.Random(rate)
    period=round(60e6/rate)
    load(c,(uart(rate),dict(mask=4)),(uart(rate,True),dict(mask=2,source=1,drive=False)))
    start(c,2)
    c.run([(0,2,2*period)])
    rows=[((1,1),2*period)]
    cases=[]
    for _ in range(n):
        tx,rx=rng.randrange(256),rng.randrange(256)
        cases.append([tx,rx])
        # PUSH, load and START. RX is independent and starts on the same frame.
        c.run([(65,194,1),(tx,130,1),(0,2,5)])
        rows.append(((1,1),7))
        got=c.run([(0,2*x,period) for x in frame(rx)])
        for y,x,v in zip(frame(tx),frame(rx),got):
            assert v&1 and not (v>>24&1) and v>>8&1==y,(rate,tx,rx,hex(v),y)
            rows.append(((y,x),period))
        status=c.run([(0,2,16)])[0]>>16&255
        assert status&56==8,(rate,status)
        assert pop(c,1,2)==rx
        rows.append(((1,1),17))
    c.run([(0,2,period)])
    rows.append(((1,1),period))
    write_vcd(dest,f'uart{rate}','TX RX',rows)
    return cases


def synchronous(c,mode,dest,n=8,concurrent=False):
    # CPOL and CPHA affect physical edge placement, not expected bytes.
    idle,phase=divmod(mode,2)
    rng=random.Random(860+mode)
    cases=[[rng.randrange(256) for _ in range(3)] for _ in range(n)]
    separate=[]
    for active,listen in ([(True,False),(False,True),(True,True)] if concurrent else [(True,False)]):
        config=[(spi(mode,role),dict(mask=4 if active else 0,msb=True,
                idle=idle if i==1 else 0,source=1 if i==0 else 0,cs=i==0))
                for i,role in enumerate(('controller','clock','peer'))]
        load(c,*config,(uart(115200,True),dict(mask=2 if listen else 0,source=3,drive=False)))
        rows=[]
        results=[]
        for cmd,mask,rx in cases:
            start(c,32)
            pre=c.run([(0,32,1)]*40)
            # CS goes low on FIFO pop. The two pushes finish before SCLK.
            pre+=c.run([(67,224,1),(cmd,160,1),(68,224,1),(mask,160,1)])
            # Feed back actual outputs at synchronous half-bit boundaries.
            # Data pins hold for at least 16 ticks before any dependent sample.
            inputs=0
            pins=[]
            for k in range(0,336,8):
                r=c.run([(0,inputs+(32 if k<8 or not listen else 0),1)]*8)
                for v in r:
                    assert v&29==29
                    pins.append(((v>>10)&1,(v>>8)&1,(v>>12)&1,(v>>11)&1))
                inputs=pins[-1][1]|(pins[-1][2]<<1)
            more=[(0,inputs,521-328)]+[(0,inputs+32*x,521) for x in frame(rx)[1:]]
            if listen:c.run(more)
            if active:
                a=pop(c,0,32)
                b=pop(c,2,32)
                reply=mask & (128|(cmd>>1))
                assert (a,b)==(reply,cmd),(mode,cmd,mask,reply,a,b)
                edges=[i for i in range(1,len(pins)) if pins[i][0]!=pins[i-1][0]]
                assert len(edges)==16 and all(y-x==16 for x,y in zip(edges,edges[1:]))
                samples=[pins[k] for k in edges[phase::2]]
                assert [v[1] for v in samples]==msb(cmd)
                assert [v[2] for v in samples]==msb(reply)
                assert all(v[3]==0 for v in samples)
                assert pins[-1][0]==idle and pins[-1][3]
            received=pop(c,3,32) if listen else None
            if listen:assert received==rx,(rx,received)
            results.append((pins,received))
            rows.extend((((v>>10)&1,(v>>8)&1,(v>>12)&1,(v>>11)&1,1),1) for v in pre)
            rows.extend(((*v,int(k<8 or not listen)),1) for k,v in enumerate(pins))
            if listen:rows.extend(((*pins[-1],p>>5&1),t) for _,p,t in more)
            rows.append(((*pins[-1],1),60))
        separate.append(results)
    if concurrent:
        assert all(p==x and r==y for (p,_),(_,r),(x,y) in zip(*separate))
    write_vcd(dest,'concurrent' if concurrent else f'spi{mode}','CLK MOSI MISO CS RX',rows)
    return cases


def master(c,rate,dest):
    h=half(rate)
    load(c,*[(controller(rate,k),dict(mask=4,idle=None,msb=True,source=1)) for k in (False,True)])
    rng=random.Random(rate)
    rows=[]
    cases=[]
    for bad in (None,0,1,None):
        addr=0xa4 if bad!=0 else 2*rng.randrange(8,64)
        values=[addr,rng.randrange(256),rng.randrange(256)]
        cases.append([values,bad])
        start(c,2)
        # Same FIFO words supply the two lockstep lanes. Enqueue before START.
        c.run([(0,2,h)])
        c.run([r for v in values for r in [(67,194,1),(v,130,1)]])
        rows.append(((1,1),h+6))
        t=6
        def clocks(end,sink=False):
            nonlocal t
            batch=c.run([(0,0 if sink else 2,1)]*(end-t))
            result=[]
            for v in batch:
                assert not (v>>8&v&5)
                result.append((int(not(v&1 or sink)),int(not v&4)))
            rows.extend((v,1) for v in result)
            t=end
            return result
        clocks(28)
        assert clocks(28+h)==[(0,1)]*h
        for j,byte in enumerate(values):
            base=28+h+18*j*h
            bits=clocks(base+16*h+16)
            assert [bits[(2*k+1)*h+h//2][0] for k in range(8)]==msb(byte)
            assert all(bits[(2*k+1)*h][1] and not bits[2*k*h][1] for k in range(8))
            assert bits[-1]==(1,0)
            ack=j!=bad
            got=clocks(base+18*h,ack)
            assert got[-2]==(int(not ack),1)
            if not ack or j==2:break

        stop=clocks(base+21*h)
        assert stop[-1]==(1,1) and (0,1) in stop
        status=c.run([(0,2,1)])[0]>>16&255
        assert (status>>4&3)==(0 if bad is None else 3),(values,bad,status)
    write_vcd(dest,f'controller{rate}','SDA SCL',rows)
    return cases


def slave(c,rate,dest):
    h=half(rate)
    load(c,*[(target(rate,k),dict(mask=2,idle=None,msb=True,source=1)) for k in (False,True)])
    rng=random.Random(2*rate)
    rows=[]
    cases=[]
    for address in (0xa4,2*rng.randrange(8,64),0xa4,0xa5):
        data=[rng.randrange(256),rng.randrange(256)]
        start(c,2)
        def drive(sda,scl,t):
            out=c.run([(0,2*sda,t)] if t==1 else [(0,2*sda,1)]*t)
            for v in out:
                assert not (v>>8&v&5)
                rows.append(((int(sda and not v&1),int(scl and not v&4)),1))
            return rows[-1][0]
        drive(1,1,h)
        drive(0,1,h)
        delays=[]
        for j,byte in enumerate([address]+data):
            for x in msb(byte):
                drive(x,0,h)
                assert drive(x,1,h)==(x,1)
            drive(1,0,h)
            stretch=0
            while True:
                ack,clk=drive(1,1,1)
                if clk:break
                stretch+=1
                assert stretch<2*h
            delays.append(stretch)
            assert drive(1,1,h-1)==(ack,1)
            assert ack==int(address!=0xa4),(rate,address,j,ack)
            if ack:break
        drive(0,0,h)
        drive(0,1,h)
        drive(1,1,h)
        status=c.run([(0,2,1)])[0]>>16&255
        if address==0xa4:
            assert delays==[h,0,0],delays
            assert [pop(c,0,2) for _ in data]==data
        else:assert delays==[0] and not status&4
        assert not c.run([(96,194,1)])[0]>>16&52
        cases.append([address,data,delays])
    write_vcd(dest,f'target{rate}','SDA SCL',rows)
    return cases
