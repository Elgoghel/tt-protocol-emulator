"""External CSR and pad tests. Repeat the identical transaction on routed SDF."""
from pathlib import Path
import subprocess
from compiler.runtime import packet,configure,hot_word
from compiler.slice6 import csr
from model.transducer_sim import pack_word
from model.subcycle_chain import Subcycle
from sim.bench import ROOT,RTL


def vectors(path,ps=100,timed=False):
    m=Subcycle()
    with path.open('w') as f:
        def row(a=0,b=0,mask=0,want=0,tag=-1):
            print(f'{a:x} {b:x} {mask:x} {want:x} {tag}',file=f)
        def send(stream):
            for c,b in stream:
                row(b,128+c*64)
        def read(reg,value,mask=255):
            row(220,224 if reg==46 else 192)
            row(reg,160 if reg==46 else 128,mask,value&mask,100+reg)
        send(packet(0)+configure(1,mask=2,idle=0,source=3))
        send(hot_word(1,0,10,pack_word(1,pin_cmd=2,event_mask=2)))
        send(hot_word(1,1,19,pack_word(0,pin_cmd=1,event_mask=2)))
        send(csr(0,33,32)+csr(0,43,3)+csr(0,44,1))
        m.start(True)
        for _ in range(236):
            m.step(ps,1800)
            row()
        read(43,11,7 if timed else 255)
        read(44,m.scale,0 if timed else 255)
        read(45,m.skew,0 if timed else 255)
        for i in list(range(32))+[32,33]:
            # Last two shots test deskew and true bypass.
            send(packet(0)+csr(0,43,1 if i<32 else 3 if i==32 else 0))
            send(csr(0,32,(i%32)*8 if i<32 else 248)+packet(1))
            for _ in range(6):row()
            for _ in range(10):row(b=32,tag=i)
            read(46,i if i<32 else max(0,31-m.skew) if i==32 else 0,
                 0 if timed and i==32 else 255)
            for _ in range(10):row(tag=i)
        send(packet(0))


def replay(d,ps=100,timed=False,cliff=False,sdc_host=False):
    d.mkdir(parents=True,exist_ok=True)
    vectors(d/'chain.hex',ps,timed)
    src=['-gspecify','-DPOST','dut.v'] if timed else [f'-DSC_PS={ps}',*[ROOT/x for x in RTL]]
    if sdc_host:
        src=['-DSDC_HOST',*src]
    if cliff:
        src=['-DCLIFF',*src,ROOT/'test/hidden_window.v']
    subprocess.run(['iverilog','-g2012','-DFUNCTIONAL','-DSIM','-s','tb_chain',
        '-o','chain.vvp',*src,*sorted((ROOT/'test/sram_model').glob('*.v')),ROOT/'test/tb_chain.v'],cwd=d,check=True)
    sim=subprocess.run(['vvp','-N','chain.vvp'],cwd=d,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    (d/'chain.log').write_text(sim.stdout)
    assert sim.returncode==0 and 'PASS' in sim.stdout and 'WARNING' not in sim.stdout,sim.stdout[-800:]
    if timed:
        status=int(sim.stdout.split('csr 43 ')[1].split()[0])
        assert status in (11,19)
        print('Calibration', 'VALID' if status==11 else 'RANGE ERROR')
    if cliff:
        windows=[list(map(int,l.split()[1:])) for l in sim.stdout.splitlines() if l.startswith('window ')]
        assert sorted((i,j) for i,j,*_ in windows)==[(i,j) for i in range(32) for j in (0,1)]
        recovered={(late-edge,edge-early-1) for _,_,edge,late,early in windows}
        print('Receiver setup/hold recovered ps',recovered,'edges',len(windows))
        assert recovered=={(137,83)}
    return sim.stdout


def test_tx_cycle_model(tmp_path):
    from random import Random
    rng=Random(701)
    m=Subcycle()
    with (tmp_path/'tx.hex').open('w') as f:
        for enable in (0,1):
            for i in range(2048):
                run=int(i>0 and i%127!=0)
                pin=int(i%9>3)
                drive=rng.randrange(2)
                fine=rng.randrange(256)
                pad,oe=m.tx(pin,drive,fine,enable,run,1)
                print(enable,run,pin,drive,fine>>3,pad,oe,m.selected,file=f)
    (tmp_path/'tx.v').write_text("""
module txcheck;
    reg clk=0,rst_n=0,run=0,tx=0,oe=0,en=0;
    reg [4:0] fine=0;
    wire pad,out_en;
    wire [4:0] sel;
    tt_subcycle_chain dut(.clk(clk),.run(run),.rst_n(rst_n),.write_cfg(!run),
      .control({1'b0,en}),.start(1'b0),.permit(1'b1),.tx(tx),.oe(oe),.loop_in(1'b0),
      .fine(fine),.pad(pad),.pad_oe(out_en),.selected(sel));
    integer fd,i=0,a,b,c;
    initial begin
        #10 clk=1; #10 clk=0; rst_n=1;
        fd=$fopen("tx.hex","r");
        while($fscanf(fd,"%d %d %d %d %d %d %d %d",en,run,tx,oe,fine,a,b,c)==8) begin
            #10 clk=1; #10 clk=0;
            if({pad,out_en,sel}!=={a[0],b[0],c[4:0]}) $fatal(1,"row %d",i);
            i=i+1;
        end
        if(i!=4096) $fatal(1,"short run");
    end
endmodule
""")
    subprocess.run(['iverilog','-g2012','-o','tx.vvp',ROOT/'src/tt_subcycle_chain.v','tx.v'],cwd=tmp_path,check=True)
    subprocess.run(['vvp','-N','tx.vvp'],cwd=tmp_path,check=True)


def test_subcycle(tmp_path):
    for ps in [94,133,218]:
        log=replay(tmp_path,ps)
        for edge in ('rise','fall'):
            delays=[int(l.split()[2]) for l in log.splitlines() if l.startswith(edge+' ')]
            assert delays==[ps*(i+1) for i in range(32)]+[ps*(32-(8333//ps-6533//ps)),0],delays
