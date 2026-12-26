// The whole bench on one timeline: both Pico UF2 images, the FPGA top in
// lockstep with the ASIC RTL, the EEPROM, the flash and a 24 MS/s analyzer.
// Three independent clocks. TCP ports stand in for the USB serial ports.
//   node system.js [--port 7000] [--host-ppm 30] [--target-ppm -20] [--phase 0] [--clk-div 1]
// base+0 FPGA UART, +1 target, +2 host, +3 control.
import { readFileSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:net';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
import { parseArgs } from 'node:util';
import { Pico } from './pico.js';
import { Net } from './nets.js';
import { Eeprom, Flash } from './parts.js';

const here = dirname(fileURLToPath(import.meta.url)), bench = join(here, '../..');
const { values: opt } = parseArgs({ options: {
  port: { type: 'string', default: '7000' }, 'host-ppm': { type: 'string', default: '30' },
  'target-ppm': { type: 'string', default: '-20' }, phase: { type: 'string', default: '0' },
  tied: { type: 'boolean', default: false }, uf2: { type: 'string', default: join(bench, 'prebuilt') }, 'clk-div': { type: 'string', default: '1' },
  bootrom: { type: 'string', default: join(here, '../build/bootrom.ts') } } });

let quietAfter = 0;
const wake = () => { quietAfter = host.now + 3e6; };
const chip = createRequire(import.meta.url)(join(here, '../build', opt['clk-div'] === '1' ? 'system-10' : `system-10-div${opt['clk-div']}`, 'pair.node'));
const source = readFileSync(opt.bootrom, 'utf8');
const bootrom = new Uint32Array(source.slice(source.indexOf('[')).match(/0x[0-9a-f]+/gi).map(Number));
const picos = {
  target: new Pico('target', join(opt.uf2, 'pico_target.uf2'), bootrom, +opt['target-ppm']),
  host: new Pico('host', join(opt.uf2, 'pico_host.uf2'), bootrom, +opt['host-ppm']),
};

// ---- copper, from the same table as WIRING_MAP.md --------------------------
const wiring = JSON.parse(readFileSync(join(bench, 'wiring.json')));
const nets = {}, byGpio = { host: [], target: [] }, byUio = [];
let bench_clk;
for (const w of wiring.nets) {
  const net = nets[w.net] = new Net(w.net, w.pull ? 1 : 0);
  net.la = w.la;
  for (const p of ['host', 'target']) if (w.ends[p]) byGpio[p].push([+w.ends[p].slice(2), net]);
  for (const f of w.ends.fpga ?? []) {
    if (f === 'bench_clk') bench_clk = net; else byUio[+f[4]] = net;
  }
}
const eeprom = new Eeprom(nets.SDA, nets.SCL);
const flash = new Flash(nets.FLASH_CS_N, nets.SCLK, nets.MOSI, nets.MISO);

function picoOutputs(p) {
  p.changed = false; wake();
  for (const [gpio, net] of byGpio[p.name]) net.drive(p.name, !!(p.oe >> gpio & 1), p.out >> gpio & 1, p.now);
  eeprom.update(p.now); flash.update(p.now);
}
function levels(p) {
  let v = 0;
  for (const [gpio, net] of byGpio[p.name]) v |= net.level << gpio;
  return v;
}

// ---- FPGA: 8 ns pad-to-pad ------------------------------------------
const HALF = 500 / 27 * opt['clk-div'], PAD = 8;
let edge = HALF + +opt.phase, high = false, padsOut = [], lastPins = -1;
function fpgaEdge() {
  let pads = 0, pins;
  if (!high) {
    for (let i = 0; i < 6; i++) pads |= byUio[i].level << i;
    pins = chip.rise(pads);
  } else pins = chip.fall();
  high = !high;
  if (pins !== lastPins) padsOut.push([edge + PAD, pins]);
  lastPins = pins;
  edge += HALF;
}
function fpgaPads(t, pins) {
  for (let i = 0; i < 6; i++) byUio[i].drive(`uio${i}`, !!(pins >> 6 + i & 1), pins >> i & 1, t);
  bench_clk.drive('fpga', true, pins >> 12 & 1, t);
}

// ---- time ------------------------------------------------------------------
const { host, target } = picos;
function advance(until) {
  while (host.now < until || target.now < until) {
    const p = host.now <= target.now ? host : target;
    while (edge <= p.now) {
      while (padsOut.length && padsOut[0][0] <= edge) fpgaPads(...padsOut.shift());
      fpgaEdge();
    }
    while (padsOut.length && padsOut[0][0] <= p.now) fpgaPads(...padsOut.shift());
    p.tick(levels(p));
    if (p.changed) picoOutputs(p);
  }
}

// ---- analyzer: 8 channels at 24 MS/s ----------------------------------------
let armed = null;
function capture(path) {
  const n = Math.floor((host.now - armed) * 24e6 / 1e9), data = new Uint8Array(n);
  for (const net of Object.values(nets)) {
    if (net.la === undefined) continue;
    let level = net.before, k = 0;
    for (let i = 0; i < n; i++) {
      const t = armed + i * 1e9 / 24e6;
      while (k < net.log.length && net.log[k][0] <= t) level = net.log[k++][1];
      data[i] |= level << net.la;
    }
  }
  writeFileSync(path, data);
  armed = null;
  return n;
}
function arm() {
  armed = host.now;
  for (const net of Object.values(nets)) { net.log.length = 0; net.before = net.level; }
}

// ---- ports. Simulated time stops when nothing has moved for a while. --------


function serve(offset, attach) { createServer((s) => { s.setNoDelay(); attach(s); }).listen(+opt.port + offset, '127.0.0.1'); }
const out = { fpga: null, target: null, host: null };
serve(0, (s) => { out.fpga = s; s.on('data', (b) => { for (const x of b) chip.send(x); wake(); }); });
for (const [i, name] of [[1, 'target'], [2, 'host']])
  serve(i, (s) => {
    out[name] = s; picos[name].received.length = 0;
    const queue = [];
    s.on('data', (b) => { queue.push(...b); wake(); });
    picos[name].feed = () => {
      while (queue.length && picos[name].cdc.txFIFO.itemCount < 500) picos[name].cdc.sendSerialByte(queue.shift());
      return queue.length + picos[name].cdc.txFIFO.itemCount;
    };
  });
serve(3, (s) => {
  let text = '';
  s.on('data', (b) => {
    text += b;
    for (let i; (i = text.indexOf('\n')) >= 0; text = text.slice(i + 1)) {
      const [cmd, arg] = text.slice(0, i).split(' ');
      let r = 'ok';
      if (cmd === 'arm') arm();
      else if (cmd === 'save') r = `ok ${capture(arg)}`;
      else if (cmd === 'stat') r = `ok ns ${host.now.toFixed(0)} compared ${chip.compared()} pages ${eeprom.pages}`;
      else if (cmd === 'cut') { nets.MISO.drive('target', false, 0, host.now); byGpio.target = byGpio.target.filter(([, n]) => n !== nets.MISO); }
      else if (cmd === 'quit') process.exit(0);
      else r = 'err';
      s.write(r + '\n');
    }
  });
});

function loop() {
  for (let k = 0; k < 20; k++) {
    if (host.now >= quietAfter && host.ready && target.ready) break;
    if (host.now > 2e9 && !(host.ready && target.ready)) throw new Error('USB never enumerated');
    advance(host.now + 20e3);
    let sent = [];
    for (let b; (b = chip.recv()) >= 0;) sent.push(b);
    if (sent.length) { wake(); out.fpga?.write(Buffer.from(sent)); }
    for (const p of [target, host]) {
      if (p.received.length) { wake(); out[p.name]?.write(Buffer.from(p.received.splice(0))); }
      if (p.feed?.()) wake();
    }
    if (armed === null) for (const net of Object.values(nets)) net.log.length = 0;
  }
  if (host.ready && target.ready && !announced) { announced = true; console.log(`ready ${(host.now / 1e6).toFixed(1)} ms`); wake(); }
  host.now < quietAfter || !announced ? setImmediate(loop) : setTimeout(loop, 1);
}
if (opt.tied) process.stdin.on('end', () => process.exit()).resume();     // die with the caller
let announced = false;
loop();
