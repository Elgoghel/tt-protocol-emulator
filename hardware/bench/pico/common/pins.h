// One GPIO map for both Picos, so a net has the same number on each board.
// The UART pair is the exception: it crosses.
#pragma once
#define PIN_SCLK 2      // host drives. V2 UIO2
#define PIN_MOSI 3      // host drives. V2 UIO1
#define PIN_MISO 4      // Pico target, flash DO or V2 UIO0 drives, 330R each
#define PIN_CS_N 5      // host drives. V2 UIO3
#define PIN_TRIG 6      // V2 UIO4, into the host
#define PIN_FLASH_CS_N 7
#define PIN_SDA 8
#define PIN_SCL 9
#define PIN_BENCH_CLK 10  // V2's clock, into the target
#define PIN_UART_TX 12
#define PIN_UART_RX 13
