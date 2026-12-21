"""Same deterministic cases for live WASM, routed Verilator, pytest and sigrok."""
from pathlib import Path
import json, sys
from sim.lane_bus import Wasm,Chip,serial,synchronous,master,slave

CASES={
    'uart9600':(serial,9600),'uart115200':(serial,115200),
    **{f'spi{m}':(synchronous,m) for m in range(4)},
    **{f'controller{h}':(master,h) for h in (100000,400000)},
    **{f'target{h}':(slave,h) for h in (100000,400000)},
    'concurrent':(synchronous,0)
}
D=Path('docs/lanes')


def execute(name,root,net=None):
    task,rate=CASES[name]
    c=Chip(net) if net else Wasm()
    try:
        data=task(c,rate,root,**({'concurrent':True} if name=='concurrent' else {}))
        print(name,len(data),'cases',c.cycles,'clocks PASS',flush=True)
        return data
    finally:c.close()


def check(name,root,net=None):
    data=execute(name,root,net)
    assert json.loads((D/'cases.json').read_bytes())[name]==data
    assert (D/(name+'.vcd')).read_bytes().replace(b'\r\n',b'\n')==(root/(name+'.vcd')).read_bytes()


def main():
    if not __debug__:raise SystemExit('Assertions required')
    if sys.argv[1:]==['--capture']:
        rows={name:execute(name,D,'build/routed.v') for name in CASES}
        (D/'cases.json').write_bytes((json.dumps(rows,indent=2)+'\n').encode())
    else:
        for name in CASES:check(name,Path('build/lanes'),*sys.argv[1:])


if __name__=='__main__':main()
