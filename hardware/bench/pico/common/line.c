#include "line.h"
#include <stdio.h>
#include "pico/stdlib.h"

char *read_line(void) {
    static char buf[LINE_MAX];
    int n = 0;
    for (;;) {
        int c = getchar();
        if (c == '\r') continue;
        if (c == '\n') break;
        if (n == LINE_MAX-1) panic("line too long");
        buf[n++] = c;
    }
    buf[n] = 0;
    return buf;
}

static int nibble(char c) {
    if (c >= '0' && c <= '9') return c-'0';
    if (c >= 'a' && c <= 'f') return c-'a'+10;
    return -1;
}

int parse_hex(const char *s, uint8_t *out, int max) {
    int n = 0;
    for (; *s && *s != ' '; s += 2) {
        int a = nibble(s[0]), b = a < 0 ? -1 : nibble(s[1]);
        if (b < 0 || n == max) return -1;
        out[n++] = a<<4 | b;
    }
    return n;
}

void put_hex(const uint8_t *p, int n) {
    for (int i = 0; i < n; i++) printf("%02x", p[i]);
}
