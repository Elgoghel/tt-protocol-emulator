"""Fail-closed audit of a complete GDS_logs archive. No PDK install needed."""
from collections import Counter
from hashlib import sha256
from zipfile import ZipFile
import json,re,sys

TOP='tt_um_transducer_top'
CHECKS=['design__power_grid_violation__count','route__drc_errors','design__lvs_error__count',
        'klayout__drc_error__count','magic__illegal_overlap__count',
        'antenna__violating__nets','antenna__violating__pins','design__max_cap_violation__count',
        'design__max_fanout_violation__count','design__max_slew_violation__count',
        'timing__hold_vio__count','timing__setup_vio__count']


def path_cost(report, start, end):
    """Attribute the first expanded register path using OpenSTA pin increments."""
    lines = report.decode().split('Startpoint:', 1)[1].split('data arrival time', 1)[0]
    pins = []
    for line in lines.splitlines():
        fields = line.split()
        if len(fields) >= 6 and fields[-3] in ('^', 'v') and '/' in fields[-2]:
            pins.append((fields[-2], float(fields[-5]), float(fields[-4])))
    names = [p[0] for p in pins]
    if start not in names or end not in names:
        print('No matching expanded register path for delay breakdown')
        return
    data = pins[names.index(start):names.index(end)+1]
    if len(data) < 2:
        return
    arcs = [(p, dt) for (last, _, _), (p, dt, _) in zip(data, data[1:])
            if last.split('/')[0] == p.split('/')[0]]
    cell = sum(dt for _, dt in arcs)
    total = data[-1][2] - data[0][2]
    print('Q to D ns %.6f across %d cell arcs, cells %.6f, interconnect %.6f'
          % (total, len(arcs), cell, total-cell))
    print('largest cell arcs ns', sorted(arcs, key=lambda x: -x[1])[:5])


def audit(archive):
    with ZipFile(archive) as z:
        def unique(end):
            path,=[n for n in z.namelist() if n.endswith(end)]
            return z.read(path)
        m=json.loads(unique('/final/metrics.json'))
        c=json.loads(unique('runs/wokwi/resolved.json'))
        nl=unique('/final/nl/'+TOP+'.nl.v')
        print('netlist',sha256(nl).hexdigest())
        print('GDS',sha256(unique('/final/gds/'+TOP+'.gds')).hexdigest())
        assert float(c['CLOCK_PERIOD'])<=16.6667
        assert all(c[k] for k in ['RUN_LVS','RUN_KLAYOUT_DRC','RUN_MAGIC_DRC','RUN_IRDROP_REPORT'])
        assert len(re.findall(rb'RM_IHPSG13_1P_512x32_c2_bm_bist\s+sram[0-3]\s*\(',nl))==4
        print('die/core um^2',m['design__die__area'],m['design__core__area'])
        print('utilization/core',m['design__instance__utilization'],'nonfill/die',
              (m['design__instance__area']-m['design__instance__area__class:fill_cell'])/m['design__die__area'])
        for k in CHECKS+['magic__drc_error__count']:
            print(k,m[k])
        print('IR',re.findall(r'Worstcase IR drop: .*',unique('/openroad-irdropreport.log').decode()))
        registers={}
        for inst,ports in re.findall(r'sg13cmos5l_\w+\s+(\w+)\s*\(([^;]+)\);',nl.decode()):
            q=re.search(r'\.Q\(([^)]+)\)',ports)
            if q: registers[inst]=q[1].strip().lstrip('\\')
        def signal(pin):
            return registers.get(pin.split('/')[0],pin)
        def family(pin):
            return re.sub(r'\[\d+\]','',signal(pin))
        for name in ('nom_fast_1p32V_m40C','nom_typ_1p20V_25C','nom_slow_1p08V_125C'):
            def metric(k):
                return m['timing__'+k+'__corner:'+name]
            print(name,'setup/hold worst ns',metric('setup__ws'),metric('hold__ws'),
                  'TNS',metric('setup__tns'),metric('hold__tns'))
            report=unique('stapostpnr/'+name+'/violator_list.rpt')
            rows=re.findall(r'\[setup [^]]+\] (\S+) -> (\S+) : ([-.0-9]+)',report.decode())
            if rows:
                print('reported paths',len(rows))
                print('sources',Counter(family(a) for a,b,t in rows).most_common(12))
                print('destinations',Counter(family(b) for a,b,t in rows).most_common(12))
                print('RX memory sources',Counter(family(a) for a,b,t in rows
                                                  if family(b).endswith('.rx_mem')))
                a,b,t=min(rows,key=lambda x:float(x[2]))
                print('worst',a,signal(a),'->',b,signal(b),t)
                path_cost(unique('stapostpnr/'+name+'/max.rpt'),a,b)
                assert abs(float(t)-metric('setup__ws'))<.00001
        failures=[k for k in CHECKS if m[k]]
        if m['magic__drc_error__count']:
            print('Magic DEF/LEF markers require a separate layout audit.')
        if failures:
            print('FAIL',*failures)
            return 1
        return 0


if __name__=='__main__':
    sys.exit(audit(sys.argv[1]))
