"""Run the actual structural islands with corner-specific transport models."""
from pathlib import Path
import subprocess
import json
from collections import Counter
from model.subcycle import Controller,delays,survey,nominal
from model.tdc_physics_opt import LIB,LOAD,T
from model.ihp_liberty import extract,file_for
from sim.bench import ROOT

from sim.retired import archived
archived("src/experimental/subcycle_constraints.sdc")
for unit in ("tt_chain_ring","tt_sector_clamp","tt_subcycle_32x8_macro","tt_subcycle_ring11_macro"):
    EXP=archived("src/experimental/"+unit+".v").parent
TOPS=['tt_subcycle_32x8_macro','tt_subcycle_ring11_macro']


def models(d,c):
    files=[]
    for name,pin,expr in [('buf_1','X','A'),('dlygate4sd1_1','X','A'),
                          ('inv_1','Y','!A'),('nand2_1','Y','!(A && B)')]:
        fn='sg13cmos5l_'+name
        f=d/(fn+'.v')
        ins='A,B' if name=='nand2_1' else 'A'
        paths=[]
        if c:
            for x in ins.split(','):
                cells=LIB[c]
                a=(cells['nand2_1_ps'][x] if name=='nand2_1' else cells['cells_ps'][name])[LOAD]
                paths.append(f"({x} => {pin})=({a['cell_rise']},{a['cell_fall']});")
        spec='specify '+' '.join(paths)+' endspecify' if paths else ''
        f.write_text(f"`timescale 1ps/1fs\nmodule {fn}(input wire {ins},output wire {pin});\n"
                     f"assign {pin}={expr};\n{spec}\nendmodule\n")
        files.append(f)
    return files


def execute(args,d):
    proc=subprocess.run(args,cwd=d,capture_output=True,text=True,timeout=90)
    if proc.returncode:
        raise RuntimeError(proc.stdout+proc.stderr)
    return proc.stdout


def synth(d,lib):
    d.mkdir(exist_ok=True,parents=True)
    for c in LIB:
        assert extract(c,(lib/file_for(c)).read_bytes())==LIB[c]
    import tkinter
    for j,top in enumerate(TOPS):
        src=EXP/(top+'.v')
        cells=models(d,None)
        tool='verilator_bin.exe' if __import__('os').name=='nt' else 'verilator'
        execute([tool,'--lint-only','-Wall','--top-module',top,src,*cells],d)
        script=(f'read_liberty -lib "{(lib/file_for("TT")).as_posix()}"; '
                f'read_verilog -sv "{src.as_posix()}"; synth -top {top}; check -assert; write_json {top}.json')
        execute(['yosys','-ql',top+'.log','-p',script],d)
        m=json.loads((d/(top+'.json')).read_text())['modules'][top]
        kinds=Counter(c['type'] for c in m['cells'].values())
        explicit={k[11:]:v for k,v in kinds.items() if k.startswith('sg13cmos5l_')}
        expected=[dict(buf_1=136,dlygate4sd1_1=40),dict(nand2_1=1,inv_1=10)][j]
        assert explicit==expected,(explicit,kinds)
        # Exercise selection against actual Yosys names in Tcl. These stubs
        # count selected objects and check arc syntax, without simulating STA.
        interp=tkinter.Tcl()
        objects=[name for name,c in m['cells'].items() if c['type'].startswith('sg13cmos5l_')]
        interp.setvar("instances",tuple(objects))
        interp.eval("""
            set locked {}
            set disabled {}
            proc get_cells {args} {return $::instances}
            proc get_full_name {cell} {return $cell}
            proc set_dont_touch {name} {lappend ::locked $name}
            proc set_disable_timing {args} {lappend ::disabled [join $args]}
        """)
        interp.eval((EXP/'subcycle_constraints.sdc').read_text())
        assert set(interp.getvar('locked'))==set(objects)
        assert interp.eval('join $disabled')==('-from A -to Y u_start' if j else '')
        print(top,'lint PASS synthesis PASS',explicit,'other generic',sum(kinds.values())-sum(explicit.values()))


