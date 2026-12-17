"""Private peer timing law and independent two-reference SS noise sampler."""
import numpy as np
from model import ring_ds_opt as ring
from model import tdc_physics_opt as p


class Channel:
    def __init__(self,device):
        self.rng=np.random.default_rng(1801+device)
        self.device=device
        self.bank={}
        # Independent random reference intervals with calibrated endpoint bins.
        for mv in (5,10):
            n,k=1024,64
            rng=self.rng
            taps=ring.ring("SS",ring.CHAINS["11inv"],rng,n)
            start=rng.random((n,k))*taps[:,-1:]
            phase=rng.random((n,k))*p.T
            scale=1+rng.normal(size=(n,k))*mv*p.ALPHA
            step=taps[:,-1:]/22
            noise=rng.normal(size=phase.shape)*p.THERM*np.sqrt(phase/step)
            tail=rng.normal(size=phase.shape)*p.THERM*np.sqrt((p.T-phase)/step)
            ticks=(p.T+noise+tail)/scale
            u=ring.decode(taps,start)
            dt=ring.decode(taps,start+(phase+noise+rng.normal(size=phase.shape)*p.REF)/scale)-u
            error=dt*p.T/(ring.decode(taps,start+ticks)-u)-phase
            self.bank[mv]=(error.ravel(),scale.ravel())

    def guards(self,state,b):
        # Device B expresses the bounds relative to the nominal encoded width.
        i=state*2+b
        return (3300+((i*617+self.device*71)%2457),
                10600+((i*383+self.device*359)%2657))

    def failures(self,state,b,code,mv,n):
        lo,hi=self.guards(state,b)
        err,scale=self.bank[mv]
        idx=self.rng.integers(len(err),size=n)
        # A hypothetical uniform nearest-grid launcher, plus the measured
        # two-reference phase-estimation residual. Logistic 10–90 width 40 ps.
        actual=np.rint(code)*p.Q*scale[idx]+err[idx]
        jitter=self.rng.logistic(0,40/(2*np.log(9)),n)
        return (actual+jitter<lo)|(actual+jitter>hi)
