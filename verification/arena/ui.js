const $=id=>document.getElementById(id),D=JSON.parse($("data").textContent);
const fmt=x=>Number(x).toLocaleString("en-US"),esc=s=>String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const COLOR={stim:"#f4c542",target:"#4cc4ff",clone:"#c99bff",bad:"#ff5963",ink:"#e9eef5",muted:"#9aa7b8",grid:"#1b222d",line:"#2c3643"};
const frame=()=>new Promise(requestAnimationFrame);
if(/Signal-Lab\.html$/.test(location.pathname))$("layout").href="./";

const table=(head,rows,id="")=>'<table id="'+id+'"><thead><tr>'+head.map(x=>"<th>"+x+"</th>").join("")+"</tr></thead><tbody>"+
 rows.map((r,i)=>'<tr data-i="'+i+'">'+r.map(x=>"<td>"+x+"</td>").join("")+"</tr>").join("")+"</tbody></table>";
function save(name,text,type="text/plain"){
 const a=document.createElement("a");
 a.href=URL.createObjectURL(new Blob([text],{type}));a.download=name;a.click();
 setTimeout(()=>URL.revokeObjectURL(a.href),5000);
}

/* Logic analyzer. One renderer serves the live trace and recorded captures. */
function analyzer(canvas,{rows,clk=true,focusWheel=true,onview=()=>{}}){
 let data=null,view=[0,1],origin=0,mark=null,hover=-1,symbols=null,notes=null,message="";
 const left=()=>canvas.clientWidth<560?74:92;
 const clamp=(a,b)=>{
  const n=data.n,span=Math.min(Math.max(b-a,12),n);
  a=Math.min(Math.max(a,0),n-span);
  return [a,a+span];
 };
 function look(a,b){if(data){view=clamp(a,b);draw()}}
 function draw(){
  const w=canvas.clientWidth,h=canvas.clientHeight,r=devicePixelRatio||1;
  if(!w)return;
  if(canvas.width!==Math.round(w*r)||canvas.height!==Math.round(h*r)){canvas.width=Math.round(w*r);canvas.height=Math.round(h*r)}
  const c=canvas.getContext("2d"),x0=left(),wide=w-x0-8,ruler=20,off=Number(clk)+Number(Boolean(notes)),lanes=rows.length+off,step=(h-ruler-4)/lanes;
  c.setTransform(r,0,0,r,0,0);c.clearRect(0,0,w,h);
  c.font="600 12px ui-monospace,Consolas,monospace";c.textBaseline="middle";
  const names=[...(clk?[["CLK",0,COLOR.muted]]:[]),...(notes?[["DECODED",0,COLOR.muted]]:[]),...rows];
  names.forEach(([name,,color],i)=>{
   const y=ruler+step*(i+.5);
   c.fillStyle=color;c.textAlign="left";c.fillText(name,8,y);
   c.strokeStyle=COLOR.grid;c.lineWidth=1;c.beginPath();c.moveTo(x0,ruler+step*(i+1)+.5);c.lineTo(w-8,ruler+step*(i+1)+.5);c.stroke();
  });
  if(!data){
   c.strokeStyle="#354152";c.setLineDash([3,5]);
   names.forEach((_,i)=>{const y=ruler+step*(i+.78);c.beginPath();c.moveTo(x0,y);c.lineTo(w-8,y);c.stroke()});
   c.setLineDash([]);
   c.font="13px system-ui,sans-serif";c.textAlign="center";
   const y=ruler+step*lanes/2,tw=c.measureText(message).width+28;
   c.fillStyle="#0a0d12";c.fillRect(x0+(wide-tw)/2,y-14,tw,28);c.fillStyle=COLOR.muted;c.fillText(message,x0+wide/2,y);
   return;
  }
  const [a,b]=view,px=wide/(b-a),X=t=>x0+(t-a)*px;
  c.save();c.beginPath();c.rect(x0,0,wide,h);c.clip();
  // Ruler in clocks since GO of the selected run.
  const raw=(b-a)/Math.max(3,wide/95),mag=10**Math.floor(Math.log10(raw)),tickStep=px*16>=95&&raw<=16?16:[1,2,5,10].map(k=>k*mag).find(k=>k>=raw);
  c.font="11px ui-monospace,Consolas,monospace";c.textAlign="center";
  for(let t=Math.ceil((a-origin)/tickStep)*tickStep;t<=b-origin;t+=tickStep){
   const x=Math.round(X(t+origin))+.5;
   c.strokeStyle=COLOR.grid;c.beginPath();c.moveTo(x,ruler);c.lineTo(x,h);c.stroke();
   const text=fmt(Math.round(t)),half=c.measureText(text).width/2;
   if(mark!==null&&Math.abs(x-X(mark.at))<half+48)continue;
   c.fillStyle=COLOR.muted;c.fillText(text,Math.min(Math.max(x,x0+half),w-8-half),10);
  }
  if(symbols&&px*symbols.period>=11){
   c.font="600 11px ui-monospace,Consolas,monospace";
   const y=ruler+step*(off+.5);
   [...symbols.word].forEach((bit,i)=>{
    const x=X(symbols.start+(i+.5)*symbols.period);
    if(x<x0-20||x>w)return;
    c.fillStyle="#f4c54299";c.fillText(bit,x,y+(bit==="1"?3:-3));
   });
  }
  if(mark!==null){
   const row=i=>ruler+step*(off+i),end=Math.min(X(mark.end),w);
   c.fillStyle="#ff596326";c.fillRect(X(mark.at),row(1),Math.max(2,end-X(mark.at)),step*3);
  }
  const {sig,any,all,n}=data,s0=Math.max(0,Math.floor(a)),s1=Math.min(n,Math.ceil(b)+1);
  if(clk){
   const hi=ruler+step*.24,lo=ruler+step*.78;
   c.strokeStyle="#7b899c";c.fillStyle="#7b899c2e";c.lineWidth=1;
   if(px>=3.2){
    c.beginPath();
    for(let t=s0;t<s1;t++){c.lineTo(X(t),lo);c.lineTo(X(t+.5),lo);c.lineTo(X(t+.5),hi);c.lineTo(X(t+1),hi)}
    c.stroke();
   }else{c.fillRect(X(s0),hi,X(s1)-X(s0),lo-hi);c.strokeRect(X(s0),hi,X(s1)-X(s0),lo-hi)}
  }
  if(notes){
   // Decoded bytes, drawn over the clocks they came from. Two UART lines share the row.
   const split=notes.some(n=>n.line),high=split?(step-6)/2:step-10;
   c.font="600 11.5px ui-monospace,Consolas,monospace";c.textAlign="center";
   for(const n of notes){
    const x=X(n.from),e=X(n.to),y=ruler+4+(n.line?high+2:0);
    if(e<x0||x>w)continue;
    c.fillStyle={ok:"#1d4a3f",nack:"#5a2a30",mark:"#46505e"}[n.kind];
    c.fillRect(x+.5,y,Math.max(2,e-x-1),high);
    c.fillStyle="#f2f6fb";
    const l=Math.max(x,x0),m=Math.min(e,w-8),text=[n.text,n.text.replace(/ (ACK|NACK|R|W)\b/g,""),n.text.replace(/^(TX|RX) /,"")].find(t=>c.measureText(t).width<m-l-3);
    if(text)c.fillText(text,(l+m)/2,y+high/2+.5);
   }
  }
  rows.forEach(([,bit,color,gate],i)=>{
   const top=ruler+step*(i+off),hi=top+step*.2,lo=top+step*.8,y=v=>v?hi:lo;
   c.strokeStyle=color;c.lineWidth=1.8;c.lineJoin="round";
   if(px>=1){
    let on=false;c.beginPath();
    for(let t=s0;t<s1;t++){
     if(gate&&!(sig[t]&gate)){on=false;continue}
     const v=sig[t]&bit;
     if(on)c.lineTo(X(t),y(v));else c.moveTo(X(t),y(v));
     c.lineTo(X(t+1),y(v));on=true;
    }
    c.stroke();
   }else{
    c.fillStyle=color;
    const columns=Math.ceil(wide);
    for(let p=0;p<columns;p++){
     let t=Math.max(0,Math.floor(a+p/px)),stop=Math.min(n,Math.max(t+1,Math.floor(a+(p+1)/px))),u=0,v=255;
     while(t<stop){
      if(!(t&63)&&t+64<=stop){u|=any[t>>6];v&=all[t>>6];t+=64}
      else{u|=sig[t];v&=sig[t];t++}
     }
     if(gate&&!(u&gate))continue;
     if((u&bit)&&!(v&bit)){c.globalAlpha=.5;c.fillRect(x0+p,hi,1,lo-hi);c.globalAlpha=1}
     else c.fillRect(x0+p,y(u&bit)-1,1,2);
    }
   }
  });
  if(symbols?.compare&&px*symbols.period>=9){
   // The clone lane compares once per symbol, on the clock its rule fires.
   const y=ruler+step*(lanes-.5);
   c.fillStyle=COLOR.ink;
   [...symbols.word].forEach((_,i)=>{
    const x=X(symbols.start+i*symbols.period+symbols.compare);
    if(x<x0||x>w-8)return;
    c.beginPath();c.arc(x,y,2.4,0,7);c.fill();
   });
  }
  if(mark!==null){
   const x=X(mark.at);
   c.strokeStyle=COLOR.bad;c.lineWidth=2;c.beginPath();c.moveTo(x,ruler-3);c.lineTo(x,h);c.stroke();
   const text="clock "+fmt(mark.at-origin);
   c.font="600 12px ui-monospace,Consolas,monospace";
   const tw=c.measureText(text).width+14,bx=Math.min(Math.max(x-tw/2,x0),w-tw-8);
   c.fillStyle=COLOR.bad;c.fillRect(bx,0,tw,18);c.fillStyle="#190406";c.textAlign="left";c.fillText(text,bx+7,9.5);
  }
  if(hover>=a&&hover<b){c.strokeStyle="#ffffff70";c.lineWidth=1;const x=Math.round(X(Math.floor(hover)+.5))+.5;c.beginPath();c.moveTo(x,ruler);c.lineTo(x,h);c.stroke()}
  c.restore();
  onview({a,b,origin,hover:hover>=0?Math.floor(hover):-1,data,rows});
 }
 const at=x=>view[0]+(x-left())/(canvas.clientWidth-left()-8)*(view[1]-view[0]);
 function zoom(k,center=(view[0]+view[1])/2){if(data)look(center-(center-view[0])*k,center+(view[1]-center)*k)}
 const pan=k=>{const d=(view[1]-view[0])*k;look(view[0]+d,view[1]+d)};
 const touches=new Map();
 canvas.onpointerdown=e=>{touches.set(e.pointerId,e.offsetX);canvas.setPointerCapture(e.pointerId)};
 canvas.onpointermove=e=>{
  if(!data)return;
  const was=touches.get(e.pointerId);
  if(was===undefined){hover=e.offsetX>left()?at(e.offsetX):-1;draw();return}
  if(touches.size===1){const d=(was-e.offsetX)/(canvas.clientWidth-left()-8)*(view[1]-view[0]);touches.set(e.pointerId,e.offsetX);look(view[0]+d,view[1]+d)}
  else{
   const other=[...touches].find(([id])=>id!==e.pointerId)[1],before=Math.abs(was-other),after=Math.abs(e.offsetX-other);
   touches.set(e.pointerId,e.offsetX);
   if(before>4&&after>4)zoom(before/after,at((e.offsetX+other)/2));
  }
 };
 canvas.onpointerup=canvas.onpointercancel=e=>touches.delete(e.pointerId);
 canvas.onpointerleave=()=>{hover=-1;draw()};
 canvas.addEventListener("wheel",e=>{
  if(!data||(focusWheel&&document.activeElement!==canvas&&!e.ctrlKey))return;
  e.preventDefault();
  if(Math.abs(e.deltaX)>Math.abs(e.deltaY))pan(e.deltaX/800);else zoom(Math.exp(e.deltaY*.0016),at(e.offsetX));
 },{passive:false});
 canvas.addEventListener("keydown",e=>{
  const act={ArrowLeft:()=>pan(-.2),ArrowRight:()=>pan(.2),"+":()=>zoom(.7),"=":()=>zoom(.7),"-":()=>zoom(1.4)}[e.key];
  if(act&&data){e.preventDefault();act()}
 });
 new ResizeObserver(draw).observe(canvas);
 return {draw,look,zoom,rows(next,clock=true){rows=next;clk=clock;data=null;notes=null},clear(text){data=null;mark=null;symbols=null;notes=null;message=text;draw()},
  show(next,a,b,options={}){data=next;origin=options.origin??0;mark=options.mark??null;symbols=options.symbols??null;notes=options.notes??null;look(a,b)},
  get view(){return view}};
}
function packed(sig){
 const n=sig.length,any=new Uint8Array((n>>6)+1),all=new Uint8Array((n>>6)+1).fill(255);
 for(let i=0;i<n;i++){any[i>>6]|=sig[i];all[i>>6]&=sig[i]}
 return {n,sig,any,all};
}

