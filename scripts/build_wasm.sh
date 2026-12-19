#!/usr/bin/env bash
# Run from the repository root in a Verilator + Emscripten environment.
set -euo pipefail
command -v emcc
command -v em++
command -v verilator
: "${VERILATOR_ROOT:?Set VERILATOR_ROOT to the Verilator installation with include/verilated.cpp}"
python - <<'PY'
from pathlib import Path
import json,hashlib
for f,want in json.loads(Path('docs/FROZEN_SILICON_MANIFEST.json').read_bytes())['src_files'].items():
    assert hashlib.sha256(Path(f).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==want,f
PY
mkdir -p build
obj=$(mktemp -d build/wasm.XXXXXX)
verilator --cc --prefix Vchip --top-module tt_um_transducer_top --Mdir "$obj" \
    --timescale 1ns/1ps --no-timing -Wno-STMTDLY -DFUNCTIONAL -DSIM \
    src/rtl/tt_um_transducer_top.v src/tt_{lane,period_estimator,codec,subcycle_chain,live}.v test/sram_model/*.v
cat > "$obj/bridge.cpp" <<'CPP'
#include "Vchip.h"
static Vchip dut;
double sc_time_stamp(){return 0;}
extern "C" unsigned tick(unsigned ui,unsigned uio,unsigned reset_n) {
    dut.ena=1; dut.rst_n=reset_n; dut.ui_in=ui; dut.uio_in=uio;
    dut.clk=0; dut.eval(); dut.clk=1; dut.eval();
    return (unsigned(dut.uo_out)<<16)|(unsigned(dut.uio_out)<<8)|dut.uio_oe;
}
CPP
inc="$VERILATOR_ROOT/include"
em++ -std=c++17 -O2 -I"$obj" -I"$inc" -I"$inc/vltstd" "$obj"/*.cpp \
    "$inc/verilated.cpp" "$inc/verilated_threads.cpp" --no-entry -sALLOW_MEMORY_GROWTH=1 \
    -sMODULARIZE=1 -sEXPORT_NAME=TTChip -sEXPORTED_FUNCTIONS='["_tick"]' -o docs/arena/tt_asic.js
test -s docs/arena/tt_asic.wasm
