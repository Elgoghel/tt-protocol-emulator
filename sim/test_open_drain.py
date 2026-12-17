"""Open-drain single-pin half-duplex test for the v3.1 lane.

Two lanes share one bus with a pull-up. A lane drives 0 or releases (None);
the bus is 0 if any lane drives 0, else 1. The master TX table sends a start
pulse and 8 open-drain data bits LSB-first, then releases for an ACK slot. The
slave RX table samples the bits, pushes the byte, and pulls the bus low for
half a bit as an ACK. The master checks the bus level at the ACK deadline:
pin=0 means ACK, pin=1 sets err_flag. A second run uses an RX table with no
ACK to prove the pin=1 branch.

Timing (B = one bit period, all cycles from the master's FIFO start at C):
  C .. C+B        start pulse, master drives 0
  C+B .. C+9B     8 data bits, OPEN_DRAIN_TX, LSB first
  C+9B .. C+10B   master released, ACK slot
  C+10B           master samples pin (ACK), goes IDLE
The slave sees the falling edge at C+1, waits 1.5B, samples 8 bits every B,
and pushes at the stop/ACK centre (C+1+9.5B).

Run with pytest:
    python -m pytest sim/test_open_drain.py -v -s

Run as a script:
    python sim/test_open_drain.py [--bytes N] [--seed N] [--bit-cycles N]

This file is only the worker-4 slice; it does not edit the model or compiler.
"""

from __future__ import annotations

import argparse
import random
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from compiler.table_asm import (  # noqa: E402
    build_open_drain_rx_table,
    build_open_drain_tx_table,
)
from model.transducer_sim import Lane, M_AUX, M_PIN  # noqa: E402

BIT_CYCLES = 8
N_BYTES = 200
SEED = 0x0D01
GAP_MAX = 5
NO_ACK_BYTE = 0x3C


def bus_level(lanes):
    """Open-drain bus with a pull-up: any lane driving 0 wins, else 1."""
    return 0 if any(lane.pin_level == 0 for lane in lanes) else 1


def make_pair(tx_table, rx_table):
    """Build a master and a slave that both start released (high-Z)."""
    master = Lane(
        tx_table.words,
        cfg_init_state=tx_table.state_ids["IDLE"],
        cfg_init_mask=M_AUX,
        cfg_frame_bits=8,
        cfg_shift_msb_first=False,
        idle_pin=None,
    )
    slave = Lane(
        rx_table.words,
        cfg_init_state=rx_table.state_ids["IDLE"],
        cfg_init_mask=M_PIN,
        cfg_frame_bits=8,
        cfg_shift_msb_first=False,
        idle_pin=None,
    )
    return master, slave


def _step(lanes):
    """Advance both lanes one cycle from the same pre-edge bus level."""
    bus = bus_level(lanes)
    for lane in lanes:
        lane.step(bus)


@dataclass
class OpenDrainResult:
    bit_cycles: int
    seed: int
    n_bytes: int
    payload: list
    received: list
    cycles: int
    master_states_used: int
    master_states_defined: int
    slave_states_used: int
    slave_states_defined: int
    master_entries: int
    slave_entries: int
    master_errors: int
    slave_errors: int
    master_err_flag: bool
    master_underflows: int
    slave_underflows: int
    floating_inputs: int
    bus_high_at_idle: bool


def _result(
    bit_cycles,
    seed,
    payload,
    slave,
    master,
    tx_table,
    rx_table,
    cycles,
    bus_high,
):
    return OpenDrainResult(
        bit_cycles=bit_cycles,
        seed=seed,
        n_bytes=len(payload),
        payload=list(payload),
        received=list(slave.rx_fifo),
        cycles=cycles,
        master_states_used=master.used_states(),
        master_states_defined=len(tx_table.state_ids),
        slave_states_used=slave.used_states(),
        slave_states_defined=len(rx_table.state_ids),
        master_entries=tx_table.defined_entries,
        slave_entries=rx_table.defined_entries,
        master_errors=master.error_count,
        slave_errors=slave.error_count,
        master_err_flag=master.err_flag,
        master_underflows=master.tx_underflows,
        slave_underflows=slave.tx_underflows,
        floating_inputs=master.floating_inputs + slave.floating_inputs,
        bus_high_at_idle=bus_high,
    )


def run_open_drain(n_bytes=N_BYTES, bit_cycles=BIT_CYCLES, seed=SEED):
    """200 random bytes master -> slave, ACK after every byte."""
    tx_table = build_open_drain_tx_table(bit_cycles)
    rx_table = build_open_drain_rx_table(bit_cycles, ack=True)
    master, slave = make_pair(tx_table, rx_table)
    lanes = [master, slave]

    rng = random.Random(seed)
    payload = [rng.randrange(256) for _ in range(n_bytes)]
    if n_bytes >= 6:
        payload[:6] = [0x00, 0xFF, 0xA5, 0x5A, 0x01, 0x80]

    master_idle = tx_table.state_ids["IDLE"]
    slave_idle = rx_table.state_ids["IDLE"]
    cycles = 0
    bus_high = True

    for index, byte in enumerate(payload):
        master.tx_fifo.append(byte)
        limit = cycles + 40 * bit_cycles + 100
        while (
            len(slave.rx_fifo) < index + 1
            or master.state != master_idle
            or slave.state != slave_idle
        ):
            if cycles > limit:
                raise AssertionError(
                    f"hang on byte #{index + 1}: master={master!r} "
                    f"slave={slave!r} rx={len(slave.rx_fifo)} limit={limit}"
                )
            _step(lanes)
            cycles += 1
        if bus_level(lanes) != 1:
            bus_high = False
        for _ in range(rng.randrange(0, GAP_MAX + 1)):
            _step(lanes)
            cycles += 1
        if bus_level(lanes) != 1:
            bus_high = False

    return _result(
        bit_cycles, seed, payload, slave, master, tx_table, rx_table,
        cycles, bus_high,
    )


