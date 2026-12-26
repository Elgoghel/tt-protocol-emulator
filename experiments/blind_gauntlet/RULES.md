# Rules, fixed before the draw

These rules are hashed into `draw_plan.json`, which is pushed before the named drand round exists. They do not change after that push.

## Draw

1. The pool is the `eligible` list in `pool_manifest.json`. Every installed decoder is listed there with its class and reason.
2. The random source is one named round of drand Quicknet. No other round is used, whatever it draws.
3. Sort the pool by `SHA-256(randomness + ":" + decoder)`. The first 12 are the draw. No redraws, no substitutions.
4. All 12 are reported, including failures.

## Test

1. The silicon is commit `60198ea`. RTL, SRAM macros and configuration are byte-identical to that commit. The clock is 60 MHz.
2. Each lane has one 512-word SRAM. A program that does not fit in four of them fails.
3. Payload bytes come from `SHA-256(randomness + ":" + decoder + ":payload:" + counter)`. They reach the chip at run time, through the host FIFO or the input pins. The SRAM image is built without seeing them.
4. V2 plays the side that sends the frame. It drives every line that carries the checked fields. If the protocol needs a peer, the bench models it on its own lines, the report says so, and the peer's fields are not counted.
5. At least 8 frames per protocol. If one frame lasts longer than a second, at least 2.
6. The evidence is the raw pad level on each clock, `uio_out` where `uio_oe` is set and the pull level elsewhere. It may be sampled every N clocks, as a logic analyzer would, with N reported. Nothing is inserted, removed, translated or inverted between the chip and `sigrok-cli`. Decoder options may be set.
7. The unmodified upstream decoder reads it. The decoded fields must equal the payload, in order and in full, with no decoder error or warning.

## Grades

- **PASS.** The SRAM tables turn raw payload bytes into the complete frame: start, line coding, bit timing, gaps and stop. The host supplies payload bytes only.
- **PARTIAL.** The decoder reads every frame correctly, but the host supplies something other than payload, such as a checksum, parity bit, line-coded symbol or frame marker. A decode that covers only some of the frame types in rule 5's traffic is also PARTIAL. The report names what is missing.
- **FAIL.** Anything else, with the state count or the hardware limit that caused it.
