// Clock the frozen chip, act as the byte-level host, log every pad transition.
// Input words: pull, peer, cycles (64 bit), nsetup, {ui | qualifier<<8}..., nfeed, {mask | byte<<8, earliest}...,
// Output, 64 bit each: cycle<<8 | pads per change from GO onward, then status low | status high<<8 | unsent<<16.
#include "Vchip.h"
#include <cstdint>
#include <cstdio>
#include <vector>
#include "peers.h"
double sc_time_stamp() { return 0; }

static uint32_t word() {
    uint32_t x;
    if (fread(&x, 4, 1, stdin) != 1) exit(2);
    return x;
}

int main() {
    Vchip d;
    const uint32_t pull = word(), which = word();
    uint64_t cycles = word();
    cycles |= uint64_t(word()) << 32;
    std::vector<uint32_t> setup(word());
    for (auto &x : setup) x = word();
    std::vector<uint32_t> feed(word());
    for (auto &x : feed) x = word();

    Peer peer(which);
    uint32_t sink = 0;  // pads the peer pulls low
    auto pads = [&]() {
        uint32_t wired = (d.uio_out & d.uio_oe) | (pull & ~d.uio_oe);
        return wired & ~sink & 63;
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

    size_t f = 0;
    uint32_t last = ~0u, step = 0, ready = 0;
    auto put = [](uint64_t x) { fwrite(&x, 8, 1, stdout); };
    for (uint64_t t = 0; t < cycles; t++) {
        uint32_t now = pads();
        if (now != last) { put(t << 8 | now); last = now; }
        if (which) sink = peer.step(now);
        uint32_t host = 0, ui = 0;
        if (f < feed.size()) {
            // Poll both status halves, push when every addressed FIFO has room.
            if (step == 0) { host = 0xc0; ui = 0x60; }
            if (step == 1) { ready = d.uo_out & 3; host = 0xc0; ui = 0x64; }
            if (step == 2) {
                ready |= (d.uo_out & 3) << 2;
                uint32_t mask = feed[f] & 15;
                if ((ready & mask) == mask) { host = 0xc0; ui = 0x40 | mask; }
                else step = 15;
            }
            if (step == 3) { host = 0x80; ui = feed[f] >> 8; f++; }
            step = (step + 1) & 15;
        }
        tick(host, ui);
    }
    tick(0xc0, 0x60);
    uint32_t a = d.uo_out;
    tick(0xc0, 0x64);
    put(a | uint32_t(d.uo_out) << 8 | uint64_t(feed.size() - f) << 16);
    d.final();
}
