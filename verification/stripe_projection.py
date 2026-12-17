"""Project the last routed full-height M4 stripes onto the proposed stack.
Requires KLayout Python, the matching LEF/GDS and a dual-core GDS_logs.zip.
This is a geometric check only. It cannot verify via insertion or connectivity.
"""
import re
import sys
from zipfile import ZipFile
from sram_abstract import corrected
from .check_4sram_floorplan import check, W, H


def rects(raw):
    return [tuple(round(float(x)*1000) for x in s.split()) for s in re.findall(r'RECT ([0-9. ]+) ;',raw)]


def overlap(a,b):
    return max(a[0],b[0])<min(a[2],b[2]) and max(a[1],b[1])<min(a[3],b[3])


def project(archive,lef,gds):
    from pathlib import Path
    coords=check()
    raw,_=corrected(Path(lef),Path(gds))
    obs=rects(raw.split('  OBS')[1].split('LAYER Metal4 SPACING 0.21 ;')[1].split('LAYER')[0])
    assert obs
    pins={n:rects(raw.split('  PIN '+n+'\n')[1].split('  END '+n)[0])
          for n in ('VDD!','VDDARRAY!','VSS!')}
    with ZipFile(archive) as z:
        name=next(f for f in z.namelist() if f.endswith('.def') and 'extendpowerstripes' in f)
        nets=z.read(name).decode().split('SPECIALNETS ')[1].split('END SPECIALNETS')[0]
    # Translate the baseline column pattern by complete grid pitches only.
    # Actual grid continuity and pad keepouts still require the physical run.
    for i,(x,y) in enumerate(coords):
        delta=x-(228160 if i%2==0 else 947520)
        assert delta%44960==0
        print(f'column translation {delta/1000:.2f} um')
        def place(r):
            a,b,c,d=r
            return (x+a,y+H-d,x+c,y+H-b) if i<2 else (x+a,y+b,x+c,y+d)
        for rail in ['VPWR','VGND']:
            sub=nets.split('- '+rail+' ( PIN')[1].split(';')[0]
            stripes=[]
            for row in re.findall(r'Metal4 (\d+) \+ SHAPE STRIPE \( (\d+) (\d+) \) \( \d+ (\d+) \)',sub):
                w,c,a,b=map(int,row)
                c+=delta
                if x<c<x+W:
                    stripes.append((c-w//2,a,c+w//2,b))
            cross=sum(overlap(st,place(r)) for st in stripes for r in obs)
            hits=[sum(any(overlap(st,place(r)) for r in rect) for st in stripes) for rect in pins.values()]
            print(f'projection sram{i} {rail} stripes={len(stripes)} OBS={cross} VDD/array/VSS={hits}')
            assert cross==0 and len(stripes)==19
            assert hits==([19,17,0] if rail=='VPWR' else [0,0,19])


if __name__=='__main__':
    project(*sys.argv[1:])
