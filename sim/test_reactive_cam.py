"""Compare a 4-slot hot-edge responder against its identical SRAM table."""
import sys,json
from pathlib import Path
from compiler.runtime import packet,configure,hot_word,write_word,link
from compiler.protocols.wires import read
from model.transducer_sim import pack_word
from sim.fastpins import Chip


def run(net=None):
    c=Chip(net)
    cases=[]
    try:
        for enabled,spacing in [(False,3),(True,3),(True,1)]:
            h=packet(0)+configure(1,source=1,mask=2,idle=0)+link(1,fast=True)
            for i in range(4):
                state,fall=divmod(i,2)
                key=16*state+(3 if fall else 10)
                word=pack_word(state^fall,pin_cmd=1 if fall else 2,event_mask=2)
                h+=write_word(1,key,word)+hot_word(1,i,key,word,enabled)
            c.send(h)
            c.run([(0,0,4)])
            c.send(packet(1))
            count=4096
            bits=[(j//spacing+1)%2 for j in range(count*spacing)]
            output=c.run([(0,b*2,1) for b in bits+[0]*5])
            assert all(y&1 for y in output)
            observed=[(y>>8)&1 for y in output]
            # Two synchronizer stages precede the issue edge.
            misses=sum(observed[2+j*spacing]!=bits[j*spacing] for j in range(count))
            latency=2 if enabled else 4
            assert observed==[0]*latency+bits+[0]*(5-latency)
            assert misses==(0 if enabled else count)
            assert read(c,0,24)==3
            print('CAM',4*enabled,'spacing',spacing,'edges',count,'turnaround misses',misses,
                  'post-sync clocks',latency-1)
            cases.append(dict(enabled=enabled,spacing=spacing,misses=misses,count=count,
                capture=[[x+2*y,1] for x,y in zip(bits[:96],observed)]))
        Path('build/cam-'+(Path(net).stem if net else 'rtl')+'.json').write_text(json.dumps(cases))
    finally:
        c.close()


def test_reactive_cam_native(native_rtl):
    run()


if __name__=='__main__':
    run(*sys.argv[1:])
