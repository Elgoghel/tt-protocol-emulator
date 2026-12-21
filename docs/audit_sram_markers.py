"""Reproduce the Magic DEF/LEF marker comparison in history/SIGNOFF_NOTES.md.

Use Python 3 and klayout 0.30.14. The input is the unmodified GDS_logs.zip.
This is a diagnostic. It never edits a design, rule deck or report.
"""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import klayout.db as db

BASELINE = "734f4ff71658ba72da3447c24bb0de0712e094efb43a07382aa9e839ac6046b2"
GATE1C = "cb37313bad70aef7e35d0f79a4acb5c826119dc514c221f62107ecbdac3a9300"
SLICE6B = "9d7193cbed501210201adbabf8693448aa39bdfc28713d88459a23410331f00a"
SLICE6C = "34447ca68df5bd7e284002dd81f01dbf01ee07568c1c3ab316073d42fbc9af9a"
SLICE7 = "88cfa229ee80c7946760ca6d02be546802c96bb70ce798d9f3504f66c6676202"
SLICE8 = "292651ccdbd981a3d5eddaf8e01e3b68acc28f217755c40e2cbf7e717d4ea08e"
RUN7B10 = "cca6354a07107b8249231ff4df4a57aef535a4feab79ecf9f18115770d9f98a6"
RUN7B6 = "bbf2a7db23ac8515cc3e8910ccc34a3709e1e5277b892e26cd20488d6f9c35f1"
RUN7B5 = "2edc8ce195a12547cd0008a653ca2eeb6c78d01fb9ab192836d881adcf91c9da"
RUN7B3 = "cb739b11e55c26b55190e04e365f61d0f5d7e527f25ed777e72239798125f2ae"
RUN7B1 = "63ba7880020f5b0eead1838688bcec85813871c6de501cbbc4df31bad08c68eb"
TOP = "tt_um_transducer_top"


def markers(text):
    rule = None
    rows = []
    for line in text.splitlines():
        if match := re.search(r"\(([^()]+)\)$", line):
            rule = match[1]
        if line.strip().endswith("um"):
            coords = tuple(round(float(x[:-2])*1000) for x in line.split())
            if rule not in ("M2.d", "M2.e", "M2.f", "M3.f", "M4.e") or len(coords) != 4:
                raise ValueError(f"Review new Magic marker {rule}: {line}")
            rows.append((rule, coords))
    count = int(re.search(r"\[INFO\] COUNT: (\d+)", text)[1])
    if len(rows) != count:
        raise ValueError("Magic report format or marker count changed")
    return rows


