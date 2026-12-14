"""DSL/assembler for Zero-Fetch Timed Mealy Lane SRAM tables.

A table is 512 words of 32 bits. The word is fetched at
``(state << 3) | event``. Layout and constants come from
:mod:`model.transducer_sim`, so the assembler and the simulator cannot drift.

Rules are keyed by ``(state, event)``. Duplicate keys are rejected, even when
the actions are identical, so every SRAM entry has exactly one source line.

Two complete 8N1 UART tables are built here:
``build_uart_tx_table`` and ``build_uart_rx_table``.

State assignment is first-seen order, with ``IDLE`` reserved as state 0. State
names are debug labels; the hardware only sees the 6-bit number.
"""

from __future__ import annotations

from dataclasses import dataclass

from model.transducer_sim import (
    DATAPATH_OPS,
    EVENTS,
    EVENT_MASKS,
    EVENT_NAMES_BY_CODE,
    PIN_CMDS,
    PIN_RSVD,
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
    event: int
    next_state: int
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
    """Collect frozen rules, then compile them into 512 SRAM words."""

    def __init__(self, name, reset_state="IDLE"):
        self.name = name
        self.state_ids = {}
        self.state_names = {}
        self.reset_state_id = self._sid(reset_state)
        self.error_state_ids = set()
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
                raise CompileError(f"state id out of range 0..63: {value}")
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

    def mark_error_state(self, state):
        """Count entries into this state as framing errors (see model A4)."""
        self.error_state_ids.add(self._sid(state))
        return self

    # ------------------------------------------------------------ rules
    def add_rule(
        self,
        state,
        event,
        next_state,
        pin_cmd="HOLD",
        dtc_tap=0,
        timer_reload=0,
        op="NOP",
        mask=0,
    ):
        sid = self._sid(state)
        eid = _lookup(EVENTS, event, "event")
        nid = self._sid(next_state)
        pin = _lookup(PIN_CMDS, pin_cmd, "pin command")
        if pin == PIN_RSVD:
            raise CompileError(f"{self.name}: pin command RSVD is reserved")
        if not 0 <= int(dtc_tap) <= 31:
            raise CompileError(f"{self.name}: dtc_tap out of range 0..31: {dtc_tap}")
        if not 0 <= int(timer_reload) <= TIMER_MAX:
            raise CompileError(
                f"{self.name}: timer_reload out of range 0..{TIMER_MAX}: {timer_reload}"
            )
        opid = _lookup(DATAPATH_OPS, op, "datapath op")
        mmask = _mask(mask)

        key = (sid, eid)
        if key in self._by_key:
            prev = self._by_key[key]
            raise CompileError(
                f"{self.name}: duplicate rule for "
                f"({self.state_names[sid]}, {EVENT_NAMES_BY_CODE[eid]}): "
                f"rule #{prev.index} and rule #{len(self._rules)}"
            )

        rule = Rule(
            index=len(self._rules),
            state=sid,
            event=eid,
            next_state=nid,
            pin_cmd=pin,
            dtc_tap=int(dtc_tap),
            timer_reload=int(timer_reload),
            datapath_op=opid,
            event_mask=mmask,
        )
        self._by_key[key] = rule
        self._rules.append(rule)
        return self

    # ------------------------------------------------------------ compile
    def compile(self):
        key = (self.reset_state_id, EVENTS["NONE"])
        reset_rule = self._by_key.get(key)
        if reset_rule is None:
            raise CompileError(
                f"{self.name}: missing reset entry "
                f"({self.state_names[self.reset_state_id]}, NONE); "
                "the lane fetches it with mask 0 on the first cycle"
            )
        if reset_rule.event_mask == 0:
            raise CompileError(
                f"{self.name}: reset entry "
                f"({self.state_names[self.reset_state_id]}, NONE) has mask 0; "
                "it could never leave event NONE"
            )

        # A state with no NONE entry falls through to the default word 0 on
        # the first quiet cycle, which jumps to state 0 and drops the mask.
        # Every reachable state must therefore name its hold path explicitly.
        reachable = {self.reset_state_id}
        reachable.update(rule.next_state for rule in self._rules)
        missing = sorted(
            sid
            for sid in reachable
            if (sid, EVENTS["NONE"]) not in self._by_key
        )
        if missing:
            names = ", ".join(self.state_names[sid] for sid in missing)
            raise CompileError(
                f"{self.name}: state(s) with no NONE entry: {names}; "
                "every reachable state needs an explicit hold path"
            )

        words = [0] * SRAM_DEPTH
        for rule in self._rules:
            words[(rule.state << 3) | rule.event] = pack_word(
                next_state=rule.next_state,
                pin_cmd=rule.pin_cmd,
                dtc_tap=rule.dtc_tap,
                timer_reload=rule.timer_reload,
                datapath_op=rule.datapath_op,
                event_mask=rule.event_mask,
            )
        self.words = words
        self.defined_entries = len(self._rules)
        return self


# ---------------------------------------------------------------- UART 8N1
def _check_bit_cycles(bit_cycles, minimum, maximum):
    if isinstance(bit_cycles, bool) or not isinstance(bit_cycles, int):
        raise CompileError(f"bit_cycles must be an int: {bit_cycles!r}")
    if not minimum <= bit_cycles <= maximum:
        raise CompileError(
            f"bit_cycles out of range {minimum}..{maximum}: {bit_cycles}"
        )


def build_uart_tx_table(bit_cycles):
    """8N1 UART transmitter: idle high, start 0, 8 data bits LSB first, stop 1.

    States: IDLE, START, DATA, STOP (4 of 64).
    ``bit_cycles`` is one bit period in clock cycles, 2..4095.
    """
    _check_bit_cycles(bit_cycles, 2, TIMER_MAX)
    table = Table("uart_tx")
    table.add_rule(
        "IDLE", "NONE", "IDLE", pin_cmd="HOLD", op="NOP", mask="AUX"
    )
    table.add_rule(
        "IDLE", "FIFO_TX_READY", "START",
        pin_cmd="DRIVE_0", timer_reload=bit_cycles,
        op="POP_TX_LOAD8", mask="TIMER",
    )
    table.add_rule("START", "NONE", "START", pin_cmd="HOLD", mask="TIMER")
    table.add_rule(
        "START", "TIMER_EXPIRED", "DATA",
        pin_cmd="DRIVE_TX_LSB", timer_reload=bit_cycles,
        op="SHIFT_OUT_DEC", mask="TIMER",
    )
    table.add_rule("DATA", "NONE", "DATA", pin_cmd="HOLD", mask="TIMER")
    table.add_rule(
        "DATA", "TIMER_EXPIRED", "DATA",
        pin_cmd="DRIVE_TX_LSB", timer_reload=bit_cycles,
        op="SHIFT_OUT_DEC", mask="TIMER",
    )
    table.add_rule(
        "DATA", "TIMER_LAST_BIT", "STOP",
        pin_cmd="DRIVE_1", timer_reload=bit_cycles,
        op="NOP", mask="TIMER",
    )
    table.add_rule("STOP", "NONE", "STOP", pin_cmd="HOLD", mask="TIMER")
    table.add_rule(
        "STOP", "TIMER_LAST_BIT", "IDLE",
        pin_cmd="HOLD", timer_reload=0,
        op="NOP", mask="AUX",
    )
    return table.compile()


def build_uart_rx_table(bit_cycles):
    """8N1 UART receiver, LSB-first, one state per data bit.

    IDLE waits for the falling edge. WAIT_START waits 1.5 bit periods and
    samples data bit 0 at mid-bit. D0..D6 each sample the next bit one period
    later (D6 samples bit 7). D7 waits one more period and pushes the byte at
    the stop-bit centre, then returns to IDLE.

    No false-start check is attempted. A rise during WAIT_START is not an
    error: data bit 0 may legitimately rise at 1.0 bit periods. The 3-bit
    event set has no pin-level event, so a level test at a deadline is not
    expressible. The Slice 1 test checks framing with an independent
    wire-level decoder instead.

    Why the data bits are unrolled instead of using bit_cnt: one word carries
    one datapath op, and the WAIT_START expiry must both shift bit 0 in
    (SHIFT_IN_PIN) and move the bit count (DEC_CNT). Two ops in one cycle are
    not expressible, so D0..D7 name the eight samples in states. The TX table
    needs only SHIFT_OUT_DEC, which shifts and decrements, so it reuses DATA.

    ``bit_cycles`` is one bit period in clock cycles, 4..2730 (the receiver
    needs 1.5 * bit_cycles to fit in the 12-bit timer; 4 is the sampling
    margin limit).
    """
    _check_bit_cycles(bit_cycles, 4, 2730)
    first_sample = (3 * bit_cycles) // 2
    table = Table("uart_rx")
    table.add_rule("IDLE", "NONE", "IDLE", pin_cmd="HOLD", mask="PIN")
    table.add_rule(
        "IDLE", "PIN_FALL", "WAIT_START",
        pin_cmd="HOLD", timer_reload=first_sample,
        op="NOP", mask="TIMER",
    )
    table.add_rule(
        "WAIT_START", "NONE", "WAIT_START",
        pin_cmd="HOLD", mask="TIMER",
    )
    table.add_rule(
        "WAIT_START", "TIMER_LAST_BIT", "D0",
        pin_cmd="HOLD", timer_reload=bit_cycles,
        op="SHIFT_IN_PIN", mask="TIMER",
    )
    prev = "D0"
    for bit in range(0, 8):
        table.add_rule(
            prev, "NONE", prev, pin_cmd="HOLD", mask="TIMER"
        )
        if bit == 7:
            break
        cur = f"D{bit + 1}"
        table.add_rule(
            prev, "TIMER_LAST_BIT", cur,
            pin_cmd="HOLD", timer_reload=bit_cycles,
            op="SHIFT_IN_PIN", mask="TIMER",
        )
        prev = cur
    # After bit 7 was shifted at the previous expiry, this expiry is the
    # stop-bit centre. Push the assembled byte and return to idle.
    table.add_rule(
        "D7", "TIMER_LAST_BIT", "IDLE",
        pin_cmd="HOLD", timer_reload=0,
        op="PUSH_RX", mask="PIN",
    )
    return table.compile()
