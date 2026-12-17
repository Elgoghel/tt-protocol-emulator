"""Integer-cycle blind interval estimator. Python uses division, RTL a phase counter."""
class PeriodEstimator:
    def __init__(self,pin=1):
        self.level=self.prev=self.idle=pin
        self.period=self.age=self.longest=self.confidence=0
        self.seen=self.odd=self.timeout=self.overrun=False

    @property
    def locked(self):
        return self.confidence>=6 and not self.timeout

    @property
    def warning(self):
        return bool(self.period and not self.odd)

    def status(self):
        return (self.period<<5 | self.locked<<4 | self.idle<<3 |
                self.warning<<2 | self.timeout<<1 | self.overrun)

    def step(self,x,clear=False):
        if clear:
            self.__init__(x)
            return
        if x==self.prev and x!=self.level:
            d,p=self.age,self.period
            if d>self.longest:
                self.longest,self.idle=d,self.level
            if self.seen and not self.timeout and d>=4:
                if not p or d<p-1:
                    self.period,self.confidence,self.odd=d,1,False
                else:
                    q=(d+p//2)//p
                    if abs(d-p*q)<=1:
                        self.confidence=min(15,self.confidence+1)
                        self.odd |= q>1 and bool(q%2)
                    else:
                        self.confidence=0
            else:
                self.confidence=0
            self.age,self.seen,self.level,self.timeout=1,True,x,False
        elif self.age==65535:
            self.timeout,self.overrun,self.idle,self.confidence=True,self.seen,self.level,0
        else:
            self.age+=1
        self.prev=x
