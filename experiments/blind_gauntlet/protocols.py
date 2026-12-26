"""The twelve drawn protocols as V2 tables, with the fields the decoder must report.

Each function returns a Case. Payload bytes only appear in feed and want.
"""
from calendar import day_name, month_name
from dataclasses import dataclass, field
from bench import payload
from lanes import (AUX, COUNT, DRAIN, EDGE, FALL, FREE, Graph, HIGH, HOLD, IN, LAST, LOW, OUT, POP, RISE,
                   TICK, TOGGLE, TX, compact, metronome, ticker)
from compiler.runtime import packet

FC = 480  # 125 kHz coil clock
# The decoder raises KeyError on any other command byte.
ST7735 = bytes.fromhex('0001040910111213202128292A2B2C2E30363AB1B2B3B4B6C0C1C2C3C4C5DADBDCDDFCE0E1')

NOTES = {
    'st7735': 'One command and four data bytes per select. Command bytes are payload mapped onto the 36 codes the decoder '
              'knows, it raises KeyError on others.',
    'swim': 'Entry sequence, then write-on-the-fly frames of four bytes, parity made and every ACK checked by the table. '
            'The byte count is fixed in the table. Bench models the STM8. No read command.',
    'dcf77': 'Baseband pulse per second as a receiver outputs it, not the 77.5 kHz carrier. Host supplies date and time as '
             'BCD fields. Marker bits, three parities and the missing 59th pulse come from the tables.',
    'cec': 'Four-block frames. The table releases the line for ACK but does not act on the answer. No arbitration. '
           'Bench models the follower.',
    'ook': 'Eight preamble ones and a trailing stop one are table-made. Without the stop bit the decoder appends a '
           'false 1 to frames ending in 0.',
    'ir_rc6': 'Mode 0, envelope only, no 36 kHz carrier. Forty idle units between frames. With seven the decoder took '
              'part of the gap for a leader and lost a frame.',
    'sdcard_sd': 'CMD and CLK lines only. V2 sends both the host command and the R1 reply. CRC7 is computed on chip by one '
                 'lane. No DAT transfer and no other reply type. Commands limited to the 18 the decoder pairs with R1.',
    'rc_encode': 'PT2262 style remote frames, baseband envelope. Host sends each pin as 0, 1 or 2 and '
                 'the table picks the pulse pair.',
    'tlc5620': 'Eleven-bit writes to four channels, LOAD and LDAC.',
    'iec': 'Commodore serial bus talker with byte handshake and EOI. Bench models the listener. No turnaround to talk.',
    'spdif': '48 kHz stereo at exactly 625 clocks per subframe. One 192-frame block and the start of the next. '
             'Preambles, biphase, block count and parity made on chip.',
    'em4305': 'Coil drive for write word: 125 kHz carrier and gaps. Row, address and column parity made on chip. No '
              'login, no tag reply, no RF. The decoder counts in double field clocks because its fixed 300 clock limit '
              'cuts nine ones in a row, and at default options it reads 6 of 8 frames.',
}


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
    partner: int = 0     # annotations of what the bus partner sent, required but not counted
    srzip: bool = False  # decoder needs the rate at start, which sigrok-cli only gives from a session file
    grade: str = 'PASS'
    use: dict = field(default_factory=dict)  # lane: job

    @property
    def notes(self):
        return NOTES[self.show.split('=')[0]]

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
    """PT2262 code word: twelve tri-state pins, then sync. The host sends pin values 0, 1, 2 (floating), two bits each."""
    g, T = Graph(), 6000
    first = g.node(AUX)
    at = g.on(first, op=POP)
    for i in range(12):  # 0 is short short, 1 is long long, floating is short long
        at = g.on(at, pin=HIGH)
        at = g.on(at, pin=TX, op=OUT, ticks=2)
        split, at = at, g.node(EDGE)
        for one in (0, 1):
            t = g.on(split, pin=LOW, bit=one)
            t = g.on(t, pin=HIGH)
            t = g.on(t, pin=HIGH if one else TX, op=OUT, ticks=2)
            g.on(t, at, pin=LOW, op=POP if i in (3, 7) else 0)
    at = g.on(at, pin=HIGH)
    at = g.on(at, pin=LOW, ticks=31)
    g.on(at, first)
    frames = 8
    raw = payload('rc_encode', 12*frames)
    feed, want = [], []
    for k in range(frames):
        pins = [x % 3 for x in raw[12*k:12*k+12]]
        feed += sum(p << 2*i for i, p in enumerate(pins)).to_bytes(3, 'little')
        want += [f"bit-{'01f'[p]}: {'01f'[p]}" for p in pins] + ['bit-sync: Sync']
    return Case({0: compact(g, 0, first, clock=5, sample=0, idle=0), 3: ticker(3, [T])}, [(1, x) for x in feed],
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
                'swim:swim=0', 'swim=enterseq:cmd:bytes:address:data-write:ack:nack:cmd-unknown', want, frames,
                every=5, pull=1, peer=2, partner=73, srzip=True, use={0: 'SWIM'})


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
                every=60, pull=1, peer=1, partner=32, use={0: 'CEC', 3: '0.3 ms tick'})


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


