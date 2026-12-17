"""Cycle-accurate golden model of one Zero-Fetch Timed Mealy Lane, v3.1.

Specified by the Lead Architect, 2026-12-14 (v3.1 ISA upgrade).

SRAM: 512 x 32 bits, one word per (state, pin_in, event).
Address: ``(state << 4) | (pin_in << 3) | event``.
state is 5 bits (0..31), pin_in is 1 bit, event is 3 bits.

Word layout
-----------
===== ============= ==========================================
Bits  Field         Meaning
===== ============= ==========================================
31:27 next_state    5-bit next state
26    err_flag      sticky error: error_count += 1, err_flag = True
25:23 pin_cmd       0 HOLD, 1 DRIVE_0, 2 DRIVE_1, 3 DRIVE_TX_BIT,
                    4 HI_Z, 5 TOGGLE, 6 DRIVE_CRC, 7 OPEN_DRAIN_TX
22:18 dtc_tap       5-bit fine sub-cycle delay tap (0..31)
17:6  timer_reload  12-bit countdown reload; 0 = leave timer alone
5:3   datapath_op   0 NOP, 1 SHIFT_IN_DEC, 2 SHIFT_OUT_DEC,
                    3 PUSH_RX, 4 POP_TX_LOAD, 5 LOAD_CNT,
                    6 SHIFT_IN_PUSH, 7 CRC_STEP
2:0   event_mask    3-bit active event-mask profile
===== ============= ==========================================

Config registers (set at reset)
-------------------------------
``cfg_init_state``       start state, default 0
``cfg_init_mask``        start event mask, default 0
``cfg_frame_bits``       frame width in bits, default 8
``cfg_shift_msb_first``  shift direction, default False (LSB first)

Model assumptions
-----------------
A1 ``event_mask`` is unchanged from v3.0: bit 0 = timer, bit 1 = pin edges,
   bit 2 = auxiliary. timer = {TIMER_EXPIRED, TIMER_LAST_BIT}; pin =
   {PIN_RISE, PIN_FALL}; aux = {FIFO_TX_READY, GLITCH_OR_SKEW, EXT_SYNC}.
   Priority, highest first: PIN_FALL, PIN_RISE, TIMER_LAST_BIT,
   TIMER_EXPIRED, FIFO_TX_READY, GLITCH_OR_SKEW, EXT_SYNC, NONE.
   Edges preempt timers when the pin class is enabled.

A2 Timer semantics are unchanged: the 12-bit countdown decrements at the
   start of each cycle; a reload at the edge of cycle N expires exactly
   ``timer_reload`` cycles later; reload wins over decrement.

A3 DTC tap is recorded in the transition log as ``(cycle, dtc_tap, pin_val)``
   but not applied as a sub-cycle offset. This is a cycle model.

A4 Level checks are now expressible: ``pin_in`` is part of the SRAM address.
   The UART RX stop-bit check uses it. A false-start check still cannot use
   the level at an earlier deadline; the UART RX does not attempt one.

A5 High-Z. ``HI_Z`` sets ``pin_level = None``. A peer that receives ``None``
   sees pull-up 1 and increments ``floating_inputs``. ``idle_pin=None`` is
   allowed for open-drain lanes.

A6 CRC_STEP is CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF, MSB-first, no
   reflection, no final XOR) over the driven pin. No v3.1 protocol table uses
   it; a known-vector unit test checks "123456789" -> 0x29B1.

A7 Reset pin is ``idle_pin`` (default 1), and the edge detector seeds from
   that same level. A 0 reset level therefore does not produce a false
   PIN_FALL on the first 0 input. HOLD keeps the current value.

A8 Datapath. There are two shift registers: ``tx_shreg`` for POP_TX_LOAD,
   DRIVE_TX_BIT, OPEN_DRAIN_TX and SHIFT_OUT_DEC; ``rx_shreg`` for
   SHIFT_IN_DEC, SHIFT_IN_PUSH and PUSH_RX. A single register cannot carry
   full-duplex SPI: the lane's own TX shifts would destroy the received bits.
   The v3.1 brief says "shift register" without a count; this split is an
   extension and is flagged for approval.
   - ``SHIFT_IN_DEC`` shifts the pin bit into rx_shreg and decrements bit_cnt
     if > 0.
   - ``SHIFT_OUT_DEC`` shifts tx_shreg out and decrements bit_cnt if > 0.
   - ``PUSH_RX`` pushes the completed rx_shreg frame (no guard bit).
   - ``POP_TX_LOAD`` pops the TX FIFO into tx_shreg. It does NOT change
     bit_cnt; call ``LOAD_CNT`` when a count is needed.
   - ``LOAD_CNT`` sets bit_cnt = cfg_frame_bits.
   - ``SHIFT_IN_PUSH`` shifts the pin bit into rx_shreg and pushes the
     cfg_frame_bits bits immediately *under* that new guard bit. At the UART
     stop centre this pushes the 8 data bits and leaves the stop bit as the
     guard.
   - Frame extraction: LSB first keeps the frame at the top of the 32-bit
     register; MSB first keeps it at the bottom. SHIFT_IN_PUSH needs one spare
     guard bit, so cfg_frame_bits is 1..31.

A9 Hardware NONE hold: when event == NONE the SRAM is not read. State,
   pin_out and event_mask are held; the timer still decrements. There is no
   mandatory (state, NONE) entry any more.

A10 ``cfg_init_mask = 0`` means no event class is enabled, so the lane holds
   forever until the host sets a mask. Tests pass the mask at construction.
   A fetch of an unprogrammed (state, pin, event) returns word 0, which also
   sets mask 0; tables must cover reachable combinations.

A11 ``OPEN_DRAIN_TX`` maps the current TX bit to 0 -> drive 0, 1 -> HI_Z, so
   an external pull-up resolves the released state to 1.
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
EVENT_NAMES_BY_CODE = {value: name for name, value in EVENTS.items()}

PIN_HOLD = 0
PIN_DRIVE_0 = 1
PIN_DRIVE_1 = 2
PIN_DRIVE_TX_BIT = 3
PIN_HI_Z = 4
PIN_TOGGLE = 5
PIN_DRIVE_CRC = 6
PIN_OPEN_DRAIN_TX = 7

PIN_CMDS = {
    "HOLD": PIN_HOLD,
    "DRIVE_0": PIN_DRIVE_0,
    "DRIVE_1": PIN_DRIVE_1,
    "DRIVE_TX_BIT": PIN_DRIVE_TX_BIT,
    "HI_Z": PIN_HI_Z,
    "TOGGLE": PIN_TOGGLE,
    "DRIVE_CRC": PIN_DRIVE_CRC,
    "OPEN_DRAIN_TX": PIN_OPEN_DRAIN_TX,
}

OP_NOP = 0
OP_SHIFT_IN_DEC = 1
OP_SHIFT_OUT_DEC = 2
OP_PUSH_RX = 3
OP_POP_TX_LOAD = 4
OP_LOAD_CNT = 5
OP_SHIFT_IN_PUSH = 6
OP_CRC_STEP = 7

DATAPATH_OPS = {
    "NOP": OP_NOP,
    "SHIFT_IN_DEC": OP_SHIFT_IN_DEC,
    "SHIFT_OUT_DEC": OP_SHIFT_OUT_DEC,
    "PUSH_RX": OP_PUSH_RX,
    "POP_TX_LOAD": OP_POP_TX_LOAD,
    "LOAD_CNT": OP_LOAD_CNT,
    "SHIFT_IN_PUSH": OP_SHIFT_IN_PUSH,
    "CRC_STEP": OP_CRC_STEP,
}

M_TIMER = 0b001
M_PIN = 0b010
M_AUX = 0b100

EVENT_MASKS = {"NONE": 0, "TIMER": M_TIMER, "PIN": M_PIN, "AUX": M_AUX}

STATE_COUNT = 32
SRAM_DEPTH = 512
TIMER_MAX = 0xFFF
FRAME_BITS_MAX = 31


def pack_word(
    next_state,
    err_flag=False,
    pin_cmd=PIN_HOLD,
    dtc_tap=0,
    timer_reload=0,
    datapath_op=OP_NOP,
    event_mask=0,
):
    """Pack one 32-bit SRAM word. Raises ValueError on a bad field."""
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
        (next_state << 27)
        | ((1 if err_flag else 0) << 26)
        | (pin_cmd << 23)
        | (dtc_tap << 18)
        | (timer_reload << 6)
        | (datapath_op << 3)
        | event_mask
    )


def unpack_word(word):
    """Return (next_state, err_flag, pin_cmd, dtc_tap, timer_reload, op, mask)."""
    return (
        (word >> 27) & 0x1F,
        (word >> 26) & 0x1,
        (word >> 23) & 0x7,
        (word >> 18) & 0x1F,
        (word >> 6) & 0xFFF,
        (word >> 3) & 0x7,
        word & 0x7,
    )


class Lane:
    """One Zero-Fetch Timed Mealy Lane, v3.1.

    Each :meth:`step` is one clock cycle. Inputs are read at the start of the
    cycle; state, pin, datapath and mask updates land on the clock edge.

    ``error_count`` counts executed words with err_flag=1. ``err_flag`` is
    sticky until the lane is reset.
    """

    __slots__ = (
        "sram",
        "state",
        "timer",
        "bit_cnt",
        "tx_shreg",
        "rx_shreg",
        "crc",
        "mask",
        "pin_level",
        "cycle",
        "tx_fifo",
        "rx_fifo",
        "transitions",
        "state_visits",
        "error_count",
        "err_flag",
        "tx_underflows",
        "floating_inputs",
        "cfg_init_state",
        "cfg_init_mask",
        "cfg_frame_bits",
        "cfg_shift_msb_first",
        "idle_pin",
        "_last_in",
        "_glitch",
        "_ext_sync",
    )

    def __init__(
        self,
        sram,
        cfg_init_state=0,
        cfg_init_mask=0,
        cfg_frame_bits=8,
        cfg_shift_msb_first=False,
        idle_pin=1,
    ):
        if len(sram) != SRAM_DEPTH:
            raise ValueError(f"SRAM must have {SRAM_DEPTH} words, got {len(sram)}")
        if not 0 <= cfg_init_state < STATE_COUNT:
            raise ValueError(f"cfg_init_state out of range: {cfg_init_state}")
        if not 0 <= cfg_init_mask <= 7:
            raise ValueError(f"cfg_init_mask out of range: {cfg_init_mask}")
        if not 1 <= cfg_frame_bits <= FRAME_BITS_MAX:
            raise ValueError(
                f"cfg_frame_bits out of range 1..{FRAME_BITS_MAX}: {cfg_frame_bits}"
            )
        self.sram = list(sram)
        self.state = cfg_init_state
        self.timer = 0
        self.bit_cnt = 0
        self.tx_shreg = 0
        self.rx_shreg = 0
        self.crc = 0xFFFF
        self.mask = cfg_init_mask
        if idle_pin is None:
            self.pin_level = None
        else:
            self.pin_level = 1 if idle_pin else 0
        self.cycle = 0
        self.tx_fifo = deque()
        self.rx_fifo = deque()
        self.transitions = []
        self.state_visits = [0] * STATE_COUNT
        self.error_count = 0
        self.err_flag = False
        self.tx_underflows = 0
        self.floating_inputs = 0
        self.cfg_init_state = cfg_init_state
        self.cfg_init_mask = cfg_init_mask
        self.cfg_frame_bits = cfg_frame_bits
        self.cfg_shift_msb_first = bool(cfg_shift_msb_first)
        self.idle_pin = self.pin_level
        self._last_in = 1 if self.pin_level is None else self.pin_level
        self._glitch = False
        self._ext_sync = False

    # ------------------------------------------------------------ stimulus
    def inject_glitch(self, on=True):
        self._glitch = bool(on)

    def inject_ext_sync(self, on=True):
        self._ext_sync = bool(on)

    # ------------------------------------------------------------ datapath
    def _frame_mask(self):
        return (1 << self.cfg_frame_bits) - 1

    def _tx_bit(self):
        if self.cfg_shift_msb_first:
            return (self.tx_shreg >> (self.cfg_frame_bits - 1)) & 1
        return self.tx_shreg & 1

    def _shift_in(self, bit):
        if self.cfg_shift_msb_first:
            self.rx_shreg = ((self.rx_shreg << 1) | bit) & 0xFFFFFFFF
        else:
            self.rx_shreg = ((self.rx_shreg >> 1) | (bit << 31)) & 0xFFFFFFFF

    def _shift_out(self):
        if self.cfg_shift_msb_first:
            self.tx_shreg = (self.tx_shreg << 1) & 0xFFFFFFFF
        else:
            self.tx_shreg = (self.tx_shreg >> 1) & 0xFFFFFFFF

    def _extract_frame(self):
        mask = self._frame_mask()
        if self.cfg_shift_msb_first:
            return self.rx_shreg & mask
        return (self.rx_shreg >> (32 - self.cfg_frame_bits)) & mask

    def _extract_guarded_frame(self):
        mask = self._frame_mask()
        if self.cfg_shift_msb_first:
            return (self.rx_shreg >> 1) & mask
        return (self.rx_shreg >> (31 - self.cfg_frame_bits)) & mask

    # ------------------------------------------------------------ one cycle
    def step(self, pin_in):
        """Run one clock cycle. Returns the output pin after the clock edge."""
        if pin_in is None:
            pin_in = 1
            self.floating_inputs += 1
        else:
            pin_in = 1 if pin_in else 0

        event = self._select_event(pin_in)
        return self._execute(pin_in, event)

    def _select_event(self, pin_in, fast=False):
        last = self._last_in
        self._last_in = pin_in
        rise = pin_in and not last
        fall = last and not pin_in

        due = self.timer <= (0 if fast else 1)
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
            if due and (mask & M_TIMER):
                event = E_TIMER_LAST_BIT
        elif due and (mask & M_TIMER):
            event = E_TIMER_EXPIRED

        if event == E_NONE:
            if self.tx_fifo and (mask & M_AUX):
                event = E_FIFO_TX_READY
            elif self._glitch and (mask & M_AUX):
                event = E_GLITCH_OR_SKEW
            elif self._ext_sync and (mask & M_AUX):
                event = E_EXT_SYNC

        return event

    def _buffer_edges(self, queue, busy, sample, event):
        """Retain the original level and direction until an issue slot opens."""
        chosen = queue.popleft() if queue and not busy else None
        if event in (E_PIN_RISE, E_PIN_FALL) and (busy or chosen is not None):
            if len(queue) == 2:
                self.err_flag = True
            else:
                queue.append((sample, event))
        return chosen if chosen is not None else (sample, event)

    def _execute(self, pin_in, event, word=None):
        cycle = self.cycle
        self.state_visits[self.state] += 1

        if event == E_NONE:
            # Hardware hold: no SRAM read; timer has already decremented.
            self._glitch = False
            self._ext_sync = False
            self.cycle = cycle + 1
            return self.pin_level

        if word is None:
            word = self.sram[(self.state << 4) | (pin_in << 3) | event]
        next_state = (word >> 27) & 0x1F
        err_flag = (word >> 26) & 1
        pin_cmd = (word >> 23) & 0x7
        tap = (word >> 18) & 0x1F
        reload = (word >> 6) & 0xFFF
        op = (word >> 3) & 0x7
        next_mask = word & 0x7

        if err_flag:
            self.error_count += 1
            self.err_flag = True

        # Pin command uses pre-edge datapath state (all updates are parallel).
        old_pin = self.pin_level
        if pin_cmd == PIN_DRIVE_0:
            new_pin = 0
        elif pin_cmd == PIN_DRIVE_1:
            new_pin = 1
        elif pin_cmd == PIN_DRIVE_TX_BIT:
            new_pin = self._tx_bit()
        elif pin_cmd == PIN_HI_Z:
            new_pin = None
        elif pin_cmd == PIN_TOGGLE:
            new_pin = 0 if old_pin == 1 else 1
        elif pin_cmd == PIN_DRIVE_CRC:
            new_pin = (self.crc >> 15) & 1
        elif pin_cmd == PIN_OPEN_DRAIN_TX:
            new_pin = 0 if self._tx_bit() == 0 else None
        else:
            new_pin = old_pin

        if new_pin != old_pin:
            self.transitions.append((cycle, tap, new_pin))

        # Datapath, also from pre-edge values.
        if op == OP_SHIFT_IN_DEC:
            self._shift_in(pin_in)
            if self.bit_cnt:
                self.bit_cnt -= 1
        elif op == OP_SHIFT_OUT_DEC:
            self._shift_out()
            if self.bit_cnt:
                self.bit_cnt -= 1
        elif op == OP_PUSH_RX:
            self.rx_fifo.append(self._extract_frame())
        elif op == OP_POP_TX_LOAD:
            if self.tx_fifo:
                self.tx_shreg = self.tx_fifo.popleft() & 0xFFFFFFFF
            else:
                self.tx_underflows += 1
        elif op == OP_LOAD_CNT:
            self.bit_cnt = self.cfg_frame_bits
        elif op == OP_SHIFT_IN_PUSH:
            self._shift_in(pin_in)
            self.rx_fifo.append(self._extract_guarded_frame())
        elif op == OP_CRC_STEP:
            bit = 0 if new_pin is None else new_pin
            mix = ((self.crc >> 15) ^ bit) & 1
            self.crc = (((self.crc << 1) & 0xFFFF) ^ (0x1021 if mix else 0))

        if reload:
            self.timer = reload

        self.state = next_state
        self.mask = next_mask
        self.pin_level = new_pin
        self._glitch = False
        self._ext_sync = False
        self.cycle = cycle + 1

        return self.pin_level

    # ------------------------------------------------------------ helpers
    def used_states(self):
        return sum(1 for v in self.state_visits if v)

    def __repr__(self):
        return (
            f"Lane(state={self.state}, timer={self.timer}, bit_cnt={self.bit_cnt}, "
            f"mask={self.mask:#05b}, pin={self.pin_level}, cycle={self.cycle}, "
            f"errors={self.error_count})"
        )
