`timescale 1ns/1ps
// Separately elaborated only after learning. Enumerate one-step responses
// for an independent product-graph audit. Never linked into the query bench.
module audit_peers;
    reg [3:0] q;
    reg x;
    wire [3:0] a,b;
    wire ya,yb;
    integer i;
    framed_peer p(q,x,a,ya);
    width_peer w(q,x,b,yb);
    initial begin
        for(i=0;i<32;i=i+1) begin
            {q,x}=i[4:0]; #1;
            $display("%d %d %d %d %d %d",q,x,a,ya,b,yb);
        end
        $finish;
    end
endmodule
