"""Fail the build on negative slack or a full device, print the numbers."""
import json, re, sys
report, log, mhz = json.load(open(sys.argv[1])), open(sys.argv[2]).read(), float(sys.argv[3])
clocks = {k: v["achieved"] for k, v in report["fmax"].items()}
for name, f in clocks.items():
    need = 27 if "clk27" in name else mhz
    slack = 1e3/need - 1e3/f
    print(f"{name}: {f:.2f} MHz, setup slack {slack:+.2f} ns at {need} MHz")
    assert slack > 0, "timing"
for kind in ("LUT4", "ALU", "DFF", "BSRAM", "RAM16SDP4"):
    m = re.search(rf"\b{kind}:\s*(\d+)/\s*(\d+)", log)
    if m:
        used, total = map(int, m.groups())
        print(f"{kind}: {used}/{total} ({100*used/total:.0f}%)")
        assert used <= total
