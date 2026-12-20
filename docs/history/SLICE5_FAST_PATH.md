# Fast path programming

The v3.1 address and data formats stay unchanged. Issue STOP before configuration. Program both SRAM and CAM explicitly. STOP drains the lane, it retains the host configuration and hot words. Invalidate stale entries whenever switching images. Reset invalidates all four slots.

* Opcode 7 takes a little-endian halfword (key in 8:0, valid in 9, slot in 11:10) and a little-endian action word. The lowest matching slot wins, even if the SRAM prediction differs.
* Opcode C takes one byte. Bit 0 selects exact countdown, bit 1 emits a pulse at every retirement, and bits 5:2 select the incoming source lanes by mask. Pulses OR together and are sampled on the next edge. Enable AUX on the consumer. EXT_SYNC is lowest priority and unqueued. Use an always-ready CAM consumer for a lossless stream.
* At fast reload R>0, the post-retirement counter is R−1. A no-event cycle at 2 requests an unlocked prediction. A pin change or intervening issue kills it. At 0 a matching prediction or CAM entry executes immediately. An uncached miss pays two extra clocks. Reload 0 continues the existing countdown. Legacy delay compensation remains the default.

SPI speed tests measure the synchronized slave launch path. The two-flop input synchronizer adds two clocks and imposes setup/hold constraints outside this benchmark. One clock per UART bit is a transmitter test. Real links require additional sampling and timing margin.
