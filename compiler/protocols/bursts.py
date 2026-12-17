"""Compile a fixed burst once. During RUN only the chip advances the SRAM PC."""
from compiler.runtime import configure, packet, write_word
from compiler.slice6 import csr
from compiler.protocols.wires import bits, octets, serial, onewire, can, usb
from model.slice6 import Codec


class Encoder:
    """Compile CRC, stuffing and NRZI offline with the conditioner model."""
    def start(self, n):
        assert n == 2

    def tx(self, wave):
        return wave

    def encode(self, data, flags=0, poly=0, init=0):
        c = Codec(128 + flags, poly, init)
        line = []
        for bit in data:
            while True:
                out, _, _, ready = c.step(bit, 0)
                line.append(out)
                if ready:
                    break
        if c.kind == 3 and c.tx_count == c.k:
            line.append(c.step(0, 0)[0])
        return line, c.crc


def programs(data):
    enc = Encoder()
    yield 'UART 8N1', 1, serial(data, 60), 1000000
    spi = []
    for x, y in zip(data[::2], data[1::2]):
        spi += [(8, 3)] + [(a + 4*b + clk, 3) for a, b in
                zip(bits(x, 8, True), bits(y, 8, True)) for clk in (0, 2)] + [(8, 3)]
    yield 'SPI 0', 4, spi, 10000000
    bus = []
    for v in data[:2]:
        bus += [(15, 300), (14, 300)]
        for byte in (0xa4, v):
            for j, bit in enumerate(bits(byte, 8, True) + [0]):
                hi = 14 + bit if j < 8 else 11
                bus += [(hi-2, 300), (hi, 3, True), (hi, 297)]
        bus += [(12, 300), (14, 300), (15, 300)]
    yield 'I2C', 4, bus, 100000
    _, crc = enc.encode(octets(data[:7]), 40, 140)
    yield '1-Wire', 2, onewire(bytes([51])+data[:7]+bytes([crc])), 14285
    yield 'CAN', 2, can(enc, 0x155, data), 1000000
    yield 'USB LS', 2, usb(enc, 0x523, True)+usb(enc, data, False), 1500000
    yield 'WS2812B', 1, [(v,t) for b in data[:6] for x in bits(b,8,True)
                        for h in [42 if x else 21] for v,t in [(1,h),(0,75-h)]]+[(0,18000)], 800000
    taps = [4]*5+[0,4,0,0]+[x+8*y+4*int(i==31) for i,(x,y) in
            enumerate(zip(octets(data[:4]),octets(data[4:])))]+[4,0]
    yield 'JTAG', 4, [(x+c,3) for x in taps for c in (0,2)], 10000000


def compile_burst(name, lanes, wave):
    if not 0 < len(wave) <= 512:
        raise ValueError('burst exceeds SRAM')
    mask = (1 << lanes)-1
    words = []
    for j,(level,t,*wait) in enumerate(wave):
        if not 3 <= t <= 65536:
            raise ValueError('duration out of range')
        outputs = ((mask & ~level) << 4 if name in ('I2C','1-Wire')
                   else mask << 4 | level)
        words.append(outputs | (t-1)<<8 | bool(wait)<<24 |
                     (j==len(wave)-1)<<25 | (name=='SPI 0' and bool(level&2))<<26)
    setup = packet(0) + configure(mask) + csr(0,41,1)
    for pc, word in enumerate(words):
        setup += write_word(1,pc,word)
    return words, setup + packet(1)
