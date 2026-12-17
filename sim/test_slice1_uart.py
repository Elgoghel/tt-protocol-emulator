"""Slice 1.5: UART loopback fuzz for the v3.1 Zero-Fetch Timed Mealy Lane.

Lane 0 runs the UART TX table, Lane 1 runs the UART RX table, wired pin to pin.
The harness keeps a one-cycle edge delay between the lanes, like real flops.

Oracles on every case:

1. The RX FIFO must equal the TX byte list, in order.
2. A wire-level 8N1 decoder, written apart from the RX table, must decode the
   same bytes from the TX pin and must see a high stop bit in every frame.
3. A negative fuzz forces the wire low at the RX stop sample. The RX table
   must set err_flag, count the error, and drop the bad byte; the wire decoder
   must flag the same frame.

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
from model.transducer_sim import (  # noqa: E402
    EVENTS,
    Lane,
    M_AUX,
    M_PIN,
    pack_word,
    unpack_word,
)

RATES = (520, 50, 10)
BASE_SEED = 0x5EED
ACCEPTANCE_BYTES = 1000  # per rate; the CLI can run more, not less
GAP_MAX = 200  # random idle cycles between bytes
FAULT_CORRUPT_EVERY = 5


class UartWireChecker:
    """Independent 8N1 decoder for the TX pin. Shares no code with the RX table.

    Sample phase: 1.5 bit periods after the falling edge for data bit 0, then
    one period per bit, then the stop bit at the next period. Cycle numbers are
    harness cycles. This decoder sees exactly the wire value the RX lane sees.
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


def _uart_lanes(tx_table, rx_table):
    tx = Lane(
        tx_table.words,
        cfg_init_state=tx_table.state_ids["IDLE"],
        cfg_init_mask=M_AUX,
        cfg_frame_bits=8,
        cfg_shift_msb_first=False,
        idle_pin=1,
    )
    rx = Lane(
        rx_table.words,
        cfg_init_state=rx_table.state_ids["IDLE"],
        cfg_init_mask=M_PIN,
        cfg_frame_bits=8,
        cfg_shift_msb_first=False,
        idle_pin=1,
    )
    return tx, rx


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
    error_count: int
    err_flag: bool
    tx_underflows: int
    floating_inputs: int

    @property
    def passed(self):
        return (
            self.rx_fifo == self.payload
            and self.wire_bytes == self.payload
            and self.wire_frames == self.n_bytes
            and self.wire_framing_errors == 0
            and self.error_count == 0
            and not self.err_flag
            and self.tx_underflows == 0
            and self.floating_inputs == 0
        )


def format_result(result):
    verdict = "PASS" if result.passed else "FAIL"
    return "\n".join(
        [
            f"[bit_cycles={result.bit_cycles}] seed=0x{result.seed:08x} "
            f"bytes={result.n_bytes} gaps=0..{result.gap_max}",
            f"  TX states used: {result.tx_states_used}/32 "
            f"(defined {result.tx_states_defined})",
            f"  RX states used: {result.rx_states_used}/32 "
            f"(defined {result.rx_states_defined})",
            f"  SRAM entries used: TX {result.tx_entries}/512, "
            f"RX {result.rx_entries}/512",
            f"  total cycles simulated: {result.cycles:,} lockstep "
            f"({2 * result.cycles:,} lane-cycles)",
            f"  bytes: RX FIFO {len(result.rx_fifo)}/{result.n_bytes}, "
            f"wire decoder {len(result.wire_bytes)}/{result.n_bytes}, "
            f"frames {result.wire_frames}",
            f"  wire framing errors: {result.wire_framing_errors}",
            f"  lane errors: {result.error_count} (err_flag={result.err_flag})",
            f"  flags: tx_underflows={result.tx_underflows} "
            f"floating_inputs={result.floating_inputs}",
            f"  result: {verdict}",
        ]
    )


