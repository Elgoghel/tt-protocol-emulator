`timescale 1ns/1ps
`default_nettype none
// Integer-cycle acquisition. The input is already synchronized. Two
// consecutive matching samples qualify an edge. Phase replaces division.
module tt_period_estimator (
    input wire clk, rst_n, clear, arm, pin_in,
    output wire pe_locked, pe_harmonic_warn,
    output reg pe_idle_level, pe_timeout, pe_overrun,
    output reg [15:0] pe_period
);
    reg prev, level, seen, odd_span;
    reg [15:0] age, phase, longest;
    reg parity;
    reg [3:0] confidence;
    wire change = prev == pin_in && level != pin_in;
    wire boundary = phase + 1'b1 == pe_period;
    wire consistent = phase <= 1 || boundary;
    wire shorter = pe_period == 0 || age < pe_period - 1'b1;
    assign pe_locked = arm && !pe_timeout && confidence >= 6;
    // Constant edge spacing and exclusively even longer runs are ambiguous.
    assign pe_harmonic_warn = pe_period != 0 && !odd_span;
    always @(posedge clk) begin
        if (!rst_n || clear || !arm) begin
            prev <= pin_in;
            level <= pin_in;
            pe_idle_level <= pin_in;
            pe_period <= 0;
            age <= 0;
            phase <= 0;
            longest <= 0;
            parity <= 0;
            seen <= 0;
            confidence <= 0;
            odd_span <= 0;
            pe_timeout <= 0;
            pe_overrun <= 0;
        end else begin
            prev <= pin_in;
            if (change) begin
                level <= pin_in;
                seen <= 1;
                age <= 1;
                phase <= 1;
                parity <= 0;
                pe_timeout <= 0;
                if (age > longest) begin
                    longest <= age;
                    pe_idle_level <= level;
                end
                if (seen && !pe_timeout && age >= 4) begin
                    if (shorter) begin
                        pe_period <= age;
                        confidence <= 1;
                        odd_span <= 0;
                    end else if (consistent) begin
                        if (confidence != 15) confidence <= confidence + 1'b1;
                        if ((parity ^ boundary) && age - 1'b1 > pe_period) odd_span <= 1;
                    end else confidence <= 0;
                end else confidence <= 0;
            end else if (&age) begin
                pe_timeout <= 1;
                pe_overrun <= seen;
                pe_idle_level <= level;
                confidence <= 0;
            end else begin
                age <= age + 1'b1;
                if (pe_period != 0) begin
                    phase <= boundary ? 0 : phase + 1'b1;
                    if (boundary) parity <= !parity;
                end
            end
        end
    end
`ifdef FORMAL
`ifndef TOP_ONLY
    // Prove reset and saturation even from arbitrary initial state.
    reg past_valid=0;
    reg was_reset=0;
    always @(posedge clk) begin
        past_valid <= 1;
        if (!rst_n) was_reset <= 1;
        if (past_valid) begin
            if ($past(!rst_n || clear || !arm)) begin
                assert(age==0 && pe_period==0 && confidence==0);
                assert(!pe_locked && !pe_overrun && !pe_timeout && !pe_harmonic_warn);
            end else if ($past(change)) assert(age==1);
            else if ($past(age)==65535) begin
                assert(age==65535 && pe_timeout && !pe_locked);
                if ($past(seen)) assert(pe_overrun);
            end else assert(age==$past(age)+1'b1);
            if (pe_locked) assert(confidence>=6 && arm && !pe_timeout);
            if ($past(rst_n && !clear && arm && change && seen && !pe_timeout &&
                      age>=4 && !shorter && consistent && confidence==15))
                assert(confidence==15);
            cover(was_reset && pe_locked && pe_harmonic_warn);
            cover(was_reset && pe_locked && !pe_harmonic_warn);
            cover($past(rst_n && arm && !clear && !change && seen && age==65535)
                  && pe_overrun && pe_timeout);
        end
    end
`endif
`endif
endmodule
`default_nettype wire
