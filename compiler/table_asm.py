"""DSL/assembler for Zero-Fetch Timed Mealy Lane SRAM tables, v3.1.

Address: ``(state << 4) | (pin_in << 3) | event``.
32 states x 2 pin levels x 8 events = 512 words of 32 bits.
Word packing and all op/event/pin codes come from
:mod:`model.transducer_sim`, so the assembler and the simulator cannot drift.

Rules are keyed by ``(state, pin_in, event)``. ``pin_in=None`` is a wildcard
and expands to both pin levels. A duplicate or a wildcard overlap is rejected,
so every SRAM entry has exactly one source rule.

There is no mandatory ``(state, NONE)`` rule: hardware NONE holds state, pin
and mask without reading the SRAM (model A9). Tables therefore describe only
event-driven actions.

State IDs are assigned first-seen, 0..31. Names are debug labels.

Builders
--------
- ``build_uart_tx_table``: 8N1 UART transmit, LSB first.
- ``build_uart_rx_table``: 8N1 UART receive with a hardware stop-bit check
  (``pin_in`` is in the SRAM address).
- ``build_spi_mode0_table``: SPI Mode 0, MSB first, full duplex, EXT_SYNC
  frame start. The 8 sample phases and 7 drive phases are unrolled because a
  full-duplex bit needs both SHIFT_IN_DEC and SHIFT_OUT_DEC, and both decrement
  bit_cnt; a per-bit counter would double-count.
- ``build_open_drain_tx_table``: LSB-first open-drain byte with a start pulse
  and an ACK window that branches on ``pin_in``.
- ``build_open_drain_rx_table``: open-drain receive, optional ACK pull-low.
"""

from __future__ import annotations

from dataclasses import dataclass

from model.transducer_sim import (
    DATAPATH_OPS,
    EVENTS,
    EVENT_MASKS,
    EVENT_NAMES_BY_CODE,
    PIN_CMDS,
    STATE_COUNT,
    TIMER_MAX,
    pack_word,
)

SRAM_DEPTH = 512


class CompileError(ValueError):
    """A rule or table cannot be assembled."""


@dataclass(frozen=True)
class Rule:
    index: int
    state: int
    pin_in: int
    event: int
    next_state: int
    err_flag: bool
    pin_cmd: int
    dtc_tap: int
    timer_reload: int
    datapath_op: int
    event_mask: int


def _lookup(table, value, what):
    if isinstance(value, bool):
        raise CompileError(f"{what} must be a name or an integer, not bool")
    if isinstance(value, int):
        if not 0 <= value <= 7:
            raise CompileError(f"{what} code out of range 0..7: {value}")
        return value
    if not isinstance(value, str):
        raise CompileError(f"{what} must be a name or an integer: {value!r}")
    key = value.strip().upper()
    if key not in table:
        raise CompileError(f"unknown {what} {value!r}; known: {', '.join(table)}")
    return table[key]


def _pin_levels(value):
    if value is None:
        return (0, 1)
    if isinstance(value, bool) or not isinstance(value, int) or value not in (0, 1):
        raise CompileError(f"pin_in must be None, 0 or 1: {value!r}")
    return (value,)


def _mask(value):
    if value is None:
        return 0
    if isinstance(value, bool):
        raise CompileError("event mask must not be bool")
    if isinstance(value, int):
        if not 0 <= value <= 7:
            raise CompileError(f"event mask out of range 0..7: {value}")
        return value
    if isinstance(value, str):
        parts = value.replace("+", "|").replace(",", "|").split("|")
        total = 0
        for part in parts:
            name = part.strip().upper()
            if not name:
                continue
            if name not in EVENT_MASKS:
                raise CompileError(
                    f"unknown event mask {part!r}; known: {', '.join(EVENT_MASKS)}"
                )
            total |= EVENT_MASKS[name]
        return total
    try:
        total = 0
        for part in value:
            total |= _mask(part)
        return total
    except TypeError:
        raise CompileError(f"event mask must be int, str or iterable: {value!r}")


