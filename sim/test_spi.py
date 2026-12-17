"""SPI Mode 0 full-duplex fuzz for the v3.1 Zero-Fetch Timed Mealy Lane.

Two lanes use the same SPI table and are cross-wired: master output -> slave
input, slave output -> master input. Both pins are snapshotted before either
lane steps, so each side sees the other side's previous clock-edge value.

Mode 0 is enforced by the table's half-bit timers: a lane drives its MSB one
cycle after the FIFO start, samples the peer at mid-bit, and drives the next
bit at each bit boundary. Both FIFOs are pushed before the first step, so both
lanes start on the same cycle.

Run with pytest:
    python -m pytest sim/test_spi.py -v -s

Run as a script:
    python sim/test_spi.py [--bytes N] [--seed N]
"""

from __future__ import annotations

import argparse
import random
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from compiler.table_asm import build_spi_mode0_table  # noqa: E402
from model.transducer_sim import Lane, M_AUX  # noqa: E402

BIT_CYCLES = 8
N_BYTES = 500
SEED = 0x5A17
GAP_MAX = 20


@dataclass
class SpiResult:
    bit_cycles: int
    master_tx: list
    slave_tx: list
    master_rx: list
    slave_rx: list
    cycles: int
    master_states: int
    slave_states: int
    state_count: int
    entries: int
    master_errors: int
    slave_errors: int
    master_err_flag: bool
    slave_err_flag: bool
    master_underflows: int
    slave_underflows: int
    floating: int
    master_transitions: list
    slave_transitions: list

    @property
    def passed(self):
        return (
            self.master_rx == self.slave_tx
            and self.slave_rx == self.master_tx
            and self.master_errors == 0
            and self.slave_errors == 0
            and not self.master_err_flag
            and not self.slave_err_flag
            and self.master_underflows == 0
            and self.slave_underflows == 0
            and self.floating == 0
        )


def format_result(result):
    verdict = "PASS" if result.passed else "FAIL"
    return "\n".join(
        [
            f"[SPI Mode 0] bit_cycles={result.bit_cycles} "
            f"bytes/direction={len(result.master_tx)} "
            f"frames={2 * len(result.master_tx)}",
            f"  lockstep cycles: {result.cycles:,} "
            f"({2 * result.cycles:,} lane-cycles)",
            f"  states used: {result.master_states}/32 master, "
            f"{result.slave_states}/32 slave "
            f"(table defines {result.state_count})",
            f"  SRAM entries: {result.entries}/512",
            f"  data: master RX {len(result.master_rx)}/"
            f"{len(result.slave_tx)}, slave RX {len(result.slave_rx)}/"
            f"{len(result.master_tx)}",
            f"  errors: master {result.master_errors}, "
            f"slave {result.slave_errors}; "
            f"underflows {result.master_underflows + result.slave_underflows}; "
            f"floating inputs {result.floating}",
            f"  result: {verdict}",
        ]
    )


def build_payloads(n_bytes, seed):
    rng = random.Random(seed)
    master_tx = [rng.randrange(256) for _ in range(n_bytes)]
    slave_tx = [rng.randrange(256) for _ in range(n_bytes)]
    if n_bytes >= 4:
        master_tx[0:4] = [0x00, 0xFF, 0xA5, 0x5A]
        slave_tx[0:4] = [0xFF, 0x00, 0x5A, 0xA5]
    if n_bytes >= 1:
        master_tx[-1] = 0x01
        slave_tx[-1] = 0x01
    return master_tx, slave_tx


