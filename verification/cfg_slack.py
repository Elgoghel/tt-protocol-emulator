"""Pessimistic pin-graph cross-check of cfg_lfsr_en, independent of top-N truncation.
Uses both transitions, all conditional arcs and the most adverse SDF triplet
entries. Rounded extracted delays, not an OpenSTA signoff report.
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
    arcs=defaultdict(list)
    setup={}
    def delays(line):
        return [float(x) for triplet in re.findall(r'\(([-.0-9:]+)\)',line)
                for x in triplet.split(':') if x]
    for line in s.splitlines():
        if '(INSTANCE ' in line:
            inst=line.split()[1][:-1]
        if '(INTERCONNECT ' in line:
            _,a,b,*_=line.split()
            arcs[a].append((b,delays(line)))
        if '(IOPATH ' in line:
            _,a,b,*_=line.split()
            if b=='Q' and a!='CLK':
                continue
            arcs[inst+'.'+a].append((inst+'.'+b,delays(line)))
        if '(SETUP ' in line and ' D)' in line:
            setup[inst]=max(setup.get(inst,-100),*delays(line))
    def propagate(start,select,clock=False):
        dist={start:0}
        path={start:[start]}
        todo=[start]
        while todo:
            a=todo.pop()
            if clock and a.endswith('.CLK'):
                continue
            for b,values in arcs.get(a,[]):
                d=dist[a]+select(values)
                if b not in dist or select(dist[b],d)!=dist[b]:
                    assert b not in path[a]
                    dist[b]=d
                    path[b]=path[a]+[b]
                    todo.append(b)
        return dist,path
    early,_=propagate('clk',min,True)
    late,_=propagate('clk',max,True)
    data,paths=propagate(src+'.CLK',max)
    leaves=[p for p in data if not arcs.get(p)]
    assert all(p.endswith('.D') or p.startswith('ANTENNA_') for p in leaves)
    leaves=[p for p in leaves if p.endswith('.D')]
    results=sorted((16.666-0.250+early[p[:-2]+'.CLK']-setup[p[:-2]]-
                    late[src+'.CLK']-data[p],p) for p in leaves)
    print('SS SDF pessimistic estimate, period 16.666 ns, uncertainty 0.250 ns')
    print('cfg_lfsr_en',src,'endpoints',len(results))
    for slack,p in results[:5]:
        print(p,names.get(p[:-2]),'slack ns',round(slack,3))
    print(' -> '.join(paths[results[0][1]]))


if __name__=='__main__':
    audit(sys.argv[1])
