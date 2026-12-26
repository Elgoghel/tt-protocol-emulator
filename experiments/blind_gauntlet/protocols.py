"""The twelve drawn protocols as V2 tables, with the fields the decoder must report.

Each function returns a Case. Payload bytes only appear in feed and want.
"""
from dataclasses import dataclass, field
from bench import payload
from lanes import (AUX, COUNT, DRAIN, EDGE, FALL, FREE, Graph, HIGH, HOLD, IN, LAST, LOW, OUT, POP, RISE,
                   TICK, TOGGLE, TX, compact, ticker)
from compiler.runtime import packet

FC = 480  # 125 kHz coil clock
# The decoder raises KeyError on any other command byte.
ST7735 = bytes.fromhex('0001040910111213202128292A2B2C2E30363AB1B2B3B4B6C0C1C2C3C4C5DADBDCDDFCE0E1')


@dataclass
class Case:
    lanes: dict          # lane: (setup packets, words used)
    feed: list           # (lane mask, byte)
    cycles: int
    spec: str            # sigrok-cli -P
    show: str            # sigrok-cli -A
    want: list           # expected annotations, in order
    frames: int
    every: int = 1       # sample every N clocks
    pull: int = 0
    peer: int = 0
    srzip: bool = False  # decoder needs the rate at start, which sigrok-cli only gives from a session file
    grade: str = 'PASS'
    notes: str = ''
    use: dict = field(default_factory=dict)  # lane: job

    @property
    def setup(self):
        out = packet(0)
        for x, _ in self.lanes.values():
            out += x
        return out


def msb(x, n=8):
    return [x >> i & 1 for i in reversed(range(n))]


def shift(g, at, n, wait=3):
    """Discard n bits of a freshly loaded byte."""
    for _ in range(n):
        at = g.on(at, op=OUT, wait=wait)
    return at


def st7735():
    """CS, CLK, MOSI, DC. One command byte and four data bytes per select, 10 MHz."""
    g, h = Graph(), 3
    MOSI, CLK, CS, DC = range(4)
    first = g.node(AUX)
    at = g.on(first, pin={CS: LOW, DC: LOW}, op=POP, wait=6)
    for byte in range(5):
        for bit in range(8):
            pins = {MOSI: TX, CLK: LOW, DC: HIGH if byte else LOW}
            at = g.on(at, pin=pins, op=OUT, wait=h)
            at = g.on(at, pin={CLK: HIGH}, op=POP if bit == 7 and byte < 4 else 0, wait=h)
        at = g.on(at, pin={CLK: LOW}, wait=h)  # DC is sampled with the last bit, hold it past the edge
    g.on(at, first, pin={CS: HIGH})
    frames = 16
    raw = payload('st7735', 5*frames)
    feed, want = [], []
    for k in range(0, len(raw), 5):
        c = ST7735[raw[k] % len(ST7735)]
        feed += [c, *raw[k+1:k+5]]
        want += [f'command: {c:02X}'] + [f'data: {x:02X}' for x in raw[k+1:k+5]]
    lanes = {i: compact(g, i, first, msb=True, idle=int(i == CS)) for i in range(4)}
    return Case(lanes, [(15, x) for x in feed], 40000, 'st7735:cs=4:clk=2:mosi=0:dc=5', 'st7735=command:data', want,
                frames, use={MOSI: 'MOSI', CLK: 'CLK', CS: 'CS#', DC: 'D/C#'})


def tlc5620():
    """CLK, DATA, LOAD, LDAC. Four 11-bit writes, then one LDAC pulse. 1 MHz."""
    g, h = Graph(), 30
    DATA, CLK, LOAD, LDAC = range(4)
    first = g.node(AUX)
    at = g.on(first, op=POP, wait=h)
    for w in range(4):
        if w:
            at = g.on(at, op=POP, wait=h)
        at = shift(g, at, 5)
        for bit in range(11):
            at = g.on(at, pin={DATA: TX, CLK: HIGH}, op=OUT, wait=h)
            at = g.on(at, pin={CLK: LOW}, op=POP if bit == 2 else 0, wait=h)
        at = g.on(at, pin={LOAD: LOW}, wait=h)
        at = g.on(at, pin={LOAD: HIGH}, wait=h)
    at = g.on(at, pin={LDAC: LOW}, wait=h)
    g.on(at, first, pin={LDAC: HIGH})
    frames = 8
    raw = payload('tlc5620', 8*frames)
    want, gain, value = [], {}, {}
    for k in range(0, len(raw), 2):
        name, x2, v = 'ABCD'[raw[k] >> 1 & 3], 1 + (raw[k] & 1), raw[k+1]
        gain[name], value[name] = x2, v
        want += [f'dac-select: DAC select: DAC{name}', f'gain: Gain: x{x2}', f'value: DAC value: {v}',
                 f'reg-write: Setting DAC{name} register value to {3.3*(v/256)*x2:.2f}V']
        if k % 8 == 6:
            volts = ' '.join(f'DAC{c}=' + (f'{3.3*(value[c]/256)*gain[c]:.2f}V' if c in value else '?') for c in 'ABCD')
            want.append('voltage-update-all: Updating voltages: ' + volts)
    lanes = {i: compact(g, i, first, msb=True, idle=int(i in (LOAD, LDAC))) for i in range(4)}
    return Case(lanes, [(15, x) for x in raw], 40000, 'tlc5620:clk=2:data=0:load=4:ldac=5',
                'tlc5620=dac-select:gain:value:reg-write:voltage-update-all:invalid-cmd', want, frames,
                use={DATA: 'DATA', CLK: 'CLK', LOAD: 'LOAD', LDAC: 'LDAC'})


