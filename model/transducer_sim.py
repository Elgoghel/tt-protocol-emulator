"""Cycle-accurate golden model of one Zero-Fetch Timed Mealy Lane.

Specified by the Lead Architect for Slice 1 (2026-12-14).

SRAM: 512 x 32 bits, one word per (state, event).
Address: ``(state << 3) | event``, state 6 bits, event 3 bits.

Word layout
-----------
===== ============= ==========================================
Bits  Field         Meaning
===== ============= ==========================================
31:26 next_state    6-bit next state
25:23 pin_cmd       0 HOLD, 1 DRIVE_0, 2 DRIVE_1, 3 DRIVE_TX_LSB,
                    4 HI_Z, 5 TOGGLE, 6 DRIVE_CRC, 7 RSVD
22:18 dtc_tap       5-bit fine sub-cycle delay tap (0..31)
17:6  timer_reload  12-bit countdown reload; 0 = leave timer alone
5:3   datapath_op   0 NOP, 1 SHIFT_IN_PIN, 2 SHIFT_OUT_DEC,
                    3 PUSH_RX, 4 POP_TX_LOAD8, 5 LOAD_CNT_8,
                    6 DEC_CNT, 7 CRC_STEP
2:0   event_mask    3-bit active event-mask profile
===== ============= ==========================================

Model assumptions
-----------------
These are my reading of underspecified parts of the brief. They are flagged in
the Slice 1 handoff, not decided by me.

A1 ``event_mask``. The field is 3 bits and the brief gives no profiles, so I
   use it as an event-class mask: bit 0 = timer, bit 1 = pin edges, bit 2 =
   auxiliary. timer = {TIMER_EXPIRED, TIMER_LAST_BIT}; pin = {PIN_RISE,
   PIN_FALL}; aux = {FIFO_TX_READY, GLITCH_OR_SKEW, EXT_SYNC}. The mask is a
   register: the word fetched in cycle N supplies the mask active in cycle
   N+1. Reset mask is 0, so the first fetch is always ``(reset_state, NONE)``.
   Every table must define that entry, and it must enable at least one class.
   Event priority, highest first: PIN_FALL, PIN_RISE, TIMER_LAST_BIT,
   TIMER_EXPIRED, FIFO_TX_READY, GLITCH_OR_SKEW, EXT_SYNC, NONE.
   Edge events preempt timers when the pin class is enabled. Masking the pin
   class is how a table gives the timer priority. This follows the brief note
   "so edge triggers don't preempt timers when masked".

A2 Timer. The 12-bit countdown decrements at the start of each cycle, then
   events are evaluated. A reload at the edge of cycle N is visible in cycle
   N+1 and expires exactly ``timer_reload`` cycles later. Reload wins over
   decrement. A reload of 0 leaves the current value unchanged.

A3 DTC tap. The tap is recorded in the output transition log as
   ``(cycle, dtc_tap, pin_val)``, exactly as the brief asks. It is NOT applied
   as a sub-cycle offset to the peer lane. This model is cycle-accurate. Real
   DTC timing needs an analog or sub-cycle model in a later slice.

A4 Framing check. A ``(state, event)`` table cannot branch on the level of the
   input pin at a timer deadline, because the event encodes edges, not level.
   The model cannot detect an invalid UART stop bit from the table alone. It
   counts entries into table-declared error states as ``framing_errors``. The
   Slice 1 test also runs an independent wire-level stop-bit checker. A spec
   decision is needed if table-level stop-bit detection is required.
   The same limit rules out a false-start check: a rise 1.0 bit period after
   the falling edge is normal when data bit 0 is 1, so a table that treats any
   WAIT-phase rise as an error rejects valid bytes. The UART RX table does not
   attempt this check.

A5 High-Z. ``HI_Z`` sets ``pin_level`` to ``None``. A peer lane that receives
   ``None`` sees a 1 (pull-up) and increments ``floating_inputs``.

A6 CRC_STEP. CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF) over the bit driven
   by the same word (0 when high-Z). ``DRIVE_CRC`` drives ``crc[15]``.
   Provisional: the brief defines neither the polynomial nor the direction.
   No Slice 1 table uses these commands.

A7 Reset pin. Both Slice 1 lanes start at UART mark (1). ``idle_pin`` is a
   constructor argument. ``HOLD`` keeps the current value.

A8 PUSH_RX. Pushes ``(shreg >> 24) & 0xFF``. ``SHIFT_IN_PIN`` shifts right and
   inserts the pin at bit 31. After 8 LSB-first samples the data byte is in
   bits [31:24], with bit 0 at bit 24, so the extraction is correct.
"""

