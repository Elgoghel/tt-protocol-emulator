"""Audit and correct only empty Metal4 power-pin gaps of the pinned SRAM.

The underlying approach is from Ken Pettit's PRISM (Apache-2.0),
https://github.com/kdp1965/ihp-um-janestreet-prism/blob/d523231afb726dc0253e1ff81a6abdf1633bf3fa/trim_sram_lef.py
This implementation requires exact pin geometry and audited file hashes.
"""
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re

CELL = "RM_IHPSG13_1P_512x32_c2_bm_bist"
# IHP-Open-PDK e73adb4045731ddec21634146d536380057f6a26
LEF = "6e483caff960deaeb97e69a205bbb811b94b4aba15d27d48658e9d5248733cfd"
GDS = "c0da50c3e63190f49776e0f5127ae241500605f2f6c9cf6000b625a0772560d1"


def bridge_gaps(text):
    """Intersect matching, split VPWR columns with the specific M4 OBS band."""
    pins = {"VDD!": set(), "VDDARRAY!": set()}
    section = layer = None
    spans, out = [], []
    for line in text.splitlines(keepends=True):
        fields = line.split()
        if fields[:1] == ["PIN"]:
            section, layer = fields[1], None
        elif fields == ["OBS"]:
            section, layer = "OBS", None
        elif fields[:1] == ["LAYER"]:
            layer = fields[1]
        elif fields[:1] == ["END"]:
            layer = None
            if len(fields) > 1 or section == "OBS":
                section = None
        elif layer == "Metal4" and fields[:1] == ["RECT"]:
            x, y, r, t = (Decimal(v)*1000 for v in fields[1:5])
            if (section, y, t) in (("VDD!", 0, 38825), ("VDDARRAY!", 45465, 191340)):
                pins[section].add((x, r))
            if section == "OBS" and (y, t) == (39085, 45205):
                cols = [(a,b) for a,b in pins["VDD!"] & pins["VDDARRAY!"]
                        if x < a < b < r and b-a == 2810]
                if len(cols) == 1:
                    a, b = cols[0]
                    spans.append((int(a), int(b)))
                    for left, right in ((x, a), (b, r)):
                        out.append(f"      RECT {left/1000:g} 39.085 {right/1000:g} 45.205 ;\n")
                    continue
        out.append(line)
    return "".join(out), spans


def corrected(lef, gds):
    data = Path(str(lef)).read_bytes()
    for raw, expected in ((data, LEF), (Path(str(gds)).read_bytes(), GDS)):
        if sha256(raw).hexdigest() != expected:
            raise ValueError("Unverified IHP SRAM revision. Repeat the GDS gap audit.")
    fixed, spans = bridge_gaps(data.decode("ascii"))
    if len(set(spans)) != 32 or len(spans) != 32:
        raise ValueError("Unexpected split VPWR column geometry")
    return fixed, spans


def lvs_json(path):
    """Accept Netgen's invalid single slash on IHP supply names only.

    Retain the actual backslash, all properties, mismatches and the raw report.
    """
    raw = Path(str(path)).read_text(encoding="utf-8")
    try:
        return json.loads(raw, parse_float=Decimal)
    except json.JSONDecodeError:
        fixed = re.sub(r'(?<!\\)\\(?=V(?:DDARRAY|DD|SS)!)', r'\\\\', raw)
        return json.loads(fixed, parse_float=Decimal)


def audit(lef, gds):
    """Check the full pin gap and side clearance against flattened GDS, in nm."""
    import klayout.db as k
    fixed, spans = corrected(lef, gds)
    layout = k.Layout()
    layout.read(str(gds))
    if layout.dbu != .001 or layout.top_cell().name != CELL:
        raise ValueError("Unexpected top cell or database unit")
    metal = k.Region(layout.top_cell().begin_shapes_rec(layout.layer(50, 0))).merged()
    for a, b in spans:
        gap = k.Region(k.Box(a, 38825, b, 45465))
        ends = k.Region(k.Box(a, 38500, b, 38825)) + k.Region(k.Box(a, 45465, b, 45800))
        sides = gap.sized(240) - k.Region(k.Box(a, 0, b, 191340))
        if not ((gap + sides) & metal).is_empty() or not (ends - metal).is_empty():
            raise ValueError(f"Unverified Metal4 bridge {a}..{b} nm")
    if bridge_gaps(fixed)[0] != fixed:
        raise ValueError("Non-idempotent LEF correction")
    print(f"{CELL}: {len(spans)} empty GDS gaps, both ends on Metal4, 240 nm side clearance")


if __name__ == "__main__":
    import sys
    audit(*sys.argv[1:])
