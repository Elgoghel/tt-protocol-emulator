# Isolated tops or instances named u_ring11 and u_line32.
# Source after link_design. Keep the NAND enable and all data arcs timed.
set ring_count 0
set line_count 0
set breaks 0
foreach inst [get_cells -hierarchical *] {
    set name [get_full_name $inst]
    if {[regexp {^(.*[./]u_ring11[./]|u_ring11[./])?(u_start|stages\[[0-9]+\]\.inv)$} $name]} {
        incr ring_count
        if {[regexp {(^|[./])u_start$} $name]} {
            set_disable_timing -from A -to Y $inst
            incr breaks
        }
    } elseif {[regexp {^(.*[./]u_line32[./]|u_line32[./])?(coarse\[[0-9]+\]\.(b[0-3]|d)|fine\[[0-9]+\]\.(s|f))$} $name]} {
        incr line_count
    } else {
        continue
    }
    # OpenROAD resizer command, absent from stand-alone OpenSTA.
    if {[llength [info commands set_dont_touch]]} {
        set_dont_touch $name
    }
}
if {($ring_count != 0 && ($ring_count != 11 || $breaks != 1)) ||
    ($line_count != 0 && $line_count != 176) ||
    ($ring_count + $line_count == 0)} {
    error "Check preserved hierarchy: ring=$ring_count line=$line_count feedback=$breaks"
}
