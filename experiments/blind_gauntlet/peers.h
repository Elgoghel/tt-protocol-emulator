// Bus partners for the three protocols that need one. Each sees only pad levels and can only pull low.
#pragma once
#include <cstdint>

struct Peer {
    uint32_t which, last = 63;
    uint64_t t = 0, fell = 0, rose = 0;
    // Shared scratch, meaning depends on the peer.
    int phase = 0, bits = 0, value = 0, left = 0, ones = 0, need = 0, stage = 0;
    uint64_t due = 0, until = 0;
    bool selected = true;
    explicit Peer(uint32_t w) : which(w) {}

    uint32_t step(uint32_t pads) {
        t++;
        bool down = last & ~pads & 1, up = pads & ~last & 1;
        uint32_t sink = which == 1 ? cec(down, up) : which == 2 ? swim(pads & 1, down, up) : iec(pads);
        if (down) fell = t;
        if (up) rose = t;
        last = pads;
        return sink;
    }

    // CEC follower: stretch the ACK bit of every directly addressed block to 1.5 ms.
    uint32_t cec(bool down, bool up) {
        if (down && stage && bits == 9 && selected) until = t + 90000;
        if (up) {
            uint64_t low = t - fell;
            if (low > 180000) { stage = 1; bits = 0; }  // start bit
            else if (stage && ++bits == 10) { bits = 0; stage = 2; }
            else if (stage == 1 && bits <= 8) {  // header block, low nibble is the destination
                value = value << 1 | (low < 63000);
                selected = (value & 15) != 15;
            }
        }
        return t < until;
    }

    // STM8 SWIM target, 8 MHz SWIM clock: sync frame after entry, parity check and ACK or NACK.
    uint32_t swim(bool level, bool down, bool up) {
        if (phase == 0) {  // entry: count rising edges, the last pulses are 250 us
            if (up) ones++;
            if (ones == 9) { phase = 1; due = t + 600; until = due + 960; }
            return 0;
        }
        if (phase == 1) {
            if (t > until + 60) { phase = 2; stage = bits = 0; need = 5; }
            return t >= due && t < until;
        }
        if (phase == 2) {
            if (down) { due = t + 82; left = 1; }
            if (left && t == due) {
                left = 0;
                value = value << 1 | level;
                if (++bits == need) {
                    bool good = !__builtin_parity(value & ((1 << need) - 1)) && !(value >> (need - 1) & 1);
                    phase = 3;
                    due = t + 83 + 30;
                    until = due + (good ? 15 : 150);
                    accept(value >> 1 & ((1 << (need - 2)) - 1));
                }
            }
            return 0;
        }
        if (t > until + 5) { phase = 2; bits = value = left = 0; }
        return t >= due && t < until;
    }

    void accept(int x) {  // command, count, three address bytes, data
        if (stage == 0) stage = x == 2 ? 1 : 0;
        else if (stage == 1) { ones = 3 + x; stage = 2; }
        else if (--ones == 0) stage = 0;
        need = stage ? 10 : 5;
    }

    // Commodore listener on DATA (pad 0), CLK pad 2, ATN pad 4.
    uint32_t iec(uint32_t pads) {
        bool clk = pads >> 2 & 1, atn = pads >> 4 & 1;
        bool clk_up = clk && !(last >> 2 & 1), clk_down = !clk && (last >> 2 & 1);
        bool atn_down = !atn && (last >> 4 & 1);
        if (atn_down) { due = t + 6000; phase = phase ? phase : 1; }
        if (atn && !(last >> 4 & 1) && value == 0x3f) phase = 0;  // UNLISTEN taken, let go of the bus
        switch (phase) {
        case 0: return 0;
        case 1:  // answer attention by holding DATA low
            if (t < due) return 0;
            phase = 2;
            // fall through
        case 2:  // holding, wait for the talker to release CLK
            if (clk_up) { phase = 3; due = t + 3000; }
            return 1;
        case 3:  // ready for data
            if (t < due) return 1;
            phase = 4; bits = value = 0; due = t + 12000;
            return 0;
        case 4:  // no clock within 200 us means EOI, acknowledge for 60 us
            if (clk_down) { phase = 5; return 0; }
            if (t >= due) return t < due + 3600;
            return 0;
        case 5:
            if (clk_up) value |= (pads & 1) << bits++;
            if (clk_down && bits == 8) { phase = 6; due = t + 1200; }
            return 0;
        default:  // byte accepted
            if (t < due) return 0;
            phase = 2;
            return 1;
        }
    }
};
