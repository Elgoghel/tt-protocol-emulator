# Times in ns. Loopback-referenced first/last passing samples.
# Launch interval intersection across transitions, both polarities and three corners.
# Differential common eye width 1706.000 ps. No one-way pad delay inferred.
# Only the measured symbol input is constrained. No invented receiver or reset delays.
create_clock -name wire_clk -period 150.000000000 [get_ports clk]
set_input_delay -clock [get_clocks wire_clk] -min 0.739000 [get_ports symbol]
set_input_delay -clock [get_clocks wire_clk] -max 2.445000 [get_ports symbol]