def run_uart_fuzz(bit_cycles, n_bytes, seed, gap_max=GAP_MAX):
    """Wire the TX lane to the RX lane and fuzz bytes with random gaps."""
    tx_table = build_uart_tx_table(bit_cycles)
    rx_table = build_uart_rx_table(bit_cycles)
    tx, rx = _uart_lanes(tx_table, rx_table)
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
    expected = sum(10 * bit_cycles + 10 + gap for gap in gaps)
    limit = expected + 20 * bit_cycles + 10000

    def step():
        nonlocal cycles
        # Snapshot first: each lane sees the peer value from the last edge.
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
                    f"{limit} (RX FIFO {len(rx.rx_fifo)}, TX state {tx.state}, "
                    f"RX state {rx.state})"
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
        error_count=rx.error_count,
        err_flag=rx.err_flag,
        tx_underflows=tx.tx_underflows + rx.tx_underflows,
        floating_inputs=tx.floating_inputs + rx.floating_inputs,
    )


@dataclass
class StopFaultResult:
    bit_cycles: int
    n_bytes: int
    corrupt_every: int
    faults: int
    expected: list
    rx_fifo: list
    error_count: int
    err_flag: bool
    wire_bytes: list
    wire_frames: int
    wire_framing_errors: int
    cycles: int

    @property
    def passed(self):
        return (
            self.rx_fifo == self.expected
            and self.error_count == self.faults
            and self.err_flag
            and self.wire_bytes == self.expected
            and self.wire_frames == self.n_bytes
            and self.wire_framing_errors == self.faults
        )


def format_stop_fault(result):
    verdict = "PASS" if result.passed else "FAIL"
    return "\n".join(
        [
            f"[stop-fault bit_cycles={result.bit_cycles}] "
            f"bytes={result.n_bytes} corrupt_every={result.corrupt_every} "
            f"faults={result.faults}",
            f"  RX bytes: {len(result.rx_fifo)}/"
            f"{len(result.expected)} good; errors={result.error_count}; "
            f"err_flag={result.err_flag}",
            f"  wire: frames={result.wire_frames}, "
            f"bytes={len(result.wire_bytes)}, "
            f"framing_errors={result.wire_framing_errors}",
            f"  cycles: {result.cycles:,} lockstep "
            f"({2 * result.cycles:,} lane-cycles)",
            f"  result: {verdict}",
        ]
    )


def run_uart_stop_fault(
    bit_cycles, n_bytes, corrupt_every=FAULT_CORRUPT_EVERY, seed=BASE_SEED
):
    """Force the wire low at the RX stop sample and prove the RX catches it.

    A push at absolute cycle C makes the TX load at edge C and drive the start
    bit at edge C+1. The RX sees the fall at C+2 and samples the stop at
    C+2+9.5*B. The fault is a one-cycle wired-AND low at that sample only.
    """
    tx_table = build_uart_tx_table(bit_cycles)
    rx_table = build_uart_rx_table(bit_cycles)
    tx, rx = _uart_lanes(tx_table, rx_table)
    checker = UartWireChecker(bit_cycles)

    rng = random.Random(seed ^ (bit_cycles << 8))
    payload = [rng.randrange(256) for _ in range(n_bytes)]
    if n_bytes >= 3:
        payload[0] = 0x00
        payload[1] = 0xFF
        payload[-1] = 0xA5

    tx_idle = tx_table.state_ids["IDLE"]
    rx_data = rx_table.state_ids["DATA"]
    faults = 0
    expected = []
    fault_at = set()
    cycles = 0
    limit = n_bytes * (10 * bit_cycles + 20) + 1000

    def step():
        nonlocal cycles
        tx_in = tx.pin_level
        wire = 0 if cycles in fault_at else tx_in
        rx_in = rx.pin_level
        tx.step(rx_in)
        rx.step(wire)
        checker.observe(cycles, wire)
        cycles += 1

    for index, byte in enumerate(payload):
        tx.tx_fifo.append(byte)
        if index % corrupt_every == 0:
            stop_cycle = cycles + 2 + (19 * bit_cycles) // 2
            fault_at.add(stop_cycle)
            faults += 1
        else:
            expected.append(byte)

        while tx.state != tx_idle or tx.tx_fifo:
            if cycles > limit:
                raise AssertionError(
                    f"hang: fault frame #{index + 1} exceeded cycle {limit}"
                )
            if cycles in fault_at:
                assert rx.state == rx_data, (
                    f"fault cycle {cycles} is not the RX stop deadline: "
                    f"state {rx.state}"
                )
                assert rx.bit_cnt == 0, (
                    f"fault cycle {cycles} has bit_cnt {rx.bit_cnt}, not 0"
                )
            step()
        for _ in range(2):
            step()

    return StopFaultResult(
        bit_cycles=bit_cycles,
        n_bytes=n_bytes,
        corrupt_every=corrupt_every,
        faults=faults,
        expected=expected,
        rx_fifo=list(rx.rx_fifo),
        error_count=rx.error_count,
        err_flag=rx.err_flag,
        wire_bytes=list(checker.bytes),
        wire_frames=checker.frames,
        wire_framing_errors=checker.framing_errors,
        cycles=cycles,
    )


