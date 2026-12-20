"""Offline data, JavaScript and interactive tests for the standalone page."""
from html.parser import HTMLParser
from pathlib import Path
import json, re, subprocess, sys

class Parser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids=set()
        self.stack=[]
        self.scripts=[]
        self.text=''
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag not in ('input','meta','br','hr','link','img'):
            self.stack.append(tag)
        assert not set(attrs)&{'src','href','poster','action'}
        if 'id' in attrs:
            assert attrs['id'] not in self.ids
            self.ids.add(attrs['id'])
    def handle_endtag(self,tag):
        assert self.stack.pop()==tag,tag
        if tag=='script':
            self.scripts.append(self.text)
            self.text=''
    def handle_data(self,value):
        if self.stack and self.stack[-1]=='script':self.text+=value

def verify(path):
    parser=Parser()
    html=path.read_text(encoding='utf8')
    parser.feed(html)
    parser.close()
    assert not parser.stack and len(parser.scripts)==2 and '@import' not in html
    raw,js=parser.scripts
    data=json.loads(raw)
    assert data==json.loads(path.with_name('captures.json').read_bytes())
    assert len(data['protocols'])==len({p['name'] for p in data['protocols']})==43
    assert sum(p['mode']=='Fixed Waveform Playback' for p in data['protocols'])==31
    assert data['precheck'] and data['gl']
    assert len(data['cdf'])==27
    assert sum(p['sigrok']=='Field + timing' for p in data['protocols'])==36
    cam=data['protocols'][-1]['cases']
    assert [(r['enabled'],r['spacing'],r['misses'],r['count']) for r in cam]==[
        (False,3,4096,4096),(True,3,0,4096),(True,1,0,4096)]
    for r in cam:
        pins=[v for v,t in r['capture']]
        latency=2 if r['enabled'] else 4
        assert [v>>1 for v in pins]==[0]*latency+[v&1 for v in pins[:-latency]]
    for p in data['protocols']:
        assert p['mode'] in ['Fixed Waveform Playback','Host-framed','CAM 1-cycle reactive','Live FIFO protected field'] and 1<=p['lanes']<=4
        assert p['verdict']=='PASS' and (p['rate'] in ('26/70 us','889 us half') or 0<p['rate']<=60000000) and p['capture']
        assert all(0<=v<16 and t>0 for v,t in p['capture'])
        if 'entries' in p:assert len(p['entries'])==16 and max(p['entries'])<=512
    assert set(data['targets'])==set('DE')
    for k,p in data['targets'].items():
        assert len(p['machine'])==dict(D=10,E=5)[k]
        assert len(p['trace'])==512 and p['holdout']==2000
        for i,(t,w) in enumerate(p['trace']):
            assert t==p['trace'][0][0]+i and re.fullmatch('[0-9a-f]{8}',w) and int(w,16)%256==t%256
        assert int(p['trace'][447][1],16)&0xf000
        for q in range(len(p['machine'])):
            for b in range(2):
                for filtered in (True,False):
                    pts=[r[3:] for r in p['probes'] if r[:3]==[q,b,filtered]]
                    assert len(pts)>=3 and all(0<=x<256 and 0<=j<=n<=67 and n for x,j,n in pts)
    assert [int(r[0]) for r in data['mutations']]==list(range(1,132))
    assert all(r[-1]=='killed' for r in data['mutations'])
    assert len(data['proofs'])==10
    assert len(data['curves'])==6
    assert all(len(v)==64 and all(b>a for a,b in zip(v,v[1:])) for v in data['curves'].values())
    assert len(data['devices'])==3
    for r in data['devices'].values():
        assert r['holdout']==2000 and len(r['trace'])==512 and r['min_margin_ps']>0
        assert len(r['eyes'])==2*r['states'] and len(r['machine'])==r['states']
    assert len(data['pair'])==2 and data['pair'][0]['crc']!=data['pair'][1]['crc']
    for k,v in data['proofs'].items():
        assert 'DONE (PASS' in v and ('successful proof' if 'prove' in k else 'Reached cover') in v
    subprocess.run(['node','--check'],input=js.encode(),check=True)
    subprocess.run(['node'],input=(js.split('const $=id')[0]+"""
let seed=7281;
const rnd=n=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)>>>7)%n;
for(let n=1;n<=8;n++) for(let j=0;j<125;j++){
 const t=Array.from({length:n},()=>[0,1].map(x=>[rnd(n),rnd(2)]));
 const r=experiment(t,115200,1520,9010);
 if(r.y!==r.observed||r.h.length>n||r.history.at(-1).fail||r.code===null)throw Error("learn");

 const reach=new Set([0]);
 for(const q of reach)for(const [next] of t[q])reach.add(next);
 if(r.traces.length!==2*reach.size)throw Error("coverage");
 for(const q of reach)for(const b of [0,1]){
   const tr=r.traces.find(a=>a.s===q&&a.bit===b);
   if(!tr||tr.y!==tr.observed||!tr.y.endsWith(String(t[q][b][1])))throw Error("missed output");
 }
 if(t.flat().some(edge=>edge[1])&&!r.y.includes("1")&&!r.hidden.length)throw Error("silent one");
 for(let i=0;i<r.h.length;i++)for(let j=0;j<i;j++){
  let todo=[[i,j]],seen=new Set(),ok=false;
  for(let [a,b] of todo)for(let x of [0,1]){
   let [u,y]=r.h[a][x],[v,z]=r.h[b][x];
   if(y!==z)ok=true;
   if(!seen.has(u+","+v)){seen.add(u+","+v);todo.push([u,v])}
  }
  if(!ok)throw Error("nonminimal");
 }
}
const isolated=experiment([[[0,0],[0,0]],[[1,1],[1,0]]],1e6,0,1000);
if(isolated.hidden.length!==1||isolated.y.includes("1"))throw Error("unreachable");
if(experiment([[[0,0],[0,0]]],1e6,1,2).code!==null)throw Error("empty window");
console.log("1000 custom machines, minimality, empty window PASS");
""").encode(),check=True)
    print("HTML, inline JS, offline links, 42 exercises + CAM control, 2560 words, 378 steps, 131 mutants, 10 formal logs PASS")

