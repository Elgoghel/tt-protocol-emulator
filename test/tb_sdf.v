`timescale 1ns/1ps
module tb_sdf;
    reg clk=0, rst_n=0;
    reg [7:0] ui=0, uio=0;
    wire [7:0] reply,pins,oe;
    tt_um_transducer_top dut(.ui_in(ui),.uio_in(uio),.uo_out(reply),.uio_out(pins),
        .uio_oe(oe),.ena(1'b1),.clk(clk),.rst_n(rst_n));
    wire [23:0] got={reply,pins,oe};
    reg [23:0] mask,want;
    integer f,n=0,phase,errors=0,burst=0,delta=0;
    realtime edge_time;
    always @(posedge clk) edge_time=$realtime;
    always @(posedge dut.clkbuf_regs_0_clk.X) if (n==1) begin
        delta=$rtoi(($realtime-edge_time)*1000+0.5);
        $display("Clock probe delay %0d ps",delta);
    end
    initial begin
        $sdf_annotate("cells.sdf",dut);
        repeat (6) begin #8.333 clk=1; #8.333 clk=0; end
        rst_n=1;
        f=$fopen("../timed6c.hex","r");
        while ($fscanf(f,"%h %h %h %h %d\n",ui,uio,mask,want,phase)==5) begin
            #8.333 clk=1;
            #8.332;
            if ((got & mask)!==want) begin
                if (errors<6) $display("FAIL row %0d phase %0d got=%h mask=%h want=%h",n,phase,got,mask,want);
                errors=errors+1;
            end
            if (!phase) burst=burst+1;
            #0.001 clk=0; n=n+1;
        end
        $display("UART clocks=%0d L-star clocks=%0d mismatches=%0d",burst,n-burst,errors);
        if (errors || n!=19389 || burst!=5372 || delta<=0) $fatal(1,"timed replay failed");
        $display("PASS timed replay");
        $finish;
    end
endmodule
