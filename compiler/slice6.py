from .runtime import packet


def csr(lane,index,value):
    assert 0<=lane<4
    return packet(13,8+lane,bytes([index,value]))


def prefix_config(bits,seed):
    assert len(bits)<=64 and 0<seed<2**32
    data=sum(int(x)<<i for i,x in enumerate(bits))
    pairs=[]
    for i,x in enumerate(data.to_bytes(8,'little')):
        pairs+=csr(0,i,x)
    for i,x in enumerate(seed.to_bytes(4,'little')):
        pairs+=csr(0,12+i,x)
    return pairs+csr(0,8,128+len(bits))


def codec_config(i,mode,poly,initial):
    data=bytes([mode])+poly.to_bytes(2,'little')+initial.to_bytes(2,'little')
    return [p for j,x in enumerate(data) for p in csr(i,35+j,x)]


def field_format(width,poly,seed,limit,*,reflect=False,ones=False,invert=False,nrzi=False):
    if not (1<=width<=16 and 0<=limit<=7 and 0<=poly<1<<width and 0<=seed<1<<width):
        raise ValueError("invalid serializer parameters")
    mode = (width-1) | invert<<4 | reflect<<5 | ones<<6 | nrzi<<7
    return sum((csr(0,60+i,v) for i,v in enumerate(
        (mode,seed&255,seed>>8,poly&255,poly>>8,limit))),[])


def protected_field(length,usb):
    if usb:
        n=5 if length==11 else 16
        fmt=field_format(n,0x14 if n==5 else 0xa001,(1<<n)-1,6,
                         reflect=True,ones=True,invert=True,nrzi=True)
    else:
        fmt=field_format(15,0x4599,0,5)
    return fmt+csr(0,47,length)
