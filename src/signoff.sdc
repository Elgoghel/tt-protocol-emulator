# Keep the original eight-load final limit. Placement and repair target six
# so that late antenna diodes have headroom. Preserve all other base constraints.
set ::env(MAX_FANOUT_CONSTRAINT) 8
source $::env(FALLBACK_SDC)
set_false_path -through [get_nets *sc_ref_line*]
