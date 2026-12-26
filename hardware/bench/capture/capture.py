#!/usr/bin/env python3
"""Record bench traffic with an fx2lafw analyzer and decode it with sigrok.

    python3 capture.py spi flash i2c eeprom uart mystery
    python3 capture.py clone fault --report ../runs/<run>/report.json
    python3 capture.py uart --sim          simulated wires, same decoders

Each run folder gets <profile>.sr, .vcd and .txt plus SHA256SUMS. A profile
fails unless the bytes sigrok decoded equal the bytes the Pico sent and got.
"""
import json
import re
import shlex
import socket
import subprocess
import sys
import time
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "host"))
import run_bench  # noqa: E402
from bench import Bench  # noqa: E402
from buses import i2c, spi  # noqa: E402
from compiler.runtime import packet  # noqa: E402
from tables import clone_table, program  # noqa: E402

WIRING = json.loads((HERE.parent / "wiring.json").read_text())
CHANNEL = {n["net"]: n["la"] for n in WIRING["nets"] if "la" in n}
BUS = "spi:clk=SCLK:mosi=MOSI:miso=MISO:cs=CS_N"
BITS = BUS + ":cpha=1:wordsize=1"       # the mystery bus answers during SCLK high
SPI = "spi=mosi-data:miso-data"
RATE = 24_000_000


def words_of(b, seed):
    import random
    rng = random.Random(seed)
    return [format(rng.getrandbits(40), "040b") for _ in range(16)]


def mystery(b, _):
    b.device(True)
    words = words_of(b, 11)
    return "".join(words), "".join(b.ask(words))


def clone(b, m):
    b.device(False)
    b.v2.load(program(clone_table(m), False) + packet(1))
    words = words_of(b, 11)
    got = b.ask(words)
    b.v2.xfer(packet(0))
    return "".join(words), "".join(got)


def fault(b, m):
    """Eight one-clock faults, so the picture does not depend on one sample."""
    b.device(True)
    b.shadow(m, record=200)
    b.v2.xfer(packet(0))
    word, sent, got = words_of(b, 12)[0], "", ""
    for k in range(8):
        r = b.fault(m, word, 6 + 4 * k, wait=4 + k, full=False)
        assert r and r["width"] == 1, r
        sent += word[:7 + 4 * k]
        got += r["reply"]
    return sent, got


def spi_pico(b, _):
    b.v2.xfer(packet(0))
    b.target.cmd("mode spi")
    b.target.cmd("drive 1")
    out = [(hz, bytes.fromhex(x)) for hz in (1_000_000, 2_000_000, 4_000_000)
           for x in ("9f00000000", "06", "0203a55a", "0b0300000000")]
    got = b"".join(spi(b, hz, x) for hz, x in out)
    b.target.cmd("mode off")
    return b"".join(x for _, x in out), got


def flash(b, _):
    b.v2.xfer(packet(0))
    b.target.cmd("mode off")
    out = [(hz, bytes.fromhex(x)) for hz in (1_000_000, 4_000_000)
           for x in ("9f000000", "0500", "033ff00000000000000000")]
    got = b"".join(spi(b, hz, x, "f") for hz, x in out)
    return b"".join(x for _, x in out), got


