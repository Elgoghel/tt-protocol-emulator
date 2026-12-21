"""Audit the frozen submission from the repository root. See docs/history/FINAL_MARATHON_REPORT.md."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import ZipFile

from model.ihp_liberty import LIBS, BASE, file_for
from verification.routed import TOP, functional
from sim.test_live import vectors, bench
from verification.check_arena import verify

D = Path("docs/signoff8")
B = Path("build")
F = json.loads(Path("docs/FROZEN_SILICON_MANIFEST.json").read_bytes())


def sha(b):
    return sha256(b).hexdigest()


def run(*args, cwd="."):
    print("$", *args, flush=True)
    r = subprocess.run(args, cwd=cwd)
    print("exit", r.returncode, *args, flush=True)
    r.check_returncode()


def prepare(archive):
    B.mkdir(exist_ok=True)
    files = {p.as_posix(): sha(p.read_bytes().replace(b"\r\n", b"\n"))
             for p in sorted(Path("src").rglob("*")) if p.is_file()}
    assert files == F["src_files"], "src differs from freeze"
    assert sha("".join(f"{v}  {k}\n" for k, v in files.items()).encode()) == F["src_sha256"]
    if archive.exists():
        with ZipFile(archive) as z:
            net, gds = (z.read(f"tt_submission/{TOP}.{ext}") for ext in ["v", "gds"])
    else:
        target = B/"submission"/"tt_submission"
        if not target.exists():
            run("gh", "run", "download", F["run"].split("/")[-1], "-R", "Elgoghel/tt-protocol-emulator",
                "-n", "tt_submission", "-D", str(target.parent))
        net, gds = ((target/f"{TOP}.{ext}").read_bytes() for ext in ["v", "gds"])
    assert sha(net) == F["netlist_sha256"] and sha(gds) == F["gds_sha256"]
    assert all(F["jobs"][k] == "success" for k in ["gl_test", "precheck", "gds"])
    assert F["precheck_passed"] == (D/"precheck.md").read_text(encoding="utf8").count("\u2705") == 10
    chain = json.loads((D/"chain.json").read_bytes())
    names = re.findall(r"sg13cmos5l_\w+\s+\\(subcycle\.sc_\w+)\s+\(", net.decode())
    for key, size in dict(tx=64, ref=208, mux=63, sample=208).items():
        expect = {f"subcycle.sc_{key}_{i}" for i in range(size)}
        assert {r[0] for r in chain[key]} == expect
        assert all(names.count(n) == 1 for n in expect)
    print("Frozen source, layout, gate hashes, 543 routed cells and 10 prechecks PASS")
    lib = B/file_for("TT")
    if not lib.exists():
        with urlopen(BASE+lib.name, timeout=20) as resp:
            content = resp.read()
        assert sha(content) == LIBS["TT"][1]
        lib.write_bytes(content)
    functional(net, lib)


def quick():
    for unit in ["lane", "live", "codec", "period", "top"]:
        for job in ["prove", "cover"]:
            log = (D/f"{unit}_{job}.txt").read_text(encoding="utf8")
            assert "DONE (PASS, rc=0)" in log and "bitwuzla" in log
            if job == "prove":
                assert "successful proof by k-induction" in log
    for name in ["base", "proof"]:
        assert "SAT proof finished - no model found: SUCCESS!" in (D/f"{name}.log").read_text(encoding="utf8")
    print("Recorded formal 10/10 and two SAT obligations PASS")
    with TemporaryDirectory() as tmp:
        vectors(Path(tmp)/"pins.hex", trials=3)
        bench(tmp, "tb_pins", B/"routed.v")
    page = Path("docs/arena/index.html")
    data = json.loads(page.with_name("captures.json").read_bytes())
    assert data["frozen"] == F
    for name, digest in data["hashes"].items():
        assert sha((D/name).read_bytes().replace(b"\r\n", b"\n")) == digest, name
    for curve in data["curves"].values():
        assert len(curve) == 64 and all(b > a for a,b in zip(curve,curve[1:]))
    assert len(data["curves"]) == 6
    wave_dir = Path("docs/waves")
    wave_hashes = json.loads((D/"vcd.json").read_bytes())
    assert len(wave_hashes) == 45
    for name, digest in wave_hashes.items():
        assert sha((wave_dir/name).read_bytes().replace(b"\r\n", b"\n")) == digest, name
    verify(page)
    from verification.check_phase6 import check
    check()


def physical(z, lef):
    from verification import routed_budget, chain_extraction, check_sram_m3, check_sram_m4
    from docs.audit_sram_markers import audit
    assert sha(lef.read_bytes()) == "6e483caff960deaeb97e69a205bbb811b94b4aba15d27d48658e9d5248733cfd"
    with ZipFile(z) as archive:
        assert sha(archive.read(f"runs/wokwi/final/nl/{TOP}.nl.v")) == F["netlist_sha256"]
        assert sha(archive.read(f"runs/wokwi/final/gds/{TOP}.gds")) == F["gds_sha256"]
    assert routed_budget.audit(z) == 0
    check_sram_m3.audit(z)
    check_sram_m4.audit(lef, z)
    audit(z)
    chain_extraction.audit(z, B/"chain.json")
    actual = json.loads((B/"chain.json").read_bytes())
    expect = json.loads((D/"chain.json").read_bytes())
    for k in ("tx", "ref", "mux", "sample"):
        assert sorted(actual.pop(k)) == sorted(expect.pop(k))
    assert actual == expect
    print("Layout, routed guards and SDF curves reproduced")


def full(z):
    """Independent suites share read-only inputs and use separate build outputs."""
    from concurrent.futures import ThreadPoolExecutor
    from verification.sdf_replay import prepare as sdf
    from sim.test_slice7_subcycle import replay
    from verification.check_phase6 import paths

    def mod(name,*args):
        run(sys.executable,"-m",name,*args)

    def local():
        mod("pytest","-q","sim")
        run(shutil.which("verilator_bin.exe") or "verilator", *"--lint-only -Wall --top-module tt_um_transducer_top src/rtl/tt_um_transducer_top.v src/tt_lane.v src/tt_period_estimator.v src/tt_codec.v src/tt_subcycle_chain.v src/tt_live.v src/sram_bb.v".split())
        for name in ["synthesis","check_4sram_floorplan","mutate_rtl"]:
            mod("verification."+name)

    def formal():
        for unit in ["top","lane","live","period","codec"]:
            for job in ["prove","cover"]:
                run("sby","-f","-d",f"../build/recheck_{unit}_{job}",unit+"_formal.sby",job,cwd="formal")

    def gate():
        for name in ["fastpins","test_live","test_protocol_gauntlet_35","test_reactive_cam",
                     "test_slice6_deep_xray","device_xray"]:
            mod("sim."+name,"build/routed.v")
        mod("verification.field_examples")
        for key in ("pair","waves","results"):
            file=key+".json"
            assert json.loads((B/"fields"/file).read_bytes())==json.loads((D/file).read_bytes())
        for file in ("device-results.json","cam-routed.json"):
            assert json.loads((B/file).read_bytes())==json.loads((D/file).read_bytes())
        for name,digest in json.loads((D/"vcd.json").read_bytes()).items():
            assert sha((B/"fields"/name).read_bytes().replace(b"\r\n",b"\n"))==digest,name
        mod("decompiler.bench")
        mod("verification.blind_drand_gauntlet")

    def timed(corner):
        d,_=sdf(str(z),corner)
        replay(d,timed=True,cliff=True,sdc_host=True)
        mod("verification.sdf_replay",str(z),corner,"sdc_host")

    def analysis():
        mod("analysis.stochastic_cdf")
        mod("analysis.deskew_terms",str(z))

    paths()
    run("git","diff","--exit-code","144c159","--","src")
    mod("sim.fastpins")
    mod("verification.timed_vectors")
    with ThreadPoolExecutor(max_workers=8) as pool:
        tasks=[pool.submit(timed,k) for k in ("fast","typ","slow")]
        tasks.extend(pool.submit(fn) for fn in [formal,local,gate,analysis])
        tasks.append(pool.submit(mod,"verification.post_pnr"))
        for task in tasks:
            task.result()
    mod("verification.deskew_report",str(D/"chain.json"))
    mod("verification.check_arena","docs/arena/index.html","--browser")
    mod("verification.check_phase6")
    run("git","diff","--check")
    run("git","diff","--exit-code","--","docs/phase6","src")


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Assertions required. Disable Python optimization.")
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--quick", action="store_true")
    group.add_argument("--full", action="store_true")
    parser.add_argument("--macro-lef", type=Path, default=B/"macro.lef")
    parser.add_argument("--submission", type=Path, default=B/"tt_submission.zip")
    parser.add_argument("--gds-logs", type=Path, default=B/"GDS_logs.zip")
    args = parser.parse_args()
    start = time.monotonic()
    from concurrent.futures import ThreadPoolExecutor
    from verification.check_seal import check as seal
    from verification.switch_hdl import check as recovered
    from verification.switch_equivalence import check as equivalent
    from verification.markdown_links import check as links
    equivalent()
    links()
    with ThreadPoolExecutor(6) as pool:
        checks=[pool.submit(run,sys.executable,'-m','verification.continuous_spi'),
                pool.submit(run,sys.executable,'-m','verification.lanes'),
                pool.submit(run,sys.executable,'-m','verification.wasm_judge'),
                pool.submit(run,'node','scripts/parity.cjs','--replay'),
                pool.submit(recovered,Path('docs/judge'))]
        prepare(args.submission)
        quick()
        seal()
        for task in checks:
            task.result()
    if args.full:
        physical(args.gds_logs, args.macro_lef)
        full(args.gds_logs)
    print(f"PASS in {time.monotonic()-start:.2f} s")
