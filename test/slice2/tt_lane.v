`timescale 1ns / 1ps
`default_nettype none

// v3.1 Zero-Fetch Timed Mealy Lane, RTL port of model/transducer_sim.py.
//
// One lane per 512 x 32 action table. The table is combinational: table_addr
// is the 9-bit address (state, pin_in, event) and table_data is the action
// word. A NONE event does not read the table: state, mask and pin hold, and
// only the timer decrements.
//
// The datapath has separate TX and RX shift registers. A single register
// cannot carry full-duplex SPI because the lane's own TX shifts would destroy
// the received bits. This split is documented in the model as an extension.

module tt_lane #(
    parameter [4:0] INIT_STATE    = 5'd0,
    parameter [2:0] INIT_MASK     = 3'b100,
    parameter [4:0] FRAME_BITS    = 5'd8,
    parameter       MSB_FIRST     = 1'b0,
    parameter       IDLE_PIN      = 1'b1,
    parameter       IDLE_Z        = 1'b0,
    parameter       PIN_OE_ENABLE = 1'b1
) (
    input  wire        clk,
    input  wire        rst_n,

    input  wire        pin_in,
    output wire        pin_out,
    output wire        pin_oe,

    output wire [8:0]  table_addr,
    input  wire [31:0] table_data,

    input  wire        tx_push,
    input  wire [7:0]  tx_data,
    output wire        tx_not_full,
    input  wire        rx_pop,
    output wire [7:0]  rx_data,
    output wire        rx_valid,

    input  wire        ext_sync,
    input  wire        glitch,
    output wire        err_flag
);

    // Event, mask, pin-command and op codes match model/transducer_sim.py.
    localparam [2:0] E_NONE            = 3'd0;
    localparam [2:0] E_TIMER_EXPIRED   = 3'd1;
    localparam [2:0] E_PIN_RISE        = 3'd2;
    localparam [2:0] E_PIN_FALL        = 3'd3;
    localparam [2:0] E_FIFO_TX_READY   = 3'd4;
    localparam [2:0] E_TIMER_LAST_BIT  = 3'd5;
    localparam [2:0] E_GLITCH_OR_SKEW  = 3'd6;
    localparam [2:0] E_EXT_SYNC        = 3'd7;

    localparam [2:0] M_TIMER = 3'b001;
    localparam [2:0] M_PIN   = 3'b010;
    localparam [2:0] M_AUX   = 3'b100;

    localparam [2:0] PIN_HOLD          = 3'd0;
    localparam [2:0] PIN_DRIVE_0       = 3'd1;
    localparam [2:0] PIN_DRIVE_1       = 3'd2;
    localparam [2:0] PIN_DRIVE_TX_BIT  = 3'd3;
    localparam [2:0] PIN_HI_Z          = 3'd4;
    localparam [2:0] PIN_TOGGLE        = 3'd5;
    localparam [2:0] PIN_DRIVE_CRC     = 3'd6;
    localparam [2:0] PIN_OPEN_DRAIN_TX = 3'd7;

    localparam [2:0] OP_NOP            = 3'd0;
    localparam [2:0] OP_SHIFT_IN_DEC   = 3'd1;
    localparam [2:0] OP_SHIFT_OUT_DEC  = 3'd2;
    localparam [2:0] OP_PUSH_RX        = 3'd3;
    localparam [2:0] OP_POP_TX_LOAD    = 3'd4;
    localparam [2:0] OP_LOAD_CNT       = 3'd5;
    localparam [2:0] OP_SHIFT_IN_PUSH  = 3'd6;
    localparam [2:0] OP_CRC_STEP       = 3'd7;

    reg [4:0]  state;
    reg [2:0]  mask;
    reg        pin_v;
    reg        pin_z;
    reg        last_in;
    reg [11:0] timer;
    reg [4:0]  bit_cnt;
    reg [31:0] tx_shreg;
    reg [31:0] rx_shreg;
    reg [15:0] crc;
    reg        err_q;

    reg [7:0] tx_mem [0:7];
    reg [2:0] tx_wr;
    reg [2:0] tx_rd;
    reg [3:0] tx_count;
    reg [7:0] rx_mem [0:7];
    reg [2:0] rx_wr;
    reg [2:0] rx_rd;
    reg [3:0] rx_count;

    wire tx_ready = (tx_count != 4'd0);
    wire tx_full  = (tx_count == 4'd8);
    wire rx_empty = (rx_count == 4'd0);
    wire rx_full  = (rx_count == 4'd8);

    assign tx_not_full = ~tx_full;
    assign rx_valid    = ~rx_empty;
    assign rx_data     = rx_mem[rx_rd];

    wire [11:0] timer_next = (timer == 12'd0) ? 12'd0 : (timer - 12'd1);
    wire fall = last_in && !pin_in;
    wire rise = !last_in && pin_in;

    // Event priority: PIN_FALL, PIN_RISE, TIMER_LAST_BIT, TIMER_EXPIRED,
    // FIFO_TX_READY, GLITCH_OR_SKEW, EXT_SYNC, NONE.
    reg [2:0] evt;
    always @* begin
        evt = E_NONE;
        if (fall && (mask & M_PIN)) begin
            evt = E_PIN_FALL;
        end else if (rise && (mask & M_PIN)) begin
            evt = E_PIN_RISE;
        end else if (bit_cnt == 5'd0) begin
            if ((timer_next == 12'd0) && (mask & M_TIMER)) begin
                evt = E_TIMER_LAST_BIT;
            end
        end else begin
            if ((timer_next == 12'd0) && (mask & M_TIMER)) begin
                evt = E_TIMER_EXPIRED;
            end
        end

        if (evt == E_NONE) begin
            if (tx_ready && (mask & M_AUX)) begin
                evt = E_FIFO_TX_READY;
            end else if (glitch && (mask & M_AUX)) begin
                evt = E_GLITCH_OR_SKEW;
            end else if (ext_sync && (mask & M_AUX)) begin
                evt = E_EXT_SYNC;
            end
        end
    end

    assign table_addr = {state, pin_in, evt};

    wire [4:0]  w_next_state = table_data[31:27];
    wire        w_err        = table_data[26];
    wire [2:0]  w_pin_cmd    = table_data[25:23];
    wire [4:0]  w_dtc_tap    = table_data[22:18];
    wire [11:0] w_reload     = table_data[17:6];
    wire [2:0]  w_op         = table_data[5:3];
    wire [2:0]  w_mask       = table_data[2:0];

    wire [31:0] tx_shifted = MSB_FIRST
        ? {tx_shreg[30:0], 1'b0}
        : {1'b0, tx_shreg[31:1]};
    wire [31:0] rx_shifted = MSB_FIRST
        ? {rx_shreg[30:0], pin_in}
        : {pin_in, rx_shreg[31:1]};
    wire tx_bit = MSB_FIRST ? tx_shreg[FRAME_BITS - 1] : tx_shreg[0];

    wire [31:0] frame_mask = (32'd1 << FRAME_BITS) - 32'd1;
    wire [31:0] frame_rx_full = MSB_FIRST
        ? (rx_shreg & frame_mask)
        : ((rx_shreg >> (32 - FRAME_BITS)) & frame_mask);
    wire [31:0] frame_rx_guarded_full = MSB_FIRST
        ? ((rx_shifted >> 1) & frame_mask)
        : ((rx_shifted >> (31 - FRAME_BITS)) & frame_mask);
    wire [7:0] frame_rx = frame_rx_full[7:0];
    wire [7:0] frame_rx_guarded = frame_rx_guarded_full[7:0];

    reg new_pin_v;
    reg new_pin_z;
    always @* begin
        new_pin_v = pin_v;
        new_pin_z = pin_z;
        case (w_pin_cmd)
            PIN_DRIVE_0: begin
                new_pin_v = 1'b0;
                new_pin_z = 1'b0;
            end
            PIN_DRIVE_1: begin
                new_pin_v = 1'b1;
                new_pin_z = 1'b0;
            end
            PIN_DRIVE_TX_BIT: begin
                new_pin_v = tx_bit;
                new_pin_z = 1'b0;
            end
            PIN_HI_Z: begin
                new_pin_z = 1'b1;
            end
            PIN_TOGGLE: begin
                new_pin_v = (pin_v && !pin_z) ? 1'b0 : 1'b1;
                new_pin_z = 1'b0;
            end
            PIN_DRIVE_CRC: begin
                new_pin_v = crc[15];
                new_pin_z = 1'b0;
            end
            PIN_OPEN_DRAIN_TX: begin
                new_pin_v = 1'b0;
                new_pin_z = tx_bit;
            end
            default: begin
                new_pin_v = pin_v;
                new_pin_z = pin_z;
            end
        endcase
    end

    wire crc_bit = new_pin_z ? 1'b0 : new_pin_v;
    wire crc_mix = crc[15] ^ crc_bit;
    wire [15:0] crc_next = {crc[14:0], 1'b0}
        ^ (crc_mix ? 16'h1021 : 16'h0000);

    reg       tx_pop;
    reg       rx_write;
    reg [7:0] rx_wdata;
    always @* begin
        tx_pop = 1'b0;
        rx_write = 1'b0;
        rx_wdata = 8'h00;
        if (evt != E_NONE) begin
            case (w_op)
                OP_PUSH_RX: begin
                    rx_write = 1'b1;
                    rx_wdata = frame_rx;
                end
                OP_POP_TX_LOAD: begin
                    tx_pop = tx_ready;
                end
                OP_SHIFT_IN_PUSH: begin
                    rx_write = 1'b1;
                    rx_wdata = frame_rx_guarded;
                end
                default: begin
                    tx_pop = 1'b0;
                    rx_write = 1'b0;
                    rx_wdata = 8'h00;
                end
            endcase
        end
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state     <= INIT_STATE;
            mask      <= INIT_MASK;
            pin_v     <= IDLE_PIN;
            pin_z     <= IDLE_Z;
            last_in   <= IDLE_Z ? 1'b1 : IDLE_PIN;
            timer     <= 12'd0;
            bit_cnt   <= 5'd0;
            tx_shreg  <= 32'd0;
            rx_shreg  <= 32'd0;
            crc       <= 16'hFFFF;
            err_q     <= 1'b0;
            tx_wr     <= 3'd0;
            tx_rd     <= 3'd0;
            tx_count  <= 4'd0;
            rx_wr     <= 3'd0;
            rx_rd     <= 3'd0;
            rx_count  <= 4'd0;
        end else begin
            last_in <= pin_in;

            if (tx_push && !tx_full) begin
                tx_mem[tx_wr] <= tx_data;
                tx_wr <= tx_wr + 3'd1;
            end
            if (tx_pop) begin
                tx_rd <= tx_rd + 3'd1;
            end
            case ({tx_push && !tx_full, tx_pop})
                2'b10: tx_count <= tx_count + 4'd1;
                2'b01: tx_count <= tx_count - 4'd1;
                default: begin
                end
            endcase

            if (rx_write && !rx_full) begin
                rx_mem[rx_wr] <= rx_wdata;
                rx_wr <= rx_wr + 3'd1;
            end
            if (rx_pop && !rx_empty) begin
                rx_rd <= rx_rd + 3'd1;
            end
            case ({rx_write && !rx_full, rx_pop && !rx_empty})
                2'b10: rx_count <= rx_count + 4'd1;
                2'b01: rx_count <= rx_count - 4'd1;
                default: begin
                end
            endcase

            if (evt == E_NONE) begin
                // Hardware hold: no table read, no action, timer decrements.
                timer <= timer_next;
            end else begin
                if (w_err) begin
                    err_q <= 1'b1;
                end
                state <= w_next_state;
                mask  <= w_mask;
                pin_v <= new_pin_v;
                pin_z <= new_pin_z;
                timer <= (w_reload != 12'd0) ? w_reload : timer_next;

                case (w_op)
                    OP_SHIFT_IN_DEC: begin
                        rx_shreg <= rx_shifted;
                        if (bit_cnt != 5'd0) begin
                            bit_cnt <= bit_cnt - 5'd1;
                        end
                    end
                    OP_SHIFT_OUT_DEC: begin
                        tx_shreg <= tx_shifted;
                        if (bit_cnt != 5'd0) begin
                            bit_cnt <= bit_cnt - 5'd1;
                        end
                    end
                    OP_POP_TX_LOAD: begin
                        if (tx_ready) begin
                            tx_shreg <= tx_mem[tx_rd];
                        end
                    end
                    OP_LOAD_CNT: begin
                        bit_cnt <= FRAME_BITS;
                    end
                    OP_SHIFT_IN_PUSH: begin
                        rx_shreg <= rx_shifted;
                    end
                    OP_CRC_STEP: begin
                        crc <= crc_next;
                    end
                    default: begin
                    end
                endcase
            end
        end
    end

    assign pin_out  = pin_v;
    assign pin_oe   = PIN_OE_ENABLE ? ~pin_z : 1'b0;
    assign err_flag = err_q;

    wire _unused = &{w_dtc_tap, 1'b0};

endmodule

`default_nettype wire
