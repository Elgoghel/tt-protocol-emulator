"""Finite SRAM exercises. All times in 60 MHz cycles."""
from compiler.protocols.wires import serial,bits,octets
from compiler.protocols.bursts import Encoder


def ms(x,n=8):
    return bits(x,n,True)


def clk(seq,t=6):
    return [(x|c,t) for x in seq for c in (0,2)]


def pack(seq,t):
    return [(x,t) for x in seq]


def cases():
    data=bytes.fromhex('a55ac316')
    for odd in range(2):
        yield ('UART 8O1' if odd else 'UART 8E1'),1,1000000,serial(data,60,odd)
    yield 'UART 9-bit',1,1000000,pack([x for j,b in enumerate(data) for x in [0]+bits(b)+[int(j==0),1]],60)
    pid=0x92
    checksum=255-((pid+sum(data))%255)
    yield 'LIN 2.1',1,20000,[(0,39000),(1,3000)]+serial([85,pid,*data,checksum],3000)
    request=bytes.fromhex('010300000002')
    _,crc=Encoder().encode(octets(request),56,0xa001,65535)
    yield 'Modbus RTU',1,100000,[(1,24000)]+serial(request+crc.to_bytes(2,'little'),600,0)+[(1,24000)]
    yield 'RS-485 DE turnaround',2,100000,[(3,600)]+[(2+x,t) for x,t in serial(data,600)]+[(1,1200)]
    for mode in [1,2]:
        idle=mode&2
        wave=[(idle+4,6),(idle,6)]
        for b in ms(0xa5):
            wave.extend([(2+b,6),(b,6)])
        yield 'SPI '+str(mode),3,5000000,wave+[(idle+4,6)]
    yield 'Dual SPI data',3,5000000,clk([a+4*b for v in data for a,b in zip(ms(v)[::2],ms(v)[1::2])])
    yield 'Microwire write',3,1000000,[(0,30)]+clk([4+x for x in [1,0,1]+ms(17,6)+ms(0xa55a,16)],30)+[(0,30)]
    yield 'TDM audio',3,5000000,clk([x+4*(i==0) for i,x in enumerate(sum([ms(b) for b in data],[]))])
    yield 'MDIO Clause 22',2,2500000,clk([1]*32+[0,1,0,1]+ms(1,5)+ms(4,5)+[1,0]+ms(0xa55a,16),12)
    yield 'APA102',2,5000000,clk([0]*32+ms(0xef)+ms(0x14)+ms(0x63)+ms(0x07)+[1]*32)
    yield 'SD SPI CMD0',3,400000,clk([5]*80+sum([ms(b) for b in bytes.fromhex('400000000095')],[])+[5]*8,75)
    for rate in (150000,300000):
        a=1234<<1
        word=(a<<4)|((a^(a>>4)^(a>>8))&15)
        t=60000000//rate
        yield 'DShot'+str(rate//1000),1,rate,[(v,d) for b in ms(word,16) for h in [t*(6 if b else 3)//8] for v,d in [(1,h),(0,t-h)]]+[(0,6000)]
    for typ,frame in [('DHT11',[43,0,23,0]),('DHT22',[2,15,0,238])]:
        yield typ,1,'26/70 us',[(0,4800),(1,4800)]+[(v,d) for byte in frame+[sum(frame)&255] for b in ms(byte) for v,d in [(0,3000),(1,4200 if b else 1560)]]+[(0,3000)]
    rc=[1,1,0]+ms(5,5)+ms(14,6)
    yield 'RC5',1,'889 us half',pack([v for b in rc for v in (1-b,b)],53340)
    raw=ms(0x45789a,24)
    wg=[sum(raw[:12])%2]+raw+[1-sum(raw[12:])%2]
    yield 'Wiegand 26',2,1000,[(v,d) for b in wg for v,d in [(3^(1<<b),3000),(3,57000)]]
    seq=octets(data)
    mfm=[]
    prev=0
    level=0
    bmc=[]
    for x in seq:
        mfm.extend([int(not(prev or x)),x])
        prev=x
        level^=1
        bmc.append(level)
        level^=x
        bmc.append(level)
    yield 'MFM channel bits',1,500000,pack(mfm,60)
    yield 'Biphase mark',1,500000,pack(bmc,60)
    raw=octets(bytes.fromhex('ff030021fff8'))
    _,crc=Encoder().encode(raw,56,0x8408,65535)
    wire=[]
    n=0
    for x in raw+bits(crc^65535,16):
        wire.append(x)
        n=n+1 if x else 0
        if n==5:
            wire.append(0)
            n=0
    yield 'HDLC',1,1000000,pack(bits(126)+wire+bits(126),60)
    # SMBus write byte. Separate open-drain SDA and ACK contributors.
    msg=[0xa4,0x16,0x5a]
    _,pec=Encoder().encode([x for v in msg for x in ms(v)],8,7)
    bus=[(15,300),(14,300)]
    for value in msg+[pec]:
        for b in ms(value)+[None]:
            hi=(14+b if b is not None else 11)
            bus.extend([(hi-2,300),(hi,300)])
    yield 'SMBus PEC',4,100000,bus+[(12,300),(14,300),(15,300)]
    # Bit 2 in the compiler stream marks target ownership of SWDIO.
    payload=bits(0x2ba01477,32)
    x=bits(0xa5)+[8]+[5,4,4]+[4+b for b in payload+[sum(payload)%2]]+[8,0,0]
    yield 'SWD turnaround',2,5000000,clk(x)