def ir_rc6():
    """Mode 0 envelope. Leader, start bit, mode 000, alternating double-width toggle, address, command."""
    g, T = Graph(), 26667
    first, second = g.node(AUX), g.node(AUX)
    for toggle, start, then in ((0, first, second), (1, second, first)):
        at = g.on(start, op=POP)
        at = g.on(at, pin=HIGH, ticks=6)
        at = g.on(at, pin=LOW, ticks=2)
        for bit, width in ((1, 1), (0, 1), (0, 1), (0, 1), (toggle, 2)):
            at = g.on(at, pin=HIGH if bit else LOW, ticks=width)
            at = g.on(at, pin=LOW if bit else HIGH, ticks=width)
        for i in range(16):
            at = g.on(at, pin=TX, op=OUT)
            at = g.on(at, pin=TOGGLE, op=POP if i == 7 else 0)
        # Six units is the legal minimum. Near that the decoder reads its own timeout plus the rest as a leader.
        at = g.on(at, pin=LOW, ticks=40)
        g.on(at, then)
    frames = 8
    raw = payload('ir_rc6', 2*frames)
    want = []
    for k in range(frames):
        want += ['sync: Synchronisation', 'startbit: Startbit', 'field: Field: 0', f'togglebit: Toggle: {k & 1}',
                 f'address: Address: {raw[2*k]:02X}', f'command: Data: {raw[2*k+1]:02X}']
    return Case({0: compact(g, 0, first, clock=5, msb=True, idle=0), 3: ticker(3, [T])}, [(1, x) for x in raw],
                20_500_000, 'ir_rc6:ir=0:polarity=active-high',
                'ir_rc6=sync:startbit:field:togglebit:address:command', want, frames, every=20,
                use={0: 'envelope', 3: '444 us tick'})


def rc_encode():
    """PT2262 code word: twelve tri-state pins, then sync. Two payload bits per pin, 00 low, 11 high, 01 floating."""
    g, T = Graph(), 6000
    first = g.node(AUX)
    at = g.on(first, op=POP)
    for i in range(24):
        at = g.on(at, pin=HIGH)
        at = g.on(at, pin=TX, op=OUT, ticks=2)
        at = g.on(at, pin=LOW, op=POP if i in (7, 15) else 0)
    at = g.on(at, pin=HIGH)
    at = g.on(at, pin=LOW, ticks=31)
    g.on(at, first)
    frames = 8
    raw = payload('rc_encode', 12*frames)
    feed, want = [], []
    for k in range(frames):
        pins = [x % 3 for x in raw[12*k:12*k+12]]
        bits = [b for p in pins for b in ((0, 0), (1, 1), (0, 1))[p]]
        feed += [int(''.join(map(str, bits[i:i+8])), 2) for i in (0, 8, 16)]
        want += [f"bit-{'01f'[p]}: {'01f'[p]}" for p in pins] + ['bit-sync: Sync']
    return Case({0: compact(g, 0, first, clock=5, msb=True, idle=0), 3: ticker(3, [T])}, [(1, x) for x in feed],
                6_600_000, 'rc_encode:data=0', 'rc_encode=bit-0:bit-1:bit-f:bit-U:bit-sync', want, frames, every=20,
                use={0: 'code word', 3: '100 us tick'})


