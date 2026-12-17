"""Hardware-in-the-loop symbolic discovery. Timing is a stochastic co-simulation."""
import csv
import random
import sys
from pathlib import Path
from compiler.ltimed_xray import discover, sweep, image, access
from compiler.runtime import configure, hot_word, link, write_word
from model.runtime import EqEngine
from model.tdc_physics_opt import Q
from sim.test_slice4_lstar import Hardware,ROOT
from sim.timed_channel import Channel


def load(lane,words,hot):
    packets=[]
    for k,w in words.items():
        packets+=write_word(lane,k,w)
    for slot in range(4):
        active=hot and slot<len(words)
        k,w=list(words.items())[slot] if active else (0,0)
        packets+=hot_word(lane,slot,k,w,active)
    return packets


class Adapter:
    def __init__(self,hw,i):
        self.hw,self.i=hw,i
        self.used=set()
        self.bursts=0
        self.shadow=False

    def rpc(self,op,n=0,w=0):
        return tuple(int(x,16) for x in self.hw.send(op,self.i,n,w))

    def acquire(self):
        t,flags=self.rpc(5)
        assert flags&19==16,(t,flags)
        return t,flags>>3&1

    def driver(self,period):
        self.period=period
        copy=image((((0,0),(0,1)),))
        self.hw.load(load(5,copy,True)+configure(1,mask=4,idle=0)+
                     link(1,emit=True)+configure(4,mask=4,idle=0)+
                     link(4,sources=1)+configure(2,drive=False))

    def program(self,words,hot,shadow):
        self.hw.load(load(2,words,hot)+configure(2,mask=4,idle=0,oracle=shadow,split=True))
        self.shadow=shadow

    @staticmethod
    def packet(seed,poly,gap,reps=1,mask=0):
        return mask<<64 | reps<<56 | gap<<40 | poly<<16 | seed

    def ask(self,word):
        if self.shadow:
            self.hw.load(configure(2,drive=False))
            self.shadow=False
        assert len(word)<=16
        self.used.add(word)
        v,_=self.rpc(1,len(word),self.packet(int(word[::-1],2),0,self.period))
        return f'{v:0{len(word)}b}'

    def seeds(self):
        return random.Random(715+self.i).sample(range(1,65536),96)

    def burst(self,seed,n,gap):
        self.used.add(''.join(map(str,EqEngine.replay(seed,n))))
        self.bursts+=1
        return self.rpc(2,n,self.packet(seed,0xb400,gap))

    def probe(self,word,mask,shots):
        return self.rpc(3,len(word),self.packet(int(word[::-1],2),0,3,shots,mask))[0]


def audit(a,machine):
    # Only the independent post-training audit can query private transitions.
    pending=[(0,0,0)]
    seen=set()
    origins={}
    while pending:
        q,h,e=pending.pop()
        if (q,h,e) in seen:
            continue
        seen.add((q,h,e))
        origins.setdefault(q,h*2+e if a.i==2 else h)
        for b,(d,y) in enumerate(machine[q]):
            z,o=a.rpc(6,0,h*4+e*2+b)
            assert y==o,(q,h,e,b,y,o)
            pending.append((d,z,b))
    assert len(origins)==len(machine)
    classes=[0]*len(machine)
    while True:
        ids={}
        nxt=[]
        for row in machine:
            key=tuple((classes[q],v) for q,v in row)
            nxt.append(ids.setdefault(key,len(ids)))
        if classes==nxt:
            break
        classes=nxt
    assert len(set(classes))==len(machine)
    return len(seen),origins


def one(hw,i,folder):
    a=Adapter(hw,i)
    t,idle,l,m=discover(a)
    pairs,origins=audit(a,m)
    assert (t,idle)==[(7,1),(11,0),(9,1)][i]
    print(f'target={i} UI={t} idle={idle} MQ={l.queries} EQ={l.rounds} bursts={a.bursts} '
          f'minimal={len(m)} product={pairs} SRAM={len(image(m))} witnesses={l.history}',flush=True)
    channel=Channel(i)
    a.program(image(m),False,True)
    def probe(word,code,mv,shots):
        q=0
        for b in word[:-1]:
            q=m[q][int(b)][0]
        fails=channel.failures(origins[q],int(word[-1]),code,mv,shots)
        mask=sum(int(x)<<k for k,x in enumerate(fails))
        result=a.probe(word,mask,shots)
        assert result==sum(fails),(word,result,mask)
        return result
    windows,taps,curves=sweep(m,probe)
    for name,header,rows in [('curves','q bit mV code ps failures shots rate',curves),
        ('guards','q bit mV min_ps max_ps est_min_ps est_max_ps probes shots tap applied_ps',
         [(q,b,mv,*channel.guards(origins[q],b),*v,taps[q,b],8*taps[q,b]*Q)
          for (q,b,mv),v in windows.items()])]:
        with (folder/f'{i}-{name}.csv').open('w',newline='') as f:
            w=csv.writer(f)
            w.writerow(header.split())
            w.writerows(rows)
    errors=[abs(estimate-truth) for (q,b,_),v in windows.items() for estimate,truth in
            zip(v[:2],channel.guards(origins[q],b))]
    a.program(image(m,taps),False,False)
    rng=random.Random(7001+i)
    test=set()
    symbols=0
    while len(test)<1000:
        seed=rng.randint(1,65535)
        n=rng.randrange(10,14)
        word=''.join(map(str,EqEngine.replay(seed,n)))
        if word in test or word in a.used:
            continue
        test.add(word)
        result,trace=a.rpc(4,n,a.packet(seed,0xb400,t))
        q=0
        for k,b in enumerate(map(int,word)):
            tap=trace>>(5*(n-k-1))&31
            assert tap==taps[q,b]
            assert not channel.failures(origins[q],b,8*tap,5+5*(len(test)%2),1)[0]
            q,y=m[q][b]
            assert result>>(n-k-1)&1==y
            symbols+=1
    print(f'target={i} probes={len(curves)} shots={sum(v[3] for v in windows.values())} '
          f'cliff_MAE={sum(errors)/len(errors):.2f}ps max={max(errors):.2f}ps '
          f'holdout={len(test)} symbols={symbols} mismatches=0',flush=True)


def run(d,netlist=None):
    hw=Hardware(d,netlist,'tb_timed','timed_targets')
    try:
        for i in range(3):
            one(hw,i,d)
    finally:
        hw.close()
    assert hw.proc.returncode==0


def test_xray(tmp_path):
    run(tmp_path)


if __name__=='__main__':
    net=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else None
    run(ROOT/'build'/('timed-gates' if net else 'timed'),net)
