"""Fixed Waveform Playback. No UI writes, clock strobes or commands between GO and end of burst."""
from pathlib import Path
import json, random, sys
from compiler.protocols.bursts import compile_burst, programs
from compiler.protocols.wires import unpack, read
from model.vector_tx import VectorTx
from verification.decoders import analyze as a
from sim.fastpins import Chip


def decode(name, cap, data, stretch):
    if name=='UART 8N1':
        assert a.uart(cap,60)==data
    elif name=='SPI 0':
        for j, frame in enumerate(a.group(cap,18)):
            assert a.spi(frame,0,3)==tuple(data[j*2:j*2+2])
    elif name=='I2C':
        for j, frame in enumerate(a.group(cap,60)):
            assert a.i2c(frame)==(82,data[j],0,stretch)
    elif name=='1-Wire':
        assert a.one(cap)==bytes([51])+data[:7]
    elif name=='CAN':
        assert a.can(cap)==(341,data)
    elif name=='USB LS':
        split=cap.index((0,80))+2
        assert a.usb(cap[:split])==0x523 and a.usb(cap[split:])==data
    elif name=='WS2812B':
        assert a.leds(cap)==data[:6]
    elif name=='JTAG':
        assert a.tap(cap,3)==(int.from_bytes(data[:4],'little'),int.from_bytes(data[4:],'little'))
    else:
        raise AssertionError(name)


def check(net=None, trials=16, shared=None):
    c=shared or Chip(net)
    rng=random.Random(610)
    records={}
    try:
        for trial in range(trials):
            data=bytes([0,255])+rng.randbytes(6)
            for name, lanes, wave, rate in programs(data):
                words, header=compile_burst(name,lanes,wave)
                c.send(header)
                ref=VectorTx(words)
                # Drive only the external clock-stretch peer and SPI return.
                rows=[(0,4,2)]
                tags=[]
                stretch=rng.randrange(12,211)
                for i,(level,t,*wait) in enumerate(wave):
                    if wait and i%59==15:
                        rows += [(0,0,stretch),(0,4,2)]
                        tags += [True,False]
                    else:
                        rows.append((0,4 | (level>>1&2),t))
                        tags.append(False)
                rows.append((0,4,1))
                # Clock-by-clock model comparison, including high impedance.
                cap=[]
                outputs=c.run(rows)
                for j,((ui,pads,t),value) in enumerate(zip(rows,outputs)):
                    drive=unpack(value)
                    pins=unpack(value>>8)
                    assert not unpack(value>>24)
                    for _ in range(t):
                        exp=ref.tick(pads)
                        assert (drive<<4|pins)==exp,(name,j,drive,pins,exp)
                    if 0<j<len(rows)-1:
                        if name in ('I2C','1-Wire'):
                            assert not pins
                            pins=(15^drive)&(7 if tags[j-1] else 15)
                        cap.append((pins,t))
                assert ref.done and read(c,0,41)==3
                assert read(c,0,42)==ref.samples
                if name=='SPI 0':
                    assert ref.samples==data[-1]
                decode(name,cap,data,stretch)
                rec=records.setdefault(name,dict(lanes=lanes,rate=rate,rows=[],capture=cap,source=data.hex()))
                rec['rows'].append(len(words))
        for k,v in records.items():
            print("Fixed Waveform Playback",k,v['lanes'],min(v['rows']),max(v['rows']),v['rate'],len(v['rows']),'PASS')
        print('total clocks',c.cycles)
        Path('build/bursts-'+(Path(net).stem if net else 'rtl')+'.json').write_text(json.dumps(records))
        return records
    finally:
        if shared is None: c.close()


def test_bursts_native(native_rtl):
    from sim.retired import playback
    c = playback()
    try:
        assert len(check(shared=c))>0
    finally:
        c.close()


if __name__=='__main__':
    check(*sys.argv[1:])
