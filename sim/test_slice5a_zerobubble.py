"""Independent per-clock model transcript checked against both compiled lanes."""
from collections import Counter
from random import Random
from compiler.runtime import packet, link, hot_word, configure, write_word
from model.runtime import RuntimeLane
from model.transducer_sim import pack_word
from sim.bench import bench, ROOT


def snapshot(g):
    def pipe(p):
        return 0 if p is None else 1 << (1 - (p[0]-g.cycle))
    val = 0
    for w,b in [(5,g.state),(3,g.mask),(12,g.timer),(5,g.bit_cnt),(1,g.pin_level),
                (1,0),(32,g.tx_shreg),(32,g.rx_shreg),(16,g.crc),(1,g.err_flag),
                (2,len(g.edge_queue)),(2,pipe(g.pending)),(2,pipe(g.spec)),(1,g.emit_sync),
                (1,g.request),(9,g.address if g.request else 0)]:
        val = (val << w) | b
    return val


def vectors(path, cycles=100000):
    rng, counts = Random(592),Counter()
    with path.open('w') as f:
        def send(pairs):
            for c,b in pairs:
                print(f'{b:x} {131+c*64:x} 0 0 0',file=f)

        def start(programs):
            send(packet(0))
            lanes = []
            for i,(words,cam,mask,fast,emit,src) in enumerate(programs):
                mem=[0]*512
                for k,v in words.items():
                    mem[k]=v
                    send(write_word(1<<i,k,v))
                for j in range(4):
                    send(hot_word(1<<i,j,*(cam[j] if j<len(cam) else (0,0)),valid=j<len(cam)))
                send(configure(1<<i,mask=mask,source=i))
                send(link(1<<i,fast=fast,emit=emit,sources=src))
                lanes.append(RuntimeLane(mem,cfg_init_mask=mask,cam=cam,fast=fast,emit=emit))
            send(packet(1))
            return lanes

        def tick(ls,x,y,ui=0,ctl=0,tx=None,linked=False):
            token=ls[0].emit_sync and linked
            for i,g in enumerate(ls):
                spec=g.spec
                g.step((x,y)[i],tx=tx,token=token and i==1)
                counts['cam']+=g.cam_hit
                counts['demand']+=g.request and not g.prefetch
                counts['prefetch']+=g.prefetch
                counts['hit']+=g.spec_hit
                counts['squash']+=bool(spec and not g.spec and not g.spec_hit and g.request)
                counts['token']+=g.retired==7
            print(f'{ui:x} {ctl+x+2*y:x} 1 {snapshot(ls[0]):x} {snapshot(ls[1]):x}',file=f)

        # All four keys have distinct actions. Predict both LAST and EXPIRED.
        words={s*16+p*8+e:pack_word((s+1)%3,pin_cmd=rng.choice([1,2,5,6]),
               timer_reload=rng.randint(3,7),datapath_op=rng.choice([1,5,7]),event_mask=3)
               for s in range(3) for p in range(2) for e in (1,2,3,5)}
        cam=[(k,pack_word(k//16,pin_cmd=5,timer_reload=4,event_mask=3))
             for k in (3,10,19,26)]
        follow={7:pack_word(0,pin_cmd=1,event_mask=4),15:pack_word(0,pin_cmd=2,event_mask=4)}
        ls=start([(words,cam,3,True,True,0),(follow,list(follow.items()),4,True,False,1)])
        x=1
        for _ in range(cycles):
            x ^= rng.random()<0.22
            tick(ls,x,rng.randrange(2),linked=True)
            assert ls[1].retired==7 if ls[1].cam_hit else not ls[1].retired
        assert all(v>0 for v in counts.values()), counts
        print('fuzz clocks',cycles,dict(counts))
        # SPI CPOL=0, sampled SCLK falling launches next MISO bit.
        # Legacy and accelerated lanes see the same FIFO word and clock.
        for half in (3,2,1):
            spi={p*8+4:pack_word(1,datapath_op=4,event_mask=2) for p in (0,1)}
            spi.update({19:pack_word(1,pin_cmd=3,datapath_op=2,event_mask=2),
                        26:pack_word(1,event_mask=2)})
            ls=start([(spi,list(spi.items()) if fast else [],4,fast,False,0)
                      for fast in (False,True)])
            tick(ls,1,1,67,192)
            tick(ls,1,1,165,128,165)
            for _ in range(8):
                tick(ls,1,1)
            seq=[[],[]]
            for t in range(16*half+18):
                b=min(1,t//(16*half)) or (t//half)%2
                tick(ls,b,b)
                for j,g in enumerate(ls):
                    if g.retired==3:
                        seq[j].append((t,g.pin_level))
            assert seq[1]==[(2+2*half*i,165>>i&1) for i in range(8)]
            assert (seq[0]==[(4+2*half*i,165>>i&1) for i in range(8)])==(half>=3)
            print(f'SPI {30/half:g} MHz legacy deadline={half>=3} hot=PASS')
        for period in (3,2,1):
            uart={12:pack_word(1,datapath_op=4,event_mask=1),
                  29:pack_word(2,pin_cmd=1,timer_reload=period,datapath_op=5,event_mask=1),
                  41:pack_word(2,pin_cmd=3,timer_reload=period,datapath_op=2,event_mask=1),
                  45:pack_word(0,pin_cmd=2,event_mask=4)}
            ls=start([(uart,list(uart.items()) if fast else [],4,fast,False,0)
                      for fast in (False,True)])
            tick(ls,1,1,67,192)
            tick(ls,1,1,85,128,85)
            for _ in range(40):
                tick(ls,1,1)
            for i,g in enumerate(ls):
                times=[t for t,_,_ in g.transitions]
                assert len(times)==10 and set(b-a for a,b in zip(times,times[1:]))=={period if i else 3}
            print(f'UART 0x55 requested={period} clocks/bit legacy=3 hot={period}')


def test_fast(tmp_path):
    vectors(tmp_path/'fast.hex')
    bench(tmp_path,'tb_fast')


if __name__=='__main__':
    d=ROOT/'build/fast'
    d.mkdir(exist_ok=True,parents=True)
    test_fast(d)
