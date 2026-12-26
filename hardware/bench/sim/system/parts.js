// The two real chips on the breadboard, as far as the bench exercises them.
export class Eeprom {                     // AT24C256 at 0x50
  constructor(sda, scl) {
    Object.assign(this, { sda, scl, mem: new Uint8Array(32768).fill(255), ptr: 0, busyUntil: 0 });
    this.d = 1; this.c = 1; this.state = 'idle'; this.pages = 0;
  }
  release(t) { this.sda.drive('eeprom', false, 0, t); }
  update(t) {
    const d = this.sda.level, c = this.scl.level, d0 = this.d, c0 = this.c;
    this.d = d; this.c = c;
    if (c && c0 && d !== d0) {
      if (!d) { this.state = 'in'; this.n = 0; this.bits = 0; this.byte = 0; }
      else {
        if (this.state !== 'idle' && this.wrote) { this.busyUntil = t + 5e6; this.pages++; }
        this.state = 'idle';
      }
      this.wrote = false;
      this.release(t);
      return;
    }
    if (this.state === 'idle' || c === c0) return;
    if (c) {
      if (this.state === 'in' && this.bits < 8) this.byte = this.byte << 1 | d;
      if (this.state === 'out' && this.bits === 8) this.nack = d;
      this.bits++;
      return;
    }
    if (this.state === 'in') {
      if (this.bits === 8) {
        if (this.n === 0 && ((this.byte >> 1) !== 0x50 || t < this.busyUntil)) { this.state = 'idle'; return; }
        this.sda.drive('eeprom', true, 0, t);
        if (this.n === 0) this.read = this.byte & 1;
        else if (this.n === 1) this.ptr = (this.byte & 127) << 8;
        else if (this.n === 2) this.ptr |= this.byte;
        else {
          this.mem[this.ptr] = this.byte; this.wrote = true;
          this.ptr = (this.ptr & ~63) | ((this.ptr + 1) & 63);
        }
        this.n++;
      } else if (this.bits === 9) {
        this.release(t); this.bits = 0; this.byte = 0;
        if (this.read && this.n === 1) { this.state = 'out'; this.shift(t); }
      }
    } else if (this.state === 'out') {
      if (this.bits < 8) this.shift(t);
      else if (this.bits === 8) this.release(t);
      else {
        this.bits = 0; this.ptr = (this.ptr + 1) & 32767;
        if (this.nack) this.state = 'idle'; else this.shift(t);
      }
    }
  }
  shift(t) { this.sda.drive('eeprom', !(this.mem[this.ptr] >> (7 - this.bits) & 1), 0, t); }
}

export class Flash {                      // W25Q32JV, single SPI
  constructor(cs, clk, di, dout) {
    Object.assign(this, { cs, clk, di, dout, mem: new Uint8Array(4 << 20).fill(255) });
    this.s = 1; this.c = 0; this.wel = false; this.busyUntil = 0;
  }
  update(t) {
    const s = this.cs.level, c = this.clk.level, s0 = this.s, c0 = this.c;
    this.s = s; this.c = c;
    if (s) {
      if (!s0) { this.dout.drive('flash', false, 0, t); this.finish(t); }
      return;
    }
    if (s0) { this.bits = 0; this.got = []; this.byte = 0; this.reply = null; return; }
    if (c && !c0) {
      this.byte = (this.byte << 1 | this.di.level) & 255;
      if (++this.bits % 8 === 0) { this.got.push(this.byte); this.reply = this.next(t); }
    } else if (!c && c0 && this.reply !== null) {
      this.dout.drive('flash', true, this.reply >> (7 - this.bits % 8) & 1, t);
    }
  }
  next(t) {
    const g = this.got, op = g[0], n = g.length;
    if (op === 0x9f) return [0xef, 0x40, 0x16][n - 1] ?? 0;
    if (op === 0x05) return (t < this.busyUntil ? 1 : 0) | (this.wel ? 2 : 0);
    if (op === 0x03 && n >= 4) return this.mem[(g[1] << 16 | g[2] << 8 | g[3]) + n - 4 & 0x3fffff];
    return null;
  }
  finish(t) {
    const g = this.got ?? [], op = g[0], at = (g[1] << 16 | g[2] << 8 | g[3]) & 0x3fffff;
    if (this.bits % 8 || t < this.busyUntil) return;
    if (op === 0x06) this.wel = true;
    if (op === 0x04) this.wel = false;
    if (!this.wel) return;
    if (op === 0x20) { this.mem.fill(255, at & ~4095, (at & ~4095) + 4096); this.busyUntil = t + 2e6; this.wel = false; }
    if (op === 0x02) {
      g.slice(4).forEach((b, i) => { this.mem[(at & ~255) | (at + i & 255)] &= b; });
      this.busyUntil = t + 0.4e6; this.wel = false;
    }
  }
}
