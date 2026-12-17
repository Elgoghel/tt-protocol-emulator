"""Black-box learner. The adapter exposes acquisition, drive, replay and fault counts."""
from collections import deque
from dataclasses import dataclass
from .lstar_learner import Learner
from model.runtime import EqEngine
from model.transducer_sim import pack_word
from model.tdc_physics_opt import Q


def access(machine):
    seq={0:''}
    todo=deque([0])
    while todo:
        q=todo.popleft()
        for b,(d,_) in enumerate(machine[q]):
            if d not in seq:
                seq[d]=seq[q]+str(b)
                todo.append(d)
    assert len(seq)==len(machine)
    return seq


def image(machine,taps=None):
    return {16*q+8*b+7:pack_word(d,pin_cmd=y+1,event_mask=4,
                                dtc_tap=(taps or {}).get((q,b),0))
            for q,row in enumerate(machine) for b,(d,y) in enumerate(row)}


@dataclass
class Witness:
    seed:int
    count:int
    spacing:int
    witness:int

    def prefix(self,machine):
        bits=EqEngine.replay(self.seed,self.count)
        q=0
        for b in bits[:-1]:
            q=machine[q][b][0]
        y=machine[q][bits[-1]][1]
        expected=(self.spacing*self.count<<16 | q<<11 | 7<<8 | y<<7 | (1-y)<<6)
        assert expected==self.witness,(hex(expected),hex(self.witness))
        return ''.join(map(str,bits))


def discover(adapter):
    period,idle=adapter.acquire()
    adapter.driver(period)
    def equivalence(machine):
        hot=len(machine)<=2
        adapter.program(image(machine),hot=hot,shadow=True)
        for seed in adapter.seeds():
            count,w=adapter.burst(seed,12,1 if hot else 3)
            if w:
                return Witness(seed,count,1 if hot else 3,w)
            assert count==12
        return None
    l=Learner(adapter.ask,equivalence)
    machine=l.learn()
    return period,idle,l,machine


def sweep(machine,probe,shots=12):
    """Bracket both 50% crossings on the nominal 8-bit command grid.
    Find a passing interior point without assuming either hidden margin.
    """
    curves=[]
    windows={}
    for q,prefix in access(machine).items():
        for b in range(2):
            for mv in (5,10):
                cache={}
                def passed(code):
                    if code not in cache:
                        count=probe(prefix+str(b),code,mv,shots)
                        assert 0<=count<=shots
                        cache[code]=count
                        curves.append((q,b,mv,code,code*Q,count,shots,count/shots))
                    return cache[code]*2<shots
                center=next((u for u in (128,64,192,32,96,160,224) if passed(u)),None)
                if center is None or passed(0) or passed(255):
                    raise ValueError("cannot bracket eye")
                ends=[]
                for bad in [0,255]:
                    good=center
                    while abs(good-bad)>1:
                        m=(good+bad)//2
                        if passed(m):
                            good=m
                        else:
                            bad=m
                    ends.append((good+bad)*Q/2)
                windows[q,b,mv]=(*ends,len(cache),len(cache)*shots)
    # Only five bits travel in the v3.1 word. Round the midpoint of the
    # higher-ripple measurement to the nearest encodable coarse phase.
    taps={(q,b):min(31,round(sum(windows[q,b,10][:2])/(16*Q)))
          for q in range(len(machine)) for b in (0,1)}
    return windows,taps,curves
