// Replay native pin transactions including long idle and UART runs.
`timescale 1ns/1ps
module tb_switch;
    reg clk=0,rst_n=0;
    reg [7:0] ui=0,uio=0;
    wire [7:0] reply,pins,oe;
    tt_um_transducer_top dut(ui,uio,reply,pins,oe,1'b1,clk,rst_n);
    reg [23:0] want;
    wire [23:0] got={reply,pins,oe};
    integer f,n=0,count,j;
    initial begin
        repeat(6) begin #8 clk=1; #8 clk=0; end
        rst_n=1;
        f=$fopen("switch.hex","r");
        while ($fscanf(f,"%h %h %d %h\n",ui,uio,count,want)==4) begin
            for (j=0;j<count;j=j+1) begin
                #8 clk=1; #2;
                if(j==0 && got!==want)
                    $fatal(1,"row %0d got=%h want=%h",n,got,want);
                #6 clk=0; n=n+1;
            end
        end
        if(n<10) $fatal(1,"empty transcript");
        $display("PASS RLE cycles=%0d",n);
        $finish;
    end
endmodule
