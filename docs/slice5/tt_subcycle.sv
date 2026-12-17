`timescale 1ns/1ps
`default_nettype none
// Slice 5b boundary only. PHASES=1 is the official 32x8 design.
// PHASES=4 is an experimental 4x8x8 option. Both have 256 codes.
// Control and stream ports are synchronous to clk. The edge capture,
// phase inputs, launch pad and timing-island reset release require STA/CDC.
(* blackbox *)
module tt_subcycle #(
    parameter integer PHASES = 1
) (
    input  wire         clk,                // reference, phase zero
    input  wire         rst_n,
    input  wire         clear,
    input  wire         enable,
    input  wire [2:0]   clk_quadrature,     // bits 0,1,2 are 90,180,270 degrees
    input  wire         phases_valid,
    input  wire [39:0]  epoch,              // coarse cycle at the reference edge
    input  wire [1:0]   sense_async,        // 0 signal, 1 reference or return
    input  wire [1:0]   mode,               // 0 single, 1 differential, 2 loop, 3 reserved
    input  wire         sense_select,
    input  wire [7:0]   cfg_pair_window,    // integral clocks, 1..255
    input  wire [7:0]   cfg_min_lead,       // integral clocks, at least 2
    input  wire         trim_we,            // legal while disabled only
    input  wire [10:0]  trim_addr,          // channel, polarity, bank, index
    input  wire [15:0]  trim_data,
    input  wire         trim_commit,
    output wire         trim_valid,
    output wire         rx_valid,
    input  wire         rx_ready,
    output wire [47:0]  rx_ts_q8,           // modulo epoch plus 8-bit phase
    output wire [7:0]   rx_raw_code,
    output wire         rx_level,
    output wire         rx_bad,
    output wire signed [48:0] rx_delta_q8,  // signal minus reference
    output wire         rx_overrun,         // sticky until clear
    input  wire         tx_valid,
    output wire         tx_ready,
    input  wire [47:0]  tx_at_q8,           // absolute deadline, modulo 2^48
    input  wire         tx_value,
    input  wire         tx_oe,
    input  wire [7:0]   tx_tag,
    output wire         pad_value,
    output wire         pad_oe,
    output wire         done_valid,
    input  wire         done_ready,
    output wire [7:0]   done_tag,
    output wire [2:0]   done_status,
    input  wire         cal_start,
    input  wire [15:0]  cal_count,          // 1..65535 edges
    input  wire [31:0]  cal_expected_q8,    // known round-trip delay
    input  wire [31:0]  cal_timeout_clks,   // per return edge
    input  wire         cal_polarity,       // 1 rising, 0 falling
    input  wire         cal_apply,          // use stored RX path correction
    output wire         cal_busy,
    output wire         cal_done,
    output wire [2:0]   cal_status,
    output wire signed [39:0] cal_offset_q16,// signed 24.16 cycles
    output wire [15:0]  cal_samples,
    output wire         fault
);
endmodule
`default_nettype wire