# ---------------------------------------------------------------- unit tests
def test_word_pack_unpack_roundtrip():
    all_ones = pack_word(31, True, 7, 31, 4095, 7, 7)
    assert all_ones == 0xFFFFFFFF
    assert unpack_word(all_ones) == (31, 1, 7, 31, 4095, 7, 7)

    word = pack_word(5, True, 3, 9, 0xABC, 4, 6)
    assert unpack_word(word) == (5, 1, 3, 9, 0xABC, 4, 6)
    with pytest.raises(ValueError):
        pack_word(32)
    with pytest.raises(ValueError):
        pack_word(0, timer_reload=4096)


def test_compiler_expands_pin_wildcard():
    table = Table("wild")
    table.add_rule(
        "IDLE", "EXT_SYNC", "IDLE", pin_in=None, pin_cmd="DRIVE_0", mask="AUX"
    )
    table.compile()
    assert table.defined_entries == 2
    sid = table.state_ids["IDLE"]
    event = EVENTS["EXT_SYNC"]
    word0 = table.words[(sid << 4) | (0 << 3) | event]
    word1 = table.words[(sid << 4) | (1 << 3) | event]
    assert word0 != 0 and word0 == word1


def test_compiler_rejects_wildcard_overlap():
    table = Table("overlap")
    table.add_rule("IDLE", "EXT_SYNC", "IDLE", pin_in=None, mask="AUX")
    with pytest.raises(CompileError):
        table.add_rule(
            "IDLE", "EXT_SYNC", "IDLE", pin_in=0, pin_cmd="DRIVE_0", mask="AUX"
        )
        table.compile()


def test_compiler_rejects_duplicate_rule():
    table = Table("dup")
    table.add_rule("IDLE", "EXT_SYNC", "IDLE", pin_in=1, mask="AUX")
    with pytest.raises(CompileError):
        table.add_rule("IDLE", "EXT_SYNC", "IDLE", pin_in=1, mask="AUX")
        table.compile()


def test_timer_period_is_exactly_reload():
    table = Table("timer")
    table.add_rule("IDLE", "EXT_SYNC", "WAIT", timer_reload=5, mask="TIMER")
    table.add_rule("WAIT", "TIMER_LAST_BIT", "DONE", mask="NONE")
    table.compile()
    lane = Lane(
        table.words,
        cfg_init_state=table.state_ids["IDLE"],
        cfg_init_mask=M_AUX,
    )
    lane.inject_ext_sync()
    lane.step(1)  # cycle 0: enter WAIT with timer 5
    assert lane.state == table.state_ids["WAIT"]

    for _ in range(4):
        lane.step(1)  # cycles 1..4: timer 1, still WAIT
    assert lane.state == table.state_ids["WAIT"], "expired early"
    lane.step(1)  # cycle 5: timer reaches 0
    assert lane.state == table.state_ids["DONE"], "did not expire at +5 cycles"


