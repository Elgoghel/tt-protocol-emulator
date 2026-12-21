import pytest
from compiler.protocols.lanes import uart,spi,half,Rules,CompileError
from compiler.protocols.edge_clock import i2c_target
from verification.edge_suite import run


def test_native_edge_programs(native_rtl):
    run()


@pytest.mark.parametrize("baud",[4800,9600,19200,38400,57600,115200,1000000])
def test_uart_compiler(baud):
    for rx in (False,True):
        t=uart(baud,rx)
        full=t.table.compile()
        assert all(full.words[k]==v for k,v in t.items())
        assert full.defined_entries==len(t)
        assert max(v>>6&4095 for v in t.values()) <= (round(60_000_000/baud)+1)//2
        if baud==4800:assert max(k>>4 for k in t)>5


def test_boundaries():
    assert half(250000)==120
    for mode in range(4):
        assert spi(mode,'clock',1000000)[21]>>6&4095==30
    with pytest.raises(CompileError):
        i2c_target(0x52)
    for b in (0,1,10000000):
        with pytest.raises(CompileError):uart(b)
    t=Rules()
    t.add(1,2,3)
    with pytest.raises(CompileError):t.add(1,2,4,level=1)
