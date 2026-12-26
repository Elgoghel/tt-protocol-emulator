# gw_sh gowin.tcl [CLK_DIV]. Vendor flow for the same sources and pins.
set div [expr {$argc > 0 ? [lindex $argv 0] : 1}]
set_device GW2AR-LV18QN88C8/I7 -name GW2AR-18C
set root [file normalize [file join [file dirname [info script]] ../../..]]
foreach f {rtl/tt_um_transducer_top.v tt_lane.v tt_codec.v tt_live.v tt_period_estimator.v} {
    add_file -type verilog $root/src/$f
}
foreach f {sram_gw2a.v uart.v bridge.v bench_core.v} { add_file -type verilog $root/hardware/bench/fpga/$f }
file mkdir build
set f [open build/top_vendor.v w]
puts $f [string map [list "CLK_DIV=1" "CLK_DIV=$div"] [read [open $root/hardware/bench/fpga/tangnano20k.v]]]
close $f
add_file -type verilog build/top_vendor.v
add_file -type cst $root/hardware/bench/fpga/tangnano20k.cst
add_file -type sdc $root/hardware/bench/fpga/tangnano20k.sdc
set_option -top_module tangnano20k
set_option -verilog_std sysv2017
set_option -output_base_name bench_vendor
# JTAG and configuration flash pins keep their dedicated function.
run all
