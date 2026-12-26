`timescale 1ns / 1ps
`default_nettype none

// v3.1 timed Mealy engine. Synchronous SRAM contract:
// issue at n, registered pins sampled by macro at n+1, retire at n+2.
// Demand misses occupy two busy cycles. CAM and tagged predictions retire inline.
module tt_lane #(parameter PRESERVE_FAULT = 1'b1, parameter ENABLE_STRIDE = 0) (
    input wire [63:0] descriptor,
    input wire edge_valid, edge_polarity, edge_sample, abort_event,
    input wire run,
    input wire cfg_fast, cfg_emit, cam_write, cam_valid_in,
    input wire [1:0] cam_slot,
    input wire [8:0] cam_key_in,
    input wire [31:0] cam_word_in,
    input wire clear_cov,
    input wire [7:0] fine_offset,
    input wire [5:0] sweep,
    output reg [31:0] cov_bitmap,
    output reg [7:0] fine_command,
    output wire [1:0] trace_state,
    output reg emit_sync,
    output reg [4:0] tap_q,
    input wire [4:0] cfg_init_state, cfg_frame_bits,
    input wire [2:0] cfg_init_mask,
    input wire cfg_shift_msb_first, cfg_idle_pin, cfg_idle_z,
    input wire cfg_drive, cfg_oracle_mode,
    input wire compare_retire_only,
    output wire mismatch, retire_fault,
    input wire observe, // synchronous monitor pad, never feeds SRAM
    output reg divergence_flag,
    output wire [31:0] witness,
    output wire request, active,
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

    localparam [2:0] OP_SHIFT_IN_DEC   = 3'd1;
    localparam [2:0] OP_SHIFT_OUT_DEC  = 3'd2;
    localparam [2:0] OP_PUSH_RX        = 3'd3;
    localparam [2:0] OP_POP_TX_LOAD    = 3'd4;
    localparam [2:0] OP_LOAD_CNT       = 3'd5;
    localparam [2:0] OP_SHIFT_IN_PUSH  = 3'd6;
    localparam [2:0] OP_CRC_STEP       = 3'd7;

    // Default disabled for old stand-alone lane harnesses.
    wire [63:0] desc = ENABLE_STRIDE ? descriptor : 64'd0;
    wire compact = desc[0];
    wire cancel = compact && abort_event;
    wire [8:0] initial_base = {desc[32],desc[23:16]};
    wire [8:0] abort_base = {desc[35],desc[31:24]};
    reg [8:0] base;
    reg [1:0] stride;
    reg [2:0] phase;
    reg matched;
    wire [2:0] terminal = cfg_frame_bits[2:0]-3'd1;
    wire [4:0] state = base[8:4];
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

    wire [7:0] current_tx_byte = tx_mem[tx_rd];
    wire tx_ready = (tx_count != 4'd0);
    wire tx_full  = (tx_count == 4'd8);
    wire rx_empty = (rx_count == 4'd0);
    wire rx_full  = (rx_count == 4'd8);

    assign tx_not_full = ~tx_full;
    assign rx_valid    = ~rx_empty;
    // Commit physically one edge later. Forward to a simultaneous host
    // read so the queue count and visible data still change on retirement.
    reg commit_valid;
    reg [2:0] commit_addr;
    reg [7:0] commit_data;
    assign rx_data = commit_valid && commit_addr == rx_rd ? commit_data : rx_mem[rx_rd];

    reg timer_is_zero, timer_is_one, timer_is_two;

    wire [11:0] timer_next = (timer == 12'd0) ? 12'd0 : (timer - 12'd1);
    wire fall = last_in && !pin_in;
    wire rise = !last_in && pin_in;

    // Retain both synchronized edges that can arrive during one lookup.
    // Qualify at arrival. A queued edge belongs to the next free issue
    // slot even when the in-flight action changes the interrupt mask.
    reg [1:0] pending;
    reg edge_head, edge_tail;
    reg [1:0] edge_count;
    wire queued = edge_count != 0;
    wire live_edge = compact ? edge_polarity : pin_in;
    wire fresh = !cancel && (compact ? edge_valid : (rise || fall)) && (|(mask & M_PIN));
    reg head_data,tail_data;
    wire data_bit = compact ? edge_sample : pin_in;
    wire edge_level = queued ? edge_head : live_edge;
    wire operand = queued ? head_data : data_bit;
    wire pop_edge = queued && pending == 0;
    wire save_edge = fresh && (pending != 0 || queued);
    wire overflow = save_edge && !pop_edge && edge_count == 2;

    always @(posedge clk) begin
        if (!run || !rst_n || cancel) begin
            head_data <= 0;
            tail_data <= 0;
            edge_head <= 0;
            edge_tail <= 0;
            edge_count <= 0;
        end else if (pop_edge) begin
            edge_head <= (edge_count == 2) ? edge_tail : live_edge;
            head_data <= (edge_count == 2) ? tail_data : data_bit;
            if (save_edge) begin
                edge_tail <= live_edge;
                tail_data <= data_bit;
            end else edge_count <= edge_count - 1'b1;
        end else if (save_edge && !overflow) begin
            if (queued) begin edge_tail <= live_edge; tail_data <= data_bit; end
            else begin edge_head <= live_edge; head_data <= data_bit; end
            edge_count <= edge_count + 1'b1;
        end
    end

    // Event priority: oldest edge, live edge, TIMER_LAST_BIT, TIMER_EXPIRED,
    // FIFO_TX_READY, GLITCH_OR_SKEW, EXT_SYNC, NONE.
    reg timer_armed;
    wire deadline = (!compact || timer_armed) &&
                    (timer_is_zero || (!cfg_fast && timer_is_one));
    reg [2:0] evt;
    always @* begin
        evt = E_NONE;
        if (queued || fresh) begin
            evt = edge_level ? E_PIN_RISE : E_PIN_FALL;
        end else if (bit_cnt == 5'd0) begin
            if (deadline && (|(mask & M_TIMER))) begin
                evt = E_TIMER_LAST_BIT;
            end
        end else begin
            if (deadline && (|(mask & M_TIMER))) begin
                evt = E_TIMER_EXPIRED;
            end
        end

        if (evt == E_NONE) begin
            if (tx_ready && (|(mask & M_AUX))) begin
                evt = E_FIFO_TX_READY;
            end else if (glitch && (|(mask & M_AUX))) begin
                evt = E_GLITCH_OR_SKEW;
            end else if (|(mask & M_AUX)) begin
                evt = E_EXT_SYNC;
            end
        end
    end

    // Capture the event and its pin together. A changing pin while the
    // SRAM is busy must not change the shift bit or the witness event.
    reg [2:0] event_q;
    reg sample_q;
    reg [3:0] cam_valid;
    reg [8:0] cam_key [0:3];
    reg [31:0] cam_word [0:3];
    always @(posedge clk) begin
        if (!rst_n) cam_valid <= 0;
        else if (cam_write && !run) begin
            cam_valid[cam_slot] <= cam_valid_in;
            cam_key[cam_slot] <= cam_key_in;
            cam_word[cam_slot] <= cam_word_in;
        end
    end
    // Two/quad selectors use data or a programmable predicate.
    wire selected_bit = (desc[43] && stride == 1) ? matched : operand;
    wire [3:0] index_bits = stride == 3 ? {selected_bit,evt} :
                            stride == 2 ? {base[3:2],evt[0],selected_bit} :
                            stride == 1 ? {base[3:1],selected_bit} : base[3:0];
    wire [8:0] key = compact ? {base[8:4],index_bits} : {state,edge_level,evt};
    // Predict the lowest-priority token key in parallel with arrival.
    // Only qualify issue, never use a speculative key to retire on its own.
    wire event_valid = evt != E_NONE && (evt != E_EXT_SYNC || ext_sync);
    wire issue = run && !cancel && pending == 0 && event_valid;
    // The pad decides late whether there is an edge, its polarity and the
    // sampled bit. Compare every rule with all six results first, then let
    // the pad select one match. A legacy key uses the same layout as stride 3.
    wire [2:0] quiet_code = deadline && mask[0] ? (bit_cnt == 0 ? E_TIMER_LAST_BIT : E_TIMER_EXPIRED) :
                            !mask[2] ? E_NONE : tx_ready ? E_FIFO_TX_READY :
                            glitch ? E_GLITCH_OR_SKEW : E_EXT_SYNC;
    wire [1:0] row_stride = compact ? stride : 2'd3;
    wire queued_value = compact ? head_data : edge_head;
    wire edge_now = queued || (mask[1] && (compact ? edge_valid : pin_in != last_in));
    wire late_polarity = compact ? edge_polarity : pin_in;
    wire late_sample = compact ? edge_sample : pin_in;
    (* keep *) wire [7:0] quiet_match;  // {sample, rule}
    (* keep *) wire [15:0] edge_match;  // {polarity, sample, rule}
    wire [3:0] hit;
    genvar k, bit_value, direction;
    generate for (k=0;k<4;k=k+1) begin : entries
        wire row = cam_valid[k] && cam_key[k][8:4] == base[8:4];
        for (bit_value=0;bit_value<2;bit_value=bit_value+1) begin : samples
            wire value = desc[43] && row_stride == 1 ? matched : queued ? queued_value : (bit_value != 0);
            wire [3:0] quiet_low = row_stride == 3 ? {value,quiet_code} :
                                   row_stride == 2 ? {base[3:2],quiet_code[0],value} :
                                   row_stride == 1 ? {base[3:1],value} : base[3:0];
            assign quiet_match[4*bit_value+k] = row && cam_key[k][3:0] == quiet_low;
            for (direction=0;direction<2;direction=direction+1) begin : directions
                wire high = queued ? edge_head : (direction != 0);
                wire [2:0] code = high ? E_PIN_RISE : E_PIN_FALL;
                wire [3:0] low = row_stride == 3 ? {value,code} : row_stride == 2 ? {base[3:2],code[0],value} :
                                 row_stride == 1 ? {base[3:1],value} : base[3:0];
                assign edge_match[8*direction+4*bit_value+k] = row && cam_key[k][3:0] == low;
            end
        end
        assign hit[k] = edge_now ? edge_match[{late_polarity,late_sample,2'd0}+k] :
                                   quiet_match[{late_sample,2'd0}+k];
    end endgenerate
    wire cam_hit = issue && |hit;
    wire [31:0] hot = hit[0] ? cam_word[0] : hit[1] ? cam_word[1] :
                      hit[2] ? cam_word[2] : cam_word[3];

    // A prediction never locks the port. Even a transient change kills its tag.
    reg [1:0] spec;
    reg [8:0] tag;
    wire prefetch = run && !compact && cfg_fast && pending == 0 && mask[0] &&
                    timer_is_two && !event_valid;
    wire spec_hit = !compact && issue && spec[1] && tag == key && timer_is_zero && !cam_hit && !queued && !fresh;
    wire bypass = cam_hit || spec_hit;
    // The token can arrive last: lane 1 may cancel a lane 0 launch on the
    // same edge. Resolve both cases first, then let the token pick one.
    wire idle = run && !cancel && pending == 0;
    wire token_event = !edge_now && quiet_code == E_EXT_SYNC;
    wire other_event = edge_now || (quiet_code != E_NONE && quiet_code != E_EXT_SYNC);
    wire inline_match = |hit || (!compact && spec[1] && tag == key &&
                                 timer_is_zero && !queued && !fresh);
    (* keep *) wire retire_now = !cancel && (pending[1] || (idle && other_event && inline_match));
    (* keep *) wire retire_token = idle && token_event && inline_match;
    (* keep *) wire demand_now = idle && other_event && !inline_match;
    (* keep *) wire demand_token = idle && token_event && !inline_match;
    wire retire = retire_now || (retire_token && ext_sync);
    wire demand = demand_now || (demand_token && ext_sync);
    wire select_hot = pending == 0 && |hit;
    wire [31:0] action = select_hot ? hot : table_data;
    // An action retires inline only while nothing is pending. Select on that
    // registered state, not on the late hit.
    wire sample_bit = pending == 0 ? operand : sample_q;
    assign request = demand || prefetch;
    assign table_addr = prefetch ? {state,pin_in,bit_cnt == 0 ?
                                    E_TIMER_LAST_BIT : E_TIMER_EXPIRED} : key;
    always @(posedge clk) begin
        if (!rst_n || !run || cancel) begin
            spec <= 0;
            tag <= 0;
            emit_sync <= 0;
            tap_q <= 0;
        end else begin
            emit_sync <= cfg_emit && retire;
            if (retire) tap_q <= action[22:18];
            spec <= {spec[0] && !issue && tag[3] == pin_in,prefetch};
            if (prefetch) tag <= table_addr;
        end
    end
    assign active = run && base != (compact ? initial_base : {cfg_init_state,4'd0});
    always @(posedge clk) begin
        if (!run || !rst_n || cancel) begin
            pending <= 0;
            event_q <= 0;
            sample_q <= 0;
        end else begin
            pending <= {pending[0],demand};
            if (demand) begin
                event_q <= evt;
                sample_q <= operand;
            end
        end
    end

    wire [8:0] next_base = compact ? action[31:23] : {action[31:27],4'd0};
    wire w_err = compact ? action[20] : action[26];
    wire [2:0] w_pin_cmd = compact ? action[19:17] : action[25:23];
    wire [4:0] w_dtc_tap = compact ? 0 : action[22:18];
    wire [11:0] w_reload = compact ? {1'b0,action[16:6]} : action[17:6];
    wire [2:0]  w_op         = action[5:3];
    wire [2:0]  w_mask       = action[2:0];

    wire [31:0] tx_shifted = cfg_shift_msb_first
        ? {tx_shreg[30:0], 1'b0}
        : {1'b0, tx_shreg[31:1]};
    wire [31:0] rx_shifted = cfg_shift_msb_first
        ? {rx_shreg[30:0], sample_bit}
        : {sample_bit, rx_shreg[31:1]};
    wire auto_stream = compact && desc[7];
    wire [2:0] bit_index = cfg_shift_msb_first ? terminal-phase : phase;
    wire tx_bit = auto_stream ? (!tx_ready || current_tx_byte[bit_index]) :
                  cfg_shift_msb_first ? tx_shreg[cfg_frame_bits - 1] : tx_shreg[0];

    wire [31:0] frame_mask = (32'd1 << cfg_frame_bits) - 32'd1;
    wire [31:0] frame_rx_full = cfg_shift_msb_first
        ? (rx_shreg & frame_mask)
        : ((rx_shreg >> (32 - cfg_frame_bits)) & frame_mask);
    wire [7:0] frame_rx = frame_rx_full[7:0];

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

    wire [7:0] incoming = cfg_shift_msb_first ? rx_shifted[7:0] : rx_shifted[31:24];
    wire match_next = ((incoming ^ desc[55:48]) & desc[63:56]) == 0;
    wire stream_in = auto_stream && w_op == OP_SHIFT_IN_DEC;
    wire stream_out = auto_stream && w_op == OP_SHIFT_OUT_DEC;
    wire boundary = phase == terminal;
    wire tx_pop = retire && tx_ready && (w_op == OP_POP_TX_LOAD ||
                   (boundary && (stream_out || (stream_in && desc[44]))));
    wire rx_write = retire && (w_op == OP_PUSH_RX || w_op == OP_SHIFT_IN_PUSH ||
                     (stream_in && boundary && (!desc[45] || match_next)));

    // Compare the independent decrement and reload candidates in parallel.
    // Decode every stored reload value before the rule is known. The match
    // then selects four flags, not a value that still needs comparing.
    function automatic [3:0] reload_flags;
        input [11:0] word; // action bits 17:6
        input is_compact, fast;
        reg [11:0] value;
        begin
            value = {word[11] && !is_compact, word[10:0]};
            reload_flags = {value == (fast ? 3 : 4), value == (fast ? 2 : 3),
                            value <= (fast ? 1 : 2), value != 0};
        end
    endfunction
    (* keep *) wire [19:0] flags = {reload_flags(table_data[17:6],compact,cfg_fast),
        reload_flags(cam_word[3][17:6],compact,cfg_fast), reload_flags(cam_word[2][17:6],compact,cfg_fast),
        reload_flags(cam_word[1][17:6],compact,cfg_fast), reload_flags(cam_word[0][17:6],compact,cfg_fast)};
    wire [3:0] flag = !select_hot ? flags[19:16] : hit[0] ? flags[3:0] : hit[1] ? flags[7:4] :
                      hit[2] ? flags[11:8] : flags[15:12];
    wire reload = retire && (compact || flag[0]);
    wire [31:0] shifted_frame = cfg_shift_msb_first ? (rx_shifted & frame_mask) :
                               ((rx_shifted >> (32 - cfg_frame_bits)) & frame_mask);
    always @(posedge clk) begin
        if (!rst_n || !run || cancel) timer_armed <= 0;
        else if (retire) timer_armed <= flag[0];
    end
    always @(posedge clk) begin
        if (!rst_n || !run) begin
            timer_is_zero <= 1;
            timer_is_one <= 0;
            timer_is_two <= 0;
            commit_valid <= 0;
        end else begin
            timer_is_zero <= cancel || (reload ? flag[1] : (timer <= 1));
            timer_is_one <= !cancel && (reload ? flag[2] : timer == 2);
            timer_is_two <= !cancel && (reload ? flag[3] : timer == 3);
            commit_valid <= rx_write && !rx_full;
            commit_addr <= rx_wr;
            // Preserve pre-shift pushes in legacy programs.
            commit_data <= stream_in ? incoming :
                compact && w_op==OP_SHIFT_IN_PUSH ? shifted_frame[7:0] : frame_rx;
            if (commit_valid) rx_mem[commit_addr] <= commit_data;
        end
    end
    always @(posedge clk) begin
        if (!run || !rst_n) begin
            base      <= compact ? initial_base : {cfg_init_state,4'd0};
            stride    <= compact ? desc[34:33] : 2'd3;
            phase     <= 0;
            matched   <= 0;
            mask      <= cfg_init_mask;
            pin_v     <= cfg_idle_pin;
            pin_z     <= cfg_idle_z;
            last_in   <= cfg_idle_z ? 1'b1 : cfg_idle_pin;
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
            if (overflow) err_q <= 1'b1;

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

            if (cancel) begin
                base <= abort_base;
                stride <= desc[37:36];
                mask <= desc[46] ? M_PIN : cfg_init_mask;
                pin_v <= cfg_idle_pin;
                pin_z <= 1;
                phase <= 0;
                matched <= 0;
                rx_shreg <= 0;
                tx_shreg <= 0;
                bit_cnt <= 0;
                timer <= 0;
                crc <= 16'hffff;
            end else if (!retire) begin
                timer <= timer_next;
            end else begin
                if (w_err || (rx_write && rx_full) || (w_op == OP_POP_TX_LOAD && !tx_ready)) begin
                    err_q <= 1'b1;
                end
                base <= next_base;
                stride <= compact ? action[22:21] : 2'd3;
                if (stream_in || stream_out) phase <= boundary ? 0 : phase+1'b1;
                if (stream_in) matched <= match_next;
                mask  <= w_mask;
                pin_v <= new_pin_v;
                pin_z <= new_pin_z;
                // Count from the issue edge. A dependent action cannot
                // retire less than three clocks after this one.
                timer <= (w_reload == 0) ? (compact ? 12'd0 : timer_next) :
                         cfg_fast ? w_reload - 12'd1 :
                         (w_reload > 2 ? w_reload - 12'd2 : 12'd0);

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
                            tx_shreg <= {24'b0,tx_mem[tx_rd]};
                        end
                    end
                    OP_LOAD_CNT: begin
                        bit_cnt <= cfg_frame_bits;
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

    assign trace_state=state[1:0];
    always @(posedge clk) begin
        if (!rst_n || clear_cov) cov_bitmap<=0;
        else if (run && retire) cov_bitmap[state]<=1;
        if (!rst_n) fine_command<=0;
        else if (run && retire)
            fine_command<={w_dtc_tap,3'b0}+((sweep[5] && sweep[4:0]==state) ? fine_offset : 8'd0);
    end
    assign pin_out  = pin_v;
    assign pin_oe   = run && cfg_drive && !cfg_oracle_mode && !pin_z;
    assign err_flag = err_q;

    // Compare on the action edge and on every subsequent held cycle.
    // A released open-drain line has no locally driven expected value.
    reg [15:0] cycle_counter;
    reg checking;
    wire update = retire && w_pin_cmd != PIN_HOLD;
    wire next_check = cancel ? 0 : update ? !new_pin_z : checking;
    wire expected = update ? new_pin_v : pin_v;
    assign mismatch = run && cfg_oracle_mode && next_check && !divergence_flag &&
                      (!compare_retire_only || retire) && expected != observe;
    // Lane 1 must cancel a simultaneous lane 0 launch. Resolve both
    // possible input levels in parallel. Do not serialize the pad mux,
    // event encoder, 32-bit hot mux and output command decoder.
    function automatic fails;
        input [2:0] command;
        input check_en, value, released, obs, tx, crc_msb;
        begin
            case (command)
                PIN_HOLD: fails = check_en && value != obs;
                PIN_DRIVE_0: fails = obs;
                PIN_DRIVE_1: fails = !obs;
                PIN_DRIVE_TX_BIT: fails = tx != obs;
                PIN_HI_Z: fails = 0;
                PIN_TOGGLE: fails = !(value && !released) != obs;
                PIN_DRIVE_CRC: fails = crc_msb != obs;
                PIN_OPEN_DRAIN_TX: fails = !tx && obs;
            endcase
        end
    endfunction

    // Precompute all four results. The late pad and peer select
    // one bit together, without adding a cycle to same-edge EQ halt.
    wire [3:0] fault_by_inputs;
    genvar j, level, obs;
    generate for (obs=0;obs<2;obs=obs+1) begin : observations
        wire table_fault = fails(table_data[25:23], checking, pin_v, pin_z, (obs != 0), tx_bit, crc[15]);
        wire [3:0] slot_fault;
        wire [1:0] choice_fault;
        for (j=0;j<4;j=j+1) begin : commands
            assign slot_fault[j] = fails(cam_word[j][25:23], checking, pin_v, pin_z, (obs != 0), tx_bit, crc[15]);
        end
        for (level=0;level<2;level=level+1) begin : lookahead
            wire sample_value = queued ? edge_head : (level != 0);
            wire edge_event = queued || (mask[1] && last_in != (level != 0));
            wire time_event = mask[0] && deadline;
            wire [2:0] code = edge_event ? (sample_value ? E_PIN_RISE : E_PIN_FALL) :
                              time_event ? (bit_cnt == 0 ? E_TIMER_LAST_BIT : E_TIMER_EXPIRED) :
                              !mask[2] ? E_NONE : tx_ready ? E_FIFO_TX_READY :
                              glitch ? E_GLITCH_OR_SKEW : ext_sync ? E_EXT_SYNC : E_NONE;
            wire [8:0] candidate = {state,sample_value,code};
            wire [3:0] match;
            for (j=0;j<4;j=j+1) begin : slots
                assign match[j] = cam_valid[j] && cam_key[j] == candidate;
            end
            wire prediction = spec[1] && tag == candidate && timer_is_zero && !edge_event;
            assign choice_fault[level] = code != E_NONE &&
                (match[0] ? slot_fault[0] : match[1] ? slot_fault[1] :
                 match[2] ? slot_fault[2] : match[3] ? slot_fault[3] :
                 prediction && table_fault);
        end
        for (level=0;level<2;level=level+1) begin : result
            assign fault_by_inputs[2*obs+level] = run && cfg_oracle_mode && !divergence_flag &&
                ((pending[1] && table_fault) || (pending == 0 && choice_fault[level]));
        end
    end endgenerate
    generate if (PRESERVE_FAULT) begin : halt_select
        (* keep *) wire [3:0] outcomes = fault_by_inputs;
        // Compact rules never read pin_in. Reuse their early matches, so that
        // no path crosses this lane through the unused legacy decoder.
        wire quiet_valid = quiet_code != E_NONE && (quiet_code != E_EXT_SYNC || ext_sync);
        (* keep *) wire [3:0] quiet_fault; // {observe, sample}
        (* keep *) wire [7:0] edge_fault;  // {observe, polarity, sample}
        genvar pick;
        for (obs=0;obs<2;obs=obs+1) begin : compact_view
            wire enabled = run && cfg_oracle_mode && !divergence_flag;
            wire row_fault = pending[1] &&
                fails(table_data[19:17], checking, pin_v, pin_z, (obs != 0), tx_bit, crc[15]);
            wire [3:0] rule_fault;
            for (j=0;j<4;j=j+1) begin : rules
                assign rule_fault[j] = fails(cam_word[j][19:17], checking, pin_v, pin_z, (obs != 0), tx_bit, crc[15]);
            end
            for (pick=0;pick<6;pick=pick+1) begin : cases
                wire [3:0] match = pick < 2 ? quiet_match[4*(pick%2) +: 4] : edge_match[4*((pick+2)%4) +: 4];
                wire fault = enabled && (row_fault || (pending == 0 && (pick >= 2 || quiet_valid) &&
                    (match[0] ? rule_fault[0] : match[1] ? rule_fault[1] :
                     match[2] ? rule_fault[2] : match[3] && rule_fault[3])));
                if (pick < 2) begin : no_edge
                    assign quiet_fault[2*obs+pick] = fault;
                end else begin : with_edge
                    assign edge_fault[4*obs+pick-2] = fault;
                end
            end
        end
        wire compact_fault = !abort_event && (edge_now ?
            edge_fault[{observe,late_polarity,late_sample}] : quiet_fault[{observe,late_sample}]);
        assign retire_fault = compact ? compact_fault : outcomes[{observe,pin_in}];
    end else begin : unused_select
        assign retire_fault = compact ? (mismatch && retire) : fault_by_inputs[{observe,pin_in}];
    end endgenerate
    // Continuously prepare the first-fault payload. Only the flag depends
    // on the late comparison. Mask speculative data from all readers.
    reg [31:0] witness_candidate;
    assign witness = divergence_flag ? witness_candidate : 32'd0;
    wire [2:0] checked_event = bypass ? evt : pending[1] ? event_q : E_NONE;
    always @(posedge clk) begin
        if (!run || !rst_n) begin
            cycle_counter <= 0;
            checking <= 0;
            divergence_flag <= 0;
            witness_candidate <= 0;
        end else begin
            cycle_counter <= cycle_counter + 1'b1;
            checking <= next_check;
            if (!divergence_flag)
                witness_candidate <= {cycle_counter,state,checked_event,expected,observe,6'b0};
            if (mismatch) begin
                divergence_flag <= 1;
            end
        end
    end

`ifdef FORMAL
`ifndef TOP_ONLY
    reg past_valid = 0;
    integer slot;
    always @(posedge clk) begin
        if (!past_valid) assume(!rst_n);
        past_valid <= 1;
        if (past_valid) begin
            assert(timer_is_zero == (timer == 0));
            assert(timer_is_one == (timer == 1));
            assert(timer_is_two == (timer == 2));
            if ($past(rst_n && run && rx_write && !rx_full)) begin
                assert(commit_valid && commit_addr == $past(rx_wr));
                assert(commit_data == $past(frame_rx));
                if (rx_rd == commit_addr) assert(rx_data == $past(frame_rx));
            end
            assert(edge_count <= 2);
            assert(pending != 3);
            assert(!(|spec) || pending == 0);
            if (cam_hit) begin
                assert(!request && retire && !spec_hit && action == hot);
                assert((cam_valid[0] && cam_key[0]==key && action==cam_word[0]) ||
                       (cam_valid[1] && cam_key[1]==key && action==cam_word[1]) ||
                       (cam_valid[2] && cam_key[2]==key && action==cam_word[2]) ||
                       (cam_valid[3] && cam_key[3]==key && action==cam_word[3]));
            end
            if (spec_hit) assert(tag==key && timer==0 && !fresh && !queued && retire && !request);
            if (spec[0]) assert(timer==1 && tag[8:4]==state);
            if (spec[1]) assert(timer==0 && tag[8:4]==state && tag[3]==last_in);
            if ($past(rst_n && run && prefetch)) begin
                assert(spec[0] && tag==$past(table_addr));
                assert(tag[2:0]==($past(bit_cnt)==0 ? 5 : 1));
            end
            if ($past(rst_n && run && spec[0] && (tag[3]!=pin_in || issue)))
                assert(!spec[1]);
            if ($past(rst_n && run && (|spec) && !bypass)) begin
                assert(state==$past(state));
                assert(timer==$past(timer_next));
            end
            if ($past(rst_n && run && bypass)) begin
                assert(state==$past(action[31:27]));
                assert(mask==$past(action[2:0]));
                assert(tap_q==$past(action[22:18]));
            end
            if ($past(rst_n && run && fresh && !queued && pending==0))
                assert($past(issue && (cam_hit || demand)));
            if ($past(rst_n && run && save_edge && !overflow)) begin
                assert(edge_count==$past(edge_count)+($past(pop_edge) ? 0 : 1));
                if (edge_count==1) assert(edge_head==$past(pin_in));
                if (edge_count==2) assert(edge_tail==$past(pin_in));
            end
            if ($past(rst_n && run && pop_edge && edge_count==2))
                assert(edge_head==$past(edge_tail));
            if ($past(rst_n && run && queued && !pop_edge))
                assert(queued && edge_head==$past(edge_head));
            if ($past(rst_n && run && demand)) assert(pending[0]);
            if ($past(rst_n && run && pending[0])) assert(pending[1]);
            if ($past(rst_n && run && retire && cfg_fast && w_reload!=0))
                assert(timer==$past(w_reload)-1'b1);
            cover(cam_hit && spec[1] && tag==key);
            if ($past(rst_n && run && retire && !clear_cov))
                assert(cov_bitmap[$past(state)]);
            if ($past(rst_n && run && retire && sweep[5] && sweep[4:0]==state))
                assert(fine_command==$past({w_dtc_tap,3'b0}+fine_offset));
            cover(spec_hit && cfg_fast);
            cover(spec_hit);
            cover(spec[0] && fresh && demand);
            cover(edge_count==2 && pop_edge && save_edge);
            cover(emit_sync && ext_sync);
        end
        // Combinational miter includes arbitrary SRAM data and duplicate CAM keys.
        assert(retire_fault == (mismatch && retire));
        for (slot=0;slot<4;slot=slot+1)
            assert(hit[slot] == (cam_valid[slot] && cam_key[slot] == key));
        if (cfg_oracle_mode) assert(!pin_oe);
        if (past_valid && $past(rst_n && run && divergence_flag)) begin
            assert(divergence_flag);
            assert(witness == $past(witness));
        end
        if (run && queued && pending == 0) begin
            assert(request || cam_hit);
            assert(table_addr[3:0] == {edge_head,edge_head ? E_PIN_RISE : E_PIN_FALL});
        end
        if (past_valid && $past(run && rst_n && pending != 0 && fresh && !queued)) begin
            assert(queued);
            assert(edge_head == $past(pin_in));
        end
        if (past_valid && $past(run && rst_n && overflow)) assert(err_q);
        cover(past_valid && rst_n && run && cfg_oracle_mode && divergence_flag && witness != 0);
        cover(past_valid && rst_n && run && request && queued);
        cover(past_valid && rst_n && run && overflow);
    end
`endif
`endif
    wire _unused = &{desc[6:1],desc[15:8],desc[39:38],desc[42:40],desc[47],shifted_frame[31:8],w_dtc_tap,frame_rx_full[31:8],1'b0};

`ifdef COMPACT_FORMAL
    // The host can only program a descriptor while halted.
    reg seen = 0;
    reg [1:0] outstanding;
    reg [2:0] model_pin;
    integer rule;
    wire [31:0] instruction = pending[1] ? table_data :
        hit[0] ? cam_word[0] : hit[1] ? cam_word[1] : hit[2] ? cam_word[2] : cam_word[3];
    wire [8:0] linear = (base & ~(stride==3 ? 9'd15 : stride==2 ? 9'd3 :
                              stride==1 ? 9'd1 : 9'd0)) |
            (stride==3 ? {5'd0,selected_bit,evt} : stride==2 ? {7'd0,evt[0],selected_bit} :
             stride==1 ? {8'd0,selected_bit} : 9'd0);
    wire [1:0] held = {pin_z,pin_v};
    wire [1:0] ref_result = model_pin==1 ? 0 : model_pin==2 ? 1 :
        model_pin==3 ? {1'b0,tx_bit} : model_pin==4 ? {1'b1,pin_v} :
        model_pin==5 ? {1'b0,pin_z || !pin_v} : model_pin==6 ? {1'b0,crc[15]} :
        model_pin==7 ? {tx_bit,1'b0} : held;
    always @* model_pin = instruction[19:17];
    always @(posedge clk) begin
        seen <= 1;
        if (!seen) assume(!rst_n);
        assume(descriptor[0]);
        if (seen && run && $past(run)) assume($stable(descriptor));
        if (!rst_n || !run || abort_event) outstanding <= 0;
        else outstanding <= {outstanding[0],request};
        if (seen) begin
            assert(retire_fault == (mismatch && retire));
            for (rule=0;rule<4;rule=rule+1)
                assert(cancel || hit[rule] == (cam_valid[rule] && cam_key[rule] == key));
            assert(pending == outstanding);
            assert(!prefetch);
            assert(!cfg_oracle_mode || !pin_oe);
            assert(edge_count<=2);
            if (issue) begin
                assert(table_addr==linear);
                assert(request == !(|hit));
            end
            if (abort_event) assert(!retire && !request && !rx_write && !tx_pop);
            if ($past(run && rst_n && abort_event)) begin
                assert(base==$past(abort_base) && stride==$past(desc[37:36]));
                assert(pin_z && !pending && !edge_count && !phase && !timer);
            end
            if ($past(run && rst_n && retire)) begin
                assert(base==$past(instruction[31:23]));
                assert(stride==$past(instruction[22:21]));
                assert(mask==$past(instruction[2:0]));
                assert(timer_armed==$past(|instruction[16:6]));
                if (!$past(|instruction[16:6])) assert(!timer && !deadline);
                if ($past(instruction[5:3]==6))
                    assert(commit_data==$past(shifted_frame[7:0]));
                assert(held==$past(ref_result));
                assert(pin_out==$past(ref_result[0]));
                assert(pin_oe==(run && cfg_drive && !cfg_oracle_mode && !$past(ref_result[1])));
            end
            if ($past(run && rst_n && divergence_flag))
                assert(divergence_flag && witness==$past(witness));
            if ($past(run && rst_n && !retire && !cancel)) assert(held==$past(held));
            cover(rst_n && run && cam_hit && stride==2);
            cover(rst_n && run && abort_event && pending[1]);
            cover(run && retire && stride==1 && base>255);
        end
    end
`endif
endmodule

`default_nettype wire