def ook():
    """Manchester packet: eight ones as preamble, four bytes, a stop one, eight bit times of silence. 1 kbit/s."""
    g, h = Graph(), 30000
    first = g.node(AUX)
    at = g.on(first, op=POP, wait=3)
    preamble = g.on(at, op=COUNT, wait=3)
    at = g.on(preamble, pin=HIGH, op=IN, wait=h)
    g.on(at, preamble, pin=LOW, wait=h, event=TICK)
    body = g.on(at, pin=LOW, op=COUNT, wait=h, event=LAST)
    for byte in range(4):
        at = g.on(body, pin=TX, op=OUT, wait=h)
        g.on(at, body, pin=TOGGLE, wait=h, event=TICK)
        if byte < 3:
            at = g.on(at, pin=TOGGLE, op=POP, wait=3, event=LAST)
            body = g.on(at, op=COUNT, wait=h - 3)
    at = g.on(at, pin=TOGGLE, wait=h, event=LAST)
    # A stop bit ends the packet low. Otherwise the decoder takes the silence after a final 0 as one more bit.
    at = g.on(at, pin=HIGH, wait=h)
    gap = g.on(at, pin=LOW, op=COUNT, wait=3)
    at = g.on(gap, op=IN, wait=2*h)
    g.on(at, gap, wait=3, event=TICK)
    g.on(at, first, event=LAST)
    frames = 8
    raw = payload('ook', 4*frames)
    want = []
    for k in range(frames):
        want += [f'1111: {b}' for b in [1]*8 + [b for x in raw[4*k:4*k+4] for b in msb(x)] + [1]] + ['frame: T']
    return Case({0: compact(g, 0, first, msb=True, idle=0)}, [(1, x) for x in raw], 25_000_000,
                'ook:preamble=1111', 'ook=1111:info:frame', want, frames, every=100, use={0: 'data'})


def swim():
    """STM8 debug wire, host side: entry sequence, then WOTF frames with chip-made parity and checked ACKs."""
    g, short, long = Graph(), 15, 135  # 2 and 18 periods of the 8 MHz SWIM clock, a bit is 22
    first = g.node(AUX)
    at = g.on(first, pin=LOW, wait=960)
    for half in [30000]*4 + [15000]*4:
        at = g.on(at, pin=FREE, wait=half)
        at = g.on(at, pin=LOW, wait=half)

    def edge(src, polarity, **rule):
        """Wait for one line edge, ignoring the other kind."""
        g.on(src, src, event=RISE + FALL - polarity)
        return g.on(src, event=polarity, **rule)

    def constant(at, bit, **last):
        at = g.on(at, pin=LOW, wait=short)
        at = g.on(at, pin=FREE if bit else LOW, wait=long)
        return g.on(at, pin=FREE, **(last or dict(wait=short)))
    at = g.on(at, g.node(EDGE), pin=FREE)
    at = edge(at, FALL)          # target pulls the line for its 16 us synchronization frame
    ready = edge(at, RISE, to=g.node(AUX))
    at = g.on(ready, op=POP, wait=600)

    stuck = g.node(EDGE)
    g.on(stuck, stuck)

    def ack(at, op=0, to=None):
        """Low for 2 of 22 periods is ACK. A longer low is NACK and stops the lane with its error flag."""
        at = edge(at, FALL, wait=82)
        g.on(at, stuck, bit=0, error=True)
        return g.on(at, bit=1, op=op, wait=120) if to is None else g.on(at, to, bit=1)

    def constant_byte(at, value, width):
        bits = [0, *msb(value, width)]
        for b in bits:
            at = constant(at, b)
        return constant(at, sum(bits) & 1, to=g.node(EDGE))
    at = ack(constant_byte(at, 2, 3))
    at = ack(constant_byte(at, 4, 8))
    for i in range(7):
        at = g.on(at, pin=LOW, op=COUNT, wait=short)
        at = g.on(at, pin=LOW, wait=long)
        low = [g.on(at, pin=FREE, wait=short), g.node()]
        parity = [g.node(), g.node()]
        for p in (0, 1):
            data = g.on(low[p], pin=LOW, wait=short)
            split = g.on(data, pin=DRAIN, op=OUT, wait=long)
            for b in (0, 1):  # branch on the lane's own pad
                g.on(split, low[p ^ b], pin=FREE, wait=short, bit=b, event=TICK)
                g.on(split, parity[p ^ b], pin=FREE, wait=short, bit=b, event=LAST)
        done = g.node(EDGE)
        for p in (0, 1):
            constant(parity[p], p, to=done)
        at = ack(done, op=POP) if i < 6 else ack(done, to=ready)
    frames = 8
    raw = payload('swim', 7*frames)
    want = ['enterseq: ' + x for x in ('synchronization frame', 'enter sequence', 'synchronization frame')]
    for k in range(0, len(raw), 7):
        want += ['cmd: write on-the-fly', 'bytes: byte count 0x04', f'address: address 0x{raw[k:k+3].hex()}']
        want += [f'data-write: 0x{x:02x}' for x in raw[k+3:k+7]] + ['ack: ack']*9
    return Case({0: compact(g, 0, first, clock=0, sample=0, msb=True, idle=None)}, [(1, x) for x in raw], 700_000,
                'swim:swim=0', 'swim=enterseq:cmd:bytes:address:data-write:ack:nack:cmd-unknown', want, frames, every=5, pull=1, peer=2, srzip=True,
                use={0: 'SWIM'})


