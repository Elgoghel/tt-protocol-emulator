"""Reference for a threshold switch on a one-bit synchronous service port.
The host sees only reset, a clock beacon and reply/valid pins.
"""
class Switch:
    name = 'switch'

    def beacon(self):
        return [(2*(i%2),16) for i in range(32)]

    def reset(self, defect=False):
        self._phase = 'locked'
        self._gain = 0
        self._fault = defect

    def transfer(self, bit):
        # Return the first valid clock and data level, held until next launch.
        s = self._phase
        if s == 'locked':
            if bit:
                self._phase = 'key2'
            return 1,0
        if s in ('key2','key3','key4'):
            want,nxt = {'key2':(0,'key3'),'key3':(1,'key4'),'key4':(1,'ready')}[s]
            self._phase = nxt if bit == want else 'error'
            return 2,int(self._phase=='ready')
        if s == 'ready':
            self._phase = 'control' if not bit else 'convert'
            return 1,1
        if s == 'control':
            self._phase = 'write' if bit else 'ready'
            return 2,1 if bit else self._gain
        if s == 'write':
            self._gain = bit
            self._phase = 'ready'
            return 2,1
        if s == 'convert':
            self._phase = 'error' if bit else 'armed'
            return 1,int(not bit)
        if s == 'armed' and bit:
            self._phase = 'ready'
            # Fixed stimulus between the low- and high-gain thresholds.
            return 3,self._gain ^ int(self._fault and self._gain)
        self._phase = 'error'
        return 1,0