def run_spi(
    master_tx,
    slave_tx,
    bit_cycles=BIT_CYCLES,
    seed=SEED,
    gap_max=GAP_MAX,
):
    """Run full-duplex SPI frames and return both RX FIFOs."""
    if len(master_tx) != len(slave_tx):
        raise ValueError("master_tx and slave_tx must have equal length")

    table = build_spi_mode0_table(bit_cycles)
    idle = table.state_ids["IDLE"]

    def make_lane():
        return Lane(
            table.words,
            cfg_init_state=idle,
            cfg_init_mask=M_AUX,
            cfg_frame_bits=8,
            cfg_shift_msb_first=True,
            idle_pin=0,
        )

    master = make_lane()
    slave = make_lane()
    rng = random.Random(seed)
    gaps = [rng.randrange(0, gap_max + 1) for _ in range(len(master_tx))]
    cycles = 0
    limit = len(master_tx) * (8 * bit_cycles + 16 + gap_max) + 2000

    def step():
        nonlocal cycles
        # Snapshot both pins before either lane steps: one-cycle wire delay.
        master_in = slave.pin_level
        slave_in = master.pin_level
        master.step(master_in)
        slave.step(slave_in)
        cycles += 1

    for index in range(len(master_tx)):
        if master.state != idle or slave.state != idle:
            raise AssertionError(
                f"lane not idle before frame {index}: "
                f"master={master.state}, slave={slave.state}"
            )
        master.tx_fifo.append(master_tx[index])
        slave.tx_fifo.append(slave_tx[index])

        target = index + 1
        while len(master.rx_fifo) < target or len(slave.rx_fifo) < target:
            if cycles > limit:
                raise AssertionError(
                    f"hang in frame {index}: "
                    f"master RX {len(master.rx_fifo)}, "
                    f"slave RX {len(slave.rx_fifo)}, "
                    f"states {master.state}/{slave.state}"
                )
            step()

        for _ in range(gaps[index]):
            if cycles > limit:
                raise AssertionError(f"hang in idle gap after frame {index}")
            step()

    return SpiResult(
        bit_cycles=bit_cycles,
        master_tx=list(master_tx),
        slave_tx=list(slave_tx),
        master_rx=list(master.rx_fifo),
        slave_rx=list(slave.rx_fifo),
        cycles=cycles,
        master_states=master.used_states(),
        slave_states=slave.used_states(),
        state_count=len(table.state_ids),
        entries=table.defined_entries,
        master_errors=master.error_count,
        slave_errors=slave.error_count,
        master_err_flag=master.err_flag,
        slave_err_flag=slave.err_flag,
        master_underflows=master.tx_underflows,
        slave_underflows=slave.tx_underflows,
        floating=master.floating_inputs + slave.floating_inputs,
        master_transitions=list(master.transitions),
        slave_transitions=list(slave.transitions),
    )


def test_spi_mode0_full_duplex_fuzz():
    master_tx, slave_tx = build_payloads(N_BYTES, SEED)
    result = run_spi(master_tx, slave_tx)
    print()
    print(format_result(result))

    assert result.master_rx == result.slave_tx, "master RX differs from slave TX"
    assert result.slave_rx == result.master_tx, "slave RX differs from master TX"
    assert result.master_errors == 0, "master error_count is not zero"
    assert result.slave_errors == 0, "slave error_count is not zero"
    assert result.master_err_flag is False, "master err_flag is sticky-set"
    assert result.slave_err_flag is False, "slave err_flag is sticky-set"
    assert result.master_underflows == 0, "master TX FIFO underflow"
    assert result.slave_underflows == 0, "slave TX FIFO underflow"
    assert result.floating == 0, "a lane sampled a high-Z pin"
    assert result.master_states == result.state_count, "master did not visit all states"
    assert result.slave_states == result.state_count, "slave did not visit all states"


def test_spi_bit_order_msb_first():
    """0x80 from master and 0x01 from slave catch a reversed bit order."""
    result = run_spi([0x80], [0x01], bit_cycles=BIT_CYCLES)
    print()
    print(format_result(result))

    assert result.slave_rx == [0x80], "slave did not receive the master MSB-first"
    assert result.master_rx == [0x01], "master did not receive the slave MSB-first"
    assert result.master_transitions, "master produced no pin transitions"
    # 0x80 has MSB=1. The master must drive 1 on the first bit edge (cycle 1).
    assert result.master_transitions[0] == (1, 0, 1), (
        "first driven bit is not the MSB: "
        f"{result.master_transitions[0]!r}"
    )


def test_spi_odd_bit_cycles():
    """A 5-cycle bit period must carry both directions and stay 5 cycles."""
    result = run_spi([0x80], [0x01], bit_cycles=5, gap_max=0)
    print()
    print(format_result(result))

    assert result.master_rx == result.slave_tx
    assert result.slave_rx == result.master_tx
    assert result.master_errors == 0
    assert result.slave_errors == 0
    assert result.master_underflows == 0
    assert result.slave_underflows == 0
    assert result.cycles == 2 + 8 * 5, (
        f"5-cycle bit period took {result.cycles} cycles for one byte"
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description="SPI Mode 0 full-duplex fuzz")
    parser.add_argument("--bytes", type=int, default=N_BYTES)
    parser.add_argument("--seed", type=lambda text: int(text, 0), default=SEED)
    args = parser.parse_args(argv)

    master_tx, slave_tx = build_payloads(args.bytes, args.seed)
    result = run_spi(master_tx, slave_tx, seed=args.seed)
    print(format_result(result))

    order = run_spi([0x80], [0x01], bit_cycles=BIT_CYCLES, seed=args.seed)
    order_ok = (
        order.slave_rx == [0x80]
        and order.master_rx == [0x01]
        and order.master_transitions
        and order.master_transitions[0] == (1, 0, 1)
    )
    print(
        "bit-order check: "
        f"master_rx={order.master_rx} slave_rx={order.slave_rx} "
        f"first_transition={order.master_transitions[:1]} -> "
        f"{'PASS' if order_ok else 'FAIL'}"
    )

    ok = result.passed and order_ok
    print("RESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