def bench(d,c):
    files=models(d,c)
    rise,fall=[delays(c,f)[0] for f in (0,1)]
    period,nom=nominal(c)
    tb=f"""`timescale 1ps/1fs
module corner;
    reg clk=0, rst=1, en=0, ev=0, cal=0, tx=0, ds=0;
    reg [4:0] phase=0;
    reg [11:0] frac=0;
    reg [7:0] nominal={nom};
    wire [10:0] nodes,r0,r1,enodes;
    wire [15:0] a,b,ec;
    wire valid,dirty,carry,wave;
    wire [4:0] sel,offset;
    wire [11:0] acc;
    tt_subcycle_ring11_macro ring(clk,rst,en,ev,cal,tx,ds,phase,5'd0,frac,nominal,
        nodes,wave,r0,r1,enodes,a,b,ec,valid,dirty,carry,sel,offset,acc);
    reg launch=0,stop=0,fall=0,commit=0,txmode=0;
    reg [7:0] code=0;
    wire signal,reference;
    wire [31:0] coarse;
    wire [7:0] fine,raw,corrected,deskew;
    tt_subcycle_32x8_macro line(clk,rst,launch,stop,fall,2'd{rise},2'd{fall},8'd2,8'd5,
        code,commit,cal,txmode,8'd0,signal,reference,coarse,fine,raw,corrected,deskew);
    integer count=0;
    reg quiet=0;
    always @(nodes) if(quiet) $fatal(1,"oscillation during reset");
    realtime prev,t1,t2;
    always @(posedge nodes[10]) begin
        if(en && rst) begin
            if(count>1 && $abs(($realtime-prev)-{period})>0.1) $fatal(1,"period %f",$realtime-prev);
            count=count+1;prev=$realtime;
        end
    end
    always @(signal) t1=$realtime;
    always @(reference) t2=$realtime;
    task tick;
        begin #8333.35 clk=1; #8333.35 clk=0; end
    endtask
    integer j;
    initial begin
        #10 rst=0; tick;
        quiet=1; repeat(3) begin tick; if(nodes!==11'h555 || wave!==0 || valid!==0) $fatal(1,"reset"); end
        quiet=0;rst=1;en=1;
        repeat(5) tick;
        #317 ev=1; #50 ev=0; cal=1; tick; cal=0;
        if(!valid || count<5 || ^{{a,b,r0,r1,ec,enodes}}===1'bx) $fatal(1,"snapshots");
        $display("EVENT %0d %0d %0d",enodes,offset,ec);
        tx=1;
        for(j=0;j<40;j=j+1) begin
            phase=j%22; frac=(j*901+81)%4096; ds=j>=8;
            nominal=j==20 ? 0 : {nom};
            tick;
            if(r0==0 || r1==0 || wave!==ring.waves[sel]) $fatal(1,"phase");
            $display("DTC %0d %0d %0d %0d %0d %0d %0d %0d",sel,carry,acc,a,b,dirty,nominal,offset);
        end
        rst=0; tick; tick;
        if(nodes!==11'h555 || valid || wave) $fatal(1,"failed stop");
        en=0; rst=1;
"""
    for fall in (0,1):
        span,coarse,fine=delays(c,fall)
        print(f"{c} fall={fall} span={span} coarse={coarse:.4f} ps fine={fine:.4f} ps")
        sector,nf,result=survey(c,fall,1800)
        expected=result+(5 if fall else 2)
        tb+=f"""
        fall={fall}; launch={fall}; stop={fall}; txmode=0; code=0; #40000;
        launch={1-fall}; #1800 stop={1-fall}; #40000;
        if(coarse!==32'd{(1<<sector)-1}) $fatal(1,"coarse %h",coarse);
        code={sector*8}; #20000;
        repeat(2) begin
            launch={fall}; stop={fall}; #40000;
            launch={1-fall}; #1800 stop={1-fall}; #40000;
            if(fine!==8'd{(1<<nf)-1}) $fatal(1,"fine %b",fine);
            cal=!commit;commit=1; tick;
            if(raw!={expected} || deskew!={expected}) $fatal(1,"trim");
        end
        if(corrected!==0) $fatal(1,"deskew");
        commit=0; txmode=1;code={expected+(5 if fall else 2)+19}; #40000;
        launch={fall}; #40000; launch={1-fall}; #40000;
        if($abs(t1-t2-{2*coarse+3*fine})>0.1) $fatal(1,"differential DTC %f",t1-t2);
"""
    tb+='$display("PASS deskew"); $finish; end endmodule'
    (d/'corner.v').write_text(tb)
    execute(['iverilog','-g2012','-gspecify','-s','corner','-o','corner.vvp',
             *files,*(EXP/(top+'.v') for top in TOPS),'corner.v'],d)
    text=execute(['vvp','-N','corner.vvp'],d)
    lines=[l for l in text.splitlines() if l.startswith('DTC ')]
    assert len(lines)==40 and 'PASS deskew' in text
    event,offset,ec=map(int,text.splitlines()[0].split()[1:])
    assert offset==Controller.index(event) and ec>0
    model=Controller(offset=offset)
    for j,line in enumerate(lines):
        sel,carry,acc,a,b,dirty,nominal_count,offs=map(int,line.split()[1:])
        assert (sel,carry,acc)==model.step(j%22,(j*901+81)%4096,j>=8)
        assert abs(b-a-nom)<=1 and dirty==model.dirty(b-a,nominal_count) and offs==offset
    print(f'{c} period={period:.4f} ps halves={nom} snapshots=40 nearest=8 DS=32 dirty=1 deskew=0 codes')


def test_corner(tmp_path):
    for c in LIB:
        bench(tmp_path,c)


if __name__=='__main__':
    import sys
    d=ROOT/'build/corner'
    d.mkdir(parents=True,exist_ok=True)
    if len(sys.argv)>1:
        synth(d,Path(sys.argv[1]).resolve())
    test_corner(d)