def test_none_event_holds_state_pin_mask():
    table = Table("hold")
    table.add_rule("IDLE", "EXT_SYNC", "IDLE", pin_cmd="DRIVE_0", mask="AUX")
    table.compile()
    lane = Lane(
        table.words,
        cfg_init_state=table.state_ids["IDLE"],
        cfg_init_mask=0,
        idle_pin=1,
    )
    lane.timer = 5
    lane.pin_level = 0  # different from idle_pin on purpose
    lane.step(1)
    assert lane.state == table.state_ids["IDLE"]
    assert lane.pin_level == 0, "NONE must hold the pin"
    assert lane.mask == 0, "NONE must hold the mask"
    assert lane.timer == 4, "timer must still decrement during NONE"
    assert lane.transitions == []


def test_zero_idle_pin_has_no_false_fall():
    table = Table("reset_level")
    table.add_rule("IDLE", "PIN_RISE", "IDLE", pin_in=1, mask="PIN")
    table.add_rule("IDLE", "PIN_FALL", "FALL", pin_in=0, mask="PIN")
    table.compile()
    lane = Lane(
        table.words,
        cfg_init_state=table.state_ids["IDLE"],
        cfg_init_mask=M_PIN,
        idle_pin=0,
    )
    lane.step(0)  # reset level is 0: no edge
    assert lane.state == table.state_ids["IDLE"], "false PIN_FALL at reset"
    lane.step(1)  # real rise: IDLE holds and keeps mask PIN
    assert lane.state == table.state_ids["IDLE"]
    assert lane.mask == M_PIN
    lane.step(0)  # real fall
    assert lane.state == table.state_ids["FALL"]


def test_dtc_tap_is_logged():
    table = Table("tap")
    table.add_rule(
        "IDLE",
        "EXT_SYNC",
        "IDLE",
        pin_cmd="DRIVE_0",
        dtc_tap=7,
        mask="AUX",
    )
    table.compile()
    lane = Lane(
        table.words,
        cfg_init_state=table.state_ids["IDLE"],
        cfg_init_mask=M_AUX,
        idle_pin=1,
    )
    lane.inject_ext_sync()
    lane.step(1)
    assert lane.transitions == [(0, 7, 0)]
    lane.step(1)  # NONE: HOLD, no new transition
    assert lane.transitions == [(0, 7, 0)]


def test_uart_tx_start_bit_width():
    bit_cycles = 10
    table = build_uart_tx_table(bit_cycles)
    lane = Lane(
        table.words,
        cfg_init_state=table.state_ids["IDLE"],
        cfg_init_mask=M_AUX,
        cfg_frame_bits=8,
        cfg_shift_msb_first=False,
        idle_pin=1,
    )
    assert lane.pin_level == 1
    lane.tx_fifo.append(0xFF)  # data bits all 1; the low run is the start bit
    for _ in range(4 * bit_cycles + 20):
        lane.step(1)
    assert len(lane.transitions) >= 2
    first = lane.transitions[0]
    second = lane.transitions[1]
    assert (first[0], first[2]) == (1, 0), f"first transition {first}"
    assert (second[0], second[2]) == (1 + bit_cycles, 1), f"second {second}"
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


def test_err_flag_is_sticky_and_counted():
    table = Table("err")
    table.add_rule("IDLE", "EXT_SYNC", "IDLE", err_flag=True, mask="AUX")
    table.compile()
    lane = Lane(
        table.words,
        cfg_init_state=table.state_ids["IDLE"],
        cfg_init_mask=M_AUX,
    )
    lane.inject_ext_sync()
    lane.step(1)
    assert lane.error_count == 1
    assert lane.err_flag is True
    lane.step(1)  # NONE: no new word, no new count
    assert lane.error_count == 1
    lane.inject_ext_sync()
    lane.step(1)
    assert lane.error_count == 2


def test_crc_step_ccitt_false_known_vector():
    table = Table("crc")
    table.add_rule("IDLE", "EXT_SYNC", "IDLE", op="CRC_STEP", mask="AUX")
    table.compile()
    lane = Lane(
        table.words,
        cfg_init_state=table.state_ids["IDLE"],
        cfg_init_mask=M_AUX,
    )
    assert lane.crc == 0xFFFF
    for byte in b"123456789":
        for shift in range(7, -1, -1):
            lane.pin_level = (byte >> shift) & 1
            lane.inject_ext_sync()
            lane.step(lane.pin_level)
    assert lane.crc == 0x29B1, f"CRC-16/CCITT-FALSE: {lane.crc:#06x}"


