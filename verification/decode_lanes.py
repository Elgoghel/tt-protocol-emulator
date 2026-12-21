"""Decode actual exported VCDs, resampled on the 60 MHz grid for sigrok-cli."""
from pathlib import Path
import json,re,shlex,subprocess

D=Path('docs/lanes')
out=Path('build/sigrok/lanes')
out.mkdir(parents=True,exist_ok=True)


def samples(p):
    raw=bytearray()
    level=0
    for s in p.read_text().splitlines():
        if s.startswith('#'):
            t=round(int(s[1:])*60/1e6)
            assert abs(t*1e6/60-int(s[1:]))<1 and t>=len(raw)
            raw.extend([level]*(t-len(raw)))
        elif re.fullmatch('[01][A-E]',s):
            mask=1<<(ord(s[1])-65)
            level=level|mask if s[0]=='1' else level&~mask
    return bytes(raw)


def decode(name,channel,spec):
    f=out/(name+'.bin')
    f.write_bytes(samples(D/(name+'.vcd')))
    cmd=['sigrok-cli','--protocol-decoder-samplenum','-i',str(f),'-I',
         'binary:numchannels=8:samplerate=60000000','-P',spec,'-A',spec.split(':')[0]]
    r=subprocess.run(cmd,capture_output=True,text=True,timeout=60)
    (out/f'{name}-{channel}.txt').write_text(f'$ {shlex.join(cmd)}\nexit {r.returncode}\n'+r.stdout+r.stderr)
    r.check_returncode()
    assert r.stdout and not r.stderr,r.stderr
    return [s.split(': ',1)[1] for s in r.stdout.splitlines()]


def fields(values):
    return [int(s,16) for s in values if re.fullmatch('[0-9a-fA-F]{2}',s)]


def check(name,rows):
    if name.startswith('uart') or name=='concurrent':
        for pin,col in ([(4,2)] if name=='concurrent' else [(0,0),(1,1)]):
            baud=115200 if pin==4 else int(name[4:])
            values=decode(name,'tx' if pin==0 else 'rx',f'uart:rx={pin}:baudrate={baud}')
            assert fields(values)==[row[col] for row in rows],values
            assert values.count('Stop bit')==len(rows) and values.count('Start bit')==len(rows)
    if name.startswith('spi') or name=='concurrent':
        pol,phase=divmod(0 if name=='concurrent' else int(name[-1]),2)
        for i,line in enumerate(('mosi','miso')):
            v=decode(name,line,f'spi:mosi={i+1}:clk=0:cs=3:cpol={pol}:cpha={phase}')
            # One byte per frame produces a byte annotation and a transfer annotation.
            want=[a if not i else (b & (128|(a>>1))) for a,b,_ in rows]
            assert fields(v)==[x for x in want for _ in range(2)],(line,fields(v),want)
    if name.startswith(('controller','target')):
        v=decode(name,'bus','i2c:sda=0:scl=1')
        actual=[s for s in v if s in ('ACK','NACK','Start','Stop') or s.startswith(('Address ','Data '))]
        want=[]
        for row in rows:
            if name.startswith('controller'):
                (addr,*data),bad=row
            else:
                addr,data,stretch=row
                bad=None if addr==164 else 0
            direction='read' if addr&1 else 'write'
            want+=['Start',f'Address {direction}: {addr>>1:02X}']
            for j in range(3):
                if j:want.append(f'Data write: {data[j-1]:02X}')
                want.append('NACK' if j==bad else 'ACK')
                if j==bad:break
            want.append('Stop')
        assert actual==want,(actual,want)
    print('sigrok fields PASS',name)


if __name__=='__main__':
    errors=[]
    for name,rows in json.loads((D/'cases.json').read_bytes()).items():
        try:check(name,rows)
        except Exception as e:errors.append((name,repr(e)))
    if errors:
        for err in errors:print(err)
        raise SystemExit(1)
