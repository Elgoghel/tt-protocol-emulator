import pytest
from compiler.runtime import configure, packet, spi_clock, write_word
from model.runtime import RuntimeLane
from model.transducer_sim import pack_word


def test_programming_bounds_and_byte_order():
    assert write_word(2,511,0x12345678)==[(1,50),(0,255),(0,1),(0,120),(0,86),(0,52),(0,18)]
    for f,args in [(write_word,(1,512,0)),(packet,(16,)),(spi_clock,(5,))]:
        with pytest.raises(ValueError):
            f(*args)
    with pytest.raises(ValueError):
        configure(1,bits=0)


def test_shadow_released_open_drain_then_drive_low():
    # Timer issues immediately. One released bit, followed by one driven bit.
    words=[0]*512
    for level in (0,8):
        words[5+level]=pack_word(0,pin_cmd=7,datapath_op=2,timer_reload=4,event_mask=1)
    lane=RuntimeLane(words,cfg_init_mask=1,cfg_oracle_mode=True)
    lane.tx_shreg=1
    for _ in range(6):
        assert lane.step(0) is None
        assert lane.witness is None
    lane.step(1)
    assert lane.witness == (6<<16 | 5<<8 | 1<<6)
    for _ in range(12):
        lane.step(1)
    assert lane.witness == (6<<16 | 5<<8 | 1<<6)


def test_admitted_edge_survives_mask_change():
    # The fall retires with no event classes enabled. A rise already
    # admitted on the previous clock must still issue in the next state.
    words=[0]*512
    words[3]=pack_word(1,pin_cmd=1,event_mask=0)
    words[16+8+2]=pack_word(2,pin_cmd=2,event_mask=0)
    lane=RuntimeLane(words,cfg_init_mask=2)
    for bit in [0,1,1,1,1,1,1,1]:
        lane.step(bit)
    assert lane.transitions == [(4,0,0),(7,0,1)]
    assert lane.state==2 and not lane.err_flag


def test_reject_invalid_shadow_witness():
    from compiler.lstar_learner import Counterexample
    single=(((0,0),(0,1)),)
    for t in [11,13,20]:
        with pytest.raises(ValueError):
            Counterexample("1", t<<16).prefix(single)
    with pytest.raises(ValueError,match="inconsistent"):
        Counterexample("1",12<<16 | 5<<8 | 1<<6).prefix(single)
    assert Counterexample("1",12<<16 | 5<<8 | 1<<7).prefix(single)=="1"
