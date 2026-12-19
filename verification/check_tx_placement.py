"""Preflight the Build 7-specific TX select placement against its original DEF.

Run from the repo root with Build 7 GDS_logs.zip and the slow standard-cell
Liberty file. This measures site geometry and connectivity, not slack.
Remove or remap the synthesized instance before any change to the RTL.
"""
from decimal import Decimal
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile


def check(archive, liberty):
    cfg = json.loads(Path('src/config.json').read_text(), parse_float=Decimal)
    steps = cfg['meta']['substituting_steps']
    assert steps['+OpenROAD.GlobalPlacement'] == 'Odb.ManualGlobalPlacement'
    (name, move), = cfg['MANUAL_GLOBAL_PLACEMENTS'].items()
    assert name == '_19473_' and move['orientation'] == 'N'
    x, y = (int(v*1000) for v in move['location'])
    with ZipFile(archive) as z:
        def read(suffix):
            path, = [p for p in z.namelist() if p.endswith(suffix)]
            return z.read(path).decode()
        de = read('30-openroad-globalplacement/tt_um_transducer_top.def')
        repaired = read('34-openroad-repairdesignpostgpl/tt_um_transducer_top.def')
        paths = read('stapostpnr/nom_slow_1p08V_125C/max.rpt').split('Startpoint:')[1:]
    assert 'UNITS DISTANCE MICRONS 1000' in de
    assert '- '+name+' sg13cmos5l_nor3_1 + PLACED' in de
    nets = de.split('\nNETS ')[1].split('END NETS')[0].split('\n    - ')[1:]
    for port, expected in [('C', ['_19471_ Y']), ('Y', ['_20586_ B1', '_20587_ B1'])]:
        match, = [s for s in nets if '( '+name+' '+port+' )' in s]
        assert all('( '+target+' )' in match for target in expected)
    violations = [t for t in paths if 'VIOLATED' in t]
    assert len(violations) == 28
    assert all('_19471_/Y' in t and name+'/Y' in t and
               ('_20586_/Y' in t or '_20587_/X' in t) for t in violations)
    lib = Path(liberty).read_text()
    def width(cell):
        area = Decimal(re.search(r'cell \(sg13cmos5l_'+cell+r'\).*?area\s*:\s*([\d.]+)',lib,re.S)[1])
        w = area * 1000000 / 3780
        assert w % 480 == 0
        return int(w)
    w = width('nor3_1')
    rows = re.findall(r'ROW \S+ CoreSite (\d+) (\d+) N DO (\d+) BY 1 STEP 480 0', de)
    assert any(int(b)==y and int(a)<=x and (x-int(a))%480==0 and x+w<=int(a)+480*int(n)
               for a,b,n in rows)
    spans = []
    for cell, a in re.findall(r'- \S+ sg13cmos5l_(\w+) .*?\+ (?:FIXED|PLACED) \( (\d+) '+str(y)+r' \)',repaired):
        a = int(a)
        if abs(a-x) < 40000:
            spans.append((a,a+width(cell)))
    assert spans and max(b for a,b in spans if a<x) <= x
    assert min(a for a,b in spans if a>=x) >= x+w
    print('28/28 failing paths share the NOR. Legal row and original step-34 gap nm',x,x+w,y)
    loc = {n:(int(a),int(b)) for n,a,b in re.findall(
        r'- (\S+) \w+ .*?\+ PLACED \( (\d+) (\d+) \)',de)}
    def span(site, dst):
        return sum(abs(a-b) for a,b in zip(site,loc[dst]))/1000
    for target in ['_19471_','_20586_','_20587_','_25768_','_30490_']:
        print(target,'Manhattan origin distance um original/proposed',
              span(loc[name],target),span((x,y),target))


if __name__ == '__main__':
    check(*sys.argv[1:])
