"""Cross-check retained instances in netlist, DEF, GDS, and extract SDF data paths."""
import json,re,sys,zipfile,tempfile,hashlib
from pathlib import Path
from statistics import mean
from collections import defaultdict
import klayout.db as db

TOP='tt_um_transducer_top'
GROUP={'tx':64,'mux':63,'ref':208,'sample':208}


def metrics(y):
    steps=[b-a for a,b in zip(y,y[1:])]
    lsb=mean(steps)
    return dict(reversals=sum(x<0 for x in steps),ties=steps.count(0),min_ps=min(steps),
                mean_ps=lsb,DNL_ps=max(abs(x-lsb) for x in steps),
                INL_ps=max(abs(v-y[0]-i*lsb) for i,v in enumerate(y)),span_ns=(y[-1]-y[0])/1000)


def wire_length(net):
    length=0
    for path in re.split(r'NEW|ROUTED',net)[1:]:
        prev=None
        for x,y in re.findall(r'\( ([\d*]+) ([\d*]+)(?: -?\d+)? \)',path.split('RECT')[0]):
            point=[int(t) if t!='*' else prev[k] for k,t in enumerate([x,y])]
            if prev:
                length+=sum(abs(a-b) for a,b in zip(point,prev))
            prev=point
    return length/1000


def audit(archive,out):
    z=zipfile.ZipFile(archive)
    def read(kind,suffix):
        return z.read('runs/wokwi/final/'+kind+'/'+TOP+suffix)
    nl=read('nl','.nl.v').decode().replace('\\','')
    de=read('def','.def').decode().replace('\\','')
    assert 'UNITS DISTANCE MICRONS 1000' in de
    gds=read('gds','.gds')
    print('GDS',hashlib.sha256(gds).hexdigest())
    with tempfile.TemporaryDirectory() as d:
        f=Path(d)/'tile.gds'
        f.write_bytes(gds)
        layout=db.Layout()
        layout.read(str(f))
    assert layout.dbu==0.001 and layout.top_cell().name==TOP
    actual={(i.cell.name,i.trans.disp.x,i.trans.disp.y) for i in layout.top_cell().each_inst()}
    loc={k:(typ,int(x),int(y),o) for k,typ,x,y,o in re.findall(
        r'- (\S+) (sg13cmos5l_\w+) (?:\+ SOURCE \w+ )?\+ (?:PLACED|FIXED) \( (\d+) (\d+) \) (\w+)',de)}
    nets={}
    for net in de.split('\nNETS ')[1].split('END NETS')[0].split('\n    - ')[1:]:
        for cell in re.findall(r'\( (\S+) X \)',net):
            nets[cell]=net
    cells={k:typ for typ,k in re.findall(r'(sg13cmos5l_\w+)\s+(\S+)\s+\(',nl)}
    names={}
    report={}
    for group,size in GROUP.items():
        result=[]
        for i in range(size):
            k,=[k for k in cells if k.endswith(f'sc_{group}_{i}')]
            names[group,i]=k
            typ,x,y,o=loc[k]
            assert cells[k]==typ=='sg13cmos5l_'+('mux2' if group in ('mux','sample') else 'buf')+'_1',(k,typ)
            assert o in ('N','FS','FN','S')
            width=4800 if group in ('mux','sample') else 1920
            assert (typ,x+(width if o in ('FN','S') else 0),y+(3780 if o in ('FS','S') else 0)) in actual,(typ,x,y,o)
            result.append([k,x/1000,y/1000,wire_length(nets[k])])
        report[group]=result
        lengths=[r[3] for r in result]
        print(group,len(result),'matched, routed net length mean/max um',mean(lengths),max(lengths))
    for corner,idx in [('fast',0),('typ',1),('slow',2)]:
        path,=[x for x in z.namelist() if '/final/sdf/nom_'+corner in x and x.endswith('.sdf')]
        sdf=z.read(path).decode().replace('\\','')
        assert '(TIMESCALE 1ns)' in sdf
        graph=defaultdict(list)
        def add(a,b,r,f):
            if r and f:
                graph[a].append((b,*(round(float(v.split(':')[idx])*1000) for v in [r,f])))
        for a,b,r,f in re.findall(r'INTERCONNECT (\S+) (\S+) \(([\d.:]+)\)(?: \(([\d.:]+)\))?',sdf):
            add(a,b,r,f or r)
        for part in sdf.split(' (CELL\n')[2:]:
            k=re.search(r'INSTANCE ([^)]+)',part)[1]
            if k not in cells or not cells[k].startswith(('sg13cmos5l_buf','sg13cmos5l_mux','sg13cmos5l_dlygate')):
                continue
            for a,b,r,f in re.findall(r'IOPATH (A\d*) (X) \(([\d.:]+)\) \(([\d.:]+)\)',part):
                add(k+'.'+a,k+'.'+b,r,f)
        for edge,field in [('rise',1),('fall',2)]:
            def walk(p,d=0):
                yield p,d
                for arc in graph[p]:
                    yield from walk(arc[0],d+arc[field])
            def curve(group):
                paths=dict(walk(names[group,0]+'.A'))
                return [paths[names[group,i]+'.X'] for i in range(GROUP[group])]
            tx=curve('tx')
            ref=curve('ref')
            end=names['mux',62]+'.X'
            def branch(i):
                root=names['tx',i]+'.X'
                target=names['mux',i//2]+'.A'+str(i%2)
                delay=dict(walk(root))[target]
                return delay+dict(walk(target))[end]
            y=[v+branch(i) for i,v in enumerate(tx)]
            # Only follow the fanout that exits each tap. Other fanout continues the chain.
            print(corner,edge,metrics(y),'half-cycle buffers',sum(v<=8333 for v in ref))
            report[corner+'_'+edge]=dict(chain=tx,replica=ref,output=y,metrics=metrics(y))
    Path(out).write_text(json.dumps(report,indent=2))


if __name__=='__main__':
    audit(*sys.argv[1:])
