"""Private fixtures, accessed by the learner only through wire transactions."""
from verification.decoders.analyze import crc


class Device:
    def __init__(self,name):
        self.name=name
        self.period=11 if name=='D' else 9
        self.size=10 if name=='D' else 6
        magic='110101001011001011100101'
        self.key=magic+format(crc(list(map(int,magic)),8,7),'08b') if name=='D' else ''
        self.reset()

    def beacon(self):
        for i in range(32):
            yield 2*(i%2),self.period

    def traffic(self):
        return ['0'*k+self.key+format(3*k,'08b') for k in (4,6,9)]

    def reset(self):
        self.q=0
        self.last=0
        self.open=not self.key

    def unlock(self,wire):
        self.open=wire==self.key
        return self.open

    def step(self,tx,echo):
        assert self.open
        if self.name=='E':
            assert echo==self.last
            h=self.q//2
            y=int(h==2 and echo!=tx)
            self.q=((h+1+tx+echo)%3)*2+tx
        else:
            y=int(self.q in (4,9) and tx==self.q%2)
            self.q=(self.q+(1 if tx==0 else 3))%10
        self.last=tx
        return y

    def edges(self,word):
        self.reset()
        self.open=True
        for x in word[:-1]:
            self.step(int(x),self.last)
        v=(13*self.q+7*int(word[-1])+self.last*(11 if self.name=='E' else 0))%32
        return 38+v*1.03,178+v*.97

    def sample(self,word,code,noise):
        lo,hi=self.edges(word)
        return lo<=code+noise<=hi
