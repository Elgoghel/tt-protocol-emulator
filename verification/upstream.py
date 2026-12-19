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
for pd in 'timing uart spi i2c onewire_link can jtag i2s mdio usb_signalling ps2 ir_nec ir_rc5 am230x swd tdm_audio wiegand rgb_led_ws281x'.split():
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
    'can_2_0a':'can:can_rx=0:nominal_bitrate=1000000',
    'can_2_0b':'can:can_rx=0:nominal_bitrate=1000000',
}
specs.update({
 '15_mhz_spi_response':'spi:clk=1:miso=0',
 'apa102':'spi:clk=1:mosi=0',
 'ps_2':'ps2:clk=1:data=0',
 'sd_spi_cmd0':'spi:mosi=0:clk=1:cs=2',
 'modbus_rtu':'uart:rx=0:baudrate=100000:parity=even',
 'lin_2_1':'uart:rx=0:baudrate=20000',
 'smbus_pec':'i2c:sda=0:scl=1',
 'nec':'ir_nec:ir=0',
 'rc5':'ir_rc5:ir=0',
 'spi_0':'spi:mosi=0:clk=1:miso=2:cs=3',
 'dual_spi_data':'spi:clk=1:mosi=0:miso=2',
 'usb_ls':'usb_signalling:dp=1:dm=0:signalling=low-speed',
 'usb_token':'usb_signalling:dp=1:dm=0:signalling=low-speed',
})
specs.update({
    'rs_485_de_turnaround':'uart:rx=0:baudrate=100000',
    'swd_turnaround':'swd:swclk=1:swdio=0',
    'dht11':'am230x:sda=0:device=dht11',
    'dht22':'am230x:sda=0',
    'tdm_audio':'tdm_audio:clock=1:frame=2:data=0:bps=8:channels=4',
    'microwire_write':'spi:clk=1:mosi=0:cs=2:cs_polarity=active-high:wordsize=25',
    'wiegand_26':'wiegand:d0=0:d1=1',
    'ws2812b':'rgb_led_ws281x:din=0',
    'nec':'ir_nec:ir=0:polarity=active-high',
    'rc5':'ir_rc5:ir=0:polarity=active-high',
    'dmx512':'uart:rx=0:baudrate=250000:stop_bits=2.0',
})

def validate(name,stream,wire):
    # Match known fixture values and the independent wire image, not transcript hashes.
    values=[s.split(': ',1)[1] for s in stream.decode().splitlines()]
    tokens='|'.join(values)
    def require(*parts):
        for part in parts:
            if part not in tokens:raise ValueError((name,part))
    def exact(expected):
        actual=[v.lower() for v in values if re.fullmatch('[0-9a-fA-F]{2,}',v)]
        if actual!=expected.lower().split():raise ValueError((name,actual[:20]))
    uart={'uart_8n1':'00 ff 62 d9 df 71 54 68', 'uart_8e1':'a5 5a c3 16',
          'uart_8o1':'a5 5a c3 16','uart_9_bit':'1a5 05a 0c3 016','midi':'90 1f 6c',
          'lin_2_1':'55 92 a5 5a c3 16 93','modbus_rtu':'01 03 00 00 00 02 c4 0b',
          'rs_485_de_turnaround':'a5 5a c3 16'}
    checks={
        'ps_2':['Data: 0c','Parity OK'], 'rc5':['Address: 5 ','Command: 14 '],
        'nec':['Address: 0x0D','Command: 0x0C'], 'i2s':['Left channel: 00002f2e'],
        'jtag':['0xd962ff00','0x685471df','UPDATE-DR'],
        'mdio_clause_22':['WRITE: A55A PHYAD: 01 REGAD: 04'],
        'swd_turnaround':['IDCODE|OK|0x2ba01477'],
        'ws2812b':['#ff0062','#dfd971','RESET'],
        'microwire_write':['151A55A'], 'sd_spi_cmd0':['40 00 00 00 00 95'],
        'tdm_audio':['Channel 1: a5','Channel 2: 5a','Channel 3: c3','Channel 4: 16'],
        'wiegand_26':['26 bits 00100010101111000100110100'],
        'dht11':['Humidity: 43.0','Temperature: 23.0','Checksum: OK'],
        'dht22':['Humidity: 52.7','Temperature: 23.8','Checksum: OK'],
        'smbus_pec':['Address write: 52','Data write: 16','Data write: 5A','Data write: 4B','Stop'],
        'i2c_bus':['Address write: 52','Data write: 00','Data write: FF','Stop'],
    }
    if name=='i2c':name='i2c_bus'
    if name in uart:exact(uart[name])
    elif name in checks:require(*checks[name])
    elif name=='dmx512':
        frames=wire[6720::240]
        assert len(frames)==513*11
        exact(' '.join(f'{sum((frames[i+1+j]&1)<<j for j in range(8)):02x}' for i in range(0,len(frames),11)))
    elif name.startswith('can_'):
        require('Identifier: 341','Data length code: 4','CRC delimiter: 1','End of frame')
        require(*(f'Data byte {i}: 0x{x:02x}' for i,x in enumerate([0,255,91,165])))
        if name.endswith('b'):require('0x11223','CRC-15 sequence: 0x16aa')
        else:require('standard frame','CRC-15 sequence: 0x470d')
    elif name in ('1_wire','onewire_bus'):
        require('Reset','Presence: true')
        got=''.join(v[-1] for v in values if v.startswith('Bit: '))
        assert got=='110011000000000011111111010001101001101111111011100011100010101000011011'
    elif name.startswith('usb_'):
        require('SOP','EOP')
        got=''.join(v for v in values if v in ('0','1'))
        assert got==('01100010010101010' if name=='usb_token' else
                     '011111111111111100000000001011010110000110011010101110011')
    elif name=='apa102':exact('00 00 00 00 ef 14 63 07 ff ff ff ff')
    elif name=='dual_spi_data':exact('3c c3 96 91')
    elif name=='15_mhz_spi_response':exact('55 '*8)
    elif name in ('spi_1','spi_2'):exact('a5 a5')
    elif name=='spi_0':exact('ff 00 ff 00 d9 62 d9 62 71 df 71 df 68 54 68 54')
    elif name=='spi_3':exact('35 70 35 70')
    else:raise ValueError(name)

