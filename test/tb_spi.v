`default_nettype none
`timescale 1ns / 1ps

// Self-checking RTL test for table_spi_mode0: two lanes cross-wired as a
// full-duplex master/slave pair. Each lane shifts out its TX byte while
// shifting in the peer's byte. 500 bytes, checked in both directions.
//
// The SPI table is MSB-first with an 8-cycle bit period. The lanes start
// driving low (IDLE_PIN = 0), so the first FIFO event loads both shregs and
// the pair steps in lockstep.

module tb_spi;

    reg clk = 1'b0;
    reg rst_n = 1'b0;

    wire m_pin, s_pin, m_oe, s_oe;
    wire m_in, s_in;

    wire [8:0]  m_addr, s_addr;
    wire [31:0] m_word, s_word;
    wire        m_not_full, s_not_full;
    wire        m_rx_valid, s_rx_valid;
    wire [7:0]  m_rx, s_rx;
    wire        m_err, s_err;

    reg         m_push = 1'b0;
    reg  [7:0]  m_data = 8'h00;
    reg         s_push = 1'b0;
    reg  [7:0]  s_data = 8'h00;
    reg         m_pop  = 1'b0;
    reg         s_pop  = 1'b0;

    assign m_in = s_pin;
    assign s_in = m_pin;

    table_spi_mode0 m_rom (.addr(m_addr), .data(m_word));
    table_spi_mode0 s_rom (.addr(s_addr), .data(s_word));

    tt_lane #(
        .INIT_STATE   (5'd0),
        .INIT_MASK    (3'b100),
        .FRAME_BITS   (5'd8),
        .MSB_FIRST    (1'b1),
        .IDLE_PIN     (1'b0),
        .PIN_OE_ENABLE(1'b1)
    ) master (
        .clk       (clk),
        .rst_n     (rst_n),
        .pin_in    (m_in),
        .pin_out   (m_pin),
        .pin_oe    (m_oe),
        .table_addr(m_addr),
        .table_data(m_word),
        .tx_push   (m_push),
        .tx_data   (m_data),
        .tx_not_full(m_not_full),
        .rx_pop    (m_pop),
        .rx_data   (m_rx),
        .rx_valid  (m_rx_valid),
        .ext_sync  (1'b0),
        .glitch    (1'b0),
        .err_flag  (m_err)
    );

    tt_lane #(
        .INIT_STATE   (5'd0),
        .INIT_MASK    (3'b100),
        .FRAME_BITS   (5'd8),
        .MSB_FIRST    (1'b1),
        .IDLE_PIN     (1'b0),
        .PIN_OE_ENABLE(1'b1)
    ) slave (
        .clk       (clk),
        .rst_n     (rst_n),
        .pin_in    (s_in),
        .pin_out   (s_pin),
        .pin_oe    (s_oe),
        .table_addr(s_addr),
        .table_data(s_word),
        .tx_push   (s_push),
        .tx_data   (s_data),
        .tx_not_full(s_not_full),
        .rx_pop    (s_pop),
        .rx_data   (s_rx),
        .rx_valid  (s_rx_valid),
        .ext_sync  (1'b0),
        .glitch    (1'b0),
        .err_flag  (s_err)
    );

    always #5 clk = ~clk;  // 100 MHz, 8-cycle table bit period

    localparam integer N_BYTES = 500;
    reg [7:0] m_tx [0:N_BYTES-1];
    reg [7:0] s_tx [0:N_BYTES-1];

    integer i;
    integer b;
    integer errors;
    integer timeout;
    integer cycles;
    reg [7:0] lfsr;

    always @(posedge clk) cycles <= cycles + 1;

    initial begin
        $dumpfile("tb_spi.vcd");
        $dumpvars(0, tb_spi);

        errors = 0;
        cycles = 0;
        lfsr = 8'h3B;
        for (i = 0; i < N_BYTES; i = i + 1) begin
            case (i)
                0: begin m_tx[i] = 8'h00; s_tx[i] = 8'hFF; end
                1: begin m_tx[i] = 8'hFF; s_tx[i] = 8'h00; end
                2: begin m_tx[i] = 8'hA5; s_tx[i] = 8'h5A; end
                3: begin m_tx[i] = 8'h5A; s_tx[i] = 8'hA5; end
                default: begin
                    lfsr = {lfsr[6:0],
                            lfsr[7] ^ lfsr[5] ^ lfsr[4] ^ lfsr[3]};
                    m_tx[i] = lfsr;
                    lfsr = {lfsr[6:0],
                            lfsr[7] ^ lfsr[5] ^ lfsr[4] ^ lfsr[3]};
                    s_tx[i] = lfsr;
                end
            endcase
        end

        rst_n = 1'b0;
        repeat (5) @(posedge clk);
        rst_n = 1'b1;
        @(posedge clk);

        for (i = 0; i < N_BYTES; i = i + 1) begin
            timeout = 0;
            while (!m_not_full || !s_not_full) begin
                @(posedge clk);
                timeout = timeout + 1;
                if (timeout > 1000) begin
                    $fatal(1, "timeout waiting for TX FIFO at byte %0d", i);
                end
            end

            m_data = m_tx[i];
            s_data = s_tx[i];
            m_push = 1'b1;
            s_push = 1'b1;
            @(posedge clk);
            m_push = 1'b0;
            s_push = 1'b0;

            timeout = 0;
            while (!m_rx_valid || !s_rx_valid) begin
                @(posedge clk);
                timeout = timeout + 1;
                if (timeout > 1000) begin
                    $fatal(1, "timeout waiting for RX at byte %0d", i);
                end
            end

            if (m_rx !== s_tx[i]) begin
                $display("SPI mismatch byte %0d: slave->master expected %02x got %02x",
                         i, s_tx[i], m_rx);
                errors = errors + 1;
            end
            if (s_rx !== m_tx[i]) begin
                $display("SPI mismatch byte %0d: master->slave expected %02x got %02x",
                         i, m_tx[i], s_rx);
                errors = errors + 1;
            end
            if (m_err !== 1'b0 || s_err !== 1'b0) begin
                $display("SPI error flag set at byte %0d", i);
                errors = errors + 1;
            end

            m_pop = 1'b1;
            s_pop = 1'b1;
            @(posedge clk);
            m_pop = 1'b0;
            s_pop = 1'b0;
        end

        $display("[RTL SPI Mode 0] bytes=%0d bit_cycles=8 cycles=%0d errors=%0d",
                 N_BYTES, cycles, errors);
        if (errors == 0) begin
            $display("RESULT: PASS");
        end else begin
            $display("RESULT: FAIL");
            $fatal(1, "RTL SPI had %0d errors", errors);
        end
        $finish;
    end

    wire _unused = &{m_oe, s_oe, b, 1'b0};

endmodule

`default_nettype wire
