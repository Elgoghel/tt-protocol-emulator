"""Transport input words for comparing native and WASM one tick at a time."""
import random
import struct
import sys
from sim.test_stride import spi, bus, Driver

rng = random.Random(252)
d = Driver()
for mode in range(4):
    spi(d,mode,rng,9)
bus(d,rng,0x52,1.25,3,bad=True)
for ui,p,n,_,_ in d.rows:
    sys.stdout.buffer.write(struct.pack("<I",65536+256*p+ui)*n)
