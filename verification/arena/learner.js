"use strict";
// Mealy L* over the chip's pins, ported from compiler/lstar_learner.py.
// The learner gets two callbacks: ask one question, or run the clone beside the
// device until the shadow comparator objects. It never receives the device table.
const BITS=["0","1"];

// A device is a table of [next, reply, delay] cells. Only the pins see it.
function device(table){
 let q=0,fault=null;
 return {
  reset(f=null){q=0;fault=f},
  transfer(bit){
   const [next,y,delay=1]=table[q][bit],flip=fault&&fault.state===q&&fault.bit===bit;
   q=next;
   return [delay,flip?1-y:y];
  },
  walk(word){let s=0;for(const x of word)s=table[s][x][0];return s}
 };
}

// The threshold switch from sim/threshold_switch.py, tabulated from its rules.
function thresholdSwitch(){
 const step=(phase,gain,bit)=>{
  const key={key2:[0,"key3"],key3:[1,"key4"],key4:[1,"ready"]}[phase];
  if(phase==="locked")return [bit?"key2":phase,gain,1,0];
  if(key){const ok=bit===key[0];return [ok?key[1]:"error",gain,2,Number(ok&&key[1]==="ready")]}
  if(phase==="ready")return [bit?"convert":"control",gain,1,1];
  if(phase==="control")return bit?["write",gain,2,1]:["ready",gain,2,gain];
  if(phase==="write")return ["ready",bit,2,1];
  if(phase==="convert")return bit?["error",gain,1,0]:["armed",gain,1,1];
  if(phase==="armed"&&bit)return ["ready",gain,3,gain];
  return ["error",gain,1,0];
 };
 const states=[["locked",0]],id=new Map([["locked0",0]]),table=[];
 for(const [phase,gain] of states)table.push([0,1].map(bit=>{
  const [p,g,delay,y]=step(phase,gain,bit),key=p+g;
  if(!id.has(key)){id.set(key,states.length);states.push([p,g])}
  return [id.get(key),y,delay];
 }));
 return {table,names:states.map(([p,g])=>p+(p==="locked"||p.startsWith("key")?"":" g"+g))};
}

function access(m){
 const seq=new Map([[0,""]]);
 for(const [q,s] of seq)m[q].forEach(([next],b)=>{if(!seq.has(next))seq.set(next,s+b)});
 return seq;
}
function distinguish(m,a,b){
 const todo=[[a,b,""]],seen=new Set();
 for(const [p,q,s] of todo){
  if(seen.has(p+","+q))continue;
  seen.add(p+","+q);
  for(const x of [0,1]){
   if(m[p][x][1]!==m[q][x][1])return s+x;
   todo.push([m[p][x][0],m[q][x][0],s+x]);
  }
 }
 return null;
}
// Transition cover, then every middle up to `extra` symbols, then a separating
// suffix. With extra = B - states the suite is exhaustive for devices of at
// most B states (Vasilevskii and Chow).
function suite(m,extra=0){
 const paths=[...access(m).values()],suffixes=new Set(),words=new Set();
 for(let i=0;i<m.length;i++)for(let j=0;j<i;j++)suffixes.add(distinguish(m,j,i));
 if(!suffixes.size)suffixes.add("");
 let middles=[""],ring=[""];
 for(let k=0;k<extra;k++){ring=ring.flatMap(s=>[s+0,s+1]);middles=middles.concat(ring)}
 for(const p of paths)for(const tail of ["","0","1"])for(const mid of middles)for(const s of suffixes)
  if(p+tail+mid+s)words.add(p+tail+mid+s);
 return [...words].sort();
}
// Scoring only, after learning has finished: walk both machines from reset.
function compareMachines(truth,m){
 const todo=[[0,0,""]],seen=new Set(["0,0"]);
 for(const [a,b,s] of todo)for(const x of [0,1]){
  if(truth[a][x][1]!==m[b][x][1])return {equal:false,word:s+x};
  const p=truth[a][x][0],q=m[b][x][0];
  if(!seen.has(p+","+q)){seen.add(p+","+q);todo.push([p,q,s+x])}
 }
 return {equal:true,pairs:seen.size};
}

function checkWitness(m,word,seg,period){
 let q=0;
 for(const x of word.slice(0,-1))q=m[q][x][0];
 const y=m[q][word.at(-1)][1],clock=(word.length-1)*period+3;
 const want=clock*65536+q*2048+7*256+y*128+(1-y)*64;
 if(seg.witness!==want||seg.trigger!==clock)
  throw Error("Witness 0x"+seg.witness.toString(16)+" does not match the loaded clone.");
 return {hex:seg.witness.toString(16).padStart(8,"0"),clock,state:q,event:7,expected:y,observed:1-y};
}

