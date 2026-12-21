`timescale 1ns / 1ps
`default_nettype none
// Physical-only SRAM shell. The production top is excluded by info.yaml.
module tt_um_transducer_top (
    input wire [7:0] ui_in, uio_in,
    output wire [7:0] uo_out, uio_out, uio_oe,
    input wire ena, clk, rst_n
);
    wire [31:0] word [0:3];
    reg [31:0] captured [0:3];
    reg [7:0] result;
    assign uo_out = result;
    assign uio_out = 8'd0;
    assign uio_oe = 8'd0;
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

    // 000 shifts a byte, 001 sets address, 010 writes and 100 reads.
    // Multi-command combinations are idle. Read selector stays on the pins.
    integer i;
    always @(posedge clk) begin
        result <= captured[uio_in[1:0]][{uio_in[3:2],3'b000} +: 8];
        for (i=0; i<4; i=i+1) begin
            captured[i] <= word[i];
            men[i] <= 0;
            wen[i] <= 0;
            ren[i] <= 0;
            if (!rst_n) begin
                addr[i] <= 0;
                wdata[i] <= 0;
            end else if (ena && uio_in[1:0]==i[1:0]) begin
                case (uio_in[7:5])
                    3'b000: wdata[i] <= {wdata[i][23:0],ui_in};
                    3'b001: addr[i] <= {uio_in[4],ui_in};
                    3'b010: begin men[i] <= 1; wen[i] <= 1; end
                    3'b100: begin men[i] <= 1; ren[i] <= 1; end
                    default: begin end
                endcase
            end
        end
    end
endmodule
