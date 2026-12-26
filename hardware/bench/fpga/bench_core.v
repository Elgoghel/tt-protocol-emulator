`timescale 1ns/1ps
`default_nettype none
// Frozen V2 plus the host bridge. Board-independent, no tristates.
// The only logic on V2's pad path is two flops on UIO5. The shadow comparator
// reads that pad combinationally (docs/info.md calls it "synchronous"), so an
// input from another clock domain needs a synchronizer outside the chip. The
// edge, data and select pads already have two flops inside V2 and stay direct.
module bench_core #(parameter CLK_HZ=27_000_000, BAUD=115200) (
    input wire clk, rst, rxd,
    output wire txd,
    input wire [5:0] pad_in,
    output wire [5:0] pad_out, pad_oe,
    output wire run, fault, busy
);
    (* async_reg = "true" *) reg [1:0] peer;
    always @(posedge clk) peer <= {peer[0],pad_in[5]};
    wire [7:0] ui, uo, uio_out, uio_oe;
    wire valid, qualifier, v2_rst_n;
    wire [7:0] uio_in = {valid,qualifier,peer[1],pad_in[4:0]};
    assign pad_out = uio_out[5:0];
    assign pad_oe = uio_oe[5:0];
    // V2 puts the sticky mismatch flag on UIO4 whenever lane 2 is not driving.
    assign fault = uio_out[4] && uio_oe[4];
    reg running;
    always @(posedge clk)
        if (!v2_rst_n) running <= 0;
        else if (valid && qualifier && ui[7:4]==0) running <= 0;
        else if (valid && qualifier && ui[7:4]==1) running <= 1;
    assign run = running;
    bench_bridge #(CLK_HZ,BAUD) bridge(.clk(clk),.rst(rst),.rxd(rxd),.txd(txd),
        .v2_rst_n(v2_rst_n),.ui(ui),.valid(valid),.qualifier(qualifier),.uo(uo),
        .uio_in(uio_in),.uio_out(uio_out),.uio_oe(uio_oe),.fault(fault),.running(running),.busy(busy));
    tt_um_transducer_top v2(.ui_in(ui),.uo_out(uo),.uio_in(uio_in),.uio_out(uio_out),
        .uio_oe(uio_oe),.ena(1'b1),.clk(clk),.rst_n(v2_rst_n));
endmodule
`default_nettype wire
