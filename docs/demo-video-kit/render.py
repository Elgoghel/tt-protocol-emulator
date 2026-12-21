"""Generate standalone vector plates from the recorded pins and the routed DEF."""
from pathlib import Path
from html import escape
import json,math,re,zipfile,sys

kit=Path('docs/demo-video-kit')
data=Path('docs/judge')
switch=json.loads((data/'switch.json').read_bytes())
ink='#eef4ff'
grey='#a8b9ce'
mint='#63f2bf'
gold='#ffbb68'
blue='#83bbff'
bg='#0a1526'
parts=[]


def box(x,y,w,h,c='#142942',r=14):
    parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c}"/>')


def text(x,y,s,size=28,c=ink,bold=0,center=False):
    anchor='middle' if center else 'start'
    parts.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{700 if bold else 400}" fill="{c}" text-anchor="{anchor}">{escape(str(s))}</text>')


def path(d,c,w=3):
    parts.append(f'<path d="{d}" stroke="{c}" stroke-width="{w}" fill="none"/>')


def start(title,label,height=900):
    parts.clear()
    parts.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="{height}" viewBox="0 0 1600 {height}" font-family="Arial, sans-serif"><title>{escape(title)}</title>')
    box(0,0,1600,height,bg,0)
    box(56,48,13,24,mint,3)
    text(86,69,label,24,mint,1)
    text(56,144,title,54,ink,1)


def save(name):
    (kit/(name+'.svg')).write_bytes(('\n'.join(parts+['</svg>'])+'\n').encode())


def flow(labels,y):
    for i,(a,b,d) in enumerate(labels):
        x=56+i*386
        box(x,y,328,168)
        text(x+22,y+40,a,23,mint,1)
        text(x+22,y+92,b,32,ink,1)
        text(x+22,y+135,d,23,grey)
        if i<3:path(f'M{x+336} {y+84}h40m-14 -12l14 12 -14 12',blue,4)


def diagrams():
    start('A hidden register. A learned clone. One wrong bit.','01   /   THE THRESHOLD SWITCH',604)
    flow([('01    PROBE','Unknown switch','Commands in, bits out'),('02    LEARN','14 states','343 queries  /  4 rounds'),('03    REPLACE','28 SRAM words','2,000 unseen transfers'),('04    MONITOR','Cycle 643','Expected 1  /  saw 0')],198)
    for i,s in enumerate(('Expected','Observed')):
        y=433+i*70
        text(58,y+9,s,27,grey)
        path(f'M240 {y+14}H520v-28H810v28H1100'+('v-28' if not i else '')+'H1536',mint if not i else gold,5)
    path('M1100 384V548',gold,2)
    text(1120,561,'First disagreement',24,gold)
    text(58,574,'Schematic comparison at reply strobes',21,grey)
    save('loop')
    start('From one sampled level to a timed pin action','02   /   FROZEN 144c159    •    60 MHz')
    flow([('PAD INPUT','Synchronizer','Edge queue + timer'),('KEY','State + bit + event','9-bit table address'),('RULE','512 × 32 SRAM','4 hot keys in CAM'),('PAD OUTPUT','Action retires','Pin, timer, next state')],208)
    for i,label in enumerate(['Stimulus / live FIFO / 64-tap TX','Response or passive oracle','Linked token consumer','512-cycle trace when assigned']):
        y=425+95*i
        box(56,y,933,80)
        text(80,y+51,f'Lane {i}',29,blue,1)
        text(240,y+51,f'Bank {i}',29,mint)
        text(432,y+51,label,28)
    box(1020,425,518,365,'#182f40')
    for i,s in enumerate(['Shared host bus','STOP → write → GO','Lane links carry events','First mismatch freezes','a 32-bit witness','Recorder costs one bank']):
        text(1050,482+i*52,s,30,mint if not i else ink,not i)
    text(56,858,'Roles shown for discovery. Each lane has its own table, timer, shift registers and FIFOs.',28,grey)
    save('architecture')
    start('The switch can now be disconnected','04   /   EMULATOR SWAP')
    for j,(heading,sub) in enumerate([('Original switch','Reference replies'),('Lane 1 SRAM','28 actions'),('Recovered Verilog','Icarus replay')]):
        x=56+506*j
        box(x,205,475,165)
        text(x+23,268,heading,36,ink,1)
        text(x+23,327,sub,27,mint)
    text(58,450,'Same reset. Same 31 commands. Compare every reply bit.',32,grey)
    text(53,650,'0 / 62,000',144,mint,1)
    text(58,739,'disagreements across 2,000 unseen transactions',44,ink,1)
    text(58,837,'Binary replies checked at the sample point. The clone does not reproduce analog timing.',27,grey)
    save('replace')


