"""Black-box binary command fixtures. Tokens abstract bus transactions."""
class Fixture:
    def __init__(self, name, period, states):
        self.name=name
        self._period=period
        self._states=states
        self.reset()

    def beacon(self):
        return [(2*(i%2),self._period) for i in range(32)]

    def reset(self):
        self._state=0

    def step(self, tx, echo):
        self._state,response=self._states[self._state][tx]
        return response

    def accepts(self, word, ps):
        s=0
        for bit in word[:-1]:
            s=self._states[s][int(bit)][0]
        n=(s*17+int(word[-1])*11+self._period*3)%29
        return 425+8*n <= ps <= 2510+9*n


def fixtures():
    # Each tuple supplies the next state and one wire response for symbols 0/1.
    # Sensor: start/address, register select, repeated start, read and burst ACK.
    yield Fixture('sensor',11,[
        ((0,0),(1,0)), ((0,0),(2,1)), ((3,1),(4,1)),
        ((0,0),(5,1)), ((0,0),(6,1)), ((0,0),(6,0)), ((0,1),(5,1))])
    # Flash: select, status vs WREN, latch, program, busy poll and completion.
    yield Fixture('flash',13,[
        ((0,0),(1,0)), ((0,0),(2,1)), ((3,1),(2,1)),
        ((4,0),(3,0)), ((5,0),(4,0)), ((0,1),(2,0))])
    # EEPROM: reset, presence, address, two-symbol challenge, response and ACK.
    yield Fixture('eeprom',9,[
        ((1,1),(0,0)), ((0,0),(2,1)), ((3,0),(4,0)),
        ((5,1),(6,0)), ((6,0),(5,1)), ((0,0),(7,1)),
        ((0,1),(7,0)), ((0,1),(2,0))])
