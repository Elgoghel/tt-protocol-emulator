"""Merge gate for the frozen V2 submission, commit 60198ea. Run from the repository root.

    python verify_submission.py --quick

Needs full Git history, Icarus, Yosys, Verilator and Node. The routed netlist comes from
build/tt_submission.zip, the tt_submission artifact of Actions run 51892264762, and is
downloaded with gh when that file is missing. Earlier V3 checks are in Git at 704be7c.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
import time
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import ZipFile

B = Path("build")
V2 = Path("docs/v2")
M = json.loads((V2/"manifest.json").read_bytes())
S = json.loads((V2/"source.json").read_bytes())
FROZEN = "60198eaee59094707d3866153355cde98ed78d60"
REPO = "Elgoghel/tt-protocol-emulator"


def sha(b):
    return sha256(b).hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args])


def run(*args):
    print("$", *args, flush=True)
    r = subprocess.run(args)
    print("exit", r.returncode, *args, flush=True)
    r.check_returncode()


def settings(text):
    """info.yaml without the title, the description and the pin labels."""
    head, pins = re.split(r"(?m)^pinout:\n", text)
    names = re.findall(r"(?m)^  (\w+\[\d\]):", pins)
    rest = re.sub(r'(?m)^  \w+\[\d\]: +"[^"\n]*"\n', "", pins)
    return re.sub(r'(?m)^  (title|description): +"[^"\n]*"\n', "", head), names, rest


def source():
    """The working tree must hold exactly the source that was hardened."""
    assert M["commit"] == S["commit"] == FROZEN
    files = {p.as_posix(): sha(p.read_bytes().replace(b"\r\n", b"\n"))
             for p in sorted(Path("src").rglob("*")) if p.is_file()}
    tree = {name: sha(git("show", f"{FROZEN}:{name}"))
            for name in git("ls-tree", "-r", "--name-only", FROZEN, "src").decode().split()}
    assert files == S["src_files"] == tree, "src differs from 60198ea"
    assert sha(Path("LICENSE").read_bytes().replace(b"\r\n", b"\n")) == S["license"]
    now = settings(Path("info.yaml").read_text(encoding="utf8"))
    assert now == settings(git("show", FROZEN+":info.yaml").decode()), "info.yaml changed beyond its text"
    print(len(files), "source files match 60198ea, info.yaml changed in text only PASS")


def layout(archive):
    """The hosted layout must be the recorded one, built from the same source."""
    from model.ihp_liberty import LIBS, BASE, file_for
    from verification.routed import TOP, functional
    B.mkdir(exist_ok=True)
    if not archive.exists():
        run_id = M["run"].split("/")[-1]
        rows = json.loads(subprocess.check_output(["gh", "api", f"repos/{REPO}/actions/runs/{run_id}/artifacts"]))
        item = next(a for a in rows["artifacts"] if a["name"] == "tt_submission")
        archive.write_bytes(subprocess.check_output(["gh", "api", f"repos/{REPO}/actions/artifacts/{item['id']}/zip"]))
    with ZipFile(archive) as z:
        assert json.loads(z.read("tt_submission/commit_id.json"))["commit"] == FROZEN
        for ext, key in (("gds", "gds_sha256"), ("v", "netlist_sha256"), ("lef", "lef_sha256")):
            assert sha(z.read(f"tt_submission/{TOP}.{ext}")) == M[key], ext
        for name, digest in S["src_files"].items():
            assert sha(z.read(name)) == digest, name
        net = z.read(f"tt_submission/{TOP}.v")
    lib = B/file_for("TT")
    if not lib.exists():
        with urlopen(BASE+lib.name, timeout=20) as resp:
            content = resp.read()
        assert sha(content) == LIBS["TT"][1]
        lib.write_bytes(content)
    functional(net, lib)
    print("Hosted GDS, netlist, LEF and their source match 60198ea PASS")


def signoff():
    """Recorded results of the hosted run: timing, layout checks, SAT and 12 formal logs."""
    from verification.v2_lab import check
    check()
    assert all(M["drc"][k] == 0 for k in ("routing", "klayout", "overlaps", "lvs", "antenna", "power_grid"))
    # Magic's seven SRAM-edge markers are reviewed in docs/v2/magic_review.txt.
    assert M["drc"]["magic"] == 7
    assert all(r["setup"] > 0 and r["hold"] > 0 and not r["violations"] for r in M["slack"].values())
    print("Hosted signoff record: 60 MHz met at three corners, 10/10 precheck, 0 KLayout DRC, 0 LVS PASS")


def gates():
    from sim.test_live import vectors, bench
    with TemporaryDirectory() as tmp:
        vectors(Path(tmp)/"pins.hex", trials=3)
        bench(tmp, "tb_pins", B/"routed.v")


def recovered():
    from verification.switch_equivalence import check as equivalent
    from verification.switch_hdl import check as replay
    equivalent(V2/"recovered_switch.v")
    replay(V2)


def archive_v3():
    """V3 evidence still in the tree must not have changed. It proves nothing about V2."""
    old = Path("docs/signoff8")
    for name, digest in json.loads((old/"vcd.json").read_bytes()).items():
        assert sha((Path("docs/waves")/name).read_bytes().replace(b"\r\n", b"\n")) == digest, name
    data = json.loads(Path("verification/v3_curves.json").read_bytes())
    for name, digest in data["hashes"].items():
        assert sha((old/name).read_bytes().replace(b"\r\n", b"\n")) == digest, name
    print("Archived V3 waveforms and logs unchanged PASS")


def quick(archive):
    from verification.check_arena import verify
    from verification.check_phase6 import check as phase6
    from verification.markdown_links import check as links
    source()
    links()
    signoff()
    archive_v3()
    with ThreadPoolExecutor(8) as pool:
        tasks = [pool.submit(run, sys.executable, "-m", "verification."+name)
                 for name in ("continuous_spi", "lanes", "wasm_judge")]
        tasks += [pool.submit(run, "node", "scripts/"+name, "--replay") for name in ("parity.cjs", "v2_parity.cjs")]
        tasks += [pool.submit(recovered), pool.submit(verify, Path("docs/arena/index.html")), pool.submit(phase6)]
        layout(archive)
        gates()
        for task in tasks:
            task.result()


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Assertions required. Disable Python optimization.")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--quick", action="store_true", required=True)
    parser.add_argument("--submission", type=Path, default=B/"tt_submission.zip")
    args = parser.parse_args()
    start = time.monotonic()
    quick(args.submission)
    print(f"PASS in {time.monotonic()-start:.2f} s")
