"""Cycle reference for the SRAM0 timed transmitter, starting just after GO."""
class VectorTx:
    def __init__(self, words):
        self.words = words
        self.pc = self.output = self.samples = 0
        self.ticks = 2
        self.scl = [0, 0]
        self.wait = self.last = self.done = False

    def tick(self, pads):
        ready = self.scl.pop(0)
        self.scl.append(pads & 4)
        if self.ticks:
            self.ticks -= 1
        elif not self.done and (ready or not self.wait):
            if self.last:
                self.done = True
                self.output &= 15
            else:
                word = self.words[self.pc]
                self.output = word & 255
                self.ticks = max(2, word >> 8 & 65535)
                self.wait = bool(word & (1 << 24))
                self.last = self.pc == 511 or bool(word & (1 << 25))
                if word & (1 << 26):
                    self.samples = (self.samples * 2 + (pads >> 1 & 1)) & 255
                self.pc += 1
        return self.output