/* State graph. A fixed-length annealing pass places states, then edges and
   labels are routed. The same machine always gets the same picture. */
function place(m,W,H){
 const n=m.length,pick=generator(4801+n),unit=()=>pick(1<<20)/(1<<20),depth=[...access(m).values()].map(s=>s.length),order=[...access(m).keys()];
 const level=[];order.forEach((q,i)=>level[q]=depth[i]);
 const dead=traps(m),max=Math.max(1,...depth),pad=34,gap=Math.min(n<9?128:96,Math.sqrt(W*H/n)*.72);
 const pos=m.map((_,q)=>[pad+(W-2*pad)*(n===1?.5:level[q]/max),pad+(H-2*pad)*(n===1?.5:unit())]);
 const links=[];
 m.forEach((row,q)=>row.forEach(([to])=>{if(to!==q&&!links.some(([a,b])=>(a===q&&b===to)||(a===to&&b===q)))links.push([q,to,dead.has(to)||dead.has(q)?.35:1])}));
 const side=(p,q,r)=>(q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0]);
 const cross=(a,b,c,d)=>side(a,b,c)*side(a,b,d)<0&&side(c,d,a)*side(c,d,b)<0;
 function near(p,a,b){
  const dx=b[0]-a[0],dy=b[1]-a[1],t=Math.max(0,Math.min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/(dx*dx+dy*dy||1)));
  return Math.hypot(p[0]-a[0]-t*dx,p[1]-a[1]-t*dy);
 }
 function cost(q){
  let e=0;const p=pos[q];
  for(let i=0;i<n;i++)if(i!==q){const d=Math.hypot(p[0]-pos[i][0],p[1]-pos[i][1]);if(d<gap)e+=((gap-d)/9)**2}
  for(const [a,b,w] of links){
   const own=a===q||b===q;
   if(!own){const d=near(p,pos[a],pos[b]);if(d<31)e+=((31-d)/4)**2;continue}
   const d=Math.hypot(pos[a][0]-pos[b][0],pos[a][1]-pos[b][1]);
   e+=w*(Math.max(0,d-gap)/26)**1.6;
   for(let i=0;i<n;i++)if(i!==a&&i!==b){const k=near(pos[i],pos[a],pos[b]);if(k<31)e+=((31-k)/4)**2}
   for(const [c,f,v] of links)if(c!==a&&c!==b&&f!==a&&f!==b&&cross(pos[a],pos[b],pos[c],pos[f]))e+=16*Math.min(w,v)+5;
  }
  return e+.006*Math.abs(p[0]-(pad+(W-2*pad)*level[q]/max));
 }
 const rounds=n<3?200:Math.min(9000,900*n);
 for(let k=0;k<rounds;k++){
  const heat=(1-k/rounds)**2,q=pick(n),old=pos[q],before=cost(q),reach=14+heat*W*.45;
  pos[q]=[Math.min(W-pad,Math.max(pad,old[0]+(unit()-.5)*2*reach)),Math.min(H-pad,Math.max(pad,old[1]+(unit()-.5)*2*reach))];
  const rise=cost(q)-before;
  if(rise>0&&unit()>=Math.exp(-rise/(.02+9*heat)))pos[q]=old;
 }
 // Stretch small results to use the card.
 if(n>1)for(const [k,size] of [[0,W],[1,H]]){
  const v=pos.map(p=>p[k]),lo=Math.min(...v),hi=Math.max(...v),room=size-2*pad-24,scale=Math.min(1.7,room/Math.max(1,hi-lo));
  for(const p of pos)p[k]=size/2+(p[k]-(lo+hi)/2)*scale;
 }
 return pos;
}
function drawGraph(m,fault){
 const box=$("graph"),W=Math.max(300,box.clientWidth),H=Math.max(220,box.clientHeight),pos=place(m,W,H),R=m.length>9?15:18,dead=traps(m);
 const edges=[];
 m.forEach((row,q)=>row.forEach(([to,y],bit)=>{
  const hit=fault&&fault.state===q&&fault.event!==undefined&&fault.bit===bit,same=edges.find(e=>e.q===q&&e.to===to);
  const part={bit,y,hit};
  if(same)same.parts.push(part);else edges.push({q,to,parts:[part]});
 }));
 const mid=[W/2,H/2],taken=pos.map(p=>[p[0]-R,p[1]-R,2*R,2*R]);
 let lines="",tags="";
 const overlap=(a,b)=>Math.max(0,Math.min(a[0]+a[2],b[0]+b[2])-Math.max(a[0],b[0]))*Math.max(0,Math.min(a[1]+a[3],b[1]+b[3])-Math.max(a[1],b[1]));
 for(const e of edges){
  const [x,y]=pos[e.q],[u,v]=pos[e.to],hit=e.parts.some(p=>p.hit),trap=dead.has(e.to);
  const text=e.parts.map(p=>p.bit+"/"+p.y).join(" "),tw=text.length*6.8+4;
  let path,spots=[];
  if(e.q===e.to){
   let ax=x-mid[0],ay=y-mid[1];
   // Point the loop at the least busy direction that stays inside the frame.
   const angles=Array.from({length:16},(_,i)=>i*Math.PI/8).map(t=>{
    const cx=x+Math.cos(t)*(R+17),cy=y+Math.sin(t)*(R+17);
    let bad=(cx<24||cx>W-24||cy<16||cy>H-16)?1e4:0;
    for(const f of edges)if(f!==e&&(f.q===e.q||f.to===e.q)){
     const o=pos[f.q===e.q?f.to:f.q],d=Math.abs(Math.atan2(Math.sin(Math.atan2(o[1]-y,o[0]-x)-t),Math.cos(Math.atan2(o[1]-y,o[0]-x)-t)));
     bad+=Math.max(0,1-d)**2*60;
    }
    return [bad-(Math.cos(t)*ax+Math.sin(t)*ay)*.01,t];
   }).sort((p,q)=>p[0]-q[0]);
   const t=angles[0][1],p=(da,r)=>[x+Math.cos(t+da)*r,y+Math.sin(t+da)*r],[a,b,c,d]=[p(-.5,R),p(-.62,R+27),p(.62,R+27),p(.5,R+3)];
   path="M"+a+" C"+b+" "+c+" "+d;
   for(const r of [R+27,R+33,R+22])spots.push([x+Math.cos(t)*(r+tw*.32*Math.abs(Math.cos(t))),y+Math.sin(t)*r]);
  }else{
   const L=Math.hypot(u-x,v-y)||1,dx=(u-x)/L,dy=(v-y)/L,both=edges.some(f=>f.q===e.to&&f.to===e.q),bend=both?Math.min(26,L*.16):Math.min(9,L*.05);
   const cx=(x+u)/2-dy*bend,cy=(y+v)/2+dx*bend,cut=(px,py,qx,qy,r)=>{const k=Math.hypot(qx-px,qy-py)||1;return [px+(qx-px)/k*r,py+(qy-py)/k*r]};
   const a=cut(x,y,cx,cy,R),b=cut(u,v,cx,cy,R+4);
   path="M"+a+" Q"+cx+" "+cy+" "+b;
   for(const t of [.5,.4,.6,.32,.68])spots.push([(1-t)**2*a[0]+2*t*(1-t)*cx+t*t*b[0],(1-t)**2*a[1]+2*t*(1-t)*cy+t*t*b[1]]);
  }
  const best=spots.map(([sx,sy],i)=>{const r=[sx-tw/2,sy-7,tw,14];return [taken.reduce((s,k)=>s+overlap(r,k),0)+i*4+(sx<tw/2||sx>W-tw/2?500:0),sx,sy,r]}).sort((p,q)=>p[0]-q[0])[0];
  taken.push(best[3]);
  const cls="edge"+(hit?" fault":trap?" trap":"");
  lines+='<g data-q="'+e.q+'" data-to="'+e.to+'"><path class="'+cls+'" d="'+path+'" marker-end="url(#'+(hit?"tipF":trap?"tipT":"tip")+')"/></g>';
  tags+='<g data-q="'+e.q+'" data-to="'+e.to+'"><text class="tag'+(hit?" fault":trap?" dim":"")+'" x="'+best[1]+'" y="'+(best[2]+4)+'">'+text+"</text></g>";
 }
 const nodes=pos.map(([x,y],q)=>'<g data-n="'+q+'"><circle class="node'+(q?"":" start")+(fault&&fault.state===q?" fault":"")+'" cx="'+x+'" cy="'+y+'" r="'+R+'"/><text x="'+x+'" y="'+(y+4)+'">S'+q+"</text></g>").join("");
 const tip=(id,color)=>'<marker id="'+id+'" viewBox="0 0 8 8" refX="6" refY="4" markerWidth="7" markerHeight="7" markerUnits="userSpaceOnUse" orient="auto"><path d="M0,0 L8,4 L0,8 Z" fill="'+color+'"/></marker>';
 box.innerHTML='<svg viewBox="0 0 '+W+" "+H+'" role="img" aria-label="Learned machine with '+m.length+' states"><defs>'+tip("tip","#8fa1b8")+tip("tipT","#4c5a6d")+tip("tipF",COLOR.bad)+"</defs>"+lines+nodes+tags+"</svg>";
 for(const g of box.querySelectorAll("[data-n]")){
  g.onpointerenter=()=>{for(const e of box.querySelectorAll("[data-q]"))e.classList.toggle("faded",e.dataset.q!==g.dataset.n&&e.dataset.to!==g.dataset.n)};
  g.onpointerleave=()=>{for(const e of box.querySelectorAll("[data-q]"))e.classList.remove("faded")};
 }
}

