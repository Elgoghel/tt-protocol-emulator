"""Pin RPC closed loop. CLI runs against an existing fastpins binary."""
import sys,random,json
from dataclasses import dataclass
from sim.fastpins import Chip,ROOT
from sim.deep_devices import Device
from sim.test_slice5_ltimed import load
from compiler.ltimed_xray import image,access
from compiler.lstar_learner import Learner
from compiler.wmethod import suite
from compiler.runtime import packet,configure,eq,link
from compiler.slice6 import csr,prefix_config
from compiler.protocols.wires import read
from model.slice6 import advance
from model.runtime import EqEngine
from model.tdc_physics_opt import Q
from model.subcycle import nominal
from model.monotone_timing_opt import Chain
from verification.decoders.analyze import crc


def extract(sniffs):
    candidates=None
    for s in sniffs:
        options={s[i:i+32] for i in range(len(s)-31) if crc(list(map(int,s[i:i+32])),8,7)==0}
        candidates=options if candidates is None else candidates&options
    return sorted(candidates)


@dataclass
class Failure:
    sequence:str
    witness:int
    gap:int

    def prefix(self,m):
        q=0
        for b in self.sequence[:-1]:
            q=m[q][int(b)][0]
        y=m[q][int(self.sequence[-1])][1]
        expected=((len(self.sequence)-1)*self.gap+3)<<16|q<<11|7<<8|y<<7|(1-y)<<6
        assert expected==self.witness,(self.sequence,hex(expected),hex(self.witness))
        return self.sequence


