// State limits and compare timing of the compiled V2 chip, measured at its pins.
// node verification/arena_limits.cjs
const fs=require('node:fs'),path=require('node:path'),here=p=>path.join(__dirname,p);
const source=fs.readFileSync(here('arena/learner.js'),'utf8').replace('"use strict";','')+
 ['driver','protocol'].map(f=>fs.readFileSync(here('arena/'+f+'.js'),'utf8')).join('\n');
const lab=new Function(source+'\nreturn {device,discover,swap,faultSites,faultWord,compareMachines,distinguish,access,rtlDriver,generator}')();
const page=fs.readFileSync(here('../docs/arena/index.html'),'utf8');
const data=JSON.parse(page.match(/<script type="application\/json" id="data">([\s\S]*?)<\/script>/)[1]);
const need=(ok,why)=>{if(!ok)throw Error(why)};
const refuses=(f,why)=>{let hit=false;try{f()}catch{hit=true}need(hit,why)};
// A ring through every state, plus random jumps. Every state is reachable and distinct.
function machine(n,seed){
 const pick=lab.generator(seed);
 for(;;){
  const m=Array.from({length:n},(_,q)=>[[(q+1)%n,pick(2)],[pick(n),pick(2)]]);
  let ok=true;
  for(let i=0;i<n&&ok;i++)for(let j=0;j<i&&ok;j++)ok=lab.distinguish(m,i,j)!==null;
  if(ok)return m;
 }
}
// Sequences of at most `length` symbols from reset that use every transition within reach.
function tour(m,length,pick){
 const left=new Set(m.flatMap((_,q)=>[2*q,2*q+1])),words=[],reach=lab.access(m);
 for(const [q,s] of reach)for(const b of [0,1]){
  if(!left.has(2*q+b)||s.length>=length)continue;
  let w=s+b,p=0;
  while(w.length<length)w+=pick(2);
  for(const x of w){left.delete(2*p+Number(x));p=m[p][x][0]}
  words.push(w);
 }
 return {words,left:left.size};
}
(async()=>{
 const chip=await require('./wasm/rtl_sim.js')(),tick=chip._tick.bind(chip);
 let flip=-1,count=0;
 chip._tick=(ui,uio,rst)=>tick(ui,count++===flip?uio^32:uio,rst);
 const rtl=lab.rtlDriver(chip);

 // Clone alone, the lab's format: one wait word and a two-word pair per state.
 rtl.boot();
 {
  const m=machine(170,5),dev=lab.device(m),{words,left}=tour(m,64,lab.generator(9)),rules=rtl.loadStride(m);
  need(!left,'some transitions are out of reach');
  need(rules.length===510&&new Set(rules.map(r=>r[0])).size===510&&rules.every(r=>r[0]<512),'layout');
  let replies=0;
  for(const w of words){
   const got=rtl.emulate(w,dev);
   dev.reset();
   for(let i=0;i<w.length;i++,replies++)need(dev.transfer(Number(w[i]))[1]===Number(got[i]),'170-state clone reply');
  }
  refuses(()=>rtl.loadStride(machine(171,5)),'171 states were accepted');
  console.log(`clone alone: 170 states in 510 words, all 340 transitions, ${replies} replies PASS. 171 needs 513 words, refused`);
 }

 // Two words per state is the least a two-way state can use. The strobe on UIO2
 // advances one symbol on every edge, so no word is spent on waiting.
 {
  const m=machine(256,7),{words,left}=tour(m,400,lab.generator(3)),out=[],send=(...x)=>x.forEach((v,i)=>out.push([i?0:1,v&255]));
  need(!left,'some transitions are out of reach');
  const c=2<<5|8<<8|1<<16;
  send(0x21,c,c>>8,c>>16);
  [1,2,0,0,2,1,0,0].forEach((x,i)=>send(0xd8,52+i,x));
  for(let k=0;k<4;k++)send(0x71,k<<10,k<<2,0,0,0,0);
  m.forEach((row,q)=>row.forEach(([next,y],b)=>{
   const a=2*q+b,w=((2*next<<23)|(1<<21)|((1+y)<<17)|2)>>>0;
   send(0x31,a,a>>8,w,w>>>8,w>>>16,w>>>24);
  }));
  rtl.reset();
  rtl.open('limit',out,0);
  let replies=0;
  for(const w of words){
   rtl.host([[1,0]],0);
   for(let k=0;k<8;k++)rtl.host([[1,0]],0);
   rtl.host([[1,0x10]],0);
   let q=0,strobe=0;
   for(let k=0;k<4;k++)rtl.pads(0);
   for(const x of w){
    let v;
    for(let k=0;k<4;k++)rtl.pads(strobe|2*x);
    strobe^=4;
    for(let k=0;k<8;k++)v=rtl.pads(strobe|2*x);
    const [next,y]=m[q][x];
    need((v&1)&&(v>>8&1)===y,`256-state table reply ${replies}`);
    q=next;replies++;
   }
  }
  console.log(`table format: 256 two-way states in 512 words, all 512 rules, ${replies} replies PASS`);
 }

 // The learner checks every guess in shadow mode, which holds 32 states.
 rtl.boot();
 {
  const m=machine(32,11),dev=lab.device(m),r=await lab.discover(rtl,dev,{random:data.random,bound:0});
  need(r.machine.length===32&&lab.compareMachines(m,r.machine).equal,'32-state discovery');
  need(!(await lab.swap(rtl,dev,r.machine,{seed:3})).mismatches,'32-state swap');
  refuses(()=>rtl.loadShadow(machine(33,11)),'33 states were accepted in shadow mode');
  console.log(`shadow mode: 32 states learned blind, checked and swapped, ${r.queries} questions PASS. 33 refused`);
 }

 // Lane 1 compares once per symbol, on the clock its rule retires. Invert the reply
 // pad for exactly one clock, at each of the 16 places in one symbol.
 {
  const m=machine(6,2),dev=lab.device(m),word='0110100110',at=6,caught=[];
  rtl.loadShadow(m);
  // One dry run finds how many ticks pass before GO.
  const base=count,dry=rtl.shadow(word,dev),go=base+dry.start-dry.from;
  need(dry.trigger<0,'healthy run');
  for(let k=0;k<16;k++){
   rtl.loadShadow(m);
   flip=count+go-base+16*at+k;
   const seg=rtl.shadow(word,dev);
   flip=-1;
   if(seg.trigger>=0){need(seg.trigger===16*at+k,'halt clock');caught.push(k)}
  }
  need(caught.join()==='3','compare clocks '+caught);
  console.log('compare point: a one-clock flip is caught on clock 3 of the 16-clock symbol, and on no other PASS');
 }
})().catch(e=>{console.error(e);process.exitCode=1});
