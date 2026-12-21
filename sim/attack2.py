"""Drift test derived from attack2.py. Resolve both pads and score entire ACK highs."""
import random
from pathlib import Path
from sim.lane_bus import start, pop, msb, write_vcd
from compiler.protocols.edge_clock import i2c_target, spi_target


def spi(c, mode, dest, h=6, frames=40, gap=8):
    rng=random.Random(914+mode)
    idle,phase=divmod(mode,2)
    c.send(spi_target(mode))
    pads=2+idle*4
    start(c,pads)
    trace=[]
    def send(rows):
        out=c.run(rows)
        for (_,v,n),y in zip(rows,out):
            trace.append(((v>>2&1,v>>5&1,int(not y&1 or y&256!=0),v>>1&1),n))
        return out
    send([(0,pads,10)])
    tests=[]
    for i in range(frames):
        command,reply=rng.randrange(256),rng.randrange(256)
        tests.append([command,reply])
        # Disturb clock with CS high. Both data directions must ignore it.
        if i%4==2:
            send([(0,pads^4,8),(0,pads,8)])
        # Read the previous receive FIFO after CS, and provide one new reply.
        send([(65,pads+192,1),(reply,pads+128,1)])
        delay=gap if i%2==0 else gap+rng.randrange(1,45)
        assert not send([(0,pads,delay)])[0]&1
        rows=[]
        for j,b in enumerate(msb(command)):
            width=h if i%2==0 else h+rng.randrange(0,6)
            if not j:
                rows.extend([(0,4*idle+32*(0 if phase else b),1)]*8)
            nb=b if phase or j==7 else msb(command)[j+1]
            rows.extend([(0,4*(1-idle)+32*b,1)]*width)
            rows.extend([(0,4*idle+32*nb,1)]*width)
        rows.extend([(0,4*idle+32*(command&1),1)]*6)
        out=send(rows)
        samples=[j for j in range(1,len(rows)) if (rows[j][1]^rows[j-1][1])&4][phase::2]
        assert len(samples)==8
        for k,x in zip(samples,msb(reply)):
            assert all(v&1 and v>>8&1==x for v in out[k-1:k+1]),(mode,i,k,x,'MISO')
        tail=send([(0,pads,1)]*9)
        assert all(not v&1 for v in tail[4:]),'MISO release'
        assert send([(84,192+pads,1)])[0]>>16&255==command,(mode,i,'MOSI',command)
    write_vcd(dest,'cs'+str(mode),'SCLK MOSI MISO CS',trace)
    return tests


def target(c,dest,rate=400000,reject=False,half=None):
    rng=random.Random(9731+rate)
    c.send(i2c_target(reject_high=reject))
    start(c,6)
    trace=[]
    last=0
    def drive(data,clock,count):
        # Update feedback immediately on transitions. A stable stretch of samples
        # is batched only after the pending pin retirement has completed.
        nonlocal last
        levels=[]
        for n in ([1]*min(count,7)+([count-7] if count>7 else [])):
            v=4*clock+2*int(data and not last&1)
            y=c.run([(0,v,n)])[0]
            assert not (y>>24&1 or y&1 and y&256)
            val=int(data and not y&1)
            trace.append(((clock,val),n))
            levels.append(val)
            last=y
        return levels
    records=[]
    drive(1,1,30)
    for i in range(12):
        scale=[.5,.75,1,1.25][i%4]
        h=half or round(30_000_000/(rate*scale))
        def width():
            return h if half else h+rng.randint(-h//6,h//6)
        data=[rng.randrange(256) for _ in range(1+i%8)]
        if reject:
            data=[x&127 for x in data]
            if i%3==1:data[-1]|=128
        addr=0xb6 if i not in (4,9) else (0xb4 if i==4 else 0xb7)
        drive(0,1,width())
        prev=0
        accepted=[]
        words=[]
        def pulse(bit,ack=False,pause=False):
            nonlocal prev
            drive(prev,0,4)
            before=drive(bit,0,width()-4+(1831 if pause and not half else 0))
            values=drive(bit,1,width())
            prev=bit
            assert before[-1]==values[0],"SDA setup"
            assert len(set(values))==1,(i,values)
            if not ack:assert values[0]==bit
            return not values[0]
        for j,byte in enumerate([addr]+data):
            for k,bit in enumerate(msb(byte)):
                pulse(bit,pause=k==4 and j==1)
            ack=pulse(1,True)
            expected=(addr==0xb6 and (not j or not reject or byte<128))
            assert ack==expected,(i,j,byte,ack,expected)
            words.append([byte,int(ack)])
            if not ack:break
            if j:accepted.append(byte)
        drive(1,0,4)
        drive(0,0,width()-4)
        drive(0,1,width())
        drive(1,1,width())
        for byte in accepted:
            assert c.run([(96,198,1)])[0]>>16&4
            assert pop(c,0,6)==byte
            trace.append(((1,1),2))
        assert not c.run([(96,198,1)])[0]>>16&20
        trace.append(((1,1),1))
        records.append(words)
    write_vcd(dest,'target'+str(rate)+str(int(reject)),'SCL SDA',trace)
    return records
