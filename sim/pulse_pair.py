"""Pulse-pair discriminator. Run with python -m sim.pulse_pair."""
from compiler.runtime import configure,packet,write_word
from model.transducer_sim import pack_word
from verification.reactive import vcd
from verification.wasm_judge import Wasm


def program():
    def act(q,pin=0,dt=0,mask=2):
        return pack_word(q,pin_cmd=pin,timer_reload=dt,event_mask=mask)
    # State 0 waits for a first pulse. State 3 remembers a short pulse.
    return {
        10: act(1,1,20,3),       # rising, drive low and start deadline
        19: act(3),              # short first pulse
        29: act(2),              # still high at deadline
        35: act(0),              # long first pulse, reject
        58: act(4,1,20,3),       # next rising edge after short
        67: act(0),              # two short pulses, reject
        77: act(5),              # second pulse survived deadline
        83: act(0,2),            # falling edge, accept
    }


def run():
    c=Wasm()
    try:
        image=program()
        setup=packet(0)+configure(1,mask=2,idle=0,source=1)
        for k,v in image.items():
            setup+=write_word(1,k,v)
        c.send(setup)
        trace=[]
        for widths,expected in [([8,32],1),([8,8],0),([32],0)]:
            c.send(packet(0))
            c.run([(0,0,8)])
            c.send(packet(1))
            rx=[0]*8
            for width in widths:
                rx+=[1]*width+[0]*16
            got=c.run([(0,x*2,1) for x in rx])
            assert all(v&1 for v in got)
            assert got[-1]>>8&1==expected
            trace.extend((x,v>>8&1) for x,v in zip(rx,got))
            print(widths,'=>',expected)
        vcd('pulse_pair',['pulse','accept'],trace)
        print('8 SRAM entries PASS. Open build/judge/pulse_pair.vcd')
    finally:
        c.close()


if __name__=='__main__':
    run()
