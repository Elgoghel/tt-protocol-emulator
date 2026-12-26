// Pico #1. The device under test: a bit-serial locked register, plus plain
// SPI, I2C and UART personas for protocol captures. Also the fault injector.
//
// Each bus persona runs to completion inside a GPIO interrupt, from RAM, at
// the highest priority. USB is held off only while the device is selected.
#include <stdio.h>
#include <string.h>
#include "hardware/gpio.h"
#include "hardware/pio.h"
#include "hardware/clocks.h"
#include "hardware/structs/io_bank0.h"
#include "hardware/structs/sio.h"
#include "hardware/sync.h"
#include "line.h"
#include "pico/stdlib.h"
#include "pins.h"
#include "pico_target.pio.h"
#include "uart.pio.h"

#define PIO pio0
#define SYS_KHZ 135000      // 5 cycles per 27 MHz bench clock
enum { SM_REPLY, SM_SPI_RX, SM_SPI_TX };
#define UART_PIO pio1
enum { SM_UTX, SM_URX };
#define HIGH(pin) (sio_hw->gpio_in & 1u<<(pin))

typedef enum { OFF, MYSTERY, SPI, I2C, UART } mode_t_;
static const char *const names[] = {"off","mystery","spi","i2c","uart"};
static volatile mode_t_ mode;
static volatile bool driving = true;
static volatile int fault_symbol = -1;
static volatile uint32_t fault_wait, words, symbols, faults;
static uint reply_at, rx_at, tx_at;

// Pad output enable. A register write, so the handlers never wait on flash.
static inline void miso_open(bool on) {
    hw_write_masked(&io_bank0_hw->io[PIN_MISO].ctrl,
                    (on ? GPIO_OVERRIDE_NORMAL : GPIO_OVERRIDE_LOW) << IO_BANK0_GPIO0_CTRL_OEOVER_LSB,
                    IO_BANK0_GPIO0_CTRL_OEOVER_BITS);
}
static inline uint32_t take_irq(uint pin) {
    uint shift = 4*(pin%8);
    uint32_t events = io_bank0_hw->proc0_irq_ctrl.ints[pin/8]>>shift & 15;
    io_bank0_hw->intr[pin/8] = events<<shift;
    return events;
}

// ---- mystery device --------------------------------------------------------
// Locked until it sees 1 0 1 1 0. Then two-bit opcodes, MSB first:
//   00 nop   01 read   10 write   11 lock
// read answers 1 on its second opcode bit, then shifts out the two-bit register.
// write takes two data bits and echoes the old register's parity on the last.
// CS_N high is a full reset. Replies are a function of (state, input) only.
typedef struct { uint8_t next, out; } step_t;
static step_t table[64][2];
enum { KEY=0, IDLE=5, OP0=9, OP1=13, RD1=17, RD0=21, WR=25, WR1=29 };

static void build_table(void) {
    static const uint8_t key[5] = {1,0,1,1,0};
    // On a wrong bit keep the longest suffix that is still a key prefix.
    static const uint8_t back[5] = {0,1,0,2,1};
    for (int i = 0; i < 5; i++) {
        bool last = i == 4;
        table[KEY+i][key[i]] = (step_t){last ? IDLE : KEY+i+1, last};
        table[KEY+i][!key[i]] = (step_t){KEY+back[i], 0};
    }
    for (int r = 0; r < 4; r++) {
        table[IDLE+r][0] = (step_t){OP0+r, 0};
        table[IDLE+r][1] = (step_t){OP1+r, 0};
        table[OP0+r][0] = (step_t){IDLE+r, 0};
        table[OP0+r][1] = (step_t){RD1+r, 1};
        table[OP1+r][0] = (step_t){WR+r, 1};
        table[OP1+r][1] = (step_t){KEY, 0};
        for (int b = 0; b < 2; b++) {
            table[RD1+r][b] = (step_t){RD0+r, r>>1};
            table[RD0+r][b] = (step_t){IDLE+r, r&1};
            table[WR+r][b] = (step_t){WR1+2*((r>>1)^(r&1))+b, 0};
        }
    }
    for (int p = 0; p < 2; p++)
        for (int hi = 0; hi < 2; hi++)
            for (int b = 0; b < 2; b++)
                table[WR1+2*p+hi][b] = (step_t){IDLE+2*hi+b, p};
}

