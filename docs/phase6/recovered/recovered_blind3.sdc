# Times in ns. Loopback-referenced first/last passing samples.
# Launch interval intersection across transitions, both polarities and three corners.
# Differential common eye width 1074.000 ps. No one-way pad delay inferred.
# Only the measured symbol input is constrained. No invented receiver or reset delays.
create_clock -name wire_clk -period 166.666666667 [get_ports clk]
set_input_delay -clock [get_clocks wire_clk] -min 0.866000 [get_ports symbol]
set_input_delay -clock [get_clocks wire_clk] -max 1.940000 [get_ports symbol]
