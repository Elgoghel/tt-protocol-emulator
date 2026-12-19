"""Additional bus views and paired local transmit fields from the frozen gate model."""
from pathlib import Path
import json
from sim.fastpins import Chip
from sim.test_protocol_gauntlet_35 import live, export
from compiler.protocols.fields import ms
from verification.decoders.analyze import crc, destuff, num


def capture_pair(root):
    chip = Chip("build/routed.v")
    fields = []
    try:
        for byte in (0x22, 0x67):
            source = [0] + ms(0x215, 11) + [0]*3 + ms(1, 4) + ms(byte)
            capture = live(chip, source, False)
            decoded = destuff([x for x, _ in capture], 5)
            assert decoded[:-15] == source and crc(decoded, 15, 0x4599) == 0
            fields.append(dict(byte=byte, crc=num(decoded[-15:]), capture=capture))
    finally:
        chip.close()
    assert [f["crc"] for f in fields] == [445, 28462]
    (root/"pair.json").write_text(json.dumps(fields))
    print([(f["byte"], f["crc"]) for f in fields])


if __name__ == "__main__":
    root = Path("build/fields")
    waves = json.loads((root/"waves.json").read_bytes())
    capture_pair(root)
    # Open-drain bus levels are high only if both contributors release them.
    bus = [(int(x & 5 == 5) + 2*int(x & 10 == 10), t) for x, t in waves["I2C"]]
    export(root, "i2c_bus", bus, 2)
    export(root, "onewire_bus", [(int(x & 3 == 3), t) for x, t in waves["1-Wire"]], 1)
