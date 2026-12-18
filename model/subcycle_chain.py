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

    zero_count:int=None
    zeroing:bool=False
    saturated:bool=False

    def start(self,deskew,zero_fixture=False):
        if not self.phase:
            self.zeroing=zero_fixture and deskew
            if zero_fixture:
                self.zero_count=None
            self.phase=1
            self.deskew=deskew
            self.valid=self.error=self.returning=False
            self.skew=0

    def step(self,ps,loop):
        if not self.phase:
            return
        if self.phase==5:
            taps=min(208,max(0,(8333-(loop if self.returning else 0))//ps))
            self.snapshot=(1<<taps)-1
            self.count=0
        if self.phase>=6:
            self.count+=self.snapshot&1
            self.snapshot>>=1
        if self.phase!=213:
            self.phase+=1
            return
        self.phase=0
        reference=self.scale//2 if self.zero_count is None else self.zero_count
        if self.count in (0,208) or self.returning and not self.zeroing and self.count>reference:
            self.error=True
        elif self.returning:
            if self.zeroing:
                self.zero_count=self.count
            self.skew=0 if self.zeroing else reference-self.count
            self.valid=True
        else:
            self.scale=2*self.count
            self.returning=self.deskew
            self.phase=int(self.returning)
            self.valid=not self.returning

    def tx(self,pin,oe,fine,enabled,run,permit):
        if not enabled or not run:
            self.saturated=False
            self.history=self.enables=self.selected=0
            return (0,0) if enabled else (pin,oe)
        if not self.history:
            adjusted=(fine>>2)-(self.skew if self.deskew and self.valid else 0)
            self.saturated=adjusted<0
            self.selected=max(0,adjusted)
        self.history=(self.history*2+pin)&7
        self.enables=(self.enables*2+oe)&3
        return self.history>>1&1,(self.enables>>1)&permit
