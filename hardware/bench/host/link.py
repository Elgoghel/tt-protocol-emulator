"""The three serial links: V2 through the FPGA bridge, and the two Picos."""
import time

import serial
from serial.tools import list_ports

COMMIT = bytes.fromhex("060198ea")


def crc8(data):
    c = 0
    for x in data:
        c ^= x
        for _ in range(8):
            c = (c << 1 ^ 7) & 255 if c & 128 else c << 1
    return c


class Fpga:
    """Frames of fpga/bridge.v. Packets are compiler/runtime.py (flag, byte) pairs."""

    def __init__(self, port, baud=115200):
        self.s = serial.serial_for_url(port, baud, timeout=2)
        self.s.reset_input_buffer()
        r = self.frame(1)
        if r[:2] != b"V2" or r[3:7] != COMMIT:
            raise RuntimeError(f"not the frozen V2 bitstream: {r.hex()}")
        self.hz = int.from_bytes(r[7:9], "little") * 1000

    def frame(self, op, body=b""):
        msg = bytes([op, len(body)]) + body
        self.s.write(b"\xa5" + msg + bytes([crc8(msg)]))
        head = self.s.read(3)
        if len(head) != 3 or head[0] != 0x5A:
            raise RuntimeError(f"no reply from the bridge: {head.hex()}")
        rest = self.s.read(head[2] + 1)
        if len(rest) != head[2] + 1 or crc8(head[1:] + rest[:-1]) != rest[-1]:
            raise RuntimeError("corrupt reply from the bridge")
        if head[1] != op:
            raise RuntimeError(f"bridge refused op {op}: reason {rest[0]}")
        return rest[:-1]

    def _frames(self, op, pairs):
        # Split on a command boundary, so no packet straddles two frames.
        i = 0
        while i < len(pairs):
            j = min(i + 127, len(pairs))
            while j < len(pairs) and not pairs[j][0]:
                j -= 1
            yield self.frame(op, bytes(x for p in pairs[i:j] for x in p))
            i = j

    def load(self, pairs):
        n = sum(r[0] for r in self._frames(3, pairs))
        assert n == len(pairs)

    def xfer(self, pairs):
        """V2's output byte after each pair."""
        return b"".join(self._frames(2, pairs))

    def reset(self):
        self.frame(5)

    def pins(self):
        r = self.frame(4)
        return dict(uio_in=r[0], uio_out=r[1], uio_oe=r[2], uo_out=r[3],
                    run=r[4] & 1, fault=r[4] >> 1 & 1)


class Pico:
    def __init__(self, port, want):
        self.s = serial.serial_for_url(port, 115200, timeout=20)
        self.s.reset_input_buffer()
        got = self.cmd("id")
        if not got.startswith(want):
            raise RuntimeError(f"{port} is {got!r}, expected {want}")

    def cmd(self, line):
        self.s.write(line.encode() + b"\n")
        r = self.s.readline().decode()
        if not r.startswith("ok") or r[-1] != "\n":
            raise RuntimeError(f"{line[:60]!r} -> {r!r}")
        return r[3:].strip()


def find():
    """Identify every port by asking it. Returns (fpga, target, host) names."""
    found = {}
    for p in list_ports.comports():
        if p.vid not in (0x2E8A, 0x0403):     # Pico, and the FTDI id the Tang debugger uses
            continue
        try:
            s = serial.Serial(p.device, 115200, timeout=0.3, write_timeout=0.3)
        except (serial.SerialException, OSError):   # in use, or not ours to open
            continue
        with s:
            if p.vid == 0x2E8A:
                s.write(b"\nid\n")
                time.sleep(0.1)
                text = s.read(200).decode(errors="replace")
                for kind in ("target", "host"):
                    if f"pico_{kind}" in text:
                        found[kind] = p.device
            else:
                s.write(b"\xa5\x01\x00" + bytes([crc8(b"\x01\x00")]))
                if s.read(5)[3:5] == b"V2":
                    found["fpga"] = p.device
    missing = {"fpga", "target", "host"} - set(found)
    if missing:
        raise SystemExit(f"not found: {', '.join(sorted(missing))}. Name ports with --fpga, --target, --host.")
    return found["fpga"], found["target"], found["host"]
