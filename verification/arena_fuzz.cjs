// Blind recovery of random machines on the packaged V2 WASM, then every single
// output fault of each recovered machine. node verification/arena_fuzz.cjs SEED COUNT
const fs=require('node:fs'),path=require('node:path'),here=p=>path.join(__dirname,p);
const source=fs.readFileSync(here('arena/learner.js'),'utf8').replace('"use strict";','')+fs.readFileSync(here('arena/driver.js'),'utf8');
const lab=new Function(source+'\nreturn {device,thresholdSwitch,discover,swap,inject,faultWord,faultSites,compareMachines,rtlDriver,generator,certificate}')();
const page=fs.readFileSync(here('../docs/arena/index.html'),'utf8');
const data=JSON.parse(page.match(/<script type="application\/json" id="data">([\s\S]*?)<\/script>/)[1]);
const need=(ok,why)=>{if(!ok)throw Error(why)};
(async()=>{
 const seed=+process.argv[2],count=+process.argv[3],pick=lab.generator(seed);
 const rtl=lab.rtlDriver(await require('./wasm/rtl_sim.js')());
 let faults=0,clocks=0,most=0;
 if(seed===1){
  // The threshold switch must repeat the routed netlist's own experiment.
  const routed=JSON.parse(fs.readFileSync(here('../docs/v2/switch.json'))),dev=lab.device(lab.thresholdSwitch().table);
  const r=await lab.discover(rtl,dev,{random:data.random,bound:0});
  need(JSON.stringify(r.machine)===JSON.stringify(routed.models.at(-1)),'differs from the routed machine');
  need(r.rounds.length===4&&r.queries===343&&r.trials===325,'differs from the routed counts');
  const f=lab.inject(rtl,dev,r.machine,'0'.repeat(31)+'1011'+'011'+'10'+'1').strike();
  need(f.clock===643&&f.hex==='02836f80','differs from the routed witness');
  // Four bits depend on the bench, not the chip: this one returns pads 0 and 5 on a
  // different clock, leaves pad 1 idle and keeps lane 0's emit strobe off.
  const mask=0xdcfffeff,strip=rows=>rows.map(([t,w])=>t+','+((w&mask)>>>0)).join();
  need(strip(f.recorder)===strip(data.recorder.conversion),'recorder differs from the routed recording');
 }
 for(let k=0;k<count;k++){
  const n=1+k%8,table=Array.from({length:n},()=>[0,1].map(()=>[pick(n),pick(2)])),dev=lab.device(table);
  const r=await lab.discover(rtl,dev,{random:data.random,bound:8});
  need(lab.compareMachines(table,r.machine).equal,'wrong machine '+JSON.stringify(table));
  need(!(await lab.swap(rtl,dev,r.machine,{seed:k+1,count:16})).mismatches,'swap');
  lab.certificate(r.machine);clocks+=rtl.cycles;most=Math.max(most,r.trials);
  for(const site of lab.faultSites(r.machine)){
   const word=lab.faultWord(r.machine,site),f=lab.inject(rtl,dev,r.machine,word).strike();
   need(f.state===site.state&&f.clock===(word.length-1)*16+3&&f.expected===site.reply&&f.observed===1-site.reply,'fault '+JSON.stringify([table,site]));
   faults++;
  }
 }
 console.log(`seed ${seed}: ${count} blind machines, ${faults} faults on the exact clock, ${clocks} RTL clocks PASS`);
})().catch(e=>{console.error(e);process.exitCode=1});
