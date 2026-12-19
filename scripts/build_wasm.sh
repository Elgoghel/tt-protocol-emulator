#!/usr/bin/env bash
set -eo pipefail
mkdir -p build/web
inc="$(verilator -getenv VERILATOR_ROOT)/include"
verilator --cc --prefix Vchip --top-module tt_um_transducer_top --Mdir build/obj \
    --timescale 1ns/1ps --no-timing -Wno-STMTDLY -Wno-fatal -DFUNCTIONAL -DSIM \
    src/rtl/tt_um_transducer_top.v src/tt_{lane,period_estimator,codec,subcycle_chain,live}.v test/sram_model/*.v 2>build/web/verilator.log
cat build/web/verilator.log
# Older apt Verilator sees a vector dependency in the feed-forward chain.
if grep "^%Warning" build/web/verilator.log | grep -v "^%Warning-UNOPTFLAT: src/tt_subcycle_chain.v:"; then exit 1; fi
cat > build/bridge.cpp <<'CPP'
#include "Vchip.h"
double sc_time_stamp(){return 0;}
extern "C" unsigned tick(unsigned ui,unsigned uio,unsigned reset_n) {
    static Vchip dut;
    dut.ena=1; dut.rst_n=reset_n; dut.ui_in=ui; dut.uio_in=uio;
    dut.clk=0; dut.eval(); dut.clk=1; dut.eval();
    return (unsigned(dut.uo_out)<<16)|(unsigned(dut.uio_out)<<8)|dut.uio_oe;
}
CPP
common=(-std=c++17 -O1 -Ibuild/obj -I"$inc" -I"$inc/vltstd" build/obj/*.cpp "$inc/verilated.cpp" "$inc/verilated_threads.cpp")
g++ "${common[@]}" -pthread sim/fastpins.cpp -o build/golden
# Single-threaded wasm has no CPU spin hint. Override only the runtime header.
cp -r "$inc" build/runtime
sed -i '/# *error "Missing VL_CPU_RELAX()/c\# define VL_CPU_RELAX() ((void)0)' build/runtime/verilatedos.h
em++ -Ibuild/runtime -Ibuild/runtime/vltstd -std=c++17 -O1 -Ibuild/obj build/obj/*.cpp build/runtime/verilated{,_threads}.cpp build/bridge.cpp --no-entry -sALLOW_MEMORY_GROWTH=1 -sMODULARIZE=1 \
  -sEXPORT_NAME=TTChip -sEXPORTED_FUNCTIONS='["_tick"]' -o build/web/rtl_sim.js
