# Extended control and streaming

> Historical note. Every burst program from `compiler/protocols/bursts.py` is **Fixed Waveform Playback**. For FIFO and input-dependent behavior see the [lane tests](../../PROGRAMMING.md).

## Slice 6B Fixed Waveform Playback

Write CSR 41 bit zero while stopped. Clear trace mode on bank 0. Set the drive permissions on each participating lane and load bank 0 with up to 512 timed vectors starting at address zero. Issue GO once. After two fill clocks the sequencer advances without host writes. STOP aborts. Read CSR 41 for done in bit one and enable in bit zero. Clear enable while stopped to return to table operation.

Bits 3:0 set lane data, 7:4 set output enables, 23:8 encode clocks minus one (minimum three clocks), 24 waits for synchronized UIO2 high before advancing, 25 ends the burst and 26 shifts UIO1 into the eight-bit CSR 42 sample history on entry. The final word releases the drivers after its duration. Address 511 forces termination. SCL can stall indefinitely until release or STOP. The compiler uses SRAM as the preloaded TX buffer. The sample register retains the most recent eight selected synchronous input bits. The legacy byte FIFOs remain available in normal table mode. Set unused lanes to input or leave their vector enables low.


D8 through DB take an index and value byte for lanes 0–3. DC through DF take one index and latch a reply on the index edge. The table uses decimal indices. Configuration writes require STOP except sweep, coverage clear and trace read address.

| Index | Function |
|---|---|
| 0–7 | Global deterministic prefix, LSB first |
| 8 | Bit 7 enables 32-bit mode. Bits 6:0 request 0–64 prefix bits |
| 9 | Prefix bits consumed |
| 10–11 | Next write pointer. Index 11 bits 2 and 1 indicate frozen and triggered |
| 12–15 | Nonzero Galois seed, little endian. Mask 80200003 hex |
| 16–17 | Global 9-bit number of samples following first mismatch |
| 18–19 | Read address low then high. Allow one additional SRAM clock before reading data |
| 20–23 | Frozen word, little endian, while still running |
| 24–27 | Persistent source-state bitmap per lane |
| 28 | Last 8-bit phase command |
| 29–30 | Current stream CRC before protocol-specific final XOR |
| 31 | Bits 3:0 TX ready, last RX valid, RX data, sticky error |
| 32–33 | Signed phase offset modulo 256, then bit 5 enable and bits 4:0 target state |
| 34 | Bit 0 dedicates an idle lane to trace, overwriting its table |
| 35 | Bit 7 stream enable, 6 CRC from RX, 5 reflected, 4:3 width selector 5/8/15/16, 2 USB ones rule, 1:0 RAW/NRZI/Manchester/stuff |
| 36–39 | CRC polynomial and init in little-endian pairs. Supply reversed feedback mask for reflected mode |
| 40 | Clear coverage |

D1 or D3 still sets launch budget and enables EQ. E0/E1 count random suffix launches only. For one symbol per clock use two hot driver keys and an all-hot hypothesis. D3 accommodates SRAM misses. Read seed, prefix, counts and witness before STOP. Access and distinguishing sequences are implemented in compiler/wmethod.py. A random suffix alone is not a W-method guarantee.

Trace lanes share clock, trigger and depth. Each stores uio_in, four two-bit state summaries, mismatch and token nibbles, and the low cycle byte. Pointer denotes the oldest sample after wrap. At depth 64 the 448 samples up to and including the fault precede 64 post-trigger samples. Do not switch modes before reading. A software loader may explicitly overwrite a stopped recorder.

The conditioner is a parallel sidecar. In stream mode on lane i, ui[i+4] enables one sample from ui[i] when uio[7] is low. The selected RX pad passes through two flops. Observe the registered TX on the enabled non-shadow pad. uo_out exposes four RX valid bits above four decoded bits during stream cycles. Repeat the same data while TX is inserting a bit or completing Manchester. Insert and remove after five equal bits or six ones. RAW with the stream interface disabled retains the legacy engine. Use separate passes for stuffing and NRZI. The offset affects a digital timing command only. The physical actuator is isolated.
