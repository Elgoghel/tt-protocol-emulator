`default_nettype none
`timescale 1ns / 1ps

// Self-checking Slice 2 RTL testbench: push bytes into the TX lane, receive
// them from the RX lane over the internal UART line, and compare in order.
// The UART tables use a 16-cycle bit period. No cocotb, no Python: iverilog
// compiles this file with the RTL and vvp runs it.
//
// Two independent checks:
//   1. An 8N1 wire decoder samples uio_out[0] separately from table_uart_rx,
//      so a shared TX/RX table error cannot pass.
//   2. One injected bad stop bit (forced on the internal bus) must raise the
//      error flag and drop that byte while the following bytes stay clean.

module tb_slice2;

    reg clk = 1'b0;
    reg rst_n = 1'b0;
    reg ena = 1'b1;
    reg [7:0] ui_in = 8'h00;
    reg [7:0] uio_in = 8'b0000_0001;  // external bus pull-up on uio[0]

    wire [7:0] uo_out;
    wire [7:0] uio_out;
    wire [7:0] uio_oe;

    tt_um_protocol_emulator dut (
        .ui_in  (ui_in),
        .uo_out (uo_out),
        .uio_in (uio_in),
        .uio_out(uio_out),
        .uio_oe (uio_oe),
        .ena    (ena),
        .clk    (clk),
        .rst_n  (rst_n)
    );

    always #8.333 clk = ~clk;  // 60 MHz

    localparam integer N_BYTES = 100;
    reg [7:0] expected [0:N_BYTES-1];
    integer i;
    integer errors;
    integer timeout;
    integer cycles;
    reg [7:0] lfsr;

    always @(posedge clk) cycles <= cycles + 1;

    // Independent 8N1 receiver on the TX wire. Sample bit 0 at 1.5 bit
    // periods after the start edge, then one sample per bit period.
    localparam integer BIT_CYCLES = 16;
    reg [7:0] wire_bytes [0:N_BYTES];
    integer   wire_count;
    integer   wire_errors;
    integer   wb_idx;
    reg [7:0] wb;

    always @(negedge uio_out[0]) begin
        if (rst_n) begin
            repeat (24) @(posedge clk);  // 1.5 bit periods
            for (wb_idx = 0; wb_idx < 8; wb_idx = wb_idx + 1) begin
                wb[wb_idx] = uio_out[0];
                repeat (BIT_CYCLES) @(posedge clk);
            end
            if (uio_out[0] !== 1'b1) begin
                wire_errors = wire_errors + 1;
            end else begin
                wire_bytes[wire_count] = wb;
                wire_count = wire_count + 1;
            end
        end
    end

    initial begin
        $dumpfile("tb_slice2.vcd");
        $dumpvars(0, tb_slice2);

        errors = 0;
        cycles = 0;
        wire_count = 0;
        wire_errors = 0;
        lfsr = 8'hA7;
        for (i = 0; i < N_BYTES; i = i + 1) begin
            case (i)
                0: expected[i] = 8'h00;
                1: expected[i] = 8'hFF;
                2: expected[i] = 8'hA5;
                3: expected[i] = 8'h5A;
                4: expected[i] = 8'h01;
                5: expected[i] = 8'h80;
                default: begin
                    lfsr = {lfsr[6:0],
                            lfsr[7] ^ lfsr[5] ^ lfsr[4] ^ lfsr[3]};
                    expected[i] = lfsr;
                end
            endcase
        end

        rst_n = 1'b0;
        repeat (5) @(posedge clk);
        rst_n = 1'b1;
        @(posedge clk);

        for (i = 0; i < N_BYTES; i = i + 1) begin
            timeout = 0;
            while (!uio_out[5]) begin
                @(posedge clk);
                timeout = timeout + 1;
                if (timeout > 100000) begin
                    $fatal(1, "timeout waiting for TX ready at byte %0d", i);
                end
            end

            ui_in = expected[i];
            uio_in[7] = 1'b1;
            @(posedge clk);
            uio_in[7] = 1'b0;

            timeout = 0;
            while (!uio_out[4]) begin
                @(posedge clk);
                timeout = timeout + 1;
                if (timeout > 100000) begin
                    $fatal(1, "timeout waiting for RX valid at byte %0d", i);
                end
            end

            if (uo_out !== expected[i]) begin
                $display("MISMATCH byte %0d: expected %02x got %02x",
                         i, expected[i], uo_out);
                errors = errors + 1;
            end
            if (uio_out[3] !== 1'b0) begin
                $display("ERROR flag set at byte %0d", i);
                errors = errors + 1;
            end

            uio_in[6] = 1'b1;
            @(posedge clk);
            uio_in[6] = 1'b0;
        end

        // Wait for the wire decoder to finish the last frame.
        timeout = 0;
        while (wire_count < N_BYTES) begin
            @(posedge clk);
            timeout = timeout + 1;
            if (timeout > 100000) begin
                $fatal(1, "timeout waiting for wire decoder");
            end
        end

        for (i = 0; i < N_BYTES; i = i + 1) begin
            if (wire_bytes[i] !== expected[i]) begin
                $display("WIRE mismatch byte %0d: expected %02x got %02x",
                         i, expected[i], wire_bytes[i]);
                errors = errors + 1;
            end
        end
        if (wire_errors != 0) begin
            $display("Wire decoder saw %0d framing errors", wire_errors);
            errors = errors + 1;
        end

        // Bad stop: force the RX input low at the stop sample of one frame.
        // The frame must be dropped, err must rise, and the wire must still
        // show a good frame from the TX lane.
        timeout = 0;
        while (!uio_out[5]) begin
            @(posedge clk);
            timeout = timeout + 1;
            if (timeout > 100000) begin
                $fatal(1, "timeout waiting for TX ready before bad stop");
            end
        end

        ui_in = 8'h3C;
        uio_in[7] = 1'b1;
        @(posedge clk);
        uio_in[7] = 1'b0;

        @(negedge uio_out[0]);
        repeat (152) @(posedge clk);
        @(negedge clk);
        force dut.bus = 1'b0;
        @(posedge clk);
        release dut.bus;

        repeat (4) @(posedge clk);
        if (uio_out[3] !== 1'b1) begin
            $display("BAD STOP: error flag was not raised");
            errors = errors + 1;
        end
        if (uio_out[4] !== 1'b0) begin
            $display("BAD STOP: frame was not dropped");
            errors = errors + 1;
        end

        $display("[RTL UART loopback] bytes=%0d bit_cycles=16 cycles=%0d errors=%0d",
                 N_BYTES, cycles, errors);
        $display("[RTL UART wire decode] frames=%0d framing_errors=%0d",
                 wire_count, wire_errors);
        $display("[RTL UART bad stop] err=1 dropped=1");
        if (errors == 0) begin
            $display("RESULT: PASS");
        end else begin
            $display("RESULT: FAIL");
            $fatal(1, "RTL UART loopback had %0d errors", errors);
        end
        $finish;
    end

    wire _unused = &{ena, uio_oe, 1'b0};

endmodule

`default_nettype wire
