"""Compile FIFO lane rules. These functions take no waveform or payload."""
from model.transducer_sim import pack_word

TIMER, EDGE, AUX = 1, 2, 4
TICK, RISE, FALL, READY, LAST = 1, 2, 3, 4, 5
HOLD, LOW, HIGH, TX, RELEASE, DRAIN = 0, 1, 2, 3, 4, 7
RX_SHIFT, TX_SHIFT, PUSH, POP, COUNT = 1, 2, 3, 4, 5


class Rules(dict):
    def add(self, state, event, dest, pin=HOLD, delay=0, op=0,
            mask=TIMER, level=None, error=False):
        for bit in ((0, 1) if level is None else (level,)):
            key = 16*state + 8*bit + event
            assert key not in self and 0 <= key < 512
            self[key] = pack_word(dest, pin_cmd=pin, timer_reload=delay,
                                  datapath_op=op, event_mask=mask, err_flag=error)


def uart(baud, receive=False):
    """8N1. Every bit has two timer intervals, even at the higher rate."""
    period = {9600: 6250, 115200: 521}[baud]
    a, b = period//2, period-period//2
    t = Rules()
    if receive:
        t.add(0, RISE, 0, mask=EDGE, level=1)
        t.add(0, FALL, 1, delay=a, op=COUNT, level=0)
        t.add(1, TICK, 2, delay=a, level=0)
        t.add(1, TICK, 0, mask=EDGE, level=1)
        for event in (TICK, LAST):
            t.add(2, event, 3, delay=b)
        t.add(3, TICK, 2, delay=a, op=RX_SHIFT)
        t.add(3, LAST, 0, op=PUSH, mask=EDGE, level=1)
        t.add(3, LAST, 0, mask=EDGE, level=0, error=True)
    else:
        t.add(0, READY, 1, op=POP)
        t.add(1, LAST, 2, LOW, a, COUNT)
        for event in (TICK, LAST):
            t.add(2, event, 3, delay=b)
        t.add(3, TICK, 2, TX, a, TX_SHIFT)
        t.add(3, LAST, 4, HIGH, a)
        t.add(4, LAST, 5, delay=b)
        t.add(5, LAST, 0, mask=AUX)
    return t


def spi(mode, role):
    """Clock, controller and a synchronous FIFO peer. All shift MSB first.
    Peer sends mask[7], then mask[i] AND previous MOSI for the next seven bits.
    """
    assert mode in range(4) and role in ('clock', 'controller', 'peer')
    idle, phase = divmod(mode, 2)
    t = Rules()
    # Peer receives its FIFO write two clocks after the controller.
    t.add(0, READY, 1, delay=30 if role=='peer' else 32, op=POP)
    for j in range(8):
        drive, sample = 1+2*j, 2+2*j
        if role=='clock':
            t.add(drive, LAST, sample, LOW+(idle^phase), 16)
            t.add(sample, LAST, sample+1, LOW+(idle^phase^1), 16)
        else:
            for bit in (0,1):
                pin = LOW if role=='peer' and j and not bit else TX
                t.add(drive, LAST, sample, pin, 16, TX_SHIFT, level=bit)
            t.add(sample, LAST, sample+1, delay=16, op=RX_SHIFT)
    t.add(17, LAST, 18, LOW+idle if role=='clock' else HOLD, 16, PUSH if role!='clock' else 0)
    t.add(18, LAST, 0, mask=AUX)
    return t


def half(rate):
    return {100000:300, 400000:75}[rate]


def controller(rate, clock=False):
    """I2C controller for a write of an address byte and two FIFO data bytes.
    Both lanes sample resolved SDA at the ACK plateau. NACK exits via STOP.
    """
    h = half(rate)
    t = Rules()
    def pin(sda, scl):
        return scl if clock else sda
    t.add(0, READY, 1, delay=24, op=POP)
    t.add(1, LAST, 2, pin(LOW, RELEASE), h)
    for j in range(3):
        q = 2 + j*7
        t.add(q, LAST, q+1, pin(HOLD, LOW), 12, COUNT)
        t.add(q+1, TICK, q+2, pin(DRAIN, LOW), h-12, TX_SHIFT)
        for event in (TICK,LAST):
            t.add(q+2, event, q+3, pin(HOLD, RELEASE), h)
        t.add(q+3, TICK, q+1, pin(HOLD, LOW), 12)
        t.add(q+3, LAST, q+4, pin(HOLD, LOW), 12)
        t.add(q+4, LAST, q+5, pin(RELEASE, LOW), h-12)
        t.add(q+5, LAST, q+6, pin(RELEASE, RELEASE), h//2)
        for nack in (0,1):
            more = not nack and j<2
            t.add(q+6, LAST, q+7 if more else 24, delay=h-h//2,
                  op=POP if more else 0, level=nack, error=bool(nack))
    t.add(24, LAST, 25, pin(HOLD, LOW), 12)
    t.add(25, LAST, 26, pin(LOW, LOW), h-12)
    t.add(26, LAST, 27, pin(LOW, RELEASE), h)
    t.add(27, LAST, 28, RELEASE, mask=0)
    return t


def target(rate, clock=False, address=0x52):
    """Timed target. First START arms an eight-bit address comparator.
    After a match hold SCL one extra half period at the address ACK.
    Accept two bytes to the RX FIFO. Unmatched addresses leave both pads Z.
    """
    h = half(rate)
    assert 0 <= address < 128
    t = Rules()
    t.add(0, RISE, 0, mask=EDGE, level=1)
    t.add(0, FALL, 1, delay=2*h+h//2, level=0)
    for j in range(8):
        x = (address << 1) >> (7-j) & 1
        t.add(1+j,LAST,2+j,delay=2*h if j<7 else h-h//2+8,level=x)
        t.add(1+j,LAST,31,RELEASE,mask=0,level=1-x)
    # START is seen after two sync and two lookup clocks.
    t.add(9,LAST,10,LOW,(2 if clock else 3)*h-12)
    if clock:
        t.add(10,LAST,31,RELEASE,mask=0)
    else:
        t.add(10,LAST,11,RELEASE,h+h//2+8,COUNT)
        for q in (11,14):
            t.add(q,TICK,q+1,delay=h-h//2+8,op=RX_SHIFT)
            t.add(q+1,TICK,q,delay=h+h//2-8)
            t.add(q+1,LAST,q+2,LOW,2*h,PUSH)
            if q==11:
                t.add(q+2,LAST,14,RELEASE,h+h//2-8,COUNT)
            else:
                t.add(q+2,LAST,31,RELEASE,mask=0)
    return t