/* Overview strip under the waveform: the whole run, or the 512-clock recorder window. */
function overview(canvas,scope){
 let range=null;
 const x0=()=>canvas.clientWidth<560?74:92,wide=()=>canvas.clientWidth-x0()-8;
 function draw(){
  const w=canvas.clientWidth,h=canvas.clientHeight,r=devicePixelRatio||1;
  if(!w)return;
  canvas.width=Math.round(w*r);canvas.height=Math.round(h*r);
  const c=canvas.getContext("2d");c.setTransform(r,0,0,r,0,0);
  if(!range)return;
  const {a,b,data,rows,mark,label}=range,px=wide()/(b-a),X=t=>x0()+(t-a)*px,[u,v]=scope.view;
  c.font="600 11px ui-monospace,Consolas,monospace";c.textBaseline="middle";c.fillStyle=COLOR.muted;c.fillText(label,8,h/2);
  rows.forEach(([,bit,color],i)=>{
   const y=2+(h-4)*(i+.5)/rows.length;
   c.fillStyle=color;c.globalAlpha=.75;
   let last=-1;
   for(let t=Math.max(0,Math.floor(a));t<b&&t<data.n;t++)if(data.sig[t]&bit){const p=Math.floor(X(t));if(p!==last){c.fillRect(p,y-1,Math.max(1,px),2);last=p}}
  });
  c.globalAlpha=1;
  const l=Math.max(x0(),X(u)),e=Math.min(x0()+wide(),X(v));
  if(e>l){c.fillStyle="#ffffff1f";c.fillRect(l,0,e-l,h);c.strokeStyle="#9aa7b8";c.lineWidth=1;c.strokeRect(l+.5,.5,Math.max(2,e-l-1),h-1)}
  if(mark!==null){c.fillStyle=COLOR.bad;c.fillRect(X(mark)-1,0,3,h)}
 }
 const go=e=>{if(!range)return;const t=range.a+(e.offsetX-x0())/wide()*(range.b-range.a),[u,v]=scope.view;scope.look(t-(v-u)/2,t+(v-u)/2)};
 canvas.onpointerdown=e=>{canvas.setPointerCapture(e.pointerId);go(e)};
 canvas.onpointermove=e=>{if(e.buttons)go(e)};
 new ResizeObserver(draw).observe(canvas);
 return {draw,set(next){range=next;draw()},get range(){return range}};
}

/* Live tab state. */
const STORY="0".repeat(31)+"1011"+"011"+"10"+"1";
let rtl=null,preset="switch",target=null,result=null,ran=null,busy=false,selected=null,revealed=false,verilogText="",custom=null,scene=null,memory=null,cursor=-1;
const live={questions:0,shadow:0,round:0,states:0};
const LEARN=[["STIM",SIG.STIM,COLOR.stim],["TARGET",SIG.TARGET,COLOR.target],["CLONE",SIG.CLONE,COLOR.clone,SIG.CLONED],["MISMATCH",SIG.IRQ,COLOR.bad]];
const BUS={i2c:[["SCL",1,COLOR.stim],["SDA",2,COLOR.target],["PULL LOW",4,COLOR.clone]],
 spi:[["SCLK",1,COLOR.stim],["MOSI",2,COLOR.target],["MISO",4,COLOR.clone,16],["CS_N",8,"#7ee2a8"]],
 uart:[["TX",1,COLOR.clone],["RX",2,COLOR.target]]};
