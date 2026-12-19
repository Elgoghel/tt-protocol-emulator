"""Run real libsigrokdecode on 60 MHz captured pad samples, with transcripts."""
import json, hashlib, re, shlex, subprocess
from pathlib import Path

root = Path('build/sigrok')
root.mkdir(parents=True,exist_ok=True)

def invoke(name,*cmd):
    r=subprocess.run(['sigrok-cli',*cmd],capture_output=True,timeout=60)
    (root/(name+'.txt')).write_bytes(('$ '+shlex.join(r.args)+'\nexit '+str(r.returncode)+'\n').encode()+r.stdout+b'\nSTDERR\n'+r.stderr)
    return r

def samples(p):
    t=level=0
    b=bytearray()
    for line in p.read_text().splitlines():
        if line.startswith('#'):
            clock=round(int(line[1:])*60/1e6)
            assert abs(clock*1e6/60-int(line[1:]))<1
            b.extend(bytes([level])*(clock-t))
            t=clock
        elif re.fullmatch('[01][A-D]',line):
            mask=1<<(ord(line[1])-65)
            level=level|mask if line[0]=='1' else level&~mask
    assert len(b)>1
    return b

invoke("inventory","-L")
invoke("version","--version")
for pd in 'timing uart spi i2c onewire_link can jtag i2s mdio usb_signalling ps2 ir_nec ir_rc5 ws281x'.split():
    invoke('config_'+pd,'--show','-P',pd)
specs={
    'uart_8n1':'uart:rx=0:baudrate=1000000',
    'uart_8e1':'uart:rx=0:baudrate=1000000:parity=even',
    'uart_8o1':'uart:rx=0:baudrate=1000000:parity=odd',
    'uart_9_bit':'uart:rx=0:baudrate=1000000:data_bits=9',
    'spi_0':'spi:mosi=0:clk=1:miso=2:cs=3',
    'spi_1':'spi:mosi=0:clk=1:cs=2:cpha=1',
    'spi_2':'spi:mosi=0:clk=1:cs=2:cpol=1',
    'spi_3':'spi:mosi=0:clk=1:miso=2:cs=3:cpol=1:cpha=1',
    'dmx512':'uart:rx=0:baudrate=250000',
    'midi':'uart:rx=0:baudrate=31250',
    'i2s':'i2s:sd=0:sck=1:ws=2',
    'jtag':'jtag:tdi=0:tck=1:tms=2:tdo=3',
    'mdio_clause_22':'mdio:mdio=0:mdc=1',
    'i2c_bus':'i2c:sda=0:scl=1',
    'onewire_bus':'onewire_link:owr=0',
    'can_2_0a':'can:can_rx=0:bitrate=1000000',
    'can_2_0b':'can:can_rx=0:bitrate=1000000',
}
bad=[]
for name,digest in json.loads(Path('docs/signoff8/vcd.json').read_bytes()).items():
    p=Path('docs/waves')/name
    assert hashlib.sha256(p.read_bytes()).hexdigest()==digest
    b=samples(p)
    data=Path('build')/(p.stem+'.bin')
    data.write_bytes(b)
    for mode,spec in [('timing','timing:data=0'),('protocol',specs.get(p.stem))]:
        if not spec:continue
        key=p.stem+'_'+mode
        r=invoke(key,'-i',str(data),'-I','binary:numchannels=8:samplerate=60000000','-P',spec,'-A',spec.split(':')[0])
        print(key,r.returncode,len(r.stdout))
        if r.returncode or not r.stdout.strip() or r.stderr.strip():bad.append(key)
assert not bad,bad
