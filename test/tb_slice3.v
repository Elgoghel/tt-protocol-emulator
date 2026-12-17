`timescale 1ns/1ps
`default_nettype none
// Pin-only fixture. This same bench also runs against Yosys output.
module tb_slice3;
    reg clk=0, rst_n=0;
    reg [7:0] ui=0, control=0, mode=0, peer=0;
    wire [7:0] reply, pins, oe;
    wire line0 = oe[0] ? pins[0] : 1'b1;
    wire line1 = oe[2] ? pins[2] : 1'b1;
    wire bus = mode==3 ? line0 & line1 : mode==4 ? control[0] : line0;
    wire cs_n = oe[3] ? pins[3] : 1'b1;
    wire sclk = oe[2] && pins[2];
    integer edges=0, frames=0, n=0, fd, rc;
    reg miso=1;
    reg [63:0] row;
    reg [7:0] expect_reply, reply_mask, expect_pin, pin_mask;
    // An external Mode 0 slave launches data on falling edges. No
    // knowledge of the internal timers or pipeline is needed.
    wire [7:0] uio = {control[7:6],1'b1,2'b00,line1,miso,bus};
    tt_um_transducer_top dut(.clk(clk),.rst_n(rst_n),.ena(1'b1),
        .ui_in(ui),.uo_out(reply),.uio_in(uio),.uio_out(pins),.uio_oe(oe));
    wire [7:0] checked = {oe[3],oe[2],oe[0],pins[4],cs_n,line1,bus,line0};
    reg prev_cs=1, prev_clk=0;
    initial begin
        repeat(5) begin #8 clk=1; #8 clk=0; end
        rst_n=1;
        fd=$fopen("vectors.hex","r");
        if (!fd) $fatal(1,"missing vectors");
        while (!$feof(fd)) begin
            rc=$fscanf(fd,"%h\n",row);
            {ui,control,mode,peer,expect_reply,reply_mask,expect_pin,pin_mask}=row;
            if (rc!=1) $fatal(1,"bad vector %0d",n);
            #8 clk=1;
            #2;
            if ((reply & reply_mask) !== (expect_reply & reply_mask))
                $fatal(1,"row=%0d mode=%0d reply=%h expected=%h mask=%h",n,mode,reply,expect_reply,reply_mask);
            if ((checked & pin_mask) !== (expect_pin & pin_mask))
                $fatal(1,"row=%0d mode=%0d wires=%b expected=%b mask=%b",n,mode,checked,expect_pin,pin_mask);
            if (mode==3 && ((oe[0] && pins[0]) || (oe[2] && pins[2])))
                $fatal(1,"open drain drove high at row %0d",n);
            if (mode==2) begin
                if (prev_cs && !cs_n) begin
                    if (sclk) $fatal(1,"SCLK must idle low");
                    edges=0;
                    miso=peer[7];
                end
                if (!cs_n && sclk && !prev_clk) edges=edges+1;
                if (!cs_n && !sclk && prev_clk && edges<8) miso=peer[7-edges];
                if (cs_n && !prev_cs) begin
                    if (edges!=8 || sclk) $fatal(1,"bad SPI framing");
                    frames=frames+1;
                end
            end
            prev_cs=cs_n;
            prev_clk=sclk;
            #6 clk=0;
            n=n+1;
        end
        $fclose(fd);
        if (frames!=500) $fatal(1,"SPI frames=%0d",frames);
        $display("PASS single run: rows=%0d SPI frames=%0d",n,frames);
        $finish;
    end
endmodule
`default_nettype wire
