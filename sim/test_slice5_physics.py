"""Numerical contract tests. No remote service or physical tools needed."""
import numpy as np
from model import tdc_physics_opt as p
from model import ihp_liberty as lib


def test_liberty_anchors():
    assert list(p.LIB)==["FF","TT","SS"]
    assert p.CORNERS=={"FF":103.456,"TT":149.228,"SS":217.906}
    assert p.arc("TT","buf_1","rise","1fF")==82.9743
    assert p.arc("TT","buf_1","fall")==142.136
    assert p.arc("TT","inv_1","rise")==127.379
    assert p.arc("SS","dlygate4sd1_1","fall")==343.848
    assert p.arc("SS","dlygate4sd3_1","rise")==708.591
    for k,rec in p.LIB.items():
        assert rec["sha256"]==lib.LIBS[k][1]
        assert rec["input_transition_ps"]==96.6
        assert len(rec["cells_ps"])==13


def test_loaded_pair_vs_ideal_trim():
    for k in p.LIB:
        for edge in ("rise","fall"):
            for phase_count in (1,4):
                d=p.path_model(k,edge,phase_count,np.random.default_rng(17),64)
                assert d.nc*8*phase_count==256
                assert d.nc+16==(24 if phase_count==4 else 48)
                assert np.allclose(d.coarse[:,-1],p.T/phase_count)
                assert np.allclose(d.fine[:,-1],p.T/32)
                assert np.allclose(d.raw_delta.mean(),
                                   p.arc(k,"dlygate4sd1_1",edge)-p.arc(k,"buf_1",edge),atol=1.0)


def test_ideal_sector_wrap_and_common_mode():
    # Uniform ideal maps must be identical on both sides of every sector
    # and period boundary, even when the reference crosses the wrap.
    phases=np.arange(0,256,.125)*p.Q+p.Q/32
    zero=np.zeros((len(phases),1))
    refs=np.full_like(zero,-2*p.Q)
    answers=[]
    for sectors in (1,4):
        d=p.path_model("TT","rise",sectors,np.random.default_rng(0),len(phases))
        d.coarse[:]=np.arange(d.nc+1)*8*p.Q
        d.fine[:]=np.arange(9)*p.Q
        a,b=p.path_errors(d,phases,zero,zero,zero)
        assert np.max(abs(a))<=p.Q/2 and np.max(abs(b))<=p.Q/2
        answers.append(p.path_errors(d,phases,refs,zero,zero))
    assert np.allclose(answers[0],answers[1])
    assert np.allclose(answers[0][0]-a,refs)
    assert np.allclose(answers[0][1]-b,refs)


def test_rail_residual_exact_for_dtc():
    d=p.path_model("SS","fall",4,np.random.default_rng(42),64)
    phases=np.arange(64)*p.Q
    zero=np.zeros((64,1))
    def launch(gain):
        return p.path_errors(d,phases,zero,zero,gain*np.ones_like(zero)*.015)[1]
    assert np.allclose(launch(.15)-launch(0),.15*(launch(1)-launch(0)))
    assert p.rms(launch(1)-launch(0))>10


def test_repeat_and_matched_vs_differential():
    static,m=p.compare_pdk(100,8)
    assert (static,m)==p.compare_pdk(100,8)
    assert len(static)==12 and len(m)==60
    assert all(np.isfinite(row[4:]).all() for row in m)
    assert {r[3] for r in m}=={"base","quad","matched","matched+20ps","pin-diff"}
