# Symbol model at 60 MHz / 16. Fixture response-valid envelope.
# Assume the launched symbol is stable throughout the reply-valid interval.
# Input budget in ns, not measured pad setup/hold or a physical device spec.
create_clock -name wire_clk -period 266.666666667 [get_ports clk]
set_input_delay -clock [get_clocks wire_clk] -min 50.000000 [get_ports symbol]
set_input_delay -clock [get_clocks wire_clk] -max 250.000000 [get_ports symbol]
