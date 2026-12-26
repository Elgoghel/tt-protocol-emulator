"""Run frozen V2, sample its pads, hand the samples to upstream sigrok-cli."""
import hashlib
import json
import lzma
import shlex
import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

SILICON = '60198eaee59094707d3866153355cde98ed78d60'
NETLIST = '3b495458af1a6f37f91ef8186e8135fcf6b2f049a811b342c4c5e9f29d887fba'
BUILD = ROOT/'build/blind_gauntlet'
RTL = ['src/rtl/tt_um_transducer_top.v', 'src/tt_lane.v', 'src/tt_period_estimator.v', 'src/tt_codec.v', 'src/tt_live.v']
SRAM = ['test/sram_model/RM_IHPSG13_1P_512x32_c2_bm_bist.v', 'test/sram_model/RM_IHPSG13_1P_core_behavioral_bm_bist.v']
PADS = (0, 2, 4, 5)  # lane i drives UIO PADS[i]


def frozen():
    """Every source comes out of the commit, not the working tree."""
    out = BUILD/'frozen'
    for name in RTL + SRAM:
        data = subprocess.run(['git', 'show', f'{SILICON}:{name}'], cwd=ROOT, capture_output=True, check=True).stdout
        path = out/Path(name).name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        yield path


def compile_model(name, sources, *flags):
    subprocess.run(['verilator', '--cc', '--exe', '--build', '-j', '4', '--no-timing', '--timescale', '1ns/1ps',
                    '-O3', '--x-assign', 'fast', '--x-initial', 'fast', *flags,
                    '-Wno-fatal', '-Wno-lint', '-Wno-STMTDLY', '-Wno-UNOPTFLAT', '--prefix', 'Vchip',
                    '--top-module', 'tt_um_transducer_top', '-DFUNCTIONAL', '-DSIM', '--Mdir', BUILD/name, *sources],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def build(gate=False):
    sources = list(frozen())
    compile_model('rtl', [*sources, HERE/'pads.cpp'], '-CFLAGS', '-O3 -march=native')
    if gate:
        # Post-route netlist from the 60198ea GDS run.
        netlist = BUILD/'routed.v'
        netlist.write_bytes(lzma.decompress((HERE/'gate/routed.v.xz').read_bytes()))
        assert hashlib.sha256(netlist.read_bytes()).hexdigest() == NETLIST
        compile_model('gate', [HERE/'gate/cells.v', netlist, *sources[len(RTL):], HERE/'pads.cpp'],
                      '-CFLAGS', '-O1', '-DSYNTHESIS')  # skips a time-zero A_DLY check that runs before tie cells settle


def simulate(setup, feed, cycles, pull=0, peer=0, exe=BUILD/'rtl/Vchip'):
    """feed is [(lane mask, byte)]. Return pad transitions [(cycle, pads)] and the final status."""
    words = [pull, peer, cycles & 0xffffffff, cycles >> 32, len(setup), *(b | q << 8 for q, b in setup),
             len(feed), *(mask | byte << 8 for mask, byte in feed)]
    raw = subprocess.run([exe], input=struct.pack(f'<{len(words)}I', *words), stdout=subprocess.PIPE, check=True).stdout
    *rows, status = struct.unpack(f'<{len(raw)//8}Q', raw)
    low, high = status & 255, status >> 8 & 255
    return [(v >> 8, v & 255) for v in rows], dict(errors=(low >> 4 & 3) | (high >> 4 & 3) << 2, unsent=status >> 16)


def sample(rows, cycles, every, path):
    """Pad byte every N clocks, nothing else."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('wb') as f:
        for (t, v), (end, _) in zip(rows, [*rows[1:], (cycles, 0)]):
            f.write(bytes([v])*(-(-end//every) + (-t//every)))
    assert path.stat().st_size == -(-cycles//every)


def decode(raw, every, spec, show, srzip=False):
    """Upstream output, once as shown in the report and once per annotation class.

    The CLI does not print class names, so asking for one class at a time ties each value to its field.
    """
    assert 60_000_000 % every == 0
    decoder, classes = show.split('=')
    form = ['-I', f'binary:numchannels=8:samplerate={60_000_000//every}']
    if srzip:
        session = raw.with_suffix('.sr')
        session.unlink(missing_ok=True)
        subprocess.run(['sigrok-cli', '-i', raw, *form, '-O', 'srzip', '-o', session], check=True)
        raw, form = session, []
    shown, everything = sigrok(raw, form, spec, show)
    by_class = {c: sigrok(raw, form, spec, f'{decoder}={c}')[1] for c in classes.split(':')}
    assert sum(map(len, by_class.values())) == len(everything)
    # ir_rc6 can print one header twice. Same class, samples and text is one annotation.
    return shown, everything, {c: [text(x) for x in dict.fromkeys(lines)] for c, lines in by_class.items()}


def text(line):
    return line.split(': ', 1)[1]


def sigrok(raw, form, spec, show):
    cmd = ['sigrok-cli', '-i', str(raw.relative_to(ROOT)), *form, '-P', spec, '-A', show,
           '--protocol-decoder-samplenum']
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=True)
    noise = [x for x in r.stderr.splitlines() if 'SyntaxWarning' not in x]
    assert not noise, r.stderr
    return shlex.join(cmd), r.stdout.splitlines()


def payload(decoder, count):
    randomness = json.loads((HERE/'drand_beacon.json').read_bytes())['response']['randomness']
    out = b''
    while len(out) < count:
        out += hashlib.sha256(f'{randomness}:{decoder}:payload:{len(out)//32}'.encode()).digest()
    return out[:count]
