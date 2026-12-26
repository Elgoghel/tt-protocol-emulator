// Pico #2. Bus master for the mystery bus, SPI, I2C and UART. One text line in,
// one line out. See ../../host/pico.py for the other end.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "hardware/clocks.h"
#include "hardware/gpio.h"
#include "hardware/pio.h"
#include "line.h"
#include "pico/stdlib.h"
#include "pins.h"
#include "pico_host.pio.h"
#include "uart.pio.h"

#define PIO pio0
enum { SM_BUS, SM_SPI, SM_UTX, SM_URX };
#define FLASH_AND_AUX (1u<<PIN_FLASH_CS_N | 1u<<PIN_UART_TX)

static uint bus_at, spi_at;
static uint8_t buf[600], back[600];

// ---- mystery bus -----------------------------------------------------------
static void rewind_bus(void) {
    pio_sm_set_enabled(PIO, SM_BUS, false);
    pio_sm_clear_fifos(PIO, SM_BUS);
    pio_sm_restart(PIO, SM_BUS);
    pio_sm_exec(PIO, SM_BUS, pio_encode_jmp(bus_at));
    pio_sm_set_enabled(PIO, SM_BUS, true);
}

// Send up to 64 symbols. Returns how many ran. Fewer than n means TRIG rose.
static int run_word(const char *bits, int n, char *reply) {
    uint32_t data[2] = {0,0};
    for (int i = 0; i < n; i++) data[i/32] |= (uint32_t)(bits[i]=='1') << (i%32);
    gpio_put(PIN_CS_N, 0);
    busy_wait_us_32(3);
    pio_sm_put(PIO, SM_BUS, n-1);
    pio_sm_put(PIO, SM_BUS, data[0]);
    if (n > 32) pio_sm_put(PIO, SM_BUS, data[1]);
    // The program pushes floor(done/32) full words, one partial, then x.
    uint32_t got[4];
    int k = 0;
    while (pio_sm_get_pc(PIO, SM_BUS) != bus_at+mbus_offset_halt) tight_loop_contents();
    while (!pio_sm_is_rx_fifo_empty(PIO, SM_BUS)) got[k++] = pio_sm_get(PIO, SM_BUS);
    busy_wait_us_32(1);
    gpio_put(PIN_CS_N, 1);
    busy_wait_us_32(3);
    uint32_t left = got[k-1];
    int done = left == 0xffffffff ? n : n-(int)left;
    rewind_bus();
    if (k != done/32 + 2) panic("bus words %d for %d symbols", k, done);
    for (int i = 0; i < done; i++) {
        int in_word = i/32 < done/32 ? 32 : done%32;
        reply[i] = '0' + (got[i/32] >> (32-in_word+i%32) & 1);
    }
    reply[done] = 0;
    return done;
}

static bool is_word(const char *s, int n) {
    if (n < 1 || n > 64) return false;
    for (int i = 0; i < n; i++) if (s[i] != '0' && s[i] != '1') return false;
    return true;
}

static void use_bus(void) {
    pio_sm_set_enabled(PIO, SM_SPI, false);
    rewind_bus();
}

// ---- SPI -------------------------------------------------------------------
static void spi(float hz, uint32_t cs, const uint8_t *out, uint8_t *in, int n) {
    pio_sm_set_enabled(PIO, SM_BUS, false);
    pio_sm_set_clkdiv(PIO, SM_SPI, clock_get_hz(clk_sys)/(4*hz));
    pio_sm_clear_fifos(PIO, SM_SPI);
    pio_sm_restart(PIO, SM_SPI);
    pio_sm_exec(PIO, SM_SPI, pio_encode_jmp(spi_at));
    // The flash select is mirrored on the UART line, which the analyzer has.
    if (cs == FLASH_AND_AUX) gpio_set_function(PIN_UART_TX, GPIO_FUNC_SIO);
    gpio_clr_mask(cs);
    busy_wait_us_32(5);
    pio_sm_set_enabled(PIO, SM_SPI, true);
    for (int tx = 0, rx = 0; rx < n;) {
        if (tx < n && tx-rx < 4) pio_sm_put(PIO, SM_SPI, (uint32_t)out[tx++]<<24);
        if (!pio_sm_is_rx_fifo_empty(PIO, SM_SPI)) in[rx++] = pio_sm_get(PIO, SM_SPI);
    }
    busy_wait_us_32(1);
    gpio_set_mask(cs);
    busy_wait_us_32(5);
    if (cs == FLASH_AND_AUX) gpio_set_function(PIN_UART_TX, GPIO_FUNC_PIO0);
    use_bus();
}

