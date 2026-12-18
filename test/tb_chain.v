`timescale 1ps/1ps
module tb_chain;
    reg clk=0,rst_n=0;
    reg [7:0] ui=0,uio=0;
    wire [7:0] reply,pins,oe;
    integer f,n=0,tag=-1,r=0,h=0;
    wire #1800 fixture=pins[0] & oe[0];
    // Calibrate with the same pad path shorted, then insert 1.8 ns.
    wire loopback=uio[4] ? (pins[0] & oe[0]) : fixture;
    tt_um_transducer_top dut(.ui_in(ui),.uio_in({uio[7:2],loopback,uio[0]}),
        .uo_out(reply),.uio_out(pins),.uio_oe(oe),.ena(1'b1),.clk(clk),.rst_n(rst_n));

    reg [7:0] mask,want;
    time origin;
`ifdef CLIFF
    window_scan scan(clk,pins[0],tag);
`endif
    always @(posedge clk) origin=$time;
    always @(posedge pins[0]) if(tag>=0 && tag<66 && oe[0]) begin
        $display("rise %0d %0d",tag,$time-origin);
        r=r+1;
    end
    always @(negedge pins[0]) if(tag>=0 && tag<66 && oe[0]) begin
        $display("fall %0d %0d",tag,$time-origin);
        h=h+1;
    end
    integer checked_row,checked_tag;
    reg [7:0] checked_mask,checked_want;
`ifdef SDC_HOST
    always @(posedge clk) if(rst_n) begin
        checked_row=n; checked_tag=tag; checked_mask=mask; checked_want=want;
        #13332;
        if(checked_tag>=100) $display("csr %0d %0d",checked_tag-100,reply);
        if ((reply & checked_mask)!==checked_want)
            $fatal(1,"row %0d reply=%h expected=%h",checked_row,reply,checked_want);
    end
`endif
    initial begin
`ifdef POST
        $sdf_annotate("cells.sdf",dut);
`endif
        repeat(6) begin #8333 clk=1; #8333 clk=0; end
        rst_n=1;
        f=$fopen("chain.hex","r");
        while ($fscanf(f,"%h %h %h %h %d\n",ui,uio,mask,want,tag)==5) begin
 `ifdef SDC_HOST
            if(n==0) #8333; else #13332;
            clk=1; fork begin #8333 clk=0; end join_none
            #3334;
            n=n+1;
 `else
            #8333 clk=1;
            #8332;
            if(tag>=100) $display("csr %0d %0d",tag-100,reply);
            if ((reply & mask)!==want) $fatal(1,"row %0d reply=%h expected=%h",n,reply,want);
            #1 clk=0; n=n+1;
 `endif
        end
 `ifdef SDC_HOST
        #11000;
 `endif
        if(r!=66 || h!=66) $fatal(1,"row %0d edges %0d %0d",n,r,h);
        $display("PASS CSR and edge counts");
        $finish;
    end
endmodule
