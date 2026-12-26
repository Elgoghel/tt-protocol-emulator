# Keep the original eight-load final limit. Placement and repair target seven
# so that late antenna diodes have headroom. Preserve all other base constraints.
set ::env(MAX_FANOUT_CONSTRAINT) 8
source $::env(FALLBACK_SDC)