def browser(path):
    from playwright.sync_api import sync_playwright
    errors=[]
    with sync_playwright() as pw:
        b=pw.chromium.launch(channel="msedge",headless=True)
        page=b.new_page(offline=True)
        page.on("console",lambda m:errors.append(m.text) if m.type=="error" else None)
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.goto(path.resolve().as_uri())
        page.wait_for_selector('#graph')
        page.select_option('#count','8')
        page.click('#go')
        page.wait_for_function("document.querySelector('#stage').textContent==='Complete'")
        assert len(page.locator('#graph circle').all())==8
        assert "Live Compiled Frozen 144c159" in page.inner_text("#engine")
        result=page.evaluate("""async ()=>{
          const rtl=await ready;
          if(!rtl)throw Error("WASM required for parity");
          let seed=41928;
          const draw=n=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)>>>8)%n;
          for(let k=0;k<1000;k++){
            const n=1+k%8;
            const machine=Array.from({length:n},()=>[0,1].map(()=>[draw(n),draw(2)]));
            const a=experiment(machine,2e6,300,9000,rtl),b=experiment(machine,2e6,300,9000);
            if(JSON.stringify(a)!==JSON.stringify(b))throw Error("Parity failed at "+k);
          }
          return rtl.cycles;
        }""")
        print("1000 browser WASM machines vs JS reference PASS, cumulative cycles",result)
        for i in range(10):
            page.select_option("#artifact",str(i))
            for button in ["rtlFile","timingFile","proofFile"]:
                with page.expect_download() as d:
                    page.click("#"+button)
                src=Path("docs/phase6/recovered")/d.value.suggested_filename
                assert src.read_text()==d.value.path().read_text()
        print("30 downloaded exports match disk")
        page.click('#proofTab')
        for j in range(43):page.locator('#matrix tbody tr').nth(j).click()
        page.select_option('#camCase','0')
        page.select_option('#camCase','2')
        for mode,count in [('Fixed Waveform Playback',31),('Host-framed',7),('CAM 1-cycle reactive',2),('Live FIFO protected field',3)]:
            page.select_option('#filter',mode)
            assert page.locator('#matrix tbody tr:visible').count()==count
        for i in range(1,8):
            page.locator('#sections button').nth(i).click()
            if i in [1,2]:page.select_option('#peer','E')
            if i==1:page.select_option('#trans','9')
            if i==2:
                page.select_option('#span','512')
                page.click('#fault')
                assert '534' in page.inner_text('#sample')
            if i==5:
                for shots in [64,256,1024]:
                    page.select_option('#shots',str(shots))
                    assert page.locator('#precision tbody tr').count()==9
                for k in range(6):page.select_option('#series',str(k))
                for k in range(3):page.select_option('#metric',str(k))
            if i==6:
                for k in range(3):page.select_option('#device',str(k))
                assert len(page.locator('#targetGraph circle').all())==8
            if i==3:page.fill('#find','WEN')
        page.set_viewport_size(dict(width=390,height=845))
        for i in range(8):
            page.locator('#sections button').nth(i).click()
            assert page.evaluate("document.body.scrollWidth<=innerWidth")
        page.click('#liveTab')
        assert page.evaluate("document.body.scrollWidth<=innerWidth")
        fallback=b.new_page(offline=True)
        fallback.add_init_script(script="window.WebAssembly=undefined")
        fallback.goto(path.resolve().as_uri())
        fallback.wait_for_selector("#graph")
        assert "unsupported" in fallback.inner_text("#engine")
        broken=b.new_page(offline=True)
        broken.add_init_script(script='WebAssembly.instantiate=async()=>{throw Error("injected failure")}')
        broken.goto(path.resolve().as_uri())
        broken.wait_for_function("document.querySelector('#stage').textContent==='Check input'")
        assert "disabled" in broken.inner_text("#engine") and not broken.locator("#graph").count()
        print("Unsupported WASM uses JS, broken WASM fails closed PASS")
        b.close()
    assert not errors,errors
    print("Offline browser, custom 8-state run, all evidence tabs and mobile width PASS")

if __name__=='__main__':
    p=Path(sys.argv[1]) if len(sys.argv)>1 else Path('docs/arena/index.html')
    verify(p)
    if '--browser' in sys.argv:browser(p)