from collections import deque

# ---------------------------------------------------------------- constants
E_NONE = 0
E_TIMER_EXPIRED = 1
E_PIN_RISE = 2
E_PIN_FALL = 3
E_FIFO_TX_READY = 4
E_TIMER_LAST_BIT = 5
E_GLITCH_OR_SKEW = 6
E_EXT_SYNC = 7

EVENTS = {
    "NONE": E_NONE,
    "TIMER_EXPIRED": E_TIMER_EXPIRED,
    "PIN_RISE": E_PIN_RISE,
    "PIN_FALL": E_PIN_FALL,
    "FIFO_TX_READY": E_FIFO_TX_READY,
    "TIMER_LAST_BIT": E_TIMER_LAST_BIT,
    "GLITCH_OR_SKEW": E_GLITCH_OR_SKEW,
    "EXT_SYNC": E_EXT_SYNC,
}
EVENT_NAMES_BY_CODE = {v: k for k, v in EVENTS.items()}

PIN_HOLD = 0
PIN_DRIVE_0 = 1
PIN_DRIVE_1 = 2
PIN_DRIVE_TX_LSB = 3
PIN_HI_Z = 4
PIN_TOGGLE = 5
PIN_DRIVE_CRC = 6
PIN_RSVD = 7

PIN_CMDS = {
    "HOLD": PIN_HOLD,
    "DRIVE_0": PIN_DRIVE_0,
    "DRIVE_1": PIN_DRIVE_1,
    "DRIVE_TX_LSB": PIN_DRIVE_TX_LSB,
    "HI_Z": PIN_HI_Z,
    "TOGGLE": PIN_TOGGLE,
    "DRIVE_CRC": PIN_DRIVE_CRC,
    "RSVD": PIN_RSVD,
}

OP_NOP = 0
OP_SHIFT_IN_PIN = 1
OP_SHIFT_OUT_DEC = 2
OP_PUSH_RX = 3
OP_POP_TX_LOAD8 = 4
OP_LOAD_CNT_8 = 5
OP_DEC_CNT = 6
OP_CRC_STEP = 7

DATAPATH_OPS = {
    "NOP": OP_NOP,
    "SHIFT_IN_PIN": OP_SHIFT_IN_PIN,
    "SHIFT_OUT_DEC": OP_SHIFT_OUT_DEC,
    "PUSH_RX": OP_PUSH_RX,
    "POP_TX_LOAD8": OP_POP_TX_LOAD8,
    "LOAD_CNT_8": OP_LOAD_CNT_8,
    "DEC_CNT": OP_DEC_CNT,
    "CRC_STEP": OP_CRC_STEP,
}

M_TIMER = 0b001
M_PIN = 0b010
M_AUX = 0b100

EVENT_MASKS = {"NONE": 0, "TIMER": M_TIMER, "PIN": M_PIN, "AUX": M_AUX}

STATE_COUNT = 64
SRAM_DEPTH = 512
TIMER_MAX = 0xFFF


