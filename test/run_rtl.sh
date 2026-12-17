#!/usr/bin/env bash
# Compile and run the Slice 2 RTL testbenches with Icarus Verilog.
# OSS_CAD_SUITE points at the extracted oss-cad-suite directory.
set -euo pipefail

cd "$(dirname "$0")/.."

OSS="${OSS_CAD_SUITE:-$HOME/tools/oss-cad-suite}"
if [ -d "$OSS/bin" ]; then
    export PATH="$OSS/bin:$OSS/lib:$OSS/py3bin:$PATH"
fi

command -v iverilog >/dev/null 2>&1 || {
    echo "iverilog not found. Set OSS_CAD_SUITE to the extracted oss-cad-suite." >&2
    exit 127
}
if command -v vvp.exe >/dev/null 2>&1; then
    VVP=vvp.exe
elif command -v vvp >/dev/null 2>&1; then
    VVP=vvp
else
    echo "vvp not found. Set OSS_CAD_SUITE to the extracted oss-cad-suite." >&2
    exit 127
fi

mkdir -p build

# UART loopback, independent wire decode, and one injected bad stop.
iverilog -g2012 -Wall \
    -o build/tb_slice2.vvp \
    test/slice2/project.v test/slice2/tt_lane.v test/slice2/table_rom.v test/tb_slice2.v

# Full-duplex SPI Mode 0, two cross-wired lanes.
iverilog -g2012 -Wall \
    -o build/tb_spi.vvp \
    test/slice2/tt_lane.v test/slice2/table_rom.v test/tb_spi.v

# Open-drain with ACK and without ACK on one shared bus.
iverilog -g2012 -Wall \
    -o build/tb_open_drain.vvp \
    test/slice2/tt_lane.v test/slice2/table_rom.v test/tb_open_drain.v

"$VVP" build/tb_slice2.vvp
"$VVP" build/tb_spi.vvp
"$VVP" build/tb_open_drain.vvp

echo "ALL RTL SIMULATIONS PASSED"