let map=null;
const scope=analyzer($("scope"),{rows:LEARN,onview({a,b,origin,hover,data,rows}){
 const s=hover>=0&&hover<data.n?data.sig[hover]:0;
 $("readout").textContent=hover>=0?"clock "+fmt(hover-origin)+"   "+rows.map(([k,bit,,gate])=>k+" "+(gate&&!(s&gate)?"–":s&bit?1:0)).join("  "):
  "clocks "+fmt(Math.round(a-origin))+" to "+fmt(Math.round(b-origin))+" since GO"+(innerWidth<1000?"":selected&&!ran&&selected.kind!=="swap"?". White dots mark each compare.":". Drag to pan, click then wheel to zoom.");
 map?.draw();
 if(hover>=0)pinsAt(ran?selected.start+hover:hover);
}});
map=overview($("map"),scope);
const PRESET={switch:"Threshold switch",mystery:"Hidden mystery chip",custom:"Custom machine"};
const TITLE={i2c:s=>"I2C target 0x"+s.address.toString(16).padStart(2,"0"),spi:s=>"SPI target, mode "+s.mode,uart:s=>"UART, "+fmt(s.rate)+" baud"};
const FLOW={mystery:["Probe","Clone","Verify","Export"],glitch:["Probe","Clone","Compare","Catch"],protocols:["I2C","SPI","UART","Export"]};
const say=(text,kind="")=>{for(const id of ["status","deviceStatus"]){$(id).textContent=text;$(id).className="status "+kind}};
function steps(at,kind="now"){
 $("steps").innerHTML=FLOW[scene??"mystery"].map((s,i)=>'<li data-n="'+(i+1)+'" class="'+(i<at?"done":i===at?kind:"")+'">'+s+"</li>").join("");
}
const randomMachine=n=>Array.from({length:n},()=>[0,1].map(()=>[Math.floor(Math.random()*n),Math.floor(Math.random()*2)]));
function mystery(){
 // Keep drawing until every state is reachable and no two behave alike, so the
 // state count is a fair thing to guess.
 for(;;){
  const n=4+Math.floor(Math.random()*5),m=randomMachine(n);
  if(access(m).size!==n)continue;
  let distinct=true;
  for(let i=0;i<n&&distinct;i++)for(let j=0;j<i;j++)if(distinguish(m,i,j)===null){distinct=false;break}
  if(distinct)return m;
 }
}
function readCustom(){
 const cells=[...document.querySelectorAll("#dutTable input")],n=cells.length/2,m=Array.from({length:n},()=>[]);
 let error="";
 cells.forEach((el,i)=>{
  const hit=el.value.trim().match(/^[sS]?([0-9]+)\s*[\/ ,]\s*([01])$/),ok=hit&&+hit[1]<n;
  el.classList.toggle("wrong",!ok);el.setAttribute("aria-invalid",String(!ok));
  if(ok)m[i>>1][i&1]=[+hit[1],+hit[2]];
  else if(!error)error="S"+(i>>1)+", input "+(i&1)+": write next state / reply, like 1/0. The next state must be S0"+(n>1?" to S"+(n-1):"")+".";
 });
 return error?{error}:{m};
}
function renderTarget(){
 const T=target,cell=([next,y])=>"S"+next+" / "+y;
 const masked=preset==="mystery"&&!revealed;
 $("dutNote").textContent={
  switch:"14 states. The learner gets no part of this table. It has to find the unlock code 1 0 1 1 through the pins.",
  mystery:masked?"4 to 8 states, drawn at random. Even the state count stays hidden until you reveal it.":"The hidden table, with "+T.table.length+" states.",
  custom:"Each cell is next state / reply. Start is S0."}[preset];
 const rows=masked?Array.from({length:8},(_,i)=>["S"+i,"???","???"]):
  preset==="custom"?custom.map((row,q)=>["S"+q,...row.map(([next,y],b)=>'<input value="'+next+"/"+y+'" aria-label="S'+q+" input "+b+'" spellcheck="false" autocomplete="off">')]):
  T.table.map((row,q)=>[preset==="switch"?T.names[q]:"S"+q,...row.map(([next,y])=>preset==="switch"?T.names[next]+" / "+y:cell([next,y]))]);
 $("dutTable").innerHTML=table(["State","Input 0","Input 1"],rows);
 $("dutTools").innerHTML=preset==="mystery"?'<button id="redraw">New chip</button>':
  preset==="custom"?'<label>States <select id="count">'+[1,2,3,4,5,6,7,8].map(k=>"<option"+(k===custom.length?" selected":"")+">"+k+"</option>").join("")+'</select></label><button id="shuffle">Shuffle</button>':"";
 if($("redraw"))$("redraw").onclick=()=>pickDevice("mystery");
 if($("shuffle"))$("shuffle").onclick=()=>{custom=randomMachine(custom.length);setCustom()};
 if($("count"))$("count").onchange=e=>{const n=+e.target.value;custom=Array.from({length:n},(_,q)=>[0,1].map(b=>{const [next,y]=custom[q]?.[b]??[b?(q+1)%n:q,0];return [Math.min(next,n-1),y]}));setCustom()};
 for(const el of document.querySelectorAll("#dutTable input"))el.oninput=()=>{
  const r=readCustom();
  if(r.m){custom=r.m;target={table:custom}}
  invalidate(r.error||"Modified. Click Run Discovery.",r.error?"error":"modified");
  if(r.error)$("run").disabled=true;
 };
}
function setCustom(){target={table:custom};renderTarget();invalidate("Modified. Click Run Discovery.","modified")}
function choose(name){
 preset=name;revealed=false;result=null;
 for(const b of document.querySelectorAll("[data-preset]"))b.setAttribute("aria-pressed",String(b.dataset.preset===name));
 if(name==="switch")target=thresholdSwitch();
 else if(name==="mystery")target={table:mystery()};
 else{custom??=[[[0,0],[1,0]],[[2,1],[0,0]],[[2,0],[3,1]],[[4,1],[1,0]],[[0,1],[3,0]]];target={table:custom}}
 renderTarget();
}
function pickDevice(name){setScene(null);choose(name);invalidate(name==="mystery"?"New hidden chip. Click Run Discovery.":"Ready. Click Run Discovery.")}
function setScene(name){
 scene=name;
 for(const b of document.querySelectorAll("[data-scene]"))b.setAttribute("aria-pressed",String(b.dataset.scene===name));
}
const EXPORTS=["getV","getVcd","getJson","copy"],ZOOM=["zoomIn","zoomOut","zoomFit"];
const MYSTERY_ART='<svg viewBox="0 0 210 74" aria-hidden="true"><g fill="none" stroke="#4c5a6d" stroke-width="1.5" stroke-dasharray="4 4"><circle cx="35" cy="37" r="20"/><circle cx="105" cy="37" r="20"/><circle cx="175" cy="37" r="20"/><path d="M56 37H84M126 37H154"/></g><g fill="#9aa7b8"><text x="35" y="42">?</text><text x="105" y="42">?</text><text x="175" y="42">?</text></g></svg>';
function invalidate(text,kind=""){
 result=null;ran=null;selected=null;verilogText="";memory=null;cursor=-1;
 for(const id of [...EXPORTS,...ZOOM,"site"])$(id).disabled=true;
 for(const id of ["inject","reveal"])$(id).hidden=true;
 $("site").innerHTML="<option>Run discovery first</option>";
 $("fileTitle").textContent="Verilog export";$("code").innerHTML='<span class="com">// Synthesizable Verilog appears here after a run.\n// It is written from what the chip learned or executed.</span>';$("proof").textContent="";
 $("chips").innerHTML="";$("readout").textContent=rtl?"Every chip pin is sampled on every clock.":"";$("witness").innerHTML="";
 scope.rows(LEARN);scope.clear(rtl?innerWidth<700?"Pick a demo above.":"Pick a demo above. The chip's pins appear here, clock by clock.":"Loading the compiled chip");map.set(null);
 $("graphTitle").textContent="Learned state graph";$("caption").textContent="";
 $("graph").innerHTML='<div class="empty">'+MYSTERY_ART+"<span>Nothing learned yet.</span></div>";
 $("pins").textContent="Run something, then point at the waveform.";$("tapeRaw").textContent="Empty. It fills when a glitch is caught.";
 Object.assign(live,{questions:0,shadow:0,round:0,states:0});paintMetrics(0);paintBudget();
 $("log").innerHTML="<li>Each step of a run is listed here with its chip clock.</li>";
 steps(-1);say(text,kind);
 $("run").disabled=!rtl;
}
function paintMetrics(clocks){
 $("metrics").innerHTML=[["Questions",live.questions],["Shadow runs",live.shadow],["States found",live.states],["Rounds",live.round],["Chip clocks",clocks],["Clone replies",result?.swap?fmt(result.swap.symbols-result.swap.mismatches)+"/"+fmt(result.swap.symbols):"–"]]
  .map(([k,v])=>"<div><small>"+k+"</small><b>"+(typeof v==="number"?fmt(v):v)+"</b></div>").join("");
}
function note(html,kind=""){
 $("log").insertAdjacentHTML("beforeend",'<li class="'+kind+'"><time>'+fmt(rtl.cycles)+"</time>"+html+"</li>");
 $("log").scrollTop=1e6;
}

/* SRAM budget. `memory` is {lanes:[{role,words:Map,states}],main,text}. */
const snapshot=roles=>rtl.banks.map((bank,i)=>({role:roles[i]??"free",words:new Map(bank),states:0}));
function paintBudget(){
 const m=memory??{lanes:[0,1,2,3].map(()=>({role:"empty",words:new Map(),states:0})),main:1,text:"Each lane has 512 words, 8 KiB in total. Shadow mode holds 32 states. A clone running alone has room for 170."};
 const lane=m.lanes[m.main],used=lane.words.size,share=used/5.12;
 $("budget").innerHTML='<div class="big"><b>'+lane.states+"</b><span>"+(lane.states===1?"state":"states")+"</span><b>"+used+"</b><span>/ 512 words</span></div>"+
  '<div class="bar" role="meter" aria-label="Lane '+m.main+' SRAM words used" aria-valuemin="0" aria-valuemax="512" aria-valuenow="'+used+'"><i style="width:'+share+"%"+(used?"":";min-width:0")+'"></i></div><p>'+(used?share.toFixed(1)+"% of lane "+m.main+". ":"")+m.text+'</p><div class="banks">'+
  m.lanes.map((l,i)=>"<div><span>Lane "+i+", "+l.role+"</span><span>"+l.words.size+'</span><canvas data-bank="'+i+'" title="512 words, one cell each"></canvas></div>').join("")+"</div>";
 for(const el of $("budget").querySelectorAll("canvas")){
  const i=+el.dataset.bank,w=el.clientWidth||248,h=16,r=devicePixelRatio||1,c=el.getContext("2d");
  el.width=w*r;el.height=h*r;c.scale(r,r);
  for(let a=0;a<512;a++){c.fillStyle=m.lanes[i].words.has(a)?(i===m.main?COLOR.clone:COLOR.target):"#1d2530";c.fillRect((a>>2)*w/128,(a&3)*4,w/128-.4,3.4)}
 }
 paintWords();
}
function paintWords(){
 const words=memory?.lanes[+$("bank").value].words,PIN=["hold","low","high","tx bit","release","toggle","crc","open drain"];
 $("words").innerHTML=words?.size?table(["Address","Word","Next","Pin"],[...words].sort((a,b)=>a[0]-b[0]).map(([a,w])=>[a,"0x"+(w>>>0).toString(16).padStart(8,"0"),...(memory.recorder&&$("bank").value==="3"?["–","trace"]:memory.wide||(memory.fixed??[]).includes(+$("bank").value)?["S"+(w>>>27),PIN[w>>>23&7]]:[w>>>23,PIN[w>>>17&7]])])):'<p class="muted small">No words loaded in this lane.</p>';
}
$("bank").onchange=paintWords;
const bin=(x,n=8)=>x.toString(2).padStart(n,"0");
function pinsAt(i){
 if(i===cursor||!rtl||i<0||i>=rtl.cycles)return;
 cursor=i;
 if(!$("inspector").open)return;
 const {pins,host}=rtl.trace,p=pins[i],h=host[i];
 $("pins").textContent="clock    "+fmt(i-(selected?.start??0))+" since GO, "+fmt(i)+" since reset\nui_in    "+bin(h&255)+"  0x"+(h&255).toString(16).padStart(2,"0")+"\nuio_in   "+bin(p&255)+"\nuo_out   "+bin(p>>>24)+"\nuio_out  "+bin(p>>>16&255)+"\nuio_oe   "+bin(p>>>8&255);
}
$("inspector").ontoggle=()=>{if(selected){const i=cursor<0?selected.start+Math.max(0,selected.trigger):cursor;cursor=-1;pinsAt(i)}};

