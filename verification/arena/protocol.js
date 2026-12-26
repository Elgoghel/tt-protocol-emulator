// Verified protocols. The chip runs the V2 compiler's own table programs. This
// file is everything outside the chip: the bus partner that drives the pads, and
// a decoder that reads the recorded wires without seeing what was sent.
const packetsOf=(program,address=0)=>{
 const out=program.packets.match(/.{3}/g).map(s=>[+s[0],parseInt(s.slice(1),16)]);
 for(const [i,bit,value] of program.patch??[])if(address>>bit&1)out[i]=[out[i][0],value];
 return out;
};
// Read a program image back from its host packets, one entry per lane.
function laneImages(packets){
 const lanes={};
 for(let i=0;i<packets.length;){
  const op=packets[i][1],bytes=[];
  for(i++;i<packets.length&&!packets[i][0];i++)bytes.push(packets[i][1]);
  const num=(a,b)=>bytes.slice(a,b).reduce((s,x,k)=>s+x*2**(8*k),0),kind=op>>4;
  const each=f=>{for(let k=0;k<4;k++)if(op>>k&1)f(lanes[k]??={words:new Map(),hot:new Set(),desc:Array(8).fill(0),cfg:0})};
  if(kind===2)each(l=>l.cfg=num(0,3));
  else if(kind===3)each(l=>l.words.set(num(0,2),num(2,6)));
  else if(kind===7)each(l=>{if(num(0,2)&512)l.hot.add(num(0,2)&511)});
  else if(op>=0xd8&&op<0xdc&&bytes[0]>=52&&bytes[0]<60)lanes[op-0xd8].desc[bytes[0]-52]=bytes[1];
 }
 return lanes;
}

