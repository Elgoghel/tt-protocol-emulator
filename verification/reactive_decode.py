"""Run unmodified sigrok decoders on sampled VCD lines and check every frame."""
import json,re,subprocess,shlex
from pathlib import Path

root=Path('docs/judge')
dest=Path('build/sigrok')
dest.mkdir(exist_ok=True,parents=True)
records=json.loads((root/'reactive.json').read_bytes())


def samples(name):
    data=bytearray()
    level=0
    for line in (root/(name+'.vcd')).read_text().splitlines():
        if line.startswith('#'):
            end=round(int(line[1:])*60/1e6)
            data.extend([level]*(end-len(data)))
        if re.fullmatch('[01][A-F]',line):
            mask=1<<(ord(line[1])-65)
            level=(level&~mask)|(int(line[0])*mask)
    return bytes(data)


def decode(label,name,spec):
    raw=dest/(name+'.bin')
    raw.write_bytes(samples(name))
    cmd=['sigrok-cli','--protocol-decoder-samplenum','-i',str(raw),'-I',
         'binary:numchannels=8:samplerate=60000000','-P',spec,'-A',spec.split(':')[0]]
    r=subprocess.run(cmd,capture_output=True,text=True)
    (dest/(label+'.txt')).write_text(f'$ {shlex.join(cmd)}\nexit {r.returncode}\n'+r.stdout+r.stderr)
    r.check_returncode()
    assert r.stdout and not r.stderr,r.stderr
    return [s.split(': ',1)[1] for s in r.stdout.splitlines()]


pairs=records['pairs'][:8]
for label,spec,expected in [
    ('receive','uart:rx=0:baudrate=1000000',[a for a,b in pairs]),
    ('echo','uart:rx=1:baudrate=1000000',[a for a,b in pairs]),
    ('command','spi:mosi=3:clk=2:cs=5:cpha=1',[v for a,b in pairs for v in (b,0)]),
    ('reply','spi:mosi=4:clk=2:cs=5:cpha=1',[v for a,b in pairs for v in (0,255*(b.bit_count()%2))])]:
    values=decode(label,'duplex',spec)
    got=[int(s,16) for s in values if re.fullmatch('[A-Fa-f0-9]{2}',s)]
    if spec.startswith('spi'):
        frames=[s.upper() for s in values if re.fullmatch('[A-Fa-f0-9]{2} [A-Fa-f0-9]{2}',s)]
        assert frames==[f'{x:02X} {y:02X}' for x,y in zip(expected[::2],expected[1::2])],frames
    assert got==expected,(label,got,expected)
    print(label,'PASS',got)
values=decode('address','stretch','i2c:sda=0:scl=1')
actual=[v for v in values if v in ('Start','Stop','ACK','NACK') or v.startswith(('Address ','Data '))]
expected=[]
for addr,data,delay in records['i2c'][:6]:
    expected+=['Start',f'Address write: {addr>>1:02X}']
    expected+=['ACK',f'Data write: {data:02X}','ACK' if data<128 else 'NACK'] if delay else ['NACK']
    expected+=['Stop']
assert expected==actual,(actual,expected)
print('I2C PASS',actual)

# No synthetic CS. The decoder groups each eight trailing SCLK edges.
stream=json.loads((root/'continuous.json').read_bytes())
for label,pin,column in [('stream-mosi',1,3),('stream-miso',2,4)]:
    values=decode(label,'continuous',f'spi:mosi={pin}:clk=0:cpha=1')
    got=[int(s,16) for s in values if re.fullmatch('[A-Fa-f0-9]{2}',s)]
    assert len(got)==128 and got==[row[column] for row in stream],(label,got[:8],len(got))
    print(label,'PASS',len(got),'bytes')
