`timescale 1ns/1ps
`default_nettype none
module tt_codec(
    input wire clk, rst_n, run, tick, din, sense,
    input wire [7:0] mode,
    input wire [15:0] polynomial, initial_crc,
    output wire dout, ready, decoded, valid,
    output reg error,
    output reg [15:0] sum
);
    // mode: enable, CRC from RX, reflected polynomial, width, K6, codec
    wire nrzi=mode[1:0]==1;
    wire man=mode[1:0]==2;
    wire stuff=mode[1:0]==3;
    wire [2:0] limit=mode[2]?6:5;
    reg line, prev, half, held, first;
    reg [2:0] tx_run,rx_run;
    wire insert=stuff && tx_run==limit;
    wire discard=stuff && rx_run==limit;
    assign ready=!insert && !(man && half);
    assign valid=!discard && (!man || half);
    assign dout=nrzi ? (din ? line : !line) : man && half ? !held : insert ? !line : din;
    assign decoded=nrzi ? sense==prev : man ? first : sense;
    wire [15:0] mask=mode[4:3]==0 ? 16'h001f : mode[4:3]==1 ? 16'h00ff :
                     mode[4:3]==2 ? 16'h7fff : 16'hffff;
    wire msb=|(sum & (mask ^ (mask>>1)));
    wire datum=mode[6] ? decoded : din;
    wire mix=datum ^ (mode[5] ? sum[0] : msb);
    wire [15:0] shifted=mode[5] ? sum>>1 : sum<<1;
    always @(posedge clk) begin
        if (!rst_n || !run || !mode[7]) begin
            line<=1; prev<=1; half<=0; held<=0; first<=0;
            tx_run<=0; rx_run<=0; error<=0; sum<=initial_crc & mask;
        end else if (tick) begin
            line<=dout; prev<=sense;
            if (man) begin
                half<=!half;
                if (!half) begin held<=din; first<=sense; end
                else if (first==sense) error<=1;
            end
            if (stuff) begin
                if (discard && sense==prev) error<=1;
                tx_run<=mode[2] && !dout ? 0 : dout==line ? tx_run+1'b1 : 1;
                rx_run<=mode[2] && !sense ? 0 : discard ? (mode[2]?0:1) :
                        sense==prev ? rx_run+1'b1 : 1;
            end
            if (mode[6] ? valid : ready)
                sum<=(shifted ^ (mix ? polynomial : 16'b0)) & mask;
        end
    end
`ifdef FORMAL
`ifndef TOP_ONLY
    reg past_valid=0;
    always @(posedge clk) begin
        past_valid<=1;
        if(mode[1:0]==0) assert(dout==din && decoded==sense && valid && ready);
        if(past_valid && $past(rst_n && run && mode[7] && !tick))
            assert(sum==$past(sum));
        if (!past_valid) assume(!rst_n);
        if (past_valid && $past(!rst_n || !run || !mode[7]))
            assert(sum==$past(initial_crc & mask) && !error);
        if (past_valid && $past(rst_n && run && mode[7] && tick &&
                                 (mode[6] ? valid : ready)))
            assert(sum==$past((shifted ^ (mix ? polynomial : 16'b0)) & mask));
        cover(past_valid && rst_n && run && tick && mode[7] && man && half && valid);
        cover(mode[7] && tick && mode[1:0]==0 && din && !sense);
        cover(past_valid && tick && insert && !ready && dout!=line);
    end
`endif
`endif
endmodule
`default_nettype wire
