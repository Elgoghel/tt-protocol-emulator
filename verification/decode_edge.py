"""Independently decode the pin captures, including both physical CS directions."""
import json
from pathlib import Path
from verification import decode_lanes as sig


def main(directory="docs/edge"):
    sig.D=Path(directory)
    sig.out=Path("build/sigrok/edge")
    sig.out.mkdir(parents=True,exist_ok=True)
    for name,rows in json.loads((sig.D/"cases.json").read_bytes()).items():
        if name.startswith("uart"):
            sig.check(name,rows)
        elif name.startswith("cs"):
            idle,phase=divmod(int(name[2:]),2)
            for col,label in enumerate(("mosi","miso")):
                spec=f"spi:mosi={1+col}:clk=0:cs=3:cpol={idle}:cpha={phase}"
                got=sig.fields(sig.decode(name,label,spec))
                assert got==[v[col] for v in rows for _ in range(2)],(name,label,got[:8])
        else:
            values=sig.decode(name,"bus","i2c:scl=0:sda=1")
            actual=[x for x in values if x in ("Start","Stop","ACK","NACK") or x.startswith(("Address ","Data "))]
            want=[]
            for frame in rows:
                want.append("Start")
                direction="read" if frame[0][0]&1 else "write"
                for i,(byte,ack) in enumerate(frame):
                    want.append(f"Data {direction}: {byte:02X}" if i else f"Address {direction}: {byte>>1:02X}")
                    want.append("ACK" if ack else "NACK")
                want.append("Stop")
            assert actual==want,(name,actual[:30],want[:30])
        print("Edge decode PASS",name,len(rows))


if __name__=="__main__":
    main()
