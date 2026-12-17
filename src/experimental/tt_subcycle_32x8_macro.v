`timescale 1ps/1fs
`default_nettype none
// Two-pass TDC. Survey a repeatable edge, then replay it with the
// selected coarse sector feeding the Vernier. Hold controls during flight.
module tt_subcycle_32x8_macro (
    input wire clk, rst_n, start_edge, stop_edge, falling,
    input wire [1:0] span_rise, span_fall,
    input wire [7:0] trim_rise, trim_fall, code,
    input wire commit, calibrate, tx_mode,
    input wire [7:0] known_code,
    output wire dtc_signal, dtc_reference,
    output reg [31:0] coarse_sample,
    output wire [7:0] fine_sample,
    output reg [7:0] raw, corrected, deskew
);
    wire [1:0] span = falling ? span_fall : span_rise;
    wire [7:0] trim = falling ? trim_fall : trim_rise;
    wire [7:0] drive = code - trim - deskew;
    wire [4:0] sector = tx_mode ? drive[7:3] : code[7:3];
    wire [32:0] taps;
    assign taps[0] = start_edge;
    genvar i;
    generate for(i=0;i<32;i=i+1) begin : coarse
        wire src, delayed, delayed_gate;
        wire [3:0] choices;
        if (i==0) begin : first
            assign src=start_edge;
        end else begin : chain
            assign src=coarse[i-1].delayed;
        end
        (* keep, dont_touch *) sg13cmos5l_dlygate4sd1_1 d(.A(src),.X(delayed_gate));
        (* keep, dont_touch *) sg13cmos5l_buf_1 b0(.A(delayed_gate),.X(choices[0]));
        (* keep, dont_touch *) sg13cmos5l_buf_1 b1(.A(choices[0]),.X(choices[1]));
        (* keep, dont_touch *) sg13cmos5l_buf_1 b2(.A(choices[1]),.X(choices[2]));
        (* keep, dont_touch *) sg13cmos5l_buf_1 b3(.A(choices[2]),.X(choices[3]));
        assign delayed=choices[span];
        assign taps[i+1]=delayed;
    end endgenerate
    // Sample on the leading edge of the reference. Use both polarities
    // explicitly so the transport line sees the physical falling edge.
    wire capture=stop_edge ^ falling;
    wire [31:0] normalized=taps[32:1] ^ {32{falling}};
    always @(posedge capture) coarse_sample <= normalized;
    wire [7:0] slow_tap, fast_tap;
    generate for(i=0;i<8;i=i+1) begin : fine
        wire a,b,slow,fast;
        if(i==0) begin : first
            assign a=taps[{1'b0,sector}];
            assign b=tx_mode ? start_edge : stop_edge;
        end else begin : chain
            assign a=fine[i-1].slow;
            assign b=fine[i-1].fast;
        end
        (* keep, dont_touch *) sg13cmos5l_dlygate4sd1_1 s(.A(a),.X(slow));
        (* keep, dont_touch *) sg13cmos5l_buf_1 f(.A(b),.X(fast));
        wire strobe=fast ^ falling;
        reg sampled;
        wire data_bit=slow ^ falling;
        always @(posedge strobe) sampled <= data_bit;
        assign fine_sample[i]=sampled;
        assign slow_tap[i]=slow;
        assign fast_tap[i]=fast;
    end endgenerate
    wire [2:0] pick=drive[2:0]-1'b1;
    assign dtc_signal=drive[2:0]==0 ? taps[{1'b0,sector}] : slow_tap[pick];
    assign dtc_reference=drive[2:0]==0 ? start_edge : fast_tap[pick];
    integer j;
    reg [4:0] nc;
    reg [2:0] nf;
    always @* begin
        nc=0;
        nf=0;
        for(j=0;j<32;j=j+1)
            if(coarse_sample[j] && nc!=31) nc=nc+1'b1;
        for(j=0;j<8;j=j+1)
            if(fine_sample[j] && nf!=7) nf=nf+1'b1;
    end
    wire [7:0] measured={nc,nf}+trim;
    always @(posedge clk) begin
        if (!rst_n) begin
            raw<=0;
            deskew<=0;
            corrected<=0;
        end else if (commit) begin
            raw<=measured;
            corrected<=measured-deskew;
            if (calibrate) deskew<=measured-known_code;
        end
    end
endmodule
`default_nettype wire
