"use strict";
// A Mealy observation table. The target is accessed via queries. Only the
// equivalence oracle can walk the product graph, including hidden states.
function experiment(target, baud, lo, hi, rtl=null) {
  const period = 6e7 / baud, n = target.length;
  if (!Number.isFinite(period) || period<3 || period>65535 || !(0<=lo && lo<hi && hi<=16666.7))
    throw Error("Use 916–20,000,000 baud and an ordered window in 0–16,666.7 ps.");
  if(n<1 || n>8 || target.some(row=>row.length!==2 || row.some(([q,y])=>
      !Number.isInteger(q) || q<0 || q>=n || ![0,1].includes(y)))) throw Error("Invalid transition.");
  if(rtl)rtl.load(target);
  const edges=Array.from({length:65},(_,j)=>Math.round(j*period));
  const tick=(edges.at(-1)-edges[0])/64;
  const history=[],cache=new Map(), S=new Set([""]), E=["0","1"];
  function ask(word){
    if(!cache.has(word)){
      if(rtl){cache.set(word,rtl.query(word));return cache.get(word)}
      let q=0, out="";
      for(const x of word){let [r,y]=target[q][x]; q=r;out+=y}
      cache.set(word,out);
    }
    return cache.get(word);
  }
  const row=s=>E.map(e=>ask(s+e).slice(s.length)).join("|");
  function eq(h){
    const fifo=[[0,0,""]], seen=new Set(["0,0"]);
    for(const [q,r,s] of fifo)for(const x of [0,1]){
      const [a,y]=target[q][x],[b,z]=h[r][x];
      if(y!==z){
        if(rtl&&Number(rtl.query(s+x).at(-1))!==y)throw Error("RTL counterexample replay failed");
        const clock=Math.round((s.length+1)*tick);
        const w=((clock<<16)|(r<<11)|(7<<8)|(z<<7)|(y<<6))>>>0;
        return {word:s+x,expected:z,actual:y,clock,hex:w.toString(16).padStart(8,"0")};
      }
      const id=a+","+b;
      if(!seen.has(id)){seen.add(id);fifo.push([a,b,s+x])}
    }
    return null;
  }
  let h;
  learn: for(let guard=0;guard<256;guard++){
    const reps=new Map();
    for(const s of S){
      const k=row(s);
      if(reps.has(k)){
        const t=reps.get(k);
        for(const x of [0,1])if(row(s+x)!==row(t+x)){
          E.push(String(x)+E.find(e=>ask(s+x+e).slice(s.length+1)!==ask(t+x+e).slice(t.length+1)));
          continue learn;
        }
      } else reps.set(k,s);
    }
    for(const s of S)for(const x of [0,1])if(!reps.has(row(s+x))){
      S.add(s+x);continue learn;
    }
    const keys=[...reps.keys()];
    h=[...reps.values()].map(s=>[0,1].map(x=>[keys.indexOf(row(s+x)),Number(ask(s+x).at(-1))]));
    const fail=eq(h);
    history.push({states:h.length,queries:cache.size,fail});
    if(!fail) break;
    for(let j=1;j<=fail.word.length;j++) S.add(fail.word.slice(0,j));
  }
  if(!h || history.at(-1).fail)throw Error("Observation table did not converge.");
  const step=16666.7/256, pass=t=>t>=lo && t<=hi;
  const sweep=Array.from({length:256},(_,i)=>Number(pass(i*step)));
  const left=sweep.indexOf(1),right=sweep.lastIndexOf(1);
  const code=left<0?null:Math.round((left+right)/2);
  // The judge can inspect the fixture AFTER learning. Reset between
  // experiments so disjoint terminal components can both be exercised.
  const paths=new Map([[0,""]]),traces=[];
  for(const [s,prefix] of paths)for(const bit of [0,1]){
    const next=target[s][bit][0],word=prefix+bit;
    if(!paths.has(next))paths.set(next,word);
    let q=0,r=0,y="",observed="";
    for(const x of word){
      const u=h[q][x],v=target[r][x];q=u[0];r=v[0];y+=u[1];observed+=v[1];
    }
    if(rtl)observed=ask(word);
    traces.push({s,bit,word,y,observed});
  }
  if(rtl){
    rtl.load(h);
    for(const t of traces){
      t.y=rtl.query(t.word);
      if(t.y!==t.observed)throw Error("Compiled clone disagrees with the device");
    }
  }
  const y=traces.map(t=>t.y).join(""),observed=traces.map(t=>t.observed).join("");
  const hidden=[];
  for(let s=0;s<n;s++)if(!paths.has(s))for(const bit of [0,1]){
    const [next,out]=target[s][bit];
    if(out)hidden.push({s,bit,next,out});
  }
  return {tick,rate:Math.round(6e7/tick),history,h,step,sweep,left,right,code,y,observed,traces,hidden,reachable:paths.size};
}
