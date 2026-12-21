from compiler.slice6 import protected_field
"""One routed Verilator process. All comparisons use observed external pins."""
import json,sys,re
from pathlib import Path
from sim.fastpins import Chip
from sim.test_protocol_gauntlet import check as host
from sim.test_bursts import check as bursts
from sim.test_live import recover
from compiler.protocols.fields import cases,ms
from compiler.protocols.bursts import compile_burst
from compiler.protocols.wires import unpack, read, bits, octets
from compiler.slice6 import csr
from compiler.runtime import packet,configure,eq
from verification.decoders.fields import decode
from verification.decoders.analyze import crc,octets as decode_octets


def live(c,source,usb):
    dt=40 if usb else 60
    c.send(packet(0)+csr(0,41,0)+eq(1,0,enable=False)+configure(1)+
           protected_field(len(source),usb)+csr(0,48,dt-1)+packet(1))
    # Submit subsequent bytes halfway into each group of eight bits.
    # Stuffing increases airtime, so wait for space between later pushes.
    data=[sum(v<<i for i,v in enumerate(source[j:j+8])) for j in range(0,len(source),8)]
    c.send(csr(0,50,data[0]))
    cap=[]
    for k in range(180):
        inputs=[]
        if len(data)>1 and k%8==4:
            inputs=[(b,129+64*cmd,1) for cmd,b in csr(0,50,data.pop(1))]
        inputs+=[(0,1,dt-len(inputs)-2),(220,193,1),(49,129,1)]
        out=c.run(inputs)
        status=(out[-1]>>16)&255
        assert not status&64
        assert all(y&1 and not y>>24&1 for y in out)
        assert len({y>>8&1 for y in out})==1
        if status&128:break
        cap.append((out[0]>>8&1,dt))
    else:raise AssertionError('timeout')
    raw=recover([x for x,t in cap],usb)
    width=(5 if len(source)==11 else 16) if usb else 15
    assert raw[:-width]==source
    assert crc(raw,width,{5:20,16:40961,15:0x4599}[width],(1<<width)-1 if usb else 0,usb)=={5:6,16:0xb001,15:0}[width]
    assert read(c,0,51)==decode_octets(raw[-8:])[0]
    return cap


def export(root,name,cap,lanes):
    path=root/(re.sub('[^a-z0-9]+','_',name.lower()).strip('_')+'.vcd')
    with path.open('w',encoding='ascii') as f:
        print('$timescale 1 ps $end\n$scope module frozen $end',file=f)
        for i in range(lanes):
            print(f'$var wire 1 {chr(65+i)} L{i} $end',file=f)
        print('$upscope $end\n$enddefinitions $end',file=f)
        t=0
        for level,cycles in cap:
            print('#'+str(round(t*1e6/60)),file=f)
            for i in range(lanes):print(str(level>>i&1)+chr(65+i),file=f)
            t+=cycles
        print('#'+str(round(t*1e6/60)),file=f)
    return path.name


def cam_spi(c):
    from compiler.runtime import link, hot_word, write_word
    from model.transducer_sim import pack_word
    setup=packet(0)+csr(0,41,0)+csr(0,47,0)+csr(0,35,0)+eq(1,0,enable=False)
    setup+=configure(1,source=1,mask=2,idle=0)+link(1,fast=True)
    # Preload bit zero. Two synchronizer clocks after each rising edge,
    # issue the new bit on the falling edge. Check both setup clocks.
    for i in range(4):
        state,fall=divmod(i,2)
        addr=16*state+(3 if fall else 10)
        word=pack_word(state^(1-fall),pin_cmd=1+(state^(1-fall)),event_mask=2)
        setup+=write_word(1,addr,word)+hot_word(1,i,addr,word)
    c.send(setup)
    c.run([(0,0,5)])
    c.send(packet(1))
    clk=[1,1,0,0]*64
    out=c.run([(0,b*2,1) for b in clk])
    assert all(v&1 for v in out)
    cap=[(b*2+(v>>8&1),1) for b,v in zip(clk,out)]
    sample=[x&1 for x,_ in cap[::4]]
    assert sample==bits(0x55,8,True)*8
    assert all((cap[i-1][0]&1)==(cap[i-2][0]&1)==(cap[i][0]&1) for i in range(4,len(cap),4))
    return cap