// ---- Bus partners ----
function need(ok,why){if(!ok)throw Error(why)}
function spiSession(rtl,program,mode,pick,cut=null){
 const idle=mode>>1,phase=mode&1,high=8+4*idle,tx=[0,0,0].map(()=>pick(256)),rx=[0,0,0].map(()=>pick(256));
 const packets=packetsOf(program),seg=rtl.open("spi",packets,high);
 rtl.host([[1,0x10]],high);seg.start=rtl.cycles;
 for(const x of tx)rtl.host([[1,0x41],[0,x]],high);
 const hold=(pads,n)=>{let v;for(let i=0;i<n;i++)v=rtl.pads(pads);return v};
 need(!(hold(high,4)&1),"MISO drives while chip select is high.");
 if(cut!==null){
  // Drop chip select in the middle of a byte. The next frame must still be clean.
  hold(4*idle,4);
  for(let i=0;i<cut;i++)hold(4*(idle^((i+1)&1))+2*pick(2),3);
  seg.abort=rtl.cycles;
  need(!(hold(high,4)&1),"MISO was not released after the abort.");
 }
 const bits=rx.flatMap(b=>[7,6,5,4,3,2,1,0].map(i=>b>>i&1)).concat(0),got=[0,0,0];
 let v=hold(4*idle+(phase?0:2*bits[0]),4);
 for(let k=0;k<24;k++)for(let edge=0;edge<2;edge++){
  if(edge===phase){need(v&1,"MISO is not driven.");got[k>>3]=got[k>>3]<<1|(v>>8&1)}
  v=hold(4*(idle^1^edge)+2*bits[k+Number(!phase&&edge===1)],3);
 }
 need(!(hold(high,5)&1),"MISO was not released.");
 seg.end=rtl.cycles;
 const back=rx.map(()=>rtl.host([[1,0x51]],high)>>16&255);
 need(!(rtl.host([[1,0x60]],high)>>16&4),"A partial byte reached the receive queue.");
 return Object.assign(seg,{mode,cut,sent:tx,wanted:rx,received:back,wire:got,ok:String(back)===String(rx)&&String(got)===String(tx)});
}
function i2cSession(rtl,program,address,pick){
 const ratio=[.5,1,1.25][address%3],count=1+address%4,bad=address%2===0;
 const packets=packetsOf(program,address),tx=Array.from({length:count},()=>pick(256)),rx=Array.from({length:count},()=>pick(128));
 let scl=1,mine=1,v=0;
 const seg=rtl.open("i2c",packets,6);
 rtl.host([[1,0x10]],6);seg.start=rtl.cycles;
 for(const x of tx)rtl.host([[1,0x41],[0,x]],6);
 // Open drain. The wire is low when either side pulls, and both sides sense it.
 const wire=()=>mine&Number(!(v&1)||(v>>8&1));
 const hold=n=>{for(let i=0;i<n;i++){const sda=wire();v=rtl.pads(4*scl+3*sda)}};
 const half=()=>Math.round(30/ratio)+pick(5)-2+(pick(13)?0:37);
 const slot=bit=>{
  scl=0;hold(6);mine=bit;hold(half()-6);scl=1;hold(half());
  return wire();
 };
 const start=()=>{scl=1;mine=1;hold(half());mine=0;hold(half())};
 const repeat=()=>{scl=0;hold(7);mine=1;hold(half());start()};
 const stop=()=>{scl=0;hold(6);mine=0;hold(half());scl=1;hold(half());mine=1;hold(half())};
 const write=x=>{for(let i=7;i>=0;i--)slot(x>>i&1);return slot(1)===0};
 start();const wrong=write((address^1)<<1);stop();
 start();const acks=[write(address<<1),...rx.map(write)];
 const refused=bad?!write(255):true;
 repeat();acks.push(write(address<<1|1));
 const got=tx.map((_,j)=>{let x=0;for(let i=0;i<8;i++)x=x<<1|slot(1);slot(Number(j===count-1));return x});
 stop();
 seg.end=rtl.cycles;
 const back=rx.map(()=>rtl.host([[1,0x51]],6)>>16&255);
 const empty=!(rtl.host([[1,0x60]],6)>>16&4);
 return Object.assign(seg,{address,ratio,bad,sent:tx,wanted:rx,received:back,wire:got,
  ok:!wrong&&acks.every(Boolean)&&refused&&empty&&String(back)===String(rx)&&String(got)===String(tx)});
}
function uartSession(rtl,program,rate,frames,pick){
 const period=Math.round(6e7/rate),tx=Array.from({length:frames},()=>pick(256)),rx=Array.from({length:frames},()=>pick(256)),back=[];
 const seg=rtl.open("uart",packetsOf(program),2);
 const hold=(level,n)=>{for(let i=0;i<n;i++)rtl.pads(2*level)};
 hold(1,6);rtl.host([[1,0x10]],2);seg.start=rtl.cycles;hold(1,period);
 for(let j=0;j<frames;j++){
  rtl.host([[1,0x41],[0,tx[j]]],2);hold(1,5);
  for(const x of [0,...[0,1,2,3,4,5,6,7].map(i=>rx[j]>>i&1),1])hold(x,period);
  hold(1,period);
  back.push(rtl.host([[1,0x52]],2)>>16&255);
 }
 seg.end=rtl.cycles;
 seg.period=period;
 const wire=decodeUart(seg.levels=levels(rtl.trace,seg),0,period).map(x=>x.value);
 return Object.assign(seg,{rate,sent:tx,wanted:rx,received:back,wire,ok:String(back)===String(rx)&&String(wire)===String(tx)});
}

