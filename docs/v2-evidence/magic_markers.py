"""Check each Magic marker of the 60198ea layout against its real GDS.

    pip install klayout==0.30.14
    python3 docs/v2-evidence/magic_markers.py drc.magic.rpt tt_um_transducer_top.gds

Both files come from run 51892264762: GDS_logs holds
runs/wokwi/68-magic-drc/reports/drc.magic.rpt and tt_submission holds the GDS.
Exits nonzero if any marker is a real spacing violation. Edits nothing.
"""
from hashlib import sha256
from pathlib import Path
import re, sys
import klayout.db as db

GDS = "d8a57f22baf683222302cdd37e9ec2dbf492b2e98e402c88454b0ffb9dcd1a22"
SRAM = "RM_IHPSG13_1P_512x32_c2_bm_bist"
# Rule values from the KLayout SG13CMOS5L deck, in nm: wider than, minimum space.
RULES = {"M2.e": (195, 240), "M2.f": (5000, 600)}
report, gds = map(Path, sys.argv[1:3])
assert sha256(gds.read_bytes()).hexdigest() == GDS

rule, rows = None, []
for line in report.read_text().splitlines():
    if m := re.search(r"\((\S+)\)$", line):
        rule = m[1]
    elif line.strip().endswith("um"):
        rows.append((rule, [round(float(x[:-2])*1000) for x in line.split()]))
assert len(rows) == int(re.search(r"COUNT: (\d+)", report.read_text())[1]) == 7

layout = db.Layout()
layout.read(str(gds))
top = layout.top_cell()
metal2 = layout.layer(10, 0)
metal = db.Region(top.begin_shapes_rec(metal2)).merged()
sram, frames = db.Region(), []
for inst in top.each_inst():
    cell = layout.cell(inst.cell_index)
    if cell.name == SRAM:
        sram += db.Region(cell.begin_shapes_rec(metal2)).transformed(inst.trans)
        frames.append(inst.bbox())
sram.merge()
tile = metal - sram
assert len(frames) == 4


def gap(wire, others):
    """Smallest spacing between two sets of shapes, to 5 nm."""
    for d in range(205, 5000, 5):
        if not wire.separation_check(others, d, False, db.Region.Euclidian).is_empty():
            return d-5


widest = metal.sized(-RULES["M2.f"][0]//2).count()
print("Metal2 shapes wider than 5 um in the whole tile:", widest)
bad = widest
for rule, box in rows:
    marker = db.Region(db.Box(*box))
    assert (marker-tile).is_empty() and (marker & sram).is_empty()
    frame, = [f for f in frames if marker.sized(1000).interacting(db.Region(f)).count()]
    edge = min(abs(box[2]-frame.left), abs(box[0]-frame.right))
    wire = metal.interacting(marker)
    near = marker.sized(4000)
    to_sram = gap(wire & near, sram & near)
    to_any = gap(wire & near, (metal-wire) & near)
    tight = (metal & marker.sized(1000)).space_check(RULES["M2.e"][1]).count()
    bad += tight + (to_any < RULES["M2.e"][1])
    print(f"{rule} x {box[0]/1000:.3f} to {box[2]/1000:.3f} um: {edge/1000:.3f} um outside the SRAM frame, "
          f"nearest SRAM metal {to_sram/1000:.3f} um, nearest metal of any kind {to_any/1000:.3f} um")
print("REAL VIOLATIONS", bad)
sys.exit(bad != 0)