class Table:
    """Collect rules, then compile them into 512 SRAM words."""

    def __init__(self, name):
        self.name = name
        self.state_ids = {}
        self.state_names = {}
        self.words = None
        self.defined_entries = 0
        self._rules = []
        self._by_key = {}

    # ------------------------------------------------------------ states
    def _sid(self, value):
        if isinstance(value, bool):
            raise CompileError("state must be a name or integer, not bool")
        if isinstance(value, int):
            if not 0 <= value < STATE_COUNT:
                raise CompileError(
                    f"state id out of range 0..{STATE_COUNT - 1}: {value}"
                )
            if value not in self.state_names:
                self.state_names[value] = str(value)
                self.state_ids[str(value)] = value
            return value
        if not isinstance(value, str) or not value.strip():
            raise CompileError(f"invalid state name: {value!r}")
        name = value.strip()
        if name in self.state_ids:
            return self.state_ids[name]
        free = next((i for i in range(STATE_COUNT) if i not in self.state_names), None)
        if free is None:
            raise CompileError(f"{self.name}: all {STATE_COUNT} states are used")
        self.state_ids[name] = free
        self.state_names[free] = name
        return free

    # ------------------------------------------------------------ rules
    def add_rule(
        self,
        state,
        event,
        next_state,
        pin_in=None,
        err_flag=False,
        pin_cmd="HOLD",
        dtc_tap=0,
        timer_reload=0,
        op="NOP",
        mask=0,
    ):
        sid = self._sid(state)
        eid = _lookup(EVENTS, event, "event")
        levels = _pin_levels(pin_in)

        # Check every expanded key before adding any of them, so a rejected
        # wildcard leaves the table unchanged.
        for level in levels:
            key = (sid, level, eid)
            if key in self._by_key:
                prev = self._by_key[key]
                raise CompileError(
                    f"{self.name}: duplicate rule for "
                    f"({self.state_names[sid]}, pin={level}, "
                    f"{EVENT_NAMES_BY_CODE[eid]}): "
                    f"rule #{prev.index} and rule #{len(self._rules)}"
                )

        nid = self._sid(next_state)
        pin_code = _lookup(PIN_CMDS, pin_cmd, "pin command")
        try:
            tap = int(dtc_tap)
            reload = int(timer_reload)
        except (TypeError, ValueError) as exc:
            raise CompileError(
                f"{self.name}: dtc_tap and timer_reload must be integers"
            ) from exc
        if not 0 <= tap <= 31:
            raise CompileError(f"{self.name}: dtc_tap out of range 0..31: {dtc_tap}")
        if not 0 <= reload <= TIMER_MAX:
            raise CompileError(
                f"{self.name}: timer_reload out of range 0..{TIMER_MAX}: "
                f"{timer_reload}"
            )
        opid = _lookup(DATAPATH_OPS, op, "datapath op")
        mmask = _mask(mask)
        flag = bool(err_flag)

        for level in levels:
            rule = Rule(
                index=len(self._rules),
                state=sid,
                pin_in=level,
                event=eid,
                next_state=nid,
                err_flag=flag,
                pin_cmd=pin_code,
                dtc_tap=tap,
                timer_reload=reload,
                datapath_op=opid,
                event_mask=mmask,
            )
            self._by_key[(sid, level, eid)] = rule
            self._rules.append(rule)
        return self

    # ------------------------------------------------------------ compile
    def entries(self, start=0):
        """Encode registered rules for both sparse downloads and full images."""
        for rule in self._rules[start:]:
            yield (rule.state << 4) | (rule.pin_in << 3) | rule.event, pack_word(
                next_state=rule.next_state,
                err_flag=rule.err_flag,
                pin_cmd=rule.pin_cmd,
                dtc_tap=rule.dtc_tap,
                timer_reload=rule.timer_reload,
                datapath_op=rule.datapath_op,
                event_mask=rule.event_mask,
            )

    def compile(self):
        words = [0] * SRAM_DEPTH
        for addr, word in self.entries():
            words[addr] = word
        self.words = words
        self.defined_entries = len(self._rules)
        return self


