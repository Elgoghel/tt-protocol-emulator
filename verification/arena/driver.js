// Verilator pin driver. The command encoding mirrors compiler/runtime.py.
function rtlDriver(module) {
 let cycles=0;
 function tick(ui=0,pads=0,reset=1){
  cycles++;return module._tick(ui,pads,reset);
 }
 function cmd(op,...payload){
  tick(op,192);
  for(const x of payload)tick(x&255,128);
 }
 function write(op,key,data){
  cmd(op,key,key>>8,data,data>>>8,data>>>16,data>>>24);
 }
 function load(m){
  for(let i=0;i<6;i++)tick(0,0,0);
  cmd(0);
  for(let i=0;i<4;i++){
   const key=i===0?7:15,word=i===0?0x800004:0x1000004;
   if(i<2)write(0x35,key,word);
   write(0x75,(i<<10)|(i<2?512+key:0),i<2?word:0);
  }
  cmd(33,128,8,1);cmd(193,2);cmd(36,128,8,1);cmd(196,4);
  cmd(34,0,72,0);cmd(40,0,72,0);cmd(219,34,0);cmd(212,8,0);
  for(let q=0;q<m.length;q++)for(let b=0;b<2;b++){
   const [next,y]=m[q][b];
   write(0x32,16*q+8*b+7,(next<<27)|((1+y)<<23)|4);
  }
  for(let i=0;i<4;i++)write(0x72,i<<10,0);
  cmd(34,128,8,33);cmd(217,40,1);cmd(217,33,0);
 }
 function query(word){
  if(!word)return "";
  if(word.length>64)throw Error("Prefix exceeds 64 bits");
  cmd(0);
  const bytes=new Uint8Array(8);
  for(let i=0;i<word.length;i++)bytes[i>>3]|=Number(word[i])<<(i%8);
  for(let i=0;i<8;i++)cmd(216,i,bytes[i]);
  for(let i=0;i<4;i++)cmd(216,12+i,Number(i===0));
  cmd(216,8,128+word.length);cmd(211,1,0,0,180,0,0);cmd(16);
  let s="",last=0;
  for(const x of word){
   const pads=Number(x)+2*last;
   let y;
   for(let j=0;j<8;j++){
    const v=tick(0,pads);
    if(j===0&&(((v>>8)&1)!==Number(x)||(v&17)!==17))throw Error("Stimulus pin mismatch");
    if(j===3){
      if(!(v&4))throw Error("Reply output disabled");
      y=(v>>10)&1;
    }
   }
   s+=y;last=Number(x);
  }
  return s;
 }
 return {load,query,get cycles(){return cycles}};
}
