"""Derated pin-graph cross-check of cfg_lfsr_en, independent of top-N truncation.
Propagates rise/fall independently with resolved SDC derates and no CRPR. Rounded extracted delays, not an OpenSTA signoff report.
"""
import re, sys
from collections import defaultdict
from zipfile import ZipFile


def audit(path):
    with ZipFile(path) as z:
        s=z.read(next(f for f in z.namelist() if 'final/sdf/nom_slow_' in f and f.endswith('.sdf'))).decode()
        nl=z.read('runs/wokwi/final/nl/tt_um_transducer_top.nl.v').decode()
    assert '(TIMESCALE 1ns)' in s
    names={i:q[1].strip().lstrip('\\') for i,ports in re.findall(
        r'sg13cmos5l_\w+\s+(\w+)\s*\(([^;]+)\);',nl)
        if (q:=re.search(r'\.Q\(([^)]+)\)',ports))}
    src,=[i for i in names if names[i]=='cfg_lfsr_en']
    with ZipFile(path) as z:
        sdc=z.read(next(f for f in z.namelist() if f.endswith(
            'stapostpnr/nom_slow_1p08V_125C/resolved.sdc'))).decode()
    early,late=[float(re.search('set_timing_derate -'+k+r' ([\d.]+)',sdc)[1])
                for k in ('early','late')]
    arcs=defaultdict(list)
    setup={}
    for line in s.splitlines():
        if '(CELLTYPE ' in line:
            cell=line.split('"')[1].removeprefix('sg13cmos5l_').split('_')[0]
        if '(INSTANCE ' in line:
            inst=line.split()[1][:-1]
        if '(SETUP ' in line and ' D)' in line:
            key=(inst+'.D',int('negedge D' in line))
            setup[key]=max(setup.get(key,-100),float(line.split(':')[-1].strip(') ')))
        if '(INTERCONNECT ' in line:
            _,a,b,*_=line.split()
            sense=0
        elif '(IOPATH ' in line:
            _,pin,out,*_=line.split()
            if out=='Q' and pin!='CLK':
                continue
            a,b=inst+'.'+pin,inst+'.'+out
            if out=='Q' or cell.startswith(('xor','xnor')) or pin.startswith('S'):
                sense=None
            else:
                sense=int((cell.startswith(('nand','nor','inv')) or cell.endswith(('oi','ai')))
                          and not pin.endswith('_N'))
        else:
            continue
        vals=re.findall(r'\(([-.0-9:]+)\)',line)
        for edge in (0,1):
            triplet=vals[min(edge,len(vals)-1)].split(':')
            for start in ((0,1) if sense is None else (edge^sense,)):
                arcs[a,start].append(((b,edge),float(triplet[0]),float(triplet[-1])))
    def propagate(start,clock=False,minimum=False):
        dist={start:0}
        path={start:[start]}
        todo=[start]
        while todo:
            a=todo.pop()
            if clock and a[0].endswith('.CLK'):
                continue
            for b,lo,hi in arcs.get(a,[]):
                d=dist[a]+(lo*early if minimum else hi*late)
                if b not in dist or (d<dist[b] if minimum else d>dist[b]):
                    assert b not in path[a]
                    dist[b]=d
                    path[b]=path[a]+[b]
                    todo.append(b)
        return dist,path
    capture,_=propagate(('clk',0),True,True)
    launch,_=propagate(('clk',0),True)
    root=src+'.CLK',0
    data,paths=propagate(root)
    leaves=[p for p in data if not arcs.get(p) and not p[0].startswith('ANTENNA_')]
    assert all(p in setup for p in leaves)
    results=sorted((16.666-0.250+capture[p[0][:-2]+'.CLK',0]-setup[p]-
                    launch[root]-data[p],p) for p in leaves)
    print('SS SDF estimate without CRPR, period 16.666 ns, uncertainty 0.250 ns, derates',early,late)
    print('cfg_lfsr_en',src,'endpoints',len({p[0] for p in leaves}))
    for slack,(p,edge) in results[:5]:
        print(p,names.get(p[:-2]),'fall' if edge else 'rise','slack ns',round(slack,4))
    print(' -> '.join(p for p,_ in paths[results[0][1]]))


if __name__=='__main__':
    audit(sys.argv[1])
