"""Independent edge driver. Each row ends at an observation tick at 60 MHz."""
from pathlib import Path
import random
from sim.fastpins import Chip
from sim.bench import bench
from compiler.protocols.stride import spi_target,i2c_target
from compiler.runtime import packet


class Driver:
    def __init__(self):
        self.rows=[]

    def step(self,pins,n=1,mask=0,want=0,ui=0):
        self.rows.append((ui,pins,n,mask,want))

    def host(self,cmds,base=0):
        for q,x in cmds:
            self.step(128+q*64+base,ui=x)

    def pop(self,values,idle):
        for b in values:
            self.step(192+idle,1,0xff0000,b<<16,0x51)

    def run(self,chip,fd=None):
        steps=[]
        last=[]
        for ui,p,n,m,w in self.rows:
            if n>1:steps.append((ui,p,n-1))
            last.append(len(steps))
            steps.append((ui,p,1))
        raw=chip.run(steps)
        out=[raw[j] for j in last]
        for j,((ui,p,n,m,w),v) in enumerate(zip(self.rows,out)):
            if m and v&m!=w:
                raise AssertionError((j,hex(v),hex(m),hex(w),self.rows[max(j-4,0):j+1]))
            if fd:
                for _ in range(n-1):
                    fd.write(f"{ui:x} {p:x} 0 0\n")
                fd.write(f"{ui:x} {p:x} {m:x} {w:x}\n")
        self.rows.clear()


def spi(d,mode,rng,cut,nbytes=3):
    idle,phase=divmod(mode,2)
    high=8+4*idle
    tx=rng.randbytes(nbytes)
    rx=rng.randbytes(nbytes)
    d.host(spi_target(mode),high)
    d.host(packet(1),high)
    for v in tx:d.host(packet(4,1,bytes([v])),high)
    d.step(high,4,1,0)
    if cut is not None:
        d.step(4*idle,4)
        for i in range(cut):
            d.step(4*(idle^((i+1)&1))+2*rng.randrange(2),3)
        d.step(high,4,1,0)
    d.step(4*idle+(0 if phase else 2*(rx[0]>>7)),4)
    bits=[(b>>i)&1 for b in rx for i in reversed(range(8))]+[0]
    for j,bv in enumerate(tx):
        for i in reversed(range(8)):
            pos=8*j+7-i
            expected=1+256*(bv>>i&1)
            for edge in range(2):
                if edge==phase:
                    ui,p,n,_,_=d.rows[-1]
                    d.rows[-1]=(ui,p,n,257,expected)
                b=bits[pos+int(not phase and edge==1)]
                d.step(4*(idle^1^edge)+2*b,3)
    d.step(high,5,1,0)
    d.pop(rx,high)
    return rx,tx


def bus(d,rng,address,ratio,count,*,bad=False):
    # A low output is tied back to the sensed input on UIO1.
    def half():return round(30/ratio)+rng.randrange(-2,3)+(37 if rng.randrange(13)==0 else 0)
    def slot(bit,driven=False):
        n=half()
        d.step(2,6)
        d.step(2*bit,n-6,257 if driven else 1,int(driven and not bit))
        d.step(4+2*bit,half(),257 if driven else 1,int(driven and not bit))
    def start():
        d.step(6,half())
        d.step(4,half())
    def repeat():
        d.step(0,7)
        d.step(2,half())
        start()
    def stop():
        d.step(0,half())
        d.step(4,half())
        d.step(6,half())
    def byte(v,ack=True):
        for i in reversed(range(8)):slot(v>>i&1)
        slot(int(not ack),True)
    d.host(i2c_target(address,True),6)
    d.host(packet(1),6)
    tx=rng.randbytes(count)
    rx=bytes(rng.randrange(128) for _ in range(count))
    for x in tx:d.host(packet(4,1,bytes([x])),6)
    start()
    byte((address^1)<<1,False)
    stop()
    start()
    byte(address<<1)
    for x in rx:byte(x)
    if bad:byte(0xff,False)
    repeat()
    byte(address<<1|1)
    for j,x in enumerate(tx):
        for k in reversed(range(8)):slot(x>>k&1,True)
        slot(int(j==len(tx)-1))
    stop()
    d.pop(rx,6)
    d.step(198,1,4<<16,0,0x60) # no unacknowledged byte in FIFO
    return rx,tx