# ---------------------------------------------------------------- builders
def _check_bit_cycles(bit_cycles, minimum, maximum):
    if isinstance(bit_cycles, bool) or not isinstance(bit_cycles, int):
        raise CompileError(f"bit_cycles must be an int: {bit_cycles!r}")
    if not minimum <= bit_cycles <= maximum:
        raise CompileError(f"bit_cycles out of range {minimum}..{maximum}: {bit_cycles}")


def build_uart_tx_table(bit_cycles):
    """8N1 UART transmitter, LSB first: start 0, 8 data, stop 1.

    States: IDLE, LOAD, START, DATA, STOP. The extra LOAD cycle separates
    POP_TX_LOAD from LOAD_CNT so each word carries one datapath op.
    """
    _check_bit_cycles(bit_cycles, 2, TIMER_MAX)
    table = Table("uart_tx")
    table.add_rule(
        "IDLE", "FIFO_TX_READY", "LOAD", op="POP_TX_LOAD", mask="TIMER"
    )
    table.add_rule(
        "LOAD", "TIMER_LAST_BIT", "START",
        pin_cmd="DRIVE_0", op="LOAD_CNT", timer_reload=bit_cycles,
        mask="TIMER",
    )
    table.add_rule(
        "START", "TIMER_EXPIRED", "DATA",
        pin_cmd="DRIVE_TX_BIT", op="SHIFT_OUT_DEC", timer_reload=bit_cycles,
        mask="TIMER",
    )
    table.add_rule(
        "DATA", "TIMER_EXPIRED", "DATA",
        pin_cmd="DRIVE_TX_BIT", op="SHIFT_OUT_DEC", timer_reload=bit_cycles,
        mask="TIMER",
    )
    table.add_rule(
        "DATA", "TIMER_LAST_BIT", "STOP",
        pin_cmd="DRIVE_1", timer_reload=bit_cycles, mask="TIMER",
    )
    table.add_rule(
        "STOP", "TIMER_LAST_BIT", "IDLE", pin_cmd="HOLD", mask="AUX"
    )
    return table.compile()


def build_uart_rx_table(bit_cycles):
    """8N1 UART receiver, LSB first, with a hardware stop-bit check.

    IDLE waits for the falling edge, WAIT samples bit 0 at 1.5 bit periods,
    DATA samples bits 1..7 one period apart. At the stop centre bit_cnt is 0,
    so TIMER_LAST_BIT fires: pin_in=1 pushes the frame with SHIFT_IN_PUSH and
    pin_in=0 sets err_flag and drops the frame. The 8 data bits live under the
    stop bit, and the guarded push excludes it. A rise at IDLE after a bad
    stop holds IDLE and keeps the PIN mask.
    """
    _check_bit_cycles(bit_cycles, 4, 2730)
    first_sample = (3 * bit_cycles) // 2
    table = Table("uart_rx")
    table.add_rule(
        "IDLE", "PIN_FALL", "WAIT", pin_in=0,
        op="LOAD_CNT", timer_reload=first_sample, mask="TIMER",
    )
    # A rise at IDLE is normal after a bad stop / ACK release. Hold IDLE and
    # keep mask PIN; a default word would freeze the lane with mask 0.
    table.add_rule(
        "IDLE", "PIN_RISE", "IDLE", pin_in=1, pin_cmd="HOLD", mask="PIN"
    )
    table.add_rule(
        "WAIT", "TIMER_EXPIRED", "DATA",
        op="SHIFT_IN_DEC", timer_reload=bit_cycles, mask="TIMER",
    )
    table.add_rule(
        "DATA", "TIMER_EXPIRED", "DATA",
        op="SHIFT_IN_DEC", timer_reload=bit_cycles, mask="TIMER",
    )
    table.add_rule(
        "DATA", "TIMER_LAST_BIT", "IDLE", pin_in=1,
        op="SHIFT_IN_PUSH", mask="PIN",
    )
    table.add_rule(
        "DATA", "TIMER_LAST_BIT", "IDLE", pin_in=0,
        err_flag=True, mask="PIN",
    )
    return table.compile()


