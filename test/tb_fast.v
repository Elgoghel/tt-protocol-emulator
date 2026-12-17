`timescale 1ns/1ps
module tb_fast;
    reg clk=0, rst_n=0;
    reg [7:0] ui=0,uio=0;
    wire [7:0] r,p,o;
    tt_um_transducer_top dut(ui,uio,r,p,o,1'b1,clk,rst_n);
    wire [127:0] got [0:1];
    genvar i;
    generate for(i=0;i<2;i=i+1) begin
`define D dut.lanes[i].core
        assign got[i]={`D.state,`D.mask,`D.timer,`D.bit_cnt,`D.pin_v,`D.pin_z,
          `D.tx_shreg,`D.rx_shreg,`D.crc,`D.err_q,`D.edge_count,`D.pending,`D.spec,
          `D.emit_sync,dut.men[i],dut.men[i] ? dut.addr[i] : 9'b0};
`undef D
    end endgenerate
    integer f,n=0;
    reg [127:0] a,b;
    reg check;
    initial begin
        repeat (4) begin #8 clk=1; #8 clk=0; end
        rst_n=1;
        f=$fopen("fast.hex","r");
        while ($fscanf(f,"%h %h %h %h %h\n",ui,uio,check,a,b)==5) begin
            #8 clk=1; #2;
            if(check && {got[0],got[1]} !== {a,b})
              $fatal(1,"row %d got %h %h want %h %h",n,got[0],got[1],a,b);
            #6 clk=0; n=n+1;
        end
        if(n<1000) $fatal(1,"short test");
        $display("PASS fast rows=%0d",n);
        $finish;
    end
endmodule