def cec():
    """HDMI-CEC initiator: start bit, header, opcode and two operands with EOM. The follower only answers in ACK slots."""
    g = Graph()  # one tick is 0.3 ms
    first = g.node(AUX)
    at = g.on(first, op=POP)
    at = g.on(at, pin=LOW, ticks=12)
    at = g.on(at, pin=FREE, ticks=3)
    for block in range(4):
        for bit in [None]*8 + [int(block == 3)]:
            at = g.on(at, pin=LOW, ticks=2)
            at = g.on(at, pin=DRAIN if bit is None else FREE if bit else LOW, op=OUT, ticks=3)
            at = g.on(at, pin=FREE, ticks=3)
        at = g.on(at, pin=LOW, op=POP if block < 3 else 0, ticks=2)
        at = g.on(at, pin=FREE, ticks=6)
    at = g.on(at, ticks=40)  # five bit times before a new initiator may start
    g.on(at, first)
    frames = 8
    raw = payload('cec', 4*frames)
    want = []
    for k in range(0, len(raw), 4):
        want += [f'frames: {raw[k:k+4].hex(":")}'] + ['eom-0: EOM=N', 'ack: ACK']*3 + ['eom-1: EOM=Y', 'ack: ACK']
    return Case({0: compact(g, 0, first, clock=5, msb=True, idle=None), 3: ticker(3, [18000])},
                [(1, x) for x in raw], 62_000_000, 'cec:cec=0', 'cec=frames:eom-0:eom-1:ack:nack:warnings', want, frames,
                every=60, pull=1, peer=1, use={0: 'CEC', 3: '0.3 ms tick'})


# Commands whose reply the decoder reads as R1. ACMD state is never entered.
SD_NAMES = {
    6: 'SWITCH_FUNC', 12: 'STOP_TRANSMISSION', 13: 'SEND_STATUS', 16: 'SET_BLOCKLEN', 17: 'READ_SINGLE_BLOCK',
    18: 'READ_MULTIPLE_BLOCK', 23: 'SET_BLOCK_COUNT', 24: 'WRITE_BLOCK', 25: 'WRITE_MULTIPLE_BLOCK',
    27: 'PROGRAM_CSD', 28: 'SET_WRITE_PROT', 29: 'CLR_WRITE_PROT', 30: 'SEND_WRITE_PROT',
    32: 'ERASE_WR_BLK_START', 33: 'ERASE_WR_BLK_END', 38: 'ERASE', 42: 'LOCK_UNLOCK', 56: 'GEN_CMD',
}
R1 = list(SD_NAMES)


def crc7(bits):
    s = 0
    for b in bits:
        s = (s << 1 & 127) ^ (9 if s >> 6 ^ b else 0)
    return s


