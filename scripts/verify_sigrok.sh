#!/usr/bin/env bash
# Decoder annotations go to separate files. Review timing and content before claiming a pass.
set -euo pipefail
cd "$(dirname "$0")/.."
command -v sigrok-cli
mkdir -p build/sigrok
decode() {
    local capture=$1 spec=$2 name=${2%%:*}
    if sigrok-cli --show -P "$name" >/dev/null 2>&1; then
        sigrok-cli -i "docs/waves/$capture.vcd" -I vcd -P "$spec" -A "$name" > "build/sigrok/$capture.txt"
        printf '%s annotations %s\n' "$capture" "$(wc -l < "build/sigrok/$capture.txt")"
    else
        echo "Missing decoder $name"
    fi
}
decode uart_8n1 uart:rx=L0:baudrate=1000000
decode uart_8e1 uart:rx=L0:baudrate=1000000:parity=even
decode uart_8o1 uart:rx=L0:baudrate=1000000:parity=odd
decode spi_0 spi:mosi=L0:clk=L1:miso=L2:cs=L3
decode spi_1 spi:mosi=L0:clk=L1:cs=L2:cpha=1
decode spi_2 spi:mosi=L0:clk=L1:cs=L2:cpol=1
decode spi_3 spi:mosi=L0:clk=L1:miso=L2:cs=L3:cpol=1:cpha=1
decode dmx512 uart:rx=L0:baudrate=250000
decode midi uart:rx=L0:baudrate=31250
decode i2s i2s:sd=L0:sck=L1:ws=L2
decode jtag jtag:tdi=L0:tck=L1:tms=L2:tdo=L3
decode mdio_clause_22 mdio:mdio=L0:mdc=L1
decode i2c_bus i2c:sda=L0:scl=L1
decode onewire_bus onewire_link:owr=L0
decode can_2_0a can:can_rx=L0:bitrate=1000000
decode can_2_0b can:can_rx=L0:bitrate=1000000