async function discover(rtl,dev,{random,bound=0,breathe=async()=>{},report=()=>{}}){
 const period=rtl.boot();
 report({type:"period",period});
 const cache=new Map([["",""]]),S=[""],E=[...BITS],rounds=[];
 let queries=0,trials=0;
 async function ask(word){
  if(!cache.has(word)){
   const out=rtl.query(word,dev);
   queries++;
   for(let i=1;i<=word.length;i++){
    const w=word.slice(0,i),y=out.slice(0,i);
    if(!cache.has(w))cache.set(w,y);
    else if(cache.get(w)!==y)throw Error("The device gave two answers to "+w+".");
   }
   report({type:"progress",queries,trials,word});
   await breathe();
  }
  return cache.get(word);
 }
 const row=async p=>{const r=[];for(const e of E)r.push((await ask(p+e)).slice(p.length));return r};
 const key=async p=>(await row(p)).join("|");
 async function close(){
  for(;;){
   const reps=new Map();
   for(const p of S){const k=await key(p);if(!reps.has(k))reps.set(k,p)}
   let missing=null;
   for(const p of S){for(const a of BITS)if(!reps.has(await key(p+a))){missing=p+a;break}if(missing!==null)break}
   if(missing!==null){S.push(missing);continue}
   let extra=null;
   for(const p of S){
    const q=reps.get(await key(p));
    for(const a of BITS){
     const left=await row(p+a),right=await row(q+a),i=left.findIndex((v,j)=>v!==right[j]);
     if(i>=0){extra=a+E[i];break}
    }
    if(extra)break;
   }
   if(extra){E.push(extra);continue}
   const ids=new Map([...reps.keys()].map((k,i)=>[k,i])),m=[];
   for(const p of reps.values()){
    const cells=[];
    for(const a of BITS)cells.push([ids.get(await key(p+a)),Number((await ask(p+a)).at(-1))]);
    m.push(cells);
   }
   return m;
  }
 }
 for(let round=1;round<=31;round++){
  const m=await close(),from=rtl.cycles;
  report({type:"guess",round,states:m.length,queries,machine:m});
  rtl.loadShadow(m);
  const structured=suite(m,Math.max(0,bound-m.length));
  let failure=null,used=0;
  for(const word of [...random,...structured]){
   trials++;used++;
   const seg=rtl.shadow(word,dev);
   if(seg.trigger>=0){
    const cut=word.slice(0,Math.floor(seg.trigger/period)+1);
    failure={word:cut,seg,...checkWitness(m,cut,seg,period)};
    break;
   }
   report({type:"progress",queries,trials});
   await breathe();
  }
  const entry={round,states:m.length,queries,trials:used,clocks:rtl.cycles-from,failure};
  rounds.push(entry);
  if(!failure){
   if(rtl.coverage()!==2**m.length-1)throw Error("The clone's coverage bitmap has unvisited states.");
   report({type:"round",...entry});
   return {period,machine:m,queries,trials,rounds,bound,structured:structured.length};
  }
  // Ask for the failing prefix again from reset before trusting the witness.
  if(Number((await ask(failure.word)).at(-1))!==failure.observed)
   throw Error("Replaying the counterexample gave a different answer.");
  report({type:"round",...entry});
  const size=S.length;
  for(let i=1;i<=failure.word.length;i++)if(!S.includes(failure.word.slice(0,i)))S.push(failure.word.slice(0,i));
  if(S.length===size)throw Error("The counterexample did not refine the table.");
 }
 throw Error("The device needs more than 31 learning rounds.");
}

function generator(seed){
 let s=seed>>>0||1;
 return n=>{s^=s<<13;s>>>=0;s^=s>>>17;s^=s<<5;s>>>=0;return s%n};
}
// States that can never leave. Random traffic gets stuck there, so most of the
// fresh transactions are steered around them using the learned machine.
const traps=m=>new Set(m.flatMap((row,q)=>row.every(([next])=>next===q)?[q]:[]));
function freshWords(m,count,length,seed){
 const pick=generator(seed),dead=traps(m),words=new Set();
 for(let guard=0;words.size<count&&guard<count*20;guard++){
  let q=0,s="";
  for(let i=0;i<length;i++){
   let b=pick(2);
   if(words.size%4&&dead.has(m[q][b][0])&&!dead.has(m[q][1-b][0]))b=1-b;
   s+=b;q=m[q][b][0];
  }
  words.add(s);
 }
 return [...words];
}
async function swap(rtl,dev,m,{seed,count=64,length=31,breathe=async()=>{}}){
 const rules=rtl.loadStride(m),words=freshWords(m,count,length,seed);
 let mismatches=0;
 for(const word of words){
  const got=rtl.emulate(word,dev);
  dev.reset();
  for(let i=0;i<word.length;i++)if(dev.transfer(Number(word[i]))[1]!==Number(got[i]))mismatches++;
  await breathe();
 }
 return {words:rules.length,transactions:words.length,symbols:words.length*length,mismatches,seed};
}

