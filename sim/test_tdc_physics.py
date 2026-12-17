"""Analytical checks for the independent timing-budget model."""
from math import sqrt
import numpy as np
from model.tdc_physics_opt import (T, Chip, chips, deskew, lookup, metrics,
                                   nominal, pairs, rms, tdc_error)


def test_counts_and_latency():
    assert len(pairs(512)) == 10 and len(pairs(256)) == 9
    for r in [256,512]:
        assert all(n*f==r for n,f in pairs(r))
        assert nominal(r,1,240)[0] > T
    assert min((n+2*f,n,f) for n,f in pairs(512)) == (64,32,16)
    latency,p,pa=nominal(512,32,240)
    assert abs(latency-4360.834375)<1e-9
    assert 3.69e-6 < p < 3.71e-6
    assert abs(pa-(1-(1-p)**16)) < 1e-14


def test_ideal_quantization_and_period_wrap():
    n=512*128
    r=512
    q=T/r
    d=Chip(r,32,140,np.tile(np.arange(33)*16*q,(n,1)),
           np.tile(np.arange(17)*q,(n,1)),None,None)
    phase=(np.arange(n)+.5)*T/n-T/2
    z=np.zeros((n,1))
    error=tdc_error(d,phase,(z,z),10)
    assert np.max(np.abs(error)) < q/2
    assert abs(rms(error)-q/sqrt(12))<.001


def test_sector_boundary_and_skipped_code():
    # Two positive fine increments can overrun a short coarse sector.
    d=Chip(4,2,140,np.array([[0,T*.2,T]]),np.array([[0,T*.25,T*.5]]),None,None)
    dnl,inl,bad,fixed=d.limits()
    assert (bad,fixed)==(1,0)
    assert abs(dnl-1.2)<1e-10 and abs(inl-1.2)<1e-10
    assert lookup(np.array([[0.,10.,8.,15.,20.]]),np.array([[9.,11.]])).tolist()==[[0,2]]


def test_static_error_is_not_averaged_away():
    assert metrics(np.full((20,100),42.))==(42.,42.,0.)
    rng=np.random.default_rng(522)
    d=chips(512,32,'SS',rng,1000)
    skew=rng.normal(0,1800,1000)
    initial,offset,bare,one,avg,integer=deskew(d,rng,10,skew)
    assert initial>1600 and offset < 50 and avg < one < 160
    assert abs(one-bare)<15 and integer<160


def test_seed_repeats_and_dll_endpoints():
    a,b=[chips(256,32,'TT',np.random.default_rng(13),32) for _ in range(2)]
    assert np.array_equal(a.raw,b.raw)
    assert np.allclose(a.coarse[:,-1],T)
    assert np.allclose(a.fine[:,-1],T/32)

