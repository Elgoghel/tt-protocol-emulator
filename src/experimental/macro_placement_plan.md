# Timing-island experiment

These two standalone tops are excluded from the main file list, floorplan and SDC. A slot is a conceptual stage. There are 32 coarse slots and eight paired fine slots. Forty-eight conceptual stages cost 176 timing cells before control logic. Delay, area and monotonicity require new extracted checks.

## Geometry to try

Use the central channel, with a provisional local origin (710.40, 272.16) µm on the 0.48 × 3.78 µm site grid. Keep a 10 µm logic and switching exclusion margin. Reserve the ring separately at (840.00, 272.16) µm. Check stripe crossings before locking locations. The dimensions below are placement targets for delay cells only.

- Line array, 4 columns by 8 rows. Fold the path back and forth. Give each slot 24.00 × 7.56 µm, put d then b0 to b3 in sequence, and match the selection mux fanout. Place the fast and slow arms of each fine pair in adjacent rows above the coarse block. Use the same M2 length, via count and shielding. Aim for <1 µm intra-pair length difference and inspect extracted loading on every code.
- Ring, two adjacent rows, six cells out and five back. Keep NAND A adjacent to stage 10. Route each hop locally on M1/M2. Match all snapshot loads. Isolate the external fanout and keep the feedback segment away from clocks. Do not insert a buffer on the closing hop without re-characterizing it.
- Preserve hierarchy names u_ring11 and u_line32. Source subcycle_constraints.sdc after linking. Use the same instance expressions in LibreLane RSZ_DONT_TOUCH_RX at each repair pass and extend them to cover all internal timing nets after inspecting the routed names. Reject any missing cells. The only disabled timing arc is u_start A→Y. B remains timed. UNOPTFLAT applies only to the deliberate oscillator vector. No DRC, CDC, placement, reset-recovery or clock-path waiver is implied.

## Operating contract

Hold span and polarity fixed while the line settles. Issue one survey, count the coarse thermometer, then replay a repeatable interval using that sector in code[7:3]. Wait for the fine arm to settle before commit. Trim and deskew are modulo-256 digital corrections. Recalibrate after a polarity or span change. TX is a differential pair, with fine zero bypassed. A receiver must compare both arms. The single-shot clock-wide transfer and an interpolating 65 ps actuator remain open. At SS the raw differential step exceeds the intended bin by enough to reverse sector boundaries.

Assert rst_n low before enabling the ring. The gated loop settles to 0x555. Hold expected_phase and coarse_phase within 0…21. The counter measures both polarities. Valid qualifies the third clock and later snapshot pairs. rail_dirty flags a half-revolution count more than one from nominal. This is a coarse frequency outlier indicator. Process, supply and temperature are confounded. Calibrate per die. A one-count threshold will miss much of the specified ripple, especially with nine half-turns per reference. The raw selected wave requires a separate glitch-free launch gate. Stabilize control before sampling. Gray synchrony, phase bubbles, counter coherency at rollover, metastability, gated restart and the dual-edge clock trees still need extracted CDC and transistor-level analysis.

The testbench uses the pinned 96.6 ps input slew and 23.4 fF output load NLDM points including both NAND inputs. It ignores interconnect, slewing through the chain and behavioral mux delay. It verifies operation in the fixed-delay model. It cannot certify absolute accuracy or yield.
