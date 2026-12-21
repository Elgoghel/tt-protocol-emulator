"""Run from repository root after narrate.ps1. PNG contact sheet is saved in build/movie."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from functools import lru_cache
import csv, json, math, re, subprocess, wave
import imageio_ffmpeg

K = Path("docs/demo-video-kit")
D = Path("docs/judge")
B = Path("build/movie")
fps = 12
starts = [0,10,15.5,21,27.5,35,41.8,50.4,55,61.2,68.3,75,85.3,95,101.7,110,120]
# Let the equivalence narration finish before fault injection.
starts[6:8] = [41.4,49.4]
mint, gold, blue, white, faint = "#62f2c2","#ffb262","#83bafe","#eef5ff","#a4b8ce"
bg, panel, line = "#081321","#12253a","#263e54"
machine = json.loads((D/"switch.json").read_bytes())
scores = json.loads((D/"balanced.json").read_bytes())
trigger = machine["trigger"]
trace = {int(t):w for t,w in list(csv.reader((D/"trace.csv").read_text().splitlines()))[1:]}
assert trigger==643 and int(trace[trigger],16)&8192 and scores["mismatches"]==0
assert scores["valid"]==10000 and machine["witness"]=="02836f80"
layout = Image.open(K/"layout.jpg").resize((1092,450),Image.Resampling.LANCZOS)
lab = Image.open(K/"lab.png").convert("RGB").resize((805,460),Image.Resampling.LANCZOS)
@lru_cache(None)
def font(sz,style):
    return ImageFont.truetype("C:/Windows/Fonts/"+["segoeui","segoeuib","consola","consolab"][style]+".ttf",sz)

def text(x,y,s,sz=24,col=white,st=0,anchor="lm"):
    d.text((x,y),str(s),font=font(sz,st),fill=col,anchor=anchor)

def box(x,y,w,h,col=panel,r=12):
    d.rounded_rectangle((x,y,x+w,y+h),radius=r,fill=col)

def wire(x,y,w,data,c,step=28):
    for i,b in enumerate(data):
        xx=x+w*i/len(data)
        yy=y-step*b
        if i:
            d.line((xx,y-step*data[i-1],xx,yy),fill=c,width=3)
        d.line((xx,yy,x+w*(i+1)/len(data),yy),fill=c,width=3)

def vcd(name,n):
    data=[[] for _ in range(n)]
    word=[0]*n
    for s in (D/(name+".vcd")).read_text().splitlines():
        if s.startswith("#"):
            k=round(int(s[1:])*60/1e6)
            for i in range(n):
                data[i].extend([word[i]]*(k-len(data[i])))
        if re.fullmatch("[01][A-F]",s) and ord(s[1])-65<n:
            word[ord(s[1])-65]=int(s[0])
    return data
duplex=vcd("duplex",5)
stream=vcd("continuous",3)
transactions=json.loads((D/"continuous.json").read_bytes())
assert len(transactions)==128
# Reference symbols for a real probe, computed from the recovered rules.
bits=list(map(int,machine["defect_word"][-10:]))
state=0
replies=[]
for b in bits:
    state,y=machine["models"][-1][state][b]
    replies.append(y)

def frame(t):
    global d
    im=Image.new("RGB",(1280,720),bg)
    d=ImageDraw.Draw(im)
    cuts=[0,10,35,55,75,95,110,120]
    i=max(j for j in range(7) if cuts[j]<=t)
    u=t-cuts[i]
    f=u/(cuts[i+1]-cuts[i])
    box(48,34,10,20,mint,2)
    text(72,44,["01   /   PROBE","02   /   LEARN","03   /   REPLACE","04   /   FIRST DIVERGENCE","05   /   REACTIVE LANES","06   /   PHYSICAL EVIDENCE","07   /   SIGNAL LAB"][i],20,mint,3)
    text(1230,44,"PROTOCOL ENGINE     /     60 MHz",19,faint,2,"rm")
    def title(s):
        text(48,111,s,45,white,1)
    def note(s,c=faint):
        text(48,636,s,24,c)
    if i==0:
        title("Can a chip learn an undocumented protocol?")
        text(48,182,"Simulated threshold switch   /   Only the external port is visible to the learner.",26,faint)
        box(48,231,1184,301)
        for j,(name,seq,col) in enumerate([("Probe",bits,blue),("Reply",replies,mint)]):
            y=335+125*j
            text(82,y-22,name,27,col,1)
            wire(235,y,950,seq,col,42)
            for k,b in enumerate(seq):
                text(282+95*k,y+36,b,24,col,3,"mm")
        x=235+int(950*min(1,u/8.6))
        if x<1185:d.rectangle((x,247,1195,511),fill=panel)
        d.line((x,247,x,511),fill=gold,width=2)
        note("One bit every 16 clocks. What reply will the switch give next?")
    elif i==1:
        j=max(k for k,v in enumerate(starts[1:5]) if t>=v)
        m=machine["models"][j]
        n=len(m)
        title("Round %d     /     %d candidate state%s"%(j+1,n,"s" if n!=1 else ""))
        box(48,174,687,416)
        # Place states in learned index order. Display one selected state's true arcs.
        pts=[(393,370)] if n==1 else [(390+285*math.sin(k*math.tau/n),383-172*math.cos(k*math.tau/n)) for k in range(n)]
        q=int((t-starts[j+1])*2.2)%n
        for k,row in enumerate(m):
            for dest,b in row:
                d.line((pts[k],pts[dest]),fill=line,width=2)
        for a,(dest,b) in enumerate(m[q]):
            d.line((pts[q],pts[dest]),fill=[blue,mint][a],width=4)
        for k,(x,y) in enumerate(pts):
            if k>(t-starts[j+1])*10:continue
            d.ellipse((x-22,y-22,x+22,y+22),fill=mint if k==q else "#244461")
            text(x,y,k,20,bg if k==q else white,3,"mm")
        text(781,207,"ACTIVE STATE   /   q%d"%q,24,gold,3)
        for a,(dest,b) in enumerate(m[q]):
            box(775,248+90*a,445,76)
            text(796,286+90*a,f"{a}   →   q{dest}   /   reply {b}",24,[blue,mint][a],3)
        text(781,480,"Counterexample" if j<3 else "Final hypothesis",25,faint)
        text(781,534,machine["history"][j][1] if j<3 else "14 states   /   28 rules",25,gold,3)
        note("343 membership queries    •    4 rounds    •    91 state pairs distinguished")
    elif i==2:
        title("Disconnect the switch. Run its rules on the chip.")
        text(48,193,"Each column is one transition. Bar height shows valid test hits on a log scale.",23,faint)
        for k,a,b in scores["hits"]:
            x=56+k*42
            h=max(4,int(171*math.log1p(a)/math.log(65245)*min(1,u/5)))
            box(x,395-h,28,h,mint if a else gold,3)
            text(x+14,417,k,15,faint,2,"mm")
        text(55,459,"Green   valid traffic       Amber   exercised by malformed cases only",21,faint)
        box(48,489,1184,105)
        text(75,539,"0 / 10,000",53,mint,1)
        text(406,524,"Unlocked transactions with a wrong reply",27,white,1)
        text(406,563,"Programmed lane and Icarus Verilog   •   350 extra malformed cases",21,blue)
        note("Exhaustive from reset    /    16 reachable pairs    /    Synchronous symbols only",gold)
    elif i==3:
        title("High gain is set. The faulty switch returns zero.")
        k=min(643,627+int(u*2.8))
        for j,(label,c) in enumerate([("EXPECTED",mint),("OBSERVED",gold)]):
            x=48+605*j
            box(x,181,579,182)
            text(x+30,217,label,22,c,3)
            text(x+30,286,("1" if j==0 else "0") if k==643 else "…",74,c,1)
            text(x+124,283,"Learned rule" if not j else "Faulty conversion",27,white,1)
            text(x+124,324,"State 13  /  input 1" if not j else "High-gain sample forced low",21,faint)
        text(48,425,f"CLOCK  {k}",46,gold if k==643 else white,3)
        text(490,422,"TRACE   "+trace[k].upper(),29,white,3)
        text(1227,422,"FROZEN" if k==643 else "LISTENING",23,gold,3,"rm")
        for r,b in enumerate(f"{int(trace[k],16):032b}"):
            x=48+r*37
            active=(31-r==13 and k==643)
            box(x,472,33,52,gold if active else panel,4)
            text(x+16,497,b,23,bg if active else white,3,"mm")
            if r%4==0 or r==18:text(x+16,547,31-r,16,gold if r==18 else faint,2,"mm")
        if k==643:
            note("Trace bit 13 = 1     /     Lane 1 mismatch     /     Witness  0x"+machine["witness"],gold)
        else:note("The passive comparator listens while the original device drives its reply.")
    elif i==4:
        second=u>=10
        title("One GO. 128 consecutive SPI exchanges." if second else "UART and SPI answer at the same time.")
        names=["SCLK","MOSI","MISO"] if second else ["UART RX","UART TX","SCLK","MOSI","MISO"]
        start,end=(607,1648) if second else (0,720)
        box(48,172,1184,355)
        for j,seq in enumerate(stream if second else duplex):
            y=260+106*j if second else 234+67*j
            text(73,y-15,names[j],22,white,3)
            wire(222,y,966,seq[start:end],mint if names[j] in ("MISO","UART TX") else blue,32)
        x=222+966*((u%10)/10)
        d.line((x,191,x,509),fill=gold,width=3)
        text(48,575,"Mode 1   /   4 command bits + 4 reply bits   /   33 zero-gap boundaries" if second else "Three active lanes + one input   /   46,080 clocks match isolated execution",25,mint,1)
        note("Counted clock edges. No physical chip-select recovery." if second else "First of 64 pairs. The separate streaming test follows.")
    elif i==5:
        title("Four memory banks on a 130 nm IHP layout")
        im.paste(layout,(94,160))
        if u<6.6:
            for a,(x,y) in enumerate([(100,164),(954,164),(100,475),(954,475)]):
                if u>a*.72:d.rectangle((x,y,x+228,y+123),outline=mint,width=3)
            note("8 × 4 Tiny Tapeout tiles    /    8 KiB SRAM    /    GDS render from run 50707033032")
        else:
            box(195,310,890,154,bg)
            text(640,359,"10 / 10 Precheck     •     3,807 paired flip-flops",32,mint,1,"mm")
            text(640,417,"73+ regression tests   /   0 setup or hold violations",26,white,0,"mm")
            note("Digital signoff and simulation. No fabricated device was measured.")
    else:
        title("Give it a machine of your own.")
        im.paste(lab,(48,151))
        text(885,231,"Signal Lab",44,mint,1)
        for j,label in enumerate(["Choose a machine.","Run discovery.","Compare replies."]):
            text(890,317+58*j,label,26,white if u>j*2 else faint,1)
        text(890,540,"Verilator + WebAssembly",22,blue,3)
        text(48,645,"elgoghel.github.io/tt-protocol-emulator/Signal-Lab.html",30,mint,3)
    d.line((48,686,1232,686),fill=line,width=3)
    d.line((48,686,48+1184*t/120,686),fill=mint,width=3)
    return im

def render():
    track=bytearray(120*22050*2)
    for k,t in enumerate(starts[:-1]):
        with wave.open(str(B/f"{k}.wav")) as w:
            assert (w.getframerate(),w.getnchannels(),w.getsampwidth())==(22050,1,2)
            raw=w.readframes(w.getnframes())
            assert t+len(raw)/44100<starts[k+1],k
            x=round((t+.04)*22050)*2
            track[x:x+len(raw)]=raw
    with wave.open(str(B/"voice.wav"),"wb") as w:
        w.setparams((1,2,22050,0,"NONE","NONE"))
        w.writeframes(track)
    sheet=Image.new("RGB",(1280,900))
    for k,t in enumerate([7,11,25,33,46,62,81,90,105,114]):
        sheet.paste(frame(t).resize((640,360)).resize((320,180)),(k%4*320,k//4*180))
    sheet.crop((0,0,1280,540)).save(B/"sheet.png")
    args=[imageio_ffmpeg.get_ffmpeg_exe(),"-loglevel","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s","1280x720","-r",str(fps),"-i","-","-i",str(B/"voice.wav"),"-c:v","libx264","-crf","19","-threads","4","-pix_fmt","yuv420p","-movflags","+faststart","-c:a","aac","-b:a","80k",str(K/"demo_120s.mp4")]
    with subprocess.Popen(args,stdin=subprocess.PIPE) as p:
        for k in range(fps*120):
            p.stdin.write(frame(k/fps).tobytes())
        p.stdin.close()
        assert p.wait()==0

if __name__=="__main__":
    render()
