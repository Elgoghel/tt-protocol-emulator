"""Edge programs. All pin actions pass through the canonical Table encoder."""
from compiler.protocols.lanes import (Rules, AUX, EDGE, TIMER, FALL, RISE, TX,
    TX_SHIFT, RX_SHIFT, POP, PUSH, RELEASE, LOW, HOLD, READY, TICK, LAST,
    DRAIN, COUNT, half, CompileError)
from compiler.runtime import link, configure, packet, hot_word, write_word

SYNC = 7


def load(i, table, *, hot=(), emit=False, sources=0, **config):
    lane=1<<i
    packets=configure(lane,**config)+link(lane,emit=emit,sources=sources)
    for k,v in table.items():
        packets+=write_word(lane,k,v)
    for j in range(4):
        k=hot[j] if j<len(hot) else None
        packets+=hot_word(lane,j,k or 0,table.get(k,0),k is not None)
    return packets


def clock_relay(i, idle):
    t=Rules()
    t.add(0,RISE,0,mask=EDGE,level=1)
    t.add(0,FALL,0,mask=EDGE,level=0)
    return load(i,t,hot=list(t),emit=True,drive=False,idle=idle,mask=EDGE,source=2)


def i2c_target(address=0x5b, reject_high=False):
    """Write target. Share falling-edge states by the level held through SCL fall."""
    if address not in range(128):
        raise CompileError("7-bit address required")
    t=Rules()
    # 0/1 ignore a rejected transfer while high/low, 2..9 sample address.
    # 10..25 receive data, 26/27 are the ACK edges. During ACK we sink 0,
    # leaving their level=1 entries available to address comparisons.
    slots={0:iter(range(28,32)),1:iter(range(26,32))}
    def falling(bit,dest,pin=HOLD):
        try:
            q=next(slots[bit])
        except StopIteration:
            raise CompileError("address exceeds shared falling-state budget") from None
        t.add(q,SYNC,dest,pin,mask=AUX,level=bit)
        return q
    start=falling(0,2)
    t.add(0,SYNC,1,mask=AUX)
    t.add(1,SYNC,0,mask=AUX|EDGE)
    for j in range(8):
        bit=(address<<1)>>(7-j)&1
        q=falling(bit,3+j if j<7 else 26,LOW if j==7 else HOLD)
        t.add(2+j,SYNC,q,mask=AUX|EDGE,level=bit)
        t.add(2+j,SYNC,0,mask=AUX|EDGE,level=1-bit)
    for j in range(8):
        q=10+2*j
        for bit in (0,1):
            reject=reject_high and j==0 and bit
            t.add(q,SYNC,0 if reject else q+1,op=RX_SHIFT,mask=AUX|EDGE,level=bit)
        t.add(q+1,SYNC,q+2,LOW if j==7 else HOLD,op=PUSH if j==7 else 0,mask=AUX)
    for q in [0,11,13,15,17,19,21,23,25,*range(26,32)]:
        t.add(q,RISE,0,RELEASE,mask=AUX|EDGE,level=1)
        t.add(q,FALL,start,RELEASE,mask=AUX,level=0)
    t.add(26,SYNC,27,mask=AUX,level=0)
    t.add(27,SYNC,10,RELEASE,mask=AUX,level=0)
    return (packet(0)+clock_relay(1,1)+load(0,t,mask=AUX|EDGE,
            idle=None,source=1,sources=2,msb=True)+configure(12,drive=False))


def spi_target(mode):
    """One full-duplex byte per physical active-low select. SCLK relay is hot."""
    if mode not in range(4):
        raise CompileError("unsupported SPI mode")
    idle,phase=divmod(mode,2)
    tx,gate,rx=Rules(),Rules(),Rules()
    # READY is higher priority than EXT_SYNC. Pop one byte before CS falls.
    tx.add(0,READY,1,RELEASE,op=POP,mask=EDGE)
    tx.add(0,SYNC,0,RELEASE,mask=AUX)
    tx.add(1,FALL,2,TX if not phase else HOLD,op=0 if phase else TX_SHIFT,
           mask=AUX|EDGE,level=0)
    for j in range(16):
        change=(j%2!=phase and (phase or j<15))
        tx.add(j+2,SYNC,j+3,TX if change else HOLD,op=TX_SHIFT if change else 0,
               mask=AUX|EDGE if j<15 else EDGE,level=0)
    for q in range(2,19):
        tx.add(q,RISE,0,RELEASE,mask=AUX,level=1)
    # Gate emits exactly CS fall + 16 SCLK edges + CS rise. No idle clocks.
    gate.add(0,FALL,1,mask=EDGE|AUX,level=0)
    gate.add(1,SYNC,1,mask=EDGE|AUX,level=0)
    gate.add(1,RISE,0,mask=EDGE,level=1)
    rx.add(0,SYNC,1,mask=AUX)
    for j in range(16):
        rx.add(j+1,SYNC,j+2,op=RX_SHIFT if j%2==phase else 0,mask=AUX)
    rx.add(17,SYNC,0,op=PUSH,mask=AUX)
    return (packet(0)+clock_relay(1,idle)+
            load(0,tx,source=1,mask=AUX,idle=None,msb=True,sources=2)+
            load(3,gate,hot=list(gate),emit=True,source=1,idle=1,drive=False,mask=EDGE,sources=2)+
            load(2,rx,source=3,drive=False,msb=True,mask=AUX,sources=8))

