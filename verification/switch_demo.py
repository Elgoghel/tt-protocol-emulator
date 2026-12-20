"""Drive the frozen pin RPC. Only the peer's external port is accessible here."""
from pathlib import Path
import json, random
from compiler.lstar_learner import Learner
from compiler.ltimed_xray import image,access
from compiler.wmethod import suite
from compiler.runtime import configure,packet
from compiler.slice6 import csr
from compiler.protocols.wires import read
from model.transducer_sim import pack_word
from sim.fastpins import Chip
from sim.test_slice5_ltimed import load
from sim.test_slice6_deep_xray import Setup,Failure
from sim.threshold_switch import Switch
from decompiler import recover

D=Path('build/judge')
D.mkdir(exist_ok=True,parents=True)


class Harness(Setup):
    def __init__(self,c):
        super().__init__(c,Switch())
        self.models=[]
        self.probes={}
        self.mirror=load(8,{10:pack_word(0,pin_cmd=2,event_mask=2),
                            3:pack_word(0,pin_cmd=1,event_mask=2)},False)
        c.send(packet(0)+self.mirror+configure(2,drive=False))

    def wire(self,s,fault=False):
        # First pass observes lane 0. Its stimulus is independent of the reply.
        # Replay with the target attached and require identical launch pins.
        self.peer.reset(fault)
        self.used.add(s)
        self.c.send(packet(0)+configure(2,drive=False)+configure(8,drive=False))
        self.launch(s)
        pins=self.c.run([(0,0,self.t)]*len(s))
        assert all(x&1 for x in pins)
        tx=''.join(str(x>>8&1) for x in pins)
        assert tx==s
        return [self.peer.transfer(int(x)) for x in tx]

    def mq(self,s):
        observed=self.wire(s)
        # Return via UIO1, synchronized and mirrored by lane 3 to UIO5.
        self.c.send(packet(0)+configure(8,mask=2,source=1,idle=0))
        self.launch(s)
        rows=[]
        for x,(delay,y) in zip(s,observed):
            rows.extend([(0,int(x),delay),(0,int(x)+2*y,self.t-delay-1),(0,int(x)+2*y,1)])
        got=self.c.run(rows)
        assert all(v&32 and (v>>8&1)==int(x) for v,x in zip(got[2::3],s))
        value=''.join(str(v>>13&1) for v in got[2::3])
        assert value==''.join(str(y) for _,y in observed),(s,observed,value)
        self.probes[s]=observed[-1][0]
        return value

    def compare(self,s,shadow,defect=False,record=False):
        obs=self.wire(s,defect)
        c=self.c
        c.send(packet(0)+configure(2,mask=4,idle=0,oracle=shadow,split=True))
        if record:
            c.send(csr(3,16,64)+csr(3,34,1))
        self.launch(s)
        rows=[]
        for i,(delay,y) in enumerate(obs):
            p=int(s[i])+2*(int(s[i-1]) if i else 0)
            rows += [(0,p+(32*y if shadow and k>=delay else 0),1) for k in range(4)]
            rows.append((0,p+(32*y if shadow else 0),self.t-4))
        # Single pin batch. No host transaction until after the recorder freezes.
        out=c.run(rows+([(0,0,100)] if record else []))
        for i,(_,y) in enumerate(obs):
            ret=out[5*i+3]
            if shadow and ret&(64<<16):
                assert not ret&4
                raw=c.send([(1,j) for j in (130,146,162,178)])
                w=sum((v>>16&255)<<8*k for k,v in enumerate(raw))
                f=Failure(s[:i+1],w,self.t)
                if record:
                    assert i==len(s)-1
                    self.dump(rows,w)
                    (D/'trace.csv').write_bytes(Path('build/trace-switch.csv').read_text().encode())
                return f
            assert ret>>8&1==int(s[i])
            if not shadow:
                assert ret&4 and ret>>10&1==y
            else:
                assert not ret&4
        return None

    def eq(self,m):
        self.models.append(m)
        self.program(m,True)
        rng=random.Random(207)
        tests=[format(rng.getrandbits(27),'027b') for _ in range(96)]
        for s in tests+sorted(suite(m)):
            self.trials+=1
            failure=self.compare(s,True)
            if failure:return failure
        assert self.coverage()==(1<<len(m))-1


def run(c):
    a=Harness(c)
    learner=Learner(a.mq,a.eq)
    m=learner.learn()
    print('learned',len(m),learner.queries,learner.rounds,a.trials,learner.history,flush=True)
    a.learned=m
    windows=[]
    for q,prefix in sorted(access(m).items()):
        for bit in '01':
            key=prefix+bit
            a.mq(key)
            windows.append({'valid_to_last_sample_ps':[round(a.probes[key]*1e6/60),round((a.t-1)*1e6/60)]})
    old=recover.ROOT
    recover.ROOT=D
    module,cert=recover.emit('switch',dict(machine=m,period=a.t,windows=windows))
    recover.ROOT=old
    sdc=D/(module+'.sdc')
    sdc.write_bytes(('# Symbol model at 60 MHz / 16. Fixture response-valid envelope.\n'
        '# Assume the launched symbol is stable throughout the reply-valid interval.\n'
        '# Input budget in ns, not measured pad setup/hold or a physical device spec.\n'
        +'create_clock'+sdc.read_text().split('create_clock')[1]).encode())
    a.program(m,False)
    rng=random.Random(89162)
    held=[]
    while len(held)<2000:
        s=format(rng.getrandbits(31),'031b')
        if s in a.used:continue
        assert a.compare(s,False) is None
        held.append(s)
    assert a.coverage()==(1<<len(m))-1
    bug='0'*31+'1011'+'011'+'10'+'1'
    a.program(m,True)
    assert a.compare(bug,True) is None
    f=a.compare(bug,True,True,True)
    assert f.prefix(m)==bug
    result=dict(period=a.t,mq=learner.queries,eq=learner.rounds,trials=a.trials,
                states=len(m),models=a.models,history=learner.history,holdouts=held,
                trigger=f.witness>>16,witness=f'{f.witness:08x}',defect_word=bug,
                sram=image(m),probes=a.probes)
    (D/'switch.json').write_bytes((json.dumps(result,indent=2)+'\n').encode())
    print('2000 transactions PASS',result['trigger'],result['witness'])


if __name__=='__main__':
    chip=Chip('build/routed.v')
    try:run(chip)
    finally:chip.close()
