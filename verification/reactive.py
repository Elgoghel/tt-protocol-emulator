"""Pin-only reactive tables. Mode 1 SPI samples on the trailing edge."""
import json, random
from pathlib import Path
from compiler.runtime import configure, link, packet
from sim.test_slice5_ltimed import load
from sim.fastpins import Chip
from model.transducer_sim import pack_word

D=Path('build/judge')
D.mkdir(exist_ok=True,parents=True)


def rule(table,q,event,n,pin=0,dt=0,mask=0,x=None):
    for b in ([0,1] if x is None else [x]):
        key=16*q+8*b+event
        assert key not in table
        table[key]=pack_word(n,pin_cmd=pin,timer_reload=dt,event_mask=mask)


def serial():
    u,clock,spi={},{},{}
    # Start on RX falling, validate halfway through, then regenerate 8N1.
    rule(u,0,3,1,dt=30,mask=1,x=0)
    rule(u,0,2,0,mask=2,x=1)
    rule(u,1,5,2,1,60,1,0)
    rule(u,1,5,0,2,0,2,1)
    for j in range(8):
        for b in range(2):
            rule(u,j+2,5,j+3,1+b,60,1,b)
    rule(u,10,5,0,2,0,2)
    rule(clock,0,2,0,mask=2,x=1)
    rule(clock,0,3,0,mask=2,x=0)
    # Both SCLK edges emit tokens. Capture MOSI on rising tokens only.
    # First byte returns zeros. Second returns 0xff for odd parity, else 0.
    for q in range(32):
        j,p=divmod(q,2)
        for b in range(2):
            if j==15:
                n,y=q,p
            else:
                n,y=2*(j+1)+(p^(b if j%2==0 else 0)),0
            rule(spi,q,7,n,1+y,mask=4,x=b)
    return u,clock,spi


def i2c(clock):
    # Each output independently compares all eight bits of 0x52/W.
    t={}
    rule(t,0,3,1,dt=75,mask=1,x=0)
    rule(t,0,2,0,mask=2,x=1)
    for j in range(8):
        good=0xa4>>(7-j)&1
        rule(t,1+j,5,2+j,dt=60 if j<7 else 22,mask=1,x=good)
        rule(t,1+j,5,31,4,x=1-good)
    rule(t,9,5,10,1,47 if clock else 87,1)
    if clock:
        rule(t,10,5,31,4)
    else:
        rule(t,10,5,11,4,37,1)
        # Register accepts exactly the unsigned seven-bit range.
        rule(t,11,5,12,0,442,1,0)
        rule(t,11,5,31,4,x=1)
        rule(t,12,5,13,1,60,1)
        rule(t,13,5,31,4)
    return t


def vcd(name,labels,rows):
    text=['$timescale 1 ps $end','$scope module pads $end']
    text += [f'$var wire 1 {chr(65+i)} {label} $end' for i,label in enumerate(labels)]
    text+=['$upscope $end','$enddefinitions $end']
    prev=None
    for k,row in enumerate(rows):
        if row!=prev:
            text.append('#'+str(round(k*1e6/60)))
            text.extend(str(x)+chr(65+i) for i,x in enumerate(row) if prev is None or prev[i]!=x)
        prev=row
    text.append('#'+str(round(len(rows)*1e6/60)))
    (D/(name+'.vcd')).write_bytes(('\n'.join(text)+'\n').encode())


def bus(c,addr,data):
    # Resolved open drain. A tick sees the previous pad drive and the
    # current external master. Nothing writes a host command during RUN.
    rows=[]
    last=0
    c.send(packet(0))
    c.run([(0,6,8)])
    c.run([(16,198,1)])
    def drive(sda,scl,n):
        nonlocal last
        # Sample block starts, shortening near ACK to resolve feedback.
        for _ in range(n):
            pads=(sda and not last&1)*2+(scl and not last&4)*4
            last=c.run([(0,pads,1)])[0]
            assert not ((last>>8)&last&5)
            rows.append((int(sda and not last&1),int(scl and not last&4),last&1,last>>2&1))
    drive(1,1,30)
    drive(0,1,30)
    def byte(v):
        for j in range(8):
            b=v>>(7-j)&1
            drive(b,0,30)
            drive(b,1,30)
        drive(1,0,30)
        stretch=0
        while rows[-1][3]:
            drive(1,1,1)
            stretch+=1
            assert stretch<100
        drive(1,1,30)
        return rows[-15][0]==0,stretch
    ack,delay=byte(addr)
    valid=addr==0xa4
    assert ack==valid and (delay>0)==valid,(addr,ack,delay)
    if ack:
        accepted,extra=byte(data)
        assert accepted==(data<128) and not extra,(data,accepted,delay)
    drive(0,0,30)
    drive(0,1,30)
    drive(1,1,60)
    return delay,rows


