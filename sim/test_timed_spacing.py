"""Cycle-level host, DTC readback and paced launch regression for cold tables."""
from compiler.runtime import configure,eq,hot_word,write_word,packet
from model.transducer_sim import pack_word
from model.runtime import RuntimeLane,EqEngine
from sim.test_4lane_concurrent import Pins
from sim.bench import bench,ROOT


def spacing_vectors(path):
    with path.open("w") as f:
        p=Pins(f)
        p.send(packet(0)+configure(1,mask=4,idle=0)+configure(2,mask=4,oracle=True,split=True))
        ram=[0]*512
        for b in range(2):
            key=7+8*b
            ram[key]=pack_word(0,pin_cmd=b+1,dtc_tap=11+9*b,event_mask=4)
            p.send(hot_word(1,b,key,ram[key])+write_word(2,key,ram[key]))
        for gap in (3,7,11,257):
            for fault in (0,8):
                seed=0xf315
                p.send(packet(0)+packet(13,4,gap.to_bytes(2,'little'))+
                       eq(seed,13,paced=True)+packet(1))
                fz=EqEngine(seed,13,paced=True,spacing=gap)
                peer=RuntimeLane(ram,cfg_init_mask=4,cfg_oracle_mode=True,compare_retire_only=True)
                for t in range(14*gap+4):
                    y=fz.pin^int(fault==fz.steps and fault!=0)
                    # CSR samples the pre-edge registers. Pins reflect post-edge values.
                    cmd,reply=[(0xed,peer.tap_q),(0xe0,fz.steps),(0xe4,fz.value&255),
                               (0xe5,fz.value>>8)][t%4]
                    peer.step(y,stimulus=fz.pin,direct=True,token=fz.sent)
                    fz.step(y)
                    p.tick(cmd,192|y<<5,0xff11ff,
                           reply<<16|int(fz.halted)<<12|fz.pin<<8|17)
                    assert fz.halted==(peer.witness is not None)
                assert fz.steps==(fault or 13)
                for j in range(4):
                    p.read(0x82+16*j,(peer.witness or 0)>>(8*j))


def test_spacing(tmp_path):
    spacing_vectors(tmp_path/'pins.hex')
    bench(tmp_path,'tb_pins')


if __name__=='__main__':
    d=ROOT/'build/spacing'
    d.mkdir(exist_ok=True,parents=True)
    test_spacing(d)
