// Clock the frozen chip, act as the byte-level host, log every pad transition.
// Input words: pull, cycles, nsetup, {ui | qualifier<<8}..., nfeed, {mask | byte<<8, earliest}...,
//              nstim, {cycle, driven, level}...
// Output: {cycle, pads} per change from GO onward, then {cycles, status low | status high<<8 | unsent<<16}.
#include "Vchip.h"
#include <cstdint>
#include <cstdio>
#include <vector>
double sc_time_stamp() { return 0; }

static uint32_t word() {
    uint32_t x;
    if (fread(&x, 4, 1, stdin) != 1) exit(2);
    return x;
}

int main() {
    Vchip d;
    const uint32_t pull = word(), cycles = word();
    std::vector<uint32_t> setup(word());
    for (auto &x : setup) x = word();
    struct Feed { uint32_t data, earliest; };
    std::vector<Feed> feed(word());
    for (auto &x : feed) { x.data = word(); x.earliest = word(); }
    struct Stim { uint32_t cycle, driven, level; };
    std::vector<Stim> stim(word());
    for (auto &x : stim) { x.cycle = word(); x.driven = word(); x.level = word(); }

    uint32_t driven = 0, level = 0;
    auto pads = [&]() {
        uint32_t free = (pull & ~driven) | (level & driven);
        uint32_t wired = d.uio_out & (free | ~driven);  // a peer pulling low wins on an open-drain line
        return ((wired & d.uio_oe) | (free & ~d.uio_oe)) & 63;
    };
    auto tick = [&](uint32_t host, uint32_t ui) {
        d.ui_in = ui;
        d.uio_in = pads() | host;
        d.clk = 0; d.eval();
        d.clk = 1; d.eval();
    };
    d.ena = 1; d.rst_n = 0; d.ui_in = 0; d.uio_in = 0;
    d.clk = 0; d.eval();
    for (int i = 0; i < 6; i++) tick(0, 0);
    d.rst_n = 1;
    for (auto x : setup) tick(x >> 8 ? 0xc0 : 0x80, x & 255);
    for (int i = 0; i < 6; i++) tick(0, 0);
    tick(0xc0, 0x10);  // GO

    size_t f = 0, s = 0;
    uint32_t last = ~0u, step = 0, ready = 0;
    for (uint32_t t = 0; t < cycles; t++) {
        while (s < stim.size() && stim[s].cycle <= t) { driven = stim[s].driven; level = stim[s].level; s++; }
        uint32_t now = pads();
        if (now != last) { uint32_t r[2] = {t, now}; fwrite(r, 4, 2, stdout); last = now; }
        uint32_t host = 0, ui = 0;
        if (f < feed.size() && feed[f].earliest <= t) {
            // Poll both status halves, push when every addressed FIFO has room.
            if (step == 0) { host = 0xc0; ui = 0x60; }
            if (step == 1) { ready = d.uo_out & 3; host = 0xc0; ui = 0x64; }
            if (step == 2) {
                ready |= (d.uo_out & 3) << 2;
                uint32_t mask = feed[f].data & 15;
                if ((ready & mask) == mask) { host = 0xc0; ui = 0x40 | mask; }
                else step = 15;
            }
            if (step == 3) { host = 0x80; ui = feed[f].data >> 8; f++; }
            step = (step + 1) & 15;
        } else step = 0;
        tick(host, ui);
    }
    tick(0xc0, 0x60);
    uint32_t a = d.uo_out;
    tick(0xc0, 0x64);
    uint32_t tail[2] = {cycles, a | uint32_t(d.uo_out) << 8 | uint32_t(feed.size() - f) << 16};
    fwrite(tail, 4, 2, stdout);
    d.final();
}