let lastPaint=0;
async function breathe(){
 // Hand the page a frame at most every 12 ms of work. There are no timers.
 if(performance.now()-lastPaint<12)return;
 paintMetrics(rtl.cycles);
 if(!ran){
  say("Running on the chip. Round "+live.round+", "+live.states+" states, "+fmt(rtl.cycles)+" clocks.");
  const {n}=rtl.trace,seg=rtl.segments.at(-1);
  scope.show(rtl.trace,n-Math.min(n,420),n,{origin:seg?seg.start:0});
 }
 await frame();lastPaint=performance.now();
}
function lock(on){
 busy=on;
 for(const el of document.querySelectorAll(".scenes button,.strip button,.dut button,.dut select,.dut input,.export button,#getVcd,#getJson"))el.disabled=on;
}

/* Captured runs. */
const guess=r=>r.failure?"Guess "+r.round+" wrong":"Guess "+r.round+" right";
function captures(){
 if(ran){
  const pick=f=>ran.find(f);
  return [["I2C 0x52",pick(s=>s.address===0x52)],...[0,1,2,3].map(m=>["SPI mode "+m,pick(s=>s.mode===m&&s.cut===null)]),["SPI abort",pick(s=>s.mode===0&&s.cut===11)],...[1000000,115200,9600].map(r=>["UART "+(r===1000000?"1M":fmt(r)),pick(s=>s.rate===r)])]
   .filter(([,seg])=>seg).map(([name,seg])=>({name,seg,title:TITLE[seg.kind](seg)}));
 }
 const list=result.rounds.map(r=>({name:result.rounds.length>4?"#"+r.round+(r.failure?" wrong":" right"):guess(r),file:"round_"+r.round,seg:r.seg,hit:Boolean(r.failure),title:r.failure?"Shadow run that exposed guess "+r.round:"Last shadow run of the final guess"}));
 list.push({name:"Clone alone",file:"swap",seg:result.swapSeg,title:"The clone drives the pin. The device is disconnected."});
 list.push({name:"Healthy",seg:result.control,title:"The glitch sequence before the glitch"});
 if(result.fault)list.push({name:"Glitch",file:"fault",seg:result.fault.seg,hit:true,title:"The same sequence with one device output bit flipped"});
 return list;
}
function select(seg){
 selected=seg;cursor=-1;
 const list=captures();
 $("chips").innerHTML=list.map((c,i)=>'<button data-c="'+i+'" title="'+c.title+'" aria-pressed="'+(c.seg===seg)+'"'+(c.hit?' class="hit"':"")+">"+c.name+(c.hit?" @ "+fmt(c.seg.trigger):"")+"</button>").join("");
 $("chips").querySelector('[aria-pressed="true"]')?.scrollIntoView({block:"nearest",inline:"nearest"});
 for(const b of $("chips").children)b.onclick=()=>select(list[b.dataset.c].seg);
 for(const id of [...ZOOM,"getVcd"])$(id).disabled=false;
 if(ran)return selectProtocol(seg);
 const T=rtl.period,ends=seg.start+(seg.trigger>=0?seg.trigger:seg===result.control?(seg.word.length-1)*T+3:seg.word.length*T),shown=Math.min(13,Math.ceil(seg.word.length))*T;
 const narrow=innerWidth<700?.5:1,b=ends+(seg.trigger>=0||seg===result.control?26*narrow:6),a=Math.max(seg.start-8,b-shown*narrow),glitch=result.fault?.seg===seg;
 // For a caught glitch the strip shows exactly what the on-chip recorder kept.
 const from=glitch?seg.start+result.fault.recorder[0][0]:seg.start,to=glitch?seg.start+result.fault.recorder.at(-1)[0]+1:seg.end;
 map.set({a:from,b:to,data:rtl.trace,rows:LEARN.slice(0,3),mark:seg.trigger>=0?seg.start+seg.trigger:null,label:glitch?"RECORDER":"WHOLE RUN"});
 scope.show(rtl.trace,a,Math.max(b,a+96),{origin:seg.start,symbols:{start:seg.start,period:T,compare:seg.kind==="swap"?0:3,word:seg.trigger>=0?seg.word.slice(0,Math.floor(seg.trigger/T)+1):seg.word},
  mark:seg.trigger>=0?{at:seg.start+seg.trigger,end:seg.end}:null});
 const f=glitch&&result.fault,at=result.rounds.find(r=>r.seg===seg)?.failure;
 $("witness").innerHTML=(f||at?[["Expected",(f||at).expected],["Got",(f||at).observed],["State","S"+(f||at).state],["Witness","0x"+(f||at).hex],...(f?[["Recorder",f.recorder.length+" clocks"]]:[])]:[]).map(([k,v])=>"<span>"+k+"<b>"+v+"</b></span>").join("")||(seg===result.swapSeg?"<span>The device is unplugged from the chip. TARGET shows what it would have said.</span>":"");
 pinsAt(seg.start+Math.max(0,seg.trigger));
}
$("zoomIn").onclick=()=>scope.zoom(.6);$("zoomOut").onclick=()=>scope.zoom(1.7);
$("zoomFit").onclick=()=>{const r=map.range;if(r)scope.look(r.a-(ran?0:4),r.b)};