def audit(archive):
    with ZipFile(archive) as z, TemporaryDirectory() as tmp:
        report, = [f for f in z.namelist() if f.endswith("/reports/drc.magic.rpt")]
        rows = markers(z.read(report).decode())
        gds = z.read(f"runs/wokwi/final/gds/{TOP}.gds")
        digest = sha256(gds).hexdigest()
        print("GDS SHA-256", digest)
        path = Path(tmp)/"tile.gds"
        path.write_bytes(gds)
        layout = db.Layout()
        layout.read(str(path))
    if layout.dbu != .001 or layout.top_cell().name != TOP:
        raise ValueError("Unexpected top or database unit")
    if digest == SLICE8 and Counter(r for r, _ in rows) != {"M2.e": 2, "M2.f": 3, "M3.f": 11}:
        raise ValueError("Mismatched Slice 8 reports")
    if digest == RUN7B10 and Counter(r for r, _ in rows) != {"M2.e": 1, "M2.f": 2, "M3.f": 17}:
        raise ValueError("Mismatched Slice 7B build 10 reports")
    if digest == BASELINE and Counter(r for r, _ in rows) != {"M2.d": 10, "M2.f": 2, "M3.f": 9}:
        raise ValueError("Mismatched reference reports")
    if digest == GATE1C and Counter(r for r, _ in rows) != {
            "M2.d":10, "M2.e":1, "M2.f":4, "M3.f":6}:
        raise ValueError("Mismatched Gate 1C reports")
    if digest == SLICE6B and Counter(r for r, _ in rows) != {
            "M2.e":1, "M2.f":7, "M3.f":11}:
        raise ValueError("Mismatched four-bank reports")
    if digest == SLICE6C and Counter(r for r, _ in rows) != {
            "M2.e":1, "M2.f":1, "M3.f":12}:
        raise ValueError("Mismatched perimeter placement reports")
    # Fixed FS macros at x=228.16, 947.52 um. The pin sequence is from
    # the IHP 512x32 LEF, mirrored around y=195.12 um in the design.
    pins = {}
    for macro, origin in enumerate((228160, 947520)):
        for i in range(5):
            x = origin + 259640 + 11240*i
            pins[x,194860,x+260,195120] = f"sram{macro}/A_DOUT[{18+i}]"
    for metal, layer in (("M2", 10), ("M3", 30), ("M4", 50)):
        region = db.Region(layout.top_cell().begin_shapes_rec(layout.layer(layer,0))).merged()
        if region.is_empty():
            raise ValueError(f"Missing physical {metal}")
        wide = region.sized(-5000).sized(5000)
        print(metal, "merged", region.count(), "wide", wide.count())
        for rule, box in rows:
            if not rule.startswith(metal):
                continue
            probe = db.Region(db.Box(*box))
            if rule == "M2.d":
                connected = region.interacting(probe)
                uncovered = (probe-region).area()
                print(rule, box, pins.get(box), "nm2", connected.area(), "uncovered", uncovered)
                if (box not in pins or uncovered or connected.count() != 1 or
                        connected.area() < 144000):
                    raise ValueError("Review pin area")
            elif rule == "M4.e":
                local = region & probe.sized(1000)
                pairs = local.space_check(240)
                print(rule, box, "polygons", local.count(), "pairs below 240 nm", pairs.count())
                if (digest,box) != (RUN7B1,(48080,669700,48100,683745)) or (
                        local.count()!=1 or not pairs.is_empty() or (probe-region).area()):
                    raise ValueError("Review M4.e spacing")
            elif rule == "M2.e":
                run3_shapes = {
                    (48080,491920,48100,683745): 2,
                    (1262000,491920,1262020,516500): 4,
                    (1262000,216100,1262020,217280): 1,
                }
                slice8_shapes = {
                    (48080,469240,48100,474080): ["(47080,468240;47145,471805)",
                        "(47080,468240;47620,473440)", "(47080,468240;48100,474325)"],
                    (1262000,491920,1262020,496760): ["(1261335,490920;1263020,497005)"],
                }
                if not ((digest == SLICE8 and box in slice8_shapes) or
                        (digest == RUN7B3 and box in run3_shapes)) and (digest,box) not in {
                    (RUN7B10,(1262000,216100,1262020,217280)),
                    (RUN7B6,(48080,25455,48100,217280)),
                    (RUN7B5,(48080,491920,48100,493820)),
                    (RUN7B1,(48080,491920,48100,509360)),
                    (SLICE7,(48080,491920,48100,683745)),
                    (SLICE6C,(1262000,491920,1262020,497600)),
                    (GATE1C,(645020,165700,645040,194600)),
                    (SLICE6B,(645020,484360,645040,676185)),
                }:
                    raise ValueError("Review unexpected M2.e marker")
                # Stronger local check than qualifying by width and run length.
                # Include 1 um around the complete marker on all four sides.
                local = region & probe.sized(1000)
                pairs = local.space_check(240)
                print(rule, box, "polygons", local.count(), "pairs below 240 nm", pairs.count())
                print('Local M2 boxes', sorted(str(poly.bbox()) for poly in local.each()))
                expected_shapes = {GATE1C: 2, SLICE6B: 4, SLICE6C: 3, SLICE7: 3, RUN7B1: 3, RUN7B5: 3, RUN7B6: 2, RUN7B10: 2}
                if digest == RUN7B10 and ((probe-region).area() or
                        sorted(str(poly.bbox()) for poly in local.each()) != [
                            "(1261000,217415;1261065,218280)", "(1261340,215100;1262020,218280)"]):
                    raise ValueError("Unexpected M2.e geometry in Slice 7B build 10")
                if digest == SLICE8:
                    if ((probe-region).area() or
                            sorted(str(poly.bbox()) for poly in local.each()) != slice8_shapes[box]):
                        raise ValueError("Unexpected M2.e geometry in Slice 8")
                    expected = len(slice8_shapes[box])
                else:
                    expected = run3_shapes[box] if digest == RUN7B3 else expected_shapes[digest]
                if local.count() != expected or not pairs.is_empty():
                    raise ValueError("Review M2.e spacing")
            else:
                hits = wide.interacting(probe.sized(600)).count()
                print(rule, box, "wide neighbors", hits)
                if hits:
                    raise ValueError("Review wide line spacing")
    print("Reconciled", len(rows), "markers against the GDS")


if __name__ == "__main__":
    audit(sys.argv[1])