def i2c_pico(b, _):
    b.target.cmd("mode i2c")
    sent = got = b""
    for hz in (100_000, 400_000):
        data = bytes([3, 0xC0, hz // 10000, 0x5A])
        assert i2c(b, hz, 0x5A, data) == b""
        got += i2c(b, hz, 0x5A, b"\x03", 3)
        sent += data + b"\x03"
    b.target.cmd("mode off")
    return sent, got


def eeprom(b, _):
    """Reads only. Page writes are in host/buses.py."""
    sent = got = b""
    for hz in (100_000, 400_000):
        got += i2c(b, hz, 0x50, b"\x7f\xc0", 8)
        sent += b"\x7f\xc0"
    return sent, got


def uart(b, _):
    b.target.cmd("mode uart")
    b.target.cmd("baud 115200")
    data = b"V2 60198ea\r\n"
    b.host.cmd(f"uart 115200 {data.hex()}")
    b.target.cmd("mode off")
    return data, b""


# traffic, decoder stack, text output, classes that carry (sent, received), ms
PROFILES = {
    "mystery": (mystery, BITS, "spi=mosi-data:miso-data", ("mosi-data", "miso-data"), 1000),
    "clone": (clone, BITS, "spi=mosi-data:miso-data", ("mosi-data", "miso-data"), 3000),
    "fault": (fault, BITS, "spi=mosi-data:miso-data", ("mosi-data", "miso-data"), 5000),
    "spi": (spi_pico, BUS, "spi=mosi-transfer:miso-transfer", ("mosi-data", "miso-data"), 1000),
    # FLASH_CS_N has no channel. The host mirrors it on UART_TX.
    "flash": (flash, BUS.replace("CS_N", "UART_TX") + ",spiflash:chip=winbond_w25q80dv",
              "spi=mosi-transfer:miso-transfer,spiflash", ("mosi-data", "miso-data"), 1000),
    "i2c": (i2c_pico, "i2c:scl=SCL:sda=SDA", "i2c", ("data-write", "data-read"), 1000),
    "eeprom": (eeprom, "i2c:scl=SCL:sda=SDA,eeprom24xx:chip=onsemi_cat24c256",
               "i2c,eeprom24xx", ("data-write", "data-read"), 1000),
    "uart": (uart, "uart:rx=UART_TX:baudrate=115200", "uart=rx-data", ("rx-data", None), 1000),
}


def sigrok(*args):
    p = subprocess.run(["sigrok-cli", *args], capture_output=True, text=True)
    if p.returncode or "error" in p.stderr.lower():
        raise RuntimeError(f"sigrok-cli {shlex.join(args)}: {p.stderr.strip()}")
    return p.stdout


class Analyzer:
    """fx2lafw, 24 MS/s, 8 channels."""
    NAMES = ",".join(f"D{c}={n}" for n, c in CHANNEL.items())

    def __init__(self):
        found = sigrok("--driver=fx2lafw", "--scan")      # also uploads the firmware
        if "fx2lafw" not in found:
            raise SystemExit("no fx2lafw analyzer. Plug it in, or try: sigrok-cli --scan")
        time.sleep(1)

    def record(self, path, ms, traffic):
        p = subprocess.Popen(["sigrok-cli", "--driver=fx2lafw", "--config", f"samplerate={RATE // 10**6}M",
                              "--channels", self.NAMES, "--time", str(ms), "-o", str(path)])
        time.sleep(0.4)
        r = traffic()
        if p.poll() is not None:
            raise RuntimeError("capture ended before the traffic did: raise the time, or it lost USB samples")
        if p.wait():
            raise RuntimeError("sigrok-cli failed")
        got, want = len(samples(path)), RATE * ms // 1000
        if got < want * 0.99:
            raise RuntimeError(f"analyzer dropped out after {got} of {want} samples. Use a direct USB 2.0 port.")
        return r


class Simulated:
    """The simulator samples its own wires the same way."""
    NAMES = ",".join(f"{c}={n}" for n, c in CHANNEL.items())

    def __init__(self, port):
        self.f = socket.create_connection(("127.0.0.1", port)).makefile("rw")

    def cmd(self, line):
        self.f.write(line + "\n")
        self.f.flush()
        assert (r := self.f.readline()).startswith("ok"), r

    def record(self, path, ms, traffic):
        self.cmd("arm")
        r = traffic()
        raw = path.with_suffix(".raw")
        self.cmd(f"save {raw}")
        sigrok("-I", f"binary:numchannels=8:samplerate={RATE}", "-i", str(raw),
               "-C", self.NAMES, "-o", str(path))
        raw.unlink()
        return r


def samples(path):
    with zipfile.ZipFile(path) as z:
        names = sorted((n for n in z.namelist() if n.startswith("logic-1")), key=lambda n: int(n.split("-")[-1]))
        return b"".join(map(z.read, names))


def pin(data, net):
    bit = 1 << CHANNEL[net]
    return data.translate(bytes(int(bool(v & bit)) for v in range(256)))


def faults_seen(path):
    """(time of each TRIG rise, samples the wrong MISO level lasted before it)."""
    data = samples(path)
    trig, miso, out = pin(data, "TRIG"), pin(data, "MISO"), []
    for hit in re.finditer(b"\x00\x01", trig):
        at = hit.start() + 1
        near = miso[at - 12:at + 1]
        out.append((at / RATE, min(near.count(0), near.count(1))))
    return out


def decode(path, stack, show):
    return sigrok("-i", str(path), "-P", stack, "-A", show, "--protocol-decoder-samplenum")


def stream(path, stack, cls, bits):
    text = decode(path, stack, f"{stack.split(':')[0]}={cls}")
    values = re.findall(r"^\S+ \S+ (?:Data (?:read|write): )?([0-9A-F]+)$", text, re.M)
    return "".join(v[-1] for v in values) if bits else bytes(int(v, 16) for v in values)


def run(name, probe, b, m, folder, say):
    traffic, stack, show, (sent_cls, got_cls), ms = PROFILES[name]
    path = folder / f"{name}.sr"
    sent, got = probe.record(path, ms, lambda: traffic(b, m))
    sigrok("-i", str(path), "-O", "vcd", "-o", str(path.with_suffix(".vcd")))
    bits = isinstance(sent, str)
    for what, cls, want in (("sent", sent_cls, sent), ("received", got_cls, got)):
        if cls and (seen := stream(path, stack.split(',')[0], cls, bits)) != want:
            raise RuntimeError(f"{name}: sigrok decoded different {what} data\n  wire {seen}\n  pico {want}")
    text = f"# sigrok-cli -i {name}.sr -P {stack} -A {show}\n" + decode(path, stack, show)
    note = f"{len(sent)} {'bits' if bits else 'bytes'} match"
    if name == "fault":
        seen = faults_seen(path)
        assert len(seen) == 8, f"TRIG rose {len(seen)} times, expected 8"
        text += "".join(f"# TRIG rises at {t * 1e6:.2f} us, wrong level lasted {n} analyzer samples\n" for t, n in seen)
        note += f", 8 of 8 fault pin edges, glitch itself sampled in {sum(n > 0 for _, n in seen)} of 8"
    path.with_suffix(".txt").write_text(text)
    say(f"{name}: PASS, {note}")


def main():
    ap = run_bench.options()
    ap.add_argument("profiles", nargs="+", choices=PROFILES)
    ap.add_argument("--report", type=Path, help="report.json of a run_bench run, for clone and fault")
    args = ap.parse_args()
    if {"clone", "fault"} & set(args.profiles) and not args.report:
        ap.error("clone and fault need --report from a run_bench run")
    m = None
    if args.report:
        rows = json.loads(args.report.read_text())["mystery"]["machine"]
        m = tuple(tuple(map(tuple, row)) for row in rows)
    folder = (args.out / time.strftime("%Y%m%d-%H%M%S-capture")).resolve()
    folder.mkdir(parents=True)
    log = []

    def say(*x):
        print(*x, flush=True)
        log.append(" ".join(map(str, x)))
    sim, fpga, target, host = run_bench.connect(args)
    try:
        say(f"V2 60198ea at {fpga.hz / 1e6} MHz, {'SIMULATED WIRES' if sim else 'hardware, fx2lafw at 24 MS/s'}")
        b = Bench(fpga, target, host, args.rate, say)
        probe = Simulated(args.sim_port + 3) if sim else Analyzer()
        for name in args.profiles:
            run(name, probe, b, m, folder, say)
    finally:
        if sim:
            sim.kill()
    (folder / "log.txt").write_text("\n".join(log) + "\n")
    run_bench.seal(folder)
    print(f"PASS. Artifacts in {folder}")


if __name__ == "__main__":
    main()