specs['i2c']=specs['i2c_bus']
specs['1_wire']=specs['onewire_bus']
bad=[]
for name,digest in json.loads(Path('docs/signoff8/vcd.json').read_bytes()).items():
    p=Path('docs/waves')/name
    assert hashlib.sha256(p.read_bytes()).hexdigest()==digest
    b=samples(p)
    original=b
    data=Path('build')/(p.stem+'.bin')
    data.write_bytes(b)
    # Require exact interval matches on every pin with two or more edges.
    modes=[('timing','timing:data=0')]
    for pin in range(1,p.read_text().count('$var wire')):
        count=sum((x^y)>>pin&1 for x,y in zip(b,b[1:]))
        if count>=2:modes.append(('timing'+str(pin),'timing:data='+str(pin)))
    for mode,spec in modes+[('protocol',specs.get(p.stem))]:
        if not spec:continue
        key=p.stem+'_'+mode
        if mode=='protocol':
            if p.stem in ['ps_2','smbus_pec','i2c']:
                b=bytes(int(x&5==5)+2*int(x&10==10) for x in b)
            if p.stem.startswith('usb_'):
                b=bytes([2])*40+bytes(2 if x&1 else 1 for x in b)+bytes(80)+bytes([1])*40
            idle=1 if spec.startswith(('uart','can','onewire','usb','ir_')) else 3 if p.stem=='ps_2' else b[0]
            tail=b[-1]
            pre=post=1200
            if p.stem=='lin_2_1':b=b[42000:]
            if p.stem=='dmx512':b=b[6720:]
            if p.stem=='15_mhz_spi_response':idle=b[0]&1
            if p.stem=='ps_2':
                tail=3
                b=b+bytes([3])*30000+b
            if p.stem=='nec':idle=tail=0;pre=post=600000
            if p.stem=='rc5':idle=tail=0;pre=post=600000
            if p.stem=='wiegand_26':idle=tail=3;post=2400000
            if p.stem=='tdm_audio':
                # Upstream expects frame sync on the previous rising edge.
                assert b[0]&4 and not any(x&4 for x in b[12:])
                b=bytes([4])*6+bytes([6])*6+bytes(x&3 for x in b)
                idle=0
            if p.stem.startswith('can_'):tail=1
            if p.stem=='1_wire':b=bytes(int(x&3==3) for x in b);tail=1
            if p.stem=='ws2812b':idle=tail=0;pre=post=6000
            if p.stem.startswith('dht'):
                idle=tail=1
                b=bytes(1200000)+bytes([1])*1800+b
            data.write_bytes(bytes([idle])*pre+b+bytes([tail])*post)
        r=invoke(key,'--protocol-decoder-samplenum','-i',str(data),'-I','binary:numchannels=8:samplerate=60000000','-P',spec,'-A',spec.split(':')[0])
        print(key,r.returncode,len(r.stdout))
        if mode.startswith('timing'):
            pin=int(spec[-1])
            boundaries=[i for i in range(1,len(b)) if (b[i]^b[i-1])&(1<<pin)]
            pairs=list(zip(boundaries,boundaries[1:]))
            stamps=[tuple(map(int,m)) for m in re.findall(rb'^(\d+)-(\d+) timing-',r.stdout,re.M)]
            if stamps[::2]!=pairs or stamps[1::2]!=pairs:
                bad.append(key+' timestamp mismatch')
        if mode=='protocol':
            try:validate(p.stem,r.stdout,original)
            except (ValueError,AssertionError,IndexError) as e:
                print('mismatch',key,repr(e))
                bad.append(key+' content')
        if r.returncode or not r.stdout.strip() or r.stderr.strip() or re.search(rb'error|invalid|warning|mismatch|must be|not valid|unexpected',r.stdout,re.I):bad.append(key)
assert not bad,bad
print('45 captures,',len(list(root.glob('*_timing*.txt')))-1,'timing channels and',len(specs),'field views PASS')
(root/'coverage.json').write_text(json.dumps(specs,indent=2)+'\n')
