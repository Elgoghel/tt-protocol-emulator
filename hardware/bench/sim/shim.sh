#!/bin/bash
# Prove the block RAM shim against the IHP model, then check that two broken
# shims are caught by the same proof.
set -euo pipefail
cd "$(dirname "$0")"
root=$PWD/../../..
run() {  # directory, sed edit of the shim, sby task
    rm -rf "$1"; mkdir -p "$1"
    cp gowin_prims.v shim_miter.v shim.sby "$1"
    sed "$2" ../fpga/sram_gw2a.v > "$1/sram_gw2a.v"
    sed 's/^assign A_DOUT=.*/&\n(* anyconst *) wire [P_ADDR_WIDTH-1:0] probe_a;\nwire [P_DATA_WIDTH-1:0] probe = memory[probe_a];/' \
        "$root/test/sram_model/RM_IHPSG13_1P_core_behavioral_bm_bist.v" > "$1/ihp_probed.v"
    (cd "$1" && sby -f shim.sby $3 > run.log 2>&1)
}
run build/shim '' '' || { tail build/shim/run.log; exit 1; }
grep -h 'DONE' build/shim/run.log
# DOUT must hold on MEN without REN. The address must reach the array intact.
for edit in 's/A_MEN && (A_WEN || A_REN)/A_MEN/' "s/1'b0,A_ADDR,2'b00/1'b0,A_ADDR[7:0],A_ADDR[8],2'b01/"; do
    if run build/shim_broken "$edit" prove; then echo "broken shim passed: $edit"; exit 1; fi
    grep -q 'DONE (FAIL' build/shim_broken/run.log || { tail build/shim_broken/run.log; exit 1; }
    echo "caught: $edit"
done
