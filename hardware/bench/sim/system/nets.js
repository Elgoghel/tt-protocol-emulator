// Wires. Every net resolves its enabled drivers. Two that disagree is a short
// on real copper, so it is an error here, whatever the logic would have done.
export class Net {
  constructor(name, pull) {
    this.name = name; this.pull = pull; this.drivers = new Map();
    this.level = pull; this.log = []; this.fight = 0;
  }
  drive(who, enabled, value, t) {
    if (enabled) this.drivers.set(who, value); else this.drivers.delete(who);
    let level = -1;
    for (const v of this.drivers.values()) {
      if (level >= 0 && v !== level) this.short(t);
      level = level < 0 ? v : level & v;
    }
    if (level < 0) level = this.pull;
    if (level !== this.level) { this.level = level; this.log.push([t, level]); }
  }
  short(t) {
    const who = [...this.drivers].map(([k, v]) => `${k}=${v}`).join(' ');
    throw new Error(`short on ${this.name} at ${t.toFixed(0)} ns: ${who}`);
  }
}
