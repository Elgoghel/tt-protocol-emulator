"""Extract routed functional netlist and bind IHP models for two simulators."""
import subprocess,sys,zipfile,re,hashlib
from pathlib import Path
from model.ihp_liberty import LIBS,file_for
from sim.bench import ROOT

TOP='tt_um_transducer_top'


def prepare(archive,libdir,models):
    d=ROOT/'build'
    d.mkdir(exist_ok=True)
    lib=Path(libdir)/file_for('TT')
    assert hashlib.sha256(lib.read_bytes()).hexdigest()==LIBS['TT'][1]
    with zipfile.ZipFile(archive) as z:
        routed=z.read(f'runs/wokwi/final/nl/{TOP}.nl.v')
    print('nl sha256',hashlib.sha256(routed).hexdigest())
    functional(routed,lib,models)


def functional(routed,lib,models=None):
    d=ROOT/'build'
    assert hashlib.sha256(lib.read_bytes()).hexdigest()==LIBS['TT'][1]
    cells=d/'function.v'
    subprocess.run(['yosys','-ql',str(d/'func.log'),'-p',
        f'read_liberty -ignore_miss_func -ignore_miss_dir -ignore_miss_data_latch "{lib.as_posix()}"; write_verilog -noattr "{cells.as_posix()}"'],check=True)
    direct=None if models is None else b'\n'.join((Path(models)/('sg13cmos5l_'+name+'.v')).read_bytes() for name in ('udp','stdcell'))
    types=set(re.findall(rb'\b(sg13cmos5l_\w+)\s+',routed))
    print(len(types),'distinct routed cell types')
    # Normalize only the public wrapper order for historical positional benches.
    for name,defs in [('routed',cells.read_bytes()),('ihp_routed',direct)]:
        if defs is None:continue
        missing=types-set(re.findall(rb'module\s+(sg13cmos5l_\w+)',defs))
        assert not missing,missing
        header,body=routed.split(b';',1)
        assert header.split()[1]==TOP.encode()
        pins=b'ui_in,uio_in,uo_out,uio_out,uio_oe,ena,clk,rst_n'
        assert sorted(header.split(b'(')[1].strip(b')').replace(b' ',b'').replace(b'\n',b'').split(b','))==sorted(pins.split(b','))
        # CTS deliberately uses dummy leaf loads. Show the open output
        # explicitly to Verilator while retaining the unmodified IHP view.
        if name=='routed':
            body=re.sub(rb'(sg13cmos5l_(buf|inv)_\d+ clkload\d+ \()\.A',
                        lambda m:m[1]+(b'.X(), ' if m[2]==b'buf' else b'.Y(), ')+b'.A',body)
        (d/(name+'.v')).write_bytes(defs+b'\nmodule tt_um_transducer_top('+pins+b');'+body)


if __name__=='__main__':
    prepare(*sys.argv[1:])
