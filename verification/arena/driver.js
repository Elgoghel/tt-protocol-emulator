// Pin driver for the compiled V2 chip. Every clock goes through one call,
// module._tick(ui_in, uio_in, rst_n), which evaluates clk low then high and
// returns uo_out<<16 | uio_out<<8 | uio_oe. Nothing on this page reads a signal
// that is not on the package pins. Host packets mirror compiler/runtime.py.
//
// Board wiring used by the lab:
//   uio[0] STIM   lane 0 drives the device input, looped back to the pad
//   uio[1]        device reply during questions, lane 3 echoes it on uio[5]
//   uio[2] CLONE  lane 1 output register, pad released in shadow mode
//   uio[4] IRQ    sticky first-mismatch flag of the shadow comparator
//   uio[5]        device reply during shadow runs
const LANE={STIM:1,CLONE:2,ECHO:8};
const SIG={STIM:1,TARGET:2,CLONE:4,IRQ:8,CLONED:16};

function rtlDriver(module){
 let cap=1<<18,n=0,target=0,cloned=0,period=0,segments=[];
 let pins=new Uint32Array(cap),host=new Uint16Array(cap),sig=new Uint8Array(cap);
 let any=new Uint8Array(cap>>6),all=new Uint8Array(cap>>6);
 function grow(){
  const wide=(Type,old,size)=>{const next=new Type(size);next.set(old);return next};
  cap*=2;
  pins=wide(Uint32Array,pins,cap);host=wide(Uint16Array,host,cap);sig=wide(Uint8Array,sig,cap);
  any=wide(Uint8Array,any,cap>>6);all=wide(Uint8Array,all,cap>>6);
 }
 function tick(ui=0,uio=0,reset=1){
  const v=module._tick(ui,uio,reset)>>>0;
  if(n===cap)grow();
  // Keep the whole pin state. The waveform and the VCD both read these arrays.
  pins[n]=((v<<8)|uio)>>>0;
  host[n]=ui|(target<<8)|(reset<<9);
  const s=((v>>8)&1)|(target<<1)|(((v>>10)&1)<<2)|(((v>>12)&1)<<3)|(cloned<<4);
  sig[n]=s;
  if(n&63){any[n>>6]|=s;all[n>>6]&=s}else{any[n>>6]=s;all[n>>6]=s}
  n++;
  return v;
 }
 function cmd(op,...payload){
  let v=tick(op,192);
  for(const x of payload)v=tick(x&255,128);
  return v;
 }
 // SRAM words and CAM rules of the program now loaded in each bank.
 const banks=[0,1,2,3].map(()=>new Map());
 const word32=x=>[x,x>>>8,x>>>16,x>>>24];
 const csr=(lane,index,value)=>cmd(0xd8+lane,index,value);
 const readCsr=(lane,index)=>cmd(0xdc+lane,index)>>16&255;
 const clear=lane=>banks[lane].clear();
 function rule(lanes,address,word){
  for(let i=0;i<4;i++)if(lanes>>i&1)banks[i].set(address,word);
  cmd(0x30|lanes,address,address>>8,...word32(word));
 }
 function hot(lanes,slot,address,word,valid=true){
  const header=slot<<10|Number(valid)<<9|address;
  cmd(0x70|lanes,header,header>>8,...word32(word));
 }
 function configure(lanes,{mask=0,idle=1,drive=true,oracle=false,source=0,split=false}={}){
  const c=mask<<5|8<<8|idle<<14|Number(drive)<<16|Number(oracle)<<17|source<<18|Number(split)<<21;
  cmd(0x20|lanes,c,c>>8,c>>16);
 }
 const stop=()=>cmd(0);

 // Discovery and shadow runs use the 16-word stride: state<<4 | level<<3 | event.
 // docs/V2.md keeps that format here because the witness reports the high five
 // address bits, which are the full state number only at this stride.
 const token=7;
 const action=(next,reply)=>((next<<27)|((1+reply)<<23)|4)>>>0;
 function shadowImage(m){
  return m.flatMap((row,q)=>row.map(([next,y],bit)=>[16*q+8*bit+token,action(next,y)]));
 }
 // The replacement clone uses V2 variable-stride descriptors. Each state is one
 // stride-0 word that waits for the symbol token, then a stride-1 pair whose low
 // address bit is the sampled level on uio[0]. Three words replace a 16-word row.
 function strideImage(m,settle=6){
  const pair=q=>2*Math.ceil(m.length/2)+2*q,rules=[];
  m.forEach((row,q)=>{
   rules.push([q,((pair(q)<<23)|(1<<21)|(settle<<6)|1)>>>0]);
   row.forEach(([next,y],bit)=>rules.push([pair(q)+bit,((next<<23)|((1+y)<<17)|4)>>>0]));
  });
  return rules;
 }

 function reset(){
  n=0;target=cloned=0;segments=[];
  for(let i=0;i<4;i++)clear(i);
  for(let i=0;i<6;i++)tick(0,0,0);
 }
 function boot(beacon=16){
  reset();
  // The chip measures the device's symbol period from its own beacon.
  stop();cmd(0xf1);
  for(let i=0;i<32;i++)for(let k=0;k<beacon;k++){target=i&1;tick(0,2*target)}
  target=0;
  const [lo,hi,flags]=[0xf8,0xf9,0xfa].map(op=>cmd(op)>>16&255);
  period=lo+256*hi;
  if(!(flags&16)||period<6)throw Error("The period estimator did not lock onto the beacon.");
  stop();
  // Lane 0 copies each launched symbol to its pin from two resident CAM rules.
  for(let slot=0;slot<4;slot++){
   const key=slot===0?token:8+token,w=action(0,slot);
   if(slot<2){rule(LANE.STIM,key,w);hot(LANE.STIM,slot,key,w)}
   else hot(LANE.STIM,slot,0,0,false);
  }
  configure(LANE.STIM,{mask:4,idle:0});
  configure(LANE.CLONE,{drive:false});
  configure(LANE.ECHO,{drive:false});
  cmd(0xd4,period,period>>8);
  echo();
  return period;
 }
 function echo(){
  csr(3,34,0);clear(3);
  rule(LANE.ECHO,10,((2<<23)|2)>>>0);rule(LANE.ECHO,3,((1<<23)|2)>>>0);
  for(let slot=0;slot<4;slot++)hot(LANE.ECHO,slot,0,0,false);
 }
 function launch(word){
  if(!word.length||word.length>64)throw Error("A sequence holds 1 to 64 symbols.");
  const bytes=new Uint8Array(8);
  for(let i=0;i<word.length;i++)bytes[i>>3]|=Number(word[i])<<(i&7);
  stop();
  bytes.forEach((x,i)=>csr(0,i,x));
  for(let i=0;i<4;i++)csr(0,12+i,Number(i===0));
  csr(0,8,128+word.length);
  cmd(0xd3,1,0,0,0xb4,0,0);cmd(0x10);
 }
 // Run one sequence against the device from reset. The device sees only the
 // STIM pad. Its reply reaches the chip on `wire`, or stays disconnected (0).
 function transact(kind,word,device,{wire=0,fault=null,tail=0,sample}){
  const from=n;
  launch(word);
  const start=n,seg={kind,word,from,start,end:n,trigger:-1};
  segments.push(seg);
  device.reset(fault);
  let stim=0,read="";
  for(const x of word){
   // The chip stops launching symbols once the shadow comparator has fired.
   if(seg.trigger>=0)break;
   let delay=1,y=0;
   for(let k=0;k<period;k++){
    if(k===delay)target=y;
    const v=tick(0,stim|(target?wire:0));
    if(k===0){
     stim=v>>8&1;
     if(!(v&1)||stim!==Number(x))throw Error("Stimulus pin disagrees with the launched symbol.");
     [delay,y]=device.transfer(stim);
    }
    if(seg.trigger<0&&v&0x1000)seg.trigger=n-1-start;
    if(sample&&k===sample.at(period))read+=sample.read(v);
   }
  }
  for(let k=0;k<tail;k++)tick(0,stim|(target?wire:0));
  seg.end=n;seg.read=read;
  return seg;
 }
 const last=p=>p-1;
 // Ask the device one question. Lane 3 returns the reply through the chip.
 function query(word,device){
  if(cloned){stop();configure(LANE.CLONE,{drive:false});cloned=0}
  stop();configure(LANE.ECHO,{mask:2,source:1,idle:0});
  return transact("query",word,device,{wire:2,sample:{at:last,read:v=>{
   if(!(v&32))throw Error("Echo lane is not driving.");
   return v>>13&1;
  }}}).read;
 }
 function loadShadow(m){
  if(m.length>32)throw Error("The shadow format holds 32 states.");
  stop();clear(1);
  for(const [a,w] of shadowImage(m))rule(LANE.CLONE,a,w);
  for(let slot=0;slot<4;slot++)hot(LANE.CLONE,slot,0,0,false);
  configure(LANE.ECHO,{drive:false});
  configure(LANE.CLONE,{mask:4,idle:0,oracle:true,split:true});
  csr(1,40,1);csr(1,33,0);
  cloned=1;
 }
 // The clone predicts every reply while the device answers on uio[5].
 function shadow(word,device,{kind="shadow",fault=null,record=false}={}){
  if(record){stop();csr(3,16,64);csr(3,34,1)}
  const seg=transact(kind,word,device,{wire:32,fault,tail:record?100:0});
  if(seg.trigger>=0){
   // Four host reads return the sticky first-mismatch word.
   seg.witness=[0x82,0x92,0xa2,0xb2].reduce((w,op,i)=>w+(cmd(op)>>16&255)*2**(8*i),0);
  }
  return seg;
 }
 function coverage(){
  let bits=0;
  for(let i=0;i<4;i++)bits+=readCsr(1,24+i)*2**(8*i);
  return bits;
 }
 // Read back the 512-word flight recorder that lane 3 wrote into its SRAM bank.
 // It records only while the chip runs. After an early trigger the oldest words are
 // left over from the recording before, so words from before GO are dropped.
 function recorder(trigger){
  const pointer=readCsr(3,10)+256*readCsr(3,11);
  if(pointer>>9!==3)throw Error("The flight recorder did not freeze.");
  const words=[];
  for(let i=0;i<512;i++){
   const a=(pointer+i)&511;
   csr(3,18,a);csr(3,19,a>>8);tick();
   let w=0;
   for(let j=0;j<4;j++)w+=readCsr(3,20+j)*2**(8*j);
   words.push([trigger-447+i,w]);
  }
  stop();echo();
  return words.filter(([t])=>t>=0);
 }
 // Swap the device out. The clone drives uio[2] from variable-stride SRAM and
 // the device's reply pin is not connected to the chip.
 function loadStride(m){
  if(m.length>170)throw Error("At 3 words per state, 512 words hold 170 states.");
  const rules=strideImage(m);
  stop();clear(1);
  configure(LANE.ECHO,{drive:false});
  configure(LANE.CLONE,{mask:4,idle:0});
  [1,0,0,0,0,0,0,0].forEach((x,i)=>csr(1,52+i,x));
  for(let slot=0;slot<4;slot++)hot(LANE.CLONE,slot,0,0,false);
  for(const [a,w] of rules)rule(LANE.CLONE,a,w);
  cloned=1;
  return rules;
 }
 function emulate(word,device){
  return transact("swap",word,device,{sample:{at:last,read:v=>{
   if(!(v&4))throw Error("Clone output is not driving.");
   return v>>10&1;
  }}}).read;
 }
 // Protocol programs. `pads` runs one clock, `host` sends packet bytes while the
 // pads hold their level, and `open` loads a compiled program into a new capture.
 const pads=p=>tick(0,p);
 function send(packets,level){let v;for(const [q,x] of packets)v=tick(x,128+64*q+level);return v}
 function open(kind,packets,level){
  const seg={kind,word:"",from:n,start:n,end:n,trigger:-1};
  segments.push(seg);
  for(let i=0;i<4;i++)clear(i);
  for(const [k,lane] of Object.entries(laneImages(packets)))for(const [a,w] of lane.words)banks[k].set(a,w);
  send(packets,level);
  return seg;
 }
 return {reset,pads,host:send,open,banks,boot,query,loadShadow,shadow,coverage,recorder,loadStride,emulate,shadowImage,strideImage,
  get period(){return period},get cycles(){return n},get segments(){return segments},
  get trace(){return {n,pins,host,sig,any,all}}};
}

