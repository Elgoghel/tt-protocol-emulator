"""Reference for the protected field, before transceiver framing."""
from collections import deque


class Live:
    def __init__(self, length, usb=False, divider=0):
        assert 0 < length < 128 and 0 <= divider < 256
        self.left = length
        self.usb = usb
        self.divider = divider
        self.width = (5 if length == 11 else 16) if usb else 15
        self.poly = {5: 0x14, 15: 0x4599, 16: 0xa001}[self.width]
        self.crc = (1 << self.width)-1 if usb else 0
        self.tail = self.width
        self.q = deque()
        self.prior = self.decoded = 1
        self.run_count = self.rx = 0
        self.phase = self.streak = self.pos = 0
        self.line = self.last = 1
        self.done = self.fault = self.started = self.sent = False

    def step(self, byte=None):
        if self.sent:
            bit = int(self.line == self.prior) if self.usb else self.line
            if self.run_count != (6 if self.usb else 5):
                self.rx = (bit<<7) | (self.rx>>1)
            elif bit == self.decoded:
                self.fault = True
            self.run_count = self.run_count+1 if self.decoded == bit else 1
            if self.usb and not bit:
                self.run_count = 0
            self.prior, self.decoded = self.line, bit
        tick = not (self.done or self.fault or self.phase) and (self.started or bool(self.q))
        space = len(self.q) < 2
        self.sent = False
        if self.phase:
            self.phase -= 1
        if tick:
            stuff = self.streak == (6 if self.usb else 5)
            if stuff:
                symbol = 1-self.last
            elif self.left and not self.q:
                self.fault = True
                symbol = None
            elif self.left or self.tail:
                end = self.crc & 1 if self.usb else self.crc >> 14
                self.crc = self.crc >> 1 if self.usb else (self.crc << 1) & 0x7fff
                if self.left:
                    symbol = (self.q[0] >> self.pos) & 1
                    if symbol != end:
                        self.crc ^= self.poly
                    self.left -= 1
                    self.pos = (self.pos+1)%8
                    if not self.pos:
                        self.q.popleft()
                else:
                    symbol = end ^ int(self.usb)
                    self.tail -= 1
            else:
                self.done = True
                self.line = 1
                symbol = None
            if symbol is not None:
                self.line = (self.line ^ (1-symbol)) if self.usb else symbol
                self.streak = self.streak+1 if self.last == symbol else 1
                if self.usb and not symbol:
                    self.streak = 0
                self.last = symbol
                self.phase = self.divider
                self.sent = self.started = True
        if byte is not None:
            if space:
                self.q.append(byte)
            else:
                self.fault = True
        return self.line

    def status(self):
        return (128*self.done + 64*self.fault + 32*self.started + 16*(len(self.q)<2)
                + 8*self.sent + 4*self.line + len(self.q))
