`timescale 1ns/1ps
`default_nettype none
// 8N1. DIV clocks per bit.
module bench_uart_rx #(parameter DIV=234) (
    input wire clk, rst, rxd,
    output reg [7:0] data, output reg valid
);
    (* async_reg = "true" *) reg [1:0] sync;
    reg [$clog2(DIV)-1:0] count;
    reg [3:0] left;
    wire line = sync[1];
    always @(posedge clk) begin
        sync <= {sync[0],rxd};
        valid <= 0;
        if (rst) begin
            sync <= 3; left <= 0; count <= 0;
        end else if (left == 0) begin
            if (!line) begin left <= 10; count <= DIV/2-1; end
        end else if (count != 0) count <= count-1'b1;
        else begin
            count <= DIV-1;
            left <= left-1'b1;
            if (left == 10 && line) left <= 0;      // start bit was a glitch
            else if (left == 1) valid <= line;      // framing error drops it
            else if (left != 10) data <= {line,data[7:1]};
        end
    end
endmodule

module bench_uart_tx #(parameter DIV=234) (
    input wire clk, rst, send,
    input wire [7:0] data,
    output wire ready, output wire txd
);
    reg [$clog2(DIV)-1:0] count;
    reg [3:0] left;
    reg [9:0] shift;
    assign ready = left == 0;
    assign txd = shift[0];
    always @(posedge clk)
        if (rst) begin shift <= 10'h3ff; left <= 0; count <= 0; end
        else if (left == 0) begin
            if (send) begin shift <= {1'b1,data,1'b0}; left <= 10; count <= DIV-1; end
        end else if (count != 0) count <= count-1'b1;
        else begin shift <= {1'b1,shift[9:1]}; left <= left-1'b1; count <= DIV-1; end
endmodule
`default_nettype wire
