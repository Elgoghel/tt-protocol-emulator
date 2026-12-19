"""Verify local evidence. Online BLS verification uses scripts/verify_beacon.mjs."""
import hashlib, json, base64, re, subprocess
from pathlib import Path
from decompiler.recover import verify

D = Path('docs/phase6')


def paths():
    files = subprocess.check_output(['git','ls-files','-z']).split(b'\0')[:-1]
    private = re.compile(rb'(?i)(?:[a-z]:[/\\]+(?:users|documents and settings|workspaces?|projects?)[/\\]|[/\\](?:users|home|tmp|private[/\\]var)[/\\][\w.-]+[/\\]|[/\\]\.codex[/\\]|[/\\]local-projects[/\\])')
    bad=[]
    for name in files:
        p=Path(name.decode())
        b=p.read_bytes()
        if private.search(b) or private.search(b.replace(b'\0',b'')):
            bad.append(str(p))
    if bad:raise ValueError(bad)
    print('Private path audit PASS',len(files),'tracked files')


def load(path):
    return json.loads(path.read_bytes())


def check():
    web=Path('verification/wasm')
    wasm=(web/'rtl_sim.wasm').read_bytes()
    assert hashlib.sha256(wasm).hexdigest()=='2a46bc8a2474d05ebd6fbacd3d9a08a24583728fc8e0d04ee3135f60e15b2e69'
    assert base64.b64encode(wasm) in Path('docs/arena/index.html').read_bytes()
    assert load(web/'parity.json')==dict(cycles=35073,outputs=363,mismatches=0)
    b=load(D/'quicknet.json')
    assert hashlib.sha256(bytes.fromhex(b['signature'])).hexdigest()==b['randomness']
    gds=load(Path('docs/FROZEN_SILICON_MANIFEST.json'))['gds_sha256']
    blind=load(D/'blind.json')
    assert blind['seed']==hashlib.sha256(bytes.fromhex(gds+b['randomness'])).hexdigest()
    assert 1692803367+3*(b['round']-1)-1797684587==blind['elapsed_seconds']>0
    exports=load(Path('docs/arena/captures.json'))['exports']
    runs=load(D/'recovered/fixtures.json')+blind['results']
    assert len(exports)==len(runs)==10
    for row in runs:
        name='recovered_'+row['name'].lower()
        for ext in ('v','sdc','json'):
            assert exports[name][ext]==(D/'recovered'/f'{name}.{ext}').read_text(encoding='utf8')
        obj=json.loads(exports[name]['json'])
        verify(obj)
        assert row['states']==len(obj['machine']) and row['pairs']==len(obj['pairs'])
        assert row['transactions']==2000 and row['symbols']==62000 and not row['mismatches']
        left,right=obj['intersection_ps']
        assert right-left==obj['differential_width_ps']>0
        assert len(obj['windows'])==2*len(obj['machine'])
        assert all(len(r)==6 and all(a<=left<right<=b for a,b in r.values()) for r in obj['windows'])
    assert len(load(D/'cdf.json')['results'])==27
    assert [r['residual'] for r in load(D/'budget.json').values()]==[[18,72],[128,194],[168,243]]
    folder=D/'sigrok'
    assert len(load(folder/'coverage.json'))==39
    assert len(list(folder.glob('*_timing*.txt')))==80
    for f in load(Path('docs/signoff8/vcd.json')):
        assert (folder/(Path(f).stem+'_timing.txt')).exists()
    for key in load(folder/'coverage.json'):
        assert (folder/(key+'_protocol.txt')).exists()
    for f in folder.glob('*.txt'):
        assert f.read_bytes().splitlines()[1]==b'exit 0'
    print('WASM, beacon seed, 10 certificates, 20,000 recorded transactions and 45 upstream traces PASS')


if __name__=='__main__':
    check()
    paths()