// ---- Wires as recorded, one level byte per clock ----
const WIRES={i2c:["SCL","SDA","CHIP LOW"],spi:["SCLK","MOSI","MISO","CS_N"],uart:["TX","RX"]};
function levels(trace,seg){
 const out=new Uint8Array(seg.end-seg.start);
 for(let i=0;i<out.length;i++){
  const p=trace.pins[seg.start+i],pad=p&255,oe=p>>>8&1,q=p>>>16&1;
  out[i]=seg.kind==="i2c"?(pad>>2&1)|(pad&2)|(oe&&!q?4:0):
   seg.kind==="spi"?(pad>>2&1)|(pad&2)|q<<2|(pad>>3&1)<<3|oe<<4:q|(pad&2);
 }
 return out;
}
const hex=x=>"0x"+x.toString(16).padStart(2,"0");
function decodeI2c(sig){
 const out=[];let from=-1,bits=[],first=false;
 for(let t=1;t<sig.length;t++){
  const a=sig[t-1],b=sig[t];
  if(a&1&&b&1&&(a^b)&2){
   if(b&2)out.push({from:t-2,to:t+6,text:"P",kind:"mark"});
   else{out.push({from:t-6,to:t+2,text:out.length&&out.at(-1).text!=="P"?"Sr":"S",kind:"mark"});first=true}
   bits=[];continue;
  }
  if(!(a&1)&&b&1){
   if(!bits.length)from=t;
   bits.push(-1);
  }
  // SDA is read at the last clock of the high phase.
  if(a&1&&!(b&1)&&bits.length){
   bits[bits.length-1]=a>>1&1;
   if(bits.length===9){
    const value=bits.slice(0,8).reduce((s,x)=>s<<1|x,0),ack=!bits[8];
    out.push({from,to:t,value,ack,address:first,text:(first?hex(value>>1)+(value&1?" R":" W"):hex(value))+(ack?" ACK":" NACK"),kind:ack?"ok":"nack"});
    bits=[];first=false;
   }
  }
 }
 return out;
}
function decodeSpi(sig,mode){
 const idle=mode>>1,rise=(idle^mode&1)===0,out=[];let from=-1,n=0,mosi=0,miso=0;
 for(let t=1;t<sig.length;t++){
  const a=sig[t-1],b=sig[t];
  if(!(a&8)&&b&8){if(n)out.push({from,to:t,text:"CS abort after "+n+(n===1?" bit":" bits"),kind:"nack",partial:true});n=0}
  if(b&8||a&8||!((a^b)&1)||Boolean(b&1)!==rise)continue;
  if(!n){from=t;mosi=miso=0}
  mosi=mosi<<1|(b>>1&1);miso=miso<<1|(a>>2&1);
  if(++n===8){out.push({from,to:t+2,mosi,miso,text:"MOSI "+hex(mosi)+"  MISO "+hex(miso),kind:"ok"});n=0}
 }
 return out;
}
function decodeUart(sig,line,period){
 const out=[],at=t=>sig[t]>>line&1;
 for(let t=1;t<sig.length;t++){
  if(!(at(t-1)&&!at(t)))continue;
  const mid=k=>t+Math.round((k+.5)*period);
  if(mid(9)>=sig.length)break;
  let value=0;for(let k=0;k<8;k++)value|=at(mid(k+1))<<k;
  const framed=!at(mid(0))&&at(mid(9));
  out.push({from:t,to:t+period*10,value,framed,text:(line?"RX ":"TX ")+hex(value),kind:framed?"ok":"nack",line});
  t=mid(9);
 }
 return out;
}
function decode(seg,trace){
 const sig=seg.levels??=levels(trace,seg);
 return seg.kind==="i2c"?decodeI2c(sig):seg.kind==="spi"?decodeSpi(sig,seg.mode):[...decodeUart(sig,0,seg.period),...decodeUart(sig,1,seg.period)];
}
// The decoder never sees the payload. This compares its reading with what was sent.
function agrees(seg,notes){
 if(notes.some(n=>n.framed===false))return false;
 if(seg.kind==="uart")return [0,1].every(l=>String(notes.filter(n=>n.line===l).map(n=>n.value))===String(l?seg.wanted:seg.sent));
 if(seg.kind==="spi"){
  const full=notes.filter(n=>!n.partial);
  return String(full.map(n=>n.mosi))===String(seg.wanted)&&String(full.map(n=>n.miso))===String(seg.sent);
 }
 const bytes=notes.filter(n=>n.value!==undefined).map(n=>[n.value,Number(n.ack)]),a=seg.address;
 const want=[[(a^1)<<1,0],[a<<1,1],...seg.wanted.map(x=>[x,1]),...(seg.bad?[[255,0]]:[]),[a<<1|1,1],...seg.sent.map((x,j)=>[x,Number(j<seg.sent.length-1)])];
 return String(bytes)===String(want)&&notes.filter(n=>n.kind==="mark").map(n=>n.text).join(" ")==="S P S Sr P";
}