def bcd(x):
    return x//10 << 4 | x % 10


def dcf77(tick=600_000):
    """Whole DCF77 minutes in real time: 59 pulses, three parities, silent second 59. One tick is 10 ms."""
    marks = Graph()  # three pad edges per second, at 0, 100 and 200 ms
    m0 = marks.node(EDGE)
    at = m0
    for ticks in (10, 10):
        at = marks.on(at, pin=TOGGLE, ticks=ticks)
    marks.on(at, m0, pin=TOGGLE, ticks=80)

    g = Graph()
    first = g.node(EDGE)
    minute = g.on(first, ticks=6)  # two silent seconds let the decoder find bit 0

    def constant(at, bit, to=None):
        at = g.on(at, pin=HIGH)
        at = g.on(at, pin=HOLD if bit else LOW)
        return g.on(at, to or g.node(EDGE), pin=LOW)

    def field(tracks, n, load=True):
        for i in range(n):
            out = [g.node(EDGE) for _ in tracks]
            for p, at in enumerate(tracks):
                at = g.on(at, pin=HIGH, op=0 if i or not load else POP)
                at = g.on(at, pin=TX, op=OUT)
                for b in (0, 1):  # branch on the lane's own pad
                    g.on(at, out[p ^ b if len(out) == 2 else 0], pin=LOW, bit=b)
            tracks = out
        return tracks

    def parity(at, *widths):
        """The first bit splits one track into two, so no word is unreachable."""
        tracks = [g.node(EDGE), g.node(EDGE)]
        at = g.on(at, pin=HIGH, op=POP)
        at = g.on(at, pin=TX, op=OUT)
        for b in (0, 1):
            g.on(at, tracks[b], pin=LOW, bit=b)
        tracks = field(tracks, widths[0] - 1, load=False)
        for n in widths[1:]:
            tracks = field(tracks, n)
        end = g.node(EDGE)
        for p, t in enumerate(tracks):
            constant(t, p, end)
        return end

    at = constant(minute, 0)
    for n in (8, 6, 5):
        at, = field([at], n)
    at = constant(at, 1)
    at = parity(at, 7)
    at = parity(at, 6)
    at = parity(at, 6, 3, 5, 8)
    g.on(at, minute, ticks=3)

    frames = 2
    raw = payload('dcf77', 9*frames)
    feed, want = [], []
    for k in range(0, len(raw), 9):
        lo, hi, flags, *when = raw[k:k+9]
        hi, call, change, summer, leap = hi & 63, flags & 1, flags >> 1 & 1, flags >> 2 & 1, flags >> 3 & 1
        lowest, count = (0, 0, 1, 1, 1, 0), (60, 24, 31, 7, 12, 100)
        minute_, hour, day, dow, month, year = (a + x % n for x, a, n in zip(when, lowest, count))
        feed += [lo, hi, call | change << 1 | summer << 2 | (1 - summer) << 3 | leap << 4,
                 *map(bcd, (minute_, hour, day, dow, month, year))]
        no = lambda x: '' if x else 'not '
        want += ['start-of-minute: Start of minute (always 0)', f'special-bits: Special bits: {hi << 8 | lo:014b}',
                 f'call-bit: Call bit: {no(call)}set', f'summer-time: Summer time announcement: {no(change)}active',
                 f'cest: CEST: {no(summer)}in effect', f'cet: CET: {no(1 - summer)}in effect',
                 f'leap-second: Leap second announcement: {no(leap)}active',
                 'start-of-time: Start of encoded time (always 1)', f'minute: Minutes: {minute_}',
                 'minute-parity: Minute parity: OK', f'hour: Hours: {hour}', 'hour-parity: Hour parity: OK',
                 f'day: Day: {day}', f'day-of-week: Day of week: {dow} ({day_name[dow-1]})',
                 f'month: Month: {month} ({month_name[month]})', f'year: Year: {year}', 'date-parity: Date parity: OK']
    lanes = {0: compact(g, 0, first, clock=2, sample=0, idle=0), 1: compact(marks, 1, m0, clock=5, idle=0),
             3: ticker(3, [tick])}
    show = list(dict.fromkeys(x.split(': ')[0] for x in want)) + ['unknown-bits', 'warnings']
    return Case(lanes, [(1, x) for x in feed], tick*12150, 'dcf77:data=0', 'dcf77=' + ':'.join(show), want, frames,
                every=tick//100, use={0: 'DATA', 1: '0/100/200 ms marks', 3: '10 ms tick'})


def spdif():
    """48 kHz stereo, biphase mark, B/M/W preambles, 192-frame blocks, parity. Exactly 625 clocks per subframe."""
    LINE, BITS, FRAME, BLOCK = range(4)
    edge = [round(i*625/64) for i in range(65)]  # half-cell boundaries in clocks
    lead = 420  # clocks of table-made pulses from GO, so the decoder locks before the first subframe

    def gap(a, b):
        return edge[b] - edge[a]

    def intro(g, pulses=False):
        """Start on the frame lane's first edge, right after GO. The line lane shows the decoder every pulse width."""
        first = g.node(EDGE)
        if not pulses:
            return first, g.on(first, wait=lead)
        at = g.on(first, wait=5)  # the decoder times its first pulse from the start of the capture
        for w in (20, 20, 10, *[20]*18, 5):
            at = g.on(at, pin=TOGGLE, wait=w)
        return first, at

    def cell(i):
        return 8 + 2*i

    line = Graph()
    start, left = intro(line, True)
    top = left
    for channel, marks in ((0, None), (1, (3, 5, 6))):
        at = line.on(top, pin=TOGGLE, wait=gap(0, 3))
        if marks:
            for a, b in zip(marks, (*marks[1:], 8)):
                at = line.on(at, pin=TOGGLE, wait=gap(a, b))
        else:  # the bit lane shows the block flag here
            split, at = at, line.node()
            for flag, ends in ((0, (6, 7)), (1, (4, 5))):
                t = line.on(split, pin=TOGGLE, bit=flag, wait=gap(3, ends[0]))
                t = line.on(t, pin=TOGGLE, wait=gap(*ends))
                line.on(t, at, pin=TOGGLE, wait=gap(ends[1], 8))
        tracks = [at]
        for i in range(27):
            c, out = cell(i), [line.node(), line.node()]
            for p, t in enumerate(tracks):
                mid = line.on(t, pin=TOGGLE, wait=gap(c, c + 1))
                for b in (0, 1):
                    line.on(mid, out[p ^ b], pin=TOGGLE if b else HOLD, bit=b, wait=gap(c + 1, c + 2))
            tracks = out
        end = left if channel else line.node()
        for p, t in enumerate(tracks):
            mid = line.on(t, pin=TOGGLE, wait=gap(62, 63))
            line.on(mid, end, pin=TOGGLE if p else HOLD, wait=gap(63, 64))
        top = end

    bits = Graph()
    bits_start, top = intro(bits)
    at = bits.node()
    for flag in (0, 1):
        bits.on(top, at, pin=HIGH if flag else LOW, bit=flag, wait=gap(0, 4))
    at = bits.on(at, op=POP, wait=gap(4, 8))
    for i in range(27):
        c = cell(i)
        at = bits.on(at, pin=TX, op=OUT, wait=gap(c, c + 1))
        at = bits.on(at, op=POP if i in (7, 15, 23) else 0, wait=gap(c + 1, c + 2))
    bits.on(at, top, wait=gap(62, 64))

    block = Graph()
    block_start = block.node(EDGE)
    top = block.on(block_start)
    at = block.on(top, pin=LOW, ticks=191)
    block.on(at, top, pin=HIGH)

    subframes = 2*196  # one whole channel status block and the start of the next
    raw = payload('spdif', 4*subframes)
    want = []
    for k in range(subframes):
        x = raw[4*k:4*k+4]
        v, u, c = (x[3] >> i & 1 for i in range(3))
        audio = int.from_bytes(x[:3], 'little')
        want += ['preamble: Preamble ' + ('W' if k & 1 else 'M' if k % 384 else 'B'), f'samples: Audio 0x{audio:x}',
                 f'validity: {"E" if v else "V"}', f'subcode: S: {u}', f'chan_stat: C: {c}',
                 f'parity: P: {(audio.bit_count() + v + u + c) & 1}']
    lanes = {LINE: compact(line, LINE, start, clock=4, sample=2, idle=0),
             BITS: compact(bits, BITS, bits_start, clock=4, sample=5, idle=0),
             FRAME: metronome(FRAME, lead + 600, 1250), BLOCK: compact(block, BLOCK, block_start, clock=4, idle=1)}
    return Case(lanes, [(2, x) for x in raw], lead + 625*subframes + 30, 'spdif:data=0',
                'spdif=preamble:samples:validity:subcode:chan_stat:parity', want, subframes,
                use={LINE: 'S/PDIF', BITS: 'raw bits and block flag', FRAME: 'frame strobe', BLOCK: '192-frame counter'})


def em4305():
    """Reader side of an EM4305 write word: 125 kHz carrier with gaps, row, address and column parity from the tables.

    COIL turns one bit per symbol into carrier or gap and pulses UIO3 (its chip select output) between symbols.
    PARITY is an 8-bit circular XOR register. A strobe with 0 rotates it and shows the outgoing column, a strobe
    with 1 shows the parity of everything it holds. ROWS and STROBE walk the frame together on the UIO3 edges.
    """
    COIL, ROWS, STROBE, PARITY = range(4)
    half, u = FC//2, 24

    coil = Graph()
    decide = coil.node()

    def carrier(at, cycles):
        for _ in range(2*cycles - 2):
            at = coil.on(at, pin=TOGGLE, wait=half)
        coil.on(at, decide, pin=TOGGLE, wait=half)
    carrier(coil.on(decide, pin=TOGGLE, bit=1, wait=half), 32)
    at = coil.on(decide, bit=0, wait=23*FC - half)
    on = coil.on(at, pin=TOGGLE, bit=0, wait=half)
    long = coil.on(at, bit=1, wait=32*FC)  # line back at 1 when the gap ends asks for the first field stop
    coil.on(long, on, pin=TOGGLE, wait=half)
    carrier(on, 18)

    parity = Graph()
    state = [parity.node(EDGE) for _ in range(256)]
    for s, n in enumerate(state):
        for b in (0, 1):
            show = s.bit_count() & 1 if b else s >> 7
            parity.on(n, state[(s << 1 & 255) | (s >> 7 ^ b)], pin=HIGH if show else LOW, bit=b)

    def begin(g):
        """Take the address byte, send twenty ones so the tag leaves write mode, then the first field stop."""
        first = g.node(AUX)
        at = g.on(first, op=POP, wait=100)
        at = g.on(at)
        g.on(at, at, event=FALL)
        at = g.on(at, event=RISE, ticks=40)
        at = g.on(at, pin={ROWS: LOW})
        return first, g.on(at, pin={ROWS: HIGH})

    # Strobe lane: no decisions, only edges of UIO3 and clocks after them.
    k = Graph()

    def strobes(at, times, end=EDGE):
        """Toggle at the given times (units after the event at 0)."""
        if times[0]:
            at = k.on(at, wait=times[0]*u)
        for a, b in zip(times, times[1:]):
            at = k.on(at, pin=TOGGLE, wait=(b - a)*u)
        return k.on(at, k.node(end), pin=TOGGLE)
    turn = [1, *range(3, 10)]  # peek, then the rest of the rotation
    probe = [0, 3, *range(5, 12), 14, *range(16, 23)]
    k_first, at = begin(k)
    at = k.on(at, ticks=10)                       # logic zero, command and its parity
    for i in range(4):
        at = strobes(k.on(at), [0] if i < 3 else probe)
    at = k.on(at, ticks=5)                        # two zero bits, address parity up to its falling edge
    at = strobes(at, [*range(3, 7), *(7 + 12*c + t for c in range(4) for t in (*turn, 11))])
    for row in range(4):
        for i in range(8):
            at = strobes(k.on(at), [0] if i < 7 else probe)
        at = k.on(at)
        if row < 3:
            at = k.on(at)
    at = strobes(at, [2 + t for t in turn])
    for c in range(8):
        at = strobes(k.on(at), [0, *(2 + t for t in turn)] if c < 7 else [0])
    at = k.on(at, ticks=3)                        # stop bit, then the line idles at one
    k.on(at, k_first)

    # Data lane. Same clock plan, branches on the parity lane.
    g = Graph()
    LEVEL = (LOW, HIGH)

    def symbol(at, bit, **fall):
        return g.on(g.on(at, pin=LEVEL[bit]), **fall)

    def data_bit(at, **fall):
        return g.on(g.on(at, pin=TX, op=OUT), **fall)

    def measure(at):
        """After the last bit of a row. Returns the two outcomes, register unchanged."""
        at = g.on(at, pin=HIGH, wait=2*u)
        out = []
        for b in (0, 1):
            t = g.on(at, pin=LOW, bit=b, wait=9*u)
            t = g.on(t, pin=HIGH, wait=2*u)
            out.append(g.on(t, pin=LOW))
        return out

    def peek(at):
        return g.on(at, pin=LOW, wait=2*u)
    first, at = begin(g)
    for bit in (0, 0, 1, 0, 1):                   # logic zero, write word, parity
        at = symbol(at, bit)
    for i in range(4):
        at = data_bit(at, **(dict(wait=2*u) if i == 3 else {}))
    merged = g.node()
    for p, t in enumerate(measure(at)):
        t = symbol(symbol(t, 0), 0)
        g.on(g.on(t, pin=LEVEL[p]), merged, wait=2*u)
    at = g.on(merged, pin=LOW, op=POP, wait=5*u)
    for c in range(4):                            # take the address back out of the register
        at = peek(at)
        done = g.node() if c < 3 else g.node(EDGE)
        for b in (0, 1):
            t = g.on(at, bit=b, wait=8*u)
            t = g.on(t, pin=LEVEL[b], wait=2*u)
            g.on(t, done, pin=LOW, wait=3 if c < 3 else 0)
        at = done
    tracks = [at]                                 # parity of everything before this row
    for row in range(4):
        out = [g.node(EDGE), g.node(EDGE)] if row < 3 else [g.node()]
        for before, t in enumerate(tracks):
            for i in range(8):
                t = data_bit(t, **(dict(wait=2*u) if i == 7 else {}))
            for now, t in enumerate(measure(t)):
                t = g.on(t, pin=LEVEL[now ^ before], op=POP if row < 3 else 0)
                g.on(t, out[now if row < 3 else 0], wait=0 if row < 3 else 2*u)
        tracks = out
    at, = tracks
    for c in range(8):
        at = peek(at)
        merged = g.node() if c < 7 else g.node(EDGE)
        for b in (0, 1):
            t = g.on(at, g.node(EDGE), bit=b)
            t = g.on(t, pin=LEVEL[b])
            g.on(t, merged, wait=2*u if c < 7 else 0)
        at = merged
    at = symbol(at, 0)
    at = g.on(at, pin=HIGH)
    g.on(at, first)

    frames = 8
    raw = payload('em4305', 5*frames)
    feed, want = [], []
    even = lambda bits: [*bits, sum(bits) & 1]
    for f in range(0, len(raw), 5):
        address, word = raw[f] & 15, raw[f+1:f+5]
        feed += [(7 if f == 0 else 6, address), *((2, x) for x in word)]
        rows = [msb(x)[::-1] for x in word]       # least significant bit first on the wire
        bits = [0, *even([0, 1, 0]), *even([*msb(address, 4)[::-1], 0, 0]), *(b for r in rows for b in even(r)),
                *(sum(c) & 1 for c in zip(*rows)), 0]
        want += ['first_field_stop: First field stop', *(f'bit_value: {b}' for b in bits),
                 'write_mode_exit: Write mode exit', 'opcode: Write word', 'opcode: Row parity OK', 'opcode: Zero bits',
                 *['opcode: Row parity OK']*5, 'opcode: Column parity OK', 'opcode: Stop bit', f'address: Addr: {address}',
                 *(f'address: Data: {int("".join(map(str, r)), 2):X}' for r in rows)]
    lanes = {COIL: compact(coil, COIL, decide, sample=2, idle=0, mask=AUX, cs=True),
             ROWS: compact(g, ROWS, first, clock=3, sample=5, idle=1),
             STROBE: compact(k, STROBE, k_first, clock=3, idle=0),
             PARITY: compact(parity, PARITY, state[0], clock=4, sample=2, idle=0)}
    return Case(lanes, feed, 13_000_000,
                # The wire runs at 125 kHz. The decoder ends a write after 300 of its own field clocks of carrier, which
                # cuts nine ones in a row. Counting in double field clocks, all limits halved, allows the legal sixteen.
                'em4305:data=0:coilfreq=62500:first_field_stop=20:w_gap=6:w_one_max=16:w_zero_on_min=8:w_zero_off_max=14',
                'em4305=first_field_stop:bit_value:write_mode_exit:opcode:address', want, frames, every=60,
                use={COIL: 'coil drive', ROWS: 'frame bits', STROBE: 'parity strobe', PARITY: '8-column parity register'})
