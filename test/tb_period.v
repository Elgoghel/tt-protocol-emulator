`timescale 1ns/1ps
module tb_period;
    reg clk=0,rst_n=0,clear=0,x=1;
    wire [20:0] state;
    tt_period_estimator dut(.clk(clk),.rst_n(rst_n),.clear(clear),.arm(1'b1),.pin_in(x),
        .pe_period(state[20:5]),.pe_locked(state[4]),.pe_idle_level(state[3]),
        .pe_harmonic_warn(state[2]),.pe_timeout(state[1]),.pe_overrun(state[0]));
    reg [20:0] gold;
    integer f,n=0,count,age;
    initial begin
        #5 clk=1; #5 clk=0; rst_n=1;
        f=$fopen("period.txt","r");
        while ($fscanf(f,"%d %d %d %h %d\n",clear,x,count,gold,age)==5) begin
            repeat(count) begin
                #5 clk=1; #1;
                if(state!==gold || dut.age!==age[15:0])
                    $fatal(1,"cycle=%d got=%h/%d expected=%h/%d",n,state,dut.age,gold,age);
                if(age<65535) age=age+1;
                n=n+1;
                #4 clk=0;
            end
        end
        if(n<100) $fatal(1,"short run");
        $display("PASS period clocks=%d mismatch=0",n);
        $finish;
    end
endmodule
