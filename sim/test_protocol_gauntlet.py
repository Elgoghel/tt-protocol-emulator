"""One continuously running DUT. No recompilation between programs."""
from random import Random
import sys,zlib,json
from pathlib import Path
from compiler.protocols import wires as w
from verification.decoders import analyze as a
from sim.fastpins import Chip


def check(net=None,n=16,shared=None):
    chip=shared or Chip(net)
    d=w.Wire(chip)
    r=Random(16161)
    metrics={}
    captures={}
    def capture(name, wave):
        captures.setdefault(name,wave)
        return wave
    def log(name,count,lanes,rate,cam='0'):
        old=metrics.get(name,[0,0])
        metrics[name]=[1+old[0],count+old[1],lanes,rate,cam]
    def raw(wave,lanes=1):
        d.start(lanes)
        return d.tx(wave)
    def clock(bits,dt):
        return [(x+clk,dt) for x in bits for clk in (0,2)]
    try:
        for i in range(n):
            b=r.randrange(256)
            data=r.randbytes(3)
            t=[60,120,520][i%3]
            uart=raw(w.serial(data,t))
            assert a.uart(capture('UART 8N1',uart),t)==data
            broken=raw(w.serial([b],t)[:-1]+[(0,t)])
            try: a.uart(broken,t)
            except AssertionError: pass
            else: raise AssertionError('missed stop error')
            log('UART 8N1',3,1,1000000)
            # RX feedback x^5+x^4 puts running parity in the high bit.
            odd=i%2
            wire=raw(w.serial([b],60,odd))
            assert a.uart(capture('UART parity',wire),60,odd)==bytes([b])
            for fault in (0,1):
                seq=[x for x,_ in wire[1:-1]]
                seq[-1]^=fault
                d.start(mode=192,poly=16)
                chip.run([(0,seq[0],1),(0,seq[1],1)]+[(16,x,1) for x in seq[2:]+[0,0]])
                assert w.read(chip,0,29)>>4==odd^fault
            log('UART parity',1,1,1000000)
            for mode in (0,3):
                m,s=r.randrange(256),r.randrange(256)
                first=8+(2 if mode else 0)
                seq=[(first,1)]+clock([x+y*4 for x,y in zip(w.bits(m,8,True),w.bits(s,8,True))],1)+[(first,1)]
                d.start(4,cam=[v&1 for v,_ in seq])
                assert a.spi(capture(f'SPI {mode}',d.tx(seq)),mode)==(m,s)
                log(f'SPI {mode}',2,4,30000000,'2/0/0/0')
            addr=r.randrange(8,120)
            stretch=r.randrange(7,30)
            holds=iter(([False]*stretch+[True])*2)
            cap=d.stretched(addr,b,odd,lambda j: j!=4 or next(holds))
            assert a.i2c(capture('I2C',cap))==(addr,b,odd,120*stretch)
            log('I2C',2,4,100000,'2 each')
            frame=bytes([0x33])+r.randbytes(7)
            _,crc=d.encode(w.octets(frame[1:]),40,140)
            assert a.one(capture('1-Wire',d.drain(w.onewire(frame+bytes([crc])),2)))==frame
            log('1-Wire',8,2,14285,'2 each')
            ident=r.randrange(2048)
            payload=bytes([0,255])+r.randbytes(6)
            assert a.can(w.can(d,ident,payload))==(ident,payload)
            log('CAN',8,2,1000000)
            for token,v in [(True,ident),(False,payload)]:
                assert a.usb(w.usb(d,v,token))==v
                log('USB LS',2 if token else 8,2,1500000)
            packet=r.randbytes(12)+bytes([8,0])+r.randbytes(46)
            seq=w.octets(bytes([85]*7+[213])+packet+zlib.crc32(packet).to_bytes(4,'little'))
            d.start(mode=130)
            eth=d.tx([(1-x,1) for x in seq for _ in range(2)])
            # At line rate, gate the advance to once every three clocks.
            d.start(mode=130)
            tx=chip.run([v for x in seq for _ in range(2) for v in [(17-x,0,1),(0,0,2)]])
            cap=[(x>>8&1,3) for x in tx[::2]]
            assert all(x&256==y&256 and not y>>24&1 for x,y in zip(tx[::2],tx[1::2]))
            assert a.ethernet(capture('10BASE-T',cap))==packet and [x for x,_ in cap]==[x for x,_ in eth]
            d.start(mode=130)
            rx=chip.run([v for x,_ in cap for v in [(0,x,2),(16,x,1)]])
            assert [(x>>16&1)^1 for x in rx[1::2] if x&0x100000]==seq
            assert w.read(chip,0,31)&1==0
            log('10BASE-T',60,1,10000000)
            led=[v for x in data for bit in w.bits(x,8,True) for t1 in [42 if bit else 21] for v in [(1,t1),(0,75-t1)]]
            assert a.leds(capture('WS2812B',raw(led+[(0,18000)])))==data
            log('WS2812B',3,1,800000)
            ps=[]
            for x,_ in w.serial([b],1,1):
                base=15 if x else (11 if odd else 14)
                ps.extend([(base,2000),(base-8,2000)])
            assert a.ps2(capture('PS/2',d.drain(ps)))==bytes([b])
            log('PS/2',1,4,15000,'2 each')
            slots=bytes([0])+r.randbytes(512 if i==0 else 8)
            cap=raw([(0,6000),(1,720)]+w.serial(slots,240,stop=2))
            assert cap[:2]==[(0,6000),(1,720)] and a.uart(capture('DMX512',cap)[2:],240,stop=2)==slots
            log('DMX512',len(slots),1,250000)
            msg=bytes([144+i%16,r.randrange(128),r.randrange(1,128)])
            decoded=a.uart(capture('MIDI',raw(w.serial(msg,1920))),1920)
            assert decoded==msg and decoded[0]>>4==9 and max(decoded[1:])<128
            log('MIDI',3,1,31250)
            pair=r.getrandbits(16),r.getrandbits(16)
            seq=w.bits(pair[0],16,True)+w.bits(pair[1],16,True)
            assert a.audio(capture('I2S',raw(clock([x+4*int(15<=j<31) for j,x in enumerate(seq)],10),3)))==pair
            log('I2S',4,3,3000000)
            td,rd=r.getrandbits(32),r.getrandbits(32)
            taps=[4]*5+[0,4,0,0]+[x+8*y+4*int(j==31) for j,(x,y) in enumerate(zip(w.bits(td,32),w.bits(rd,32)))]+[4,0]
            assert a.tap(capture('JTAG',raw(clock(taps,2),4)))==(td,rd)
            log('JTAG',8,4,15000000)
            if i%4==0:
                assert a.nec(capture('NEC',raw(w.nec(addr,b))))==(addr,b)
                log('NEC',4,1,888)
            print('iteration',i+1,'clocks',chip.cycles,flush=True)
        assert len(metrics)==16
        Path('build/host-'+(Path(net).stem if net else 'rtl')+'.json').write_text(
            json.dumps({k:dict(capture=v,results=metrics[k]) for k,v in captures.items()}))
        for key,(frames,size,lanes,rate,cam) in metrics.items():
            print(f'| {key} | {lanes} | 0 | {cam} | {frames} | {size} | {rate} | PASS |')
        return metrics,captures
    finally:
        if shared is None: chip.close()


def test_protocol_gauntlet_native(native_rtl):
    assert len(check()[0])==16


if __name__=='__main__':
    check(*sys.argv[1:])
