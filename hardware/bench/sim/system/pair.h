// The Tang Nano board top and the ASIC RTL, clocked together.
// Every cycle the ASIC model (IHP SRAM model) gets the pins that the V2 inside
// the FPGA (block RAM shim) gets. All 24 output pins and all four SRAM outputs
// must agree, every cycle. The first difference throws.
#pragma once
#include <deque>
#include <stdexcept>
#include <string>
#include "Vboard.h"
#include "Vboard___024root.h"
#include "Vasic.h"
#ifdef NETLIST
#include "Vnet.h"
#endif
#include "Vasic___024root.h"

struct Pair {
    VerilatedContext cb, ca;
    Vboard b{&cb,"board"};
    Vasic a{&ca,"asic"};
    uint64_t cycles = 0, compared = 0;
#ifdef NETLIST
    // Mapped to LUTs, flops and block RAM. Same pins in, same pins out.
    VerilatedContext cn;
    Vnet n{&cn,"net"};
    void gates() {
        n.clk27 = b.clk27; n.button = b.button; n.uart_rx = b.uart_rx; n.uio = b.uio;
        n.eval();
        if (cycles < 2) return;     // reset has not been clocked in yet
        check("netlist uart_tx", n.uart_tx, b.uart_tx);
        check("netlist uio enable", n.uio__en&63, b.uio__en&63);
        check("netlist uio", n.uio__out&n.uio__en, b.uio__out&b.uio__en);
        check("netlist bench_clk", n.bench_clk, b.bench_clk);
        check("netlist leds", n.led_n, b.led_n);
    }
#else
    void gates() {}
#endif
    int div;
    std::deque<uint8_t> to_fpga, from_fpga;
    int tx_left = 0, tx_count = 0, rx_left = 0, rx_count = 0;
    unsigned tx_shift = 1, rx_shift = 0;

    explicit Pair(int div) : div(div) {
        b.clk27 = 0; b.button = 0; b.uart_rx = 1; b.uio = 0x3f;
        a.clk = 0; a.ena = 1; a.rst_n = 0; a.ui_in = 0; a.uio_in = 0;
        b.eval(); a.eval();
    }
    ~Pair() { b.final(); a.final(); }

    void serial() {
        if (tx_left == 0 && !to_fpga.empty()) {
            tx_shift = 0x200 | to_fpga.front()<<1;
            to_fpga.pop_front();
            tx_left = 10; tx_count = div;
        }
        b.uart_rx = tx_left ? tx_shift&1 : 1;
        if (tx_left && --tx_count == 0) { tx_shift >>= 1; tx_left--; tx_count = div; }
        if (rx_left == 0) {
            if (!b.uart_tx) { rx_left = 9; rx_count = div+div/2; rx_shift = 0; }
        } else if (--rx_count == 0) {
            rx_left--;
            if (rx_left) { rx_shift = rx_shift>>1 | unsigned(b.uart_tx)<<7; rx_count = div; }
            else {
                if (!b.uart_tx) throw std::runtime_error("bad stop bit from the bridge");
                from_fpga.push_back(rx_shift);
            }
        }
    }
    // Toggle the 27 MHz crystal until V2's clock, seen on bench_clk, gets there.
    void crystal(bool level) {
        do { b.clk27 = !b.clk27; b.eval(); gates(); } while (b.bench_clk != level);
    }
    void rise(unsigned pads) {
        serial();
        b.uio = pads; b.eval();
        auto &r = *b.rootp;
        a.ui_in = r.tangnano20k__DOT__core__DOT__ui;
        a.uio_in = r.tangnano20k__DOT__core__DOT__uio_in;
        a.rst_n = r.tangnano20k__DOT__core__DOT__v2_rst_n;
        a.eval();
        gates();
        // Compare settled values just before the edge. Some outputs are
        // combinational in uio_in, so both sides must have seen this cycle's pins.
        if (a.rst_n) {
            check("uo_out", r.tangnano20k__DOT__core__DOT__uo, a.uo_out);
            check("uio_out", r.tangnano20k__DOT__core__DOT__uio_out, a.uio_out);
            check("uio_oe", r.tangnano20k__DOT__core__DOT__uio_oe, a.uio_oe);
            for (int i = 0; i < 4; i++)
                check("SRAM DOUT", r.tangnano20k__DOT__core__DOT__v2__DOT__word[i],
                      a.rootp->tt_um_transducer_top__DOT__word[i]);
            compared++;
        }
        crystal(1);
        a.clk = 1; a.eval();
        cycles++;
    }
    void fall() { crystal(0); a.clk = 0; a.eval(); }
    void check(const char *what, unsigned got, unsigned want) {
        if (got != want)
            throw std::runtime_error(std::string("FPGA and ASIC differ at cycle ")+
                std::to_string(cycles)+": "+what+" "+std::to_string(got)+" vs "+std::to_string(want));
    }
    unsigned pins() {   // uio_out, uio_oe, bench_clk, led_n
        return (b.uio__out&63) | (b.uio__en&63)<<6 | b.bench_clk<<12 | b.led_n<<13;
    }
};