async function protocolSuite(rtl,programs,{seed=1,breathe=async()=>{},report=()=>{}}={}){
 const pick=generator(seed),out=[];
 rtl.reset();
 async function add(seg){
  seg.notes=decode(seg,rtl.trace);
  seg.pass=seg.ok&&agrees(seg,seg.notes);
  out.push(seg);report(seg);await breathe();
 }
 for(let a=0;a<128;a++)await add(i2cSession(rtl,programs.i2c,a,pick));
 for(let mode=0;mode<4;mode++)for(const cut of [null,...Array(15).keys()])await add(spiSession(rtl,programs["spi"+mode],mode,pick,cut));
 for(const [rate,frames] of [[1000000,8],[115200,8],[9600,2]])await add(uartSession(rtl,programs["uart"+rate],rate,frames,pick));
 return out;
}

// ---- SRAM image to Verilog ----
// One module per lane. It reproduces the lane clock for clock: two-stage pad
// synchronizer, two-clock table lookup unless the rule sits in the CAM, and the
// rule fields of docs/V2.md. Everything the program does not use is left out.
function laneVerilog(name,lane,names,notes=[]){
 const d=lane.desc.reduce((s,x,i)=>s|BigInt(x)<<BigInt(8*i),0n),bits=(at,n=1)=>Number(d>>BigInt(at)&BigInt(2**n-1));
 const cfg=lane.cfg,frame=cfg>>8&31,msb=cfg>>13&1,stream=bits(7);
 const rules=[...lane.words].sort((a,b)=>a[0]-b[0]).map(([key,w])=>({key,next:w>>>23,stride:w>>>21&3,error:w>>>20&1,pin:w>>>17&7,reload:w>>>6&2047,op:w>>>3&7,mask:w&7}));
 const uses=(field,...v)=>rules.some(r=>v.includes(r[field]));
 const initial=bits(16,8)+256*bits(32),initialStride=bits(33,2),restart=bits(24,8)+256*bits(35),restartStride=bits(36,2);
 const stride=new Map([[initial,initialStride],[restart,restartStride],...rules.map(r=>[r.next,r.stride])]);
 const id=q=>"S_"+(names[q]??q).toUpperCase(),bases=[...stride.keys()].sort((a,b)=>a-b);
 const level=(reg,sel)=>sel===7?"1'b1":sel===6?"1'b0":reg+"["+sel+"]";
 const clock=bits(8,3),gate=bits(11,3),sample=bits(40,3),aborts=bits(1)&&gate<6,arms=bits(5)&&gate<6,compares=bits(43)||bits(45);
 const timer=rules.some(r=>r.reload),edges=uses("mask",2,3,6,7),aux=uses("mask",4,5,6,7),tx=uses("pin",3,7)||uses("op",4),rx=uses("op",1,3,6),counter=uses("op",5);
 const PIN=["HOLD","LOW","HIGH","TX_BIT","RELEASE","TOGGLE","CRC","OPEN_DRAIN"],OP=["NOP","SHIFT_IN","SHIFT_OUT","PUSH","POP","COUNT","SAMPLE_PUSH","CRC_STEP"];
 need(!uses("pin",6)&&!uses("op",7),"The CRC unit has no Verilog template here.");
 const owner=key=>bases.filter(b=>b<=key&&key<b+[1,2,4,16][stride.get(b)]).at(-1);
 const when=r=>{const b=owner(r.key),s=stride.get(b),k=r.key-b,EV=["-","timer","rise","fall","tx ready","timer last","-","-"];
  return id(b)+[", any",", bit "+k,", "+(k>>1?"fall":"rise")+", bit "+(k&1),", "+EV[k&7]+", bit "+(k>>3)][s]};
 const width=Math.max(...bases.map(b=>id(b).length)),L=[];
 const p=(...rows)=>L.push(...rows);
 p(...notes.map(s=>"// "+s),"module "+name+" (","    input  wire       clk, rst_n,","    input  wire [5:0] pads,");
 if(tx)p("    input  wire       tx_valid,","    input  wire [7:0] tx_data,","    output wire       tx_pop,");
 if(rx)p("    output reg        rx_valid,","    output reg  [7:0] rx_data,");
 p("    output reg        pin_out,","    output wire       pin_oe",");");
 p("    // States are SRAM base addresses.");
 for(const b of bases)p("    localparam [8:0] "+id(b).padEnd(width)+" = 9'd"+b+";");
 p("    localparam [2:0] "+[...new Set(rules.map(r=>r.pin))].sort().map(k=>PIN[k]+" = 3'd"+k).join(", ")+";");
 p("    localparam [2:0] "+[...new Set(rules.map(r=>r.op))].sort().map(k=>OP[k]+" = 3'd"+k).join(", ")+";","");
 p("    reg [5:0] meta, sync, last;","    always @(posedge clk) begin meta <= pads; sync <= meta; last <= sync; end","");
 p("    reg [8:0] state, key_q;","    reg [2:0] mask;","    reg [1:0] lookup;","    reg       released;");
 if(edges)p("    reg       head_level, tail_level, head_bit, tail_bit;","    reg [1:0] queued;");
 if(compares)p("    reg       matched;");
 if(stream)p("    reg [2:0] phase;");
 if(rx)p("    reg [7:0] shift;");
 if(tx&&!stream)p("    reg [7:0] send;");
 if(counter)p("    reg [4:0] count;");
 if(timer)p("    reg [10:0] timer;","    reg       armed;");
 p("    assign pin_oe = "+(cfg>>16&1?"rst_n && !released":"1'b0")+";","");
 if(aborts||arms){
  p("    wire gate      = "+level("sync",gate)+";","    wire gate_was  = "+level("last",gate)+";","    wire qualified = "+(bits(4)?level("sync",clock)+" && "+level("last",clock):"1'b1")+";");
  p("    wire selected  = gate == 1'b"+bits(2)+";");
 }
 p("    wire restart   = "+(aborts?"qualified && selected"+(bits(3)?"":" && gate != gate_was"):"1'b0")+";");
 if(edges){
  p("    wire arm       = "+(arms?"qualified && !selected && gate != gate_was":"1'b0")+";");
  p("    wire fresh     = !restart && mask[1] && ("+level("sync",clock)+" != "+level("last",clock)+" || arm);");
  p("    wire level     = "+(arms?"arm ? 1'b"+bits(6)+" : ":"")+level("sync",clock)+";","    wire any_edge  = fresh || queued != 0;","    wire edge_up   = queued != 0 ? head_level : level;");
  p("    wire data      = queued != 0 ? head_bit : "+level("sync",sample)+";");
 }else p("    wire data      = "+level("sync",sample)+";");
 if(timer)p("    wire timeout   = armed && timer <= 1 && mask[0];");
 const ev=[...(edges?["any_edge ? (edge_up ? 3'd2 : 3'd3)"]:[]),...(timer?["timeout ? "+(counter?"(count != 0 ? 3'd1 : 3'd5)":"3'd5")]:[]),...(aux&&tx?["mask[2] && tx_valid ? 3'd4"]:[]),"3'd0"].join(" : ");
 p("    wire [2:0] event_code = "+ev+";");
 const strides=new Set(stride.values()),pickBit=bits(43)?"matched":"data";
 const lists=[1,2,3].filter(s=>strides.has(s)).map(s=>[s,bases.filter(b=>stride.get(b)===s)]);
 p("","    // A state with one rule ignores the data bit. Others index their rules with it.","    reg [8:0] key;","    always @* case (state)");
 for(const [s,list] of lists)p("        "+list.map(id).join(", ")+": key = state | "+[,pickBit,"{event_code[0], data}","{data, event_code}"][s]+";");
 p("        default: key = state;","    endcase","");
 const hot=[...lane.hot].sort((a,b)=>a-b);
 p("    wire issue = !restart && lookup == 0 && event_code != 0;");
 p("    wire fast  = "+(hot.length?hot.length===rules.length?"1'b1":hot.map(k=>"key == 9'd"+k).join(" || "):"1'b0")+";");
 p("    wire take  = !restart && (lookup[1] || (issue && fast));","    wire [8:0] rule = lookup[1] ? key_q : key;","");
 const time=timer?"wait_for, ":"";
 p("    reg [8:0] next;","    reg [2:0] pin, op, next_mask;");
 if(timer)p("    reg [10:0] wait_for;");
 p("    always @* case (rule)");
 for(const r of rules)p("        9'd"+String(r.key).padEnd(3)+": {next, pin, op, "+time+"next_mask} = {"+[id(r.next),PIN[r.pin],OP[r.op],...(timer?["11'd"+r.reload]:[]),"3'd"+r.mask].join(", ")+"}; // "+when(r));
 p("        default: {next, pin, op, "+time+"next_mask} = {"+[id(initial),"3'd0","3'd0",...(timer?["11'd0"]:[]),"3'd0"].join(", ")+"};","    endcase","");
 if(!edges||!uses("op",1,6)){}else p("    // The data bit belongs to the edge that started the lookup.");
 if(rx)p("    reg  bit_q;","    wire bit_in = lookup[1] ? bit_q : data;","    wire [7:0] shifted = "+(msb?"{shift[6:0], bit_in}":"{bit_in, shift[7:1]}")+";");
 if(stream)p("    wire full = phase == 3'd"+(frame-1)+";");
 if(tx){
  p("    wire tx_bit = "+(stream?"!tx_valid || tx_data["+(msb?"3'd"+(frame-1)+" - phase":"phase")+"]":msb?"send["+(frame-1)+"]":"send[0]")+";");
  const pops=[...(uses("op",4)?["op == POP"]:[]),...(stream&&uses("op",2)?["(op == SHIFT_OUT && full)"]:[]),...(stream&&bits(44)&&uses("op",1)?["(op == SHIFT_IN && full)"]:[])];
  p("    assign tx_pop = take && tx_valid && ("+(pops.join(" || ")||"1'b0")+");");
 }
 const match=compares?"((shifted ^ 8'd"+bits(48,8)+") & 8'd"+bits(56,8)+") == 0":"1'b1";
 p("","    always @(posedge clk) begin");
 if(rx)p("        rx_valid <= 0;");
 const clear=pad=>[...(edges?["queued <= 0;"]:[]),...(compares?["matched <= 0;"]:[]),...(stream?["phase <= 0;"]:[]),...(rx?["shift <= 0;"]:[]),...(tx&&!stream?["send <= 0;"]:[]),...(counter?["count <= 0;"]:[]),...(timer?["timer <= 0; armed <= 0;"]:[])].map(s=>pad+s);
 p("        if (!rst_n) begin","            state <= "+id(initial)+"; mask <= 3'd"+(cfg>>5&7)+"; lookup <= 0;","            pin_out <= 1'b"+(cfg>>14&1)+"; released <= 1'b"+(cfg>>15&1)+";",...clear("            "));
 if(aborts)p("        end else if (restart) begin","            state <= "+id(restart)+"; mask <= 3'd"+(bits(46)?2:cfg>>5&7)+"; lookup <= 0;","            pin_out <= 1'b"+(cfg>>14&1)+"; released <= 1;",...clear("            "));
 p("        end else begin","            lookup <= {lookup[0], issue && !fast};","            if (issue) begin key_q <= key;"+(rx?" bit_q <= data;":"")+" end");
 if(edges)p("            // Hold up to two edges that arrive during a lookup.","            if (queued != 0 && lookup == 0) begin","                head_level <= queued == 2 ? tail_level : level;","                head_bit   <= queued == 2 ? tail_bit : "+level("sync",sample)+";",
  "                if (fresh) begin tail_level <= level; tail_bit <= "+level("sync",sample)+"; end","                else queued <= queued - 1'b1;","            end else if (fresh && (lookup != 0 || queued != 0) && queued != 2) begin",
  "                if (queued != 0) begin tail_level <= level; tail_bit <= "+level("sync",sample)+"; end","                else begin head_level <= level; head_bit <= "+level("sync",sample)+"; end","                queued <= queued + 1'b1;","            end");
 if(timer)p("            if (timer != 0) timer <= timer - 1'b1;");
 p("            if (take) begin","                state <= next; mask <= next_mask;");
 if(timer)p("                armed <= wait_for != 0;","                timer <= wait_for > 2 ? wait_for - 11'd2 : 11'd0;");
 p("                case (pin)");
 if(uses("pin",1))p("                    LOW: begin pin_out <= 0; released <= 0; end");
 if(uses("pin",2))p("                    HIGH: begin pin_out <= 1; released <= 0; end");
 if(uses("pin",3))p("                    TX_BIT: begin pin_out <= tx_bit; released <= 0; end");
 if(uses("pin",4))p("                    RELEASE: released <= 1;");
 if(uses("pin",5))p("                    TOGGLE: begin pin_out <= released || !pin_out; released <= 0; end");
 if(uses("pin",7))p("                    OPEN_DRAIN: begin pin_out <= 0; released <= tx_bit; end");
 p("                    default: ;","                endcase","                case (op)");
 const phase=stream?" phase <= full ? 3'd0 : phase + 1'b1;":"",tick=counter?" if (count != 0) count <= count - 1'b1;":"";
 if(uses("op",1)){
  p("                    SHIFT_IN: begin","                        shift <= shifted;"+phase+tick);
  if(compares)p("                        matched <= "+match+";");
  if(stream)p("                        if (full"+(bits(45)?" && "+match:"")+") begin rx_valid <= 1; rx_data <= shifted; end");
  p("                    end");
 }
 if(uses("op",2))p("                    SHIFT_OUT: begin"+phase+tick+(stream||!tx?"":" send <= "+(msb?"{send[6:0], 1'b0}":"{1'b0, send[7:1]}")+";")+" end");
 if(uses("op",3))p("                    PUSH: begin rx_valid <= 1; rx_data <= shift; end");
 if(uses("op",4))p("                    POP: if (tx_valid) send <= tx_data;");
 if(uses("op",5))p("                    COUNT: count <= 5'd"+frame+";");
 if(uses("op",6))p("                    SAMPLE_PUSH: begin shift <= shifted; rx_valid <= 1; rx_data <= shifted; end");
 p("                    default: ;","                endcase","            end","        end","    end","endmodule","");
 return L.join("\n");
}
function protocolVerilog(seg,programs){
 const key=seg.kind==="i2c"?"i2c":seg.kind+(seg.kind==="spi"?seg.mode:seg.rate),program=programs[key];
 const images=laneImages(packetsOf(program,seg.address??0)),base=seg.kind==="i2c"?"v2_i2c_target_"+seg.address.toString(16).padStart(2,"0"):"v2_"+key;
 const title={i2c:"I2C target "+hex(seg.address??0)+".",spi:"SPI target, mode "+seg.mode+".",uart:"UART, "+seg.rate+" baud."}[seg.kind];
 const modules=Object.entries(images).map(([k,lane])=>({lane:+k,name:base+(seg.kind==="uart"?["_tx","_rx"][k]:""),image:lane}));
 const pads={i2c:"pads[1] SDA sense, pads[2] SCL. pin_out drives SDA open drain.",spi:"pads[1] MOSI, pads[2] SCLK, pads[3] CS_N. pin_out is MISO.",uart:"pads[1] is RX. pin_out is TX."}[seg.kind];
 return {base,modules,text:modules.map(m=>laneVerilog(m.name,m.image,program.states[m.lane],["Decompiled from the lane "+m.lane+" SRAM image of the compiled V2 RTL at 60198ea. "+title,m.image.words.size+" table words. "+pads])).join("\n")};
}
