"""Synthesize the actual Tiny Tapeout source set and trace every SRAM input."""
import json
import subprocess
from collections import Counter
from pathlib import Path
from sim.bench import RTL

TOP = "tt_um_transducer_top"
MACRO = "RM_IHPSG13_1P_512x32_c2_bm_bist"


def check(path, count=4):
    m = json.loads(Path(path).read_text())["modules"][TOP]
    cells = m["cells"]
    types = Counter(c["type"] for c in cells.values())
    assert types[MACRO] == count
    flops = {bit for c in cells.values() if 'DFF' in c["type"] for bit in c["connections"]["Q"]}
    for i in range(count):
        c = cells[f"sram{i}"]
        assert c["type"] == MACRO
        ports = c["connections"]
        assert ports["A_CLK"] == m["ports"]["clk"]["bits"]
        inputs = [(p,b) for p,bits in ports.items() if p not in ("A_CLK","A_DOUT") for b in bits]
        bad = [(p,b) for p,b in inputs if b not in ('0','1') and b not in flops]
        assert not bad, bad
        print(f"sram{i}: {len(inputs)} non-clock input bits, {sum(b in flops for _,b in inputs)} registered, violations=0")
    print(f"generic logic={len(cells)-count-types['$scopeinfo']} FF={len(flops)} SRAM={count}")


if __name__ == '__main__':
    Path('build').mkdir(exist_ok=True)
    script = ('read_verilog -lib verification/sc_cells.v; read_verilog -sv src/sram_bb.v ' + ' '.join(RTL) +
              f'; synth -flatten -top {TOP}; check -assert; write_json build/core.json; write_verilog -noattr build/core.v')
    print('yosys -ql build/synth.log -p', script, flush=True)
    subprocess.run(['yosys','-ql','build/synth.log','-p',script], check=True)
    check('build/core.json')
    cells=json.loads(Path('build/core.json').read_text())['modules'][TOP]['cells']
    assert cells['subcycle.sc_feed']['type']=='sg13cmos5l_buf_8'
    assert cells['subcycle.sc_feed']['connections']['X']==cells['subcycle.sc_ref_0']['connections']['A']
    for family,size,kind in [('tx',64,'buf'),('ref',208,'buf'),('mux',63,'mux2'),('sample',208,'mux2')]:
        group={k:v for k,v in cells.items() if f'sc_{family}_' in k}
        assert len(group)==size,(family,len(group))
        for i in range(size):
            c=group[f'subcycle.sc_{family}_{i}']
            assert c['type']==f'sg13cmos5l_{kind}_1' and 'keep' in c['attributes']
        print(f'{family}: preserved {size}/{size}')
    with Path('build/core.v').open('a') as f:
        f.write(Path('verification/sc_cells.v').read_text())
