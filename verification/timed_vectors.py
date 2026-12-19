"""Record complete stimulus and defined outputs for a timed DUT replay."""
from pathlib import Path
from sim.test_slice6_deep_xray import Setup, Device, Learner
from sim.fastpins import Chip
from compiler.protocols.bursts import programs, compile_burst
from compiler.runtime import packet
from verification.decoders.analyze import uart


class Record(Chip):
    def __init__(self, destination):
        super().__init__()
        self.f = destination.open('w')
        self.phase=0

    def run(self, rows):
        wire = [(ui,p,1) for ui,p,t in rows for _ in range(t)]
        outputs=[]
        for start in range(0,len(wire),256):
            outputs.extend(super().run(wire[start:start+256]))
        for (ui,p,_),out in zip(wire,outputs):
            # Ignore only floating pad data. OE, driven data and all status bits count.
            mask=0xff00ff | ((out & 255)<<8)
            print(f'{ui:02x} {p:02x} {mask:06x} {out&mask:06x} {self.phase}',file=self.f)
        ends=[]
        i=0
        for _,_,t in rows:
            ends.append(outputs[i])
            i+=t
        return ends


def record(destination):
    c=Record(destination)
    try:
        data=bytes.fromhex('00ffa55a915ea380')
        name,n,wave,_=next(programs(data))
        _,setup=compile_burst(name,n,wave)
        c.send(setup)
        seq=c.run([(0,0,2)]+[(0,0,t) for _,t in wave]+[(0,0,1)])
        assert uart([(v>>8&1,t) for v,(_,t) in zip(seq[1:-1],wave)],60)==data
        print('Autonomous UART 8N1',data.hex(),'clocks',c.cycles)
        c.phase=1
        from compiler.slice6 import csr
        c.send(packet(0)+csr(0,41,0))
        a=Setup(c,Device('E'))
        learner=Learner(a.mq,a.eq)
        h=learner.learn()
        assert len(h)==5 and learner.history
        print('E states',len(h),'MQ',learner.queries,'EQ',learner.rounds,'witnesses',learner.history)
        assert c.cycles==19389
        c.phase=2
        from compiler.runtime import eq,configure
        from sim.test_bursts import decode
        from sim.test_protocol_gauntlet_35 import live
        from compiler.protocols.fields import ms
        from compiler.protocols.wires import unpack,bits,octets
        c.send(packet(0)+eq(1,0,enable=False)+csr(0,8,0)+csr(3,34,0)+configure(15))
        name,n,wave,_=list(programs(data))[1]
        assert name=='SPI 0'
        _,setup=compile_burst(name,n,wave)
        c.send(setup)
        out=c.run([(0,4,2)]+[(0,4|(v>>1&2),t) for v,t in wave]+[(0,4,1)])
        decode(name,[(unpack(x>>8),t) for x,(_,t) in zip(out[1:-1],wave)],data,0)
        print('Autonomous SPI',c.cycles)
        c.phase=3
        caps=[]
        for byte in [0x22,0x67]:
            caps.append(live(c,[0]+ms(0x215,11)+[0]*3+ms(1,4)+ms(byte),False))
        assert caps[0]!=caps[1]
        print('Local CAN fields',c.cycles)
        c.phase=4
        live(c,bits(0x523,11),True)
        live(c,octets(b'\xff\x01'),True)
        print('USB fields',c.cycles)
        print('total clocks',c.cycles)
    finally:
        c.f.close()
        c.close()


if __name__=='__main__':
    record(Path('build/timed6c.hex'))
