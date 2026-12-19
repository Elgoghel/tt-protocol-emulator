"""Clock-level references for extended EQ, recorder and streaming conditioner."""
from dataclasses import dataclass,field

MASK=0x80200003


def advance(x):
    return (x>>1) ^ (MASK if x&1 else 0)


@dataclass
class Burst:
    seed:int
    prefix:tuple
    budget:int
    used:int=0
    steps:int=0
    halted:bool=False

    def __post_init__(self):
        self.head=self.prefix[self.used] if self.used<len(self.prefix) else None

    def step(self,divergence=False):
        self.halted |= divergence
        if self.halted:
            return None
        if self.head is not None:
            bit=self.head
            self.used+=1
            self.head=self.prefix[self.used] if self.used<len(self.prefix) else None
            return bit
        if self.steps==self.budget:
            return None
        x=self.seed&1
        self.seed=advance(self.seed)
        self.steps+=1
        return x


@dataclass
class Recorder:
    post:int
    ptr:int=0
    left:int=None
    ram:list=field(default_factory=lambda:[None]*512)

    pending:int=None

    def step(self,cycle,pads,states,fault,emit):
        if self.left==0:
            return
        word=self.pending
        self.pending=(pads<<24)|(states<<16)|(fault<<12)|(emit<<8)|(cycle&255)
        if word is None:
            return
        self.ram[self.ptr]=word
        self.ptr=(self.ptr+1)%512
        if self.left is not None:
            self.left-=1
        elif word & 0xf000:
            self.left=self.post


@dataclass
class Transition:
    coverage:int=0
    fine:int=0

    def retire(self,state,tap,target=None,offset=0):
        self.coverage|=1<<state
        self.fine=(tap*8+(offset if state==target else 0))%256


class Codec:
    def __init__(self,mode,poly,initial):
        self.mode=mode
        self.kind=mode&3
        self.k=6 if mode&4 else 5
        self.width=(5,8,15,16)[mode>>3&3]
        self.mask=(1<<self.width)-1
        self.poly=poly
        self.crc=initial&self.mask
        self.tx=self.rx=1
        self.tx_count=self.rx_count=0
        self.second=False
        self.error=False
        self.saved=self.first=0

    def count(self,last,x,n):
        if self.k==6 and not x:
            return 0
        return n+1 if last==x else 1

    def step(self,x,y):
        ready=valid=True
        out,decoded=x,y
        if self.kind==1:
            out=self.tx if x else 1-self.tx
            decoded=int(y==self.rx)
        elif self.kind==2:
            ready=not self.second
            valid=self.second
            decoded=self.first
            if ready:
                self.first,self.saved=y,x
            else:
                out=1-self.saved
                self.error |= self.first==y
            self.second=not self.second
        elif self.kind==3:
            if self.tx_count==self.k:
                out=1-self.tx
                ready=False
            if self.rx_count==self.k:
                valid=False
                self.error |= y==self.rx
                self.rx_count=int(self.k==5)
            else:
                self.rx_count=self.count(self.rx,y,self.rx_count)
            self.tx_count=self.count(self.tx,out,self.tx_count)
        self.tx,self.rx=out,y
        take,data=(valid,decoded) if self.mode&64 else (ready,x)
        if take:
            if self.mode&32:
                feedback=self.crc&1
                self.crc>>=1
            else:
                feedback=self.crc>>(self.width-1)
                self.crc<<=1
            if feedback!=data:
                self.crc^=self.poly
            self.crc&=self.mask
        return out,decoded,valid,ready
