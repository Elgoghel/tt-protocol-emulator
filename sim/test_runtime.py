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

