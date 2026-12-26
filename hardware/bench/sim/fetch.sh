#!/bin/bash
# The simulator's npm package and the RP2040 boot ROM image. Not committed.
set -euo pipefail
cd "$(dirname "$0")"
(cd system && npm ci --silent)
mkdir -p build
curl -fsSL -o build/bootrom.ts https://raw.githubusercontent.com/wokwi/rp2040js/v1.4.4/demo/bootrom.ts
echo "99f8a1f813ce3aa9415884de3fb6c5b962d3c6fa0394b05413ad3c7b3c39ec62  build/bootrom.ts" | sha256sum -c
