"""Decode pad-derived symbols and assert format, timing and known fixture values."""
from verification.decoders.analyze import num,group,levels,clocked,octets,uart,crc


def decode(name,c):
    data=b'\xa5\x5a\xc3\x16'
    if name in ['UART 8O1','UART 8E1']:
        assert uart(c,60,int(name=='UART 8O1'))==data
    elif name=='UART 9-bit':
        words=group(levels(c,60),11)
        assert all(a[0]==0 and a[-1]==1 for a in words)
        assert [num(a[1:10],True) for a in words]==[421,90,195,22]
    elif name=='LIN 2.1':
        assert c[:2]==[(0,39000),(1,3000)]
        sync,pid,*body=uart(c[2:],3000)
        b=[pid>>i&1 for i in range(8)]
        assert sync==85 and pid&63==18 and bytes(body[:-1])==data
        assert b[6]==b[0]^b[1]^b[2]^b[4] and b[7]==1^b[1]^b[3]^b[4]^b[5]
        assert (sum(body)+pid)%255==0
    elif name=='Modbus RTU':
        assert c[0]==c[-1]==(1,24000)
        msg=uart(c[1:-1],600,0)
        assert msg.hex()=='010300000002c40b'
    elif name=='RS-485 DE turnaround':
        assert c[0]==(3,600) and c[-1]==(1,1200) and all(v&2 for v,t in c[:-1])
        assert uart([(v&1,t) for v,t in c[1:-1]],600)==data
    elif name in ('SPI 1','SPI 2'):
        idle=0 if name=='SPI 1' else 2
        assert c[0]==c[-1]==(idle+4,6) and c[1]==(idle,6)
        pairs=group(levels(c[2:-1],6),2)
        assert all(x in (2,3) and y==x-2 for x,y in pairs)
        assert num([y for x,y in pairs])==165
    elif name=='Dual SPI data':
        pairs=clocked(c,6)
        assert bytes(num([v>>i&1 for v in g for i in (0,2)]) for g in group(pairs,4))==data
    elif name=='Microwire write':
        assert c[0]==c[-1]==(0,30)
        a=clocked(c[1:-1],30)
        assert all(x&4 for x in a)
        b=[x&1 for x in a]
        assert b[:3]==[1,0,1] and num(b[3:9])==17 and num(b[9:])==42330
    elif name=='TDM audio':
        a=clocked(c,6)
        assert [i for i,x in enumerate(a) if x&4]==[0]
        assert bytes(num([x&1 for x in g]) for g in group(a,8))==data
    elif name=='MDIO Clause 22':
        a=[x&1 for x in clocked(c,12)]
        assert a[:32]==[1]*32 and num(a[32:36])==5
        assert num(a[36:41])==1 and num(a[41:46])==4
        assert a[46:48]==[1,0] and num(a[48:])==42330
    elif name=='APA102':
        a=[x&1 for x in clocked(c,6)]
        assert num(a[:32])==0 and num(a[32:64])==0xef146307 and a[64:]==[1]*32
    elif name=='SD SPI CMD0':
        a=clocked(c,75)
        assert a[:80]==[7]*80 and a[-8:]==[7]*8 and all(x<4 for x in a[80:-8])
        assert num([x&1 for x in a[80:-8]])==0x400000000095
    elif name.startswith('DShot'):
        t=400 if name=='DShot150' else 200
        assert c[-1]==(0,6000)
        b=[]
        for (hi,u),(lo,v) in group(c[:-1],2):
            assert hi==1 and lo==0 and u+v==t and u*8 in (3*t,6*t)
            b.append(int(u>v))
        a=num(b)
        assert len(b)==16 and a>>4==2468 and (a^a>>4^a>>8^a>>12)&15==0
    elif name.startswith('DHT'):
        assert c[:2]==[(0,4800),(1,4800)] and c[-1]==(0,3000)
        b=[]
        for low,(hi,v) in group(c[2:-1],2):
            assert low==(0,3000) and hi==1 and v in (1560,4200)
            b.append(int(v>3000))
        x=[num(y) for y in group(b,8)]
        assert x[-1]==sum(x[:-1])%256
        assert x[:-1]==([43,0,23,0] if name=='DHT11' else [2,15,0,238])
    elif name=='RC5':
        a=group(levels(c,53340),2)
        assert all(x!=y for x,y in a)
        b=[y for x,y in a]
        assert b[:3]==[1,1,0] and num(b[3:8])==5 and num(b[8:])==14
    elif name=='Wiegand 26':
        a=[]
        for (x,t),idle in group(c,2):
            assert (x in (1,2) and t==3000 and idle==(3,57000))
            a.append(int(x==1))
        assert len(a)==26 and num(a[1:25])==0x45789a and sum(a[:13])%2==0 and sum(a[13:])%2==1
    elif name=='MFM channel bits':
        a=levels(c,60)
        assert octets(a[1::2])==data
        assert all(a[i]==int(a[i+1]==0 and (i==0 or a[i-1]==0)) for i in range(0,len(a),2))
    elif name=='Biphase mark':
        a=levels(c,60)
        assert a[0]==1 and all(x!=y for x,y in zip(a[1::2],a[2::2]))
        assert octets([x^y for x,y in group(a,2)])==data
    elif name=='HDLC':
        a=levels(c,60)
        assert num(a[:8])==num(a[-8:])==126
        s=''.join(map(str,a[8:-8]))
        assert '111111' not in s
        b=list(map(int,s.replace('111110','11111')))
        assert octets(b[:-16]).hex()=='ff030021fff8' and crc(b,16,0x8408,65535,True)==0xf0b8
    elif name=='SMBus PEC':
        assert c[:2]==[(15,300),(14,300)] and c[-3:]==[(12,300),(14,300),(15,300)]
        msg=[]
        for f in group(levels(c[2:-3],300),18):
            assert all(a^b==2 and b&2 for a,b in group(f,2))
            assert f[-1]==11
            msg.extend(x&1 for x in f[1:16:2])
        assert num(msg[:24])==0xa4165a and len(msg)==32 and crc(msg,8,7)==0
    elif name=='SWD turnaround':
        edges=clocked(c,6)
        a=[x&1 for x in edges]
        assert num(a[:8],True)==165 and a[9:12]==[1,0,0]
        assert num(a[12:44],True)==0x2ba01477 and sum(a[12:45])%2==0
        assert len(a)==48 and a[-2:]==[0,0]
    else:
        raise AssertionError(name)
