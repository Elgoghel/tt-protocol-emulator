"""Cycle model, in ps, using a half-period launch and serial population count."""
from dataclasses import dataclass


@dataclass
class Subcycle:
    phase:int=0
    returning:bool=False
    deskew:bool=False
    valid:bool=False
    error:bool=False
    count:int=0
    snapshot:int=0
    scale:int=0
    skew:int=0
    selected:int=0
    history:int=0
    enables:int=0

    def start(self,deskew):
        if not self.phase:
            self.phase=1
            self.deskew=deskew
            self.valid=self.error=self.returning=False
            self.skew=0

    def step(self,ps,loop):
        if not self.phase:
            return
        if self.phase==5:
            taps=min(112,max(0,(8333-(loop if self.returning else 0))//ps))
            self.snapshot=(1<<taps)-1
            self.count=0
        if self.phase>=6:
            self.count+=self.snapshot&1
            self.snapshot>>=1
        if self.phase!=117:
            self.phase+=1
            return
        self.phase=0
        if self.count in (0,112) or self.returning and 2*self.count>self.scale:
            self.error=True
        elif self.returning:
            self.skew=self.scale//2-self.count
            self.valid=True
        else:
            self.scale=2*self.count
            self.returning=self.deskew
            self.phase=int(self.returning)
            self.valid=not self.returning

    def tx(self,pin,oe,fine,enabled,run,permit):
        if not enabled or not run:
            self.history=self.enables=self.selected=0
            return (0,0) if enabled else (pin,oe)
        if not self.history:
            self.selected=max(0,(fine>>3)-(self.skew if self.deskew and self.valid else 0))
        self.history=(self.history*2+pin)&7
        self.enables=(self.enables*2+oe)&3
        return self.history>>1&1,(self.enables>>1)&permit