static void __not_in_flash_func(serve_mystery)(void) {
    uint32_t q = 0, n = 0, in;
    int target = fault_symbol;
    uint32_t wait = fault_wait;
    if (driving) miso_open(true);
    for (;;) {
        do {
            in = sio_hw->gpio_in;
            if (in & 1u<<PIN_CS_N) goto done;
        } while (!(in & 1u<<PIN_SCLK));
        step_t s = table[q][in>>PIN_MOSI & 1];
        uint32_t word = s.out;
        if ((int)n == target) {
            word |= 2 | wait<<2 | (uint32_t)!s.out<<10 | (uint32_t)s.out<<11;
            fault_symbol = -1;
            faults++;
        }
        PIO->txf[SM_REPLY] = word;
        q = s.next;
        n++;
        do {
            in = sio_hw->gpio_in;
            if (in & 1u<<PIN_CS_N) goto done;
        } while (in & 1u<<PIN_SCLK);
    }
done:
    miso_open(false);
    words++;
    symbols += n;
}

// ---- SPI persona -----------------------------------------------------------
// 9f xx xx ...  -> 56 32 01 from the third byte, after one turnaround byte
// 0b aa xx ...  -> registers from aa, after one turnaround byte
// 06            write enable, cleared by the next write
// 02 aa dd ...  write registers
static uint8_t regs[16];
static bool enabled;

static void __not_in_flash_func(serve_spi)(void) {
    static const uint8_t id[3] = {0x56,0x32,0x01};
    pio_sm_set_enabled(PIO, SM_SPI_RX, false);
    pio_sm_set_enabled(PIO, SM_SPI_TX, false);
    pio_sm_clear_fifos(PIO, SM_SPI_RX);
    pio_sm_clear_fifos(PIO, SM_SPI_TX);
    pio_sm_restart(PIO, SM_SPI_RX);
    pio_sm_restart(PIO, SM_SPI_TX);
    pio_sm_exec(PIO, SM_SPI_RX, pio_encode_jmp(rx_at));
    pio_sm_exec(PIO, SM_SPI_TX, pio_encode_jmp(tx_at));
    // Bytes 0 and 1 are fixed. The reply to byte n leaves with byte n+2, which
    // gives the CPU a whole byte time at any bus speed.
    PIO->txf[SM_SPI_TX] = 0;
    PIO->txf[SM_SPI_TX] = 0;
    pio_sm_set_enabled(PIO, SM_SPI_RX, true);
    pio_sm_set_enabled(PIO, SM_SPI_TX, true);
    if (driving) miso_open(true);
    uint n = 0, cmd = 0, addr = 0;
    while (!HIGH(PIN_CS_N) || !pio_sm_is_rx_fifo_empty(PIO, SM_SPI_RX)) {
        if (pio_sm_is_rx_fifo_empty(PIO, SM_SPI_RX)) continue;
        uint b = PIO->rxf[SM_SPI_RX] & 255, reply = 0;
        if (n == 0) cmd = b;
        if (n == 1) addr = b;
        if (cmd == 0x9f && n < 3) reply = id[n];
        if (cmd == 0x0b && n >= 1) reply = regs[(addr+n-1) & 15];
        if (cmd == 0x02 && n >= 2 && enabled) regs[(addr+n-2) & 15] = b;
        PIO->txf[SM_SPI_TX] = reply<<24;
        n++;
    }
    miso_open(false);
    if (cmd == 0x06) enabled = true;
    if (cmd == 0x02) enabled = false;
    words++;
}

// ---- I2C persona, address 0x5a, one-byte pointer then registers ------------
// Wait for SCL to reach a level. SDA moving while SCL is high ends the byte.
static int __not_in_flash_func(i2c_bit)(void) {
    while (HIGH(PIN_SCL)) tight_loop_contents();
    while (!HIGH(PIN_SCL)) tight_loop_contents();
    bool bit = HIGH(PIN_SDA);
    uint32_t in;
    do {
        in = sio_hw->gpio_in;
        if (!(in & 1u<<PIN_SCL)) return bit;
    } while (!!(in & 1u<<PIN_SDA) == bit);
    return bit ? -1 : -2;               // START, STOP
}
static inline void sda(bool level) { gpio_set_dir(PIN_SDA, !level); }

