`timescale 1ns/1ps
`default_nettype none
// Framed UART to V2's byte-wide host port.
//   request  A5 op len payload[len] crc8      crc over op,len,payload, poly 07
//   reply    5A op len payload[len] crc8
//   01 PING              -> "V2" version commit[4] kHz[2]
//   02 XFER pairs (q,b)  -> uo_out after each pair      q bit 0 is uio[6]
//   03 LOAD pairs (q,b)  -> pair count
//   04 PINS              -> uio_in uio_out uio_oe uo_out {6'b0,fault,run}
//   05 RESET             -> empty, V2 rst_n low for 16 clocks
// A bad frame answers op EE with a reason: 1 crc, 2 opcode, 3 length.
// Nothing reaches V2 until the whole frame has passed its CRC.
module bench_bridge #(parameter CLK_HZ=27_000_000, BAUD=115200) (
    input wire clk, rst, rxd,
    output wire txd,
    output reg v2_rst_n,
    output reg [7:0] ui,
    output reg valid, qualifier,
    input wire [7:0] uo, uio_in, uio_out, uio_oe,
    input wire fault, running,
    output wire busy
);
    localparam DIV = (CLK_HZ+BAUD/2)/BAUD;
    localparam [15:0] KHZ = CLK_HZ/1000;
    localparam IDLE=0, OP=1, LEN=2, BODY=3, CHECK=4, FETCH=5, FETCH2=6, PULSE=7,
               SETTLE=8, GRAB=9, RESETV=10, HEAD=11, SEND=12, DRAIN=13, NEXT=14;
    wire [7:0] rx;
    wire got, ready;
    reg send;
    reg [7:0] tx;
    bench_uart_rx #(DIV) urx(clk,rst,rxd,rx,got);
    bench_uart_tx #(DIV) utx(clk,rst,send,tx,ready,txd);

    function [7:0] crc8;
        input [7:0] c, d;
        integer k;
        begin
            crc8 = c ^ d;
            for (k=0;k<8;k=k+1) crc8 = crc8[7] ? {crc8[6:0],1'b0} ^ 8'h07 : {crc8[6:0],1'b0};
        end
    endfunction

    (* ram_style="distributed" *) reg [7:0] mem [0:255];
    reg [7:0] rdata, wdata, raddr, waddr;
    reg we;
    always @(posedge clk) begin
        if (we) mem[waddr] <= wdata;
        rdata <= mem[raddr];
    end

    reg [3:0] state;
    reg [7:0] op, len, crc, n, outlen, code;
    reg [1:0] head;
    reg [4:0] hold;
    reg literal;        // reply bytes come from info, not mem
    reg [23:0] idle;    // abandon a stalled frame after 2^23 clocks
    reg flag;
    reg [39:0] pins;
    wire [7:0] info = op==8'h01 ? (n==0 ? "V" : n==1 ? "2" : n==2 ? 8'd1 :
                                   n==3 ? 8'h06 : n==4 ? 8'h01 : n==5 ? 8'h98 : n==6 ? 8'hea :
                                   n==7 ? KHZ[7:0] : KHZ[15:8]) :
                      op==8'h04 ? pins[8*n[2:0] +: 8] : code;
    assign busy = state != IDLE;
    always @(posedge clk) begin
        we <= 0; send <= 0; valid <= 0; qualifier <= 0; ui <= 0;
        idle <= got || state==IDLE ? 0 : idle+1'b1;
        if (rst) begin
            state <= IDLE; v2_rst_n <= 0; hold <= 31; idle <= 0;
        end else begin
            if (hold != 0) hold <= hold-1'b1; else v2_rst_n <= 1;
            case (state)
                IDLE: if (got && rx==8'ha5) begin state <= OP; crc <= 0; end
                OP: if (got) begin op <= rx; crc <= crc8(crc,rx); state <= LEN; end
                LEN: if (got) begin
                    len <= rx; crc <= crc8(crc,rx); n <= 0;
                    state <= rx==0 ? CHECK : BODY;
                end
                BODY: if (got) begin
                    we <= 1; waddr <= n; wdata <= rx;
                    crc <= crc8(crc,rx); n <= n+1'b1;
                    if (n==len-1'b1) state <= CHECK;
                end
                CHECK: if (got) begin
                    n <= 0; raddr <= 0; literal <= 1; state <= HEAD; head <= 0;
                    outlen <= 0;
                    if (rx!=crc) begin op <= 8'hee; code <= 1; outlen <= 1; end
                    else case (op)
                        8'h01: outlen <= 9;
                        8'h02,8'h03: if (len==0 || len[0]) begin
                                op <= 8'hee; code <= 3; outlen <= 1;
                            end else begin
                                literal <= op==8'h03; code <= len>>1;
                                outlen <= op==8'h03 ? 8'd1 : len>>1;
                                state <= FETCH;
                            end
                        8'h04: begin outlen <= 5; pins <= {6'd0,fault,running,uo,uio_oe,uio_out,uio_in}; end
                        8'h05: begin v2_rst_n <= 0; hold <= 16; state <= RESETV; end
                        default: begin op <= 8'hee; code <= 2; outlen <= 1; end
                    endcase
                end
                // One pair: qualifier byte at 2n, data byte at 2n+1.
                FETCH: begin raddr <= {n[6:0],1'b1}; state <= FETCH2; end
                FETCH2: begin flag <= rdata[0]; state <= PULSE; end
                PULSE: begin ui <= rdata; qualifier <= flag; valid <= 1; state <= SETTLE; end
                SETTLE: state <= GRAB;      // V2 samples the byte on this edge
                GRAB: begin
                    we <= !literal; waddr <= n; wdata <= uo;
                    n <= n+1'b1; raddr <= {n[6:0]+1'b1,1'b0};
                    if (n+1'b1==len>>1) begin state <= HEAD; n <= 0; raddr <= 0; end
                    else state <= NEXT;
                end
                NEXT: state <= FETCH;
                RESETV: if (v2_rst_n) state <= HEAD;
                HEAD: if (ready && !send) begin
                    send <= 1; head <= head+1'b1;
                    case (head)
                        0: tx <= 8'h5a;
                        1: begin tx <= op; crc <= crc8(0,op); end
                        default: begin
                            tx <= outlen; crc <= crc8(crc,outlen);
                            state <= outlen==0 ? DRAIN : SEND;
                        end
                    endcase
                end
                SEND: if (ready && !send) begin
                    send <= 1; tx <= literal ? info : rdata;
                    crc <= crc8(crc,literal ? info : rdata);
                    n <= n+1'b1; raddr <= n+1'b1;
                    if (n+1'b1==outlen) state <= DRAIN;
                end
                DRAIN: if (ready && !send) begin send <= 1; tx <= crc; state <= IDLE; end
                default: state <= IDLE;
            endcase
            if (idle[23] && state<=CHECK) state <= IDLE;
        end
    end
endmodule
`default_nettype wire
