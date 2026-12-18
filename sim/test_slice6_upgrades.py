"""Full-chip, external pins only. Same fixture runs on gate netlists."""
from random import Random
from pathlib import Path
from compiler.runtime import packet,configure,eq,hot_word,link
from compiler.slice6 import csr,codec_config,prefix_config
from model.slice6 import Burst,Recorder,Codec,Transition,advance
from model.transducer_sim import pack_word
from sim.test_4lane_concurrent import Pins
from sim.bench import ROOT,bench


def check_register(p,lane,index,value,mask=255):
    p.tick(220+lane,193)
    p.tick(index,129,mask<<16,(value&255)<<16)


def register32(p,lane,index,value):
    for i in range(4):
        check_register(p,lane,index+i,value>>(8*i))


def independent(bits,poly,init,width,reflected):
    def mirror(x):
        return int(format(x,f'0{width}b')[::-1],2)
    if reflected:
        poly,init=mirror(poly),mirror(init)
    for x in bits:
        init=(init*2)^(x<<width)
        if init>=1<<width:
            init^=(1<<width)|poly
    return mirror(init) if reflected else init


def streams(p,rng,n):
    total=0
    for j,(width,poly,init,ref) in enumerate([(5,0x14,31,1),(8,0x8c,0,1),
        (15,0x4599,0,0),(16,0x1021,65535,0),(16,0xa001,65535,1)]):
        for codec in range(5):
            flags=codec if codec<4 else 7
            mode=128|(ref<<5)|(min(j,3)<<3)|flags
            p.send(packet(0)+configure(1,source=0)+codec_config(0,mode,poly,init))
            src=[1]*20+[0]*20+[rng.randrange(2) for _ in range(n)]
            enc=Codec(mode,poly,init)
            bits=[]
            tx=[]
            a=0
            for k in range(n):
                x=src[a]
                y,_,_,ready=enc.step(x,1)
                tx.append(x)
                bits.append(y)
                a+=ready
            assert enc.crc==independent(src[:a],poly,init,width,ref)
            wire=bits+[1,1]
            p.tick(0,wire[0])
            p.tick(16,192|wire[1])
            gold=Codec(mode,poly,init)
            recovered=[]
            for k,x in enumerate(tx):
                y,d,v,_=gold.step(x,wire[k])
                if v:
                    recovered.append(d)
                p.tick(16+x,wire[k+2],0x110101,(int(v)*16+d)<<16|y<<8|1)
            assert recovered==src[:len(recovered)] and len(recovered)>=a-1
            check_register(p,0,29,gold.crc)
            check_register(p,0,30,gold.crc>>8)
            check_register(p,0,31,0,1)
            total+=n
    return total


def deep(p,rng,count,length,post=64):
    p.send(packet(0)+configure(1,mask=4,idle=0)+configure(2,mask=4,oracle=True,split=True)+
           configure(12,drive=False)+link(3,fast=True)+eq(1,60000))
    for b in (0,1):
        p.send(hot_word(3,b,7+b*8,pack_word(0,pin_cmd=1+b,event_mask=4)))
    p.send(csr(0,16,post&255)+csr(0,17,post>>8)+csr(3,34,1))
    for r in range(count):
        header=rng.getrandbits(24)
        prefix=tuple(map(int,format(header,'024b')))+tuple(rng.randrange(2) for _ in range(r%41))
        seed=rng.randrange(1,2**32)
        f=Burst(seed,prefix,60000)
        rec=Recorder(post)
        fault=length-post-36
        p.send(packet(0)+prefix_config(prefix,seed)+packet(1))
        y=0
        for k in range(length):
            observed=y^(k==fault)
            rec.step(k,observed<<5,0,2 if k==fault else 0,0)
            if k==fault+post:
                assert rec.ptr==k%512 and rec.left!=0
            if k==fault+post+1:
                assert rec.left==0 and rec.ptr==k%512
            bit=f.step(k==fault)
            if bit is not None:
                y=bit
            p.tick(0,observed<<5,0x1115,(int(f.halted)<<12)|(y<<8)|17)
        assert f.steps==fault-len(prefix)
        check_register(p,0,9,len(prefix))
        check_register(p,0,8,128+len(prefix))
        register32(p,0,12,seed)
        p.read(224,f.steps)
        p.read(225,f.steps>>8)
        for i in range(4):
            w=(fault<<16)|(7<<8)|(y<<7)|((1-y)<<6)
            p.read(0x82+16*i,w>>(8*i))
        register32(p,1,24,1)
        check_register(p,3,10,rec.ptr)
        check_register(p,3,11,6+(rec.ptr>>8))
        if r<4:
            for i in range(512):
                addr=(rec.ptr+i)%512
                p.send(csr(3,18,addr&255)+csr(3,19,addr>>8))
                p.tick()
                register32(p,3,20,rec.ram[addr])
    return count*length


def sweep(p):
    p.send(packet(0)+csr(3,34,0)+eq(1,0,enable=False)+configure(1,mask=1)+
           configure(2,drive=False)+csr(0,40,1)+csr(0,33,32))
    for s in (0,1):
        p.send(hot_word(1,s,s*16+13,pack_word(1-s,dtc_tap=10+s,event_mask=1)))
    p.send(packet(1))
    g=Transition()
    for v in range(256):
        p.send(csr(0,32,v))
        p.tick(0,1)
        g.retire(0,10,0,v)
        check_register(p,0,28,g.fine)
        p.tick(0,1)
        g.retire(1,11,0,v)
        check_register(p,0,28,g.fine)
        p.tick(0,1)
    register32(p,0,24,3)


def maximal():
    def jump(x,k):
        cols=[advance(1<<i) for i in range(32)]
        def apply(v):
            result=0
            for i,b in enumerate(cols):
                if v>>i&1:
                    result^=b
            return result
        while k:
            if k&1:
                x=apply(x)
            cols=[apply(b) for b in cols]
            k>>=1
        return x
    m=2**32-1
    assert jump(1,m)==1 and all(jump(1,m//j)!=1 for j in (3,5,17,257,65537))


def vectors(path,short=False):
    rng=Random(6006)
    with path.open('w') as f:
        p=Pins(f)
        a=streams(p,rng,80 if short else 5120)
        p.send(packet(0)+csr(0,35,0))
        b=deep(p,rng,1 if short else 128,1024)
        sweep(p)
    print(f'codec clocks={a} prefix clocks={b} total={a+b} all 256 offsets, recorder post=64',flush=True)


def run(d,net=None,short=False):
    d.mkdir(exist_ok=True,parents=True)
    maximal()
    vectors(d/'pins.hex',short)
    bench(d,'tb_pins',net)


def test_distinguish():
    from compiler.wmethod import suite
    machine=tuple(((0,0),((q+1)%10,int(q==9))) for q in range(10))
    words=list(suite(machine,coverage=511))
    assert words[0].startswith('1'*9) and len(set(words))==len(words)
    for a in range(10):
        for b in range(2):
            assert any(w.startswith('1'*a+str(b)) for w in words)


def test_trace_boundaries(tmp_path):
    with (tmp_path/'pins.hex').open('w') as f:
        p=Pins(f)
        for post in (0,1,511):
            deep(p,Random(606),1,1152,post)
    bench(tmp_path,'tb_pins',None)


def test_upgrades(tmp_path):
    run(tmp_path)


if __name__=='__main__':
    import sys
    run(ROOT/'build/upgrades',Path(sys.argv[1]).resolve() if len(sys.argv)>1 else None)
