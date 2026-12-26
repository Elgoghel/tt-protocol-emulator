#!/bin/bash
# Ubuntu 24.04. Installs everything the bench needs, tool versions pinned.
# Prints the two lines to source afterwards.
set -euo pipefail
cd "$(dirname "$0")"
TOOLS=${TOOLS:-$HOME/bench-tools}
OSS=2026-12-25
sudo apt-get install -y gcc-arm-none-eabi libnewlib-arm-none-eabi libstdc++-arm-none-eabi-newlib \
    cmake ninja-build g++ git curl sigrok-cli sigrok-firmware-fx2lafw nodejs npm python3-serial
mkdir -p "$TOOLS"
[ -d "$TOOLS/oss-cad-suite" ] || curl -fL "https://github.com/YosysHQ/oss-cad-suite-build/releases/download/$OSS/oss-cad-suite-linux-x64-${OSS//-/}.tgz" | tar xz -C "$TOOLS"
[ -d "$TOOLS/pico-sdk" ] || {
    git clone -q --depth 1 -b 2.1.1 https://github.com/raspberrypi/pico-sdk "$TOOLS/pico-sdk"
    git -C "$TOOLS/pico-sdk" submodule update -q --init --depth 1 lib/tinyusb
}
bash sim/fetch.sh
echo "export PICO_SDK_PATH=$TOOLS/pico-sdk"
echo "export PATH=\$PATH:$TOOLS/oss-cad-suite/bin"
