// One RP2040 running a real UF2, one system clock per call to tick().
// rp2040js executes the CPU and the PIO instructions. Its own PIO loop is not
// tied to CPU time and ignores delays and clock dividers, so this class
// schedules the state machines itself and adds the two-stage input synchronizer.
import { readFileSync } from 'node:fs';
import { Simulator, USBCDC, ConsoleLogger, LogLevel } from 'rp2040js';

export class Pico {
  constructor(name, uf2, bootrom, ppm) {
    this.name = name;
    this.ppm = ppm;
    this.now = 0;
    const { clock, rp2040 } = new Simulator();
    this.clock = clock;
    this.mcu = rp2040;
    this.mcu.logger = new ConsoleLogger(LogLevel.Error);
    this.mcu.loadBootrom(bootrom);
    const image = readFileSync(uf2);
    for (let at = 0; at < image.length; at += 512) {
      const addr = image.readUInt32LE(at + 12), n = image.readUInt32LE(at + 16);
      if (addr >= 0x10000000 && addr < 0x11000000) this.mcu.flash.set(image.subarray(at + 32, at + 32 + n), addr - 0x10000000);
    }
    this.mcu.core.PC = 0x10000000;
    this.mcu.onBreak = () => { throw new Error(`${name}: breakpoint or panic`); };
    this.busy = 0;
    this.sms = [];
    for (const pio of this.mcu.pio) {
      pio.run = () => {};
      for (const m of pio.machines) {
        this.sms.push({ m, pio, due: 0, late: 0 });
        // Changing a FIFO join bit empties both FIFOs. rp2040js 1.4.4 does not
        // model that, and pio_sm_clear_fifos depends on it.
        let ctrl = m.shiftCtrl;
        Object.defineProperty(m, 'shiftCtrl', { get: () => ctrl, set: (v) => {
          if ((v ^ ctrl) >>> 30) { m.rxFIFO.reset(); m.txFIFO.reset(); }
          ctrl = v;
        } });
      }
    }
    this.out = 0; this.oe = 0; this.changed = false;
    this.pullups = 0; this.pulldowns = 0;
    this.raw = 0; this.s1 = 0; this.seen = 0; this.settled = false;
    this.mcu.gpio.forEach((pin, i) => pin.addListener(() => this.refresh(i)));
    this.cdc = new USBCDC(this.mcu.usbCtrl);
    this.ready = false;
    this.cdc.onDeviceConnected = () => { this.ready = true; };
    this.received = [];
    this.cdc.onSerialData = (b) => this.received.push(...b);
  }
  refresh(i) {
    const pin = this.mcu.gpio[i], bit = 1 << i;
    const set = (word, on) => (on ? word | bit : word & ~bit);
    this.oe = set(this.oe, pin.outputEnable);
    this.out = set(this.out, pin.outputValue);
    this.changed = true;
  }
  pulls() {
    this.pullups = this.pulldowns = 0;
    this.mcu.gpio.forEach((pin, i) => {
      if (pin.pullupEnabled) this.pullups |= 1 << i;
      if (pin.pulldownEnabled) this.pulldowns |= 1 << i;
    });
  }
  // raw: net levels at this instant, one bit per GPIO.
  tick(raw) {
    this.period = 1e9 / (this.mcu.clkSys * (1 + this.ppm / 1e6));
    this.now += this.period;
    if (raw !== this.raw || !this.settled) {
      const level = this.s1;
      this.s1 = this.raw;
      this.settled = this.raw === raw && level === this.s1;
      this.raw = raw;
      let diff = level ^ this.seen;
      this.seen = level;
      for (let i = 0; diff; i++, diff >>>= 1) if (diff & 1) this.mcu.gpio[i].setInputValue(!!(level >> i & 1));
    }
    this.clock.tick(this.period);
    if (this.busy > 0) this.busy--;
    else if (!this.mcu.core.waiting) this.busy = this.mcu.core.executeInstruction() - 1;
    for (const s of this.sms) if (s.m.enabled) this.step(s);
  }
  step(s) {
    if (--s.due >= 1) return;
    const { m, pio } = s;
    const before = m.cycles;
    let used;
    if (m.waiting) {
      m.checkWait();
      if (m.waiting) used = 1;                       // still stalled
      else used = 1 + m.cycles - before;             // the wait plus its delay
    } else {
      m.updatePC = true;
      m.executeInstruction(pio.instructions[m.pc]);
      if (m.updatePC) m.nextPC();
      used = m.waiting ? 1 : m.cycles - before;
    }
    pio.checkChangedPins();
    s.due += used * (m.clockDivInt + m.clockDivFrac / 256);
  }
}
