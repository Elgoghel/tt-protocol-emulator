`default_nettype none
`timescale 1ns / 1ps

// Self-checking RTL test for the open-drain tables on one wired bus with a
// pull-up: master runs table_open_drain_tx, slave runs table_open_drain_rx.
// The 200-byte ACK run must deliver every byte, and a second pair with
// table_open_drain_rx_noack must drop the byte and raise the master error.
//
// Lanes reset high-Z (IDLE_Z = 1). Only 0 drives the bus; a 1 releases it.
// After each byte both lanes must return to IDLE before the next push: a new
// START while the slave still drives its ACK would not create a falling edge.

module tb_open_drain;

    reg clk = 1'b0;
    reg rst_n = 1'b0;

    // Good pair: ACK present.
    wire m_pin, s_pin, m_oe, s_oe;
    wire good_bus;
    wire [8:0]  mt_addr, st_addr;
    wire [31:0] mt_word, st_word;
    wire        m_not_full, s_rx_valid;
    wire [7:0]  s_rx;
    wire        m_err, s_err;

    reg         m_push = 1'b0;
    reg  [7:0]  m_data = 8'h00;
    reg         s_pop  = 1'b0;

    // No-ACK pair: slave sends no ACK.
    wire n_pin, a_pin, n_oe, a_oe;
    wire noack_bus;
    wire [8:0]  nt_addr, at_addr;
    wire [31:0] nt_word, at_word;
    wire        n_not_full, a_rx_valid;
    wire [7:0]  a_rx;
    wire        n_err, a_err;

    reg         n_push = 1'b0;
    reg  [7:0]  n_data = 8'h00;
    reg         a_pop  = 1'b0;

    assign good_bus  = ((m_oe && !m_pin) || (s_oe && !s_pin)) ? 1'b0 : 1'b1;
    assign noack_bus = ((n_oe && !n_pin) || (a_oe && !a_pin)) ? 1'b0 : 1'b1;

    table_open_drain_tx    mt_rom (.addr(mt_addr), .data(mt_word));
    table_open_drain_rx    st_rom (.addr(st_addr), .data(st_word));
    table_open_drain_tx    nt_rom (.addr(nt_addr), .data(nt_word));
    table_open_drain_rx_noack at_rom (.addr(at_addr), .data(at_word));

    tt_lane #(
        .INIT_STATE   (5'd0),
        .INIT_MASK    (3'b100),
        .FRAME_BITS   (5'd8),
        .MSB_FIRST    (1'b0),
        .IDLE_PIN     (1'b1),
        .IDLE_Z       (1'b1),
        .PIN_OE_ENABLE(1'b1)
    ) master (
        .clk       (clk),
        .rst_n     (rst_n),
        .pin_in    (good_bus),
        .pin_out   (m_pin),
        .pin_oe    (m_oe),
        .table_addr(mt_addr),
        .table_data(mt_word),
        .tx_push   (m_push),
        .tx_data   (m_data),
        .tx_not_full(m_not_full),
        .rx_pop    (1'b0),
        .rx_data   (),
        .rx_valid  (),
        .ext_sync  (1'b0),
        .glitch    (1'b0),
        .err_flag  (m_err)
    );

    tt_lane #(
        .INIT_STATE   (5'd0),
        .INIT_MASK    (3'b010),
        .FRAME_BITS   (5'd8),
        .MSB_FIRST    (1'b0),
        .IDLE_PIN     (1'b1),
        .IDLE_Z       (1'b1),
        .PIN_OE_ENABLE(1'b1)
    ) slave (
        .clk       (clk),
        .rst_n     (rst_n),
        .pin_in    (good_bus),
        .pin_out   (s_pin),
        .pin_oe    (s_oe),
        .table_addr(st_addr),
        .table_data(st_word),
        .tx_push   (1'b0),
        .tx_data   (8'h00),
        .tx_not_full(),
        .rx_pop    (s_pop),
        .rx_data   (s_rx),
        .rx_valid  (s_rx_valid),
        .ext_sync  (1'b0),
        .glitch    (1'b0),
        .err_flag  (s_err)
    );

    tt_lane #(
        .INIT_STATE   (5'd0),
        .INIT_MASK    (3'b100),
        .FRAME_BITS   (5'd8),
        .MSB_FIRST    (1'b0),
        .IDLE_PIN     (1'b1),
        .IDLE_Z       (1'b1),
        .PIN_OE_ENABLE(1'b1)
    ) noack_master (
        .clk       (clk),
        .rst_n     (rst_n),
        .pin_in    (noack_bus),
        .pin_out   (n_pin),
        .pin_oe    (n_oe),
        .table_addr(nt_addr),
        .table_data(nt_word),
        .tx_push   (n_push),
        .tx_data   (n_data),
        .tx_not_full(n_not_full),
        .rx_pop    (1'b0),
        .rx_data   (),
        .rx_valid  (),
        .ext_sync  (1'b0),
        .glitch    (1'b0),
        .err_flag  (n_err)
    );

    tt_lane #(
        .INIT_STATE   (5'd0),
        .INIT_MASK    (3'b010),
        .FRAME_BITS   (5'd8),
        .MSB_FIRST    (1'b0),
        .IDLE_PIN     (1'b1),
        .IDLE_Z       (1'b1),
        .PIN_OE_ENABLE(1'b1)
    ) noack_slave (
        .clk       (clk),
        .rst_n     (rst_n),
        .pin_in    (noack_bus),
        .pin_out   (a_pin),
        .pin_oe    (a_oe),
        .table_addr(at_addr),
        .table_data(at_word),
        .tx_push   (1'b0),
        .tx_data   (8'h00),
        .tx_not_full(),
        .rx_pop    (a_pop),
        .rx_data   (a_rx),
        .rx_valid  (a_rx_valid),
        .ext_sync  (1'b0),
        .glitch    (1'b0),
        .err_flag  (a_err)
    );

    always #5 clk = ~clk;  // 100 MHz, 8-cycle table bit period

    localparam integer N_BYTES = 200;
    reg [7:0] tx_bytes [0:N_BYTES-1];
    reg [7:0] noack_byte;

    integer i;
    integer errors;
    integer timeout;
    integer cycles;
    reg [7:0] lfsr;

    always @(posedge clk) cycles <= cycles + 1;

    initial begin
        $dumpfile("tb_open_drain.vcd");
        $dumpvars(0, tb_open_drain);

        errors = 0;
        cycles = 0;
        lfsr = 8'hC3;
        for (i = 0; i < N_BYTES; i = i + 1) begin
            case (i)
                0: tx_bytes[i] = 8'h00;
                1: tx_bytes[i] = 8'hFF;
                2: tx_bytes[i] = 8'hA5;
                3: tx_bytes[i] = 8'h5A;
                4: tx_bytes[i] = 8'h01;
                5: tx_bytes[i] = 8'h80;
                default: begin
                    lfsr = {lfsr[6:0],
                            lfsr[7] ^ lfsr[5] ^ lfsr[4] ^ lfsr[3]};
                    tx_bytes[i] = lfsr;
                end
            endcase
        end
        noack_byte = 8'h5A;

        rst_n = 1'b0;
        repeat (5) @(posedge clk);
        rst_n = 1'b1;
        @(posedge clk);

        // 200 bytes with ACK.
        for (i = 0; i < N_BYTES; i = i + 1) begin
            timeout = 0;
            while (!m_not_full) begin
                @(posedge clk);
                timeout = timeout + 1;
                if (timeout > 10000) begin
                    $fatal(1, "timeout waiting for open-drain TX FIFO at byte %0d", i);
                end
            end

            m_data = tx_bytes[i];
            m_push = 1'b1;
            @(posedge clk);
            m_push = 1'b0;

            timeout = 0;
            while (!s_rx_valid) begin
                @(posedge clk);
                timeout = timeout + 1;
                if (timeout > 10000) begin
                    $fatal(1, "timeout waiting for open-drain RX at byte %0d", i);
                end
            end

            if (s_rx !== tx_bytes[i]) begin
                $display("Open-drain mismatch byte %0d: expected %02x got %02x",
                         i, tx_bytes[i], s_rx);
                errors = errors + 1;
            end

            s_pop = 1'b1;
            @(posedge clk);
            s_pop = 1'b0;

            // Let the master finish ACK_WAIT and the slave release the bus.
            timeout = 0;
            while (master.state != 5'd0 || slave.state != 5'd0) begin
                @(posedge clk);
                timeout = timeout + 1;
                if (timeout > 10000) begin
                    $fatal(1, "timeout waiting for open-drain idle at byte %0d", i);
                end
            end

            if (m_err !== 1'b0 || s_err !== 1'b0) begin
                $display("Open-drain error flag set at byte %0d", i);
                errors = errors + 1;
            end
        end

        // One byte with no ACK: the slave must deliver it, the master must flag.
        timeout = 0;
        while (!n_not_full) begin
            @(posedge clk);
            timeout = timeout + 1;
            if (timeout > 10000) begin
                $fatal(1, "timeout waiting for no-ACK TX FIFO");
            end
        end

        n_data = noack_byte;
        n_push = 1'b1;
        @(posedge clk);
        n_push = 1'b0;

        timeout = 0;
        while (!a_rx_valid) begin
            @(posedge clk);
            timeout = timeout + 1;
            if (timeout > 10000) begin
                $fatal(1, "timeout waiting for no-ACK RX");
            end
        end

        if (a_rx !== noack_byte) begin
            $display("No-ACK byte mismatch: expected %02x got %02x",
                     noack_byte, a_rx);
            errors = errors + 1;
        end

        timeout = 0;
        while (noack_master.state != 5'd0 || noack_slave.state != 5'd0) begin
            @(posedge clk);
            timeout = timeout + 1;
            if (timeout > 10000) begin
                $fatal(1, "timeout waiting for no-ACK idle");
            end
        end

        if (n_err !== 1'b1) begin
            $display("No-ACK master error flag was not raised");
            errors = errors + 1;
        end
        if (a_err !== 1'b0) begin
            $display("No-ACK slave error flag was raised");
            errors = errors + 1;
        end

        $display("[RTL open-drain] bytes=%0d noack=1 cycles=%0d errors=%0d",
                 N_BYTES, cycles, errors);
        if (errors == 0) begin
            $display("RESULT: PASS");
        end else begin
            $display("RESULT: FAIL");
            $fatal(1, "RTL open-drain had %0d errors", errors);
        end
        $finish;
    end

    wire _unused = &{a_pop, s_pin, a_pin, 1'b0};

endmodule

`default_nettype wire
