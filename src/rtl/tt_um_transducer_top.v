`timescale 1ns / 1ps
`default_nettype none
// Synchronous host. See docs/info.md for the pin-level transaction format.
module tt_um_transducer_top (
    input wire [7:0] ui_in, uio_in,
    output wire [7:0] uo_out, uio_out, uio_oe,
    input wire ena, clk, rst_n
);
    wire cmd = uio_in[7] && uio_in[6];
    wire data = uio_in[7] && !uio_in[6];
    wire [3:0] op = ui_in[7:4];
    localparam STOP=4'h0, GO=4'h1, CONFIG=4'h2, WRITE=4'h3,
               PUSH=4'h4, POP=4'h5, STATUS=4'h6, CAM=4'h7, LINK=4'hc;
    reg run;
    reg [3:0] pending_op;
    reg [1:0] select_lane;
    reg [2:0] left;
    reg [39:0] payload;
    reg [21:0] cfg [0:1];
    reg [5:0] link_cfg [0:1];
    wire [1:0] lane_emit_sync;
    reg [7:0] reply;
    reg show_reply;
    wire [1:0] ready,valid,err,diverged,drive,pin,active,request;
    wire [7:0] rx [0:1];
    wire [31:0] witness [0:1];
    wire [8:0] lookup [0:1];
    wire [31:0] word [0:1];
    wire [7:0] status = {run,|diverged,err,valid,ready};
    assign uo_out = show_reply ? reply : status;
    wire last = data && left == 1;
    wire write = !run && last && pending_op == WRITE;
    wire cam_write = !run && last && pending_op == CAM;
    wire link_write = !run && last && pending_op == LINK;
    wire config_write = !run && last && pending_op == CONFIG;
    wire [21:0] new_cfg = {ui_in[5:0], payload[39:24]};
    wire push = run && last && pending_op == PUSH;
    wire [1:0] pop = (run && cmd && op == POP) ? ui_in[1:0] : 2'd0;
    wire [31:0] selected = ui_in[1] ? witness[1] : witness[0];
    always @(posedge clk) begin
        if (!rst_n) begin
            run <= 0;
            left <= 0;
            pending_op <= 0;
            payload <= 0;
            select_lane <= 0;
            show_reply <= 0;
            reply <= 0;
        end else if (cmd) begin
            // Any command aborts a partial packet. A write takes effect
            // only on the sixth data byte while halted.
            pending_op <= op;
            select_lane <= ui_in[1:0];
            left <= 0;
            show_reply <= 0;
            case (op)
                STOP: run <= 0;
                GO: run <= 1;
                CONFIG: if (!run) left <= 3;
                LINK: if (!run) left <= 1;
                WRITE,CAM: if (!run) left <= 6;
                PUSH: if (run) left <= 1;
                POP: begin
                    reply <= ui_in[1] ? rx[1] : rx[0];
                    show_reply <= 1;
                end
                STATUS: show_reply <= 0;
                4'h8,4'h9,4'ha,4'hb: begin
                    reply <= selected[ui_in[5:4]*8 +: 8];
                    show_reply <= 1;
                end
                default: left <= 0;
            endcase
        end else if (data && left != 0) begin
            payload <= {ui_in,payload[39:8]};
            left <= left - 1'b1;
        end
    end

    // All macro control, data and address pins are flops or constants.
    reg [1:0] men, wen, ren;
    reg [8:0] addr [0:1];
    reg [31:0] wdata;
    always @(posedge clk) wdata <= {ui_in,payload[39:16]};
    RM_IHPSG13_1P_512x32_c2_bm_bist sram0 (
        .A_CLK(clk), .A_MEN(men[0]), .A_WEN(wen[0]), .A_REN(ren[0]),
        .A_ADDR(addr[0]), .A_DIN(wdata), .A_DOUT(word[0]),
        .A_BM(32'hffffffff), .A_DLY(1'b1),
        .A_BIST_CLK(1'b0), .A_BIST_EN(1'b0), .A_BIST_MEN(1'b0),
        .A_BIST_REN(1'b0), .A_BIST_WEN(1'b0), .A_BIST_ADDR(9'd0),
        .A_BIST_DIN(32'd0), .A_BIST_BM(32'd0)
    );
    RM_IHPSG13_1P_512x32_c2_bm_bist sram1 (
        .A_CLK(clk), .A_MEN(men[1]), .A_WEN(wen[1]), .A_REN(ren[1]),
        .A_ADDR(addr[1]), .A_DIN(wdata), .A_DOUT(word[1]),
        .A_BM(32'hffffffff), .A_DLY(1'b1),
        .A_BIST_CLK(1'b0), .A_BIST_EN(1'b0), .A_BIST_MEN(1'b0),
        .A_BIST_REN(1'b0), .A_BIST_WEN(1'b0), .A_BIST_ADDR(9'd0),
        .A_BIST_DIN(32'd0), .A_BIST_BM(32'd0)
    );

    wire [3:0] pads = {uio_in[5],uio_in[2:0]};
    genvar i;
    generate for (i=0; i<2; i=i+1) begin : lanes
        wire [19:0] c = cfg[i][19:0];
        wire wr = write && select_lane[i];
        wire stimulus = pads[c[19:18]];
        // Optional independent synchronous target response for shadow queries.
        wire observe = cfg[i][21] ? uio_in[5] : stimulus;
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
                if (link_write && select_lane[i]) link_cfg[i] <= ui_in[5:0];
                if (config_write && select_lane[i] && new_cfg[12:8] != 0)
                    cfg[i] <= new_cfg;
                meta <= stimulus;
                sampled <= meta;
                men[i] <= wr || request[i];
                wen[i] <= wr;
                ren[i] <= request[i];
                addr[i] <= wr ? payload[8:0] : lookup[i];
            end
        end
        tt_lane core (
            .clk(clk), .rst_n(rst_n), .run(run),
            .cfg_fast(link_cfg[i][0]), .cfg_emit(link_cfg[i][1]),
            .emit_sync(lane_emit_sync[i]), .cam_write(cam_write && select_lane[i]),
            .cam_slot(payload[11:10]), .cam_valid_in(payload[9]),
            .cam_key_in(payload[8:0]), .cam_word_in({ui_in,payload[39:16]}),
            .cfg_init_state(c[4:0]), .cfg_init_mask(c[7:5]),
            .cfg_frame_bits(c[12:8]), .cfg_shift_msb_first(c[13]),
            .cfg_idle_pin(c[14]), .cfg_idle_z(c[15]),
            .cfg_drive(c[16]), .cfg_oracle_mode(c[17]),
            .pin_in(sampled), .observe(observe),
            .pin_out(pin[i]), .pin_oe(drive[i]),
            .request(request[i]), .table_addr(lookup[i]), .table_data(word[i]),
            .tx_push(push && select_lane[i]), .tx_data(ui_in),
            .tx_not_full(ready[i]), .rx_pop(pop[i]), .rx_data(rx[i]),
            .rx_valid(valid[i]), .err_flag(err[i]), .active(active[i]),
            .divergence_flag(diverged[i]), .witness(witness[i]),
            .ext_sync(|(lane_emit_sync & link_cfg[i][3:2])), .glitch(1'b0)
        );
    end endgenerate

    // Optional active-low frame select follows the selected lane's state.
    wire [1:0] cs_en = {cfg[1][20] && !cfg[1][17],cfg[0][20] && !cfg[0][17]};
    assign uio_oe = {3'b000,1'b1,run && |cs_en,drive[1],1'b0,drive[0]};
    assign uio_out = {3'b000,|diverged,~|(active & cs_en),pin[1],1'b0,pin[0]};
`ifdef FORMAL
    reg past_valid = 0;
    always @(posedge clk) begin
        if (!past_valid) assume(!rst_n);
        past_valid <= 1;
        if (past_valid) begin
            // WEN is a registered macro pin. It must have been authorized
            // by the previous edge's complete final WRITE payload byte.
            assert(!run || wen == 0);
            assert((wen & ~men) == 0 && (wen & ren) == 0);
            assert(wen == ($past(rst_n && !run && uio_in[7] && !uio_in[6] &&
                    pending_op == 4'h3 && left == 1) ? $past(select_lane) : 2'b0));
            if (cfg[0][17]) assert(!uio_oe[0]);
            if (cfg[1][17]) assert(!uio_oe[2]);
            cover(wen == 2'b11);
            cover(run && cfg[1][17] && diverged[1] && !uio_oe[2]);
        end
    end
`endif
    wire _unused = &{ena,uio_in[4:3],payload[15:12],ui_in[3:2],1'b0};
endmodule
`default_nettype wire
