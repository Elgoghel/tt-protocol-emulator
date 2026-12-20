// Same run-length RPC and reset sequence as sim/fastpins.cpp.
const fs=require('fs');
function read(n){
  const buf=Buffer.allocUnsafe(n);
  for(let j=0;j<n;){
    const k=fs.readSync(0,buf,j,n-j,null);
    if(!k)throw Error("short input");
    j+=k;
  }
  return buf;
}
(async()=>{
 const dut=await require('../verification/wasm/rtl_sim.js')();
 for(let j=0;j<6;j++)dut._tick(0,0,0);
 for(;;){
   const n=read(4).readUInt32LE();
   if(!n)break;
   const rows=read(n*4);
   for(let j=0;j<rows.length;j+=4){
     const a=rows[j],b=rows[j+1],k=rows.readUInt16LE(j+2);
     const start=dut._tick(a,b,1);
     let diff=0;
     for(let i=1;i<k;i++)diff|=start^dut._tick(a,b,1);
     rows.writeUInt32LE((start|((diff|(diff>>>8))<<24))>>>0,j);
   }
   for(let k=0;k<rows.length;)k+=fs.writeSync(1,rows,k,rows.length-k);
 }
})().catch(e=>{console.error(e);process.exitCode=1});
