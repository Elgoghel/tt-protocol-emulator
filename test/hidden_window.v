`timescale 1ps/1fs
// Behavioral black-box target. The observer uses only the two verdicts.
// Sample the actual pad waveform at 1 ps spacing. For one transition in
// a clock interval, endpoint tests are sufficient for setup and hold.
module hidden_window;
    reg [16664:0] wave;
    task verdict(input integer phase,input reg previous,output reg accept_new,retain_old);
        begin
            accept_new=(phase>=137) && wave[phase-137]===!previous && wave[phase]===!previous;
            retain_old=(phase+83<16665) && wave[phase+83]===previous && wave[phase]===previous;
        end
    endtask
endmodule

module window_scan(input wire clk,data,input wire [31:0] code);
    hidden_window target();
    integer phase,crossing,late,early,id;
    reg before_edge,accept_new,retain_old;
    always @(posedge clk) if(code<32) begin
        id=code;
        crossing=-1; late=-1; early=-1;
        before_edge=data;
        #0.1;
        for(phase=0;phase<16665;phase=phase+1) begin
            target.wave[phase]=data;
            if(data!==before_edge && crossing<0) crossing=phase;
            #1;
        end
        if(crossing>=0) begin
            for(phase=0;phase<16665;phase=phase+1) begin
                target.verdict(phase,before_edge,accept_new,retain_old);
                if(accept_new && late<0) late=phase;
                if(retain_old) early=phase;
            end
            if(early<0 || late<0) $fatal(1,"receiver interval clipped");
            $display("window %0d %0d %0d %0d %0d",id,before_edge,crossing,late,early);
        end
    end
endmodule