def build_spi_mode0_table(bit_cycles):
    """SPI Mode 0 full-duplex bit engine, MSB first, FIFO start.

    FIFO_TX_READY starts the frame. Two coordinated lanes push before the
    first step, so both lanes start on the same cycle; the model gives the
    FIFO higher priority than EXT_SYNC. EXT_SYNC is not used here.

    Two half-bit timers per bit. LOAD drives bit 7; S0..S7 sample the peer
    bit at mid-bit; D1..D7 shift out and drive the next bit at the bit
    boundary; FEND pushes the received byte. The phases are unrolled because
    in and out shifts both decrement bit_cnt and would double-count. An odd
    bit_cycles splits into ceil/floor halves so the bit period stays exact.
    """
    _check_bit_cycles(bit_cycles, 4, TIMER_MAX)
    first_half = (bit_cycles + 1) // 2
    second_half = bit_cycles // 2
    table = Table("spi_mode0")
    table.add_rule(
        "IDLE", "FIFO_TX_READY", "LOAD", op="POP_TX_LOAD", mask="TIMER"
    )
    table.add_rule(
        "LOAD", "TIMER_LAST_BIT", "S0",
        pin_cmd="DRIVE_TX_BIT", op="SHIFT_OUT_DEC", timer_reload=first_half,
        mask="TIMER",
    )
    for bit in range(7):
        table.add_rule(
            f"S{bit}", "TIMER_LAST_BIT", f"D{bit + 1}",
            op="SHIFT_IN_DEC", timer_reload=second_half, mask="TIMER",
        )
        table.add_rule(
            f"D{bit + 1}", "TIMER_LAST_BIT", f"S{bit + 1}",
            pin_cmd="DRIVE_TX_BIT", op="SHIFT_OUT_DEC",
            timer_reload=first_half, mask="TIMER",
        )
    table.add_rule(
        "S7", "TIMER_LAST_BIT", "FEND",
        op="SHIFT_IN_DEC", timer_reload=second_half, mask="TIMER",
    )
    table.add_rule("FEND", "TIMER_LAST_BIT", "IDLE", op="PUSH_RX", mask="AUX")
    return table.compile()


def build_open_drain_tx_table(bit_cycles):
    """LSB-first open-drain byte: start pulse, 8 bits, ACK level check.

    Data bits use OPEN_DRAIN_TX: 0 drives low, 1 releases to the pull-up.
    B7 releases the bus and waits one bit period; ACK_WAIT samples pin_in.
    pin_in=0 is a valid ACK, pin_in=1 sets err_flag.

    FIFO_TX_READY starts the frame; the slave starts on the falling edge.
    """
    _check_bit_cycles(bit_cycles, 4, TIMER_MAX)
    table = Table("open_drain_tx")
    table.add_rule(
        "IDLE", "FIFO_TX_READY", "START",
        pin_cmd="DRIVE_0", op="POP_TX_LOAD", timer_reload=bit_cycles,
        mask="TIMER",
    )
    table.add_rule(
        "START", "TIMER_LAST_BIT", "B0",
        pin_cmd="OPEN_DRAIN_TX", op="SHIFT_OUT_DEC",
        timer_reload=bit_cycles, mask="TIMER",
    )
    for bit in range(7):
        table.add_rule(
            f"B{bit}", "TIMER_LAST_BIT", f"B{bit + 1}",
            pin_cmd="OPEN_DRAIN_TX", op="SHIFT_OUT_DEC",
            timer_reload=bit_cycles, mask="TIMER",
        )
    table.add_rule(
        "B7", "TIMER_LAST_BIT", "ACK_WAIT",
        pin_cmd="HI_Z", timer_reload=bit_cycles, mask="TIMER",
    )
    table.add_rule(
        "ACK_WAIT", "TIMER_LAST_BIT", "IDLE", pin_in=0, mask="AUX"
    )
    table.add_rule(
        "ACK_WAIT", "TIMER_LAST_BIT", "IDLE", pin_in=1,
        err_flag=True, mask="AUX",
    )
    return table.compile()


