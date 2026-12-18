`timescale 1ps/1ps
module tb_chain;
    reg clk=0,rst_n=0;
    reg [7:0] ui=0,uio=0;
    wire [7:0] reply,pins,oe;
    wire #1800 loopback=pins[0] & oe[0];
    tt_um_transducer_top dut(.ui_in(ui),.uio_in({uio[7:2],loopback,uio[0]}),
        .uo_out(reply),.uio_out(pins),.uio_oe(oe),.ena(1'b1),.clk(clk),.rst_n(rst_n));
    integer f,n=0,tag=-1,r=0,h=0;
    reg [7:0] mask,want;
    time origin;
`ifdef CLIFF
    window_scan scan(clk,pins[0],tag);
`endif
    always @(posedge clk) origin=$time;
    always @(posedge pins[0]) if(tag>=0 && tag<34 && oe[0]) begin
        $display("rise %0d %0d",tag,$time-origin);
        r=r+1;
    end
    always @(negedge pins[0]) if(tag>=0 && tag<34 && oe[0]) begin
        $display("fall %0d %0d",tag,$time-origin);
        h=h+1;
    end
    initial begin
`ifdef POST
        $sdf_annotate("cells.sdf",dut);
`endif
        repeat(6) begin #8333 clk=1; #8333 clk=0; end
        rst_n=1;
        f=$fopen("chain.hex","r");
        while ($fscanf(f,"%h %h %h %h %d\n",ui,uio,mask,want,tag)==5) begin
            #8333 clk=1;
            #8332;
            if(tag>=100) $display("csr %0d %0d",tag-100,reply);
            if ((reply & mask)!==want) $fatal(1,"row %0d reply=%h expected=%h",n,reply,want);
            #1 clk=0; n=n+1;
        end
        if(r!=34 || h!=34) $fatal(1,"row %0d edges %0d %0d",n,r,h);
        $display("PASS CSR and edge counts");
        $finish;
    end
endmodule
