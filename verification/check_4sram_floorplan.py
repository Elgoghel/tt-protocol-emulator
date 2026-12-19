"""Integer-nm preflight against the Gate 1C die and conservative row envelope."""
import json
from pathlib import Path
from itertools import combinations

DIE = (1724160,710640)
CORE = (2880,3780,1721280,706860)
W,H = 416640,191340


def check():
    cfg=json.loads(Path("src/config.json").read_text())
    inst=cfg["MACROS"]["RM_IHPSG13_1P_512x32_c2_bm_bist"]["instances"]
    assert set(inst)=={f"sram{i}" for i in range(4)}
    assert set(cfg["PDN_MACRO_CONNECTIONS"])=={
        f"{name} VPWR VGND {p} VSS!" for name in inst for p in ("VDD!","VDDARRAY!")}
    coords=[]
    for i in range(4):
        m=inst[f"sram{i}"]
        x,y=(round(1000*t) for t in m["location"])
        assert (x-228160)%11240==0 and y%3780==0
        assert m["orientation"]==("FS" if i<2 else "N")
        assert min(x-CORE[0],y-CORE[1],CORE[2]-x-W,CORE[3]-y-H)>=20000
        if i>=2:
            assert x==coords[i-2][0]
        coords.append((x,y))
        print(f"sram{i} {m['orientation']} ({x/1000:.2f},{y/1000:.2f}) um")
    # Reserve the upper-left signal channel above the full SRAM2 OBS.
    # Use the actual Metal3 track pitch and leave the edge spacing intact.
    top=coords[2][1]+H
    tracks=sum(top+340<=t<=CORE[3]-340 for t in range(420,CORE[3],420))
    print(f"SRAM2 top clearance={(CORE[3]-top)/1000:.2f} um, M3 track centers={tracks}")
    assert CORE[3]-top>=39240
    boxes=set()
    for layer,*values in (line.split() for line in cfg['ROUTING_OBSTRUCTIONS']):
        assert layer=='Metal4'
        boxes.add(tuple(round(1000*float(v)) for v in values))
    assert boxes=={(x+500,y+500,x+W-500,y+H-500) for x,y in coords}
    gaps=[]
    for (x,y),(u,v) in combinations(coords,2):
        dx,dy=abs(x-u)-W,abs(y-v)-H
        assert max(dx,dy)>=40000
        if min(dx,dy)<0:
            gaps.append(max(dx,dy)/1000)
    area=4*W*H
    print(f"overlaps=0 channels={sorted(set(gaps))} um halo>=20 um pitch=11.24 um hooks=8")
    print(f"SRAM={area/1e6:.4f} um^2 die={DIE[0]*DIE[1]/1e6:.4f} um^2 fraction={100*area/DIE[0]/DIE[1]:.5f}%")
    return coords


if __name__=="__main__":
    check()
