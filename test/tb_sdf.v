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
    integer phases [0:4];
    integer j;
    realtime edge_time;
    always @(posedge clk) edge_time=$realtime;
    always @(posedge dut.clkbuf_regs_0_clk.X) if (n==1) begin
        delta=$rtoi(($realtime-edge_time)*1000+0.5);
        $display("Clock probe delay %0d ps",delta);
    end
    // Optional host phase uses the resolved 20% IO budgets, rounded
    // outward by less than 1 ps. Keep the half-cycle control available.
    integer row_id,kind;
    reg [23:0] check_mask,check_want;
    always @(posedge clk) if(rst_n && $test$plusargs("sdc_host")) begin
        row_id=n; kind=phase; check_mask=mask; check_want=want;
        #13.332;
        if ((got & check_mask)!==check_want) begin
            if (errors<6) $display("FAIL row %0d phase %0d got=%h mask=%h want=%h",row_id,kind,got,check_mask,check_want);
            errors=errors+1;
        end
    end
    initial begin
        $sdf_annotate("cells.sdf",dut);
        repeat (6) begin #8.333 clk=1; #8.333 clk=0; end
        rst_n=1;
        for(j=0;j<5;j=j+1) phases[j]=0;
        f=$fopen("../timed6c.hex","r");
        while ($fscanf(f,"%h %h %h %h %d\n",ui,uio,mask,want,phase)==5) begin
            phases[phase]=phases[phase]+1;
            if ($test$plusargs("sdc_host")) begin
                if(n==0) #8.333; else #13.332;
                clk=1;
                fork begin #8.333 clk=0; end join_none
                #3.334;
                if (!phase) burst=burst+1;
                n=n+1;
            end else begin
            #8.333 clk=1;
            #8.332;
            if ((got & mask)!==want) begin
                if (errors<6) $display("FAIL row %0d phase %0d got=%h mask=%h want=%h",n,phase,got,mask,want);
                errors=errors+1;
            end
            if (!phase) burst=burst+1;
            #0.001 clk=0; n=n+1;
            end
        end
        if ($test$plusargs("sdc_host")) #11;
        $display("UART=%0d L-star=%0d SPI=%0d CAN=%0d USB=%0d mismatches=%0d",
                 phases[0],phases[1],phases[2],phases[3],phases[4],errors);
        if (errors || n!=27767 || burst!=5372 || phases[1]!=14017 || phases[2]!=750 || phases[3]!=5454 || phases[4]!=2174 || delta<=0) $fatal(1,"timed replay failed");
        $display("PASS timed replay");
        $finish;
    end
endmodule
