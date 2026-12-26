#!/usr/bin/env python3
"""Reproduce the blind gauntlet: check the lock and the draw, simulate frozen V2, decode with upstream sigrok-cli.

  python3 repro.py            everything, about two hours because DCF77 runs two real minutes at 60 MHz
  python3 repro.py --quick    same, but DCF77 is decoded from its committed capture instead of simulated again
  python3 repro.py NAME ...   only these protocols on RTL, nothing written

Exit status 0 means every check passed and the outcome equals results.json. A missing results.json is written.
"""
import hashlib
import json
import lzma
import os
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
import bench
import protocols
from bench import BUILD, HERE, ROOT, SILICON

LOCK = '4e570d1ad88406ab5ec1b395fc68bc44d83ff81e'
# RTL, macros, layout scripts and the word packer. README, docs and app directories are free to move.
FROZEN = ['src', 'compiler', 'model', 'test', 'formal', 'info.yaml', 'librelane_plugin_sram_pdn.py', 'odb_stripes.py',
          'check_extended_grid.tcl', 'tile_pdn.tcl', 'verify_submission.py']
GATE_CYCLES = 700_000
CONTROL_CYCLES = 20_000_000
SLOW = 'dcf77'


def expected(c):
    out = {k: [] for k in c.show.split('=')[1].split(':')}
    for x in c.want:
        k, v = x.split(': ', 1)
        out[k].append(v)
    return out


def decode(c, raw):
    return bench.decode(raw, c.every, c.spec, c.show, c.srzip)


def rtl(name, saved=False):
    c = getattr(protocols, name)()
    raw, packed = BUILD/f'{name}.bin', HERE/f'captures/{name}.bin.xz'
    status = dict(errors=0, unsent=0)
    if saved:
        raw.write_bytes(lzma.decompress(packed.read_bytes()))
    else:
        rows, status = bench.simulate(c.setup, c.feed, c.cycles, c.pull, c.peer)
        bench.sample(rows, c.cycles, c.every, raw)
    command, lines, fields = decode(c, raw)
    want = expected(c)
    match = fields == want and status == dict(errors=0, unsent=0)
    data = raw.read_bytes()
    if packed.exists():
        assert lzma.decompress(packed.read_bytes()) == data, f'{name} pads differ from the committed capture'
    else:
        packed.parent.mkdir(exist_ok=True)
        packed.write_bytes(lzma.compress(data, preset=9))
    return dict(result=c.grade if match else 'FAIL', words={str(i): w for i, (_, w) in sorted(c.lanes.items())},
                words_total=sum(w for _, w in c.lanes.values()), budget=2048, lanes=len(c.lanes),
                lane_use={str(i): c.use[i] for i in sorted(c.use)}, frames=c.frames, cycles=c.cycles,
                sample_every=c.every, bus_partner=bool(c.peer), partner_fields=c.partner,
                fields_checked=sum(map(len, want.values())) - c.partner,
                fields_wrong=sum(sum(a != b for a, b in zip(fields[k], want[k])) + abs(len(fields[k]) - len(want[k])) for k in want),
                chip_status=status, capture_sha256=hashlib.sha256(data).hexdigest(), sigrok_command=command,
                sigrok_output=lines[:12], notes=c.notes)


def gate(name):
    """Pad transitions of the routed netlist against RTL, same stimulus."""
    c = getattr(protocols, name)()
    n = min(c.cycles, GATE_CYCLES)
    a, b = (bench.simulate(c.setup, c.feed, n, c.pull, c.peer, BUILD/x/'Vchip') for x in ('rtl', 'gate'))
    return dict(cycles=n, whole_run=n == c.cycles, pad_changes=len(a[0]), identical=a == b)


def control(name):
    """Flip one payload bit on the way in. The decode must stop matching."""
    c = getattr(protocols, name)()
    *head, (mask, byte) = c.feed
    rows, _ = bench.simulate(c.setup, [*head, (mask, byte ^ 1)], c.cycles, c.pull, c.peer)
    raw = BUILD/f'{name}.control.bin'
    bench.sample(rows, c.cycles, c.every, raw)
    return dict(detected=decode(c, raw)[2] != expected(c))


