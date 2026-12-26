// The IHP behavioural core against the block RAM shim, all traffic, all depths.
// Both memories start equal at an arbitrary address `a`. a is unconstrained,
// so agreement there is agreement everywhere.
// Run by shim.sh.
module shim_miter(input clk, input men, wen, ren, input [8:0] addr, input [31:0] din);
    wire [31:0] gold, gate;
    (* anyconst *) wire [8:0] a;
    SRAM_1P_behavioral_bm_bist #(.P_DATA_WIDTH(32),.P_ADDR_WIDTH(9)) ihp(
        .A_CLK(clk),.A_MEN(men),.A_WEN(wen),.A_REN(ren),.A_ADDR(addr),.A_DLY(1'b1),
        .A_DIN(din),.A_DOUT(gold),.A_BM(32'hffffffff),.A_BIST_CLK(1'b0),.A_BIST_EN(1'b0),
        .A_BIST_MEN(1'b0),.A_BIST_WEN(1'b0),.A_BIST_REN(1'b0),.A_BIST_ADDR(9'd0),
        .A_BIST_DIN(32'd0),.A_BIST_BM(32'd0));
    RM_IHPSG13_1P_512x32_c2_bm_bist shim(
        .A_CLK(clk),.A_MEN(men),.A_WEN(wen),.A_REN(ren),.A_ADDR(addr),.A_DLY(1'b1),
        .A_DIN(din),.A_DOUT(gate),.A_BM(32'hffffffff),.A_BIST_CLK(1'b0),.A_BIST_EN(1'b0),
        .A_BIST_MEN(1'b0),.A_BIST_WEN(1'b0),.A_BIST_REN(1'b0),.A_BIST_ADDR(9'd0),
        .A_BIST_DIN(32'd0),.A_BIST_BM(32'd0));
    // Memory probes. shim.sby wires these to read ports inside the two memories
    // once the design is flat.
    (* keep *) wire [31:0] m0, m1;
    (* keep *) wire [8:0] a0;
    (* keep *) wire [9:0] a1, a2;
    reg first = 1, known = 0;
    always @(posedge clk) begin
        first <= 0;
        assume(a0==a && a1=={1'b0,a} && a2=={1'b0,a});
        if (first) assume(m0==m1);
        assume(!(men && wen && ren));
        if (men && ren) known <= addr==a;   // DOUT now holds word a
        assert(m0==m1);
        if (known) assert(gold==gate);
        cover(known && gold==32'hdeadbeef);
        cover(known && $past(known) && $past(men && wen && addr==a) && gold!=m0);
    end
endmodule
