#!/bin/bash
# The whole bench without hardware. Exits 0 only if every stage passes.
#   dryrun.sh            about 10 minutes, bitstream not included
#   GATES=1 dryrun.sh    also synthesize and run the gates, about 10 more
# The gates use a 2.7 Mbaud UART so that a run holds many programs.
# Needs PICO_SDK_PATH, the OSS CAD Suite on PATH, sigrok-cli and sim/fetch.sh.
set -euo pipefail
cd "$(dirname "$0")/.."
OUT=$PWD/sim/build/dryrun
UF2=$PWD/sim/build/pico
PY=${PYTHON:-python3}
mkdir -p "$OUT"
stage() { echo "== $*"; }
all() {  # wait for every background job, fail if one failed
    local bad=0
    for p in "$@"; do wait "$p" || bad=1; done
    [ $bad = 0 ]
}

stage wiring
$PY tools/wiring.py --check

stage "firmware and models"
cmake -S pico -B "$UF2" -G Ninja > "$OUT/cmake.log" 2>&1 || { tail -20 "$OUT/cmake.log"; exit 1; }
ninja -C "$UF2" > "$OUT/ninja.log" || { tail -20 "$OUT/ninja.log"; exit 1; }
bash sim/system/build.sh 10
CLK_DIV=2 bash sim/system/build.sh 10

stage "block RAM shim, formal"
bash sim/shim.sh

stage "lockstep, FPGA top against ASIC RTL"
pids=()
for seed in 1 2 3; do sim/build/system-10/lockstep 6000000 $seed & pids+=($!); done
sim/build/system-10-div2/lockstep 6000000 4 & pids+=($!)
all "${pids[@]}"
if [ -n "${GATES:-}" ]; then
    stage "synthesized gates against their source and the ASIC RTL"
    make -s -C fpga BAUD=2700000 netlist > "$OUT/netlist.log" 2>&1 || { tail "$OUT/netlist.log"; exit 1; }
    NETLIST=$PWD/fpga/build/tangnano20k-div1-2700000.netlist.v bash sim/system/build.sh 10
    pids=()
    for seed in 1 2 3 4; do sim/build/system-10-netlist/lockstep 1500000 $seed & pids+=($!); done
    all "${pids[@]}"
fi

stage "both Picos, V2, EEPROM and flash on one set of wires, three clock settings"
bench() {  # port host-ppm target-ppm fpga-phase clock-divider
    local d=$OUT/run-$1
    $PY host/run_bench.py --sim --sim-port $1 --out "$d" --words 100 \
        --sim-args "--uf2 $UF2 --host-ppm=$2 --target-ppm=$3 --phase $4 --clk-div $5" > "$d.log" 2>&1 || { tail -20 "$d.log"; return 1; }
    sed "s|^|[$2 ppm, $3 ppm, $4 ns, 27/$5 MHz] |" "$d.log"
    $PY sim/truth.py "$(ls -d "$d"/*/ | tail -1)report.json"
}
bench 7000 30 -20 0 1 & a=$!
bench 7010 -100 100 9 1 & b=$!
bench 7020 100 -100 23 2 & c=$!
all $a $b $c

stage "sigrok reads the simulated wires"
run=$(ls -d "$OUT"/run-7000/*/ | tail -1)
yosys -q -p "read_verilog $run/learned_device.v; synth -top learned_device; check -assert"
cap() {
    local port=$1; shift
    $PY capture/capture.py "$@" --report "$run/report.json" --sim --sim-port $port --out "$OUT/capture" --sim-args "--uf2 $UF2" \
        > "$OUT/cap-$port.log" 2>&1 || { tail -20 "$OUT/cap-$port.log"; return 1; }
    cat "$OUT/cap-$port.log"
}
cap 7030 fault & a=$!
sleep 2     # run folders are named by the second
cap 7040 spi flash i2c eeprom uart mystery clone & b=$!
all $a $b
echo "DRY RUN PASS"
