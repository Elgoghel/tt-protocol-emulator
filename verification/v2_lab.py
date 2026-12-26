"""V2 evidence for Signal Lab. Rebuild docs/v2 from the 60198ea hosted run.

    python -m verification.v2_lab --import RUN_DIR GATE_DIR   copy measured results
    python -m verification.v2_lab --capture                   routed pin captures
    python -m verification.v2_lab                             check docs/v2

RUN_DIR holds the downloaded artifacts of Actions run 51892264762, GATE_DIR the
SymbiYosys logs. Captures drive build/routed.v, the functional view of that
run's netlist, through the same pin harness as the regression tests.
"""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import json, random, re, sys, zipfile

ROOT = Path("docs/v2")
OUT = Path("build/v2_lab")
NET = "build/routed.v"
COMMIT = "60198eaee59094707d3866153355cde98ed78d60"
TOP = "tt_submission/tt_um_transducer_top."
FORMAL = [(m, t) for m in ("lane", "compact", "live", "codec", "period", "top") for t in ("prove", "cover")]
CORNERS = dict(SS="nom_slow_1p08V_125C", TT="nom_typ_1p20V_25C", FF="nom_fast_1p32V_m40C")


def digest(data):
    return sha256(data).hexdigest()


def dump(name, value, indent=1):
    (ROOT/name).write_bytes((json.dumps(value, indent=indent)+"\n").encode())


def collect(run, gate):
    ROOT.mkdir(parents=True, exist_ok=True)
    (ROOT/"formal").mkdir(exist_ok=True)
    jobs = json.loads((run/"run.json").read_bytes())
    metrics = json.loads((run/"metrics.json").read_bytes())
    assert jobs["headSha"] == COMMIT
    with zipfile.ZipFile(run/"tt_submission.zip") as z:
        hashes = {k: digest(z.read(TOP+k)) for k in ("gds", "v", "lef")}
        assert json.loads(z.read("tt_submission/commit_id.json"))["commit"] == COMMIT
    flops = int(re.search(r"DFFs (\d+)", (run/"post_pnr.log").read_text())[1])
    sat = {}
    for name in ("base", "proof"):
        text = (run/(name+".log")).read_text()
        assert text.count("SAT proof finished - no model found: SUCCESS!") == 1
        sat[name] = re.search(r"Solving problem with .*", text)[0].rstrip(". ")
    m = metrics.__getitem__
    dump("manifest.json", dict(
        commit=COMMIT, branch="v2-clean-silicon", run=jobs["url"],
        source_run="https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/51892096695",
        jobs={j["name"]: j["conclusion"] for j in jobs["jobs"]},
        precheck=(run/"precheck.md").read_text(encoding="utf8").count("\u2705"),
        gds_sha256=hashes["gds"], netlist_sha256=hashes["v"], lef_sha256=hashes["lef"],
        stock_sram_lef_sha256="6e483caff960deaeb97e69a205bbb811b94b4aba15d27d48658e9d5248733cfd",
        slack={k: dict(setup=round(m("timing__setup__ws__corner:"+c), 3), hold=round(m("timing__hold__ws__corner:"+c), 3),
                       violations=m("timing__setup_vio__count__corner:"+c)+m("timing__hold_vio__count__corner:"+c))
               for k, c in CORNERS.items()},
        cells=m("design__instance__count__stdcell"), utilization=round(m("design__instance__utilization")*100, 2),
        drc=dict(routing=m("route__drc_errors"), klayout=m("klayout__drc_error__count"),
                 magic=m("magic__drc_error__count"), overlaps=m("magic__illegal_overlap__count"),
                 lvs=m("design__lvs_error__count"), antenna=m("antenna__violating__nets"),
                 power_grid=m("design__power_grid_violation__count")),
        flops=flops, sat=sat))
    for module, task in FORMAL:
        stem = module if module == "compact" else module+"_formal"
        text = (gate/f"formal_{stem}_{task}.log").read_text()
        assert "DONE (PASS, rc=0)" in text and "bitwuzla" in text
        rows = [re.sub(r"^SBY [\d:]+ \[\w+\] ", "", s) for s in text.splitlines() if re.search(r"summary:|DONE", s)]
        (ROOT/"formal"/f"{module}_{task}.txt").write_bytes(("\n".join(rows)+"\n").encode())
    # Hosted I2C and SPI program suite, and the review of Magic's seven markers.
    text = (run/"test_stride.log").read_text()
    (ROOT/"stride.txt").write_bytes(("\n".join(s.split("Z ")[-1] for s in text.splitlines() if "PASS" in s)+"\n").encode())
    (ROOT/"magic_review.txt").write_bytes((run/"physical.txt").read_bytes().replace(b"\r\n", b"\n"))
    for name in ("conversion.csv", "read.csv", "write.csv", "recovered_switch.v", "recovered_switch.sdc",
                 "recovered_switch.json", "switch.json", "balanced.json"):
        (ROOT/name).write_bytes((run/"switch_pnr"/name).read_bytes().replace(b"\r\n", b"\n"))