static void __not_in_flash_func(serve_i2c)(void) {
    static uint pointer;
restart:;
    while (HIGH(PIN_SCL)) if (HIGH(PIN_SDA)) return;
    for (int n = 0;; n++) {
        int byte = 0;
        for (int i = 0; i < 8; i++) {
            int b = i2c_bit();
            if (b == -1) goto restart;
            if (b == -2) { words++; return; }
            byte = byte<<1 | b;
        }
        if (n == 0 && byte>>1 != 0x5a) return;
        if (n == 1) pointer = byte;
        if (n > 1) regs[pointer++ & 15] = byte;
        sda(0);                         // SCL is low here
        while (!HIGH(PIN_SCL)) tight_loop_contents();
        while (HIGH(PIN_SCL)) tight_loop_contents();
        sda(1);
        if (n || !(byte & 1)) continue;
        for (;;) {                      // read
            uint value = regs[pointer++ & 15];
            for (int i = 7; i >= 0; i--) {
                sda(value>>i & 1);
                while (!HIGH(PIN_SCL)) tight_loop_contents();
                while (HIGH(PIN_SCL)) tight_loop_contents();
            }
            sda(1);
            int nack = i2c_bit();
            if (nack) { words++; return; }
        }
    }
}

static void __not_in_flash_func(on_edge)(void) {
    uint32_t cs = take_irq(PIN_CS_N), da = take_irq(PIN_SDA);
    if (cs && !HIGH(PIN_CS_N)) {
        if (mode == MYSTERY) serve_mystery();
        if (mode == SPI) serve_spi();
    }
    if (da && mode == I2C && HIGH(PIN_SCL) && !HIGH(PIN_SDA)) serve_i2c();
}

// ---- UART persona: each byte xor the one before it --------------------------
static void poll_uart(void) {
    static uint8_t last;
    if (pio_sm_is_rx_fifo_empty(UART_PIO, SM_URX)) return;
    uint8_t b = UART_PIO->rxf[SM_URX]>>24;
    if (mode != UART) return;
    pio_sm_put_blocking(UART_PIO, SM_UTX, b^last);
    last = b;
    words++;
}

static void set_mode(mode_t_ m) {
    gpio_set_irq_enabled(PIN_CS_N, GPIO_IRQ_EDGE_FALL, false);
    gpio_set_irq_enabled(PIN_SDA, GPIO_IRQ_EDGE_FALL, false);
    mode = m;
    pio_sm_set_enabled(PIO, SM_REPLY, false);
    pio_sm_set_enabled(PIO, SM_SPI_RX, false);
    pio_sm_set_enabled(PIO, SM_SPI_TX, false);
    if (m == MYSTERY) {
        pio_sm_clear_fifos(PIO, SM_REPLY);
        pio_sm_restart(PIO, SM_REPLY);
        pio_sm_exec(PIO, SM_REPLY, pio_encode_jmp(reply_at));
        pio_sm_set_enabled(PIO, SM_REPLY, true);
    }
    gpio_acknowledge_irq(PIN_CS_N, GPIO_IRQ_EDGE_FALL);
    gpio_acknowledge_irq(PIN_SDA, GPIO_IRQ_EDGE_FALL);
    gpio_set_irq_enabled(PIN_CS_N, GPIO_IRQ_EDGE_FALL, m == MYSTERY || m == SPI);
    gpio_set_irq_enabled(PIN_SDA, GPIO_IRQ_EDGE_FALL, m == I2C);
}

static void set_phase(uint cycles) {
    PIO->instr_mem[reply_at+reply_offset_phase] = pio_encode_nop() | pio_encode_delay(cycles);
}
static bool set_clock(uint khz) {
    uint cycles = SYS_KHZ/khz;
    if (cycles < 3 || cycles > 32 || cycles*khz != SYS_KHZ) return false;
    PIO->instr_mem[reply_at+reply_offset_flip] = pio_encode_out(pio_pins, 1) | pio_encode_delay(cycles-1);
    return true;
}