def pack_word(
    next_state,
    pin_cmd=PIN_HOLD,
    dtc_tap=0,
    timer_reload=0,
    datapath_op=OP_NOP,
    event_mask=0,
):
    """Pack one 32-bit SRAM word. Raises ValueError on an out-of-range field."""
    if not 0 <= next_state < STATE_COUNT:
        raise ValueError(f"next_state out of range: {next_state}")
    if not 0 <= pin_cmd <= 7:
        raise ValueError(f"pin_cmd out of range: {pin_cmd}")
    if not 0 <= dtc_tap <= 31:
        raise ValueError(f"dtc_tap out of range: {dtc_tap}")
    if not 0 <= timer_reload <= TIMER_MAX:
        raise ValueError(f"timer_reload out of range: {timer_reload}")
    if not 0 <= datapath_op <= 7:
        raise ValueError(f"datapath_op out of range: {datapath_op}")
    if not 0 <= event_mask <= 7:
        raise ValueError(f"event_mask out of range: {event_mask}")
    return (
        (next_state << 26)
        | (pin_cmd << 23)
        | (dtc_tap << 18)
        | (timer_reload << 6)
        | (datapath_op << 3)
        | event_mask
    )


def unpack_word(word):
    """Return ``(next_state, pin_cmd, dtc_tap, timer_reload, op, event_mask)``."""
    return (
        (word >> 26) & 0x3F,
        (word >> 23) & 0x7,
        (word >> 18) & 0x1F,
        (word >> 6) & 0xFFF,
        (word >> 3) & 0x7,
        word & 0x7,
    )


