`timescale 1ns/1ps
`default_nettype none
// Behavioural models of the Gowin primitives this bench instantiates, written
// from the GW2A BSRAM and IO user guides. Yosys ships SP and ODDR as black
// boxes and its IOBUF model never drives O.
module SP #(parameter READ_MODE=1'b0, parameter [1:0] WRITE_MODE=0,
            parameter BIT_WIDTH=32, parameter [2:0] BLK_SEL=0,
            parameter RESET_MODE="SYNC") (
    output wire [31:0] DO, input wire [31:0] DI, input wire [2:0] BLKSEL,
    input wire [13:0] AD, input wire WRE, CLK, CE, OCE, RESET);
    // Only the configuration used by sram_gw2a.v: bypass read, no change on
    // write, 16 bits, byte enables on AD[1:0].
    reg [15:0] mem [0:1023];
    reg [15:0] q;
    assign DO = {16'd0,q};
    always @(posedge CLK) if (CE && BLKSEL==BLK_SEL) begin
        if (WRE) begin
            if (AD[0]) mem[AD[13:4]][7:0] <= DI[7:0];
            if (AD[1]) mem[AD[13:4]][15:8] <= DI[15:8];
        end else q <= mem[AD[13:4]];
    end
`ifdef FORMAL
    (* anyconst *) wire [9:0] probe_a;
    wire [15:0] probe = mem[probe_a];
`else
    integer i;
    initial begin
        if (READ_MODE!=0 || WRITE_MODE!=0 || BIT_WIDTH!=16) $fatal(1,"SP mode not modelled");
        for (i=0;i<1024;i=i+1) mem[i]=0;
        q=0;
    end
`endif
endmodule
module IOBUF(output wire O, inout wire IO, input wire I, OEN);
    assign IO = OEN ? 1'bz : I;
    assign O = IO;
endmodule
module BUFG(output wire O, input wire I);
    assign O = I;
endmodule
module ODDR #(parameter TXCLK_POL=0, INIT=0) (input wire D0,D1,TX,CLK, output wire Q0,Q1);
    reg a=0, b=0;
    always @(posedge CLK) begin a<=D0; b<=D1; end
    assign Q0 = CLK ? a : b;
    assign Q1 = TX;
endmodule
`default_nettype wire
