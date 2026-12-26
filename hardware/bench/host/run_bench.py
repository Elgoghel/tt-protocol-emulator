#!/usr/bin/env python3
"""Learn the chip on the breadboard, replace it with V2, catch a one-clock wrong reply
inside V2's compare window.

    python3 run_bench.py                 find the boards and run everything
    python3 run_bench.py --sim           same code against the simulated bench
    python3 run_bench.py buses           SPI, I2C and UART checks only
"""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT), str(HERE)]
import link  # noqa: E402
from bench import Bench, trace_vcd  # noqa: E402
import buses  # noqa: E402


def simulator(args):
    cmd = ["node", str(HERE.parent / "sim/system/system.js"), "--tied", "--port", str(args.sim_port), *args.sim_args.split()]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    line = p.stdout.readline()
    if not line.startswith("ready"):
        raise SystemExit("simulator did not start")
    return p, [f"socket://127.0.0.1:{args.sim_port + i}" for i in range(3)]


def connect(args):
    sim = None
    if args.sim:
        sim, names = simulator(args)
    elif args.fpga and args.target and args.host:
        names = args.fpga, args.target, args.host
    else:
        names = link.find()
    fpga, target, host = names
    return sim, link.Fpga(fpga), link.Pico(target, "pico_target"), link.Pico(host, "pico_host")


def options():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fpga")
    ap.add_argument("--target")
    ap.add_argument("--host")
    ap.add_argument("--rate", type=int, help="mystery bus symbols per second, default V2 clock / 108")
    ap.add_argument("--sim", action="store_true")
    ap.add_argument("--sim-port", type=int, default=7000)
    ap.add_argument("--sim-args", default="")
    ap.add_argument("--out", type=Path, default=HERE.parent / "runs")
    return ap


def seal(folder):
    names = sorted(p for p in folder.iterdir() if p.name != "SHA256SUMS")
    (folder / "SHA256SUMS").write_text("".join(
        f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in names))


def mystery(b, folder, words):
    m, learner = b.learn()
    b.log(f"shadow program: {b.shadow_words}/512 SRAM words")
    # A word that got deep into the machine, so the fault lands somewhere real.
    word = max(b.seen, key=len)[:40].ljust(40, "0")
    result = dict(states=len(m), machine=m, asked=learner.queries, rounds=learner.rounds, shadow_words=b.shadow_words,
                  counterexamples=learner.history)
    result["swap"] = b.swap(m, words)
    result["phase"], widths = b.calibrate(m, word, 20)
    result["phase_widths"] = widths
    f = b.fault(m, word, 20)
    w = f["witness"]
    b.log(f"fault: injected in symbol 21, caught at V2 clock {w['cycle']}, expected {w['expected']} "
          f"observed {w['observed']}, {f['width']} clock wide, bus master saw no error")
    result["fault"] = {k: f[k] for k in ("witness", "width", "index", "reply")} | dict(word=word, symbol=20)
    (folder / "flight.vcd").write_text(trace_vcd(f["trace"], b.v2.hz, f["index"]))
    (folder / "flight.hex").write_text("".join(f"{x:08x}\n" for x in f["trace"]))
    result["export"] = b.export(m, folder)
    return result


def main():
    ap = options()
    ap.add_argument("what", nargs="?", choices=["all", "mystery", "buses"], default="all")
    ap.add_argument("--words", type=int, default=2000, help="fresh words for the swap test")
    args = ap.parse_args()
    if args.what != "buses" and not shutil.which("iverilog"):
        ap.error("iverilog is needed to check the exported Verilog. It ships with the OSS CAD Suite.")
    folder = args.out / time.strftime("%Y%m%d-%H%M%S-bench")
    folder.mkdir(parents=True)
    log = (folder / "log.txt").open("w")

    def say(*x):
        print(*x, flush=True)
        print(*x, file=log, flush=True)
    sim, fpga, target, host = connect(args)
    try:
        say(f"V2 60198ea at {fpga.hz/1e6} MHz, {'SIMULATED BENCH' if sim else 'hardware'}")
        b = Bench(fpga, target, host, args.rate, say)
        result = dict(simulated=bool(sim), v2_hz=fpga.hz, rate=args.rate)
        if args.what != "buses":
            result["mystery"] = mystery(b, folder, args.words)
        if args.what != "mystery":
            result["buses"] = buses.check(b)
    finally:
        if sim:
            sim.kill()
    (folder / "report.json").write_text(json.dumps(result, indent=1) + "\n")
    log.close()
    seal(folder)
    print(f"PASS. Artifacts in {folder}")


if __name__ == "__main__":
    main()
