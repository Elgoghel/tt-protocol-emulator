"""Build Signal Lab from the V2 evidence. One self-contained file, no network.

    python -m verification.frozen_arena

Inputs are verification/arena, verification/wasm and docs/v2. The page embeds the
WASM that GitHub built from 60198ea in the source run named by the manifest.
"""
from base64 import b64encode
from hashlib import sha256
from pathlib import Path
import json, random

HERE = Path(__file__).parent
EVIDENCE = Path("docs/v2")
WASM = "872c83dafd19dbc732297380fa3acf445b1a22ab6a654346c13031ae9659351b"


def payload():
    from verification.lab_programs import programs
    from verification.v2_lab import FORMAL, check
    check()
    v2 = json.loads((EVIDENCE/"manifest.json").read_bytes())
    parity = json.loads((HERE/"wasm/parity.json").read_bytes())
    wasm = (HERE/"wasm/rtl_sim.wasm").read_bytes()
    assert sha256(wasm).hexdigest() == WASM
    assert parity["mismatches"] == 0 and parity["cycles"] == 42061
    captures = json.loads((EVIDENCE/"captures.json").read_bytes())["captures"]
    keys = {c["key"] for c in captures}
    assert {f"spi{m}" for m in range(4)} <= keys
    text = lambda name: (EVIDENCE/name).read_text(encoding="utf8")
    trace = lambda name: [[int(a), int(b, 16)] for a, b in (r.split(",") for r in text(name).split()[1:])]
    # The same words the routed regression uses. They do not depend on the device.
    rng = random.Random(207)
    assert v2["precheck"] == 10 and v2["jobs"]["gl_test"] == "success" and len(FORMAL) == 12
    tiles = [["60 MHz", f"+{v2['slack']['SS']['setup']:.3f} ns slack, slowest corner"],
             ["4× Stock SRAM", "0 LEF Edits"],
             [f"{v2['precheck']}/10 Precheck", "Tiny Tapeout rules, hosted"],
             ["Gate-level PASS", "hosted run on GitHub"],
             [f"{len(FORMAL)}/12 Formal", "Bitwuzla, prove and cover"],
             [f"{v2['flops']:,}-FF SAT", "routed netlist equals RTL"],
             ["128/128 I²C", "target addresses, routed simulation"],
             ["10 MHz SPI", "modes 0 to 3, routed simulation"]]
    return dict(v2=v2, programs=programs(), wasm=dict(sha256=WASM, parity=parity), tiles=tiles, captures=captures,
                random=[format(rng.getrandbits(27), "027b") for _ in range(96)],
                recorder={k: trace(k+".csv") for k in ("conversion", "read", "write")},
                proofs={f"{m} {t}": text(f"formal/{m}_{t}.txt") for m, t in FORMAL},
                files={f: text(f) for f in ("recovered_switch.v", "recovered_switch.sdc", "recovered_switch.json")}), wasm


def generate(output=Path("docs/arena/index.html")):
    data, wasm = payload()
    read = lambda path: (HERE/path).read_text(encoding="utf8").strip()
    parts = {"__ENGINE__": read("arena/learner.js")+"\n"+read("arena/driver.js")+"\n"+read("arena/protocol.js"),
             "__GLUE__": read("wasm/rtl_sim.js"), "__UI__": read("arena/ui.js"),
             "__WASM64__": b64encode(wasm).decode(),
             "__DATA__": json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")}
    page = read("arena/template.html")+"\n"
    for token, value in parts.items():
        assert page.count(token) == 1, token
        page = page.replace(token, value)
    output.write_bytes(page.encode())
    print(output, len(page.encode()), "bytes,", len(data["captures"]), "routed captures")


if __name__ == "__main__":
    generate()
