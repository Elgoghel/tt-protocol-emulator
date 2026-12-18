"""Rank slow register endpoints from extracted OpenSTA paths with netlist names."""
from zipfile import ZipFile
import re,sys
from pathlib import Path


def audit(path):
    with ZipFile(path) as z:
        nl=z.read('runs/wokwi/final/nl/tt_um_transducer_top.nl.v').decode()
        report=z.read(next(f for f in z.namelist() if f.endswith(
            'stapostpnr/nom_slow_1p08V_125C/max.rpt'))).decode()
    names={i:q[1].strip().lstrip('\\') for i,ports in re.findall(
        r'sg13cmos5l_\w+\s+(\w+)\s*\(([^;]+)\);',nl)
        if (q:=re.search(r'\.Q\(([^)]+)\)',ports))}
    rows=[]
    for record in report.split('Startpoint:')[1:]:
        a=record.split()[0]
        b=record.split('Endpoint:')[1].split()[0]
        data=record.split('data arrival time')[0]
        delay=float(re.search(r'([-\d.]+)\s+slack \(',record)[1])
        if a in names:
            data=data.split(a+'/Q ',1)[1]
        cells=re.findall(r'\s(\w+)/[XY]\s+\(sg13cmos5l_(\w+)\)',data)
        gates=sum(not typ.startswith(('buf_','dlygate')) for _,typ in cells)
        rows.append((delay,names.get(a,a),names.get(b,b),len(cells),gates,a,b))
    rows.sort()
    cfg=[r for r in rows if r[1]=='cfg_lfsr_en']
    print('paths',len(rows),'cutoff',rows[-1][0],'cfg starts',len(cfg),'worst cfg',cfg[:1])
    print('| From | To | Slack ns | Cell arcs | Logic | Instances |')
    print('|---|---|---:|---:|---:|---|')
    for delay,a,b,n,g,x,y in rows[:20]:
        print(f'| {a} | {b} | {delay:+.6f} | {n} | {g} | {x} -> {y} |')


if __name__=='__main__':
    audit(sys.argv[1])
