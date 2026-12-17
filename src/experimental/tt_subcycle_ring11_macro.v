`timescale 1ps/1fs
`default_nettype none
// Experimental timing island only. Ref0 and ref1 are consecutive clk
// snapshots. Rx snapshots are captured separately on the external edge.
module tt_subcycle_ring11_macro (
    input wire clk, rst_n, enable, event_edge, calibrate, tx_valid, ds,
    input wire [4:0] coarse_phase, expected_phase,
    input wire [11:0] fraction,
    input wire [7:0] nominal_halves,
    /* verilator lint_off UNOPTFLAT */
    output wire [10:0] nodes,
    /* verilator lint_on UNOPTFLAT */
    output wire tx_wave,
    output reg [10:0] ref0,ref1,event_nodes,
    output reg [15:0] count0,count1,event_count,
    output reg valid,rail_dirty,carry,
    output reg [4:0] selected,deskew,
    output reg [11:0] accumulator
);
    // Only the deliberate feedback below is a combinational cycle.
    wire feedback;
    wire start=enable && rst_n;
    (* keep, dont_touch *) sg13cmos5l_nand2_1 u_start(.A(feedback),.B(start),.Y(nodes[0]));
    genvar i;
    generate for(i=1;i<=10;i=i+1) begin : stages
        (* keep, dont_touch *) sg13cmos5l_inv_1 inv(.A(nodes[i-1]),.Y(nodes[i]));
    end endgenerate
    assign feedback=nodes[10];

    // Separate Gray snapshots for rising and falling half-revolutions.
    reg [15:0] pos,neg,gpos,gneg;
    wire [15:0] p=pos+1'b1, n=neg+1'b1;
    always @(posedge feedback or negedge rst_n) begin
        if(!rst_n) begin pos<=0; gpos<=0; end
        else begin pos<=p; gpos<=p^(p>>1); end
    end
    always @(negedge feedback or negedge rst_n) begin
        if(!rst_n) begin neg<=0; gneg<=0; end
        else begin neg<=n; gneg<=n^(n>>1); end
    end
    function [15:0] ungray(input [15:0] g);
        integer k;
        begin
            ungray[15]=g[15];
            for(k=14;k>=0;k=k-1) ungray[k]=g[k]^ungray[k+1];
        end
    endfunction
    reg [15:0] rp,rn,ep,en,older;
    wire [15:0] sampled=ungray(rp)+ungray(rn);
    reg [10:0] previous;
    reg primed, paired;
    always @(posedge event_edge) begin
        ep<=gpos;
        en<=gneg;
        event_nodes<=nodes;
    end
    wire [15:0] delta=sampled-older;
    wire [16:0] nominal={9'b0,nominal_halves};
    wire [12:0] sum={1'b0,accumulator}+{1'b0,fraction};
    wire plus=ds ? sum[12] : fraction[11];
    wire [5:0] phase_sum={1'b0,coarse_phase}+6'd22-{1'b0,deskew}+{5'b0,plus};
    function [4:0] modulo22(input [5:0] value);
        begin
            if (value>=44) modulo22=value[4:0]-5'd12;
            else if (value>=22) modulo22=value[4:0]-5'd22;
            else modulo22=value[4:0];
        end
    endfunction
    // Rising wavefront index in the captured thermometer, modulo 22.
    function [4:0] index_of(input [10:0] v);
        integer m;
        reg [10:0] t;
        begin
            t=v^11'b01010101010;
            index_of=t[0] ? 10 : 21;
            for(m=0;m<10;m=m+1)
                if(t[m]!=t[m+1]) index_of=t[m] ? m[4:0] : m[4:0]+5'd11;
        end
    endfunction
    wire [10:0] even_phase=nodes^11'b01010101010;
    wire [21:0] waves={~even_phase,even_phase};
    assign tx_wave=start && waves[selected];
    always @(posedge clk) begin
        if(!start) begin
            rp<=0; rn<=0; older<=0; previous<=0; primed<=0; paired<=0;
            ref0<=0; ref1<=0; count0<=0; count1<=0; valid<=0; rail_dirty<=0;
            accumulator<=2048; selected<=0; carry<=0; deskew<=0; event_count<=0;
        end else begin
            rp<=gpos; rn<=gneg; previous<=nodes;
            event_count<=ungray(ep)+ungray(en);
            ref0<=ref1; ref1<=previous; count0<=older; count1<=sampled;
            older<=sampled; primed<=1; paired<=primed; valid<=paired;
            rail_dirty<=paired && ({1'b0,delta}+1'b1<nominal || {1'b0,delta}>nominal+1'b1);
            if(calibrate) deskew<=modulo22({1'b0,index_of(event_nodes)}+6'd22-{1'b0,expected_phase});
            if(tx_valid) begin
                selected<=modulo22(phase_sum);
                carry<=plus;
                accumulator<=ds ? sum[11:0] : 12'd2048;
            end
        end
    end
endmodule
`default_nettype wire