def parallel(c,u,s):
    rx=[1]*40+[x for b in [0]+[u>>i&1 for i in range(8)]+[1] for x in [b]*60]+[1]*80
    stream=[]
    for k,x in enumerate(rx):
        t=k-80
        active=0<=t<512
        clk=int(active and t%32<16)
        mosi=s>>(7-t//32)&1 if 0<=t<256 else 0
        stream.append((x,clk,mosi,int(not (-8<=t<520))))
    c.send(packet(0))
    c.run([(0,2,6)])
    c.run([(16,194,1)])
    out=c.run([(0,2*x+4*clk+mosi,1) for x,clk,mosi,_ in stream])
    return [(x,v>>13&1,clk,mosi,v>>12&1,cs) for (x,clk,mosi,cs),v in zip(stream,out)]


def test(c,number=64):
    rng=random.Random(7114)
    u,clock,spi=serial()
    config=packet(0)+load(8,u,False)+load(2,clock,False)+load(4,spi,False)
    config+=configure(1,drive=False)+link(2,emit=True)+link(4,sources=2)
    c.send(config)
    pairs=[(rng.randrange(256),rng.randrange(256)) for _ in range(number)]
    cases=[]
    for uart,sync in [(1,0),(0,1),(1,1)]:
        c.send(packet(0)+configure(8,mask=2*uart,source=1,idle=1)+
               configure(2,mask=2*sync,idle=0,drive=False,source=2)+
               configure(4,mask=4*sync,idle=0,source=0))
        runs=[]
        for a,b in pairs:
            rows=parallel(c,a,b)
            if uart:
                value=[rows[104+60*j][1] for j in range(10)]
                assert value==[0]+[a>>j&1 for j in range(8)]+[1],(a,value)
            if sync:
                value=[rows[96+32*j][4] for j in range(16)]
                assert value==[0]*8+[b.bit_count()%2]*8,(b,value)
            runs.append(rows)
        cases.append(runs)
    for x,y,z in zip(*cases):
        assert all(a[1]==d[1] and b[4]==d[4] for a,b,d in zip(x,y,z))
    vcd('duplex',['RX','TX','SCLK','MOSI','MISO','CS_fixture'],sum(cases[2][:8],[]))
    print('UART SPI concurrent',number,'PASS',flush=True)
    c.send(packet(0)+configure(4,drive=False)+configure(8,drive=False)+
           configure(1,mask=2,source=1,idle=None)+configure(2,mask=2,source=1,idle=None)+
           link(2)+load(1,i2c(False),False)+load(2,i2c(True),False))
    records=[]
    combined=[]
    for i in range(number):
        addr=rng.choice([k for k in range(0x10,0xf0) if k!=164]) if i%3==0 else 164
        data=rng.randrange(128)+128*(i%3==2)
        delay,rows=bus(c,addr,data)
        if i<6:combined+=rows
        records.append([addr,data,delay])
    vcd('stretch',['SDA','SCL','sink_SDA','sink_SCL'],combined)
    print('I2C PASS',len(records),'stretch',sorted(set(r[2] for r in records)))
    (D/'reactive.json').write_bytes((json.dumps(dict(pairs=pairs,i2c=records,
        tables=[u,clock,spi,i2c(False),i2c(True)]),indent=2)+'\n').encode())


if __name__=='__main__':
    c=Chip('build/routed.v')
    try:test(c)
    finally:c.close()