def controller_bus(rate, read=False, *, direct=False):
    """Host supplies a byte or end token only in a parked low-clock window."""
    h=half(rate)
    if h<24:
        raise CompileError("controller requires at least 24 ticks per half")
    def lane(clock):
        t=Rules()
        def pin(sda,scl):
            return scl if clock else sda
        # Broadcast address FIFO arrival creates START.
        t.add(0,READY,1,pin(LOW,RELEASE),h,POP)
        t.add(1,LAST,2,pin(HOLD,LOW),10,COUNT)
        # The first address and subsequent write bytes share a counter loop.
        t.add(2,TICK,3,pin(DRAIN,LOW),h-10,TX_SHIFT)
        for e in (TICK,LAST):
            t.add(3,e,4,pin(HOLD,RELEASE),mask=AUX)
        t.add(4,SYNC,5,delay=h-5)
        t.add(5,TICK,2,pin(HOLD,LOW),10)
        t.add(5,LAST,6,pin(HOLD,LOW),10)
        t.add(6,LAST,7,pin(RELEASE,LOW),h-10)
        t.add(7,LAST,8,pin(HOLD,RELEASE),mask=AUX)
        # ACK is sampled only when the physical SCL rising token arrives.
        t.add(8,SYNC,9,delay=h-5,level=0)
        t.add(8,SYNC,27,delay=h-5,level=1,error=True)
        if not read:
            t.add(9,LAST,10,pin(HOLD,LOW),10)
            t.add(10,LAST,11,mask=AUX)
            t.add(11,READY,12,delay=5,op=POP)
            t.add(12,LAST,2,delay=10,op=COUNT)
            t.add(11,SYNC,28,delay=6)
        else:
            # Read, release the data line for eight clocks, sample on actual SCL.
            t.add(9,LAST,13,pin(HOLD,LOW),10,COUNT)
            t.add(13,TICK,14,pin(RELEASE,LOW),h-10)
            t.add(14,TICK,15,pin(HOLD,RELEASE),mask=AUX)
            t.add(15,SYNC,16,delay=h-5,op=RX_SHIFT)
            t.add(16,TICK,13,pin(HOLD,LOW),10)
            t.add(16,LAST,17,pin(HOLD,LOW),10,PUSH if not clock else 0)
            t.add(17,LAST,18,mask=AUX)
            # READY requests another byte, lane 3's token requests final NACK.
            t.add(18,READY,19,pin(LOW,LOW),h,POP)
            t.add(19,LAST,20,pin(HOLD,RELEASE),mask=AUX)
            t.add(20,SYNC,9,delay=h-5)
            t.add(18,SYNC,21,pin(RELEASE,LOW),h)
            t.add(21,LAST,22,pin(HOLD,RELEASE),mask=AUX)
            t.add(22,SYNC,27,delay=h-5)
        # NACK, end of write or final read. Wait for SCL before STOP too.
        t.add(27,LAST,28,pin(HOLD,LOW),10)
        t.add(28,LAST,29,pin(LOW,LOW),h)
        t.add(29,LAST,30,pin(HOLD,RELEASE),mask=AUX)
        t.add(30,SYNC,31,delay=h-5)
        t.add(31,LAST,0,RELEASE,mask=AUX)
        if direct:
            # Replace physical-clock tokens only. Leave end-of-payload tokens
            # in states 11 and 18 on the independent host FIFO lane.
            from compiler.table_asm import StrideTable
            from compiler.runtime import compact_config
            wait={4,8,15,20,22,30}
            words=StrideTable()
            for j in range(32):
                words.state(j,3,j*16)
            for k,v in t.items():
                src,dst=k>>4,v>>27
                physical=src in wait
                words.rule(src,dst,RISE if physical else k&7,k>>3&1,
                           reload=h-4 if physical else v>>6&4095,
                           op=v>>3&7,pin=v>>23&7,error=v>>26&1,
                           mask=EDGE if dst in wait else v&7)
            return (configure(1<<clock,source=1,idle=None,mask=AUX,msb=True)+
                    link(1<<clock,sources=8)+compact_config(int(clock),words,
                    initial=0,restart=0,clock=2,sample=1,trigger=6,stream=False))
        return load(int(clock),t,source=1,idle=None,mask=AUX,msb=True,sources=12)
    end=Rules()
    end.add(0,READY,0,op=POP,mask=AUX)
    return (packet(0)+([] if direct else clock_relay(2,1))+load(3,end,mask=AUX,emit=True,drive=False)
            +lane(False)+lane(True))
