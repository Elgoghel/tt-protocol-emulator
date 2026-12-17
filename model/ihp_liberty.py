"""Extract exact NLDM grid points for the 1.2 V SG13CMOS5L cell family."""
from pathlib import Path
import hashlib
import re
import json
from urllib.request import urlopen

REV = "e73adb4045731ddec21634146d536380057f6a26"
BASE = (f"https://raw.githubusercontent.com/IHP-GmbH/IHP-Open-PDK/{REV}/"
        "ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/lib/")
LIBS = {
    "FF": ("fast_1p32V_m40C", "af12d75a72d19648fa690027d29843fbae550aa91f4e40dd3339c7116d6e425d"),
    "TT": ("typ_1p20V_25C", "34163f3e7de9f854afac57332ba06f1739b78e7ac35660a8a5ddd39c570124ad"),
    "SS": ("slow_1p08V_125C", "3ee222c580ba33acb2131ac2bf224ff8ee9700751835b73aaec72b670bb31d3c"),
}
TABLE = Path(__file__).with_name("sg13cmos5l_timing.json")


def file_for(corner):
    return "sg13cmos5l_stdcell_"+LIBS[corner][0]+".lib"


def required(pattern, text):
    match = re.search(pattern, text, flags=re.S)
    if not match:
        raise ValueError("Missing Liberty field: "+pattern)
    return match.group(1)


def decode_grid(chunk):
    table = {}
    for arc in ("cell_rise","cell_fall","rise_transition","fall_transition"):
        body = required(r"\b"+arc+r"\s*\(TIMING_DELAY_7x7ds1\)\s*\{([^}]+)\}",chunk)
        def grid(axis):
            return [float(t) for t in required(axis+r'\s*\("([^"]+)"',body).split(",")]
        xs, ys = grid("index_1"), grid("index_2")
        rows = re.findall(r'"([\d.+eE, -]+)"',body.split("values",1)[1])
        vals = [[float(x) for x in row.split(",")] for row in rows]
        if len(xs)!=len(vals) or any(len(row)!=len(ys) for row in vals):
            raise ValueError("bad timing grid")
        for load in ys[:2]:
            key = f"{load*1000:g}fF"
            table.setdefault(key,{})[arc] = round(1000*vals[xs.index(.0966)][ys.index(load)],8)
    return table


def extract(corner, data):
    digest = hashlib.sha256(data).hexdigest()
    if digest != LIBS[corner][1]:
        raise ValueError("Liberty SHA-256 mismatch: "+corner)
    lib = data.decode("utf-8")
    for fragment in ('time_unit : "1ns"', 'capacitive_load_unit (1,pf)',
                     'variable_1 : input_net_transition;', 'variable_2 : total_output_net_capacitance;'):
        if fragment not in lib:
            raise ValueError(fragment)
    cells = {}
    nand = {}
    for chunk in lib.split("\n  cell (sg13cmos5l_")[1:]:
        name = chunk.split(")",1)[0]
        if name=="nand2_1":
            # Each input has a separate timing table. Reuse
            # the same slew/load decoder independently on A and B below.
            for pin in ('A','B'):
                pin_chunk=chunk.split(f'related_pin : "{pin}";',1)[1].split('related_pin',1)[0]
                nand[pin]=decode_grid(pin_chunk)
        if not re.fullmatch(r"(?:buf|inv)_\d+|dlygate\w+",name):
            continue
        cells[name]=decode_grid(chunk)
    if len(cells)!=13:
        raise ValueError(f"{len(cells)} cells")
    assert set(nand)=={'A','B'}
    return dict(nand2_1_ps=nand,url=BASE+file_for(corner),sha256=digest,
                voltage_V=float(required(r"nom_voltage\s*:\s*([^;]+)",lib)),
                temperature_C=float(required(r"nom_temperature\s*:\s*([^;]+)",lib)),
                input_transition_ps=96.6,cells_ps=cells)


def refresh(folder):
    results = {}
    folder.mkdir(parents=True,exist_ok=True)
    for k in LIBS:
        p = folder/file_for(k)
        if not p.exists():
            with urlopen(BASE+p.name,timeout=60) as response:
                data=response.read()
            results[k]=extract(k,data)
            p.write_bytes(data)
        else:
            results[k]=extract(k,p.read_bytes())
    TABLE.write_bytes((json.dumps(results,indent=2)+"\n").encode())
    return results


def load():
    return json.loads(TABLE.read_bytes())


if __name__=="__main__":
    import sys
    records = refresh(Path(sys.argv[1]) if len(sys.argv)>1 else TABLE.parents[1]/"build"/"liberty")
    print("96.6 ps input slew; rise / fall in ps at first two loads, FF TT SS")
    for cell in records["TT"]["cells_ps"]:
        for key in records["TT"]["cells_ps"][cell]:
            print(cell,key,*[(v["cells_ps"][cell][key]["cell_rise"],
                              v["cells_ps"][cell][key]["cell_fall"]) for v in records.values()])
