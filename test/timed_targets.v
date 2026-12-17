`timescale 1ns/1ps
// Private peer. Only the post-training auditor can address its transition port.
// q and return-to-zero pulse width are internal to the fixture.
module timed_targets(input wire [1:0] id,input wire [3:0] q,
    input wire a,echo,input wire [15:0] elapsed,
    output reg [3:0] nq,output reg out,output wire beacon);
    wire [15:0] ui = id==0 ? 7 : id==1 ? 11 : 9;
    wire idle = id!=1;
    wire [15:0] k=elapsed/ui;
    assign beacon = idle ^ (k>=5 && (k==5 || k==7 || k==8 || k==9 ||
                            k==11 || k==13 || k==15 || k==17 || k==19 || k==21));
    // Symbol transceiver maps the driver's 0/1 to short/long pulses.
    wire [15:0] width = a ? (ui*3)/4 : ui/4;
    wire long_pulse = width > ui/2;
    always @* begin
        out=0; nq=0;
        case(id)
            0: case(q) // sync, two data bits, parity with in-band ACK
                0: nq=a;
                1: nq=a ? 3 : 2;
                2: nq=a ? 5 : 4;
                3: nq=a ? 4 : 5;
                4,5: out=(q[0]==a);
            endcase
            1: case(q) // two long pulses arm a short-pulse reply
                0: nq=long_pulse;
                1: nq=long_pulse ? 2 : 0;
                2: begin out=!long_pulse; nq=long_pulse ? 2 : 0; end
            endcase
            2: begin // request, delayed echo, qualified release
                out=(q==1 && echo && !a);
                nq=echo;
            end
        endcase
    end
endmodule
