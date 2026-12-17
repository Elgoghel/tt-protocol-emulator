"""Record validated interactive RTL sessions, replay at the physical pin boundary."""
from pathlib import Path
import sys
from sim.bench import RTL,ROOT
from sim.fastpins import Chip
from sim import test_slice3_reprog, test_slice4_lstar, test_slice5_ltimed
from sim import test_4lane_concurrent, test_slice6_upgrades, test_timed_spacing

D=ROOT/'build/replay'
HEADER="""`timescale 1ns/1ps
module tt_um_transducer_top(input [7:0] ui_in,uio_in,
    output [7:0] uo_out,uio_out,uio_oe, input ena,clk,rst_n);
    recording_dut dut(.*);
    integer f;
    reg [15:0] stimulus;
    initial f=$fopen("pins.log","w");
    always @(posedge clk) if(rst_n) begin
        stimulus={ui_in,uio_in};
        #1 $fdisplay(f,"%h %b",stimulus,{uo_out,uio_out,uio_oe});
    end
endmodule
"""


def record():
    D.mkdir(exist_ok=True,parents=True)
    wrapper=D/'instrumented.v'
    wrapper.write_text(HEADER+'\n'.join((ROOT/f).read_text() for f in RTL).replace(
        'module tt_um_transducer_top','module recording_dut'))
    for name,unit in [('legacy',test_slice3_reprog),('learn',test_slice4_lstar),('timed',test_slice5_ltimed)]:
        unit.run(D/name,wrapper)
    test_4lane_concurrent.vectors(D/'four.hex')
    test_slice6_upgrades.vectors(D/'upgrade.hex')
    test_timed_spacing.spacing_vectors(D/'spacing.hex')


def replay(net):
    for path in [D/k/'pins.log' for k in ['legacy','learn','timed']]+[D/(k+'.hex') for k in ['four','upgrade','spacing']]:
        c=Chip(net)
        batch=[]
        def verify():
            got=c.run([(ui,pad,1) for ui,pad,_,_ in batch])
            for i,((ui,pad,mask,want),x) in enumerate(zip(batch,got)):
                assert not (x^want)&mask,(path,c.cycles-len(batch)+i,hex(x),hex(mask),hex(want))
            batch.clear()
        try:
            with path.open() as f:
                for line in f:
                    if path.suffix=='.log':
                        stimulus,outs=line.split()
                        ui,pad=divmod(int(stimulus,16),256)
                        mask=int(outs.translate(str.maketrans('0xz','100')),2)
                        want=int(outs.replace('x','0').replace('z','0'),2)
                    else:
                        ui,pad,mask,want=(int(v,16) for v in line.split())
                    batch.append((ui,pad,mask,want))
                    if len(batch)==8192: verify()
            if batch: verify()
            assert c.cycles>1000
            print(path.relative_to(D),'clocks',c.cycles,'PASS',flush=True)
        finally:
            c.close()


if __name__=='__main__':
    if len(sys.argv)==1: record()
    else: replay(sys.argv[1])
