"""Reference controls and fixed-slew structural delay predictions in ps."""
from dataclasses import dataclass
from model.tdc_physics_opt import LIB,arc,LOAD,T


def delays(corner,fall):
    edge='fall' if fall else 'rise'
    b=arc(corner,'buf_1',edge)
    d=arc(corner,'dlygate4sd1_1',edge)
    span=min(range(4),key=lambda j:abs(d+(j+1)*b-T/32))
    return span,d+(span+1)*b,d-b


def survey(corner,fall,interval):
    span,coarse,fine=delays(corner,fall)
    sector=min(int(interval//coarse),31)
    valid=min(8,int((interval-sector*coarse)//fine))
    return sector,valid,sector*8+min(7,valid)


def nominal(corner):
    a=LIB[corner]['nand2_1_ps']['A'][LOAD]
    period=a['cell_rise']+a['cell_fall']+10*sum(arc(corner,'inv_1',e) for e in ('rise','fall'))
    return period,round(2*T/period)


@dataclass
class Controller:
    acc:int=2048
    offset:int=0

    def step(self,phase,frac,ds):
        carry,self.acc=divmod(self.acc+frac,4096) if ds else (int(frac>=2048),2048)
        return (phase+carry-self.offset)%22,carry,self.acc

    @staticmethod
    def dirty(sample,expected):
        return abs(sample-expected)>1

    @staticmethod
    def index(nodes):
        bits=nodes^0x2aa
        for i in range(10):
            if (bits>>i ^ bits>>(i+1))&1:
                return i if bits>>i&1 else i+11
        return 10 if bits&1 else 21
