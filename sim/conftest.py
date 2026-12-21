from pathlib import Path
import pytest
from sim.fastpins import build, binary, ROOT
from sim.bench import RTL


@pytest.fixture(scope="session")
def native_rtl():
    sources=[ROOT/path for path in RTL]+list((ROOT/'test/sram_model').glob('*.v'))+[ROOT/'sim/fastpins.cpp']
    if not binary().exists() or binary().stat().st_mtime < max(s.stat().st_mtime for s in sources):
        build()
    return binary()
