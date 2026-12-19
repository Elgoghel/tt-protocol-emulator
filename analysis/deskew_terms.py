"""Reconcile the frozen deskew result against matched SDF path segments."""
from collections import defaultdict
import json
import hashlib
from pathlib import Path
import re
import sys
from zipfile import ZipFile

F = Path('docs/signoff8')


def extract(text, column, edge):
    # SDF has separately specified cell and interconnect arcs. Preserve its ps grid.
    graph=defaultdict(list)

    def add(a,b,r,f,wire):
        value=(r if edge=='rise' else f or r).split(':')[column]
        graph[a].append((b,round(1000*float(value)),wire))

    for a,b,r,f in re.findall(r'INTERCONNECT (\S+) (\S+) \(([\d.:]+)\)(?: \(([\d.:]+)\))?',text):
        add(a,b,r,f,True)
    for part in text.split(' (CELL\n')[2:]:
        name=re.search(r'INSTANCE ([^)]+)',part)[1]
        if not re.search(r'CELLTYPE "sg13cmos5l_(buf|mux|dlygate)',part):
            continue
        for a,b,r,f in re.findall(r'IOPATH (A\d*) (X) \(([\d.:]+)\) \(([\d.:]+)\)',part):
            add(name+'.'+a,name+'.'+b,r,f,False)

    def walk(p,g=0,w=0):
        yield p,(g,w)
        for b,t,wire in graph[p]:
            yield from walk(b,g+t*(not wire),w+t*wire)

    ref=dict(walk('subcycle.sc_ref_0.A'))
    tx=dict(walk('subcycle.sc_tx_0.A'))
    r,o=[],[]
    for i in range(64):
        r.append(ref[f'subcycle.sc_ref_{i}.X'])
        pin=f'subcycle.sc_tx_{i}.X'
        sel=f'subcycle.sc_mux_{i//2}.A{i%2}'
        tail=dict(walk(sel))['subcycle.sc_mux_62.X']
        o.append(tuple(map(sum,zip(tx[pin],dict(walk(pin))[sel],tail))))
    return r,o


def run(archive):
    gold=json.loads((F/'chain.json').read_bytes())
    out={}
    with ZipFile(archive) as z:
        for col,corner in enumerate(('fast','typ','slow')):
            file,=[x for x in z.namelist() if '/final/sdf/nom_'+corner in x and x.endswith('.sdf')]
            assert hashlib.sha256(z.read(file)).hexdigest()==(F/f'f1timed{corner}.log').read_text().splitlines()[0].split()[-1]
            text=z.read(file).decode().replace('\\','')
            lines=(F/f'{corner}.chain.log').read_text()
            k=int(re.search(r'^csr 45 (\d+)',lines,re.M)[1])
            refs=[]
            outputs=[]
            for edge in ('rise','fall'):
                r,o=extract(text,col,edge)
                exp=gold[corner+'_'+edge]
                assert list(map(sum,r))==exp['replica'][:64]
                assert list(map(sum,o))==exp['output']
                refs.append(r)
                outputs.append(o)
            def segment(paths,steps,part):
                return sum(row[63][part]-row[63-steps][part] for row in paths)/2
            def reference(steps):
                return sum(segment(refs,steps,p) for p in (0,1))
            best=min(range(64),key=lambda x:abs(reference(x)-1800))
            quant=1800-reference(best)
            count=reference(best)-reference(k)
            gate=segment(refs,k,0)-segment(outputs,k,0)
            wire=segment(refs,k,1)-segment(outputs,k,1)
            residual=[1800-sum(row[-1])+sum(row[63-k]) for row in outputs]
            asym=(residual[1]-residual[0])/2
            assert residual==[quant+count+gate+wire+x for x in (-asym,asym)]
            out[corner]=dict(actual=k,nearest_reference=best,quant=quant,count=count,
                             gate=gate,wire=wire,half_asymmetry=asym,residual=residual)
            print(corner,out[corner])
    Path('docs/phase6/budget.json').write_bytes((json.dumps(out,indent=2)+'\n').encode())


if __name__=='__main__':
    run(sys.argv[1])
