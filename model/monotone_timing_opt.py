"""Open-loop actuator error relative to commanded fraction of a reference period."""
from dataclasses import dataclass, field
import numpy as np
from model.subcycle import delays, nominal
from model import tdc_physics_opt as p


def clamp(count):
    return max(1,min(8,count)-1)


@dataclass
class Chain:
    scale:int=1
    selected:int=0
    residue:int=2048
    history:list=field(default_factory=list)

    def update(self,command,ds=True):
        self.selected,r=divmod(command*self.scale+(self.residue if ds else 2048),4096)
        self.residue=r if ds else 2048
        return self.selected

    def check(self,interval):
        valid=len(self.history)==3
        dirty=valid and abs(sorted(self.history)[1]-interval)>1
        self.history=(self.history+[interval])[-3:]
        return valid,dirty


def experiment(c,fall,n=10000):
    rng=np.random.default_rng(6000+list(p.LIB).index(c)*2+fall)
    span,coarse,step=delays(c,fall)
    b=p.arc(c,'buf_1','fall' if fall else 'rise')
    d=b+step
    def sample(mu,sigma,m):
        return rng.normal(mu,sigma*p.SIGMA,(n,m))
    def cumulative(a):
        return np.c_[np.zeros(n),a.cumsum(1)]
    ci=sample(coarse,np.hypot(d,b*np.sqrt(span+1)),32)
    fi=sample(step,np.hypot(d,b),8)
    fit=sample(step,np.hypot(d,b),8).cumsum(1)<sample(coarse,np.hypot(d,b*np.sqrt(span+1)),1)
    k=np.maximum(1,fit.cumprod(1).sum(1)-1)
    rows=np.arange(n)
    edges=cumulative(fi)
    margin=ci[:,:31]-edges[rows,k-1,None]
    buf=sample(b,b,192)
    chain=cumulative(buf)
    scale=(chain[:,1:]<=p.T).sum(1)
    assert np.all(fi>0) and np.all(buf>0) and scale.max()<192
    # DS comparisons use the same starting residue for neighboring commands.
    req=rng.integers(4096,size=n)
    sect=req>>7
    tap=((req%128)*k)>>7
    a=(cumulative(ci)[rows,sect]+edges[rows,tap])[:,None]
    acc=(req[:,None]*scale[:,None]*np.arange(101)+2048)//4096
    sel=np.diff(acc,axis=1)
    tx=chain[rows[:,None],sel]
    def metrics(t,stages):
        e=t*(1+rng.normal(0,5*p.ALPHA,(n,100)))-req[:,None]*p.T/4096
        e+=rng.normal(size=e.shape)*np.hypot(p.REF,p.THERM*np.sqrt(stages))
        return p.rms(e),p.rms(e.mean(1))
    print(c,'fall' if fall else 'rise','K',clamp(int(coarse/step)),'range',k.min(),k.max(),
          'old',31*int(coarse<7*step),'A',int((margin<=0).sum()),'min',round(margin.min(),2),
          'B',int((buf<=0).sum()),'min',round(buf.min(),2),'RMS A/B',
          *[round(v,2) for v in (*metrics(a,(sect*(span+2)+2*tap)[:,None]),*metrics(tx,sel))])
    assert margin.min()>0


def glitches(c,n=10000):
    rng=np.random.default_rng(71567)
    per=nominal(c)[0]*rng.normal(1,p.SIGMA/np.sqrt(11),(n,1))
    # Simulate 25mV droop for the second half of 10% of reference windows.
    bad=rng.random((n,103))<.1
    speed=1/(1+25*p.ALPHA*bad)
    turns=p.T*(1+speed)/per
    pos=np.c_[rng.random(n),turns].cumsum(1)
    count=np.diff(np.floor(pos),axis=1)
    dirty=abs(count[:,3:]-np.median(np.lib.stride_tricks.sliding_window_view(count,3,axis=1)[:,:-1],axis=2))>1
    frac=rng.random((n,1))
    ev=pos[:,:-1]+2*p.T*(np.minimum(frac,.5)+np.maximum(frac-.5,0)*speed)/per
    q=lambda x:np.floor(x*11)
    err=(p.T*((q(ev)-q(pos[:,:-1]))/np.diff(q(pos),axis=1)-frac)+rng.normal(0,p.REF,ev.shape))[:,3:]
    filtered=np.where(dirty,np.nan,err)
    print(c,'dirty',dirty.sum(),'caught',np.sum(dirty&bad[:,3:]),'of',bad[:,3:].sum(),
          'RX RMS before/after',*[round(v,3) for v in (p.rms(err),p.rms(err.mean(1)),
          p.rms(err[~dirty]),p.rms(np.nanmean(filtered,axis=1)))])


if __name__=='__main__':
    for corner in p.LIB:
        for polarity in (0,1):
            experiment(corner,polarity)
        glitches(corner)