// Value change dump of one captured run, host load included. Times assume the
// 60 MHz clock. The simulation is cycle accurate and has no gate delays.
function vcd(trace,seg,title){
 const {pins,host,sig}=trace,ps=k=>Math.round(k*1e6/60),named=seg.levels&&WIRES[seg.kind];
 const wires=[["clk",1,"!"],["rst_n",1,'"'],...(named?named.map((s,k)=>[s.toLowerCase().replace(" ","_"),1,"#$%&"[k]]):[["stim",1,"#"],["target",1,"$"],["clone",1,"%"],["mismatch",1,"&"]]),
  ["ui_in",8,"'"],["uio_in",8,"("],["uo_out",8,")"],["uio_out",8,"*"],["uio_oe",8,"+"],["run_clock",16,","]];
 const out=["$date "+new Date().toISOString()+" $end","$version Signal Lab, compiled V2 RTL 60198ea $end",
  "$comment "+title+" $end",
  named?"$comment Pads as wired in the lab. run_clock counts from GO. $end":"$comment stim=uio_out[0] clone=uio_out[2] mismatch=uio_out[4]. target is the device model's reply pin. run_clock counts from GO. $end",
  "$timescale 1 ps $end","$scope module signal_lab $end",
  ...wires.map(([name,w,id])=>"$var wire "+w+" "+id+" "+name+(w>1?" ["+(w-1)+":0]":"")+" $end"),
  "$upscope $end","$enddefinitions $end"];
 const prior={};
 const put=(rows,id,w,v)=>{
  if(prior[id]===v)return;
  prior[id]=v;rows.push(w>1?"b"+v.toString(2)+" "+id:v+id);
 };
 for(let i=seg.from;i<seg.end;i++){
  const t=i-seg.from,p=pins[i],h=host[i],low=[],high=[];
  put(low,"!",1,0);put(low,'"',1,h>>9&1);put(low,"'",8,h&255);put(low,"(",8,p&255);
  if(named){const v=seg.levels[Math.max(0,i-seg.start)];if(i>=seg.start)named.forEach((_,k)=>put(high,"#$%&"[k],1,v>>k&1))}
  else put(low,"$",1,h>>8&1);
  put(low,",",16,Math.max(0,i-seg.start)&65535);
  put(high,"!",1,1);
  if(!named){put(high,"#",1,sig[i]&1);put(high,"%",1,sig[i]>>2&1);put(high,"&",1,sig[i]>>3&1)}
  put(high,")",8,p>>>24);put(high,"*",8,p>>>16&255);put(high,"+",8,p>>>8&255);
  if(!t){
   // Outputs are unknown until the first captured edge.
   out.push("#0","$dumpvars",...low,...(named?named.map((_,k)=>"x"+"#$%&"[k]):["x#","x%","x&"]),"bx )","bx *","bx +","$end");
  }else out.push("#"+ps(t),...low);
  out.push("#"+ps(t+.5),...high);
 }
 out.push("#"+ps(seg.end-seg.from));
 return out.join("\n")+"\n";
}
