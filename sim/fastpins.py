"""Compile one Verilator model and reuse it across host transactions."""
from pathlib import Path
from sim.bench import ROOT, RTL
import sys,os,subprocess,struct,shutil


def binary(net=None):
    return ROOT/'build'/('fast_'+(Path(net).stem if net else 'stride'))/'Vchip.exe'


def build(net=None):
    exe=binary(net)
    exe.parent.mkdir(parents=True,exist_ok=True)
    src=[Path(net).resolve()] if net else [ROOT/x for x in RTL]
    tool='verilator_bin.exe' if os.name=='nt' else 'verilator'
    for generated in exe.parent.glob('Vchip*.cpp'):
        generated.unlink()
    subprocess.run([tool,'--cc','--timescale','1ns/1ps','--no-timing','-Wno-STMTDLY','-Wno-UNOPTFLAT','--prefix','Vchip','--top-module','tt_um_transducer_top',
                    '--Mdir','.','-DFUNCTIONAL','-DSIM',*src,*sorted((ROOT/'test/sram_model').glob('*.v')),
                    '--exe',ROOT/'sim/fastpins.cpp'],cwd=exe.parent,check=True)
    from concurrent.futures import ThreadPoolExecutor
    inc=Path(os.environ.get('VERILATOR_ROOT') or subprocess.check_output([tool,'-getenv','VERILATOR_ROOT'],text=True).strip())/'include'
    sources=[ROOT/'sim/fastpins.cpp',inc/'verilated.cpp',inc/'verilated_threads.cpp']
    sources+=sorted(exe.parent.glob('Vchip*.cpp'))
    def compile_one(path):
        obj=path.stem+'.o'
        if path.parent==exe.parent or not (exe.parent/obj).exists() or (exe.parent/obj).stat().st_mtime<path.stat().st_mtime:
            subprocess.run(['g++','-std=c++17','-O1','-I.',f'-I{inc}',f'-I{inc}/vltstd','-c',path,'-o',obj],cwd=exe.parent,check=True)
        return obj
    with ThreadPoolExecutor(5) as pool:
        objs=list(pool.map(compile_one,sources))
    subprocess.run(['g++',*objs,'-o',exe],cwd=exe.parent,check=True)
    return exe


class Chip:
    def __init__(self,net=None):
        self.p=subprocess.Popen([binary(net)],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        self.cycles=0

    def run(self,rows):
        n=len(rows)
        assert n
        data=[ui+(pads<<8)+(count<<16) for ui,pads,count in rows]
        self.cycles+=sum(x>>16 for x in data)
        self.p.stdin.write(struct.pack(f'<{n+1}I',n,*data))
        self.p.stdin.flush()
        raw=self.p.stdout.read(n*4)
        if len(raw)!=n*4:
            raise RuntimeError(f"simulator exit {self.p.wait(timeout=10)}, expected {n*4} bytes, "
                               f"got {len(raw)}: {raw[:240]!r}")
        return struct.unpack(f'<{n}I',raw)

    def send(self,packets):
        return self.run([(x,128+64*c,1) for c,x in packets])

    def close(self):
        self.p.stdin.close()
        status=self.p.wait(timeout=10)
        if status and sys.exc_info()[0] is None:
            raise RuntimeError(f'simulator exit {status}')


if __name__=='__main__':
    print(build(*sys.argv[1:]))