def levels(path):
    """Read one harness VCD back as signal names and (level bits, clocks) runs."""
    names, runs, now, state = [], [], 0, {}
    for line in path.read_text().splitlines():
        if line.startswith("$var"):
            names.append(line.split()[4])
        elif line.startswith("#"):
            t = round(int(line[1:])*60/1e6)
            if t > now:
                bits = sum(state[k] << k for k in range(len(names)))
                runs.append([bits, t-now])
                now = t
        elif not line.startswith("$"):
            state[ord(line[1])-65] = int(line[0])
    return names, runs


def jobs():
    from sim import stretch_bus, test_stride
    from sim.lane_bus import frame, write_vcd
    from compiler.protocols.stride import uart_pair
    from verification import lanes

    def record(chip, driver, name, signals, view):
        rows = [(ui, p, 1) for ui, p, n, _, _ in driver.rows for _ in range(n)]
        want = [(0, 0)]*len(rows)
        i = -1
        for _, _, n, mask, value in driver.rows:
            i += n
            want[i] = mask, value
        trace = []
        for (_, p, _), v, (mask, value) in zip(rows, chip.run(rows), want):
            assert v & mask == value, (name, hex(v), hex(mask), hex(value))
            if not p & 128:
                trace.append((view(p, v), 1))
        write_vcd(OUT, name, signals, trace)

    def spi(chip, mode):
        d = test_stride.Driver()
        test_stride.spi(d, mode, random.Random(1888+mode), None)
        record(chip, d, f"spi{mode}", "SCLK MOSI MISO CS_N",
               lambda p, v: (p >> 2 & 1, p >> 1 & 1, v >> 8 & 1, p >> 3 & 1))

    def i2c(chip, address, ratio):
        d = test_stride.Driver()
        test_stride.bus(d, random.Random(address), address, ratio, 2, bad=True)
        record(chip, d, f"i2c{address}", "SCL SDA", lambda p, v: (p >> 2 & 1, (p >> 1 & 1) & int(not v & 1)))

    def uart(chip, rate):
        period = round(60e6/rate)
        chip.send(uart_pair(rate))
        chip.run([(0, 2, 6), (16, 194, 1), (0, 2, period)])
        trace = [((1, 1), period)]
        for tx, rx in ((0xa5, 0x49), (0xf0, 0x1e)):
            rows = [(65, 194, 1), (tx, 130, 1), (0, 2, 5)]+[(0, x*2, period) for x in frame(rx)]+[(0, 2, period)]
            got = chip.run(rows)
            assert [v >> 8 & 1 for v in got[3:13]] == frame(tx) and all(not v >> 24 & 1 for v in got[3:13])
            trace += [((v >> 8 & 1, p >> 1 & 1), n) for (_, p, n), v in zip(rows, got)]
        write_vcd(OUT, f"uart{rate}", "TX RX", trace)

    direct = "Variable stride"
    legacy = "Lane program"
    result = []
    for mode in range(4):
        result.append((f"spi{mode}", f"SPI target, mode {mode}", direct, "10 MHz",
                       "Three full-duplex bytes under one chip select, three clocks per half period.",
                       lambda c, mode=mode: spi(c, mode)))
    for address, ratio, rate in ((0x51, 0.5, "0.5 MHz"), (0x52, 1, "1 MHz"), (0x53, 1.25, "1.25 MHz")):
        result.append((f"i2c{address}", f"I2C target, address 0x{address:02x}", direct, rate,
                       "Wrong address refused, write accepted, bad byte refused, repeated START, read back.",
                       lambda c, a=address, r=ratio: i2c(c, a, r)))
    for rate in (250000, 400000, 1250000):
        for read in (False, True):
            result.append((f"master{rate}{int(read)}", "I2C controller, "+("read" if read else "write"), direct,
                           f"{rate/1e6:g} MHz nominal", "The partner stretches SCL. The controller waits for the real edge.",
                           lambda c, rate=rate, read=read: stretch_bus.exercise(c, OUT, read, rate, direct=True)))
    for rate in (9600, 115200, 1000000):
        result.append((f"uart{rate}", "UART, both directions", direct, f"{rate:,} baud",
                       "Transmit and receive run at the same time on two lanes.", lambda c, rate=rate: uart(c, rate)))
    text = {**{f"spi{m}": (f"SPI exchange, mode {m}", "3 lanes", "Clock lane plus two queue peers. Each reply depends on earlier command bits.") for m in range(4)},
            "controller100000": ("I2C controller, fixed clock", "100 kHz", "Address and two bytes. A missing acknowledge selects an early STOP."),
            "controller400000": ("I2C controller, fixed clock", "400 kHz", "Address and two bytes. A missing acknowledge selects an early STOP."),
            "target100000": ("I2C target 0x52, stretching", "100 kHz", "Decodes the address, stretches the acknowledge clock and queues two bytes."),
            "target400000": ("I2C target 0x52, stretching", "400 kHz", "Decodes the address, stretches the acknowledge clock and queues two bytes."),
            "concurrent": ("UART and SPI together", "4 lanes", "Lane 3 receives UART while lanes 0 to 2 exchange SPI.")}
    for key, (title, rate, note) in text.items():
        result.append(("lane_"+key, title, legacy, rate, note, key))
    return result, lanes


