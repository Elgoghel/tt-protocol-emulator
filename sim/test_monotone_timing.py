"""Exercise both physical candidates with pinned Liberty path delays."""
from model.monotone_timing_opt import Chain,clamp
from model.subcycle import *
from sim.test_subcycle_macros_corner import models,execute,EXP,file_for,ROOT
import os,json,sys
from pathlib import Path

TB="""`timescale 1ps/1fs
module tb;
reg clk=0,rst=1,cal=0,launch=FALL,replica=FALL,en=0,update=0;
reg [11:0] cmd=0;
reg [4:0] sector=0;
reg [7:0] fraction=0;
wire [3:0] k;
wire [2:0] tap;
wire [7:0] scale,sel;
wire wave,valid,dirty,s,r;
wire [15:0] delta;
tt_sector_clamp a(clk,rst,cal,launch,replica,1'bFALL,2'dSPAN,sector,fraction,k,tap,s,r);
tt_chain_ring b(.clk(clk),.rst_n(rst),.enable(en),.launch(launch),.falling(1'bFALL),
.measure(cal),.update(update),.ds(1'b1),.event_edge(replica),.command(cmd),.wave(wave),
.scale(scale),.selected(sel),.interval(delta),.valid(valid),.dirty(dirty));
integer i;
realtime ts,tr;
always @(s) ts=$realtime;
always @(r) tr=$realtime;
initial begin
 #1 rst=0; #60000 clk=1; #1 clk=0;rst=1;
 replica=!replica;#40000;
 cal=1;launch=!launch;#16666.7 clk=1;#1 clk=0;cal=0;launch=!launch;
 #60000;
 $display("K %d %d",k,scale);
 for(i=0;i<8192;i=i+1) begin
  sector=i>>8;fraction=i;#1;
  if(tap!==((i%256)*k>>8)) $fatal;
  if(fraction==0 || fraction==255) begin
   #60000 launch=!launch;#60000;
   $display("A %f",ts-tr);
   launch=!launch;#60000;
  end
 end
 en=1;update=1;
 for(i=0;i<4096;i=i+1) begin
  cmd=i;if(i==100) en=0;#16665.7 clk=1;#1 clk=0;
  $display("B %d %d %d %d %d",sel,delta,valid,dirty,b.pair);
 end
 $finish;
end
endmodule
"""


def test_corners():
    d=ROOT/'build/monotone_final'
    d.mkdir(parents=True,exist_ok=True)
    src=sorted(EXP.glob('tt_*.v'))
    for c in LIB:
        for f in (0,1):
            span,coarse,step=delays(c,f)
            (d/'tb.v').write_text(TB.replace('FALL',str(f)).replace('SPAN',str(span)))
            execute(['iverilog','-gspecify','-g2012','-s','tb','-o','run','tb.v',*src,*models(d,c)],d)
            out=execute(['vvp','run'],d).splitlines()
            _,k,scale=out[0].split()
            assert int(k)==clamp(int(coarse/step)),out[:4]
            assert int(scale)==int(T/arc(c,'buf_1','fall' if f else 'rise')),out[:4]
            a=[float(line.split()[1]) for line in out if line.startswith('A ')]
            assert len(a)==64 and all(abs(t-((i//2)*coarse+i%2*(int(k)-1)*step))<.1 for i,t in enumerate(a))
            assert all(y>x for x,y in zip(a,a[1:]))
            ctrl=Chain(int(scale))
            for i,line in enumerate(l for l in out if l.startswith('B ')):
                sel,delta,valid,dirty,pair=map(int,line.split()[1:])
                assert sel==ctrl.update(i)
                if i==99: assert valid
                assert (valid,dirty)==(ctrl.check(delta) if pair else (False,False))
            assert i==4095 and not valid
            print(c,f,'K',k,'scale',scale,'31 boundaries + 4096 DS cycles PASS')


def synth(lib):
    d=ROOT/'build/monotone_final'
    src=sorted(EXP.glob('tt_*.v'))
    for top in ['tt_sector_clamp','tt_chain_ring']:
        execute(['verilator_bin.exe' if os.name=='nt' else 'verilator','--lint-only','-Wall','--top-module',top,*src,*models(d,None)],d)
        script=f'read_liberty -lib "{(lib/file_for("TT")).as_posix()}"; read_verilog -sv '+ ' '.join(f'"{f.as_posix()}"' for f in src)
        execute(['yosys','-ql',top+'.log','-p',script+f'; synth -flatten -top {top}; check -assert; write_json out.json'],d)
        cells=json.loads((d/'out.json').read_text())['modules'][top]['cells'].values()
        print(top,'logic',sum(x['type'].startswith('$_') for x in cells),'PDK',sum(x['type'].startswith('sg13') for x in cells))


if __name__=='__main__':
    test_corners()
    synth(Path(sys.argv[1]))