def sdcard_sd():
    """CMD, CLK, CRC7 state machine, CRC strobe. A host command then an R1 reply, 400 kHz."""
    CMD, CLK, CRC, STROBE = range(4)
    g, h = Graph(), 75
    first = g.node(AUX)
    at = first
    for transmit in (1, 0):
        at = g.on(at, op=POP, wait=h) if at is first else at
        at = shift(g, at, 2)
        for i in range(47):
            data = i in range(2, 40)
            pin = TX if data else HIGH if i == 1 and transmit else LOW
            if i < 40:
                at = g.on(at, pin={CMD: pin, CLK: LOW}, op=OUT if data else 0, wait=h)
            else:  # the CRC lane presents the next bit
                split, at = at, g.node()
                for b in (0, 1):
                    g.on(split, at, pin={CMD: HIGH if b else LOW, CLK: LOW}, bit=b, wait=h)
            at = g.on(at, pin={CLK: HIGH, STROBE: TOGGLE}, op=POP if i in (7, 15, 23, 31) else 0, wait=h)
        for i in range(9):  # stop bit and eight idle clocks
            at = g.on(at, pin={CMD: HIGH, CLK: LOW}, wait=h)
            at = g.on(at, pin={CLK: HIGH}, op=POP if i == 8 and transmit else 0, wait=h) if i < 8 or transmit else at
    g.on(at, first, pin={CLK: HIGH})

    t = Graph()
    state = [t.node(EDGE) for _ in range(128)]
    for s, n in enumerate(state):
        for b in (0, 1):
            to = (s << 1 & 127) ^ (9 if s >> 6 ^ b else 0)
            t.on(n, state[to], pin=HIGH if to >> 6 else LOW, bit=b)

    frames = 8
    raw = payload('sdcard_sd', 9*frames)
    feed, want = [], []
    for k in range(0, len(raw), 9):
        cmd, arg, status = R1[raw[k] % len(R1)], raw[k+1:k+5], raw[k+5:k+9]
        feed += [cmd, *arg, cmd, *status]
        for host, word in ((1, arg), (0, status)):
            bits = [0, host, *msb(cmd, 6), *(b for x in word for b in msb(x))]
            want += ['field-start: Start bit', f'field-transmission: Transmission: {"host" if host else "card"}',
                     f'field-cmd: Command: {SD_NAMES[cmd]} ({cmd})', f'field-arg: Argument: 0x{word.hex()}',
                     f'field-crc: CRC: 0x{crc7(bits):x}', 'field-end: End bit']
    lanes = {i: compact(g, i, first, clock=4, sample=4, msb=True, idle=int(i in (CMD, CLK))) for i in (CMD, CLK, STROBE)}
    lanes[CRC] = compact(t, CRC, state[0], clock=5, sample=0, idle=0)
    return Case(lanes, [(11, x) for x in feed], 200_000, 'sdcard_sd:cmd=0:clk=2',
                'sdcard_sd=field-start:field-transmission:field-cmd:field-arg:field-crc:field-end', want, frames, every=5,
                use={CMD: 'CMD', CLK: 'CLK', CRC: 'CRC7 state machine', STROBE: 'CRC strobe'})


def iec():
    """Commodore talker: LISTEN and SECOND under ATN, four data bytes with EOI, UNLISTEN. Real handshakes."""
    DATA, CLK, ATN = range(3)
    g = Graph()
    first = g.node(AUX)

    def edge(src, polarity, **rule):
        g.on(src, src, event=RISE + FALL - polarity)
        return g.on(src, event=polarity, **rule)

    def byte(at, bits=None, eoi=False, more=False):
        at = g.on(at, pin={CLK: FREE})  # ready to send
        at = edge(at, RISE, **({} if eoi else dict(wait=2400)))
        if eoi:  # stay silent until the listener has noticed and said so
            at = edge(edge(at, FALL), RISE, wait=2400)
        for i in range(8):
            at = g.on(at, pin={CLK: LOW, DATA: DRAIN if bits is None else FREE if bits >> i & 1 else LOW}, op=OUT, wait=4200)
            at = g.on(at, pin={CLK: FREE}, wait=1800)
        at = g.on(at, pin={CLK: LOW, DATA: FREE})
        return edge(at, FALL, op=POP if more else 0, wait=6000)

    at = g.on(first, pin={CLK: LOW, ATN: LOW}, op=POP)
    at = edge(at, FALL, wait=2400)
    at = byte(at, more=True)
    at = byte(at, more=True)
    at = g.on(at, pin={ATN: FREE}, wait=6000)
    for i in range(4):
        at = byte(at, eoi=i == 3, more=i < 3)
    at = g.on(at, pin={ATN: LOW}, wait=6000)
    at = byte(at, 0x3f)
    at = g.on(at, pin={CLK: FREE, ATN: FREE}, wait=12000)
    g.on(at, first)
    frames = 8
    raw = payload('iec', 6*frames)
    feed, want = [], []
    for k in range(0, len(raw), 6):
        listen, second, data = 0x20 | raw[k] % 31, 0x60 | raw[k+1] & 15, raw[k+2:k+6]
        feed += [listen, second, *data]
        names = ['L' + chr(listen + 16), 'R' + chr(second - 48)]
        names += [{10: 'LF', 13: 'CR'}.get(x, chr(x) if 31 < x < 127 else ' ') for x in data] + ['UNL']
        for i, x in enumerate((listen, second, *data, 0x3f)):
            want += [f'items: {x:02X}', f'gpib: {names[i]}', 'eoi: ' + ('EOI' if i == 5 else ' ')]
    lanes = {i: compact(g, i, first, clock=0, sample=0, idle=None) for i in range(3)}
    return Case(lanes, [(7, x) for x in feed], 4_500_000, 'iec:data=0:clk=2:atn=4', 'iec=items:gpib:eoi', want, frames,
                every=60, pull=21, peer=3, use={DATA: 'DATA', CLK: 'CLK', ATN: 'ATN'})
