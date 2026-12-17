import numpy as np
from model import ring_ds_opt as r


def test_ring_polarity_and_period():
    rng = np.random.default_rng(45)
    for k in r.p.LIB:
        for name, chain in r.CHAINS.items():
            taps = r.ring(k, chain, rng, 8, 0.)
            assert taps.shape == (8, 2*len(chain)+1)
            assert np.all(np.diff(taps) > 0)
            assert np.allclose(taps[:, -1], sum(r.p.arc(k, c, e) for c in chain for e in ('rise','fall')))
    import pytest
    with pytest.raises(ValueError):
        r.ring('TT', [r.INV]*8, rng, 1)


def test_noise_shaping_bound_and_overflow():
    f = np.random.default_rng(7).uniform(size=(32,100))
    codes = r.shape(f)
    assert set(np.unique(codes)) <= {0,1}
    residual = np.cumsum(codes - np.rint(f*4096)/4096, axis=1)
    assert abs(residual).max() <= .5
    assert np.array_equal(r.shape(np.full((1,4),.5)), [[1,0,1,0]])
    assert np.array_equal(r.shape(np.array([[0., 1.]])), [[0,1]])


def test_timestamp_counter_wrap_and_dem():
    rng = np.random.default_rng(7)
    taps = np.tile(np.arange(23)*100., (10,1))
    t = rng.uniform(-20000,20000,(10,100))
    assert np.allclose(r.decode(taps,t), (np.floor(t/100)+.5)*100)
    assert np.allclose(r.decode(taps,t+2200)-r.decode(taps,t),2200)
    for ds in (True,False):
        e = r.launch(taps,t,ds)-t
        assert np.max(abs(e)) <= (100 if ds else 50)
    assert np.allclose(r.dem(taps,taps,np.zeros(10),np.arange(10),100), 0)


def test_replay_and_metrics():
    rng = np.random.default_rng(1)
    e = rng.normal(size=(16,100))
    assert np.isclose(r.stats(e)[2],r.p.rms(np.diff(e,axis=1)))
    assert r.stats(np.full((5,100),7)) == (7.,7.,0.,7.)
    a = r.run(32,100)
    b = r.run(32,100)
    assert a == b
    assert len(a[0]) == 9
    assert len(a[1]) == 6*7
    assert len(a[2]) == 6*6


def test_coherent_sampling_and_fractional_offset():
    nominal = np.linspace(0,r.p.T/5,23)[None,:]
    taps = nominal.copy()
    taps[:,1] += 5.
    first,mean = r.dem(taps,nominal,np.array([.01]),np.array([1]),100)
    assert np.isclose(first,5.) and np.isclose(first,mean)
    nearest,ds = r.fixed_offset(1000,100)
    assert nearest[3] == 0 and ds[3] > 0
    assert ds[2] <= r.p.Q*(.5/100+.5/4096)
