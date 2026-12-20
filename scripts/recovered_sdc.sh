#!/usr/bin/env bash
# Test port binding in OpenSTA on the *recovered* designs only. No hardening.
set -euo pipefail
mkdir -p build/sdc
lib=build/sdc/typ.lib
python - <<'PY'
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen
from model.ihp_liberty import BASE, file_for, LIBS
data = urlopen(BASE + file_for("TT"),timeout=40).read()
assert sha256(data).hexdigest()==LIBS['TT'][1]
Path("build/sdc/typ.lib").write_bytes(data)
PY
for verilog in docs/phase6/recovered/*.v docs/challenge2/recovered/*.v docs/judge/recovered_switch.v; do
    name=$(basename "$verilog" .v)
    prefix=""
    if [[ $verilog == docs/challenge2/* ]]; then prefix=second_; fi
    out=build/sdc/$prefix$name
    yosys -q -p "read_verilog $verilog; synth -top $name -noabc; check -assert; dfflibmap -liberty $lib; abc -liberty $lib; clean; write_verilog -noattr -noexpr $out.net"
    cat > "$out.tcl" <<EOF
read_liberty $lib
read_verilog $out.net
link_design $name
read_sdc ${verilog%.v}.sdc
if {[llength [get_clocks wire_clk]] != 1} {exit 1}
report_checks -from [get_ports symbol] -path_delay min
report_checks -from [get_ports symbol] -path_delay max
exit
EOF
    sta -no_init -exit "$out.tcl" |& tee "$out.rpt"
    if grep -Ei '(^Error|no paths|VIOLATED|not found|unknown port)' "$out.rpt"; then exit 1; fi
    test "$(grep -c 'slack (MET)' "$out.rpt")" -eq 2
done
