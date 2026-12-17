`timescale 1ns/1ps
module tb_timed;
    reg clk=0,rst_n=0;
    reg [7:0] ui=0;
    reg [1:0] ctl=0;
    reg response=0;
    wire [7:0] reply,pins,oe;
    integer op,id,n,rc,fd,i,t,j,h,gap,reps;
    reg [127:0] word,result,taps;
    reg [8:0] transfer;
    reg [31:0] witness;
    reg [15:0] prng;
    reg [15:0] steps,failures,elapsed=0,period;
    reg [3:0] q;
    reg hit,previous;
    wire [3:0] nxt;
    wire out,beacon;
    wire [7:0] pads = {ctl,response,3'b0,beacon,pins[0]};
    timed_targets peer(id[1:0],op==6 ? word[5:2] : q,
        op==6 ? word[0] : pins[0],op==6 ? word[1] : pins[4],elapsed,nxt,out,beacon);
    tt_um_transducer_top chip(ui,pads,reply,pins,oe,1'b1,clk,rst_n);
    task tick(input [1:0] c,input [7:0] v);
        begin ctl=c;ui=v; #8.333 clk=1; #8.333 clk=0; end
    endtask
    task trial;
        begin
            prng=word[15:0];
            q=0;previous=0;response=0;result=0;taps=0;hit=0;
            tick(3,0);tick(3,8'h10);
            for(j=0;j<n && !hit;j=j+1) begin
                if(j==0) tick(0,0);
                if(oe[0]!==1 || (op==4 ? oe[2]!==1 : oe[2]!==0))
                    $fatal(1,"unsafe directions %h",oe);
                if(id==2 && (oe[4]!==1 || pins[4]!==previous))
                    $fatal(1,"missing product token");
                if(pins[0]!==prng[0]) $fatal(1,"incorrect driving symbol");
                prng=(prng>>1) ^ (prng[0] ? word[31:16] : 16'b0);
                previous=pins[0];
                response=out ^ (op==3 && j==n-1 && word[64+h]);
                result={result[126:0],response};
                q=nxt;
                for(t=1;t<=gap;t=t+1) begin
                    if(op==4 && t==4) begin
                        tick(3,8'hed);
                        taps={taps[122:0],reply[4:0]};
                    end else tick(0,0);
                    if(t==1 && id==2 && pins[4]!==previous) $fatal(1,"bad echo");
                    if(op==4 && t==3 && pins[2]!==response)
                        $fatal(1,"holdout mismatch device=%0d symbol=%0d",id,j);
                    if((op==2 || op==3) && reply[6]) hit=1;
                end
            end
        end
    endtask
    initial begin
        repeat(5) tick(0,0);
        rst_n=1;
        forever begin
            rc=$fscanf(32'h80000000,"%d %d %d %h",op,id,n,word);
            if(rc!=4 || op==9) $finish;
            if(op==0) begin
                fd=$fopen("load.hex","r");
                if(!fd) $fatal(1,"no host stream");
                for(i=0;i<n;i=i+1) begin
                    rc=$fscanf(fd,"%h",transfer);
                    if(rc!=1) $fatal(1,"short host stream");
                    tick({1'b1,transfer[8]},transfer[7:0]);
                end
                $fclose(fd);
                $display("OK loaded");
            end else if(op==5) begin
                elapsed=0;
                tick(3,8'hf1);
                for(elapsed=0;elapsed<320;elapsed=elapsed+1) tick(0,0);
                tick(3,8'hf8);period[7:0]=reply;
                tick(3,8'hf9);period[15:8]=reply;
                tick(3,8'hfa);
                $display("OK %h %h",period,reply);
                tick(3,8'hf4);
            end else if(op==6) begin
                #1; $display("OK %h %h",nxt,out);
            end else begin
                gap=word[55:40];reps=word[63:56];
                tick(3,0);
                tick(3,8'he8);
                tick(3,8'hd4);tick(2,gap);tick(2,gap>>8);
                tick(3,gap==1 ? 8'hd1 : 8'hd3);
                for(i=0;i<4;i=i+1) tick(2,word[i*8 +: 8]);
                tick(2,n);tick(2,0);
                for(h=0;h<reps;h=h+1) trial;
                if(op==3) begin
                    tick(3,8'he6);failures[7:0]=reply;
                    tick(3,8'he7);failures[15:8]=reply;
                    $display("OK %h",failures);
                end else if(op==2) begin
                    tick(3,8'he0);steps[7:0]=reply;
                    tick(3,8'he1);steps[15:8]=reply;
                    for(i=0;i<4;i=i+1) begin
                        tick(3,8'h82+i*16);
                        witness[i*8 +: 8]=reply;
                    end
                    $display("OK %h %h",steps,witness);
                end else $display("OK %h %h",result,taps);
            end
            $fflush();
        end
    end
endmodule
