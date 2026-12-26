#!/bin/bash
# Verilate the board and the ASIC, link the soak test and the Node addon.
# Usage: build.sh [DIV]   UART clocks per bit, 10 by default to save time.
#        CLK_DIV=2 build.sh     the 13.5 MHz board
#        NETLIST=file.v build.sh 234   also run yosys' output next to its source
set -euo pipefail
cd "$(dirname "$0")"
DIV=${1:-10}
CLK_DIV=${CLK_DIV:-1}
ROOT=$PWD/../../../..
FPGA=$ROOT/hardware/bench/fpga
OUT=$PWD/../build/system-$DIV$([ $CLK_DIV = 1 ] || echo -div$CLK_DIV)${NETLIST:+-netlist}
V2=$(printf "$ROOT/src/%s " rtl/tt_um_transducer_top.v tt_lane.v tt_codec.v tt_live.v tt_period_estimator.v)
git -C "$ROOT" diff --exit-code --stat 60198ea -- src test/sram_model
mkdir -p "$OUT"
FLAGS="--cc -O3 --timescale 1ns/1ps --no-timing -Wno-fatal -Wno-lint -Wno-style -Wno-STMTDLY -Wno-UNOPTFLAT -Wno-MULTITOP --build -j 2 -CFLAGS -fPIC -CFLAGS -O2"
verilator $FLAGS --prefix Vboard --top-module tangnano20k --pins-inout-enables \
    -GCLK_DIV=$CLK_DIV -GBAUD=$((27000000/CLK_DIV/DIV)) --Mdir "$OUT/board" "$PWD/public.vlt" "$PWD/../gowin_prims.v" \
    "$FPGA"/{sram_gw2a,uart,bridge,bench_core,tangnano20k}.v $V2 > "$OUT/board.log" 2>&1 &
verilator $FLAGS --prefix Vasic --top-module tt_um_transducer_top -DFUNCTIONAL -DSIM \
    --Mdir "$OUT/asic" "$PWD/public.vlt" "$ROOT"/test/sram_model/*.v $V2 > "$OUT/asic.log" 2>&1 &
if [ -n "${NETLIST:-}" ]; then
    # Gowin's cells from yosys, except the ones modelled in gowin_prims.v.
    sed '/^module \(SP\|IOBUF\|BUFG\|ODDR\) *(/,/^endmodule/d' \
        "$(dirname "$(command -v yosys)")/../share/yosys/gowin/cells_sim.v" > "$OUT/cells.v"
    verilator $FLAGS --prefix Vnet --top-module tangnano20k --pins-inout-enables --Mdir "$OUT/net" \
        "$OUT/cells.v" "$PWD/../gowin_prims.v" "$NETLIST" > "$OUT/net.log" 2>&1 || { tail -30 "$OUT/net.log"; exit 1; }
fi
wait %1 || { tail -30 "$OUT/board.log"; exit 1; }
wait %2 || { tail -30 "$OUT/asic.log"; exit 1; }
INC=$(verilator -getenv VERILATOR_ROOT)/include
[ -d "$INC" ] || INC=$(dirname "$(dirname "$(command -v verilator)")")/share/verilator/include
NODE=$(dirname "$(dirname "$(readlink -f "$(command -v node)")")")/include/node
C="g++ -std=c++17 -O2 -fPIC -DDIV=$DIV ${NETLIST:+-DNETLIST -I$OUT/net} -I$OUT/board -I$OUT/asic -I$INC -I$INC/vltstd -I$PWD"
LIBS="${NETLIST:+$OUT/net/libVnet.a} $OUT/board/libVboard.a $OUT/asic/libVasic.a $OUT/board/libverilated.a -lpthread"
$C lockstep.cpp -o "$OUT/lockstep" $LIBS
[ ! -f addon.cpp ] || $C -shared -I"$NODE" addon.cpp -o "$OUT/pair.node" $LIBS