static void setup(void) {
    build_table();
    for (uint pin = PIN_SCLK; pin <= PIN_BENCH_CLK; pin++) {
        if (pin == PIN_TRIG || pin == PIN_FLASH_CS_N) continue;
        gpio_init(pin);
        gpio_disable_pulls(pin);
    }
    gpio_pull_up(PIN_CS_N);
    // MISO belongs to the PIO. Its enable is a pad override, closed whenever
    // this chip is not selected, so other devices can share the net.
    gpio_set_oeover(PIN_MISO, GPIO_OVERRIDE_LOW);
    pio_gpio_init(PIO, PIN_MISO);
    gpio_set_oeover(PIN_MISO, GPIO_OVERRIDE_LOW);
    pio_sm_set_consecutive_pindirs(PIO, SM_REPLY, PIN_MISO, 1, true);

    reply_at = pio_add_program(PIO, &reply_program);
    pio_sm_config c = reply_program_get_default_config(reply_at);
    sm_config_set_out_pins(&c, PIN_MISO, 1);
    sm_config_set_out_shift(&c, true, false, 32);
    pio_sm_init(PIO, SM_REPLY, reply_at, &c);
    set_phase(1);

    rx_at = pio_add_program(PIO, &spi_rx_program);
    c = spi_rx_program_get_default_config(rx_at);
    sm_config_set_in_pins(&c, PIN_MOSI);
    sm_config_set_in_shift(&c, false, true, 8);
    pio_sm_init(PIO, SM_SPI_RX, rx_at, &c);
    tx_at = pio_add_program(PIO, &spi_tx_program);
    c = spi_tx_program_get_default_config(tx_at);
    sm_config_set_out_pins(&c, PIN_MISO, 1);
    sm_config_set_out_shift(&c, false, true, 8);
    pio_sm_init(PIO, SM_SPI_TX, tx_at, &c);

    uart_programs_init(UART_PIO, SM_UTX, SM_URX, PIN_UART_TX, PIN_UART_RX);
    uart_programs_baud(UART_PIO, SM_UTX, SM_URX, clock_get_hz(clk_sys)/(8.f*115200));

    irq_set_exclusive_handler(IO_IRQ_BANK0, on_edge);
    irq_set_priority(IO_IRQ_BANK0, PICO_HIGHEST_IRQ_PRIORITY);
    irq_set_enabled(IO_IRQ_BANK0, true);
    set_mode(OFF);
}

int main(void) {
    set_sys_clock_khz(SYS_KHZ, true);
    stdio_init_all();
    setup();
    static char line[LINE_MAX];
    int n = 0;
    for (;;) {
        poll_uart();
        int ch = getchar_timeout_us(0);
        if (ch == PICO_ERROR_TIMEOUT || ch == '\r') continue;
        if (ch != '\n') {
            if (n == LINE_MAX-1) panic("line too long");
            line[n++] = ch;
            continue;
        }
        line[n] = 0;
        n = 0;
        char word[16];
        int a, b;
        if (!strcmp(line, "id")) puts("ok pico_target 1");
        else if (sscanf(line, "mode %15s", word) == 1) {
            uint m = 0;
            while (m < count_of(names) && strcmp(word, names[m])) m++;
            if (m == count_of(names)) { puts("err mode"); continue; }
            set_mode(m);
            printf("ok %s\n", names[m]);
        } else if (sscanf(line, "drive %d", &a) == 1) {
            driving = a;
            printf("ok %d\n", driving);
        } else if (sscanf(line, "phase %d", &a) == 1 && a >= 0 && a < 16) {
            set_phase(a);
            printf("ok %d\n", a);
        } else if (sscanf(line, "clock %d", &a) == 1 && a > 0 && set_clock(a)) {
            printf("ok %d\n", SYS_KHZ/a);
        } else if (sscanf(line, "fault %d %d", &a, &b) == 2 && b >= 0 && b < 256) {
            fault_wait = b;
            fault_symbol = a;
            printf("ok %d %d\n", a, b);
        } else if (sscanf(line, "baud %d", &a) == 1 && a >= 1200) {
            uart_programs_baud(UART_PIO, SM_UTX, SM_URX, clock_get_hz(clk_sys)/(8.f*a));
            printf("ok %d\n", a);
        } else if (!strcmp(line, "stat"))
            printf("ok words %lu symbols %lu faults %lu\n", words, symbols, faults);
        else puts("err command");
    }
}
