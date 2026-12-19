"""Check Metal4 macro keepouts against SG13 LEF and archived signal tracks.

This is a geometric preflight for nominal 200 nm Metal4 signal wires.
The signoff checks remain routing DRC, PDN connectivity, KLayout and LVS.
"""

from pathlib import Path
import re,json
from zipfile import ZipFile
def segments(de, layer='Metal4'):
 for net in de.split('\nNETS ')[1].split('END NETS')[0].split('\n    - ')[1:]:
    for route in re.split(r'(?:NEW|ROUTED) ',net)[1:]:
        if not route.startswith(layer+' '):continue
        prev=None
        for point in re.findall(r'\( ([\d*]+) ([\d*]+)(?: -?\d+)? \)',route.split('RECT')[0]):
            xy=tuple(int(v) if v!='*' else prev[i] for i,v in enumerate(point))
            if prev and xy!=prev:
                yield net.split(' ',1)[0],tuple(min(a,b)-100 for a,b in zip(xy,prev))+tuple(max(a,b)+100 for a,b in zip(xy,prev))
            prev=xy
def overlap(a,b):
 return all(a[i]<b[i+2] and b[i]<a[i+2] for i in [0,1])
def read_step(z, suffix):
    # Inserting an earlier step changes the numeric prefixes in the archive.
    path, = [p for p in z.namelist() if p.startswith('runs/wokwi/') and p.endswith(suffix)]
    return z.read(path).decode()


def read_def(z):
    return read_step(z, '-openroad-fillinsertion/tt_um_transducer_top.def')

import sys
from hashlib import sha256


def audit(lef, archive):
    cfg=json.loads(Path("src/config.json").read_text())
    macro,=cfg["MACROS"].values()
    expected=set()
    for item in macro["instances"].values():
        x,y=(round(v*1000) for v in item["location"])
        expected.add((x+500,y+500,x+416140,y+190840))
    lines=cfg['ROUTING_OBSTRUCTIONS']
    assert len(lines)==4 and all(x.split()[0]=='Metal4' for x in lines)
    boxes={tuple(round(1000*float(v)) for v in x.split()[1:]) for x in lines}
    assert boxes==expected
    raw=Path(lef).read_bytes()
    assert sha256(raw).hexdigest()=='6e483caff960deaeb97e69a205bbb811b94b4aba15d27d48658e9d5248733cfd'
    text=raw.decode()
    assert 'SIZE 416.64 BY 191.34 ;' in text
    pins=[p.split('  END ')[0] for p in text.split('  PIN ')[1:]]
    data=[p for p in pins if 'USE GROUND' not in p and 'USE POWER' not in p]
    assert len(data)==188 and all('LAYER Metal4 ;' not in p for p in data)
    print('4 Metal4 blockages, 500 nm inset, 188 signal pins, 0 Metal4 signal pins per SRAM')
    with ZipFile(archive) as z:
        de=read_def(z)
        assert 'UNITS DISTANCE MICRONS 1000' in de
        for name,item in macro['instances'].items():
            x,y=(round(v*1000) for v in item['location'])
            assert re.search(r'- '+name+r' \S+ .*FIXED \( '+str(x)+' '+str(y)+r' \) '+item['orientation']+' ',de)
        hits=[(net,b) for net,b in segments(de) if any(overlap(b,box) for box in boxes)]
        print('interior Metal4 signal segments',len(hits),hits[:8])
        drc=read_step(z, '-openroad-detailedrouting/tt_um_transducer_top.drc')
        shorts=re.findall(r'srcs: net:VGND net:(\S+)\s+bbox = \(.*? on Layer Metal4',drc)
        print('raw Metal4 VGND shorts',len(shorts),shorts)
        if hits or shorts:
            raise SystemExit('Route fails Metal4 SRAM preflight')


if __name__=='__main__':
    audit(*sys.argv[1:])