// ---- I2C, open drain in software so the edges are ours -----------------------
static uint half_cycles;
static void hold(void) { busy_wait_at_least_cycles(half_cycles); }
static void line(uint pin, bool level) { gpio_set_dir(pin, !level); }
static bool scl_high(void) {
    line(PIN_SCL, 1);
    for (int i = 0; i < 100000; i++) if (gpio_get(PIN_SCL)) return true;
    return false;
}
static bool i2c_start(void) {
    line(PIN_SDA, 1); hold();
    if (!scl_high()) return false;
    hold();
    line(PIN_SDA, 0); hold();
    line(PIN_SCL, 0);
    return true;
}
static void i2c_stop(void) {
    line(PIN_SDA, 0); hold();
    scl_high(); hold();
    line(PIN_SDA, 1); hold();
}
static int i2c_bit(int out) {           // -1 when SCL is stuck low
    line(PIN_SDA, out); hold();
    if (!scl_high()) return -1;
    hold();
    int in = gpio_get(PIN_SDA);
    line(PIN_SCL, 0);
    return in;
}
static int i2c_byte(int out, int ack) { // returns byte<<1 | ack bit
    int v = 0;
    for (int i = 7; i >= 0; i--) v = v<<1 | (i2c_bit(out>>i & 1) & 1);
    return v<<1 | (i2c_bit(ack) & 1);
}
static const char *i2c(int hz, int addr, const uint8_t *w, int nw, uint8_t *r, int nr) {
    half_cycles = clock_get_hz(clk_sys)/(2*hz);
    const char *err = NULL;
    if (nw || !nr) {
        if (!i2c_start()) return "scl";
        if (i2c_byte(addr<<1, 1) & 1) err = "nack";
        for (int i = 0; i < nw && !err; i++) if (i2c_byte(w[i], 1) & 1) err = "nack";
    }
    if (nr && !err) {
        if (!i2c_start()) return "scl";
        if (i2c_byte(addr<<1 | 1, 1) & 1) err = "nack";
        for (int i = 0; i < nr && !err; i++) r[i] = i2c_byte(255, i == nr-1)>>1;
    }
    i2c_stop();
    return err;
}

// ---- UART ------------------------------------------------------------------
static int uart(int baud, const uint8_t *out, int n, uint8_t *in) {
    uart_programs_baud(PIO, SM_UTX, SM_URX, clock_get_hz(clk_sys)/(8.f*baud));
    while (!pio_sm_is_rx_fifo_empty(PIO, SM_URX)) pio_sm_get(PIO, SM_URX);
    int got = 0;
    // One byte at a time. The reply finishes before the next request.
    for (int i = 0; i < n; i++) {
        pio_sm_put_blocking(PIO, SM_UTX, out[i]);
        absolute_time_t end = make_timeout_time_us(1000+40*1000000/baud);
        while (pio_sm_is_rx_fifo_empty(PIO, SM_URX) && !time_reached(end)) tight_loop_contents();
        if (pio_sm_is_rx_fifo_empty(PIO, SM_URX)) break;
        in[got++] = pio_sm_get(PIO, SM_URX)>>24;
    }
    return got;
}

