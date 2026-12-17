`timescale 1ns/1ps
`default_nettype none
// Persistent bench. RPCs only transfer host packets and binary queries.
// No hierarchical references to chip internals or the peer's state.
module tb_queries;
    reg clk=0, rst_n=0, clear=1, strobe=0, which=0;
    reg [7:0] ui=0;
    reg [1:0] qualifier=0;
    wire [7:0] reply, pins, oe;
    integer op,id,n,rc,fd,i,t,j;
    reg [127:0] word, result;
    reg [8:0] transfer;
    reg [31:0] witness;
    reg hit;
    wire emulate = op==3;
    wire stimulus = emulate ? pins[2] : pins[0];
    wire response;
    wire [7:0] pads = {qualifier,response,2'b0,pins[2],1'b0,pins[0]};
    device peer(clk,clear,strobe,which,stimulus,response);
    tt_um_transducer_top chip(.ui_in(ui),.uo_out(reply),.uio_in(pads),
        .uio_out(pins),.uio_oe(oe),.clk(clk),.rst_n(rst_n),.ena(1'b1));

    task tick(input [1:0] ctl,input [7:0] value);
        begin
            qualifier=ctl; ui=value;
            #8 clk=1; #8 clk=0;
        end
    endtask

    task query;
        begin
            clear=1;
            which=id[0];
            strobe=0;
            result=0;
            witness=0;
            hit=0;
            tick(3,0); // STOP, then flush pipeline
            repeat(3) tick(0,0);
            tick(3,8'h10);
            clear=0;
            for (t=0; t<=12+8*(n-1) && !hit; t=t+1) begin
                j=t/8;
                strobe=t>=11 && (t%8)==3;
                if (strobe && (stimulus!==word[n-1-((t-11)/8)] ||
                    (emulate ? oe[2] : oe[0])!==1))
                    $fatal(1,"stimulus mismatch cycle=%0d",t);
                if (j<n && t%8==0) tick(3,emulate ? 8'h42 : 8'h41);
                else if (j<n && t%8==1) tick(2,{7'b0,word[n-1-j]});
                else tick(0,0);
                if (reply[5:4]!==0 || (!emulate && oe[2]!==0))
                    $fatal(1,"lane error or shadow bus drive at %0d",t);
                if (t>=12 && t%8==4) begin
                    result={result[126:0],response};
                    if (emulate && (oe[0]!==1 || pins[0]!==response))
                        $fatal(1,"learned lane mismatch cycle=%0d input=%h got=%b target=%b",t,word,pins[0],response);
                end
                if (pins[4]!==0) begin
                    if (op!=2 || pins[4]!==1) $fatal(1,"unexpected irq");
                    hit=1;
                    strobe=0;
                    for (i=0;i<4;i=i+1) begin
                        tick(3,8'h82+i*16);
                        witness[i*8 +: 8]=reply;
                    end
                    if (witness[31:16]!==t[15:0] || witness[6]!==response)
                        $fatal(1,"inconsistent IRQ cycle or output");
                end
            end
            $display("OK %h %h",result,witness);
            $fflush();
        end
    endtask

    initial begin
        repeat(5) tick(0,0);
        rst_n=1;
        forever begin
            rc=$fscanf(32'h80000000,"%d %d %d %h",op,id,n,word);
            if(rc!=4 || op==9) $finish;
            if(op==0) begin
                clear=1; strobe=0;
                fd=$fopen("load.hex","r");
                if(!fd) $fatal(1,"no host stream");
                for (i=0;i<n;i=i+1) begin
                    rc=$fscanf(fd,"%h",transfer);
                    if (rc!=1) $fatal(1,"short host stream");
                    tick({1'b1,transfer[8]},transfer[7:0]);
                end
                $fclose(fd);
                $display("OK loaded");
                $fflush();
            end else begin
                if(n<1 || n>128) $fatal(1,"invalid query length");
                query;
            end
        end
    end
endmodule
`default_nettype wire
