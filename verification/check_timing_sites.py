"""Audit the fixed timing island against an existing SG13CMOS5L floorplan."""
import ast,re,sys
from pathlib import Path
from zipfile import ZipFile
from model.ihp_liberty import file_for,extract


def sites():
    # Load the same placement generator without an OpenROAD Python dependency.
    tree=ast.parse(Path('odb_stripes.py').read_text(encoding='utf8'))
    tree.body=[f for f in tree.body if isinstance(f,ast.FunctionDef) and f.name=='timing_sites']
    ns={}
    exec(compile(tree,'odb_stripes.py','exec'),ns)
    return {n:(480*x,3780*y) for n,x,y in ns['timing_sites']()}


def verify(archive,libdir):
    for corner in ('FF','TT','SS'):
        data=(Path(libdir)/file_for(corner)).read_bytes()
        tables=extract(corner,data)['cells_ps']
        for drive in (1,2,4):
            cell='buf_'+str(drive)
            table=tables[cell]
            p,q=sorted(float(x[:-2]) for x in table)
            area=re.search(r'area\s*:\s*([.0-9]+)',data.decode().split('cell (sg13cmos5l_'+cell+')')[1])[1]
            def pair(load):
                return tuple(round(table[f'{p:g}fF'][a]+(load-p)/(q-p)*(table[f'{q:g}fF'][a]-table[f'{p:g}fF'][a]),3)
                             for a in ('cell_rise','cell_fall'))
            print(corner,cell,'area',area,'1fF',pair(1),'6fF',pair(6),'23.4fF',pair(23.4))
    with ZipFile(archive) as z:
        de=z.read(next(x for x in z.namelist() if x.endswith('project-extendpowerstripes/tt_um_transducer_top.def'))).decode()
    rows=re.findall(r'ROW \S+ CoreSite (\d+) (\d+) (N|FS) DO (\d+) BY 1 STEP 480 0',de)
    occupied=set()
    points=sites()
    assert len(points)==543
    for name,(x,y) in points.items():
        w=4800 if name.startswith(('sc_sample','sc_mux')) else 1920
        assert any(int(b)==y and int(a)<=x and int(a)+int(count)*480>=x+w and
                   o==('N' if (y//3780)%2 else 'FS') for a,b,o,count in rows),name
        for xx in range(x,x+w,480):
            assert (xx,y) not in occupied
            occupied.add((xx,y))
        assert 485000<x<1240000 and 230000<y<665000
    for group,n in [('tx',64),('ref',208)]:
        coords=[points[f'sc_{group}_{i}'] for i in range(n)]
        delta=[(abs(x-u)+abs(y-v))/1000 for (x,y),(u,v) in zip(coords,coords[1:])]
        print(group,n,'Manhattan pitch um mean/max',sum(delta)/len(delta),max(delta))
    print('543 fixed placements, no overlapping sites, row polarity and SRAM channel PASS')


if __name__=='__main__':
    verify(*sys.argv[1:])
