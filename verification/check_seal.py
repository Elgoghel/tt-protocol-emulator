"""Cross-check the two challenges, routed captures and frozen layout inputs."""
import hashlib
import json
from pathlib import Path
import subprocess
from decompiler.recover import verify


def git(*args):
    return subprocess.check_output(['git', *args])


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check():
    code = 'de04c00c16ca355cd5fb7ffc07bb58b5d222f0b0'
    gen = 'verification/blind_drand_gauntlet.py'
    assert Path(gen).read_bytes().replace(b'\r\n', b'\n') == git('show', code + ':' + gen)
    assert sha(git('show', code + ':' + gen)) == 'f08b7a497cbf65ce30d17f9e4c89c02f8a4270e9dfcc48f11391fc876e79c95c'
    frozen = read('docs/FROZEN_SILICON_MANIFEST.json')
    for name in ('src', 'LICENSE', 'info.yaml'):
        assert git('rev-parse', 'HEAD:' + name) == git('rev-parse', frozen['commit'] + ':' + name)
    # The datasheet was revised after the freeze. Pin both publications independently.
    assert git('rev-parse','7fca5d1:docs/info.md') == git('rev-parse',frozen['commit']+':docs/info.md')
    assert sha(Path('docs/info.md').read_bytes().replace(b'\r\n',b'\n')) == '4b568f7b26af6a1bc858509c4721394ad84ac68ac3897515e9945e459dbae709'
    root = Path('docs/challenge2')
    b = read(root/'quicknet.json')
    assert b['round'] == 34998183
    assert sha(bytes.fromhex(b['signature'])) == b['randomness']
    delta = 1692803367 + 3*(b['round']-1) - int(git('show','-s','--format=%ct',code))
    assert delta == 71002
    report = read(root/'blind.json')
    assert report['seed'] == sha(bytes.fromhex(frozen['gds_sha256'] + b['randomness']))
    assert len(report['results']) == 5
    for i,row in enumerate(report['results'],1):
        assert (row['name'],row['transactions'],row['symbols'],row['mismatches']) == (f'blind{i}',2000,62000,0)
        name = f'recovered_blind{i}.json'
        obj = read(root/'recovered'/name)
        verify(obj)
        assert obj['machine'] != read(Path('docs/phase6/recovered')/name)['machine']
        assert len(obj['machine']) == row['states'] == i+4
        assert obj['intersection_ps'] == row['common_eye_ps']
    print('Round',b['round'],delta,'s after generator, 5 distinct replacements, 0/10000 recorded mismatches')
    waves = read('docs/signoff8/waves.json')
    results = read('docs/signoff8/results.json')
    files = read('docs/signoff8/vcd.json')
    assert len(results) == 42 and len(files) == 45
    for name,n in zip(('UART 8N1','SPI 0','I2C','USB LS','10BASE-T'),(4800,216,24806,2320,3456)):
        p = Path('docs/waves')/results[name]['vcd']
        assert sum(t for _,t in waves[name]) == n
        assert sha(p.read_bytes().replace(b'\r\n',b'\n')) == files[p.name]
        assert p.read_text().strip().splitlines()[-1] == f'#{round(n*1e6/60)}'
        mode = 'timing' if name == '10BASE-T' else 'protocol'
        log = Path('docs/phase6/sigrok')/f'{p.stem}_{mode}.txt'
        assert log.read_text().splitlines()[1] == 'exit 0'
        assert all(s in Path('docs/history/BENCHMARKS.md').read_text(encoding='utf8') for s in ("../waves/"+p.name,"../phase6/sigrok/"+log.name,f'{n:,}'))
        print(name,n,p.name,mode,'PASS')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    check()
