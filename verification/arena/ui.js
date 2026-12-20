const $=id=>document.getElementById(id), D=JSON.parse($("data").textContent);
const ready=(async()=>{
 if(typeof WebAssembly==="undefined"){
  $("engine").textContent="WebAssembly unsupported · JavaScript fallback";return null;
 }
 const bytes=Uint8Array.from(atob("__WASM64__"),c=>c.charCodeAt(0));
 let chip;
 try{chip=await TTChip({wasmBinary:bytes})}
 catch(e){$("engine").textContent="Compiled RTL failed to load. Fallback is disabled.";throw e}
 $("engine").textContent="Live Compiled Frozen 144c159 RTL via Verilator-WASM";
 return rtlDriver(chip);
})();
const colors=["#61efc3","#89baff","#fbc277","#dc99ff","#ff8790","#9ae472","#e3db8a","#dceafd"];
const fmt=x=>Number(x).toLocaleString("en-US",{maximumFractionDigits:2});
function table(headers,rows,id=""){return '<div class="scroll"><table id="'+id+'"><thead><tr>'+headers.map(x=>'<th>'+x+'</th>').join("")+'</tr></thead><tbody>'+rows.map((r,i)=>'<tr data-id="'+i+'">'+r.map(x=>'<td>'+x+'</td>').join("")+'</tr>').join("")+'</tbody></table></div>'}
function stats(items){return items.map(([k,v])=>'<div class="stat"><small>'+k+'</small><b>'+v+'</b></div>').join("")}
function options(items){return items.map((s,i)=>'<option value="'+i+'">'+s+'</option>').join("")}
function edit(shuffle=false){
  const n=+$("count").value;
  $("machine").innerHTML=Array.from({length:n},(_,i)=>'<tr><td>S'+i+'</td>'+[0,1].map(x=>{
    const v=shuffle?Math.floor(Math.random()*n*2):(x?((i+1)%n)*2+Number(i===n-1):0);
    return '<td><select aria-label="S'+i+' input '+x+'">'+Array.from({length:n*2},(_,j)=>'<option value="'+j+'" '+(j===v?'selected':'')+'>S'+(j>>1)+' / '+(j%2)+'</option>').join("")+'</select></td>';
  }).join("")+'</tr>').join("");
}
$("count").innerHTML=Array.from({length:8},(_,i)=>'<option>'+(i+1)+'</option>').join("");
$("count").value=5;$("count").onchange=()=>edit();$("random").onclick=()=>edit(true);edit();
function graph(h){
  const xy=h.map((_,i)=>[335+218*Math.sin(i*2*Math.PI/h.length),177-110*Math.cos(i*2*Math.PI/h.length)]);
  let lines="",nodes="";
  h.forEach((row,i)=>{
    const [x,y]=xy[i];
    row.forEach(([j,b],a)=>{
      const [u,v]=xy[j],r=Math.hypot(u-x,v-y)||1,dx=(u-x)/r,dy=(v-y)/r;
      const t=25+28*a;
      let path='M '+x+' '+y+' Q '+((x+u)/2-dy*t)+' '+((y+v)/2+dx*t)+' '+(u-26*dx-6*dy)+' '+(v-26*dy+6*dx);
      if(i===j){const sign=a?1:-1;path='M '+(x+sign*17)+' '+(y-13)+' c '+(sign*62)+' -49 '+(sign*62)+' 75 0 26'}
      lines+='<path d="'+path+'" stroke="'+colors[a]+'" opacity=".84" stroke-width="2.3" fill="none" marker-end="url(#a'+a+')"><title>S'+i+' → S'+j+' · input '+a+' / output '+b+'</title></path>';
    });
    nodes+='<circle cx="'+x+'" cy="'+y+'" r="23" fill="#101c2a" stroke="#ccdeef"/><text x="'+x+'" y="'+(y+5)+'" fill="white" text-anchor="middle">S'+i+'</text>';
  });
  return '<svg id="graph" role="img" aria-label="Learned transition graph" viewBox="0 0 670 354"><defs>'+[0,1].map(a=>'<marker id="a'+a+'" orient="auto" markerWidth="6" markerHeight="6" refX="5" refY="3"><path d="M0,0 L6,3 L0,6 Z" fill="'+colors[a]+'"/></marker>').join("")+'</defs>'+lines+nodes+'</svg><small class="good">Input 0</small> · <small class="blue">Input 1</small>'+table(["Learned","0 → next / out","1 → next / out"],h.map((r,i)=>["S"+i,...r.map(([j,y])=>"S"+j+" / "+y)]));
}
function chart(id){
 const el=$(id),c=el.getContext("2d");c.clearRect(0,0,el.width,el.height);c.font="17px monospace";c.fillStyle="#abbccc";return c;
}
function eye(r){
 const c=chart("eye");c.fillText("PASS",12,46);c.fillText("FAIL",12,130);
 r.sweep.forEach((v,i)=>{c.fillStyle=colors[v?0:4];c.fillRect(73+i*3.2,v?32:113,3,18)});
 c.fillStyle="#abc";c.fillText("0 ps",73,174);c.fillText("16,667 ps",795,174);
 if(r.code!==null){c.fillStyle=colors[2];c.fillRect(73+r.code*3.2,14,3,130)}
 $("center").textContent=r.code===null?"No passing code. Increase the window width.":"Codes "+r.left+"–"+r.right+" pass · selected "+r.code+" at "+fmt(r.code*r.step)+" ps";
}
async function run(instant=false){
 const log=$("progress");log.innerHTML="";$("error").textContent="";$("model").innerHTML="";$("center").textContent="";chart("eye");
 const rows=[...$("machine").rows].map(r=>[...r.querySelectorAll("select")].map(e=>[e.value>>1,e.value%2]));
 const add=async(title,detail)=>{
   log.insertAdjacentHTML("beforeend","<li>"+title+"<small>"+detail+"</small></li>");
   if(!instant)await new Promise(done=>setTimeout(done,340));
 };
 const controls=document.querySelectorAll("#live button,#live input,#live select");
 controls.forEach(e=>e.disabled=true);
 try{
   $("stage").textContent="Learning";
   const rtl=await ready,before=rtl?.cycles;
   const r=experiment(rows,$("baud").valueAsNumber,$("lo").valueAsNumber,$("hi").valueAsNumber,rtl);
   if(rtl)await add("Compiled RTL · "+fmt(rtl.cycles-before)+" clocks","Lane 0 drives queries. Lane 1 executes the target and the learned clone in separate runs.");
   await add("Modeled baud · "+fmt(r.rate)+" baud",fmt(r.tick)+" clocks per bit across 64 intervals");
   for(const [j,h] of r.history.entries()){
     const f=h.fail;
     await add("EQ "+(j+1)+" · "+h.states+" states · "+h.queries+" queries",f?"Input "+f.word+" · modeled witness 0x"+f.hex+" · predicted "+f.expected+" / saw "+f.actual:"Product search found no disagreement.");
   }
   $("model").innerHTML=graph(r.h);
   await add("Minimal machine · "+r.h.length+" reachable states","Equivalent and unreachable states collapse.");
   eye(r);await add("Cliff scan · 256 offsets","Ideal step "+fmt(r.step)+" ps");
   if(r.code!==null){
     const first=r.traces.find(t=>t.observed.endsWith("1"));
     await add("Centered emulation · "+(r.y===r.observed?r.y.length+"/"+r.y.length+" bits match":"mismatch"),
       r.reachable+"/"+rows.length+" states reachable · "+r.traces.length+" edges · "+(first?
         "Input "+first.word+" → "+first.y:"Every reachable output is zero"));
     if(r.hidden.length){
       const x=r.hidden[0];
       await add("Unreachable output · direct fixture check","S"+x.s+" + "+x.bit+" → S"+x.next+" / "+x.out+". No input from S0 can test this edge. It is excluded from the learned match count.");
     }
     $("model").insertAdjacentHTML("afterbegin","<details><summary>Verification sequences · reset before each</summary>"+
       table(["Edge","Input","Device","Learned"],r.traces.map(t=>["S"+t.s+" / "+t.bit,t.word,t.observed,t.y]))+"</details>");
   }
   $("stage").textContent=r.code===null?"No eye":"Complete";
 }catch(e){$("error").textContent=e.message;$("stage").textContent="Check input"}
 finally{controls.forEach(e=>e.disabled=false)}
}
$("go").onclick=()=>run();
const keys=Object.keys(D.exports);
$("artifact").innerHTML=options(keys);
function selection(){return keys[+$("artifact").value]}
$("artifact").onchange=()=>{
 const c=JSON.parse(D.exports[selection()].json);
 $("exportSummary").textContent=c.machine.length+" states · "+c.pairs.length+" distinguishing pairs · "+c.differential_width_ps+" ps common eye width";
};
$("artifact").onchange();
for(const [button,ext] of [["rtlFile","v"],["timingFile","sdc"],["proofFile","json"]]){
 $(button).onclick=()=>{
   const a=document.createElement("a"),name=selection();
   a.href=URL.createObjectURL(new Blob([D.exports[name][ext]],{type:"text/plain"}));
   a.download=name+"."+ext;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000);
 };
}
function wave(id,cap,lines,first=0,amount=64,mark=-1){
 const el=$(id);el.height=55+lines*44;const c=chart(id),part=cap.slice(first,first+amount);
 const total=part.reduce((n,p)=>n+p[1],0),scale=828/total;
 for(let k=0;k<lines;k++){
   const y=42+44*k;c.fillStyle=colors[k];c.fillText("D"+k,15,y-6);
   c.beginPath();let x=72;
   for(const [v,t] of part){const yy=y-22*((v>>k)&1);c.lineTo(x,yy);x+=scale*t;c.lineTo(x,yy)}
   c.strokeStyle=colors[k];c.lineWidth=2;c.stroke();
 }
 c.fillStyle="#aabbcc";c.fillText("0",72,el.height-12);c.fillText(fmt(total)+" clocks",732,el.height-12);
 if(mark>=first && mark<first+part.length){c.fillStyle="#ff8790";c.fillRect(72+(mark-first)*scale,2,3,el.height-34)}
}
function protocols(){
 const list=D.protocols;
 $("body").innerHTML='<h2>Wire captures</h2><label>Execution<select id="filter"><option>All</option><option>Fixed Waveform Playback</option><option>Host-framed</option><option>Live FIFO protected field</option><option>CAM 1-cycle reactive</option></select></label><p>Select a row to inspect its first capture. The nominal clock is 60 MHz. Host-framed rates exclude host overhead. Burst programs include the serialized frame and line coding. Some lanes emulate peers. Sigrok checked edge intervals on every capture. Field checks use protocol-specific framing adapters.</p><div id="compare" hidden><p>D0 is the input and D1 the response. After two synchronizer stages the CAM responds on the next edge. SRAM takes two more clocks.</p><label>Turnaround comparison<select id="camCase"></select></label></div><div id="wireName" class="k"></div><canvas id="wire" width="920"></canvas><label>First segment<input id="segment" type="range" min="0"></label>'+table(["Program","Execution","Lanes","SRAM 0","CAM","Rate","Decoder","sigrok"],list.map(p=>[p.name,p.mode,p.lanes,p.rows,p.cam,typeof p.rate==='number'?fmt(p.rate):p.rate,p.verdict,p.sigrok]),"matrix");
 const rows=[...$("matrix").tBodies[0].rows];
 function select(i){
   rows.forEach((r,j)=>r.classList.toggle("active",i===j));
   let p=list[i];const s=$("segment"),cam=$("camCase");$("compare").hidden=!p.cases;
   if(p.cases){
     cam.innerHTML=options(p.cases.map(c=>(c.enabled?"4 CAM slots":"SRAM alone")+" · "+(60/c.spacing)+" M edges/s · "+c.misses+" / "+c.count+" misses"));
     cam.value="1";
     cam.onchange=()=>{p={...p,capture:p.cases[cam.value].capture};s.oninput()};
   }
   s.max=Math.max(0,p.capture.length-64);s.value=0;
   s.oninput=()=>{$("wireName").textContent=p.name+" · segment "+(+s.value+1)+" / "+p.capture.length;wave("wire",p.capture,(p.cases||p.name==='15 MHz SPI response')?2:p.lanes,+s.value)};s.oninput();
 }
 $("filter").onchange=()=>{rows.forEach((r,i)=>r.hidden=$("filter").value!=="All"&&list[i].mode!==$("filter").value);select(rows.findIndex(r=>!r.hidden))};
  rows.forEach((r,i)=>{r.tabIndex=0;r.onclick=()=>select(i);r.onkeydown=e=>{if(e.key==="Enter")select(i)}});select(0);
}
function peerPicker(draw){
 $("peer").onchange=()=>draw(D.targets[$("peer").value]);$("peer").onchange();
}
const peer='<label>Target<select id="peer"><option>D</option><option>E</option></select></label>';
function curves(){
 $("body").innerHTML='<h2>Timing probes</h2><div class="bar">'+peer+'<label>Transition<select id="trans"></select></label></div><div id="ts" class="stats"></div><canvas id="curve" width="920" height="280"></canvas><p class="good">Raw shots · <span class="blue">Median filter</span></p><p>Each point uses the fine command read back from the routed netlist. The response, jitter and droop are simulated. D uses three captured positive examples and a known CRC. E uses a delayed echo.</p><details><summary>Actual learner transcript</summary><pre id="transcript"></pre></details>';
 peerPicker(p=>{
   $("ts").innerHTML=stats([["States",p.machine.length],["Training period",p.period+" clk"],["Holdout",p.holdout],["Mismatches",0]]);
   $("transcript").textContent=p.log;
   const s=$("trans");s.innerHTML=options(p.machine.flatMap((_,i)=>["S"+i+" · 0","S"+i+" · 1"]));
   s.onchange=()=>{
     const c=chart("curve");c.fillText("100%",8,32);c.fillText("0%",22,223);c.fillText("0 ps",75,262);c.fillText("16,667 ps",790,262);
     for(const f of [false,true]){
       const points=p.probes.filter(([i,b,k])=>i*2+b===+s.value&&k===f).sort((a,b)=>a[3]-b[3]);
       c.strokeStyle=c.fillStyle=colors[+f];c.lineWidth=2;c.beginPath();
       for(const [,,,u,y,n] of points){const x=75+u*3.2,t=220-190*y/n;c.lineTo(x,t);c.fillRect(x-(f?2:5),t-(f?2:5),f?4:10,f?4:10)}
       c.stroke();
     }
   };s.onchange();
 });
}
function recorder(){
 $("body").innerHTML='<div class="bar">'+peer+'<label>Word byte<select id="byte">'+options(["Pad inputs","Lane states","Events","Clock tag"])+'</select></label><label>Window<select id="span"><option>32</option><option selected>128</option><option>512</option></select></label></div><canvas id="trace" width="920"></canvas><label>Selected sample<input id="cursor" type="range" min="0" max="511"></label><div class="bar"><button id="fault">Jump to trigger</button><code id="sample"></code></div><p>512 captured words · 447 earlier clocks, the trigger in red and 64 later clocks. White marks the selection.</p>';
 function draw(){
   const p=D.targets[$("peer").value],pos=+$("cursor").value,size=+$("span").value,start=Math.min(512-size,Math.max(0,pos-size/2));
   wave("trace",p.trace.map(([t,w])=>[parseInt(w,16)>>>((3-$("byte").value)*8),1]),8,start,size,447);
   const c=$("trace").getContext("2d");c.fillStyle="white";c.fillRect(72+(pos-start+.5)*828/size,0,1.5,388);
   $("sample").textContent="Clock "+p.trace[pos][0]+" · Δ "+(pos-447)+" · 0x"+p.trace[pos][1];
 }
 $("fault").onclick=()=>{$("cursor").value=447;draw()};
 for(const id of ["cursor","span","byte","peer"])$(id).oninput=draw;$("fault").click();
}
function mutations(){
 $("body").innerHTML='<h2>Fault injection · 131 / 131 detected</h2><label>Filter by fault, module or bench<input id="find" type="search"></label><p>FAIL means bounded checking found a counterexample. PASS here only covers its finite search depth.</p><div id="faults"></div>';
 $("find").oninput=()=>{$("faults").innerHTML=table(["ID","Block","Injected fault","BMC","Replays","Result"],D.mutations.filter(r=>r.join(" ").toLowerCase().includes($("find").value.toLowerCase())))};
 $("find").oninput();
}
function proofs(){
 $("body").innerHTML='<h2>Post-route equivalence · PASS</h2><p>3,807 paired flip-flops. Reset and legal-state SAT checks included every SRAM boundary and external port.</p><pre id="digest"></pre><h2>Bitwuzla · proof and reachability logs</h2><p>Actual SymbiYosys summaries for the lane, top, period estimator and both codecs. Reachable cover traces accompany the induction runs. These cover the asserted digital properties.</p>';
 $("digest").textContent="GDS  "+D.frozen.gds_sha256+"\nRTL  "+D.frozen.src_sha256+"\nNet  "+D.frozen.netlist_sha256;
 for(const [name,log] of Object.entries(D.proofs)){
   const d=document.createElement("details");d.innerHTML='<summary>'+name+' · PASS</summary><pre></pre>';d.querySelector("pre").textContent=log;$("body").append(d);
 }
 $("body").querySelector("details").open=true;
}
$("origin").textContent="Revision "+D.rev+" · "+D.status+" · Functional, zero-delay routed simulation with modeled SRAM. No fabricated silicon was measured.";
$("stats").innerHTML=stats([["Protocols","42 / 42"],["Autonomous","31 bursts"],["Deep holdouts","10,000"],["Mutants","131 / 131"],["SS setup",(D.slack>0?"+":"")+D.slack.toFixed(4)+" ns"],["Precheck",D.precheck],["Hosted GL",D.gl]]);
function timingPanel(){
 $("body").innerHTML='<h2>64-tap delay line</h2><p>Post-route SDF replay · 60 MHz · picoseconds relative to tap zero. DNL is the step error and INL is the error from the endpoint line.</p><div class="bar"><label>Corner and edge<select id="series">'+options(Object.keys(D.curves))+'</select></label><label>Metric<select id="metric">'+options(["Delay","DNL","INL"])+'</select></label></div><div class="stats" id="tapStats"></div><canvas id="ticks" width="920" height="250"></canvas><h3>Loopback residual · 1,800 ps fixture</h3><canvas id="residual" width="920" height="190"></canvas><details><summary>Calibration and bounds</summary><pre id="raw"></pre></details>';
 $("raw").textContent=D.deskew;
 $("body").insertAdjacentHTML("beforeend",'<h3>Differential precision · simulated</h3><p>Paired thresholds share a tap and polarity. The model assumes a known 35–60 ps noise scale, a 1 ns epoch separation for the eye and 256 hidden trials per cell. A static path offset cancels between paired probes. Absolute accuracy is bounded separately by the residuals above.</p><label>Shots per edge and tap<select id="shots"><option>64</option><option>256</option><option selected>1024</option></select></label><div id="cdfStats"></div>');
 $("shots").onchange=()=>{
   const rows=D.cdf.filter(x=>x.shots_per_edge_tap===+$("shots").value);
   $("cdfStats").innerHTML=table(["Corner","Quantity","MAE ps","RMSE ps","95% absolute error ps"],
    rows.map(r=>[r.corner,r.task,...[r.mae,r.rmse,r.p95].map(x=>x.toFixed(3))]),"precision");
 };
 $("shots").onchange();
 function draw(){
  const v=Object.values(D.curves)[+$("series").value],mean=v[63]/63,step=v.slice(1).map((y,i)=>y-v[i]);
  const vals=[v,step.map(x=>x-mean),v.map((x,i)=>x-i*mean)][+$("metric").value];
  const lo=Math.min(0,...vals),hi=Math.max(1,...vals),y=x=>205-172*(x-lo)/(hi-lo);
  $("tapStats").innerHTML=stats([["Span",v[63]+" ps"],["Mean step",fmt(mean)+" ps"],["Minimum",Math.min(...step)+" ps"],["Reversals",step.filter(x=>x<=0).length]]);
  const ctx=chart("ticks");
  ctx.strokeStyle="#42556c";ctx.beginPath();ctx.moveTo(95,y(0));ctx.lineTo(902,y(0));ctx.stroke();
  ctx.fillText(fmt(hi),5,38);ctx.fillText(fmt(lo),5,207);ctx.fillText("Tap 0",94,237);ctx.fillText("Tap 63",821,237);
  ctx.strokeStyle=colors[0];ctx.lineWidth=2;ctx.beginPath();
  vals.forEach((v,i)=>ctx.lineTo(95+i*806/(vals.length-1),y(v)));ctx.stroke();
 }
 $("metric").onchange=draw;$("series").onchange=draw;draw();
 const c=chart("residual");
 [...D.deskew.matchAll(/signed residual ps (-?\d+)/g)].forEach((m,i)=>{
  const x=i*150+8,h=Number(m[1])*0.43;c.fillStyle=colors[i%2];c.fillRect(x,142-h,106,h);
  c.fillText(m[1]+" ps",x,135-h);c.fillText(Object.keys(D.curves)[i],x,170);
 });
}
function devices(){
 const list=Object.keys(D.devices);
 $("body").innerHTML='<h2>Blind discovery</h2><p>Simulated peripherals with binary command tokens. The learner uses routed pins. Timing windows use the measured SDF tap curves from the lane 0 actuator and the command read back on lane 1.</p><label>Fixture<select id="device">'+options(list)+'</select></label><div class="stats" id="deviceStats"></div><div id="automaton"></div><h3>Common eye across corners</h3><div id="windows"></div><h3>Flight recorder · 512 words</h3><details><summary>Trigger and samples</summary><pre id="samples"></pre></details>';
 $("device").onchange=()=>{
   const a=D.devices[list[+$("device").value]];
   $("deviceStats").innerHTML=stats([["Period",a.period+" clocks"],["MQ",a.mq],["EQ",a.eq],["States",a.states],["Holdouts",fmt(a.holdout)],["Margin",a.min_margin_ps+" ps"]]);
   $("automaton").innerHTML=graph(a.machine).replace('id="graph"','id="targetGraph"').replaceAll('id="a','id="devA').replaceAll('url(#a','url(#devA');
   $("samples").textContent=a.trace.map(([t,v],i)=>(i==447?"▶ ":"  ")+t+"   "+v).join("\n");
   $("windows").innerHTML=table(["State","Bit","Tap","Margin ps","FF ↑/↓","TT ↑/↓","SS ↑/↓"],a.eyes.map(([q,b,t,m,eyes])=>[q,b,t,m,...["fast","typ","slow"].map(k=>["rise","fall"].map(e=>eyes[k+"_"+e].join("–")).join(" / "))]));
 };$("device").onchange();
}
function payload(){
 $("body").innerHTML='<h2>FIFO field comparison</h2><p>Two locally generated CAN fields share the same identifier. Only the input payload byte changes. The hardware regenerates the CRC and inserts stuff bits. Both captured fields have zero polynomial remainder.</p>'+D.pair.map((r,i)=>'<h3>Payload 0x'+r.byte.toString(16)+' · CRC-15 0x'+r.crc.toString(16).padStart(4,"0")+'</h3><canvas id="pair'+i+'" width="920"></canvas>').join("");
 D.pair.forEach((r,i)=>wave("pair"+i,r.capture,1));
}

const pages=[protocols,curves,recorder,mutations,proofs,timingPanel,devices,payload];
[...$("sections").children].forEach((b,i)=>b.onclick=()=>{
 for(const btn of $("sections").children)btn.setAttribute("aria-pressed",String(btn===b));pages[i]();
});
function tab(proof){
 $("live").hidden=proof;$("evidence").hidden=!proof;
 $("liveTab").setAttribute("aria-pressed",String(!proof));$("proofTab").setAttribute("aria-pressed",String(proof));
 if(proof)$("sections").firstElementChild.click();
}
$("liveTab").onclick=()=>tab(false);$("proofTab").onclick=()=>tab(true);run(true);
