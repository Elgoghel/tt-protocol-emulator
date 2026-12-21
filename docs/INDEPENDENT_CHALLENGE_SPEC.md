# Independent binary peripheral challenge

An external engineer can supply a deterministic Python fixture without reading the learner. This contract covers the existing synchronous switch harness. It does not require any particular unlock sequence, register map or state numbering.

## Public interface

Provide one module with a no-argument class named `Switch`. It must implement the following calls. The only public observations are the beacon and the returned pair.

```python
class Switch:
    name = "switch"
    def beacon(self):
        return [(2 * (i % 2), 16) for i in range(32)]
    def reset(self, defect=False):
        ...  # restore the same initial state, optionally select a faulty device
    def transfer(self, bit):
        ...  # return (delay, reply) as integers
```

- The beacon is a list of (pad mask, duration in 60 MHz clocks). It toggles UIO1 at 16-clock intervals. It does not consume data.
- Reset is available between queries. A query consists of 1–64 bits in launch order. The host may repeat a query. Every call consumes one binary input, makes one transition and returns one binary reply.
- The first valid reply occurs 1, 2 or 3 clocks after launch. Hold until the next launch at clock 16. The harness replays the reply on an external input. The learned symbol model scores only the sampled bit.
- Use at most 32 reachable states including any hidden registers, with a defined transition for each input in each state. Choose a smaller machine if a distinguishing query would exceed 64 bits. No files, time, randomness during transfer, host inspection or side effects.
- A defect, if provided, changes one reachable reply. Keep the exposing sequence private until the model is frozen. Do not encode the answer in the reset, beacon or method names.

## Blind handoff

Before discovery, publish a hash of the fixture, an independent seed and a withheld suite of valid and malformed commands. Keep source and expected replies private. An independent operator can supply only the three calls through a proxy. The provided Python harness uses a local simulated peer and is not a security boundary.

Freeze the learner revision and generated HDL before releasing the withheld cases. Report sample counts, distinct inputs, rule coverage, mismatches and the first counterexample. A finite pass establishes only the tested responses. After disclosure, a separate product traversal can establish synchronous symbol-level equivalence from reset. Physical timing and fabricated hardware require separate evidence.
