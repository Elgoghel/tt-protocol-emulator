"""Cycle model for the two-cycle macro pipeline and synchronous witness."""
from collections import deque
from .transducer_sim import Lane, E_NONE, PIN_HOLD, OP_PUSH_RX, OP_SHIFT_IN_PUSH, OP_POP_TX_LOAD


class EqEngine:
    """Launch count includes the failing symbol. Hot/cold comparisons occur one/three clocks after launch."""
    def __init__(self,seed,budget,poly=0xb400,paced=False,spacing=3):
        self.value,self.poly,self.budget=seed,poly,budget
        self.steps=self.cooldown=self.pin=0
        self.paced=paced
        self.spacing=max(3,spacing)
        self.sent=self.halted=self.inflight=False
        self.trace=[]

    def step(self,observed,expected=None):
        comparing=(self.inflight and self.cooldown==self.spacing-3) if self.paced else self.sent
        if comparing:
            self.inflight=False
        if comparing and observed!=(self.pin if expected is None else expected):
            self.halted=True
        self.sent=not self.halted and self.steps<self.budget and not self.cooldown
        if self.sent:
            self.inflight=True
            self.pin=self.value&1
            self.value=self.value>>1 ^ (self.poly if self.pin else 0)
            self.steps+=1
            self.trace.append(self.pin)
            self.cooldown=self.spacing-1 if self.paced else 0
        elif self.cooldown:
            self.cooldown-=1
        return self.pin

    @staticmethod
    def replay(seed,steps,poly=0xb400):
        result=[]
        for _ in range(steps):
            result.append(seed&1)
            seed=(seed>>1) ^ (poly if seed&1 else 0)
        return result


class RuntimeLane(Lane):
    def __init__(self, *args, cfg_oracle_mode=False, cfg_drive=True, fast=False,
                 cam=(), emit=False, compare_retire_only=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.cfg_oracle_mode = cfg_oracle_mode
        self.cfg_drive = cfg_drive
        self.compare_retire_only = compare_retire_only
        self.fast, self.cam, self.emit = fast, tuple(cam), emit
        self.spec = None
        self.emit_sync = self.cam_hit = self.spec_hit = self.prefetch = False
        self.sync = [1, 1]
        self.edge_queue = deque()
        self.pending = None
        self.rx_commit = None
        self.rx_storage = [None] * 8
        self.rx_read = self.rx_write = 0
        self.tap_q = 0
        self.checking = False
        self.witness = None
        self.retire_fault = False

    @property
    def pin_oe(self):
        return self.cfg_drive and not self.cfg_oracle_mode and self.pin_level is not None

    def step(self, observe, tx=None, pop=False, stimulus=None, token=False, direct=False):
        """Call on each rising edge after GO. A TX push enters after event selection."""
        level = observe if stimulus is None else stimulus
        sample, self.sync = self.sync[0], [self.sync[1], int(level)]
        if direct:
            sample = int(level)
        self.inject_ext_sync(token)
        if self.rx_commit is not None:
            addr, value = self.rx_commit
            self.rx_storage[addr] = value
            self.rx_commit = None
        before = self.timer
        timer_is_zero, timer_is_two = before == 0, before == 2
        cycle, state = self.cycle, self.state
        selected = self._select_event(sample, self.fast)
        sample, selected = self._buffer_edges(self.edge_queue, self.pending is not None,
                                              sample, selected)
        event = E_NONE
        key = state << 4 | sample << 3 | selected
        word = 0
        self.cam_hit = self.spec_hit = self.prefetch = False
        self.request = False
        self.address = key
        if self.pending is None and selected:
            hot = next((v for k, v in self.cam if k == key), None)
            if hot is not None:
                word, event, self.cam_hit = hot, selected, True
            elif self.spec == (cycle, key) and timer_is_zero:
                word, event, self.spec_hit = self.sram[key], selected, True
            else:
                self.pending = (cycle + 2, sample, selected, self.sram[key])
                self.request = True
            self.spec = None
        elif self.pending and cycle == self.pending[0]:
            _, sample, event, word = self.pending
            self.pending = None
        elif self.pending is None and self.fast and timer_is_two and self.mask & 1:
            self.prefetch = self.request = True
            self.address = state << 4 | sample << 3 | (1 if self.bit_cnt else 5)
            self.spec = (cycle + 2, self.address)
        elif self.spec and ((self.spec[1] >> 3 & 1) != sample or cycle >= self.spec[0]):
            self.spec = None
        if event:
            self.tap_q = word >> 18 & 31
        self.retired = event
        self.emit_sync = self.emit and bool(event)
        op = (word >> 3) & 7
        full = len(self.tx_fifo) == 8
        empty = not self.rx_fifo
        overflow = len(self.rx_fifo) == 8 and op in (OP_PUSH_RX, OP_SHIFT_IN_PUSH)
        if overflow or (op == OP_POP_TX_LOAD and not self.tx_fifo):
            self.err_flag = True
        self._execute(sample, event, word)
        if overflow:
            self.rx_fifo.pop()
        elif op in (OP_PUSH_RX, OP_SHIFT_IN_PUSH):
            self.rx_commit = self.rx_write, self.rx_fifo[-1]
            self.rx_write = (self.rx_write + 1) % 8
        if pop and not empty:
            self.rx_fifo.popleft()
            self.rx_read = (self.rx_read + 1) % 8
        if self.rx_fifo:
            front = self.rx_storage[self.rx_read]
            if self.rx_commit and self.rx_commit[0] == self.rx_read:
                front = self.rx_commit[1]
            assert self.rx_fifo[0] == front
        if tx is not None and not full:
            self.tx_fifo.append(tx & 255)
        if (word >> 6) & 4095:
            self.timer = max(0, self.timer - (1 if self.fast else 2))
        if ((word >> 23) & 7) != PIN_HOLD:
            self.checking = self.pin_level is not None
        armed = self.cfg_oracle_mode and self.checking and self.witness is None
        mismatch = armed and self.pin_level != observe
        # The parallel RTL selector is equivalent to this same-edge predicate.
        fault_by_observation = tuple(bool(event and armed and self.pin_level != bit)
                                     for bit in (0, 1))
        self.retire_fault = fault_by_observation[int(observe)] if observe in (0, 1) else bool(event and mismatch)
        if mismatch and (not self.compare_retire_only or self.retire_fault):
            self.witness = ((cycle & 65535) << 16 | state << 11 | event << 8
                            | self.pin_level << 7 | int(observe) << 6)
        return self.pin_level if self.pin_oe else None