def git(*args):
    return subprocess.run(['git', *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def checks():
    changed = git('diff', '--name-only', SILICON, '--', *FROZEN)
    assert not changed, 'differs from ' + SILICON + ': ' + changed
    print('silicon, SRAM macros and compiler equal', SILICON[:7])
    folder = str(HERE.relative_to(ROOT))
    assert git('show', f'{LOCK}:{folder}/draw_plan.json') == (HERE/'draw_plan.json').read_text()
    assert 'drand_beacon.json' not in git('ls-tree', '--name-only', LOCK, folder + '/')
    git('merge-base', '--is-ancestor', LOCK, 'HEAD')
    print('lock commit', LOCK[:7], 'names the round and predates the beacon file')
    for script in ('build_pool.py', 'drand.py', 'select_blind.py'):
        subprocess.run([sys.executable, HERE/script, '--check'], check=True)
    sys.stdout.flush()


def jobs(names, quick):
    yield from (('rtl', n, n == SLOW and quick) for n in sorted(names, key=lambda n: -getattr(protocols, n)().cycles))
    yield from (('gate', n) for n in names)
    yield from (('control', n) for n in names if getattr(protocols, n)().cycles <= CONTROL_CYCLES)


def show(kind, name, r, seconds):
    good = dict(rtl=lambda: r['result'] != 'FAIL', gate=lambda: r['identical'], control=lambda: r['detected'])[kind]()
    text = dict(rtl=lambda: f"{r['result']} {r['words_total']}/2048 words, {r['fields_checked']} fields, {r['fields_wrong']} wrong",
                gate=lambda: f"{r['cycles']} cycles, {r['pad_changes']} pad changes, identical {r['identical']}",
                control=lambda: f"flipped bit detected {r['detected']}")[kind]()
    print(f'{seconds:6.0f} s  {kind:8}{name:10}{text}', flush=True)
    return good


def main():
    names = [x for x in sys.argv[1:] if x != '--quick']
    quick = '--quick' in sys.argv
    start = time.time()
    if names:
        bench.build()
        return all([show('rtl', n, rtl(n), time.time() - start) for n in names])
    checks()
    draw = json.loads((HERE/'blind_draw.json').read_bytes())
    drawn = draw['drawn']
    bench.build(gate=True)
    print(f'{time.time() - start:6.0f} s  built RTL and routed netlist models', flush=True)
    out = dict(rtl={}, gate={}, control={})
    good = True
    with ProcessPoolExecutor(os.cpu_count()) as pool:
        todo = {pool.submit(globals()[kind], *args): (kind, args[0]) for kind, *args in jobs(drawn, quick)}
        for f in as_completed(todo):
            kind, name = todo[f]
            out[kind][name] = f.result()
            good &= show(kind, name, f.result(), time.time() - start)
    tally = {k: sum(out['rtl'][n]['result'] == k for n in drawn) for k in ('PASS', 'PARTIAL', 'FAIL')}
    manifest = json.loads((HERE/'pool_manifest.json').read_bytes())
    results = dict(silicon=SILICON, lock_commit=LOCK, drand_round=draw['round'], randomness=draw['randomness'],
                   pool_sha256=draw['pool_sha256'], eligible=len(manifest['eligible']), drawn=drawn, tally=tally,
                   sigrok_cli=manifest['sigrok_cli'], libsigrokdecode=manifest['libsigrokdecode'],
                   netlist_sha256=bench.NETLIST,
                   protocols={n: dict(out['rtl'][n], gate_level=out['gate'][n], bit_flip_control=out['control'].get(n))
                              for n in drawn})
    path = HERE/'results.json'
    if path.exists():
        same = json.loads(path.read_bytes()) == results
        print('results.json', 'reproduced' if same else 'DIFFERS')
        good &= same
    else:
        assert not quick, 'only a full run may write results.json'
        path.write_text(json.dumps(results, indent=1, ensure_ascii=False) + '\n')
        print('results.json written')
    print(tally, 'exit', int(not good))
    return good


if __name__ == '__main__':
    sys.exit(not main())
