"""Replay a routed OpenSTA SDF via Icarus cell paths and explicit net delays.

Run verification.routed first for matching Liberty functional models, and
verification.timed_vectors for stimulus. This is delay simulation, not STA.
"""
from pathlib import Path
from zipfile import ZipFile
from collections import defaultdict
import hashlib, re, subprocess, sys

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT/'build'
TOP = 'tt_um_transducer_top'
MACRO = 'RM_IHPSG13_1P_512x32_c2_bm_bist'
TS = chr(96)+'timescale 1ns/1ps\n'


def prepare(archive,corner):
    d=BUILD/('timed_'+corner)
    d.mkdir(exist_ok=True)
    with ZipFile(archive) as z:
        path,=[f for f in z.namelist() if f'/final/sdf/nom_{corner}_' in f and f.endswith('.sdf')]
        sdf=z.read(path).decode()
        nl=z.read('runs/wokwi/final/nl/'+TOP+'.nl.v').decode()
    print(path,hashlib.sha256(sdf.encode()).hexdigest(),flush=True)
    assert '(TIMESCALE 1ns)' in sdf and '(DIVIDER .)' in sdf
    # Flatten escaped structural instance identifiers bijectively for Icarus.
    if r'subcycle\.sc_' in sdf:
        assert 'island7_' not in sdf+nl
        sdf=sdf.replace(r'subcycle\.sc_','island7_')
        nl=re.sub(r'\\subcycle\.sc_(feed|output|(?:ref|tx|mux|sample)_\d+)\s+(?=\()',r'island7_\1 ',nl)
    idx={'fast':0,'typ':1,'slow':2}[corner]
    def pair(r,f):
        def val(x):return float(x.split(':')[idx]) if x else 0.
        return val(r),val(f if f is not None else r)
    # Every instance input is driven by its own extracted sink delay.
    nets={}
    for m in re.finditer(r'\(INTERCONNECT \S+ (\S+) \(([0-9.:]+)\)(?: \(([0-9.:]+)\))?\)',sdf):
        dst,r,f=m.groups()
        assert dst not in nets
        nets[dst]=pair(r,f)
    assert len(nets)==sdf.count('(INTERCONNECT')
    clock_net=nets['clkbuf_regs_0_clk.A'][0]
    wires=[]
    def delay(key,x,output=False):
        if key not in nets:return x
        r,f=nets.pop(key)
        if r==f==0:return x
        name='extracted_'+str(len(wires))
        lhs,rhs=(x,name) if output else (name,x)
        wires.append(f'wire {name}; assign #({r},{f}) {lhs} = {rhs} ;')
        return name
    def cell(m):
        typ,inst,ports=m.groups()
        def port(p):
            pin,x=p.groups()
            if x.startswith('{'):
                vals=x[1:-1].split(',')
                for j,v in enumerate(reversed(vals)):
                    vals[-1-j]=delay(f'{inst}.{pin}[{j}]',v)
                x='{'+','.join(vals)+'}'
            elif re.fullmatch(r'(uo_out|uio_out|uio_oe)\[\d+\]',x) and pin in ('X','Y','Q'):
                x=delay(x,x,True)
            else:
                x=delay(inst+'.'+pin,x)
            return f'.{pin}({x})'
        return typ+' '+inst+' ('+re.sub(r'\.(\w+)\(([^()]*)\)',port,ports)+');'
    nl=re.sub(r'(sg13cmos5l_\w+|RM_IHP\w+)\s+(\w+)\s*\(([^;]+)\);',cell,nl)
    nl=re.sub(r'assign ((?:uio_oe|uio_out|uo_out)\[\d+\]) = (\w+);',
              lambda m:f'assign {m[1]} = '+delay(m[1],m[2])+';',nl)
    assert not nets,(len(nets),list(nets)[:6])
    nl=nl.replace('endmodule','\n'.join(wires)+'\nendmodule')
    # Icarus cannot bind COND paths reliably. Collapse each duplicate
    # input/output arc to the greatest delay for that transition.
    modules=defaultdict(set)
    counts=0
    # OpenSTA writes metadata as v::v. Icarus requests the absent
    # center field. Emit the single identical value for these two headers.
    header=sdf.split(' (CELL\n')[0]
    header=re.sub(r'\((VOLTAGE|TEMPERATURE) ([-0-9.]+)::\2\)',r'(\1 \2)',header)
    chunks=[header]
    for part in sdf.split(' (CELL\n')[2:]:
        typ,inst=re.search(r'CELLTYPE "(\w+)"\)\s+\(INSTANCE (\w+)\)',part).groups()
        arcs={}
        for m in re.finditer(r'\(IOPATH (\w+) ([\w\[\]]+) \(([0-9.:]*)\)(?: \(([0-9.:]*)\))?\)',part):
            a,b,r,f=m.groups()
            counts+=1
            v=pair(r,f)
            if (a,b) in arcs:v=tuple(map(max,zip(v,arcs[a,b])))
            arcs[a,b]=v
        if typ==MACRO:
            assert len(arcs)==32
            for j in range(32):
                r,f=arcs['A_CLK',f'A_DOUT[{j}]']
                # Functional SRAM has no specify block. Bind each output separately.
                pattern=rf'({MACRO}\s+{inst}\s*\([^;]*?\.A_DOUT\(\{{)([^}}]+)'
                def bit(match):
                    v=match[2].split(',')
                    pin=v[-1-j]
                    name=f'mem_{inst}_{j}'
                    wires.append(f'wire {name}; assign #({r},{f}) {pin} = {name};')
                    v[-1-j]=name
                    return match[1]+','.join(v)
                nl,num=re.subn(pattern,bit,nl)
                assert num==1
            continue
        if inst=='clkbuf_regs_0_clk':
            probe=round(1000*(clock_net+arcs['A','X'][0]))
        modules[typ].update(arcs)
        lines=[f'    (IOPATH {a} {b} ({r:.3f}) ({f:.3f}))' for (a,b),(r,f) in arcs.items()]
        chunks.append(f' (CELL (CELLTYPE "{typ}") (INSTANCE {inst}) (DELAY (ABSOLUTE\n'+'\n'.join(lines)+'\n  )))\n')
    assert counts==sdf.count('(IOPATH')
    nl=nl.replace('endmodule','\n'.join(wires[-128:])+'\nendmodule')
    declarations=re.findall(r'^wire (?:extracted_|mem_sram)\w+;',nl,re.M)
    nl=re.sub(r'^wire (?:extracted_|mem_sram)\w+;', '', nl,flags=re.M)
    nl=nl.replace(' wire ', '\n'.join(declarations)+'\n wire ',1)
    def specify(m):
        name=m[1]
        spec='\n'.join(f'({a} => {b}) = (0,0);' for a,b in sorted(modules.get(name,[])))
        return m[0][:-9]+('\nspecify\n'+spec+'\nendspecify\n' if spec else '')+'endmodule'
    cells=re.sub(r'module (\w+)\(.*?endmodule',specify,(BUILD/'function.v').read_text(),flags=re.S)
    (d/'cells.sdf').write_text(''.join(chunks)+')\n')
    (d/'dut.v').write_text(TS+cells+'\n'+TS+nl)
    print('raw IOPATH',counts,'annotated paths',sum(x.count('(IOPATH') for x in chunks),
          'SRAM arcs 128','INTERCONNECT',sdf.count('(INTERCONNECT'),'nonzero',len(wires)-128,flush=True)
    return d,probe


def run(archive,corner,phase="half"):
    assert phase in ("half","sdc_host")
    d,probe=prepare(archive,corner)
    subprocess.run(['iverilog','-g2012','-gspecify','-DFUNCTIONAL','-DSIM','-s','tb_sdf',
        '-o','run.vvp','dut.v',*sorted((ROOT/'test/sram_model').glob('*.v')),ROOT/'test/tb_sdf.v'],cwd=d,check=True)
    print('compiled',flush=True)
    sim=subprocess.run(['vvp','-N','run.vvp','+'+phase],cwd=d,stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT,text=True)
    print(sim.stdout,flush=True)
    sim.check_returncode()
    assert not re.search(r'ERROR|WARNING|unable to|syntax error',sim.stdout,re.I)
    assert f'Clock probe delay {probe} ps' in sim.stdout and 'PASS timed replay' in sim.stdout
    print('Verified SDF clock path',probe,'ps. No annotation warnings or errors.')


if __name__=='__main__':
    run(*sys.argv[1:])
