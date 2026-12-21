"""Fresh discovery, export, product proof and holdouts on a specified model."""
from pathlib import Path
import sys
from sim.fastpins import Chip
from verification import switch_demo as demo, switch_equivalence as eq, switch_holdout as hold


class Transcript(Chip):
    """Record every observation tick, including host replies and witness bytes."""
    def __init__(self, dest):
        super().__init__()
        self.f=(dest/"switch.hex").open("w")

    def run(self,rows):
        values=super().run(rows)
        for (ui,p,n),v in zip(rows,values):
            self.f.write(f"{ui:x} {p:x} {n} {v&0xffffff:x}\n")
        return values

    def close(self):
        self.f.close()
        super().close()


def main(net=None):
    replay = net=="--icarus"
    if replay:
        net=None
    dest = Path("build") / ("switch_pnr" if net else "switch_v2")
    dest.mkdir(parents=True, exist_ok=True)
    demo.D = hold.D = dest
    hold.HDL = dest / eq.HDL.name
    c = Transcript(dest) if replay else Chip(net)
    try:
        demo.run(c)
        eq.check(hold.HDL)
        hold.run(c, dest)
    finally:
        c.close()
    if replay:
        from sim.bench import bench
        bench(dest, "tb_switch")


if __name__ == "__main__":
    main(*sys.argv[1:])