def exercise(chip,n=128,fd=None):
    rng=random.Random(0x52beef)
    d=Driver()
    for mode in range(4):
        for cut in [None,*range(15)]:
            spi(d,mode,rng,cut)
            d.run(chip,fd)
    print("SPI modes 0-3, 3 clocks per half, 64 sessions PASS",flush=True)
    for addr in range(n):
        bus(d,rng,addr,[.50,1,1.25][addr%3],1+addr%4,bad=addr%2==0)
        d.run(chip,fd)
    print("I2C write/restart/read PASS",n,flush=True)


def test_direct_edges(native_rtl,tmp_path):
    c=Chip()
    try:
        with (tmp_path/'pins.hex').open('w') as f:
            exercise(c,128,f)
    finally:c.close()
    bench(tmp_path,'tb_pins')


if __name__=="__main__":
    import sys
    c=Chip(sys.argv[1] if len(sys.argv)>1 else None)
    try:exercise(c)
    finally:c.close()


def uart_trials(c):
    from compiler.protocols.stride import uart_pair
    from sim.lane_bus import frame,pop
    for rate in (4800,9600,19200,38400,57600,115200,1000000):
        period=round(60_000_000/rate)
        c.send(uart_pair(rate))
        c.run([(0,2,6),(16,194,1),(0,2,period)])
        c.run([(0,0,2),(0,2,period*2)])
        assert not c.run([(0,2,1)])[0]>>16&56
        for j in range(10):
            tx,rx=0xa5^j,0x53+j
            c.run([(65,194,1),(tx,130,1),(0,2,5)])
            got=c.run([(0,x*2,period) for x in frame(rx)])
            assert [v>>8&1 for v in got]==frame(tx) and all(not v>>24&1 for v in got)
            assert pop(c,1,2)==rx
            c.run([(0,2,period)])
        for delta in (-.02,.02):
            c.run([(0,x*2,round(period*(1+delta))) for x in frame(0x5a)]+[(0,2,period)])
            assert pop(c,1,2)==0x5a
        for j in range(9):
            c.run([(0,x*2,period) for x in frame(j)]+[(0,2,period)])
        assert c.run([(96,194,1)])[0]>>16&32
        assert [pop(c,1,2) for _ in range(8)]==list(range(8))
        print("compact UART",rate,"glitch, +/-2%, overflow PASS",flush=True)


def test_compact_uart(native_rtl):
    c=Chip()
    try:uart_trials(c)
    finally:c.close()

def test_compact_ticks(native_rtl):
    from compiler.table_asm import StrideTable
    from compiler.runtime import compact_config, configure
    from model.transducer_sim import CompactEdges
    rng=random.Random(5317)
    t=StrideTable()
    for j,base in enumerate([511,260,132,16]):
        t.state(j,j,base)
    for j in range(4):
        for event in (2,3):
            for bit in (0,1):
                # Alias identical actions on unused selector bits.
                cmd=(bit if j else 0)+2*(event%2 if j>=2 else 0)
                t.rule(j,(j+1)%4,event,bit,pin=[1,2,4,5][cmd],op=1)
    hot=[511,260,134]
    c=Chip()
    try:
        d=Driver()
        d.host(packet(0)+configure(1,mask=2,msb=True,idle=None)+
               compact_config(0,t,initial=0,restart=0,clock=2,sample=1,
                              trigger=3,hold=True,hot=hot)+packet(1),8)
        d.step(8,6)
        ref=CompactEdges(t.entries,t.blocks[0],t.blocks[0],hot)
        for _ in range(400):
            for edge in range(rng.randrange(2,39)):
                pads=(1-edge%2)*4+2*rng.randrange(2)
                for _ in range(rng.randrange(3,6)):
                    d.step(pads,1,257,ref.tick(pads))
            for _ in range(5):
                d.step(8,1,257,ref.tick(8))
            d.pop(ref.rx,8)
            ref.rx.clear()
        d.run(c)
    finally:c.close()


