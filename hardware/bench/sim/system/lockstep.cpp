// Random soak. Host packets, random tables, random pads, GO and STOP at random
// times, resets, and loader frames with broken CRCs. Pair does the checking.
#include <cstdio>
#include <cstdlib>
#include <random>
#include <vector>
#include "pair.h"
using bytes = std::vector<uint8_t>;
static uint8_t crc(uint8_t c, uint8_t d) {
    c ^= d;
    for (int i = 0; i < 8; i++) c = c&128 ? c<<1^7 : c<<1;
    return c;
}
int main(int argc, char **argv) {
    uint64_t want = argc > 1 ? strtoull(argv[1],0,0) : 2000000;
    unsigned seed = argc > 2 ? atoi(argv[2]) : 1;
    std::mt19937 rng(seed);
    auto pick = [&](unsigned n) { return unsigned(rng()%n); };
    Pair p(DIV);
    unsigned pads = 63, frames = 0, broken = 0, trips = 0, runs = 0;
    uint64_t running = 0;
    auto tick = [&] {
        if (pick(6) == 0) pads ^= 1u<<pick(6);
        p.rise(pads); p.fall();
        running += p.b.uio__en != 0;
        trips += (p.pins()>>4 & 1) && (p.pins()>>10 & 1);
    };
    auto frame = [&](uint8_t op, bytes body, bool spoil=false) {
        uint8_t c = crc(crc(0,op),body.size());
        p.to_fpga.insert(p.to_fpga.end(),{0xa5,op,uint8_t(body.size())});
        for (auto x : body) { p.to_fpga.push_back(x); c = crc(c,x); }
        p.to_fpga.push_back(spoil ? c^0x40 : c);
        p.from_fpga.clear();
        size_t need = 4;
        for (int k = 0; p.from_fpga.size() < need; k++) {
            tick();
            if (p.from_fpga.size() >= 3) need = 4+p.from_fpga[2];
            if (k > 400*10*DIV) throw std::runtime_error("bridge timed out");
        }
        c = 0;
        for (size_t i = 1; i+1 < need; i++) c = crc(c,p.from_fpga[i]);
        uint8_t reply = p.from_fpga[1];
        if (p.from_fpga[0] != 0x5a || c != p.from_fpga.back() || reply != (spoil ? 0xee : op))
            throw std::runtime_error("bad reply frame");
        frames++; broken += spoil;
        return bytes(p.from_fpga.begin()+3,p.from_fpga.end()-1);
    };
    auto add = [](bytes &b, uint8_t cmd, std::initializer_list<unsigned> data) {
        b.push_back(1); b.push_back(cmd);
        for (auto x : data) { b.push_back(0); b.push_back(x); }
    };
    try {
        for (int i = 0; i < 70000; i++) tick();     // power-on delay
        auto id = frame(1,{});
        if (id[0] != 'V' || id[1] != '2' || id[3] != 0x06 || id[6] != 0xea) throw std::runtime_error("ping");
        while (p.cycles < want) {
            if (pick(12) == 0) frame(5,{});
            bytes b;
            add(b,0x00,{});
            for (int lane = 0; lane < 4; lane++) {
                b.push_back(1); b.push_back(0x20|1<<lane);
                for (int k = 0; k < 3; k++) { b.push_back(0); b.push_back(rng()); }
                add(b,0xc0|1<<lane,{pick(64)});
                if (b.size() > 200) { frame(3,b); b.clear(); }
            }
            for (int k = pick(12); k > 0; k--) add(b,0xd8|pick(4),{pick(2) ? 52+pick(8) : pick(66),pick(256)});
            frame(3,b); b.clear();
            for (int k = 0; k < 90; k++) {          // tables, dense near the start
                unsigned at = pick(2) ? pick(512) : pick(64);
                add(b,(pick(8) ? 0x30 : 0x70)|(1+pick(15)),{at&255,at>>8|(pick(2)<<1),pick(256),pick(256),pick(256),pick(256)});
                if (b.size() > 230) { frame(3,b,pick(30)==0); b.clear(); }
            }
            if (!b.empty()) { frame(3,b); b.clear(); }
            if (pick(3) == 0) add(b,0xd0|pick(4),{1+pick(255),pick(256),pick(256),pick(256),pick(256),pick(4)});
            add(b,0x10,{});
            frame(3,b); b.clear();
            runs++;
            for (int k = pick(2500); k > 0; k--) tick();
            for (int k = 1+pick(20); k > 0; k--) {
                switch (pick(5)) {
                case 0: add(b,0x40|(1+pick(15)),{pick(256)}); break;
                case 1: add(b,0x50|(1+pick(15)),{}); break;
                case 2: add(b,0x80|pick(64),{}); break;
                case 3: add(b,0xe0|pick(16),{}); break;
                default: add(b,0xdc|pick(4),{pick(66)});
                }
            }
            frame(2,b);
            frame(4,{});
        }
    } catch (std::exception &e) {
        printf("FAIL seed %u: %s\n",seed,e.what());
        return 1;
    }
    printf("PASS seed %u: %llu cycles compared, 0 mismatches, %u programs, %u frames, %u spoiled, "
           "%llu cycles driving pads, %u with the fault pin high\n",seed,(unsigned long long)p.compared,
           runs,frames,broken,(unsigned long long)running,trips);
}
