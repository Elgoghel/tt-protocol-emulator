"""One command for the judge walkthrough. Record the visible browser at 1600x900."""
import argparse,subprocess,sys,time
from pathlib import Path
from playwright.sync_api import sync_playwright

kit=Path('docs/demo-video-kit').resolve()
plates=[(0,'loop'),(10,'round-1'),(15,'round-2'),(21,'round-3'),(28,'round-4'),
        (35,'replace'),(55,'trigger'),(75,'duplex'),(95,'floorplan')]


def play(smoke=False):
    with sync_playwright() as pw:
        b=pw.chromium.launch(channel='msedge',headless=smoke,args=['--start-maximized'])
        pg=b.new_page(viewport={'width':1600,'height':900},offline=True)
        errors=[]
        pg.on('pageerror',lambda e:errors.append(str(e)))
        pg.on('console',lambda m:errors.append(m.text) if m.type=='error' else None)
        pg.goto((kit/'show.html').as_uri())
        pg.evaluate('async names=>{await Promise.all(names.map(async name=>{const a=new Image();a.src=name+".svg";await a.decode()}))}',[p for _,p in plates])
        lab=b.new_page(viewport={'width':1600,'height':900},offline=True)
        lab.on('pageerror',lambda e:errors.append(str(e)))
        lab.on('console',lambda m:errors.append(m.text) if m.type=='error' else None)
        lab.goto(Path('docs/arena/index.html').resolve().as_uri())
        lab.wait_for_selector('#graph')
        lab.select_option('#count','8')
        pg.bring_to_front()
        if not smoke:
            print('Recording begins in 5 seconds',flush=True)
            time.sleep(5)
        start=time.monotonic()
        def wait(t):
            if not smoke:time.sleep(max(0,start+t-time.monotonic()))
        for t,name in plates:
            wait(t)
            pg.evaluate('async name=>{const a=document.querySelector("img");a.src=name+".svg";await a.decode()}',name)
            print(f'{t:03d}s',name,flush=True)
        wait(110)
        lab.bring_to_front()
        lab.click('#go')
        lab.wait_for_function("document.querySelector('#stage').textContent==='Complete'")
        assert lab.locator('#graph circle').count()==8
        assert 'Live Compiled Frozen 144c159' in lab.inner_text('#engine')
        wait(120)
        assert not errors,errors
        print('110s Signal Lab, eight states PASS')
        b.close()


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--smoke',action='store_true',help='headless check without presentation delays')
    args=p.parse_args()
    subprocess.run([sys.executable,'verify_submission.py','--quick'],check=True)
    play(args.smoke)
