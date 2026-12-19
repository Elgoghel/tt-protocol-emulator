"""Run generated Verilog against independent fixture outputs and the routed implementation."""
import json
import random
import subprocess
import tempfile
from pathlib import Path
from compiler.ltimed_xray import access
from compiler.slice6 import csr
from compiler.runtime import packet
from compiler.protocols.wires import read
from sim.device_xray import delays
from sim.device_fixtures import fixtures
from sim.deep_devices import Device
from sim.fastpins import Chip
from sim.test_slice6_deep_xray import Setup
from .recover import ROOT, emit, verify


def sweep(adapter, m, accepts, phases):
    adapter.program(m,False)
    curves=delays()
    result=[]
    for q,prefix in access(m).items():
        for bit in range(2):
            word=prefix+str(bit)
            hits={key:[] for key in curves}
            for tap in range(64):
                adapter.c.send(packet(0)+csr(1,33,32+q)+csr(1,32,4*tap))
                assert adapter.trial(word) is None
                actual=read(adapter.c,1,28)
                assert actual==4*tap
                for key,curve in curves.items():
                    for coarse in phases:
                        t=coarse+curve[actual//4]
                        hits[key].append((t,accepts(word,t)))
            row={}
            for key,raw in hits.items():
                points=sorted(raw)
                good=[t for t,ok in points if ok]
                assert good and not points[0][1] and not points[-1][1]
                assert all(ok==(good[0]<=t<=good[-1]) for t,ok in points)
                row[key]=[good[0],good[-1]]
            result.append(row)
    return result


def cosim(adapter,obs,seed):
    name=adapter.peer.name
    module,cert=emit(name,obs)
    verify(json.loads((ROOT/(module+'.json')).read_bytes()))
    m=cert['machine']
    adapter.program(m,False)
    rng=random.Random(seed)
    words=set()
    lines=[]
    while len(words)<2000:
        word=format(rng.getrandbits(31),'031b')
        if word in words or word in adapter.used:
            continue
        words.add(word)
        # trial asserts every emulated reply against a fresh behavioral run.
        assert adapter.trial(word) is None
        adapter.reset()
        for i,b in enumerate(word):
            y=adapter.peer.step(int(b),int(word[i-1]) if i else 0)
            lines.append(str(2*int(b)+y))
    n=len(lines)
    bench=f"""module tb;
  reg clk=0, rst_n=0, symbol=0;
  wire reply;
  reg [1:0] stimulus [0:{n-1}];
  integer i;
  {module} dut(.clk(clk),.rst_n(rst_n),.symbol(symbol),.reply(reply));
  initial begin
    $readmemh("pins.hex",stimulus);
    for(i=0;i<{n};i=i+1) begin
      if(i%31==0) begin rst_n=0; #1 clk=1; #1 clk=0; rst_n=1; end
      symbol=stimulus[i][1]; #1 clk=1; #1 clk=0;
      if(reply!==stimulus[i][0]) $fatal(1,"Mismatch at %0d",i);
    end
    $display("PASS {module} 2000 transactions {n} symbols");
    $finish;
  end
endmodule
"""
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        (d/'pins.hex').write_text('\n'.join(lines)+'\n')
        (d/'tb.v').write_text(bench)
        path=(ROOT/(module+'.v')).resolve()
        subprocess.run(['yosys','-q','-p',
                        f'read_verilog "{path.as_posix()}"; synth -top {module}; check -assert'],
                       cwd=d,check=True)
        subprocess.run(['iverilog','-g2012','-s','tb','-o','check.vvp',
                        (ROOT/(module+'.v')).resolve(),'tb.v'],cwd=d,check=True)
        subprocess.run(['vvp','-N','check.vvp'],cwd=d,check=True)
    print(name,'states',len(m),'pairs',len(cert['pairs']),'common eye ps',cert['intersection_ps'],flush=True)
    return dict(name=name,transactions=len(words),symbols=n,mismatches=0,states=len(m),
                pairs=len(cert['pairs']),common_eye_ps=cert['intersection_ps'])


def run():
    folder=Path('docs/signoff8')
    devices=json.loads((folder/'device-results.json').read_bytes())
    curves=delays()
    results=[]
    for peer in [*fixtures(),Device('D'),Device('E')]:
        chip=Chip('build/routed.v')
        try:
            a=Setup(chip,peer)
            if peer.name in devices:
                data=devices[peer.name]
                windows=[None]*(len(data['machine'])*2)
                for q,b,tap,margin,edges in data['eyes']:
                    windows[2*q+b]={key:[curves[key][i],curves[key][j]] for key,(i,j) in edges.items()}
                source='archived 64-tap lane 0 SDF readback and fixture windows'
            else:
                data=json.loads((folder/f'probes-{peer.name}.json').read_bytes())
                # The legacy fixtures express times in units of their original quantum.
                # External epoch shifts extend the modeled probe range beyond one chain.
                phases=list(range(0,15001,2500))
                windows=sweep(a,data['machine'],lambda word,t:peer.sample(word,t/data['quantum'],0),phases)
                source='64-tap SDF readback with simulated external epochs 0..15000 ps by 2500 ps'
            assert data['period']==a.t
            obs=dict(machine=data['machine'],period=a.t,windows=windows,source=source)
            results.append(cosim(a,obs,'independent31-'+peer.name))
        finally:
            chip.close()
    (ROOT/'fixtures.json').write_bytes((json.dumps(results,indent=2)+'\n').encode())


if __name__=='__main__':
    run()
