/*
 * Copyright (c) 2026
 * SPDX-License-Identifier: Apache-2.0
 *
 * Jane Street Protocol Emulator -- Slice 2 RTL.
 *
 * Two tt_lane instances share one UART line:
 *   - the TX lane runs table_uart_tx and drives the line,
 *   - the RX lane runs table_uart_rx and listens.
 *
 * Host interface:
 *   ui_in[7:0]  TX byte
 *   uo_out[7:0] RX byte
 *   uio[0]      UART line (external bus, pull-up outside)
 *   uio[3]      error flag
 *   uio[4]      RX valid
 *   uio[5]      TX ready (FIFO not full)
 *   uio[6]      RX pop
 *   uio[7]      TX push
 */

`timescale 1ns / 1ps
`default_nettype none

module tt_um_protocol_emulator (
    input  wire [7:0] ui_in,
    output wire [7:0] uo_out,
    input  wire [7:0] uio_in,
    output wire [7:0] uio_out,
    output wire [7:0] uio_oe,
    input  wire       ena,
    input  wire       clk,
    input  wire       rst_n
);

    wire tx_pin;
    wire tx_oe;
    wire [8:0]  tx_addr;
    wire [8:0]  rx_addr;
    wire [31:0] tx_word;
    wire [31:0] rx_word;
    wire        tx_not_full;
    wire        rx_valid;
    wire [7:0]  rx_data;
    wire        tx_err;
    wire        rx_err;
    wire        err = tx_err | rx_err;

    // Pull-up bus: the TX lane drives, otherwise the external line is high.
    wire bus = tx_oe ? tx_pin : uio_in[0];

    table_uart_tx tx_rom (
        .addr(tx_addr),
        .data(tx_word)
    );

    table_uart_rx rx_rom (
        .addr(rx_addr),
        .data(rx_word)
    );

    tt_lane #(
        .INIT_STATE   (5'd0),
        .INIT_MASK    (3'b100),  // AUX: FIFO start
        .FRAME_BITS   (5'd8),
        .MSB_FIRST    (1'b0),
        .IDLE_PIN     (1'b1),
        .PIN_OE_ENABLE(1'b1)
    ) tx_lane (
        .clk       (clk),
        .rst_n     (rst_n),
        .pin_in    (bus),
        .pin_out   (tx_pin),
        .pin_oe    (tx_oe),
        .table_addr(tx_addr),
        .table_data(tx_word),
        .tx_push   (uio_in[7]),
        .tx_data   (ui_in),
        .tx_not_full(tx_not_full),
        .rx_pop    (1'b0),
        .rx_data   (),
        .rx_valid  (),
        .ext_sync  (1'b0),
        .glitch    (1'b0),
        .err_flag  (tx_err)
    );

    tt_lane #(
        .INIT_STATE   (5'd0),
        .INIT_MASK    (3'b010),  // PIN: wait for the start edge
        .FRAME_BITS   (5'd8),
        .MSB_FIRST    (1'b0),
        .IDLE_PIN     (1'b1),
        .PIN_OE_ENABLE(1'b0)
    ) rx_lane (
        .clk       (clk),
        .rst_n     (rst_n),
        .pin_in    (bus),
        .pin_out   (),
        .pin_oe    (),
        .table_addr(rx_addr),
        .table_data(rx_word),
        .tx_push   (1'b0),
        .tx_data   (8'h00),
        .tx_not_full(),
        .rx_pop    (uio_in[6]),
        .rx_data   (rx_data),
        .rx_valid  (rx_valid),
        .ext_sync  (1'b0),
        .glitch    (1'b0),
        .err_flag  (rx_err)
    );

    assign uo_out  = rx_data;
    assign uio_out = {1'b0, 1'b0, tx_not_full, rx_valid, err,
                      1'b0, 1'b0, tx_pin};
    assign uio_oe  = {1'b0, 1'b0, 1'b1, 1'b1, 1'b1,
                      1'b0, 1'b0, tx_oe};

    wire _unused = &{ena, uio_in[5:1], 1'b0};

endmodule

`default_nettype wire
