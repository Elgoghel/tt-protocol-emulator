"""Protocol programs for Signal Lab, straight from the V2 compiler.

The page sends these host packets to the compiled chip unchanged. A packet byte is
stored as three hex digits: the command qualifier, then the byte on ui_in.
"""
from compiler.protocols import stride


def compiled(build):
    """Run one program builder. Return its packets and the state names per lane."""
    tables = {}
    original = stride.compact_config

    def capture(lane, table, **options):
        tables[lane] = table
        return original(lane, table, **options)

    stride.compact_config = capture
    try:
        packets = build()
    finally:
        stride.compact_config = original
    lanes = {}
    for lane, t in tables.items():
        size = lambda name: (1, 2, 4, 16)[t.blocks[name][1]]
        used = [n for n in t.blocks if any(k in t.entries for k in range(t.blocks[n][0], t.blocks[n][0]+size(n)))]
        lanes[lane] = {str(t.blocks[n][0]): str(n) for n in used}
    return packets, lanes


def text(packets):
    return "".join(f"{q}{x:02x}" for q, x in packets)


def programs():
    out = {}
    for mode in range(4):
        packets, lanes = compiled(lambda: stride.spi_target(mode))
        out[f"spi{mode}"] = dict(packets=text(packets), states=lanes)
    for rate in (9600, 115200, 1000000):
        packets, lanes = compiled(lambda: stride.uart_pair(rate))
        out[f"uart{rate}"] = dict(packets=text(packets), states=lanes)
    # The 128 I2C images differ only in the seven address rows. Ship address 0 and
    # the bytes each address bit changes, and prove that rebuilds every image.
    image = lambda a: stride.i2c_target(a, True)
    base, lanes = compiled(lambda: image(0))
    patch = [[i, bit, new[1]] for bit in range(7)
             for i, (old, new) in enumerate(zip(base, image(1 << bit))) if old != new]
    assert len({i for i, _, _ in patch}) == len(patch)
    for a in range(128):
        built = list(base)
        for i, bit, value in patch:
            if a >> bit & 1:
                built[i] = (built[i][0], value)
        assert built == image(a), a
    names = {k: "addr"+v if v.isdigit() else v for k, v in lanes[0].items()}
    out["i2c"] = dict(packets=text(base), states={0: names}, patch=patch)
    return out


if __name__ == "__main__":
    for name, p in programs().items():
        print(name, len(p["packets"])//3, "packet bytes,", {k: len(v) for k, v in p["states"].items()}, "states")
