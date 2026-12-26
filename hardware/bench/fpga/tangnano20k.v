`timescale 1ns/1ps
`default_nettype none
// Tang Nano 20K board top. CLK_DIV 1 runs V2 at 27 MHz, 2 at 13.5 MHz.
module tangnano20k #(parameter CLK_DIV=1, BAUD=115200) (
    input wire clk27, button, uart_rx,
    output wire uart_tx,
    inout wire [5:0] uio,
    output wire bench_clk,          // V2's clock, for the fault injector
    output wire [5:0] led_n
);
    localparam CLK_HZ = 27_000_000/CLK_DIV;
    wire clk;
    generate if (CLK_DIV==1) begin : direct
        assign clk = clk27;
    end else begin : divided
        reg half = 0;
        always @(posedge clk27) half <= !half;
        BUFG buffer(.I(half),.O(clk));
    end endgenerate

    // Power-on count, then release reset 2^16 clocks after S1 is let go.
    // S1 pulls the pin high.
    (* async_reg = "true" *) reg [1:0] press = 0;
    reg [15:0] settle = 0;
    reg rst = 1;
    always @(posedge clk) begin
        press <= {press[0],button};
        if (press[1]) settle <= 0;
        else if (!(&settle)) settle <= settle+1'b1;
        rst <= !(&settle);
    end

    wire [5:0] pad_in, pad_out, pad_oe;
    wire run, fault, busy;
    genvar i;
    generate for (i=0; i<6; i=i+1) begin : pads
        IOBUF pad(.O(pad_in[i]),.IO(uio[i]),.I(pad_out[i]),.OEN(!pad_oe[i]));
    end endgenerate
    // DDR output keeps bench_clk's edges aligned to the internal clock tree.
    wire q1;
    ODDR clock_out(.D0(1'b1),.D1(1'b0),.TX(1'b0),.CLK(clk),.Q0(bench_clk),.Q1(q1));

    bench_core #(CLK_HZ,BAUD) core(.clk(clk),.rst(rst),.rxd(uart_rx),.txd(uart_tx),
        .pad_in(pad_in),.pad_out(pad_out),.pad_oe(pad_oe),.run(run),.fault(fault),.busy(busy));

    reg [23:0] beat = 0;
    reg [20:0] stretch = 0;
    always @(posedge clk) begin
        beat <= beat+1'b1;
        stretch <= busy ? 21'h1fffff : stretch==0 ? 21'd0 : stretch-1'b1;
    end
    assign led_n = ~{rst,pad_oe[0],stretch!=0,fault,run,beat[23]};
endmodule
`default_nettype wire
