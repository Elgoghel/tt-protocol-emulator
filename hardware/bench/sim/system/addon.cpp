// Node binding for Pair. Two calls per clock keep the pad timing visible.
#include <node_api.h>
#include "pair.h"
static Pair *P(napi_env e, napi_callback_info i, size_t n, napi_value *v) {
    void *d;
    napi_get_cb_info(e,i,&n,v,nullptr,&d);
    return static_cast<Pair*>(d);
}
static napi_value num(napi_env e, double x) { napi_value v; napi_create_double(e,x,&v); return v; }
static napi_value rise(napi_env e, napi_callback_info i) {
    napi_value v[1]; Pair *p = P(e,i,1,v);
    uint32_t pads; napi_get_value_uint32(e,v[0],&pads);
    try { p->rise(pads); }
    catch (std::exception &x) { napi_throw_error(e,nullptr,x.what()); return nullptr; }
    return num(e,p->pins());
}
static napi_value fall(napi_env e, napi_callback_info i) {
    Pair *p = P(e,i,0,nullptr); p->fall(); return num(e,p->pins());
}
static napi_value send(napi_env e, napi_callback_info i) {
    napi_value v[1]; Pair *p = P(e,i,1,v);
    uint32_t x; napi_get_value_uint32(e,v[0],&x); p->to_fpga.push_back(x); return nullptr;
}
static napi_value recv(napi_env e, napi_callback_info i) {
    Pair *p = P(e,i,0,nullptr);
    if (p->from_fpga.empty()) return num(e,-1);
    int x = p->from_fpga.front(); p->from_fpga.pop_front(); return num(e,x);
}
static napi_value compared(napi_env e, napi_callback_info i) { return num(e,P(e,i,0,nullptr)->compared); }
static napi_value init(napi_env e, napi_value exports) {
    auto *p = new Pair(DIV);
    struct { const char *name; napi_callback f; } all[] =
        {{"rise",rise},{"fall",fall},{"send",send},{"recv",recv},{"compared",compared}};
    for (auto &x : all) {
        napi_value f; napi_create_function(e,x.name,NAPI_AUTO_LENGTH,x.f,p,&f);
        napi_set_named_property(e,exports,x.name,f);
    }
    return exports;
}
NAPI_MODULE(pair,init)
