"""Regression inputs for retired components. Never used by current chip builds."""
from pathlib import Path
from subprocess import check_output
from functools import lru_cache
from sim.bench import ROOT

V3="704be7c4e6e6fdb9c7cd73d45d78031918fe0388"
def blob(path):
    return check_output(["git","show",V3+":"+path],cwd=ROOT)

@lru_cache(None)
def archived(path):
    dest=ROOT/"build"/"retired"/path
    dest.parent.mkdir(parents=True,exist_ok=True)
    raw=blob(path)
    if not dest.exists() or dest.read_bytes()!=raw:
        dest.write_bytes(raw)
    return dest

def old_rtl():
    return [archived("src/"+f) for f in ("rtl/tt_um_transducer_top.v","tt_lane.v",
        "tt_codec.v","tt_live.v","tt_period_estimator.v","tt_subcycle_chain.v")]

def playback():
    from sim.fastpins import Chip, build, binary
    net=ROOT/"build"/"retired"/"playback.v"
    raw=b"\n".join(f.read_bytes() for f in old_rtl())
    if not net.exists() or net.read_bytes()!=raw:
        net.write_bytes(raw)
    if not binary(net).exists() or binary(net).stat().st_mtime<net.stat().st_mtime:
        build(net)
    return Chip(net)
