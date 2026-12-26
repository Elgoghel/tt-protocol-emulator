// Run every protocol session of Signal Lab on the packaged V2 WASM. Then replay the
// decompiled Verilog in Icarus against the chip's own pins, clock by clock.
//   node verification/arena_protocols.cjs [SEED] [--native]
// --native also replays each clock on native Verilator (python -m sim.fastpins).
const fs=require('node:fs'),os=require('node:os'),path=require('node:path'),{spawnSync}=require('node:child_process');
const here=p=>path.join(__dirname,p),read=p=>fs.readFileSync(here(p),'utf8');
const source=['arena/learner.js','arena/driver.js','arena/protocol.js'].map(read).join('\n').replace('"use strict";','');
const lab=new Function(source+'\nreturn {rtlDriver,protocolSuite,protocolVerilog,vcd}')();
const page=read('../docs/arena/index.html'),data=JSON.parse(page.match(/<script type="application\/json" id="data">([\s\S]*?)<\/script>/)[1]);
const need=(ok,why)=>{if(!ok)throw Error(why)};
const work=fs.mkdtempSync(path.join(os.tmpdir(),'lab-'));
function sh(tool,...args){
 const r=spawnSync(tool,args,{cwd:work,encoding:'utf8',maxBuffer:1<<28});
 need(r.status===0,tool+' '+(r.error??r.stdout.slice(-600)+r.stderr.slice(-600)));
 return r.stdout+r.stderr;
}
// Rebuild what the lane saw: pads on every clock, and host pushes into its queue.
function vectors(trace,seg,lane){
 const rows=[];let op=0;
 for(let i=seg.start;i<seg.end;i++){
  const p=trace.pins[i],ui=trace.host[i]&255,pad=p&255;
  let push=0;
  if(pad&128){if(pad&64)op=ui;else if(op===0x40+(1<<lane)){push=1;op=0}}
  rows.push(((pad&63)|push<<6|ui<<7|(p>>>8>>lane&1)<<15|(p>>>16>>lane&1)<<16).toString(16));
 }
 return rows;
}
function replay(trace,seg,index){
 const v=lab.protocolVerilog(seg,data.programs);let clocks=0;
 fs.writeFileSync(path.join(work,'dut'+index+'.v'),v.text);
 for(const m of v.modules){
  const rows=vectors(trace,seg,m.lane),tag=index+'_'+m.lane,tx=/tx_pop/.test(v.text.split('module '+m.name)[1].split('endmodule')[0]),rx=/rx_valid/.test(v.text.split('module '+m.name)[1].split('endmodule')[0]);
  fs.writeFileSync(path.join(work,'v'+tag+'.hex'),rows.join('\n')+'\n');
  fs.writeFileSync(path.join(work,'tb'+tag+'.v'),`module tb;
 reg clk=0,rst_n=0; reg [16:0] mem[0:${rows.length-1}]; reg [5:0] pads; wire pin_out,pin_oe; wire tx_pop,rx_valid; wire [7:0] rx_data;
 reg [7:0] q[0:255]; reg [7:0] wr=0,rd=0; integer i,k;
 ${m.name} dut(.clk(clk),.rst_n(rst_n),.pads(pads),${tx?'.tx_valid(wr!=rd),.tx_data(q[rd]),.tx_pop(tx_pop),':''}${rx?'.rx_valid(rx_valid),.rx_data(rx_data),':''}.pin_out(pin_out),.pin_oe(pin_oe));
 reg popped,push; reg [7:0] byte_in;
 initial begin
  $readmemh("v${tag}.hex",mem); pads=mem[0][5:0];
  for(k=0;k<4;k=k+1) begin #1 clk=1; #1 clk=0; end
  rst_n=1;
  for(i=0;i<${rows.length};i=i+1) begin
   pads=mem[i][5:0]; push=mem[i][6]; byte_in=mem[i][14:7]; #1;
   popped=${tx?'tx_pop':'0'}; clk=1; #1;
   if(popped) rd=rd+1; if(push) begin q[wr]=byte_in; wr=wr+1; end
   ${rx?'if(rx_valid) $display("RX %0d",rx_data);':''}
   if(pin_oe!==mem[i][15] || (pin_oe && pin_out!==mem[i][16])) begin $display("MISMATCH clock %0d oe %b pin %b want %b %b",i,pin_oe,pin_out,mem[i][15],mem[i][16]); $finish(0); end
   clk=0; #1;
  end
  $display("PASS"); $finish(0);
 end
endmodule
`);
  sh('iverilog','-g2005','-Wall','-Wno-timescale','-o','t'+tag,'tb'+tag+'.v','dut'+index+'.v');
  const out=sh('vvp','-N','t'+tag).trim().split('\n');
  need(out.at(-1)==='PASS',v.base+' '+m.name+': '+out.at(-1));
  if(rx)need(String(out.filter(s=>s.startsWith('RX')).map(s=>+s.slice(3)))===String(seg.wanted),m.name+' receive bytes '+out.slice(0,-1));
  clocks+=rows.length;
 }
 return clocks;
}
(async()=>{
 const seed=+(process.argv[2]??1),rtl=lab.rtlDriver(await require('./wasm/rtl_sim.js')());
 const began=Date.now(),all=await lab.protocolSuite(rtl,data.programs,{seed}),ms=Date.now()-began,trace=rtl.trace;
 const bad=all.filter(s=>!s.pass);
 need(!bad.length,'failed: '+JSON.stringify(bad.slice(0,3).map(s=>[s.kind,s.address,s.mode,s.cut,s.rate,s.ok,s.sent,s.wire,s.wanted,s.received,s.notes.map(n=>n.text)])));
 need(all.filter(s=>s.kind==='i2c').length===128&&all.filter(s=>s.kind==='spi').length===64,'missing sessions');
 console.log(`${all.length} protocol sessions, ${rtl.cycles} RTL clocks, ${ms} ms PASS`);
 let clocks=0,count=0;
 for(const seg of all){if(seg.kind==='i2c'&&seg.address%9)continue;clocks+=replay(trace,seg,count++);}
 console.log(`${count} sessions of decompiled Verilog match the chip's pins on ${clocks} clocks in Icarus PASS`);
 const tops=[...new Set(all.map(s=>s.kind+(s.mode??s.rate??'')))].map(k=>all.find(s=>s.kind+(s.mode??s.rate??'')===k));
 for(const s of tops){
  const v=lab.protocolVerilog(s,data.programs);fs.writeFileSync(path.join(work,'y.v'),v.text);
  for(const m of v.modules)sh('yosys','-q','-p',`read_verilog y.v; synth -top ${m.name}; check -assert; select -assert-none t:$_DLATCH_*`);
 }
 console.log(`${tops.length} programs synthesize in Yosys with no latches PASS`);
 if(process.argv.includes('--native')){
  const rows=new Uint32Array(rtl.cycles-6+2);rows[0]=rtl.cycles-6;
  for(let i=6;i<rtl.cycles;i++)rows[i-5]=(trace.host[i]&255)|(trace.pins[i]&255)<<8|65536;
  const r=spawnSync(here('../build/fast_stride/Vchip.exe'),[],{input:Buffer.from(rows.buffer),maxBuffer:1<<28});
  need(r.status===0,'native simulator');let differ=0;
  for(let i=6;i<rtl.cycles;i++)if((r.stdout.readUInt32LE(4*(i-6))&0xffffff)!==trace.pins[i]>>>8)differ++;
  need(!differ,'native differs on '+differ+' clocks');
  console.log(`${rtl.cycles-6} clocks identical on native Verilator built from src PASS`);
 }
 fs.rmSync(work,{recursive:true});
})().catch(e=>{console.error(e,work);process.exitCode=1});
