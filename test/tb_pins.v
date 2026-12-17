`timescale 1ns/1ps
module tb_pins;
    reg clk=0,rst_n=0;
    reg [7:0] ui=0,uio=0;
    wire [7:0] reply,pins,oe;
    tt_um_transducer_top dut(ui,uio,reply,pins,oe,1'b1,clk,rst_n);
    reg [23:0] mask,want;
    wire [23:0] got={reply,pins,oe};
    integer f,n=0;
    initial begin
        repeat(5) begin #8.333 clk=1; #8.333 clk=0; end
        rst_n=1;
        f=$fopen("pins.hex","r");
        while ($fscanf(f,"%h %h %h %h\n",ui,uio,mask,want)==4) begin
            #8.333 clk=1; #2;
            if((got & mask)!==(want & mask))
                $fatal(1,"row %0d got=%h mask=%h want=%h",n,got,mask,want);
            #6.333 clk=0; n=n+1;
        end
        if(n<10) $fatal(1,"empty transcript");
        $display("PASS pin rows=%0d",n);
        $finish;
    end
endmodule
