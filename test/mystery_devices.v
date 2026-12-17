`timescale 1ns/1ps
`default_nettype none
// Independent target circuits. No internal state is visible at query ports.
// A framing 1, three payload symbols and an even parity bit. ACK is a pulse.
module framed_peer(input wire [3:0] q, input wire x,
                   output reg [3:0] d, output reg y);
    always @* begin
        y=0;
        case(q[3:1])
            0: d=x ? 4'd2 : 4'd0;
            1,2,3: d={q[3:1]+3'd1,q[0]^x};
            4: begin y=(q[0]==x); d=0; end
            default: d=0;
        endcase
    end
endmodule

// Each input is one sample. Two high samples followed by low arm the
// device. A subsequent three-sample pulse ACKs on its falling edge.
// Overlong runs saturate and disarm at the next low.
module width_peer(input wire [3:0] q, input wire x,
                  output reg [3:0] d, output reg y);
    always @* begin
        y=0;
        if (x)
            d={q[3],(q[2:0]<4 ? q[2:0]+3'd1 : 3'd4)};
        else begin
            y=q[3] && q[2:0]==3;
            d={q[2:0]==2,3'b0};
        end
    end
endmodule

module device(input wire clk,reset,strobe,which,x, output reg y);
    reg [3:0] q;
    wire [3:0] a,b;
    wire ya,yb;
    framed_peer p(q,x,a,ya);
    width_peer w(q,x,b,yb);
    always @(posedge clk) begin
        if(reset) begin q<=0; y<=0; end
        else if(strobe) begin q<=which ? b : a; y<=which ? yb : ya; end
    end
endmodule
`default_nettype wire
