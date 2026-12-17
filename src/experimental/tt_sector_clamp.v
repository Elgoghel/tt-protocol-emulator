`timescale 1ps/1fs
`default_nettype none
// Repeated calibration launch. Sample after all replica edges have settled.
// falling and span must be static for a complete calibration and command.
module tt_sector_clamp(
    input wire clk,rst_n,cal,launch,replica,falling,
    input wire [1:0] span,
    input wire [4:0] sector,
    input wire [7:0] fraction,
    output reg [3:0] k,
    output wire [2:0] tap,
    output wire signal_out,reference_out
);
    wire d;
    wire [3:0] c;
    (* keep, dont_touch *) sg13cmos5l_dlygate4sd1_1 delay0(.A(replica),.X(d));
    (* keep, dont_touch *) sg13cmos5l_buf_1 c0(.A(d),.X(c[0]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 c1(.A(c[0]),.X(c[1]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 c2(.A(c[1]),.X(c[2]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 c3(.A(c[2]),.X(c[3]));
    wire [7:0] ahead;
    genvar i;
    generate for(i=0;i<8;i=i+1) begin : rep
        wire x,y,slow,fast;
        if(i==0) begin : first
            assign x=replica;
            assign y=c[span];
        end else begin : rest
            assign x=rep[i-1].slow;
            assign y=rep[i-1].fast;
        end
        (* keep, dont_touch *) sg13cmos5l_buf_1 b(.A(y),.X(fast));
        (* keep, dont_touch *) sg13cmos5l_dlygate4sd1_1 a(.A(x),.X(slow));
        wire window=fast^falling;
        wire level=slow^falling;
        reg pass;
        always @(posedge window) pass<=level;
        assign ahead[i]=pass;
    end endgenerate
    integer j;
    reg [3:0] count;
    always @* begin
        count=0;
        for(j=0;j<8;j=j+1)
            if(ahead[j] && count==j[3:0]) count=count+1'b1;
    end
    // Reserve one measured increment for replica error.
    always @(posedge clk) begin
        if(!rst_n) k<=1;
        else if(cal) k<=count>1 ? count-1'b1 : 1;
    end
    wire [11:0] product=fraction*k;
    assign tap=product[10:8];
    wire [31:0] coarse;
    wire [7:0] fine,raw,corrected,deskew;
    tt_subcycle_32x8_macro line(clk,rst_n,launch,replica,falling,span,span,
        8'd0,8'd0,{sector,tap},1'b0,1'b0,1'b1,8'd0,signal_out,reference_out,
        coarse,fine,raw,corrected,deskew);
    wire _unused=&{1'b0,coarse,fine,raw,corrected,deskew,product[11],product[7:0]};
endmodule
`default_nettype wire
