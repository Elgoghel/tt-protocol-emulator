# Check complete grids after SRAM stripe insertion. Errors must propagate.
source $::env(SCRIPTS_DIR)/openroad/common/io.tcl
read_current_odb
source $::env(SCRIPTS_DIR)/openroad/common/set_power_nets.tcl
set supplies [concat $::env(VDD_NETS) $::env(GND_NETS)]
foreach required {VPWR VGND} {
    if {$required ni $supplies} { error "Missing supply $required" }
}
foreach net $supplies {
    set report_file [file join $::env(STEP_DIR) $net-grid-errors.rpt]
    close [open $report_file w]
    check_power_grid -net $net -error_file $report_file
    puts "Completed SRAM grid check for $net"
}