def build_open_drain_rx_table(bit_cycles, ack=True):
    """Open-drain receiver, LSB first, start-pulse synchronized.

    The start pulse gives a definite falling edge, so the receiver waits 1.5
    bit periods and samples 8 bits. With ack=True it pulls the bus low at the
    stop/ACK centre and releases one half-bit later; with ack=False it pushes
    and releases immediately. A rise at IDLE after the release holds IDLE and
    keeps the PIN mask.
    """
    _check_bit_cycles(bit_cycles, 4, 2730)
    first_sample = (3 * bit_cycles) // 2
    table = Table("open_drain_rx")
    table.add_rule(
        "IDLE", "PIN_FALL", "WAIT", pin_in=0,
        op="LOAD_CNT", timer_reload=first_sample, mask="TIMER",
    )
    # A rise at IDLE is normal after a bad stop / ACK release. Hold IDLE and
    # keep mask PIN; a default word would freeze the lane with mask 0.
    table.add_rule(
        "IDLE", "PIN_RISE", "IDLE", pin_in=1, pin_cmd="HOLD", mask="PIN"
    )
    table.add_rule(
        "WAIT", "TIMER_EXPIRED", "DATA",
        op="SHIFT_IN_DEC", timer_reload=bit_cycles, mask="TIMER",
    )
    table.add_rule(
        "DATA", "TIMER_EXPIRED", "DATA",
        op="SHIFT_IN_DEC", timer_reload=bit_cycles, mask="TIMER",
    )
    if ack:
        table.add_rule(
            "DATA", "TIMER_LAST_BIT", "ACK",
            pin_cmd="DRIVE_0", op="PUSH_RX", timer_reload=bit_cycles // 2,
            mask="TIMER",
        )
        table.add_rule(
            "ACK", "TIMER_LAST_BIT", "IDLE", pin_cmd="HI_Z", mask="PIN"
        )
    else:
        table.add_rule(
            "DATA", "TIMER_LAST_BIT", "IDLE",
            pin_cmd="HI_Z", op="PUSH_RX", mask="PIN",
        )
    return table.compile()


class StrideTable:
    """Aligned rule arena. An incoming descriptor owns the destination fanout."""
    def __init__(self):
        self.blocks = {}
        self.entries = {}
        self.used = set()

    def state(self, name, stride, base=None):
        from model.transducer_sim import FANOUT
        if name in self.blocks or stride not in range(4):
            raise CompileError("duplicate state or invalid stride")
        size = FANOUT[stride]
        for k in range(0,512,size) if base is None else [base]:
            block = set(range(k,k+size))
            if k in range(512) and not k % size and not self.used.intersection(block):
                self.used.update(block)
                self.blocks[name] = k,stride
                return
        raise CompileError("unaligned block, overlap or full SRAM")

    def rule(self, src, dst, event, sample=None, **action):
        from model.transducer_sim import compact_address, pack_compact
        if src not in self.blocks or dst not in self.blocks:
            raise CompileError("undefined block")
        try:
            word = pack_compact(*self.blocks[dst], **action)
            addresses = [compact_address(*self.blocks[src], bit, event)
                         for bit in ((0,1) if sample is None else (sample,))]
        except ValueError as exc:
            raise CompileError(str(exc)) from exc
        if any(self.entries.get(k,word)!=word for k in addresses):
            raise CompileError("aliased transitions")
        for k in addresses:
            self.entries[k] = word