def test_model_aux_events():
    table = Table("aux")
    table.add_rule("IDLE", "GLITCH_OR_SKEW", "GL", mask="AUX")
    table.add_rule("IDLE", "EXT_SYNC", "EXT", mask="AUX")
    table.compile()

    lane = Lane(
        table.words,
        cfg_init_state=table.state_ids["IDLE"],
        cfg_init_mask=M_AUX,
    )
    lane.step(1)  # no event: hardware hold
    assert lane.state == table.state_ids["IDLE"]
    lane.inject_glitch()
    lane.step(1)
    assert lane.state == table.state_ids["GL"]

    lane2 = Lane(
        table.words,
        cfg_init_state=table.state_ids["IDLE"],
        cfg_init_mask=M_AUX,
    )
    lane2.inject_ext_sync()
    lane2.step(1)
    assert lane2.state == table.state_ids["EXT"]


def test_model_toggle_and_hiz():
    toggle = Table("toggle")
    toggle.add_rule(
        "IDLE", "EXT_SYNC", "IDLE", pin_cmd="TOGGLE", mask="AUX"
    )
    toggle.compile()
    lane = Lane(
        toggle.words,
        cfg_init_state=toggle.state_ids["IDLE"],
        cfg_init_mask=M_AUX,
        idle_pin=1,
    )
    lane.inject_ext_sync()
    lane.step(1)
    assert lane.pin_level == 0
    lane.inject_ext_sync()
    lane.step(1)
    assert lane.pin_level == 1

    hiz = Table("hiz")
    hiz.add_rule("IDLE", "EXT_SYNC", "IDLE", pin_cmd="HI_Z", mask="AUX")
    hiz.compile()
    lane = Lane(
        hiz.words,
        cfg_init_state=hiz.state_ids["IDLE"],
        cfg_init_mask=M_AUX,
        idle_pin=1,
    )
    lane.inject_ext_sync()
    lane.step(1)
    assert lane.pin_level is None
    lane.step(None)  # peer pull-up is modelled as 1 and counted
    assert lane.floating_inputs == 1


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
    assert result.error_count == 0, "RX lane flagged an error on a good frame"
    assert not result.err_flag, "RX err_flag set on a good frame"
    assert result.tx_underflows == 0, "TX FIFO underflow"
    assert result.floating_inputs == 0, "high-Z input on a wired pin"
    assert result.tx_states_used == result.tx_states_defined, (
        "TX did not visit every state"
    )
    assert result.rx_states_used == result.rx_states_defined, (
        "RX did not visit every state"
    )


@pytest.mark.parametrize("bit_cycles,n_bytes", [(10, 300), (50, 150)])
def test_uart_stop_fault_detected(bit_cycles, n_bytes):
    result = run_uart_stop_fault(bit_cycles, n_bytes)
    print()
    print(format_stop_fault(result))
    assert result.rx_fifo == result.expected, "bad stop byte entered the RX FIFO"
    assert result.error_count == result.faults, "not every bad stop was counted"
    assert result.err_flag, "err_flag did not stick"
    assert result.wire_bytes == result.expected, "wire decoder kept a bad frame"
    assert result.wire_frames == result.n_bytes, "wire frame count mismatch"
    assert result.wire_framing_errors == result.faults, "wire decoder missed a bad stop"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Slice 1.5 UART loopback fuzz")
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

    for bit_cycles, n_bytes in ((10, 300), (50, 150)):
        fault = run_uart_stop_fault(bit_cycles, n_bytes, seed=args.seed)
        print(format_stop_fault(fault))
        print()
        if not fault.passed:
            failed += 1

    print(
        f"TOTAL: {len(args.rates) + 2 - failed}/"
        f"{len(args.rates) + 2} cases passed, {total_bytes} good bytes, "
        f"{total_cycles:,} main-fuzz lockstep cycles "
        f"({2 * total_cycles:,} lane-cycles)"
    )
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
