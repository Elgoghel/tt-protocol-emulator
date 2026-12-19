from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
RTL = ['src/rtl/tt_um_transducer_top.v', 'src/tt_lane.v','src/tt_period_estimator.v','src/tt_codec.v','src/tt_subcycle_chain.v','src/tt_live.v']


def bench(directory, name, netlist=None, src=ROOT, plus=()):
    sources = [Path(netlist).resolve()] if netlist else [src/x for x in RTL]
    subprocess.run(['iverilog', '-g2012', '-DFUNCTIONAL', '-DSIM', '-s', name,
                    '-o', 'run.vvp', *sources, *sorted((ROOT/'test/sram_model').glob('*.v')),
                    ROOT/f'test/{name}.v'], cwd=directory, check=True)
    subprocess.run(['vvp', '-N', 'run.vvp', *plus], cwd=directory, check=True)
