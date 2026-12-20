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
    for path in Path('docs/judge').glob('*'):
        if path.is_file() and path.suffix in ('.vcd','.json','.v','.sdc','.csv'):
            assert (mod.D/path.name).read_bytes()==path.read_bytes().replace(b'\r\n',b'\n'),path
    print('WASM and recorded routed outputs agree')


if __name__=='__main__':
    run()
