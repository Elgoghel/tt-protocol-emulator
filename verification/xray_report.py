"""Fail-closed cross-check of independently generated RTL and gate transcripts."""
import csv
from pathlib import Path
from model.tdc_physics_opt import Q


def build():
    rtl,gate=Path('build/timed'),Path('build/timed-gates')
    lines=['# Timing guard reconstruction','',
           'Each row aggregates two independent circuit replays with identical random seeds. '
           'The RTL and synthesized netlist produced byte-identical curve and guard files. '
           'Times are ps and supply ripple is mV RMS. Each code was tested with 12 shots. '
           'A 50% failure threshold and a binary search locate each boundary to a grid bracket. '
           'The tap is the nearest encodable five-bit phase to the 10 mV midpoint. '
           'Timing is modeled. The Shadow-Oracle, readback, stimulus generator and tables run in simulation.',
           '', '|Peer|State|Bit|mV|True low|Recovered|Error|True high|Recovered|Error|Codes|Shots|Tap|Applied ps|',
           '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    total=0
    for i in range(3):
        for kind in ('curves','guards'):
            name=f'{i}-{kind}.csv'
            assert (rtl/name).read_bytes()==(gate/name).read_bytes(),name
        with (rtl/f'{i}-curves.csv').open() as f:
            data=list(csv.DictReader(f))
        with (rtl/f'{i}-guards.csv').open() as f:
            for r in csv.DictReader(f):
                rows=[a for a in data if all(a[k]==r[k] for k in ('q','bit','mV'))]
                assert len(rows)==int(r['probes']) and sum(int(a['shots']) for a in rows)==int(r['shots'])
                total+=int(r['shots'])
                q,b,mv,lo,hi,l,h,probes,shots,tap,x=map(float,r.values())
                assert max(abs(l-lo),abs(h-hi))<2*Q and lo<x<hi
                assert abs(x-tap*8*Q)<.001
                if mv==10:
                    assert abs(x-(l+h)/2)<=4*Q
                for v in (l,h):
                    bracket=[a for a in rows if abs(float(a['ps'])-v)<.51*Q]
                    assert {float(a['rate'])>=.5 for a in bracket}=={True,False}
                lines.append(f'|{"ABC"[i]}|{q:g}|{b:g}|{mv:g}|{lo:g}|{l:.2f}|{l-lo:+.2f}|'
                             f'{hi:g}|{h:.2f}|{h-hi:+.2f}|{probes:g}|{shots:g}|{tap:g}|{x:.2f}|')
    print(f'paired guard rows={len(lines)-6} matched probes={total//12} shots={total} bracket checks PASS')
    Path('docs/archive/XRAY_GUARDS.md').write_bytes(('\n'.join(lines)+'\n').encode())


if __name__=='__main__':
    build()