def capture():
    from sim.fastpins import Chip
    OUT.mkdir(parents=True, exist_ok=True)
    work, lanes = jobs()

    def one(job):
        key, title, kind, rate, note, action = job
        if callable(action):
            chip = Chip(NET)
            try:
                action(chip)
            finally:
                chip.close()
            path = OUT/(key+".vcd")
        else:
            # Lane programs must reproduce the committed captures exactly.
            folder = OUT/action
            lanes.check(action, folder, NET)
            path = folder/(action+".vcd")
        names, runs = levels(path)
        return dict(key=key, title=title, kind=kind, rate=rate, note=note, signals=names,
                    clocks=sum(t for _, t in runs), runs=runs)

    with ThreadPoolExecutor(8) as pool:
        rows = list(pool.map(one, work))
    dump("captures.json", dict(netlist_view_sha256=digest(Path(NET).read_bytes()), captures=rows), None)
    print(len(rows), "routed V2 captures", sum(r["clocks"] for r in rows), "clocks")


def check():
    data = json.loads((ROOT/"manifest.json").read_bytes())
    assert data["commit"] == COMMIT and data["precheck"] == 10 and data["flops"] == 3829
    assert all(data["jobs"][k] == "success" for k in ("gds", "gl_test", "precheck"))
    assert data["slack"]["SS"]["setup"] == 1.281 and not any(r["violations"] for r in data["slack"].values())
    for module, task in FORMAL:
        text = (ROOT/"formal"/f"{module}_{task}.txt").read_text()
        assert "DONE (PASS, rc=0)" in text and "bitwuzla" in text
        assert ("successful proof by k-induction" if task == "prove" else "reached cover statement") in text
    stride = (ROOT/"stride.txt").read_text()
    assert "SPI modes 0-3, 3 clocks per half" in stride and "I2C write/restart/read PASS 128" in stride
    review = (ROOT/"magic_review.txt").read_text()
    assert data["gds_sha256"] in review and f"markers {data['drc']['magic']}" in review and "Review list []" in review
    for name, trigger in (("conversion", 643), ("read", 627), ("write", 595)):
        rows = [(int(a), int(b, 16)) for a, b in
                (line.split(",") for line in (ROOT/(name+".csv")).read_text().split()[1:])]
        assert len(rows) == 512 and [t for t, w in rows if w & 0xf000] == [trigger] and rows[447][0] == trigger
    captures = json.loads((ROOT/"captures.json").read_bytes())["captures"]
    assert len(captures) == len({c["key"] for c in captures}) and all(c["runs"] for c in captures)
    print("docs/v2 PASS", len(captures), "captures,", len(FORMAL), "formal logs, 3 fault recordings")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--import"]:
        collect(*map(Path, sys.argv[2:4]))
    elif sys.argv[1:] == ["--capture"]:
        capture()
    check()