class Lane:
    """One Zero-Fetch Timed Mealy Lane.

    Each call to :meth:`step` is one clock cycle. Inputs are read at the start
    of the cycle; all state updates land on the clock edge at the end.

    ``framing_errors`` counts entries into states listed in ``error_states``.
    It is table-driven; see assumption A4.
    """

    __slots__ = (
        "sram",
        "state",
        "timer",
        "bit_cnt",
        "shreg",
        "crc",
        "mask",
        "pin_level",
        "cycle",
        "tx_fifo",
        "rx_fifo",
        "transitions",
        "state_visits",
        "error_states",
        "framing_errors",
        "reserved_pin_cmds",
        "tx_underflows",
        "floating_inputs",
        "idle_pin",
        "_last_in",
        "_glitch",
        "_ext_sync",
    )

    def __init__(self, sram, reset_state=0, idle_pin=1, error_states=()):
        if len(sram) != SRAM_DEPTH:
            raise ValueError(f"SRAM must have {SRAM_DEPTH} words, got {len(sram)}")
        if not 0 <= reset_state < STATE_COUNT:
            raise ValueError(f"reset_state out of range: {reset_state}")
        self.sram = list(sram)
        self.state = reset_state
        self.timer = 0
        self.bit_cnt = 0
        self.shreg = 0
        self.crc = 0xFFFF
        self.mask = 0
        self.pin_level = 1 if idle_pin is None else (1 if idle_pin else 0)
        self.cycle = 0
        self.tx_fifo = deque()
        self.rx_fifo = deque()
        self.transitions = []
        self.state_visits = [0] * STATE_COUNT
        self.error_states = frozenset(error_states)
        self.framing_errors = 0
        self.reserved_pin_cmds = 0
        self.tx_underflows = 0
        self.floating_inputs = 0
        self.idle_pin = self.pin_level
        self._last_in = 1
        self._glitch = False
        self._ext_sync = False

    # ------------------------------------------------------------ stimulus
    def inject_glitch(self, on=True):
        self._glitch = bool(on)

    def inject_ext_sync(self, on=True):
        self._ext_sync = bool(on)

    # ------------------------------------------------------------ one cycle
    def step(self, pin_in):
        """Run one clock cycle. Returns the output pin after the clock edge."""
        cycle = self.cycle

        if pin_in is None:
            pin_in = 1
            self.floating_inputs += 1
        else:
            pin_in = 1 if pin_in else 0

        last = self._last_in
        self._last_in = pin_in
        rise = pin_in and not last
        fall = last and not pin_in

        if self.timer:
            self.timer -= 1

        # Event selection: fixed priority, filtered by the active class mask.
        mask = self.mask
        event = E_NONE
        if fall and (mask & M_PIN):
            event = E_PIN_FALL
        elif rise and (mask & M_PIN):
            event = E_PIN_RISE
        elif self.bit_cnt == 0:
            if self.timer == 0 and (mask & M_TIMER):
                event = E_TIMER_LAST_BIT
        elif self.timer == 0 and (mask & M_TIMER):
            event = E_TIMER_EXPIRED

        if event == E_NONE:
            if self.tx_fifo and (mask & M_AUX):
                event = E_FIFO_TX_READY
            elif self._glitch and (mask & M_AUX):
                event = E_GLITCH_OR_SKEW
            elif self._ext_sync and (mask & M_AUX):
                event = E_EXT_SYNC

        self.state_visits[self.state] += 1

        word = self.sram[(self.state << 3) | event]
        next_state = (word >> 26) & 0x3F
        pin_cmd = (word >> 23) & 0x7
        tap = (word >> 18) & 0x1F
        reload = (word >> 6) & 0xFFF
        op = (word >> 3) & 0x7
        next_mask = word & 0x7

        # Pin command uses pre-edge datapath state (all updates are parallel).
        old_pin = self.pin_level
        if pin_cmd == PIN_DRIVE_0:
            new_pin = 0
        elif pin_cmd == PIN_DRIVE_1:
            new_pin = 1
        elif pin_cmd == PIN_DRIVE_TX_LSB:
            new_pin = self.shreg & 1
        elif pin_cmd == PIN_HI_Z:
            new_pin = None
        elif pin_cmd == PIN_TOGGLE:
            new_pin = 0 if old_pin else 1
        elif pin_cmd == PIN_DRIVE_CRC:
            new_pin = (self.crc >> 15) & 1
        elif pin_cmd == PIN_RSVD:
            new_pin = old_pin
            self.reserved_pin_cmds += 1
        else:
            new_pin = old_pin

        if new_pin != old_pin:
            self.transitions.append((cycle, tap, new_pin))

        # Datapath, also from pre-edge values.
        shreg = self.shreg
        if op == OP_SHIFT_IN_PIN:
            shreg = ((shreg >> 1) | (pin_in << 31)) & 0xFFFFFFFF
        elif op == OP_SHIFT_OUT_DEC:
            shreg = (shreg >> 1) & 0xFFFFFFFF
            if self.bit_cnt:
                self.bit_cnt -= 1
        elif op == OP_PUSH_RX:
            self.rx_fifo.append((shreg >> 24) & 0xFF)
        elif op == OP_POP_TX_LOAD8:
            if self.tx_fifo:
                shreg = self.tx_fifo.popleft() & 0xFF
                self.bit_cnt = 8
            else:
                self.tx_underflows += 1
        elif op == OP_LOAD_CNT_8:
            self.bit_cnt = 8
        elif op == OP_DEC_CNT:
            if self.bit_cnt:
                self.bit_cnt -= 1
        elif op == OP_CRC_STEP:
            bit = 0 if new_pin is None else new_pin
            self.crc = ((self.crc << 1) ^ (0x1021 if bit else 0)) & 0xFFFF
        self.shreg = shreg

        if reload:
            self.timer = reload

        self.state = next_state
        self.mask = next_mask
        self.pin_level = new_pin
        self._glitch = False
        self._ext_sync = False
        self.cycle = cycle + 1

        if next_state in self.error_states:
            self.framing_errors += 1

        return self.pin_level

    # ------------------------------------------------------------ helpers
    def used_states(self):
        return sum(1 for v in self.state_visits if v)

    def __repr__(self):
        return (
            f"Lane(state={self.state}, timer={self.timer}, bit_cnt={self.bit_cnt}, "
            f"mask={self.mask:#05b}, pin={self.pin_level}, cycle={self.cycle})"
        )
