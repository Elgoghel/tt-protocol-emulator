"""Replay every held-out transaction independently on the recovered HDL."""
import json, subprocess, tempfile
from pathlib import Path
from sim.threshold_switch import Switch
from decompiler.recover import verify,walk
from compiler.ltimed_xray import image


def check(d):
    report=json.loads((d/'switch.json').read_bytes())
    cert=json.loads((d/'recovered_switch.json').read_bytes())
    verify(cert)
    m=cert['machine']
    assert m==report['models'][-1] and image(m)=={int(k):v for k,v in report['sram'].items()}
    assert len(set(report['holdouts']))==len(report['holdouts'])==2000
    peer=Switch()
    pins=[]
    for word in report['holdouts']:
        assert len(word)==31 and word not in report['probes']
        peer.reset()
        expect=walk(m,0,word)[1]
        for x,y in zip(word,expect):
            bit=peer.transfer(int(x))[1]
            assert bit==int(y)
            pins.append(str(2*int(x)+bit))
    with tempfile.TemporaryDirectory() as tmp:
        t=Path(tmp)
        (t/'pins.hex').write_text('\n'.join(pins)+'\n')
        (t/'tb.v').write_text('''module tb;
reg clk=0, rst_n=0, symbol=0;
wire reply;
reg [1:0] data[0:61999];
integer i;
recovered_switch dut(clk,rst_n,symbol,reply);
initial begin
  $readmemh("pins.hex",data);
  for(i=0;i<62000;i=i+1) begin
    if(i%31==0) begin rst_n=0; #1 clk=1; #1 clk=0; rst_n=1; end
    symbol=data[i][1]; #1 clk=1; #1 clk=0;
    if(reply!==data[i][0]) $fatal(1,"Mismatch %d",i);
  end
  $display("PASS 62000 recovered switch symbols");
end
endmodule
''')
        v=(d/'recovered_switch.v').resolve()
        subprocess.run(['yosys','-q','-p',f'read_verilog "{v.as_posix()}"; synth -top recovered_switch; check -assert'],cwd=t,check=True)
        subprocess.run(['iverilog','-g2012','-o','sim.vvp',v,'tb.v'],cwd=t,check=True)
        subprocess.run(['vvp','-N','sim.vvp'],cwd=t,check=True)


if __name__=='__main__':
    check(Path('build/judge'))
