"""Host packet encoding. Each tuple is (command qualifier, ui_in byte).
Assert uio[7] for every transfer and put the qualifier on uio[6].
"""
from .table_asm import Table


def packet(op, lanes=0, payload=b''):
    if not (0 <= op <= 15 and 0 <= lanes <= 15):
        raise ValueError("invalid opcode or lane mask")
    return [(1, (op << 4) | lanes)] + [(0, b) for b in payload]


def eq(seed, budget, poly=0xb400, *, enable=True, paced=False):
    if not 1 <= seed <= 65535:
        raise ValueError("nonzero 16-bit seed required")
    return packet(13, int(enable) | int(paced) << 1,
                  b''.join(v.to_bytes(2,'little') for v in (seed,poly,budget)))


def link(lanes, *, fast=False, emit=False, sources=0):
    if not 0 <= sources <= 15:
        raise ValueError("invalid source mask")
    return packet(12, lanes, bytes([sources << 2 | int(emit) << 1 | int(fast)]))


def hot_word(lanes, slot, key, word, valid=True):
    if not (0 <= slot < 4 and 0 <= key < 512):
        raise ValueError("bad CAM address")
    header = slot << 10 | int(valid) << 9 | key
    return packet(7, lanes, header.to_bytes(2, 'little') + word.to_bytes(4, 'little'))


def write_word(lanes, address, word):
    if not 0 <= address < 512:
        raise ValueError("address must fit nine bits")
    return packet(3, lanes, address.to_bytes(2, 'little') + word.to_bytes(4, 'little'))


def configure(lanes, *, state=0, mask=0, bits=8, msb=False, idle=1,
              drive=True, oracle=False, source=0, cs=False, split=False):
    if not (0 <= state < 32 and 0 <= mask < 8 and 1 <= bits <= 31 and 0 <= source < 4):
        raise ValueError("invalid lane configuration")
    if idle not in (0, 1, None):
        raise ValueError("idle must be 0, 1 or None")
    cfg = (state | mask << 5 | bits << 8 | int(msb) << 13 | int(idle == 1) << 14
           | int(idle is None) << 15 | int(drive) << 16 | int(oracle) << 17
           | source << 18 | int(cs) << 20 | int(split) << 21)
    return packet(2, lanes, cfg.to_bytes(3, 'little'))


def load_table(lanes, table):
    if len(table.words) != 512:
        raise ValueError("full SRAM image required")
    for addr, word in enumerate(table.words):
        yield from write_word(lanes, addr, word)


def spi_clock(bit_cycles):
    """Companion SCLK table for the existing Mode 0 data table."""
    if not 6 <= bit_cycles <= 4095:
        raise ValueError("each half period must be at least three clocks")
    t = Table("sclk")
    t.add_rule("IDLE", "FIFO_TX_READY", "LOAD", op="POP_TX_LOAD", mask="TIMER")
    t.add_rule("LOAD", "TIMER_LAST_BIT", "S0", pin_cmd="DRIVE_0",
               timer_reload=(bit_cycles + 1)//2, mask="TIMER")
    for bit in range(8):
        t.add_rule(f"S{bit}", "TIMER_LAST_BIT", f"D{bit}", pin_cmd="DRIVE_1",
                   timer_reload=bit_cycles//2, mask="TIMER")
        t.add_rule(f"D{bit}", "TIMER_LAST_BIT", f"S{bit+1}" if bit < 7 else "CLOSE",
                   pin_cmd="DRIVE_0", timer_reload=(bit_cycles+1)//2 if bit < 7 else 0,
                   mask="TIMER")
    t.add_rule("CLOSE", "TIMER_LAST_BIT", "IDLE", mask="AUX")
    return t.compile()


def compact_config(lane, table, *, initial, restart, clock, sample, trigger,
                   level=1, hold=False, qualify=False, arm=None, duplex=False,
                   compare=None, enable_on_abort=False, stream=True, hot=()):
    """Halt-only CSR packet builder. Pin numbers are UIO indexes."""
    from compiler.slice6 import csr
    if (any(p not in range(8) for p in (clock, sample, trigger)) or
            lane not in range(4) or level not in (0,1) or arm not in (0,1,None)):
        raise ValueError("bad selector")
    start,s = table.blocks[initial]
    abort,a = table.blocks[restart]
    ctrl = (3 | level<<2 | hold<<3 | qualify<<4 | int(arm is not None)<<5 |
            (arm or 0)<<6 | stream<<7)
    flags = (sample | duplex<<4 | enable_on_abort<<6)
    value,mask = (0,0) if compare is None else compare
    if compare is not None:
        flags |= 40
    config = bytes([ctrl, clock | trigger<<3, start&255, abort&255,
                    (start>>8) | s<<1 | (abort>>8)<<3 | a<<4, flags, value, mask])
    result = []
    for j,x in enumerate(config):
        result += csr(lane,52+j,x)
    keys = list(hot)
    if len(keys)>4 or len(set(keys))!=len(keys):
        raise ValueError("hot set exceeds CAM or duplicates an entry")
    for j in range(4):
        result += (hot_word(1<<lane,j,keys[j],table.entries[keys[j]]) if j<len(keys)
                   else hot_word(1<<lane,j,0,0,False))
    for k,v in sorted(table.entries.items()):
        result += write_word(1<<lane,k,v)
    return result