def check(net='build/routed.v',trials=4):
    c=Chip(net)
    root=Path('build/fields')
    root.mkdir(exist_ok=True)
    rows={}
    captures={}
    def record(name,kind,lanes,entries,cam,rate,cap):
        assert name not in rows and cap
        captures[name]=cap
        rows[name]=dict(mode=kind,lanes=lanes,sram=entries,cam=cam,rate=rate,
                        vcd=export(root,name,cap,2 if name=="15 MHz SPI response" else lanes),decoder='PASS')
    try:
        scores,captures=host(net,int(trials),c)
        # Fixed-vector records are regression-only on the archived player.
        active=c
        from sim.retired import playback
        c=playback()
        records=bursts(None,int(trials),c)
        for name,(frames,n,lanes,rate,cam) in scores.items():
            if name in ('CAN','USB LS','UART parity'):continue
            if name in records:
                x=records[name]
                record(name,'Fixed Waveform Playback',x['lanes'],x['rows'][0],0,x['rate'],x['capture'])
            else:
                record(name,'Host-framed',lanes,0,cam,rate,captures[name])
        for name,lanes,rate,wave in cases():
            words,header=compile_burst('I2C' if name=='SMBus PEC' else name,lanes,wave)
            if name=='SWD turnaround':
                from compiler.runtime import write_word
                # Master releases DIO during both turnaround periods and the
                # target response. The fourth physical pad carries target data.
                words=[(word&~255)|((2 if v&8 else 6 if v&4 else 3)<<4)|
                        (v&2)|((v&1)<<2 if v&4 else v&1) for word,(v,t) in zip(words,wave)]
                header=packet(0)+configure(7)+csr(0,41,1)
                for pc,w in enumerate(words):header+=write_word(1,pc,w)
                header+=packet(1)
            c.send(header)
            out=c.run([(0,4,2)]+[(0,4,t) for x,t in wave]+[(0,4,1)])
            capture=[]
            for y,(level,t) in zip(out[1:-1],wave):
                oe,value=unpack(y),unpack(y>>8)
                assert not unpack(y>>24)
                if name=='SMBus PEC':
                    assert value==0 and (15^oe)==level
                    value=15^oe
                elif name=='SWD turnaround':
                    assert oe==(2 if level&8 else 6 if level&4 else 3)
                    value=(value&2)|int(bool(value&5))
                else:
                    assert oe==(1<<lanes)-1 and value==level
                capture.append((value,t))
            assert read(c,0,41)==3
            decode(name,capture)
            record(name,'Fixed Waveform Playback',3 if name=='SWD turnaround' else lanes,len(words),0,rate,capture)
        c.close()
        c=active
        for ext in (False,True):
            field=[0]+ms(0x155,11)+([1,1]+ms(0x11223,18)+[0,0,0] if ext else [0,0,0])+ms(4,4)
            for j in [0,1]:
                src=field+ms(0x00ff5aa5^(j<<8),32)
                cap=live(c,src,False)
                if not j:original=cap
                else:assert cap!=original
            record('CAN 2.0B' if ext else 'CAN 2.0A','Live FIFO protected field',1,0,0,1000000,cap)
        token=live(c,bits(0x523,11),True)
        export(root,'USB token',token,1)
        data=live(c,octets(bytes.fromhex('ff7f005ac3')),True)
        record('USB LS','Live FIFO protected field',1,0,0,1500000,data)
        record('15 MHz SPI response','CAM 1-cycle reactive',1,4,4,15000000,cam_spi(c))
        assert len(rows)>=35
        (root/'waves.json').write_text(json.dumps(captures))
        (root/'results.json').write_text(json.dumps(rows,indent=2))
        print('PASS',len(rows),'distinct exercises, clocks',c.cycles)
        return rows
    finally:
        c.close()


def test_protocol_gauntlet_35_native(native_rtl):
    assert len(check(None))==42


if __name__=='__main__':
    check(*sys.argv[1:])