static void setup(void) {
    gpio_init_mask(1u<<PIN_CS_N | FLASH_AND_AUX);
    gpio_set_mask(1u<<PIN_CS_N | FLASH_AND_AUX);
    gpio_set_dir_out_masked(1u<<PIN_CS_N | FLASH_AND_AUX);
    gpio_init(PIN_TRIG);
    gpio_pull_down(PIN_TRIG);
    for (uint pin = PIN_SDA; pin <= PIN_SCL; pin++) {
        gpio_init(pin);                 // output latch 0, direction is the data
        gpio_pull_up(pin);
    }
    pio_sm_set_pins_with_mask(PIO, SM_BUS, 0, 1u<<PIN_SCLK | 1u<<PIN_MOSI);
    pio_sm_set_consecutive_pindirs(PIO, SM_BUS, PIN_SCLK, 2, true);
    pio_sm_set_consecutive_pindirs(PIO, SM_BUS, PIN_MISO, 1, false);
    for (uint pin = PIN_SCLK; pin <= PIN_MISO; pin++) pio_gpio_init(PIO, pin);
    gpio_pull_down(PIN_MISO);

    bus_at = pio_add_program(PIO, &mbus_program);
    pio_sm_config c = mbus_program_get_default_config(bus_at);
    sm_config_set_out_pins(&c, PIN_MOSI, 1);
    sm_config_set_in_pins(&c, PIN_MISO);
    sm_config_set_sideset_pins(&c, PIN_SCLK);
    sm_config_set_jmp_pin(&c, PIN_TRIG);
    sm_config_set_out_shift(&c, true, true, 32);
    sm_config_set_in_shift(&c, true, true, 32);
    pio_sm_init(PIO, SM_BUS, bus_at, &c);

    spi_at = pio_add_program(PIO, &spi_program);
    c = spi_program_get_default_config(spi_at);
    sm_config_set_out_pins(&c, PIN_MOSI, 1);
    sm_config_set_in_pins(&c, PIN_MISO);
    sm_config_set_sideset_pins(&c, PIN_SCLK);
    sm_config_set_out_shift(&c, false, true, 8);
    sm_config_set_in_shift(&c, false, true, 8);
    pio_sm_init(PIO, SM_SPI, spi_at, &c);
    uart_programs_init(PIO, SM_UTX, SM_URX, PIN_UART_TX, PIN_UART_RX);
}

static void set_rate(int hz) {
    pio_sm_set_clkdiv(PIO, SM_BUS, clock_get_hz(clk_sys)/(18.f*hz));
}

int main(void) {
    stdio_init_all();
    setup();
    set_rate(250000);
    use_bus();
    for (;;) {
        char *s = read_line(), reply[65];
        int a, b, c, at;
        char sel;
        if (!strcmp(s, "id")) puts("ok pico_host 1");
        else if (sscanf(s, "rate %d", &a) == 1 && a >= 2000 && a <= 1000000) {
            set_rate(a);
            printf("ok %d\n", a);
        } else if (!strcmp(s, "trig")) printf("ok %d\n", gpio_get(PIN_TRIG));
        else if (*s == 'q' || *s == 'e') {
            // q: reply bits for every word. e: stop at the first TRIG.
            bool stop = *s == 'e', tripped = false;
            int index = 0;
            char *w = strtok(s+1, " ");
            printf("ok");
            for (; w && !tripped; w = strtok(NULL, " "), index++) {
                int n = strlen(w);
                if (!is_word(w, n)) { printf(" err"); break; }
                int done = run_word(w, n, reply);
                // A trip on the last symbol ends the word normally.
                tripped = done < n || gpio_get(PIN_TRIG);
                if (!stop) printf(" %s%s", reply, tripped ? "!" : "");
                else if (tripped) printf(" trip %d %d %s", index, done, reply);
            }
            if (stop && !tripped) printf(" clean %d", index);
            putchar('\n');
        } else if (sscanf(s, "spi %d %c %n", &a, &sel, &c) == 2 &&
                   (b = parse_hex(s+c, buf, sizeof buf)) > 0 && a >= 10000 && a <= 4000000) {
            spi(a, sel == 'f' ? FLASH_AND_AUX : 1u<<PIN_CS_N, buf, back, b);
            printf("ok "); put_hex(back, b); putchar('\n');
        } else if (sscanf(s, "i2c %d %x %d%n", &a, &b, &c, &at) == 3 &&
                   c >= 0 && c <= (int)sizeof back && a >= 10000 && a <= 400000) {
            int nw = s[at] ? parse_hex(s+at+1, buf, sizeof buf) : 0;
            const char *err = nw < 0 ? "hex" : i2c(a, b, buf, nw, back, c);
            if (err) printf("nak %s\n", err);
            else { printf("ok "); put_hex(back, c); putchar('\n'); }
        } else if (sscanf(s, "uart %d %n", &a, &c) == 1 &&
                   (b = parse_hex(s+c, buf, sizeof buf)) > 0 && a >= 1200 && a <= 1000000) {
            int n = uart(a, buf, b, back);
            printf("ok "); put_hex(back, n); putchar('\n');
        } else puts("err command");
    }
}
