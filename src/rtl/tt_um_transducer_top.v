`timescale 1ns / 1ps
`default_nettype none
// Synchronous host. See docs/info.md for the pin-level transaction format.
module tt_um_transducer_top (
    input wire [7:0] ui_in, uio_in,
    output wire [7:0] uo_out, uio_out, uio_oe,
    input wire ena, clk, rst_n
);
    wire [3:0] pads = {uio_in[5],uio_in[2:0]};
    wire cmd = uio_in[7] && uio_in[6];
    wire data = uio_in[7] && !uio_in[6];
    wire [3:0] op = ui_in[7:4];
    localparam STOP=4'h0, GO=4'h1, CONFIG=4'h2, WRITE=4'h3,
               PUSH=4'h4, POP=4'h5, STATUS=4'h6, CAM=4'h7, LINK=4'hc, EQ=4'hd, READ=4'he;
    reg run;
    // Halted writes and running FIFO pushes each get their own copy of the
    // host byte. The input pins then only drive the packet and reply logic.
    (* keep *) wire [7:0] cfg_byte = ui_in & {8{!run}};
    (* keep *) wire [7:0] fifo_byte = ui_in & {8{run}};
    reg [1:0] cfg_pe_pin_sel;
    reg pe_arm;
    (* async_reg = "true" *) reg pe_meta, pe_sample;
    wire [15:0] pe_period;
    wire pe_locked, pe_idle_level, pe_harmonic_warn, pe_timeout, pe_overrun;
    wire pe_start = cmd && ui_in[7:3] == 5'b11110;
    always @(posedge clk) begin
        pe_meta <= pads[cfg_pe_pin_sel];
        pe_sample <= pe_meta;
        if (!rst_n) begin
            pe_arm <= 0;
            cfg_pe_pin_sel <= 0;
        end else if (pe_start) begin
            pe_arm <= !ui_in[2];
            cfg_pe_pin_sel <= ui_in[1:0];
        end
    end
    tt_period_estimator pe(.clk(clk),.rst_n(rst_n),.clear(pe_start),.arm(pe_arm),
        .pin_in(pe_sample),.pe_locked(pe_locked),.pe_period(pe_period),
        .pe_idle_level(pe_idle_level),.pe_harmonic_warn(pe_harmonic_warn),
        .pe_timeout(pe_timeout),.pe_overrun(pe_overrun));
    reg [3:0] pending_op;
    reg [3:0] select_lane;
    reg [2:0] left;
    reg [39:0] payload;
    reg [21:0] cfg [0:3];
    reg [5:0] link_cfg [0:3];
    wire [3:0] lane_emit_sync, mismatch, retire_fault;
    // Capture independent byte candidates on the read edge. The last
    // selection uses registered address bits, preserving same-edge replies.
    reg [7:0] reply,cmd_reply,prefix_reply,csr_low,csr_high,csr_diag;
    reg [7:0] reply_index;
    reg csr_selected;
    wire [7:0] live_status,live_rx;
    reg [7:0] reply_bus;
    always @* begin
        reply_bus=cmd_reply;
        if(csr_selected) case(reply_index)
            8,9,10,11,12,13,14,15: reply_bus=csr_low;
            20,21,22,23,24,25,26,27: reply_bus=reply;
            28,29,30,31: reply_bus=csr_high;
            41,42,43,44,45,46: reply_bus=csr_diag;
            49: reply_bus=live_status;
            51: reply_bus=live_rx;
            default: reply_bus=prefix_reply;
        endcase
    end
    reg show_reply;
    wire [3:0] ready,valid,err,diverged,drive,pin,active,request;
    wire [7:0] rx [0:3];
    wire [31:0] witness [0:3];
    wire [8:0] lookup [0:3];
    wire [31:0] word [0:3];
    wire [7:0] status = {run,|diverged,err[1:0],valid[1:0],ready[1:0]};
    wire [3:0] codec_ready, codec_valid, codec_data, codec_bad, codec_on;
    wire [7:0] stream={codec_valid,codec_data};
    assign uo_out = show_reply ? reply_bus : run && |codec_on && !uio_in[7] ? stream : status;
    wire last = data && left == 1;
    wire write = !run && last && pending_op == WRITE;
    wire cam_write = !run && last && pending_op == CAM;
    wire link_write = !run && last && pending_op == LINK;
    wire config_write = !run && last && pending_op == CONFIG;
    wire [21:0] new_cfg = {cfg_byte[5:0], payload[39:24]};
    wire push = run && last && pending_op == PUSH;
    wire [3:0] pop = (run && cmd && op == POP) ? ui_in[3:0] : 4'd0;
    wire [1:0] lane_sel = ui_in[3] ? 3 : ui_in[2] ? 2 : ui_in[1] ? 1 : 0;
    wire [31:0] selected = witness[lane_sel];

    // D1 streams a symbol on each clock (resident CAM). D3 spaces
    // launches three clocks apart for cold SRAM hypotheses.
    reg cfg_lfsr_en, paced;
    reg [15:0] cfg_lfsr_seed, cfg_lfsr_poly, cfg_eq_budget;
    reg [15:0] lfsr, steps, failure_base;
    // The late mismatch only drives one local FF. Forward its increment
    // on reads, including the read immediately following a fault.
    reg failure_pending;
    wire [15:0] failures=failure_pending && !(&failure_base) ? failure_base+1'b1 : failure_base;
    reg [15:0] cooldown, cfg_spacing;
    wire [4:0] tap [0:3];
    reg sent;
    wire csr = last && pending_op==EQ && select_lane[3];
    wire csr_write=csr && !select_lane[2];
    wire [7:0] index=payload[39:32];
    wire eq_load = !run && last && pending_op == EQ && !select_lane[2] && !select_lane[3];
    reg [63:0] prefix;
    reg [6:0] prefix_len, used;
    reg [31:0] seed32, random32;
    reg wide;
    // Fetch the next prefix bit during the preceding symbol. GO samples
    // the stopped configuration. A paced stall or halt holds both registers.
    reg in_prefix, prefix_head;
    wire [6:0] next_used=used+1'b1;
    wire symbol=wide ? (in_prefix ? prefix_head : random32[0]) : lfsr[0];
    reg [3:0] trace_mode;
    // Synchronize shared inputs once. Preserve the previous level to
    // detect a transition only after both synchronization stages.
    // Every lane keeps its own second stage. All copies sample one first
    // stage, which has a full clock to settle.
    (* async_reg = "true" *) reg [5:0] pad_meta;
    always @(posedge clk) pad_meta <= uio_in[5:0];
    reg [8:0] post_depth, ptr, remaining;
    reg triggered, frozen;
    reg [7:0] cycle_low;
    reg [7:0] read_addr;
    wire [7:0] states;
    // Sample all fields together. STOP drains the final valid sample.
    // Trigger, pointer and write enable all refer to the same staged word.
    reg trace_valid;
    reg [31:0] trace_word;
    wire [3:0] recording={4{trace_valid && !frozen && !write}} & trace_mode;
    wire trigger=|trace_word[15:12];
    always @(posedge clk) begin
        trace_valid<=rst_n && run;
        trace_word<={uio_in,states,mismatch,lane_emit_sync,cycle_low};
    end
    wire [31:0] coverage [0:3];
    wire [7:0] fine [0:3];
    wire [15:0] sums [0:3];
    wire [7:0] extra [0:3];
    wire [1:0] bank=select_lane[1:0];
    // Dedicated two-byte streaming FIFO. CSR 50 writes can overlap serialization.
    reg [6:0] live_cfg;
    reg [7:0] live_period, live_format;
    reg [15:0] live_seed, live_poly;
    reg [2:0] live_limit;
    // Decode on the same edge as the mode writes, like peer_select below.
    // Both flags equal their combinational definitions on every clock.
    reg live_on, live_run;
    wire live_write = !run && csr_write && bank==0;
    wire live_next = |(live_write && index==47 ? cfg_byte[6:0] : live_cfg);
    wire live_trace = live_write && index==34 ? cfg_byte[0] : trace_mode[0];
    always @(posedge clk) begin
        live_on <= rst_n && live_next && !live_trace;
        if (!rst_n || (cmd && op==STOP)) live_run <= 0;
        else if (cmd && op==GO) live_run <= live_on;
    end
    wire live_bit;
    always @(posedge clk) begin
        if (!rst_n) begin
            live_cfg<=0;
            live_period<=0;
            live_seed<=0; live_poly<=0; live_format<=0; live_limit<=0;
        end else if (!run && csr_write && bank==0) begin
            if (index==47) live_cfg<=cfg_byte[6:0];
            if (index==48) live_period<=cfg_byte;
            if (index==60) live_format<=cfg_byte;
            if (index==61) live_seed[7:0]<=cfg_byte;
            if (index==62) live_seed[15:8]<=cfg_byte;
            if (index==63) live_poly[7:0]<=cfg_byte;
            if (index==64) live_poly[15:8]<=cfg_byte;
            if (index==65) live_limit<=cfg_byte[2:0];
        end
    end
    tt_live stream_tx(clk,rst_n,live_run,csr_write && bank==0 && index==50,
        fifo_byte,live_cfg[6:0],live_period,live_format[7],live_format[6],
        live_format[5],live_format[4],live_limit,live_format[3:0],live_poly,live_seed,
        live_bit,live_rx,live_status);
    wire sc_pad,sc_oe,cfg_subcycle_en,cfg_deskew_en,sc_busy,sc_valid,sc_error;
    wire [8:0] cal_taps_per_clk;
    wire [7:0] deskew_offset_taps;
    wire deskew_sat_flag;
    wire [5:0] sc_selected;
    // Gate 1 digital control. Keep CSR readback addresses deterministic.
    assign sc_pad = pin[0];
    assign sc_oe = drive[0];
    assign {cfg_subcycle_en,cfg_deskew_en,sc_busy,sc_valid,sc_error} = 5'd0;
    assign cal_taps_per_clk = 9'd0;
    assign deskew_offset_taps = 8'd0;
    assign deskew_sat_flag = 1'b0;
    assign sc_selected = 6'd0;
    wire [31:0] trace_data=word[bank];
    always @(posedge clk) begin
        if(!rst_n) begin
            prefix<=0; prefix_len<=0; wide<=0; seed32<=1;
            post_depth<=0; read_addr<=0;
        end else if(csr_write) begin
            if(!run) begin
                if(index<8) prefix[index[2:0]*8 +: 8]<=cfg_byte;
                if(index==8) begin
                    wide<=cfg_byte[7];
                    prefix_len<=cfg_byte[6:0]>64 ? 7'd64 : cfg_byte[6:0];
                end
                if(index[7:2]==3) seed32[index[1:0]*8 +: 8]<=cfg_byte;
                if(index==16) post_depth[7:0]<=cfg_byte;
                if(index==17) post_depth[8]<=cfg_byte[0];
            end
            if(index==18) read_addr[7:0]<=ui_in;

        end
        if(!rst_n || !run) begin
            ptr<=0; remaining<=0; triggered<=0; frozen<=0; cycle_low<=0;
        end else if(!trace_valid) begin
            cycle_low<=1;
        end else if(|recording) begin
            cycle_low<=cycle_low+1'b1;
            ptr<=ptr+1'b1;
            if(!triggered && trigger) begin
                triggered<=1; remaining<=post_depth; frozen<=post_depth==0;
            end else if(triggered) begin
                remaining<=remaining-1'b1;
                frozen<=remaining==1;
            end
        end
    end
    wire interval_load = !select_lane[3] && !run && last && pending_op == EQ && select_lane[2];
    wire halt_eq = diverged[1] || retire_fault[1];
    // Lane 1's verdict is the only late term.
    (* keep *) wire launch_ready = run && cfg_lfsr_en && (in_prefix || steps < cfg_eq_budget) && cooldown == 0;
    wire launch = launch_ready && !halt_eq;
    // Finish both increments early, so launch is an enable and not a carry.
    (* keep *) wire [15:0] steps_next = steps + 1'b1;
    (* keep *) wire [15:0] cooldown_next = launch_ready ? (paced ? cfg_spacing - 1'b1 : 16'd0) :
                                           cooldown != 0 ? cooldown - 1'b1 : 16'd0;
    wire [63:0] counters = {failures,lfsr,cfg_lfsr_seed,steps};
    always @(posedge clk) begin
        if (!rst_n) cfg_spacing <= 3;
        else if (interval_load) cfg_spacing <= {cfg_byte,payload[39:32]} < 3 ? 16'd3 : {cfg_byte,payload[39:32]};
        if (!rst_n) begin
            cfg_lfsr_en <= 0;
            paced <= 0;
            cfg_lfsr_seed <= 1;
            cfg_lfsr_poly <= 16'hb400;
            cfg_eq_budget <= 0;
        end else if (eq_load) begin
            cfg_lfsr_en <= select_lane[0];
            paced <= select_lane[1];
            cfg_lfsr_seed <= payload[15:0];
            cfg_lfsr_poly <= payload[31:16];
            cfg_eq_budget <= {cfg_byte,payload[39:32]};
        end
        if (!rst_n || !run) begin
            lfsr <= eq_load ? payload[15:0] : cfg_lfsr_seed;
            used<=0; random32<=seed32;
            in_prefix<=wide && prefix_len!=0;
            prefix_head<=prefix[0];
            steps <= 0;
            cooldown <= 0;
            sent <= 0;
        end else begin
            sent <= launch;
            if (launch) begin
                if(in_prefix) begin
                    used<=next_used;
                    prefix_head<=prefix[next_used[5:0]];
                    in_prefix<=next_used<prefix_len;
                end
                else begin
                    steps <= steps_next;
                    random32<=(random32>>1) ^ (random32[0] ? 32'h80200003 : 32'd0);
                    lfsr <= (lfsr >> 1) ^ (lfsr[0] ? cfg_lfsr_poly : 16'b0);
                end
            end
            // Ready implies a zero count, so a halted launch leaves it at zero.
            cooldown <= launch_ready && halt_eq ? 16'd0 : cooldown_next;
        end
        if (!rst_n || (!run && cmd && ui_in == 8'he8)) begin
            failure_base<=0; failure_pending<=0;
        end else begin
            failure_base<=failures;
            failure_pending<=mismatch[1];
        end
    end
    always @(posedge clk) begin
        if (!rst_n) begin
            run <= 0;
            left <= 0;
            pending_op <= 0;
            payload <= 0;
            select_lane <= 0;
            show_reply <= 0;
            cmd_reply <= 0; csr_selected<=0;
        end else if (cmd) begin
            // Any command aborts a partial packet. A write takes effect
            // only on the sixth data byte while halted.
            pending_op <= op; csr_selected<=0;
            select_lane <= ui_in[3:0];
            left <= 0;
            show_reply <= 0;
            case (op)
                STOP: run <= 0;
                GO: run <= 1;
                CONFIG: if (!run) left <= 3;
                LINK: if (!run) left <= 1;
                WRITE,CAM: if (!run) left <= 6;
                EQ: if(ui_in[3]) left<=ui_in[2] ? 1 : 2;
                    else if (!run) left <= ui_in[2] ? 2 : 6;
                PUSH: if (run) left <= 1;
                POP: begin
                    cmd_reply <= rx[lane_sel];
                    show_reply <= 1;
                end
                STATUS: begin
                    show_reply <= ui_in[2];
                    cmd_reply <= {run,|diverged,err[3:2],valid[3:2],ready[3:2]};
                end
                4'hf: begin
                    show_reply <= ui_in[3];
                    case (ui_in[1:0])
                        0: cmd_reply <= pe_period[7:0];
                        1: cmd_reply <= pe_period[15:8];
                        default: cmd_reply <= {3'b0,pe_locked,pe_idle_level,pe_harmonic_warn,
                                           pe_timeout,pe_overrun};
                    endcase
                end
                READ: begin
                    show_reply <= 1;
                    cmd_reply <= ui_in[3] ? {3'b0,tap[ui_in[1:0]]} : counters[ui_in[2:0]*8 +: 8];
                end
                4'h8,4'h9,4'ha,4'hb: begin
                    cmd_reply <= selected[ui_in[5:4]*8 +: 8];
                    show_reply <= 1;
                end
                default: left <= 0;
            endcase
        end else if (data && left != 0) begin
            if(csr && select_lane[2]) begin
                show_reply<=1;
                csr_selected<=1; reply_index<=ui_in;
                prefix_reply<=prefix[ui_in[2:0]*8 +: 8];
                if(ui_in[3]) reply<=coverage[bank][ui_in[1:0]*8 +: 8];
                else reply<=trace_data[ui_in[1:0]*8 +: 8];
                if(ui_in[2]) csr_low<=seed32[ui_in[1:0]*8 +: 8];
                else case(ui_in[1:0])
                    0: csr_low<={wide,prefix_len};
                    1: csr_low<={1'b0,used};
                    2: csr_low<=ptr[7:0];
                    3: csr_low<={5'b0,frozen,triggered,ptr[8]};
                endcase
                case(ui_in[1:0])
                    0: csr_high<=fine[bank];
                    1: csr_high<=sums[bank][7:0];
                    2: csr_high<=sums[bank][15:8];
                    3: csr_high<=extra[bank];
                endcase
                case(ui_in[2:0])
                    1: csr_diag<=0;
                    2: csr_diag<=0;
                    3: csr_diag<={1'b0,cal_taps_per_clk[8],deskew_sat_flag,sc_error,sc_valid,sc_busy,cfg_deskew_en,cfg_subcycle_en};
                    4: csr_diag<=cal_taps_per_clk[7:0];
                    5: csr_diag<=deskew_offset_taps;
                    default: csr_diag<={2'd0,sc_selected};
                endcase
            end
            payload <= {ui_in,payload[39:8]};
            left <= left - 1'b1;
        end
    end

    // All macro control, data and address pins are flops or constants.
    reg [3:0] men, wen, ren;
    reg [8:0] addr [0:3];
    reg [31:0] wdata [0:3];
    RM_IHPSG13_1P_512x32_c2_bm_bist sram0 (
        .A_CLK(clk), .A_MEN(men[0]), .A_WEN(wen[0]), .A_REN(ren[0]),
        .A_ADDR(addr[0]), .A_DIN(wdata[0]), .A_DOUT(word[0]),
        .A_BM(32'hffffffff), .A_DLY(1'b1),
        .A_BIST_CLK(1'b0), .A_BIST_EN(1'b0), .A_BIST_MEN(1'b0),
        .A_BIST_REN(1'b0), .A_BIST_WEN(1'b0), .A_BIST_ADDR(9'd0),
        .A_BIST_DIN(32'd0), .A_BIST_BM(32'd0)
    );
    RM_IHPSG13_1P_512x32_c2_bm_bist sram1 (
        .A_CLK(clk), .A_MEN(men[1]), .A_WEN(wen[1]), .A_REN(ren[1]),
        .A_ADDR(addr[1]), .A_DIN(wdata[1]), .A_DOUT(word[1]),
        .A_BM(32'hffffffff), .A_DLY(1'b1),
        .A_BIST_CLK(1'b0), .A_BIST_EN(1'b0), .A_BIST_MEN(1'b0),
        .A_BIST_REN(1'b0), .A_BIST_WEN(1'b0), .A_BIST_ADDR(9'd0),
        .A_BIST_DIN(32'd0), .A_BIST_BM(32'd0)
    );

    RM_IHPSG13_1P_512x32_c2_bm_bist sram2 (
        .A_CLK(clk), .A_MEN(men[2]), .A_WEN(wen[2]), .A_REN(ren[2]),
        .A_ADDR(addr[2]), .A_DIN(wdata[2]), .A_DOUT(word[2]),
        .A_BM(32'hffffffff), .A_DLY(1'b1),
        .A_BIST_CLK(1'b0), .A_BIST_EN(1'b0), .A_BIST_MEN(1'b0),
        .A_BIST_REN(1'b0), .A_BIST_WEN(1'b0), .A_BIST_ADDR(9'd0),
        .A_BIST_DIN(32'd0), .A_BIST_BM(32'd0)
    );
    RM_IHPSG13_1P_512x32_c2_bm_bist sram3 (
        .A_CLK(clk), .A_MEN(men[3]), .A_WEN(wen[3]), .A_REN(ren[3]),
        .A_ADDR(addr[3]), .A_DIN(wdata[3]), .A_DOUT(word[3]),
        .A_BM(32'hffffffff), .A_DLY(1'b1),
        .A_BIST_CLK(1'b0), .A_BIST_EN(1'b0), .A_BIST_MEN(1'b0),
        .A_BIST_REN(1'b0), .A_BIST_WEN(1'b0), .A_BIST_ADDR(9'd0),
        .A_BIST_DIN(32'd0), .A_BIST_BM(32'd0)
    );

    // Decode on the same edge as each mode write. Only a local 4:1
    // selector remains between the peer sources and the receive engines.
    reg [1:0] peer_select;
    wire peer_core, peer_tx, peer_mode;
    wire next_eq = eq_load ? select_lane[0] : cfg_lfsr_en;
    wire next_trace = csr_write && bank==0 && index==34 ? ui_in[0] : trace_mode[0];
    wire next_codec = csr_write && bank==0 && index==35 ? ui_in[7] : peer_mode;
    always @(posedge clk) begin
        if (!rst_n) peer_select <= 0;
        else if (!run)
            peer_select <= !next_eq ? 2'd0 : next_trace ? 2'd1 :
                           next_codec ? 2'd2 : 2'd1;
    end
    genvar i;
    generate for (i=0; i<4; i=i+1) begin : lanes
        wire [19:0] c = cfg[i][19:0];
        wire wr = write && select_lane[i];
        wire mine=csr_write && bank==i;
        reg [7:0] offset, mode;
        reg [5:0] sweep;
        reg [15:0] poly,init_crc;
        wire replay=mine && index==19 && trace_mode[i] && frozen;
        // GO and STOP change local run on the same edge as global run.
        // Mode CSRs are writable only while stopped.
        reg lane_run;
        always @(posedge clk) begin
            if (!rst_n || (cmd && op==STOP)) lane_run <= 0;
            else if (cmd && op==GO) lane_run <= !trace_mode[i];
        end
        wire access=request[i] || replay;
        always @(posedge clk) begin
            wdata[i]<=recording[i] ? trace_word : {ui_in,payload[39:16]};
            if(!rst_n) begin
                offset<=0; sweep<=0; mode<=0; poly<=16'h1021; init_crc<=16'hffff;
                trace_mode[i]<=0;
            end else if(mine) begin
                if(index==32) offset<=ui_in;
                if(index==33) sweep<=ui_in[5:0];
                if(!run) case(index)
                    34: trace_mode[i]<=cfg_byte[0];
                    35: mode<=cfg_byte;
                    36: poly[7:0]<=cfg_byte;
                    37: poly[15:8]<=cfg_byte;
                    38: init_crc[7:0]<=cfg_byte;
                    39: init_crc[15:8]<=cfg_byte;
                    default: ;
                endcase
            end
        end
        // 52 control, 53 selectors, 54 start, 55 abort, 56 descriptors,
        // 57 predicate controls, 58 value, 59 mask. Halt-only programming.
        reg [63:0] program_cfg;
        always @(posedge clk) begin
            // A new CONFIG starts a fresh image, including legacy reloads.
            if (!rst_n || (config_write && select_lane[i] && new_cfg[12:8] != 0))
                program_cfg <= 0;
            else if (!run && mine && index >= 52 && index <= 59)
                program_cfg[{index[2:0] ^ 3'd4,3'b000} +: 8] <= cfg_byte;
        end
        wire [2:0] edge_src = program_cfg[10:8];
        wire [2:0] abort_src = program_cfg[13:11];
        wire [2:0] sample_src = program_cfg[42:40];
        reg [5:0] sync_q, last_q;
        (* keep *) always @(posedge clk) sync_q <= pad_meta;
        (* keep *) always @(posedge clk) last_q <= sync_q;
        wire [7:0] levels = {1'b1,1'b0,sync_q};
        wire [7:0] previous = {1'b1,1'b0,last_q};
        wire gate_level = levels[abort_src];
        wire changed = gate_level ^ previous[abort_src];
        wire qualified = !program_cfg[4] || (levels[edge_src] && previous[edge_src]);
        wire abort_now = program_cfg[1] && qualified &&
                         (program_cfg[3] || changed) && gate_level == program_cfg[2];
        wire arm = program_cfg[5] && changed && gate_level != program_cfg[2] && qualified;
        wire level = levels[edge_src];
        wire transition = level ^ previous[edge_src];
        wire edge_trigger = transition || arm;
        wire polarity = arm ? program_cfg[6] : level;
        wire stimulus = pads[c[19:18]];
        // Optional independent synchronous target response for shadow queries.
        // Pad 3 already maps to UIO5. Decode the static selector first.
        (* keep *) wire [1:0] monitor_select = c[19:18] | {2{cfg[i][21]}};
        wire observe = pads[monitor_select];
        (* async_reg = "true" *) reg meta, sampled;
        always @(posedge clk) begin
            if (!rst_n) begin
                link_cfg[i] <= 0;
                cfg[i] <= 22'h008800; // released output, width 8
                men[i] <= 0;
                wen[i] <= 0;
                ren[i] <= 0;
                addr[i] <= 0;
                meta <= 1;
                sampled <= 1;
            end else begin
                if (link_write && select_lane[i]) link_cfg[i] <= cfg_byte[5:0];
                if (config_write && select_lane[i] && new_cfg[12:8] != 0)
                    cfg[i] <= new_cfg;
                meta <= stimulus;
                sampled <= meta;
                men[i] <= wr || access || recording[i];
                wen[i] <= wr || recording[i];
                ren[i] <= access;
                addr[i] <= wr ? payload[8:0] : recording[i] ? ptr :
                           replay ? {ui_in[0],read_addr[7:0]} : lookup[i];
            end
        end
        wire eq_driver = cfg_lfsr_en && i == 0;
        wire [3:0] peer_inputs = {sampled,peer_tx,peer_core,sampled};
        wire input_level = eq_driver ? symbol :
            (i == 1 || i == 2) ? peer_inputs[peer_select] : sampled;
        wire token = |(lane_emit_sync & link_cfg[i][5:2]);
        wire ext = eq_driver ? launch : (cfg_lfsr_en && i == 1) ? sent : token;
        wire core_pin, core_drive, serial, valid_bit, decoded_bit;
        reg tx_sample, rx_sample, rx_strobe;
        assign codec_data[i]=rx_sample;
        assign codec_valid[i]=rx_strobe;
        always @(posedge clk) begin
            if(!rst_n || !run) begin
                tx_sample<=1; rx_sample<=0; rx_strobe<=0;
            end else if(!uio_in[7] && ui_in[4+i]) begin
                tx_sample<=serial; rx_sample<=decoded_bit; rx_strobe<=valid_bit;
            end
        end
        if (i == 0) begin : peer_sources
            assign peer_core = live_on ? live_bit : core_pin;
            assign peer_tx = live_on ? live_bit : tx_sample;
            assign peer_mode = mode[7];
        end
        assign codec_on[i]=mode[7] && !trace_mode[i];
        assign extra[i]={4'd0,codec_ready[i],codec_valid[i],codec_data[i],codec_bad[i]};
        tt_codec conditioner(clk,rst_n,lane_run,!uio_in[7] && ui_in[4+i],
            ui_in[i],sampled,mode,poly,init_crc,serial,codec_ready[i],
            decoded_bit,valid_bit,codec_bad[i],sums[i]);
        assign drive[i]=(codec_on[i] || (i==0 && live_on)) ? run && c[16] && !c[17] : core_drive;
        assign pin[i]=(i==0 && live_on) ? live_bit : codec_on[i] ? tx_sample : core_pin;
        tt_lane #(.PRESERVE_FAULT(i == 1), .ENABLE_STRIDE(1)) core (
            .descriptor(program_cfg), .edge_valid(edge_trigger), .edge_polarity(polarity),
            .edge_sample(levels[sample_src]), .abort_event(abort_now),
            .clk(clk), .rst_n(rst_n), .run(lane_run),
            .trace_state(states[2*i +: 2]),.fine_command(fine[i]),.cov_bitmap(coverage[i]),
            .clear_cov(mine && index==40),.sweep(sweep),.fine_offset(offset),
            .cfg_fast(link_cfg[i][0]), .cfg_emit(link_cfg[i][1]),
            .tap_q(tap[i]), .emit_sync(lane_emit_sync[i]), .cam_write(cam_write && select_lane[i]),
            .cam_slot(payload[11:10]), .cam_valid_in(payload[9]),
            .cam_key_in(payload[8:0]), .cam_word_in({cfg_byte,payload[39:16]}),
            .cfg_init_state(c[4:0]), .cfg_init_mask(c[7:5]),
            .cfg_frame_bits(c[12:8]), .cfg_shift_msb_first(c[13]),
            .cfg_idle_pin(c[14]), .cfg_idle_z(c[15]),
            .cfg_drive(c[16]), .cfg_oracle_mode(c[17]),
            .pin_in(input_level),
            .compare_retire_only(cfg_lfsr_en && i == 1),
            .mismatch(mismatch[i]), .retire_fault(retire_fault[i]), .observe(observe),
            .pin_out(core_pin), .pin_oe(core_drive),
            .request(request[i]), .table_addr(lookup[i]), .table_data(word[i]),
            .tx_push(push && select_lane[i]), .tx_data(fifo_byte),
            .tx_not_full(ready[i]), .rx_pop(pop[i]), .rx_data(rx[i]),
            .rx_valid(valid[i]), .err_flag(err[i]), .active(active[i]),
            .divergence_flag(diverged[i]), .witness(witness[i]),
            .ext_sync(ext), .glitch(1'b0)
        );
    end endgenerate

    // Optional active-low frame select follows the selected lane's state.
    wire [3:0] cs_en = {cfg[3][20] && !cfg[3][17],cfg[2][20] && !cfg[2][17],
                        cfg[1][20] && !cfg[1][17],cfg[0][20] && !cfg[0][17]};
    // Lane 2 takes the IRQ pad when explicitly enabled. Lane 3 shares
    // the synchronous response pad. Disable lane 3 for split monitoring.
    wire use2 = (cfg[2][16] && !cfg[2][17]);
    assign uio_oe = {2'b00,drive[3],use2 ? drive[2] : !cfg[2][17],run && |cs_en,drive[1],1'b0,sc_oe};
    assign uio_out = {2'b00,pin[3],use2 ? pin[2] : |diverged,~|(active & cs_en),pin[1],1'b0,sc_pad};
`ifdef FORMAL
    reg past_valid = 0;
    always @(posedge clk) if (past_valid) begin
        if(!cfg_subcycle_en) assert(uio_out[0]==pin[0] && uio_oe[0]==drive[0]);
        assert(peer_select == (!cfg_lfsr_en ? 2'd0 : codec_on[0] ? 2'd2 : 2'd1));
        assert(lanes[1].input_level == (cfg_lfsr_en ? pin[0] : lanes[1].sampled));
        assert(lanes[2].input_level == (cfg_lfsr_en ? pin[0] : lanes[2].sampled));
        assert(live_on == (|live_cfg && !trace_mode[0]));
        assert(live_run == (run && live_on));
        assert(lanes[0].sync_q == lanes[1].sync_q && lanes[0].sync_q == lanes[2].sync_q &&
               lanes[0].sync_q == lanes[3].sync_q);
        assert(lanes[0].lane_run == (run && !trace_mode[0]));
        assert(lanes[1].lane_run == (run && !trace_mode[1]));
        assert(lanes[2].lane_run == (run && !trace_mode[2]));
        assert(lanes[3].lane_run == (run && !trace_mode[3]));
    end
    always @(posedge clk) begin
        // Defense in depth: the final decode must stay inhibited on RUN
        // even for an arbitrary power-on/invalid packet register image.
        if (run) assert(!write);
        if (!past_valid) assume(!rst_n);
        past_valid <= 1;
        if (past_valid) begin
            // WEN is a registered macro pin. It must have been authorized
            // by the previous edge's complete final WRITE payload byte.
            assert(!run || (wen & ~trace_mode)==0);
            assert((wen & ~men) == 0 && (wen & ren) == 0);
            assert(wen == (($past(rst_n && !run && uio_in[7] && !uio_in[6] &&
                    pending_op == 4'h3 && left == 1) ? $past(select_lane) : 4'b0) | ($past(rst_n) ? $past(recording) : 4'd0)));
            if (cfg[0][17]) assert(!uio_oe[0]);
            if (cfg[1][17]) assert(!uio_oe[2]);
            if (cfg[2][17]) assert(!uio_oe[4]);
            if (cfg[3][17]) assert(!uio_oe[5]);
            if (diverged[1] || mismatch[1]) assert(!launch);
            if ($past(rst_n && run && cfg_lfsr_en && (mismatch[1] || diverged[1]))) begin
                assert(diverged[1]);
                assert(steps==$past(steps) && lfsr==$past(lfsr));
                assert(used==$past(used) && random32==$past(random32));
                assert(prefix==$past(prefix) && prefix_len==$past(prefix_len));
                assert(seed32==$past(seed32));
                assert(cfg_lfsr_seed==$past(cfg_lfsr_seed));
                if ($past(diverged[1])) assert(witness[1]==$past(witness[1]));
            end
            if ($past(rst_n && launch && !in_prefix)) begin
                assert(steps==$past(steps)+1'b1);
                assert(lfsr==(($past(lfsr)>>1) ^ ($past(lfsr[0]) ? $past(cfg_lfsr_poly) : 16'd0)));
            end
            if ($past(rst_n && run && mismatch[1] && !(&failures)))
                assert(failures==$past(failures)+1'b1);
            if (frozen) assert(recording==0);
            if ($past(rst_n && run && frozen)) begin
                assert(ptr==$past(ptr) && frozen);
                assert(wen==0);
            end
            if ($past(rst_n && run && |recording && triggered && remaining==1))
                assert(frozen && ptr==$past(ptr)+1'b1);
            if ($past(rst_n && launch && in_prefix)) begin
                assert(used==$past(used)+1'b1 && steps==$past(steps));
                assert(random32==$past(random32));
            end
            if (run) assert(in_prefix==(wide && used<prefix_len));
            if (run && in_prefix) assert(symbol==prefix[used[5:0]]);
            cover(run && |trace_mode && frozen && triggered && wen==0);
            cover(run && used!=0 && steps!=0);
            cover(wen == 4'hf);
            cover(launch && lfsr[0]);
            cover(run && cfg_lfsr_en && steps!=0 && diverged[1] && !launch);
            cover(run && cfg[2][17] && cfg[3][17] && !uio_oe[4] && !uio_oe[5]);
            cover(run && cfg[1][17] && diverged[1] && !uio_oe[2]);
        end
    end
`endif
    wire _unused = &{ena,retire_fault,uio_in[4:3],mismatch[3:2],mismatch[0],1'b0};
endmodule
`default_nettype wire
