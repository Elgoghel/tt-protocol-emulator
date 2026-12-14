"""Slice 1: UART loopback fuzz for the Zero-Fetch Timed Mealy Lane.

Lane 0 runs the UART TX table, Lane 1 runs the UART RX table, wired pin to pin.
The harness keeps a one-cycle edge delay between the lanes, like real flops.

Two independent oracles run on every case:

1. The RX FIFO must equal the TX byte list, in order.
2. A wire-level 8N1 decoder, written apart from the RX table, must decode the
   same bytes from the TX pin and must see a high stop bit in every frame.

Run with pytest:
    python -m pytest sim/test_slice1_uart.py -v -s

Run as a script (same cases, no pytest):
    python sim/test_slice1_uart.py [--bytes N] [--seed N] [--rates 520 50 10]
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

from compiler.table_asm import (  # noqa: E402
    CompileError,
    Table,
    build_uart_rx_table,
    build_uart_tx_table,
)
from model.transducer_sim import Lane, pack_word, unpack_word  # noqa: E402

RATES = (520, 50, 10)
BASE_SEED = 0x5EED
ACCEPTANCE_BYTES = 1000  # minimum per rate; the CLI can run more, not less
GAP_MAX = 200  # random idle cycles between bytes


class UartWireChecker:
    """Independent 8N1 decoder for the TX pin. Shares no code with the RX table.

    Sample phase matches a standard receiver: 1.5 bit periods after the
    falling edge for data bit 0, then one period per bit, then the stop bit at
    the next period. Cycle numbers are the harness cycles. This decoder sees
    exactly the wire value the RX lane sees.
    """

    __slots__ = (
        "bit_cycles",
        "state",
        "next_at",
        "bit_index",
        "bits",
        "bytes",
        "frames",
        "framing_errors",
        "_prev",
    )

    def __init__(self, bit_cycles):
        self.bit_cycles = bit_cycles
        self.state = "IDLE"
        self.next_at = 0
        self.bit_index = 0
        self.bits = []
        self.bytes = []
        self.frames = 0
        self.framing_errors = 0
        self._prev = 1

    def observe(self, cycle, pin):
        pin = 1 if pin is None else (1 if pin else 0)
        fall = self._prev == 1 and pin == 0
        self._prev = pin

        if self.state == "IDLE":
            if fall:
                self.state = "DATA"
                self.bits = []
                self.bit_index = 0
                self.next_at = cycle + (3 * self.bit_cycles) // 2
        elif self.state == "DATA":
            if cycle == self.next_at:
                self.bits.append(pin)
                self.bit_index += 1
                self.next_at = cycle + self.bit_cycles
                if self.bit_index == 8:
                    self.state = "STOP"
        elif self.state == "STOP":
            if cycle == self.next_at:
                self.frames += 1
                if pin == 0:
                    self.framing_errors += 1
                else:
                    self.bytes.append(
                        sum(bit << i for i, bit in enumerate(self.bits))
                    )
                self.state = "IDLE"


@dataclass
class FuzzResult:
    bit_cycles: int
    seed: int
    n_bytes: int
    payload: list
    rx_fifo: list
    wire_bytes: list
    wire_frames: int
    cycles: int
    tx_states_used: int
    rx_states_used: int
    tx_states_defined: int
    rx_states_defined: int
    tx_entries: int
    rx_entries: int
    gap_max: int
    wire_framing_errors: int
    tx_underflows: int
    floating_inputs: int
    reserved: int

    @property
    def passed(self):
        return (
            self.rx_fifo == self.payload
            and self.wire_bytes == self.payload
            and self.wire_frames == self.n_bytes
            and self.wire_framing_errors == 0
            and self.tx_underflows == 0
            and self.floating_inputs == 0
            and self.reserved == 0
        )


def format_result(result):
    verdict = "PASS" if result.passed else "FAIL"
    return "\n".join(
        [
            f"[bit_cycles={result.bit_cycles}] seed=0x{result.seed:08x} "
            f"bytes={result.n_bytes} gaps=0..{result.gap_max}",
            f"  TX states used: {result.tx_states_used}/64 "
            f"(defined {result.tx_states_defined})",
            f"  RX states used: {result.rx_states_used}/64 "
            f"(defined {result.rx_states_defined})",
            f"  SRAM entries used: TX {result.tx_entries}/512, "
            f"RX {result.rx_entries}/512",
            f"  total cycles simulated: {result.cycles:,} lockstep "
            f"({2 * result.cycles:,} lane-cycles)",
            f"  bytes: RX FIFO {len(result.rx_fifo)}/{result.n_bytes}, "
            f"wire decoder {len(result.wire_bytes)}/{result.n_bytes}, "
            f"frames {result.wire_frames}",
            f"  framing errors (wire decoder only): "
            f"{result.wire_framing_errors}",
            f"  flags: tx_underflows={result.tx_underflows} "
            f"floating_inputs={result.floating_inputs} "
            f"reserved={result.reserved}",
            f"  result: {verdict}",
        ]
    )


def run_uart_fuzz(bit_cycles, n_bytes, seed, gap_max=GAP_MAX):
    """Wire TX lane to RX lane and fuzz random bytes with random idle gaps."""
    tx_table = build_uart_tx_table(bit_cycles)
    rx_table = build_uart_rx_table(bit_cycles)

    tx = Lane(
        tx_table.words,
        reset_state=tx_table.reset_state_id,
        idle_pin=1,
        error_states=tx_table.error_state_ids,
    )
    rx = Lane(
        rx_table.words,
        reset_state=rx_table.reset_state_id,
        idle_pin=1,
        error_states=rx_table.error_state_ids,
    )
    checker = UartWireChecker(bit_cycles)

    rng = random.Random(seed)
    payload = [rng.randrange(256) for _ in range(n_bytes)]
    gaps = [rng.randrange(0, gap_max + 1) for _ in range(n_bytes)]
    if n_bytes >= 3:
        payload[0] = 0x00
        payload[1] = 0xFF
        payload[-1] = 0xA5
        gaps[0] = 0
        gaps[1] = gap_max

    tx_idle = tx_table.state_ids["IDLE"]
    cycles = 0
    expected = sum(10 * bit_cycles + 8 + gap for gap in gaps)
    limit = expected + 20 * bit_cycles + 10000

    def step():
        nonlocal cycles
        # Snapshot both outputs first: each lane sees the other lane's value
        # from the previous clock edge, never the value driven this cycle.
        tx_in = tx.pin_level
        rx_in = rx.pin_level
        tx.step(rx_in)
        rx.step(tx_in)
        checker.observe(cycles, tx_in)
        cycles += 1

    for index, byte in enumerate(payload):
        tx.tx_fifo.append(byte)
        while len(rx.rx_fifo) < index + 1:
            if cycles > limit:
                raise AssertionError(
                    f"hang: RX byte #{index + 1} not received by cycle "
                    f"{limit} (RX FIFO has {len(rx.rx_fifo)}, TX state "
                    f"{tx.state}, RX state {rx.state})"
                )
            step()
        while tx.state != tx_idle or tx.tx_fifo:
            if cycles > limit:
                raise AssertionError(
                    f"hang: TX did not drain after byte #{index + 1} "
                    f"(state {tx.state}, FIFO {len(tx.tx_fifo)})"
                )
            step()
        for _ in range(gaps[index]):
            if cycles > limit:
                raise AssertionError(
                    f"hang: idle gap after byte #{index + 1} exceeded limit"
                )
            step()

    return FuzzResult(
        bit_cycles=bit_cycles,
        seed=seed,
        n_bytes=n_bytes,
        payload=payload,
        rx_fifo=list(rx.rx_fifo),
        wire_bytes=list(checker.bytes),
        wire_frames=checker.frames,
        cycles=cycles,
        tx_states_used=tx.used_states(),
        rx_states_used=rx.used_states(),
        tx_states_defined=len(tx_table.state_ids),
        rx_states_defined=len(rx_table.state_ids),
        tx_entries=tx_table.defined_entries,
        rx_entries=rx_table.defined_entries,
        gap_max=gap_max,
        wire_framing_errors=checker.framing_errors,
        tx_underflows=tx.tx_underflows + rx.tx_underflows,
        floating_inputs=tx.floating_inputs + rx.floating_inputs,
        reserved=tx.reserved_pin_cmds + rx.reserved_pin_cmds,
    )


# ---------------------------------------------------------------- unit tests
def test_word_pack_unpack_roundtrip():
    all_ones = pack_word(63, 7, 31, 4095, 7, 7)
    assert all_ones == 0xFFFFFFFF
    assert unpack_word(all_ones) == (63, 7, 31, 4095, 7, 7)

    word = pack_word(5, 3, 9, 0xABC, 4, 6)
    assert unpack_word(word) == (5, 3, 9, 0xABC, 4, 6)
    with pytest.raises(ValueError):
        pack_word(64)
    with pytest.raises(ValueError):
        pack_word(0, timer_reload=4096)


def test_compiler_rejects_duplicate_rule():
    table = Table("dup")
    table.add_rule("IDLE", "NONE", "IDLE", mask="PIN")
    with pytest.raises(CompileError):
        table.add_rule("IDLE", "NONE", "IDLE", pin_cmd="DRIVE_0", mask="PIN")


def test_compiler_requires_reset_entry():
    table = Table("no_reset")
    table.add_rule("IDLE", "PIN_FALL", "IDLE", mask="PIN")
    with pytest.raises(CompileError):
        table.compile()


def test_compiler_requires_none_hold_entry():
    table = Table("no_hold")
    table.add_rule("IDLE", "NONE", "WAIT", timer_reload=5, mask="TIMER")
    table.add_rule("WAIT", "TIMER_LAST_BIT", "IDLE", mask="PIN")
    with pytest.raises(CompileError):
        table.compile()


def test_timer_period_is_exactly_reload():
    table = Table("timer")
    table.add_rule("IDLE", "NONE", "WAIT", timer_reload=5, mask="TIMER")
    table.add_rule("WAIT", "NONE", "WAIT", mask="TIMER")
    table.add_rule("WAIT", "TIMER_LAST_BIT", "DONE", mask="NONE")
    table.add_rule("DONE", "NONE", "DONE", mask="NONE")
    table.compile()
    lane = Lane(table.words, reset_state=table.reset_state_id)

    for _ in range(5):
        lane.step(1)
    assert lane.state == table.state_ids["WAIT"], "expired early"
    lane.step(1)
    assert lane.state == table.state_ids["DONE"], "did not expire at +5 cycles"


def test_dtc_tap_is_logged():
    table = Table("tap")
    table.add_rule(
        "IDLE", "NONE", "IDLE", pin_cmd="DRIVE_0", dtc_tap=7, mask="AUX"
    )
    table.compile()
    lane = Lane(table.words, reset_state=table.reset_state_id, idle_pin=1)
    lane.step(1)
    assert lane.transitions == [(0, 7, 0)]
    lane.step(1)
    assert lane.transitions == [(0, 7, 0)], "HOLD must not log a transition"


def test_uart_tx_start_bit_width():
    bit_cycles = 10
    table = build_uart_tx_table(bit_cycles)
    lane = Lane(table.words, reset_state=table.reset_state_id, idle_pin=1)
    assert lane.pin_level == 1
    lane.tx_fifo.append(0xFF)  # data bits all 1, so the low run is the start bit
    for _ in range(4 * bit_cycles + 20):
        lane.step(1)
    assert len(lane.transitions) >= 2
    first = lane.transitions[0]
    second = lane.transitions[1]
    assert (first[0], first[2]) == (1, 0)
    assert (second[0], second[2]) == (1 + bit_cycles, 1)
    assert first[1] == 0 and second[1] == 0


def _frame_pins(bit_cycles, byte, stop=1):
    """One pin value per cycle for a synthetic 8N1 frame, LSB first."""
    pins = [1]
    pins.extend([0] * bit_cycles)
    for bit in range(8):
        pins.extend([(byte >> bit) & 1] * bit_cycles)
    pins.extend([stop] * bit_cycles)
    return pins


def test_wire_checker_decodes_valid_frame():
    checker = UartWireChecker(10)
    for cycle, pin in enumerate(_frame_pins(10, 0xA5)):
        checker.observe(cycle, pin)
    assert checker.frames == 1
    assert checker.framing_errors == 0
    assert checker.bytes == [0xA5]


def test_wire_checker_flags_bad_stop():
    checker = UartWireChecker(10)
    for cycle, pin in enumerate(_frame_pins(10, 0x5A, stop=0)):
        checker.observe(cycle, pin)
    assert checker.frames == 1
    assert checker.framing_errors == 1, "bad stop bit was not flagged"
    assert checker.bytes == [], "a bad frame must not be accepted"


def test_model_aux_events_and_mask():
    table = Table("aux")
    table.add_rule("IDLE", "NONE", "IDLE", mask="AUX")
    table.add_rule("IDLE", "GLITCH_OR_SKEW", "GL", mask="AUX")
    table.add_rule("GL", "NONE", "IDLE", mask="AUX")
    table.add_rule("IDLE", "EXT_SYNC", "EXT", mask="AUX")
    table.add_rule("EXT", "NONE", "IDLE", mask="AUX")
    table.compile()
    lane = Lane(table.words, reset_state=table.reset_state_id)
    lane.step(1)  # reset entry enables the aux class
    lane.inject_glitch()
    lane.step(1)
    assert lane.state == table.state_ids["GL"]
    lane.step(1)
    assert lane.state == table.state_ids["IDLE"]
    lane.inject_ext_sync()
    lane.step(1)
    assert lane.state == table.state_ids["EXT"]


def test_model_pin_toggle_and_hiz():
    toggle = Table("toggle")
    toggle.add_rule("IDLE", "NONE", "IDLE", pin_cmd="TOGGLE", mask="AUX")
    toggle.compile()
    lane = Lane(toggle.words, idle_pin=1)
    lane.step(1)
    assert lane.pin_level == 0
    lane.step(1)
    assert lane.pin_level == 1

    hiz = Table("hiz")
    hiz.add_rule("IDLE", "NONE", "IDLE", pin_cmd="HI_Z", mask="AUX")
    hiz.compile()
    lane = Lane(hiz.words, idle_pin=1)
    lane.step(1)
    assert lane.pin_level is None
    lane.step(None)  # a peer models high-Z as pull-up 1
    assert lane.floating_inputs == 1


def test_model_load_and_dec_counter():
    table = Table("counter")
    table.add_rule("IDLE", "NONE", "S1", op="LOAD_CNT_8", mask="AUX")
    table.add_rule("S1", "NONE", "S2", op="DEC_CNT", mask="AUX")
    table.add_rule("S2", "NONE", "S2", mask="AUX")
    table.compile()
    lane = Lane(table.words, reset_state=table.reset_state_id)
    lane.step(1)
    assert lane.bit_cnt == 8
    lane.step(1)
    assert lane.bit_cnt == 7


def test_model_error_state_entries_are_counted():
    table = Table("error_state")
    table.mark_error_state("BAD")
    table.add_rule("IDLE", "NONE", "IDLE", mask="PIN")
    table.add_rule("IDLE", "PIN_FALL", "BAD", mask="PIN")
    table.add_rule("BAD", "NONE", "BAD", mask="NONE")
    table.compile()
    lane = Lane(
        table.words,
        reset_state=table.reset_state_id,
        error_states=table.error_state_ids,
    )
    lane.step(1)
    assert lane.framing_errors == 0
    lane.step(0)
    assert lane.state == table.state_ids["BAD"]
    assert lane.framing_errors == 1


# ---------------------------------------------------------------- fuzz cases
@pytest.mark.parametrize("bit_cycles", RATES)
def test_uart_fuzz_roundtrip(bit_cycles):
    result = run_uart_fuzz(bit_cycles, ACCEPTANCE_BYTES, BASE_SEED + bit_cycles)
    print()
    print(format_result(result))
    assert result.rx_fifo == result.payload, "RX FIFO differs from TX payload"
    assert result.wire_bytes == result.payload, "wire decoder differs from TX"
    assert result.wire_frames == result.n_bytes, "wire frame count mismatch"
    assert result.wire_framing_errors == 0, "wire decoder saw a bad stop bit"
    assert result.tx_underflows == 0, "TX FIFO underflow"
    assert result.reserved == 0, "reserved pin command executed"
    assert result.floating_inputs == 0, "high-Z input on a wired pin"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Slice 1 UART loopback fuzz")
    parser.add_argument("--bytes", type=int, default=ACCEPTANCE_BYTES)
    parser.add_argument("--seed", type=lambda text: int(text, 0), default=BASE_SEED)
    parser.add_argument("--rates", type=int, nargs="+", default=list(RATES))
    args = parser.parse_args(argv)

    failed = 0
    total_bytes = 0
    total_cycles = 0
    for bit_cycles in args.rates:
        result = run_uart_fuzz(bit_cycles, args.bytes, args.seed + bit_cycles)
        print(format_result(result))
        print()
        if result.passed:
            total_bytes += result.n_bytes
            total_cycles += result.cycles
        else:
            failed += 1

    print(
        f"TOTAL: {len(args.rates) - failed}/{len(args.rates)} cases passed, "
        f"{total_bytes} bytes, {total_cycles:,} lockstep cycles "
        f"({2 * total_cycles:,} lane-cycles)"
    )
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
