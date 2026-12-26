"""Deterministic SPI, I2C and UART traffic, checked by the Pico that sent it.

Also V2 itself as an SPI target, using the repository's stock program.
"""
import random

from compiler.protocols.stride import spi_target
from compiler.runtime import packet

FLASH_ID = bytes.fromhex("ef4016")
SCRATCH = 0x3FF000      # last 4 KiB sector of the W25Q32, erased by the test
PAGE = 0x7FC0           # last page of the AT24C256


def spi(b, hz, data, cs="p"):
    return bytes.fromhex(b.host.cmd(f"spi {hz} {cs} {bytes(data).hex()}"))


def i2c(b, hz, addr, write=b"", read=0):
    b.host.s.write(f"i2c {hz} {addr:x} {read} {bytes(write).hex()}".strip().encode() + b"\n")
    r = b.host.s.readline().decode().split()
    if r[0] == "nak":
        return None
    assert r[0] == "ok", r
    return bytes.fromhex(r[1]) if read else b""


def pico_spi(b, rng, rates=(1_000_000, 2_000_000, 4_000_000)):
    b.v2.xfer(packet(0))
    b.target.cmd("mode spi")
    b.target.cmd("drive 1")
    for hz in rates:
        assert spi(b, hz, [0x9F] + [0] * 4)[2:] == b"\x56\x32\x01", f"id at {hz}"
        data = bytes(rng.randrange(256) for _ in range(16))
        spi(b, hz, b"\x06")
        spi(b, hz, b"\x02\x00" + data)
        spi(b, hz, b"\x02\x00" + bytes(16))         # locked again: must not land
        got = spi(b, hz, [0x0B, 0, 0] + [0] * 16)[3:]
        assert got == data, (hz, got.hex(), data.hex())
    b.target.cmd("mode off")
    return dict(rates=rates)


def flash(b, rng, rates=(1_000_000, 4_000_000)):
    def wait():
        for _ in range(3000):
            if not spi(b, 1_000_000, [5, 0], "f")[1] & 1:
                return
        raise RuntimeError("flash stuck busy")
    b.v2.xfer(packet(0))
    b.target.cmd("mode off")
    got = spi(b, 1_000_000, [0x9F, 0, 0, 0], "f")[1:]
    if got != FLASH_ID:
        raise RuntimeError(f"flash id {got.hex()}, expected {FLASH_ID.hex()} (W25Q32JV)")
    at = SCRATCH.to_bytes(3, "big")
    data = bytes(rng.randrange(256) for _ in range(64))
    spi(b, 1_000_000, [6], "f")
    spi(b, 1_000_000, b"\x20" + at, "f")
    wait()
    spi(b, 1_000_000, [6], "f")
    spi(b, 1_000_000, b"\x02" + at + data, "f")
    wait()
    for hz in rates:
        assert spi(b, hz, b"\x03" + at + bytes(64), "f")[4:] == data, hz
    return dict(rates=rates, bytes=64)


def pico_i2c(b, rng, rates=(100_000, 400_000)):
    b.target.cmd("mode i2c")
    for hz in rates:
        data = bytes(rng.randrange(256) for _ in range(8))
        assert i2c(b, hz, 0x5A, b"\x03" + data) == b""
        assert i2c(b, hz, 0x5A, b"\x03", 8) == data, hz
        assert i2c(b, hz, 0x2B, b"\x00") is None    # nobody home
    b.target.cmd("mode off")
    return dict(rates=rates)


def eeprom(b, rng, rates=(100_000, 400_000)):
    at = PAGE.to_bytes(2, "big")
    for hz in rates:
        data = bytes(rng.randrange(256) for _ in range(32))
        assert i2c(b, hz, 0x50, at + data) == b"", "no ACK from the EEPROM"
        polls = 0
        while i2c(b, hz, 0x50) is None:             # NACKs through its write cycle
            polls += 1
            assert polls < 500
        assert i2c(b, hz, 0x50, at, 32) == data, hz
    return dict(rates=rates, bytes=32)


def uart(b, rng, rates=(9600, 115200)):
    b.target.cmd("mode uart")
    last = 0
    for baud in rates:
        b.target.cmd(f"baud {baud}")
        data = bytes(rng.randrange(256) for _ in range(12))
        got = bytes.fromhex(b.host.cmd(f"uart {baud} {data.hex()}"))
        want = bytes(x ^ y for x, y in zip(data, bytes([last]) + data))
        assert got == want, (baud, got.hex(), want.hex())
        last = data[-1]
    b.target.cmd("mode off")
    return dict(rates=rates)


def v2_spi(b, rng, count=24):
    """Lane 0 answers each byte with the one the host queued for it."""
    # MISO moves up to 4 V2 clocks after SCLK falls. Keep that inside the half.
    hz = min(2_000_000, b.v2.hz // 12)
    b.target.cmd("mode off")
    b.v2.load(spi_target(0) + packet(1))
    for _ in range(count):
        sent, reply = rng.randrange(256), rng.randrange(256)
        b.v2.xfer(packet(4, 1, bytes([reply])))
        got = spi(b, hz, [sent])[0]
        assert got == reply, (sent, reply, got)
        assert b.v2.xfer(packet(5, 1))[0] == sent
    b.v2.xfer(packet(0))
    return dict(rate=hz, bytes=count)


def check(b, seed=5):
    rng = random.Random(seed)
    out = {}
    for f in (pico_spi, flash, pico_i2c, eeprom, uart, v2_spi):
        out[f.__name__] = f(b, rng)
        b.log(f"{f.__name__}: PASS {out[f.__name__]}")
    return out
