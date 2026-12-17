"""Pin-only transcript for four simultaneous lanes and on-chip counterexamples."""
from random import Random
from pathlib import Path
from compiler.runtime import configure, packet, link, eq, hot_word, spi_clock, load_table, write_word
from compiler.table_asm import build_uart_tx_table,build_uart_rx_table,build_spi_mode0_table
from model.runtime import RuntimeLane, EqEngine
from model.transducer_sim import pack_word
from sim.bench import ROOT, bench


class Pins:
    def __init__(self,f):
        self.f=f

    def tick(self,ui=0,uio=1,mask=0,want=0):
        print(f'{ui:x} {uio:x} {mask:x} {want:x}',file=self.f)

    def send(self,stream):
        for c,b in stream:
            self.tick(b,129+c*64)

    def read(self,cmd,value):
        self.tick(cmd,193,0xff0000,(value&255)<<16)


def concurrent(p,n):
    rng=Random(305)
    tables=[build_uart_tx_table(16),build_uart_rx_table(16),build_spi_mode0_table(16),spi_clock(16)]
    cfg=[dict(mask=4),dict(mask=2,drive=False),dict(mask=4,msb=True,source=1,idle=0),
         dict(mask=4,idle=0,source=3,cs=True)]
    p.send(packet(0))
    gs=[]
    for i,(t,c) in enumerate(zip(tables,cfg)):
        p.send(load_table(1<<i,t))
        p.send(configure(1<<i,**c))
        gs.append(RuntimeLane(t.words,cfg_init_mask=c['mask'],cfg_shift_msb_first=c.get('msb',False),
                              idle_pin=c.get('idle',1),cfg_drive=c.get('drive',True)))
    p.send(packet(1))
    for _ in range(n):
        byte,peer=rng.randrange(256),rng.randrange(256)
        for t in range(176):
            m=(peer>>(7-min(7,max(0,(t-7)//16))))&1
            a,b,c,d=gs
            data=a.pin_level
            clk=d.pin_level
            ui,ctl=(0x4d,192) if t==0 else (byte,128) if t==1 else (0,0)
            if t in (172,173):
                ui,ctl=(0x52 if t==172 else 0x54),192
            for i,g in enumerate(gs):
                g.step((data,data,m,clk)[i],tx=byte if t==1 and i!=1 else None,
                       pop=(i==1 and t==172 or i==2 and t==173))
            assert not any(g.err_flag for g in gs)
            if t==171:
                assert list(b.rx_fifo)==[byte] and list(c.rx_fifo)==[peer]
            cs=int(d.state==0)
            if 7<=t<135:
                assert c.pin_level==byte>>(7-(t-7)//16)&1
                assert d.pin_level==int((t-7)%16>=8)
            assert a.pin_level==(((byte<<1 | 512)>>((t-7)//16))&1 if 7<=t<167 else 1)
            pins=a.pin_level | c.pin_level<<4 | d.pin_level<<5 | cs<<3
            expected=(byte if t==172 else peer)<<16
            p.tick(ui,ctl|data|m<<1|clk<<5,0x39ff|(0xff0000 if t in (172,173) else 0),
                   0x39|pins<<8|expected)
    print(f'concurrent UART TX/RX + full duplex SPI frames={n} errors=0')


def fuzzer(p,fault=93):
    seed,budget=0xa713,257
    p.send(packet(0)+configure(12,drive=False)+configure(1,mask=4,idle=0)+
           configure(2,mask=4,oracle=True,split=True)+link(3,fast=True))
    for b in (0,1):
        w=pack_word(0,pin_cmd=b+1,event_mask=4)
        p.send(write_word(3,b*8+7,w)+hot_word(3,b,b*8+7,w))
    p.send(eq(seed,budget)+packet(1))
    g=EqEngine(seed,budget)
    for i in range(budget+6):
        observed=g.pin ^ (i==fault)
        g.step(observed)
        p.tick(0,observed<<5,0x113d,(g.pin<<8)|(int(g.halted)<<12)|0x11)
    assert g.steps==(fault or budget)
    for j,v in enumerate([g.steps,seed,g.value,int(bool(fault))]):
        p.read(224+2*j,v)
        p.read(225+2*j,v>>8)
    witness=(fault<<16 | 7<<8 | g.pin<<7 | (1-g.pin)<<6) if fault else 0
    for j in range(4):
        p.read(0x82+j*16,witness>>(8*j))
    assert g.trace==EqEngine.replay(seed,g.steps)
    print(f'EQ seed={seed:04x} steps={g.steps} witness={witness:08x} trace_equal=yes')


def upper_pair(p):
    # Reassign the IRQ and monitor pads. Both must be passive in shadow mode.
    p.send(packet(0)+eq(1,0,enable=False)+configure(3,drive=False))
    p.send(configure(12,mask=1,oracle=True,source=0)+link(12,fast=True))
    p.send(hot_word(12,3,13,pack_word(0,pin_cmd=1)))
    p.send(packet(1))
    p.tick(0,1,0xff,0)
    for lane in (4,8):
        for j in range(4):
            p.read(0x80+16*j+lane,0x540>>(8*j))


def vectors(path,n=64):
    with path.open('w') as f:
        p=Pins(f)
        concurrent(p,n)
        fuzzer(p,0)
        fuzzer(p)
        upper_pair(p)
        # Fill just lane 0. All other TX FIFOs must remain ready.
        p.send(packet(0)+configure(15,drive=False)+packet(1))
        for j in range(8):
            p.send(packet(4,1,bytes([j])))
        p.read(0x60,0x82)
        p.read(0x64,0x83)


def run(d,netlist=None):
    d.mkdir(exist_ok=True,parents=True)
    vectors(d/'pins.hex')
    bench(d,'tb_pins',netlist)


def test_four(tmp_path):
    run(tmp_path)


if __name__=='__main__':
    import sys
    run(ROOT/'build'/('four-gates' if len(sys.argv)>1 else 'four'),Path(sys.argv[1]).resolve() if len(sys.argv)>1 else None)