// One-bit faults the clone can detect: every learned transition's reply.
function faultSites(m){
 const paths=access(m);
 return m.flatMap((row,q)=>row.map(([,y],bit)=>({state:q,bit,reply:y,path:paths.get(q)})));
}
// Healthy traffic that avoids the faulty transition, then one step through it.
function faultWord(m,site){
 const pick=generator(977+64*site.state+site.bit),dead=traps(m);
 let q=0,s="";
 const go=b=>{s+=b;q=m[q][b][0]};
 const route=from=>{
  const seen=new Map([[from,""]]);
  for(const [p,path] of seen)for(const b of [0,1]){
   if(p===site.state&&b===site.bit)continue;
   if(!seen.has(m[p][b][0]))seen.set(m[p][b][0],path+b);
  }
  return seen.get(site.state);
 };
 for(let i=0;i<30;i++){
  const legal=[0,1].filter(b=>!(q===site.state&&b===site.bit)&&!dead.has(m[q][b][0])&&
   route(m[q][b][0])!==undefined);
  if(!legal.length)break;
  go(legal[pick(legal.length)]);
 }
 for(const b of route(q)??"")go(Number(b));
 return s+site.bit;
}
function inject(rtl,dev,m,word){
 const run=fault=>{rtl.loadShadow(m);return rtl.shadow(word,dev,{kind:fault?"fault":"control",fault,record:true})};
 const control=run(null);
 if(control.trigger>=0)throw Error("The healthy control run raised a mismatch.");
 return {control,strike(){
  const site={state:dev.walk(word.slice(0,-1)),bit:Number(word.at(-1))},seg=run(site);
  if(seg.trigger<0)throw Error("The shadow lane missed the fault.");
  const seen=checkWitness(m,word,seg,rtl.period),recorder=rtl.recorder(seg.trigger),{pins}=rtl.trace;
  // The copy in the chip's SRAM must agree with what the harness saw on the pins.
  if(recorder.length!==Math.min(512,seg.trigger+65))throw Error("The flight recorder has "+recorder.length+" words.");
  for(const [t,w] of recorder){
   const p=pins[seg.start+t];
   if(w>>>24!==(p&255)||(w&255)!==(t&255)||(w>>>12&15)!==(t===seg.trigger?2:0)||(p>>>20&1)!==Number(t>=seg.trigger))
    throw Error("The flight recorder disagrees with the pins at clock "+t+".");
  }
  return {seg,site,...seen,recorder};
 }};
}

// Exports. The module body is byte identical to decompiler/recover.py.
function certificate(m){
 const pairs=[];
 for(let i=0;i<m.length;i++)for(let j=i+1;j<m.length;j++){
  const word=distinguish(m,i,j);
  if(word===null)throw Error("States "+i+" and "+j+" are equivalent.");
  pairs.push([i,j,word]);
 }
 return {access:[...access(m)].sort((a,b)=>a[0]-b[0]).map(([,s])=>s),pairs};
}
function verilog(name,m,notes=[]){
 const w=Math.max(1,(m.length-1).toString(2).length);
 const rows=m.flatMap((row,q)=>row.map(([next,y],b)=>
  "          "+(w+1)+"'d"+(2*q+b)+": begin state <= "+w+"'d"+next+"; reply <= 1'b"+y+"; end"));
 return [...notes.map(s=>"// "+s),
  "// Transfer one command per rising edge. Reply is valid after that edge.",
  "module "+name+"(input wire clk, rst_n, symbol, output reg reply);",
  "    reg ["+(w-1)+":0] state;",
  "    always @(posedge clk) begin",
  "        if (!rst_n) begin state <= 0; reply <= 0; end",
  "        else case ({state, symbol})",
  ...rows,
  "          default: begin state <= 0; reply <= 0; end",
  "        endcase","    end","endmodule",""].join("\n");
}
