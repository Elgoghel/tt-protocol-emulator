# Slice 7 timing boundaries

The project clock is 16.666 ns. All core paths, including SRAM, reply, output enable, the TX input stages, tap controls, data to pad, counter and snapshot shift/readback, retain normal static timing checks.

## SDC audit

- src/sc_pnr.sdc line 1 sources the unmodified LibreLane fallback clock, uncertainty, IO and load constraints at placement and routing.
- Line 2 sets a false path through nets named *sc_ref_line* only. These are the wavefront taps feeding the thermometer sampler. Their arrival relative to the rising edge is the measurement. Setup and hold there cannot be guaranteed. This exception includes the asynchronous pad return through that line. It excludes all TX taps, sampler Q to count, CSR controls, and core paths.
- src/signoff.sdc keeps the baseline maximum fanout of eight at final analysis. Resizer targets six. The file sources the same fallback SDC then applies exactly the same replica exception. No additional clock, multicycle, input, output or core exception is introduced.
- RSZ_DONT_TOUCH_RX targets numbered TX and replica buffers, the replica interstage nets and the entry net. A separate unprotected buf_8 drives the replica. OpenROAD may repair its input feed. Its propagation delay consumes part of the measurement aperture and is excluded from the count of physical stages. The zero-delay functional view treats this common feed as a wire. Structural cells also carry keep and dont_touch. Check final cell names, types and connectivity independently because annotations alone cannot guarantee preservation.

## Operation

Lane 0 CSR 43 while stopped sets bit 0 for delayed TX and bit 1 for deskew. Read bits 2/3/4 as busy/valid/range error. Configure Lane 0 for drive without oracle mode. Hold the input device quiet. Wire UIO0 to UIO1 for deskew. Write 1 to CSR 44 and stay stopped until busy clears (117 clocks per scan). Read CSR 44 for twice the half-cycle count and 45 for round-trip offset in replica tap units. Saturated, empty or inverted measurements invalidate calibration. The first scan launches at a falling edge internally. The second routes the calibration edge to UIO0 and samples UIO1. This estimates round-trip flight time including the internal IO path. A single loop cannot identify the two one-way delays separately. Do not use the calibration mode on a driven bus.

CSR 32 holds the additive offset. CSR 33 bit 5 enables the state match against bits 4:0. The existing lane adds this offset modulo 256 to the five-bit transition tap shifted by three on retirement. The upper five bits select one of 32 physical delays. Low three bits are below resolution. Deskew subtracts the measured tap count with saturation at tap zero. Tap zero includes one buffer and the common mux path. CSR 46 reads the current selection. The replica and TX loads differ, so their ratio and any absolute accuracy must be characterized.

Enabled TX stages the lane level and enable through two registers. It sets the mux address only when staged, current and previous delayed launch data are all low. The address settles one clock before a rising launch and stays fixed during a burst. Use at least three low clocks between independently programmed edges. Keep drive enabled until the last delayed edge drains before STOP. The host must avoid GO during calibration. Disabled TX adds no cycles. The bypass mux still has physical delay. No routing can guarantee asynchronous sampling free of metastability. The serial population count tolerates individual bubbles but has no analog metastability model.

Single-clock formal safety treats the opposite-edge launch as arbitrary. Timed simulation exercises the actual falling edge. The calibration count is a half-cycle estimate, subject to duty cycle, clock skew and quantization. The loop fixture applies a 1,800 ps modeled return. No external pad or board measurements are implied.
