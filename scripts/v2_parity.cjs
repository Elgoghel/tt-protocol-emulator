const fs=require('node:fs'), {spawnSync}=require('node:child_process');
(async()=>{
 // --replay checks the packaged binary against the recorded native digest.
 const replay=process.argv.includes('--replay');
 const chip=await require(replay?'../verification/wasm/rtl_sim.js':'../build/web/rtl_sim.js')();
 for(let i=0;i<6;i++)chip._tick(0,0,0);
 let seed=144159, rows=[];
 const tick=(a,b)=>rows.push((a&255)|((b&255)<<8)|65536);
 // Exercise the full low-byte readback range, then unstructured host traffic.
 tick(0,192);
 for(let i=0;i<256;i++){
   tick(0xd1,192);
   for(const b of [i,1,0,180,7,0])tick(b,128);
   tick(0xe2,192);tick(0,0);
 }
 for(let i=0;i<32768;i++){
   seed=(Math.imul(seed,1664525)+1013904223)>>>0;
   tick(seed,seed>>>16);
 }
 const extra=spawnSync('python',['-m','verification.v2_vectors']);
 if(extra.status!==0 || !extra.stdout.length)throw Error(String(extra.stderr));
 for(let j=0;j<extra.stdout.length;j+=4)rows.push(extra.stdout.readUInt32LE(j));
 const input=Buffer.from(new Uint32Array([rows.length,...rows,0]).buffer);
 const out=replay?null:spawnSync('./build/golden',[],{input});
 if(out&&(out.status!==0||out.stdout.length!==rows.length*4))throw Error('native');
 const unique=new Set(), trace=Buffer.alloc(rows.length*4);
 rows.forEach((r,i)=>{
  const got=chip._tick(r&255,(r>>8)&255,1);
  trace.writeUInt32LE(got,4*i);
  if(out&&got!==out.stdout.readUInt32LE(4*i))throw Error('cycle '+i+' got '+got+' want '+out.stdout.readUInt32LE(4*i));
  unique.add(got);
 });
 if(unique.size<100)throw Error('insufficient activity');
 const verdict=JSON.stringify({cycles:rows.length,outputs:unique.size,mismatches:0});
 const digest=require('crypto').createHash('sha256').update(trace).digest('hex');
 if(digest!=='76a423d80821db717793342d2797f28022a4cd0ff8f867a23d815db627f365b5')throw Error('native output digest '+digest);
 console.log('V2 trace SHA256',digest);
 console.log(verdict);if(!replay)fs.writeFileSync('build/web/parity.json',verdict);
})().catch(e=>{console.error(e);process.exitCode=1});