def run_open_drain_no_ack(bit_cycles=BIT_CYCLES, byte=NO_ACK_BYTE):
    """One byte with an RX table that releases the bus instead of ACKing."""
    tx_table = build_open_drain_tx_table(bit_cycles)
    rx_table = build_open_drain_rx_table(bit_cycles, ack=False)
    master, slave = make_pair(tx_table, rx_table)
    lanes = [master, slave]

    master.tx_fifo.append(byte)

    master_idle = tx_table.state_ids["IDLE"]
    slave_idle = rx_table.state_ids["IDLE"]
    cycles = 0
    limit = 40 * bit_cycles + 100
    while (
        len(slave.rx_fifo) < 1
        or master.state != master_idle
        or slave.state != slave_idle
    ):
        if cycles > limit:
            raise AssertionError(
                f"hang on no-ACK byte: master={master!r} slave={slave!r} "
                f"rx={len(slave.rx_fifo)} limit={limit}"
            )
        _step(lanes)
        cycles += 1

    return _result(
        bit_cycles, 0, [byte], slave, master, tx_table, rx_table,
        cycles, bus_level(lanes) == 1,
    )


def format_result(result, label="open-drain"):
    return "\n".join(
        [
            f"[{label}] B={result.bit_cycles} seed=0x{result.seed:08x} "
            f"bytes={result.n_bytes} gaps=0..{GAP_MAX}",
            f"  cycles: {result.cycles:,} lockstep "
            f"({2 * result.cycles:,} lane-cycles)",
            f"  master TX: {result.master_states_used}/"
            f"{result.master_states_defined} states used, "
            f"{result.master_entries}/512 SRAM entries",
            f"  slave RX: {result.slave_states_used}/"
            f"{result.slave_states_defined} states used, "
            f"{result.slave_entries}/512 SRAM entries",
            f"  errors: master={result.master_errors} "
            f"slave={result.slave_errors}; underflows: "
            f"master={result.master_underflows} "
            f"slave={result.slave_underflows}",
            f"  bytes received: {len(result.received)}/{result.n_bytes}; "
            f"bus high at idle: {result.bus_high_at_idle}; "
            f"floating inputs: {result.floating_inputs}",
        ]
    )


def test_open_drain_fuzz():
    result = run_open_drain()
    print()
    print(format_result(result))
    assert result.received == result.payload, "slave RX differs from payload"
    assert result.master_errors == 0, "master saw a missing ACK"
    assert result.master_err_flag is False
    assert result.slave_errors == 0
    assert result.master_underflows == 0
    assert result.slave_underflows == 0
    assert result.floating_inputs == 0
    assert result.bus_high_at_idle, "bus did not return high"
    assert result.master_states_used == result.master_states_defined, (
        "master did not visit every state"
    )
    assert result.slave_states_used == result.slave_states_defined, (
        "slave did not visit every state"
    )


def test_open_drain_no_ack():
    result = run_open_drain_no_ack()
    print()
    print(format_result(result, label="open-drain no-ACK"))
    assert result.master_err_flag is True, "missing ACK was not flagged"
    assert result.master_errors == 1
    assert result.received == [NO_ACK_BYTE], "slave did not receive the byte"
    assert result.slave_underflows == 0
    assert result.bus_high_at_idle
    assert result.master_states_used == result.master_states_defined, (
        "master did not visit every state"
    )
    assert result.slave_states_used == result.slave_states_defined, (
        "slave did not visit every state"
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description="Open-drain lane test")
    parser.add_argument("--bytes", type=int, default=N_BYTES)
    parser.add_argument("--seed", type=lambda text: int(text, 0), default=SEED)
    parser.add_argument("--bit-cycles", type=int, default=BIT_CYCLES)
    args = parser.parse_args(argv)

    good = run_open_drain(args.bytes, args.bit_cycles, args.seed)
    print(format_result(good))
    good_ok = (
        good.received == good.payload
        and good.master_errors == 0
        and good.master_err_flag is False
        and good.slave_errors == 0
        and good.bus_high_at_idle
    )

    bad = run_open_drain_no_ack(args.bit_cycles)
    print(format_result(bad, label="open-drain no-ACK"))
    bad_ok = (
        bad.master_err_flag is True
        and bad.master_errors == 1
        and bad.received == [NO_ACK_BYTE]
    )

    print(f"RESULT: {'PASS' if good_ok and bad_ok else 'FAIL'}")
    return 0 if good_ok and bad_ok else 1


if __name__ == "__main__":
    sys.exit(main())
