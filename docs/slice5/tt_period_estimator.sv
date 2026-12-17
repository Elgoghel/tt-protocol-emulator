`timescale 1ns/1ps
`default_nettype none
// Slice 5a boundary only. Not instantiated in the submission.
// All ports are synchronous to clk. Time unit is 1/256 reference cycle.
// Edge timestamps use a 40-bit free-running coarse epoch and 8 phase bits.
(* blackbox *)
module tt_period_estimator (
    input  wire         clk,
    input  wire         rst_n,
    input  wire         clear,
    input  wire         arm,
    input  wire [31:0]  cfg_period_min_q8,  // inclusive, unsigned Q24.8
    input  wire [31:0]  cfg_period_max_q8,
    input  wire [15:0]  cfg_tolerance_q8,   // per-interval residual bound
    input  wire [7:0]   cfg_min_intervals,  // 4..64
    input  wire [7:0]   cfg_max_multiple,   // 1..255
    input  wire [31:0]  cfg_timeout_clks,
    input  wire         cfg_training_1ui,   // known one-edge-per-symbol preamble
    input  wire         cfg_idle_known,
    input  wire         cfg_idle_value,
    input  wire         edge_valid,
    output wire         edge_ready,
    input  wire [47:0]  edge_ts_q8,
    input  wire         edge_level,         // level after this edge
    input  wire         edge_bad,           // invalid timestamp or bubble
    input  wire         stream_overrun,     // event lost upstream
    output wire         busy,
    output wire         result_valid,
    input  wire         result_ready,
    output wire [2:0]   result_status,
    output wire [31:0]  period_q8,
    output wire [47:0]  anchor_q8,          // last accepted edge, modulo 2^48
    output wire [15:0]  max_residual_q8,
    output wire [7:0]   intervals_used,
    output wire         idle_known,
    output wire         idle_value,
    output wire         locked,
    output wire         lock_lost
);
endmodule
`default_nettype wire
