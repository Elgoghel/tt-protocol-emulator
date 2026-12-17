// Run-length pin RPC. Each response contains the post-edge outputs and
// a stability bit over ALL clocks, not just the two endpoints.
#include "Vchip.h"
#include <cstdio>
#include <vector>
#ifdef _WIN32
#include <io.h>
#include <fcntl.h>
#endif
double sc_time_stamp(){return 0;}
int main(){
#ifdef _WIN32
    _setmode(_fileno(stdin),_O_BINARY);
    _setmode(_fileno(stdout),_O_BINARY);
#endif
    Vchip d;
    auto tick=[&](){
        d.clk=0; d.eval(); d.clk=1; d.eval();
        return unsigned(d.uo_out)<<16 | unsigned(d.uio_out)<<8 | d.uio_oe;
    };
    d.ena=1; d.rst_n=0; d.ui_in=d.uio_in=0;
    for(int i=0;i<6;i++) tick();
    d.rst_n=1;
    unsigned n;
    while(fread(&n,4,1,stdin)==1 && n){
        std::vector<unsigned> data(n);
        if(fread(data.data(),4,n,stdin)!=n) return 2;
        for(auto &x:data){
            d.ui_in=x&255; d.uio_in=(x>>8)&255;
            unsigned a=tick(), diff=0;
            for(unsigned i=1;i<(x>>16);i++) diff|=a^tick();
            x=a|((((diff>>8)|diff)&255)<<24);
        }
        if(fwrite(data.data(),4,n,stdout)!=n) return 3;
        fflush(stdout);
    }
    d.final();
}
