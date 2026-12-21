"""Read-only audit of the delivered GDS against power stripe shapes in its final DEF."""
import collections
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile
import klayout.db as k
from sram_abstract import audit, corrected, CELL
from verification.check_sram_m4 import audit as routing


def verify():
    if not __debug__:
        raise RuntimeError('Assertions required')
    root=Path('build')
    logs=root/'GDS_logs.zip'
    lef=root/'macro.lef'
    macro=root/'macro.gds'
    audit(lef,macro)
    routing(lef,logs)
    abstract,gaps=corrected(lef,macro)
    with ZipFile(logs) as z:
        d=z.read('runs/wokwi/final/def/tt_um_transducer_top.def').decode()
    assert 'UNITS DISTANCE MICRONS 1000' in d
    with ZipFile(root/'tt_submission.zip') as z:
        gds=z.read('tt_submission/tt_um_transducer_top.gds')
    digest=hashlib.sha256(gds).hexdigest()
    assert digest==json.loads(Path('docs/FROZEN_SILICON_MANIFEST.json').read_bytes())['gds_sha256']
    print('Submission GDS',digest)
    layout=k.Layout()
    layout.read_bytes(gds)
    top=layout.top_cell()
    assert layout.dbu==0.001 and top.name=='tt_um_transducer_top'
    idx=layout.layer(50,0)
    instances=[a for a in top.each_inst() if a.cell.name==CELL]
    assert len(instances)==4
    metal=k.Region(top.shapes(idx)).merged()
    spec=d.split('SPECIALNETS ')[1].split('END SPECIALNETS')[0]
    rails={}
    for rail in ['VPWR','VGND']:
        sub=spec.split('- '+rail+' ( PIN')[1].split(';')[0]
        stripes=k.Region()
        for vals in re.findall(r'Metal4 (\d+) \+ SHAPE STRIPE \( (\d+) (\d+) \) \( (\d+) (\d+) \)',sub):
            w,x,y,x2,y2=map(int,vals)
            assert x==x2 and w%2==0
            stripes.insert(k.Box(x-w//2,y,x+w//2,y2))
        assert stripes.size()==57 and (stripes-metal).is_empty()
        rails[rail]=stripes
        print(rail,stripes.size(),'DEF stripes fully present in top-level GDS Metal4')
    power,ground=rails.values()
    assert (power&ground).is_empty()
    print('VPWR / VGND stripe intersections 0')
    for a in instances:
        def placed(x,y,right,up):
            return k.Region(k.Box(x,y,right,up).transformed(a.trans))
        box=placed(500,500,416140,190840)
        # Remove only documented power shapes from the actual top-level metal.
        assert ((metal&box)-(power+ground)).is_empty()
        used=0
        for x,right in gaps:
            bridge=placed(x,38500,right,45800)
            if not (bridge&metal).is_empty():
                assert (bridge-power).is_empty()
                used+=1
        assert used==17
        pins=[]
        for label in ['VDD!','VDDARRAY!','VSS!']:
            block=abstract.split('  PIN '+label+'\n')[1].split('  END '+label)[0]
            assert set(re.findall('LAYER (\\w+)',block))=={'Metal4'}
            region=k.Region()
            for numbers in re.findall('RECT ([0-9. ]+) ;',block):
                region+=placed(*(round(float(s)*1000) for s in numbers.split()))
            assert not (region-k.Region(a.cell.begin_shapes_rec(idx)).transformed(a.trans)).area()
            own,other=(ground,power) if label=='VSS!' else (power,ground)
            assert not (region&own).is_empty() and (region&other).is_empty()
            pins.append((region&own).merged().size())
        print(a.trans,'non-power top M4 inside inset 0, bridges',used,'of 32, supply overlaps VDD/VDDARRAY/VSS',pins,'wrong-rail overlaps 0')
    block=d.split('COMPONENTS ')[1].split('END COMPONENTS')[0]
    counts=collections.Counter(x.split('_')[1] for x in re.findall(r'^    - \S+ (\S+) ',block,re.M))
    assert sum(counts.values())==int(block.split()[0])
    print('Placed instances',sum(counts.values()))
    for label in ['fill','decap','IHPSG13','buf','inv','dlygate4sd3','tiehi','tielo','antennanp','dfrbpq']:
        print(label,counts.pop(label))
    print('Remaining logic gates',sum(counts.values()))
    assert sum(counts.values())==15034


if __name__=='__main__':
    verify()
