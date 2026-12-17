# Active protocol discovery with two SRAM lanes

The external learner receives binary output strings and the first counterexample from each failed hypothesis. The target circuits run in Verilog. The learner knows the reset procedure, binary alphabet and symbol timing. It receives no target state, transition table, protocol name or state bound from the peers. Both designs fit in one compiled chip fixture.

## Data path

1. For a membership query, stop both lanes and reset the peer. Lane 0 consumes a host FIFO byte for each input bit. The fixture checks each driven bit and records the peer's output. The observation table caches every prefix of a successful query. MQ counts actual membership transactions.
2. L* makes the table closed and consistent by adding access words and distinguishing suffixes. Every distinct row becomes one state. A hypothesis uses the normal 512×32 loader. Two addresses per state branch on the sampled symbol. Two additional entries in state 31 align startup. The maximum payload is 31 states for this compiler.
3. For a hypothesis check, Lane 0 still drives the peer. Lane 1 observes the same stimulus through the two synchronizer flops and samples the peer's response at uio[5] with config bit 21 set. The fixture checks that Lane 1 never drives. On a mismatch it reads host commands 0x82, 0x92, 0xA2 and 0xB2. The learner checks all witness fields, reconstructs the failing prefix from its saved stimulus, checks the real response and adds every prefix to its observation table.
4. Final validation swaps roles. Lane 1 sends input symbols. Lane 0 emulates the learned peer. An external checker compares every response at the sample boundary. No target outputs are available to the emulating lane.

Cycle zero is the first edge after GO. Symbol i is issued as a host command and payload at 8i and 8i+1. The stimulus becomes visible at 8i+7. The monitor issues its SRAM request at 8i+10. The target samples at 8i+11 and the response is evaluated at 8i+12. A valid mismatch must be on this grid. The 16-bit timestamp cannot wrap within a query of up to 128 symbols.

## Results

| Target | MQ | EQ trials by round | Minimal states | Active words | Held-out transactions | Symbols | Errors |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| Framed command with parity ACK | 215 | 1, 1, 321 | 8 | 18 | 500 | 32,222 | 0 |
| Pulse-width sequence detector | 264 | 32, 11, 321 | 8 | 18 | 500 | 32,377 | 0 |

The final round combines 256 seeded random words, one regression word and 64 run-length stress cases. The first implementation with only short uniform words missed a pulse-width failure. Its former holdout is now an explicit regression. The final holdout uses a new seed, unique 57–72-symbol words and excludes all prior queries. Both RTL and the flattened generic netlist reproduced these results.

After both models froze and the interactive simulator exited, a separate elaboration enumerated the peer transition functions. Exploration from the reset pair found 8 reachable state pairs for the first peer and 10 for the second. Every binary transition agreed. Partition refinement separated all eight states of each learned machine. These are exhaustive checks of the two resettable symbol machines. The hardware is tested on finite traces. A finite fuzz campaign cannot certify an arbitrary unknown physical device.

## Reproduction

From the project root, install the packages in sim/requirements.txt and make Icarus, VVP, Yosys, SymbiYosys and Bitwuzla available on PATH. The Python driver also checks OSS_CAD_SUITE. The formal paths below are relative to formal/.

```sh
python -m pytest -q sim
python -m sim.test_slice3_reprog
python -m sim.test_slice4_lstar
mkdir -p build
yosys -p 'read_verilog src/sram_bb.v src/rtl/tt_um_transducer_top.v src/tt_lane.v; synth -top tt_um_transducer_top -flatten; check -assert; stat; write_json build/s4.json; write_verilog -noattr build/s4_netlist.v'
python -m sim.test_slice4_lstar build/s4_netlist.v
cd formal
sby -f -d ../build/prove lane_formal.sby prove
sby -f -d ../build/cover lane_formal.sby cover
```

The proof assumes initial reset and unconstrained SRAM read data. The registered write pins must match a preceding authorized final payload byte. Run blocks writes. Each shadow lane releases its output and the latched witness stays fixed until reset or stop. Additional assertions cover event capture, pending priority and overload indication. Eight reachability checks exercise writes, monitoring, pending service and overflow. Neither external timing nor the contents of the physical SRAM are proved.

## Timing target

The official sub-cycle target is 32 coarse × 8 fine at 256 codes, 65.1043 ps nominal pitch and 48 stages. The earlier budget observed zero missing-code trials in 10,000 at SS. The physical timing front end remains unimplemented. The learning experiments use ordinary clock edges.
