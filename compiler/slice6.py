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
