"""One Icarus compile and one continuous simulation, using only chip pins."""
from pathlib import Path
import random
import shutil
import subprocess
import os

from compiler.runtime import configure, load_table, packet, spi_clock, write_word
from compiler.table_asm import (build_uart_tx_table, build_uart_rx_table,
    build_spi_mode0_table, build_open_drain_tx_table, build_open_drain_rx_table)
from model.runtime import RuntimeLane
from model.transducer_sim import pack_word

ROOT = Path(__file__).resolve().parents[1]


class Stream:
    def __init__(self, file):
        self.file = file
        self.mode = self.peer = 0
        self.n = 0

    def tick(self, ui=0, ctl=0, reply=0, mask=0, pins=0, pm=0):
        self.file.write(bytes([ui, ctl, self.mode, self.peer, reply, mask, pins, pm]).hex()+'\n')
        self.n += 1

    def send(self, pairs):
        for cmd, b in pairs:
            self.tick(b, 0x80 | cmd << 6)

    def load(self, mode, a, b, ca, cb):
        self.mode = 0
        self.tick(0, 192, pins=0, pm=0xe0)
        self.send(load_table(1, a))
        self.send(load_table(2, b))
        self.send(configure(1, **ca))
        self.send(configure(2, **cb))
        for _ in range(4):
            self.tick(reply=3,mask=255,pins=0,pm=0xf0)
        self.tick(0x10,192,0x83,255)
        self.mode = mode

    def pop(self, lane, byte):
        self.tick(0x50 | lane, 192, byte, 255)
        self.tick(0x60, 192, 0x83, 255)

    def transfer(self, byte, miso=0):
        # t=0 is the PUSH command, payload accepted at t=1.
        # Independent serial framing expectations, no RTL hierarchy accesses.
        self.peer = miso
        self.tick(0x43 if self.mode==2 else 0x41,192,0x83,255)
        self.tick(byte,128,0x83,255)
        if self.mode == 1:
            frame = (1 << 9) | (byte << 1)
            for t in range(2,171):
                bit = (frame >> ((t-7)//16)) & 1 if 7 <= t < 167 else 1
                self.tick(mask=0x70,pins=0x2c | 3*bit,pm=255)
            self.tick(reply=0x8b,mask=255)
            self.pop(2,byte)
        elif self.mode == 2:
            for t in range(2,141):
                cs = int(t < 4 or t >= 138)
                clk = int(7 <= t < 135 and (t-7)%16 >= 8)
                bit = (byte >> (7-min(7,(t-7)//16))) & 1 if t>=7 else 0
                self.tick(mask=0x70,pins=0xe0 | cs<<3 | clk<<2 | 3*bit,
                          pm=255 if t>=7 else 252)
            self.tick(reply=0x87,mask=255)
            self.pop(1,miso)
        else:
            for t in range(2,255):
                # Transmit start low, eight LSB-first bits, then release.
                bit = ((byte << 1) >> ((t-4)//24)) & 1 if 4 <= t < 220 else 1
                ack = 237 <= t < 249
                self.tick(mask=0x70, pins=(not ack)*4 | 8 | (not bit)*32 |
                          ack*64 | bit | ((bit and not ack)<<1),pm=255)
            self.tick(reply=0x8b,mask=255)
            self.pop(2,byte)

    def shadow(self, rng, fault, table):
        self.mode=0
        self.send(packet(0))
        self.send(configure(1, mask=4, oracle=True, drive=True))
        self.send(configure(2, mask=0, drive=False))
        self.tick(0x10,192)
        self.mode=4
        gold=RuntimeLane(table.words, cfg_init_mask=4, cfg_oracle_mode=True)
        first=None
        for frame in range(3):
            value=rng.randrange(256)
            raw=1<<9 | value<<1
            for t in range(176):
                actual=(raw >> ((t-7)//16)) & 1 if 7 <= t < 167 else 1
                # Clean first frame. Inject one sample on frame two, then a
                # different whole-bit fault to exercise the first-hit latch.
                if fault is not None and ((frame==1 and t==fault) or (frame==2 and 39<=t<55)):
                    actual ^= 1
                gold.step(actual, tx=value if t==1 else None)
                assert not gold.pin_oe
                hit=gold.witness is not None
                if hit and first is None:
                    first=176*frame+t
                ctl=192 if t==0 else 128 if t==1 else 0
                self.tick(0x41 if t==0 else value,ctl|actual,0x83 | (hit<<6),255,
                          pins=hit<<4,pm=0xf0)
        assert first == (None if fault is None else 176+fault)
        for i, b in enumerate((gold.witness or 0).to_bytes(4,'little')):
            self.tick(0x81+i*16,193,b,255,pins=(first is not None)<<4,pm=0xf0)
        print(f"shadow fault={fault} first={first} witness=0x{gold.witness or 0:08x}")


def vectors(path):
    rng=random.Random(0x5103)
    uart=build_uart_tx_table(16)
    with path.open('w',encoding='ascii') as out:
        s=Stream(out)
        s.load(1,uart,build_uart_rx_table(16),dict(mask=4),dict(mask=2,drive=False))
        for _ in range(500):
            s.transfer(rng.randrange(256))
        print("UART 500",s.n)
        s.load(2,build_spi_mode0_table(16),spi_clock(16),
               dict(mask=4,msb=True,source=1,idle=0),
               dict(mask=4,idle=0,source=2,cs=True))
        for _ in range(500):
            s.transfer(rng.randrange(256),rng.randrange(256))
        print("SPI 500",s.n)
        s.load(3,build_open_drain_tx_table(24),build_open_drain_rx_table(24),
               dict(mask=4,idle=None),dict(mask=2,idle=None))
        for _ in range(200):
            s.transfer(rng.randrange(256))
        print("open-drain 200",s.n)
        s.mode=0
        s.send(packet(0))
        s.send(load_table(1,uart))
        for fault in [None, rng.randrange(24,149), 7, 23, 151]:
            s.shadow(rng,fault,uart)
        # High state/address bit, partial-write abort, 1-bit MSB-first TX.
        s.mode=0
        s.send(packet(0))
        s.send(configure(1,state=31,mask=4,bits=1,msb=True))
        s.send(write_word(1,508,pack_word(next_state=30, datapath_op=4, event_mask=1)))
        s.send(write_word(1,493,pack_word(next_state=0,pin_cmd=3)))
        s.send(write_word(1,493,0)[:-1])
        s.send(packet(1))
        s.send(packet(4,1,bytes([128])))
        for _ in range(6):
            s.tick()
        s.tick(pins=32,pm=33)
        # Sample the Lane 0 pad, reflect captured levels on Lane 1. Both
        # busy edges, simultaneous dequeue/refill and overload go through
        # physical I/O and the same IHP SRAMs as the protocol workloads.
        s.mode=4
        s.send(packet(0))
        s.send(configure(1,drive=False))
        s.send(configure(2,mask=2,source=0))
        levels=[0]*512
        levels[3]=pack_word(0,pin_cmd=1,event_mask=2)
        levels[10]=pack_word(0,pin_cmd=2,event_mask=2)
        for addr in (3,10):
            s.send(write_word(2,addr,levels[addr]))
        for bits,overload in [('010'+'0'*14,False),('0101'+'1'*16,False),
                              ('01'*12+'1'*12,True)]:
            s.tick(0,193)
            for _ in range(4):
                s.tick(ctl=1)
            s.tick(0x10,193)
            gold=RuntimeLane(levels,cfg_init_mask=2)
            for b in bits:
                driven=gold.step(int(b))
                s.tick(ctl=int(b),reply=0x83 | (gold.err_flag<<5),mask=255,
                       pins=0x40 | driven<<2,pm=0xf4)
            assert gold.err_flag==overload
            if not overload:
                assert [(t,v) for t,_,v in gold.transitions]==[
                    (4+3*i,int(b)) for i,b in enumerate(bits[:3 if bits[3]=='0' else 4])]
        return s.n


def run(directory, netlist=None):
    directory.mkdir(parents=True,exist_ok=True)
    rows=vectors(directory/'vectors.hex')
    env=os.environ.copy()
    cad=Path(env.get('OSS_CAD_SUITE',Path.home()/'tools'/'oss-cad-suite'))
    if (cad/'bin').is_dir():
        env['PATH']=os.pathsep.join([str(cad/'bin'),str(cad/'lib'),env['PATH']])
    def execute(name,args):
        exe=shutil.which(name,path=env['PATH'])
        assert exe, f"set OSS_CAD_SUITE or install {name}"
        proc=subprocess.run([exe,*map(str,args)],cwd=directory,env=env,
                            capture_output=True,text=True,timeout=600)
        assert proc.returncode==0, proc.stdout+proc.stderr
        return proc.stdout
    sources=[netlist] if netlist else [ROOT/'src/rtl/tt_um_transducer_top.v',ROOT/'src/tt_lane.v',ROOT/'src/tt_period_estimator.v',ROOT/'src/tt_codec.v',ROOT/'src/tt_subcycle_chain.v',ROOT/'src/tt_live.v']
    execute('iverilog',['-g2012','-DFUNCTIONAL','-DSIM','-s','tb_slice3','-o','chip.vvp',
                        *sources,*sorted((ROOT/'test/sram_model').glob('*.v')),ROOT/'test/tb_slice3.v'])
    log=execute('vvp',['-N','chip.vvp'])
    print(log)
    assert f"PASS single run: rows={rows} SPI frames=500" in log


def test_single_binary(tmp_path):
    run(tmp_path)


if __name__ == '__main__':
    import sys
    run(ROOT/'build'/('slice3-gates' if len(sys.argv)>1 else 'slice3'),Path(sys.argv[1]).resolve() if len(sys.argv)>1 else None)
