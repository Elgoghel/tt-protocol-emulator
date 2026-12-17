`timescale 1ps/1fs
`default_nettype none
// Launch calibration from a settled line at falling. Hold the opposite level for exactly one
// reference period and assert measure on the next rising reference edge.
module tt_chain_ring(
    input wire clk,rst_n,enable,launch,falling,measure,update,ds,event_edge,
    input wire [11:0] command,
    output wire wave,
    output reg [7:0] scale,selected,
    output wire [15:0] interval,
    output wire valid,dirty,
    output wire [10:0] event_nodes,r0,r1,
    output wire [15:0] event_count,a,b
);
    wire [192:0] taps;
    assign taps[0]=launch;
    genvar i;
    generate for(i=1;i<=192;i=i+1) begin : chain
        wire src,z;
        if (i==1) begin : first
            assign src=launch;
        end else begin : rest
            assign src=chain[i-1].z;
        end
        (* keep, dont_touch *) sg13cmos5l_buf_1 b(.A(src),.X(z));
        assign taps[i]=z;
    end endgenerate
    integer j;
    reg [7:0] measured;
    always @* begin
        measured=0;
        for(j=1;j<=192;j=j+1) if(taps[j]^falling) measured=j[7:0];
    end
    reg [11:0] residue;
    wire [19:0] product=command*scale+{8'd0,(ds ? residue : 12'd2048)};
    always @(posedge clk or negedge rst_n) begin
        if(!rst_n) begin scale<=1; selected<=0; residue<=2048; end
        else if(measure) begin scale<=measured; residue<=2048; end
        else if(update) begin
            selected<=product[19:12];
            residue<=ds ? product[11:0] : 12'd2048;
        end
    end
    assign wave=taps[selected];

    wire [10:0] nodes;
    wire ring_wave,pair,ignored,carry;
    wire [11:0] acc;
    wire [4:0] phase,offset;
    tt_subcycle_ring11_macro ring(clk,rst_n,enable,event_edge,1'b0,1'b0,1'b0,5'd0,5'd0,12'd0,
        8'd0,nodes,ring_wave,r0,r1,event_nodes,a,b,event_count,pair,ignored,carry,phase,offset,acc);
    assign interval=b-a;
    reg [15:0] x,y,z;
    reg [2:0] ready;
    always @(posedge clk or negedge rst_n) begin
        if(!rst_n) begin x<=0;y<=0;z<=0;ready<=0; end
        else if(!enable) begin x<=0;y<=0;z<=0;ready<=0; end
        else if(pair) begin
            x<=interval;y<=x;z<=y;
            ready<={ready[1:0],1'b1};
        end
    end
    wire [15:0] lo=x<y ? x:y;
    wire [15:0] hi=x>y ? x:y;
    wire [15:0] median=z<lo ? lo:z>hi ? hi:z;
    assign valid=pair && ready[2];
    assign dirty=valid && (interval>median ? interval-median>1 : median-interval>1);
    wire _unused=&{1'b0,nodes,ring_wave,ignored,carry,phase,offset,acc};
endmodule
`default_nettype wire
