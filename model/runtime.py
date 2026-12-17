"""Cycle model for the two-cycle macro pipeline and synchronous witness."""
from collections import deque
from .transducer_sim import Lane, E_NONE, PIN_HOLD, OP_PUSH_RX, OP_SHIFT_IN_PUSH, OP_POP_TX_LOAD


class RuntimeLane(Lane):
    def __init__(self, *args, cfg_oracle_mode=False, cfg_drive=True, **kwargs):
        super().__init__(*args, **kwargs)
        self.cfg_oracle_mode = cfg_oracle_mode
        self.cfg_drive = cfg_drive
        self.sync = [1, 1]
        self.edge_queue = deque()
        self.pending = None
        self.checking = False
        self.witness = None

    @property
    def pin_oe(self):
        return self.cfg_drive and not self.cfg_oracle_mode and self.pin_level is not None

    def step(self, observe, tx=None, pop=False, stimulus=None):
        """Call on each rising edge after GO. A TX push enters after event selection."""
        level = observe if stimulus is None else stimulus
        sample, self.sync = self.sync[0], [self.sync[1], int(level)]
        cycle, state = self.cycle, self.state
        selected = self._select_event(sample)
        sample, selected = self._buffer_edges(self.edge_queue, self.pending is not None,
                                              sample, selected)
        event = E_NONE
        if self.pending is None:
            if selected:
                self.pending = (cycle + 2, sample, selected)
        elif cycle == self.pending[0]:
            _, sample, event = self.pending
            self.pending = None

        word = self.sram[(state << 4) | (sample << 3) | event] if event else 0
        op = (word >> 3) & 7
        full = len(self.tx_fifo) == 8
        empty = not self.rx_fifo
        overflow = len(self.rx_fifo) == 8 and op in (OP_PUSH_RX, OP_SHIFT_IN_PUSH)
        if overflow or (op == OP_POP_TX_LOAD and not self.tx_fifo):
            self.err_flag = True
        self._execute(sample, event)
        if overflow:
            self.rx_fifo.pop()
        if pop and not empty:
            self.rx_fifo.popleft()
        if tx is not None and not full:
            self.tx_fifo.append(tx & 255)
        if (word >> 6) & 4095:
            self.timer = max(0, self.timer - 2)
        if ((word >> 23) & 7) != PIN_HOLD:
            self.checking = self.pin_level is not None
        if (self.cfg_oracle_mode and self.checking and self.witness is None
                and self.pin_level != observe):
            self.witness = ((cycle & 65535) << 16 | state << 11 | event << 8
                            | self.pin_level << 7 | int(observe) << 6)
        return self.pin_level if self.pin_oe else None
