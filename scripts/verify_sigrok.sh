#!/usr/bin/env bash
# Reproduce the Ubuntu protocol/timing audit.
set -euo pipefail
cd "$(dirname "$0")/.."
command -v sigrok-cli
python -m verification.upstream
