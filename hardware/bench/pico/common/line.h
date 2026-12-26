#pragma once
#include <stdbool.h>
#include <stdint.h>
#define LINE_MAX 8192
char *read_line(void);                       // blocks, strips CR and LF
int parse_hex(const char *s, uint8_t *out, int max);  // byte count or -1
void put_hex(const uint8_t *p, int n);