class Setup:
    def __init__(self,c,peer):
        self.c=c
        self.peer=peer
        self.rng=random.Random(7102)
        self.used=set()
        self.trials=0
        self.shadow=False
        self.prefix=''
        c.send(packet(0)+[(1,241)])
        c.run([(0,pads,t) for pads,t in peer.beacon()])
        lo,hi,flags=[x>>16&255 for x in c.send([(1,i) for i in (248,249,250)])]
        self.t=lo+256*hi
        assert flags&16 and self.t>=6,(self.t,flags)
        copy=image((((0,0),(0,1)),))
        c.send(packet(0)+load(5,copy,True)+configure(1,mask=4,idle=0)+
               link(1,emit=True)+configure(4,mask=4,idle=0)+link(4,sources=1)+
               configure(2,drive=False)+configure(8,drive=False)+csr(3,34,0)+
               packet(13,4,self.t.to_bytes(2,'little')))
        if peer.name=='D':
            for candidate in extract(peer.traffic()):
                self.launch(candidate)
                wire=c.run([(0,0,self.t)]*len(candidate))
                if peer.unlock(''.join(str(v>>8&1) for v in wire)):
                    self.prefix=candidate
                    break
            assert self.prefix
            stream=''.join(map(str,EqEngine.replay(1,65535+31)))
            c.send(packet(0)+csr(0,8,0)+eq(1,65535)+packet(1))
            legacy=c.run([(0,0,1)]*65535)
            wire=''.join(str(v>>8&1) for v in legacy)
            assert wire+wire[:31]==stream
            assert self.prefix[:24] not in stream
            print('legacy 65535 phases hits=0 recovered',self.prefix)

    def launch(self,s,seed=1,budget=0):
        self.c.send(packet(0)+prefix_config(list(map(int,s)),seed)+eq(1,budget,paced=True)+packet(1))

    def reset(self):
        self.peer.reset()
        if self.prefix:
            if self.shadow: self.c.send(packet(0)+configure(2,drive=False))
            self.launch(self.prefix)
            out=self.c.run([(0,0,self.t)]*len(self.prefix))
            assert self.peer.unlock(''.join(str(v>>8&1) for v in out))
            if self.shadow: self.c.send(packet(0)+configure(2,mask=4,idle=0,oracle=True,split=True))

    def mq(self,s):
        if self.shadow:
            self.c.send(packet(0)+configure(2,drive=False))
            self.shadow=False
        self.reset()
        self.used.add(s)
        self.launch(s)
        out=self.c.run([(0,0,self.t)]*len(s))
        assert ''.join(str(v>>8&1) for v in out)==s
        return ''.join(str(self.peer.step(v>>8&1,v>>12&1)) for v in out)

    def program(self,m,shadow,taps=None):
        self.shadow=shadow
        self.c.send(packet(0)+load(2,image(m,taps),False)+configure(2,mask=4,idle=0,
                    oracle=shadow,split=True)+csr(1,40,1)+csr(1,33,0))

    def coverage(self):
        return sum(read(self.c,1,24+i)<<8*i for i in range(4))

    def trial(self,s,budget=0,seed=1,fault=False,save=False):
        self.reset()
        self.launch(s,seed,budget)
        for _ in range(budget):
            s+=str(seed&1)
            seed=advance(seed)
        self.used.add(s)
        responses=[]
        rows=[]
        for j,x in enumerate(s):
            y=self.peer.step(int(x),int(s[j-1]) if j else 0)
            responses.append(y^int(fault and j==len(s)-1))
            pads=responses[-1]*32+int(x)+2*(int(s[j-1]) if j else 0)
            rows.extend([(0,pads,1),(0,pads,2),(0,pads,1),(0,pads,self.t-4)])
        got=self.c.run(rows)
        for i,x in enumerate(s):
            a,b,ret,end=got[i*4:i*4+4]
            assert a>>8&1==int(x) and a>>12&1==(int(s[i-1]) if i else 0)
            assert b>>12&1==int(x) and a&17==17
            if self.shadow:
                assert not ret&4
                if ret&(64<<16):
                    if save: self.c.run([(0,0,100)])
                    frozen=read(self.c,0,9)
                    raw=self.c.send([(1,i) for i in (224,225,130,146,162,178)])
                    vals=[v>>16&255 for v in raw]
                    length=frozen+vals[0]+256*vals[1]
                    assert length==i+1,(length,i)
                    w=sum(v<<8*j for j,v in enumerate(vals[2:]))
                    if save:
                        self.dump(rows,w)
                    return Failure(s[:length],w,self.t)
            else:
                assert ret&4 and (ret>>10&1)==responses[i],(i,s,hex(ret),responses[i])
        return None

    def dump(self,rows,w):
        ptr=read(self.c,3,10)+256*read(self.c,3,11)
        assert ptr>>9==3
        trigger=w>>16
        assert ptr%512==(trigger+65)%512
        pads=[p for _,p,t in rows for _ in range(t)]+[0]*100
        dump=[]
        state=0
        expected=[]
        for k in range(trigger+65):
            expected.append((state&3)<<2)
            if k%self.t==3 and k<=trigger:
                state=self.learned[state][pads[k]&1][0]
        for i in range(512):
            addr=(ptr+i)%512
            self.c.send(csr(3,18,addr%256)+csr(3,19,addr//256))
            self.c.run([(0,0,1)])
            word=sum(read(self.c,3,j+20)<<8*j for j in range(4))
            clock=trigger-447+i
            assert word>>24==pads[clock] and word&255==clock%256,(i,clock,hex(word),pads[clock])
            assert word>>16&255==expected[clock],(clock,hex(word),expected[clock])
            assert word>>12&15==2*int(i==447)
            assert word>>8&15==int(clock<trigger and clock%self.t==1),(clock,hex(word))
            dump.append(f'{clock},{word:08x}')
        (ROOT/'build'/('trace-'+self.peer.name+'.csv')).write_text('clock,word\n'+'\n'.join(dump)+'\n')
        print('trace verified',len(dump),'trigger',trigger,'witness',hex(w))

    def timing(self,m):
        # The actuator is isolated. Read the actual lane command over the host
        # interface and apply it to the private timing emulator.
        self.program(m,False)
        taps={}
        probes=[]
        for filtered in (False,True):
            errors=[]
            rejected=total=0
            for q,prefix in access(m).items():
                for b in (0,1):
                    s=prefix+str(b)
                    cache={}
                    def passed(code):
                        nonlocal rejected,total
                        if code not in cache:
                            self.c.send(packet(0)+csr(1,33,32+q)+csr(1,32,code))
                            assert self.trial(s) is None
                            actual=read(self.c,1,28)
                            assert actual==code,(q,code,actual)
                            rng=random.Random(909+q*512+b*256+code)
                            phase=rng.random()
                            period=nominal('TT')[0]*rng.normalvariate(1,.02/11**.5)
                            rail=Chain()
                            outcomes=[]
                            for j in range(67):
                                glitch=rng.random()<.1
                                turns=2*16666.7/period/(1+.0375*glitch)
                                count=int(phase+turns)
                                phase+=turns-count
                                ok,dirty=rail.check(count)
                                if not ok: continue
                                total+=1
                                if filtered and dirty:
                                    rejected+=1
                                    continue
                                noise=rng.gauss(0,20/Q)+actual*.0375*glitch
                                outcomes.append(self.peer.sample(s,actual,noise))
                            cache[code]=sum(outcomes)*2>=len(outcomes)
                            probes.append([q,b,filtered,actual,sum(outcomes),len(outcomes)])
                        return cache[code]
                    ends=[]
                    assert passed(128)
                    for bad in [0,255]:
                        assert not passed(bad)
                        good=128
                        while abs(good-bad)>1:
                            u=(good+bad)//2
                            if passed(u): good=u
                            else: bad=u
                        ends.append((bad+good)/2)
                    errors.extend(abs(x-y)*Q for x,y in zip(self.peer.edges(s),ends))
                    taps[q,b]=round(sum(ends)/16)
            print('filtered',filtered,'shots',total,'rejected',rejected,'MAE ps',round(sum(errors)/len(errors),3),'max',round(max(errors),3))
        (ROOT/'build'/('probes-'+self.peer.name+'.json')).write_text(json.dumps(
            dict(quantum=Q, probes=probes, period=self.t, machine=m)))
        return taps

    def audit(self,m,taps):
        self.learned=m
        self.program(m,True,taps)
        self.c.send(csr(3,16,64)+csr(3,34,1))
        fail=self.trial('01101'*12,fault=True,save=True)
        assert len(fail.prefix(m))==60
        self.c.send(packet(0)+csr(3,34,0))
        self.program(m,False,taps)
        n=symbols=0
        while n<2000:
            s=format(self.rng.getrandbits(19),'019b')
            if s in self.used: continue
            assert self.trial(s) is None
            q=0
            for j,x in enumerate(s):
                tap=taps[q,int(x)]
                assert self.peer.sample(s[:j+1],8*tap,self.rng.gauss(0,20/Q)+8*tap*.0375*(self.rng.random()<.1))
                q=m[q][int(x)][0]
                symbols+=1
            assert read(self.c,1,28)==tap*8
            n+=1
        print('holdout',n,'symbols',symbols,'mismatches=0','SRAM',len(image(m)))

    def eq(self,m):
        self.program(m,True)
        for _ in range(24):
            self.trials+=1
            fail=self.trial('',24,self.rng.getrandbits(32) or 1)
            if fail: return fail
        cov=self.coverage()
        for word in suite(m,coverage=cov):
            self.trials+=1
            fail=self.trial(word,4,self.rng.getrandbits(32) or 1)
            if fail: return fail
        assert self.coverage()==(1<<len(m))-1
        return None


def run(net=None):
    c=Chip(net)
    try:
        for name in 'DE':
            a=Setup(c,Device(name))
            l=Learner(a.mq,a.eq)
            m=l.learn()
            print(name,'period',a.t,'MQ',l.queries,'EQ',l.rounds,'trials',a.trials,'states',len(m),
                  'bitmap',hex(a.coverage()),'witnesses',l.history,flush=True)
            a.audit(m,a.timing(m))
    finally:
        c.close()


def test_slice6_deep_xray_native(native_rtl):
    run()


if __name__=='__main__':
    run(*sys.argv[1:])
