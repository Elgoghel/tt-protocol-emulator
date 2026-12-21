# A four-bank protocol transducer with active identification and a calibrated 64-tap output path

**Engineering paper · 1 / 7 · Scope and results**

IHP SG13CMOS5L · 8 × 4 Tiny Tapeout tiles · 60 MHz · routed revision [144c159](https://github.com/Elgoghel/tt-protocol-emulator/commit/144c159438749040406d4b266bf9345289d5a434)

## 30-second review

Run `python verify_submission.py --quick` with cached artifacts and open [Signal Lab](../arena/index.html) locally. Select a machine, run discovery and download its fixture counterparts under **Download Decompiled .v + .sdc**. The custom editor executes frozen Verilator-WASM, with the learning algorithm in JavaScript. The ten exports correspond to audited fixtures only. Setup and downloads take additional time.

## Abstract

The 60 MHz four-bank design closed post-route timing with +279.726 ps minimum setup and +142.407 ps minimum hold slack. The 64-tap output had 378 positive extracted steps. A 1.8 ns fixture left rising / falling residuals of +18 / +72 ps at FF, +128 / +194 ps at TT and +168 / +243 ps at SS. Physical silicon awaits shuttle fabrication. All measurements below are computational.

Nominal nearest-code half steps are ±25 / ±39 / ±64 ps. Polarity splits are 54 / 66 / 75 ps. The SDF reference-count and path contributions sum to +56 / +178.5 / +187.5 ps, separate from signed quantization and half the polarity split. The [error budget and all trials](METROLOGY.md) quantify these terms. A paired probit simulation measured a worst p95 differential error of 6.201 ps at 1,024 shots per edge per tap. At 64 shots it reached 21.742 ps. The estimator assumes a shared stable path, known jitter scale and, for the eye experiment, a known fixture epoch. Absolute accuracy remains limited by systematic error.

Four independently addressed SRAM banks store event transitions, timed output vectors or trigger-aligned observations. A host constructs Mealy hypotheses. The routed design executes queries and records discrepancies without allowing the observation lane to drive its pin. A separate FIFO serializer generates protected fields during transmission. A replica estimates the scale of a physical buffer chain used to position output transitions.

| Result | Measurement domain | Frozen outcome |
|---|---|---:|
| Four 512 × 32 memories | Macro capacity | 8 KiB |
| Non-fill occupancy | Routed die | 71.303% |
| Minimum setup / hold | Static timing | +279.726 / +142.407 ps |
| Strictly increasing steps | Extracted edge simulations | 378 of 378 |
| Worst 1.8 ns fixture residual | SDF-derived deskew | +243 ps |
| Protocol exercises | Gate simulation | 42 |
| Three device fixtures | Held-out symbols | 114,000, zero errors |
| Mapped state | Post-route equivalence | 3,807 FFs |
| Formal / mutation | Five proof-cover pairs | 10 passes, 131 kills |
| Precheck / hosted GL | Cloud flow | 10 of 10 / pass |

The [recovery study](RECOVERY.md) checked 620,000 replies from ten independent 31-symbol holdout sets. A post-freeze Quicknet draw seeded five of those machines. The study was not preregistered.

<div style="break-after:page"></div>

## 2 / 7 · The event path

A lane selects a word using local state and event. The selected word describes the transition and its pin action. Composing smaller machines across lanes allows a product state to exist in the registers without allocating every combination in a single SRAM. Storage costs include lane configuration and event encoding. A four-bank design cannot spend all four banks independently on playback and recording at the same time.

```text
host configuration ──► four registered SRAM interfaces
                                │
synchronized event ──► state / event key ──► selected transition ──► pin
                              │                    ▲
                              └─► four hot entries ┘
observations ─────────► expected reply comparison ──► witness + trace
```

Here “zero fetch” means that the event selects an action directly, without an instruction interpreter. Synchronous memory access still consumes clock edges. A speculative prefetch can make the expected transition available in one cycle. An unexpected request can miss that prediction. A pending-edge latch carries an event across a busy lookup. It has finite capacity and cannot count an arbitrary train of coincident edges.

**Reactive control.** Four matching entries bypass the ordinary SRAM lookup. With a response deadline and input transitions spaced three clocks apart, the SRAM control missed all 4,096 deadlines. The hot-entry responder missed none and completed its action in one post-synchronizer clock. The same responder passed a second run with one clock between edges. Input synchronization remains part of total latency. A separate 15 MHz clocked read fixture checks a repeated 0x55 pattern and the values on the two clocks preceding each subsequent sample.

**Trace semantics.** A 512-word circular capture records pin values, state summaries, mismatch and token bits and the low byte of time. With 64 post-trigger clocks, 448 words extend through the fault and 64 follow. The pointer restores chronological order. At 60 MHz the full record spans 8.533 µs. A compact fault witness gives the host a stable point at which to replay the stimulus.

<div style="break-after:page"></div>

## 3 / 7 · Protocol generation and checking

The execution mode determines what a passing capture demonstrates. Autonomous playback stores up to 512 timed vectors. After a two-clock fill it advances without host writes. The host-framed path schedules individual fields externally. The reactive path selects an action from the observed event. None of these alone tests whether a payload can change after serialization begins.

The live path takes data through a two-entry FIFO. The host selects a bit count and divider while stopped. After GO it supplies bytes in transmission order. At 60 MHz a divider of 59 provides 60 clocks per CAN bit, while 39 provides 40 clocks per low-speed USB bit. Stuff bits consume additional bit intervals. The last partial byte is bounded by the configured data length. Overflow or underflow stops the operation and latches an error. STOP resets the transaction before reuse.

The CAN path appends CRC-15 and inserts complementary bits after five identical bits. USB token and data fields use CRC-5 and CRC-16 respectively, insert a zero after six ones and apply NRZI encoding. An internal receiver checks destuffing and exposes the final eight recovered bits. The external test independently reconstructs bits from captured pad levels, checks the CRC residue and compares the recovered payload against the submitted data.

| Test family | Count | Evidence |
|---|---:|---|
| Autonomous timed vectors | 31 | Playback completion, values, drive enables and decoded fields |
| Host-framed | 7 | Framing and timing under host control |
| FIFO | 3 | Two CAN identifier formats and USB LS, with an extra token capture |
| Reactive | 1 | Bounded SPI response and setup samples |

A paired local transmit experiment changes one data byte from 0x22 to 0x67. The transmitted CRC changes from 445 to 28,462 decimal. Both frames originate in the test fixture. The experiment covers locally generated fields, with no external interception or forwarding path. USB packet boundaries, complete CAN arbitration, electrical transceivers and standards certification are outside its scope. [All captures and decoder notes](SIGROK_VERIFICATION.md).

<div style="break-after:page"></div>

## 4 / 7 · Learning state and phase

The period estimator sees a periodic acquisition beacon. The host supplies membership words through the stimulus lane and loads each current hypothesis into a shadow lane. Observed disagreements produce witnesses. The host replays the implicated input prefix, extends the observation table and recompiles. Equivalence rounds exercise the model over finite tests. Holdout results therefore measure generalization on the specified fixtures.

A maximal 16-bit LFSR produces 65,535 start positions. A 24-bit command header has 16,777,216 possibilities. Even distinct windows at every position cover at most 0.391% of that space. The actual Target D header is absent, including wraparound. Prefix steering starts transactions in the relevant region, then state-access words and distinguishing suffixes guide exploration. D requires positive samples and a CRC convention. E receives a constrained delayed echo.

| Fixture | Clocks per bit | MQ | EQ | States | Rows | Smallest sampled margin |
|---|---:|---:|---:|---:|---:|---:|
| Sensor | 11 | 170 | 3 | 7 | 14 | 150 ps |
| Flash | 13 | 110 | 2 | 6 | 12 | 203 ps |
| EEPROM | 9 | 145 | 3 | 8 | 16 | 150 ps |
| D | 11 | 132 | 4 | 10 | 20 | Separate model |
| E | 9 | 34 | 2 | 5 | 10 | Separate model |

Each fixture passed 2,000 unseen transactions of 19 symbols and a checked fault trace. The first three represent device commands with binary tokens. They do not model every bus bit. For each of 42 learned state-input pairs, software sweeps 64 commands through the gate model and reads back the selected fine field. It evaluates the measured lane 0 delay curves and signed fixture residual at that index against a hidden software window. The chosen even tap maximizes the smallest distance to a passing boundary across six curves. The SRAM stores a five-bit selection.

This separates the replayed command from the inferred margin. A lane 1 readback is not a direct measurement of a physical lane 1 edge. [Device results](../signoff8/device-results.json) contain the passing intervals and witnesses.

<div style="break-after:page"></div>

## 5 / 7 · Edge placement

A coarse/fine Vernier design with 32 sectors has 31 transitions at which the fine code wraps. A large slow-corner fine span can exceed a sector, placing the next coarse code earlier than its predecessor. A shared multiplicative correction does not guarantee that the boundary remains ordered. The additive architecture maps increasing commands onto a single increasing buffer index. The selected path also includes mux delay and interconnect. These contributions require extraction even when all buffer delays are positive.

The layout preserves 64 TX stages, 63 muxes, 208 reference stages and 208 sampling elements. The replica launches on the opposite edge. Its sampled reach estimates a full-period scale. The measured values were 314, 192 and 110 taps per clock across FF, TT and SS. The offset estimates for a 1,800 ps fixture were 36, 22 and 13 taps. No saturation occurred for that fixture. The separate forced saturation test checks the status bit.

| Corner and edge | Span ns | Mean step ps | Minimum ps | Peak DNL ps | Peak INL ps | Residual ps |
|---|---:|---:|---:|---:|---:|---:|
| FF rising | 3.145 | 49.921 | 38 | 11.921 | 23.254 | +18 |
| FF falling | 3.047 | 48.365 | 39 | 9.365 | 21.032 | +72 |
| TT rising | 4.899 | 77.762 | 60 | 22.238 | 40.524 | +128 |
| TT falling | 4.685 | 74.365 | 60 | 14.365 | 30.032 | +194 |
| SS rising | 8.052 | 127.810 | 100 | 27.810 | 63.810 | +168 |
| SS falling | 7.655 | 121.508 | 96 | 25.508 | 53.175 | +243 |

The endpoint slope is span divided by 63. DNL measures the largest absolute step departure from that slope. INL measures the largest departure from the endpoint line. The residual adds the fixture skew to the change from code 63 to the compensated code. No curve covers a complete 16.67 ns clock. The numbers describe output timing, without claiming a uniform 65 ps time digitizer.

<div style="break-after:page"></div>

## 6 / 7 · Physical iteration

**Routing around SRAM.** The project history cites 34 Metal4 splits. The retained final reports do not reconstruct that count. The later campaign isolated six Metal4 shorts, then a Metal3 crossing at SRAM2 after Metal4 relief. Moving SRAM2 changed the available tracks. Guard scripts read routed segments and check macro interiors, independently of aggregate DRC counters. This matters when the router can legally terminate yet the abstract and physical macro views differ. The frozen route has zero interior M3 or M4 signal crossings.

**Replica locality.** The [earlier placement](SLICE7_PHYSICS_REPORT.md) spread reference origins across 687.36 µm horizontally and produced an extreme 438.300 µm route. Constraining the placement region reduced the reference origin span to 144 µm. Final TX and reference mean route lengths are 13.524 and 13.191 µm. Their maxima are 20.46 and 20.76 µm. Similar averages alone do not ensure matching edge delay. The SS falling residual remains the largest.

**Setup closure.** Revision 348f123e had 333 setup violations. A 55-arc timer-to-RX-memory path missed by 2.157700 ns. Registering source selection and partitioning control removed deep logic. Subsequent layouts exposed long route detours and shared TX loads. Build 9 reached two failing endpoints. Build 10 retained the strengthened buffer and upsized the shared four-input NOR. Its SS setup margin reached +146.061 ps. All synthesis-specific hooks were removed before the FIFO revision. The final route closed independently.

**Abstract markers.** The final Magic DEF/LEF report has 16 markers. The GDS audit examined two M2.e spacing regions, three M2.f and eleven M3.f regions. For M2.e no pair violated the 240 nm test. The spacing checks for wide neighbors found none at the other markers. KLayout GDS DRC, routing DRC, illegal overlaps and LVS each report zero. The raw Magic count remains visible in the [budget](../signoff8/budget.log) and [geometry audit](../signoff8/audit.log).

<div style="break-after:page"></div>

## 7 / 7 · Verification and limits

Logical equivalence and timed replay answer different questions. The [SAT proof](POST_PNR_LEC.md) pairs all 3,807 flip-flops by signal and clock edge, makes SRAM responses common arbitrary inputs, and checks output and next-state equality after reset under a preserved frame-width invariant. The proof excludes analog delays. Five Bitwuzla induction tasks and five cover tasks separately check selected contracts. Cover establishes reachability. Mutation testing killed 131 selected changes. The score depends on the fault list.

| Corner | Voltage | Temperature | Setup ns | Hold ns | Setup / hold TNS ns |
|---|---:|---:|---:|---:|---:|
| FF | 1.32 V | −40 °C | +3.336574 | +0.142407 | 0 / 0 |
| TT | 1.20 V | 25 °C | +2.469826 | +0.359114 | 0 / 0 |
| SS | 1.08 V | 125 °C | +0.279726 | +0.632518 | 0 / 0 |

Each SDF replay compares 27,767 clocks against frozen RTL expectations. Icarus uses explicit net delays and generated specify paths. Duplicate conditional arcs for a pin pair collapse to the maximum rise and fall values. This maps 91,002 IOPATH entries into 64,453 paths and models 128 SRAM output arcs. Each run includes 68,944 interconnect entries. Measured clock probes were 237, 321 and 467 ps. Host changes at +3.334 ns and samples at +13.332 ns follow the constrained 16.666 ns cycle. All three replays completed with zero mismatches and no annotation warnings. STA remains the authority for setup and hold.

The Ubuntu verification compared 35,073 native and WASM cycles with zero differences. Sigrok checked 80 timing channels and 39 decoded field views across 45 VCDs. [The decoder table](SIGROK_VERIFICATION.md) distinguishes timing from field coverage. The evidence supports review for promotion. It leaves physical characterization open. The most informative next measurements would sweep pad-to-pad skew by polarity and temperature, compare calibration before and after supply transients, and exercise the recorder with unrelated asynchronous edges. Until those measurements exist, report the measured simulation curves and their residuals separately from any silicon accuracy claim.
