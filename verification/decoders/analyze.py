"""Decode captured levels and clock durations. No compiler/model imports."""
from zlib import crc32


def num(seq,lsb=False):
    return int(''.join(map(str,seq))[::-1 if lsb else 1],2)


def group(seq,n):
    assert len(seq)%n==0
    return [seq[i:i+n] for i in range(0,len(seq),n)]


def octets(seq):
    return bytes(num(x,True) for x in group(seq,8))


def levels(cap,t):
    assert all(dt==t for _,dt in cap)
    return [x for x,_ in cap]


def uart(cap,t,parity=None,stop=1):
    data=[]
    for f in group(levels(cap,t),9+stop+int(parity is not None)):
        assert f[0]==0 and all(f[-stop:])
        if parity is not None: assert sum(f[1:10])%2==parity
        data.append(num(f[1:9],True))
    return bytes(data)


def clocked(cap,dt):
    pairs=group(levels(cap,dt),2)
    assert all(a&2==0 and b&2 and a^b==2 for a,b in pairs)
    return [b for a,b in pairs]


def spi(cap,mode,dt=1):
    assert cap[0]==cap[-1]==(8+(2 if mode==3 else 0),dt)
    samples=clocked(cap[1:-1],dt)
    assert not any(a&8 for a in samples)
    return tuple(num([x>>j&1 for x in samples]) for j in (0,2))


def i2c(cap):
    data=[]
    prev=15
    stretched=0
    for x,t in cap:
        scl=x&10==10
        sda=x&5==5
        if x&2 and not x&8: stretched+=t
        if scl and prev&10!=10: data.append(int(sda))
        prev=x
    assert cap[:2]==[(15,300),(14,300)] and cap[-2:]==[(14,300),(15,300)]
    assert len(data)==19 and data[7:9]==[0,0] and data[-1]==0 and stretched
    return num(data[:7]),num(data[9:17]),data[17],stretched


def crc(bits,width,poly,seed=0,reverse=False):
    reg=seed
    for bit in bits:
        if reverse:
            low=reg&1
            reg=(reg>>1)^((poly) if low!=bit else 0)
        else:
            reg=reg*2
            if bit!=reg>>width: reg^=poly
            reg%=1<<width
    return reg


def one(cap):
    assert cap[:4]==[(14,28800),(15,1800),(13,7200),(15,21000)]
    seq=[]
    pos=4
    while pos<len(cap):
        duration=0
        while duration<4200:
            x,t=cap[pos]
            if duration<=900<duration+t: seq.append(int(x&3==3))
            duration+=t
            pos+=1
        assert duration==4200
    assert len(seq)==72 and num(seq[:8],True)==51 and crc(seq[8:],8,140,reverse=True)==0
    return octets(seq[:-8])


def destuff(seq,k):
    clean=[]
    last=None
    n=0
    for x in seq:
        if n==k:
            assert last!=x
        else:
            clean.append(x)
        n=0 if k==6 and not x else n+1 if x==last else 1
        last=x
    assert n<k
    return clean


def can(cap):
    wire=levels(cap,60)
    assert wire[-10:]==[3,1]+[3]*8
    f=destuff([x&1 for x in wire[:-10]],5)
    assert f[0]==0 and not any(f[12:15]) and crc(f,15,0x4599)==0
    assert len(f)==34+num(f[15:19])*8
    return num(f[1:12]),bytes(num(x) for x in group(f[19:-15],8))


def usb(cap):
    assert cap[-2:]==[(0,80),(1,40)]
    states=levels(cap[:-2],40)
    assert set(states)=={1,2}
    stream=[int(x==y) for x,y in zip([1]+states,states)]
    assert stream[:8]==[0]*7+[1]
    f=destuff(stream[8:],6)
    pid=num(f[:8],True)
    assert pid>>4^pid&15==15
    if pid==225:
        assert len(f)==24 and crc(f[8:],5,20,31,True)==6
        return num(f[8:19],True)
    assert pid==195 and crc(f[8:],16,40961,65535,True)==0xb001
    return octets(f[8:-16])


def ethernet(cap):
    pairs=group(levels(cap,3),2)
    assert all(x!=y for x,y in pairs)
    f=octets([y for x,y in pairs])
    assert f[:8]==bytes([85]*7+[213]) and len(f)>=72
    assert int.from_bytes(f[-4:],'little')==crc32(f[8:-4])
    return f[8:-4]


def leds(cap):
    assert cap[-1][0]==0 and cap[-1][1]>=16800
    out=[]
    for (x,a),(y,b) in group(cap[:-1],2):
        assert (x,y)==(1,0) and a+b==75 and a in (21,42)
        out.append(int(a>30))
    return bytes(num(v) for v in group(out,8))


def ps2(cap):
    samples=[]
    for (a,t),(b,u) in group(cap,2):
        assert t==u==2000 and a&10==10 and b&10!=10 and a&5==b&5
        samples.append(int(b&5==5))
    return uart([(x,4000) for x in samples],4000,1)


def audio(cap):
    f=clocked(cap,10)
    assert len(f)==32 and [x>>2 for x in f]==[0]*15+[1]*16+[0]
    return tuple(num([v&1 for v in half]) for half in group(f,16))


def tap(cap,dt=2):
    # IEEE TAP subset from reset via Select-DR through Update-DR.
    edges=[(1,0),(1,2),(3,9),(4,5),(4,5),(6,8),(6,7),(4,8),(1,2)]
    state=0
    tx=[];rx=[]
    for v in clocked(cap,dt):
        if state==4:
            tx.append(v&1)
            rx.append(v>>3)
        state=edges[state][v>>2&1]
    assert state==1 and len(tx)==32
    return num(tx,True),num(rx,True)


def nec(cap):
    assert cap[:2]==[(1,540000),(0,270000)] and cap[-1]==(1,33750)
    seq=[]
    for (x,t),(y,u) in group(cap[2:-1],2):
        assert x==1 and y==0 and t==33750 and u in (33750,101250)
        seq.append(int(u>50000))
    a,b,c,d=octets(seq)
    assert a^b==c^d==255
    return a,c
