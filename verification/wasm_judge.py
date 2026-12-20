from sim.fastpins import Chip
import subprocess
from pathlib import Path


class Wasm(Chip):
    def __init__(self):
        self.p=subprocess.Popen(['node','scripts/pins.cjs'],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        self.cycles=0

    def close(self):
        self.p.stdin.write(bytes(4))
        super().close()


def run():
    from verification import switch_demo, reactive
    for mod,task in [(switch_demo,switch_demo.run),(reactive,reactive.test)]:
        mod.D=Path('build/wasm-judge')
        mod.D.mkdir(exist_ok=True,parents=True)
        c=Wasm()
        try:task(c)
        finally:c.close()
        print('WASM clocks',c.cycles,flush=True)
    for name in ('duplex.vcd','stretch.vcd','trace.csv','switch.json','reactive.json',
                 'recovered_switch.v','recovered_switch.sdc','recovered_switch.json'):
        path=Path('docs/judge')/name
        assert (mod.D/name).read_bytes()==path.read_bytes().replace(b'\r\n',b'\n'),path
    print('WASM and recorded routed outputs agree')


if __name__=='__main__':
    run()
