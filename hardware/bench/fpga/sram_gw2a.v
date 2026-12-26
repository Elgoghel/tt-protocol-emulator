`timescale 1ns/1ps
`default_nettype none
// Gowin block RAM stand-in for the IHP macro. Same module name and ports, so
// the frozen top instantiates it unmodified. Compile INSTEAD of src/sram_bb.v.
//
// Each 512x32 bank is two 512x16 SP primitives rather than one 512x32.
// Apicula's hardware tests (doc/agent/bsram.md, Dec 2026) show 32-bit SPs
// corrupting neighbouring byte lanes with fabric byte enables, and widths
// below 16 not holding DO while CE is low. 16-bit with constant byte enables
// is outside both failures.
//
// Contract, proved against the IHP behavioural model by ../sim/shim.sby:
//   MEN & REN & !WEN   DOUT = mem[ADDR] after the edge
//   MEN & WEN & !REN   mem[ADDR] = DIN, DOUT holds
//   anything else      no write, DOUT holds
// WEN & REN together is write-through on the macro. V2 never issues it
// (formal/top_formal.sby asserts wen & ren == 0) and it is fatal here.
// V2 ties BM high and BIST off, so neither is implemented.
module RM_IHPSG13_1P_512x32_c2_bm_bist (
    input  wire        A_CLK, A_MEN, A_WEN, A_REN,
    input  wire [8:0]  A_ADDR,
    input  wire [31:0] A_DIN,
    input  wire        A_DLY,
    output wire [31:0] A_DOUT,
    input  wire [31:0] A_BM,
    input  wire        A_BIST_CLK, A_BIST_EN, A_BIST_MEN, A_BIST_WEN, A_BIST_REN,
    input  wire [8:0]  A_BIST_ADDR,
    input  wire [31:0] A_BIST_DIN, A_BIST_BM
);
    wire ce = A_MEN && (A_WEN || A_REN);
    genvar h;
    generate for (h=0; h<2; h=h+1) begin : half
        wire [15:0] unused;
        SP #(.READ_MODE(1'b0), .WRITE_MODE(2'b00), .BIT_WIDTH(16),
             .BLK_SEL(3'b000), .RESET_MODE("SYNC")) ram (
            .CLK(A_CLK), .CE(ce), .WRE(A_WEN), .OCE(1'b1), .RESET(1'b0),
            .BLKSEL(3'b000), .AD({1'b0,A_ADDR,2'b00,2'b11}),
            .DI({16'd0,A_DIN[16*h +: 16]}), .DO({unused,A_DOUT[16*h +: 16]}));
    end endgenerate
`ifndef SYNTHESIS
`ifndef FORMAL
    always @(posedge A_CLK)
        if (A_BM !== 32'hffffffff || A_DLY !== 1'b1 || A_BIST_EN !== 1'b0 ||
            (A_MEN && A_WEN && A_REN)) begin
            $display("%m: macro use outside the shim contract at %0t",$time);
            $fatal(1);
        end
`endif
`endif
    wire _unused = &{A_DLY,A_BM,A_BIST_CLK,A_BIST_EN,A_BIST_MEN,A_BIST_WEN,
                     A_BIST_REN,A_BIST_ADDR,A_BIST_DIN,A_BIST_BM,1'b0};
endmodule
`default_nettype wire