class Replay(Chip):
    def __init__(self,folder):
        super().__init__()
        self.fd=(folder/"repeat.hex").open("w")

    def run(self,rows):
        data=super().run(rows)
        for (ui,p,n),v in zip(rows,data):
            mask=0xffff if n==1 else (255^(v>>24))*257
            if p>=192 and ui>>4 in (5,6):
                mask |= 0xff0000
            self.fd.write(f"{ui:x} {p:x} {n} {mask:x} {v&mask:x}\n")
        return data

    def close(self):
        self.fd.close()
        super().close()


def test_stretch_uart_replay(native_rtl,tmp_path):
    from sim.stretch_bus import exercise as transfer
    for trial in range(7):
        c=Replay(tmp_path)
        try:
            if trial==6:
                uart_trials(c)
            else:
                transfer(c,tmp_path,bool(trial%2),(250000,400000,1250000)[trial//2],direct=True)
        finally:c.close()
        bench(tmp_path,"tb_repeat")


def test_disarm_and_push(native_rtl):
    from compiler.runtime import configure, compact_config
    from compiler.table_asm import StrideTable
    t=StrideTable()
    for j in range(3):
        t.state(j,0)
    t.rule(0,1,2,op=6,pin=2,mask=1)
    t.rule(1,2,5,pin=1,mask=0)
    c=Chip()
    try:
        d=Driver()
        d.host(packet(0)+configure(1,mask=2,msb=True,idle=None)+
               compact_config(0,t,initial=0,restart=0,clock=2,sample=1,
                              trigger=3,hold=True,stream=False)+packet(1),8)
        d.step(0,8)
        d.step(6,40,257,257)
        d.pop([1],6)
        d.run(c)
    finally:c.close()


def from_image(packets, idle, tx):
    """Decode the actual serialized lane-0 packets, independently of the assembler."""
    from model.transducer_sim import CompactEdges
    words, hot, registers = {}, {}, bytearray(8)
    for i,(cmd,value) in enumerate(packets):
        if not cmd:
            continue
        def payload(n):
            return int.from_bytes(bytes(v for q,v in packets[i+1:i+n+1]),"little")
        if value==0x21:
            cfg=payload(3)
        elif value==0x31:
            words[payload(2)]=payload(6)>>16
        elif value==0x71 and payload(2)&512:
            hot[payload(2)&511]=payload(6)>>16
        elif value==0xd8:
            registers[payload(1)-52]=payload(2)>>8
    assert all(words[k]==v for k,v in hot.items())
    d=int.from_bytes(registers,"little")
    start=(registers[2]+256*(registers[4]&1),registers[4]>>1&3)
    restart=(registers[3]+256*(registers[4]>>3&1),registers[4]>>4&3)
    return CompactEdges(words,start,restart,hot,tx,cfg=cfg,desc=d,idle=idle,
                        stream=bool(d&128),msb=bool(cfg&8192),bits=cfg>>8&31)


def test_pin_model(native_rtl):
    rng=random.Random(981)
    for j in range(10):
        d=Driver()
        if j<4:
            idle=8+4*(j//2)
            image=spi_target(j)
            rx,tx=spi(d,j,rng,13)
        else:
            idle=6
            image=i2c_target(j,True)
            rx,tx=bus(d,rng,j,1.25,4,bad=True)
        ref=from_image(image,idle,tx)
        c=Chip()
        try:
            i=next(i for i,row in enumerate(d.rows) if row[1]<128)
            c.run([(u,p,n) for u,p,n,_,_ in d.rows[:i]])
            rows=[(u,p,1) for u,p,n,_,_ in d.rows[i:] if p<128 for _ in range(n)]
            for k,((u,p,n),v) in enumerate(zip(rows,c.run(rows))):
                want=ref.tick(p)
                assert v&257==want,(j,k,p,ref.base,v&257,want)
            assert ref.rx==list(rx) and not ref.tx
        finally:c.close()
