`timescale 1ns/1ps
`default_nettype none
// One protected field per GO. Wire order is bit 0 first in every FIFO byte.
// CAN: SOF through data. USB: token or data field after SYNC and PID.
module tt_live(
    input wire clk, rst_n, run, push,
    input wire [7:0] data,
    input wire [6:0] length,
    input wire [7:0] divider,
    input wire usb, crc16,
    output reg line,
    output reg [7:0] recovered,
    output wire [7:0] status
);
    reg [7:0] fifo [0:1];
    reg rd,wr;
    reg [1:0] count;
    reg [2:0] pos, streak;
    reg [6:0] left;
    reg [4:0] tail;
    reg [7:0] phase;
    reg [15:0] crc;
    reg started, last, done, fault, emitted;
    wire stuffed = streak == (usb ? 3'd6 : 3'd5);
    wire tick = !done && !fault && phase==0 && (started || count!=0);
    wire payload = left!=0;
    wire take = tick && !stuffed && payload && count!=0;
    wire pop = take && pos==7;
    wire space = count!=2;
    wire write_byte = push && space;
    wire raw = fifo[rd][pos];
    wire bit_out = payload ? raw : usb ? !crc[0] : crc[14];
    wire symbol = stuffed ? (usb ? 1'b0 : !last) : bit_out;
    wire mix = raw ^ (usb ? crc[0] : crc[14]);
    wire [15:0] polynomial = usb ? (crc16 ? 16'ha001 : 16'h0014) : 16'h4599;
    wire [15:0] shift = usb ? {1'b0,crc[15:1]} : {1'b0,crc[13:0],1'b0};
    wire [15:0] update_crc = shift ^ (mix ? polynomial : 16'd0);
    wire empty_read = tick && !stuffed && payload && count==0;
    wire output_slot = tick && !empty_read && (payload || tail!=0 || stuffed);
    // Independently decode our registered transmitter, one cycle behind it.
    // Expose rolling data and detect invalid stuff symbols at the loopback.
    reg prior_line, prior_bit;
    reg [2:0] rx_run;
    wire decoded = usb ? line==prior_line : line;
    wire skip = rx_run==(usb ? 3'd6 : 3'd5);
    always @(posedge clk) begin
        if (!rst_n || !run) begin
            prior_line<=1;
            prior_bit<=1;
            rx_run<=0;
            recovered<=0;
        end else if (emitted) begin
            prior_line<=line;
            prior_bit<=decoded;
            rx_run<=usb && !decoded ? 0 : decoded==prior_bit ? rx_run+1'b1 : 1;
            if (!skip) recovered<={decoded,recovered[7:1]};
        end
    end
    assign status = {done,fault,started,space,emitted,line,count};

    always @(posedge clk) begin
        if (!rst_n || !run) begin
            rd<=0; wr<=0; count<=0; pos<=0; left<=length;
            started<=0; done<=0; fault<=0; phase<=0; emitted<=0;
            line<=1; last<=1; streak<=0;
            tail<=usb ? (crc16 ? 16 : 5) : 15;
            crc<=usb ? (crc16 ? 16'hffff : 16'd31) : 0;
        end else begin
            emitted<=output_slot;
            if (write_byte) begin
                fifo[wr]<=data;
                wr<=!wr;
            end
            if (pop) rd<=!rd;
            case ({write_byte,pop})
                2'b10: count<=count+1'b1;
                2'b01: count<=count-1'b1;
                default: ;
            endcase
            if ((push && !space) || empty_read || (emitted && skip && decoded==prior_bit)) fault<=1;
            if (phase!=0) phase<=phase-1'b1;
            if (output_slot) begin
                started<=1;
                phase<=divider;
                line<=usb ? (symbol ? line : !line) : symbol;
                last<=symbol;
                streak<=usb && !symbol ? 0 : symbol==last ? streak+1'b1 : 1;
                if (take) begin
                    crc<=update_crc;
                    left<=left-1'b1;
                    pos<=pos+1'b1;
                end else if (!stuffed) begin
                    crc<=shift;
                    tail<=tail-1'b1;
                end
            end else if (tick && !empty_read) begin
                done<=1;
                line<=1;
            end
        end
    end
`ifdef FORMAL
    reg past_valid=0;
    always @(posedge clk) begin
        past_valid<=1;
        if (!past_valid) assume(!rst_n);
        if (past_valid) begin
            assert(count<=2);
            if ($past(!rst_n || !run))
                assert(!started && !done && !fault && !count && line);
            if ($past(rst_n && run)) begin
                assert(emitted==$past(output_slot));
                if ($past(fault || empty_read || (push && !space))) assert(fault);
                if ($past(take)) begin
                    assert(crc==$past(update_crc));
                    assert(left==$past(left)-1'b1);
                end
                if ($past(stuffed || !output_slot)) begin
                    assert(crc==$past(crc));
                    assert(pos==$past(pos));
                    assert(left==$past(left));
                end
                if ($past(output_slot && !usb)) assert(line==$past(symbol));
                if ($past(output_slot && usb)) assert(line==($past(line)==$past(symbol)));
                if ($past(emitted && !skip))
                    assert(recovered==$past({decoded,recovered[7:1]}));
                else assert(recovered==$past(recovered));
                if ($past(pop)) assert(rd!=$past(rd));
            end
            cover(started && done);
            cover(emitted && $past(stuffed));
            cover(fault);
        end
    end
`endif
endmodule
`default_nettype wire
