"""Programs for a single shared-edge lane. No data waveform in the table."""
from compiler.runtime import configure, packet, link, compact_config
from compiler.table_asm import StrideTable, CompileError

RISE,FALL = 2,3
LOW,TX,RELEASE,DRAIN = 1,3,4,7
IN,OUT = 1,2


def spi_target(mode):
    """UIO0 response, UIO1 data, UIO2 clock, UIO3 active-low select."""
    if mode not in range(4):
        raise CompileError("invalid clock mode")
    idle,phase = divmod(mode,2)
    sample = FALL if idle ^ phase else RISE
    launch = 5 - sample
    t = StrideTable()
    t.state("transfer",2)
    t.rule("transfer","transfer",sample,op=IN)
    t.rule("transfer","transfer",launch,pin=TX)
    return (packet(0)+configure(1,mask=2,msb=True,idle=None)+link(1)+
            compact_config(0,t,initial="transfer",restart="transfer",
                clock=2,sample=1,trigger=3,hold=True,duplex=True,
                arm=None if phase else int(launch==RISE),hot=t.entries))


def i2c_target(address, reject_high=False):
    """UIO0 open drain tied to UIO1 input. UIO2 clock. Address includes no R/W bit."""
    if address not in range(128):
        raise CompileError("7-bit address required")
    t = StrideTable()
    # Each row consumes one external edge. Unconditional rows take one word.
    for name in [*range(8),"taken"]:
        t.state(name,2)
    t.state("respond",1)
    for name in ["start","wa","wr","ra","rr","halt","ack","release","park",
                 *("f"+str(j) for j in range(7)),
                 *("d"+str(j) for j in range(8)),
                 *("l"+str(j) for j in range(8)),
                 *("t"+str(j) for j in range(8)),
                 *("h"+str(j) for j in range(8))]:
        t.state(name,0)
    def rule(src,dst,bit=None,**kw):
        t.rule(src,dst,RISE,bit,**kw)
    rule("start",0)
    rule("park","park",mask=0,pin=RELEASE)
    for j in range(7):
        bit=address>>(6-j)&1
        rule(j,"f"+str(j),bit)
        rule(j,"park",1-bit,mask=0,pin=RELEASE)
        rule("f"+str(j),j+1)
    rule(7,"wa",0)
    rule(7,"ra",1)
    rule("wa","wr",pin=LOW)
    rule("wr","l0")
    for j in range(8):
        rule("l"+str(j),"d"+str(j),pin=RELEASE)
        rule("d"+str(j),"l"+str(j+1) if j<7 else "respond",op=IN)
    rule("respond","ack",1,pin=LOW)
    rule("respond","park",0,pin=RELEASE,mask=0)
    rule("ack","l0")
    rule("ra","rr",pin=LOW)
    rule("rr","t0")
    for j in range(8):
        rule("t"+str(j),"h"+str(j),pin=DRAIN,op=OUT)
        rule("h"+str(j),"t"+str(j+1) if j<7 else "release")
    rule("release","taken",pin=RELEASE)
    rule("taken","t0",0)
    rule("taken","park",1,mask=0)
    return (packet(0)+configure(1,mask=0,msb=True,idle=None)+link(1)+
            compact_config(0,t,initial="park",restart="start",clock=2,sample=1,
                           trigger=1,level=0,qualify=True,enable_on_abort=True,
                           compare=(0,128 if reject_high else 0)))


def uart_pair(baud):
    """Use 16-way descriptors for timed RX/TX, 11-bit chain fragments."""
    from compiler.protocols.lanes import uart
    result=packet(0)
    for rx in (False,True):
        lane=int(rx)
        t=StrideTable()
        for i in range(32):
            t.state(i,3,i*16)
        for key,word in uart(baud,rx,limit=2047).items():
            # Legacy FIFO load used an expired zero counter to fire LAST.
            # Compact zero disarms. Request the earliest SRAM issue explicitly.
            if not rx and key>>4==0 and key&7==4:
                word |= 3<<6
            t.rule(key>>4,word>>27,key&7,key>>3&1,pin=word>>23&7,
                   error=word>>26&1,reload=word>>6&4095,op=word>>3&7,mask=word&7)
        result+=configure(1<<lane,mask=2 if rx else 4,source=lane,drive=not rx)
        result+=link(1<<lane)+compact_config(lane,t,initial=0,restart=0,
                   clock=lane,sample=lane,trigger=6,level=1,stream=False)
    return result
