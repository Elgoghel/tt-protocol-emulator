"""Compile wire programs to CSR streams, CAM entries and timed UI beats."""
from compiler.runtime import packet,configure,eq,link,hot_word
from compiler.slice6 import codec_config,prefix_config
from model.transducer_sim import pack_word

PINS=(0,2,4,5)


def bits(x,n=8,msb=False):
    v=[x>>i&1 for i in range(n)]
    return v[::-1] if msb else v


def octets(data):
    return [v for x in data for v in bits(x)]


def unpack(v):
    return sum((v>>p&1)<<i for i,p in enumerate(PINS))


def read(chip,i,j):
    return chip.send([(1,220+i),(0,j)])[-1]>>16&255


class Wire:
    def __init__(self,chip):
        self.chip=chip

    def start(self,n=1,mode=128,poly=0,init=0,cam=None,od=False):
        h=packet(0)+eq(1,len(cam or []),enable=cam is not None)+link(15,fast=True)
        for i in range(4):
            special=od or (cam is not None and i==0)
            h+=configure(1<<i,source=i,drive=i<n,idle=None if od else 1,
                         mask=2 if od else 4 if special else 0)
            h+=codec_config(i,0 if special or i>=n else mode if i==0 else 128,poly,init)
        if cam is not None:
            h+=prefix_config(cam,1)
        if od or cam is not None:
            for x in (0,1):
                h+=hot_word(15 if od else 1,x,(3,10)[x] if od else 7+8*x,
                    pack_word(0,pin_cmd=4 if od and x else 1+x,event_mask=2 if od else 4))
        self.chip.send(h)
        self.n=n
        self.mask=(1<<n)-1
        self.chip.run([(0,39,3),(16,231,1)])

    def tx(self,wave):
        rows=[]
        for x,t in wave:
            assert 0<=x<=self.mask
            while t:
                dt=min(t,65535)
                rows.append((self.mask*16+x,0,dt))
                t-=dt
        out=iter(self.chip.run(rows))
        capture=[]
        for _,t in wave:
            for j in range((t+65534)//65535):
                y=next(out)
                assert unpack(y)&self.mask==self.mask and not unpack(y>>24)&self.mask
                pins=unpack(y>>8)&self.mask
                if j: assert pins==capture[-1][0]
                else: capture.append((pins,t))
        return capture

    def encode(self,data,flags=0,poly=0,init=0):
        self.start(mode=128+flags,poly=poly,init=init)
        # Clock through every inserted bit, including a final pending stuff.
        rows=[]
        count=0
        prev=1
        for x in data:
            if flags&3==3 and count==(6 if flags&4 else 5):
                rows.append((16+x,0,1))
                prev=1-prev
                count=0 if flags&4 else 1
            rows.append((16+x,0,1))
            count=0 if flags&4 and not x else count+1 if prev==x else 1
            prev=x
        if flags&3==3 and count==(6 if flags&4 else 5):
            rows.append((16,0,1))
        out=self.chip.run(rows)
        assert all(v&1 for v in out)
        crc=read(self.chip,0,29)+256*read(self.chip,0,30)
        return [v>>8&1 for v in out],crc

    def stretched(self,address,value,nack,slave):
        """Advance the master only after both SCL drivers have released."""
        self.start(4,od=True)
        capture=[]
        def phase(levels,duration):
            pads=(levels&7)|((levels&8)<<2)
            _,sample=self.chip.run([(0,pads,2),(0,pads,duration-2)])
            assert not unpack(sample&sample>>8)
            actual=15^unpack(sample)
            capture.append((actual,duration))
            return actual
        phase(15,300)
        phase(14,300)
        for byte,ack in [(address*2,0),(value,nack)]:
            for i,x in enumerate(bits(byte,8,True)+[ack]):
                high=(14+x if i<8 else 11+4*x)
                phase(high-2,300)
                for _ in range(100):
                    observed=phase(high if slave(i) else high-8,60)
                    if observed&10==10:
                        break
                else:
                    raise TimeoutError('SCL held low')
                assert (observed&5==5)==bool(x)
                phase(high,240)
        phase(12,300)
        phase(14,300)
        phase(15,300)
        return capture

    def drain(self,wave,n=4):
        # Independent release requests for up to four open-drain outputs.
        # Preload the two-stage synchronizers before observing the bus.
        self.start(n,od=True)
        rows=[]
        for levels,t in wave:
            assert t>=3
            pads=(levels&7)|((levels&8)<<2)
            rows.extend([(0,pads,2),(0,pads,t-2)])
        out=self.chip.run(rows+[(0,pads,2)])
        result=[]
        for i,(_,t) in enumerate(wave):
            a,b=out[2*i+1:2*i+3]
            assert not unpack(a&a>>8)&self.mask and (unpack(a)^unpack(b))&self.mask==0
            result.append((15^(unpack(a)&self.mask),t))
        return result


def serial(data,t,parity=None,stop=1):
    out=[]
    for v in data:
        frame=[0]+bits(v)
        if parity is not None: frame+=[v.bit_count()%2^parity]
        out.extend((x,t) for x in frame+[1]*stop)
    return out


def onewire(data):
    out=[(14,28800),(15,1800),(13,7200),(15,21000)]
    for i,x in enumerate(octets(data)):
        if i<8:
            low=360 if x else 3600
            out.extend([(14,low),(15,4200-low)])
        else:
            out.extend([(14,360),(15 if x else 13,3240),(15,600)])
    return out


def usb(w,data,token):
    pid=0xe1 if token else 0xc3
    body=bits(data,11) if token else octets(data)
    width=5 if token else 16
    _,crc=w.encode(body,32 if token else 56,20 if token else 0xa001,(1<<width)-1)
    packed,_=w.encode(bits(pid)+body+bits(~crc,width),7)
    line,_=w.encode(bits(128)+packed,1)
    w.start(2)
    return w.tx([(1 if x else 2,40) for x in line]+[(0,80),(1,40)])


def can(w,identifier,data):
    body=[0]+bits(identifier,11,True)+[0]*3+bits(len(data),4,True)
    body+=[b for x in data for b in bits(x,8,True)]
    _,crc=w.encode(body,16,0x4599)
    packed,_=w.encode(body+bits(crc,15,True),3)
    w.start(2)
    return w.tx([(2+x,60) for x in packed+[1]]+[(1,60)]+[(3,60)]*8)


def nec(address,command):
    frame=[(1,540000),(0,270000)]
    for x in octets([address,255-address,command,255-command]):
        frame.extend([(1,33750),(0,101250 if x else 33750)])
    return frame+[(1,33750)]