def models():
    for j,m in enumerate(switch['models']):
        n=len(m)
        start(f'Round {j+1}    /    {n} candidate state'+('s' if n>1 else ''),'03   /   ACTIVE LEARNING    •    L*')
        text(60,212,'Each row gives destination state / reply for the two possible input bits.',28,grey)
        for i,row in enumerate(m):
            x=60+(i//7)*760
            y=260+(i%7)*69
            box(x,y,714,58)
            text(x+25,y+39,f'q{i}',29,ink,1)
            for bit,(q,b) in enumerate(row):
                text(x+144+bit*277,y+39,f'{bit}   →   q{q}  /  {b}',27,(mint,blue)[bit])
        note='Counterexample    '+switch['history'][j][1] if j<3 else 'No disagreement in the final test set. All 91 state pairs distinguishable.'
        text(60,828,note,33,gold,1)
        save(f'round-{j+1}')


def waves():
    for name,end,title in [('duplex',720,'An echo and a parity reply on the same clocks'),('stretch',2050,'Address rejection, then a stretched ACK')]:
        lines=(data/(name+'.vcd')).read_text().splitlines()
        labels=[s.split()[4] for s in lines if s.startswith('$var')]
        start(title,'04   /   ROUTED PINS    •    60 MHz')
        def x(t):return round(245+1260*t/end,2)
        for i,label in enumerate(labels):
            y=277+i*86
            text(57,y+10,label,26,grey)
            t=0
            d=''
            for s in lines:
                if s.startswith('#'):t=round(int(s[1:])*60/1e6)
                if t>end:break
                if s[1:]==chr(65+i) and s[0] in '01':
                    yy=y+18-36*int(s[0])
                    d+=f'H{x(t)}V{yy}' if d else f'M245 {yy}'
            path(d+'H1505',[blue,mint,blue,blue,mint,gold][i],4)
        for j in range(7):
            t=round(end*j/6)
            text(x(t),762,t,23,grey,0,True)
        text(57,762,'Clock',24,grey)
        text(57,847,'RX 0x77 → TX 0x77      /      MOSI 0xF4 → MISO 0xFF' if name=='duplex' else '0x12 NACK      /      0x52 ACK      /      29 extra clocks low',31,mint,1)
        save(name)
    start('The first mismatch is stored at sample 447','05   /   HARDWARE FLIGHT RECORDER    •    ZERO-BASED')
    rows=[s.split(',') for s in (data/'trace.csv').read_text().splitlines()[1:]]
    assert len(rows)==512
    for j,(k,w) in enumerate(rows[443:452]):
        y=198+63*j
        v=int(w,16)
        box(56,y,1480,55,'#654223' if v&0xf000 else '#142942')
        for x,s in zip((80,346,640,980,1280),(f'Clock {k}',w,f'Pads  0x{v>>24:02x}',f'Flags  {(v>>12)&15:04b}','TRIGGER' if v&0xf000 else '')):
            text(x,y+37,s,28,gold if v&0xf000 else ink,1)
    text(56,837,'Witness 0x02836f80     /     Lane 1     /     State 13     /     Expected 1, observed 0',30,gold,1)
    save('trigger')


def layout(z):
    with zipfile.ZipFile(z) as f:
        d=f.read('runs/wokwi/final/def/tt_um_transducer_top.def').decode()
    assert 'DIEAREA ( 0 0 ) ( 1724160 710640 )' in d
    start('Four SRAM banks around the digital core','06   /   ROUTED DEF    •    IHP SG13CMOS5L')
    box(56,190,1488,614,'#172c43',0)
    scale=1488/1724160
    banks=[]
    dots=[]
    for cell,kind,x,y in re.findall(r' - (\S+) (\S+) \+ (?:FIXED|PLACED) \( (\d+) (\d+) \)',d.split('END COMPONENTS')[0]):
        x,y=56+scale*int(x),804-scale*int(y)
        if kind.startswith('RM_'):banks.append((cell,x,y))
        elif 'fill' not in kind:dots.append(f'M{x:.1f} {y:.1f}h2')
    assert len(banks)==4 and len(dots)>1000
    path(''.join(dots),blue,2)
    w,h=416640*scale,191340*scale
    for cell,x,y in banks:
        box(x,y-h,w,h,'#0b635c',5)
        text(x+w/2,y-h/2-2,cell.upper(),34,ink,1,True)
        text(x+w/2,y-h/2+39,'512 × 32',26,mint,0,True)
    text(56,860,'1,724.16 × 710.64 µm    /    Placement origins and macro extents    /    Routing omitted',27,grey)
    save('floorplan')


if __name__=='__main__':
    diagrams()
    models()
    waves()
    if len(sys.argv)>1:layout(sys.argv[1])