function showVerilog(base,text,proof){
 verilogText=text;
 $("code").innerHTML=esc(text).split("\n").map(line=>{
  const at=line.indexOf("//"),code=at<0?line:line.slice(0,at),rest=at<0?"":'<span class="com">'+line.slice(at)+"</span>";
  return code.replace(/\b(\d+'[bd]\d+)\b|\b(module|endmodule|input|output|wire|reg|always|assign|localparam|posedge|begin|end|if|else|case|endcase|default)\b/g,(x,num)=>'<span class="'+(num?"num":"kw")+'">'+x+"</span>")+rest;
 }).join("\n");
 $("code").scrollTop=0;$("fileTitle").textContent=base+".v";$("proof").textContent=proof;
 for(const id of EXPORTS)$(id).disabled=false;
}
function finishFiles(){
 const m=result.machine;
 showVerilog("recovered_"+preset,verilog("recovered_"+preset,m,["Recovered by Signal Lab from a live run of the compiled V2 RTL at "+D.v2.commit.slice(0,7)+".",
  "Target: "+PRESET[preset]+". "+m.length+" states, "+2*m.length+" rules, "+result.queries+" questions, "+result.trials+" shadow runs."]),
  m.length+(m.length===1?" state, ":" states, ")+2*m.length+" rules. The clone gave "+fmt(result.swap.symbols-result.swap.mismatches)+" of "+fmt(result.swap.symbols)+" right replies.");
}
function certify(){
 const chip={commit:D.v2.commit,wasm_sha256:D.wasm.sha256,simulation:"Verilator RTL in WebAssembly, cycle accurate, no gate delays"};
 if(ran)return {format:"signal-lab-protocols/1",created:new Date().toISOString(),chip,passed:ran.filter(s=>s.pass).length,sessions:ran.map(s=>({
  protocol:s.kind,...(s.kind==="i2c"?{address:s.address,refuses:s.address^1}:s.kind==="spi"?{mode:s.mode,abort_after_edges:s.cut}:{baud:s.rate}),chip_sent:s.sent,chip_received:s.received,clocks:s.end-s.start,pass:s.pass})),chip_clocks:rtl.cycles};
 const r=result,f=r.fault;
 return {format:"signal-lab-certificate/2",target:PRESET[preset],created:new Date().toISOString(),chip,
  period:r.period,machine:r.machine,...certificate(r.machine),questions:r.queries,shadow_runs:r.trials,
  exhaustive_for_states:r.bound||null,
  rounds:r.rounds.map(x=>({round:x.round,states:x.states,questions:x.queries,shadow_runs:x.trials,
   counterexample:x.failure&&{input:x.failure.word,clock:x.failure.clock,witness:x.failure.hex}})),
  swap:{format:"variable stride",sram_words:r.swap.words,transactions:r.swap.transactions,replies:r.swap.symbols,mismatches:r.swap.mismatches,seed:r.swap.seed},
  reference_check:{equal:r.score.equal,reachable_pairs:r.score.pairs??null},
  fault:f?{state:f.state,input:f.bit,expected:f.expected,observed:f.observed,sequence:f.seg.word,clock:f.clock,witness:f.hex,
   recorder_words:f.recorder.length,recorder_clocks:[f.recorder[0][0],f.recorder.at(-1)[0]]}:null,chip_clocks:rtl.cycles};
}
$("getV").onclick=()=>save($("fileTitle").textContent,verilogText);
$("getJson").onclick=()=>save("signal_lab_"+(ran?"protocols":preset)+"_certificate.json",JSON.stringify(certify(),null,1)+"\n","application/json");
$("getVcd").onclick=()=>{
 if(ran){const t=TITLE[selected.kind](selected);return save(t.toLowerCase().replace(/[^a-z0-9]+/g,"_")+(selected.cut!=null?"_abort":"")+".vcd",vcd(rtl.trace,selected,t))}
 const c=captures().find(x=>x.seg===selected),name=c.file??c.name.toLowerCase();
 save("signal_lab_"+preset+"_"+name+".vcd",vcd(rtl.trace,selected,PRESET[preset]+", "+c.name+" run. Input "+selected.word));
};
$("copy").onclick=async()=>{
 let ok=true;
 try{await navigator.clipboard.writeText(verilogText)}
 catch{const t=document.createElement("textarea");t.value=verilogText;document.body.append(t);t.select();ok=document.execCommand("copy");t.remove()}
 $("copy").textContent=ok?"Copied":"Copy failed";setTimeout(()=>$("copy").textContent="Copy",1400);
};

/* Discovery and the glitch. */
const siteName=s=>"S"+s.state+", input "+s.bit+": reply "+s.reply+" → "+(1-s.reply);
function fillSites(){
 const sites=faultSites(result.machine);
 let first=sites.reduce((a,b)=>b.path.length>a.path.length||(b.path.length===a.path.length&&b.reply>a.reply)?b:a);
 if(preset==="switch"){
  let q=0;for(const x of STORY.slice(0,-1))q=result.machine[q][x][0];
  first=sites.find(s=>s.state===q&&s.bit===1);
 }
 result.sites=sites;result.story=first;
 $("site").innerHTML=sites.map((s,i)=>'<option value="'+i+'"'+(s===first?" selected":"")+">"+siteName(s)+"</option>").join("");
}
const currentSite=()=>result.sites[+$("site").value];
const wordFor=site=>preset==="switch"&&site===result.story?STORY:faultWord(result.machine,site);
function showGraph(){
 const m=result.machine,f=result.fault;
 $("graphTitle").textContent="Learned state graph, "+m.length+(m.length===1?" state":" states");
 if(revealed){
  // Pair each hidden state with the learned state that the same inputs reach.
  const T=target.table,pair=new Map([[0,0]]);
  for(const [a,b] of pair)for(const x of [0,1])if(!pair.has(T[a][x][0]))pair.set(T[a][x][0],m[b][x][0]);
  $("graphTitle").textContent="Hidden chip against the clone";
  $("caption").textContent=result.score.equal?"Same machine":"Different after input "+result.score.word;
  $("graph").innerHTML=table(["Hidden state","Learned as","Input 0","Input 1","Same"],[...pair].sort((a,b)=>a[0]-b[0]).map(([a,b])=>["H"+a,"S"+b,...[0,1].map(x=>"H"+T[a][x][0]+" / "+T[a][x][1]),[0,1].every(x=>T[a][x][1]===m[b][x][1]&&pair.get(T[a][x][0])===m[b][x][0])?"yes":"NO"]));
  return;
 }
 $("caption").textContent="arrow label: input / reply";
 drawGraph(m,f&&{state:f.state,bit:f.bit,event:f.event});
}
async function run(){
 if(busy||!rtl)return;
 if(preset==="custom"){const r=readCustom();if(r.error){say(r.error,"error");return}target={table:r.m}}
 const truth=target.table;
 invalidate("Running on the chip");lock(true);$("log").innerHTML="";steps(0);
 revealed=false;renderTarget();lock(true);
 const began=performance.now();lastPaint=began;
 try{
  const dev=device(truth);
  const found=await discover(rtl,dev,{random:D.random,bound:preset==="switch"?0:8,breathe,report(e){
   if(e.type==="period")note("<b>Period.</b> The chip measured "+e.period+" clocks per symbol from the device's beacon.");
   if(e.type==="progress"){live.questions=e.queries;live.shadow=e.trials}
   if(e.type==="guess"){live.round=e.round;live.states=e.states;$("graphTitle").textContent="Guess "+e.round+", "+e.states+(e.states===1?" state":" states");drawGraph(e.machine)}
   if(e.type==="round")note("<b>Round "+e.round+": "+e.states+(e.states===1?" state":" states")+".</b> "+(e.failure?
    "Shadow run "+e.trials+" disagreed at clock "+fmt(e.failure.clock)+". Clone said "+e.failure.expected+", device said "+e.failure.observed+". Witness <code>0x"+e.failure.hex+"</code>":
    fmt(e.trials)+" shadow runs, no mismatch. The chip's coverage bits show every state visited."),e.failure?"hit":"ok");
  }});
  // Keep the last shadow segment of every round for the capture list.
  result=found;
  let at=0;const shadows=rtl.segments.filter(s=>s.kind==="shadow");
  for(const r of found.rounds){at+=r.trials;r.seg=shadows[at-1]}
  const m=found.machine;
  steps(1);await frame();
  result.swap=await swap(rtl,dev,m,{seed:1+Math.floor(Math.random()*4e9),breathe});
  result.swapSeg=rtl.segments.at(-1);
  memory={lanes:snapshot(["stimulus","clone","free","reply echo"]),main:1,fixed:[0],text:"At 3 words per state a lane has room for 170. Learning stops at 32, the shadow mode limit."};
  memory.lanes[1].states=m.length;result.memory=memory;
  if(memory.lanes[1].words.size!==result.swap.words)throw Error("The SRAM map does not match the loaded clone.");
  note("<b>Clone.</b> Device unplugged. The clone answers from "+result.swap.words+" SRAM words. "+fmt(result.swap.symbols-result.swap.mismatches)+" of "+fmt(result.swap.symbols)+" replies match across "+result.swap.transactions+" new sequences.",result.swap.mismatches?"hit":"ok");
  steps(2);await frame();
  result.score=compareMachines(truth,m);
  note("<b>Check.</b> "+(result.score.equal?"Scored against the device table after learning. Same machine on all "+result.score.pairs+" reachable pairs.":"The learned machine differs after input "+result.score.word+"."),result.score.equal?"ok":"hit");
  const lost=truth.length-access(truth).size;
  if(lost)note("<b>Unreachable.</b> "+lost+(lost===1?" state":" states")+" in your table cannot be reached from S0, so no input can reveal "+(lost===1?"it":"them")+".");
  fillSites();
  result.control=inject(rtl,dev,m,wordFor(currentSite())).control;
  live.states=m.length;
  finishFiles();lock(false);renderTarget();showGraph();select(scene==="mystery"?result.swapSeg:result.control);paintMetrics(rtl.cycles);paintBudget();
  $("site").disabled=false;$("inject").hidden=false;$("reveal").hidden=preset!=="mystery";$("reveal").textContent="Reveal hidden chip";
  steps(scene==="glitch"?3:4);
  if(!result.score.equal||result.swap.mismatches)say("The clone differs from the device. See the transcript.","error");
  else say((scene==="mystery"?"Cloned. ":"Learned. ")+m.length+(m.length===1?" state":" states")+", exact match, "+fmt(rtl.cycles)+" chip clocks in "+((performance.now()-began)/1000).toFixed(1)+" s.","done");
 }catch(e){
  lock(false);invalidate("Run stopped: "+e.message,"error");renderTarget();console.error(e);
 }
}
async function strike(){
 if(busy||!result)return;
 lock(true);say("Running again with one reply bit flipped.");await frame();
 try{
  const dev=device(target.table),site=currentSite(),word=wordFor(site),pair=inject(rtl,dev,result.machine,word);
  const f=pair.strike();
  result.control=pair.control;result.fault={...f,bit:site.bit};
  if(f.state!==site.state)throw Error("The witness names a different state.");
  note("<b>Glitch.</b> Flipped the device's reply at "+siteName(site).replace(": "," (")+"). The shadow lane caught it at clock "+fmt(f.clock)+". Witness <code>0x"+f.hex+"</code>. All "+f.recorder.length+" recorder words match the pins.","hit");
  memory={lanes:snapshot(["stimulus","shadow clone","free","flight recorder"]),main:1,wide:true,recorder:true,text:"Shadow mode holds 32 states, because the mismatch witness has 5 state bits."};
  memory.lanes[1].words=new Map(rtl.shadowImage(result.machine));memory.lanes[1].states=result.machine.length;
  memory.lanes[3].words=new Map(f.recorder.map(([t,w])=>[t&511,w]));
  $("tapeRaw").textContent=f.recorder.filter(([t])=>Math.abs(t-f.clock)<5).map(([t,w])=>"clock "+String(t).padStart(5)+"  0x"+w.toString(16).padStart(8,"0")+(t===f.clock?"  <- first mismatch":"")).join("\n");
  lock(false);revealed=false;$("reveal").textContent="Reveal hidden chip";showGraph();select(f.seg);paintMetrics(rtl.cycles);paintBudget();
  if(scene==="glitch")steps(3,"hit");
  say("Caught at clock "+fmt(f.clock)+" in S"+f.state+": expected "+f.expected+", got "+f.observed+".","fault");
 }catch(e){lock(false);say("Glitch run stopped: "+e.message,"error");console.error(e)}
}
$("reveal").onclick=()=>{revealed=!revealed;$("reveal").textContent=revealed?"Show state graph":"Reveal hidden chip";renderTarget();showGraph()};

/* Protocols. */
function drawSuite(total=195){
 const cell=(s,label)=>'<button tabindex="-1" title="'+label+'" aria-label="'+label+(s?s.pass?", pass":", fail":", not run")+'"'+(s?' data-s="'+ran.indexOf(s)+'" class="'+(s.pass?"pass":"fail")+'" aria-pressed="'+(s===selected)+'"':" disabled")+"></button>";
 const i2c=ran.filter(s=>s.kind==="i2c"),spi=ran.filter(s=>s.kind==="spi"),uart=ran.filter(s=>s.kind==="uart"),ok=l=>l.filter(s=>s.pass).length;
 $("graphTitle").textContent="Live protocol sessions";$("caption").textContent=ok(ran)+" of "+total+" pass. Click any cell.";
 $("graph").innerHTML='<div class="suite"><div><h3>I2C target<span>'+ok(i2c)+' of 128 addresses</span></h3><div class="cells" style="grid-template-columns:repeat(32,1fr)">'+Array.from({length:128},(_,a)=>cell(i2c[a],"I2C address 0x"+a.toString(16).padStart(2,"0"))).join("")+"</div></div>"+
  '<div><h3>SPI target, 10 MHz<span>'+ok(spi)+' of 64, clean and CS aborts</span></h3><div class="modes">'+[0,1,2,3].map(m=>"<span>mode "+m+'</span><div class="cells" style="grid-template-columns:repeat(16,1fr)">'+Array.from({length:16},(_,k)=>cell(spi[16*m+k],"SPI mode "+m+(k?", abort after "+(k-1)+" edges":", clean frame"))).join("")+"</div>").join("")+"</div></div>"+
  '<div class="rates"><h3>UART</h3>'+[1000000,115200,9600].map((r,i)=>uart[i]?'<button data-s="'+ran.indexOf(uart[i])+'" class="'+(uart[i].pass?"pass":"fail")+'" aria-pressed="'+(uart[i]===selected)+'">'+fmt(r)+" baud</button>":"<button disabled>"+fmt(r)+" baud</button>").join("")+"</div></div>";
 const all=[...$("graph").querySelectorAll("[data-s]")];
 (all.find(b=>b.getAttribute("aria-pressed")==="true")??all[0])?.setAttribute("tabindex","0");
 for(const [i,b] of all.entries()){
  if(busy)b.disabled=true;
  b.onclick=()=>{select(ran[+b.dataset.s]);$("graph").querySelector('[aria-pressed="true"]')?.focus()};
  b.onkeydown=e=>{const d={ArrowRight:1,ArrowLeft:-1}[e.key];if(d&&all[i+d]){e.preventDefault();all[i+d].click()}};
 }
}
function selectProtocol(seg){
 const data=seg.packed??=packed(seg.levels),v=protocolVerilog(seg,D.programs);
 scope.rows(BUS[seg.kind],false);
 map.set({a:0,b:data.n,data,rows:BUS[seg.kind],mark:null,label:"WHOLE RUN"});
 scope.show(data,0,data.n,{origin:0,notes:seg.notes});
 $("witness").innerHTML="<span>Decoded from the wires alone<b style=\"color:var(--go)\">"+(seg.pass?"matches what was sent":"DOES NOT MATCH")+"</b></span>";
 memory={lanes:[0,1,2,3].map(()=>({role:"free",words:new Map(),states:0})),main:0,text:seg.kind==="uart"?"Transmit and receive run as separate programs on two lanes.":"The whole "+(seg.kind==="i2c"?"I2C":"SPI")+" target is this one table."};
 const names=D.programs[seg.kind==="i2c"?"i2c":seg.kind+(seg.mode??seg.rate)].states;
 for(const m of v.modules)memory.lanes[m.lane]={role:seg.kind==="uart"?["transmit","receive"][m.lane]:seg.kind.toUpperCase()+" target",words:m.image.words,states:Object.keys(names[m.lane]).length};
 paintBudget();drawSuite();
 showVerilog(v.base,v.text,"Decompiled from "+v.modules.reduce((n,m)=>n+m.image.words.size,0)+" SRAM words. Our test suite replays it against the chip's pins.");
 pinsAt(seg.start);
}
async function runProtocols(){
 if(busy||!rtl)return;
 invalidate("Running");ran=[];lock(true);steps(0);$("log").innerHTML="";drawSuite();
 const began=performance.now();lastPaint=began;
 try{
  await protocolSuite(rtl,D.programs,{seed:1+Math.floor(Math.random()*4e9),report(seg){
   ran.push(seg);
   const {kind}=seg;
   if(performance.now()-lastPaint>=12){
    steps(["i2c","spi","uart"].indexOf(kind));drawSuite();say("Running "+TITLE[kind](seg)+" on the chip, "+fmt(rtl.cycles)+" clocks.");
    scope.rows(BUS[kind],false);scope.show(seg.packed??=packed(seg.levels),0,seg.levels.length,{notes:seg.notes});
   }
  },breathe});
  const good=ran.filter(s=>s.pass).length,count=k=>ran.filter(s=>s.kind===k&&s.pass).length;
  note("<b>I2C.</b> "+count("i2c")+" of 128 addresses: refuse a wrong address, take a write, refuse a bad byte on even addresses, repeat START, read back.",count("i2c")===128?"ok":"hit");
  note("<b>SPI.</b> "+count("spi")+" of 64: four modes at 10 MHz, each with one clean frame and 15 chip-select aborts followed by a clean frame.",count("spi")===64?"ok":"hit");
  note("<b>UART.</b> "+count("uart")+" of 3 rates, both directions at once.",count("uart")===3?"ok":"hit");
  lock(false);$("run").disabled=false;$("site").disabled=true;steps(4);select(ran.find(s=>s.address===0x52));paintMetrics(rtl.cycles);
  say(good===195?"All 195 sessions pass. "+fmt(rtl.cycles)+" chip clocks in "+((performance.now()-began)/1000).toFixed(1)+" s.":good+" of 195 sessions pass.",good===195?"done":"error");
 }catch(e){lock(false);invalidate("Run stopped: "+e.message,"error");console.error(e)}
}

const SCENES={
 async mystery(){choose("mystery");await run()},
 async glitch(){choose("switch");await run();if(result)await strike()},
 async protocols(){await runProtocols()}
};
for(const b of document.querySelectorAll("[data-scene]"))b.onclick=()=>{if(busy||!rtl)return;setScene(b.dataset.scene);SCENES[scene]()};
$("run").onclick=()=>{if(ran)choose(preset);setScene(null);scrollTo({top:0,behavior:"instant"});run()};
$("inject").onclick=strike;
for(const b of document.querySelectorAll("[data-preset]"))b.onclick=()=>pickDevice(b.dataset.preset);
let narrow=innerWidth;
addEventListener("resize",()=>{if(Math.abs(innerWidth-narrow)>40&&!busy){narrow=innerWidth;if(result)showGraph();paintBudget()}});

choose("switch");invalidate("Loading the compiled chip");
(async()=>{
 try{
  if(typeof WebAssembly==="undefined")throw Error("this browser has no WebAssembly");
  const chip=await TTChip({wasmBinary:Uint8Array.from(atob("__WASM64__"),c=>c.charCodeAt(0))});
  rtl=rtlDriver(chip);rtl.boot();
  $("engine").innerHTML="Live V2 RTL ("+D.v2.commit.slice(0,7)+"), Verilator in WASM<br>60 MHz, 4 lanes, 4 stock SRAMs, 8 KiB";
  $("engine").classList.add("on");
  for(const b of document.querySelectorAll("[data-scene]"))b.disabled=false;
  invalidate("Ready. Pick a demo.");
 }catch(e){
  $("engine").textContent="The compiled chip did not load: "+e.message+". The lab is off, nothing is simulated in its place.";
  $("engine").classList.add("off");
  scope.clear("The compiled chip did not load");say("Unavailable. The compiled chip did not load.","error");
 }
})();

/* Recorded V2 evidence. */
const wires=[COLOR.stim,COLOR.target,COLOR.clone,"#7ee2a8"];
function expand(runs){
 const sig=new Uint8Array(runs.reduce((n,r)=>n+r[1],0));
 let t=0;for(const [v,n] of runs){sig.fill(v,t,t+n);t+=n}
 return packed(sig);
}
function captureVcd(c){
 const out=["$timescale 1 ps $end","$scope module pins $end",...c.signals.map((s,i)=>"$var wire 1 "+String.fromCharCode(65+i)+" "+s+" $end"),"$upscope $end","$enddefinitions $end"];
 let t=0,prev=null;
 for(const [v,n] of c.runs){
  if(v!==prev){out.push("#"+Math.round(t*1e6/60));c.signals.forEach((_,i)=>{if(prev===null||(v^prev)>>i&1)out.push((v>>i&1)+String.fromCharCode(65+i))})}
  t+=n;prev=v;
 }
 return out.concat("#"+Math.round(t*1e6/60)).join("\n")+"\n";
}
function protocols(){
 const list=D.captures;
 $("body").innerHTML='<h2>Edge and lane protocols</h2><p>Pin captures from the routed V2 netlist, simulated with functional cells. Every capture passed its pin and data checks before it was saved. External stimulus is digital, so there is no analog margin here.</p><div class="split"><div class="scroll">'+
  table(["Program","Rate","Rules"],list.map(c=>[esc(c.title),c.rate,c.kind]),"matrix")+'</div><div class="look"><div class="between"><h3 id="capName" style="margin:0"></h3><button id="capVcd">Download .vcd</button></div><canvas id="cap" tabindex="0" role="img" aria-label="Recorded protocol waveform"></canvas><div class="readout" id="capRead"></div><p id="capNote"></p></div></div>';
 let view=null;
 const rows=[...$("matrix").tBodies[0].rows];
 function pick(i){
  const c=list[i],data=expand(c.runs),old=$("cap"),next=old.cloneNode();
  old.replaceWith(next);next.style.height=30+c.signals.length*36+"px";
  rows.forEach((r,j)=>{r.classList.toggle("active",i===j);r.setAttribute("aria-selected",String(i===j))});
  $("capName").textContent=c.title+", "+c.rate;$("capNote").textContent=c.note;
  $("capVcd").onclick=()=>save("v2_routed_"+c.key+".vcd",captureVcd(c));
  view=analyzer(next,{rows:c.signals.map((s,k)=>[s.replace("_N",""),1<<k,wires[k]]),clk:false,onview:({a,b,hover,data})=>{$("capRead").textContent=hover>=0&&hover<data.n?"clock "+fmt(hover)+"   "+c.signals.map((s,k)=>s+" "+(data.sig[hover]>>k&1)).join("  "):"clocks "+fmt(Math.round(a))+" to "+fmt(Math.round(b))+" of "+fmt(data.n)+". Drag to pan, click then wheel to zoom."}});
  let edge=0;while(edge<c.runs.length&&c.runs[edge][0]===c.runs[0][0])edge++;
  const start=Math.max(0,c.runs.slice(0,edge).reduce((n,r)=>n+r[1],0)-20);
  // Open on about forty level changes.
  const span=c.runs.slice(edge,edge+60).reduce((n,r)=>n+r[1],0)+40;
  view.show(data,start,start+span);
 }
 rows.forEach((r,i)=>{r.tabIndex=0;r.onclick=()=>pick(i);r.onkeydown=e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();pick(i)}}});
 pick(0);
}
const FAULTS={conversion:"High-gain conversion reads low",read:"Gain register reads back wrong",write:"Write acknowledge is dropped"};
function recorder(){
 const own=result?.fault;
 $("body").innerHTML='<h2>Flight recorder</h2><p>Lane 3 writes every clock into its own 512-word SRAM bank and freezes 64 clocks after the first mismatch. Three faults were recorded on the routed V2 netlist. '+(own?"Your own fault from the live tab is listed too.":"Inject a fault in the live tab and it appears here too.")+'</p><div class="between"><label>Recording <select id="tape">'+
  Object.entries(FAULTS).map(([k,v])=>'<option value="'+k+'">'+v+", clock "+D.recorder[k][447][0]+"</option>").join("")+(own?'<option value="own">Your live run, clock '+own.clock+"</option>":"")+'</select></label><button id="tapeCsv">Download .csv</button></div><canvas id="tapeView" tabindex="0" role="img" aria-label="Recorder contents" style="height:232px;margin:10px 0 6px"></canvas><div class="readout" id="tapeRead"></div><div class="grid" id="tapeWords" style="max-height:210px"></div>';
 const view=analyzer($("tapeView"),{rows:[["STIM",1,COLOR.stim],["REPLY",2,COLOR.target],["STATE[0]",4,"#8291a5"],["STATE[1]",8,"#8291a5"],["MISMATCH",16,COLOR.bad]],clk:true,
  onview:({a,b,origin,hover,data})=>{const w=hover>=0&&hover<data.n?data.words[hover]:null;$("tapeRead").textContent=w?"clock "+w[0]+"   word 0x"+w[1].toString(16).padStart(8,"0"):"clocks "+Math.round(a-origin)+" to "+Math.round(b-origin)+". The marker is the first mismatch."}});
 $("tape").onchange=()=>{
  const key=$("tape").value,words=key==="own"?own.recorder:D.recorder[key];
  const data=packed(Uint8Array.from(words,([,w])=>(w>>>24&1)|(w>>>29&1)<<1|(w>>>18&3)<<2|(w>>>13&1)<<4));
  data.words=words;
  const hit=words.findIndex(([,w])=>w&0xf000);
  view.show(data,hit-87,hit+65,{origin:-words[0][0],mark:{at:hit,end:hit}});
  $("tapeWords").innerHTML=table(["Word","Clock","Value","uio_in","Lane 1 state, low 2 bits","Mismatch lanes"],words.slice(Math.max(0,hit-7),hit+9).map(([t,w],i)=>[Math.max(0,hit-7)+i,t,"0x"+w.toString(16).padStart(8,"0"),(w>>>24).toString(2).padStart(8,"0"),w>>>18&3,(w>>>12&15).toString(2).padStart(4,"0")]));
  $("tapeCsv").onclick=()=>save((key==="own"?"signal_lab_"+preset:"v2_routed_"+key)+"_recorder.csv","clock,word\n"+words.map(([t,w])=>t+","+w.toString(16).padStart(8,"0")).join("\n")+"\n","text/csv");
 };
 if(own)$("tape").value="own";
 $("tape").onchange();
}
function proofs(){
 const v=D.v2,s=k=>[k,"+"+v.slack[k].setup.toFixed(3),"+"+v.slack[k].hold.toFixed(3),v.slack[k].violations];
 $("body").innerHTML='<h2>Formal proofs and post-route equivalence</h2><div class="split"><div><h3>SymbiYosys with Bitwuzla, '+Object.keys(D.proofs).length+' of 12 pass</h3><p>Six targets, each with an induction proof and a reachability cover. They cover the asserted digital properties.</p><div id="logs"></div></div><div><h3>Routed netlist against RTL, '+fmt(v.flops)+' flip-flop pairs</h3><p>SAT finds no state or input where the routed netlist and the source differ, from reset and for every transition. SRAM contents and pins are free at the boundary.</p><pre class="digest" id="digest"></pre><h3>Static timing at 60 MHz, ns</h3>'+table(["Corner","Setup slack","Hold slack","Violations"],["SS","TT","FF"].map(s))+
  "<h3>Layout checks</h3>"+table(["Check","Errors"],[["Routing DRC",v.drc.routing],["KLayout DRC",v.drc.klayout],["LVS",v.drc.lvs],["Antenna",v.drc.antenna],["Power grid",v.drc.power_grid],["Illegal overlaps",v.drc.overlaps],["Magic spacing markers",v.drc.magic+", all reviewed"]])+
  '<p style="margin-top:10px">Magic runs with a non-fatal policy on this branch. Its seven markers were checked against the final geometry and none is a real violation there. KLayout is the sign-off check. <a href="'+v.run+'">Open the hosted run</a></p></div></div>';
 $("digest").textContent="reset        "+v.sat.base+"\ntransitions  "+v.sat.proof+"\nGDS     "+v.gds_sha256+"\nnetlist "+v.netlist_sha256;
 for(const [name,log] of Object.entries(D.proofs)){
  const d=document.createElement("details");
  d.innerHTML="<summary>"+name+" · PASS</summary><pre></pre>";d.querySelector("pre").textContent=log;$("logs").append(d);
 }
}
function files(){
 const F=D.files,article=(title,text,items)=>"<article><h3 style=\"margin-top:0\">"+title+"</h3><p>"+text+'</p><div class="row">'+items.map(([name,label])=>'<button data-f="'+name+'">'+label+"</button>").join("")+"</div></article>";
 $("body").innerHTML='<h2>Prebuilt artifact downloads</h2><p>These files were made earlier on the routed V2 netlist. They do not come from your session. Files from your own run are on the live tab.</p><div class="files">'+
  article("Recovered threshold switch","14 states, learned through the routed netlist's pins. The SDC states an assumed interface budget.",[["recovered_switch.v","Verilog .v"],["recovered_switch.sdc","Constraints .sdc"],["recovered_switch.json","Certificate .json"]])+
  article("Fault recordings","512 words each, read back from the on-chip recorder.",Object.keys(FAULTS).map(k=>[k+".csv",FAULTS[k]+" .csv"]))+
  article("Protocol captures",D.captures.length+" waveforms, one VCD per program.",[]).replace('<div class="row"></div>','<div class="row"><select id="capList" aria-label="Protocol capture">'+D.captures.map((c,i)=>'<option value="'+i+'">'+c.title+", "+c.rate+"</option>").join("")+'</select><button data-f="cap">Download .vcd</button></div>')+"</div>";
 for(const b of $("body").querySelectorAll("[data-f]"))b.onclick=()=>{
  const f=b.dataset.f;
  if(f==="cap"){const c=D.captures[+$("capList").value];save("v2_routed_"+c.key+".vcd",captureVcd(c))}
  else if(f.endsWith(".csv"))save("v2_routed_"+f,"clock,word\n"+D.recorder[f.slice(0,-4)].map(([t,w])=>t+","+w.toString(16).padStart(8,"0")).join("\n")+"\n","text/csv");
  else save("v2_routed_"+f,F[f]);
 };
}
$("origin").innerHTML="Measured on commit <code>"+D.v2.commit.slice(0,7)+'</code>, <a href="'+D.v2.run+'">hosted run 51892264762</a>. Simulation and static analysis only. No fabricated chip has been measured.';
$("tiles").innerHTML=D.tiles.map(([a,b])=>"<div><b>"+a+"</b><span>"+b+"</span></div>").join("");
const pages=[protocols,recorder,proofs,files],sections=[...$("sections").children];
function section(i){sections.forEach((b,j)=>b.setAttribute("aria-selected",String(i===j)));pages[i]()}
sections.forEach((b,i)=>b.onclick=()=>section(i));
function tab(proof){
 $("live").hidden=proof;$("evidence").hidden=!proof;
 $("liveTab").setAttribute("aria-selected",String(!proof));$("proofTab").setAttribute("aria-selected",String(proof));
 if(proof)section(Math.max(0,sections.findIndex(b=>b.getAttribute("aria-selected")==="true")));
}
for(const list of document.querySelectorAll("[role=tablist]"))list.onkeydown=e=>{
 const step={ArrowRight:1,ArrowLeft:-1}[e.key],items=[...list.children],i=items.indexOf(document.activeElement);
 if(step&&i>=0){const next=items[(i+step+items.length)%items.length];next.focus();next.click()}
};
$("liveTab").onclick=()=>tab(false);$("proofTab").onclick=()=>tab(true);
