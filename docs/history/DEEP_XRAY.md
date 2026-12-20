# Deep protocol discovery

> Historical note. Every burst program from `compiler/protocols/bursts.py` is **Fixed Waveform Playback**. For FIFO and input-dependent behavior see the [lane tests](../../PROGRAMMING.md).

Run `python -m sim.test_slice6_deep_xray` after building the fastpins executable. Pass build/core.v to each command for Yosys. The hardware driver and hypothesis use separate lanes. Lane 2 returns a delayed token-driven echo. Lane 3 records the final controlled mismatch.

| Peer | Period in clocks | MQ | EQ | Trials | Learned states | Covered | SRAM rows | Mean absolute cliff error ps |
|---|---:|---:|---:|---:|---:|---|---:|---:|
| D |11|132|4|146|10|0x3ff|20|16.374|
| E |9|34|2|59|5|0x1f|10|15.951|

Each implementation checks 2,000 distinct unseen 19-symbol transactions per device. All 76,000 symbols matched. Each 512-word capture checks the pad byte, state summaries, event bits and cycle tag. D triggered at clock 652, E at 534. Post-trigger reads start after freeze.

D needs three positive traffic snippets, the CRC-8 convention and a visible unlock response. The host intersects valid windows and tries candidates on the hardware pins. The old hardware generator ran for all 65,535 steps and matched the host reconstruction. The exact 24-bit header never occurs in the legacy maximal sequence, including wraparound. A separate prefix transaction unlocks the target before each command burst. The host resets the chip between phases while the fixture stays unlocked. There is no claim of learning an arbitrary secret from a silent oracle. W-method ordering uses the hardware bitmap after seeded bursts. Hardware witnesses are checked against predicted state, clock, event and polarity before membership replay.

E uses request and delayed echo, peer response and acquisition beacon. The peer models are deterministic software fixtures. Equivalence stimuli and peer responses are batched and each launched bit and echo is checked against the exchange. The target sees the earlier echo, not an independently arbitrary second input. Five states distinguish the six internal E encodings in this exercise.

Fine-offset trials read back the real command without rewriting SRAM. The cliff, supply, and moving median are co-simulation. At 25 mV the filter removed 21/21,760 D shots and 4/10,880 E shots. Neither mean absolute error changed at three decimals. The final recompilation rounds the window midpoint to five bits. Digital outputs and the final command per transaction are checked at pins. Per-symbol timing margins use the software channel. These data do not establish analog performance.
